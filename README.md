# Social Sherlock (Trinetra)

**Multi-agent social media intelligence, OSINT collection, semantic trend radar, and predictive RAG analysis platform.**

`Python 3.10+` · `FastAPI` · `React 18` · `LangGraph` · `PostgreSQL 16` · `Qdrant` · `FalkorDB` · `Docker Compose` · `License: TBD`

---

## Overview

Social Sherlock (internally unified as **Trinetra**) is an end-to-end OSINT and social media analysis platform that automates multi-platform data collection, entity resolution, narrative tracking, and predictive threat synthesis. It is built for intelligence analysts, researchers, and investigators who need to monitor fast-moving narratives across news wires and social networks without manually stitching together scrapers, vector databases, and NLP pipelines. Unlike single-platform scripts or basic keyword trackers, it combines a concurrent Playwright/Scrapling scraping fleet, a 3-tier sentiment and sarcasm cascade (rules, DeBERTa-v3, and local/cloud LLM arbitration), dense-embedding semantic trend clustering, FalkorDB graph centrality, and a grounded RAG analyst chatbot behind a unified React command dashboard.

## Table of Contents

- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Usage](#usage)
- [Methodology](#methodology)
- [Results and Evaluation](#results-and-evaluation)
- [Configuration and Customization](#configuration-and-customization)
- [Testing](#testing)
- [Ethics, Privacy, and Compliance](#ethics-privacy-and-compliance)
- [Limitations and Known Issues](#limitations-and-known-issues)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)
- [Author and Contact](#author-and-contact)
- [Acknowledgements](#acknowledgements)

---

## Key Features

### Data Collection & Scraping Fleet
- **Osam Multi-Platform ScrapeFleet (`scrapper/Osam`)**: Concurrent scraping across Instagram, X (Twitter), Facebook, Telegram, and Reddit using `scrapling`, `playwright`, and `patchright`, with mutex-leased cookie pools, proxy rotation, SQLite telemetry, and checkpointed resume support.
- **News & Ground-Truth Ingestion (`SocialSherlock/news_aggregator_agent`)**: Multi-feed RSS/NewsAPI ingestion (`trafilatura`, `feedparser`), MinHash/SimHash near-duplicate story clustering, hybrid NER/coreference resolution, and cross-platform OSINT handle verification.
- **YouTube Extraction Pipeline (`SocialSherlock/fai`)**: Producer-consumer SQLite-backed pipeline using `yt-dlp` and InnerTube APIs for videos, audio, 3-tier transcripts, comments, and community posts/polls.
- **Autonomous Dorking & Social RSS (`sandbox/app/scrapers`)**: Multi-engine search dorking (DuckDuckGo + Google) for exposed documents and Atom/RSS social collection.

### Sentiment, Emotion & Bot Detection
- **3-Tier Sentiment Cascade (`sandbox/app/services/analysis/tiered_sentiment_router.py`)**: Routes text through Tier 1 (lexicon + emoji dissonance + negation lookahead), Tier 2 (`microsoft/deberta-v3-small` transformer), and Tier 3 (LLM cognitive arbiter via LM Studio/Ollama) on ambiguity or conflict.
- **5-Axis Emotion Inference (`emotion_engine.py`)**: Scores `sarcasm`, `anxiety`, `excitement`, `supportive`, and `against` dimensions with Hinglish/regional slang and sarcasm-inversion support.
- **Bot & Astroturf Credibility Weighting (`comment_analyzer.py`)**: Flags repetitive text signatures, auto-generated handle patterns, and burst posting to compute `organic_sentiment` vs. `raw_sentiment` divergence.

### Trend, Temporal & Network Intelligence
- **Real-Time Semantic Trend Radar (`semantic_trend_engine.py`)**: Streams signals from Reddit, Google Trends, Hacker News, YouTube, and Telegram into 384-dim `all-MiniLM-L6-v2` embeddings, online EWMA centroid clusters, c-TF-IDF topic naming, and rolling 24h Z-score burst detection.
- **Temporal Dynamics (`temporal_analyzer.py`)**: Computes mathematical inflection changepoints, cross-platform propagation latency matrices, and viral momentum half-life ($t_{1/2}$) decay.
- **Network Topology & KOL Centrality (`network_topology.py`)**: Syncs interaction graphs to FalkorDB and computes PageRank, sampled Betweenness Centrality, In/Out-Degree, Louvain communities, and composite KOL rankings.
- **Anonymized Demographic Profiling (`demographic_profiler.py`)**: Infers age brackets, geography, language (`langdetect`), and professional verticals while enforcing $k$-anonymity (`K_ANONYMITY_THRESHOLD = 5`).

### Orchestration, RAG & Visualization
- **LangGraph Swarm Pipeline (`sandbox/app/graph/workflow.py`)**: Coordinates `scout -> sniper -> crawl -> classify -> [parse_html | parse_ocr | parse_video] -> normalize -> store -> vectorize` with recursive spidering.
- **Master Command Center (`SocialSherlock/master`)**: Decoupled orchestrator with a mandatory human-in-the-loop authorization gate before dispatching Osam fleet jobs.
- **SENTINEL Predictive RAG (`sandbox/app/chatbot/rag.py`)**: Combines Qdrant semantic retrieval, FalkorDB graph context, and FlashRank (`ms-marco-MiniLM-L-12-v2`) cross-encoder reranking.
- **React Command Dashboard (`sandbox/frontend`)**: Vite + React 18 SPA featuring Cytoscape network graphs, Recharts emotion timelines, Real-Time Trend Radar, Fleet Studio, and Postgres Vault Explorer.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Sources["Data Sources"]
        S1["Social Platforms<br/>(X, IG, FB, Reddit, TG, YT)"]
        S2["News Wires & RSS<br/>(Google News, BBC, Reuters)"]
        S3["Search Dorks & Trends<br/>(DDG, Google Trends, HN)"]
    end

    subgraph Ingestion["Ingestion & Fleet Layer"]
        OSAM["Osam ScrapeFleet<br/>(:8080, Playwright/Scrapling)"]
        NEWS["News Aggregator Agent<br/>(MinHash + NER + OSINT)"]
        ING["Sandbox Scrapers &<br/>Trend Ingestion"]
    end

    subgraph Processing["Processing & ML/NLP Pipeline"]
        LG["LangGraph Pipeline<br/>(Scout -> Sniper -> Crawl -> Parse)"]
        SENT["3-Tier Sentiment Router<br/>(Rules -> DeBERTa-v3 -> LLM)"]
        TREND["Semantic Trend Engine<br/>(MiniLM + EWMA + Z-Score)"]
        TEMP["Temporal, Network &<br/>Demographic Engines"]
    end

    subgraph Storage["Storage Layer"]
        PG["PostgreSQL 16<br/>(:5436 Intelligence Vault)"]
        QD["Qdrant<br/>(:6333 Vector Store)"]
        FK["FalkorDB<br/>(:6379 Graph Store)"]
        FS["Local JSON / SQLite<br/>(Manifests & Telemetry)"]
    end

    subgraph Output["Orchestration & UI"]
        MASTER["Master Orchestrator<br/>(:8500 Human Gate)"]
        API["Sandbox FastAPI + RAG<br/>(:8000 /docs & WebSockets)"]
        UI["React SPA Dashboard<br/>(:5173 Vite Frontend)"]
    end

    S1 --> OSAM
    S1 --> ING
    S2 --> NEWS
    S2 --> ING
    S3 --> ING

    OSAM --> LG
    NEWS --> MASTER
    OSAM --> MASTER
    ING --> TREND
    LG --> SENT
    LG --> TEMP

    SENT --> PG
    TREND --> PG
    TEMP --> PG
    LG --> QD
    TEMP --> FK
    OSAM --> FS
    MASTER --> FS

    PG --> API
    QD --> API
    FK --> API
    API --> UI
    OSAM --> UI
```

### Component Breakdown
- **Osam ScrapeFleet (`scrapper/Osam`, port `8080`)**: FastAPI server wrapping CLI workers (`main.py`) via subprocesses with WebSocket log streaming, proxy health checks, and cookie pool management.
- **Master Orchestrator (`SocialSherlock/master`, port `8500`)**: Coordinates discovery from `news_aggregator_agent`, stages account manifests, enforces operator approval, and dispatches authorized targets to Osam.
- **Sandbox Backend (`sandbox/main.py`, port `8000`)**: Core FastAPI service hosting the LangGraph investigation pipeline, 3-tier sentiment cascade, semantic trend engine, analytics routes, JWT auth, and SENTINEL RAG chatbot.
- **Storage Layer (`sandbox/docker-compose.yml`)**: PostgreSQL 16 (`5436`) for structured dossiers and vaults, Qdrant (`6333`) for 384-dim semantic vectors, and FalkorDB (`6379`) for user/post/topic relationship graphs.
- **React Frontend (`sandbox/frontend`, port `5173`)**: Interactive SPA consuming REST and WebSocket endpoints from the Sandbox backend and Osam fleet proxy.

---

## Tech Stack

| Category | Technology | Purpose |
| :--- | :--- | :--- |
| **Backend API** | FastAPI, Uvicorn, Pydantic v2, WebSockets | REST APIs, Swagger docs, and real-time job/log streaming |
| **Orchestration** | LangGraph, LangChain, APScheduler | Multi-stage OSINT workflow graph and periodic trend/crawl jobs |
| **Scraping & Browser** | Scrapling, Playwright, Patchright, Crawl4AI, yt-dlp, Telethon | Anti-bot browser automation, API interception, and media/channel extraction |
| **News & Text Extraction** | Trafilatura, BeautifulSoup4, Feedparser, lxml | RSS parsing, full-text article extraction, and HTML cleaning |
| **NLP & ML** | PyTorch, Transformers (`microsoft/deberta-v3-small`), Sentence-Transformers (`all-MiniLM-L6-v2`), OpenAI Whisper, FlashRank (`ms-marco-MiniLM-L-12-v2`) | 3-tier sentiment, dense embeddings, audio transcription, and neural reranking |
| **LLM Providers** | LM Studio / Ollama (Qwen 3.5 / Qwen 2.5), Groq (`llama-3.3-70b-versatile` / `qwen/qwen3.8-27b`) | Tier-3 sentiment arbitration, RAG synthesis, and trend summarization |
| **Deduplication & Graph** | Datasketch (MinHash), Rank-BM25, RapidFuzz, NetworkX | Near-duplicate story clustering, entity retrieval, and centrality metrics |
| **Databases** | PostgreSQL 16 (`asyncpg`, SQLAlchemy 2), Qdrant, FalkorDB, SQLite | Relational vault, vector search, property graph, and local task/telemetry queues |
| **Frontend** | React 18, Vite 6, Tailwind CSS 4, Cytoscape, Recharts, React Router 6 | Cyber command dashboard, network graph visualization, and trend radar |
| **Auth & Security** | `python-jose` (HS256 JWT), `passlib`/`bcrypt`, `bleach` | Role-based access control (`SUPERUSER`, `ANALYST`), password hashing, and sanitization |

---

## Project Structure

```text
E:\social_sherlock\
├── run_all.py                  # Unified supervisor launching Docker, Osam (:8080), Master (:8500), Sandbox (:8000), Frontend (:5173)
├── run_all.bat                 # Windows batch wrapper for run_all.py
├── launch_trinetra.py          # Root launcher delegating to SocialSherlock/launch_trinetra.py
├── requirements.txt            # Root Python dependencies
├── sandbox/                    # Core intelligence backend, Docker stack, and React UI
│   ├── main.py                 # FastAPI entrypoint (:8000)
│   ├── config.py               # Centralized env + runtime_config.json settings
│   ├── docker-compose.yml      # PostgreSQL 16 (:5436), Qdrant (:6333), FalkorDB (:6379)
│   ├── requirements.txt        # Sandbox Python dependencies
│   ├── app/
│   │   ├── admin/              # JWT auth, RBAC, and admin routes
│   │   ├── chatbot/            # SENTINEL predictive RAG chatbot routes and engine
│   │   ├── data/               # trend_ingestion_sources.json feed registry
│   │   ├── db/                 # SQLAlchemy models, Qdrant client, FalkorDB client
│   │   ├── graph/              # LangGraph state, routing, and workflow definition
│   │   ├── nodes/              # Pipeline nodes (scout, sniper, crawler, parsers, vectorizer)
│   │   ├── scrapers/           # Dork engine, news engine, social RSS & Osam bridge
│   │   └── services/           # Investigation lifecycle, streaming daemon, and analysis/ engines
│   ├── frontend/               # React 18 + Vite 6 dashboard (:5173)
│   └── tests/                  # Analytics unit tests (test_advanced_analytics.py)
├── scrapper/Osam/              # Osam ScrapeFleet Commander (:8080)
│   ├── main.py                 # Click CLI for multi-platform scraping
│   ├── config.py               # Platform tiers (hard vs easy), delays, telemetry settings
│   ├── .env.example            # Osam environment template
│   ├── gui/server.py           # FastAPI Web GUI & WebSocket multiplexer
│   ├── scrapers/               # Platform scrapers (instagram, x, facebook, telegram, reddit)
│   ├── utils/                  # Cookie pool, proxy hub, checkpointing, SSRF-safe media, telemetry
│   └── tests/                  # Scraper, checkpoint, proxy, and telemetry tests
└── SocialSherlock/             # Master Orchestrator, News Agent, and YouTube pipeline
    ├── .env.example            # News/LLM environment template
    ├── launch_trinetra.py      # Multi-service launcher for News Agent, Osam, and Master API
    ├── master/                 # Master Orchestrator (:8500) with Human Command Gate
    ├── news_aggregator_agent/  # RSS/NewsAPI ingestion, MinHash dedup, NER, entity linking, HITL
    └── fai/                    # YouTube Producer-Consumer extraction pipeline
```

---

## Getting Started

### Prerequisites
- **Python**: 3.10 or higher
- **Node.js & npm**: Required for `sandbox/frontend`
- **Docker & Docker Compose**: Recommended for PostgreSQL 16, Qdrant, and FalkorDB (the backend falls back to degraded/in-memory behavior if Docker is unavailable, though full persistence requires the containers)
- **Local or Cloud LLM (Optional but recommended)**: [LM Studio](https://lmstudio.ai/) or Ollama running locally for Tier-3 sentiment arbitration and RAG synthesis, and/or a Groq API key

### Installation

1. **Clone the repository and create a Python environment:**
   ```bash
   git clone <repository-url>
   cd social_sherlock
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # Linux/macOS:
   source .venv/bin/activate
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   pip install -r sandbox/requirements.txt
   pip install -r scrapper/Osam/requirements.txt
   ```
   Install Playwright browsers if running browser-based scraping:
   ```bash
   playwright install chromium
   ```

3. **Install Frontend dependencies:**
   ```bash
   cd sandbox/frontend
   npm install
   cd ../..
   ```

### Environment Variables

Configure `.env` files in `sandbox/`, `scrapper/Osam/`, and `SocialSherlock/` as needed (templates are provided in `scrapper/Osam/.env.example` and `SocialSherlock/.env.example`):

| Variable | Description | Required |
| :--- | :--- | :--- |
| `DATABASE_URL` | Async PostgreSQL connection string (default: `postgresql+asyncpg://trinetra:trinetra_secret@[::1]:5436/trinetra_db`) | No (has default) |
| `QDRANT_URL` | Qdrant vector store URL (default: `http://localhost:6333`) | No (has default) |
| `FALKORDB_HOST` / `FALKORDB_PORT` | FalkorDB host and port (defaults: `localhost`, `6379`) | No (has default) |
| `JWT_SECRET` | Secret key for HS256 JWT signing (auto-generated if unset or left as placeholder) | Recommended |
| `LLM_BASE_URL` | OpenAI-compatible local LLM endpoint (default: `http://127.0.0.1:1234/v1`) | No (for local LLM) |
| `LLM_PIPELINE_MODEL` / `LLM_CHAT_MODEL` | Local LLM model ID (default: `qwen/qwen3.5-9b`) | No |
| `GROQ_API_KEY` | Groq Cloud API key for fast trend synthesis, NER, and Osam LLM Sentry | Optional |
| `GROQ_MODEL` | Groq model name (default: `qwen/qwen3.8-27b` in `sandbox`, `llama-3.3-70b-versatile` in Osam/News) | No |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | Ollama endpoint and model for News Aggregator (`http://localhost:11434`, `qwen2.5:7b`) | No |
| `DEBERTA_MODEL_NAME` / `DEBERTA_DEVICE` | Tier-2 transformer model and device (`microsoft/deberta-v3-small`, `cuda` or `cpu`) | No |
| `SENTIMENT_TIER_MODE` | Sentiment routing mode (`HYBRID_3TIER` or `TIER1_ONLY`) | No |
| `PROXY_URL` | Upstream HTTP/SOCKS5 proxy URL for crawlers and Osam scrapers | Optional |
| `NEWSAPI_KEY` / `GNEWS_API_KEY` | News API keys for `news_aggregator_agent` | Optional |
| `DISCORD_TOKEN`, `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `YOUTUBE_API_KEY` | Platform API credentials for `sandbox` scrapers | Optional |
| `INSTAGRAM_SESSION_ID`, `FACEBOOK_C_USER`, `FACEBOOK_XS` | Session cookies for authenticated social scraping | Optional |

### Running the Project

#### Option 1: Unified Platform Launcher (Recommended)
Start Docker containers (PostgreSQL, Qdrant, FalkorDB) and all four application services in one command:
```bash
python run_all.py
```
On Windows, you can also double-click `run_all.bat`.

Once running, the services are available at:
- **React Dashboard**: `http://localhost:5173`
- **Real-Time Trend Radar**: `http://localhost:5173/trends`
- **Sandbox Backend API Docs**: `http://localhost:8000/docs`
- **Osam ScrapeFleet GUI**: `http://localhost:8080`
- **Master Command Center**: `http://127.0.0.1:8500/docs`

> **Default Admin Credentials**: On first startup with an empty `users` table, `sandbox/main.py` creates a default superuser (`admin` / `admin123`). Change this password immediately in non-local environments.

#### Option 2: Start Infrastructure & Services Separately
1. **Start Databases with Docker Compose:**
   ```bash
   docker compose -f sandbox/docker-compose.yml up -d
   ```
2. **Start Sandbox Backend (`:8000`):**
   ```bash
   cd sandbox
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
3. **Start Osam ScrapeFleet GUI (`:8080`):**
   ```bash
   cd scrapper/Osam
   python gui/server.py --port 8080 --no-browser
   ```
4. **Start Master Orchestrator (`:8500`):**
   ```bash
   cd SocialSherlock
   uvicorn master.api:app --host 127.0.0.1 --port 8500
   ```
5. **Start React Frontend (`:5173`):**
   ```bash
   cd sandbox/frontend
   npm run dev
   ```

---

## Usage

### Sandbox Investigation & Analytics API (`:8000`)

**Trigger an Investigation:**
```bash
curl -X POST "http://localhost:8000/api/investigate" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "DeepSeek",
    "engine": "fast",
    "force_refresh": false
  }'
```
Sample response:
```json
{
  "investigation_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "STARTED",
  "cache_hit": false,
  "message": "Investigation queued in fast mode.",
  "dossier": null
}
```

**Other Key Endpoints:**
- `GET /health` — Checks PostgreSQL, Qdrant, FalkorDB, and LLM connectivity.
- `GET /api/investigate/{id}` — Fetches investigation status and full dossier.
- `GET /api/trends/live` — Returns ranked real-time semantic trends and velocity trajectories.
- `POST /api/trends/search-analyze` — Runs search-driven keyword micro-clustering.
- `GET /api/analytics/demographics/{investigation_id}` — Returns $k$-anonymized audience demographics.
- `GET /api/analytics/network-topology/{investigation_id}` — Returns FalkorDB + NetworkX KOL rankings and communities.
- `POST /api/chat/` — Queries the SENTINEL predictive RAG chatbot.

### Master Orchestrator API (`:8500`)
- `POST /api/master/discover` — Stages candidate social accounts discovered from news for a keyword.
- `POST /api/master/missions/{mission_id}/authorize` — Human Command Gate endpoint to approve specific account IDs for Osam scraping.

### Osam CLI (`scrapper/Osam/main.py`)
Run standalone scraping jobs directly from the CLI:
```bash
cd scrapper/Osam
python main.py --help
```

---

## Methodology

1. **3-Tier Sentiment & Emotion Cascade (`tiered_sentiment_router.py`)**:
   - **Tier 1 (Heuristic Gate)**: Fast lexicon matching (English + Hinglish/Gen-Z), negation lookahead, and emoji/punctuation sarcasm inversion across 5 axes (`sarcasm`, `anxiety`, `excitement`, `supportive`, `against`).
   - **Tier 2 (Neural Transformer)**: Escalates parent posts, contrastive discourse clauses (`although`, `however`, `despite`, etc.), and ambiguous scores (`|sentiment| <= 0.25`) to `microsoft/deberta-v3-small` (FP16 on CUDA or FP32 on CPU).
   - **Tier 3 (LLM Cognitive Arbiter)**: Invoked when Tier 1 and Tier 2 disagree by `>= 0.75` (`LLM_SENTIMENT_CONFLICT_DELTA`), capped per job to bound latency.
   - **Bot De-Biasing**: Computes `organic_credibility_weight` using repetitive text signatures, bot-style handles, and burst patterns to separate `organic_sentiment` from `raw_sentiment`.

2. **Semantic Trend Detection (`semantic_trend_engine.py`)**:
   - Encodes incoming `RawSignal` items with `all-MiniLM-L6-v2` (384-dim).
   - Assigns signals to existing clusters if cosine similarity `>= 0.76` and updates centroids using Exponentially Weighted Moving Average ($\beta = 0.92$).
   - Names topics via class-based TF-IDF (c-TF-IDF), scores bursts with rolling 24h Z-scores ($Z \ge 3.0$ = burst anomaly, $Z \ge 2.0$ = emerging), and models temporal decay with a 12-hour half-life.

3. **Network Topology & KOL Scoring (`network_topology.py`)**:
   - Builds a directed graph from FalkorDB `User`, `Post`, and `Topic` nodes.
   - Computes PageRank ($\alpha = 0.85$), sampled Betweenness Centrality ($k = \min(100, |V|)$), degree centrality, and Louvain modularity communities.
   - Ranks Key Opinion Leaders using:
     $$\text{KOL Score} = 0.35(\text{PageRank} \times 1000) + 0.30(\text{Betweenness} \times 100) + 0.15\log_{10}(\max(\text{followers}, 1) + 1) + 0.20\min(\text{total\_degree}, 50)$$

4. **Grounded RAG (`sandbox/app/chatbot/rag.py`, `reranker.py`)**:
   - Retrieves top-$k$ candidates from Qdrant, enriches with FalkorDB entity relationships, and reranks using FlashRank (`ms-marco-MiniLM-L-12-v2`, falling back to `sentence-transformers` `CrossEncoder`).

---

## Results and Evaluation

<!-- TODO: add evaluation metrics and benchmark results -->

---

## Configuration and Customization

- **Runtime GUI Overrides**: `sandbox/config.py` reads `sandbox/runtime_config.json` (editable via `/api/config` and the React Configuration Panel) to override LLM URLs, sentiment thresholds, scheduler intervals, and trend hyperparameters without restarting.
- **Adding Trend Ingestion Feeds**: Edit `sandbox/app/data/trend_ingestion_sources.json` to add or toggle Telegram channels, YouTube channel IDs, or other feed targets consumed by `trend_ingestion.py`.
- **Adding a Scraper Platform to Osam**: Implement a new scraper class in `scrapper/Osam/scrapers/` inheriting from `scrapper/Osam/scrapers/base.py`, and register its tier (`hard` or `easy`) and aliases in `scrapper/Osam/config.py`.
- **Swapping Models**: Update `LLM_PIPELINE_MODEL`, `GROQ_MODEL`, `EMBEDDING_MODEL`, `RERANKING_MODEL`, `DEBERTA_MODEL_NAME`, or `WHISPER_MODEL` in your environment or `.env`.

---

## Testing

The repository includes unit and integration tests across its modules using `pytest`:

```bash
# Sandbox advanced analytics (sentiment, sarcasm, bot weighting, temporal dynamics)
pytest sandbox/tests/test_advanced_analytics.py

# Osam ScrapeFleet tests (checkpoints, proxy circuit breaker, telemetry, scrapers)
pytest scrapper/Osam/tests/

# News Aggregator Agent tests (deduplication, NER, entity linking, OSINT resolution, security)
pytest SocialSherlock/news_aggregator_agent/tests/

# Master Orchestrator tests
pytest SocialSherlock/master/tests/test_master.py

# YouTube Fai pipeline tests
pytest SocialSherlock/fai/tests/
```

---

## Ethics, Privacy, and Compliance

- **Privacy & Anonymization**: `demographic_profiler.py` enforces $k$-anonymity (`K_ANONYMITY_THRESHOLD = 5`), grouping cohorts smaller than 5 into `Other` rather than exposing individual-level inferred attributes.
- **Security Controls**: `scrapper/Osam` and `SocialSherlock/news_aggregator_agent/utils/network_security.py` implement SSRF protections (blocking loopback, link-local, and private IP ranges), path traversal checks, and proxy credential masking. `sandbox` enforces JWT HS256 authentication and role-based access control.
- **Human-in-the-Loop Gate**: `MasterOrchestrator` stages discovered social accounts in an auditable manifest and requires explicit operator authorization before dispatching scraping jobs.
- **Platform Terms of Service & Rate Limits**: Osam implements request budgets, randomized delays, and cookie cooldowns (`scrapper/Osam/config.py`). Operators are responsible for ensuring all data collection complies with applicable laws, platform Terms of Service, and organizational authorization policies.

---

## Limitations and Known Issues

- **Default Environment Paths**: `run_all.py` and `run_all.bat` check for a specific Windows Conda path (`D:\anaconda3\envs\tri\python.exe`) before falling back to `sys.executable`/`python`, and `SocialSherlock/master/config.py` defaults `CONFIG_FILE_PATH` to `D:/trinetra/data/master_config.json`.
- **Default Superuser**: `sandbox/main.py` seeds `admin` / `admin123` if no users exist in PostgreSQL; this must be changed before any shared or production deployment.
- **Anti-Bot Fragility**: Hard-tier platforms (Instagram, X, Facebook) rely on valid session cookies and DOM/GraphQL structures that can break when upstream platforms update their interfaces or tighten rate limits.
- **Degraded Mode**: When Docker databases (PostgreSQL, Qdrant, FalkorDB) or local LLM servers are offline, the backend logs warnings and runs in a degraded mode with reduced persistence and heuristic-only fallbacks.

---

## Roadmap

No inline `TODO` or `FIXME` markers were found in the source code.

<!-- TODO: add roadmap items -->

---

## Contributing

<!-- TODO: add contributing guidelines -->

---

## License

<!-- TODO: add license -->

---

## Author and Contact

<!-- TODO: add author/contact details -->

---

## Acknowledgements

- Built on open-source tooling including [FastAPI](https://fastapi.tiangolo.com/), [LangGraph](https://www.langchain.com/langgraph), [Scrapling](https://github.com/D4Vinci/Scrapling), [Playwright](https://playwright.dev/), [Qdrant](https://qdrant.tech/), [FalkorDB](https://www.falkordb.com/), [Hugging Face Transformers](https://huggingface.co/transformers/), [FlashRank](https://github.com/PrithivirajDamodaran/FlashRank), and [Cytoscape.js](https://js.cytoscape.org/).
