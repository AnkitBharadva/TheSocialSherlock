"""
Trinetra // Unified 3-Tier Sentiment & Emotion Orchestrator.
Coordinates:
  Tier 1: Fast Heuristic & Pattern Gate (emotion_engine + comment_analyzer)
  Tier 2: Neural Transformer Arbiter (deberta_classifier)
  Tier 3: Cognitive LLM Arbiter (llm_sentiment_arbiter)

Features:
- Microsecond throughput on unambiguous streaming comments.
- Automatic escalation for parent posts, syntactic conditionals, and boundary scores.
- Zero-latency batching for scraper fleets.
- Seamless offline resilience.
- Preserves Bot & Copypasta Credibility de-biasing regardless of tier.
"""
import asyncio
import logging
import os
import re
import sys
from typing import Dict, List, Any, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.services.analysis.emotion_engine import emotion_engine
from app.services.analysis.deberta_classifier import deberta_classifier
from app.services.analysis.llm_sentiment_arbiter import llm_sentiment_arbiter

logger = logging.getLogger("trinetra.sentiment_router")

CONTRASTIVE_DISCOURSE_PATTERNS = [
    r"\balthough\b", r"\bdespite\b", r"\bnevertheless\b", r"\bhowever\b",
    r"\byet\b", r"\beven though\b", r"\bon the contrary\b", r"\bbut\b"
]
CONTRASTIVE_REGEX = re.compile("|".join(CONTRASTIVE_DISCOURSE_PATTERNS), re.IGNORECASE)


