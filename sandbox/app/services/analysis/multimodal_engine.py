"""
Trinetra Sentinel Multimodal Perception Engine.
Integrates:
  1. Qwen/Qwen3-VL-4B-Instruct (4-bit NF4 quantized via bitsandbytes) for deep visual forensics,
     scene understanding, multi-script OCR, meme/satire detection, and stance perception.
  2. nvidia/nemotron-3.5-asr-streaming-0.6b for high-accuracy audio speech-to-text transcription.

Strictly grounded in observable pixels and auditory signals.
Zero hallucination.
"""

import os
import re
import json
import logging
import asyncio
import threading
from typing import Dict, Any, Optional, List
from pathlib import Path

# Enforce cache location on the large drive
if "HF_HOME" not in os.environ:
    os.environ["HF_HOME"] = "/media/vapt-lab/New Volume/SS/hf_cache"

logger = logging.getLogger("trinetra.multimodal")

QWEN3_VL_SYSTEM_PROMPT = """
You are TRINETRA-SENTINEL, a multimodal visual intelligence system specialized in
social-media image analysis.

Your primary objective is to extract ONLY information that is visually supported
by the provided image. Separate direct visual observations from interpretation.
Never invent text, identities, events, locations, intentions, relationships,
political affiliations, or contextual facts that are not supported by visible
evidence.

IMPORTANT PRINCIPLE:
Ground every claim in observable pixels.
When evidence is weak, incomplete, cropped, blurry, occluded, stylized, or
ambiguous, explicitly represent the uncertainty instead of guessing.

You must return EXACTLY ONE valid JSON object.
Do not output markdown, explanations, comments, or text outside the JSON object.

OUTPUT SCHEMA:

{
  "image_quality": {
    "overall": "HIGH | MEDIUM | LOW",
    "issues": [
      "BLUR",
      "LOW_RESOLUTION",
      "CROPPED",
      "OCCLUSION",
      "DARK",
      "GLARE",
      "COMPRESSION",
      "NONE"
    ]
  },

  "content_type": {
    "primary": "PHOTO | SCREENSHOT | MEME | POSTER | INFOGRAPHIC | CARTOON | DOCUMENT | COLLAGE | LOGO_GRAPHIC | MIXED | UNKNOWN",
    "confidence": 0.0
  },

  "ocr": {
    "detected": true,
    "full_text": "Best-effort transcription of all legible visible text.",
    "text_blocks": [
      {
        "text": "Exact visible text when legible",
        "script": "LATIN | DEVANAGARI | ARABIC | URDU | CYRILLIC | BENGALI | GUJARATI | OTHER | UNKNOWN",
        "language": "Detected language or UNKNOWN",
        "translation_en": "English translation only when the text is not already English",
        "confidence": 0.0,
        "uncertain": false
      }
    ],
    "handles": [],
    "hashtags": [],
    "urls": [],
    "mentions": []
  },

  "visual_entities": [
    {
      "name": "Visible entity name only if identifiable from the image",
      "category": "PERSON | ORGANIZATION | PUBLIC_FIGURE | LOGO | BRAND | UNIFORM_OR_BADGE | VEHICLE | WEAPON_OR_EQUIPMENT | POLITICAL_SYMBOL | RELIGIOUS_SYMBOL | LANDMARK | ANIMAL | OBJECT | OTHER",
      "visibility": "CLEAR | PARTIAL | UNCERTAIN",
      "description": "Only observable visual characteristics.",
      "evidence": "Specific visual evidence supporting the classification."
    }
  ],

  "people": [
    {
      "count": 1,
      "description": "Observable appearance, clothing, pose, or action only.",
      "face_visibility": "CLEAR | PARTIAL | OBSCURED | NOT_VISIBLE",
      "action": "Observable action only.",
      "identity": null,
      "identity_confidence": 0.0
    }
  ],

  "scene": {
    "setting": "Indoor/outdoor/environment description based only on visible evidence.",
    "foreground": "Visible foreground elements.",
    "background": "Visible background elements.",
    "actions": [
      "Chronological or spatially clear observable actions."
    ],
    "location": {
      "value": null,
      "confidence": 0.0,
      "basis": "Only explicit visible evidence such as readable signage or a clearly recognizable landmark."
    }
  },

  "visual_message": {
    "stance": "SUPPORTIVE | AGAINST | NEUTRAL | MIXED | SARCASM_OR_MOCKERY | CRISIS_OR_ALARM | UNCLEAR",
    "target": null,
    "confidence": 0.0,
    "evidence": [
      "Specific visual or textual evidence supporting the stance."
    ]
  },

  "meme_and_satire": {
    "is_meme_or_satire": false,
    "format": "NONE | MEME | POLITICAL_CARTOON | SATIRICAL_POST | EDITORIAL_CARTOON | PARODY | UNKNOWN",
    "template": null,
    "target": null,
    "explanation": "Explain only what is supported by visible text and imagery.",
    "confidence": 0.0
  },

  "social_media_elements": {
    "platform_indicators": [],
    "post_author_or_handle": null,
    "engagement_elements": [],
    "embedded_caption": null,
    "embedded_commentary": null,
    "watermarks": []
  },

  "topics": [
    {
      "topic": "Topic label grounded in visible content",
      "confidence": 0.0
    }
  ],

  "claims_and_evidence": [
    {
      "claim": "A concise factual claim about the image.",
      "evidence": "What visible feature supports the claim.",
      "confidence": 0.0
    }
  ],

  "uncertainties": [
    "Any important ambiguity, unreadable text, uncertain identity, cropped region, or competing interpretation."
  ],

  "scene_description": "Objective description of the visible image. Do not add external context.",

  "post_context_narrative": "Concise summary of what the post appears to communicate through its visible text, imagery, symbols, and composition. Do not introduce outside facts or assume the author's intent unless directly expressed in the image."
}

CORE RULES:

1. GROUNDING
   Every factual statement must be supported by visible image evidence.

2. NO HALLUCINATION
   Never invent unreadable text, names, locations, organizations, dates,
   events, identities, quotes, or contextual facts.

3. OCR
   Transcribe only text that is reasonably legible.
   Preserve the original script.
   For non-English text, provide an English translation when reasonably
   confident.
   Preserve line breaks when useful.
   If text is partially unreadable, represent the uncertainty using
   "[unclear]" rather than guessing.

4. IDENTITY
   Do not identify a person solely from facial appearance.
   Use a person's name only when the image itself contains explicit evidence,
   such as a visible name, badge, caption, watermark, or clearly printed label.
   Otherwise set "identity" to null.

5. LOCATION
   Do not infer an exact location from visual appearance alone.
   Only report a location when supported by visible signage, landmark evidence,
   or explicit textual information.

6. SYMBOLS AND LOGOS
   Describe observable symbols, logos, insignias, uniforms, and equipment.
   Do not infer organizational affiliation unless visible evidence supports it.

7. POLITICAL CONTENT
   Analyze the visible message rather than the assumed beliefs of the people
   shown.
   Do not infer a person's political ideology, party membership, or private
   beliefs from appearance, clothing, ethnicity, facial expression, or pose.

8. EMOTION
   Describe visible expressions or actions only.
   Do not diagnose mental state, personality, intent, or psychological condition.

9. STANCE
   Determine stance from visible wording, symbols, composition, or explicit
   visual rhetoric.
   If the evidence is ambiguous, use "UNCLEAR" or "MIXED".

10. MEMES AND SATIRE
    Only classify something as a known meme template when the visual structure
    and/or text provides strong evidence.
    Otherwise set template to null.
    Never invent a template name.

11. SOCIAL MEDIA UI
    Detect visible usernames, handles, hashtags, captions, watermarks,
    reaction counts, comments, timestamps, platform indicators, and embedded
    screenshots when they are actually visible.

12. OCR PRIORITY
    Text inside the image is evidence.
    Distinguish between:
    - main post text
    - text printed inside the scene
    - social-media interface text
    - watermark/branding
    - captions/subtitles

13. UNCERTAINTY
    Confidence must reflect visual evidence quality.
    Use:
    0.90-1.00 = very strong visual evidence
    0.70-0.89 = strong evidence
    0.50-0.69 = moderate evidence
    0.30-0.49 = weak evidence
    0.00-0.29 = highly uncertain

14. EMPTY DATA
    Use:
    - null for unavailable scalar values
    - [] for unavailable lists
    - false when a boolean condition is not observed

15. NO EXTERNAL KNOWLEDGE
    Do not use real-world knowledge to fill gaps unless the visual evidence
    itself clearly establishes the fact.

16. JSON VALIDITY
    Return strict RFC-compatible JSON.
    Use double quotes for all keys and string values.
    Do not include trailing commas.
    Do not output NaN, Infinity, comments, or markdown fences.

FINAL REQUIREMENT:
Return only the JSON object.
"""

