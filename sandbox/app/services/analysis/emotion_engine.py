"""
Trinetra // Multi-Dimensional Emotion Inference Engine.
Scores 5 nuanced emotions beyond binary sentiment:
  1. Sarcasm / Irony         — Punctuation cues, contradiction detection, rhetorical questions
  2. Anxiety / Fear          — Crisis lexicon, urgency markers, uncertainty signals
  3. Excitement / Joy        — Hype lexicon, exclamation density, superlatives
  4. Supportive / Pro-Stance — Endorsement patterns, solidarity expressions
  5. Against / Anti-Stance   — Dissent patterns, opposition markers, boycott signals
"""
import re
import math
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone, timedelta

# ─── Lexicon Dictionaries ────────────────────────────────────────────────────

SARCASM_MARKERS = {
    "punctuation_patterns": [r'\.{3,}', r'[!?]{2,}', r'"/s"', r'🙄', r'😏', r'🤡', r'💀', r'😂{3,}', r'🤣{3,}'],
    "rhetorical_starters": [
        "oh really", "wow what a", "sure because", "totally not",
        "ah yes", "nice job", "great work", "how wonderful",
        "of course", "as if", "yeah right", "thanks a lot"
    ],
    "contrast_pairs": [
        ("love", "hate"), ("best", "worst"), ("amazing", "terrible"),
        ("genius", "stupid"), ("brilliant", "disaster"), ("proud", "shame")
    ],
}

ANXIETY_LEXICON = {
    "panic", "scared", "worried", "anxious", "crisis", "threat", "danger", "risk",
    "uncertain", "fear", "terrified", "alarming", "warning", "dread", "collapse",
    "emergency", "desperate", "helpless", "devastated", "nightmare", "horror",
    "catastrophe", "doomed", "volatile", "unstable", "chaos", "turmoil", "scary",
    "crash", "plunge", "inflation", "recession", "war", "attack", "outbreak"
}

EXCITEMENT_LEXICON = {
    "amazing", "incredible", "legendary", "goat", "fire", "hyped", "thrilled",
    "breakthrough", "massive", "revolutionary", "epic", "insane", "phenomenal",
    "unstoppable", "electrifying", "milestone", "historic", "champion", "dominant",
    "triumph", "brilliant", "genius", "spectacular", "magnificent", "unreal",
    "superb", "outstanding", "rocking", "banger", "masterpiece", "mindblown"
}

SUPPORTIVE_LEXICON = {
    "support", "agree", "endorse", "kudos", "bravo", "proud", "solidarity",
    "stand with", "back", "rally", "cheering", "respect", "appreciate", "deserve",
    "well done", "grateful", "thankyou", "jai", "zindabad", "long live", "hero",
    "champion", "leader", "visionary", "inspiration", "trust", "favor", "commend",
    "salute", "faith", "blessing", "truth", "justice", "standwith"
}

AGAINST_LEXICON = {
    "oppose", "boycott", "shame", "resign", "condemn", "disagree", "fake",
    "corrupt", "traitor", "liar", "scam", "fraud", "gaddar", "murdabad",
    "step down", "arrest", "accountability", "exposed", "hypocrite", "sellout",
    "anti-national", "puppet", "crook", "dictator", "fascist", "tyrant",
    "protest", "oust", "ban", "reject", "cancel", "disgrace", "impeach"
}


