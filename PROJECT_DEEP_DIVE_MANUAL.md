# SOCIAL SHERLOCK // CYBER OSINT & SOCIAL INTELLIGENCE PLATFORM
## Operational Systems Manual, Subsystems Architecture & Deep-Dive Reference

```
Document Version : 3.5.0-ENTERPRISE
System Codename  : SOCIAL SHERLOCK (formerly TRINETRA)
Classification   : Tactical OSINT, Law Enforcement & Defense Analytical Grade
Database Vault   : PostgreSQL 16 (:5436) -> trinetra_db
Vector Store     : Qdrant (:6333) -> trinetra_intel
Graph Database   : FalkorDB (:6379) -> social_sherlock
Scrape Fleet     : Osam Engine (:8080) + 7 Persona Cookie Leases
API Gateway      : FastAPI (:8000)
Analyst Console  : React 18 + Vite (:5173)
Last Verified    : September 2026
```

---

## 1. Executive Summary & Core Mission

**Social Sherlock** is a local-first, defense-grade Open Source Intelligence (OSINT), narrative verification, and predictive trajectory analysis platform. Originally engineered to resolve the structural vulnerabilities of open-web surveillance tools, the platform eliminates five critical failure modes:

1. **Entity Hallucination & Semantic Drift**: Untrusted LLM extraction from open-web search results often hallucinates relations or matches wrong personas. Social Sherlock anchors discovery to multi-feed news wires, MinHash near-duplicate clustering, and bi-temporal knowledge graphs.
2. **Homonym Collisions & Imposter Accounts**: Social media is filled with parody, fan, and accidental namesakes. Social Sherlock employs an automated disambiguation gatekeeper cross-referencing candidate accounts against factual news entities.
3. **Coordinated Inauthentic Behavior (CIB) & Astroturfing**: Automated botnets and coordinated narrative brigades manufacture artificial consensus. Social Sherlock implements **Organic Credibility Weighting ($W_i$)**, **MD5 Copypasta Clustering**, and the **Astroturf Divergence Index** to mathematically filter out bot brigading.
4. **Scraping Anti-Bot Defenses & API Deprecation**: Modern platforms (Instagram, X, Facebook, Reddit, Telegram) strictly throttle or prohibit unauthenticated or API-based scraping. Social Sherlock deploys an authenticated multi-persona cookie pool (7 active human personas), Playwright stealth fingerprinting, and direct headless browser emulation without requiring paid commercial API keys.
5. **Static Snapshot Limitations (Lack of Temporal Forecasting)**: Standard dashboards display static engagement bars without understanding velocity or origin. Social Sherlock implements **Mathematical Inflection Changepoint Detection**, a **Cross-Platform Propagation Latency Matrix ($\Delta T$)**, and **Exponential Half-Life Decay Modeling ($t_{1/2}$)** to predict whether an emerging crisis is accelerating or dying out.

---

## 2. Master System Architecture Diagram

