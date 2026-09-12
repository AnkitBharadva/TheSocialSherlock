"""
Trinetra // Unified OSINT Intelligence Platform — Configuration.
All settings loaded from environment variables with sensible defaults.
Dual-profile: Laptop (4GB VRAM) vs Workstation (48GB VRAM) via env overrides.
"""
import os
from pathlib import Path

# ─── Base Paths ───────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = os.getenv("OUTPUT_DIR", str(BASE_DIR / "output"))

# ─── Local LLM (LM Studio / vLLM) ────────────────────────────────────────────
# Laptop profile:  Qwen3.5-9B via LM Studio
# Workstation:     Swap to Qwen2.5-32B-Instruct via env override
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:1234/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "lm-studio")
LLM_PIPELINE_MODEL = os.getenv("LLM_PIPELINE_MODEL", "qwen/qwen3.5-9b")
LLM_CHAT_MODEL = os.getenv("LLM_CHAT_MODEL", "qwen/qwen3.5-9b")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "4096"))

# ─── PostgreSQL (Central Intelligence Vault) ─────────────────────────────────
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://trinetra:trinetra_secret@localhost:5436/trinetra_db"
)
DATABASE_URL_SYNC = os.getenv(
    "DATABASE_URL_SYNC",
    "postgresql://trinetra:trinetra_secret@localhost:5436/trinetra_db"
)

# ─── Qdrant Vector Store ─────────────────────────────────────────────────────
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "trinetra_intel")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "384"))
VECTOR_CHUNK_SIZE = int(os.getenv("VECTOR_CHUNK_SIZE", "512"))
VECTOR_CHUNK_OVERLAP = int(os.getenv("VECTOR_CHUNK_OVERLAP", "50"))

# ─── Whisper (Audio Transcription) ───────────────────────────────────────────
# Laptop: base/small (CPU)  |  Workstation: large-v3 (GPU)
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")

# ─── JWT / Auth ───────────────────────────────────────────────────────────────
JWT_SECRET = os.getenv("JWT_SECRET", "CHANGE_ME_IN_PRODUCTION_trinetra_2026")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))  # 24h

# ─── Crawler Settings ────────────────────────────────────────────────────────
MAX_CONCURRENT_CRAWLS = int(os.getenv("MAX_CONCURRENT_CRAWLS", "5"))
CRAWL_TIMEOUT_MS = int(os.getenv("CRAWL_TIMEOUT_MS", "30000"))
SCREENSHOT_ENABLED = os.getenv("SCREENSHOT_ENABLED", "true").lower() == "true"
MAX_SPIDER_DEPTH = int(os.getenv("MAX_SPIDER_DEPTH", "2"))
DOMAIN_RESTRICT = os.getenv("DOMAIN_RESTRICT", "true").lower() == "true"
PROXY_URL = os.getenv("PROXY_URL", "")
TOR_SOCKS_HOST = os.getenv("TOR_SOCKS_HOST", "127.0.0.1")

# ─── Social Platform Credentials (set via .env file) ─────────────────────────
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
TELEGRAM_API_ID = os.getenv("TELEGRAM_API_ID", "")
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")
TELEGRAM_PHONE = os.getenv("TELEGRAM_PHONE", "")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
INSTAGRAM_SESSION_ID = os.getenv("INSTAGRAM_SESSION_ID", "")
FACEBOOK_C_USER = os.getenv("FACEBOOK_C_USER", "")
FACEBOOK_XS = os.getenv("FACEBOOK_XS", "")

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
