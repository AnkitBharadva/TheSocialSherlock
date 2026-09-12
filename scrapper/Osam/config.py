import os
from dotenv import load_dotenv

# Load .env file if it exists
load_dotenv()

# Proxies
PROXY_URL = os.getenv("PROXY_URL", None)

# Persistence & Storage
SESSION_DIR = os.getenv("SESSION_DIR", "./sessions")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./data")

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
