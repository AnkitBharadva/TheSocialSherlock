# TRINETRA // DEFENSE-GRADE OSINT & NARRATIVE INTELLIGENCE PLATFORM
## Technical Systems, Architecture, Algorithmic Specifications & Operational Manual

```
Document Version : 2.0.0-DEFENSE
System Codename  : TRINETRA (The Third Eye) / SOCIAL SHERLOCK
Platform Domain  : Multi-Platform Open Source Intelligence & Counter-CIB Defense
Environment      : Local-First / Hybrid GPU / Central PostgreSQL Vault
Last Updated     : 2026-09-20
Classification   : Law Enforcement & Defense Analytical Grade
```

---

## 1. Architectural Overview & System Mission

**Trinetra** is a local-first, multi-tier intelligence platform designed to eliminate the critical failure modes of conventional OSINT tools: **entity hallucination**, **homonym ambiguity**, **scraping anti-bot walls**, and **Coordinated Inauthentic Behavior (CIB)**.

The system unifies five specialized engines into a synchronized intelligence mesh:

```mermaid
flowchart TB
    subgraph Cockpit["Tier 1: Analyst Cockpit & Operator Gate"]
        UI["React 18 + Vite Cockpit (:5173 / :8000)"]
        MasterUI["Master Command Center (:8500)"]
    end

    subgraph Orchestration["Tier 2: Orchestration & Gatekeeping"]
        MasterEngine["SocialSherlock/master/orchestrator.py\n(Mission Coordinator)"]
        OsamBridge["sandbox/app/scrapers/social/osam_bridge.py\n(Deep Scrape Bridge)"]
        Disambiguator["sandbox/app/services/disambiguator.py\n(Homonym Filter & Lead Pivot)"]
    end

    subgraph IntelligenceEngines["Tier 3: Specialized Intelligence Engines"]
        NewsEngine["news_aggregator_agent (:8000)\n• MinHash Deduplication\n• Coref & Hybrid NER\n• 16-Connector OSINT Resolver\n• Bi-Temporal Knowledge Graph"]
        OsamFleet["Osam ScrapeFleet (:8080)\n• Instagram (GraphQL / Reels / Stories)\n• X / Twitter (GraphQL Timeline)\n• Facebook (Mobile / Reactions)\n• Reddit (Atom / RSS Bypass)\n• Telegram (Web Channel Scraper)"]
        FaiEngine["fai Extraction Engine\n• YouTube Video / Audio\n• InnerTube Community Tab\n• Multi-Tier Transcripts\n• Atomic SQLite WAL Queue"]
        SentinelRAG["SENTINEL RAG & Swarm\n• LangGraph Multi-Agent Swarm\n• Local Qwen 3.5 LLM\n• Domain Adaptive Briefs"]
    end

    subgraph DataVault["Tier 4: Central Intelligence Vault & Storage"]
        PG[("PostgreSQL 16 Vault (:5436)\n• investigations\n• news_articles\n• social_posts\n• post_comments\n• engagement_history\n• knowledge_nodes & edges")]
        Qdrant[("Qdrant Vector DB (:6333)\n• 384-dim all-MiniLM-L6-v2")]
        CookieVault["Cookies/ Persona Vault\n(7 Human Profiles)"]
        MediaVault["Media Archival\n(output/media/ & Osam/data/)"]
    end

    UI --> MasterEngine
    UI --> OsamBridge
    MasterUI --> MasterEngine

    MasterEngine -->|Topic Query| NewsEngine
    MasterEngine -->|Authorized Manifest| OsamFleet

    OsamBridge -->|Scrape Request| OsamFleet
    OsamBridge -->|Direct ORM Ingestion| PG

    NewsEngine -->|Fact Anchor & Resolved Handles| Disambiguator
    Disambiguator -->|Quarantine Noise / Verify Handles| PG

    SentinelRAG -->|Vector Search| Qdrant
    SentinelRAG -->|Executive Briefs| PG

    CookieVault -->|Auto-Sync| OsamBridge
    CookieVault -->|Session Leases| OsamFleet
    FaiEngine --> MediaVault
    OsamFleet --> MediaVault
```

