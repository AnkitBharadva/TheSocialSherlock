# Trinetra // Unified Defense-Grade OSINT & Narrative Intelligence Platform
## Complete Master Architectural & Implementation Blueprint

---

## 1. Project Overview & Mission Scope

This master blueprint establishes the unified architecture for **Trinetra** ("The Third Eye") — consolidating three repositories into a single, high-performance intelligence platform:
1. **`sandbox`**: Qdrant Vector Store, LangGraph cyclic agent workflow, Predictive RAG engine (SENTINEL), and React 18 + Vite frontend console.
2. **`scrapper/Osam`**: High-speed, stealth social scraper fleet covering X (Twitter), Reddit, Telegram, Instagram, and Facebook.
3. **`SocialSherlock`**: Ground-truth news deduplication (128-permutation MinHash), coreference resolution, entity linking, social handle discovery, YouTube extraction (`fai`), and mission manifest coordinator.

### Primary Architectural Pillars
* **Dual-Profile Hardware Execution**: Fully functional right now on the **Laptop (4 GB VRAM)** for development and testing, with seamless one-config migration to the **48 GB GPU Workstation**.
* **Central Database Vault (PostgreSQL 16)**: The single source of truth for all raw, normalized, and analyzed intelligence.
* **Smart Investigation Cache (< 200ms)**: Eliminates redundant internet scraping for previously analyzed topics while providing an explicit *"Force Live Rescan"* option.
* **Temporal Dynamics Engine**: Precise to-the-second tracking of comment arrival velocity ($dC/dt$), historical view trajectories, shift in public sentiment over time, and automated detection of inauthentic bot surge spikes.
* **Full Source & Time Telemetry**: Every card and entity displays explicit timestamps (`Published At`, `Scraped At`, `Time Delta`), platform badges, author metrics, and direct origin links.
* **Bespoke Tactical Workstation UI**: An obsidian/tactical design system (inspired by Palantir Gotham and intelligence agency consoles) featuring an interactive Canvas Knowledge Graph and a Chronological Scrub Timeline.

---

## 2. Hardware Runtime Profiles

| Specification | Profile A: Laptop Testing Mode (Active Now) | Profile B: Workstation Migration Mode |
| :--- | :--- | :--- |
| **Target Machine** | Local Laptop | High-Performance Workstation |
| **GPU VRAM** | **4 GB VRAM** (GTX/RTX Mobile) | **48 GB VRAM** (RTX 6000 Ada / A6000 / Dual GPU) |
| **Primary LLM** | `Qwen2.5-3B-Instruct` (100% in VRAM) OR `Qwen2.5-7B-Instruct-Q4_K_M` (22 layers offloaded) | `Qwen2.5-32B-Instruct` (GGUF / AWQ) at 32k context |
| **LLM Server** | LM Studio (`http://127.0.0.1:1234/v1`) | LM Studio / vLLM (`http://127.0.0.1:1234/v1`) |
| **Embeddings** | `fastembed` / `all-MiniLM-L6-v2` (CPU/GPU, < 300MB RAM) | `BAAI/bge-m3` (Dense 1024-dim on GPU) |
| **Audio Pipeline** | `faster-whisper-base` / `small` (CPU/GPU) | `faster-whisper-large-v3` (GPU) |
| **Network Egress** | Cloudflare WARP client on Host OS (`127.0.0.1`) | Cloudflare WARP client on Host OS (`127.0.0.1`) |
| **Docker Services** | Lightweight PostgreSQL 16 (`:5433`) + Qdrant (`:6333`) | PostgreSQL 16 (`:5433`) + Qdrant (`:6333`) |

---

## 3. End-to-End System Architecture

