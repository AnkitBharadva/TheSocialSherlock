# Engineering Plan: Mass-Scale Telegram & Reddit Scrapers Integration

## Executive Summary
This document defines the complete technical implementation roadmap for adding mass-scale **Telegram** and **Reddit** data collectors to the **Osam** intelligence scraping framework. 

The implementation strictly preserves the existing software design patterns:
* **Zero Breaking Changes:** Maintains full backward compatibility with the existing Instagram, Facebook, and X modules.
* **Unified Data Contracts:** Direct serialization into standard Pydantic models (`Post`, `Comment`, `Reply`, `MediaItem`, `UserProfile`, `Engagement`).
* **Isolated File Persistence:** Automated storage into `./data/telegram/` and `./data/reddit/` utilizing `save_post_isolated()` and `download_post_media_isolated_sync()`.
* **Multi-Worker Task Queue Compatibility:** Seamless integration with `main.py` worker thread and task queue architecture.

---

## 1. System Architecture & Component Mapping

```mermaid
flowchart TD
    subgraph CLI_Entry["CLI & Task Queue Layer (main.py)"]
        CLI["Click CLI (--platform telegram/reddit)"]
        QUEUE["Thread-Safe Task Queue"]
        WORKER_POOL["Worker Agent Pool (Thread-1 ... Thread-N)"]
        CLI --> QUEUE
        QUEUE --> WORKER_POOL
    end

    subgraph Collectors["Collector Implementations"]
        direction TB
        subgraph TG_Module["scrapers/telegram.py"]
            TG_SESSION["Telethon Session Manager (Pool of .session files)"]
            TG_CORE["MTProto Channel Message Iterator"]
            TG_DISCUSS["Linked Discussion Group Extractor"]
            TG_MEDIA["Native MTProto Parallel Chunk Downloader"]
            TG_SESSION --> TG_CORE
            TG_CORE --> TG_DISCUSS
            TG_CORE --> TG_MEDIA
        end

        subgraph RD_Module["scrapers/reddit.py"]
            RD_CLIENT["Async HTTP + OAuth Client Pool"]
            RD_STREAM["Subreddit /r/{sub}/new.json Streamer"]
            RD_TREE["Recursive Comment Tree Parser (BFS/DFS)"]
            RD_MEDIA["v.redd.it DASH Video + Audio FFmpeg Merger"]
            RD_CLIENT --> RD_STREAM
            RD_STREAM --> RD_TREE
            RD_STREAM --> RD_MEDIA
        end
    end

    subgraph Normalization["Data Normalization Layer"]
        MODELS["Unified Pydantic Models (Post, Comment, Reply, MediaItem)"]
    end

    subgraph Storage["Storage & Media Layer (storage.py & media.py)"]
        STORE_JSON["save_post_isolated() -> ./data/{platform}/{target}/"]
        STORE_MEDIA["download_post_media_isolated_sync() -> ./media/"]
    end

    WORKER_POOL --> TG_Module
    WORKER_POOL --> RD_Module

    TG_Module --> MODELS
    RD_Module --> MODELS

    MODELS --> STORE_JSON
    MODELS --> STORE_MEDIA
```

---

## 2. Module 1: Telegram Collector Architecture (`scrapers/telegram.py`)

Telegram operates via the binary **MTProto protocol** rather than REST/HTML. The implementation uses **`Telethon`** over `asyncio`.

```
                    ┌────────────────────────────────────────┐
                    │      Telethon Session Pool Manager     │
                    │   (Pool of authorized .session files)  │
                    └───────────────────┬────────────────────┘
                                        │
                                        ▼
                    ┌────────────────────────────────────────┐
                    │      Channel Target Resolution         │
                    │  (client.get_entity: @channel / link)  │
                    └───────────────────┬────────────────────┘
                                        │
         ┌──────────────────────────────┴──────────────────────────────┐
         ▼                                                             ▼
┌──────────────────────────────┐                              ┌──────────────────────────────┐
│ Broadcast Message Extraction │                              │ Linked Discussion Scraper    │
│ • Text & Formatted Entities  │                              │ • GetDiscussionMessageRequest│
│ • Views, Forwards & Reactions│                              │ • Reply to message iteration │
│ • Forward Origin (fwd_from)  │                              │ • Nested comment metadata    │
└──────────────┬───────────────┘                              └──────────────┬───────────────┘
               │                                                             │
               └──────────────────────────────┬──────────────────────────────┘
                                              ▼
                               ┌──────────────────────────────┐
                               │ Map to Unified Post Model    │
                               └──────────────────────────────┘
```