```mermaid
flowchart TD
    subgraph UI["Presentation Layer (Vite 6 + React 18 SPA :5173)"]
        Dashboard["CyberCommandDashboard\n(/dashboard)"]
        VaultView["InvestigationVaultView\n(/investigate)"]
        TrendRadar["RealTimeTrendRadar\n(/trends)"]
        VaultExplorer["PostgresVaultExplorer\n(/vault)"]
        FleetUI["FleetStudio & CookiePool\n(/fleet)"]
        CytoGraph["CytoscapeGraph Visualizer"]
        EmotionChart["EmotionTimelineChart (Recharts)"]
        DemoChart["DemographicsView"]
    end

    subgraph API["Backend Intelligence Orchestration (FastAPI :8000)"]
        Router["FastAPI Application Router (main.py)"]
        InvestigateSvc["Investigation Service (investigate.py)"]
        TrendsSvc["Semantic Trend Engine (semantic_trend_engine.py)"]
        AnalyticsSvc["Analytics Pipeline (analytics_routes.py)"]
        FleetProxySvc["Fleet Proxy & WebSocket Relays (fleet_proxy.py)"]
        CacheMgr["Investigation Cache & Self-Healing Manager (cache_manager.py)"]
        Disambiguator["Agentic Disambiguator & Lead Pivoter (disambiguator.py)"]
        RAGEngine["Sentinel Brief Synthesizer (rag_engine.py)"]
        Scheduler["APSchedule Daemon (scheduler.py)"]
    end

    subgraph Scraping["Adversarial Harvesting & Slicing Plane"]
        FastScraper["Rapid Wire & Social Engine\n- Google News RSS\n- Reddit Public JSON\n- DuckDuckGo Fast Dorking"]
        Method1Slicer["Temporal Window Slicer (temporal_slicer.py)\n- 13 Weekly Partitions (30-180 Days)\n- Date-Bounded Native Operators\n- Throttled Concurrency"]
        OsamFleet["Osam ScrapeFleet (:8080)\n- Playwright Headless Browser Pool\n- Cookie Pool & Session Leases\n- Full Nested Comment Trees\n- Media Asset Downloader"]
    end

    subgraph Cognitive["Cognitive Analysis & NLP Microservices"]
        EmotionEng["Emotion Engine\n(Sarcasm, Fear, Excitement, Hostility)"]
        DemoProfiler["Demographic Profiler\n(Age, Geo, Lang, Interests, k-Anonymity)"]
        TemporalAnlz["Temporal Dynamics Analyzer\n(Velocity dN/dt, Peak, Doubling Time)"]
        GraphBld["Knowledge Graph Builder\n(Entity Co-occurrence & Relationships)"]
        TopicClust["Topic Clusterer & MinHash\n(Thematic Grouping & Deduplication)"]
        BotAudit["Bot & Astroturfing Detector\n(Copypasta & Toxicity Scoring)"]
        Embedder["SentenceTransformer\n(all-MiniLM-L6-v2 384-dim)"]
    end

    subgraph Storage["Central Intelligence Persistence Plane"]
        Postgres[("PostgreSQL 16 Vault (:5436)\n- investigations\n- social_posts\n- post_comments\n- news_articles\n- demographic_profiles")]
        FalkorDB[("FalkorDB Property Graph (:6379)\n- User, Post, Topic Nodes\n- PageRank & Link Analysis")]
        Qdrant[("Qdrant Vector DB (:6333)\n- 384-dim Dense Embeddings\n- Semantic Similarity Search")]
        LocalLLM[("Inference Engine (:1234)\n- Local LLM Qwen 3.5 / vLLM\n- High-Speed Cloud LPU")]
    end

    Dashboard --> Router
    VaultView --> Router
    TrendRadar --> Router
    VaultExplorer --> Router
    FleetUI --> Router
    VaultView --> CytoGraph
    VaultView --> EmotionChart
    VaultView --> DemoChart

    Router --> InvestigateSvc
    Router --> TrendsSvc
    Router --> AnalyticsSvc
    Router --> FleetProxySvc
    Router --> CacheMgr

    InvestigateSvc --> CacheMgr
    InvestigateSvc --> FastScraper
    InvestigateSvc --> Method1Slicer
    InvestigateSvc --> OsamFleet
    FleetProxySvc <-->|HTTP & WebSockets| OsamFleet

    FastScraper --> Disambiguator
    Method1Slicer --> Disambiguator
    OsamFleet --> Disambiguator

    Disambiguator --> EmotionEng
    Disambiguator --> DemoProfiler
    Disambiguator --> TemporalAnlz
    Disambiguator --> GraphBld
    Disambiguator --> TopicClust
    Disambiguator --> BotAudit
    Disambiguator --> RAGEngine

    TrendsSvc --> Embedder
    TrendsSvc --> TopicClust
    TrendsSvc --> TemporalAnlz

    InvestigateSvc --> Postgres
    InvestigateSvc --> FalkorDB
    InvestigateSvc --> Qdrant
    CacheMgr --> Postgres
    RAGEngine --> LocalLLM
```

---

## 3. Subsystem Deep-Dive & Component Workflows

### 3.1 Investigation Execution Pipeline (`sandbox/app/services/investigate.py`)

When an intelligence mission is initiated via `POST /api/investigate/`:
1. **Query Normalization & Cache Check**:
   - `cache_manager.py` cleans the input query by stripping stop words and lowercasing tokens.
   - If a matching completed investigation exists within the 24-hour TTL window, the dossier is returned in **< 200 milliseconds**.
   - If cache is bypassed or misses, a new `Investigation` record is created with status `STARTED`.