```text
                                  [ Analyst Enters Query / Topic ]
                                                  │
                                                  ▼
                        ┌──────────────────────────────────────────────────┐
                        │        FastAPI Unified Command Gateway           │
                        │           (Query Normalization & Hash)           │
                        └─────────────────────────┬────────────────────────┘
                                                  │
                      ┌───────────────────────────┴───────────────────────────┐
                      ▼                                                       ▼
            [ 1. CACHE CHECK ]                                       [ 2. CACHE MISS / RESCAN ]
       PostgreSQL Investigations Table                               Dynamic Query Expander (LLM)
                      │                                                       │
         ┌────────────┴────────────┐                                          ▼
         ▼                         ▼                               [ Target Dispatch ]
  [ FRESH (<24h) ]           [ EXPIRED / FORCED ]                • Google News / RSS Queries
         │                         │                             • X / Twitter Hashtags & Handles
         │                         │                             • Reddit Subreddits & Keywords
         ▼                         │                             • Telegram Channels
  ⚡ INSTANT LOAD (<200ms)         │                             • YouTube Video & Community Feeds
  Serve complete cached dossier    │                                          │
  from PostgreSQL + Qdrant:        │                                          ▼
  • Executive Brief                │                              [ Scraping Fleet Swarm ]
  • Knowledge Graph                │                           (Direct via Cloudflare WARP)
  • News Analysis                  │                             ┌────────────┴────────────┐
  • Social Posts                   │                             ▼                         ▼
  • Comment Deep Dive              │                    [ News Aggregator ]      [ Social Fleet & Fai ]
  • Temporal Dynamics              │                    (Trafilatura + MinHash)  (X, Reddit, TG, IG, YT)
  • Chronological Timeline         │                             │                         │
                                   │                             └────────────┬────────────┘
                                   │                                          │
                                   └──────────────────────────────────────────┼─────────────────────────┐
                                                                              │                         │
                                                                              ▼                         ▼
                                                                 [ Deep Analysis Pipeline ]      [ Entity Engine ]
                                                                 • News Narrative Clusters       • Hybrid NER & Coref
                                                                 • Cross-Platform Spread         • Wikidata Linking
                                                                 • Comment Sentiment & Bots      • Knowledge Graph Triples
                                                                 • Temporal Velocity (dC/dt)                    │
                                                                              │                         │
                                                                              └────────────┬────────────┘
                                                                                           │
                                                                                           ▼
                                                                             [ Storage & Ingestion Sink ]
                                                                             • All Data $\to$ PostgreSQL 16
                                                                             • Dense Vectors $\to$ Qdrant
                                                                                           │
                                                                                           ▼
                                                                             [ Live WebSocket Push ]
                                                                             Stream to React Dashboard
```

---

## 4. Central Database Schema (PostgreSQL 16)

```mermaid
erDiagram
    INVESTIGATIONS ||--o{ NEWS_ARTICLES : contains
    INVESTIGATIONS ||--o{ SOCIAL_POSTS : contains
    INVESTIGATIONS ||--o{ KNOWLEDGE_NODES : maps
    INVESTIGATIONS ||--o{ KNOWLEDGE_EDGES : links
    SOCIAL_POSTS ||--o{ POST_COMMENTS : receives
    SOCIAL_POSTS ||--o{ ENGAGEMENT_HISTORY : tracks

    INVESTIGATIONS {
        uuid id PK
        string raw_query
        string normalized_query
        string status
        timestamp created_at
        timestamp last_scraped_at
        jsonb executive_brief
        jsonb sentiment_overview
        jsonb temporal_dynamics
        jsonb dissemination_timeline
    }

    NEWS_ARTICLES {
        uuid id PK
        uuid investigation_id FK
        string title
        string url
        string publisher_domain
        timestamp published_at
        timestamp scraped_at
        text full_text
        text summary
        string cluster_id
        float threat_score
        jsonb extracted_quotes
    }

    SOCIAL_POSTS {
        uuid id PK
        uuid investigation_id FK
        string platform
        string post_id
        string author_handle
        string author_name
        string author_avatar_url
        string post_url
        timestamp posted_at
        timestamp scraped_at
        text content_text
        jsonb media_assets
        jsonb current_metrics
        float sentiment_score
    }

    ENGAGEMENT_HISTORY {
        uuid id PK
        uuid post_id FK
        timestamp snapshot_at
        integer views_count
        integer likes_count
        integer comments_count
        integer shares_count
    }

    POST_COMMENTS {
        uuid id PK
        uuid post_id FK
        uuid investigation_id FK
        string author_handle
        timestamp commented_at
        timestamp scraped_at
        text comment_text
        float sentiment_score
        float toxicity_score
        boolean is_bot_suspected
        string language
    }

    KNOWLEDGE_NODES {
        uuid id PK
        uuid investigation_id FK
        string node_id
        string label
        string category
        jsonb metadata
        integer degree
    }

    KNOWLEDGE_EDGES {
        uuid id PK
        uuid investigation_id FK
        string source_node_id
        string target_node_id
        string relation
        float weight
    }
```

---

## 5. Smart Cache & Deduplication Flow

```text
Incoming Query: "ISRO Gaganyaan Mission Update"
                       │
                       ▼
1. Normalize: "gaganyaan isro mission update"
2. Query Database:
   SELECT * FROM investigations 
   WHERE normalized_query = 'gaganyaan isro mission update'
     AND status = 'COMPLETED'
     AND last_scraped_at > NOW() - INTERVAL '24 HOURS'
   LIMIT 1;
                       │
         ┌─────────────┴─────────────┐
         ▼                           ▼
   [ CACHE HIT ]               [ CACHE MISS ]
   Load complete dataset       Launch LangGraph Expander
   Latency: < 150ms            Scrape $\to$ Analyze $\to$ Store
   Badge: "● CACHED (2.1h ago)" Write new dossier to DB
```

