# 🏛️ TRINETRA & OSAM SCRAPEFLEET // Engineering Architecture & Operations Manual

> **Document Version**: 4.0.0-ENTERPRISE  
> **Security Classification**: DEFENSE OSINT / INTERNAL REFERENCE  
> **System Name**: Social Sherlock (TRINETRA OSINT Platform + Osam ScrapeFleet Engine)  
> **Target Environment**: Windows 11 / Linux (Ubuntu 22.04 LTS / Debian 12) / Docker Engine 24+  

---

## 📑 Table of Contents

1. [System Topology & High-Level Architecture](#1-system-topology--high-level-architecture)
2. [Data Lifecycle: From Keyword to PostgreSQL Vault](#2-data-lifecycle-from-keyword-to-postgresql-vault)
3. [Component Breakdown](#3-component-breakdown)
   - [3.1 TRINETRA OSINT Application (`sandbox/`)](#31-trinetra-osint-application-sandbox)
   - [3.2 Osam ScrapeFleet Engine (`scrapper/Osam/`)](#32-osam-scrapefleet-engine-scrapperosam)
   - [3.3 The OsamBridge Subprocess Architecture](#33-the-osambridge-subprocess-architecture)
4. [PostgreSQL 16 Vault Schema & Data Dictionary](#4-postgresql-16-vault-schema--data-dictionary)
5. [CookiePool Mutex Leasing & Anti-Detection](#5-cookiepool-mutex-leasing--anti-detection)
6. [Operator Runbook: Step-by-Step Deployment](#6-operator-runbook-step-by-step-deployment)
7. [API Specification & cURL Reference](#7-api-specification--curl-reference)
8. [Troubleshooting & Recovery Matrix](#8-troubleshooting--recovery-matrix)

---

## 1. System Topology & High-Level Architecture

The platform uses a decoupled, hybrid architecture designed for resilience, anti-ban protection, and high-performance querying.

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                               OPERATOR WORKSTATION / WEB UI                             │
│                           React 18 + Vite (Port 5173 / HTTP)                           │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ REST / WebSocket
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                             FASTAPI BACKEND GATEWAY (Port 8000)                        │
│                                (sandbox/main.py)                                       │
├───────────────────────────────────────────┬────────────────────────────────────────────┤
│  • AI Query Dispatcher (LM Studio API)    │  • Agentic Disambiguator & Lead Pivoting   │
│  • MinHash News Ingestion Engine          │  • Sentiment & Bot Detection Analyzers     │
│  • Search Dork Matrix Engine              │  • Cytoscape Knowledge Graph Synthesizer   │
└─────────────────────┬─────────────────────┴──────────────────────┬─────────────────────┘
                      │                                            │
        Subprocess IPC│                               Async SQLAlchemy Pool
                      ▼                                            ▼
┌───────────────────────────────────────────┐  ┌─────────────────────────────────────────┐
│     OSAM SCRAPEFLEET ENGINE (ISOLATED)    │  │       CENTRAL INTELLIGENCE VAULT        │
│          (scrapper/Osam/main.py)          │  │       PostgreSQL 16 (Port 5436)         │
├───────────────────────────────────────────┤  ├─────────────────────────────────────────┤
│  • Playwright / Patchright Automation     │  │  • investigations                       │
│  • Scrapling Dynamic Fingerprint Masking  │  │  • social_posts (JSONB metrics/media)   │
│  • Mutex CookiePool Lease Manager         │  │  • post_comments                        │
│  • Instagram, X, FB, Reddit, TG Scrapers  │  │  • engagement_history                   │
│  • SSRF-Safe Media Downloader             │  │  • news_articles & knowledge_nodes      │
└───────────────────────────────────────────┘  └────────────────────┬────────────────────┘
                                                                    │ Dense Embeddings
                                                                    ▼
                                               ┌─────────────────────────────────────────┐
                                               │            QDRANT VECTOR DB             │
                                               │          (Port 6333 / 6334)             │
                                               └─────────────────────────────────────────┘
```

---

## 2. Data Lifecycle: From Keyword to PostgreSQL Vault

When an analyst enters an investigation prompt (e.g. `"Narendra Modi"` or `"Abid Jutt connection with Shahzad Bhatti"`):

```mermaid
sequenceDiagram
    autonumber
    actor Analyst
    participant UI as Web Dashboard
    participant API as FastAPI Gateway
    participant LLM as LM Studio Qwen 3.5
    participant Recon as News & Dork Fleet
    participant Bridge as OsamBridge
    participant Osam as Osam Scraper Engine
    participant DB as PostgreSQL 16 Vault

    Analyst->>UI: Enter Target Keyword
    UI->>API: POST /api/investigate/ { query }
    API->>LLM: Prompt Expansion (DISPATCHER_PROMPT)
    LLM-->>API: OSINT Matrix (Entities, Dorks, Target Handles)
    
    par Parallel Ingestion Fleet
        API->>Recon: Ingest News RSS & Dork Matrix
        API->>Bridge: Handoff Target Handles (@x, @ig)
    end

    Bridge->>Bridge: Auto-Sync Cookies (cookie_sync.py)
    Bridge->>Osam: Spawn Subprocess (main.py <platform> <target> -p 20)
    Osam->>Osam: Acquire Cookie Lease (global_cookie_pool)
    Osam->>Osam: Anti-Bot Browser Crawl (15-20 Posts + Comments)
    Osam-->>Bridge: Scraped Posts, Comments, Media Assets

    Bridge->>DB: INSERT INTO social_posts & post_comments (Direct Ingestion)
    Recon->>DB: INSERT INTO news_articles
    
    API->>DB: Fetch All Ingested Intelligence
    API->>API: Construct Knowledge Graph & Executive Brief
    API-->>UI: Complete Dossier + Graph Available (< 200ms cache)
    UI-->>Analyst: Real-time Visual Inspection in /vault
```

---

## 3. Component Breakdown

### 3.1 TRINETRA OSINT Application (`sandbox/`)

#### 1. AI Query Dispatcher (`app/services/dispatcher.py`)
- Interfaces with local LM Studio via standard OpenAI-compatible API (`http://127.0.0.1:1234/v1/chat/completions`).
- Temperature set to `0.2` for deterministic parsing.
- Outputs structured collection matrix:
  - `key_entities`: Distinct person, organization, location, or vehicle identifiers.
  - `news_queries`: Targeted Google News RSS queries.
  - `reddit_subreddits`: Region- or topic-specific communities.
  - `target_accounts`: Platform-native handles for X, Instagram, Facebook, and Reddit.
  - `dork_queries`: High-yield search operators (`filetype:pdf`, `site:gov.in`).
- Deterministic fallback: If the LLM is offline, a rule-based regex tokenizer guarantees continuity.

#### 2. Central Intelligence Vault (`app/db/models_vault.py`)
- Async SQLAlchemy ORM connected to PostgreSQL 16 on port `5436`.
- Tables are indexed on `(investigation_id, platform)`, `(post_id)`, and `(created_at)`.
- Unique constraints prevent duplicate post entries across repetitive scans.

#### 3. Agentic Disambiguator & Pivot Engine (`app/services/disambiguator.py`)
- Filters external social chatter and homonyms based on entity relevance scores.
- **Direct Target Account Bypass**: Posts harvested directly from the target person's verified handle bypass topical filtering (`disambiguation_status = 'OFFICIAL_TARGET_POST'`) and are preserved directly in PostgreSQL.

---

### 3.2 Osam ScrapeFleet Engine (`scrapper/Osam/`)

#### 1. Anti-Detection Stealth Architecture
- **Browser Automation**: Driven by `patchright` (a drop-in undetected Playwright fork) and `scrapling` Dynamic Fetchers.
- **Fingerprint Masking**:
  - Nullifies `window.navigator.webdriver`.
  - Injects realistic Canvas, WebGL, and AudioContext noise.
  - Rotates real Chrome user-agents across Windows, macOS, and Linux.
- **Pacing**: Anti-detection request delays randomly jittered between `3.0s` and `8.0s`.

#### 2. Platform Scraper Modules
| Platform Module | Extraction Mechanism | Output Entities |
|---|---|---|
| `scrapers/instagram.py` | Producer-Consumer shortcode queue, GraphQL/REST `/api/v1/` interception | User bio, posts, reels, child replies, likers, HD media |
| `scrapers/x.py` | Twitter Web GraphQL response interceptor | Tweets, threads, quote tweets, impressions, bookmarks |
| `scrapers/facebook.py` | XPath/CSS resilient locators with dynamic scroll | Posts, stories, reactions, nested comments |
| `scrapers/reddit.py` | Direct JSON endpoint parser (`.json`) with NSFW bypass | Submissions, author flair, comment trees, upvotes |
| `scrapers/telegram.py` | Public channel preview (`t.me/s/`) parser | Broadcast messages, forwarded links, reactions, views |

---

### 3.3 The OsamBridge Subprocess Architecture

To eliminate namespace collisions (such as dual `config.py` definitions) and avoid event loop deadlocks between FastAPI and Playwright's synchronous threads, **OsamBridge launches Osam in an isolated Python subprocess**:

```python
# sandbox/app/scrapers/social/osam_bridge.py
proc = await asyncio.create_subprocess_exec(
    sys.executable,
    "-u",
    str(OSAM_MAIN_PY),
    platform,
    target,
    "-p", str(posts_to_scrape),
    "-cm", str(max_comments),
    "-o", str(scratch_dir),
    cwd=str(OSAM_DIR),
    stdout=asyncio.subprocess.PIPE,
    stderr=asyncio.subprocess.PIPE,
)
```

#### Key Ingestion Logic:
1. **Cookie Sync**: Triggers `cookie_sync.py` to copy all persona cookies from `Cookies/` into `scrapper/Osam/cookies/<platform>/`.
2. **Execution**: Spawns Osam with isolated scratch directory `sandbox/output/osam_scratch/<run_id>`.
3. **Temporal Filtering**: Filters harvested posts against `year_filter` and `month_filter`.
4. **Direct PostgreSQL Storage**: Creates `SocialPost`, `PostComment`, and `EngagementHistory` rows in PostgreSQL.
5. **Media Asset Migration**: Moves downloaded media to permanent directory `sandbox/output/media/` and records relative paths.
6. **Scratch Cleanup**: Deletes the temporary scratch JSON files from disk.

---

## 4. PostgreSQL 16 Vault Schema & Data Dictionary

### Entity Relationship Diagram

```mermaid
erDiagram
    investigations ||--o{ social_posts : "contains"
    investigations ||--o{ news_articles : "contains"
    investigations ||--o{ knowledge_nodes : "synthesizes"
    social_posts ||--o{ post_comments : "has"
    social_posts ||--o{ engagement_history : "tracks"
    knowledge_nodes ||--o{ knowledge_edges : "connects"

    investigations {
        uuid id PK
        string raw_query
        string normalized_query
        string status
        timestamp created_at
        text executive_brief
    }

    social_posts {
        uuid id PK
        uuid investigation_id FK
        string platform
        string post_id
        string author_handle
        string author_name
        text post_url
        timestamp posted_at
        timestamp scraped_at
        text content_text
        jsonb media_assets
        jsonb current_metrics
        float sentiment_score
    }

    post_comments {
        uuid id PK
        uuid post_id FK
        uuid investigation_id FK
        string author_handle
        timestamp commented_at
        text comment_text
        float sentiment_score
        boolean is_bot_suspected
    }

    engagement_history {
        uuid id PK
        uuid post_id FK
        timestamp snapshot_at
        integer views_count
        integer likes_count
        integer comments_count
        integer shares_count
    }

    news_articles {
        uuid id PK
        uuid investigation_id FK
        string title
        text url
        string publisher_domain
        timestamp published_at
        text full_text
        float threat_score
    }
```

---

## 5. CookiePool Mutex Leasing & Anti-Detection

The `CookiePool` (`scrapper/Osam/utils/cookie_pool.py`) ensures that individual user credentials are treated as exclusive physical resources:

- **Strict 1:1 Mutex**: A cookie file is never checked out by more than one worker thread simultaneously.
- **Cooldown Timers**: After a worker releases a cookie lease, a cooldown period (default: `15.0s`) prevents immediate re-leasing, emulating human behavioral pacing.
- **Compromise Flagging**: If a scraper detects a bot challenge (`BotChallengeError` / `DetectionError`), the active lease is marked compromised and penalized with a `300.0s` quarantine.

### Directory Mapping
```text
Cookies/
├── Aamanankit/
│   ├── aaman_ig.txt  ──► scrapper/Osam/cookies/instagram/aamanankit_aaman_ig.txt
│   ├── aaman_x.txt   ──► scrapper/Osam/cookies/x/aamanankit_aaman_x.txt
│   └── aaman_red.txt ──► scrapper/Osam/cookies/reddit/aamanankit_aaman_red.txt
└── Jaaman/
    ├── jaaman_fb.txt ──► scrapper/Osam/cookies/facebook/jaaman_jaaman_fb.txt
    └── ...
```

---

## 6. Operator Runbook: Step-by-Step Deployment

### 1. Booting the Environment

#### Terminal 1: Docker Containers
```powershell
cd c:\Users\mrudu\Desktop\sandbox\sandbox
docker compose up -d
docker ps
```
*Verify that `trinetra-postgres` and `trinetra-qdrant` are running and healthy.*

#### Terminal 2: LM Studio (AI Engine)
1. Open LM Studio.
2. Load model: `qwen/qwen3.5-9b` (or similar).
3. Start local server on Port `1234`.

#### Terminal 3: Backend Gateway (FastAPI)
```powershell
cd c:\Users\mrudu\Desktop\sandbox\sandbox
.\venv\Scripts\Activate.ps1
python main.py
```
*Verify API listening at `http://0.0.0.0:8000`.*

#### Terminal 4: Web Command Center (Vite)
```powershell
cd c:\Users\mrudu\Desktop\sandbox\sandbox\frontend
npm run dev
```
*Open browser at `http://localhost:5173`.*

---

## 7. API Specification & cURL Reference

### 1. Execute an Investigation
```bash
curl -X POST "http://localhost:8000/api/investigate/" \
     -H "Content-Type: application/json" \
     -d '{"query": "Narendra Modi", "force_refresh": false}'
```

### 2. Launch On-Demand Osam Deep Scraping
```bash
curl -X POST "http://localhost:8000/api/investigate/osam-deep-scrape" \
     -H "Content-Type: application/json" \
     -d '{
       "platform": "instagram",
       "target": "narendramodi",
       "max_posts": 20,
       "max_comments": 10,
       "year_filter": 2025,
       "month_filter": null,
       "download_media": true
     }'
```

### 3. Query Central Vault Social Posts
```bash
curl -X GET "http://localhost:8000/api/investigate/vault/records?table=social_posts&platform=instagram&page=1&page_size=20"
```

---

## 8. Troubleshooting & Recovery Matrix

| Symptom | Probable Cause | Corrective Action |
|---|---|---|
| `ConnectionRefusedError: WinError 1225` | PostgreSQL service bound to IPv6 `::1` or Docker down | Confirm Docker is running: `docker compose up -d`. Verify `config.py` uses `@[::1]:5436`. |
| `ModuleNotFoundError: No module named 'scrapling'` | Dependencies missing from virtual environment | Run: `pip install scrapling patchright curl_cffi aiofiles` in active venv. |
| `Timed out waiting for cookie lease` | All cookies for platform are active or in cooldown | Add more Netscape cookies to `Cookies/<Persona>/` and run `python app/scrapers/social/cookie_sync.py`. |
| `LM Server unreachable at http://127.0.0.1:1234` | LM Studio server not started | Open LM Studio, load model `qwen/qwen3.5-9b`, and click "Start Server". System automatically uses rule-based fallback. |
| Browser detection / Challenge page | Platform IP rate limit triggered | Enable Cloudflare WARP, connect residential proxy via `PROXY_URL`, or switch active persona cookie. |