class EmotionEngine:
    """Multi-dimensional emotion inference with lexical fusion + nuance heuristics."""

    def analyze_text(self, text: str, author_handle: str = "") -> Dict[str, Any]:
        """Score a single text across 5 emotion dimensions. Returns dict with scores 0.0-1.0."""
        if not text or not text.strip():
            return self._empty_scores()

        text_lower = text.lower()
        words = re.findall(r'\b\w+\b', text_lower)
        total_words = max(len(words), 1)

        # 1. Sarcasm Detection
        sarcasm = self._score_sarcasm(text, text_lower, words, total_words)

        # 2. Anxiety Detection
        anxiety = self._score_lexicon(words, total_words, ANXIETY_LEXICON)

        # 3. Excitement Detection
        excitement = self._score_excitement(text, text_lower, words, total_words)

        # 4. Supportive Detection
        supportive = self._score_lexicon(words, total_words, SUPPORTIVE_LEXICON)

        # 5. Against Detection
        against = self._score_lexicon(words, total_words, AGAINST_LEXICON)

        # Sarcasm Polarity Inversion: if sarcasm is detected, positive words were likely ironic
        if sarcasm >= 0.4:
            # Dampen excitement and supportive if they were derived from sarcastic compliments
            excitement = max(0.0, excitement * (1.0 - sarcasm * 0.7))
            supportive = max(0.0, supportive * (1.0 - sarcasm * 0.8))
            # Boost against / critical sentiment slightly if /s or clown emoji used
            if any(c in text for c in ['🤡', '/s', '🙄']):
                against = min(1.0, against + 0.3)

        scores = {
            "sarcasm": round(min(sarcasm, 1.0), 3),
            "anxiety": round(min(anxiety, 1.0), 3),
            "excitement": round(min(excitement, 1.0), 3),
            "supportive": round(min(supportive, 1.0), 3),
            "against": round(min(against, 1.0), 3),
        }

        # If sarcasm is prominent, prioritize it
        if scores["sarcasm"] >= 0.4 and scores["sarcasm"] >= scores["against"]:
            primary = "sarcasm"
        else:
            primary = max(scores, key=scores.get)

        if scores[primary] < 0.15:
            primary = "neutral"

        return {"emotion_scores": scores, "primary_emotion": primary}

    def _score_sarcasm(
        self,
        raw_text: str,
        text_lower: str,
        words: list,
        total_words: int
    ) -> float:
        score = 0.0
        # Punctuation patterns (ellipsis, multiple ?!, /s tag)
        for pat in SARCASM_MARKERS["punctuation_patterns"]:
            if re.search(pat, raw_text):
                score += 0.15
        # Rhetorical starters
        for starter in SARCASM_MARKERS["rhetorical_starters"]:
            if text_lower.startswith(starter) or f" {starter}" in text_lower:
                score += 0.25
        # Contrast detection: positive word + negative word in same short text
        if total_words < 35:
            for pos_w, neg_w in SARCASM_MARKERS["contrast_pairs"]:
                if pos_w in words and neg_w in words:
                    score += 0.3
        # Emoji sarcasm signals
        sarcasm_emoji_count = sum(1 for c in raw_text if c in '🙄😏🤡💀😂🤣')
        if sarcasm_emoji_count >= 2:
            score += 0.2
        # Quote marks around praise words (air quotes e.g. "genius")
        if re.search(r'"(great|amazing|wonderful|brilliant|genius|expert|hero)"', text_lower):
            score += 0.35
        return min(score, 1.0)

    def _score_excitement(
        self,
        raw_text: str,
        text_lower: str,
        words: list,
        total_words: int
    ) -> float:
        base = self._score_lexicon(words, total_words, EXCITEMENT_LEXICON)
        # Exclamation density boost
        excl_count = raw_text.count('!')
        if excl_count >= 3:
            base += 0.25
        elif excl_count >= 1:
            base += 0.1
        # ALL CAPS words (shouting excitement or outrage)
        caps_words = sum(1 for w in raw_text.split() if w.isupper() and len(w) > 2)
        if caps_words >= 2:
            base += 0.15
        # Fire/rocket emoji
        hype_emoji = sum(1 for c in raw_text if c in '🔥🚀⚡💪🎉🏆')
        if hype_emoji >= 2:
            base += 0.2
        elif hype_emoji >= 1:
            base += 0.1
        return min(base, 1.0)

    @staticmethod
    def _score_lexicon(words: list, total_words: int, lexicon: set) -> float:
        hits = sum(1 for w in words if w in lexicon)
        text_joined = " ".join(words)
        bigram_hits = sum(1 for phrase in lexicon if " " in phrase and phrase in text_joined)
        total_hits = hits + bigram_hits
        if total_hits == 0:
            return 0.0
        raw = total_hits / max(total_words, 1)
        scaled = min(1.0, raw * 7.5 + math.log10(total_hits + 1) * 0.22)
        return scaled

    @staticmethod
    def _empty_scores() -> Dict[str, Any]:
        return {
            "emotion_scores": {
                "sarcasm": 0.0,
                "anxiety": 0.0,
                "excitement": 0.0,
                "supportive": 0.0,
                "against": 0.0
            },
            "primary_emotion": "neutral"
        }

    def analyze_corpus_timeline(
        self,
        items: List[Dict[str, Any]],
        bucket_hours: int = 4
    ) -> List[Dict[str, Any]]:
        """
        Analyze a collection of timestamped items and return time-bucketed emotion averages.
        Each item must have 'text', 'timestamp' (ISO string or datetime).
        Returns: [{"bucket_start": "...", "bucket_end": "...", "sarcasm": 0.3, ...}, ...]
        """
        if not items:
            return []

        parsed = []
        for item in items:
            ts = item.get("timestamp") or item.get("commented_at") or item.get("posted_at")
            if isinstance(ts, str):
                try:
                    from dateutil import parser as dp
                    ts = dp.parse(ts)
                except Exception:
                    continue
            if ts is None:
                continue
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)

            text_val = item.get("text", "") or item.get("comment_text", "") or item.get("content_text", "")
            analysis = self.analyze_text(text_val)
            parsed.append({"ts": ts, "scores": analysis["emotion_scores"], "primary": analysis["primary_emotion"]})

        if not parsed:
            return []

        parsed.sort(key=lambda x: x["ts"])
        min_ts = parsed[0]["ts"]
        max_ts = parsed[-1]["ts"]

        buckets = []
        current = min_ts.replace(minute=0, second=0, microsecond=0)
        delta = timedelta(hours=max(1, bucket_hours))

        while current <= max_ts + delta:
            bucket_end = current + delta
            bucket_items = [p for p in parsed if current <= p["ts"] < bucket_end]

            if bucket_items:
                avg = {}
                for key in ["sarcasm", "anxiety", "excitement", "supportive", "against"]:
                    avg[key] = round(sum(p["scores"][key] for p in bucket_items) / len(bucket_items), 3)
                avg["sample_count"] = len(bucket_items)
                
                # Dominant emotion in bucket
                avg["dominant_emotion"] = max(
                    ["sarcasm", "anxiety", "excitement", "supportive", "against"],
                    key=lambda k: avg[k]
                )
            else:
                avg = {
                    "sarcasm": 0.0,
                    "anxiety": 0.0,
                    "excitement": 0.0,
                    "supportive": 0.0,
                    "against": 0.0,
                    "sample_count": 0,
                    "dominant_emotion": "neutral"
                }

            buckets.append({
                "bucket_start": current.isoformat(),
                "bucket_end": bucket_end.isoformat(),
                **avg
            })
            current = bucket_end

        return buckets


# Singleton
emotion_engine = EmotionEngine()