* **Cache TTL**: Default 24 hours (configurable in `.env`).
* **Force Rescan Button**: Operators can click **"Force Live Rescan"** on the dashboard to bypass the cache, re-probe live endpoints, and append new incremental posts/comments without losing historical snapshots.

---

## 6. Multi-Tier Deep Content Analysis

### Tier 1: News Analysis & Fact Attribution
* **MinHash Deduplication (128 Permutations)**: Automatically identifies wire syndications, suppresses duplicate text processing, and cites the primary breaking publisher.
* **Entity & Quote Extraction**: Isolates direct verified statements with speaker attribution.

### Tier 2: Cross-Platform Post Analysis
* **Cross-Platform Footprint**: Evaluates viral spread across X, Reddit, Telegram, Instagram, Facebook, and YouTube.
* **Information Dissemination Vector**: Maps narrative migration (e.g. Telegram channel leak $\rightarrow$ X thread $\rightarrow$ Reddit discussion $\rightarrow$ Mainstream press).

### Tier 3: Deep Comment Analysis & Astroturfing Detection
* **Sentiment & Toxicity Spectrum**: Aggregates community sentiment ratios (Positive, Neutral, Skeptical, Hostile).
* **Comment Arrival Velocity ($\frac{dC}{dt}$)**:
  * Analyzes comment arrival timestamps against post publication time.
  * Detects coordinated astroturfing spikes (e.g., 500+ comments within 3 minutes with high text similarity).
* **Dominant Community Arguments**: LLM-extracted summary of central arguments and contested viewpoints.

### Tier 4: Interactive Knowledge Graph
* Dynamic node/edge generation:
  * 🔴 **Threat / Incident**
  * 🔵 **Person / Handle**
  * 🏢 **Organization / Agency**
  * 📍 **Location / Geotag**
  * 📰 **News Article**
  * 📱 **Social Post**
* Edges: `POSTED_BY`, `MENTIONS`, `CRITICIZES`, `AFFILIATED_WITH`, `DISSEMINATES`.

### Tier 5: Predictive RAG Situational Briefing (SENTINEL)
* Local LLM synthesizes Qdrant semantic embeddings + PostgreSQL records into an intelligence brief:
  1. *Situation Overview*
  2. *Key Corroborated Findings*
  3. *Threat Severity Rating*
  4. *Predictive Scenarios (with % probability)*
  5. *Actionable Recommendations & Source Citations*

---

## 7. Dashboard UX: Complete Source Telemetry & Design

