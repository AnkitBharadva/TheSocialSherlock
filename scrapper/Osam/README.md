# 🛡️ Social Sherlock / ScrapeFleet Commander

> **Version**: 3.5 FLEET | **Status**: Production Stable  
> **Supported Platforms**: 📸 Instagram, 🐦 X (Twitter), 📘 Facebook, 📢 Telegram, 🤖 Reddit  
> **Runtime**: Python 3.10+ with Scrapling, Playwright/Patchright, FastAPI, Uvicorn, and Modern Tech Noir Obsidian Web GUI

---

## 🌟 Overview

**Social Sherlock (ScrapeFleet)** is an enterprise-grade, concurrent multi-platform OSINT and social data extraction framework. It pairs anti-detection browser automation and high-speed internal API interception with a **non-blocking concurrent fleet orchestrator** and a **Stitch-designed Cyber-Industrial Command Center GUI**.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          SCRAPEFLEET COMMAND CENTER                             │
├─────────────────┬─────────────────┬───────────────────┬─────────────────────────┤
│  FLEET STUDIO   │   DATA VAULT    │     PROXY HUB     │       COOKIE POOL       │
│ Multi-Job Deck  │ Target Dossier  │ SOCKS5/HTTP Rot.  │ Multi-Account Mutex L. │
└─────────────────┴─────────────────┴───────────────────┴─────────────────────────┘
```

---

## 🚀 Key Capabilities

### 1. ⚡ Concurrent Multi-Job Fleet Orchestrator
- **Non-Blocking Execution**: Launch and orchestrate multiple simultaneous scraping missions across Instagram, X, Facebook, Telegram, and Reddit concurrently.
- **Dynamic Worker Scaling**: Adjust thread concurrency per mission (1–10 workers) with automatic task queueing, failure recovery, and retry backoff.
- **Live Telemetry & Multiplexer Terminal**: Real-time WebSocket streams with unified or split-column terminal multiplexing, severity log filtering (`ALL`, `INFO`, `WARN`, `ERR`), and performance meters.

### 2. 🌐 Multi-Platform Extraction Engine
- **📸 Instagram**: Multi-agent Producer-Consumer discovery, GraphQL/REST `/api/v1/media/{id}/info/` interception, child comment replies, likers, and HD media.
- **🐦 X (Twitter)**: GraphQL response interceptor, tweet detail threads, quote tweets, sensitive content flags, impressions/views, and source client detection.
- **📘 Facebook**: Resilient XPath/CSS locators, story/post ID parsers, reaction breakdowns, and nested comment chains.
- **📢 Telegram**: Dual-mode ingestion via public web previews (`t.me/s/`) and embed widgets (`?embed=1`), reaction emoji breakdowns, views, and forwarded origin link analysis.
- **🤖 Reddit**: Anonymous JSON endpoint extraction (`/r/{sub}/new.json` & `/comments/{id}.json`), NSFW/18+ interstitial bypass, recursive comment forests, and gallery media.

### 3. 🛡️ Enterprise Security & Anti-Detection Hardening
- **SSRF Defense**: Dual-stack IPv4/IPv6 fail-closed DNS resolution blocking loopback, link-local, private RFC 1918, RFC 4193, and multicast ranges in media downloads.
- **Path Traversal Protection**: Directory containment verified via `Path.is_relative_to()` and atomic file replacements (`os.replace()`).
- **Proxy Credential Masking**: Sanitized proxy output shielding upstream credentials from client exposure.
- **Rate-Limiting & Request Validation**: Bounded pagination and input validation across all REST endpoints.
- **Client-Side URL Neutralization**: `safeUrl()` protocol sanitizer neutralizing `javascript:` and protocol-relative XSS vectors.

### 4. 🗄️ Normalized Canonical Schema
- All platforms normalize data into standardized **Pydantic v2 schemas** (`UserProfile`, `Post`, `Comment`, `MediaItem`, `Engagement`).
- Outputs structured `profile.json`, `post_details.json`, `comments.json`, `posts.csv`, and organized `media/` assets.

---

## 📐 System Architecture

```mermaid
graph TD
    User["👤 Operator (Web GUI / CLI)"]
    
    subgraph "Control Plane"
        GUI["🖥️ FastAPI Web Command Center (gui/server.py)"]
        CLI["💻 CLI Entrypoint (main.py)"]
        Orchestrator["⚡ Fleet Orchestrator (Multi-Job Runner)"]
    end
    
    subgraph "Resource Pool"
        ProxyHub["🌐 Proxy Hub (Round-Robin & Health Check)"]
        CookiePool["🍪 Cookie Pool (Mutex Leases & Cooldowns)"]
    end
    
    subgraph "Scraper Workers (Scrapling & Playwright)"
        IG["📸 Instagram Scraper"]
        X["🐦 X (Twitter) Scraper"]
        FB["📘 Facebook Scraper"]
        TG["📢 Telegram Scraper"]
        RD["🤖 Reddit Scraper"]
    end
    
    subgraph "Storage & Data Vault"
        Models["🏛️ Pydantic v2 Canonical Models"]
        Storage["📁 Safe Storage (Atomic JSON/CSV)"]
        Media["🖼️ SSRF-Protected Media Downloader"]
    end

    User --> GUI
    User --> CLI
    GUI --> Orchestrator
    CLI --> Orchestrator
    
    Orchestrator --> ProxyHub
    Orchestrator --> CookiePool
    
    Orchestrator --> IG & X & FB & TG & RD
    
    IG & X & FB & TG & RD --> Models
    Models --> Storage & Media