2. **Tri-Mode Collection Plane**:
   - **`fast` (Rapid Intel)**: Instant RSS news wire, Google search, and Reddit JSON endpoints (~6–10s).
   - **`osam` (Osam Fleet Forensic)**: Deep browser automation via Playwright, nested comment expansion, and media asset downloading (~45–75s).
   - **`historical` (Method 1 90D Slicer)**: Autonomous 13-week temporal window partitioning across news wire and social archives (~60–90s).

```mermaid
sequenceDiagram
    autonumber
    actor Operator as Intelligence Operator
    participant UI as InvestigationVaultView (Cockpit UI)
    participant API as FastAPI Backend (:8000)
    participant Cache as CacheManager (PostgreSQL)
    participant Slicer as Temporal Slicer (Method 1)
    participant Fleet as Osam Playwright Fleet (:8080)
    participant Disambig as Agentic Disambiguator
    participant Analytics as Cognitive Analytics Pipeline
    participant DB as PostgreSQL 16 Vault (:5436)

    Operator->>UI: Enter Target Query & Select Engine (Rapid / Osam / 90D Slicer)
    UI->>API: POST /api/investigate/ {query, engine, historical_days, force_refresh}
    API->>Cache: Check Cached Dossier (TTL = 24h)
    
    alt Cache HIT and not force_refresh
        Cache-->>API: Return Vaulted Investigation Record (< 200ms)
        API-->>UI: Instant Dossier Response {cache_hit: true, dossier}
    else Cache MISS or force_refresh = true
        API->>DB: Create Investigation Record (Status: STARTED)
        API-->>UI: Return Dispatched Response {investigation_id, status: STARTED}
        
        par Background Collection Pipeline
            opt Engine == "fast" (Rapid Intel)
                API->>API: Query Google News RSS & Reddit APIs concurrently (~6-10s)
            end
            opt Engine == "osam" (Osam Fleet Forensic)
                API->>Fleet: Deploy Playwright Browser Pool with Cookie Leases (~45-75s)
                Fleet-->>API: Return High-Fidelity Posts, Comments & Media Paths
            end
            opt Engine == "historical" (Method 1 90D Slicer)
                API->>Slicer: Partition 90 Days into 13 Discrete Weekly Windows
                Slicer->>Slicer: Dispatch Date-Bounded Archive Queries with Concurrency Throttling
                Slicer-->>API: Return Unified Deduplicated Historical Corpus
            end
        end

        API->>Disambig: Entity Disambiguation & Cross-Source Deduplication
        API->>Analytics: Run Emotion Timeline, Demographics, Velocity & Graph Builder
        API->>Analytics: Synthesize Sentinel Brief via Inference Engine
        API->>DB: Vault Complete Dossier & Update Status to COMPLETED
        
        loop Polling Progress
            UI->>API: GET /api/investigate/{id}
            API-->>UI: Status Update (SCRAPING -> ANALYZING -> COMPLETED)
        end
        UI->>Operator: Render Dossier, Cytoscape Graph, Emotion & Velocity Curves
    end
```

---

### 3.2 Method 1: Temporal Window Partitioning & Historical Slicer (`temporal_slicer.py`)

Standard scraping mechanisms fail on historical multi-month trends due to browser memory exhaustion, infinite scroll crashes, and RSS 25-item pagination cutoffs. Method 1 solves this by multiplexing discrete, date-bounded weekly query micro-windows:

