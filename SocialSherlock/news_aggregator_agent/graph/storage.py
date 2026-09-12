"""
SQLite Persistent Storage Backend for Knowledge Graph, Entities, Handles, and Audit Trails.
"""

from __future__ import annotations
import json
import sqlite3
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, List, Optional, Any, Generator
from datetime import datetime, timezone

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import SocialHandle, PlatformType, HandleScope, VerificationMethod
from news_aggregator_agent.models.article import StoryCluster, ProcessedArticle
from news_aggregator_agent.models.graph import BiTemporalEdge
from news_aggregator_agent.models.hitl import HITLReviewItem, NegativeConstraint, AuditLogEntry

logger = logging.getLogger(__name__)


class StorageManager:
    """
    SQLite persistent storage manager for defense-grade local-first data storage.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or config.graph.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _get_conn(self) -> Generator[sqlite3.Connection, None, None]:
        """Connection context manager ensuring proper closing on Windows."""
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        """Create database tables and perform non-destructive schema migrations."""
        with self._get_conn() as conn:
            cursor = conn.cursor()

            # Articles
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                article_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                author TEXT,
                source_name TEXT,
                source_domain TEXT,
                published_iso TEXT NOT NULL,
                body_text TEXT,
                word_count INTEGER,
                cluster_id TEXT,
                minhash_signature TEXT,
                metadata_json TEXT,
                extracted_at TEXT NOT NULL
            );
            """)

            # Story Clusters
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS story_clusters (
                cluster_id TEXT PRIMARY KEY,
                canonical_article_id TEXT NOT NULL,
                canonical_title TEXT NOT NULL,
                canonical_url TEXT NOT NULL,
                canonical_domain TEXT NOT NULL,
                citation_weight INTEGER DEFAULT 1,
                article_ids_json TEXT,
                source_domains_json TEXT,
                first_seen_at TEXT,
                last_updated_at TEXT,
                summary TEXT
            );
            """)

            # Entities with Deep Dossier attributes
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS entities (
                entity_id TEXT PRIMARY KEY,
                canonical_slug TEXT NOT NULL,
                canonical_name TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                qid TEXT,
                aliases_json TEXT,
                bio_summary TEXT,
                status TEXT NOT NULL,
                confidence_score REAL,
                social_handles_json TEXT,
                roles_json TEXT,
                parent_orgs_json TEXT,
                contacts_json TEXT,
                regions_json TEXT,
                stances_json TEXT,
                locations_json TEXT,
                affiliations_json TEXT,
                co_occurring_json TEXT,
                source_articles_json TEXT,
                metadata_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """)

            # Non-destructive migrations for existing entities table
            self._ensure_column(cursor, "entities", "roles_json", "TEXT")
            self._ensure_column(cursor, "entities", "parent_orgs_json", "TEXT")
            self._ensure_column(cursor, "entities", "contacts_json", "TEXT")
            self._ensure_column(cursor, "entities", "regions_json", "TEXT")
            self._ensure_column(cursor, "entities", "stances_json", "TEXT")
            self._ensure_column(cursor, "entities", "locations_json", "TEXT")
            self._ensure_column(cursor, "entities", "affiliations_json", "TEXT")
            self._ensure_column(cursor, "entities", "co_occurring_json", "TEXT")
            self._ensure_column(cursor, "entities", "source_articles_json", "TEXT")
            self._ensure_column(cursor, "entities", "metadata_json", "TEXT")

            # Social Handles
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS social_handles (
                handle_id TEXT PRIMARY KEY,
                entity_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                handle_name TEXT NOT NULL,
                profile_url TEXT NOT NULL,
                scope TEXT DEFAULT 'unknown',
                verification_method TEXT NOT NULL,
                confidence_score REAL NOT NULL,
                status TEXT NOT NULL,
                valid_from TEXT,
                valid_to TEXT,
                asserted_at TEXT NOT NULL,
                source_url TEXT NOT NULL,
                bio_text TEXT,
                evidence_snippet TEXT,
                FOREIGN KEY(entity_id) REFERENCES entities(entity_id)
            );
            """)
            self._ensure_column(cursor, "social_handles", "scope", "TEXT DEFAULT 'unknown'")

            # Bi-Temporal Edges
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS bitemporal_edges (
                edge_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                target_id TEXT NOT NULL,
                relation_type TEXT NOT NULL,
                valid_from TEXT,
                valid_to TEXT,
                asserted_at TEXT NOT NULL,
                source_url TEXT NOT NULL,
                confidence_score REAL NOT NULL,
                status TEXT NOT NULL,
                metadata_json TEXT
            );
            """)

            # HITL Review Items
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS hitl_review_items (
                item_id TEXT PRIMARY KEY,
                item_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                entity_name TEXT NOT NULL,
                target_id TEXT NOT NULL,
                target_name TEXT NOT NULL,
                confidence_score REAL NOT NULL,
                status TEXT NOT NULL,
                source_url TEXT,
                source_excerpt TEXT,
                candidate_metadata_json TEXT,
                flagged_conflicts_json TEXT,
                reviewer_id TEXT,
                reviewer_notes TEXT,
                created_at TEXT NOT NULL,
                reviewed_at TEXT
            );
            """)

            # Negative Constraints
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS negative_constraints (
                constraint_id TEXT PRIMARY KEY,
                entity_id_1 TEXT NOT NULL,
                entity_id_2 TEXT NOT NULL,
                constraint_type TEXT NOT NULL,
                reason TEXT,
                asserted_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """)

            # Audit Log (Append-only)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                audit_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                entity_id TEXT,
                source_url TEXT,
                details_json TEXT,
                cloud_consent INTEGER DEFAULT 0,
                timestamp TEXT NOT NULL
            );
            """)

            # Indexes for high performance
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_art_url ON articles(url);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_art_cluster ON articles(cluster_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ent_name ON entities(canonical_name);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ent_qid ON entities(qid);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hdl_ent ON social_handles(entity_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_edge_src ON bitemporal_edges(source_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_edge_tgt ON bitemporal_edges(target_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hitl_status ON hitl_review_items(status);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ent_slug ON entities(canonical_slug);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_handles_entity ON social_handles(entity_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_edges_source ON bitemporal_edges(source_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_edges_target ON bitemporal_edges(target_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity_id);")

            conn.commit()

    def _ensure_column(self, cursor: sqlite3.Cursor, table: str, column: str, col_type: str) -> None:
        """Add column to table if it doesn't already exist."""
        cursor.execute(f"PRAGMA table_info({table})")
        existing_cols = {row[1] for row in cursor.fetchall()}
        if column not in existing_cols:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")

    def save_article(self, article: ProcessedArticle) -> None:
        """Persist processed article."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT OR REPLACE INTO articles (
                article_id, url, title, author, source_name, source_domain,
                published_iso, body_text, word_count, cluster_id, minhash_signature,
                metadata_json, extracted_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                article.article_id,
                article.url,
                article.title,
                article.author,
                article.source_name,
                article.source_domain,
                article.published_iso,
                article.body_text,
                article.word_count,
                article.cluster_id,
                json.dumps(article.minhash_signature) if article.minhash_signature else None,
                json.dumps(article.metadata),
                article.extracted_at.isoformat()
            ))
            conn.commit()

    def save_cluster(self, cluster: StoryCluster) -> None:
        """Persist or update StoryCluster."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT OR REPLACE INTO story_clusters (
                cluster_id, canonical_article_id, canonical_title, canonical_url,
                canonical_domain, citation_weight, article_ids_json, source_domains_json,
                first_seen_at, last_updated_at, summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                cluster.cluster_id,
                cluster.canonical_article_id,
                cluster.canonical_title,
                cluster.canonical_url,
                cluster.canonical_domain,
                cluster.citation_weight,
                json.dumps(cluster.article_ids),
                json.dumps(cluster.source_domains),
                cluster.first_seen_at.isoformat(),
                cluster.last_updated_at.isoformat(),
                cluster.summary
            ))
            conn.commit()

    def save_entity(self, entity: CanonicalEntity) -> None:
        """Persist CanonicalEntity with full deep attributes."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT OR REPLACE INTO entities (
                entity_id, canonical_slug, canonical_name, entity_type, qid,
                aliases_json, bio_summary, status, confidence_score, social_handles_json,
                roles_json, parent_orgs_json, contacts_json, regions_json, stances_json,
                locations_json, affiliations_json, co_occurring_json, source_articles_json, metadata_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                entity.entity_id,
                entity.canonical_slug,
                entity.canonical_name,
                entity.entity_type.value,
                entity.qid,
                json.dumps(entity.aliases),
                entity.bio_summary,
                entity.status,
                entity.confidence_score,
                json.dumps(entity.social_handles),
                json.dumps(entity.roles),
                json.dumps(entity.parent_organizations),
                json.dumps(entity.contact_emails),
                json.dumps(entity.jurisdiction_regions),
                json.dumps(entity.stances_and_actions),
                json.dumps(entity.locations),
                json.dumps(entity.affiliations),
                json.dumps(entity.co_occurring_actors),
                json.dumps(entity.source_articles),
                json.dumps(entity.metadata),
                entity.created_at.isoformat(),
                entity.updated_at.isoformat()
            ))
            conn.commit()

    def save_handle(self, handle: SocialHandle) -> None:
        """Persist SocialHandle, ensuring parent entity exists to satisfy foreign key constraints."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            # Ensure entity exists in database to prevent FOREIGN KEY constraint failures
            cursor.execute("SELECT entity_id FROM entities WHERE entity_id = ?", (handle.entity_id,))
            if not cursor.fetchone():
                slug = handle.entity_id.split("/")[-1] if "/" in handle.entity_id else handle.entity_id
                now_iso = datetime.now(timezone.utc).isoformat()
                cursor.execute("""
                INSERT OR IGNORE INTO entities (
                    entity_id, canonical_slug, canonical_name, entity_type,
                    aliases_json, roles_json, parent_orgs_json, contacts_json,
                    regions_json, stances_json, locations_json, affiliations_json,
                    co_occurring_json, source_articles_json, metadata_json,
                    status, confidence_score, created_at, updated_at
                ) VALUES (?, ?, ?, 'PERSON', '[]', '[]', '[]', '[]', '[]', '[]', '[]', '[]', '[]', '[]', '{}', 'confirmed', 0.9, ?, ?)
                """, (handle.entity_id, slug, slug.replace("_", " ").title(), now_iso, now_iso))

            cursor.execute("""
            INSERT OR REPLACE INTO social_handles (
                handle_id, entity_id, platform, handle_name, profile_url, scope,
                verification_method, confidence_score, status, valid_from, valid_to,
                asserted_at, source_url, bio_text, evidence_snippet
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                handle.handle_id,
                handle.entity_id,
                handle.platform.value,
                handle.handle_name,
                handle.profile_url,
                handle.scope.value,
                handle.verification_method.value,
                handle.confidence_score,
                handle.status,
                handle.valid_from.isoformat() if handle.valid_from else None,
                handle.valid_to.isoformat() if handle.valid_to else None,
                handle.asserted_at.isoformat(),
                handle.source_url,
                handle.bio_text,
                handle.evidence_snippet
            ))
            conn.commit()

    def save_edge(self, edge: BiTemporalEdge) -> None:
        """Persist BiTemporalEdge."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT OR REPLACE INTO bitemporal_edges (
                edge_id, source_id, target_id, relation_type, valid_from, valid_to,
                asserted_at, source_url, confidence_score, status, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                edge.edge_id,
                edge.source_id,
                edge.target_id,
                edge.relation_type,
                edge.valid_from.isoformat() if edge.valid_from else None,
                edge.valid_to.isoformat() if edge.valid_to else None,
                edge.asserted_at.isoformat(),
                edge.source_url,
                edge.confidence_score,
                edge.status,
                json.dumps(edge.metadata)
            ))
            conn.commit()

    def log_audit(self, entry: AuditLogEntry) -> None:
        """Append audit entry."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO audit_log (
                audit_id, action, actor, entity_id, source_url, details_json,
                cloud_consent, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                entry.audit_id,
                entry.action,
                entry.actor,
                entry.entity_id,
                entry.source_url,
                json.dumps(entry.details),
                1 if entry.cloud_consent else 0,
                entry.timestamp.isoformat()
            ))
            conn.commit()

    def _row_to_entity(self, r: sqlite3.Row) -> CanonicalEntity:
        """Convert a sqlite3.Row to CanonicalEntity."""
        keys = r.keys()
        return CanonicalEntity(
            entity_id=r["entity_id"],
            canonical_slug=r["canonical_slug"],
            canonical_name=r["canonical_name"],
            entity_type=EntityType(r["entity_type"]),
            qid=r["qid"],
            aliases=json.loads(r["aliases_json"] or "[]"),
            bio_summary=r["bio_summary"],
            status=r["status"],
            confidence_score=r["confidence_score"] or 1.0,
            social_handles=json.loads(r["social_handles_json"] or "[]"),
            roles=json.loads(r["roles_json"] or "[]") if "roles_json" in keys else [],
            parent_organizations=json.loads(r["parent_orgs_json"] or "[]") if "parent_orgs_json" in keys else [],
            contact_emails=json.loads(r["contacts_json"] or "[]") if "contacts_json" in keys else [],
            jurisdiction_regions=json.loads(r["regions_json"] or "[]") if "regions_json" in keys else [],
            stances_and_actions=json.loads(r["stances_json"] or "[]") if "stances_json" in keys else [],
            locations=json.loads(r["locations_json"] or "[]") if "locations_json" in keys else [],
            affiliations=json.loads(r["affiliations_json"] or "[]") if "affiliations_json" in keys else [],
            co_occurring_actors=json.loads(r["co_occurring_json"] or "[]") if "co_occurring_json" in keys else [],
            source_articles=json.loads(r["source_articles_json"] or "[]") if "source_articles_json" in keys else [],
            metadata=json.loads(r["metadata_json"] or "{}") if "metadata_json" in keys else {},
            created_at=datetime.fromisoformat(r["created_at"]),
            updated_at=datetime.fromisoformat(r["updated_at"])
        )

    def get_all_entities(self) -> List[CanonicalEntity]:
        """Fetch all stored entities directly from SQLite."""
        entities: List[CanonicalEntity] = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute("SELECT * FROM entities ORDER BY updated_at DESC").fetchall()
            for r in rows:
                entities.append(self._row_to_entity(r))
        return entities

    def get_entity_by_id(self, entity_id: str) -> Optional[CanonicalEntity]:
        """Fetch single entity by entity_id or canonical_slug directly via indexed query."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            row = cursor.execute(
                "SELECT * FROM entities WHERE entity_id = ? OR canonical_slug = ? LIMIT 1",
                (entity_id, entity_id)
            ).fetchone()
            if row:
                return self._row_to_entity(row)
        return None

    def get_handles_for_entity(self, entity_id: str) -> List[Dict[str, Any]]:
        """Fetch all handles for an entity using indexed query."""
        handles = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute(
                "SELECT * FROM social_handles WHERE entity_id = ? ORDER BY asserted_at DESC",
                (entity_id,)
            ).fetchall()
            for r in rows:
                handles.append({
                    "handle_id": r["handle_id"],
                    "entity_id": r["entity_id"],
                    "platform": r["platform"],
                    "handle_name": r["handle_name"],
                    "profile_url": r["profile_url"],
                    "scope": r["scope"] if "scope" in r.keys() else "unknown",
                    "verification_method": r["verification_method"],
                    "confidence_score": r["confidence_score"],
                    "status": r["status"],
                    "valid_from": r["valid_from"],
                    "valid_to": r["valid_to"],
                    "asserted_at": r["asserted_at"],
                    "source_url": r["source_url"],
                    "bio_text": r["bio_text"],
                    "evidence_snippet": r["evidence_snippet"]
                })
        return handles

    def get_edges_for_entity(self, entity_id: str) -> List[Dict[str, Any]]:
        """Fetch all edges connected to an entity using indexed queries."""
        edges = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute(
                "SELECT * FROM bitemporal_edges WHERE source_id = ? OR target_id = ? ORDER BY asserted_at DESC",
                (entity_id, entity_id)
            ).fetchall()
            for r in rows:
                edges.append({
                    "edge_id": r["edge_id"],
                    "source_id": r["source_id"],
                    "target_id": r["target_id"],
                    "relation_type": r["relation_type"],
                    "valid_from": r["valid_from"],
                    "valid_to": r["valid_to"],
                    "asserted_at": r["asserted_at"],
                    "source_url": r["source_url"],
                    "confidence_score": r["confidence_score"],
                    "status": r["status"],
                    "metadata": json.loads(r["metadata_json"] or "{}")
                })
        return edges

    def get_cluster_by_id(self, cluster_id: str) -> Optional[Dict[str, Any]]:
        """Fetch single cluster by ID."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            r = cursor.execute("SELECT * FROM story_clusters WHERE cluster_id = ? LIMIT 1", (cluster_id,)).fetchone()
            if r:
                return {
                    "cluster_id": r["cluster_id"],
                    "canonical_article_id": r["canonical_article_id"],
                    "canonical_title": r["canonical_title"],
                    "canonical_url": r["canonical_url"],
                    "canonical_domain": r["canonical_domain"],
                    "citation_weight": r["citation_weight"],
                    "article_ids": json.loads(r["article_ids_json"] or "[]"),
                    "source_domains": json.loads(r["source_domains_json"] or "[]"),
                    "first_seen_at": r["first_seen_at"],
                    "last_updated_at": r["last_updated_at"],
                    "summary": r["summary"]
                }
        return None

    def get_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Fetch recent persistent audit log entries."""
        logs = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute("SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
            for r in rows:
                logs.append({
                    "audit_id": r["audit_id"],
                    "action": r["action"],
                    "actor": r["actor"],
                    "entity_id": r["entity_id"],
                    "source_url": r["source_url"],
                    "details": json.loads(r["details_json"] or "{}"),
                    "cloud_consent": bool(r["cloud_consent"]),
                    "timestamp": r["timestamp"]
                })
        return logs

    def get_entity_dossier(self, entity_id: str) -> Optional[Dict[str, Any]]:
        """Fetch full 360-degree consolidated intelligence dossier for an entity using fast indexed queries."""
        ent = self.get_entity_by_id(entity_id)
        if not ent:
            return None

        # Fetch handles for this entity directly
        ent_handles = self.get_handles_for_entity(ent.entity_id)

        # Fetch edges connected to this entity directly
        connected_edges = self.get_edges_for_entity(ent.entity_id)

        # Fetch story clusters mentioning entity
        linked_cluster_ids = {
            e["target_id"] for e in connected_edges if e["relation_type"] == "MENTIONED_IN"
        }.union({
            e["source_id"] for e in connected_edges if e["relation_type"] == "MENTIONED_IN"
        })
        linked_clusters = []
        for c_id in linked_cluster_ids:
            c = self.get_cluster_by_id(c_id)
            if c:
                linked_clusters.append(c)

        # Synthesize platform_handles_map from verified handles and stored entity map
        p_map = dict(ent.platform_handles_map or {})
        for h in ent_handles:
            plat = h["platform"].lower()
            if plat not in p_map or p_map[plat].get("status") != "resolved":
                p_map[plat] = {
                    "platform": plat,
                    "handle": h["handle_name"],
                    "status": "resolved" if h.get("status") == "confirmed" else h.get("status", "resolved"),
                    "confidence": h.get("confidence_score", 0.9),
                    "confidence_tier": h.get("scope", "B"),
                    "profile_url": h.get("profile_url")
                }

        ent_dict = ent.model_dump()
        ent_dict["platform_handles_map"] = p_map

        return {
            "entity": ent_dict,
            "handles": ent_handles,
            "connected_edges": connected_edges,
            "linked_clusters": linked_clusters,
            "contact_points": ent.contact_emails,
            "roles": ent.roles,
            "parent_organizations": ent.parent_organizations,
            "jurisdiction_regions": ent.jurisdiction_regions,
            "stances_and_actions": ent.stances_and_actions
        }

    def get_all_articles(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Fetch all stored articles with full text and metadata."""
        articles = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute("SELECT * FROM articles ORDER BY published_iso DESC LIMIT ?", (limit,)).fetchall()
            for r in rows:
                articles.append({
                    "article_id": r["article_id"],
                    "url": r["url"],
                    "title": r["title"],
                    "author": r["author"],
                    "source_name": r["source_name"],
                    "source_domain": r["source_domain"],
                    "published_iso": r["published_iso"],
                    "body_text": r["body_text"],
                    "word_count": r["word_count"],
                    "cluster_id": r["cluster_id"],
                    "minhash_signature": json.loads(r["minhash_signature"]) if r["minhash_signature"] else None,
                    "metadata": json.loads(r["metadata_json"] or "{}"),
                    "extracted_at": r["extracted_at"]
                })
        return articles

    def get_all_handles(self) -> List[Dict[str, Any]]:
        """Fetch all stored social handles."""
        handles = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute("SELECT * FROM social_handles ORDER BY asserted_at DESC").fetchall()
            for r in rows:
                handles.append({
                    "handle_id": r["handle_id"],
                    "entity_id": r["entity_id"],
                    "platform": r["platform"],
                    "handle_name": r["handle_name"],
                    "profile_url": r["profile_url"],
                    "scope": r["scope"] if "scope" in r.keys() else "unknown",
                    "verification_method": r["verification_method"],
                    "confidence_score": r["confidence_score"],
                    "status": r["status"],
                    "valid_from": r["valid_from"],
                    "valid_to": r["valid_to"],
                    "asserted_at": r["asserted_at"],
                    "source_url": r["source_url"],
                    "bio_text": r["bio_text"],
                    "evidence_snippet": r["evidence_snippet"]
                })
        return handles

    def get_all_edges(self) -> List[Dict[str, Any]]:
        """Fetch all stored bi-temporal edges."""
        edges = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute("SELECT * FROM bitemporal_edges ORDER BY asserted_at DESC").fetchall()
            for r in rows:
                edges.append({
                    "edge_id": r["edge_id"],
                    "source_id": r["source_id"],
                    "target_id": r["target_id"],
                    "relation_type": r["relation_type"],
                    "valid_from": r["valid_from"],
                    "valid_to": r["valid_to"],
                    "asserted_at": r["asserted_at"],
                    "source_url": r["source_url"],
                    "confidence_score": r["confidence_score"],
                    "status": r["status"],
                    "metadata": json.loads(r["metadata_json"] or "{}")
                })
        return edges

    def get_all_clusters(self) -> List[Dict[str, Any]]:
        """Fetch all story clusters."""
        clusters = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute("SELECT * FROM story_clusters ORDER BY citation_weight DESC, last_updated_at DESC").fetchall()
            for r in rows:
                clusters.append({
                    "cluster_id": r["cluster_id"],
                    "canonical_article_id": r["canonical_article_id"],
                    "canonical_title": r["canonical_title"],
                    "canonical_url": r["canonical_url"],
                    "canonical_domain": r["canonical_domain"],
                    "citation_weight": r["citation_weight"],
                    "article_ids": json.loads(r["article_ids_json"] or "[]"),
                    "source_domains": json.loads(r["source_domains_json"] or "[]"),
                    "first_seen_at": r["first_seen_at"],
                    "last_updated_at": r["last_updated_at"],
                    "summary": r["summary"]
                })
        return clusters

    def save_review_item(self, item: Any) -> None:
        """Persist or update an HITL review item."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cand_meta = json.dumps(item.candidate_metadata or {}, default=str) if hasattr(item, "candidate_metadata") else "{}"
            flagged = json.dumps(
                [f.model_dump() if hasattr(f, "model_dump") else f.dict() for f in (getattr(item, "flagged_conflicts", None) or [])],
                default=str
            )
            created_at = item.created_at.isoformat() if hasattr(item.created_at, "isoformat") else str(item.created_at)
            reviewed_at = item.reviewed_at.isoformat() if getattr(item, "reviewed_at", None) and hasattr(item.reviewed_at, "isoformat") else None


            cursor.execute("""
            INSERT INTO hitl_review_items (
                item_id, item_type, entity_id, entity_name, target_id, target_name,
                confidence_score, status, source_url, source_excerpt,
                candidate_metadata_json, flagged_conflicts_json,
                reviewer_id, reviewer_notes, created_at, reviewed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(item_id) DO UPDATE SET
                status = excluded.status,
                reviewer_id = excluded.reviewer_id,
                reviewer_notes = excluded.reviewer_notes,
                reviewed_at = excluded.reviewed_at;
            """, (
                item.item_id,
                item.item_type.value if hasattr(item.item_type, "value") else str(item.item_type),
                item.entity_id,
                item.entity_name,
                item.target_id,
                item.target_name,
                item.confidence_score,
                item.status.value if hasattr(item.status, "value") else str(item.status),
                item.source_url,
                item.source_excerpt,
                cand_meta,
                flagged,
                item.reviewer_id,
                item.reviewer_notes,
                created_at,
                reviewed_at
            ))
            conn.commit()

    def update_review_item_status(
        self,
        item_id: str,
        status: str,
        reviewer_id: Optional[str] = None,
        notes: Optional[str] = None,
        reviewed_at: Optional[str] = None
    ) -> None:
        """Update review item status in database."""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            UPDATE hitl_review_items
            SET status = ?, reviewer_id = ?, reviewer_notes = ?, reviewed_at = ?
            WHERE item_id = ?
            """, (status, reviewer_id, notes, reviewed_at or datetime.now(timezone.utc).isoformat(), item_id))
            conn.commit()

    def get_pending_review_items(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Fetch pending review items from database."""
        items = []
        with self._get_conn() as conn:
            cursor = conn.cursor()
            rows = cursor.execute("""
            SELECT * FROM hitl_review_items
            WHERE status = 'pending'
            ORDER BY confidence_score DESC, created_at DESC
            LIMIT ?
            """, (limit,)).fetchall()
            for r in rows:
                items.append({
                    "item_id": r["item_id"],
                    "item_type": r["item_type"],
                    "entity_id": r["entity_id"],
                    "entity_name": r["entity_name"],
                    "target_id": r["target_id"],
                    "target_name": r["target_name"],
                    "confidence_score": r["confidence_score"],
                    "status": r["status"],
                    "source_url": r["source_url"],
                    "source_excerpt": r["source_excerpt"],
                    "candidate_metadata": json.loads(r["candidate_metadata_json"] or "{}"),
                    "flagged_conflicts": json.loads(r["flagged_conflicts_json"] or "[]"),
                    "reviewer_id": r["reviewer_id"],
                    "reviewer_notes": r["reviewer_notes"],
                    "created_at": r["created_at"],
                    "reviewed_at": r["reviewed_at"]
                })
        return items

    def get_db_stats(self) -> Dict[str, int]:
        """Get total row counts for all database tables."""
        stats = {}
        tables = ["articles", "story_clusters", "entities", "social_handles", "bitemporal_edges", "hitl_review_items", "negative_constraints", "audit_log"]
        with self._get_conn() as conn:
            cursor = conn.cursor()
            for t in tables:
                count = cursor.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                stats[t] = count
        return stats

    def clear_all_data(self) -> None:
        """Clear all stored records across all tables while preserving schema."""
        tables = [
            "bitemporal_edges",
            "social_handles",
            "entities",
            "story_clusters",
            "articles",
            "hitl_review_items",
            "negative_constraints",
            "audit_log"
        ]
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_keys = OFF;")
            for tbl in tables:
                cursor.execute(f"DELETE FROM {tbl};")
            cursor.execute("PRAGMA foreign_keys = ON;")
            conn.commit()
            cursor.execute("VACUUM;")
        logger.info("Cleared all tables in SQLite storage.")