The React 18 + Vite dashboard ([`sandbox/frontend`](file:///c:/Users/mrudu/Desktop/sandbox/sandbox/frontend)) will be redesigned into an **Obsidian / Tactical Intelligence Workstation**.

### Mandatory Source & Time Telemetry On Every Card

Every card on the dashboard displays explicit time stamps and origin indicators:

```text
┌────────────────────────────────────────────────────────────────────────┐
│ [X / TWITTER]  @defense_analyst (Verified)             🔴 THREAT SCORE: 84│
│ Published: 2026-09-09 14:22:10 UTC (3h ago)   Scraped: 12m ago        │
├────────────────────────────────────────────────────────────────────────┤
│ "Satellite imagery confirms abnormal frequency jamming over northern   │
│ air defense radar facilities starting at 0300Z..."                    │
├────────────────────────────────────────────────────────────────────────┤
│ 👁️ 420.5K views   ❤️ 12.4K likes   🔁 3.8K reposts   💬 892 comments   │
│ [View Original Source ↗] (https://x.com/...)                           │
└────────────────────────────────────────────────────────────────────────┘
```

### Dashboard Modules
1. **Header Command Bar**: Query input, live status badge (`LIVE SWARM` vs `CACHED DOSSIER`), and `[Force Live Rescan]` button.
2. **Chronological Narrative Timeline (Scrubber)**: Interactive time-slider visualizing when each article, tweet, telegram post, and comment surge occurred.
3. **Interactive Knowledge Graph (`react-force-graph-2d`)**: Physics-based canvas graph with node-type clustering, degree filters, and detail drawer.
4. **Temporal Velocity Chart**: Recharts histogram showing comment volume spikes per hour/minute and view progression over time.
5. **Multi-Platform Intelligence Deck**: Tabbed views for News Articles, Social Posts, Comment Sentiment, and the AI Predictive Brief.

---

## 8. Step-by-Step Implementation Roadmap

### Phase 1: Database & Cache Foundation (PostgreSQL 16)
* [ ] Update [`docker-compose.yml`](file:///c:/Users/mrudu/Desktop/sandbox/sandbox/docker-compose.yml): Decommission `tor-proxy`, keep `postgres:16-alpine` (port `5433:5432`) and `qdrant:latest` (port `6333:6333`).
* [ ] Create SQLAlchemy Async Models in `app/db/models_vault.py`:
  * `Investigation`, `NewsArticle`, `SocialPost`, `PostComment`, `EngagementHistory`, `KnowledgeNode`, `KnowledgeEdge`.
* [ ] Build `InvestigationCacheManager` in `app/services/cache_manager.py`:
  * Query normalization, 24-hour TTL verification, and instant JSON dossier delivery.

### Phase 2: Ingestion & Scraper Swarm Integration (WARP-Accelerated)
* [ ] Port `SocialSherlock/news_aggregator_agent` into `app/scrapers/news/`:
  * Google News / RSS feed ingestion, Trafilatura full-text extraction, and MinHash 128-permutation deduplication.
* [ ] Port `scrapper/Osam` and `SocialSherlock/fai` into `app/scrapers/social/`:
  * X (Twitter), Reddit, Telegram, Instagram, Facebook, and YouTube.
  * Direct execution through host Cloudflare WARP egress (no Tor).
* [ ] Implement `app/graph/nodes/dispatcher.py`:
  * Dynamic Query Expander node decomposing user keywords into platform-specific search queries using local LLM.
* [ ] Enforce down-to-the-second timestamp extraction (`published_at`, `commented_at`, `scraped_at`).

### Phase 3: Multi-Tier Deep Content & Temporal Analysis
* [ ] Build `app/services/analysis/temporal_analyzer.py`:
  * Comment arrival velocity ($dC/dt$), spike burst detection, and engagement trajectory calculation.
* [ ] Build `app/services/analysis/news_analyzer.py`:
  * Narrative clustering, primary publisher detection, and quote isolation.
* [ ] Build `app/services/analysis/comment_analyzer.py`:
  * Public sentiment spectrum, toxicity grading, and near-duplicate astroturfing flags.
* [ ] Build `app/graph/nodes/graph_builder.py`:
  * Extracts entity nodes and relationship edges into canonical graph JSON.
* [ ] Update `app/chatbot/rag.py`:
  * SENTINEL predictive intelligence briefing powered by local LM Studio server.

### Phase 4: Unified FastAPI Gateway & WebSockets
* [ ] Implement `POST /api/investigate`:
  * Accepts search query $\rightarrow$ checks cache $\rightarrow$ returns instant dossier OR dispatches background swarm.
* [ ] Implement `GET /api/investigate/stream/{mission_id}`:
  * WebSocket endpoint streaming real-time scraping progress, found items, and analysis milestones.
* [ ] Implement `POST /api/investigate/refresh/{id}`:
  * Bypasses cache, performs incremental scrape, and merges new data.

### Phase 5: Tactical Workstation Frontend (React 18 + Vite)
* [ ] Install frontend dependencies: `react-force-graph-2d`, `lucide-react`, `date-fns`, `recharts`.
* [ ] Restyle `src/index.css` with the Obsidian/Tactical intelligence design system.
* [ ] Build `src/components/TemporalDynamics.jsx`: Comment influx velocity chart & view progression timeline.
* [ ] Build `src/components/ChronologicalTimeline.jsx`: Narrative scrubber across platforms.
* [ ] Build `src/components/KnowledgeGraph.jsx`: Interactive Canvas force graph with entity dossier drawer.
* [ ] Build `src/components/NewsDeck.jsx` & `src/components/SocialDeck.jsx`: Fully instrumented cards with exact timestamps and metrics.
* [ ] Assemble all modules into the unified analyst dashboard in `src/App.jsx`.

---

## 9. Verification & Quality Gates

1. **Local LM Studio Connectivity**:
   * Verify LM Studio is listening on `http://127.0.0.1:1234/v1` and models endpoint responds:
     ```bash
     curl http://127.0.0.1:1234/v1/models
     ```
2. **Cloudflare WARP Egress**:
   * Verify scraper outbound IP is masked by Cloudflare:
     ```bash
     curl https://cloudflare.com/cdn-cgi/trace
     ```
3. **Database & Cache Performance**:
   * Query `"Gaganyaan Mission"`: verify scrape completes and commits to PostgreSQL.
   * Query `"Gaganyaan Mission"` again: verify instantaneous return (< 200ms) with `CACHED` badge.
   * Click `"Force Live Rescan"`: verify incremental scrape executes cleanly.
4. **Temporal Telemetry Verification**:
   * Verify comment arrival timestamps display an accurate velocity curve.
   * Verify every card displays exact `Published At`, `Scraped At`, and `Time Delta`.
5. **Workstation Readiness**:
   * Changing `.env` from `Qwen2.5-3B` to `Qwen2.5-32B` operates seamlessly without modifying application code.