```mermaid
flowchart TD
    Start["Target Query + Horizon Days (e.g. 90 Days)"] --> Slices["generate_slices(days, slice_days=7)\nComputes 13 Discrete Weekly Partitions\n[T_start, T_end] in ISO 8601 & Epoch"]
    
    Slices --> Semaphore["Concurrency Gate\nasyncio.Semaphore(3) + Stealth Pacing Delay"]
    
    subgraph Partitions["Concurrent Slice Harvesting Tasks"]
        S1["Slice-01 (Week 1)"]
        S2["Slice-02 (Week 2)"]
        Dots["..."]
        S13["Slice-13 (Week 13)"]
    end
    
    Semaphore --> Partitions
    
    Partitions --> NewsHarvest["harvest_slice_news()\nQuery: '{target}' after:YYYY-MM-DD before:YYYY-MM-DD"]
    Partitions --> RedditHarvest["harvest_slice_reddit()\nQuery: '{target}' timestamp:E_start..E_end"]
    Partitions --> SocialHarvest["harvest_slice_social()\nDate-bounded X & Forum Archive Fallback"]
    
    NewsHarvest --> Merge["Corpus Aggregator & Deduplicator\nUnique canonical URL & (platform, post_id)"]
    RedditHarvest --> Merge
    SocialHarvest --> Merge
    
    Merge --> Telemetry["Inject Slicer Telemetry:\n- days_covered: 90\n- total_slices: 13\n- slice_interval_days: 7\n- earliest_date -> latest_date"]
    Telemetry --> DisambiguationQueue["Forward to Disambiguator & Emotion Pipeline"]
```

---

### 3.3 Advanced Sentiment & Emotional Nuance Engine

#### 1. Organic Credibility Weighting (`comment_analyzer.py`)
- Evaluates each comment with an organic credibility weight:
  $$W_i = (1.0 - P_{\text{bot}, i} \times 0.85) \times (1.0 - P_{\text{copypasta}, i} \times 0.65)$$
- Accounts with randomized auto-generated usernames (`BOT_HANDLE_REGEX = ^[a-zA-Z]+[_-]?\d{4,}$`) are heavily discounted ($W_i \le 0.15$).
- Comments matching an MD5 hash previously seen from other authors are discounted ($W_i \le 0.35$).
- Computes **Organic Sentiment** ($\frac{\sum s_i W_i}{\sum W_i}$) versus **Raw Sentiment** ($\frac{1}{N}\sum s_i$).
- Computes the **Astroturf Divergence Index** ($|\text{Raw} - \text{Organic}|$) and classifies campaigns into `PRO_ASTROTURF_INFLATION`, `COORDINATED_SMEAR_CAMPAIGN`, or `NATURAL_CONSENSUS`.

#### 2. Emoji Dissonance & Sarcasm Inversion (`emotion_engine.py`)
- Analyzes 5 emotion dimensions: `sarcasm`, `anxiety`, `excitement`, `supportive`, and `against`.
- Scans for mocking glyphs: `🤡`, `💀`, `🙄`, `😏`, `🙃`, `💅`, `🧢`.
- When praise words (e.g. *"Masterclass decision"*) are paired with mocking emojis, the dissonance detector triggers high-confidence sarcasm ($\ge 0.55$) and executes automated polarity inversion:
  $$\text{Supportive} \leftarrow \text{Supportive} \times 0.15$$
  $$\text{Against} \leftarrow \min(1.0, \text{Against} + \text{Inverted Mockery})$$

```mermaid
flowchart TD
    RawComment["Raw Comment Text & Emojis"] --> Tokenize["Tokenize & Scan Negation Windows\n('not', 'never', 'nahi', 'mat')"]
    Tokenize --> EmojiCheck{"Mocking Emoji Detected?\n(🤡, 💀, 🙄, 😏, 🙃, 💅, 🧢)"}
    
    EmojiCheck -- Yes --> PraiseCheck{"Praise / Supportive Words Present?\n('masterclass', 'genius', 'visionary')"}
    EmojiCheck -- No --> BaseLexicon["Standard 5-Axis Emotion Lexicon\n(Sarcasm, Anxiety, Excitement, Support, Against)"]
    
    PraiseCheck -- Yes --> Invert["Emoji Dissonance Triggered!\nSarcasm Score >= 0.55\nSupportive = Supportive * 0.15\nAgainst = min(1.0, Against + Inverted_Mockery)"]
    PraiseCheck -- No --> SlangScan["Slang & Vernacular Nuance Scan\nGen-Z: 'cooked', 'based', 'delulu', 'glazing'\nHinglish: 'jumla', 'darr', 'shabaash'"]
    
    Invert --> Output["Normalized 5-Axis Emotion Vector\nBucketed into 4-Hour / Weekly Timeline Slices"]
    SlangScan --> Output
    BaseLexicon --> Output
```

