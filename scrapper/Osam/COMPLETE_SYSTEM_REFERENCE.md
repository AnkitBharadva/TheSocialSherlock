# 🌐 Social Sherlock / ScrapeFleet Commander v3.5
## Complete System Architecture, Technical Specification & Master Reference Manual

---

# 📑 TABLE OF CONTENTS
1. [System Overview & Architecture Principles](#1-system-overview--architecture-principles)
2. [Complete Project File Directory & Component Inventory](#2-complete-project-file-directory--component-inventory)
3. [Canonical Data Models & Schema Glossary](#3-canonical-data-models--schema-glossary)
   - 3.1 `UserProfile`, `Identity`, `BioStats`
   - 3.2 `Post`, `Engagement`, `MediaItem`
   - 3.3 `PollData`, `PollOption`, `DocumentItem`, `CommunityNote`
   - 3.4 `Comment`, `Reply`, `Liker`
   - 3.5 `UserNetworkItem`, `TwitterList`
4. [Scraper Extraction Pipelines (Exhaustive Deep Dive)](#4-scraper-extraction-pipelines-exhaustive-deep-dive)
   - 4.1 Instagram Scraper Pipeline (`scrapers/instagram.py`)
   - 4.2 X (Twitter) Scraper Pipeline (`scrapers/x.py`)
   - 4.3 Telegram Scraper Pipeline (`scrapers/telegram.py`)
   - 4.4 Reddit Scraper Pipeline (`scrapers/reddit.py`)
   - 4.5 Facebook Scraper Pipeline (`scrapers/facebook.py`)
5. [Concurrent Multi-Job Fleet Orchestration Engine](#5-concurrent-multi-job-fleet-orchestration-engine)
   - 5.1 Process Lifecycle & Subprocess Management
   - 5.2 Threading Model, Queue Management & Worker Isolation
   - 5.3 Real-Time WebSocket Multiplexing
6. [Network Infrastructure & Proxy Hub](#6-network-infrastructure--proxy-hub)
   - 6.1 Supported Protocols & Formats
   - 6.2 Round-Robin Gateway Rotation & Mutex Locking
   - 6.3 Asynchronous Health Probing & Latency Classification
   - 6.4 Dual-Stack SSRF Protection Engine
7. [Cookie Pool & Session Management System](#7-cookie-pool--session-management-system)
   - 7.1 Netscape Cookie Parsing & Multi-Account Pool
   - 7.2 Thread-Safe Mutex Leases & Cooldowns
8. [Storage, Media Pipeline & Atomic Serialization](#8-storage-media-pipeline--atomic-serialization)
   - 8.1 3-Level File Hierarchy
   - 8.2 Atomic Temporary-File Swap Mechanics
   - 8.3 Asynchronous Media Downloader & Task Deduplication
9. [Cyber Command Center GUI & Frontend Architecture](#9-cyber-command-center-gui--frontend-architecture)
   - 9.1 FastAPI REST API Master Reference
   - 9.2 Obsidian Tech Noir Design System & Workspaces
   - 9.3 Frontend State Machine & XSS Neutralization
10. [Configuration Reference (`config.py`)](#10-configuration-reference-configpy)
11. [CLI Orchestrator Reference (`main.py`)](#11-cli-orchestrator-reference-mainpy)
12. [Cyber Security, Defense-in-Depth & Quality Assurance](#12-cyber-security-defense-in-depth--quality-assurance)

---

# 1. System Overview & Architecture Principles

**Social Sherlock / ScrapeFleet Commander** is an enterprise-grade, non-blocking, multi-job OSINT (Open Source Intelligence) collection framework and social media extraction suite. It ingests profile metadata, posts, reels, stories, full-resolution media, nested comment trees, emoji reaction maps, document attachments, interactive polls, community notes, and network graphs across 5 major social networks: **Instagram**, **X (Twitter)**, **Telegram**, **Reddit**, and **Facebook**.

### Core Architectural Pillars:
1. **Zero Data Loss & Normalization**: All scraped data across disparate network APIs and DOM structures normalizes into unified Pydantic v2 schemas.
2. **Concurrent Multi-Job Fleet Execution**: Operators can launch, monitor, pause, and stop dozens of simultaneous scraping missions across different platforms without blocking the user interface.
3. **Defense-in-Depth Cyber Hardening**: Fail-closed dual-stack DNS SSRF validation, path traversal containment, atomic file writes, media MIME security headers, and credential masking.
4. **Anti-Detection & Anti-Ban Architecture**: Session isolation, proxy round-robin rotation, cookie pool mutex leases with exponential rate-limit cooldowns, and human-like pacing profiles (`stealth`, `balanced`, `turbo`).

```mermaid
graph TD
    UI[Cyber Command Center GUI] -->|REST / WebSockets| Server[FastAPI Server Engine]
    Server -->|Subprocess Fleet Manager| Fleet[ScrapeFleet Orchestrator]
    Fleet --> Worker1[Worker Pool 1: Instagram]
    Fleet --> Worker2[Worker Pool 2: X / Twitter]
    Fleet --> Worker3[Worker Pool 3: Telegram]
    Fleet --> Worker4[Worker Pool 4: Reddit]
    Fleet --> Worker5[Worker Pool 5: Facebook]
    Worker1 --> Storage[Atomic Storage Engine]
    Worker2 --> Storage
    Worker3 --> Storage
    Worker4 --> Storage
    Worker5 --> Storage
    Storage --> Vault[(Data Vault Directory)]
```

---

# 2. Complete Project File Directory & Component Inventory

```
D:\Osam\
├── config.py                     # Global scraping timeouts, limits, and pacing presets
├── main.py                       # CLI entry point, worker thread pool manager, queue executor
├── README.md                     # Operator quickstart and architecture overview
├── TECHNICAL_DOCUMENTATION.md    # Technical specification and API reference
├── COMPLETE_SYSTEM_REFERENCE.md  # Master reference and exhaustive technical manual
├── gui/
│   ├── __init__.py               # GUI package marker
│   ├── __main__.py              # GUI execution wrapper (python -m gui)
│   ├── server.py                 # FastAPI backend server, fleet manager, WebSocket broadcaster
│   └── static/
│       ├── index.html            # Command Center UI HTML structure
│       ├── css/
│       │   └── styles.css        # Tech Noir Obsidian stylesheet
│       └── js/
│           └── app.js            # Client state machine, WebSocket client, post inspector
├── models/
│   ├── __init__.py               # Models package initialization
│   ├── base.py                   # Shared model base classes
│   ├── profile.py                # UserProfile, Identity, BioStats schemas
│   ├── post.py                   # Post, Engagement, MediaItem, PollData, DocumentItem, CommunityNote, Liker
│   ├── comment.py                # Comment and recursive Reply schemas
│   └── network.py                # UserNetworkItem, TwitterList network graph schemas
├── scrapers/
│   ├── __init__.py               # Scraper package initialization
│   ├── base.py                   # BaseScraper abstract base class & custom OSINT exceptions
│   ├── instagram.py              # Instagram GraphQL & private API scraper
│   ├── x.py                      # X (Twitter) GraphQL timeline & network scraper
│   ├── telegram.py               # Telegram web preview, widget, document & poll scraper
│   ├── reddit.py                 # Reddit JSON API & quarantine bypass scraper
│   └── facebook.py               # Facebook desktop/mobile DOM scraper
├── utils/
│   ├── __init__.py               # Utilities package initialization
│   ├── logger.py                 # Colorized thread-safe console and file logger
│   ├── storage.py                # Isolated Level-3 folder storage, atomic JSON/CSV writers
│   ├── media.py                  # Dual-stack SSRF filter, async/sync media & document downloaders
│   ├── proxies.py                # Proxy pool rotator, URL parser, async latency prober
│   ├── cookies.py                # Netscape cookie format parser & validator
│   └── cookie_pool.py            # Multi-account cookie mutex lease manager
├── cookies/                      # Cookie vault grouped by platform
│   ├── instagram/                # Netscape .txt cookies for Instagram
│   ├── x/                        # Netscape .txt cookies for X
│   ├── facebook/                 # Netscape .txt cookies for Facebook
│   ├── reddit/                   # Netscape .txt cookies for Reddit
│   └── telegram/                 # Session strings / cookies for Telegram
└── data/                         # Level-3 structured storage vault
    ├── instagram/                # Target archives for Instagram
    ├── x/                        # Target archives for X
    ├── telegram/                 # Target archives for Telegram
    ├── reddit/                   # Target archives for Reddit
    └── facebook/                 # Target archives for Facebook
```

---

# 3. Canonical Data Models & Schema Glossary

All data models are built with **Pydantic v2** and support export to dict (`to_dict()`), JSON, and flat CSV formats.

### 3.1 `UserProfile`, `Identity`, `BioStats` ([`models/profile.py`](file:///D:/Osam/models/profile.py))
Represents the target account or community profile.

* **`Identity`**:
  * `username` (`str`): Target username or handle without prefix (`@`, `r/`, `t.me/`).
  * `full_name` (`Optional[str]`): Display name or title.
  * `user_id` (`Optional[str]`): Permanent numerical REST ID or internal UID.
  * `profile_pic_url` (`Optional[str]`): Remote CDN URL to high-resolution avatar.
  * `profile_pic_local` (`Optional[str]`): Local saved filepath (`profile_photo.jpg`).
  * `profile_banner_url` (`Optional[str]`): Remote header banner image URL.
  * `profile_banner_local` (`Optional[str]`): Local saved filepath (`profile_banner.jpg`).
  * `is_verified` (`bool`): Account verification status. Default: `False`.
  * `verified_type` (`Optional[str]`): Tier of verification badge (`Blue`, `Gold/Business`, `Grey/Government`).
  * `account_type` (`str`): Profile classification (`personal`, `creator`, `business`, `channel`, `subreddit`). Default: `"personal"`.
  * `external_url` (`Optional[str]`): Unshortened external website URL.
  * `location` (`Optional[str]`): Location string.
  * `pinned_tweet_id` (`Optional[str]`): Snowflake ID of pinned post (X).
  * `created_at` (`Optional[str]`): Account creation date in ISO 8601 UTC.

* **`BioStats`**:
  * `bio` (`str`): Bio text / channel description / subreddit sidebar.
  * `follower_count` (`int`): Followers / subscribers / members count.
  * `following_count` (`int`): Followed accounts count.
  * `post_count` (`int`): Total published posts / statuses count.
  * `media_count` (`int`): Total photos / videos posted.
  * `listed_count` (`int`): Number of public lists containing this user.
  * `is_private` (`bool`): Account privacy status.
  * `is_business` (`bool`): Business account status.
  * `category` (`Optional[str]`): Professional industry classification category.
  * `scraped_at` (`str`): Metric capture timestamp in ISO 8601 UTC.

* **`UserProfile`**:
  * `platform` (`str`): Platform identifier (`instagram`, `x`, `telegram`, `reddit`, `facebook`).
  * `identity` (`Identity`): Nested identity object.
  * `bio_stats` (`BioStats`): Nested metrics object.

---

### 3.2 `Post`, `Engagement`, `MediaItem` ([`models/post.py`](file:///D:/Osam/models/post.py))
Represents an individual post, tweet, broadcast message, or submission.

* **`MediaItem`**:
  * `media_index` (`int`): Carousel order index (0-based).
  * `media_type` (`str`): Asset classification (`photo`, `video`, `animated_gif`).
  * `media_url` (`str`): Remote direct CDN URL.
  * `local_path` (`Optional[str]`): Relative local path (`media/{post_id}_{index}.{ext}`).
  * `width` (`Optional[int]`): Width in pixels.
  * `height` (`Optional[int]`): Height in pixels.
  * `duration_sec` (`Optional[float]`): Video playback duration in seconds.
  * `media_view_count` (`Optional[int]`): Stream view count for video.
  * `alt_text` (`Optional[str]`): Accessibility description.
  * `video_info` (`Optional[Dict[str, Any]]`): Video bitrate, aspect ratio, and HLS playlist URLs.

* **`Engagement`**:
  * `like_count` (`int`): Total likes / upvotes / favorites.
  * `comment_count` (`int`): Total replies / comments count.
  * `share_count` (`int`): Retweets / reshares / forwards count.
  * `quote_count` (`int`): Quote tweets count.
  * `bookmark_count` (`int`): Saved / bookmarked count.
  * `view_count` (`int`): Total impressions / views.
  * `reactions_breakdown` (`Dict[str, int]`): Map of individual emoji reaction tallies (`{"👍": 100, "🔥": 50}`).

* **`Post`**:
  * `post_id` (`str`): Unique post snowflake ID or shortcode.
  * `post_url` (`str`): Canonical URL to the post.
  * `post_type` (`str`): Classification (`photo`, `video`, `carousel`, `text`, `poll`, `document`, `quote`, `reply`).
  * `caption` (`str`): Full caption / text body.
  * `posted_at` (`Optional[str]`): ISO 8601 UTC timestamp.
  * `engagement` (`Engagement`): Nested engagement telemetry.
  * `media` (`List[MediaItem]`): Array of attached media items.
  * `comments` (`List[Comment]`): Array of captured comments.
  * `hashtags` (`List[str]`): Extracted hashtags.
  * `mentions` (`List[str]`): Extracted `@mentions`.
  * `lang` (`Optional[str]`): Language code.
  * `source` (`Optional[str]`): Posting application string.
  * `is_repost` (`bool`): True if repost/retweet/forward.
  * `original_post_url` (`Optional[str]`): URL to original content if reposted.
  * `is_quote_status` (`bool`): True if post quotes another post.
  * `quote_tweets` (`List[Dict[str, Any]]`): Quoted posts payload.
  * `reposters` (`List[Liker]`): List of users who retweeted/reposted this post.
  * `likers` (`List[Liker]`): List of users who liked this post.
  * `poll` (`Optional[PollData]`): Structured poll payload.
  * `documents` (`List[DocumentItem]`): Attached native documents / files.
  * `community_notes` (`List[CommunityNote]`): Birdwatch fact-check annotations.
  * `author_signature` (`Optional[str]`): Author signature for multi-admin channels.
  * `is_edited` (`bool`): Post edit indicator.
  * `edited_at` (`Optional[str]`): Modification timestamp.

---

### 3.3 `PollData`, `PollOption`, `DocumentItem`, `CommunityNote` ([`models/post.py`](file:///D:/Osam/models/post.py))

* **`PollOption`**:
  * `option_id` (`int`): Numerical identifier of the option.
  * `label` (`str`): Text label of choice.
  * `votes` (`Optional[int]`): Absolute vote tally.
  * `percentage` (`float`): Percentage share of total votes (`0.0 - 100.0`).

* **`PollData`**:
  * `question` (`str`): Poll question text.
  * `poll_type` (`Optional[str]`): Type (`"Anonymous Poll"`, `"Public Poll"`, `"Quiz"`).
  * `total_votes` (`Optional[int]`): Total voters.
  * `is_closed` (`bool`): Voting expiration flag.
  * `end_time` (`Optional[str]`): Voting deadline.
  * `options` (`List[PollOption]`): Choices array.

* **`DocumentItem`**:
  * `document_id` (`str`): Document UID.
  * `file_name` (`str`): Original file name (`whitepaper.pdf`).
  * `file_size_bytes` (`Optional[int]`): Size in bytes.
  * `file_size_formatted` (`Optional[str]`): Formatted size (`"14.2 MB"`).
  * `mime_type` (`Optional[str]`): MIME classification.
  * `file_url` (`Optional[str]`): Direct CDN download URL.
  * `local_path` (`Optional[str]`): Local filepath (`documents/doc_1.pdf`).

* **`CommunityNote`**:
  * `note_id` (`str`): Note UID.
  * `text` (`str`): Fact-check body.
  * `state` (`str`): Note state (`displayed`, `rating_in_progress`).

---

### 3.4 `Comment`, `Reply`, `Liker` ([`models/comment.py`](file:///D:/Osam/models/comment.py), [`models/post.py`](file:///D:/Osam/models/post.py))

* **`Reply`**:
  * `reply_id` (`str`): Unique reply UID.
  * `username` (`str`): Author handle.
  * `user_id` (`Optional[str]`): Author REST UID.
  * `profile_pic_url` (`Optional[str]`): Author avatar URL.
  * `is_verified` (`bool`): Verified badge.
  * `is_author` (`bool`): True if original poster.
  * `text` (`str`): Reply body.
  * `posted_at` (`Optional[str]`): Timestamp in ISO 8601 UTC.
  * `like_count` (`int`): Upvotes on reply.
  * `media_url` (`Optional[str]`): Attached image URL.
  * `media_local_path` (`Optional[str]`): Local saved image path.
  * `gif_url` (`Optional[str]`): Attached GIF URL.
  * `gif_local_path` (`Optional[str]`): Local saved GIF path.

* **`Comment`**:
  * `comment_id` (`str`): Unique comment UID.
  * `username` (`str`): Author handle.
  * `user_id` (`Optional[str]`): Author REST UID.
  * `profile_pic_url` (`Optional[str]`): Author avatar URL.
  * `is_verified` (`bool`): Verified badge.
  * `is_author` (`bool`): True if original poster.
  * `text` (`str`): Comment body text.
  * `posted_at` (`Optional[str]`): Timestamp in ISO 8601 UTC.
  * `like_count` (`int`): Likes tally.
  * `reply_count` (`int`): Sub-replies count.
  * `media_url` / `media_local_path`: Attached image paths.
  * `gif_url` / `gif_local_path`: Attached GIF paths.
  * `replies` (`List[Reply]`): Nested recursive replies list.

* **`Liker`**:
  * `username` (`str`): User handle.
  * `full_name` (`Optional[str]`): Display name.
  * `user_id` (`Optional[str]`): REST UID.
  * `profile_pic_url` (`Optional[str]`): Avatar URL.
  * `description` (`Optional[str]`): Profile bio.
  * `followers_count` (`Optional[int]`): Followers tally.
  * `is_verified` (`bool`): Verification badge.

---

### 3.5 `UserNetworkItem`, `TwitterList` ([`models/network.py`](file:///D:/Osam/models/network.py))

* **`UserNetworkItem`**:
  * `user_id` (`str`): Target numerical UID.
  * `username` (`str`): Handle.
  * `full_name` (`Optional[str]`): Display name.
  * `bio` (`Optional[str]`): Profile biography.
  * `profile_pic_url` (`Optional[str]`): Avatar CDN URL.
  * `followers_count` (`int`): Followers tally.
  * `following_count` (`int`): Following tally.
  * `is_verified` (`bool`): Verified status.
  * `relationship_type` (`str`): Relationship classification (`"followers"` or `"following"`).

* **`TwitterList`**:
  * `list_id` (`str`): List snowflake ID.
  * `name` (`str`): List title.
  * `description` (`Optional[str]`): List description.
  * `member_count` (`int`): Number of curated members.
  * `subscriber_count` (`int`): Number of followers of this list.
  * `creator_username` (`str`): Owner handle.
  * `is_private` (`bool`): List privacy flag.

---

# 4. Scraper Extraction Pipelines (Exhaustive Deep Dive)

---

## 4.1 Instagram Scraper Pipeline ([`scrapers/instagram.py`](file:///D:/Osam/scrapers/instagram.py))

```mermaid
flowchart LR
    A[Target Input] --> B[Resolve Cookie Lease]
    B --> C[Fetch Profile Info & BioStats]
    C --> D[Discover Timeline Shortcodes via GraphQL]
    D --> E[Queue Shortcodes into Task Queue]
    E --> F[Worker Pool: Fetch Post Details & Likers]
    F --> G[Worker Pool: Fetch Nested Comment Trees]
    G --> H[Atomic Storage: Write Post Archive & Media]
```

### Protocol & Mechanism:
* **Profile Extraction**: Ingests `https://www.instagram.com/{username}/?__a=1&__d=dis` and embedded `window._sharedData` fallback.
* **Timeline Discovery**: Intercepts GraphQL queries (`ProfilePostsQuery`, query_hash: `69cba40317214236af40e7efa697781d`).
* **Post Details & Likers**: Queries `/api/v1/media/{media_id}/info/` and `/api/v1/media/{media_id}/likers/`.
* **Nested Comments**: Queries `/api/v1/comments/{media_id}/parent/` and traverses threaded child comments recursively via `has_more_head_child_comments`.
* **Media Downloading**: Captures standard and HD carousel items (`image_versions2`, `video_versions`).

---

## 4.2 X (Twitter) Scraper Pipeline ([`scrapers/x.py`](file:///D:/Osam/scrapers/x.py))

### Protocol & Mechanism:
* **Profile Ingestion**: Intercepts GraphQL `UserByScreenName` extracting numerical `rest_id`, bio stats, badges, and avatars.
* **Timeline Discovery**: Intercepts `UserTweets` GraphQL timeline query.
* **Post Details & Thread Replies**: Intercepts `TweetDetail` GraphQL query, extracting parent-child conversation trees linked by `conversation_id_str`.
* **Interactive Polls**: Intercepts `card.legacy.binding_values` (`choice1_label`, `choice1_count`, `choice2_label`, etc.).
* **Community Notes**: Parses `birdwatch_pivot` and `birdwatch_notes` for fact-check annotations.
* **Quoted & Retweets**: Parses `quoted_status_result` and `retweeted_status_result` extracting original author handles and links.
* **Retweeters & Likers**: 
  - `scrape_retweeters(tweet_id)`: Intercepts GraphQL `Retweeters`.
  - `scrape_likers(tweet_id)`: Intercepts GraphQL `Favoriters`.
* **Network & Search**:
  - `scrape_network(username, network_type)`: Intercepts `Followers` / `Following` timelines.
  - `scrape_likes(username)`: Intercepts `/likes` timeline.
  - `search_tweets(query)`: Intercepts `SearchTimeline` live query.

---

## 4.3 Telegram Scraper Pipeline ([`scrapers/telegram.py`](file:///D:/Osam/scrapers/telegram.py))

### Protocol & Mechanism:
* **Channel Profile & Metadata**: Ingests public web preview at `https://t.me/s/{channel}`.
* **Message Discovery**: Scrapes message cards `.tgme_widget_message` from the channel preview.
* **Single Message Embed Ingestion**: Queries `https://t.me/{channel}/{id}?embed=1` for isolated message extraction.
* **Emoji Reaction Breakdown**: Parses `.tgme_widget_message_reactions` to build a dictionary of individual reaction tallies (`{"👍": 1200, "🔥": 450}`).
* **Attached Documents & Files**: Extracts `.tgme_widget_message_document` extracting file title, formatted size (`"14.2 MB"`), and direct download streams (`.pdf`, `.apk`, `.zip`, `.ogg`).
* **Interactive Polls & Quizzes**: Extracts question title, option labels, and percentage distribution bars.
* **Author Attribution**: Captures `.tgme_widget_message_from_author` for signatures in multi-admin channels.
* **Forward Syndication**: Extracts `.tgme_widget_message_forwarded_from` for forward source channel identification.
* **Edit Tracking**: Detects `.tgme_widget_message_info_edited` modification tags.

---

## 4.4 Reddit Scraper Pipeline ([`scrapers/reddit.py`](file:///D:/Osam/scrapers/reddit.py))

### Protocol & Mechanism:
* **Community Discovery**: Queries `https://www.reddit.com/r/{subreddit}/new.json?limit=100`.
* **Post Details & Comment Forest**: Ingests `https://www.reddit.com/comments/{post_id}.json`.
* **Age-Gate & NSFW Bypass**: Automatically clicks `"Yes, I am 18+"` and continues past quarantine interstitial warning screens.
* **Recursive Comment Tree Flattening**: Recursive parser traverses `data.replies.data.children` to preserve exact parent-child reply hierarchies with upvote scores and author verification flags.

---

## 4.5 Facebook Scraper Pipeline ([`scrapers/facebook.py`](file:///D:/Osam/scrapers/facebook.py))

### Protocol & Mechanism:
* **Page Ingestion**: Navigates to desktop and mobile endpoints (`facebook.com`, `m.facebook.com`).
* **DOM Traversal**: Uses multi-tiered XPath and CSS selectors to bypass dynamic obfuscated classnames.
* **Reactions & Comments**: Expands comment sections and captures reaction metrics.

---

# 5. Concurrent Multi-Job Fleet Orchestration Engine

---

## 5.1 Process Lifecycle & Subprocess Management

The backend (`gui/server.py`) manages concurrent scraping missions through the `ScrapeJob` state machine:

```
[ PENDING ] ──► [ RUNNING ] ──► [ COMPLETED ] (Exit code 0)
                     │
                     ├──► [ FAILED ] (Non-zero exit code)
                     └──► [ CANCELLED ] (User stop request)
```

1. **Subprocess Isolation**: Every mission runs in an independent Python subprocess (`subprocess.Popen`) using line-buffered output (`bufsize=1`) and `PYTHONUNBUFFERED=1`.
2. **Resource Throttling**: Active running jobs are capped at **20 concurrent missions** (`HTTP 429` rate-limit protection).
3. **Cross-Platform Tree Termination**:
   - **Windows (NT)**: Dispatches `taskkill /F /T /PID <pid>` to terminate the entire process hierarchy including child Playwright browser engines.
   - **POSIX (Linux/macOS)**: Signals the entire process group via `os.killpg(os.getpgid(pid), signal.SIGKILL)`.

---

## 5.2 Threading Model, Queue Management & Worker Isolation

Inside each scraper run (`main.py`):
1. **Producer Thread**: Discovers post IDs/shortcodes from the target profile and populates a thread-safe `queue.Queue`.
2. **Consumer Worker Pool**: Spawns $N$ concurrent worker threads (`worker_agent_run`). Each worker leases an isolated account session from the cookie pool, initializes a stealth browser context, and processes post details and comments.
3. **Thread Stats Lock**: Thread-safe mutex lock (`threading.Lock`) protects global progress metrics (`posts_scraped`, `comments_scraped`, `media_downloaded`).

---

## 5.3 Real-Time WebSocket Multiplexing

* Endpoint: `/ws/{job_id}`
* Dedicated per-job WebSocket client registries with thread-safe `asyncio.run_coroutine_threadsafe` dispatch.
* Payloads:
  - `{"type": "log", "timestamp": "...", "level": "INFO", "source": "...", "message": "...", "stats": {...}}`
  - `{"type": "complete", "status": "completed", "message": "...", "stats": {...}}`

---

# 6. Network Infrastructure & Proxy Hub

---

## 6.1 Supported Protocols & Formats

The proxy manager ([`utils/proxies.py`](file:///D:/Osam/utils/proxies.py)) supports all standard proxy formats:
* `http://host:port`
* `https://host:port`
* `socks5://host:port`
* `socks4://host:port`
* `http://user:password@host:port`
* `socks5://user:password@host:port`
* IP-Port-User-Pass format: `host:port:user:password`

---

## 6.2 Round-Robin Gateway Rotation & Mutex Locking

* Thread-safe index pointer rotates through active healthy proxies per scraper worker.
* Masking: All upstream credentials are masked as `http://user:***@host:port` before display in logs or UI.

---

## 6.3 Asynchronous Health Probing & Latency Classification

* Background health checker tests proxies asynchronously via `httpx.AsyncClient` against `http://httpbin.org/ip` with an 8-second timeout.
* Categorization:
  - 🟢 **Online**: Latency $\le 800\text{ms}$
  - 🟡 **Slow**: Latency $> 800\text{ms}$
  - 🔴 **Offline**: Connection timeout or HTTP error.

---

## 6.4 Dual-Stack SSRF Protection Engine ([`utils/media.py`](file:///D:/Osam/utils/media.py))

Before initiating any media or document download, `is_safe_media_url` performs a dual-stack fail-closed security audit:
1. Validates `http` or `https` scheme.
2. Resolves dual-stack `AF_UNSPEC` DNS records across IPv4 and IPv6.
3. Blocks:
   - Loopback IPs (`127.0.0.0/8`, `::1`)
   - Private RFC 1918 IPs (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`)
   - Unique Local IPv6 (`fc00::/7`)
   - Link-Local IPs (`169.254.0.0/16`, `fe80::/10`)
   - Multicast IPs (`224.0.0.0/4`, `ff00::/8`)
   - Cloud Metadata Identifiers (`metadata.google.internal`, `169.254.169.254`, `instance-data`)

---

# 7. Cookie Pool & Session Management System

---

## 7.1 Netscape Cookie Parsing & Multi-Account Pool ([`utils/cookies.py`](file:///D:/Osam/utils/cookies.py))

* Ingests standard Netscape HTTP Cookie File format:
  `domain  include_subdomains  path  secure  expiry  name  value`
* Automatically strips comments, handles boolean conversion (`TRUE`/`FALSE`), parses epoch expiration timestamps, and organizes accounts into platform subdirectories (`cookies/<platform>/`).

---

## 7.2 Thread-Safe Mutex Leases & Cooldowns ([`utils/cookie_pool.py`](file:///D:/Osam/utils/cookie_pool.py))

* **Exclusive Mutex Lease**: When a worker requests an account session, `global_cookie_pool.acquire_lease(platform)` grants exclusive access to that cookie file, preventing concurrent collisions on the same account.
* **Exponential Cooldown Penalties**: If an account encounters a rate-limit (HTTP 429) or checkpoint gate, the pool applies an exponential cooldown timer ($30\text{s} \to 300\text{s}$) before returning the session to rotation.

---

# 8. Storage, Media Pipeline & Atomic Serialization

---

## 8.1 3-Level File Hierarchy

```
data/
└── <platform>/
    └── <target_handle>/
        ├── profile.json           # UserProfile schema
        ├── profile_photo.jpg      # High-res profile avatar
        ├── profile_banner.jpg     # Profile header banner
        ├── posts.csv              # Flattened tabular CSV
        ├── network/               # Follower & following network graphs
        │   ├── followers.json
        │   └── following.json
        ├── likes.json             # Liked posts archive
        └── <post_id>/             # Isolated Post Archive
            ├── post_details.json  # Complete Post schema
            ├── comments.json      # Array of Comment objects
            ├── reposters.json     # Retweeters profile dossiers
            ├── likers.json        # Likers profile dossiers
            ├── documents/         # Attached documents (PDF, APK, DOCX)
            ├── comment_media/     # Images & GIFs in comments
            └── media/             # Photos & Videos (.jpg, .mp4)
```

---

## 8.2 Atomic Temporary-File Swap Mechanics ([`utils/storage.py`](file:///D:/Osam/utils/storage.py))

All JSON, CSV, and media file writes follow an atomic temporary-file swap:
1. Data writes to a unique temporary file: `{dest_path}.{uuid}.tmp`.
2. Flushed and synced to disk.
3. Swapped atomically using `os.replace(temp_path, dest_path)`.
4. Guarantees zero corrupt, partial, or locked files even during unexpected process termination.

---

## 8.3 Asynchronous Media Downloader & Task Deduplication ([`utils/media.py`](file:///D:/Osam/utils/media.py), [`main.py`](file:///D:/Osam/main.py))

* Concurrent downloads throttled via `asyncio.Semaphore(5)`.
* Automatic task deduplication by destination path prevents simultaneous write race conditions.
* Exponential retry backoff ($2\text{s}, 5\text{s}, 8\text{s}, 12\text{s}, 16\text{s}$).

---

# 9. Cyber Command Center GUI & Frontend Architecture

---

## 9.1 FastAPI REST API Master Reference

| Method | Endpoint | Description | Query / Body Schema |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/scrape` | Launch new scraping mission | `ScrapeRequest` JSON |
| `GET` | `/api/jobs` | List active & completed missions | None |
| `GET` | `/api/jobs/{id}` | Get telemetry for single job | None |
| `GET` | `/api/jobs/{id}/logs` | Get log buffer for single job | None |
| `POST` | `/api/jobs/{id}/stop` | Cancel single job | None |
| `POST` | `/api/jobs/stop-all` | Cancel all active fleet missions | None |
| `GET` | `/api/data/platforms` | List platforms with scraped data | None |
| `GET` | `/api/data/{platform}` | List targets for platform | None |
| `GET` | `/api/data/{platform}/{target}/profile` | Get target `UserProfile` | None |
| `GET` | `/api/data/{platform}/{target}/posts` | Get target posts summary list | `limit` (int, default: 150) |
| `GET` | `/api/data/{platform}/{target}/post/{id}` | Get full post details & comments | None |
| `GET` | `/api/media/{path:path}` | Serve media file with security headers | None |
| `GET` | `/api/proxies` | List proxies with health status | None |
| `POST` | `/api/proxies` | Batch import proxies | `AddProxiesRequest` JSON |
| `POST` | `/api/proxies/test-all` | Test all proxies asynchronously | None |
| `GET` | `/api/cookies` | List cookie files inventory | None |
| `GET` | `/api/cookies/leases` | Get active cookie mutex leases | None |
| `POST` | `/api/cookies/upload` | Upload Netscape cookie file | `platform` + multipart file |
| `DELETE`| `/api/cookies/{platform}/{filename}` | Delete cookie file | None |
| `WS` | `/ws/{job_id}` | WebSocket live log streaming | None |

---

## 9.2 Obsidian Tech Noir Design System & Workspaces

Inspired by the Google Stitch project design tokens:
* **Color Palette**:
  - Background: `#0b1326`
  - Container Surface: `#171f33`
  - Primary Cyan: `#38bdf8` / `#00e5ff`
  - Accent Emerald: `#4edea3`
  - Accent Rose: `#f43f5e`
  - Accent Amber: `#facc15`
  - Text Primary: `#dae2fd`
  - Text Dim: `#8da2cb`
* **Workspaces**:
  1. **Fleet Studio**: Mission launcher, concurrency controls, and active missions deck.
  2. **Data Vault**: High-speed archive browser, target profile dossiers, and post detail inspector (polls, documents, community notes, comments).
  3. **Proxy Hub**: Gateway connectivity matrix and batch import modal.
  4. **Cookie Pool**: Account session visualizer with live mutex lease badges.

---

## 9.3 Frontend State Machine & XSS Neutralization ([`gui/static/js/app.js`](file:///D:/Osam/gui/static/js/app.js))

* **State Cache**: `state.jobs`, `state.sockets`, `state.jobLogs`, `state.fleetLogs`.
* **Sanitization Layer**:
  - `escapeHtml(str)`: Converts `&`, `<`, `>`, `"`, `'` to HTML character entities.
  - `escapeJs(str)`: Sanitizes strings before template injection.
  - `safeUrl(url)`: Enforces `http://`, `https://`, or relative paths, rejecting `javascript:` and protocol-relative `//` vectors.
* **Security Headers on Media**:
  - `X-Content-Type-Options: nosniff`
  - `Content-Security-Policy: default-src 'none'`

---

# 10. Configuration Reference (`config.py`)

| Parameter | Type | Default | Description |
| :--- | :---: | :---: | :--- |
| `PROXY_URL` | `Optional[str]` | `None` | Default global upstream proxy URL. |
| `OUTPUT_DIR` | `str` | `"./data"` | Base root directory for data vault storage. |
| `MAX_POSTS` | `int` | `12` | Default posts limit per target. |
| `MAX_COMMENTS` | `int` | `10` | Default comments limit per post. |
| `DOWNLOAD_MEDIA` | `bool` | `True` | Whether to download media files by default. |
| `OUTPUT_FORMAT` | `str` | `"both"` | Data output formats (`"json"`, `"csv"`, `"both"`). |
| `MAX_CONCURRENT_WORKERS` | `int` | `3` | Default concurrent worker threads. |
| `COOKIE_COOLDOWN_SEC` | `int` | `30` | Rate-limit cooldown duration for locked cookies. |
| `TIMEOUT` | `float` | `30.0` | Network request timeout in seconds. |
| `RETRY_ATTEMPTS` | `int` | `3` | Scraper retry count for transient network errors. |
| `DELAY_RANGE` | `Tuple[float, float]` | `(2.0, 5.0)` | Random human sleep interval between page actions. |

---

# 11. CLI Orchestrator Reference (`main.py`)

### Usage Syntax:
```bash
python main.py <PLATFORM> [OPTIONS] -- <TARGET_HANDLES...>
```

### Complete Options Glossary:
* `-p, --posts <N>`: Maximum posts to scrape (default: 12).
* `--all-posts`: Scrape all posts until timeline end.
* `-cm, --comments <N>`: Maximum comments per post (default: 10).
* `--all-comments`: Scrape all comments in threads.
* `-m, --media / -nm, --no-media`: Toggle media file downloading.
* `-f, --force`: Force re-scraping existing cached posts.
* `-c, --cookies <PATH>`: Explicit path to Netscape cookie file.
* `-pr, --proxy <URL>`: Upstream proxy URL or `"auto"` for pool rotation.
* `--pacing <MODE>`: Pacing speed profile (`stealth`, `balanced`, `turbo`).
* `-w, --workers <N>`: Concurrency worker threads count (1-10).
* `--hashtag`: Treat target arguments as hashtags rather than account handles.
* `-o, --output <DIR>`: Custom base data directory (default: `./data`).

### Example CLI Invocations:
```bash
# Scrape Instagram profile with 3 workers and auto proxy rotation
python main.py instagram -p 50 -cm 20 -w 3 -pr auto -- elonmusk

# Scrape Telegram channel documents and polls
python main.py telegram -p 100 -- durov

# Scrape Reddit subreddit with NSFW bypass
python main.py reddit -p 30 -- technology

# Scrape X (Twitter) with stealth pacing
python main.py x -p 25 --pacing stealth -- OpenAI
```

---

# 12. Cyber Security, Defense-in-Depth & Quality Assurance

```
┌──────────────────────────────────────────────────────────────────┐
│                   DEFENSE-IN-DEPTH SECURITY                      │
└─────────────────────────────────┬────────────────────────────────┘
        ┌─────────────────────────┼─────────────────────────┐
        ▼                         ▼                         ▼
┌─────────────────┐       ┌─────────────────┐       ┌─────────────────┐
│ Dual-Stack SSRF │       │ Path Traversal  │       │  XSS & Protocol │
│  DNS Resolver   │       │ Containment &   │       │  Sanitization & │
│ (Fail-Closed)   │       │  Atomic Writes  │       │ Security Headers│
└─────────────────┘       └─────────────────┘       └─────────────────┘
```

1. **Dual-Stack DNS SSRF Shield**: Fail-closed resolution evaluating both IPv4 and IPv6 before establishing TCP handshakes, blocking internal, cloud metadata, link-local, and loopback endpoints.
2. **Path Traversal Containment**: Verification of target directory boundaries using `Path.is_relative_to()`.
3. **Atomic File Operations**: Safe staging in temporary files (`.tmp`) followed by atomic rename swaps (`os.replace`).
4. **Media Stored XSS Mitigation**: Response injection of `X-Content-Type-Options: nosniff` and `Content-Security-Policy: default-src 'none'`.
5. **Cross-Platform Process Cleanup**: Parent and child browser process group termination preventing memory leaks and zombie processes.
6. **Task Deduplication**: Memory set hashing preventing concurrent write collisions on shared media assets.
7. **Credential Protection**: Automatic masking of upstream credentials in commands, logs, and API outputs.
