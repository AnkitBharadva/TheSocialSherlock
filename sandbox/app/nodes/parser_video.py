"""
Video/Audio Parser Node — Extracts audio, generates transcripts via Whisper (medium),
and samples key frames using computer vision.
"""
import os
import sys
import time
import asyncio
import tempfile
import subprocess
import base64
from typing import Optional
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.graph.state import PipelineState

# Lazy-loaded Whisper model
_whisper_model = None


def _load_whisper():
    """Lazy-load the Whisper model."""
    global _whisper_model
    if _whisper_model is not None:
        return _whisper_model

    try:
        import whisper
        model_size = config.WHISPER_MODEL  # "medium"
        print(f"[Video] Loading Whisper model: {model_size}")
        _whisper_model = whisper.load_model(model_size)
        print(f"[Video] Whisper {model_size} loaded successfully!")
        return _whisper_model
    except Exception as e:
        print(f"[Video] Failed to load Whisper: {e}")
        _whisper_model = False
        return None


async def download_video(url: str, output_dir: str) -> Optional[str]:
    """
    Download a video using yt-dlp.
    Returns path to downloaded file.
    """
    output_path = os.path.join(output_dir, "video.%(ext)s")

    cmd = [
        "yt-dlp",
        "-f", "worst",  # Smallest format for processing
        "--max-filesize", "500M",
        "-o", output_path,
        "--no-playlist",
        url,
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

        # Find the downloaded file
        for f in os.listdir(output_dir):
            if f.startswith("video."):
                return os.path.join(output_dir, f)

        return None

    except asyncio.TimeoutError:
        print("[Video] Download timed out")
        return None
    except Exception as e:
        print(f"[Video] Download error: {e}")
        return None


async def extract_audio(video_path: str, output_dir: str) -> Optional[str]:
    """
    Extract audio from video using FFmpeg.
    Returns path to WAV file.
    """
    audio_path = os.path.join(output_dir, "audio.wav")

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vn",  # No video
        "-acodec", "pcm_s16le",
        "-ar", "16000",  # 16kHz for Whisper
        "-ac", "1",  # Mono
        audio_path,
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await asyncio.wait_for(proc.communicate(), timeout=60)

        if os.path.exists(audio_path):
            return audio_path
        return None

    except Exception as e:
        print(f"[Video] Audio extraction error: {e}")
        return None


def transcribe_audio(audio_path: str) -> dict:
    """
    Transcribe audio using nvidia/nemotron-3.5-asr-streaming-0.6b via MultimodalEngine,
    falling back to Whisper.
    Returns dict with text, segments, and language.
    """
    try:
        from app.services.analysis.multimodal_engine import multimodal_engine
        asr_res = multimodal_engine.transcribe_audio(audio_path)
        if asr_res and asr_res.get("text"):
            return {
                "text": asr_res["text"].strip(),
                "language": asr_res.get("language", "auto"),
                "engine": asr_res.get("engine", "nemotron"),
                "segments": [],
            }
    except Exception as e:
        print(f"[Video] Multimodal engine ASR error: {e}")

    model = _load_whisper()
    if model is None or model is False:
        return {"text": "", "error": "Whisper model not available"}

    try:
        result = model.transcribe(
            audio_path,
            language=None,  # Auto-detect
            verbose=False,
            fp16=True,  # Use FP16 on GPU
        )

        return {
            "text": result.get("text", "").strip(),
            "language": result.get("language", "unknown"),
            "segments": [
                {
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": seg["text"].strip(),
                }
                for seg in result.get("segments", [])
            ],
        }

    except Exception as e:
        return {"text": "", "error": str(e)}


async def extract_keyframes(video_path: str, output_dir: str, num_frames: int = 8) -> list[str]:
    """
    Extract key frames from video using FFmpeg scene detection.
    Returns list of paths to extracted frame images.
    """
    frames_dir = os.path.join(output_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    # Get video duration first
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path,
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *probe_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        duration = float(stdout.decode().strip())
    except Exception:
        duration = 60  # Assume 60s if probe fails

    # Extract frames at regular intervals
    interval = max(duration / (num_frames + 1), 1)

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", f"fps=1/{interval},scale=640:-1",
        "-frames:v", str(num_frames),
        "-q:v", "2",
        os.path.join(frames_dir, "frame_%04d.jpg"),
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await asyncio.wait_for(proc.communicate(), timeout=60)
    except Exception as e:
        print(f"[Video] Keyframe extraction error: {e}")

    frame_paths = sorted([
        os.path.join(frames_dir, f)
        for f in os.listdir(frames_dir)
        if f.endswith((".jpg", ".png"))
    ])

    return frame_paths


def analyze_frames_with_ocr(frame_paths: list[str]) -> list[dict]:
    """
    Run OCR on extracted key frames to find text in video.
    """
    from app.nodes.parser_ocr import ocr_image

    results = []
    for path in frame_paths:
        try:
            text = ocr_image(path)
            if text and len(text.strip()) > 5:
                results.append({
                    "frame": os.path.basename(path),
                    "text": text.strip(),
                })
        except Exception:
            continue

    return results


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def video_parser_node(state: PipelineState) -> dict:
    """
    LangGraph node: Process video/audio content.
    1. Download video (if URL)
    2. Extract audio → Whisper transcription
    3. Extract key frames → OCR
    """
    start = time.time()
    temp_dir = tempfile.mkdtemp(prefix="osint_video_")

    try:
        current_url = state.get("current_url", "")
        raw_media = state.get("raw_media", {})
        video_urls = raw_media.get("videos", [])
        all_text = []
        all_transcripts = []
        frame_analysis = []

        # Determine what to process
        target_url = None
        if video_urls:
            target_url = video_urls[0]
        elif state.get("platform_type") == "youtube":
            target_url = current_url

        if target_url:
            # Step 1: Download
            print(f"[Video] Downloading: {target_url}")
            video_path = await download_video(target_url, temp_dir)

            if video_path and os.path.exists(video_path):
                # Step 2: Extract audio + transcribe
                print("[Video] Extracting audio...")
                audio_path = await extract_audio(video_path, temp_dir)

                if audio_path:
                    print("[Video] Transcribing with Whisper...")
                    transcript = transcribe_audio(audio_path)
                    all_transcripts.append(transcript)

                    if transcript.get("text"):
                        all_text.append(f"--- Video Transcript ---\n{transcript['text']}")

                # Step 3: Extract key frames
                print("[Video] Extracting key frames...")
                frame_paths = await extract_keyframes(video_path, temp_dir)

                if frame_paths:
                    print(f"[Video] Running OCR on {len(frame_paths)} frames...")
                    frame_analysis = analyze_frames_with_ocr(frame_paths)

                    for fa in frame_analysis:
                        all_text.append(f"--- Frame [{fa['frame']}] Text ---\n{fa['text']}")

        # Combine all text
        extracted_text = "\n\n".join(all_text)

        # Include prior text
        prior_text = state.get("extracted_text", "")
        if prior_text:
            extracted_text = f"{prior_text}\n\n{extracted_text}"

        # Also include any markdown (e.g., YouTube description/comments from crawler)
        raw_md = state.get("raw_markdown", "")
        if raw_md:
            extracted_text = f"{extracted_text}\n\n--- Page Content ---\n{raw_md}"

        from app.nodes.parser_html import extract_entities
        entities = extract_entities(extracted_text)

        duration_ms = int((time.time() - start) * 1000)

        return {
            "parsed_data": {
                "transcripts": all_transcripts,
                "frame_analysis": frame_analysis,
                "video_processed": target_url is not None,
            },
            "extracted_text": extracted_text,
            "extracted_entities": entities,
            "processing_times": {"parser_video": duration_ms},
            "logs": [{
                "node": "parser_video",
                "status": "completed",
                "transcripts": len(all_transcripts),
                "frames_analyzed": len(frame_analysis),
                "text_length": len(extracted_text),
                "duration_ms": duration_ms,
            }],
        }

    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        return {
            "parsed_data": {},
            "extracted_text": state.get("raw_markdown", ""),
            "extracted_entities": [],
            "errors": [f"Video parser error: {str(e)}"],
            "processing_times": {"parser_video": duration_ms},
            "logs": [{"node": "parser_video", "status": "failed", "error": str(e)}],
        }

    finally:
        # Cleanup temp directory
        import shutil
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass
