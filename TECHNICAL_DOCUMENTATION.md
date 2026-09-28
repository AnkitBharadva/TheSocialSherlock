# SOCIAL SHERLOCK // DEFENSE-GRADE CYBER OSINT & SOCIAL INTELLIGENCE PLATFORM
## Comprehensive Technical Documentation, Architecture, Algorithmic Specifications & Systems Manual

```
Document Version : 3.0.0-ENTERPRISE
System Codename  : SOCIAL SHERLOCK (formerly TRINETRA)
Classification   : Law Enforcement, Strategic Intelligence & Defense Analytical Grade
Platform Domain  : Multi-Platform Open Source Intelligence (OSINT), Counter-CIB & Narrative Trajectory
Active Ports     : :5173 (React UI) | :8000 (FastAPI Core) | :5436 (PostgreSQL 16) | :6333 (Qdrant) | :8080 (Osam Fleet) | :1234 (LM Studio)
Environment      : Local-First / Hybrid Hardware Acceleration / Private Enterprise Vault
Last Updated     : September 2026
```

---

## 1. Executive Overview & System Mission

**Social Sherlock** is an enterprise-grade, local-first cyber open-source intelligence (OSINT), narrative verification, and predictive trajectory analysis platform. Engineered for defense analysts, strategic security teams, investigative journalists, and creator intelligence units, the platform resolves the five fatal vulnerabilities of traditional OSINT tools:

1. **Entity Hallucination & Drift**: Untrusted open-web LLM scraping frequently hallucinates facts, misattributes relationships, and conflates personas. Social Sherlock anchors discovery to multi-feed news wires, MinHash near-duplicate clustering, and verified bi-temporal knowledge graphs.
2. **Homonym Ambiguity & Imposter Personas**: Digital networks are inundated with parody handles, bot impersonators, and accidental namesakes. Social Sherlock deploys an automated disambiguation gatekeeper and cross-platform verification connectors (incorporating government gazettes, PIB registries, and institutional directories).
3. **Coordinated Inauthentic Behavior (CIB) & Astroturfing**: Malicious botnets and coordinated narrative brigades manufacture artificial consensus to manipulate public sentiment. Social Sherlock implements **Organic Credibility Weighting ($W_i$)**, **MD5 Copypasta Clustering**, and the **Astroturf Divergence Index** to mathematically filter out bot brigading.
4. **Sarcasm & Modern Internet Vernacular Blind Spots**: Conventional sentiment engines fail on modern code-switched vernacular and praise words combined with mocking emojis. Social Sherlock incorporates **Emoji Dissonance Detection**, automated **Sarcasm Polarity Inversion**, **Hinglish/Cultural lexicons**, and **Negation Lookahead Windows**.
5. **Static Snapshot Limitations (Lack of Temporal Forecasting)**: Standard dashboards display static engagement bars without understanding velocity or origin. Social Sherlock implements **Mathematical Inflection Changepoint Detection**, a **Cross-Platform Propagation Latency Matrix ($\Delta T$)**, and **Exponential Half-Life Decay Modeling ($t_{1/2}$)** to predict whether an emerging crisis is accelerating or dying out.

---

## 2. Master System Architecture & Topology

```mermaid
flowchart TD
    subgraph Data Acquisition & Egress Fleet
        OSAM["Osam Scraper Fleet (:8080)<br/>• Stealth Headless Browsers<br/>• Multi-Persona Cookie Pool (7 Profiles)<br/>• Anti-Fingerprinting (Camoufox)"]
        WIRES["Global Press & Wire Aggregator<br/>• RSS & Syndicated Feeds<br/>• MinHash Deduplication"]
        DORKS["Google Dorking Engine<br/>• Unindexed PDF & Archive Discovery<br/>• Government Portals (site:gov.in)"]
        DAEMON["Live Streaming Daemon<br/>• Continuous Ingestion Workers<br/>• Target Tracking Queue"]
    end

    subgraph Central Storage & Persistence Vault
        PG[("PostgreSQL 16 Vault (:5436)<br/>• investigations & social_posts<br/>• post_comments & news_articles<br/>• demographic_profiles & graph_nodes")]
        QDRANT[("Qdrant Vector DB (:6333)<br/>• Dense Semantic Embeddings<br/>• 384-dim all-MiniLM-L6-v2")]
        FALKOR[("FalkorDB / Graph DB (:6379)<br/>• Louvain Communities<br/>• PageRank & Betweenness")]
        COOKIES["Cookies/ Persona Directory<br/>• 7 Authenticated Netscape Sessions"]
    end

    subgraph Analytical Intelligence Engines
        TRENDS["Semantic Trend Radar<br/>• DBSCAN Clustering<br/>• Virality Index & India Relevance"]
        SENTIMENT["Organic Sentiment Engine<br/>• W_i Credibility Weighting<br/>• Astroturf Divergence Index"]
        EMOTION["Multi-Axis Emotion Engine<br/>• Emoji Dissonance & Sarcasm Inversion<br/>• Hinglish & Gen-Z Lexicons"]
        TEMPORAL["Mathematical Temporal Engine<br/>• Inflection Changepoints<br/>• Cross-Platform Latency Matrix ΔT<br/>• Viral Momentum & Half-Life t½"]
        DEMO["Audience Demographics Profiler<br/>• Age Brackets & Geographic Hubs<br/>• Professional Interest Verticals"]
        GRAPH["Cytoscape Knowledge Graph Builder<br/>• Cross-Platform Bridges & KOL Nodes"]
    end

    subgraph Cognitive Layer & Analyst Interfaces
        SENTINEL["SENTINEL Multi-Agent RAG\n• Local Qwen 3.5 (LM Studio :1234)\n• Cloud LPU Acceleration\n• Verifiable Citation Cards"]
        SOC["Cyber Command SOC Dashboard (:5173)\n• Live Cascade Stepper\n• Momentum & Half-Life Telemetry\n• Ingestion Wire & Anomaly Log"]
        VAULT["Investigation Vault Dossier View\n• 9 Specialized Intelligence Tabs\n• Automated PDF Dossier Export"]
    end

    OSAM -->|Raw Telemetry| PG
    WIRES -->|Syndicated Cables| PG
    DORKS -->|Discovered Artifacts| PG
    DAEMON -->|Continuous Ingestion| PG
    COOKIES -->|Session Sync| OSAM

    PG -->|Post Content & Metadata| QDRANT
    PG -->|Entities & Interactions| FALKOR

    PG --> TRENDS
    PG --> SENTIMENT
    PG --> EMOTION
    PG --> TEMPORAL
    PG --> DEMO
    PG --> GRAPH

    QDRANT --> SENTINEL
    SENTIMENT --> SENTINEL
    TEMPORAL --> SENTINEL

    SENTINEL --> VAULT
    TRENDS --> SOC
    TEMPORAL --> SOC
    SENTIMENT --> SOC
    GRAPH --> VAULT
    DEMO --> VAULT
    VAULT --> SOC
```

---

## 3. Subsystem Directory & Codebase Map

```text
E:\social_sherlock/
│
├── Cookies/                                # Netscape session persona warehouse
│   ├── persona_1_ig.txt                   # Authenticated human session cookies
│   ├── persona_2_x.txt                    # Active session leases for stealth fleet
│   └── ...                                # 7 distinct human personas across platforms
│
├── scrapper/
│   └── Osam/                              # High-speed stealth scraping fleet
│       ├── gui/server.py                  # Standalone ScrapeFleet GUI (Port 8080)
│       ├── scrapers/                      # Platform-native headless workers
│       │   ├── twitter_scraper.py         # X / Twitter GraphQL & timeline harvester
│       │   ├── telegram_scraper.py        # Telegram public channel web scraper
│       │   ├── reddit_scraper.py          # Reddit JSON/RSS bypass scraper
│       │   ├── instagram_scraper.py       # Instagram GraphQL & post extractor
│       │   ├── facebook_scraper.py        # Facebook mobile interface scraper
│       │   └── youtube_scraper.py         # YouTube metadata & comment extractor
│       └── session_manager.py             # Anti-detect proxy and cookie lease rotation
│
├── sandbox/                               # Main application container
│   ├── main.py                            # FastAPI application entry point & router setup
│   ├── config.py                          # Unified system configuration & environment mapping
│   ├── scheduler.py                       # APScheduler background tasks for trend ingestion
│   │
│   ├── app/
│   │   ├── db/
│   │   │   ├── database.py                # Async SQLAlchemy engine (PostgreSQL 16)
│   │   │   ├── models_vault.py            # Central relational ORM database schemas
│   │   │   └── qdrant_client.py           # Qdrant client & vector collection manager
│   │   │
│   │   ├── services/
│   │   │   ├── investigate.py             # Master investigation execution pipeline
│   │   │   ├── analytics_routes.py        # Demographics, emotion, topology, temporal APIs
│   │   │   ├── trends_routes.py           # Real-time trend radar API routes
│   │   │   ├── rag_routes.py              # SENTINEL RAG intelligence chat routes
│   │   │   ├── fleet_routes.py            # Proxy routes controlling Osam fleet (:8080)
│   │   │   ├── vault_routes.py            # PostgreSQL vault records & inspection API
│   │   │   ├── cache_manager.py           # Investigation dossier in-memory / DB caching
│   │   │   ├── disambiguator.py           # Homonym filter & verified entity resolver
│   │   │   ├── streaming_daemon.py        # Continuous live tracking background daemon
│   │   │   │
│   │   │   ├── analysis/                  # Core analytical intelligence engines
│   │   │   │   ├── comment_analyzer.py    # Organic credibility & astroturf detection
│   │   │   │   ├── emotion_engine.py      # Emoji dissonance, sarcasm & Hinglish lexicon
│   │   │   │   ├── temporal_analyzer.py   # Changepoints, latency matrix & half-life (t½)
│   │   │   │   ├── semantic_trend_engine.py# SentenceTransformers DBSCAN trend radar
│   │   │   │   ├── master_trend_synthesizer.py# Qwen/LPU master headline synthesizer
│   │   │   │   ├── demographic_profiler.py# Age, geographic & interest profiling
│   │   │   │   ├── network_topology.py    # FalkorDB PageRank & KOL centrality engine
│   │   │   │   ├── rag_engine.py          # SENTINEL RAG executive brief synthesizer
│   │   │   │   ├── graph_builder.py       # Cytoscape interactive graph assembler
│   │   │   │   └── dorking_engine.py      # Google dorking queries & artifact search
│   │   │   │
│   │   │   └── scrapers/social/
│   │   │       ├── osam_bridge.py         # Subprocess bridge into Osam scraper fleet
│   │   │       ├── social_engine.py       # Direct social scraping orchestration
│   │   │       └── authenticated_fleet.py # Multi-account session leasing manager
│   │   │
│   │   └── data/                          # Seed datasets, sources, and config files
│   │       └── trend_ingestion_sources.json# Verified RSS & wire ingestion feeds
│   │
│   ├── frontend/                          # React 18 + Vite cyber dashboard
│   │   ├── src/
│   │   │   ├── App.jsx                    # Root routing, cyber theme & navigation
│   │   │   ├── api.js                     # Unified API client for all backend endpoints
│   │   │   ├── index.css                  # Enterprise cyber dark-mode design system
│   │   │   └── components/
│   │   │       ├── CyberCommandDashboard.jsx # SOC dashboard with cascade & momentum
│   │   │       ├── InvestigationVaultView.jsx# Deep dossier view (9 analytical tabs)
│   │   │       ├── RealTimeTrendRadar.jsx    # 360-degree real-time trend radar
│   │   │       ├── IntelligentRAGChat.jsx    # Conversational OSINT chatbot with citations
│   │   │       ├── CytoscapeGraph.jsx        # Interactive network topology graph
│   │   │       ├── EmotionTimelineChart.jsx  # Recharts 5-axis emotion fluctuation
│   │   │       ├── DemographicsView.jsx      # Age cohorts & geographic hubs
│   │   │       └── FleetProxyManager.jsx     # Scraper fleet & account health GUI
│   │   └── package.json
│   │
│   └── tests/
│       └── test_advanced_analytics.py     # Comprehensive automated test suite
│
├── TECHNICAL_DOCUMENTATION.md             # This master technical specification
└── PROJECT_DEEP_DIVE_MANUAL.md            # Operational & deep-dive manual
```

---

## 4. Central Storage Schemas & Persistence Tier

### 4.1 PostgreSQL 16 Relational Vault (`models_vault.py`)
All structured data resides in PostgreSQL 16 on port `5436` under the `social_sherlock_vault` database:

1. **`investigations`**:
   - `id`: UUID (Primary Key)
   - `raw_query`: Target query keyword or phrase
   - `normalized_query`: Sanitized search token
   - `status`: `INIT` | `SCRAPING` | `COMPLETED` | `FAILED`
   - `executive_brief`: JSON (AI-generated SENTINEL brief)
   - `sentiment_overview`: JSON (Raw vs Organic sentiment, Astroturf Divergence, Skew Type)
   - `temporal_dynamics`: JSON (Inflection changepoints, Platform propagation matrix, Viral half-life)
   - `emotion_timeline`: JSON (5-axis emotion progression over time)
   - `demographic_summary`: JSON (Age cohorts, Geographic footprint, Professional verticals)
   - `dissemination_timeline`: JSON (Wire dispatches, thematic clusters, Google Dork artifacts)
   - `knowledge_graph_data`: JSON (Pre-computed Cytoscape nodes and edges)
   - `created_at`, `last_scraped_at`: UTC timestamps

2. **`social_posts`**:
   - `id`: UUID (Primary Key)
   - `investigation_id`: UUID (Foreign Key $\to$ `investigations.id` on delete CASCADE)
   - `platform`: `x` | `telegram` | `reddit` | `instagram` | `facebook` | `youtube`
   - `post_id`: Native platform string identifier
   - `author_handle`, `author_name`, `author_avatar_url`: User profile metadata
   - `post_url`: Direct hyperlink to source record
   - `content_text`: Scraped textual payload
   - `media_assets`: JSON array of media references
   - `current_metrics`: JSON `{views, likes, comments, shares, upvotes}`
   - `sentiment_score`: Float $[-1.0, +1.0]$
   - `emotion_scores`: JSON `{sarcasm, anxiety, excitement, supportive, against}`
   - `primary_emotion`: Dominant emotion tag
   - `posted_at`, `scraped_at`: UTC timestamps

3. **`post_comments`**:
   - `id`: UUID (Primary Key)
   - `investigation_id`: UUID (Foreign Key)
   - `post_id`: UUID (Foreign Key $\to$ `social_posts.id` on delete CASCADE)
   - `author_handle`: Commenter handle
   - `comment_text`: Raw comment text
   - `sentiment_score`: Float $[-1.0, +1.0]$
   - `toxicity_score`: Float $[0.0, 1.0]$
   - `is_bot_suspected`: Boolean (Evaluated via handle entropy, regex & repetition)
   - `commented_at`, `scraped_at`: UTC timestamps

4. **`news_articles`**:
   - `id`: UUID (Primary Key)
   - `investigation_id`: UUID (Foreign Key)
   - `title`, `url`, `publisher_domain`: News wire publication metadata
   - `published_at`, `scraped_at`: Timestamps
   - `summary`, `full_text`: Article body
   - `cluster_id`: String (MinHash deduplication cluster ID)
   - `threat_score`: Float $[0.0, 1.0]$

5. **`demographic_profiles`**:
   - `id`: UUID (Primary Key)
   - `investigation_id`: UUID (Foreign Key)
   - `total_authors_analyzed`: Integer
   - `age_distribution`: JSON `{ "18-24": 29, "25-34": 44, "35-44": 17, ... }`
   - `geographic_distribution`: JSON `{ "India": 48.2, "United States": 21.5, ... }`
   - `language_distribution`: JSON `{ "en": 62.4, "hi": 28.1, "hinglish": 9.5 }`
   - `professional_interests`: JSON `{ "Tech & AI": 34, "Defense": 28, ... }`

6. **`knowledge_nodes` & `knowledge_edges`**:
   - Store relational entity graphs with degree, entity type, relationship labels, and edge weights.

---

### 4.2 Qdrant Dense Vector Store (`qdrant_client.py`)
- **Port**: `6333`
- **Collection Name**: `social_sherlock_vault`
- **Vector Dimensions**: 384 dimensions (`sentence-transformers/all-MiniLM-L6-v2`)
- **Distance Metric**: Cosine Similarity
- **Payload Indexing**: Full text content, source URL, author handle, platform, and investigation ID.
- **Role**: Enables sub-15ms semantic search across tens of thousands of scraped posts and press cables to fuel SENTINEL RAG intelligence briefs.

---

## 5. Algorithmic Specifications & Mathematical Formulations

### 5.1 Bot-Discounted Organic Credibility Weighting & Astroturf Divergence
Conventional sentiment analysis naively computes an unweighted arithmetic average of all comments. When a coordinated bot network floods a discussion with identical or automated praises, the reported sentiment is severely distorted.

Social Sherlock solves this via **Organic Credibility Weighting ($W_i$)**:

For each comment $i \in \{1, \dots, N\}$:
$$W_i = \left(1.0 - P_{\text{bot}, i} \times 0.85\right) \times \left(1.0 - P_{\text{copypasta}, i} \times 0.65\right)$$

Where:
- $P_{\text{bot}, i} \in \{0.0, 1.0\}$ is flagged via randomized handle entropy regex (`BOT_HANDLE_REGEX = ^[a-zA-Z]+[_-]?\d{4,}$`) and comment burst frequency.
- $P_{\text{copypasta}, i} \in \{0.0, 1.0\}$ is flagged if MD5 hash collision frequency across distinct authors exceeds 1.

The system then computes **Dual Sentiment Metrics**:
1. **Raw Sentiment**:
   $$\text{Raw Sentiment} = \frac{1}{N} \sum_{i=1}^N s_i$$
2. **Organic Sentiment**:
   $$\text{Organic Sentiment} = \frac{\sum_{i=1}^N s_i \cdot W_i}{\sum_{i=1}^N W_i}$$
3. **Astroturf Divergence Index**:
   $$\text{Divergence} = |\text{Raw Sentiment} - \text{Organic Sentiment}|$$

**Automated Skew Classification**:
- $\text{Raw} - \text{Organic} \ge 0.15 \implies \mathbf{PRO\_ASTROTURF\_INFLATION}$ (Automated bot brigades artificially manufacturing positive consensus).
- $\text{Organic} - \text{Raw} \ge 0.15 \implies \mathbf{COORDINATED\_SMEAR\_CAMPAIGN}$ (Brigaded attack swarms manufacturing synthetic outrage).
- $|\text{Raw} - \text{Organic}| < 0.15 \implies \mathbf{NATURAL\_CONSENSUS}$ (Organic community consensus with nominal noise).

---

### 5.2 Emoji Dissonance Detection & Automatic Sarcasm Inversion
Sarcasm is the primary cause of sentiment misclassification on social media. Analysts frequently encounter text praising a target accompanied by mocking or irony emojis (e.g., *"What a masterclass strategy 🤡"*).

Social Sherlock computes the **Emoji Dissonance Vector**:
$$\Delta = \text{Positive\_Signal}(\text{Text}) \times \text{Count}(\text{Mocking\_Emojis})$$
Where mocking glyphs are defined by $\mathcal{E}_{\text{mock}} = \{ 🤡, 💀, 🙄, 😏, 🙃, 💅, 🧢 \}$.

When $\text{Count}(\mathcal{E}_{\text{mock}}) > 0$:
1. If $\text{Positive\_Signal} = (\text{Supportive} + \text{Excitement}) \ge 0.15$:
   $$\text{Dissonance} = \min(1.0, 0.55 + \text{Count}(\mathcal{E}_{\text{mock}}) \times 0.25)$$
   $$\text{Sarcasm} \leftarrow \max(\text{Sarcasm}, \text{Dissonance})$$
2. **Sarcasm Polarity Inversion**:
   When $\text{Sarcasm} \ge 0.35$, the supportive sentiment was ironic and is automatically inverted into active dissent:
   $$\text{Against} \leftarrow \min(1.0, \text{Against} + 0.70 \cdot \text{Excitement} + 0.80 \cdot \text{Supportive})$$
   $$\text{Supportive} \leftarrow \max(0.0, \text{Supportive} \times (1.0 - \text{Sarcasm} \times 0.85))$$
   $$\text{Excitement} \leftarrow \max(0.0, \text{Excitement} \times (1.0 - \text{Sarcasm} \times 0.75))$$

---

### 5.3 Negation Lookahead Window & Multilingual Hinglish Lexicon
Regex token matching without contextual lookahead causes false positives on phrases such as *"not corrupt"*, *"never a failure"*, or *"not a jumla"*.

Social Sherlock enforces a **3-token Negation Lookahead Window**:
$$\text{Tokens}_{\text{neg}} = \{ \text{"not"}, \text{"never"}, \text{"hardly"}, \text{"scarcely"}, \text{"barely"}, \text{"nahi"}, \text{"mat"}, \text{"bina"} \}$$

If a lexicon term $w \in \mathcal{L}_{\text{against}}$ is preceded by $t \in \text{Tokens}_{\text{neg}}$ within a window of 1 to 3 words:
- The negative term is suppressed from $\mathcal{L}_{\text{against}}$.
- The inverted meaning is credited to $\mathcal{L}_{\text{supportive}}$ as an endorsement of integrity.

**Lexicon Expansion**:
- **Hinglish/Cultural Political Lexicon**: `bhakt`, `godi`, `pappu`, `jumla`, `darr`, `khatra`, `tabahi`, `shabaash`, `zindabad`, `andhbhakt`, `dalal`, `chamcha`, `gaddar`, `murdabad`, `farzi`.
- **Gen-Z Social Vernacular**: `cooked`, `based`, `cringe`, `mid`, `ratio`, `L take`, `W take`, `delulu`, `glazing`, `cap`, `no cap`, `rent free`, `banger`.

---

### 5.4 Mathematical Inflection Changepoint Detection
Traditional tools divide timelines into arbitrary quartiles (`total // 4`), creating artificial empty-bucket artifacts that obscure true turning points.

Social Sherlock implements dynamic **Variance-Based Changepoint Detection**:
For chronological events $e_1, \dots, e_N$ with timestamps $t_1 \le \dots \le t_N$ and sentiments $s_1, \dots, s_N$:

Across candidate split indices $i \in [w, N - w]$ with sliding window $w = \max(2, \lfloor N / 4 \rfloor)$:
1. **Arrival Velocity Jump Factor ($J_i$)**:
   $$r_{\text{pre}} = \frac{|W_{\text{pre}}|}{\Delta t_{\text{pre}}}, \quad r_{\text{post}} = \frac{|W_{\text{post}}|}{\Delta t_{\text{post}}}, \quad J_i = \frac{\max(r_{\text{pre}}, r_{\text{post}})}{\min(r_{\text{pre}}, r_{\text{post}}) + 0.1}$$
2. **Sentiment Mean-Shift ($|\Delta \bar{s}_i|$)**:
   $$\Delta \bar{s}_i = \bar{s}_{\text{post}} - \bar{s}_{\text{pre}}$$
3. **Media Diffusion Shift ($T_i$)**:
   $$T_i = \mathbb{I}(\text{DominantType}(W_{\text{pre}}) \ne \text{DominantType}(W_{\text{post}}))$$
4. **Inflection Score**:
   $$\text{Score}_i = 0.40 \cdot \min(4.0, J_i - 1.0) + 1.25 \cdot |\Delta \bar{s}_i| + 0.75 \cdot T_i$$

The engine extracts local peaks subject to a minimum spacing constraint $\Delta i \ge \max(2, \lfloor N / 5 \rfloor)$, delineating genuine operational milestones:
- `VIRAL_VELOCITY_ACCELERATION`: Arrival rate surges exponentially.
- `NEGATIVE_POLARITY_INFLECTION`: Community sentiment drops sharply into backlash.
- `CROSS_MEDIA_DISSEMINATION`: Narrative transitions from wire reporting into social discussions.
- `RESIDUAL_REVERBERATION`: Post-peak stabilization.

---

### 5.5 Cross-Platform Propagation Latency Matrix ($\Delta T$)
To trace the patient zero of an information operation, Social Sherlock normalizes and groups events by platform category:
$$\mathcal{P} \in \{ \text{Telegram}, \text{X (Twitter)}, \text{Reddit}, \text{Instagram}, \text{Facebook}, \text{YouTube}, \text{Press Wire / News} \}$$

1. **Origin Platform Identification**:
   $$P_{\text{origin}} = \arg\min_{P \in \mathcal{P}} \left( \min_{e \in P} t_e \right), \quad T_0 = \min_{e \in P_{\text{origin}}} t_e$$
2. **Platform Dissemination Lag ($\Delta T$)**:
   For each platform $P$:
   $$\Delta T_{\text{first}}(P) = \min_{e \in P} t_e - T_0 \quad (\text{minutes / hours})$$
   $$\Delta T_{\text{peak}}(P) = t_{\text{peak}}(P) - T_0$$
3. **Fastest Cascade Hop**:
   Identifies the minimum positive latency transition between consecutive platforms in the observed diffusion sequence:
   $$\text{Hop}_{\text{fastest}} = \arg\min_{(P_a \to P_b)} \left( \Delta T(P_b) - \Delta T(P_a) \right)$$

---

### 5.6 Viral Momentum & Exponential Half-Life Decay Modeling ($t_{1/2}$)
To forecast whether an intelligence incident requires emergency response or is naturally dissipating, the system models activity volume over time:

1. **Windowed Arrival Velocity ($V_k$)**:
   The observation window is partitioned into $B$ chronological buckets ($B \in [3, 8]$) with width $W$ hours:
   $$V_k = \frac{\text{Count}_k}{W} \quad (\text{events / hour})$$
   $$V_{\text{peak}} = \max_k V_k, \quad V_{\text{current}} = V_B, \quad V_{\text{prior}} = V_{B-1}$$

2. **Momentum State Machine**:
   - **`ACCELERATING`** ($V_{\text{current}} \ge 0.85 \cdot V_{\text{peak}}$ and $V_{\text{current}} \ge V_{\text{prior}}$):
     Narrative is expanding. Computes exponential volume doubling time:
     $$\lambda_{\text{growth}} = \frac{\ln(V_{\text{current}} / V_{\text{prior}})}{W}, \quad t_{\text{double}} = \frac{\ln(2)}{\lambda_{\text{growth}}}$$
     *Urgency Level: `CRITICAL`*.
   - **`PEAKING`** ($V_{\text{current}} \ge 0.65 \cdot V_{\text{peak}}$):
     Dissemination has reached maximum saturation.
     *Urgency Level: `HIGH`*.
   - **`DECAYING`** ($V_{\text{current}} < 0.65 \cdot V_{\text{peak}}$):
     Narrative has passed its peak. Fits exponential decay parameter $\lambda$:
     $$N(t) = N_0 \cdot e^{-\lambda t} \implies \lambda = \frac{-\ln(V_{\text{current}} / V_{\text{peak}})}{\Delta t_{\text{decay}}}$$
     **Narrative Half-Life ($t_{1/2}$)**:
     $$t_{1/2} = \frac{\ln(2)}{\lambda} \quad (\text{hours})$$
     - $t_{1/2} < 6.0\text{h} \implies \mathbf{LOW}$ (Rapid dissipation / transient flash chatter).
     - $6.0\text{h} \le t_{1/2} \le 24.0\text{h} \implies \mathbf{NOMINAL}$ (Standard 24-hour news cycle decay).
     - $t_{1/2} > 24.0\text{h} \implies \mathbf{ELEVATED}$ (High residual persistence / long-tail controversy).

---

### 5.7 Semantic Clustering & Virality Index (Trend Radar)
- **Dense Vector Embedding**: Every social post and wire cable is mapped to a 384-dimensional vector using `all-MiniLM-L6-v2`.
- **DBSCAN Density Clustering**: Groups semantic neighbors without requiring a predetermined cluster count ($k$):
  $$\epsilon = 0.42, \quad \text{min\_samples} = 3$$
- **Virality Score ($S_{\text{viral}} \in [0, 100]$)**:
  $$S_{\text{viral}} = 0.35 \cdot V_{\text{volume\_norm}} + 0.30 \cdot A_{\text{acceleration}} + 0.20 \cdot P_{\text{cross\_platform\_count}} + 0.15 \cdot \mathbb{I}_{\text{India\_relevant}}$$

---

## 6. Complete API Reference Catalogue

The backend exposes an asynchronous RESTful API structured under `/api`:

### 6.1 Investigation & Vault Endpoints (`investigate.py` & `vault_routes.py`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/investigate/` | Launch full OSINT investigation for a query string |
| `GET` | `/api/investigate/{id}` | Retrieve comprehensive cached or vaulted dossier |
| `GET` | `/api/investigate/status/{id}` | Poll real-time progress of an in-flight mission |
| `GET` | `/api/vault/summary` | Aggregate counts of posts, comments, news, and platforms |
| `GET` | `/api/vault/records` | Paginated raw record inspection across all vault tables |

### 6.2 Analytics & Temporal Dynamics Endpoints (`analytics_routes.py`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/analytics/temporal-dynamics/{id}` | Returns changepoint milestones, platform latency matrix, and viral half-life for an investigation |
| `GET` | `/api/analytics/global-temporal-telemetry` | Real-time system-wide temporal telemetry & cascade metrics for Cyber Command SOC |
| `GET` | `/api/analytics/demographics/{id}` | Anonymized audience demographics (age, geography, language, profession) |
| `GET` | `/api/analytics/emotions-timeline/{id}` | Time-bucketed 5-axis emotion fluctuations (bucket size 1–24h) |
| `GET` | `/api/analytics/network-topology/{id}` | FalkorDB graph metrics: PageRank, Betweenness Centrality, Louvain communities |
| `GET` | `/api/analytics/sentiment-cascade/{topic}` | Chronological dissemination lag trace across FalkorDB nodes |
| `GET` | `/api/analytics/daemon/status` | Current health of continuous streaming daemon |
| `POST`| `/api/analytics/daemon/targets` | Register a new live tracking target |

### 6.3 Real-Time Trend Radar Endpoints (`trends_routes.py`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/trends/live` | Retrieve ranked real-time semantic narrative trends |
| `POST`| `/api/trends/trigger` | Force an immediate background trend ingestion run |
| `GET` | `/api/trends/sources` | List all active RSS wires and social ingestion feeds |

### 6.4 SENTINEL RAG Intelligence Assistant (`rag_routes.py`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/rag/chat` | Conversational RAG assistant query with dense Qdrant retrieval and verified citations |
| `POST` | `/api/rag/brief` | Force regeneration of executive intelligence brief |

### 6.5 Scraper Fleet Proxy Endpoints (`fleet_routes.py`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/fleet/health` | Health and connectivity of Osam ScrapeFleet on port 8080 |
| `POST`| `/api/fleet/scrape` | Trigger authenticated scrape job across selected platforms |
| `GET` | `/api/fleet/accounts` | Inspect cookie persona leases and rate-limit cooldown status |

---

## 7. Frontend Command Center & User Interface

The React frontend operates as a unified, zero-clutter tactical command center built with Tailwind CSS, Recharts, and Cytoscape.js:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 🛡️ SOCIAL SHERLOCK // UNIFIED CYBER COMMAND CENTER                    [DEFCON 2] [UTC] │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ [Total Records: 3,546] [Platforms: 5] [Organic: +68.4%] [KOLs: 130] [Astroturf: 8.4%] │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ ✈️ Telegram (2)    𝕏 Twitter (544)    📸 Instagram (37)    🔴 Reddit (15)   📘 FB (12) │
├───────────────────────────────────────────┬────────────────────────────────────────────┤
│ ⚡ Cross-Platform Diffusion Cascade       │ 📈 Viral Momentum & Half-Life Decay (t½)   │
│ Telegram ──(+24m)──> X ──(+1.4h)──> Reddit│ State: DECAYING // Half-Life: 10.9 hrs     │
│ ⚡ Fastest Hop: Telegram → X (24.5m)      │ Rate: 4.2/hr (Zenith: 18.5/hr) | λ: 0.0559 │
├───────────────────────────────────────────┼────────────────────────────────────────────┤
│ 🔥 Emerging Narrative Vectors (Radar)     │ 📊 24h Sentiment Fluctuation & Emotion     │
│ 1. Digital Data Protection (Virality: 92) │ Area metric tracking positive vs negative  │
│ 2. Semiconductor Fab Hub (Virality: 84)   │ 5-Axis Nuance: Supportive/Sarcasm/Anxiety  │
├───────────────────────────────────────────┴────────────────────────────────────────────┤
│ 👥 Audience Demographics & Geographic Hubs │ 🌐 Key Opinion Leaders (KOL) & Bridges    │
│ Age Cohorts: 18-24 (29%), 25-34 (44%)     │ Top Centrality: @JournoMirror (0.94)       │
├───────────────────────────────────────────┴────────────────────────────────────────────┤
│ 📡 Live Intercepted Intelligence Stream & IOC Anomaly Log                              │
│ [X] 14:22 UTC @TechJourno: Regulatory compliance draft circulated...      THREAT: 0.72 │
│ [TELEGRAM] 14:18 UTC @IntelWire: Leaked memo confirms timeline...         THREAT: 0.85 │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### Specialized Views:
1. **Cyber Command SOC Dashboard (`/`)**: High-level operational command room with live cascade stepper, half-life indicators, trend radar feed, and real-time wire.
2. **Investigation Vault Dossier (`/vault`)**: In-depth target investigation containing **9 specialized analytical tabs**:
   - `Executive Brief`: Threat level, bot ratio, organic de-biased sentiment progress bar, and downloadable executive PDF report.
   - `Topic Clusters`: Thematic clusters identified via MinHash and semantic similarity.
   - `Dorks & Artifacts`: Automated Google Dork queries and discovered unindexed PDFs/memos.
   - `Timeline & Velocity`: Variance changepoints, cross-platform latency matrix, and chronological event stream.
   - `Emotion Timeline`: Time-bucketed fluctuations of sarcasm, excitement, anxiety, supportive, and against sentiments.
   - `Audience Demographics`: Age distribution bar chart, geographic footprint, and professional verticals.
   - `Knowledge Graph`: Interactive Cytoscape network graph rendering entities, relations, and KOL bridges.
   - `News Wire`: Deduplicated syndicated press reports.
   - `Social Feed`: Multi-platform post inspector with search and platform filtering.
3. **Real-Time Trend Radar (`/trends`)**: Categorized viral narrative cards with India relevance filters and virality scores.
4. **Intelligent RAG Assistant (`/chat`)**: Multi-agent chat interface with direct Qdrant vector retrieval and verified source citation links.
5. **Fleet Proxy Manager (`/fleet`)**: Scraper node status, account leases, and anti-detect proxy health.

---

## 8. Osam Scraper Fleet & Anti-Detect System

The scraper fleet located in `scrapper/Osam/` provides automated, authenticated data extraction without requiring commercial API keys:

- **Stealth Browser Automation**: Uses Camoufox and Playwright with custom canvas, WebGL, and TLS fingerprint randomization.
- **Persona Cookie Pool (`Cookies/`)**: Houses 7 distinct human Netscape cookie profiles (`.txt`).
- **Autonomous Session Leases**: Sessions are leased to worker nodes and automatically placed on cooldown upon encountering rate limits or HTTP 429 responses.
- **Osam GUI Server (`scrapper/Osam/gui/server.py`)**: Dedicated FastAPI service on port `8080` providing real-time worker monitoring and direct job dispatching.
- **Direct PostgreSQL Ingestion (`osam_bridge.py`)**: Scraped payloads are converted to SQLAlchemy models and committed directly to the central PostgreSQL database.

---

## 9. Verification & Quality Assurance Suite

Social Sherlock includes an automated test suite verifying all mathematical and analytical formulas:

### Test Execution:
```bash
conda run -n tri python tests/test_advanced_analytics.py
```

### Output:
```text
✓ Emoji Dissonance & Sarcasm Inversion passed
✓ Hinglish Lexicon & Negation Lookahead passed
✓ Organic Credibility Weighting & Astroturf Divergence passed
✓ Temporal Dynamics, Cross-Platform Latency Matrix & Changepoints passed

========================================================
ALL ADVANCED ANALYTICS TESTS PASSED WITH 100% PRECISION!
========================================================
```

### Frontend Production Build Verification:
```bash
cd sandbox/frontend
npm run build
```
Output:
```text
✓ 2216 modules transformed.
dist/index.html                     0.91 kB │ gzip:   0.47 kB
dist/assets/index-Ctf0vbim.css     65.04 kB │ gzip:  11.99 kB
dist/assets/index-CaiPJbS9.js   1,407.47 kB │ gzip: 389.76 kB
✓ built in 7.76s
```

---

## 10. Operations & Deployment Quickstart

### 1. Infrastructure Services
Ensure prerequisite services are running:
- **PostgreSQL 16**: Port `5436`
- **Qdrant**: Port `6333`
- **LM Studio** (Local Qwen 3.5): Port `1234` (or configure Cloud LPU inference in `sandbox/.env`)

### 2. Launch Backend API
```bash
cd E:\social_sherlock\sandbox
conda run -n tri uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
*API documentation: `http://localhost:8000/docs`*

### 3. Launch Frontend Dashboard
```bash
cd E:\social_sherlock\sandbox\frontend
npm run dev
```
*Access SOC Console: `http://localhost:5173`*

### 4. Launch ScrapeFleet GUI (Optional)
```bash
cd E:\social_sherlock\scrapper\Osam
conda run -n tri python gui/server.py
```
*Access Fleet GUI: `http://localhost:8080`*
