"""
Trinetra // Production-Grade Semantic Real-Time Trend & Topic Detection Engine.
Replaces naive regex-based keyword extraction with:
  1. Dense vector embeddings (all-MiniLM-L6-v2, 384-dim)
  2. Online streaming centroid clustering (Cosine similarity >= 0.76, EWMA beta=0.92)
  3. Class-Based TF-IDF (c-TF-IDF) & Entity Canonical Topic Naming
  4. Statistical Burst Detection (Rolling 24h Z-scores)
  5. Velocity (dN/dt) & Acceleration (d2N/dt2) Trajectory State Machine
  6. Sentiment Polarity & Controversy Index (Variance)
  7. PostgreSQL Intelligence Vault Persistence with asyncpg
"""
import asyncio
import hashlib
import logging
import math
import re
from collections import Counter
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Tuple, Set

import numpy as np
from sentence_transformers import SentenceTransformer

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))
import config

from app.services.analysis.trend_ingestion import fetch_all_sources, RawSignal
from app.services.analysis.trend_store import global_trend_store

logger = logging.getLogger("trinetra.semantic_trends")
logger.setLevel(logging.INFO)

# Stop words to exclude from c-TF-IDF candidate vocabulary
STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "with",
    "by", "about", "against", "between", "into", "through", "during", "before",
    "after", "above", "below", "from", "up", "down", "of", "off", "over", "under",
    "again", "further", "then", "once", "here", "there", "when", "where", "why",
    "how", "all", "any", "both", "each", "few", "more", "most", "other", "some",
    "such", "no", "nor", "not", "only", "own", "same", "so", "than", "too", "very",
    "can", "will", "just", "don", "should", "now", "says", "said", "new", "post",
    "reddit", "year", "years", "day", "days", "time", "week", "first", "also", "out",
    "like", "get", "got", "one", "two", "people", "would", "could", "what", "which",
    "this", "that", "these", "those", "have", "has", "had", "having", "been", "being",
    "were", "was", "are", "is", "its", "it's", "they", "their", "them", "we", "our",
    "you", "your", "who", "whom", "whose", "his", "her", "hers", "my", "mine", "me",
    "http", "https", "com", "www", "via", "amp", "news", "today", "update", "breaking"
}

# ── Minimal Pre-Groq Noise Gate ────────────────────────────────────────────
# Only the most obvious broadcast filler that shouldn't even waste a Groq call.
# Real noise detection is handled by Groq's is_noise field in the synthesis step.
_OBVIOUS_NOISE = {
    "now", "live", "breaking", "update", "alert", "watch", "latest",
    "trending topic", "candidate discussion", "emerging discussion",
}

def _is_junk_topic(name: str) -> bool:
    """Minimal pre-filter: catches only ultra-obvious noise before Groq synthesis."""
    if not name:
        return True
    clean = name.strip().lower()
    clean = re.sub(r'^[#@\s]+', '', clean)
    # Too short to be meaningful (e.g. "NOW", "LIVE", "OK")
    if len(clean) < 4:
        return True
    # Exact match against the tiny obvious noise set
    if clean in _OBVIOUS_NOISE:
        return True
    return False


POSITIVE_WORDS = {
    "breakthrough", "innovative", "surge", "gain", "soar", "record", "success", "optimism",
    "bullish", "upgrade", "approved", "victory", "triumph", "promising", "growth", "boom",
    "mastery", "milestone", "revolutionary", "genius", "dominant", "thrive", "win", "excel",
    "outperform", "unlocked", "advance", "efficient", "powerful"
}

NEGATIVE_WORDS = {
    "crash", "scam", "breach", "hack", "crisis", "outage", "collapse", "fraud", "panic",
    "bearish", "plunge", "down", "warning", "risk", "threat", "investigation", "lawsuit",
    "controversy", "banned", "illegal", "exploit", "vulnerability", "fatal", "fail", "dump",
    "accused", "shutdown", "decline", "corrupt", "violation"
}