### Key Engineering Features:
1. **Multi-Session Rotation:**
   * High-volume scraping triggers `FloodWaitError` (temporary rate-limit in seconds).
   * A `SessionPoolManager` monitors `FloodWaitError`. If wait time exceeds 60s, it instantly switches the worker to the next available `.session` file.
2. **Forward Origin Tracking (Network Analysis Vector):**
   * Extracts `message.fwd_from.from_id` and `message.fwd_from.from_name` to track cross-channel narrative diffusion.
3. **Discussion Group Resolution:**
   * Channel comments are located in a separate linked supergroup.
   * Invokes `GetDiscussionMessageRequest(peer=channel, msg_id=post_id)` to resolve the discussion thread and scrape nested comments.
4. **Native Chunked Media Streaming:**
   * Uses `client.download_media()` to stream photos, voice notes, video notes, and `.mp4` video files directly into `./data/telegram/{target}/media/`.

---

## 3. Module 2: Reddit Collector Architecture (`scrapers/reddit.py`)

Reddit features a tree-structured discussion hierarchy. The scraper implements a **Dual-Mode Engine** (Unauthenticated `.json` stream + Authenticated OAuth `asyncpraw`).

```
                    ┌────────────────────────────────────────┐
                    │         Dual Ingestion Engine          │
                    │  (Unauthenticated JSON / OAuth PRAW)   │
                    └───────────────────┬────────────────────┘
                                        │
                                        ▼
                    ┌────────────────────────────────────────┐
                    │     Subreddit Submission Streamer      │
                    │   (/r/{sub}/new.json?limit=100)        │
                    └───────────────────┬────────────────────┘
                                        │
         ┌──────────────────────────────┴──────────────────────────────┐
         ▼                                                             ▼
┌──────────────────────────────┐                              ┌──────────────────────────────┐
│  v.redd.it DASH Media Engine │                              │ Recursive Comment Tree (BFS) │
│ • Download Video DASH_720.mp4│                              │ • /comments/{id}.json        │
│ • Download Audio DASH_audio  │                              │ • Flatten nested replies     │
│ • FFmpeg Merge -> output.mp4 │                              │ • Resolve author & scores    │
└──────────────┬───────────────┘                              └──────────────┬───────────────┘
               │                                                             │
               └──────────────────────────────┬──────────────────────────────┘
                                              ▼
                               ┌──────────────────────────────┐
                               │ Map to Unified Post Model    │
                               └──────────────────────────────┘
```

### Key Engineering Features:
1. **Recursive Comment Tree Flattening:**
   * Fetches `/r/{subreddit}/comments/{post_id}.json?depth=5`.
   * Traverses the comment forest using Breadth-First Search (BFS), mapping top-level nodes to `Comment` and sub-nodes to `Reply` models.
2. **DASH Video & Audio Stream Merging:**
   * Native Reddit videos (`v.redd.it`) separate video and audio streams.
   * Scraper downloads `DASH_video.mp4` and `DASH_audio.mp4`, invoking a headless `ffmpeg -i video.mp4 -i audio.mp4 -c copy output.mp4` sub-process to generate playable media.
3. **Adaptive Backoff & Rate-Limit Tracking:**
   * Monitors `x-ratelimit-remaining` and `x-ratelimit-reset` HTTP headers to prevent 429 throttling.

---

## 4. Unified Data Model Mapping Specification

