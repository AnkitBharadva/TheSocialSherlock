# AI-Driven Social Media Audience Intelligence Framework
## Technical Architecture, Model Selection Justification & Hardware Specifications

---

## 1. Executive Summary & Core Objectives

Modern social media platforms represent adversarial, high-velocity cognitive ecosystems. Extracting actionable audience intelligence requires fusing four foundational vectors:
1. **Affective & Sentiment Dynamics** (*How followers feel, stance, sarcasm, anxiety, polarization*)
2. **Demographic & Persona Fingerprinting** (*Who followers are, aggregate age, geo-distribution, language, professional domains*)
3. **Chronological Trend & Narrative Forecasting** (*What topics captivate them, emergence velocity, viral cascades*)
4. **Link Analysis & Network Topology** (*How influence flows, Key Opinion Leaders, information brokers, echo-chamber spillover*)

This blueprint defines the architecture, mathematical formulations, algorithmic selections, technology tradeoff justifications (*Why This vs. Alternatives*), and exact hardware deployment profiles.

---

## 2. End-to-End System Architecture

```mermaid
flowchart TD
    subgraph Ingestion["1. Multi-Platform Chronological Ingestion"]
        X_INGEST["X (Twitter) - GraphQL / Playwright"]
        TG_INGEST["Telegram - Telethon MTProto Client"]
        IG_FB_INGEST["Instagram & Facebook - Osam Scraper Engine"]
        RD_YT_INGEST["Reddit & YouTube - PRAW & Innertube ASR"]
    end

    subgraph TimelineDB["2. Time-Stamped Historical OLAP & Vector Store"]
        CLICKHOUSE[("ClickHouse OLAP Time-Series Engine")]
        QDRANT[("Qdrant Vector Database")]
    end

    subgraph AnalyticsEngine["3. Multi-Vector AI Analytics Engine"]
        direction TB
        
        subgraph CompB["Component B: Affective & Nuance Inference"]
            B1["CardiffNLP RoBERTa 8-Emotion Spectrum"]
            B2["Dual-Encoder Sarcasm & Irony Incongruity"]
            B3["Target-Anchored Stance (DeBERTa-v3)"]
            B4["PELT Changepoint & Volatility Tracker"]
        end

        subgraph CompC["Component C: Demographic & Persona Profiling"]
            C1["Multi-Task Age Bracket Classifier"]
            C2["GeoNER + GeoNames + Circadian Timezone KDE"]
            C3["ESCO / O*NET Semantic Profession Cluster"]
            C4["Differential Privacy (k-Anonymity) Aggregator"]
        end

        subgraph CompD["Component D: Trend Detection & Predictive Virality"]
            D1["Online Dynamic BERTopic (c-TF-IDF)"]
            D2["Velocity dN/dt & Acceleration dV/dt Ranking"]
            D3["Hawkes Self-Exciting Point Process Cascade"]
        end

        subgraph CompE["Component E: Link Analysis & Network Topology"]
            E1["Heterogeneous Graph Builder (Users, Posts, Channels)"]
            E2["PageRank, Betweenness & HITS Centrality"]
            E3["Leiden Community & Polarization Modularity"]
            E4["Directed Cascade Trees & Spillover Matrix"]
        end

        subgraph MultiModal["Defense Multimodal Layer"]
            MM1["Qwen2.5-VL-7B (Memes, Video, Insignia, OCR)"]
            MM2["CIB Pairwise Delta-t & MinHash Astroturfing"]
            MM3["DISARM / MITRE TTP Influence Operation Mapping"]
        end
    end

    subgraph OutputLayer["4. Decision Support & Strategic Output"]
        DASH["Real-Time Intelligence Dashboard"]
        SITREP["Automated Military SITREP Generator (LLM)"]
        ALERT["Early Warning Alert Dispatcher (Alpha >= 1.0)"]
    end

    X_INGEST --> CLICKHOUSE
    TG_INGEST --> CLICKHOUSE
    IG_FB_INGEST --> CLICKHOUSE
    RD_YT_INGEST --> CLICKHOUSE

    CLICKHOUSE --> QDRANT
    CLICKHOUSE --> AnalyticsEngine
    QDRANT --> AnalyticsEngine

    AnalyticsEngine --> DASH
    AnalyticsEngine --> SITREP
    AnalyticsEngine --> ALERT
```

---

## 3. Detailed Component Architecture & "Why This vs. Alternatives"

---

### Component A: Continuous Data Collection & Timeline Management