class SemanticTrendEngine:
    """
    High-accuracy real-time trend intelligence engine.
    Processes live streaming signals across platforms into distinct semantic micro-narratives,
    calculates statistical bursts, projects chronological trajectories, and maintains
    PostgreSQL persistence.
    """

    # Mathematical Hyperparameters
    COSINE_THRESHOLD = 0.76       # tau: Minimum cosine similarity for cluster assignment
    EWMA_BETA = 0.92              # beta: Centroid momentum update weight
    DECAY_HALFLIFE_HOURS = 12.0   # T_1/2: Half-life for temporal activity decay
    BURST_Z_THRESHOLD = 3.0       # Z >= 3.0 -> 99.7% statistical burst anomaly
    EMERGING_Z_THRESHOLD = 2.0    # Z >= 2.0 -> Emerging discussion signal
    MIN_DOCS_FOR_TREND = 2        # Minimum mentions to promote from Candidate

    def __init__(self):
        self._model: Optional[SentenceTransformer] = None
        self._lock = asyncio.Lock()
        self._last_sweep: Optional[datetime] = None
        self._current_trends: List[Dict[str, Any]] = []
        self._master_trends: List[Dict[str, Any]] = []

    def _get_embedding_model(self) -> SentenceTransformer:
        """Lazy load SentenceTransformer embedding model."""
        if self._model is None:
            logger.info(f"[SemanticEngine] Loading embedding model '{config.EMBEDDING_MODEL}'...")
            self._model = SentenceTransformer(config.EMBEDDING_MODEL)
            logger.info("[SemanticEngine] Embedding model loaded successfully.")
        return self._model

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """
        Embed list of text strings into normalized 384-dimensional dense vectors.
        Normalized vectors guarantee dot product == cosine similarity.
        """
        if not texts:
            return np.empty((0, config.EMBEDDING_DIMENSION), dtype=np.float32)

        try:
            model = self._get_embedding_model()
            embeddings = model.encode(texts, batch_size=64, show_progress_bar=False, normalize_embeddings=True)
            return np.array(embeddings, dtype=np.float32)
        except Exception as e:
            logger.warning(f"[SemanticEngine] Transformer embedding failed, using hash fallback: {e}")
            dim = config.EMBEDDING_DIMENSION
            out = np.zeros((len(texts), dim), dtype=np.float32)
            for i, text in enumerate(texts):
                words = text.lower().split()
                vec = np.zeros(dim, dtype=np.float32)
                for w in words[:150]:
                    h = int(hashlib.md5(w.encode()).hexdigest(), 16)
                    idx = h % dim
                    val = ((h >> 8) % 1000) / 1000.0 - 0.5
                    vec[idx] += val
                norm = np.linalg.norm(vec) or 1.0
                out[i] = vec / norm
            return out

    def embed_single(self, text: str) -> np.ndarray:
        """Embed single text string into normalized 1D vector."""
        res = self.embed_texts([text])
        return res[0]

    @staticmethod
    def _compute_sentiment_and_controversy(texts: List[str]) -> Tuple[float, float]:
        """
        Compute mean sentiment polarity (-1.0 to +1.0) and controversy index (variance).
        A high variance (e.g. bimodal praise vs outrage) indicates high controversy.
        """
        if not texts:
            return 0.0, 0.0

        scores = []
        for text in texts:
            words = re.findall(r"\b[a-z]{3,15}\b", text.lower())
            if not words:
                scores.append(0.0)
                continue
            pos = sum(1 for w in words if w in POSITIVE_WORDS)
            neg = sum(1 for w in words if w in NEGATIVE_WORDS)
            diff = pos - neg
            if diff == 0:
                scores.append(0.0)
            else:
                total = pos + neg
                scores.append(diff / max(total, 1))

        scores_arr = np.array(scores, dtype=np.float32)
        mean_sentiment = float(np.mean(scores_arr))
        # Variance of individual post sentiments represents community controversy
        controversy = float(np.var(scores_arr))
        # Scale controversy to [0.0, 1.0] range
        controversy_index = min(1.0, controversy * 2.5)

        return round(mean_sentiment, 2), round(controversy_index, 2)

    @staticmethod
    def _extract_ctfidf_topic_name(docs: List[Dict[str, Any]], all_cluster_tokens: List[List[str]]) -> str:
        """
        Derive canonical topic name using Class-Based TF-IDF (c-TF-IDF).
        Isolates keywords uniquely representative of this cluster while penalizing
        common conversational filler.
        """
        cluster_words = []
        for doc in docs:
            # Tokenize title + text
            raw = f"{doc.get('title', '')} {doc.get('text', '')}".lower()
            tokens = re.findall(r"\b[a-z0-9_-]{3,25}\b", raw)
            cluster_words.extend([t for t in tokens if t not in STOP_WORDS and not t.isdigit()])

        if not cluster_words:
            # Fallback to first non-empty title
            for d in docs:
                if d.get("title"):
                    return d["title"][:60].strip()
            return "Trending Topic"

        # 1. Cluster Term Frequency tf(t, c)
        tf = Counter(cluster_words)
        total_cluster_words = len(cluster_words)

        # 2. Global Document Frequency across all clusters f_t
        total_clusters = len(all_cluster_tokens) or 1
        global_word_freq = Counter()
        for c_tokens in all_cluster_tokens:
            global_word_freq.update(set(c_tokens))

        avg_words_per_cluster = max(20, sum(len(c) for c in all_cluster_tokens) / max(1, total_clusters))

        # 3. Calculate c-TF-IDF: W(t, c) = tf(t, c) * ln(1 + A / f_t)
        scored_words = {}
        for word, count in tf.items():
            f_t = global_word_freq.get(word, 1)
            score = (count / total_cluster_words) * math.log(1.0 + (avg_words_per_cluster / f_t))
            scored_words[word] = score

        # Top 3 most distinctive keywords
        top_terms = [w for w, _ in sorted(scored_words.items(), key=lambda x: x[1], reverse=True)[:4]]

        # Find best human title that contains at least one of the top terms
        best_title = ""
        best_overlap = -1
        for doc in docs:
            title = doc.get("title", "").strip()
            if not title or len(title) < 10:
                continue
            title_lower = title.lower()
            overlap = sum(1 for term in top_terms if term in title_lower)
            if overlap > best_overlap:
                best_overlap = overlap
                best_title = title

        if best_title:
            # Clean title of common forum prefixes and emoji banners
            clean_title = re.sub(r"^[🔴🚨⚡️⚠️‼️❗️✨🇷🇺🇺🇦🇮🇷🇺🇸🇮🇱\s]+", "", best_title)
            clean_title = re.sub(r"^(show hn:|ask hn:|til:|megathread:|breaking\s*news:|breaking:|psa:|urgent:|just in:|new\s*[-–—]|exclusive:|now\s*[-–—]|live\s*[-–—]|watch\s*[-–—])\s*", "", clean_title, flags=re.IGNORECASE)
            # Strip trailing news organization / site branding at the END of headlines (e.g. " - BBC News", " | Reuters")
            clean_title = re.sub(r'\s+[-–—|]\s+[A-Za-z0-9\s.]{2,30}$', '', clean_title).strip()
            if len(clean_title) >= 6:
                return clean_title[:75]

        # Fallback: find highest engagement title in cluster
        candidate_titles = [d.get("title", "").strip() for d in docs if d.get("title") and len(d.get("title", "").strip()) >= 8]
        if candidate_titles:
            clean_title = re.sub(r"^[🔴🚨⚡️⚠️‼️❗️✨🇷🇺🇺🇦🇮🇷🇺🇸🇮🇱\s]+", "", candidate_titles[0])
            clean_title = re.sub(r"^(show hn:|ask hn:|til:|megathread:|breaking\s*news:|breaking:|psa:|urgent:|just in:|new\s*[-–—]|exclusive:|now\s*[-–—]|live\s*[-–—]|watch\s*[-–—])\s*", "", clean_title, flags=re.IGNORECASE)
            # Strip trailing news organization / site branding at the END of headlines
            clean_title = re.sub(r'\s+[-–—|]\s+[A-Za-z0-9\s.]{2,30}$', '', clean_title).strip()
            if len(clean_title) >= 6:
                return clean_title[:75]

        # Otherwise synthesize from top terms if multiple
        capitalized = [t.capitalize() for t in top_terms[:3] if len(t) >= 3]
        if len(capitalized) >= 2:
            return " ".join(capitalized)
        return docs[0].get("title", "Emerging Discussion")[:70]

    @staticmethod
    def _categorize_topic(topic_name: str, sample_text: str) -> str:
        """Classify topic domain from canonical title and text context.
        Expanded to cover all content domains, not just geopolitics.
        """
        corpus = f"{topic_name} {sample_text}".lower()
        if any(w in corpus for w in ["ai", "model", "deepseek", "openai", "claude", "llm", "nvidia", "chip", "quantum", "software", "gpu", "robot", "startup", "developer", "api"]):
            return "Tech & AI"
        elif any(w in corpus for w in ["war", "strike", "military", "iran", "russia", "china", "nato", "defense", "missile", "drone", "troops", "invasion", "sanctions", "ceasefire", "unga"]):
            return "Geopolitics & Defense"
        elif any(w in corpus for w in ["election", "vote", "president", "minister", "parliament", "congress", "senate", "governor", "campaign", "poll", "bjp", "coalition"]):
            return "Politics & Governance"
        elif any(w in corpus for w in ["stocks", "crypto", "bitcoin", "fed", "inflation", "market", "rates", "nasdaq", "etf", "tariff", "rupee", "nifty", "sensex", "ipo"]):
            return "Markets & Finance"
        elif any(w in corpus for w in ["vulnerability", "hack", "cve", "breach", "exploit", "malware", "ransomware", "zero-day", "security", "phishing"]):
            return "Cyber & Intelligence"
        elif any(w in corpus for w in ["movie", "film", "actor", "actress", "celebrity", "death", "died", "star", "award", "oscar", "grammy", "album", "singer", "music", "netflix", "bollywood", "hollywood", "concert"]):
            return "Entertainment & Culture"
        elif any(w in corpus for w in ["cricket", "football", "soccer", "nba", "nfl", "match", "goal", "player", "team", "championship", "league", "ipl", "world cup", "innings", "bcci"]):
            return "Sports"
        elif any(w in corpus for w in ["earthquake", "flood", "hurricane", "wildfire", "disaster", "tsunami", "rescue", "storm", "climate"]):
            return "Disaster & Emergency"
        elif any(w in corpus for w in ["protest", "rally", "demonstration", "riot", "movement", "activist", "civil rights", "oppression"]):
            return "Civil Unrest & Protest"
        elif any(w in corpus for w in ["vaccine", "disease", "health", "who", "pandemic", "hospital", "medical", "study", "research", "discovery", "space", "nasa"]):
            return "Science & Health"
        return "Global Discourse"

    @staticmethod
    def _is_india_relevant(topic_name: str, sample_text: str, sources: List[str]) -> bool:
        """Classify if trend is specifically relevant to India discourse, events, or institutions.

        Two-tier matching:
          - STRONG keywords: A single match is enough (unambiguously Indian)
          - WEAK keywords: Need >= 2 matches (words that exist in non-Indian contexts)
          - Source matching: Only match actual Indian content producers, NOT tracker labels
        """
        # ── Source matching: only actual Indian news/content sources ──
        # We check for specific Indian content producer names, NOT tracker labels
        # like "X Trending (India)" which would match every X trend from India.
        _INDIA_CONTENT_SOURCES = {
            "ndtv", "wion", "hindustan times", "the print", "india today",
            "r/india", "r/indiasocial", "r/indiandefense", "r/cricketshitpost",
            "r/indianstreetbets", "r/indianews",
            "google trends india", "india top stories", "india national news",
        }
        src_str = " ".join(sources).lower()
        for src_id in _INDIA_CONTENT_SOURCES:
            if src_id in src_str:
                return True

        # ── Devanagari script detection (unambiguous) ──
        corpus = f"{topic_name} {sample_text}".lower()
        if re.search(r'[\u0900-\u097F]', corpus):
            return True

        tokens = set(re.findall(r'\b[a-z]{3,20}\b', corpus))

        # ── STRONG Indian keywords: 1 match is sufficient ──
        # These words are unambiguously Indian in a news/trend context
        strong_indian = {
            "india", "indian", "modi", "bjp", "kejriwal", "aap",
            "iit", "isro", "drdo", "bcci", "ipl", "neet", "upsc", "cbse",
            "nifty", "sensex", "adani", "ambani", "rupee", "rbi", "sebi",
            "bollywood", "sachin", "virat", "kohli", "dhoni", "bumrah",
            "ayodhya", "varanasi", "ladakh", "galwan", "kashmir",
            "lok", "sabha", "rajya", "agniveer", "tejas", "chandrachud",
            "delhi", "mumbai", "bengaluru", "bangalore", "chennai", "kolkata",
            "hyderabad", "noida", "gurgaon", "pune", "ahmedabad", "jaipur",
            "lucknow",
        }
        if len(tokens & strong_indian) >= 1:
            return True

        # ── WEAK Indian keywords: need >= 2 simultaneous matches ──
        # These words exist in non-Indian contexts (e.g. "court" = US Supreme Court,
        # "congress" = US Congress, "shah" = surname, "cricket" = sport globally)
        weak_indian = {
            "congress", "parliament", "shah", "gandhi", "rahul", "yogi",
            "court", "supreme", "cji", "hindu", "sanatan",
            "cricket", "rohit", "sharma", "pant", "hardik", "gill", "jaiswal", "siraj",
            "bihar", "bengal", "kerala", "tamil", "nadu", "gujarat", "maharashtra",
            "uttarakhand", "jamui", "assam", "manipur", "punjab",
            "tata", "infosys", "mamata", "stalin", "pawar",
            "salman", "bigg", "boss", "bombay", "madras", "kanpur", "kharagpur",
        }
        if len(tokens & weak_indian) >= 2:
            return True

        return False

    @staticmethod
    def _predict_peak(
        hourly_history: List[float],
        current_velocity: float,
        age_hours: float
    ) -> Dict[str, Any]:
        """
        Fit a logistic / Bass diffusion curve to predict time-to-peak and max volume.
        Uses scipy.optimize.curve_fit:
            V(t) = L / (1 + exp(-k * (t - t0)))
        """
        prediction = {
            "hours_to_peak": None,
            "predicted_max_volume": None,
            "r0_coefficient": None,
            "confidence": "low"
        }
        try:
            from scipy.optimize import curve_fit
            import numpy as np

            if len(hourly_history) >= 4:
                t = np.arange(len(hourly_history), dtype=np.float64)
                y = np.cumsum(np.array(hourly_history, dtype=np.float64))

                def logistic(t, L, k, t0):
                    return L / (1.0 + np.exp(-k * np.clip(t - t0, -50, 50)))

                L0 = max(float(y[-1]) * 2.0, 50.0)
                k0 = 0.3
                t0_0 = float(len(hourly_history))

                try:
                    popt, _ = curve_fit(
                        logistic, t, y,
                        p0=[L0, k0, t0_0],
                        maxfev=2500,
                        bounds=([1.0, 0.01, 0.0], [1e6, 5.0, 500.0])
                    )
                    L_fit, k_fit, t0_fit = popt

                    hours_to_peak = max(0.0, float(t0_fit - len(hourly_history)))
                    prediction["hours_to_peak"] = round(hours_to_peak, 1)
                    prediction["predicted_max_volume"] = int(L_fit)
                    prediction["r0_coefficient"] = round(float(k_fit), 3)

                    residuals = y - logistic(t, *popt)
                    ss_res = np.sum(residuals**2)
                    ss_tot = np.sum((y - np.mean(y))**2) or 1.0
                    r_squared = 1.0 - (ss_res / ss_tot)

                    if r_squared > 0.85:
                        prediction["confidence"] = "high"
                    elif r_squared > 0.60:
                        prediction["confidence"] = "medium"
                    else:
                        prediction["confidence"] = "low"
                except Exception:
                    pass

            if prediction["hours_to_peak"] is None and current_velocity > 0 and age_hours > 0:
                # Linear / Poisson projection fallback
                prediction["hours_to_peak"] = round(max(0.5, age_hours * 1.2), 1)
                prediction["predicted_max_volume"] = int(current_velocity * 4.0 + 10)
                prediction["r0_coefficient"] = round(min(2.5, current_velocity / 3.0), 2)
                prediction["confidence"] = "provisional"

        except Exception as e:
            logger.debug(f"[SemanticEngine] _predict_peak error: {e}")

        return prediction

    async def run_trend_detection_cycle(self) -> List[Dict[str, Any]]:
        """
        Execute full multi-platform sweep with online streaming centroid clustering,
        burst calculation, trajectory classification, and PostgreSQL persistence.
        """
        async with self._lock:
            logger.info("[SemanticEngine] Starting Production Trend Detection Cycle...")
            now = datetime.now(timezone.utc)

            # 1. Fetch raw signals across all platforms
            raw_signals: List[RawSignal] = await fetch_all_sources()
            if not raw_signals:
                logger.warning("[SemanticEngine] No raw signals retrieved from ingestion fleet.")
                return await global_trend_store.get_active_trends(30)

            logger.info(f"[SemanticEngine] Ingested {len(raw_signals)} live signals. Generating embeddings...")

            # 2. Batch embed signal texts with SentenceTransformer
            texts = [s.text for s in raw_signals]
            signal_embeddings = self.embed_texts(texts)

            # 3. Load active clusters from PostgreSQL for Online Streaming Assignment (last 24h active horizon)
            active_clusters = await global_trend_store.get_all_active_centroids(min_weight=0.3, max_age_hours=24)
            logger.info(f"[SemanticEngine] Loaded {len(active_clusters)} active clusters from PostgreSQL.")

            # In-memory working clusters for current cycle
            working_clusters: Dict[str, Dict[str, Any]] = {}
            for ac in active_clusters:
                working_clusters[ac["id"]] = {
                    "id": ac["id"],
                    "canonical_name": ac["canonical_name"],
                    "centroid_vector": ac["centroid_vector"],
                    "decayed_weight": ac["decayed_weight"],
                    "raw_mention_count": ac["raw_mention_count"],
                    "first_detected_at": ac["first_detected_at"],
                    "latest_activity_at": ac["latest_activity_at"],
                    "platforms": set(ac["platforms"]),
                    "docs": [],               # New documents assigned in this cycle
                    "sentiments": [],
                    "sample_titles": [],
                    "primary_urls": [],
                    "trajectory": ac["trajectory"],
                    "is_new": False,
                }

            # 4. Online Streaming Centroid Assignment
            for idx, signal in enumerate(raw_signals):
                emb = signal_embeddings[idx]
                best_cluster_id = None
                best_sim = -1.0

                # Compute cosine similarity with each active cluster centroid
                for c_id, c_data in working_clusters.items():
                    centroid = c_data["centroid_vector"]
                    # Since both vectors are normalized, dot product == cosine similarity
                    sim = float(np.dot(emb, centroid))
                    if sim > best_sim:
                        best_sim = sim
                        best_cluster_id = c_id

                doc_record = {
                    "platform": signal.platform,
                    "source_identifier": signal.source,
                    "title": signal.title,
                    "text": signal.text,
                    "url": signal.url,
                    "timestamp": signal.timestamp,
                    "author": signal.author,
                    "engagement": signal.engagement,
                }

                if best_sim >= self.COSINE_THRESHOLD and best_cluster_id:
                    # Match found! Assign to existing cluster and update centroid via EWMA
                    cluster = working_clusters[best_cluster_id]
                    cluster["docs"].append(doc_record)
                    cluster["platforms"].add(signal.platform)
                    cluster["raw_mention_count"] += 1
                    cluster["decayed_weight"] += 1.0
                    cluster["latest_activity_at"] = max(cluster["latest_activity_at"], signal.timestamp)

                    # Centroid EWMA Update: C = beta * C + (1 - beta) * e(x)
                    updated_c = (self.EWMA_BETA * cluster["centroid_vector"]) + ((1.0 - self.EWMA_BETA) * emb)
                    norm = np.linalg.norm(updated_c) or 1.0
                    cluster["centroid_vector"] = (updated_c / norm).astype(np.float32)

                    if len(cluster["sample_titles"]) < 4 and signal.title:
                        cluster["sample_titles"].append(signal.title)
                    if len(cluster["primary_urls"]) < 3 and signal.url:
                        cluster["primary_urls"].append(signal.url)
                else:
                    # No match above threshold: instantiate candidate new cluster
                    seed_text = signal.title or signal.text[:60]
                    new_id = f"trd_{hashlib.md5(seed_text.encode()).hexdigest()[:10]}"
                    working_clusters[new_id] = {
                        "id": new_id,
                        "canonical_name": signal.title[:65] or "Candidate Discussion",
                        "centroid_vector": emb.copy(),
                        "decayed_weight": 1.0,
                        "raw_mention_count": 1,
                        "first_detected_at": signal.timestamp,
                        "latest_activity_at": signal.timestamp,
                        "platforms": {signal.platform},
                        "docs": [doc_record],
                        "sentiments": [],
                        "sample_titles": [signal.title] if signal.title else [],
                        "primary_urls": [signal.url] if signal.url else [],
                        "trajectory": "CANDIDATE",
                        "is_new": True,
                    }

            # 5. Extract Cluster Tokens for c-TF-IDF
            all_cluster_tokens = []
            for c_id, c_data in working_clusters.items():
                c_words = []
                for d in c_data["docs"]:
                    tokens = re.findall(r"\b[a-z0-9_-]{3,25}\b", f"{d.get('title','')} {d.get('text','')}".lower())
                    c_words.extend([t for t in tokens if t not in STOP_WORDS and not t.isdigit()])
                all_cluster_tokens.append(c_words)

            # 6. Statistical Burst Mathematics & Trajectory Prediction
            processed_trends: List[Dict[str, Any]] = []
            mentions_to_insert: List[Dict[str, Any]] = []

            for c_id, c_data in working_clusters.items():
                doc_count = len(c_data["docs"])
                total_mentions = c_data["raw_mention_count"]

                # Filter out single isolated low-signal chatter
                total_engagement = sum(d.get("engagement", 0) for d in c_data["docs"])
                has_high_value_source = any(d.get("platform") in ("google_trends", "press", "youtube", "telegram", "x", "reddit") and d.get("engagement", 0) >= 120 for d in c_data["docs"])
                if total_mentions < self.MIN_DOCS_FOR_TREND and total_engagement < 70 and not has_high_value_source and c_data["decayed_weight"] < 1.5:
                    continue

                # A. Refine canonical topic name using c-TF-IDF if docs exist
                if c_data["docs"]:
                    c_data["canonical_name"] = self._extract_ctfidf_topic_name(c_data["docs"], all_cluster_tokens)

                # A2. Skip clusters whose canonical name is noise/junk
                if _is_junk_topic(c_data["canonical_name"]):
                    logger.debug("[SemanticEngine] Skipping junk topic: %s", c_data["canonical_name"])
                    continue

                # B. Compute sentiment polarity and controversy index
                all_texts = [d["text"] for d in c_data["docs"]]
                sentiment_score, controversy_index = self._compute_sentiment_and_controversy(all_texts)

                # C. Chronological Age & Derivatives
                first_ts = c_data["first_detected_at"]
                if first_ts.tzinfo is None:
                    first_ts = first_ts.replace(tzinfo=timezone.utc)
                age_hours = max(0.05, (now - first_ts).total_seconds() / 3600.0)

                latest_ts = c_data["latest_activity_at"]
                if latest_ts.tzinfo is None:
                    latest_ts = latest_ts.replace(tzinfo=timezone.utc)
                hours_inactive = max(0.0, (now - latest_ts).total_seconds() / 3600.0)

                # Recent activity in last 2 hours
                recent_mentions = sum(
                    1 for d in c_data["docs"]
                    if (now - (d["timestamp"].replace(tzinfo=timezone.utc) if d["timestamp"].tzinfo is None else d["timestamp"])).total_seconds() <= 7200
                )
                recent_ratio = recent_mentions / max(1, doc_count)

                # Real-time velocity: zero only if no new docs in this cycle and inactive > 3 hours
                if doc_count == 0 and (hours_inactive > 3.0 or recent_mentions == 0):
                    velocity_per_hour = 0.0
                    acceleration_factor = 0.0
                else:
                    effective_recent = max(recent_mentions, doc_count)
                    recent_vel = effective_recent / 2.0
                    tau_window = 0.5
                    effective_time = age_hours + tau_window
                    lifetime_vel = total_mentions / effective_time
                    velocity_per_hour = round(max(0.5, recent_vel, 0.4 * lifetime_vel + 0.6 * recent_vel), 1)
                    effective_ratio = effective_recent / max(1, doc_count)
                    acceleration_factor = round(max(1.0, effective_ratio * (1.0 + math.log10(total_mentions + 1))), 2)

                # D. Statistical Z-Score Burst Anomaly Calculation
                hourly_history = await global_trend_store.get_hourly_baseline(c_id, hours=24)
                if hourly_history and len(hourly_history) >= 2:
                    h_arr = np.array(hourly_history, dtype=np.float32)
                    mu = float(np.mean(h_arr))
                    sigma = float(np.std(h_arr)) + 0.5
                    burst_z = (recent_mentions - mu) / sigma
                else:
                    # Poisson arrival assumption (mu=0.5, sigma=0.71)
                    burst_z = (velocity_per_hour - 0.5) / 1.21 if velocity_per_hour > 0 else 0.0
                burst_z_score = max(0.0, round(burst_z, 2))

                # E. Platform Diversity & Virality Ranking Score (0 - 100)
                plat_count = len(c_data["platforms"])

                # Volume: logarithmic scaling
                vol_pts = min(20.0, 10.0 * math.log10(total_mentions + 1))

                # Velocity: meaningful only when > 0.5/hr
                vel_pts = min(15.0, 7.5 * min(2.0, velocity_per_hour / 3.0))

                # Acceleration: rewards actual pick-up
                acc_pts = min(10.0, 5.0 * min(2.0, acceleration_factor))

                # Burst Z-score: statistical anomaly signal
                z_pts = min(10.0, 2.5 * min(4.0, burst_z_score))

                # Platform diversity: bonus for cross-platform validation
                plat_pts = min(25.0, (plat_count - 1) * 10.0)

                # Engagement
                avg_engagement = total_engagement / max(1, total_mentions)
                eng_pts = min(10.0, 3.0 * math.log10(max(1, avg_engagement)))

                # Title quality bonus
                title_len = len(c_data["canonical_name"])
                quality_bonus = 4.0 if title_len >= 25 else (2.0 if title_len >= 15 else 0.0)

                raw_score = vol_pts + vel_pts + acc_pts + z_pts + plat_pts + eng_pts + quality_bonus

                # Inactivity decay: sharply decay virality score if inactive > 3 hours
                if hours_inactive > 3.0:
                    inactivity_decay = math.exp(-0.25 * (hours_inactive - 3.0))
                    raw_score = raw_score * inactivity_decay

                virality_score = min(99, max(20, int(raw_score)))

                # F. Trajectory State Machine
                if hours_inactive > 4.0 or velocity_per_hour == 0.0:
                    trajectory = "SUBSIDING"
                    trajectory_desc = f"Discussion cooling down. No new signals in last {int(hours_inactive)}h."
                elif virality_score >= 70 and plat_count >= 2 and velocity_per_hour >= 1.0:
                    trajectory = "VIRAL_SURGE"
                    trajectory_desc = "Exponential multi-platform breakout. Peak transmission velocity across forums."
                elif age_hours <= 4.0 and (burst_z_score >= self.EMERGING_Z_THRESHOLD or virality_score >= 40) and acceleration_factor >= 1.0:
                    trajectory = "EMERGING"
                    trajectory_desc = "Early breakout detected: rapid acceleration prior to mainstream media peak."
                elif age_hours > 6.0 and acceleration_factor <= 0.9 and total_mentions >= 4:
                    trajectory = "PEAK_SATURATION"
                    trajectory_desc = "Cumulative volume high but velocity is decelerating across communities."
                elif total_mentions >= 3 and (c_data["decayed_weight"] < total_mentions * 0.4 or acceleration_factor < 0.5):
                    trajectory = "SUBSIDING"
                    trajectory_desc = "Discussion cooling down relative to genesis spike."
                elif virality_score >= 35 and velocity_per_hour > 0.0:
                    trajectory = "EMERGING"
                    trajectory_desc = "Emerging discussion gaining early traction across active feeds."
                else:
                    trajectory = "CANDIDATE"
                    trajectory_desc = "Early background signal under observation."

                # Domain categorization
                sample_text = " ".join(c_data["sample_titles"])
                category = self._categorize_topic(c_data["canonical_name"], sample_text)

                # Suggested Osam scrape target: preserve hashtags & Unicode names cleanly
                raw_topic = c_data["canonical_name"].strip()
                if raw_topic.startswith("#"):
                    clean_target = raw_topic.lstrip("#").strip()
                    suggested_target = f"#{clean_target[:50]}"
                elif raw_topic.startswith("@"):
                    clean_target = raw_topic.lstrip("@").strip()
                    suggested_target = f"@{clean_target[:50]}"
                else:
                    # General keyword / topic — keep raw text query! Do not prepend # or force underscores!
                    clean_query = re.sub(r'["\'`“”‘’«»()\[\]{}]', '', raw_topic)
                    words = clean_query.split()
                    if len(words) > 4:
                        significant = [w for w in words if w.lower() not in STOP_WORDS]
                        if len(significant) >= 2:
                            suggested_target = " ".join(significant[:4])[:50]
                        else:
                            res = words[:4]
                            while res and res[-1].lower() in STOP_WORDS:
                                res.pop()
                            suggested_target = (" ".join(res) if res else " ".join(words[:3]))[:50]
                    else:
                        suggested_target = raw_topic[:50]

                # Chronological milestones for frontend timeline
                chronology = [
                    {
                        "phase": "GENESIS",
                        "time_ago": f"{int(age_hours * 60)}m ago",
                        "description": f"Initial signal intercepted across {list(c_data['platforms'])[0].upper()} feed."
                    },
                    {
                        "phase": "ACCELERATION",
                        "time_ago": f"{max(5, int(age_hours * 30))}m ago",
                        "description": f"Velocity registered at {velocity_per_hour} posts/hr with Z-score {burst_z_score}."
                    },
                    {
                        "phase": "CURRENT_STATUS",
                        "time_ago": "Just now",
                        "description": f"State: {trajectory} (Virality Score: {virality_score}/100) across {plat_count} platform streams."
                    }
                ]

                # G. Predictive Virality & Peak Time Modeling
                peak_prediction = self._predict_peak(
                    hourly_history or [], velocity_per_hour, age_hours
                )

                is_india = self._is_india_relevant(
                    c_data["canonical_name"],
                    sample_text,
                    [d.get("source_identifier", "") for d in c_data["docs"]]
                )

                # Prepare trend object
                trend_payload = {
                    "id": c_id,
                    "canonical_name": c_data["canonical_name"],
                    "category": category,
                    "trajectory": trajectory,
                    "virality_score": virality_score,
                    "velocity_per_hour": velocity_per_hour,
                    "acceleration_factor": acceleration_factor,
                    "burst_z_score": burst_z_score,
                    "sentiment_score": sentiment_score,
                    "controversy_index": controversy_index,
                    "peak_prediction": peak_prediction,
                    "platforms": list(c_data["platforms"]),
                    "centroid_vector": c_data["centroid_vector"],
                    "raw_mention_count": total_mentions,
                    "decayed_weight": c_data["decayed_weight"],
                    "first_detected_at": first_ts,
                    "peak_at": now if trajectory in ("VIRAL_SURGE", "PEAK_SATURATION") else None,
                    "latest_activity_at": c_data["latest_activity_at"],
                    "suggested_target": suggested_target,
                    "is_india_relevant": is_india,
                    "region": "IN" if is_india else "GLOBAL",
                    "extra_metadata": {
                        "trajectory_description": trajectory_desc,
                        "chronological_milestones": chronology,
                        "sample_titles": c_data["sample_titles"][:4],
                        "primary_urls": c_data["primary_urls"][:3],
                        "peak_prediction": peak_prediction,
                        "is_india_relevant": is_india,
                        "region": "IN" if is_india else "GLOBAL",
                    }
                }

                # Persist cluster in PostgreSQL
                try:
                    await global_trend_store.upsert_cluster(trend_payload)
                    # Update hourly rollup
                    await global_trend_store.update_hourly_aggregate(
                        c_id, now, doc_count, velocity_per_hour, sentiment_score
                    )
                except Exception as e:
                    logger.error(f"[SemanticEngine] Failed to persist cluster {c_id}: {e}")

                # Queue raw mentions for time-series table
                for d in c_data["docs"]:
                    mentions_to_insert.append({
                        "trend_id": c_id,
                        "platform": d["platform"],
                        "source_identifier": d["source_identifier"],
                        "post_title": d["title"],
                        "post_url": d["url"],
                        "author_handle": d["author"],
                        "engagement_points": d["engagement"],
                        "sentiment": sentiment_score,
                        "captured_at": d["timestamp"] if d["timestamp"].tzinfo else d["timestamp"].replace(tzinfo=timezone.utc),
                    })

            # 7. Batch insert new mentions
            if mentions_to_insert:
                try:
                    await global_trend_store.insert_mentions_batch(mentions_to_insert)
                except Exception as e:
                    logger.error(f"[SemanticEngine] Error inserting mentions: {e}")

            # 8. Apply temporal exponential decay to historical clusters
            try:
                await global_trend_store.apply_exponential_decay(self.DECAY_HALFLIFE_HOURS)
            except Exception as e:
                logger.error(f"[SemanticEngine] Error applying decay: {e}")

            # 9. Refresh in-memory cached snapshot for instant API queries
            self._current_trends = await global_trend_store.get_active_trends(limit=60)
            self._last_sweep = now
            logger.info(f"[SemanticEngine] Cycle complete. Active semantic trends in Vault: {len(self._current_trends)}")

            # 10. Synthesize Master Trends using Groq LPU + Multi-Radius Agglomeration
            try:
                from app.services.analysis.master_trend_synthesizer import global_master_synthesizer
                self._master_trends = await global_master_synthesizer.synthesize(self._current_trends)
                logger.info(f"[SemanticEngine] Synthesized {len(self._master_trends)} Master Trends via Groq LPU.")
            except Exception as e:
                logger.error(f"[SemanticEngine] Master trend synthesis failed (using raw micro-trends): {e}")
                self._master_trends = self._current_trends

            return self._master_trends if self._master_trends else self._current_trends

    async def get_cached_trends(self) -> Dict[str, Any]:
        """Return instantaneous snapshot of trends from cache, with DB fallback and auto-sweep on stale data."""
        if not self._master_trends and not self._current_trends:
            # First boot: check database for recent trends within active horizon (last 24 hours)
            try:
                db_trends = await global_trend_store.get_active_trends(60, max_age_hours=24)
                if db_trends:
                    self._current_trends = db_trends
                    from app.services.analysis.master_trend_synthesizer import global_master_synthesizer
                    self._master_trends = await global_master_synthesizer.synthesize(db_trends)
                else:
                    # If no recent active trends exist, trigger immediate live sweep
                    logger.info("[SemanticEngine] No active trends within 24h horizon. Triggering immediate live sweep...")
                    await self.run_trend_detection_cycle()
            except Exception as e:
                logger.error(f"[SemanticEngine] Error fetching or synthesizing trends: {e}")

        trends_to_serve = self._master_trends if self._master_trends else self._current_trends

        return {
            "last_sweep_at": self._last_sweep.isoformat() if self._last_sweep else datetime.now(timezone.utc).isoformat(),
            "total_trends": len(trends_to_serve),
            "trends": trends_to_serve,
        }


# Global Singleton Semantic Trend Engine
global_semantic_engine = SemanticTrendEngine()
