# 🕵️‍♂️ Social Sherlock // TRINETRA OSINT & ScrapeFleet Platform

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Qdrant](https://img.shields.io/badge/Qdrant_Vector_DB-DC2626?style=for-the-badge&logo=qdrant&logoColor=white)](https://qdrant.tech/)
[![React](https://img.shields.io/badge/React_18_%2B_Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Playwright](https://img.shields.io/badge/Playwright%2FPatchright-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)](https://playwright.dev/)
[![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

**Enterprise-Grade Autonomous OSINT Investigation Framework, Multi-Platform Stealth Browser Scraping Fleet, and Central Intelligence Vault.**

[Architecture](#-system-architecture) •
[Key Features](#-key-features) •
[Quick Start](#-quick-start) •
[Pipeline Flow](#-how-it-works) •
[Vault Explorer & UI](#-central-vault-explorer--ui) •
[API Reference](#-api-reference) •
[Cookie Management](#-cookie-pool--persona-management)

</div>

---

## 🌟 Executive Overview

**Social Sherlock (TRINETRA)** is an all-in-one cyber-intelligence platform engineered for automated person-of-interest reconnaissance, cross-platform social extraction, entity relationship graphing, and private offline RAG intelligence synthesis.

It bridges two powerful systems:
1. **TRINETRA OSINT Engine (`sandbox/`)**: High-precision AI query expansion (via local LM Studio Qwen 3.5), autonomous entity extraction, targeted Google Dork matrix execution, news RSS min-hash deduplication, Cytoscape knowledge graph mapping, and the **Central PostgreSQL Intelligence Vault**.
2. **Osam ScrapeFleet Commander (`scrapper/Osam/`)**: A stealth multi-agent browser scraping engine built on **Playwright**, **Patchright**, and **Scrapling**. Features dynamic anti-bot fingerprint rotation, multi-persona Netscape cookie leasing, and deep timeline extraction across **Instagram, X (Twitter), Facebook, Reddit, and Telegram**.

### 🔗 The Unified Bridge
When an investigator searches an entity or keyword, TRINETRA autonomously discovers candidate social handles and **hands them off directly to Osam**. Osam scrapes a minimum of **15–20 posts and comments per profile**, persists the normalized data directly into **PostgreSQL** (`social_posts`, `post_comments`, `engagement_history`), and surfaces the intelligence in an interactive Cyber-Industrial UI equipped with on-demand **Deep Scraping (with custom post volume and year/month temporal filters)**.

---

## 📐 System Architecture

```mermaid
flowchart TD
    User["👤 Investigator / Analyst"] -->|Natural Language Prompt or Target Name| Dispatcher["🧠 AI Query Dispatcher (LM Studio Qwen 3.5)"]
    
    subgraph Recon ["Tier 1: Reconnaissance & Target Discovery"]
        Dispatcher -->|OSINT Collection Matrix| NewsEngine["📰 News RSS Engine (MinHash Deduplication)"]
        Dispatcher -->|Search Dork Matrix| DorkEngine["🔍 Targeted Dork Engine (filetype:pdf, site:gov.in)"]
        Dispatcher -->|Discovers Handles: @x, @ig, u/red| TargetAccounts["🎯 Discovered Target Social Handles"]
    end

    subgraph Bridge ["Tier 2: Osam ScrapeFleet Bridge"]
        TargetAccounts -->|15-20 Min Posts Handoff| OsamBridge["⚡ OsamBridge Subprocess Worker"]
        CookieStore["🍪 Persona Cookies (Cookies/*/*.txt)"] -->|Auto-Sync & Validation| CookieSync["🔄 Cookie Synchronizer"]
        CookieSync -->|Exclusive Mutex Leases| CookiePool["🔐 Osam CookiePool"]
        CookiePool --> OsamBridge
        OsamBridge -->|Playwright / Patchright / Scrapling| Scrapers["🕷️ Stealth Scraper Workers (IG, X, FB, Reddit, TG)"]
    end

    subgraph Storage ["Tier 3: Central Intelligence Vault & Vector Store"]
        Scrapers -->|Structured Ingestion| Postgres[("🐘 PostgreSQL 16 Vault<br/>• social_posts<br/>• post_comments<br/>• engagement_history<br/>• news_articles<br/>• knowledge_nodes")]
        NewsEngine --> Postgres
        DorkEngine --> Postgres
        Postgres --> Qdrant[("🔴 Qdrant Vector Store (Dense Embeddings)")]
    end

    subgraph Analytics ["Tier 4: Graph & RAG Synthesis"]
        Postgres --> Disambiguator["⚖️ Agentic Disambiguator & Pivot Engine"]
        Disambiguator --> Sentiment["💬 Comment & Bot Probability Analyzer"]
        Sentiment --> KGBuilder["🕸️ Cytoscape Knowledge Graph Builder"]
        KGBuilder --> RAG["📑 SENTINEL Executive Brief (Offline LLM RAG)"]
    end

    subgraph Interface ["Tier 5: Analyst Command Center"]
        RAG --> Dashboard["💻 React 18 + Vite Cyber Dashboard"]
        Postgres --> VaultExplorer["🏛️ PostgreSQL Vault Explorer (/vault)"]
        VaultExplorer -->|On-Demand Deep Scrape Button| OsamBridge
        Dashboard --> User
        VaultExplorer --> User
    end
```

---

## ⚡ Key Features

### 1. 🎯 Autonomous Target Discovery & Handoff
- Expands relational prompts (e.g. `"abid jutt connection with shahzad bhatti"`, `"narendra modi"`, `"elon musk"`) into distinct key entities.
- Autonomously generates and resolves platform-native usernames for **X, Instagram, Facebook, Reddit, and Telegram**.
- Hands off discovered handles to the Osam engine without manual intervention.

### 2. ⚡ Osam ScrapeFleet Engine (Playwright / Patchright / Scrapling)
- **Instagram**: Timeline extraction, reel captions, user profile metrics, child comment replies, likers, and HD photo/video assets.
- **X (Twitter)**: GraphQL response interception, tweet threads, quote tweets, impressions/views, and source client tracking.
- **Reddit**: Native JSON endpoint crawling, recursive comment forests, gallery media, and score telemetry.
- **Facebook**: Resilient XPath/CSS extraction, story/post ID parsers, reaction breakdowns, and comments.
- **Telegram**: Public broadcast channel scraping (`t.me/s/`), forward source origins, and media links.

### 3. 🐘 PostgreSQL-First Storage (No JSON Clutter)
- Bypasses unmanaged local JSON files.
- Directly maps posts, profiles, and comments into normalized relational schemas:
  - `social_posts`: Author, platform, native post ID, captions, JSONB engagement metrics, JSONB media assets.
  - `post_comments`: Individual comments with timestamps, author handles, sentiment, and bot probability.
  - `engagement_history`: Time-series engagement snapshots (views, likes, shares, comments) for velocity tracking.
  - `investigations`: Investigation metadata, queries, status, and executive brief.
  - `knowledge_nodes` & `knowledge_edges`: Graph entities and relationship degrees.

### 4. 🎛️ Interactive Vault Explorer & On-Demand Deep Scraping
- **Central Vault Explorer (`/vault`)**: Real-time tabbed inspection of all social posts, news articles, comments, investigations, and knowledge graph entities.
- **⚡ Deep Scrape Social Target Modal**:
  - **Platform Selector**: X, Instagram, Reddit, Facebook, Telegram.
  - **Custom Post Depth**: Preset chips (15, 20, 50, 100, 200) or custom numeric input.
  - **Temporal Year/Month Filter**: Target posts from specific years (2020–2026) and months (January–December).
  - **Comment Depth & Media Toggle**: Custom comment extraction and photo/video saving.
  - **One-Click Row Action**: Click the `⚡` lightning badge next to any author handle in the table to deep-scrape that profile instantly.

### 5. 🍪 Multi-Persona Cookie Pool with Mutex Leases
- Automatic indexing of Netscape cookie files from multi-persona subfolders in `Cookies/` (`Aamanankit`, `Chaaman`, `Jaaman`, `Khaaman`, `Maagan`, `Raajshi`, `Raaman`).
- Automatically categorizes and routes cookies to `cookies/instagram/`, `cookies/x/`, `cookies/facebook/`, and `cookies/reddit/`.
- Mutex lease manager prevents account reuse across concurrent workers and enforces cooling-off penalties upon rate limits.

---

## 📁 Repository Structure

```text
social_sherlock/
├── Cookies/                           # Multi-persona Netscape cookie pool
│   ├── Aamanankit/                    # Persona 1 (aaman_ig.txt, aaman_x.txt, aaman_red.txt)
│   ├── Chaaman/                       # Persona 2 (chaaman_x.txt, chaaman_red.txt)
│   ├── Jaaman/                        # Persona 3 (jaaman_fb.txt, jaaman_ig.txt, etc.)
│   ├── Khaaman/                       # Persona 4
│   ├── Maagan/                        # Persona 5
│   ├── Raajshi/                       # Persona 6
│   └── Raaman/                        # Persona 7
├── sandbox/                           # TRINETRA Core OSINT Application
│   ├── app/
│   │   ├── admin/                     # Authentication & User Management
│   │   ├── chatbot/                   # Conversational OSINT Agent Routes
│   │   ├── db/
│   │   │   ├── database.py            # Async SQLAlchemy engine (PostgreSQL 16)
│   │   │   ├── models_vault.py        # Relational models (SocialPost, NewsArticle, etc.)
│   │   │   └── qdrant_client.py       # Qdrant Vector Store wrapper
│   │   ├── scrapers/
│   │   │   ├── news/                  # Google News RSS + MinHash Deduplicator
│   │   │   ├── dork/                  # Advanced Search Dorking Engine
│   │   │   └── social/                # Social Fleet & Osam Bridge
│   │   │       ├── cookie_sync.py     # Persona cookie synchronizer
│   │   │       ├── osam_bridge.py     # Osam ScrapeFleet Bridge & DB Persister
│   │   │       ├── social_engine.py   # Multi-platform social crawler
│   │   │       └── authenticated_fleet.py # Fast session HTTP scraper
│   │   ├── services/
│   │   │   ├── dispatcher.py          # AI Query Expansion (LM Studio / heuristic)
│   │   │   ├── investigate.py         # Primary investigation workflow & API routes
│   │   │   ├── disambiguator.py       # Entity disambiguation & lead pivoting
│   │   │   └── analysis/              # Comment sentiment, timeline & graph builder
│   │   └── scheduler.py               # Background automated reconnaissance scheduler
│   ├── frontend/                      # React 18 + Vite Cyber Dashboard
│   │   ├── src/
│   │   │   ├── components/
│   │   │   │   ├── PostgresVaultExplorer.jsx # Central Vault Explorer & Deep Scrape Modal
│   │   │   │   ├── InvestigationVaultView.jsx # Live Dossier & Intelligence Cards
│   │   │   │   └── CytoscapeGraph.jsx         # Interactive Knowledge Graph
│   │   │   ├── api.js                 # API client (Axios/Fetch wrapper)
│   │   │   ├── index.css              # Cyber-industrial tech-noir design system
│   │   │   └── App.jsx                # Router & main application shell
│   ├── config.py                      # Global configuration & environment settings
│   ├── docker-compose.yml             # Docker services (PostgreSQL 16 + Qdrant)
│   └── main.py                        # FastAPI backend entrypoint (Port 8000)
├── scrapper/
│   └── Osam/                          # Osam ScrapeFleet Commander Engine
│       ├── cookies/                   # Auto-synchronized platform cookie directories
│       │   ├── instagram/
│       │   ├── x/
│       │   ├── facebook/
│       │   └── reddit/
│       ├── scrapers/                  # Platform scraper implementations
│       │   ├── instagram.py           # Scrapling / Playwright Instagram Scraper
│       │   ├── x.py                   # Twitter / X GraphQL & Timeline Scraper
│       │   ├── facebook.py            # Facebook Post & Comments Scraper
│       │   ├── reddit.py              # Reddit Subreddit & Post Scraper
│       │   ├── telegram.py            # Telegram Public Channel Preview Scraper
│       │   └── base.py                # BaseScraper & exception hierarchy
│       ├── models/                    # Pydantic v2 canonical models (Post, Profile, Comment)
│       ├── utils/
│       │   ├── cookie_pool.py         # Mutex CookiePool lease manager
│       │   ├── storage.py             # Atomic file storage
│       │   └── media.py               # SSRF-protected media downloader
│       ├── main.py                    # Osam CLI entrypoint
│       └── gui/server.py              # Standalone Osam Fleet Studio (FastAPI)
└── README.md                          # Master documentation
```

---

## 🛠️ Quick Start

### Prerequisites
- **Python**: `3.10` to `3.14` (Windows / Linux / macOS)
- **Node.js**: `18.0+` & `npm`
- **Docker & Docker Compose**: For PostgreSQL 16 & Qdrant vector database
- **LM Studio (Optional for Offline AI)**: Running with `qwen/qwen3.5-9b` or any OpenAI-compatible model on `http://127.0.0.1:1234/v1`

---

### Step 1: Clone the Repository
```bash
git clone https://github.com/slokrami07/social_sherlock.git
cd social_sherlock
```

---

### Step 2: Launch Docker Infrastructure
Start PostgreSQL 16 and Qdrant in detached mode:
```bash
cd sandbox
docker compose up -d
```
> **Services launched**:
> - **PostgreSQL 16**: Port `5436` (User: `trinetra`, DB: `trinetra_db`, Password: `trinetra_secret`)
> - **Qdrant Vector DB**: Port `6333` (REST) / `6334` (gRPC)

---

### Step 3: Set Up Python Virtual Environment
In the `sandbox` directory:
```powershell
# Create venv (if not existing)
python -m venv venv

# Activate venv on Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Upgrade pip and install core dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r ../scrapper/Osam/requirements.txt
pip install scrapling patchright curl_cffi aiofiles

# Install browser binaries for stealth scraping
playwright install chromium
```

---

### Step 4: Synchronize Persona Cookies
Sync all Netscape cookies from `Cookies/` into Osam's platform directories:
```powershell
python app/scrapers/social/cookie_sync.py
```
*Output will confirm indexed cookies for Instagram, X, Facebook, and Reddit.*

---

### Step 5: Start the Backend API Server
```powershell
python main.py
```
> The API will be available at: **`http://localhost:8000`**  
> Interactive Swagger API Docs: **`http://localhost:8000/docs`**

---

### Step 6: Start the React Frontend Dashboard
Open a new terminal window in `sandbox/frontend`:
```powershell
cd frontend
npm install
npm run dev
```
> Access the analyst workstation in your browser at: **`http://localhost:5173`**

---

## 🔍 How It Works: The Recon Lifecycle

```text
[ User Prompt ]
      │
      ▼
1. AI DISPATCHER ──► Expands prompt into:
                     • News queries
                     • Targeted Dorks (filetype:pdf, site:gov.in)
                     • Discovered person social accounts (X, IG, FB, Reddit)
      │
      ▼
2. PARALLEL HARVEST ──┬──► News Engine: Ingests & deduplicates articles via MinHash.
                      ├──► Dork Engine: Gathers leaked docs & official PDFs.
                      └──► OsamBridge: Hands handles to Osam stealth workers.
                            │
                            ▼
3. OSAM SCRAPEFLEET ──► Acquires exclusive cookie lease from CookiePool.
                     ──► Launches stealth browser with bot-protection bypass.
                     ──► Scrapes 15-20 minimum posts + top comments.
                     ──► Ingests directly into PostgreSQL (social_posts).
      │
      ▼
4. ANALYTICS PIPELINE ──► Disambiguation filters out noise.
                      ──► Sentiment & Bot Probability Analysis.
                      ──► Cytoscape Knowledge Graph construction.
                      ──► Offline SENTINEL Executive Brief (RAG).
      │
      ▼
5. LIVE VAULT ────────► Data immediately viewable in /vault & Dossier.
```

---

## 🏛️ Central Vault Explorer & UI

Navigate to **`http://localhost:5173/vault`** to access the Central Intelligence Vault.

### Features:
- **Tabbed Tables**:
  - **Overview**: Real-time stats across all platforms, total articles, posts, and entities.
  - **Social Posts**: Card grid with glowing `🎯 TARGET PROFILE` badges for official accounts, sentiment tags, and full engagement metrics.
  - **News Articles**: Domain classification, threat scores, and clean summary inspection.
  - **Post Comments**: Real-time list of comments with toxicity scores and bot suspicion flags.
  - **Knowledge Graph**: Entity nodes, classifications, and degrees of connectivity.
- **⚡ Deep Scrape Social Target Modal**:
  - Click the **"⚡ Deep Scrape Profile"** button in the header or the lightning icon next to any author handle in the table.
  - Customize:
    - **Platform**: Instagram, X, Reddit, Facebook, Telegram.
    - **Target Handle**: Any valid username or channel.
    - **Post Depth**: 15, 20, 50, 100, or any custom volume.
    - **Year & Month Filters**: Extract posts strictly from a targeted time period (e.g. Year `2024`, Month `08 - August`).
    - **Media Downloads**: Toggle photo and video downloads to local storage.
  - Watch live progress feedback as Osam scrapes and streams records directly into PostgreSQL!

---

## 📡 API Reference

### 1. Investigations

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/investigate/` | Submit a natural language query or entity to trigger an investigation. |
| `GET` | `/api/investigate/{id}` | Retrieve full dossier, status, executive brief, and graph data. |
| `POST` | `/api/investigate/refresh/{id}` | Force cache bypass and re-run live reconnaissance. |
| `GET` | `/api/investigate/vault/summary` | Aggregate counts and platform metrics for all vault records. |
| `GET` | `/api/investigate/vault/records` | Paginated records for `social_posts`, `news_articles`, `comments`, etc. |

### 2. Osam Deep Scraping Bridge

#### `POST /api/investigate/osam-deep-scrape`
Trigger an on-demand scraping mission that persists directly into PostgreSQL.

**Request Body:**
```json
{
  "investigation_id": "optional-uuid-string",
  "platform": "instagram",
  "target": "narendramodi",
  "max_posts": 20,
  "max_comments": 10,
  "year_filter": 2025,
  "month_filter": null,
  "download_media": true
}
```

**Response (`200 OK`):**
```json
{
  "success": true,
  "platform": "instagram",
  "target": "narendramodi",
  "posts_ingested": 20,
  "comments_ingested": 184,
  "investigation_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "posts": [
    {
      "post_id": "3589123456789",
      "platform": "instagram",
      "author": "@narendramodi",
      "url": "https://instagram.com/p/DF...",
      "posted_at": "2025-02-15T09:30:00+00:00",
      "metrics": {
        "likes": 1250000,
        "comments": 14200,
        "post_type": "target_account",
        "is_target_profile_post": true
      },
      "snippet": "Addressed the national conference on innovation..."
    }
  ]
}
```

---

## 🍪 Cookie Pool & Persona Management

Cookies are stored in `Cookies/<PersonaName>/` in standard Netscape format.

### Supported File Naming Conventions:
| Platform | Suffix / Filename | Destination Directory |
|---|---|---|
| **Instagram** | `*_ig.txt`, `*instagram*.txt` | `scrapper/Osam/cookies/instagram/` |
| **X (Twitter)** | `*_x.txt`, `*twitter*.txt` | `scrapper/Osam/cookies/x/` |
| **Facebook** | `*_fb.txt`, `*facebook*.txt` | `scrapper/Osam/cookies/facebook/` |
| **Reddit** | `*_red.txt`, `*reddit*.txt` | `scrapper/Osam/cookies/reddit/` |
| **Telegram** | `*_tg.txt`, `*telegram*.txt` | `scrapper/Osam/cookies/telegram/` |

### Manual Cookie Sync
To re-index cookies after adding new files:
```powershell
python sandbox/app/scrapers/social/cookie_sync.py
```
The synchronizer automatically names files uniquely to avoid collisions (e.g. `aamanankit_aaman_ig.txt`), and registers them with Osam's mutex lease manager.

---

## 🛡️ Security & Anti-Detection Architecture

1. **Subprocess Isolation**: Osam runs in an independent Python subprocess, preventing Playwright threading deadlocks or namespace clashes with FastAPI.
2. **SSRF Protection**: Media downloaders resolve hostnames against a strict blacklist, blocking connections to loopback (`127.0.0.1`, `::1`), private subnets (`10.0.0.0/8`, `192.168.0.0/16`), and AWS metadata endpoints (`169.254.169.254`).
3. **Anti-Bot Fingerprint Masking**: Integrates `scrapling` and `patchright` to mask `navigator.webdriver`, randomize canvas hashes, and inject realistic user agents.
4. **Credential Shielding**: Proxies and cookie secrets are redacted from all API disclosure endpoints and frontend logs.

---

## 🧪 Verification & Testing

Run the automated verification test suite to ensure all components are functional:
```powershell
cd sandbox
.\venv\Scripts\python.exe scratch/test_osam_bridge.py
```

Expected Output:
```text
============================================================
  [1/4] Testing Cookie Synchronization...
        Synchronized cookies: {'instagram': 5, 'x': 5, 'facebook': 3, 'reddit': 7, 'telegram': 0}
        [PASS] Cookie sync successful.

  [2/4] Testing Osam Global CookiePool Discovery...
        Osam subprocess output: REGISTRY: {'instagram': 5, 'facebook': 3, 'x': 5, 'telegram': 0, 'reddit': 7}
        [PASS] Osam CookiePool verified with active leases in isolated process.

  [3/4] Testing PostgreSQL Connection & Table Counts...
        PostgreSQL Live Vault: 25 investigations, 311 social posts, 30 comments
        [PASS] PostgreSQL tables connected and verified.

  [4/4] Testing OsamBridge Logic & Data Utilities...
        Clean handles: 'narendramodi', 'elonmusk'
        Parsed date: 2025-08-15 12:00:00+00:00
        [PASS] OsamBridge utilities verified.
============================================================
  ALL VERIFICATION CHECKS PASSED SUCCESSFULLY!
============================================================
```

---

## 👥 Authors & License

- **Lead Engineer & Architecture**: [Slok Rami](https://github.com/slokrami07)
- **Repository**: [https://github.com/slokrami07/social_sherlock](https://github.com/slokrami07/social_sherlock)
- **License**: MIT License. See `LICENSE` for details.
