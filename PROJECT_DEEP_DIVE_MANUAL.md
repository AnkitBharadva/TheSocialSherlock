# TRINETRA // SOCIAL SHERLOCK
## Comprehensive Architecture, Deep Dive, Subsystem Reference & Connected Components Manual

---

## 1. Executive Summary & Core Mission

**Trinetra** (also known as **Social Sherlock**; Sanskrit: *त्रिनेत्र*, "The Third Eye") is a local-first, defense-grade Open Source Intelligence (OSINT), narrative verification, and predictive analysis platform. Designed originally for national-level competitions (including the **Smart India Hackathon / SIH 2026**) and operational law-enforcement/intelligence environments, the platform solves four core failure modes of conventional OSINT:

1. **Entity Hallucination & Drift**: Untrusted LLM extraction from open web search results often hallucinates relations or matches wrong personas. Trinetra anchors all discovery to multi-feed news ground truth, near-duplicate MinHash clustering, and bi-temporal knowledge graphs.
2. **Homonym Collisions & Imposter Accounts**: Social media is filled with parody, fan, and accidental namesakes. Trinetra employs an agentic disambiguation gatekeeper and a 16-connector OSINT handle resolution suite (incorporating official gazettes, Election Commission of India affidavits, PIB directories, Wikidata QIDs, and recursive web footer scraping).
3. **Coordinated Inauthentic Behavior (CIB) & Astroturfing**: Automated botnets and coordinated narrative brigades manufacture artificial consensus. Trinetra tracks time-series comment arrival velocity ($dC/dt$), text SimHash Hamming distances for copypasta detection, and engagement curves to flag inauthentic amplification spikes.
4. **Scraping Anti-Bot Defenses & API Deprecation**: Modern platforms (Instagram, X, Facebook, Reddit) strictly throttle or prohibit unauthenticated or API-based scraping. Trinetra deploys an authenticated multi-persona cookie pool (7 active human personas), Playwright stealth fingerprinting, and direct headless browser emulation without requiring paid commercial API keys.

---

## 2. High-Level Repository Architecture & Root Layout

The repository root at `E:\social_sherlock` unifies several specialized subsystems developed during the evolution of the platform:

```
E:\social_sherlock\
├── Cookies\                    # Physical Netscape session cookies across 7 personas
├── sandbox\                    # LangGraph OSINT Swarm, FastAPI Vault, Qdrant Vector Store, React UI
├── scrapper\                   # Standalone / Legacy Osam Scraper Engine
├── SocialSherlock\              # Core Trinetra Platform: Master Orchestrator, News Agent, Osam, fai
└── PROJECT_DEEP_DIVE_MANUAL.md # This comprehensive manual
```

### Complete Subsystem Directory Breakdown

| Directory / Package | Primary Technology | Core Functionality |
| :--- | :--- | :--- |
| **`SocialSherlock/master/`** | FastAPI, WebSockets, Python 3.10+ | Decoupled Master Command Center. Coordinates between the News Aggregator and Osam Scraper Fleet. Enforces the Operator Command Gate (analyst authorization before scraping). Serves `dashboard.html`. |
| **`SocialSherlock/news_aggregator_agent/`** | FastAPI, Trafilatura, MinHash LSH, spaCy, NetworkX, SQLite | Ground Truth & Knowledge Graph Engine. Discovers topics via RSS & NewsAPI, deduplicates stories, extracts entities with Coreference resolution, resolves verified social handles across 16 OSINT connectors, and builds a bi-temporal knowledge graph. |
| **`SocialSherlock/Osam/`** | Python AsyncIO, GraphQL, Requests, BeautifulSoup, FastAPI | Open Source Audience Monitoring (OSAM) ScrapeFleet. High-speed, multi-platform stealth scrapers for Instagram, Facebook, X (Twitter), Reddit, and Telegram. Supports stories, highlights, comment threads, replies, and media archival. |
| **`SocialSherlock/fai/`** | Click CLI, SQLite WAL, ThreadPool, yt-dlp, InnerTube | Production-grade YouTube data extraction pipeline. Scrapes videos, high-resolution audio, multi-tier transcripts, full nested comment trees, and native InnerTube Community tab posts and polls. |
| **`SocialSherlock/hf/`** | Transformers, Librosa, PyTorch | Multimodal speech recognition and audio intelligence models. Houses NVIDIA Nemotron-3.5-ASR (0.6B) optimized for Hindi audio intelligence extraction. |
| **`sandbox/app/`** | FastAPI, SQLAlchemy Async, LangGraph, Qdrant, Crawl4AI | Autonomous Agentic OSINT Swarm. Provides the Central Intelligence Vault (PostgreSQL 16), Qdrant Vector Store, SENTINEL Predictive RAG Engine, Agentic Disambiguation, and the Osam ScrapeFleet Bridge. |
| **`sandbox/frontend/`** | React 18, Vite, Cytoscape.js, Recharts, Lucide Icons | Tactical Analyst Cockpit. Features `InvestigationVaultView` (instant < 200ms dossier cache, live graphs, timeline scrubber, bot metrics) and `PostgresVaultExplorer` (direct database browser & deep scrape modal). |
| **`scrapper/Osam/`** | Python, Netscape Cookies | Previous release of Osam; actively integrated by `sandbox/app/scrapers/social/osam_bridge.py` and `cookie_sync.py`. |
| **`Cookies/`** | Netscape Cookies (`.txt`) | Central persona credential warehouse with 7 distinct human profiles across Instagram, X, Facebook, and Reddit. |

