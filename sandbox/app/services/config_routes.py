"""
Trinetra // System Configuration Management API.
Reads/writes all system parameters. GUI overrides persist to runtime_config.json.
Provides hot-reloadable settings, connection tests, and system resource telemetry.
"""
import json
import os
import sys
import logging
from pathlib import Path
from typing import Dict, Any, Optional

import psutil
import ipaddress
from urllib.parse import urlparse
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

import config
from app.admin.auth import get_current_user, require_role
from app.db.schemas import User, UserRole


def is_safe_connection_target(url_or_host: str) -> tuple[bool, str]:
    """
    Validates connection target to prevent SSRF against link-local, cloud metadata,
    and prohibited network resources.
    """
    if not url_or_host or not isinstance(url_or_host, str):
        return False, "Target URL or host is empty."
    target = url_or_host.strip()
    if "://" in target:
        if not target.startswith(("http://", "https://")):
            scheme = target.split("://", 1)[0]
            return False, f"Prohibited scheme: {scheme}. Only HTTP/HTTPS permitted."
    else:
        target = f"http://{target}"

    try:
        parsed = urlparse(target)
        if parsed.scheme not in ("http", "https"):
            return False, f"Prohibited scheme: {parsed.scheme}. Only HTTP/HTTPS permitted."
        hostname = (parsed.hostname or "").lower()
        if not hostname:
            return False, "Missing hostname in target URL."

        blocked_hosts = {
            "metadata.google.internal",
            "169.254.169.254",
            "instance-data",
            "metadata",
            "100.100.100.200",
        }
        if hostname in blocked_hosts:
            return False, f"Access to cloud metadata '{hostname}' is strictly prohibited."

        try:
            ip = ipaddress.ip_address(hostname)
            if ip.is_link_local:
                return False, f"Access to link-local IP '{hostname}' (RFC 3927) is prohibited."
            if ip.is_multicast:
                return False, f"Access to multicast IP '{hostname}' is prohibited."
            if ip.is_reserved:
                return False, f"Access to reserved IP '{hostname}' is prohibited."
        except ValueError:
            pass
        return True, ""
    except Exception as e:
        return False, f"Invalid URL: {str(e)}" 

logger = logging.getLogger("trinetra.config_api")
router = APIRouter(prefix="/api/config", tags=["configuration"])

RUNTIME_CONFIG_PATH = Path(config.BASE_DIR) / "runtime_config.json"