---

## 2. Connected Subsystems & Integration Specifications

### 2.1 The Master Command Center & Operator Command Gate
* **Path**: `SocialSherlock/master/`
* **Entrypoint**: [master/api.py](file:///E:/social_sherlock/SocialSherlock/master/api.py) (FastAPI service listening on port `8500`)
* **Coordinator**: [master/orchestrator.py](file:///E:/social_sherlock/SocialSherlock/master/orchestrator.py)
* **Frontend**: [master/dashboard.html](file:///E:/social_sherlock/SocialSherlock/master/dashboard.html)

#### Mission State Lifecycle
Every intelligence mission transitions through an auditable, deterministic state machine:

```
[INIT] ──► DISCOVERING ──► STAGED_FOR_REVIEW ──► SCRAPING ──► COMPLETED
                                │                     ▲
                                └──[OPERATOR REJECT]──┘
                                          │
                                          ▼
                                      ABORTED
```

1. **`DISCOVERING`**: The operator submits a query keyword. The Master client triggers `news_client.discover_topic()`. News articles are ingested, canonical entities identified, and candidate social media handles resolved.
2. **`STAGED_FOR_REVIEW`**: Candidate accounts are staged into an auditable manifest file (`SocialSherlock/master/manifests/{mission_id}.json`). All scraping is strictly blocked at this stage.
3. **`OPERATOR COMMAND GATE`**: A human intelligence analyst reviews the staged manifest via WebSockets. The analyst can:
   - Toggle `authorized_to_scrape` for each account.
   - Override scraping parameters (max posts, comment limit, media download, pacing).
   - Inject custom manual target handles.
4. **`SCRAPING`**: Upon analyst authorization (`POST /api/master/missions/{id}/execute`), the Master Orchestrator dispatches parallel jobs to the Osam ScrapeFleet (`:8080`) and streams live telemetry to the dashboard via `/ws/master/mission/{id}`.
5. **`COMPLETED`**: Final data is aggregated, post and comment counts verified, and the manifest is marked complete.

---

### 2.2 Sandbox Target Discovery $\longleftrightarrow$ Osam ScrapeFleet Bridge
* **Implementation**: [sandbox/app/scrapers/social/osam_bridge.py](file:///E:/social_sherlock/sandbox/app/scrapers/social/osam_bridge.py)
* **Cookie Synchronizer**: [sandbox/app/scrapers/social/cookie_sync.py](file:///E:/social_sherlock/sandbox/app/scrapers/social/cookie_sync.py)
* **Invoked By**:
  - `run_investigation_pipeline()` during automated profile discovery.
  - `POST /api/investigate/osam-deep-scrape` via the frontend **PostgresVaultExplorer** modal.

#### Execution Architecture
1. **Cookie Ingestion**: `sync_cookies_to_osam()` inspects all 7 persona folders in `Cookies/`, detects the target platform, and copies fresh Netscape session tokens to `scrapper/Osam/cookies/<platform>/`.
2. **Subprocess Execution**: Spawns an isolated Python CLI command:
   ```bash
   python -u scrapper/Osam/main.py <platform> <clean_target> -p <max_posts> -cm <max_comments> -o <scratch_dir> --concurrency 2 -m
   ```
   A minimum baseline of **15 to 20 posts** per target account is enforced by default.
3. **Date Bounds Filtering**: If `year_filter` or `month_filter` is specified by the analyst, the bridge parses ISO timestamps and filters out non-qualifying posts before database insertion.
4. **Direct PostgreSQL Vault Persistence**: Maps raw JSON outputs into SQLAlchemy ORM instances:
   - `SocialPost`: Stores post identifier, author handle, platform, content text, media paths, current metrics (views, likes, comments, retweets).
   - `PostComment`: Stores individual comments, author handles, timestamps, sentiment, and toxicity.
   - `EngagementHistory`: Creates point-in-time engagement snapshots for growth curve analysis.
5. **Artifact Sanitation**: Deletes the ephemeral scratch directory (`sandbox/output/osam_scratch/{run_id}`) while preserving downloaded media inside `sandbox/output/media/`.

---

### 2.3 News Aggregator & Ground Truth Engine
* **Path**: `SocialSherlock/news_aggregator_agent/`
* **Entrypoint**: [news_aggregator_agent/api.py](file:///E:/social_sherlock/SocialSherlock/news_aggregator_agent/api.py) (FastAPI service listening on port `8000`)
* **Pipeline Coordinator**: [news_aggregator_agent/pipeline.py](file:///E:/social_sherlock/SocialSherlock/news_aggregator_agent/pipeline.py)

#### 1. Ingestion & Boilerplate Extraction
- **RSS & NewsAPI Fetchers**: Ingests feeds from Google News RSS, PIB India, India Today, NDTV, and international syndicates.
- **Full-Text Extraction**: Uses `trafilatura` to extract clean article body text, publish dates, and author bylines while stripping ads, sidebars, and navigation noise.
- **Temporal Normalization**: Journalistic time expressions ("yesterday", "last Friday", "4 hours ago") are resolved into absolute UTC ISO 8601 timestamps anchored to the article publish date.

#### 2. Near-Duplicate Story Clustering (MinHash / LSH)
To eliminate duplicate wire copy (e.g. PTI or Reuters articles reprinted across dozens of portals), the engine computes a 128-permutation MinHash signature for each article:
- Shingle size: 3-grams of normalized tokens.
- Jaccard similarity threshold: $\ge 0.85$.
- Articles matching existing clusters are folded into the canonical `StoryCluster`, incrementing cluster citation weight rather than duplicating downstream NLP overhead.

#### 3. Coreference Resolution & Two-Tier Hybrid NER
1. **Coreference Resolution First**: Runs `FastCoref` / SpanBERT across full text so pronouns ("he", "she", "the minister", "the suspect") are mapped back to canonical entity mentions before entity extraction.
2. **Two-Tier Hybrid NER**:
   - **Fast Layer**: High-throughput token-level spaCy / RoBERTa model extracting standard `PERSON`, `ORG`, `GPE`, `LOC` entities.
   - **Specialized Layer**: Custom transformer extractor for operational categories: `LEGISLATION_BILL`, `PROTEST_EVENT`, `LEGAL_CASE`, `REGULATORY_EVENT`.

#### 4. Multi-Stage Entity Linking (Retrieve-and-Rerank)
- **Candidate Generation (Stage 1)**: BM25 lexical retrieval combined with dense embeddings over curated knowledge bases.
- **Cross-Encoder Contextual Reranking (Stage 2)**: Reranks candidates based on biographical overlap with article text and graph-neighborhood co-occurrence priors.
- **NIL Detection**: Low-confidence candidates are tagged `NIL` (new entity) and provisioned with a deterministic URI (`entity://person/{canonical_slug}`).

#### 5. 16-Connector OSINT Handle Resolver
Resolves verified social footprints across platforms using:
1. `wikidata_connector.py`: SPARQL queries for official P2002 (X), P2003 (Instagram), P4264 (LinkedIn) properties.
2. `eci_affidavit_connector.py`: Election Commission of India official candidate affidavits.
3. `pib_directory_connector.py`: Press Information Bureau government spokesperson directories.
4. `website_footer_parser.py`: Scrapes official website footers for verified `rel="me"` links.
5. `dork_generator.py`: Automated search engine dorks targeting platform profiles.
6. `deterministic_verifier.py`: Validates target profile existence and `schema.org` JSON-LD headers.
7. `probabilistic_scorer.py`: Evaluates candidates using composite weighted scoring:
   $$S_{match} = 0.35 \cdot S_{bio} + 0.20 \cdot S_{handle} + 0.25 \cdot S_{network} + 0.20 \cdot S_{topic}$$
8. `loopback_verifier.py`: Bidirectional verification confirming social profile bio links back to official domain.
9. `gmb_connector.py`: Google My Business / Knowledge Panel badge extraction.
10. `kg_search_connector.py`: Google Knowledge Graph Search API.
11. `social_searcher_connector.py`: Multi-platform social aggregators.
12. `telegram_about_parser.py`: Telegram channel bio & about text parsing.
13. `whatsapp_number_matcher.py`: Official telephone matching to `wa.me` links.
14. `transliteration_normalizer.py`: Indic script to Latin handle normalizer.
15. `wayback_history_tracker.py`: Historical bio and handle tracking via Internet Archive.
16. `email_finder.py`: Regex and dork-based public email identification.

#### 6. Bi-Temporal Knowledge Graph
* Implementation: [bitemporal_graph.py](file:///E:/social_sherlock/SocialSherlock/news_aggregator_agent/graph/bitemporal_graph.py)
* Distinguishes between **Valid Time** (when the event occurred in the real world) and **Transaction Time** (when the fact was recorded in the database).
* Exporters: Exports to Cytoscape JSON, GraphML, D3.js JSON, and Gephi.

---

### 2.4 Osam ScrapeFleet Engine
* **Path**: `SocialSherlock/Osam/` & `scrapper/Osam/`
* **Core Runner**: [Osam/main.py](file:///E:/social_sherlock/SocialSherlock/Osam/main.py)
* **GUI Server**: [Osam/gui/server.py](file:///E:/social_sherlock/SocialSherlock/Osam/gui/server.py) (port `8080`)

#### Supported Platforms & Scraping Mechanisms

| Platform | Scraper Implementation | Technique / Mechanism | Extracted Data |
| :--- | :--- | :--- | :--- |
| **Instagram** | `scrapers/instagram.py` | GraphQL & Private REST Web APIs with `sessionid` + `x-ig-app-id` | Bios, verified badges, grid posts, carousels, Reels, full comment trees, threaded replies, stories, highlights, HD media |
| **X (Twitter)**| `scrapers/x.py` | Web Client GraphQL Timeline APIs with `auth_token` + `ct0` + Bearer token | Profiles, timeline tweets, retweets, quote tweets, engagement metrics, media, reply chains |
| **Facebook** | `scrapers/facebook.py` | Mobile/Touch endpoints with `c_user` + `xs` + `datr` | Public posts, reactions count, comments, image attachments, timestamps |
| **Reddit** | `scrapers/reddit.py` | Atom/RSS endpoint parsing bypassing JSON 403 blocks | Submissions, self-text, score, upvote ratio, comment trees, author karma |
| **Telegram** | `scrapers/telegram.py` | Public channel web preview scraping (`t.me/s/<channel>`) | Message text, view counts, forwards, attached media, ISO timestamps |

#### Core Utilities
- **Global Cookie Pool (`utils/cookie_pool.py`)**: Manages session leases across human personas. Handles rate-limit detection (HTTP 429) with automatic lease cooldown (`COOKIE_COOLDOWN_SEC = 300`) and round-robin rotation.
- **Target Registry (`utils/target_registry.py`)**: Persistent manifest for scheduled monitoring of high-priority targets at custom intervals (`30m`, `2h`, `1d`).
- **Media Archival (`utils/media.py`)**: Parallel asynchronous downloader for images, videos, audio, and comment attachments into structured directory trees:
  ```
  data/<platform>/<username>/
  ├── profile_photo.jpg
  ├── profile_banner.jpg
  ├── media/
  │   ├── <post_id>_1.jpg
  │   └── <post_id>_2.mp4
  └── comment_media/
      └── <comment_id>_image.png
  ```

---

### 2.5 YouTube Data Extraction Pipeline (`fai`)
* **Path**: `SocialSherlock/fai/`
* **Architecture**: Producer-Consumer Pipeline with SQLite Atomic Locking
* **Queue Engine**: `manifest.db` running in **SQLite WAL mode** with **`BEGIN IMMEDIATE`** transaction locking to eliminate worker race conditions.

#### Pipeline Features
1. **Producer Agent**: Discovers videos across channels, playlists, or search queries and enqueues tasks.
2. **Consumer ThreadPool**: Parallel workers claim tasks atomically and execute extraction:
   - Video download with configurable quality ceilings (`360p` to `4k`) and FFmpeg stream merging.
   - Separate audio track extraction (`.mp3`, `.m4a`, `.wav`).
   - Frame sampling (`frame_skip` parameter) for visual keyframe analysis.
   - Multi-tier transcript engine: native captions $\to$ HTTP fallback $\to$ auto-generated captions.
   - Complete video comment trees with parent/child reply hierarchies.
3. **InnerTube Community Tab Engine (`src/community.py`)**:
   - Directly paginates YouTube's internal InnerTube API using recursive continuation tokens.
   - Extracts complete historical community posts, interactive polls (with vote counts and percentage splits), HD attached images, and threaded community comments.

---

### 2.6 Audio Speech Recognition Pipeline (`hf`)
* **Path**: `SocialSherlock/hf/`
* **Script**: [hf/audio.py](file:///E:/social_sherlock/SocialSherlock/hf/audio.py)
* **Model**: `nvidia/nemotron-3.5-asr-streaming-0.6b`
* **Configuration**:
  - Automatically slices audio into 15-second chunks (`chunk_length_s=15`) for constant VRAM consumption.
  - Dedicated generation parameters for Hindi language recognition (`generate_kwargs={"language": "hindi", "max_new_tokens": 256}`).

---

### 2.7 Sandbox Microservices & Autonomous OSINT Swarm
* **Path**: `sandbox/`
* **API Entrypoint**: [sandbox/main.py](file:///E:/social_sherlock/sandbox/main.py) (FastAPI on port `8000`)
* **Frontend Cockpit**: [sandbox/frontend/](file:///E:/social_sherlock/sandbox/frontend/) (React 18 on port `5173`)
* **Database**: PostgreSQL 16 (port `5436`) + Qdrant (port `6333`)

#### LangGraph Cyclic Swarm Workflow (`sandbox/app/graph/workflow.py`)
```mermaid
flowchart LR
    Scout["scout\n(Terrain Mapping)"] --> Sniper["sniper\n(Domain Filter)"]
    Sniper --> Dispatcher["dispatch_swarm\n(Parallel Queue)"]
    Dispatcher --> Crawl["crawl\n(Stealth Browser)"]
    Crawl --> Classify["classify\n(Content Triage)"]
    
    Classify -->|HTML| ParseHTML["parse_html"]
    Classify -->|Image| ParseOCR["parse_ocr"]
    Classify -->|Video| ParseVideo["parse_video"]
    
    ParseHTML --> Normalize["normalize"]
    ParseOCR --> Normalize
    ParseVideo --> Normalize
    
    Normalize --> Store["store (PostgreSQL)"]
    Store --> Vectorize["vectorize (Qdrant)"]
    Vectorize --> SpiderCheck{"Recursive\nSpidering?"}
    SpiderCheck -->|Yes| Crawl
    SpiderCheck -->|No| EndNode["END"]
```

#### Analytical Services (`sandbox/app/services/analysis/`)
1. **Comment & Sentiment Analyzer (`comment_analyzer.py`)**:
   - Sentiment evaluation: $-1.0$ (hostile) to $+1.0$ (positive).
   - Toxicity scoring: $0.0$ to $1.0$.
   - Bot suspicion heuristics: Evaluates comment frequency, username entropy, account age, and repetitive wording.
2. **Temporal Dynamics Engine (`temporal_analyzer.py`)**:
   - Computes comment velocity ($dC/dt$).
   - Detects coordinated narrative surges and inorganic amplification spikes.
3. **Topic Clusterer (`topic_clusterer.py`)**:
   - Clusters discussions across news and social platforms into distinct thematic storylines.
4. **Knowledge Graph Builder (`graph_builder.py`)**:
   - Formats relational nodes (Person, Org, Location, Post, Article) and edges (POSTED_BY, MENTIONS, AFFILIATED_WITH) for Cytoscape.js.
5. **SENTINEL Adaptive RAG Engine (`rag_engine.py`)**:
   - Dynamically tailors executive dossiers based on query classification:
     - **Defense & Security Intelligence**: Generates Threat Level, Target Disambiguation, Information Warfare Assessment, and Actionable Directives.
     - **Trend & Creator Intelligence**: Generates Virality Trajectory, Influencer Seeds, Astroturfing Audit, and Engagement Curves.

#### Agentic Disambiguation Engine (`disambiguator.py`)
- Filters accidental civilian namesakes and homonyms by evaluating overlap with grounded news terms.
- Scans confirmed posts for secondary investigative leads: phone numbers, Telegram channels (`t.me/...`), cryptocurrency wallets (BTC, ETH, Solana), and secondary `@handles`.

#### Smart Investigation Cache (`cache_manager.py`)
- Normalizes raw queries by stripping 60+ stopwords, lowercasing, and sorting tokens.
- Retrieves complete pre-computed dossiers from PostgreSQL in **< 200 milliseconds** for queries within the 24-hour TTL (`CACHE_TTL_HOURS = 24`).
- Supports an explicit `"Force Rescan"` bypass toggle in the UI.

---

## 3. Database Schema & Data Models

### 3.1 PostgreSQL 16 Central Intelligence Vault
The primary data store is PostgreSQL 16 running on port `5436` with database `trinetra_db`.

```mermaid
erDiagram
    INVESTIGATIONS ||--o{ NEWS_ARTICLES : contains
    INVESTIGATIONS ||--o{ SOCIAL_POSTS : contains
    INVESTIGATIONS ||--o{ KNOWLEDGE_NODES : contains
    INVESTIGATIONS ||--o{ KNOWLEDGE_EDGES : contains
    SOCIAL_POSTS ||--o{ POST_COMMENTS : receives
    SOCIAL_POSTS ||--o{ ENGAGEMENT_HISTORY : tracks
    USERS ||--o{ TARGETS : manages
    USERS ||--o{ SCAN_RESULTS : triggers

    INVESTIGATIONS {
        uuid id PK
        string raw_query
        string normalized_query
        string status
        timestamp created_at
        timestamp last_scraped_at
        json executive_brief
        json sentiment_overview
        json temporal_dynamics
        json dissemination_timeline
        json knowledge_graph_data
    }

    NEWS_ARTICLES {
        uuid id PK
        uuid investigation_id FK
        text title
        text url
        string publisher_domain
        timestamp published_at
        timestamp scraped_at
        text full_text
        text summary
        string cluster_id
        float threat_score
        json extracted_quotes
    }

    SOCIAL_POSTS {
        uuid id PK
        uuid investigation_id FK
        string platform
        string post_id
        string author_handle
        string author_name
        text author_avatar_url
        text post_url
        timestamp posted_at
        timestamp scraped_at
        text content_text
        json media_assets
        json current_metrics
        float sentiment_score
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

    ENGAGEMENT_HISTORY {
        uuid id PK
        uuid post_id FK
        timestamp snapshot_at
        int views_count
        int likes_count
        int comments_count
        int shares_count
    }

    KNOWLEDGE_NODES {
        uuid id PK
        uuid investigation_id FK
        string node_id
        string label
        string category
        json extra_data
        int degree
    }

    KNOWLEDGE_EDGES {
        uuid id PK
        uuid investigation_id FK
        string source_node_id
        string target_node_id
        string relation
        float weight
    }

    USERS {
        uuid id PK
        string username
        string email
        string hashed_password
        string role
        boolean is_active
        timestamp created_at
    }

    TARGETS {
        uuid id PK
        string url
        string platform
        string label
        boolean is_active
        string schedule_cron
        uuid created_by FK
    }

    SCAN_RESULTS {
        uuid id PK
        uuid target_id FK
        uuid triggered_by FK
        string status
        text source_url
        string platform
        text title
        float threat_score
    }
```

### 3.2 Qdrant Vector Store
- **Port**: `6333` (HTTP) / `6334` (gRPC)
- **Collection Name**: `trinetra_intel`
- **Vector Dimension**: 384 (Cosine distance, indexed via `all-MiniLM-L6-v2`)
- **Payload Schema**:
  ```json
  {
    "source_url": "string",
    "platform": "string",
    "title": "string",
    "threat_score": 0.0,
    "timestamp_scraped": "ISO8601",
    "chunk_text": "string",
    "country": "string"
  }
  ```

---

## 4. Mathematical & Algorithmic Specifications

### 4.1 MinHash Locality-Sensitive Hashing (Deduplication)
For each article, text is lowercased, stripped of non-alphanumeric characters, and split into 3-character shingles $S$. The MinHash signature $h_{\min}$ across $K = 128$ hash functions is defined as:

$$h_k(S) = \min_{s \in S} \left( (a_k \cdot \text{hash}(s) + b_k) \pmod P \right)$$

where $P$ is a Mersenne prime ($2^{61}-1$), and $a_k, b_k$ are randomly chosen integers. The Jaccard similarity estimation between two articles $A$ and $B$ is:

$$J(A, B) \approx \frac{1}{K} \sum_{k=1}^K \mathbb{I}\left(h_k(A) = h_k(B)\right)$$

If $J(A, B) \ge 0.85$, $B$ is clustered into $A$.

### 4.2 64-Bit SimHash for CIB & Copypasta Detection
For comment text tokens $t_i$ with weights $w_i$, a 64-bit vector $V \in \mathbb{R}^{64}$ is accumulated:

$$V_j = \sum_{i} w_i \cdot \begin{cases} +1 & \text{if bit } j \text{ of hash}(t_i) = 1 \\ -1 & \text{if bit } j \text{ of hash}(t_i) = 0 \end{cases}$$

The SimHash fingerprint $F \in \{0, 1\}^{64}$ is obtained by:

$$F_j = \begin{cases} 1 & \text{if } V_j > 0 \\ 0 & \text{otherwise} \end{cases}$$

Two comments with SimHashes $F_1, F_2$ are classified as **coordinated copypasta** if:

$$\text{HammingDistance}(F_1, F_2) \le 3 \quad \text{and} \quad |t_1 - t_2| < \Delta T_{\text{window}}$$

### 4.3 Temporal Velocity ($dC/dt$) & Bot Surge Index
Comment arrival rate is computed over sliding 15-minute time windows $\Delta t$:

$$v(t) = \frac{C(t + \Delta t) - C(t)}{\Delta t}$$

The **Bot Surge Index** $B(t)$ evaluates the co-occurrence of elevated velocity with low textual entropy and high bot suspicion ratios:

$$B(t) = v(t) \cdot \left( \frac{C_{\text{bot\_suspected}}}{C_{\text{total}}} \right) \cdot \left( 1 - \frac{H_{\text{text}}}{H_{\max}} \right)$$

---

## 5. Service Port & API Reference

### 5.1 Service Endpoints

| Service | Port | Base URL | Primary Endpoints |
| :--- | :---: | :--- | :--- |
| **Sandbox API** | `8000` | `http://127.0.0.1:8000` | `POST /api/investigate`<br>`GET /api/investigate/{id}`<br>`POST /api/investigate/osam-deep-scrape`<br>`POST /api/auth/login`<br>`GET /api/targets`<br>`GET /health` |
| **Sandbox UI** | `5173` | `http://localhost:5173` | Interactive React Cockpit (`/`, `/vault`, `/dashboard`, `/chat`, `/targets`) |
| **Osam ScrapeFleet** | `8080` | `http://127.0.0.1:8080` | `POST /api/scrape`<br>`GET /api/jobs`<br>`GET /api/jobs/{id}`<br>`POST /api/jobs/{id}/stop`<br>`GET /api/targets`<br>`WS /ws/jobs` |
| **Master Orchestrator** | `8500` | `http://127.0.0.1:8500` | `POST /api/master/discover`<br>`GET /api/master/missions`<br>`POST /api/master/missions/{id}/authorize`<br>`POST /api/master/missions/{id}/execute`<br>`GET /api/master/services`<br>`WS /ws/master/mission/{id}` |
| **PostgreSQL 16 Vault** | `5436` | `localhost:5436` | Database `trinetra_db` (user `trinetra`) |
| **Qdrant Vector DB** | `6333` | `http://localhost:6333` | REST API (`:6333`) / gRPC (`:6334`) |

---

## 6. Hardware Profiles & Deployment Guide

### 6.1 Dual-Profile Hardware Matrix

| Component | Profile A: Development / Laptop Mode | Profile B: Defense Workstation Mode |
| :--- | :--- | :--- |
| **Target GPU** | Laptop GPU (4GB VRAM) | Dedicated GPU (48GB VRAM / Dual RTX 6000 Ada) |
| **Primary LLM** | `Qwen 3.5 9B` / `Qwen 2.5 3B` via LM Studio | `Qwen 2.5 32B-Instruct` (AWQ / exl2) via vLLM |
| **Embeddings** | `all-MiniLM-L6-v2` (FastEmbed CPU/GPU) | `BAAI/bge-m3` (Dense 1024-dim GPU embeddings) |
| **Audio ASR** | `faster-whisper-base` / `Nemotron 0.6B` | `faster-whisper-large-v3` (GPU concurrency: 1) |
| **Databases** | Local Docker: PostgreSQL 16 + Qdrant | Dedicated Cluster: PostgreSQL 16 + Qdrant |

### 6.2 Step-by-Step System Startup

#### 1. Start Docker Infrastructure
From the `sandbox/` directory:
```bash
docker compose up -d
```
Verify containers are healthy:
```bash
docker ps
# trinetra-postgres -> port 5436
# trinetra-qdrant   -> port 6333
```

#### 2. Launch Master Orchestrator Stack
Using conda environment `tri`:
```bash
conda activate tri
python launch_trinetra.py
```
This starts:
- News Aggregator Engine (`http://127.0.0.1:8000`)
- Osam ScrapeFleet GUI (`http://127.0.0.1:8080`)
- Master Command Center (`http://127.0.0.1:8500`)

#### 3. Launch Sandbox Backend & Cockpit
In terminal 1 (Backend):
```bash
conda activate tri
cd sandbox
python main.py
```

In terminal 2 (Frontend):
```bash
cd sandbox/frontend
npm run dev
```

Open `http://localhost:5173` in your browser. Default superuser credentials: `admin` / `admin123`.

---

## 7. Verification & Health Diagnostic Commands

Validate system health and integration bridges:

```bash
# 1. Verify Osam Bridge, Cookie Sync & PostgreSQL Live Vault
conda run -n tri python sandbox/scratch/test_osam_bridge.py

# 2. Run Master Orchestrator Unit Tests
conda run -n tri pytest SocialSherlock/master/tests/test_master.py

# 3. Run YouTube Fai Pipeline Unit Tests
conda run -n tri pytest SocialSherlock/fai/tests/

# 4. Run Bi-Temporal Knowledge Graph Tests
conda run -n tri pytest SocialSherlock/news_aggregator_agent/tests/test_bitemporal_graph.py -o pythonpath=SocialSherlock

# 5. Check Service Mesh Connectivity
curl http://127.0.0.1:8500/api/master/services
```

---
*Technical Documentation compiled for Trinetra / Social Sherlock. All schemas, formulas, and integration code paths verified against repository source code.*
