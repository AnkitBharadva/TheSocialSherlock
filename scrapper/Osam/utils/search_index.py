"""
SQLite FTS5 Full-Text Search & OSINT Entity Indexing Engine.
Indexes posts, comments, profiles, and extracted IOCs for ultra-fast multi-target querying.
"""

import os
import json
import sqlite3
import logging
import threading
from typing import Optional, Dict, Any, List, Set, Union
from utils.entities import extract_entities_from_text, flatten_entities_summary

logger = logging.getLogger("social_scraper.search_index")


class VaultSearchIndex:
    _DB_NAME = "vault_index.db"

    def __init__(self, db_dir: str = "./data"):
        self.db_dir = os.path.abspath(db_dir)
        os.makedirs(self.db_dir, exist_ok=True)
        self.db_path = os.path.join(self.db_dir, self._DB_NAME)
        self._local = threading.local()
        self._lock = threading.Lock()
        self._init_schema()

    def _get_conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, "conn") or self._local.conn is None:
            conn = sqlite3.connect(self.db_path, timeout=10.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._local.conn = conn
        return self._local.conn

    def _init_schema(self):
        with sqlite3.connect(self.db_path, timeout=10.0) as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.executescript("""
                CREATE VIRTUAL TABLE IF NOT EXISTS vault_fts USING fts5(
                    post_id,
                    platform UNINDEXED,
                    target,
                    author,
                    caption,
                    comments_snippet,
                    entities_extracted,
                    posted_at UNINDEXED,
                    tokenize = 'unicode61 remove_diacritics 2'
                );

                CREATE TABLE IF NOT EXISTS vault_entities (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_type     TEXT NOT NULL,
                    entity_value    TEXT NOT NULL,
                    normalized_value TEXT NOT NULL,
                    platform        TEXT NOT NULL,
                    target          TEXT NOT NULL,
                    post_id         TEXT NOT NULL,
                    detected_at     TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                );

                CREATE TABLE IF NOT EXISTS indexed_posts (
                    platform        TEXT NOT NULL,
                    target          TEXT NOT NULL,
                    post_id         TEXT NOT NULL,
                    indexed_at      TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    PRIMARY KEY (platform, target, post_id)
                );

                CREATE INDEX IF NOT EXISTS idx_entity_type_val ON vault_entities(entity_type, normalized_value);
                CREATE INDEX IF NOT EXISTS idx_entity_post ON vault_entities(platform, target, post_id);
                CREATE INDEX IF NOT EXISTS idx_entity_target ON vault_entities(target);
            """)

    def index_post(self, platform: str, target: str, post_data: Any) -> None:
        """
        Extracts content and entities from a post object or dictionary and indexes into SQLite FTS5.
        """
        # Unpack post dict if Pydantic model
        if hasattr(post_data, "model_dump"):
            p_dict = post_data.model_dump()
        elif hasattr(post_data, "to_dict"):
            p_dict = post_data.to_dict()
        elif isinstance(post_data, dict):
            p_dict = post_data
        else:
            p_dict = vars(post_data)

        post_id = str(p_dict.get("post_id", ""))
        if not post_id:
            return

        caption = p_dict.get("caption") or ""
        author = p_dict.get("author_signature") or target
        posted_at = p_dict.get("posted_at") or ""

        # Extract comments snippet
        comments_list = p_dict.get("comments") or []
        comment_texts = []
        for c in comments_list[:20]:
            if isinstance(c, dict):
                t = c.get("text", "")
            else:
                t = getattr(c, "text", "")
            if t:
                comment_texts.append(t)
        comments_snippet = " | ".join(comment_texts)

        # OSINT Entity extraction across caption + comments
        full_text = f"{caption}\n{comments_snippet}"
        entities = extract_entities_from_text(full_text)
        entities_summary = flatten_entities_summary(entities)

        conn = self._get_conn()
        with conn:
            # Remove any prior FTS and entity records for this post to support idempotency
            conn.execute("DELETE FROM vault_fts WHERE post_id = ? AND platform = ?", (post_id, platform.lower()))
            conn.execute("DELETE FROM vault_entities WHERE post_id = ? AND platform = ?", (post_id, platform.lower()))

            # Insert into FTS5
            conn.execute(
                """
                INSERT INTO vault_fts (post_id, platform, target, author, caption, comments_snippet, entities_extracted, posted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post_id,
                    platform.lower(),
                    target.lower(),
                    author,
                    caption,
                    comments_snippet,
                    entities_summary,
                    posted_at
                )
            )

            # Insert normalized entities into relational lookup table
            for etype, values in entities.items():
                for val in values:
                    conn.execute(
                        """
                        INSERT INTO vault_entities (entity_type, entity_value, normalized_value, platform, target, post_id)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            etype,
                            val,
                            val.lower().strip(),
                            platform.lower(),
                            target.lower(),
                            post_id
                        )
                    )

            # Mark in indexed_posts
            conn.execute(
                """
                INSERT INTO indexed_posts (platform, target, post_id)
                VALUES (?, ?, ?)
                ON CONFLICT(platform, target, post_id) DO UPDATE SET indexed_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                """,
                (platform.lower(), target.lower(), post_id)
            )

    def search(
        self,
        query: str = "",
        platform: Optional[str] = None,
        target: Optional[str] = None,
        entity_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Executes full-text search and/or entity filtering across all indexed archives.
        Returns matching records with snippets and rank score.
        """
        conn = self._get_conn()
        cur = conn.cursor()

        clean_query = query.strip()
        params: List[Any] = []
        where_clauses: List[str] = []

        if platform:
            where_clauses.append("platform = ?")
            params.append(platform.lower())

        if target:
            where_clauses.append("target = ?")
            params.append(target.lower())

        # If searching by entity type or entity link
        if entity_type:
            where_clauses.append(
                "post_id IN (SELECT post_id FROM vault_entities WHERE entity_type = ?)"
            )
            params.append(entity_type)

        if clean_query:
            # Escape FTS5 special characters if needed, or wrap in quotes for phrase match
            fts_term = clean_query.replace('"', '""')
            if " " in fts_term and not fts_term.startswith('"'):
                fts_term = f'"{fts_term}"'
            where_clauses.append("vault_fts MATCH ?")
            params.append(fts_term)
            order_by = "ORDER BY rank"
        else:
            order_by = "ORDER BY rowid DESC"

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        # Total count query
        count_sql = f"SELECT COUNT(*) as cnt FROM vault_fts {where_sql}"
        cur.execute(count_sql, params)
        total_count = cur.fetchone()["cnt"]

        # Fetch page of results
        select_sql = f"""
            SELECT post_id, platform, target, author, caption, posted_at, entities_extracted,
                   snippet(vault_fts, 4, '<b>', '</b>', '...', 25) as matched_snippet
            FROM vault_fts
            {where_sql}
            {order_by}
            LIMIT ? OFFSET ?
        """
        cur.execute(select_sql, params + [limit, offset])
        rows = cur.fetchall()

        results = []
        for r in rows:
            results.append({
                "post_id": r["post_id"],
                "platform": r["platform"],
                "target": r["target"],
                "author": r["author"],
                "caption": r["caption"],
                "posted_at": r["posted_at"],
                "snippet": r["matched_snippet"] if clean_query else (r["caption"][:160] + "..." if r["caption"] else ""),
                "entities": r["entities_extracted"]
            })

        return {
            "total": total_count,
            "limit": limit,
            "offset": offset,
            "results": results
        }

    def get_entity_summary(self, target: Optional[str] = None, platform: Optional[str] = None) -> List[Dict[str, Any]]:
        """Aggregates extracted OSINT entities by category with counts."""
        conn = self._get_conn()
        cur = conn.cursor()
        clauses = []
        params = []
        if target:
            clauses.append("target = ?")
            params.append(target.lower())
        if platform:
            clauses.append("platform = ?")
            params.append(platform.lower())

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"""
            SELECT entity_type, COUNT(DISTINCT normalized_value) as unique_count, COUNT(*) as occurrence_count
            FROM vault_entities
            {where_sql}
            GROUP BY entity_type
            ORDER BY unique_count DESC
        """
        cur.execute(sql, params)
        return [
            {
                "entity_type": row["entity_type"],
                "unique_count": row["unique_count"],
                "occurrence_count": row["occurrence_count"]
            }
            for row in cur.fetchall()
        ]


_global_vault_index: Optional[VaultSearchIndex] = None
_index_lock = threading.Lock()

def get_vault_index(db_dir: str = "./data") -> VaultSearchIndex:
    global _global_vault_index
    if _global_vault_index is None:
        with _index_lock:
            if _global_vault_index is None:
                _global_vault_index = VaultSearchIndex(db_dir)
    return _global_vault_index