---

### 3.4 Mathematical Temporal Dynamics & Viral Half-Life (`temporal_analyzer.py`)

1. **Variance-Based Changepoint Detection**:
   - Replaces naive quartile slicing (`total // 4`) with statistical rate and mean-shift detection.
   - Evaluates velocity jumps ($J_i$), sentiment shifts ($|\Delta \bar{s}|$), and media diffusion switches.
   - Identifies exact UTC boundary timestamps and operational triggers: `VIRAL_VELOCITY_ACCELERATION`, `NEGATIVE_POLARITY_INFLECTION`, `POSITIVE_CONSENSUS_SHIFT`, and `CROSS_MEDIA_DISSEMINATION`.
2. **Cross-Platform Latency Matrix ($\Delta T$)**:
   - Groups events by platform (`Telegram`, `X`, `Reddit`, `Instagram`, `Facebook`, `YouTube`, `Press Wire`).
   - Identifies origin platform ($T_0$) and calculates relative lead/lag times:
     $$\Delta T = T_{\text{platform}} - T_0$$
   - Calculates the **Fastest Cascade Hop** (e.g. `Telegram → X (Twitter)` in 24.5 min).
3. **Viral Momentum & Exponential Half-Life ($t_{1/2}$)**:
   - Evaluates activity volume over discrete observation windows.
   - States:
     - `ACCELERATING`: Volume velocity expanding ($\Delta v > 0$, Urgency: `CRITICAL`), computes doubling time $t_d$.
     - `PEAKING`: Saturated plateau at maximum virality (Urgency: `HIGH`).
     - `DECAYING`: Post-peak dissipation modeled via exponential decay $N(t) = N_0 e^{-\lambda t}$, computing narrative half-life:
       $$t_{1/2} = \frac{\ln(2)}{\lambda}$$

```mermaid
stateDiagram-v2
    [*] --> DISCOVERY: First Social / News Signal (T0 Origin)
    DISCOVERY --> ACCELERATING: Volume Velocity Expanding (dv/dt > 0)
    
    state ACCELERATING {
        [*] --> ComputeDoubling: Doubling Time t_d = ln(2) / r
        ComputeDoubling --> HighUrgency: Urgency Level CRITICAL
    }
    
    ACCELERATING --> PEAKING: Velocity Maxima Reached (dv/dt approx 0)
    
    state PEAKING {
        [*] --> SaturatedDiscussion: Peak Comment Velocity / Window
        SaturatedDiscussion --> CrossPlatformSaturate: Cascade Complete Across All Hops
    }
    
    PEAKING --> DECAYING: Engagement Dissipation (dv/dt < 0)
    
    state DECAYING {
        [*] --> ExpDecayModel: N(t) = N0 * e^(-lambda * t)
        ExpDecayModel --> ComputeHalfLife: Half-Life t_half = ln(2) / lambda
    }
    
    DECAYING --> STABILIZED: Residual Long-Tail Baseline
    STABILIZED --> [*]: Vaulted Narrative History
```

---

### 3.5 Real-Time Semantic Trend Radar (`semantic_trend_engine.py`)

The trend detection engine processes live streaming signals without relying on naive keyword string-matching:

```mermaid
flowchart LR
    subgraph StreamIn["Multi-Platform Stream Ingestion"]
        RSS["Google News RSS\n(Priority Feeds)"]
        RedditIn["Reddit Subreddit Feeds\n(Hot / New / Top)"]
        SocialIn["Social Signals\n(X, Telegram, YouTube)"]
    end

    subgraph VectorEngine["Vectorization & Streaming Clustering"]
        Embed["SentenceTransformer\nall-MiniLM-L6-v2 (384-dim)"]
        CosineCalc["Cosine Similarity Matrix\nThreshold tau >= 0.76"]
        CentroidUpdate["Online Centroid Update\nEWMA Beta = 0.92"]
        BurstCalc["Statistical Burst Detection\nRolling 24h Mean & StdDev\nZ = (V - mu) / sigma >= 3.0"]
    end

    subgraph StateMachine["Trend Trajectory State Machine"]
        Velocity["Velocity (dN/dt) & Acceleration (d2N/dt2)"]
        States["States:\n- ACCELERATING\n- PEAKING\n- STABILIZED\n- DECAYING"]
    end

    subgraph Scoring["Narrative Synthesis & Vaulting"]
        cTFIDF["c-TF-IDF Entity & Topic Namer"]
        Controversy["Controversy Index (Sentiment Variance)"]
        Persist[("PostgreSQL\nVault Records")]
    end

    StreamIn --> Embed
    Embed --> CosineCalc
    CosineCalc --> CentroidUpdate
    CentroidUpdate --> BurstCalc
    BurstCalc --> Velocity
    Velocity --> States
    States --> cTFIDF
    cTFIDF --> Controversy
    Controversy --> Persist
```

