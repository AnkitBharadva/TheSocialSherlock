"""
Social Sherlock // AI-Driven Social Media Intelligence Platform — Configuration.
All settings loaded from environment variables with sensible defaults,
and dynamically overridden by runtime_config.json when configured via GUI.
Dual-profile: Laptop (4GB VRAM) vs Workstation (48GB VRAM) via env overrides.
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv

# ─── Base Paths & Environment ────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", str(BASE_DIR / "output"))

# ─── Runtime Config Overlay (GUI-set overrides from runtime_config.json) ─────
RUNTIME_CONFIG_PATH = BASE_DIR / "runtime_config.json"
_runtime_overrides = {}
if RUNTIME_CONFIG_PATH.exists():
    try:
        _runtime_overrides = json.loads(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass


def _rc(section: str, key: str, fallback=None):
    """Get value from runtime_config.json overrides, or fallback."""
    return _runtime_overrides.get(section, {}).get(key, fallback)


def reload_runtime_overrides():
    """Reload runtime_config.json in-memory."""
    global _runtime_overrides
    if RUNTIME_CONFIG_PATH.exists():
        try:
            _runtime_overrides = json.loads(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            _runtime_overrides = {}
    else:
        _runtime_overrides = {}


# ─── Local LLM (LM Studio / vLLM) ────────────────────────────────────────────
# Laptop profile:  Qwen3.5-9B via LM Studio
# Workstation:     Swap to Qwen2.5-32B-Instruct via env override
LLM_BASE_URL = _rc("llm", "base_url", os.getenv("LLM_BASE_URL", "http://127.0.0.1:1234/v1"))
LLM_API_KEY = _rc("llm", "api_key", os.getenv("LLM_API_KEY", "lm-studio"))
LLM_PIPELINE_MODEL = _rc("llm", "pipeline_model", os.getenv("LLM_PIPELINE_MODEL", "qwen/qwen3.5-9b"))
LLM_CHAT_MODEL = _rc("llm", "chat_model", os.getenv("LLM_CHAT_MODEL", "qwen/qwen3.5-9b"))
LLM_TEMPERATURE = float(_rc("llm", "temperature", os.getenv("LLM_TEMPERATURE", "0.25")))
LLM_MAX_TOKENS = int(_rc("llm", "max_tokens", os.getenv("LLM_MAX_TOKENS", "400")))

# ─── Groq Cloud LPU (High-Speed Master Trend Synthesis) ─────────────────────
GROQ_API_KEY = _rc("groq", "api_key", os.getenv("GROQ_API_KEY", ""))
GROQ_BASE_URL = _rc("groq", "base_url", os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"))
GROQ_MODEL = _rc("groq", "model", os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"))
GROQ_TEMPERATURE = float(_rc("groq", "temperature", os.getenv("GROQ_TEMPERATURE", "0.25")))
GROQ_MAX_TOKENS = int(_rc("groq", "max_tokens", os.getenv("GROQ_MAX_TOKENS", "400")))

# ─── PostgreSQL (Central Intelligence Vault) ─────────────────────────────────
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://trinetra:trinetra_secret@[::1]:5436/trinetra_db"
)
DATABASE_URL_SYNC = os.getenv(
    "DATABASE_URL_SYNC",
    "postgresql://trinetra:trinetra_secret@[::1]:5436/trinetra_db"
)

# ─── Qdrant Vector Store ─────────────────────────────────────────────────────
QDRANT_URL = _rc("database", "qdrant_url", os.getenv("QDRANT_URL", "http://localhost:6333"))
QDRANT_COLLECTION = _rc("database", "qdrant_collection", os.getenv("QDRANT_COLLECTION", "trinetra_intel"))
EMBEDDING_MODEL = _rc("database", "embedding_model", os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"))
EMBEDDING_DIMENSION = int(_rc("database", "embedding_dimension", os.getenv("EMBEDDING_DIMENSION", "384")))
VECTOR_CHUNK_SIZE = int(_rc("database", "chunk_size", os.getenv("VECTOR_CHUNK_SIZE", "512")))
VECTOR_CHUNK_OVERLAP = int(_rc("database", "chunk_overlap", os.getenv("VECTOR_CHUNK_OVERLAP", "50")))

# ─── Neural Reranking & RAG Grounding ─────────────────────────────────────────
RERANKING_MODEL = _rc("database", "reranking_model", os.getenv("RERANKING_MODEL", "ms-marco-MiniLM-L-12-v2"))
RERANKING_TOP_K = int(_rc("database", "reranking_top_k", os.getenv("RERANKING_TOP_K", "6")))
RAG_TEMPERATURE = float(_rc("llm", "rag_temperature", os.getenv("RAG_TEMPERATURE", "0.12")))

# ─── Whisper (Audio Transcription) ───────────────────────────────────────────
# Laptop: base/small (CPU)  |  Workstation: large-v3 (GPU)
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")

# ─── JWT / Auth ───────────────────────────────────────────────────────────────
_raw_jwt = os.getenv("JWT_SECRET")
if not _raw_jwt or _raw_jwt.strip() == "CHANGE_ME_IN_PRODUCTION_trinetra_2026":
    import secrets
    JWT_SECRET = "trinetra_sec_" + secrets.token_hex(24)
else:
    JWT_SECRET = _raw_jwt
RESTRICTED_EGRESS_IP = os.getenv("RESTRICTED_EGRESS_IP", "")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(_rc("auth", "jwt_expire_minutes", os.getenv("JWT_EXPIRE_MINUTES", "1440")))

# ─── Crawler Settings ────────────────────────────────────────────────────────
MAX_CONCURRENT_CRAWLS = int(_rc("crawler", "max_concurrent", os.getenv("MAX_CONCURRENT_CRAWLS", "5")))
CRAWL_TIMEOUT_MS = int(_rc("crawler", "timeout_ms", os.getenv("CRAWL_TIMEOUT_MS", "30000")))
SCREENSHOT_ENABLED = str(_rc("crawler", "screenshot_enabled", os.getenv("SCREENSHOT_ENABLED", "true"))).lower() == "true"
MAX_SPIDER_DEPTH = int(_rc("crawler", "max_spider_depth", os.getenv("MAX_SPIDER_DEPTH", "2")))
DOMAIN_RESTRICT = os.getenv("DOMAIN_RESTRICT", "true").lower() == "true"
PROXY_URL = _rc("crawler", "proxy_url", os.getenv("PROXY_URL", ""))
TOR_SOCKS_HOST = os.getenv("TOR_SOCKS_HOST", "127.0.0.1")

# ─── Social Platform Credentials (set via .env or GUI) ───────────────────────
DISCORD_TOKEN = _rc("credentials", "discord_token", os.getenv("DISCORD_TOKEN", ""))
TELEGRAM_API_ID = _rc("credentials", "telegram_api_id", os.getenv("TELEGRAM_API_ID", ""))
TELEGRAM_API_HASH = _rc("credentials", "telegram_api_hash", os.getenv("TELEGRAM_API_HASH", ""))
TELEGRAM_PHONE = _rc("credentials", "telegram_phone", os.getenv("TELEGRAM_PHONE", ""))
REDDIT_CLIENT_ID = _rc("credentials", "reddit_client_id", os.getenv("REDDIT_CLIENT_ID", ""))
REDDIT_CLIENT_SECRET = _rc("credentials", "reddit_client_secret", os.getenv("REDDIT_CLIENT_SECRET", ""))
YOUTUBE_API_KEY = _rc("credentials", "youtube_api_key", os.getenv("YOUTUBE_API_KEY", ""))
INSTAGRAM_SESSION_ID = _rc("credentials", "instagram_session_id", os.getenv("INSTAGRAM_SESSION_ID", ""))
FACEBOOK_C_USER = _rc("credentials", "facebook_c_user", os.getenv("FACEBOOK_C_USER", ""))
FACEBOOK_XS = _rc("credentials", "facebook_xs", os.getenv("FACEBOOK_XS", ""))

# ─── FalkorDB (Graph Intelligence Engine) ────────────────────────────────────
FALKORDB_HOST = _rc("database", "falkordb_host", os.getenv("FALKORDB_HOST", "localhost"))
FALKORDB_PORT = int(_rc("database", "falkordb_port", os.getenv("FALKORDB_PORT", "6379")))
FALKORDB_GRAPH_NAME = _rc("database", "falkordb_graph_name", os.getenv("FALKORDB_GRAPH_NAME", "social_sherlock"))

# ─── FastAPI ──────────────────────────────────────────────────────────────────
APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", "8000"))
CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://localhost:5173,http://localhost:8000"
).split(",")

# ─── Investigation Cache ─────────────────────────────────────────────────────
CACHE_TTL_HOURS = int(os.getenv("CACHE_TTL_HOURS", "24"))

# ─── Intelligence Swarm Settings ──────────────────────────────────────────────
KEYWORD_MATRIX = os.getenv(
    "KEYWORD_MATRIX",
    "india,politics,geopolitics,tech,cyber,defense,security,economy"
).split(",")
SWARM_MAX_PARALLEL = int(os.getenv("SWARM_MAX_PARALLEL", "10"))

# ─── Scheduler Intervals (GUI-configurable) ──────────────────────────────────
CRAWL_INTERVAL_MIN = int(_rc("scheduler", "crawl_interval_min", os.getenv("CRAWL_INTERVAL_MIN", "60")))
TREND_INTERVAL_MIN = int(_rc("scheduler", "trend_interval_min", os.getenv("TREND_INTERVAL_MIN", "15")))
STREAMING_POLL_SEC = int(_rc("scheduler", "streaming_poll_sec", os.getenv("STREAMING_POLL_SEC", "900")))

# ─── Trend Engine Hyperparameters (GUI-configurable) ─────────────────────────
TREND_COSINE_THRESHOLD = float(_rc("trends", "cosine_threshold", os.getenv("TREND_COSINE_THRESHOLD", "0.76")))
TREND_EWMA_BETA = float(_rc("trends", "ewma_beta", os.getenv("TREND_EWMA_BETA", "0.92")))
TREND_BURST_Z = float(_rc("trends", "burst_z_threshold", os.getenv("TREND_BURST_Z", "3.0")))
TREND_MACRO_THRESHOLD = float(_rc("trends", "macro_agglom_threshold", os.getenv("TREND_MACRO_THRESHOLD", "0.38")))
GROQ_SEMAPHORE_LIMIT = int(_rc("trends", "groq_semaphore", os.getenv("GROQ_SEMAPHORE_LIMIT", "4")))

# ─── Osam ScrapeFleet URL ────────────────────────────────────────────────────
OSAM_FLEET_URL = os.getenv("OSAM_FLEET_URL", "http://localhost:8080")

# ─── 3-Tier Multi-Dimensional Sentiment Configuration ────────────────────────
SENTIMENT_TIER_MODE = _rc("sentiment", "tier_mode", os.getenv("SENTIMENT_TIER_MODE", "HYBRID_3TIER"))
# Tier 2 (DeBERTa-v3)
DEBERTA_MODEL_NAME = _rc("sentiment", "deberta_model", os.getenv("DEBERTA_MODEL_NAME", "microsoft/deberta-v3-small"))
DEBERTA_DEVICE = _rc("sentiment", "deberta_device", os.getenv("DEBERTA_DEVICE", "cuda"))
DEBERTA_BATCH_SIZE = int(_rc("sentiment", "deberta_batch_size", os.getenv("DEBERTA_BATCH_SIZE", "32")))
DEBERTA_AMBIGUITY_THRESHOLD = float(_rc("sentiment", "ambiguity_threshold", os.getenv("DEBERTA_AMBIGUITY_THRESHOLD", "0.25")))
DEBERTA_ALWAYS_EVALUATE_PARENTS = str(_rc("sentiment", "always_evaluate_parents", os.getenv("DEBERTA_ALWAYS_EVALUATE_PARENTS", "true"))).lower() == "true"
# Tier 3 (LLM Cognitive Reasoner)
LLM_SENTIMENT_ENABLED = str(_rc("sentiment", "llm_enabled", os.getenv("LLM_SENTIMENT_ENABLED", "true"))).lower() == "true"
LLM_SENTIMENT_CONFLICT_DELTA = float(_rc("sentiment", "conflict_delta", os.getenv("LLM_SENTIMENT_CONFLICT_DELTA", "0.75")))
LLM_SENTIMENT_MAX_ITEMS_PER_JOB = int(_rc("sentiment", "max_items_per_job", os.getenv("LLM_SENTIMENT_MAX_ITEMS_PER_JOB", "25")))
