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

# ─── Lexicon Dictionaries & Linguistic Markers ───────────────────────────────

NEGATION_TOKENS = {
    "not", "never", "no", "hardly", "barely", "scarcely",
    "isnt", "isn't", "arent", "aren't", "wasnt", "wasn't", "werent", "weren't",
    "dont", "don't", "doesnt", "doesn't", "didnt", "didn't",
    "cant", "can't", "cannot", "wont", "won't", "couldnt", "couldn't",
    "nahi", "nahin", "mat", "na", "bilkul nahi", "kabhi nahi"
}

SARCASM_MARKERS = {
    "punctuation_patterns": [
        r'\.{3,}', r'[!?]{2,}', r'"/s"', r'🙄', r'😏', r'🤡', r'💀', r'😂{3,}', r'🤣{3,}',
        r'🙃', r'💅', r'👏{2,}', r'🧢', r'🤌'
    ],
    "rhetorical_starters": [
        "oh really", "wow what a", "sure because", "totally not",
        "ah yes", "nice job", "great work", "how wonderful",
        "of course", "as if", "yeah right", "thanks a lot",
        "bro really thought", "imagine thinking", "masterstroke", "master stroke",
        "least biased", "what a coincidence", "very convincing",
        "what could go wrong", "what could possibly go wrong", "as expected from",
        "clap for", "pure genius", "what logic", "brilliant logic"
    ],
    "contrast_pairs": [
        ("love", "hate"), ("best", "worst"), ("amazing", "terrible"),
        ("genius", "stupid"), ("brilliant", "disaster"), ("proud", "shame"),
        ("win", "loss"), ("success", "disaster"), ("hero", "clown")
    ],
}

ANXIETY_LEXICON = {
    # English crisis & volatility
    "panic", "scared", "worried", "anxious", "crisis", "threat", "danger", "risk",
    "uncertain", "fear", "terrified", "alarming", "warning", "dread", "collapse",
    "emergency", "desperate", "helpless", "devastated", "nightmare", "horror",
    "catastrophe", "doomed", "volatile", "unstable", "chaos", "turmoil", "scary",
    "crash", "plunge", "inflation", "recession", "war", "attack", "outbreak",
    "bloodbath", "downfall", "ruined", "suicide", "depression", "tension", "distress",
    # Hinglish & regional anxiety terms
    "darr", "khatra", "tabahi", "barbaad", "barbadi", "berozgari", "hisaab", "khauf",
    "hungama", "lahu", "fasad", "marna", "loot", "hinsa"
}

EXCITEMENT_LEXICON = {
    # English superlatives & viral hype
    "amazing", "incredible", "legendary", "goat", "fire", "hyped", "thrilled",
    "breakthrough", "massive", "revolutionary", "epic", "insane", "phenomenal",
    "unstoppable", "electrifying", "milestone", "historic", "champion", "dominant",
    "triumph", "brilliant", "genius", "spectacular", "magnificent", "unreal",
    "superb", "outstanding", "rocking", "banger", "masterpiece", "masterclass", "mindblown",
    "mindblowing", "based", "superhit", "unmatched", "undisputed", "clutch",
    # Modern Gen-Z & Hinglish hype
    "zabardast", "gazab", "dhamaka", "faad", "kamaal", "lallantop", "shandaar",
    "bawaal", "machao", "king", "queen", "wholesome", "w take", "huge w"
}

SUPPORTIVE_LEXICON = {
    # English solidarity & endorsement
    "support", "agree", "endorse", "kudos", "bravo", "proud", "solidarity",
    "stand with", "back", "rally", "cheering", "respect", "appreciate", "deserve",
    "well done", "grateful", "thankyou", "hero", "leader", "visionary",
    "inspiration", "trust", "favor", "commend", "salute", "faith", "blessing",
    "truth", "justice", "standwith", "inspirational", "patriot", "patriotic",
    # Indian / Hinglish solidarity & respect terms
    "jai", "zindabad", "long live", "bharat mata", "satyamev jayate", "shabaash",
    "dhanyawad", "naman", "pranaam", "shukriya", "vande mataram", "jai hind",
    "deshbhakt", "yodha", "veer", "shero", "garv"
}