---

### 3.6 Audience Demographics & KOL Centrality (`demographic_profiler.py` & `network_topology.py`)

- **Audience Profiler**: Categorizes user cohorts into:
  - Age Brackets: `18-24`, `25-34`, `35-44`, `45-54`, `55+`.
  - Geographic Hubs: India, United States, United Kingdom, European Union, UAE/GCC.
  - Languages: English, Hindi, Hinglish, Regional.
  - Professional Verticals: Tech & AI, Defense & Security, Politics & Policy, Finance & Crypto.
- **K-Anonymity Guard**: Cohorts with count $N < 5$ are automatically suppressed and rolled into `Other / Undisclosed` to eliminate re-identification risks.
- **Network Centrality**: Queries FalkorDB to calculate PageRank, Betweenness Centrality, and Louvain community detection to isolate Key Opinion Leaders (KOLs) and cross-platform bridge accounts.

```mermaid
flowchart TD
    Corpus["Author Posts, Bio Texts & Handles"] --> RegexBio["Extract Geographic & Age Signals"]
    Corpus --> LangDetect["Multilingual Language Detector (LangDetect)"]
    Corpus --> InterestMatch["Professional Vertical Matcher (7 Categories)"]
    
    RegexBio --> Aggregator["Cohort Counter Matrix"]
    LangDetect --> Aggregator
    InterestMatch --> Aggregator
    
    Aggregator --> KAnon{"Cohort Count N >= 5 ?\n(k-Anonymity Threshold)"}
    KAnon -- Yes --> Report["Include in Distribution Percentage"]
    KAnon -- No --> Suppress["Group into 'Other / Undisclosed'"]
    
    Report --> VaultProfile[("Persist to DemographicProfile in PostgreSQL")]
    Suppress --> VaultProfile
```

---

### 3.7 Multi-Database Storage Layer Architecture

```mermaid
erDiagram
    INVESTIGATION ||--o{ NEWS_ARTICLE : contains
    INVESTIGATION ||--o{ SOCIAL_POST : contains
    INVESTIGATION ||--o{ POST_COMMENT : contains
    INVESTIGATION ||--o{ KNOWLEDGE_NODE : contains
    INVESTIGATION ||--o{ KNOWLEDGE_EDGE : contains
    INVESTIGATION ||--o| DEMOGRAPHIC_PROFILE : synthesizes
    SOCIAL_POST ||--o{ POST_COMMENT : receives
    SOCIAL_POST ||--o{ ENGAGEMENT_HISTORY : tracks

    INVESTIGATION {
        uuid id PK
        text raw_query
        string normalized_query
        string status
        timestamp created_at
        timestamp last_scraped_at
        jsonb executive_brief
        jsonb sentiment_overview
        jsonb temporal_dynamics
        jsonb dissemination_timeline
        jsonb emotion_timeline
        jsonb demographic_summary
    }

    SOCIAL_POST {
        uuid id PK
        uuid investigation_id FK
        string platform
        string post_id
        string author_handle
        text content_text
        float sentiment_score
        jsonb emotion_scores
        jsonb current_metrics
        timestamp posted_at
    }

    POST_COMMENT {
        uuid id PK
        uuid post_id FK
        uuid investigation_id FK
        string author_handle
        text comment_text
        float sentiment_score
        float toxicity_score
        boolean is_bot_suspected
        jsonb emotion_scores
        timestamp commented_at
    }

    NEWS_ARTICLE {
        uuid id PK
        uuid investigation_id FK
        text title
        text url
        string publisher_domain
        float threat_score
        string cluster_id
        timestamp published_at
    }
```