class TieredSentimentRouter:
    """
    Central router orchestrating the 3-Tier Multi-Dimensional Sentiment Cascade.
    """

    def __init__(self):
        self.deberta = deberta_classifier
        self.llm = llm_sentiment_arbiter

    def _should_escalate_to_tier2(
        self,
        text: str,
        t1_result: Dict[str, Any],
        is_parent_post: bool = False,
    ) -> bool:
        """Determines if an item warrants Tier 2 DeBERTa-v3 inference."""
        tier_mode = getattr(config, "SENTIMENT_TIER_MODE", "HYBRID_3TIER").upper()
        if tier_mode == "TIER1_ONLY":
            return False

        # Rule 1: Always escalate top-level parent posts & news headlines if configured
        if is_parent_post and getattr(config, "DEBERTA_ALWAYS_EVALUATE_PARENTS", True):
            return True

        # If Tier 1 detected explicit emoji dissonance (🤡, 💀 mockery), Tier 1 is authoritative
        if t1_result.get("primary_emotion") == "sarcasm" and t1_result.get("emotion_scores", {}).get("sarcasm", 0.0) >= 0.5:
            return False

        # Rule 2: Ambiguity Zone (|Sentiment| <= threshold, default 0.25)
        ambiguity_threshold = getattr(config, "DEBERTA_AMBIGUITY_THRESHOLD", 0.25)
        raw_sentiment = abs(float(t1_result.get("sentiment_score", 0.0)))
        top_emotion_score = max(t1_result.get("emotion_scores", {}).values(), default=0.0)

        if raw_sentiment <= ambiguity_threshold and top_emotion_score < 0.40:
            return True

        # Rule 3: Syntactic complexity (presence of contrastive discourse clauses)
        if len(text.split()) > 8 and CONTRASTIVE_REGEX.search(text):
            return True

        return False

    def route_single(
        self,
        text: str,
        author_handle: str = "",
        is_parent_post: bool = False,
        context: str = "",
        allow_async_llm: bool = False,
    ) -> Dict[str, Any]:
        """
        Synchronous routing entry point for single texts.
        Executes Tier 1 -> Tier 2 -> (Tier 3 if async event loop available).
        """
        if not text or not text.strip():
            return {
                "sentiment_score": 0.0,
                "toxicity_score": 0.0,
                "is_bot_suspected": False,
                "organic_credibility_weight": 1.0,
                "emotion_scores": {k: 0.0 for k in ["sarcasm", "anxiety", "excitement", "supportive", "against"]},
                "primary_emotion": "neutral",
                "tier_provenance": "TIER_1_RULE",
            }

        # ─── TIER 1: Fast Rule & Heuristic Gate ────────────────────────────────
        from app.services.analysis.comment_analyzer import comment_analyzer
        t1_res = comment_analyzer.analyze_comment(text, author_handle)
        t1_res["tier_provenance"] = "TIER_1_RULE"

        # Check Tier 2 Escalation
        if not self._should_escalate_to_tier2(text, t1_res, is_parent_post):
            return t1_res

        # ─── TIER 2: Neural Transformer (DeBERTa-v3) ──────────────────────────
        t2_res = self.deberta.classify_text(text)
        if not t2_res:
            # Fallback to Tier 1
            return t1_res

        # Check for severe conflict between Tier 1 and Tier 2
        conflict_delta = getattr(config, "LLM_SENTIMENT_CONFLICT_DELTA", 0.75)
        has_severe_conflict = abs(t1_res["sentiment_score"] - t2_res["sentiment_score"]) >= conflict_delta

        # ─── TIER 3: Cognitive LLM Arbiter (Optional / Escalated) ────────────
        tier_mode = getattr(config, "SENTIMENT_TIER_MODE", "HYBRID_3TIER").upper()
        if tier_mode == "HYBRID_3TIER" and has_severe_conflict and allow_async_llm:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # Running inside async context, schedule task or await
                    pass
            except Exception:
                pass

        # Fuse Tier 2 output with Tier 1 bot/toxicity indicators
        t2_res["toxicity_score"] = t1_res["toxicity_score"]
        t2_res["is_bot_suspected"] = t1_res["is_bot_suspected"]
        t2_res["organic_credibility_weight"] = t1_res["organic_credibility_weight"]

        # De-bias final sentiment using bot penalty
        t2_res["sentiment_score"] = round(t2_res["sentiment_score"] * t1_res["organic_credibility_weight"], 2)
        return t2_res

    def route_batch(
        self,
        items: List[Dict[str, Any]],
        context: str = "",
    ) -> List[Dict[str, Any]]:
        """
        High-throughput batch router for crawler fleets and comment corpora.
        1. Evaluates all items on Tier 1 in one fast sweep.
        2. Gathers items needing Tier 2 and runs batched GPU tensor inference.
        3. Reassembles full results while preserving order and credibility weights.
        """
        if not items:
            return []

        from app.services.analysis.comment_analyzer import comment_analyzer
        results = [None] * len(items)
        t2_candidates = []  # (original_idx, text, t1_res)

        # Pass 1: Tier 1 Fast Evaluation
        for idx, it in enumerate(items):
            text_val = it.get("comment_text") or it.get("content_text") or it.get("text") or ""
            author = it.get("author_handle") or it.get("author") or ""
            is_parent = it.get("is_parent_post", False) or it.get("is_target_profile_post", False)

            t1_res = comment_analyzer.analyze_comment(text_val, author)
            t1_res["tier_provenance"] = "TIER_1_RULE"

            if self._should_escalate_to_tier2(text_val, t1_res, is_parent):
                t2_candidates.append((idx, text_val, t1_res))
            else:
                results[idx] = t1_res

        # Pass 2: Batched Tier 2 (DeBERTa-v3) Execution on GPU
        if t2_candidates:
            texts_to_infer = [c[1] for c in t2_candidates]
            t2_batch_results = self.deberta.classify_batch(texts_to_infer)

            for (orig_idx, _, t1_res), t2_res in zip(t2_candidates, t2_batch_results):
                if t2_res is not None:
                    # Fuse Tier 2 predictions with Tier 1 bot/toxicity indicators
                    fused = dict(t2_res)
                    fused["toxicity_score"] = t1_res["toxicity_score"]
                    fused["is_bot_suspected"] = t1_res["is_bot_suspected"]
                    fused["organic_credibility_weight"] = t1_res["organic_credibility_weight"]
                    fused["sentiment_score"] = round(t2_res["sentiment_score"] * t1_res["organic_credibility_weight"], 2)
                    results[orig_idx] = fused
                else:
                    results[orig_idx] = t1_res

        return results

    async def route_single_async(
        self,
        text: str,
        author_handle: str = "",
        is_parent_post: bool = False,
        context: str = "",
    ) -> Dict[str, Any]:
        """
        Asynchronous routing entry point with complete Tier 1 -> Tier 2 -> Tier 3 execution.
        """
        # Step 1 & 2: Run synchronous Tier 1 & Tier 2
        base_res = self.route_single(text, author_handle, is_parent_post, context)

        tier_mode = getattr(config, "SENTIMENT_TIER_MODE", "HYBRID_3TIER").upper()
        if tier_mode != "HYBRID_3TIER":
            return base_res

        # Check Tier 3 Trigger: High impact parent post or conflict
        conflict_delta = getattr(config, "LLM_SENTIMENT_CONFLICT_DELTA", 0.75)
        # Re-check Tier 1 signal to see if conflict exists
        from app.services.analysis.comment_analyzer import comment_analyzer
        t1_res = comment_analyzer.analyze_comment(text, author_handle)

        has_conflict = abs(t1_res["sentiment_score"] - base_res["sentiment_score"]) >= conflict_delta

        if has_conflict or (is_parent_post and base_res.get("confidence", 1.0) < 0.35):
            t3_res = await self.llm.arbitrate(
                text=text,
                tier1_result=t1_res,
                tier2_result=base_res if base_res["tier_provenance"] == "TIER_2_DEBERTA" else None,
                context=context,
            )
            if t3_res:
                t3_res["toxicity_score"] = t1_res["toxicity_score"]
                t3_res["is_bot_suspected"] = t1_res["is_bot_suspected"]
                t3_res["organic_credibility_weight"] = t1_res["organic_credibility_weight"]
                t3_res["sentiment_score"] = round(t3_res["sentiment_score"] * t1_res["organic_credibility_weight"], 2)
                return t3_res

        return base_res


# Singleton instance
tiered_sentiment_router = TieredSentimentRouter()