---

## 3. Connected Components: End-to-End System Integration

The Trinetra platform operates as a coordinated multi-service ecosystem. Below are the exact mechanisms and code paths through which all components communicate:

```mermaid
flowchart TD
    subgraph ClientLayer["Analyst Cockpit & Entrypoints"]
        UI["React 18 Dashboard (:5173 / :8000)"]
        MasterUI["Master Command Center (:8500/dashboard)"]
        CLI["Osam & Fai CLI Tools"]
    end

    subgraph OrchestrationLayer["Supervisors & Bridges"]
        Launch["launch_trinetra.py\n(Multi-Service Supervisor)"]
        MasterOrch["SocialSherlock/master/orchestrator.py\n(Mission Coordinator)"]
        OsamBridge["sandbox/app/scrapers/social/osam_bridge.py\n(Sandbox-to-Osam Bridge)"]
        CookieSync["sandbox/app/scrapers/social/cookie_sync.py\n(Persona Sync Engine)"]
    end

    subgraph ServiceLayer["Core Engines"]
        NewsAgent["news_aggregator_agent (:8000)\n(Ground Truth & Entity Linking)"]
        OsamFleet["Osam ScrapeFleet (:8080)\n(IG, FB, X, Reddit, Telegram)"]
        FaiEngine["fai Engine\n(YouTube Videos & Community)"]
        SentinelRAG["SENTINEL RAG & Swarm\n(LM Studio / Qwen 3.5 :1234)"]
    end

    subgraph StorageLayer["Central Intelligence Vault"]
        PG["PostgreSQL 16 Vault (:5436)\n(Investigations, Posts, Comments, Graph)"]
        Qdrant["Qdrant Vector DB (:6333)\n(Dense Embeddings: all-MiniLM-L6-v2)"]
        CookieDir["Cookies/ Persona Directory"]
        MediaDir["sandbox/output/media/ & Osam/data/"]
    end

    %% Wiring
    Launch -->|Spawns :8000| NewsAgent
    Launch -->|Spawns :8080| OsamFleet
    Launch -->|Spawns :8500| MasterOrch

    MasterUI -->|REST / WebSocket| MasterOrch
    MasterOrch -->|HTTP POST /api/ingest/topic| NewsAgent
    MasterOrch -->|Operator Gate -> HTTP POST /api/scrape| OsamFleet

    UI -->|REST /api/investigate| OsamBridge
    CookieDir -->|Auto-sync Netscape cookies| CookieSync
    CookieSync -->|Feeds fresh sessions| OsamBridge
    CookieSync -->|Feeds cookies/ folder| OsamFleet

    OsamBridge -->|Subprocess CLI Execution| OsamFleet
    OsamBridge -->|Direct ORM Ingestion| PG

    NewsAgent -->|MinHash Deduplicated Articles| PG
    SentinelRAG -->|Vector Indexing & Search| Qdrant
    SentinelRAG -->|Dossier Synthesis| PG

    OsamFleet -->|Downloads Photos, Videos, Audio| MediaDir
    FaiEngine -->|Extracts Transcripts & Video| MediaDir
```

