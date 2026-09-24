import os
from dotenv import load_dotenv

# Load .env file if it exists
load_dotenv()

# Proxies
PROXY_URL = os.getenv("PROXY_URL", None)

# Persistence & Storage
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SESSION_DIR = os.path.join(BASE_DIR, "sessions")
DEFAULT_OUTPUT_DIR = os.path.join(BASE_DIR, "data")
SESSION_DIR = os.getenv("SESSION_DIR", DEFAULT_SESSION_DIR)
OUTPUT_DIR = os.getenv("OUTPUT_DIR", DEFAULT_OUTPUT_DIR)

# Scrape settings
MAX_POSTS = int(os.getenv("MAX_POSTS", "12"))
MAX_COMMENTS = int(os.getenv("MAX_COMMENTS", "10"))
HEADLESS = os.getenv("HEADLESS", "True").lower() in ("true", "1", "yes")
DOWNLOAD_MEDIA = os.getenv("DOWNLOAD_MEDIA", "True").lower() in ("true", "1", "yes")
OUTPUT_FORMAT = os.getenv("OUTPUT_FORMAT", "json")  # json, csv, or both

# Concurrency & Pool settings
MAX_CONCURRENT_WORKERS = int(os.getenv("MAX_CONCURRENT_WORKERS", "3"))
COOKIE_COOLDOWN_SEC = float(os.getenv("COOKIE_COOLDOWN_SEC", "15.0"))

# Randomised Delays
REQUEST_DELAY_MIN = float(os.getenv("REQUEST_DELAY_MIN", "3.0"))
REQUEST_DELAY_MAX = float(os.getenv("REQUEST_DELAY_MAX", "8.0"))

# Rotated User Agents (bundled list of 10 real Chrome UA strings)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36"
]

# ─── Phase 0: Platform Tiering ───
PLATFORM_TIERS = {
    "hard": ["instagram", "facebook", "x", "twitter"],
    "easy": ["reddit", "telegram", "youtube", "news"],
}

PLATFORM_ALIASES = {
    "ig": "instagram",
    "insta": "instagram",
    "fb": "facebook",
    "twitter": "x",
    "tg": "telegram",
    "yt": "youtube",
}

def normalize_platform_name(platform: str) -> str:
    """Normalize platform name or alias to canonical name."""
    p = (platform or "").strip().lower()
    return PLATFORM_ALIASES.get(p, p)

def get_platform_tier(platform: str) -> str:
    """
    Return tier for platform ('hard' or 'easy').
    'hard': Instagram, X/Twitter, Facebook (strict anti-bot, login walls, session rotation)
    'easy': Reddit, Telegram, YouTube, News (public/stable DOM/APIs)
    Defaults to 'easy' for unrecognized platforms.
    """
    p = normalize_platform_name(platform)
    for tier, platforms in PLATFORM_TIERS.items():
        if p in platforms:
            return tier
    return "easy"

def is_hard_platform(platform: str) -> bool:
    """Return True if platform is in the 'hard' tier requiring strict reliability & anti-bot mechanisms."""
    return get_platform_tier(platform) == "hard"

def is_easy_platform(platform: str) -> bool:
    """Return True if platform is in the 'easy' tier."""
    return get_platform_tier(platform) == "easy"

# ─── Phase 1: Telemetry Settings ───
TELEMETRY_ENABLED = os.getenv("TELEMETRY_ENABLED", "True").lower() in ("true", "1", "yes")
TELEMETRY_DB_DIR = os.getenv("TELEMETRY_DB_DIR", OUTPUT_DIR)

# ─── Phase 3: LLM Sentry Settings (Groq) ───
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LLM_SENTRY_MODEL = os.getenv("LLM_SENTRY_MODEL", "llama-3.3-70b-versatile")
LLM_SENTRY_ENABLED = os.getenv("LLM_SENTRY_ENABLED", "True").lower() in ("true", "1", "yes")
LLM_SENTRY_ALERT_THRESHOLD = float(os.getenv("LLM_SENTRY_ALERT_THRESHOLD", "5.0"))  # % invocation rate

# ─── Phase 4: Session Bundles & Prevention Settings ───
BUNDLE_MAX_REQUESTS_HARD = int(os.getenv("BUNDLE_MAX_REQUESTS_HARD", "50"))
BUNDLE_MAX_REQUESTS_EASY = int(os.getenv("BUNDLE_MAX_REQUESTS_EASY", "200"))
BUNDLE_MAX_AGE_HARD = float(os.getenv("BUNDLE_MAX_AGE_HARD", "1800.0"))   # 30 min (seconds)
BUNDLE_MAX_AGE_EASY = float(os.getenv("BUNDLE_MAX_AGE_EASY", "7200.0"))   # 2 hours (seconds)