```

---

## 🛠️ Quick Start

### 1. Installation
```bash
# Clone the repository
git clone https://github.com/AnkitBharadva/Osam.git
cd Osam

# Create and activate virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser binaries
playwright install chromium
```

### 2. Launch Web Command Center
```bash
# Standalone mode:
python -m gui

# Paired with Social Sherlock Backend (avoids port 8000 conflict):
python -m gui --port 8080
```
Open **[http://127.0.0.1:8080](http://127.0.0.1:8080)** (or `8000` in standalone) in your browser to access the Stitch-powered Cyber OSINT interface.

### 3. CLI Scraping Commands
```bash
# Scrape Instagram Profile with Concurrency
python main.py --platform instagram --target narendramodi --posts 20 --comments 10 --workers 3

# Scrape X (Twitter) Target
python main.py --platform x --target elonmusk --posts 15 --comments 5

# Scrape Telegram Public Channel
python main.py --platform telegram --target durov --posts 25

# Scrape Reddit Community
python main.py --platform reddit --target technology --posts 30 --comments 15

# Scrape Facebook Target
python main.py --platform facebook --target zuck --posts 10
```

---

## 🎛️ Web GUI Workspaces

### 1. 🚀 Fleet Studio
- **Platform Selector**: Instant visual switching between Instagram, X, Facebook, Telegram, and Reddit.
- **Target Vector Switcher**: Single profile target or bulk comma-separated list.
- **Mission Parameters**: Steppers for Post Depth, Comments per Post, Concurrency Slider (1–10 nodes), Media Auto-DL, Proxy Gateway, and Cookie Lease dropdowns.
- **Telemetry Deck**: Active metric cards (`POSTS CAPTURED`, `COMMENTS`, `MEDIA FILES`, `ACTIVE WORKERS`).
- **Real-Time Multiplexer Terminal**: Unified stream and parallel split-column views with severity filtering (`ALL`, `INFO`, `WARN`, `ERR`).

### 2. 🗄️ Data Vault
- **Directory Tree**: Searchable platform archives with live post counters.
- **Cyber Target Dossier**: Avatar with spinning radar HUD, Verified Target pill, bio, and 4 Bento Metric Cards (`FOLLOWERS`, `FOLLOWING`, `TOTAL POSTS`, `ENGAGEMENT RATE`).
- **Post Inspector**: Click any post card to open the post details inspector, caption, embedded quotes, media lightbox gallery, and threaded comments.

### 3. 🌐 Proxy Hub
- **Health Telemetry**: Total, Online (<800ms), Slow (>800ms), and Offline status counters.
- **Rotator Matrix**: Automatic round-robin assignment with credential masking and live testing.
- **Batch Importer**: Bulk import HTTP/HTTPS/SOCKS5 proxies with automatic protocol detection.

### 4. 🍪 Cookie Pool
- **Session Mutex Tracker**: Live status tags (`Available`, `Locked (In Use)`, `Cooling Down`, `Penalty`).
- **Multi-Account Upload**: Direct `.txt` cookie file uploader with per-platform categorization.

---

## 🏛️ Output Directory Structure

All extracted data is stored under the `data/` folder in a normalized, hierarchical layout:

```
data/
└── <platform>/                    # (instagram, x, facebook, reddit, telegram)
    └── <target_handle>/
        ├── profile.json           # Unified UserProfile JSON
        ├── profile_photo.jpg      # Profile Avatar
        ├── posts.csv              # Unified flat CSV for Excel / BI
        └── <post_id>/             # Isolated Post Folder
            ├── post_details.json  # Complete Post Metadata JSON
            ├── comments.json      # Captured Comments List JSON
            └── media/             # Photos & Videos (.jpg, .mp4, etc.)
```

---

## 🔌 REST API Reference

The FastAPI backend provides a full programmatic API:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/scrape` | Launch a new scraping mission |
| `GET` | `/api/jobs` | List all running and finished fleet jobs |
| `GET` | `/api/jobs/{job_id}` | Get status and stats for a specific job |
| `GET` | `/api/jobs/{job_id}/logs` | Retrieve buffered log records for a job |
| `POST` | `/api/jobs/{job_id}/stop` | Abort a running scraping job |
| `POST` | `/api/jobs/stop-all` | Abort all active fleet jobs |
| `GET` | `/api/data/platforms` | List platforms with scraped data |
| `GET` | `/api/data/{platform}` | List scraped targets for a platform |
| `GET` | `/api/data/{platform}/{target}/profile` | Get target's `profile.json` |
| `GET` | `/api/data/{platform}/{target}/posts` | List posts for a target |
| `GET` | `/api/data/{platform}/{target}/post/{post_id}` | Get full post details & comments |
| `GET` | `/api/media/{path:path}` | Stream media file with path traversal check |
| `GET` | `/api/proxies` | Get proxy inventory with health status |
| `POST` | `/api/proxies` | Add or bulk-import proxies |
| `POST` | `/api/proxies/test-all` | Test latency of all proxies |
| `GET` | `/api/cookies` | List cookie sessions in pool |
| `GET` | `/api/cookies/leases` | Get real-time mutex lease status |
| `POST` | `/api/cookies/upload` | Upload a new `.txt` cookie file |

---

## 📄 License

This project is licensed under the **MIT License**.
