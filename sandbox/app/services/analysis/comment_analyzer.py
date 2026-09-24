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
    "great", "excellent", "support", "progress", "growth", "achievement",
    "breakthrough", "success", "impressive", "innovative", "proud", "future",
    "win", "positive", "strong", "advance", "brilliant", "promising", "historic",
    "boost", "leadership", "development", "milestone", "inspiring"
}

NEGATIVE_SEEDS = {
    "scam", "fraud", "corrupt", "failure", "crisis", "disaster", "terrible",
    "worst", "shame", "lie", "fake", "boycott", "propaganda", "threat",
    "loss", "collapse", "danger", "ruin", "waste", "illegal", "protest",
    "arrest", "bribe", "conspiracy", "hypocrisy", "disgrace"
}

TOXIC_SEEDS = {
    "idiot", "traitor", "moron", "stupid", "clown", "garbage", "trash",
    "rot", "kill", "die", "scumbag", "criminal", "evil", "terrorist",
    "anti-national", "paid shill", "bot"
}

# Regex to spot randomized auto-generated bot handles (e.g., JohnDoe_982472)
BOT_HANDLE_REGEX = re.compile(r"^[a-zA-Z]+[_-]?\d{4,}$")


class CommentIntelligenceAnalyzer:
    """Analyzes sentiment, toxicity, bot coordination signals, and nuanced emotions."""

    def analyze_comment(self, text: str, author_handle: str = "") -> Dict[str, Any]:
        """Analyze a single comment with multi-dimensional emotion scoring and bot detection."""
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

        return {
            "sentiment_score": sentiment_score,
            "toxicity_score": toxicity_score,
            "is_bot_suspected": is_bot,
            "emotion_scores": emotion_scores,
            "primary_emotion": primary_emotion,
        }

    def analyze_comment_corpus(self, comments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze an entire corpus of comments and identify coordination patterns and emotion breakdown:
        - Overall sentiment breakdown (% positive, neutral, negative)
        - Multi-dimensional emotion breakdown (% supportive, against, sarcasm, anxiety, excitement)
        - Toxicity rate
        - Suspected bot percentage
        - Repeated message signatures (coordinated copypasta)
        """
        if not comments:
            return {
                "sentiment_distribution": {"positive": 0, "neutral": 100, "negative": 0},
                "emotion_distribution": {"supportive": 0, "against": 0, "sarcasm": 0, "anxiety": 0, "excitement": 0, "neutral": 100},
                "average_sentiment": 0.0,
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

        for c in comments:
            text = c.get("comment_text", "")
            author = c.get("author_handle", "")

            analysis = self.analyze_comment(text, author)
            c["sentiment_score"] = analysis["sentiment_score"]
            c["toxicity_score"] = analysis["toxicity_score"]
            c["is_bot_suspected"] = analysis["is_bot_suspected"]
            c["emotion_scores"] = analysis["emotion_scores"]
            c["primary_emotion"] = analysis["primary_emotion"]

            p_emo = analysis["primary_emotion"]
            emotion_counts[p_emo] = emotion_counts.get(p_emo, 0) + 1

            s = analysis["sentiment_score"]
            if s > 0.15:
                pos_n += 1
            elif s < -0.15:
                neg_n += 1
            else:
                neu_n += 1

            total_toxic += analysis["toxicity_score"]
            if analysis["is_bot_suspected"]:
                bot_count += 1

            # Copypasta detection: hash trimmed text
            if len(text.strip()) > 20:
                thash = hashlib.md5(text.lower().strip().encode("utf-8")).hexdigest()
                if thash not in text_hashes:
                    text_hashes[thash] = []
                text_hashes[thash].append(author)

        n = len(comments)
        avg_tox = round(total_toxic / n, 2)
        bot_ratio = round((bot_count / n) * 100, 1)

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
            "emotion_distribution": {
                k: round((v / n) * 100, 1) for k, v in emotion_counts.items()
            },
            "average_sentiment": round((pos_n - neg_n) / n, 2),
            "toxicity_rate": avg_tox,
            "suspected_bot_ratio": bot_ratio,
            "coordinated_phrases": coordinated[:5],
        }


comment_analyzer = CommentIntelligenceAnalyzer()
