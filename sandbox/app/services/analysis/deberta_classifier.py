"""
Trinetra // Tier 2 Neural Transformer Classifier (DeBERTa-v3).
Provides high-precision contextual sentiment and emotion inference using
DeBERTa-v3 or fine-tuned transformer architectures with FP16 CUDA acceleration,
micro-batched tensor execution, and graceful offline fallback.
"""
import logging
import os
import sys
import threading
from typing import Dict, List, Any, Optional

import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config

if "HF_ENDPOINT" not in os.environ:
    os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

logger = logging.getLogger("trinetra.deberta")


class DebertaSentimentClassifier:
    """
    Tier 2 Neural Classifier wrapper for DeBERTa-v3.
    Features:
    - Lazy loading: Does not block FastAPI startup.
    - Thread-safe initialization.
    - Automatic CUDA FP16 placement with CPU fallback.
    - Batched tensor execution for high throughput.
    - Dynamic label mapping to the 5-axis emotion vector.
    - Graceful fallback if network/model download fails.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        batch_size: Optional[int] = None,
    ):
        self.model_name = model_name or getattr(config, "DEBERTA_MODEL_NAME", "microsoft/deberta-v3-small")
        self.preferred_device = device or getattr(config, "DEBERTA_DEVICE", "cuda")
        self.batch_size = batch_size or getattr(config, "DEBERTA_BATCH_SIZE", 32)

        self._tokenizer = None
        self._model = None
        self._device = None
        self._initialized = False
        self._init_failed = False
        self._init_error = None
        self._lock = threading.Lock()

    def _ensure_model(self) -> bool:
        """Thread-safe lazy initialization of tokenizer and model."""
        if self._initialized:
            return True
        if self._init_failed:
            return False

        with self._lock:
            if self._initialized:
                return True
            if self._init_failed:
                return False

            try:
                # 1. Determine device
                if self.preferred_device.lower() == "cuda" and torch.cuda.is_available():
                    self._device = torch.device("cuda")
                    use_fp16 = True
                else:
                    self._device = torch.device("cpu")
                    use_fp16 = False

                logger.info(
                    "[Tier 2 DeBERTa] Initializing %s on %s (FP16: %s)...",
                    self.model_name,
                    self._device,
                    use_fp16,
                )

                # 2. Load Tokenizer & Model
                self._tokenizer = AutoTokenizer.from_pretrained(
                    self.model_name,
                    use_fast=True,
                )

                # Load sequence classification head
                torch_dtype = torch.float16 if (use_fp16 and self._device.type == "cuda") else torch.float32
                self._model = AutoModelForSequenceClassification.from_pretrained(
                    self.model_name,
                    torch_dtype=torch_dtype,
                )
                self._model.to(self._device)
                self._model.eval()

                self._initialized = True
                logger.info("[Tier 2 DeBERTa] Loaded %s successfully on %s", self.model_name, self._device)
                return True

            except Exception as e:
                self._init_failed = True
                self._init_error = str(e)
                logger.warning(
                    "[Tier 2 DeBERTa] Initialization failed (%s). System will fallback to Tier 1: %s",
                    self.model_name,
                    e,
                )
                return False

    def get_status(self) -> Dict[str, Any]:
        """Telemetry check for Admin Panel and API diagnostics."""
        vram_mb = 0
        if torch.cuda.is_available() and self._device and self._device.type == "cuda":
            vram_mb = round(torch.cuda.memory_allocated(self._device) / (1024 * 1024), 1)

        return {
            "model_name": self.model_name,
            "initialized": self._initialized,
            "failed": self._init_failed,
            "error": self._init_error,
            "device": str(self._device) if self._device else self.preferred_device,
            "vram_allocated_mb": vram_mb,
            "batch_size": self.batch_size,
        }

    def classify_text(self, text: str) -> Optional[Dict[str, Any]]:
        """Classify a single text string."""
        if not text or not text.strip():
            return None

        results = self.classify_batch([text])
        return results[0] if results else None

    def classify_batch(
        self,
        texts: List[str],
        batch_size: Optional[int] = None,
    ) -> List[Optional[Dict[str, Any]]]:
        """
        Micro-batched inference on texts.
        Returns list of classification dicts with:
        - sentiment_score (-1.0 to +1.0)
        - primary_emotion
        - emotion_scores {sarcasm, anxiety, excitement, supportive, against}
        - confidence (0.0 to 1.0)
        - tier_provenance: TIER_2_DEBERTA
        """
        if not texts:
            return []

        if not self._ensure_model():
            # Graceful fallback: return None so caller handles with Tier 1
            return [None] * len(texts)

        bs = batch_size or self.batch_size
        results: List[Optional[Dict[str, Any]]] = []

        try:
            for i in range(0, len(texts), bs):
                chunk = texts[i : i + bs]
                clean_chunk = [t.strip() if t and t.strip() else "" for t in chunk]

                # Tokenize batch
                inputs = self._tokenizer(
                    clean_chunk,
                    padding=True,
                    truncation=True,
                    max_length=256,
                    return_tensors="pt",
                ).to(self._device)

                with torch.no_grad():
                    outputs = self._model(**inputs)
                    logits = outputs.logits
                    probs = torch.softmax(logits, dim=-1).cpu().numpy()

                for j, text_val in enumerate(chunk):
                    if not text_val.strip():
                        results.append(None)
                        continue

                    prob_row = probs[j]
                    mapped = self._map_probs_to_emotions(prob_row)
                    results.append(mapped)

        except Exception as e:
            logger.error("[Tier 2 DeBERTa] Batch classification error: %s", e)
            # Fill remainder with None for fallback
            while len(results) < len(texts):
                results.append(None)

        return results

    def _map_probs_to_emotions(self, probs: Any) -> Dict[str, Any]:
        """
        Map model classification probabilities to standard 5-axis emotion vector.
        Supports 3-class sentiment (neg, neu, pos) and multi-class configurations.
        """
        id2label = getattr(self._model.config, "id2label", {})
        num_classes = len(probs)

        # Standardize labels
        label_probs = {}
        for idx, p in enumerate(probs):
            lbl = id2label.get(idx, f"LABEL_{idx}").lower()
            label_probs[lbl] = float(p)

        # 1. Compute Sentiment Score (-1.0 to +1.0)
        pos_p = 0.0
        neg_p = 0.0
        neu_p = 0.0

        for lbl, p in label_probs.items():
            if any(k in lbl for k in ["pos", "joy", "love", "optimis"]):
                pos_p += p
            elif any(k in lbl for k in ["neg", "anger", "sad", "fear", "hate"]):
                neg_p += p
            elif "neu" in lbl:
                neu_p += p

        # If no explicit label names matched (e.g. LABEL_0, LABEL_1, LABEL_2)
        if pos_p == 0.0 and neg_p == 0.0:
            if num_classes == 3:
                neg_p = float(probs[0])
                neu_p = float(probs[1])
                pos_p = float(probs[2])
            elif num_classes == 2:
                neg_p = float(probs[0])
                pos_p = float(probs[1])

        raw_sentiment = round(float(pos_p - neg_p), 3)
        sentiment_score = max(min(raw_sentiment, 1.0), -1.0)

        # 2. Compute 5-Axis Emotion Vector
        # Supportive tracks positive stance
        supportive = round(float(pos_p), 3)
        # Against tracks negative dissent
        against = round(float(neg_p), 3)
        # Excitement tracks high-valence positivity
        excitement = round(float(pos_p * 0.75 if pos_p > 0.4 else 0.05), 3)
        # Anxiety tracks fear/threat signal
        anxiety = round(float(neg_p * 0.6 if neg_p > 0.4 else 0.02), 3)
        # Sarcasm baseline (refined if contrastive cues present)
        sarcasm = round(float(min(pos_p, neg_p) * 0.5), 3)

        emotion_scores = {
            "sarcasm": sarcasm,
            "anxiety": anxiety,
            "excitement": excitement,
            "supportive": supportive,
            "against": against,
        }

        # Primary emotion
        if supportive > 0.45 and supportive >= against:
            primary_emotion = "supportive"
        elif against > 0.45 and against > supportive:
            primary_emotion = "against"
        elif excitement > 0.5:
            primary_emotion = "excitement"
        elif anxiety > 0.5:
            primary_emotion = "anxiety"
        else:
            primary_emotion = "neutral"

        # Confidence: difference between top two probabilities
        sorted_probs = sorted(probs, reverse=True)
        confidence = round(float(sorted_probs[0] - (sorted_probs[1] if len(sorted_probs) > 1 else 0.0)), 3)

        return {
            "sentiment_score": sentiment_score,
            "primary_emotion": primary_emotion,
            "emotion_scores": emotion_scores,
            "confidence": confidence,
            "tier_provenance": "TIER_2_DEBERTA",
            "model_used": self.model_name,
        }


# Singleton instance
deberta_classifier = DebertaSentimentClassifier()