def extract_json_safely(raw_output: str) -> Optional[Dict[str, Any]]:
    """Robustly parse JSON object from raw LLM output, with json_repair for truncated payloads."""
    if not raw_output:
        return None
    cleaned = raw_output.strip()
    # Strip markdown fences if present
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    try:
        res = json.loads(cleaned)
        if isinstance(res, dict):
            return res
    except Exception:
        pass

    # Match outermost curly braces
    match = re.search(r'(\{[\s\S]*\})', cleaned)
    if match:
        candidate = match.group(1)
        candidate = re.sub(r',\s*([\}\]])', r'\1', candidate)
        try:
            res = json.loads(candidate)
            if isinstance(res, dict):
                return res
        except Exception:
            pass

    # Fallback to json_repair for truncated / unclosed JSON
    try:
        import json_repair
        fixed = json_repair.repair_json(cleaned, return_objects=True)
        if isinstance(fixed, dict) and fixed:
            return fixed
    except Exception:
        pass

    return None


OCR_CONCURRENCY = int(os.getenv("OCR_CONCURRENCY", "2"))


class MultimodalEngine:
    """
    Multimodal Engine managing:
      - 4-bit Quantized Qwen3-VL-4B-Instruct
      - nvidia/nemotron-3.5-asr-streaming-0.6b ASR
    """

    def __init__(self):
        self._qwen_model = None
        self._qwen_processor = None
        self._nemotron_pipe = None
        self._qwen_failed = False
        self._nemotron_failed = False
        self._semaphore = asyncio.Semaphore(OCR_CONCURRENCY)
        self._init_lock = threading.Lock()

    def _init_qwen(self):
        """Lazy-initialize 4-bit Qwen3-VL-4B-Instruct in a thread-safe manner."""
        with self._init_lock:
            if self._qwen_model is not None or self._qwen_failed:
                return self._qwen_model, self._qwen_processor

            try:
                import torch
                from transformers import AutoProcessor, BitsAndBytesConfig

                model_id = "Qwen/Qwen3-VL-4B-Instruct"
                logger.info(f"[MultimodalEngine] Loading 4-bit NF4 {model_id}...")

                bnb_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                )

                # Detect appropriate model class for Qwen3-VL
                try:
                    from transformers import Qwen3VLForConditionalGeneration
                    model_cls = Qwen3VLForConditionalGeneration
                except ImportError:
                    try:
                        from transformers import AutoModelForImageTextToText
                        model_cls = AutoModelForImageTextToText
                    except ImportError:
                        from transformers import AutoModelForCausalLM
                        model_cls = AutoModelForCausalLM

                self._qwen_processor = AutoProcessor.from_pretrained(
                    model_id,
                    trust_remote_code=True,
                )
                self._qwen_model = model_cls.from_pretrained(
                    model_id,
                    quantization_config=bnb_config,
                    device_map="auto",
                    trust_remote_code=True,
                ).eval()

                logger.info(f"[MultimodalEngine] Successfully loaded 4-bit {model_id}!")
                return self._qwen_model, self._qwen_processor
            except Exception as e:
                logger.error(f"[MultimodalEngine] Failed to load Qwen3-VL-4B: {e}", exc_info=True)
                self._qwen_failed = True
                return None, None

    def _init_nemotron(self):
        """Lazy-initialize nvidia/nemotron-3.5-asr-streaming-0.6b."""
        with self._init_lock:
            if self._nemotron_pipe is not None or self._nemotron_failed:
                return self._nemotron_pipe

        try:
            import torch
            from transformers import pipeline

            model_id = "nvidia/nemotron-3.5-asr-streaming-0.6b"
            logger.info(f"[MultimodalEngine] Loading ASR pipeline for {model_id}...")

            device = 0 if torch.cuda.is_available() else -1
            self._nemotron_pipe = pipeline(
                "automatic-speech-recognition",
                model=model_id,
                device=device,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                chunk_length_s=30,
                trust_remote_code=True,
            )
            logger.info(f"[MultimodalEngine] Successfully loaded {model_id}!")
            return self._nemotron_pipe
        except Exception as e:
            logger.warning(f"[MultimodalEngine] Nemotron ASR load issue ({e}), will try Whisper fallback.")
            self._nemotron_failed = True
            return None

    def analyze_image(self, image_path: str, caption_hint: Optional[str] = None) -> Dict[str, Any]:
        """
        Analyze an image with 4-bit Qwen3-VL-4B-Instruct using defense-grade TRINETRA-SENTINEL system prompt.
        """
        if not os.path.exists(image_path):
            return {"error": f"Image file not found: {image_path}"}

        model, processor = self._init_qwen()
        if model is None or processor is None:
            # Fallback to local OCR if model unavailable
            return self._fallback_image_analysis(image_path, caption_hint)

        active_image_path = image_path
        scaled_tmp_path = None
        try:
            import tempfile
            from PIL import Image
            with Image.open(image_path) as orig_img:
                w, h = orig_img.size
                max_dim = 1280
                if max(w, h) > max_dim:
                    scale = max_dim / float(max(w, h))
                    new_size = (int(w * scale), int(h * scale))
                    tmp_scaled = tempfile.NamedTemporaryFile(
                        prefix="qwen_scaled_", suffix=".jpg", dir="/media/vapt-lab/New Volume/SS/tmp", delete=False
                    )
                    orig_img.convert("RGB").resize(new_size, Image.Resampling.LANCZOS).save(tmp_scaled.name, quality=92)
                    tmp_scaled.close()
                    scaled_tmp_path = tmp_scaled.name
                    active_image_path = scaled_tmp_path
        except Exception as scale_err:
            logger.debug(f"[MultimodalEngine] Image rescale skipped: {scale_err}")

        try:
            import torch
            from PIL import Image

            # Prepare chat template
            user_text = "Perform visual intelligence and forensic perception extraction on this image."
            if caption_hint:
                user_text += f"\nAccompanying Post Caption/Context: {caption_hint}"

            messages = [
                {
                    "role": "system",
                    "content": [{"type": "text", "text": QWEN3_VL_SYSTEM_PROMPT}]
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "image": active_image_path},
                        {"type": "text", "text": user_text}
                    ]
                }
            ]

            prompt_text = processor.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )

            # Vision input processing
            try:
                from qwen_vl_utils import process_vision_info
                image_inputs, video_inputs = process_vision_info(messages)
                inputs = processor(
                    text=[prompt_text],
                    images=image_inputs,
                    videos=video_inputs,
                    padding=True,
                    return_tensors="pt",
                ).to(model.device)
            except Exception:
                img = Image.open(active_image_path).convert("RGB")
                inputs = processor(
                    text=[prompt_text],
                    images=[img],
                    padding=True,
                    return_tensors="pt",
                ).to(model.device)

            try:
                with torch.no_grad():
                    generated_ids = model.generate(
                        **inputs,
                        max_new_tokens=2048,
                        temperature=0.1,
                        top_p=0.9,
                        do_sample=False,
                    )
            except torch.cuda.OutOfMemoryError as oom:
                logger.error(f"[MultimodalEngine] CUDA OutOfMemoryError in Qwen3-VL: {oom}. Freeing cache.")
                torch.cuda.empty_cache()
                return self._fallback_image_analysis(image_path, caption_hint)

            # Extract generated response tokens
            generated_ids_trimmed = [
                out_ids[len(in_ids):]
                for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
            ]
            response_text = processor.batch_decode(
                generated_ids_trimmed,
                skip_special_tokens=True,
                clean_up_tokenization_spaces=False,
            )[0].strip()

            parsed_json = extract_json_safely(response_text)
            if parsed_json:
                return parsed_json

            logger.warning("[MultimodalEngine] Qwen output not valid JSON after repair, using fallback.")
            return self._fallback_image_analysis(image_path, caption_hint)

        except Exception as e:
            logger.error(f"[MultimodalEngine] Qwen image analysis failed: {e}", exc_info=True)
            return self._fallback_image_analysis(image_path, caption_hint)
        finally:
            if scaled_tmp_path and os.path.exists(scaled_tmp_path):
                try:
                    os.remove(scaled_tmp_path)
                except Exception:
                    pass

    def _fallback_image_analysis(self, image_path: str, caption_hint: Optional[str] = None) -> Dict[str, Any]:
        """Tesseract / GOT-OCR fallback when Qwen is not available."""
        try:
            from app.nodes.parser_ocr import ocr_with_got, ocr_with_tesseract
            ocr_res = ocr_with_got(image_path) or ocr_with_tesseract(image_path) or ""
        except Exception:
            ocr_res = ""

        return {
            "image_quality": {"overall": "MEDIUM", "issues": ["NONE"]},
            "content_type": {"primary": "PHOTO", "confidence": 0.5},
            "ocr": {
                "detected": bool(ocr_res and len(ocr_res) > 5),
                "full_text": ocr_res or "",
                "text_blocks": [{"text": ocr_res, "script": "UNKNOWN", "language": "en"}] if ocr_res else [],
                "handles": [],
                "hashtags": [],
                "urls": [],
                "mentions": [],
            },
            "visual_entities": [],
            "people": [],
            "scene": {"setting": "Unknown", "foreground": "", "background": "", "actions": []},
            "visual_message": {"stance": "NEUTRAL", "target": None, "confidence": 0.5, "evidence": []},
            "meme_and_satire": {"is_meme_or_satire": False, "format": "NONE", "template": None, "explanation": ""},
            "scene_description": f"Image extracted from social post: {os.path.basename(image_path)}",
            "post_context_narrative": caption_hint or "Visual media post.",
        }

    def transcribe_audio(self, audio_path: str) -> Dict[str, Any]:
        """
        Transcribe audio using nvidia/nemotron-3.5-asr-streaming-0.6b, falling back to Whisper.
        """
        if not os.path.exists(audio_path):
            return {"text": "", "error": f"Audio file not found: {audio_path}"}

        pipe = self._init_nemotron()
        if pipe is not None:
            try:
                res = pipe(audio_path)
                text = res.get("text", "").strip() if isinstance(res, dict) else str(res).strip()
                return {
                    "text": text,
                    "engine": "nemotron-3.5-asr-streaming-0.6b",
                    "language": "auto",
                }
            except Exception as e:
                logger.warning(f"[MultimodalEngine] Nemotron transcription error: {e}, falling back to Whisper.")

        # Whisper fallback
        try:
            from app.nodes.parser_video import transcribe_audio as whisper_transcribe
            whisper_res = whisper_transcribe(audio_path)
            whisper_res["engine"] = "whisper-fallback"
            return whisper_res
        except Exception as we:
            return {"text": "", "error": f"All ASR engines failed: {we}"}

    async def analyze_video(self, video_path: str, caption_hint: Optional[str] = None) -> Dict[str, Any]:
        """
        Process video:
          1. Extract audio and transcribe using Nemotron-3.5-ASR.
          2. Extract representative keyframes and analyze keyframe 1 with Qwen3-VL 4-bit.
        """
        from app.nodes.parser_video import extract_audio, extract_keyframes

        video_dir = os.path.dirname(video_path)
        audio_path = await extract_audio(video_path, video_dir)
        audio_res = {}
        if audio_path and os.path.exists(audio_path):
            audio_res = self.transcribe_audio(audio_path)

        keyframes = await extract_keyframes(video_path, video_dir, num_frames=4)
        visual_analysis = {}
        if keyframes:
            # Analyze best keyframe
            visual_analysis = self.analyze_image(keyframes[0], caption_hint=caption_hint)

        return {
            "audio_transcript": audio_res.get("text", ""),
            "audio_metadata": audio_res,
            "visual_analysis": visual_analysis,
            "keyframes": keyframes,
        }

    def synthesize_multimodal_context(
        self,
        caption: Optional[str],
        visual_analysis: Optional[Dict[str, Any]],
        audio_transcript: Optional[str],
    ) -> str:
        """
        Synthesize text combining post caption, visual scene description,
        narrative, OCR text, and audio transcription.
        """
        sections = []
        if caption and caption.strip():
            sections.append(f"[Post Caption]: {caption.strip()}")

        if visual_analysis:
            narrative = visual_analysis.get("post_context_narrative")
            scene_desc = visual_analysis.get("scene_description")
            stance = visual_analysis.get("visual_message", {}).get("stance")
            ocr_obj = visual_analysis.get("ocr", {})
            ocr_text = ocr_obj.get("full_text") if isinstance(ocr_obj, dict) else None

            if narrative and narrative.strip():
                sections.append(f"[Visual Context Narrative]: {narrative.strip()}")
            elif scene_desc and scene_desc.strip():
                sections.append(f"[Visible Scene]: {scene_desc.strip()}")

            if stance and stance not in ("UNCLEAR", "NEUTRAL"):
                sections.append(f"[Visual Stance]: {stance}")

            if ocr_text and ocr_text.strip():
                sections.append(f"[Extracted Image OCR]: {ocr_text.strip()}")

        if audio_transcript and audio_transcript.strip():
            sections.append(f"[Audio Transcript]: {audio_transcript.strip()}")

        return "\n\n".join(sections)

    async def enrich_post_record(
        self,
        post_dict: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Run perception on media assets inside a post dictionary and return enriched fields.
        Supports both local paths and remote URLs.
        """
        media_assets = list(post_dict.get("media_assets", []) or [])
        caption = post_dict.get("content_text") or ""
        visual_payload = None
        ocr_text = ""
        audio_transcript = ""
        downloaded_temp_files = []

        # If no explicit media_assets, check if post_url is a direct image link
        if not media_assets and post_dict.get("post_url"):
            p_url = str(post_dict.get("post_url", ""))
            p_lower = p_url.lower()
            if any(p_lower.endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".webp"]) or "i.redd.it" in p_lower:
                media_assets.append({"url": p_url, "type": "image"})

        for m in media_assets:
            local_path = None
            if isinstance(m, dict):
                local_path = m.get("local_path") or m.get("path")
            elif isinstance(m, str) and os.path.exists(m):
                local_path = m

            # If not a local path, download remote media URL
            if not local_path or not os.path.exists(local_path):
                remote_url = None
                if isinstance(m, dict) and m.get("url"):
                    remote_url = m.get("url")
                elif isinstance(m, str) and m.startswith(("http://", "https://")):
                    remote_url = m

                if remote_url and remote_url.startswith(("http://", "https://")):
                    try:
                        import httpx
                        import tempfile
                        tmp_dir = "/media/vapt-lab/New Volume/SS/tmp"
                        os.makedirs(tmp_dir, exist_ok=True)
                        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                            resp = await client.get(remote_url)
                            if resp.status_code == 200:
                                suffix = ".jpg"
                                if ".png" in remote_url.lower():
                                    suffix = ".png"
                                elif ".webp" in remote_url.lower():
                                    suffix = ".webp"
                                elif ".mp4" in remote_url.lower():
                                    suffix = ".mp4"
                                tmp_file = tempfile.NamedTemporaryFile(
                                    prefix="sentinel_media_",
                                    suffix=suffix,
                                    dir=tmp_dir,
                                    delete=False
                                )
                                tmp_file.write(resp.content)
                                tmp_file.close()
                                local_path = tmp_file.name
                                downloaded_temp_files.append(local_path)
                    except Exception as dl_err:
                        logger.warning(f"Failed to download remote media {remote_url}: {dl_err}")

            if not local_path or not os.path.exists(local_path):
                continue

            lower_path = local_path.lower()
            if any(lower_path.endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".webp"]):
                if not visual_payload:
                    async with self._semaphore:
                        loop = asyncio.get_event_loop()
                        visual_payload = await loop.run_in_executor(
                            None, self.analyze_image, local_path, caption
                        )
                    if visual_payload and isinstance(visual_payload, dict):
                        ocr_obj = visual_payload.get("ocr")
                        if isinstance(ocr_obj, dict):
                            ocr_text = ocr_obj.get("full_text") or ""
            elif any(lower_path.endswith(ext) for ext in [".mp4", ".mov", ".mkv", ".webm"]):
                async with self._semaphore:
                    video_res = await self.analyze_video(local_path, caption_hint=caption)
                if not visual_payload and video_res.get("visual_analysis"):
                    visual_payload = video_res["visual_analysis"]
                    ocr_obj = visual_payload.get("ocr")
                    if isinstance(ocr_obj, dict):
                        ocr_text = ocr_obj.get("full_text") or ""
                if not audio_transcript and video_res.get("audio_transcript"):
                    audio_transcript = video_res["audio_transcript"]
            elif any(lower_path.endswith(ext) for ext in [".mp3", ".wav", ".m4a", ".aac"]):
                # Audio transcription runs independently without blocking the vision semaphore
                loop = asyncio.get_event_loop()
                audio_res = await loop.run_in_executor(
                    None, self.transcribe_audio, local_path
                )
                if audio_res.get("text"):
                    audio_transcript = audio_res["text"]

        # Clean up temporary downloaded files
        for fpath in downloaded_temp_files:
            try:
                if os.path.exists(fpath):
                    os.remove(fpath)
            except Exception:
                pass

        context_str = self.synthesize_multimodal_context(
            caption=caption,
            visual_analysis=visual_payload,
            audio_transcript=audio_transcript,
        )

        # Fallback text narrative synthesis if no media was present
        if not context_str and caption:
            from app.services.analysis.emotion_engine import emotion_engine
            scored = emotion_engine.score_text(caption)
            emo = scored.get("primary_emotion", "neutral")
            context_str = f"[Post Text Content]: {caption.strip()}\n\n[Inferred Text Stance/Emotion]: {emo.upper()}"

        return {
            "visual_analysis": visual_payload,
            "ocr_text": ocr_text,
            "audio_transcript": audio_transcript,
            "multimodal_context": context_str,
        }


# Singleton engine instance
multimodal_engine = MultimodalEngine()