#### Ingestion Capabilities:
* **X (Twitter):** Intercepts live authenticated/guest GraphQL queries via Playwright session persistence, capturing tweets, full conversation threads, retweets, quote tweets, and likers.
* **Telegram (Must-Have):** Native MTProto client (`Telethon`) connecting to public/private channels and supergroups, capturing forward chains (`fwd_from`), reactions, views, and discussion replies.
* **Instagram & Facebook:** Uses Osam's headless browser fallback engine to capture post carousels, media paths, liker arrays, and nested comments.
* **Reddit & YouTube:** Ingests subreddit submission trees, comment hierarchies, and downloads video audio tracks for transcription.

#### Database Architecture:
* **Storage Model:** Immutable, append-only time-series records partitioned by `(platform, toYYYYMM(timestamp_utc))` with primary sorting on `(timestamp_utc, platform, user_id)`.

#### Tradeoff & Technology Justification:

| Chosen Technology | Alternative Considered | Why We Chose It | Why We Rejected the Alternative |
| :--- | :--- | :--- | :--- |
| **ClickHouse (Time-Series OLAP)** | PostgreSQL / TimescaleDB / MongoDB | Columnar compression (up to 90% reduction), blazing aggregation speed over billions of timestamped rows, sub-millisecond sliding window queries. | MongoDB lacks columnar aggregations and collapses under heavy analytical queries; standard PostgreSQL struggles with high-throughput timeline aggregation. |
| **Telethon (Native MTProto Client)** | Official Telegram Bot API | Full access to scrape public/private broadcast channels, read forward histories, scrape user interaction pools, and capture user IDs without bot restrictions. | Telegram Bot API cannot read channels unless added as an admin; cannot track broad network interactions or scrape historical channels. |
| **Playwright + GraphQL Interception** | Official X Developer API | Zero cost, avoids rate-limiting tiers ($100-$5000/mo), extracts raw internal payloads containing complete liker pools and quote chains. | Official API is prohibitively expensive, severely rate-limited for research, and restricts historical search endpoints on lower tiers. |
| **Qdrant (Vector Database)** | Pinecone / ChromaDB | Local, air-gappable, Rust-based engine with native payload filtering on timestamps and metadata, high-throughput vector search. | Pinecone is cloud-only (violates defense air-gap requirements); ChromaDB suffers performance degradation at scales $> 1\text{M}$ vectors. |

---

### Component B: Multi-Dimensional Sentiment & Emotion Inference

Standard polarity ($[-1, +1]$) is uninformative for strategic audience intelligence. This component implements **fine-grained affective, sarcastic, and ideological decomposition**.

```mermaid
flowchart LR
    TEXT[Input Text String] --> PREPROC[Language & Code-Mix Normalization]
    PREPROC --> EMO[8-Spectrum Plutchik Emotion]
    PREPROC --> SARC[Dual-Encoder Sarcasm Incongruity]
    PREPROC --> STANCE[Target-Anchored Stance ABSA]
    
    EMO --> TS[Temporal Sentiment Waveform]
    SARC --> TS
    STANCE --> TS
    
    TS --> PELT[PELT Changepoint & Volatility Sigma]
```

#### Analytical Breakdown:
1. **Plutchik 8-Spectrum Emotion:** Evaluates *Anger, Disgust, Fear, Surprise, Sadness, Joy, Trust, Anticipation*. Co-occurrences of **Anger + Disgust + Fear** compute a real-time **Social Mobilization & Unrest Index**.
2. **Dual-Encoder Sarcasm Incongruity:**
   $$P(\text{sarcasm}) = \sigma\left(W \cdot [v_{\text{text}} \parallel v_{\text{context}} \parallel (v_{\text{text}} - v_{\text{context}})] + b\right)$$
   Computes the semantic distance between the text payload and the surrounding topic/bio context.
3. **Target-Anchored Stance Detection (ABSA):** Determines whether text is *Supportive*, *Against*, or *Neutral* toward specific target entities (e.g., military branches, policies, institutions).
4. **Temporal Fluctuation & Volatility Tracking:** Computes rolling sentiment waveforms $S_{\text{net}}(t)$ and Sentiment Volatility ($\sigma_{\text{sent}}$), running **PELT (Pruned Exact Linear Time)** changepoint detection to pinpoint narrative pivots.

#### Tradeoff & Technology Justification:

| Chosen Technology | Alternative Considered | Why We Chose It | Why We Rejected the Alternative |
| :--- | :--- | :--- | :--- |
| **CardiffNLP Twitter-RoBERTa + DeBERTa-v3** | VADER / TextBlob / Dictionary Models | Captures syntactic nuances, context, negations, idiomatic expressions, sarcasm, and cross-lingual semantics trained on social corpora. | VADER and TextBlob rely on static lexicons; fail on sarcasm, context shifts, informal slang, and modern geopolitical discourse. |
| **Fine-Tuned Local Transformer Pipeline** | Commercial LLM APIs (GPT-4 / Claude) | 100% air-gappable, zero data leakage, reproducible latency (5-15ms/item on GPU), cost-effective for millions of comments. | Commercial APIs incur massive recurring token costs, introduce network latency, and cannot run in classified/air-gapped defense networks. |
| **PELT Changepoint Algorithm** | Simple Rolling Moving Average | Mathematically identifies the exact inflection points in sentiment time-series with linear time complexity $\mathcal{O}(n)$. | Moving averages lag behind real-time shifts by design and introduce artificial smoothing that hides critical flash spikes. |

---

### Component C: Automated Demographic & Persona Profiling

Infers aggregate, anonymized follower demographics to determine **who is driving conversations**.

```mermaid
flowchart TD
    META[User Metadata & Bio] --> GEONER[spaCy GeoNER & GeoNames]
    META --> ESCO[ESCO / O*NET Embeddings]
    TIMESTAMPS[Lifetime Timestamps UTC] --> KDE[Circadian 24h Diurnal KDE]
    TEXT[Aggregated User Text] --> ROاگ[Multi-Task DeBERTa-v3]

    GEONER --> OUT_GEO[Geographic Coordinates]
    KDE --> OUT_TZ[Operational Timezone Offset]
    ESCO --> OUT_PROF[Professional Domain]
    ROاگ --> OUT_AGE[Age Bracket Gen Z / Millennial...]

    OUT_GEO --> DP[Differential Privacy Aggregator k-Anonymity]
    OUT_TZ --> DP
    OUT_PROF --> DP
    OUT_AGE --> DP
```

