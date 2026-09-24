"""
Trinetra // Way 1: Search-Driven Real-Time Trend & Sub-Topic Analyzer.
When an operator searches a keyword (or clicks any trend in the Vault),
this analyzer:
  1. Computes dense semantic relevance across all active macro-trend clusters
  2. Isolates raw posts and executes sub-topic micro-clustering (tighter tau = 0.82)
  3. Synthesizes micro-narratives, key sub-catalysts, and distinct facets
  4. Builds a chronological narrative trajectory timeline
  5. Measures sentiment divergence / drift across time buckets
"""
import asyncio
import logging
import math
import re
from collections import Counter
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Tuple

import numpy as np

from app.services.analysis.trend_store import global_trend_store
from app.services.analysis.semantic_trend_engine import (
    global_semantic_engine,
    STOP_WORDS,
    POSITIVE_WORDS,
    NEGATIVE_WORDS,
)

logger = logging.getLogger("trinetra.search_trend")
logger.setLevel(logging.INFO)


class SearchTrendAnalyzer:
    """
    On-demand keyword trend analyzer.
    Answers:
      - How does this keyword fit into current real-time trending discussions?
      - What are the distinct sub-topics and emerging debates within this topic?
      - What is the chronological progression from genesis to current momentum?
      - Is the public sentiment shifting or polarizing?
    """

    SUB_CLUSTER_COSINE_THRESHOLD = 0.80  # Tighter threshold for sub-narratives
    MACRO_MATCH_THRESHOLD = 0.45         # Minimum similarity to associate with macro-trend

    async def analyze_keyword(self, keyword: str, limit: int = 40) -> Dict[str, Any]:
        """
        Deep semantic analysis of a search keyword against real-time signals.
        """
        if not keyword or not keyword.strip():
            return {"error": "Empty keyword provided", "keyword": ""}

        kw = keyword.strip()
        logger.info(f"[SearchTrend] Analyzing keyword: '{kw}'")

        # 1. Embed query keyword
        kw_emb = global_semantic_engine.embed_single(kw)

        # 2. Match against active macro clusters in PostgreSQL
        active_clusters = await global_trend_store.get_all_active_centroids(min_weight=0.2)
        matched_macro_trends = []

        for c in active_clusters:
            centroid = c["centroid_vector"]
            # Cosine similarity
            sim = float(np.dot(kw_emb, centroid))
            if sim >= self.MACRO_MATCH_THRESHOLD or kw.lower() in c["canonical_name"].lower():
                matched_macro_trends.append({
                    "trend_id": c["id"],
                    "canonical_name": c["canonical_name"],
                    "similarity_score": round(max(0.0, min(1.0, sim)), 3),
                    "trajectory": c["trajectory"],
                    "virality_score": c["virality_score"],
                    "mention_count": c["raw_mention_count"],
                    "first_detected_at": c["first_detected_at"].isoformat() if c["first_detected_at"] else None,
                    "latest_activity_at": c["latest_activity_at"].isoformat() if c["latest_activity_at"] else None,
                    "platforms": c["platforms"],
                })

        # Sort matching macro trends by similarity * virality
        matched_macro_trends.sort(key=lambda x: (x["similarity_score"] * 0.6) + ((x["virality_score"] / 100.0) * 0.4), reverse=True)

        # 3. Collect mentions related to matched trends
        all_related_posts: List[Dict[str, Any]] = []
        for mt in matched_macro_trends[:5]:
            mentions = await global_trend_store.get_recent_mentions_for_trend(mt["trend_id"], limit=limit)
            all_related_posts.extend(mentions)

        # Fallback: if no direct cluster match, retrieve active trends snapshot
        if not matched_macro_trends:
            cached = await global_semantic_engine.get_cached_trends()
            for t in cached.get("trends", [])[:8]:
                t_emb = global_semantic_engine.embed_single(t["topic_name"])
                sim = float(np.dot(kw_emb, t_emb))
                if sim >= 0.35:
                    matched_macro_trends.append({
                        "trend_id": t["trend_id"],
                        "canonical_name": t["topic_name"],
                        "similarity_score": round(sim, 3),
                        "trajectory": t["trajectory"],
                        "virality_score": t["virality_score"],
                        "mention_count": t["mention_count"],
                        "platforms": t["platforms"],
                    })

        # 4. Perform Sub-Topic Micro-Clustering on Collected Posts
        sub_topics = self._cluster_sub_topics(all_related_posts)

        # 5. Build Chronological Milestone Timeline
        timeline = self._build_chronological_timeline(all_related_posts, matched_macro_trends)

        # 6. Compute Sentiment Volatility & Drift Trajectory
        sentiment_traj = self._compute_sentiment_drift(all_related_posts)

        # 7. Identify Catalysts & Key Emerging Questions
        catalysts = self._extract_catalysts_and_entities(all_related_posts, kw)

        return {
            "keyword": kw,
            "status": "active" if matched_macro_trends else "emerging_signal",
            "relevance_rank": "HIGH" if (matched_macro_trends and matched_macro_trends[0]["similarity_score"] > 0.65) else "MODERATE",
            "matched_macro_trends": matched_macro_trends[:6],
            "sub_topics": sub_topics,
            "chronological_timeline": timeline,
            "sentiment_trajectory": sentiment_traj,
            "catalysts_and_entities": catalysts,
            "total_correlated_posts": len(all_related_posts),
        }

    def _cluster_sub_topics(self, posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Group posts into fine-grained sub-narratives at tighter cosine threshold (0.80).
        """
        if not posts:
            return []

        # Deduplicate texts
        unique_posts = []
        seen = set()
        for p in posts:
            title = p.get("post_title", "").strip()
            if title and title not in seen:
                seen.add(title)
                unique_posts.append(p)

        if not unique_posts:
            return []

        # Embed titles
        titles = [p["post_title"] for p in unique_posts]
        embeddings = global_semantic_engine.embed_texts(titles)

        # Online sub-clustering
        sub_clusters: List[Dict[str, Any]] = []

        for idx, p in enumerate(unique_posts):
            emb = embeddings[idx]
            best_sc = None
            best_sim = -1.0

            for sc in sub_clusters:
                sim = float(np.dot(emb, sc["centroid"]))
                if sim > best_sim:
                    best_sim = sim
                    best_sc = sc

            if best_sim >= self.SUB_CLUSTER_COSINE_THRESHOLD and best_sc is not None:
                best_sc["posts"].append(p)
                # Update centroid
                new_c = 0.85 * best_sc["centroid"] + 0.15 * emb
                best_sc["centroid"] = new_c / (np.linalg.norm(new_c) or 1.0)
            else:
                sub_clusters.append({
                    "centroid": emb.copy(),
                    "posts": [p],
                })

        # Process and label sub-topics
        results = []
        for sc in sub_clusters:
            sc_posts = sc["posts"]
            count = len(sc_posts)

            # Extract distinctive terms
            words = []
            for p in sc_posts:
                tokens = re.findall(r"\b[a-zA-Z0-9_-]{3,20}\b", p.get("post_title", "").lower())
                words.extend([t for t in tokens if t not in STOP_WORDS])
            top_words = [w.capitalize() for w, _ in Counter(words).most_common(4)]

            # Title representative
            best_title = max(sc_posts, key=lambda x: len(x.get("post_title", "")))["post_title"]
            clean_title = best_title.split(" - ")[0].split(" | ")[0].strip()

            # Sentiment within sub-topic
            sentiments = [float(p.get("sentiment", 0.0)) for p in sc_posts]
            avg_sent = round(sum(sentiments) / max(1, len(sentiments)), 2)

            results.append({
                "sub_topic_title": clean_title[:70] or " ".join(top_words[:3]),
                "post_count": count,
                "key_terms": top_words[:5],
                "avg_sentiment": avg_sent,
                "sample_urls": [p.get("post_url", "") for p in sc_posts if p.get("post_url")][:2],
            })

        # Sort by post count
        results.sort(key=lambda x: x["post_count"], reverse=True)
        return results[:5]

    def _build_chronological_timeline(
        self,
        posts: List[Dict[str, Any]],
        macro_trends: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Build milestone chronological progression from oldest recorded signal to latest discussion.
        """
        timeline = []
        now = datetime.now(timezone.utc)

        if not posts and macro_trends:
            top_m = macro_trends[0]
            timeline.append({
                "phase": "GENESIS",
                "timestamp": top_m.get("first_detected_at", now.isoformat()),
                "milestone": f"First detected as trending topic across {', '.join(top_m.get('platforms', ['social networks']))}.",
            })
            timeline.append({
                "phase": "MOMENTUM_SURGE",
                "timestamp": now.isoformat(),
                "milestone": f"Current status: {top_m.get('trajectory', 'ACTIVE')} with Virality Score {top_m.get('virality_score', 50)}/100.",
            })
            return timeline

        # Sort posts by captured_at ascending
        sorted_posts = sorted(
            posts,
            key=lambda x: x.get("captured_at") or now
        )

        if sorted_posts:
            oldest = sorted_posts[0]
            newest = sorted_posts[-1]

            # 1. Genesis Point
            timeline.append({
                "phase": "GENESIS",
                "timestamp": oldest.get("captured_at").isoformat() if hasattr(oldest.get("captured_at"), "isoformat") else str(oldest.get("captured_at")),
                "milestone": f"Origin signal captured on {oldest.get('platform', 'network').upper()} ({oldest.get('source_identifier', '')}): \"{oldest.get('post_title', '')[:65]}...\"",
                "url": oldest.get("post_url", "")
            })

            # 2. Acceleration Inflection (Middle post with highest engagement)
            middle_posts = sorted_posts[1:-1]
            if middle_posts:
                peak_post = max(middle_posts, key=lambda x: x.get("engagement_points", 0))
                timeline.append({
                    "phase": "ACCELERATION",
                    "timestamp": peak_post.get("captured_at").isoformat() if hasattr(peak_post.get("captured_at"), "isoformat") else str(peak_post.get("captured_at")),
                    "milestone": f"Discussion momentum spiked ({peak_post.get('engagement_points', 50)} engagement points) via {peak_post.get('platform', '').upper()}.",
                    "url": peak_post.get("post_url", "")
                })

            # 3. Latest State
            timeline.append({
                "phase": "CURRENT_DISCOURSE",
                "timestamp": newest.get("captured_at").isoformat() if hasattr(newest.get("captured_at"), "isoformat") else str(newest.get("captured_at")),
                "milestone": f"Latest post intercepted: \"{newest.get('post_title', '')[:65]}...\"",
                "url": newest.get("post_url", "")
            })

        return timeline

    def _compute_sentiment_drift(self, posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Measure if sentiment is shifting from positive to negative or polarizing."""
        if not posts:
            return {
                "initial_sentiment": 0.0,
                "current_sentiment": 0.0,
                "drift_direction": "STABLE",
                "controversy_level": "LOW",
            }

        sentiments = [float(p.get("sentiment", 0.0)) for p in posts]
        if len(sentiments) == 1:
            return {
                "initial_sentiment": sentiments[0],
                "current_sentiment": sentiments[0],
                "drift_direction": "STABLE",
                "controversy_level": "LOW",
            }

        half = len(sentiments) // 2
        initial_avg = round(float(np.mean(sentiments[:half])), 2)
        current_avg = round(float(np.mean(sentiments[half:])), 2)
        variance = float(np.var(sentiments))

        delta = current_avg - initial_avg
        if delta > 0.15:
            drift = "TURNING_POSITIVE / BULLISH"
        elif delta < -0.15:
            drift = "TURNING_CRITICAL / SKEPTICAL"
        else:
            drift = "CONSISTENT / STABLE"

        controversy = "HIGH (Polarized Debate)" if variance > 0.25 else "LOW (Broad Consensus)"

        return {
            "initial_sentiment": initial_avg,
            "current_sentiment": current_avg,
            "sentiment_delta": round(delta, 2),
            "drift_direction": drift,
            "controversy_level": controversy,
        }

    def _extract_catalysts_and_entities(self, posts: List[Dict[str, Any]], keyword: str) -> List[str]:
        """Extract viral entities, hashtags, and catalyst keywords associated with this topic."""
        text = " ".join([f"{p.get('post_title', '')} {p.get('source_identifier', '')}" for p in posts])
        kw_clean = keyword.lower().strip()

        # Named entities (Title Case multi-word)
        entities = re.findall(r"\b[A-Z][a-zA-Z0-9_-]+(?:\s+[A-Z][a-zA-Z0-9_-]+){1,2}\b", text)
        # Prominent hashtags
        hashtags = re.findall(r"#([a-zA-Z0-9_]{3,25})", text)

        all_candidates = [f"#{h}" for h in hashtags] + [e for e in entities if e.lower() != kw_clean and len(e) > 3]
        counts = Counter(all_candidates).most_common(8)
        return [item for item, _ in counts]


# Global Singleton Search Trend Analyzer
global_search_trend_analyzer = SearchTrendAnalyzer()