AGAINST_LEXICON = {
    # English opposition, dissent & boycott
    "oppose", "boycott", "shame", "resign", "condemn", "disagree", "fake",
    "corrupt", "traitor", "liar", "scam", "fraud", "step down", "arrest",
    "accountability", "exposed", "hypocrite", "sellout", "puppet", "crook",
    "dictator", "fascist", "tyrant", "protest", "oust", "ban", "reject",
    "cancel", "disgrace", "impeach", "cringe", "cooked", "mid", "l take",
    "ratio", "delulu", "glazing", "propaganda", "lies", "clown",
    # Hinglish & regional political / dissent terms
    "gaddar", "murdabad", "andhbhakt", "godi", "pappu", "dalal", "chamcha",
    "dramebaaz", "chaddi", "librandu", "jumla", "chor", "dhokhebaaz",
    "lootera", "farzi", "bikaau", "shameful", "pakhandi", "nautanki"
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

        # 2. Anxiety Detection (with negated against terms as dampener)
        anxiety = self._score_lexicon(words, total_words, ANXIETY_LEXICON)

        # 3. Excitement Detection
        excitement = self._score_excitement(text, text_lower, words, total_words)

        # 4. Supportive Detection (incorporates negation: 'not supportive' -> against)
        supportive = self._score_lexicon(words, total_words, SUPPORTIVE_LEXICON, inverted_lexicon=AGAINST_LEXICON)

        # 5. Against Detection (incorporates negation: 'not corrupt' -> supportive)
        against = self._score_lexicon(words, total_words, AGAINST_LEXICON, inverted_lexicon=SUPPORTIVE_LEXICON)

        # ─── Emoji Dissonance & Advanced Sarcasm Inversion ──────────────────
        # Detect praise text clashed with mocking/irony emojis (e.g. "What a genius decision 🤡💀")
        mocking_emoji_count = sum(1 for c in text if c in '🤡💀🙄😏🙃💅🧢')
        positive_sentiment_signal = supportive + excitement

        if mocking_emoji_count > 0:
            if positive_sentiment_signal >= 0.15:
                # Direct dissonance: praise text accompanied by clown / mocking emojis
                dissonance = min(1.0, 0.55 + mocking_emoji_count * 0.25)
                sarcasm = max(sarcasm, dissonance)
            else:
                # Standalone mocking emojis denote sarcasm / mockery
                sarcasm = max(sarcasm, min(1.0, 0.35 + mocking_emoji_count * 0.15))

        # Sarcasm Polarity Inversion: if sarcasm is detected, positive words were ironic
        if sarcasm >= 0.35:
            # Invert: praise was sarcastic mockery
            inverted_dissent = (excitement * 0.7) + (supportive * 0.8)
            against = min(1.0, against + inverted_dissent)
            excitement = max(0.0, excitement * (1.0 - sarcasm * 0.75))
            supportive = max(0.0, supportive * (1.0 - sarcasm * 0.85))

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
        if total_words < 40:
            for pos_w, neg_w in SARCASM_MARKERS["contrast_pairs"]:
                if pos_w in words and neg_w in words:
                    score += 0.3
        # Emoji sarcasm signals
        sarcasm_emoji_count = sum(1 for c in raw_text if c in '🙄😏🤡💀😂🤣🙃💅🧢')
        if sarcasm_emoji_count >= 2:
            score += 0.25
        elif sarcasm_emoji_count == 1:
            score += 0.12
        # Quote marks around praise words (air quotes e.g. "genius", "expert")
        if re.search(r'"(great|amazing|wonderful|brilliant|genius|expert|hero|masterstroke|visionary)"', text_lower):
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
        # Fire/rocket hype emoji
        hype_emoji = sum(1 for c in raw_text if c in '🔥🚀⚡💪🎉🏆🙌💥')
        if hype_emoji >= 2:
            base += 0.2
        elif hype_emoji >= 1:
            base += 0.1
        return min(base, 1.0)

    @staticmethod
    def _score_lexicon(
        words: list,
        total_words: int,
        lexicon: set,
        inverted_lexicon: Optional[set] = None
    ) -> float:
        hits = 0.0
        text_joined = " ".join(words)

        # 1. Unigram matching with contextual negation
        for i, w in enumerate(words):
            if w in lexicon:
                # Check previous 1-3 words for negation tokens
                prev_window = words[max(0, i - 3):i]
                is_negated = any(neg in prev_window for neg in NEGATION_TOKENS)
                if not is_negated:
                    hits += 1.0
            elif inverted_lexicon and w in inverted_lexicon:
                # If opposing word is negated (e.g. "not corrupt"), counts towards positive
                prev_window = words[max(0, i - 3):i]
                if any(neg in prev_window for neg in NEGATION_TOKENS):
                    hits += 0.65

        # 2. Multi-word phrases matching
        for phrase in lexicon:
            if " " in phrase and phrase in text_joined:
                hits += 1.2

        if hits <= 0.0:
            return 0.0

        raw = hits / max(total_words, 1)
        scaled = min(1.0, raw * 7.5 + math.log10(hits + 1) * 0.22)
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
        Supports timestamps in 'timestamp', 'created_at', 'posted_at', 'commented_at', 'scraped_at', 'published_at'.
        Returns: [{"bucket_start": "...", "bucket_end": "...", "sarcasm": 0.3, ...}, ...]
        """
        if not items:
            return []

        parsed = []
        for idx, item in enumerate(items):
            ts = (
                item.get("timestamp")
                or item.get("created_at")
                or item.get("posted_at")
                or item.get("commented_at")
                or item.get("scraped_at")
                or item.get("published_at")
                or item.get("time")
                or item.get("date")
            )
            if isinstance(ts, (int, float)):
                try:
                    ts = datetime.fromtimestamp(ts, tz=timezone.utc)
                except Exception:
                    ts = None
            elif isinstance(ts, str):
                try:
                    from dateutil import parser as dp
                    ts = dp.parse(ts)
                except Exception:
                    ts = None

            if ts is None:
                # Use now with small chronological jitter so items without timestamps are not discarded
                ts = datetime.now(timezone.utc) + timedelta(seconds=idx * 2)

            if hasattr(ts, "tzinfo") and ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)

            text_val = item.get("text", "") or item.get("comment_text", "") or item.get("content_text", "")
            analysis = self.analyze_text(text_val)
            parsed.append({
                "ts": ts,
                "scores": analysis["emotion_scores"],
                "primary": analysis["primary_emotion"]
            })

        if not parsed:
            return []

        parsed.sort(key=lambda x: x["ts"])
        min_ts = parsed[0]["ts"]
        max_ts = parsed[-1]["ts"]
        span_seconds = (max_ts - min_ts).total_seconds()
        emotion_keys = ["sarcasm", "anxiety", "excitement", "supportive", "against"]

        # Adaptive Micro-Bucketing for short observation windows (< bucket_hours or rapid scrape)
        if span_seconds < max(1, bucket_hours) * 3600 and len(parsed) >= 3:
            num_buckets = min(6, max(3, len(parsed) // 2))
            chunk_size = len(parsed) / float(num_buckets)
            buckets = []
            for i in range(num_buckets):
                c_start = int(round(i * chunk_size))
                c_end = int(round((i + 1) * chunk_size))
                c_items = parsed[c_start:c_end]
                if not c_items:
                    continue
                avg = {}
                for key in emotion_keys:
                    avg[key] = round(sum(p["scores"][key] for p in c_items) / len(c_items), 3)
                avg["sample_count"] = len(c_items)
                avg["dominant_emotion"] = max(emotion_keys, key=lambda k: avg[k])
                buckets.append({
                    "bucket_start": c_items[0]["ts"].isoformat(),
                    "bucket_end": c_items[-1]["ts"].isoformat(),
                    **avg
                })
            if buckets:
                return buckets

        # Standard Chronological Time Window Bucketing
        buckets = []
        current = min_ts.replace(minute=0, second=0, microsecond=0)
        delta = timedelta(hours=max(1, bucket_hours))

        while current <= max_ts:
            bucket_end = current + delta
            bucket_items = [p for p in parsed if current <= p["ts"] < bucket_end]

            if bucket_items:
                avg = {}
                for key in emotion_keys:
                    avg[key] = round(sum(p["scores"][key] for p in bucket_items) / len(bucket_items), 3)
                avg["sample_count"] = len(bucket_items)
                avg["dominant_emotion"] = max(emotion_keys, key=lambda k: avg[k])
                buckets.append({
                    "bucket_start": current.isoformat(),
                    "bucket_end": bucket_end.isoformat(),
                    **avg
                })

            current = bucket_end

        # Fallback if all items fell into single window or boundary
        if not buckets and parsed:
            avg = {}
            for key in emotion_keys:
                avg[key] = round(sum(p["scores"][key] for p in parsed) / len(parsed), 3)
            avg["sample_count"] = len(parsed)
            avg["dominant_emotion"] = max(emotion_keys, key=lambda k: avg[k])
            buckets.append({
                "bucket_start": min_ts.isoformat(),
                "bucket_end": max_ts.isoformat(),
                **avg
            })

        return buckets


# Singleton
emotion_engine = EmotionEngine()