---

### 3.8 SENTINEL Multi-Agent RAG Assistant (`rag_engine.py`)

- Ingests user questions and retrieves dense semantic matches from Qdrant vector store.
- Multi-tier LLM execution:
  1. Primary: Local `Qwen 3.5` via LM Studio (`http://127.0.0.1:1234/v1`).
  2. Accelerated Cloud LPU: OpenAI-compatible high-speed inference endpoint.
  3. Local Fallback: Ollama (`http://localhost:11434`).
- Supplies clickable source citations and verification provenance for every statement.

---

### 3.9 Osam Scraper Fleet & Anti-Detect Infrastructure (`scrapper/Osam/`)

- Headless browser automation running via Camoufox and Playwright.
- Multi-persona Netscape cookie pool (`Cookies/` directory with 7 human profiles: `Aamanankit`, `Chaaman`, `Jaaman`, `Khaaman`, `Maagan`, `Raajshi`, `Raaman`).
- Autonomous cooldown router rotates to a fresh persona upon encountering HTTP 429 rate limits.
- Standalone GUI server running on port `8080` (`scrapper/Osam/gui/server.py`).
- Direct ORM bridge (`osam_bridge.py`) committing scraped records into PostgreSQL 16.

---

## 4. User Interface Architecture (`sandbox/frontend/`)

Built on React 18, Vite, Tailwind CSS, Recharts, and Cytoscape.js:

1. **Cyber Command SOC Dashboard (`CyberCommandDashboard.jsx`)**:
   - Header with DEFCON status, live UTC ticker, and system health checks.
   - Top metrics strip featuring Organic Net Sentiment (`BOT-FILTERED`) and Astroturf Divergence.
   - Cross-Platform Diffusion Cascade stepper with latency badges and fastest hop telemetry.
   - Narrative Viral Momentum & Half-Life Decay indicator ($t_{1/2}$).
   - Emerging Trend Radar feed and 24h sentiment fluctuation area chart.
   - Audience demographics bar charts and KOL network table.
   - Live intercepted intelligence stream and IOC anomaly log.
2. **Investigation Vault Dossier (`InvestigationVaultView.jsx`)**:
   - Executive Brief with threat score, bot ratio, and organic sentiment spectrum.
   - Tri-Mode Cockpit Engine Selector: `Rapid Intel`, `Osam Fleet`, and `90D Slicer`.
   - 9 specialized tabs: Brief, Topic Clusters, Dorks & Artifacts, Timeline & Velocity (with changepoints & cascade matrix), Emotion Timeline, Demographics, Knowledge Graph, News Wire, and Social Feed.
   - Automated export of the executive intelligence dossier as a formatted PDF.
3. **Real-Time Trend Radar (`RealTimeTrendRadar.jsx`)**:
   - 360-degree radar view of emerging viral topics with India relevance toggles.
4. **Intelligent RAG Assistant (`IntelligentRAGChat.jsx`)**:
   - Conversational OSINT exploration with clickable source citation inspection.
5. **Fleet Proxy Manager (`FleetProxyManager.jsx`)**:
   - Real-time worker status, persona leases, and anti-detect proxy health.

---

## 5. Operations & Execution Guide

### Starting Prerequisite Services:
- **PostgreSQL 16**: Port `5436`
- **FalkorDB**: Port `6379`
- **Qdrant**: Port `6333`
- **LM Studio** (Qwen 3.5): Port `1234`

### Launching the Unified Platform:
```bash
# Single command starts Frontend (:5173), Backend (:8000), Osam (:8080), Master (:8500)
python run_all.py
```

### Running Automated Test Suite:
```bash
cd E:\social_sherlock\sandbox
conda run -n tri python tests/test_advanced_analytics.py
```
Expected output:
```text
✓ Emoji Dissonance & Sarcasm Inversion passed
✓ Hinglish Lexicon & Negation Lookahead passed
✓ Organic Credibility Weighting & Astroturf Divergence passed
✓ Temporal Dynamics, Cross-Platform Latency Matrix & Changepoints passed

========================================================
ALL ADVANCED ANALYTICS TESTS PASSED WITH 100% PRECISION!
========================================================
```