### Connected Component Breakdown

#### 1. Sandbox Target Discovery $\longleftrightarrow$ Osam ScrapeFleet Bridge
* **File Location**: [sandbox/app/scrapers/social/osam_bridge.py](file:///E:/social_sherlock/sandbox/app/scrapers/social/osam_bridge.py)
* **Trigger Mechanism**: Triggered either automatically during `run_investigation_pipeline()` when target accounts are detected by the AI Query Matrix, or on-demand via the analyst UI endpoint `POST /api/investigate/osam-deep-scrape`.
* **Execution Workflow**:
  1. Calls `cookie_sync.py` to index all Netscape files in `Cookies/` and populate `scrapper/Osam/cookies/<platform>/`.
  2. Spawns an isolated subprocess executing `scrapper/Osam/main.py <platform> <target> -p <max_posts> -cm <max_comments> -o <scratch_dir>`.
  3. Enforces a default minimum threshold of **15 to 20 posts** per target account.
  4. Parses the generated output files (`posts.json`, `comments.csv`, `profile.json`).
  5. Directly maps and commits the records into PostgreSQL ORM models: `SocialPost`, `PostComment`, and `EngagementHistory`.
  6. Automatically purges the temporary scratch folder while preserving media in `sandbox/output/media/`.

#### 2. Persona Cookie Synchronization Engine
* **File Location**: [sandbox/app/scrapers/social/cookie_sync.py](file:///E:/social_sherlock/sandbox/app/scrapers/social/cookie_sync.py)
* **Function**: Scans all 7 persona folders in `E:\social_sherlock\Cookies` (`Aamanankit`, `Chaaman`, `Jaaman`, `Khaaman`, `Maagan`, `Raajshi`, `Raaman`).
* **Platform Matching**: Detects platform targets using both filename patterns (`_ig.txt`, `_x.txt`, `_red.txt`, `_fb.txt`) and file content heuristics (`instagram.com`, `auth_token`, `c_user`, `reddit.com`).
* **Routing Destination**: Automatically mirrors active session cookies to both `scrapper/Osam/cookies/<platform>/` and `sandbox/cookies/<platform>/`.

#### 3. Master Orchestrator $\longleftrightarrow$ News Agent $\longleftrightarrow$ Osam Fleet
* **Supervisor**: [SocialSherlock/launch_trinetra.py](file:///E:/social_sherlock/SocialSherlock/launch_trinetra.py)
* **Master Engine**: [SocialSherlock/master/orchestrator.py](file:///E:/social_sherlock/SocialSherlock/master/orchestrator.py)
* **Clients**: [client_news.py](file:///E:/social_sherlock/SocialSherlock/master/client_news.py) and [client_osam.py](file:///E:/social_sherlock/SocialSherlock/master/client_osam.py)
* **The Operator Command Gate Workflow**:
  1. Analyst inputs an investigation topic in the Master Command Center (`http://127.0.0.1:8500`).
  2. Master calls `news_client.discover_topic()` on the News Aggregator (`:8000`).
  3. The News Aggregator extracts articles, clusters stories, identifies named entities, and queries its 16 OSINT connectors to discover handles on X, Instagram, Facebook, and Telegram.
  4. Discovered candidate accounts are staged in an auditable JSON document: `SocialSherlock/master/manifests/{mission_id}.json`.
  5. The mission enters the **`STAGED_FOR_REVIEW`** state.
  6. **Mandatory Human Gate**: Downstream scraping is halted until an intelligence operator reviews candidate profiles, toggles `authorized_to_scrape`, and sets scrape parameters (max posts, max comments, media download).
  7. Upon operator submission (`POST /api/master/missions/{id}/authorize` $\to$ `/execute`), the Master dispatches parallel scraping tasks to the Osam ScrapeFleet (`:8080`) and streams live progress over WebSockets (`/ws/master/mission/{id}`).

#### 4. Ground Truth Anchoring $\longleftrightarrow$ Agentic Disambiguation
* **File Location**: [sandbox/app/services/disambiguator.py](file:///E:/social_sherlock/sandbox/app/services/disambiguator.py)
* **Function**: Solves the homonym and imposter problem when searching social chatter.
* **Mechanism**:
  - News articles collected from Google News / RSS provide a factual baseline vocabulary (e.g. key dates, locations, co-occurring names).
  - Candidate social posts are cross-referenced against this anchor set.
  - A contextual relevance confidence score ($0.0$ to $1.0$) is computed.
  - Irrelevant noise keywords (e.g., "baking", "pastry", "wedding photographer", "high school basketball") automatically quarantine accidental civilian namesakes.
  - Verified target posts bypass quarantine with status `OFFICIAL_TARGET_POST` and confidence `1.0`.
  - Confirmed posts are scanned for secondary pivot leads (telephones, Telegram channels, crypto wallets, secondary `@handles`).

---

## 4. In-Depth Subsystem Technical Specifications

### 4.1 Ground Truth & News Aggregator Engine (`SocialSherlock/news_aggregator_agent`)

The Ground Truth Engine is designed to establish an unimpeachable factual foundation before any social scraping begins.

#### Ingestion & Extraction Pipeline
1. **Multi-Feed Fetching**:
   - RSS Fetcher (`rss_fetcher.py`): Ingests Google News RSS feeds, regional Indian outlets (India Today, NDTV, PIB, The Hindu), and international syndicates.
   - NewsAPI Fetcher (`newsapi_fetcher.py`): Queries global news APIs.
2. **Full-Text Content Extraction (`fulltext_extractor.py`)**:
   - Uses `trafilatura` to extract clean, boilerplate-free body text, publication timestamps, and author bylines, outperforming standard newspaper3k or raw BeautifulSoup extraction.
3. **Temporal Normalization (`temporal_normalizer.py`)**:
   - Converts relative journalistic expressions ("yesterday", "last Friday", "three hours ago") into deterministic ISO 8601 UTC timestamps anchored to the article publish date.
4. **Near-Duplicate Story Clustering (`deduplication/story_clusterer.py`)**:
   - Generates 128-permutation MinHash signatures for every article.
   - Locality Sensitive Hashing (LSH) checks Jaccard similarity ($\ge 0.85$).
   - Duplicate wire stories (e.g. PTI or Reuters syndicated across 50 newspapers) are folded into a single canonical `StoryCluster`, incrementing citation weight without redundant downstream processing.

#### Named Entity Recognition & Coreference Resolution (`ner_coref/`)
- **Coreference Resolution First (`coref_resolver.py`)**: Uses `FastCoref` / SpanBERT to resolve pronouns ("he", "she", "the minister", "the accused") back to the canonical entity mention before NER runs.
- **Two-Tier Hybrid NER (`hybrid_pipeline.py`)**:
  - *Fast Tier* (`fast_ner.py`): High-speed token-level spaCy / RoBERTa model extracting standard `PERSON`, `ORG`, `GPE`, `LOC` entities.
  - *Specialized Tier* (`specialized_ner.py`): Custom entity extractor capturing operational entities: `LEGISLATION_BILL`, `PROTEST_EVENT`, `LEGAL_CASE`, `REGULATORY_EVENT`.

#### Multi-Stage Entity Linking (`entity_linking/`)
- **Stage 1 (Candidate Generation)**: BM25 lexical search and dense semantic vector retrieval over canonical knowledge base entities.
- **Stage 2 (Cross-Encoder Reranking)**: Contextual reranking scoring overlap between article context and candidate entity bio, combined with graph-neighborhood prior probability.
- **NIL Detector (`nil_detector.py`)**: If candidate confidence falls below threshold, tags the entity as `NIL` (new entity) and assigns a deterministic URI: `entity://person/{canonical_slug}`.

#### 16-Connector OSINT Handle Resolution Suite (`osint_resolution/`)
When an entity is identified, Trinetra resolves their real social footprint without guesswork:

| Connector | Source / Method | Primary Target |
| :--- | :--- | :--- |
| `wikidata_connector.py` | Wikidata SPARQL Endpoint | Official P2002 (X), P2003 (IG), P4264 (LinkedIn) properties |
| `eci_affidavit_connector.py` | Election Commission of India | Official candidate affidavits & verified disclosures |
| `pib_directory_connector.py` | Press Information Bureau | Indian government ministry spokespersons & official IDs |
| `website_footer_parser.py` | Headless Web Scraper | Scrapes official domain footers for verified `rel="me"` links |
| `dork_generator.py` | Google Advanced Dorks | Automated site-specific dork queries across platforms |
| `deterministic_verifier.py` | HTTP HEAD & Meta tags | Validates that target URLs exist and contain schema.org data |
| `probabilistic_scorer.py` | Composite Weighted Model | Scores candidate handles: Bio (35%), Handle (20%), Network (25%), Topic (20%) |
| `loopback_verifier.py` | Bidirectional Cross-Check | Verifies that discovered social accounts link back to official domains |
| `gmb_connector.py` | Google My Business / Panels | Public entity verification badges and associated accounts |
| `kg_search_connector.py` | Google Knowledge Graph API | Machine ID verification |
| `social_searcher_connector.py`| Social search aggregators | Rapid multi-network search discovery |
| `telegram_about_parser.py` | Telegram Web Preview | Extracts handles and contact info from channel bio / about |
| `whatsapp_number_matcher.py`| Phone Number Matching | Matches verified phone numbers to `wa.me` links |
| `transliteration_normalizer.py`| Indic Transliteration | Normalizes Hindi / regional script names to Latin handles |
| `wayback_history_tracker.py`| Wayback Machine / Archive.org| Tracks historical handles and deleted bios |
| `email_finder.py` | Regex & Dork Matching | Extracts public investigative or organizational emails |

#### Bi-Temporal Knowledge Graph (`graph/bitemporal_graph.py`)
- Distinguishes **Valid Time** (when an event occurred in reality) from **Transaction Time** (when the fact was recorded in Trinetra).
- Prevents retroactive distortion of intelligence timelines and supports full chronological reconstruction of information operations.
- Exporters (`exporter.py`): Cytoscape.js JSON, GraphML, D3.js, and Gephi formats.

---

### 4.2 Osam ScrapeFleet Engine (`SocialSherlock/Osam` & `scrapper/Osam`)

The Open Source Audience Monitoring (OSAM) engine provides deep social data harvesting. It runs completely headless without requiring official platform developer API keys.

#### Platform Scraper Implementations (`scrapers/`)
1. **Instagram (`instagram.py`)**:
   - Emulates Instagram Web and Mobile REST/GraphQL endpoints (`/api/v1/users/web_profile_info/`, `/graphql/query`).
   - Uses `sessionid`, `csrftoken`, and `x-ig-app-id: 936619743392459`.
   - Collects: Full bio, follower counts, verified status, profile photos, grid posts, carousels, video reels, full comment trees, threaded replies, stories, and highlights.
2. **X / Twitter (`x.py`)**:
   - Queries Twitter Web GraphQL endpoints using public web client bearer tokens and `auth_token` + `ct0` session cookies.
   - Collects: User profile, timeline tweets, retweets, quote tweets, embedded media, and reply threads.
3. **Facebook (`facebook.py`)**:
   - Emulates mobile/touch endpoints using `c_user` and `xs` cookies.
   - Collects: Public posts, reactions count, comment hierarchies, timestamps, and image links.
4. **Reddit (`reddit.py`)**:
   - Utilizes clean RSS/Atom endpoints (`.rss`) to completely bypass JSON anti-bot 403 Forbidden walls.
   - Collects: Submissions, self-text, author karma, upvote ratios, nested comment trees, and user post histories.
5. **Telegram (`telegram.py`)**:
   - Scrapes public web channels via `t.me/s/<channel>` without requiring a phone login session.
   - Collects: Message text, view counts, forward counts, attached photos, documents, and timestamps.

#### Scraper Infrastructure (`utils/`)
- **Global Cookie Pool (`cookie_pool.py`)**: Maintains a lease router for session cookies. If an account encounters rate limits (HTTP 429), it automatically cools down the lease (`COOKIE_COOLDOWN_SEC = 300`) and rotates to the next available persona.
- **Target Registry (`target_registry.py`)**: Supports automated periodic monitoring of key targets with customizable intervals (`30m`, `2h`, `1d`).
- **Media Archival (`media.py`)**: Asynchronously downloads profile photos, banners, post images, videos, GIFs, and comment attachments into structured local directories.

---

### 4.3 Central Intelligence Vault & Microservices (`sandbox/`)

The `sandbox/` environment provides an enterprise-grade async microservices architecture backed by PostgreSQL 16 and Qdrant.

#### PostgreSQL 16 Schema Architecture (`app/db/models_vault.py`)

```mermaid
erDiagram
    INVESTIGATIONS ||--o{ NEWS_ARTICLES : contains
    INVESTIGATIONS ||--o{ SOCIAL_POSTS : contains
    INVESTIGATIONS ||--o{ KNOWLEDGE_NODES : contains
    INVESTIGATIONS ||--o{ KNOWLEDGE_EDGES : contains
    SOCIAL_POSTS ||--o{ POST_COMMENTS : receives
    SOCIAL_POSTS ||--o{ ENGAGEMENT_HISTORY : tracks

    INVESTIGATIONS {
        uuid id PK
        string raw_query
        string normalized_query
        string status "PENDING|DISCOVERING|SCRAPING|ANALYZING|COMPLETED|FAILED"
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
        string platform "x|reddit|telegram|instagram|facebook|youtube"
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
        string category "threat|person|organization|location|article|social_post"
        json extra_data
        int degree
    }

    KNOWLEDGE_EDGES {
        uuid id PK
        uuid investigation_id FK
        string source_node_id
        string target_node_id
        string relation "POSTED_BY|MENTIONS|AFFILIATED_WITH"
        float weight
    }
```

#### Smart Investigation Cache (`app/services/cache_manager.py`)
- **Query Normalization**: Strips 60+ noise/stop words (`the`, `news`, `latest`, `about`, `update`), removes punctuation, lowercases, and sorts tokens alphabetically.
- **Cache Hit**: If a query matches an existing completed investigation within the 24-hour TTL window (`CACHE_TTL_HOURS = 24`), the entire dossier (brief, graph, posts, comments, temporal metrics) is retrieved from PostgreSQL in **< 200 milliseconds**.
- **Cache Bypass**: Analysts can toggle `"Force Rescan"` in the UI to trigger a fresh multi-feed harvest.

#### Analytical Engines (`app/services/analysis/`)
1. **Comment & Sentiment Analyzer (`comment_analyzer.py`)**:
   - Scores sentiment from $-1.0$ (hostile/negative) to $+1.0$ (positive).
   - Evaluates toxicity indices ($0.0$ to $1.0$).
   - Flags suspected bot accounts based on comment velocity, username entropy, and repetitive text.
2. **Temporal Velocity Analyzer (`temporal_analyzer.py`)**:
   - Calculates comment arrival rate ($dC/dt$) over time.
   - Detects abnormal coordination spikes that signal automated brigading or inorganic narrative pushes.
3. **Topic Clusterer (`topic_clusterer.py`)**:
   - Groups multi-platform discussions into thematic narrative clusters.
4. **Knowledge Graph Builder (`graph_builder.py`)**:
   - Synthesizes nodes and directed edges linking authors, posts, referenced entities, and organizations into Cytoscape format.
5. **SENTINEL Adaptive RAG Engine (`rag_engine.py`)**:
   - Formulates agency-grade intelligence briefs categorized automatically into:
     - **Defense & Security Intelligence** (Threat Level, Target Disambiguation, Information Warfare, Actionable Directives).
     - **Digital Trend & Creator Intelligence** (Virality Trajectory, Influencer Seeds, Astroturfing Audit).

#### LangGraph Cyclic Swarm Workflow (`app/graph/workflow.py`)
The pipeline runs an autonomous multi-agent state machine:
1. `scout`: Maps the digital terrain and discovers seed URLs.
2. `sniper`: Evaluates target URLs and filters domain restrictions.
3. `dispatcher`: Deploys parallel worker agents.
4. `crawl`: Executes stealth Playwright / Crawl4AI scraping.
5. `classify`: Identifies content types (HTML, image, video).
6. `parse_html` / `parse_ocr` / `parse_video`: Dedicated extractors (EasyOCR, Whisper, Trafilatura).
7. `normalize`: Standardizes metadata and timestamps.
8. `store`: Commits data to PostgreSQL.
9. `vectorize`: Chunks text, computes embeddings (`all-MiniLM-L6-v2`), and indexes into Qdrant.
10. `continue_spidering_edge`: Decides whether to recurse deeper or terminate (`END`).

---

### 4.4 YouTube Extraction Pipeline (`SocialSherlock/fai`)

**Fai** is an atomic, production-grade YouTube intelligence extractor:

- **Producer-Consumer Architecture**:
  - `Producer`: Expands channels and playlists, claims URLs, and enqueues tasks into `manifest.db`.
  - `Consumer Pool`: ThreadPool workers claiming tasks via SQLite with **WAL mode** and **`BEGIN IMMEDIATE`** atomic locking.
- **Native InnerTube Community Extractor**:
  - Directly paginates through YouTube's internal InnerTube API using recursive continuation tokens.
  - Extracts 100% of a channel's Community Tab history: polls with vote counts and percentage splits, text announcements, full-resolution image assets, and nested comment threads (`commentEntityPayload`).
- **3-Tier Caption Extractor**:
  - Native yt-dlp captions $\to$ Direct HTTP fallback $\to$ Auto-generated captions.

---

### 4.5 Audio Intelligence & Speech Recognition (`SocialSherlock/hf`)

- **Model**: `nvidia/nemotron-3.5-asr-streaming-0.6b`.
- **Purpose**: Speech-to-text transcription of intercepted audio, WhatsApp voice notes, and YouTube/video audio streams.
- **Language Optimization**: Configured specifically for Hindi audio processing (`language="hindi"`), featuring automatic 15-second audio slicing (`chunk_length_s=15`) to handle long audio files with minimal VRAM overhead.

---

### 4.6 Authenticated Persona Cookie Fleet (`Cookies/`)

Trinetra maintains 7 persistent personas to evade platform rate limits:

| Persona Name | Instagram | X (Twitter) | Reddit | Facebook |
| :--- | :---: | :---: | :---: | :---: |
| **Aamanankit** | `aaman_ig.txt` | `aaman_x.txt` | `aaman_red.txt` | — |
| **Chaaman** | — | `chaaman_x.txt` | `chaaman_red.txt` | — |
| **Jaaman** | `jaaman_ig.txt` | `jaaman_x.txt` | `jaaman_red.txt` | `jaaman_fb.txt` |
| **Khaaman** | `khaman_ig.txt`| `khaman_x.txt` | `khaman_red.txt` | — |
| **Maagan** | `magan_ig.txt` | `magan_x.txt` | `magan_red.txt` | `magan_fb.txt` |
| **Raajshi** | — | — | `rajj_red.txt` | `rajj_fb.txt` |
| **Raaman** | `Raaman_ig.txt`| — | `Raaman_red.txt`| — |

---

## 5. User Interface & Operator Cockpits

### 5.1 Investigation Vault View (`sandbox/frontend/src/components/InvestigationVaultView.jsx`)
The main analyst cockpit incorporates:
- **HUD Metric Cards**: Total News Count, Social Discussions, Deep Dorks & Docs, Thematic Topics, and Threat/Bot Risk Percentage.
- **Cockpit Tab Deck**:
  1. `Executive Brief`: The generated SENTINEL intelligence report.
  2. `Topic Clusters`: Narrative clusters identified across news and social media.
  3. `Dorks & Artifacts`: Discovered PDF reports, government filings, and deep search operators.
  4. `Timeline & Velocity`: Interactive Recharts timeline showing comment volume spikes and bot surges.
  5. `Knowledge Graph`: Full Cytoscape.js interactive network showing connected entities.
  6. `News Wire`: Deduplicated articles with domain credibility and quotes.
  7. `Social Feed`: Multi-platform discussion cards with sentiment badges, toxicity ratings, and expandable comment trees.

### 5.2 PostgreSQL Vault Explorer (`PostgresVaultExplorer.jsx`)
- Direct window into the PostgreSQL 16 database (port 5436).
- Table tabs: `investigations`, `news_articles`, `social_posts`, `post_comments`, `engagement_history`.
- Interactive Modal: **"Deep Scrape with Osam"** allowing custom post count thresholds (15-500) and year/month date filtering for targeted forensic data retrieval.

### 5.3 Master Command Center (`SocialSherlock/master/dashboard.html`)
- Unified interface for the decoupled Master Orchestrator (port 8500).
- Visualizes the 3-stage mission pipeline: Discovery $\to$ Staging Manifest $\to$ Operator Authorization $\to$ Scrape Fleet Execution.

---

## 6. Hardware Deployment Profiles & Operations

### Dual-Profile Runtime Matrix

| Subsystem | Profile A: Development / Laptop Mode | Profile B: Defense Workstation Mode |
| :--- | :--- | :--- |
| **Target Hardware** | Laptop (4GB VRAM GPU) | Workstation (48GB VRAM GPU / Dual RTX) |
| **Local LLM** | `Qwen 3.5 9B` / `Qwen 2.5 3B` via LM Studio (`:1234`) | `Qwen 2.5 32B-Instruct` (AWQ/exl2) via vLLM (`:1234`) |
| **Embedding Engine** | `all-MiniLM-L6-v2` (384-dim, FastEmbed CPU/GPU) | `BAAI/bge-m3` (1024-dim dense embeddings) |
| **Speech ASR** | `faster-whisper-base` / `Nemotron 0.6B` | `faster-whisper-large-v3` (GPU) |
| **Vector Database** | Qdrant Docker (`http://localhost:6333`) | Qdrant Cluster (`http://localhost:6333`) |
| **Relational Database**| PostgreSQL 16 Docker (`localhost:5436`) | Distributed PostgreSQL 16 with pgvector |
| **Network Egress** | Cloudflare WARP / Local Host | Cloudflare WARP with residential egress proxies |

---

## 7. Service Port & Endpoint Directory

| Service Name | Port | Base URL | Key Endpoints |
| :--- | :---: | :--- | :--- |
| **News Aggregator Agent** | `8000` | `http://127.0.0.1:8000` | `POST /api/ingest/topic`<br>`POST /api/ingest/feed`<br>`POST /api/deepdive/cluster`<br>`GET /api/entities`<br>`GET /api/handles`<br>`GET /api/entities/{id}/dossier` |
| **Osam ScrapeFleet GUI** | `8080` | `http://127.0.0.1:8080` | `POST /api/scrape`<br>`GET /api/jobs`<br>`GET /api/jobs/{id}`<br>`POST /api/jobs/{id}/stop`<br>`GET /api/targets`<br>`WS /ws/jobs` |
| **Trinetra Master Command**| `8500` | `http://127.0.0.1:8500` | `GET /`<br>`GET /dashboard`<br>`POST /api/master/discover`<br>`GET /api/master/missions`<br>`POST /api/master/missions/{id}/authorize`<br>`POST /api/master/missions/{id}/execute`<br>`WS /ws/master/mission/{id}` |
| **Sandbox OSINT API** | `8000` | `http://127.0.0.1:8000` | `POST /api/investigate`<br>`GET /api/investigate/{id}`<br>`POST /api/investigate/osam-deep-scrape`<br>`POST /api/chat`<br>`GET /health` |
| **PostgreSQL 16 Vault** | `5436` | `postgresql://localhost:5436` | Database: `trinetra_db`<br>User: `trinetra`<br>Password: `trinetra_secret` |
| **Qdrant Vector DB** | `6333` | `http://localhost:6333` | Collection: `trinetra_intel`<br>gRPC: `6334` |
| **LM Studio Local LLM** | `1234` | `http://127.0.0.1:1234/v1` | Model: `qwen/qwen3.5-9b` |

---

## 8. Verification & Health Diagnostic Scripts

The repository includes dedicated verification and test suites to validate connectivity across all connected components:

1. **Osam Bridge & PostgreSQL Persistence Test**:
   - `python sandbox/scratch/test_osam_bridge.py`
   - Validates cookie synchronization, Osam CookiePool discovery, PostgreSQL table counts (`investigations`, `social_posts`, `post_comments`), and handle cleaning logic.
2. **Deep Scrape REST Endpoint Verification**:
   - `python sandbox/scratch/test_api_endpoint.py`
   - Tests `POST /api/investigate/osam-deep-scrape` with year and month filters.
3. **Master Orchestrator Unit Tests**:
   - `pytest SocialSherlock/master/tests/test_master.py`
   - Tests mission creation, handle staging, parameter overrides, and operator authorization workflows.
4. **News Aggregator Stress & Audit Test**:
   - `python SocialSherlock/news_aggregator_agent/tests/audit_stress_test.py`
   - Evaluates full-text extraction, MinHash cluster stability, and bi-temporal graph consistency under load.
5. **Instagram Session Cookie Diagnostic**:
   - `python SocialSherlock/Osam/scratch/check_ig_cookies.py`
   - Validates validity and remaining TTL of Instagram Netscape cookie sessions.

---
*Document compiled for the Social Sherlock / Trinetra Project. All modules, models, schemas, and connection flows verified against repository source code.*