| Osam Unified Model | Telegram Data Source | Reddit Data Source |
| :--- | :--- | :--- |
| **`Post.post_id`** | `str(message.id)` | `submission.id` (e.g., `"1g4abc"`) |
| **`Post.post_url`** | `https://t.me/{channel}/{msg_id}` | `https://reddit.com{permalink}` |
| **`Post.post_type`** | `"video" \| "photo" \| "text"` | `"video" \| "photo" \| "text" \| "link"` |
| **`Post.caption`** | `message.text` | `f"{title}\n\n{selftext}"` |
| **`Post.posted_at`** | `message.date.isoformat()` | `datetime.fromtimestamp(created_utc).isoformat()` |
| **`Engagement.like_count`** | Sum of message emoji reactions | `submission.ups` (upvotes) |
| **`Engagement.comment_count`** | Count of linked discussion replies | `submission.num_comments` |
| **`Engagement.share_count`** | `message.forwards` count | `submission.num_crossposts` |
| **`Engagement.view_count`** | `message.views` count | `submission.view_count` |
| **`Comment.comment_id`** | `str(reply_msg.id)` | `comment.id` (e.g., `"k7xyz"`) |
| **`Comment.replies`** | Sub-replies to discussion message | Child nodes in comment tree (`Reply` objects) |

---

## 5. Implementation Steps & Roadmap

### Phase 1: Environment & Dependency Setup
* Add required libraries to `requirements.txt`:
  ```
  telethon>=1.34.0
  asyncpraw>=7.7.1
  ffmpeg-python>=0.2.0
  ```

### Phase 2: Telegram Collector Implementation (`scrapers/telegram.py`)
1. Create `TelegramScraper` inheriting from `BaseScraper`.
2. Implement `scrape_channel(channel_name, max_posts)`:
   * Connect to Telegram via Telethon client pool.
   * Pull messages, reactions, views, and forwards.
   * Pull linked discussion comments via `GetDiscussionMessageRequest`.
3. Implement `download_media_chunked()` using Telethon's native chunk streaming.

### Phase 3: Reddit Collector Implementation (`scrapers/reddit.py`)
1. Create `RedditScraper` inheriting from `BaseScraper`.
2. Implement `scrape_subreddit(subreddit_name, max_posts)`:
   * Query `/r/{subreddit}/new.json` with randomized User-Agent and proxy rotation.
   * Traverse comment forest via `/comments/{post_id}.json`.
3. Implement `_merge_reddit_dash_video()` using `ffmpeg` for `v.redd.it` content.

### Phase 4: CLI & Orchestration Integration (`main.py`)
1. Extend Click CLI platform argument choices:
   ```python
   @click.argument("platform", type=click.Choice(["facebook", "instagram", "x", "twitter", "telegram", "reddit"], case_sensitive=False))
   ```
2. Update `worker_agent_run()` to route `"telegram"` and `"reddit"` tasks to their respective scrapers.

### Phase 5: Verification & End-to-End Testing
1. **Telegram Single Channel Test:**
   `python main.py telegram durov --max-posts 5 --max-comments 10`
2. **Reddit Subreddit Test:**
   `python main.py reddit technology --max-posts 5 --max-comments 10`
3. **Multi-Worker Queue Test:**
   `python main.py reddit news technology worldnews --max-posts 10`

---

## 6. Resilience & Anti-Blocking Matrix

| Challenge | Telegram Strategy | Reddit Strategy |
| :--- | :--- | :--- |
| **Rate Limiting** | `FloodWaitError` trap $\rightarrow$ automated session rotation + sleep backoff. | `429 Too Many Requests` trap $\rightarrow$ proxy rotation + exponential backoff. |
| **Blocked / Banned IPs** | MTProto datacenter proxying (`MTProxy` / SOCKS5). | Residential HTTP/HTTPS proxy pool rotation. |
| **Authentication Walls** | Multi-account `.session` file authorization pool. | Auto-switch from unauthenticated JSON to authenticated OAuth client ID pool. |
| **Corrupted Media Downloads**| `.tmp` atomic download pattern with file size verification. | Separate audio/video stream validation before FFmpeg merge. |
