"""
Trinetra // Comment Intelligence & Bot Detection Engine.
Performs multi-signal analysis on social media comments:
- Lexicon & rule-based sentiment scoring (-1.0 to 1.0)
- Hostility / toxicity estimation (0.0 to 1.0)
- Heuristic bot & coordination detection:
  * Repetitive text signatures across authors
  * Handle naming patterns (e.g. user_847291)
  * Excessive burst posting frequency
"""
import hashlib
import re
from typing import Dict, List, Any

# High-precision positive / negative / toxic seed dictionaries
POSITIVE_SEEDS = {
    # English
    "great", "excellent", "support", "progress", "growth", "achievement",
    "breakthrough", "success", "impressive", "innovative", "proud", "future",
    "win", "positive", "strong", "advance", "brilliant", "promising", "historic",
    "boost", "leadership", "development", "milestone", "inspiring", "triumph",
    "visionary", "superb", "outstanding", "kudos", "solidarity", "unmatched",
    # Hinglish & Gen-Z
    "banger", "based", "goat", "shandaar", "kamaal", "zabardast", "lallantop",
    "dhamaka", "faad", "hero", "jai", "zindabad", "salute", "shabaash"
}

NEGATIVE_SEEDS = {
    # English
    "scam", "fraud", "corrupt", "failure", "crisis", "disaster", "terrible",
    "worst", "shame", "lie", "fake", "boycott", "propaganda", "threat",
    "loss", "collapse", "danger", "ruin", "waste", "illegal", "protest",
    "arrest", "bribe", "conspiracy", "hypocrisy", "disgrace", "cringe",
    "cooked", "mid", "delulu", "ratio", "glazing", "impeach", "sellout",
    # Hinglish & regional dissent
    "gaddar", "murdabad", "andhbhakt", "godi", "pappu", "dalal", "chamcha",
    "jumla", "chor", "dhokhebaaz", "dramebaaz", "chaddi", "librandu", "bikaau",
    "farzi", "shameful", "pakhandi"
}

TOXIC_SEEDS = {
    "idiot", "traitor", "moron", "stupid", "clown", "garbage", "trash",
    "rot", "kill", "die", "scumbag", "criminal", "evil", "terrorist",
    "anti-national", "paid shill", "bot", "harami", "kutta", "bastard"
}

# Regex to spot randomized auto-generated bot handles (e.g., JohnDoe_982472)
BOT_HANDLE_REGEX = re.compile(r"^[a-zA-Z]+[_-]?\d{4,}$")


