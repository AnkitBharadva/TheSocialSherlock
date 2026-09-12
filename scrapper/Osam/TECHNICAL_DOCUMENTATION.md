# Social Sherlock / ScrapeFleet — Complete Technical Documentation

> **Version**: 3.5 FLEET | **Last Updated**: 2026-08-31  
> **Platforms Supported**: X (Twitter), Instagram, Facebook, Telegram, Reddit  
> **Runtime**: Python 3.10+ with Scrapling, Playwright/Patchright (headless Chromium), FastAPI, and Uvicorn

---

## Table of Contents

1. [System Architecture Overview](#1-system-architecture-overview)
2. [Project File Structure](#2-project-file-structure)
3. [Data Model Specification (Pydantic v2)](#3-data-model-specification-pydantic-v2)
   - 3.1 [Entity Relationship Diagram](#31-entity-relationship-diagram)
   - 3.2 [UserProfile & Identity](#32-userprofile--identity)
   - 3.3 [BioStats](#33-biostats)
   - 3.4 [Post & Engagement](#34-post--engagement)
   - 3.5 [MediaItem](#35-mediaitem)
   - 3.6 [Comment & Reply](#36-comment--reply)
   - 3.7 [Liker](#37-liker)
4. [Output Storage & Normalization](#4-output-storage--normalization)
   - 4.1 [Directory Hierarchy](#41-directory-hierarchy)
   - 4.2 [JSON & CSV Specifications](#42-json--csv-specifications)
   - 4.3 [Media Asset Storage](#43-media-asset-storage)
5. [Platform Extraction Pipelines](#5-platform-extraction-pipelines)
   - 5.1 [Instagram (Producer-Consumer Media Info Interceptor)](#51-instagram)
   - 5.2 [X / Twitter (GraphQL Response Interceptor)](#52-x--twitter)
   - 5.3 [Facebook (Resilient DOM Scraper)](#53-facebook)
   - 5.4 [Telegram (Web Preview & Embed Ingestion)](#54-telegram)
   - 5.5 [Reddit (In-Page JSON & Recursive Comments)](#55-reddit)
6. [Concurrent Multi-Job Fleet Orchestrator](#6-concurrent-multi-job-fleet-orchestrator)
   - 6.1 [Asynchronous Non-Blocking Execution](#61-asynchronous-non-blocking-execution)
   - 6.2 [Job Lifecycle & State Machine](#62-job-lifecycle--state-machine)
   - 6.3 [WebSocket Real-Time Multiplexer](#63-websocket-real-time-multiplexer)
7. [Proxy Hub & Network Rotator](#7-proxy-hub--network-rotator)
   - 7.1 [Protocol Support (HTTP/HTTPS/SOCKS5)](#71-protocol-support)
   - 7.2 [Thread-Safe Round-Robin Rotation](#72-thread-safe-round-robin-rotation)
   - 7.3 [Health Monitoring & Credential Masking](#73-health-monitoring--credential-masking)
8. [Cookie Pool & Mutex Manager](#8-cookie-pool--mutex-manager)
   - 8.1 [1-to-1 Account Session Isolation](#81-1-to-1-account-session-isolation)
   - 8.2 [Mutex Leases & Cooldown Penalties](#82-mutex-leases--cooldown-penalties)
9. [Cyber Security & Hardening Systems](#9-cyber-security--hardening-systems)
   - 9.1 [Dual-Stack IPv4/IPv6 SSRF Protection](#91-dual-stack-ipv4ipv6-ssrf-protection)
   - 9.2 [Path Traversal Defense & Atomic I/O](#92-path-traversal-defense--atomic-io)
   - 9.3 [Rate Limiting & Request Sanitization](#93-rate-limiting--request-sanitization)
   - 9.4 [Client-Side XSS Protection](#94-client-side-xss-protection)
10. [Web Command Center (Stitch MCP Architecture)](#10-web-command-center-stitch-mcp-architecture)
11. [REST API Reference](#11-rest-api-reference)

---

## 1. System Architecture Overview

Social Sherlock operates a **browser-first, concurrent multi-agent architecture** managed by a FastAPI control plane:

```mermaid
graph TD
    CLI["CLI (main.py)"] --> Orch["Fleet Orchestrator Engine"]
    GUI["Web GUI (gui/server.py)"] --> Orch
    
    Orch --> Queue["Thread-Safe Task Queue (queue.Queue)"]
    Orch --> ProxyMgr["Proxy Hub Rotator"]
    Orch --> CookiePool["Cookie Mutex Pool"]

    Queue --> IG["Instagram Scraper"]
    Queue --> X["X (Twitter) Scraper"]
    Queue --> FB["Facebook Scraper"]
    Queue --> TG["Telegram Scraper"]
    Queue --> RD["Reddit Scraper"]

    IG & X & FB & TG & RD -.-> Base["BaseScraper"]
    Base --> Scrapling["Scrapling DynamicSession (Playwright)"]
    
    IG & X & FB & TG & RD --> Validation["Pydantic v2 Validation"]
    Validation --> Storage["Atomic Storage (utils/storage.py)"]
    Validation --> Downloader["SSRF-Hardened Media Downloader (utils/media.py)"]
    
    Storage --> Disk["data/<platform>/<target>/"]
    Downloader --> Disk
```

---

## 2. Project File Structure

```
D:\Osam\
├── config.py                 # Global environment, user-agents, timeout & proxy configs
├── main.py                   # Multi-threaded CLI orchestrator & task distributor
├── requirements.txt          # Python dependencies
├── models/                   # Pydantic v2 Canonical Schemas
│   ├── identity.py           # Identity schema
│   ├── profile.py            # UserProfile & BioStats schemas
│   ├── post.py               # Post, Engagement, MediaItem, Liker schemas
│   └── comment.py            # Comment & Reply schemas
├── scrapers/                 # Specialized platform extraction engines
│   ├── base.py               # BaseScraper (session isolation, retry backoff, human scroll)
│   ├── instagram.py          # Instagram Producer-Consumer scraper
│   ├── x.py                  # X (Twitter) GraphQL interceptor & tweet detail parser
│   ├── facebook.py           # Facebook DOM extraction engine
│   ├── telegram.py           # Telegram channel preview & embed scraper
│   └── reddit.py             # Reddit in-page JSON & recursive tree scraper
├── utils/                    # Core infrastructural utilities
│   ├── cookies.py            # Netscape cookies parser & Playwright converter
│   ├── logger.py             # Structured dual-target logger (console + scraper.log)
│   ├── media.py              # SSRF-protected atomic media stream downloader
│   ├── proxies.py            # Proxy pool rotator, health checker & credential masker
│   └── storage.py            # Atomic JSON/CSV serializer with path sanitization
├── gui/                      # Web Command Center (FastAPI + Modern Tech Noir GUI)
│   ├── __init__.py           # GUI module init
│   ├── __main__.py          # Entrypoint (`python -m gui`)
│   ├── server.py             # FastAPI backend (REST routes + WebSocket multiplexer)
│   └── static/               # Frontend Assets
│       ├── index.html        # Stitch-designed 4-workspace HUD
│       ├── css/styles.css    # Responsive Obsidian Cyber OSINT styling
│       └── js/app.js         # Reactive SPA logic, WebSocket client & Data Vault
├── cookies/                  # Cookie session pools (<platform>/*.txt)
├── data/                     # Extracted archives (<platform>/<target>/)
└── stitch_assets/            # Stitch design system assets & code extracts
```

---

## 3. Data Model Specification (Pydantic v2)

### 3.1 Entity Relationship Diagram

```mermaid
erDiagram
    UserProfile ||--|| Identity : contains
    UserProfile ||--|| BioStats : contains
    UserProfile ||--o{ Post : discovers
    Post ||--|| Engagement : tracks
    Post ||--o{ MediaItem : includes
    Post ||--o{ Comment : receives
    Post ||--o{ Liker : has
    Comment ||--o{ Reply : nests
```

### 3.2 UserProfile & Identity ([`models/profile.py`](file:///D:/Osam/models/profile.py))
- `username` (`str`): Target handle or channel identifier.
- `full_name` (`Optional[str]`): Display name.
- `user_id` (`Optional[str]`): Platform REST ID / internal UID.
- `profile_pic_url` (`Optional[str]`): Remote high-res avatar URL.
- `profile_pic_local` (`Optional[str]`): Local relative path (`profile_photo.jpg`).
- `profile_banner_url` (`Optional[str]`): Remote banner image URL.
- `is_verified` (`bool`): Verification badge status.
- `verified_type` (`Optional[str]`): Verified tier (`Blue`, `Gold/Business`, `Grey`).
- `account_type` (`str`): `personal`, `creator`, `business`, `channel`, `community`.
- `external_url` (`Optional[str]`): Associated website / bio link.
- `location` (`Optional[str]`): User-specified location.
- `created_at` (`Optional[str]`): ISO-8601 account creation date.

### 3.3 BioStats ([`models/profile.py`](file:///D:/Osam/models/profile.py))
- `bio` (`Optional[str]`): Biography / description text.
- `follower_count` (`int`): Followers / channel subscribers / community members.
- `following_count` (`int`): Following count.
- `post_count` (`int`): Total published posts / tweets / submissions.
- `media_count` (`int`): Photos, videos, and media items count.
- `is_private` (`bool`): Account protection status.
- `scraped_at` (`str`): ISO-8601 scrape timestamp.

### 3.4 Post & Engagement ([`models/post.py`](file:///D:/Osam/models/post.py))
- `post_id` (`str`): Unique post/tweet/message identifier.
- `post_url` (`str`): Canonical URL to post on platform.
- `post_type` (`str`): `photo`, `video`, `text`, `carousel`, `quote`, `reply`.
- `caption` (`Optional[str]`): Complete text content.
- `lang` (`Optional[str]`): Detected language code.
- `source` (`Optional[str]`): Posting device / application client.
- `is_quote_status` (`bool`): Whether post quotes another post.
- `is_repost` (`bool`): Whether post is a retweet / share / forward.
- `is_reply` (`bool`): In-reply-to flag.
- `conversation_id` (`Optional[str]`): Thread conversation identifier.
- `possibly_sensitive` (`bool`): NSFW / sensitive content tag.
- `hashtags` (`List[str]`): List of extracted `#hashtag` strings.
- `mentions` (`List[str]`): List of extracted `@mention` handles.
- `posted_at` (`str`): ISO-8601 publishing timestamp.
- `engagement` (`Engagement`):
  - `like_count`: Likes, reactions, or Reddit upvote score.
  - `comment_count`: Total comments or thread replies.
  - `share_count`: Retweets, forwards, or shares.
  - `quote_count`: Quotes count.
  - `bookmark_count`: Bookmarks count.
  - `view_count`: Impressions / video views.
  - `reactions_breakdown`: Emoji reaction breakdown map.

### 3.5 MediaItem ([`models/post.py`](file:///D:/Osam/models/post.py))
- `media_index` (`int`): Zero-indexed order within carousel.
- `media_type` (`str`): `photo`, `video`, `animated_gif`.
- `media_url` (`str`): Remote CDN asset URL.
- `local_path` (`str`): Relative disk path (e.g. `media/<post_id>_0.jpg`).
- `width` / `height` (`Optional[int]`): Resolution dimensions.
- `duration_sec` (`Optional[float]`): Video playback duration.

### 3.6 Comment & Reply ([`models/comment.py`](file:///D:/Osam/models/comment.py))
- `comment_id` (`str`): Platform comment UID.
- `username` (`str`): Author handle.
- `user_id` (`Optional[str]`): Author internal ID.
- `profile_pic_url` (`Optional[str]`): Author avatar.
- `is_verified` / `is_author` (`bool`): Identity badges.
- `text` (`str`): Comment body text.
- `posted_at` (`Optional[str]`): ISO-8601 timestamp.
- `like_count` (`int`): Upvotes / likes on comment.
- `reply_count` (`int`): Number of child replies.
- `replies` (`List[Reply]`): Nested recursive child reply tree.

---

## 4. Output Storage, File System Architecture & Deduplication

### 4.1 Autonomous File-Based Data Vault
The system intentionally operates with a zero-dependency, hierarchical filesystem architecture rather than an external database server:

```
data/
└── <platform>/
    └── <target_handle>/
        ├── profile.json           # Target UserProfile metadata
        ├── profile_photo.jpg      # High-res Avatar
        ├── profile_banner.jpg     # Profile header banner
        ├── posts.csv              # Tabular flat CSV
        ├── network/               # Followers & following network graph
        │   ├── followers.json
        │   └── following.json
        ├── likes.json             # Target liked posts archive
        └── <post_id>/             # Isolated Post Archive
            ├── post_details.json  # Full Post schema JSON
            ├── comments.json      # Array of Comment objects
            ├── reposters.json     # Retweeters profile dossiers
            ├── likers.json        # Likers profile dossiers
            ├── documents/         # Native attached files (.pdf, .apk)
            ├── comment_media/     # Images & GIFs in comments
            └── media/             # Photos & Videos (.jpg, .mp4)
```

- **Atomic File Swaps (`.tmp` ➔ `os.replace`)**: All JSON and CSV writes stage data in `{filepath}.{uuid}.tmp`, force disk buffer sync via `os.fsync()`, and atomically rename via `os.replace()`, guaranteeing zero corrupt or partial files.
- **Portability**: All media, metadata, and relational trees reside together in isolated directories, allowing instant backups or directory copying without database migration scripts.

---

### 4.2 Multi-Tiered Deduplication Engine

Deduplication executes across **5 distinct levels** to prevent redundant network calls, eliminate race conditions, and ensure idempotency:

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         5-TIER DEDUPLICATION ENGINE                      │
└──────────────────────────────────────────────────────────────────────────┘
  Tier 1: Incremental Disk Cache (is_post_scraped - Skip existing post_details.json)
  Tier 2: In-Memory Set Filtering (seen_ids, seen_shortcodes during discovery)
  Tier 3: Download Task Deduplication (seen_dests set before asyncio.gather)
  Tier 4: File Conflict Purging (glob.glob stale extension variant cleanup)
  Tier 5: Relational Dossier Deduplication (seen_uids set for Likers/Retweeters)
```

1. **Incremental Post Caching ([`utils/storage.py`](file:///D:/Osam/utils/storage.py#L251))**: `is_post_scraped()` checks if `data/<platform>/<target>/<post_id>/post_details.json` exists and is $>0\text{ bytes}$. If present (and `--force` is not passed), detail scraping is bypassed, incrementing `posts_skipped`.
2. **In-Memory Discovery Sets**: `seen_ids = set()` filters infinite scroll pagination duplicates before tasks reach the worker queue.
3. **Media Task Deduplication ([`main.py`](file:///D:/Osam/main.py#L160))**: Before dispatching downloads to `asyncio.gather()`, `unique_tasks` filters download pairs using `seen_dests = set()`, preventing simultaneous write collisions when multiple posts share the same thumbnail/avatar.
4. **Stale File Purging ([`main.py`](file:///D:/Osam/main.py#L80))**: `glob.glob(f"{post_id}_{index}.*")` purges older low-res thumbnail variants before writing updated media files.
5. **Relational Dossier Deduplication**: REST UIDs for likers and retweeters are filtered via `seen_uids = set()`.

---

## 5. Platform Extraction Pipelines

### 5.1 Instagram
- **Discovery**: Intercepts GraphQL & profile HTML, extracting `profile.json` and timeline shortcodes.
- **Worker Execution**: Spawns $N$ consumer threads querying `/api/v1/media/{id}/info/` and `/api/v1/comments/{id}/parent/` for recursive comment tree parsing.
- **Likers**: Ingests user details from `/api/v1/media/{id}/likers/`.

### 5.2 X (Twitter)
- **Network Interception**: Intercepts GraphQL queries (`UserByScreenName`, `UserTweets`, `TweetDetail`).
- **Data Normalization**: Handles high-res avatar rewriting (`_400x400`), tweet source cleaning, nested thread extraction, quote tweets, and high-bitrate video stream extraction.

### 5.3 Facebook
- **DOM Architecture**: Robust XPath and CSS fallback locators extracting public pages, posts, timestamps, reaction breakdowns, and comment chains.

### 5.4 Telegram
- **Dual-Mode Ingestion**: Anonymous web preview (`t.me/s/{channel}`) for public discovery and embed widget (`t.me/{channel}/{id}?embed=1`) for post details.
- **Reactions**: Extracts individual emoji reaction counts (`👍`, `🔥`, `❤️`, etc.) and forwarded origin attribution.

### 5.5 Reddit
- **In-Page JSON Ingestion**: Fetches subreddits via `/r/{sub}/new.json` and posts via `/comments/{id}.json`.
- **NSFW & Age-Gate Bypass**: Automated interstitial bypass for quarantined and 18+ communities.
- **Recursive Forest Parser**: Flattens nested Reddit comment trees into standardized `Comment` and `Reply` models.

---

## 6. Multi-Threading, Concurrency & Fleet Orchestrator

The system utilizes a **4-tier concurrency pyramid**:

```mermaid
graph TD
    subgraph Tier 1: Subprocess Fleet
        S1[FastAPI Server Engine] -->|Popen| P1[Job 1: Instagram Subprocess]
        S1 -->|Popen| P2[Job 2: X Subprocess]
        S1 -->|Popen| P3[Job 3: Telegram Subprocess]
    end

    subgraph Tier 2: Producer-Consumer Thread Queue
        P1 --> Prod[Producer Thread: Timeline Discovery]
        Prod --> Q[(Thread-Safe Task Queue)]
        Q --> W1[Worker Thread 1]
        Q --> W2[Worker Thread 2]
        Q --> W3[Worker Thread 3]
    end

    subgraph Tier 3: Async Media Engine
        W1 --> AsyncSem[asyncio.Semaphore: 5 Concurrent Downloads]
        AsyncSem --> DL1[Async HTTP Stream 1]
        AsyncSem --> DL2[Async HTTP Stream 2]
    end

    subgraph Tier 4: Multiplexed WebSockets
        P1 --> WS[WebSocket Event Loop Streamer]
        WS --> UI[Command Center GUI]
    end
```

1. **Subprocess Isolation**: Every mission runs in an independent Python subprocess (`subprocess.Popen` with `PYTHONUNBUFFERED=1` and `bufsize=1`), capped at 20 concurrent jobs (`HTTP 429` rate-limit protection).
2. **Producer-Consumer Thread Queue ([`main.py`](file:///D:/Osam/main.py#L285))**:
   - The producer scrolls the timeline and pushes items into a thread-safe `queue.Queue`.
   - $N$ consumer threads (`1` to `10` workers) pull tasks with a 15-second timeout (`queue.get(block=True, timeout=15.0)`).
   - Thread telemetry counters are synchronized with `threading.Lock()`.
3. **Browser Session Isolation**: Each worker thread maintains an independent Playwright `DynamicSession` with its own leased cookie container and viewport.
4. **Async Media Concurrency**: Batch media downloads run under `asyncio.Semaphore(5)`, throttling network saturation and preventing file-handle exhaustion.
5. **WebSocket Multiplexing**: Cross-thread communication bridges log streams from synchronous worker threads onto FastAPI's asyncio event loop via `asyncio.run_coroutine_threadsafe(self._broadcast(), _loop)` on `/ws/{job_id}`.

---

## 7. Proxy Hub & Network Rotator

- **Protocol Support**: HTTP, HTTPS, SOCKS5 proxies (`utils/proxies.py`).
- **Rotation Algorithm**: Thread-safe round-robin allocation per scraper worker.
- **Security**: Proxy URLs and authentication credentials are strictly masked (`http://***:***@host:port`) before delivery to web clients.
- **Health Checks**: Asynchronous HTTP latency testing classifying gateways into Online (<800ms), Slow (>800ms), and Offline.

---

## 8. Cookie Pool & Mutex Manager

- **Session Isolation**: Reads per-account cookies from `cookies/<platform>/*.txt`.
- **Mutex Lease Tracker**: Thread-safe mutex locking prevents multiple workers from overloading the same account session.
- **Cooldowns & Penalties**: Rate-limited cookies automatically enter exponential cooldown (30–300s) before returning to the active pool.

---

## 9. Cyber Security & Hardening Systems

1. **SSRF Defense ([`utils/media.py`](file:///D:/Osam/utils/media.py))**:
   - Implements fail-closed dual-stack DNS resolution before downloading any media URL.
   - Blocks loopback (`127.0.0.0/8`, `::1`), private ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `fc00::/7`), link-local (`169.254.0.0/16`, `fe80::/10`), and multicast IPs.
2. **Media Serving Security Headers ([`gui/server.py`](file:///D:/Osam/gui/server.py))**:
   - Injects `X-Content-Type-Options: nosniff` and `Content-Security-Policy: default-src 'none'` headers on `/api/media/{path}` to prevent MIME-sniffing and Stored XSS from uploaded/scraped SVG or HTML assets.
3. **Path Traversal Containment ([`utils/storage.py`](file:///D:/Osam/utils/storage.py) & [`gui/server.py`](file:///D:/Osam/gui/server.py))**:
   - All filesystem operations verify directory containment via `Path.is_relative_to()`.
   - File writes execute atomically via UUID temporary files followed by `os.replace()`.
4. **Cross-Platform Process Tree Termination ([`gui/server.py`](file:///D:/Osam/gui/server.py))**:
   - On Windows: Dispatches `taskkill /F /T /PID` to eliminate parent and child browser processes.
   - On POSIX / Linux: Signals the entire process group via `os.killpg(os.getpgid(pid), signal.SIGKILL)` to prevent orphaned Playwright Chromium instances.
5. **Download Task Deduplication & Race Condition Prevention ([`main.py`](file:///D:/Osam/main.py))**:
   - Deduplicates media download tasks by destination disk path before dispatching to asynchronous or synchronous workers, preventing simultaneous write collisions.
6. **API Hardening & Input Sanitization ([`gui/server.py`](file:///D:/Osam/gui/server.py))**:
   - Maximum active concurrent job limit (20 active jobs).
   - Strict input validation, size limits (5 MB max on cookies), and parameter boundary checks on all endpoints.
7. **Frontend Hardening ([`gui/static/js/app.js`](file:///D:/Osam/gui/static/js/app.js))**:
   - `escapeHtml()` and `safeUrl()` filters neutralizing `javascript:` and protocol-relative URIs against XSS.

---

## 10. Web Command Center (Stitch MCP Architecture)

Built with a Modern Tech Noir Obsidian design system inspired by the Google Stitch project:

- **Theme Palette**: Surface (`#0b1326`), Surface Container (`#171f33`), Primary Cyan (`#c3f5ff` / `#00e5ff`), Emerald (`#4edea3`), Text (`#dae2fd`).
- **Typography**: `JetBrains Mono` for telemetry and terminals + `Inter` / `IBM Plex Sans` for UI labels.
- **Workspaces**:
  1. `Fleet Studio`: Interactive scraper configuration, concurrency slider, and active fleet deck.
  2. `Data Vault`: Master-detail archive browser with cyber target dossiers and post inspector.
  3. `Proxy Hub`: Gateway status matrix and batch import modal.
  4. `Cookie Pool`: Live account session mutex visualizer.

---

## 11. REST API Reference

| Method | Endpoint | Query / Body Params | Response |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/scrape` | `platform`, `targets`, `posts`, `comments`, `concurrency`, `download_media`, `proxy_mode` | `{ job_id, status }` |
| `GET` | `/api/jobs` | None | `{ running_jobs: [...], finished_jobs: [...] }` |
| `GET` | `/api/jobs/{job_id}` | None | Job metadata and current stats |
| `GET` | `/api/jobs/{job_id}/logs` | None | `{ logs: [{ timestamp, level, message }] }` |
| `POST` | `/api/jobs/{job_id}/stop` | None | `{ success, message }` |
| `POST` | `/api/jobs/stop-all` | None | `{ success, stopped_count }` |
| `GET` | `/api/data/platforms` | None | `["instagram", "x", "facebook", "telegram", "reddit"]` |
| `GET` | `/api/data/{platform}` | None | List of scraped targets with post counts |
| `GET` | `/api/data/{platform}/{target}/profile` | None | UserProfile JSON object |
| `GET` | `/api/data/{platform}/{target}/posts` | `limit` (default: 150) | List of post summary objects |
| `GET` | `/api/data/{platform}/{target}/post/{post_id}` | None | Post details, media files, and comments |
| `GET` | `/api/media/{path:path}` | None | Media binary stream |
| `GET` | `/api/proxies` | None | Proxy list with latency & online status |
| `POST` | `/api/proxies` | `raw_proxies` (text) | `{ added_count, total_count }` |
| `POST` | `/api/proxies/test-all` | None | Latency testing results |
| `GET` | `/api/cookies` | None | Grouped cookie inventory |
| `GET` | `/api/cookies/leases` | None | Real-time mutex lease status |
| `POST` | `/api/cookies/upload` | `platform` + multipart file | `{ success, filename }` |