#### Analytical Breakdown:
* **Age Bracket Classification:** Evaluates vocabulary richness (Yule's $K$), slang frequency, syntax structure, and emoji syntax to predict: *Gen Z ($<24$), Millennial ($25-40$), Gen X ($41-55$), Boomer ($56+$)*.
* **Geographic Toponym Extraction & Coordinate Disambiguation:** Extracts locations from bio strings and post mentions, resolving colloquial place names against `GeoNames` gazetteers.
* **Circadian Operational Timezone Inference:** Fits a 24-hour diurnal probability density curve over timestamp history to calculate true UTC offset ($\text{UTC}-8$ to $\text{UTC}+12$).
* **Professional Domain & Persona Clustering:** Computes cosine similarity between bio embeddings and **ESCO / O*NET** occupational taxonomies (*Defense, Technology, Finance, Journalism, Government/Policy, Student*).

#### Tradeoff & Technology Justification:

| Chosen Technology | Alternative Considered | Why We Chose It | Why We Rejected the Alternative |
| :--- | :--- | :--- | :--- |
| **Circadian Diurnal KDE Timezone Modeling** | Stated Profile Location Only | Detects true operational timezone based on physical activity rhythms; unmasks sockpuppets falsely claiming domestic locations. | Stated profile locations are trivially spoofed by adversaries (e.g., bot farms setting location to "Washington, DC"). |
| **ESCO / O*NET Taxonomic Embeddings** | Keyword Matching in Bio | Handles non-standard job descriptions, slang titles, and contextual career indicators via semantic vector space. | Keyword matching fails on variations (e.g., "building autonomous drones" vs. "aerospace engineer"). |
| **spaCy GeoNER + GeoNames / libpostal** | Standard String Matching | Resolves administrative hierarchies, abbreviations, and multilingual toponyms with spatial coordinate bounding. | Generic string matching misinterprets ambiguous names (e.g., "Paris, Texas" vs. "Paris, France"). |

---

### Component D: Real-Time Trend & Topic Detection

Identifies, ranks, and forecasts emerging discussions chronologically.

```mermaid
flowchart LR
    STREAM[Stream of Scraped Posts] --> EMB[BGE-Large Dense Embeddings]
    EMB --> UMAP[Incremental UMAP Projection]
    UMAP --> HDBSCAN[Online HDBSCAN Clustering]
    HDBSCAN --> cTFIDF[Dynamic c-TF-IDF Keywords]
    
    cTFIDF --> RANK[Velocity & Acceleration Ranking]
    cTFIDF --> HAWKES[Hawkes Point Process Virality Predictor]
    
    HAWKES --> ALERT["Virality Early Warning (Alpha >= 1.0)"]
```

#### Analytical Breakdown:
1. **Online Dynamic BERTopic:** Projects document embeddings into lower-dimensional manifolds using incremental **UMAP**, clusters semantically related posts via **HDBSCAN**, and extracts evolving topic representations via **c-TF-IDF**.
2. **Trend Velocity ($V$) & Acceleration ($A$) Metrics:**
   $$V(T, t) = \frac{N(T, t) - N(T, t - \Delta t)}{\Delta t}, \quad A(T, t) = \frac{V(T, t) - V(T, t - \Delta t)}{\Delta t}$$
   $$\text{Trend Score} = w_1 \cdot V(T, t) + w_2 \cdot A(T, t) + w_3 \cdot \text{UniqueAuthorRatio} + w_4 \cdot \text{EngagementMultiplier}$$
3. **Hawkes Self-Exciting Process (Cascade Prediction):**
   $$\lambda(t) = \mu(t) + \sum_{t_i < t} \alpha \cdot e^{-\beta(t - t_i)}$$
   * $\alpha \ge 1.0$: Super-critical regime (exponential cascade/virality imminent).
   * $\alpha < 1.0$: Sub-critical regime (organic, decaying conversation).

#### Tradeoff & Technology Justification:

| Chosen Technology | Alternative Considered | Why We Chose It | Why We Rejected the Alternative |
| :--- | :--- | :--- | :--- |
| **BERTopic (c-TF-IDF + HDBSCAN)** | Traditional LDA (Latent Dirichlet Allocation) | Understands contextual sentence semantics, handles short noisy social posts, dynamically adapts cluster count without pre-setting $K$. | LDA treats text as an unordered bag-of-words; completely fails on short tweets/comments and requires knowing topic count $K$ in advance. |
| **Hawkes Point Process** | ARIMA / Simple Growth Curves | Mathematically models how individual social shares stimulate future shares (self-excitation); forecasts cascade branching ratio $\alpha$. | ARIMA assumes linear stationary time-series; cannot model sudden exponential social cascade physics. |
| **BGE-Large / MPNet Embeddings** | TF-IDF Vectorization | Deep semantic similarity matching across synonyms, paraphrases, and multi-lingual expressions. | TF-IDF cannot group semantically identical posts that use different vocabulary. |

---

### Component E: Link Analysis & Network Topology

Maps interaction graphs, identifies key influencers (KOLs), and tracks information diffusion across community boundaries.

```mermaid
graph TD
    subgraph ClusterA["Community Alpha (Polarized Enclave)"]
        KOL_A((Seed KOL A)) --> F1((User 1))
        KOL_A --> F2((User 2))
        F1 --> F3((User 3))
    end

    subgraph Brokerage["Information Bridges"]
        BRIDGE((Bridge Node / Gatekeeper))
    end

    subgraph ClusterB["Community Beta (Mainstream Discourse)"]
        KOL_B((Amplifier B)) --> M1((Journalist 1))
        KOL_B --> M2((Journalist 2))
    end

    KOL_A -- "Seeding (t0)" --> BRIDGE
    BRIDGE -- "Cross-Post Activation (t1)" --> KOL_B
    KOL_B -- "Mainstream Infection (t2)" --> M1
    KOL_B --> M2

    style KOL_A fill:#f96,stroke:#333,stroke-width:2px
    style BRIDGE fill:#f66,stroke:#333,stroke-width:3px
    style KOL_B fill:#69f,stroke:#333,stroke-width:2px
```

#### Analytical Breakdown:
1. **Heterogeneous Interaction Graph:** $G = (V, E)$, where $V = \{\text{Users, Posts, Channels, Hashtags}\}$ and $E = \{\text{Follows, Replies, Retweets/Forwards, Mentions, Likes}\}$.
2. **Strategic Centrality Metrics:**
   * **PageRank / Eigenvector:** Identifies authoritative opinion commanders.
   * **Betweenness Centrality:** Isolates *Bridge Nodes / Gatekeepers* connecting isolated ideological clusters to the broader ecosystem.
   * **HITS Algorithm:** Distinguishes content *Authorities* (trusted primary sources) from *Hubs* (active amplification distributors).
3. **Community Detection & Modularity:** Implements the **Leiden Algorithm** to maximize the modularity score ($Q$), mapping polarization and echo chamber formation over time.
4. **Directed Diffusion Trees & Spillover Matrix:** Reconstructs chronological transmission trees rooted at seed nodes and computes inter-community transition probabilities $M_{\text{spill}}(A \rightarrow B, \tau)$.

#### Tradeoff & Technology Justification:

| Chosen Technology | Alternative Considered | Why We Chose It | Why We Rejected the Alternative |
| :--- | :--- | :--- | :--- |
| **Leiden Algorithm** | Louvain Algorithm / K-Means | Guarantees well-connected, non-arbitrary community partitions and handles large graphs faster with no disconnected sub-communities. | Standard Louvain is prone to creating disconnected communities; K-Means fails completely on non-Euclidean graph topologies. |
| **cuGraph (GPU Accelerated Graph Analytics)** | Pure NetworkX (CPU) | Executes PageRank, Betweenness Centrality, and Louvain on millions of nodes in seconds on a GPU. | NetworkX is single-threaded CPU bound; calculating betweenness on $> 50\text{K}$ nodes takes hours. |
| **Betweenness Centrality & HITS** | Degree Centrality Only (Follower Count) | Pinpoints the real information gatekeepers and narrative bridges between factions. | High follower counts often reflect passive audiences or bot followings rather than true narrative brokerage power. |

---

## 4. Multimodal VLM Intelligence & Defense Extensions

```mermaid
flowchart LR
    MEDIA[Scraped Images, Infographics & Video .mp4] --> VLM[Qwen2.5-VL-7B-Instruct 4-bit AWQ]
    CONTEXT[Caption & Context Text] --> VLM
    VLM --> JSON[Structured Intelligence JSON Output]

    subgraph Capabilities[VLM Multi-Task Reasoning]
        direction TB
        C1[Subversive Meme Deconstruction & Sarcasm]
        C2[Native Chronological Multi-Frame Video Breakdown]
        C3[Weaponry, Gear & Insignia Zero-Shot Tagging]
        C4[Environmental & Architectural Visual GEOINT]
    end
    VLM --- Capabilities
```

### 1. Multimodal Reasoning with Qwen2.5-VL
* **Subversive Meme & Propaganda Analysis:** Simultaneously analyzes visual metaphors and overlaid text to decode sarcastic, hostile, or radicalizing dogwhistles that bypass standard keyword filters.
* **Native Chronological Video Inspection (`.mp4`):** Ingests video frame sequences directly to provide timestamped event chronologies (e.g., identifying when weapons are drawn, flags are raised, or specific tactical hand gestures occur).
* **Visual GEOINT:** Identifies environmental signatures (architectural styles, electrical grid types, license plate formats, vegetation).

### 2. Coordinated Inauthentic Behavior (CIB) & Astroturfing
* Evaluates pairwise message delta ($\Delta t = |t_i - t_j|$) and MinHash/LSH text similarity to detect automated botnet amplification rings.

### 3. DISARM Matrix Mapping (Defense Standard)
* Automatically classifies detected campaigns against DISARM TTPs:
  * **T0048:** Manufacture Inauthentic Outrage
  * **T0015:** Exploit Social Cleavages
  * **T0043:** Distort Legitimate Facts

#### Tradeoff & Technology Justification:

| Chosen Technology | Alternative Considered | Why We Chose It | Why We Rejected the Alternative |
| :--- | :--- | :--- | :--- |
| **Qwen2.5-VL-7B-Instruct** | Legacy Stack (YOLOv8 + PaddleOCR + ResNet) | Unified cognitive reasoning; understands the interplay between image, text, sarcasm, and geopolitical nuance in a single pass. | Legacy modular pipelines cannot interpret context, sarcasm, or visual metaphors; YOLO requires custom retraining for every new insignia. |
| **Qwen2.5-VL (Open Weights)** | OpenAI GPT-4V / Google Gemini API | 100% locally deployable in secure, air-gapped environments; zero third-party data transmission; zero API token costs. | Commercial APIs cannot be deployed in classified/defense environments and introduce high per-image operating costs. |

---

## 5. Technology Stack & Comprehensive Tradeoff Matrix

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ Ingestion Layer:      Playwright, Telethon (MTProto), PRAW, httpx, asyncio               │
│ Database & OLAP:      ClickHouse (Columnar Time-Series), Qdrant (Vector Search)         │
│ NLP & Sentiment:      CardiffNLP Twitter-RoBERTa, DeBERTa-v3, SetFit, Detoxify          │
│ Demographics:         spaCy (GeoNER), GeoNames Gazetteer, fasttext, scikit-learn        │
│ Topics & Trends:      BERTopic, Incremental UMAP, HDBSCAN, Hawkes Process (tick)        │
│ Graph & Networks:     cuGraph (GPU), NetworkX, igraph, Pyvis                            │
│ Multimodal VLM:       Qwen2.5-VL-7B-Instruct (via vLLM / AWQ 4-bit)                     │
│ Orchestration:        Celery / Redis Queue + FastAPI Backend                            │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Hardware Requirements & Deployment Sizing

To ensure deterministic performance across prototype, tactical, and enterprise tiers, the hardware specifications are structured as follows:

### Tier 1: Minimum Hackathon / Edge Prototype Spec
*Designed for single-machine deployment, local development, and demonstration with batch testing.*

* **GPU:** $1\times$ NVIDIA RTX 3060 / 4060 Ti ($12\text{GB} - 16\text{GB}$ VRAM).
* **CPU:** 8 Cores (AMD Ryzen 7 / Intel Core i7).
* **RAM:** $32\text{GB}$ DDR4 / DDR5.
* **Storage:** $500\text{GB}$ NVMe M.2 SSD ($> 3,500\text{ MB/s}$ read/write).
* **VRAM Allocation Budget (16GB VRAM):**
  * `Qwen2.5-VL-7B` (4-bit AWQ / GGUF): ~6.5 GB VRAM.
  * `Twitter-RoBERTa-Emotion` + `DeBERTa-v3`: ~2.5 GB VRAM.
  * `BGE-Large Embeddings`: ~1.8 GB VRAM.
  * PyTorch Dynamic Workspace / CUDA Overhead: ~3.0 GB VRAM.
* **Throughput Capacity:** ~25–40 posts + media files analyzed per minute.

---

### Tier 2: Recommended Tactical Workstation Spec (Target Deployment)
*Designed for continuous multi-platform ingestion, live graph construction, and high-throughput real-time stream processing.*

* **GPU:** $1\times$ NVIDIA RTX 4090 or RTX A6000 ($24\text{GB} - 48\text{GB}$ VRAM).
* **CPU:** 16 Cores / 32 Threads (AMD Ryzen 9 7950X / Intel Core i9-14900K).
* **RAM:** $64\text{GB} - 128\text{GB}$ DDR5 ($5600\text{ MHz}$).
* **Storage:** $2\text{TB}$ NVMe PCIe 4.0 SSD ($> 7,000\text{ MB/s}$).
* **VRAM Allocation Budget (24GB VRAM):**
  * `Qwen2.5-VL-7B-Instruct` (FP16 / AWQ via vLLM PagedAttention): ~10.0 GB VRAM.
  * `RoBERTa Emotion` + `DeBERTa-v3 ABSA` (Batched inference): ~4.0 GB VRAM.
  * `BGE-Large` Embedding Service: ~2.0 GB VRAM.
  * `cuGraph` GPU Graph Topology Engine: ~4.0 GB VRAM.
  * System Reserve & CUDA Buffers: ~4.0 GB VRAM.
* **Throughput Capacity:** ~150–250 posts + media files analyzed per minute.

---

### Tier 3: Enterprise / Defense Command Cluster Spec
*Designed for nation-scale multi-platform monitoring, handling millions of daily messages, real-time cascade forecasting, and multi-user analyst dashboards.*

* **Compute Nodes:** $2\times$ Dedicated GPU Servers.
  * **Node 1 (Inference Server):** $2\times$ NVIDIA A100 ($80\text{GB}$ PCIe) or $2\times$ H100 ($80\text{GB}$).
    * Runs `Qwen2.5-VL-72B-Instruct` (Tensor Parallelism = 2) for deep geopolitical forensic breakdown + batched RoBERTa/DeBERTa inference.
  * **Node 2 (Data & Graph Server):** $1\times$ NVIDIA A100 ($80\text{GB}$) + 64-Core AMD EPYC CPU + $256\text{GB}$ ECC RAM.
    * Runs ClickHouse OLAP cluster, Qdrant distributed vector search, and GPU-accelerated cuGraph graph processing for $> 10\text{M}$ nodes.
* **Storage:** $8\text{TB} - 16\text{TB}$ Enterprise NVMe U.2 RAID-10.
* **Throughput Capacity:** $> 1,500 - 3,000$ posts + media files analyzed per minute in real-time.