def _load_overrides() -> dict:
    if RUNTIME_CONFIG_PATH.exists():
        try:
            return json.loads(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_overrides(data: dict):
    RUNTIME_CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    config.reload_runtime_overrides()


def _mask(value: str) -> str:
    if not value:
        return ""
    s = str(value)
    if len(s) < 8:
        return "••••"
    return s[:4] + "••••" + s[-4:]


# ─── Configuration Section Metadata ──────────────────────────────────────────

CONFIG_SECTIONS = {
    "llm": {
        "label": "Local LLM Inference",
        "description": "LM Studio, Ollama, or vLLM endpoint used for classification, entity extraction, and RAG chat.",
        "fields": {
            "base_url": {"attr": "LLM_BASE_URL", "type": "str", "label": "Server URL", "default": "http://127.0.0.1:1234/v1"},
            "pipeline_model": {"attr": "LLM_PIPELINE_MODEL", "type": "str", "label": "Pipeline Model", "default": "qwen/qwen3.5-9b"},
            "chat_model": {"attr": "LLM_CHAT_MODEL", "type": "str", "label": "Chat Model", "default": "qwen/qwen3.5-9b"},
            "temperature": {"attr": "LLM_TEMPERATURE", "type": "float", "label": "Temperature", "min": 0.0, "max": 2.0, "step": 0.05, "default": 0.25},
            "max_tokens": {"attr": "LLM_MAX_TOKENS", "type": "int", "label": "Max Output Tokens", "min": 50, "max": 4096, "step": 50, "default": 400},
        }
    },
    "groq": {
        "label": "Groq Cloud LPU Acceleration",
        "description": "High-throughput cloud inference for real-time trend synthesis and classification.",
        "fields": {
            "api_key": {"attr": "GROQ_API_KEY", "type": "secret", "label": "Groq API Key", "default": ""},
            "base_url": {"attr": "GROQ_BASE_URL", "type": "str", "label": "API Endpoint", "default": "https://api.groq.com/openai/v1"},
            "model": {"attr": "GROQ_MODEL", "type": "str", "label": "Model Name", "default": "qwen/qwen3.8-27b"},
            "temperature": {"attr": "GROQ_TEMPERATURE", "type": "float", "label": "Temperature", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.25},
            "max_tokens": {"attr": "GROQ_MAX_TOKENS", "type": "int", "label": "Max Output Tokens", "min": 50, "max": 2048, "step": 50, "default": 400},
        }
    },
    "database": {
        "label": "Database & Vector Store",
        "description": "Connection parameters for PostgreSQL, Qdrant Vector Store, and FalkorDB Graph.",
        "fields": {
            "database_url": {"attr": "DATABASE_URL", "type": "readonly", "label": "PostgreSQL URL", "default": "postgresql+asyncpg://..."},
            "qdrant_url": {"attr": "QDRANT_URL", "type": "str", "label": "Qdrant URL", "default": "http://localhost:6333"},
            "qdrant_collection": {"attr": "QDRANT_COLLECTION", "type": "str", "label": "Qdrant Collection", "default": "trinetra_intel"},
            "embedding_model": {"attr": "EMBEDDING_MODEL", "type": "str", "label": "Embedding Model", "default": "all-MiniLM-L6-v2"},
            "falkordb_host": {"attr": "FALKORDB_HOST", "type": "str", "label": "FalkorDB Host", "default": "localhost"},
            "falkordb_port": {"attr": "FALKORDB_PORT", "type": "int", "label": "FalkorDB Port", "min": 1, "max": 65535, "default": 6379},
            "falkordb_graph_name": {"attr": "FALKORDB_GRAPH_NAME", "type": "str", "label": "FalkorDB Graph", "default": "social_sherlock"},
        }
    },
    "scheduler": {
        "label": "Background Scheduler & Streams",
        "description": "Cadence and intervals for autonomous pipeline crawls and real-time trend sweeps.",
        "fields": {
            "crawl_interval_min": {"attr": "CRAWL_INTERVAL_MIN", "type": "int", "label": "Target Crawl Interval (min)", "min": 5, "max": 1440, "step": 5, "default": 60},
            "trend_interval_min": {"attr": "TREND_INTERVAL_MIN", "type": "int", "label": "Trend Detection Interval (min)", "min": 1, "max": 120, "step": 1, "default": 15},
            "streaming_poll_sec": {"attr": "STREAMING_POLL_SEC", "type": "int", "label": "Streaming Daemon Poll (sec)", "min": 30, "max": 7200, "step": 30, "default": 900},
        }
    },
    "trends": {
        "label": "Semantic Trend Hyperparameters",
        "description": "Clustering thresholds, momentum weights, and rate limiting for the trend detection engine.",
        "fields": {
            "cosine_threshold": {"attr": "TREND_COSINE_THRESHOLD", "type": "float", "label": "Cosine Similarity Cutoff (tau)", "min": 0.4, "max": 0.95, "step": 0.02, "default": 0.76},
            "ewma_beta": {"attr": "TREND_EWMA_BETA", "type": "float", "label": "EWMA Momentum Weight (beta)", "min": 0.5, "max": 0.99, "step": 0.01, "default": 0.92},
            "burst_z_threshold": {"attr": "TREND_BURST_Z", "type": "float", "label": "Burst Anomaly Z-Score", "min": 1.0, "max": 5.0, "step": 0.2, "default": 3.0},
            "macro_agglom_threshold": {"attr": "TREND_MACRO_THRESHOLD", "type": "float", "label": "Macro Agglomeration Cutoff", "min": 0.2, "max": 0.7, "step": 0.02, "default": 0.38},
            "groq_semaphore": {"attr": "GROQ_SEMAPHORE_LIMIT", "type": "int", "label": "Groq Max Parallel Calls", "min": 1, "max": 10, "step": 1, "default": 4},
        }
    },
    "sentiment": {
        "label": "3-Tier Multi-Dimensional Sentiment",
        "description": "Cascading architecture: Tier 1 (Heuristics) -> Tier 2 (DeBERTa-v3) -> Tier 3 (Cognitive LLM).",
        "fields": {
            "tier_mode": {"attr": "SENTIMENT_TIER_MODE", "type": "str", "label": "Tier Routing Mode", "default": "HYBRID_3TIER"},
            "deberta_model": {"attr": "DEBERTA_MODEL_NAME", "type": "str", "label": "DeBERTa Model Name", "default": "microsoft/deberta-v3-small"},
            "deberta_device": {"attr": "DEBERTA_DEVICE", "type": "str", "label": "Inference Device (cuda/cpu)", "default": "cuda"},
            "deberta_batch_size": {"attr": "DEBERTA_BATCH_SIZE", "type": "int", "label": "DeBERTa Batch Size", "min": 1, "max": 128, "default": 32},
            "ambiguity_threshold": {"attr": "DEBERTA_AMBIGUITY_THRESHOLD", "type": "float", "label": "Tier 2 Ambiguity Threshold", "min": 0.05, "max": 0.5, "step": 0.05, "default": 0.25},
            "always_evaluate_parents": {"attr": "DEBERTA_ALWAYS_EVALUATE_PARENTS", "type": "bool", "label": "Always Evaluate Parent Posts on Tier 2", "default": True},
            "llm_enabled": {"attr": "LLM_SENTIMENT_ENABLED", "type": "bool", "label": "Enable Tier 3 LLM Reasoning", "default": True},
            "conflict_delta": {"attr": "LLM_SENTIMENT_CONFLICT_DELTA", "type": "float", "label": "Tier 3 Conflict Delta (|T1 - T2|)", "min": 0.3, "max": 1.5, "step": 0.05, "default": 0.75},
            "max_items_per_job": {"attr": "LLM_SENTIMENT_MAX_ITEMS_PER_JOB", "type": "int", "label": "Max LLM Invocations Per Job", "min": 5, "max": 100, "default": 25},
        }
    },
    "crawler": {
        "label": "Web Crawler & Anti-Bot",
        "description": "General web spider concurrency, timeouts, and depth restrictions.",
        "fields": {
            "max_concurrent": {"attr": "MAX_CONCURRENT_CRAWLS", "type": "int", "label": "Max Concurrent Crawls", "min": 1, "max": 20, "default": 5},
            "timeout_ms": {"attr": "CRAWL_TIMEOUT_MS", "type": "int", "label": "Crawl Timeout (ms)", "min": 5000, "max": 120000, "step": 5000, "default": 30000},
            "screenshot_enabled": {"attr": "SCREENSHOT_ENABLED", "type": "bool", "label": "Capture Screenshots", "default": True},
            "max_spider_depth": {"attr": "MAX_SPIDER_DEPTH", "type": "int", "label": "Max Spider Depth", "min": 1, "max": 5, "default": 2},
            "proxy_url": {"attr": "PROXY_URL", "type": "str", "label": "Egress Proxy URL", "default": ""},
        }
    },
    "credentials": {
        "label": "Social Platform Credentials",
        "description": "Authentication tokens and API keys for official and session-based ingestion.",
        "fields": {
            "instagram_session_id": {"attr": "INSTAGRAM_SESSION_ID", "type": "secret", "label": "Instagram sessionid", "default": ""},
            "facebook_c_user": {"attr": "FACEBOOK_C_USER", "type": "secret", "label": "Facebook c_user", "default": ""},
            "facebook_xs": {"attr": "FACEBOOK_XS", "type": "secret", "label": "Facebook xs", "default": ""},
            "reddit_client_id": {"attr": "REDDIT_CLIENT_ID", "type": "secret", "label": "Reddit Client ID", "default": ""},
            "reddit_client_secret": {"attr": "REDDIT_CLIENT_SECRET", "type": "secret", "label": "Reddit Client Secret", "default": ""},
            "telegram_api_id": {"attr": "TELEGRAM_API_ID", "type": "secret", "label": "Telegram API ID", "default": ""},
            "telegram_api_hash": {"attr": "TELEGRAM_API_HASH", "type": "secret", "label": "Telegram API Hash", "default": ""},
            "telegram_phone": {"attr": "TELEGRAM_PHONE", "type": "secret", "label": "Telegram Phone Number", "default": ""},
            "youtube_api_key": {"attr": "YOUTUBE_API_KEY", "type": "secret", "label": "YouTube Data API Key", "default": ""},
            "discord_token": {"attr": "DISCORD_TOKEN", "type": "secret", "label": "Discord Bot Token", "default": ""},
        }
    },
    "fleet": {
        "label": "Osam ScrapeFleet Orchestration",
        "description": "Integration endpoint and operational thresholds for the multi-platform scraping fleet.",
        "fields": {
            "fleet_url": {"attr": "OSAM_FLEET_URL", "type": "str", "label": "Osam Fleet Backend URL", "default": "http://localhost:8080"},
        }
    }
}


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.get("/all")
async def get_all_config():
    """Return all configuration sections with field definitions and current values."""
    overrides = _load_overrides()
    result = {}
    for section_id, meta in CONFIG_SECTIONS.items():
        fields = {}
        for field_key, field_meta in meta["fields"].items():
            override_val = overrides.get(section_id, {}).get(field_key)
            actual_val = override_val
            if actual_val is None:
                actual_val = getattr(config, field_meta["attr"], field_meta.get("default"))

            is_secret = field_meta["type"] == "secret"
            is_readonly = field_meta["type"] == "readonly"

            fields[field_key] = {
                **field_meta,
                "value": _mask(str(actual_val)) if (is_secret or is_readonly) and actual_val else actual_val,
                "has_value": bool(actual_val),
                "is_overridden": override_val is not None,
            }
        result[section_id] = {
            "id": section_id,
            "label": meta["label"],
            "description": meta.get("description", ""),
            "fields": fields,
        }
    return result


@router.get("/system-info")
async def get_system_telemetry():
    """System hardware and resource utilization telemetry."""
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(os.path.abspath(config.BASE_DIR))

        return {
            "cpu_percent": cpu_percent,
            "cpu_count": psutil.cpu_count(logical=True),
            "memory": {
                "total_gb": round(mem.total / (1024 ** 3), 2),
                "used_gb": round(mem.used / (1024 ** 3), 2),
                "percent": mem.percent,
            },
            "disk": {
                "total_gb": round(disk.total / (1024 ** 3), 2),
                "free_gb": round(disk.free / (1024 ** 3), 2),
                "percent": disk.percent,
            },
            "python_version": sys.version.split()[0],
            "os": os.name,
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/{section}")
async def get_config_section(section: str):
    """Return a single configuration section."""
    if section not in CONFIG_SECTIONS:
        raise HTTPException(404, f"Unknown config section: {section}")
    overrides = _load_overrides()
    meta = CONFIG_SECTIONS[section]
    fields = {}
    for field_key, field_meta in meta["fields"].items():
        override_val = overrides.get(section, {}).get(field_key)
        actual_val = override_val if override_val is not None else getattr(config, field_meta["attr"], field_meta.get("default"))
        is_secret = field_meta["type"] == "secret"
        is_readonly = field_meta["type"] == "readonly"
        fields[field_key] = {
            **field_meta,
            "value": _mask(str(actual_val)) if (is_secret or is_readonly) and actual_val else actual_val,
            "has_value": bool(actual_val),
            "is_overridden": override_val is not None,
        }
    return {
        "id": section,
        "label": meta["label"],
        "description": meta.get("description", ""),
        "fields": fields,
    }


class ConfigUpdateRequest(BaseModel):
    values: Dict[str, Any]


@router.patch("/{section}", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def update_config_section(section: str, update: ConfigUpdateRequest):
    """Update configuration values for a section and persist to runtime_config.json."""
    if section not in CONFIG_SECTIONS:
        raise HTTPException(404, f"Unknown config section: {section}")

    spec = CONFIG_SECTIONS[section]
    overrides = _load_overrides()
    if section not in overrides:
        overrides[section] = {}

    applied = []
    for key, value in update.values.items():
        if key not in spec["fields"]:
            continue
        field = spec["fields"][key]
        if field["type"] == "readonly":
            continue

        # If secret was unchanged (sent masked value back), skip
        if field["type"] == "secret" and isinstance(value, str) and "••••" in value:
            continue

        # Type conversion & range validation
        if field["type"] == "int":
            try:
                value = int(value)
            except Exception:
                raise HTTPException(400, f"Field '{key}' must be an integer.")
            if "min" in field and value < field["min"]:
                raise HTTPException(400, f"Field '{key}' must be >= {field['min']}.")
            if "max" in field and value > field["max"]:
                raise HTTPException(400, f"Field '{key}' must be <= {field['max']}.")
        elif field["type"] == "float":
            try:
                value = float(value)
            except Exception:
                raise HTTPException(400, f"Field '{key}' must be a number.")
            if "min" in field and value < field["min"]:
                raise HTTPException(400, f"Field '{key}' must be >= {field['min']}.")
            if "max" in field and value > field["max"]:
                raise HTTPException(400, f"Field '{key}' must be <= {field['max']}.")
        elif field["type"] == "bool":
            value = bool(value)
        else:
            value = str(value).strip()
            # Validate URL parameters against SSRF
            if key in ("base_url", "fleet_url", "qdrant_url", "proxy_url"):
                safe, reason = is_safe_connection_target(value)
                if not safe:
                    raise HTTPException(400, f"Unsafe target URL for '{key}': {reason}")

        overrides[section][key] = value
        if hasattr(config, field["attr"]):
            setattr(config, field["attr"], value)
        applied.append(key)

    _save_overrides(overrides)
    logger.info(f"[ConfigAPI] Updated section '{section}': {applied}")
    return {"status": "saved", "section": section, "applied": applied}


@router.post("/reset/{section}", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def reset_config_section(section: str):
    """Reset a section to its .env defaults by deleting its overrides."""
    overrides = _load_overrides()
    if section == "all":
        if RUNTIME_CONFIG_PATH.exists():
            RUNTIME_CONFIG_PATH.unlink()
        config.reload_runtime_overrides()
        return {"status": "reset", "section": "all"}

    if section in overrides:
        del overrides[section]
        _save_overrides(overrides)
    return {"status": "reset", "section": section}


@router.post("/restart-scheduler", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def restart_scheduler():
    """Restart APScheduler with updated intervals."""
    try:
        from app.scheduler import stop_scheduler, start_scheduler
        stop_scheduler()
        start_scheduler(interval_minutes=config.CRAWL_INTERVAL_MIN, run_immediately=False)
        return {
            "status": "restarted",
            "crawl_interval_min": config.CRAWL_INTERVAL_MIN,
            "trend_interval_min": config.TREND_INTERVAL_MIN,
        }
    except Exception as e:
        logger.error(f"[ConfigAPI] Scheduler restart error: {e}")
        raise HTTPException(500, f"Failed to restart scheduler: {str(e)}")


@router.post("/test-connection/{service}", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def test_service_connection(service: str):
    """Live connectivity verification for core services."""
    import httpx

    service = service.lower().strip()
    try:
        if service == "llm":
            safe, reason = is_safe_connection_target(config.LLM_BASE_URL)
            if not safe:
                return {"status": "error", "detail": f"Target blocked: {reason}"}
            async with httpx.AsyncClient(timeout=4.0) as client:
                r = await client.get(f"{config.LLM_BASE_URL}/models")
                if r.status_code == 200:
                    models = [m.get("id") for m in r.json().get("data", [])]
                    return {"status": "connected", "latency_ms": int(r.elapsed.total_seconds() * 1000), "models": models[:4]}
                return {"status": "error", "code": r.status_code, "detail": r.text[:200]}

        elif service == "groq":
            if not config.GROQ_API_KEY:
                return {"status": "error", "detail": "GROQ_API_KEY is not configured."}
            async with httpx.AsyncClient(timeout=4.0) as client:
                r = await client.get(
                    f"{config.GROQ_BASE_URL}/models",
                    headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"}
                )
                if r.status_code == 200:
                    return {"status": "connected", "latency_ms": int(r.elapsed.total_seconds() * 1000)}
                return {"status": "error", "code": r.status_code, "detail": r.text[:200]}

        elif service == "postgresql":
            from app.db.database import AsyncSessionLocal
            from sqlalchemy import text
            async with AsyncSessionLocal() as session:
                await session.execute(text("SELECT 1"))
            return {"status": "connected", "detail": "PostgreSQL 16 connection established"}

        elif service == "qdrant":
            safe, reason = is_safe_connection_target(config.QDRANT_URL)
            if not safe:
                return {"status": "error", "detail": f"Target blocked: {reason}"}
            async with httpx.AsyncClient(timeout=3.0) as client:
                r = await client.get(f"{config.QDRANT_URL}/collections/{config.QDRANT_COLLECTION}")
                if r.status_code == 200:
                    data = r.json().get("result", {})
                    vectors_count = data.get("vectors_count", 0)
                    return {"status": "connected", "vectors_count": vectors_count, "collection": config.QDRANT_COLLECTION}
                return {"status": "degraded", "code": r.status_code}

        elif service == "falkordb":
            from app.db.falkordb_client import falkordb_client
            stats = falkordb_client.get_graph_stats()
            return {"status": "connected", "stats": stats}

        elif service == "fleet":
            safe, reason = is_safe_connection_target(config.OSAM_FLEET_URL)
            if not safe:
                return {"status": "error", "detail": f"Target blocked: {reason}"}
            async with httpx.AsyncClient(timeout=3.0) as client:
                r = await client.get(f"{config.OSAM_FLEET_URL}/api/jobs")
                if r.status_code == 200:
                    return {"status": "connected", "fleet_url": config.OSAM_FLEET_URL}
                return {"status": "error", "code": r.status_code}

        elif service in ("deberta", "deberta-v3", "transformer"):
            from app.services.analysis.deberta_classifier import deberta_classifier
            status = deberta_classifier.get_status()
            test_res = deberta_classifier.classify_text("This breakthrough marks a revolutionary achievement for the platform.")
            return {
                "status": "connected" if test_res is not None else "standby",
                "telemetry": status,
                "benchmark_sample": test_res,
            }

        else:
            raise HTTPException(400, f"Unsupported service for test: {service}")

    except Exception as e:
        return {"status": "offline", "error": str(e)}