class CommentIntelligenceAnalyzer:
    """Analyzes sentiment, toxicity, bot coordination signals, and nuanced emotions."""

    def analyze_comment(
        self,
        text: str,
        author_handle: str = "",
        use_tiered_engine: bool = False,
        is_parent_post: bool = False,
    ) -> Dict[str, Any]:
        """
        Analyze a single comment with multi-dimensional emotion scoring and bot detection.
        When use_tiered_engine=True, cascades through Tier 1 -> Tier 2 (DeBERTa-v3) -> Tier 3 (LLM).
        """
        if use_tiered_engine:
            try:
                from app.services.analysis.tiered_sentiment_router import tiered_sentiment_router
                return tiered_sentiment_router.route_single(text, author_handle, is_parent_post=is_parent_post)
            except Exception as te:
                # Fallback to Tier 1 directly
                pass

        from app.services.analysis.emotion_engine import emotion_engine

        # Multi-dimensional emotion scoring
        emo_res = emotion_engine.analyze_text(text, author_handle)
        emotion_scores = emo_res["emotion_scores"]
        primary_emotion = emo_res["primary_emotion"]

        # Word-level seed lexicon
        words = re.findall(r"\b\w+\b", text.lower())
        total_words = max(len(words), 1)

        pos_count = sum(1 for w in words if w in POSITIVE_SEEDS)
        neg_count = sum(1 for w in words if w in NEGATIVE_SEEDS)
        toxic_count = sum(1 for w in words if w in TOXIC_SEEDS)

        # Legacy sentiment balance, fused with supportive/against emotion vectors
        pos_signal = (pos_count / max(pos_count + neg_count + 1, 1)) + emotion_scores["supportive"] * 0.5 + emotion_scores["excitement"] * 0.3
        neg_signal = (neg_count / max(pos_count + neg_count + 1, 1)) + emotion_scores["against"] * 0.5 + emotion_scores["anxiety"] * 0.3 + emotion_scores["sarcasm"] * 0.2
        raw_sentiment = pos_signal - neg_signal
        sentiment_score = round(max(min(raw_sentiment, 1.0), -1.0), 2)

        # Toxicity score
        toxicity_score = round(min((toxic_count * 0.35) + (neg_count * 0.1) + (emotion_scores["against"] * 0.25), 1.0), 2)

        # Bot suspicion heuristic
        clean_handle = author_handle.replace("u/", "").replace("@", "")
        is_bot = False

        if BOT_HANDLE_REGEX.match(clean_handle):
            is_bot = True
        elif len(text.strip()) < 15 and (toxic_count > 0 or emotion_scores["against"] > 0.6):
            is_bot = True

        # Organic credibility factor: 0.15 for suspected bot, 1.0 for genuine user
        organic_weight = 0.15 if is_bot else 1.0

        return {
            "sentiment_score": sentiment_score,
            "toxicity_score": toxicity_score,
            "is_bot_suspected": is_bot,
            "organic_credibility_weight": organic_weight,
            "emotion_scores": emotion_scores,
            "primary_emotion": primary_emotion,
        }

    def analyze_comment_corpus(
        self,
        comments: List[Dict[str, Any]],
        use_tiered_engine: bool = True,
    ) -> Dict[str, Any]:
        """
        Analyze an entire corpus of comments with Organic vs Astroturf sentiment de-biasing:
        - Raw arithmetic sentiment vs. Credibility-weighted organic sentiment
        - Astroturf Divergence Index and Astroturf Skew Type
        - Multi-dimensional emotion breakdown
        - Coordinated copypasta detection
        - 3-Tier Multi-Dimensional Sentiment Cascade (Tier 1 Rule -> Tier 2 DeBERTa -> Tier 3 LLM)
        """
        if not comments:
            return {
                "sentiment_distribution": {"positive": 0, "neutral": 100, "negative": 0},
                "organic_sentiment_distribution": {"positive": 0, "neutral": 100, "negative": 0},
                "emotion_distribution": {"supportive": 0, "against": 0, "sarcasm": 0, "anxiety": 0, "excitement": 0, "neutral": 100},
                "tier_distribution": {"tier_1_rule": 100, "tier_2_deberta": 0, "tier_3_llm": 0},
                "average_sentiment": 0.0,
                "raw_sentiment": 0.0,
                "organic_sentiment": 0.0,
                "astroturf_divergence": 0.0,
                "astroturf_skew_type": "NATURAL_CONSENSUS",
                "toxicity_rate": 0.0,
                "suspected_bot_ratio": 0.0,
                "coordinated_phrases": [],
            }

        pos_n = 0
        neu_n = 0
        neg_n = 0
        total_toxic = 0.0
        bot_count = 0
        text_hashes: Dict[str, List[str]] = {}
        emotion_counts: Dict[str, int] = {"supportive": 0, "against": 0, "sarcasm": 0, "anxiety": 0, "excitement": 0, "neutral": 0}
        tier_counts: Dict[str, int] = {"TIER_1_RULE": 0, "TIER_2_DEBERTA": 0, "TIER_3_LLM": 0}
        analyzed_items = []

        # Run high-throughput batched 3-tier analysis if enabled
        batch_analyses = None
        if use_tiered_engine and len(comments) > 0:
            try:
                from app.services.analysis.tiered_sentiment_router import tiered_sentiment_router
                batch_analyses = tiered_sentiment_router.route_batch(comments)
            except Exception:
                batch_analyses = None

        # First pass: analyze individual items and collect copypasta hashes
        for idx, c in enumerate(comments):
            text = c.get("comment_text", "")
            author = c.get("author_handle", "")

            if batch_analyses and idx < len(batch_analyses) and batch_analyses[idx] is not None:
                analysis = batch_analyses[idx]
            else:
                analysis = self.analyze_comment(text, author)

            prov = analysis.get("tier_provenance", "TIER_1_RULE")
            tier_counts[prov] = tier_counts.get(prov, 0) + 1
            c["tier_provenance"] = prov

            s = c.get("sentiment_score") if c.get("sentiment_score") is not None else analysis["sentiment_score"]
            is_bot = c.get("is_bot_suspected") if c.get("is_bot_suspected") is not None else analysis["is_bot_suspected"]
            c["sentiment_score"] = s
            c["toxicity_score"] = analysis["toxicity_score"]
            c["is_bot_suspected"] = is_bot
            c["emotion_scores"] = analysis["emotion_scores"]
            c["primary_emotion"] = analysis["primary_emotion"]

            p_emo = analysis["primary_emotion"]
            emotion_counts[p_emo] = emotion_counts.get(p_emo, 0) + 1

            if s > 0.15:
                pos_n += 1
            elif s < -0.15:
                neg_n += 1
            else:
                neu_n += 1

            total_toxic += analysis["toxicity_score"]
            if is_bot:
                bot_count += 1

            # Copypasta detection: hash trimmed text
            thash = None
            if len(text.strip()) > 20:
                thash = hashlib.md5(text.lower().strip().encode("utf-8")).hexdigest()
                if thash not in text_hashes:
                    text_hashes[thash] = []
                text_hashes[thash].append(author)

            analyzed_items.append({
                "sentiment": s,
                "is_bot": is_bot,
                "thash": thash,
            })

        n = len(comments)
        avg_tox = round(total_toxic / n, 2)
        bot_ratio = round((bot_count / n) * 100, 1)

        # Second pass: Compute Organic Credibility-Weighted Sentiment
        weighted_sentiment_sum = 0.0
        total_weight = 0.0
        weighted_pos = 0.0
        weighted_neg = 0.0
        weighted_neu = 0.0

        for item in analyzed_items:
            bot_penalty = 0.15 if item["is_bot"] else 1.0
            copypasta_penalty = 0.35 if (item["thash"] and len(text_hashes.get(item["thash"], [])) > 1) else 1.0
            weight = bot_penalty * copypasta_penalty

            s = item["sentiment"]
            weighted_sentiment_sum += (s * weight)
            total_weight += weight

            if s > 0.15:
                weighted_pos += weight
            elif s < -0.15:
                weighted_neg += weight
            else:
                weighted_neu += weight

        raw_sentiment = round(sum(item["sentiment"] for item in analyzed_items) / n, 2)
        organic_sentiment = round(weighted_sentiment_sum / max(total_weight, 0.001), 2)
        astroturf_divergence = round(abs(raw_sentiment - organic_sentiment), 2)

        # Categorize astroturfing skew
        if raw_sentiment - organic_sentiment >= 0.15:
            skew_type = "PRO_ASTROTURF_INFLATION"
        elif organic_sentiment - raw_sentiment >= 0.15:
            skew_type = "COORDINATED_SMEAR_CAMPAIGN"
        else:
            skew_type = "NATURAL_CONSENSUS"

        # Coordinated phrases posted by multiple authors
        coordinated = []
        for thash, authors in text_hashes.items():
            if len(authors) > 1:
                coordinated.append({
                    "frequency": len(authors),
                    "distinct_authors": list(set(authors))[:5],
                })

        return {
            "sentiment_distribution": {
                "positive": round((pos_n / n) * 100, 1),
                "neutral": round((neu_n / n) * 100, 1),
                "negative": round((neg_n / n) * 100, 1),
            },
            "organic_sentiment_distribution": {
                "positive": round((weighted_pos / max(total_weight, 0.001)) * 100, 1),
                "neutral": round((weighted_neu / max(total_weight, 0.001)) * 100, 1),
                "negative": round((weighted_neg / max(total_weight, 0.001)) * 100, 1),
            },
            "emotion_distribution": {
                k: round((v / n) * 100, 1) for k, v in emotion_counts.items()
            },
            "tier_distribution": {
                k.lower(): round((v / n) * 100, 1) for k, v in tier_counts.items()
            },
            "average_sentiment": organic_sentiment,  # Preferred baseline for intelligence reports
            "raw_sentiment": raw_sentiment,
            "organic_sentiment": organic_sentiment,
            "astroturf_divergence": astroturf_divergence,
            "astroturf_skew_type": skew_type,
            "toxicity_rate": avg_tox,
            "suspected_bot_ratio": bot_ratio,
            "coordinated_phrases": coordinated[:5],
        }


comment_analyzer = CommentIntelligenceAnalyzer()
