"""
Trinetra // FalkorDB Graph Intelligence Client.
Manages the social_sherlock property graph for link analysis,
KOL centrality, community detection, and sentiment cascade tracking.
"""
import logging
from typing import Dict, List, Any, Optional
from falkordb import FalkorDB, Graph

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config

logger = logging.getLogger("trinetra.falkordb")


class FalkorDBClient:
    """Thread-safe FalkorDB client wrapper with Cypher query helpers."""

    def __init__(self):
        self._db: Optional[FalkorDB] = None
        self._graph: Optional[Graph] = None
        self._initialized = False

    def _get_graph(self) -> Graph:
        if self._graph is None:
            self._db = FalkorDB(host=config.FALKORDB_HOST, port=config.FALKORDB_PORT)
            self._graph = self._db.select_graph(config.FALKORDB_GRAPH_NAME)
            if not self._initialized:
                self._ensure_indices()
                self._initialized = True
        return self._graph

    def _ensure_indices(self):
        for cypher in [
            "CREATE INDEX FOR (u:User) ON (u.handle)",
            "CREATE INDEX FOR (p:Post) ON (p.id)",
            "CREATE INDEX FOR (t:Topic) ON (t.name)",
        ]:
            try:
                self._graph.query(cypher)
            except Exception:
                pass  # Index already exists or graph initialized

    def upsert_user(
        self,
        handle: str,
        user_id: str = "",
        follower_count: int = 0,
        following_count: int = 0,
        is_verified: bool = False,
        platform: str = "x",
        bio: str = "",
        location: str = "",
        country: str = ""
    ) -> None:
        """Create or update a User node in FalkorDB."""
        if not handle:
            return
        clean_handle = handle.strip().lstrip("@")
        try:
            g = self._get_graph()
            g.query(
                """MERGE (u:User {handle: $handle})
                   ON CREATE SET u.user_id = $user_id, u.follower_count = $follower_count,
                                 u.following_count = $following_count, u.is_verified = $is_verified,
                                 u.platform = $platform, u.bio = $bio, u.location = $location,
                                 u.country = $country
                   ON MATCH SET  u.follower_count = $follower_count,
                                 u.following_count = $following_count, u.is_verified = $is_verified""",
                params={
                    "handle": clean_handle,
                    "user_id": str(user_id),
                    "follower_count": int(follower_count or 0),
                    "following_count": int(following_count or 0),
                    "is_verified": bool(is_verified),
                    "platform": platform,
                    "bio": bio[:300],
                    "location": location[:100],
                    "country": country[:50]
                }
            )
        except Exception as e:
            logger.debug(f"[FalkorDB] upsert_user error: {e}")

    def upsert_post(
        self,
        post_id: str,
        platform: str,
        author_handle: str,
        content: str = "",
        created_at: str = "",
        sentiment: float = 0.0,
        primary_emotion: str = "",
        likes: int = 0,
        comments: int = 0,
        shares: int = 0
    ) -> None:
        """Create or update a Post node and attach the POSTED edge from its author."""
        if not post_id:
            return
        clean_author = (author_handle or "anonymous").strip().lstrip("@")
        try:
            g = self._get_graph()
            g.query(
                """MERGE (p:Post {id: $post_id})
                   ON CREATE SET p.platform = $platform, p.content = $content,
                                 p.created_at = $created_at, p.sentiment = $sentiment,
                                 p.primary_emotion = $primary_emotion,
                                 p.likes = $likes, p.comments = $comments, p.shares = $shares
                   ON MATCH SET  p.sentiment = $sentiment, p.primary_emotion = $primary_emotion,
                                 p.likes = $likes, p.comments = $comments, p.shares = $shares""",
                params={
                    "post_id": str(post_id),
                    "platform": platform,
                    "content": (content or "")[:500],
                    "created_at": str(created_at or ""),
                    "sentiment": float(sentiment or 0.0),
                    "primary_emotion": str(primary_emotion or ""),
                    "likes": int(likes or 0),
                    "comments": int(comments or 0),
                    "shares": int(shares or 0)
                }
            )
            # Create POSTED edge
            g.query(
                """MERGE (u:User {handle: $handle})
                   WITH u
                   MATCH (p:Post {id: $post_id})
                   MERGE (u)-[:POSTED {timestamp: $created_at}]->(p)""",
                params={"handle": clean_author, "post_id": str(post_id), "created_at": str(created_at or "")}
            )
        except Exception as e:
            logger.debug(f"[FalkorDB] upsert_post error: {e}")

    def record_reply(
        self,
        replier_handle: str,
        post_id: str,
        timestamp: str = "",
        sentiment: float = 0.0
    ) -> None:
        """Record a reply interaction from a user to a post."""
        if not replier_handle or not post_id:
            return
        clean_replier = replier_handle.strip().lstrip("@")
        try:
            g = self._get_graph()
            g.query(
                """MERGE (u:User {handle: $handle})
                   WITH u
                   MATCH (p:Post {id: $post_id})
                   MERGE (u)-[:REPLIED_TO {timestamp: $ts, sentiment: $sentiment}]->(p)""",
                params={
                    "handle": clean_replier,
                    "post_id": str(post_id),
                    "ts": str(timestamp or ""),
                    "sentiment": float(sentiment or 0.0)
                }
            )
        except Exception as e:
            logger.debug(f"[FalkorDB] record_reply error: {e}")

    def tag_topic(self, post_id: str, topic_name: str) -> None:
        """Attach a topic node to a post."""
        if not post_id or not topic_name:
            return
        clean_topic = topic_name.strip()
        try:
            g = self._get_graph()
            g.query(
                """MERGE (t:Topic {name: $topic})
                   WITH t
                   MATCH (p:Post {id: $post_id})
                   MERGE (p)-[:DISCUSSES]->(t)""",
                params={"topic": clean_topic, "post_id": str(post_id)}
            )
        except Exception as e:
            logger.debug(f"[FalkorDB] tag_topic error: {e}")

    def get_graph_stats(self) -> Dict[str, int]:
        """Fetch total counts of users, posts, edges, and topics in FalkorDB."""
        try:
            g = self._get_graph()
            users = g.query("MATCH (u:User) RETURN count(u)").result_set[0][0]
            posts = g.query("MATCH (p:Post) RETURN count(p)").result_set[0][0]
            edges = g.query("MATCH ()-[r]->() RETURN count(r)").result_set[0][0]
            topics = g.query("MATCH (t:Topic) RETURN count(t)").result_set[0][0]
            return {"users": users, "posts": posts, "edges": edges, "topics": topics}
        except Exception as e:
            logger.debug(f"[FalkorDB] get_graph_stats error: {e}")
            return {"users": 0, "posts": 0, "edges": 0, "topics": 0}

    def get_all_users_with_degrees(self) -> List[Dict[str, Any]]:
        """Get all users with their in-degree and out-degree for centrality."""
        try:
            g = self._get_graph()
            result = g.query("""
                MATCH (u:User)
                OPTIONAL MATCH (u)-[out]->()
                OPTIONAL MATCH ()-[inc]->(u)
                RETURN u.handle, u.follower_count, u.is_verified,
                       count(DISTINCT out) as out_degree, count(DISTINCT inc) as in_degree
                ORDER BY out_degree + in_degree DESC
                LIMIT 200
            """)
            return [
                {
                    "handle": r[0],
                    "follower_count": r[1] or 0,
                    "is_verified": r[2] or False,
                    "out_degree": r[3],
                    "in_degree": r[4]
                }
                for r in result.result_set
            ]
        except Exception as e:
            logger.debug(f"[FalkorDB] get_all_users_with_degrees error: {e}")
            return []

    def get_interaction_edges(self) -> List[Dict[str, Any]]:
        """Get all edges for NetworkX graph construction."""
        try:
            g = self._get_graph()
            result = g.query("""
                MATCH (a)-[r]->(b)
                WHERE (a:User OR a:Post) AND (b:User OR b:Post)
                RETURN labels(a)[0], a.handle, a.id, type(r), labels(b)[0], b.handle, b.id
                LIMIT 5000
            """)
            edges = []
            for row in result.result_set:
                src = row[1] or row[2] or "unknown"
                tgt = row[5] or row[6] or "unknown"
                edges.append({
                    "source": str(src),
                    "target": str(tgt),
                    "relation": str(row[3]),
                    "source_type": str(row[0]),
                    "target_type": str(row[4])
                })
            return edges
        except Exception as e:
            logger.debug(f"[FalkorDB] get_interaction_edges error: {e}")
            return []

    def get_cascade_trail(self, topic_name: str) -> List[Dict[str, Any]]:
        """Trace information spread for a topic chronologically."""
        try:
            g = self._get_graph()
            result = g.query("""
                MATCH (t:Topic {name: $topic})<-[:DISCUSSES]-(p:Post)<-[posted:POSTED]-(u:User)
                OPTIONAL MATCH (replier:User)-[reply:REPLIED_TO]->(p)
                RETURN u.handle as seed, p.id as post_id, p.created_at as post_time,
                       p.sentiment as post_sentiment, p.primary_emotion as post_emotion,
                       collect(DISTINCT {handle: replier.handle, sentiment: reply.sentiment,
                                         timestamp: reply.timestamp}) as replies
                ORDER BY p.created_at
                LIMIT 100
            """, params={"topic": topic_name})
            return [
                {
                    "seed_user": r[0],
                    "post_id": r[1],
                    "post_time": r[2],
                    "sentiment": r[3],
                    "emotion": r[4],
                    "replies": r[5]
                }
                for r in result.result_set
            ]
        except Exception as e:
            logger.debug(f"[FalkorDB] get_cascade_trail error: {e}")
            return []


# Singleton
falkordb_client = FalkorDBClient()
