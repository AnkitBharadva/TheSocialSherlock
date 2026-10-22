"""
OCR Parser Node — Extracts text from images, screenshots, and PDFs
using GOT-OCR2_0 (local GPU) with Tesseract fallback.
"""
import os
import sys
import time
import base64
import tempfile
from typing import Optional
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from app.graph.state import PipelineState

# Lazy imports to avoid loading heavy models at module level
_got_ocr_model = None
_got_ocr_tokenizer = None
_tesseract_available = None


def _check_tesseract() -> bool:
    """Check if Tesseract is available."""
    global _tesseract_available
    if _tesseract_available is None:
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
            _tesseract_available = True
        except Exception:
            _tesseract_available = False
    return _tesseract_available


def _load_got_ocr():
    """Lazy-load the GOT-OCR2_0 model (GPU required)."""
    global _got_ocr_model, _got_ocr_tokenizer

    if _got_ocr_model is not None:
        return _got_ocr_model, _got_ocr_tokenizer

    try:
        from transformers import AutoModel, AutoTokenizer
        import torch

        model_name = "stepfun-ai/GOT-OCR2_0"
        print(f"[OCR] Loading GOT-OCR2_0 model: {model_name}")

        _got_ocr_tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            trust_remote_code=True,
        )
        _got_ocr_model = AutoModel.from_pretrained(
            model_name,
            trust_remote_code=True,
            low_cpu_mem_usage=True,
            device_map="auto",
            torch_dtype=torch.float16,
        ).eval()

        print("[OCR] GOT-OCR2_0 model loaded successfully!")
        return _got_ocr_model, _got_ocr_tokenizer

    except Exception as e:
        print(f"[OCR] GOT-OCR2_0 failed to load: {e}. Will use Tesseract fallback.")
        _got_ocr_model = False  # Mark as failed
        return None, None


def ocr_with_got(image_path: str) -> str:
    """
    Perform OCR using GOT-OCR2_0 (local GPU model).
    """
    model, tokenizer = _load_got_ocr()
    if model is None or model is False:
        return ""

    try:
        result = model.chat(
            tokenizer,
            image_path,
            ocr_type="ocr",  # plain text OCR
        )
        return result.strip() if result else ""
    except Exception as e:
        print(f"[OCR] GOT-OCR2_0 inference error: {e}")
        return ""


def ocr_with_tesseract(image_path: str) -> str:
    """
    Fallback OCR using Tesseract.
    """
    if not _check_tesseract():
        return ""

    try:
        import pytesseract
        from PIL import Image

        img = Image.open(image_path)

        # Preprocess: convert to grayscale, resize if too small
        img = img.convert("L")
        width, height = img.size
        if width < 500:
            ratio = 500 / width
            img = img.resize((int(width * ratio), int(height * ratio)))

        text = pytesseract.image_to_string(img, lang="eng")
        return text.strip()
    except Exception as e:
        print(f"[OCR] Tesseract error: {e}")
        return ""


def ocr_image(image_path: str) -> str:
    """
    Run OCR on an image file. Tries Multimodal Engine (Qwen3-VL 4-bit) first,
    then GOT-OCR2_0, then Tesseract.
    """
    # Try Multimodal Engine (Qwen3-VL 4-bit)
    try:
        from app.services.analysis.multimodal_engine import multimodal_engine
        result = multimodal_engine.analyze_image(image_path)
        if result and isinstance(result, dict):
            ocr_payload = result.get("ocr", {})
            if isinstance(ocr_payload, dict) and ocr_payload.get("full_text"):
                return ocr_payload["full_text"].strip()
            if result.get("scene_description"):
                return result["scene_description"].strip()
    except Exception as e:
        print(f"[OCR] Multimodal engine perception fallback: {e}")

    # Try GOT-OCR2_0
    text = ocr_with_got(image_path)
    if text:
        return text

    # Fallback to Tesseract
    text = ocr_with_tesseract(image_path)
    if text:
        return text

    return "[OCR] No text could be extracted from this image."


def b64_to_temp_image(b64_data: str) -> Optional[str]:
    """Save base64 image data to a temp file and return the path."""
    try:
        img_bytes = base64.b64decode(b64_data)
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.write(img_bytes)
        tmp.close()
        return tmp.name
    except Exception as e:
        print(f"[OCR] Failed to decode base64 image: {e}")
        return None


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def ocr_parser_node(state: PipelineState) -> dict:
    """
    LangGraph node: Extract text from images/screenshots using OCR.
    Processes the screenshot and any embedded images found by the crawler.
    """
    start = time.time()
    all_text = []
    temp_files = []

    try:
        # 1. Process main screenshot
        screenshot_b64 = state.get("screenshot_b64", "")
        if screenshot_b64:
            tmp_path = b64_to_temp_image(screenshot_b64)
            if tmp_path:
                temp_files.append(tmp_path)
                ocr_text = ocr_image(tmp_path)
                if ocr_text:
                    all_text.append(f"--- Screenshot OCR ---\n{ocr_text}")

        # 2. Process embedded images (download and OCR each)
        raw_media = state.get("raw_media", {})
        image_urls = raw_media.get("images", [])[:10]  # Limit to 10 images

        if image_urls:
            import httpx

            async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
                for i, img_url in enumerate(image_urls):
                    try:
                        if img_url.startswith("data:"):
                            # Data URI
                            b64_part = img_url.split(",", 1)[1] if "," in img_url else ""
                            if b64_part:
                                tmp_path = b64_to_temp_image(b64_part)
                        elif img_url.startswith(("http://", "https://", "//")):
                            if img_url.startswith("//"):
                                img_url = "https:" + img_url
                            resp = await client.get(img_url)
                            if resp.status_code == 200:
                                tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                                tmp.write(resp.content)
                                tmp.close()
                                tmp_path = tmp.name
                            else:
                                continue
                        else:
                            continue

                        if tmp_path:
                            temp_files.append(tmp_path)
                            ocr_text = ocr_image(tmp_path)
                            if ocr_text and len(ocr_text) > 10:
                                all_text.append(f"--- Image {i+1} OCR ---\n{ocr_text}")

                    except Exception as e:
                        print(f"[OCR] Failed to process image {img_url}: {e}")

        # Combine all extracted text
        extracted_text = "\n\n".join(all_text) if all_text else ""

        # Also include any text from prior parsing
        prior_text = state.get("extracted_text", "")
        if prior_text:
            extracted_text = f"{prior_text}\n\n{extracted_text}"

        # Extract entities from OCR text
        from app.nodes.parser_html import extract_entities
        entities = extract_entities(extracted_text)

        duration_ms = int((time.time() - start) * 1000)

        return {
            "parsed_data": {"ocr_results": all_text},
            "extracted_text": extracted_text,
            "extracted_entities": entities,
            "processing_times": {"parser_ocr": duration_ms},
            "logs": [{
                "node": "parser_ocr",
                "status": "completed",
                "images_processed": len(temp_files),
                "text_length": len(extracted_text),
                "duration_ms": duration_ms,
            }],
        }

    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        return {
            "parsed_data": {},
            "extracted_text": state.get("extracted_text", ""),
            "extracted_entities": [],
            "errors": [f"OCR parser error: {str(e)}"],
            "processing_times": {"parser_ocr": duration_ms},
            "logs": [{"node": "parser_ocr", "status": "failed", "error": str(e)}],
        }

    finally:
        # Cleanup temp files
        for f in temp_files:
            try:
                os.unlink(f)
            except Exception:
                pass
