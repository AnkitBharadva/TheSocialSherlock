# Defense-Grade OSINT & Multimodal Social Media Intelligence Blueprint

## Executive Overview
This document outlines the complete architectural design and methodology for layering advanced defense-grade analytics on top of the **Osam** social media intelligence scraper (supporting X/Twitter, Instagram, and Facebook).

The system transforms raw streams of unstructured text, timestamps, network interactions (likers, comments, replies), and downloaded media assets (`.mp4` videos, images, GIFs) into actionable **Situational Awareness (SA)**, **Cognitive Warfare Detection**, and **Threat Intelligence**.

---

## 1. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Ingestion["1. Osam Ingestion Layer"]
        OSAM["Osam Scraper Engine"]
        RAW_JSON["Structured JSON (Posts, Comments, Likers)"]
        MEDIA_CACHE["Media Assets (.mp4, .jpg, .gif)"]
        OSAM --> RAW_JSON
        OSAM --> MEDIA_CACHE
    end

    subgraph Analytics["2. Multimodal Analytics Core"]
        direction TB
        subgraph NLP_COG["Cognitive & Affective (NLP)"]
            COG1["Fine-Grained Emotion (8-Spectrum)"]
            COG2["Aspect-Based Stance (ABSA)"]
            COG3["Toxicity & Violent Incitement"]
            COG4["Psycholinguistics (LIWC)"]
        end
        subgraph TEMP_VEL["Temporal & Velocity Analysis"]
            TEM1["Circadian Timezone Fingerprint"]
            TEM2["Kleinberg Burst Detection"]
            TEM3["CIB Synchronization Delta-t"]
            TEM4["Cross-Platform Lead-Lag"]
        end
        subgraph VLM_CORE["Multimodal VLM Intelligence"]
            VLM1["Qwen2.5-VL Tactical Inspection"]
            VLM2["Meme & Propaganda Deconstruction"]
            VLM3["Video Frame-by-Frame Reasoning"]
            VLM4["Visual GEOINT & Insignia Tagging"]
        end
        subgraph GRAPH_INT["Graph & Social Network (SNA)"]
            SNA1["Betweenness & Bridge Detection"]
            SNA2["Louvain Community Segmentation"]
            SNA3["Bipartite Co-Amplification Rings"]
        end
        subgraph ATTRIB["Attribution & Info-Ops"]
            ATT1["Authorship Stylometry (DNA)"]
            ATT2["DISARM TTP Matrix Mapping"]
            ATT3["Cross-Platform Persona Linkage"]
        end
    end

    subgraph Synthesis["3. Threat Scoring & Fusion"]
        FUSION["Composite Threat Index (0-100)"]
        SITREP["Automated LLM SITREP Generator"]
        ALERT["Early Warning Alert Dispatcher"]
    end

    RAW_JSON --> NLP_COG
    RAW_JSON --> TEMP_VEL
    RAW_JSON --> GRAPH_INT
    RAW_JSON --> ATTRIB
    MEDIA_CACHE --> VLM_CORE

    NLP_COG --> FUSION
    TEMP_VEL --> FUSION
    VLM_CORE --> FUSION
    GRAPH_INT --> FUSION
    ATTRIB --> FUSION

    FUSION --> SITREP
    FUSION --> ALERT
```

---

## 2. Pillar 1: Cognitive, Affective & Threat Sentiment Analysis

Standard positive/negative polarity is inadequate for national security and defense applications. The system utilizes multi-dimensional cognitive, ideological, and risk modeling.

### A. Fine-Grained Emotion & Social Unrest Index
* **Emotion Taxonomy:** Classify every post, comment, and reply across Plutchik’s 8 primary emotion vectors (*Anger, Disgust, Fear, Surprise, Sadness, Joy, Trust, Anticipation*).
* **Unrest Metric:** Co-occurrences of **Anger + Disgust + Fear** are weighted to compute a real-time **Mobilization / Unrest Propensity Score ($0.0 - 1.0$)**.
* **Recommended Models:** `cardiffnlp/twitter-roberta-base-emotion`, fine-tuned `xlm-roberta-large` for cross-lingual coverage.

### B. Target-Anchored Aspect-Based Sentiment Analysis (ABSA)
* Isolates sentiment directed toward specific institutions, armed forces, government bodies, or minority groups rather than generic post-level sentiment.
* *Example:* "Our soldiers fought heroically, but the ministry failed the procurement."
  * **Target: Soldiers** $\rightarrow$ Positive ($+0.95$)
  * **Target: Ministry** $\rightarrow$ Negative ($-0.88$)
* **Technique:** `SetFit-ABSA` or Zero-Shot token classification with `DeBERTa-v3-large`.

### C. Threat, Toxicity & Incitement Triage
* Automated categorization into defense risk buckets:
  1. **Direct Threat / Incitement to Violence:** Targeting personnel, infrastructure, or bases.
  2. **Dehumanizing Propaganda / Othering:** Precursor language to sectarian/ethnic conflict.
  3. **Operational Security (OPSEC) Leakage:** Leaks of troop movements, hardware locations, or personnel IDs.
* **Technique:** `Detoxify` (Multilingual BERT) + Custom LoRA adapters trained on extremist threat lexicons.

### D. Code-Mixed & Dialect Normalization
* Threat actors communicate in code-mixed slang (*Hinglish, Arabizi, Taglish, Cyrillic slang, l33tspeak, and dogwhistles*).
* **Technique:** Pre-tokenization normalization pipeline utilizing `sentence-transformers/LaBSE` and phonetic transliteration dictionaries to capture intent without losing dialect nuance.

---

## 3. Pillar 2: Temporal, Circadian & Operational Velocity Analysis

Temporal intelligence reveals **who operates behind anonymous accounts**, **when campaigns launch**, and **whether engagement is synthetic**.

| Temporal Vector | Algorithmic Approach | Defense Objective |
| :--- | :--- | :--- |
| **Circadian Timezone Fingerprinting** | Kernel Density Estimation (KDE) over timestamp distributions across 24 hours (UTC) and 7 days. | Unmask the true operational timezone of sockpuppets/state actors claiming to be domestic citizens. |
| **Kleinberg Burst Detection** | Modeled as an infinite-state automaton tracking transition rates between normal and burst states. | Detect sudden narrative spikes, coordinated flash-mobs, or breaking kinetic events in real time. |
| **CIB Synchronization ($\Delta t$)** | Pairwise timestamp difference matrix ($\Delta t = \|t_i - t_j\|$) across accounts sharing duplicate or near-duplicate messages. | Uncover automated bot farms where hundreds of accounts execute payloads within sub-second intervals. |
| **Automation & Shift Cadence** | Lomb-Scargle Periodogram and Fourier Analysis. | Distinguish cron-like automated scripts (every 15 min) from human troll-farm shift handovers (e.g., 08:00–18:00 UTC+3). |
| **Cross-Platform Lead-Lag** | Dynamic Time Warping (DTW) and Granger Causality testing across X, Instagram, and Facebook. | Determine origin point and diffusion velocity across platforms (e.g., seeded on X $\rightarrow$ amplified on FB $\rightarrow$ meme on IG). |

---

## 4. Pillar 3: Social Network Analysis (SNA / GraphINT)

Utilizing `UserProfile`, `Post`, `Comment`, `Reply`, and `Liker` entities to build comprehensive social interaction graphs.

```mermaid
graph LR
    U1((Author)) -- Posted --> P1[Post]
    P1 -- Liked By --> L1((Liker 1))
    P1 -- Liked By --> L2((Liker 2))
    P1 -- Commented By --> C1((Commenter 1))
    C1 -- Replied To --> C2((Commenter 2))
    U2((Amplifier)) -- Quoted/Shared --> P1
    
    style U1 fill:#f96,stroke:#333,stroke-width:2px
    style P1 fill:#69f,stroke:#333,stroke-width:2px
    style U2 fill:#f66,stroke:#333,stroke-width:2px
```

### A. Centrality & Strategic Node Prioritization
* **Betweenness Centrality:** Identifies *Bridge Nodes / Information Brokers* linking radical fringe clusters to mainstream audiences.
* **PageRank & Eigenvector Centrality:** Ranks primary amplification hubs and key opinion commanders.
* **In/Out Degree Disparity:** High out-degree with zero in-degree flags automated broadcast bots.

### B. Community Segmentation & Echo Chambers
* **Louvain & Leiden Community Detection:** Partitions the network into modular ideological enclaves.
* **Modularity Score ($Q$):** Measures societal polarization levels and tracking polarization velocity over time.

### C. Astroturfing & Co-Amplification Rings
* Construct a bipartite **User-Post Graph** projected onto a **User-User Co-Interaction Matrix**.
* High Jaccard similarity between accounts interacting with the exact same sets of obscure posts within tight timeframes isolates organized influence cells.

---

## 5. Pillar 4: Multimodal Vision-Language Model (VLM) Intelligence

Modern Vision-Language Models (specifically **Qwen2.5-VL**) replace fragmented legacy pipelines (YOLO + OCR + classifiers) with unified end-to-end cognitive reasoning.

```mermaid
flowchart LR
    MEDIA[Media Assets .mp4 / .jpg] --> VLM[Qwen2.5-VL Cognitive Engine]
    CONTEXT[Post Caption + Scraped Context] --> VLM
    VLM --> JSON[Structured Tactical Intelligence JSON]
    
    subgraph Reasoning[VLM Internal Reasoning]
        direction TB
        R1[Multilingual OCR & Script Translation]
        R2[Subversive Meme / Sarcasm Decoding]
        R3[Tactical Gear & Weaponry Identification]
        R4[Visual Geolocation Clues GEOINT]
        R5[Chronological Multi-Frame Video Breakdown]
    end
    VLM --- Reasoning
```

### A. Core VLM Capabilities for Defense

1. **Subversive Meme & Propaganda Deconstruction:**
   * Simultaneously processes visual metaphors, background imagery, and overlaid typography.
   * Decodes political caricatures, veiled dogwhistles, and hate symbols that bypass text keyword filters.

2. **Native Video Chronological Inspection (`.mp4`):**
   * Processes dynamic FPS frame sequences directly from downloaded video files.
   * Produces timestamped event chronologies (e.g., identifying when weapons are drawn, specific slogans chanted, or tactical maneuvers executed).

3. **Visual Geolocation (GEOINT):**
   * Extracts environmental forensic indicators: architectural patterns, electrical grid structures, road signage, vehicle license plate formats, vegetation, and terrain.

4. **Hardware, Weaponry & Uniform Recognition:**
   * Zero-shot identification of small arms, military vehicle types, tactical gear classes, camouflage patterns, armbands, and prohibited insignia.

### B. Standardized VLM Output Schema (Pydantic / JSON)

```json
{
  "media_id": "3938949549666827313_0",
  "media_type": "video",
  "threat_score": 85,
  "classification": {
    "is_propaganda": true,
    "disinformation_technique": "Manufactured Outrage (DISARM T0048)",
    "violent_incitement": true,
    "target_entity": "Armed Forces Procurement Division"
  },
  "visual_intelligence": {
    "detected_equipment": ["Unmarked UAV Quadcopter", "Tactical Vest Type-III", "Smoke Munition"],
    "insignia_or_patches": ["Faction emblem on tactical helmet"],
    "scene_type": "Nighttime perimeter fence breach attempt"
  },
  "text_in_media_ocr": "Zero hour 02:00 - Convergence at Sector 4",
  "video_chronology": [
    {"timestamp": "00:12-00:25", "event": "Assembly of 8 individuals in matching dark tactical uniforms"},
    {"timestamp": "00:48", "event": "Deployment of drone reconnaissance asset"}
  ],
  "geoint_clues": {
    "terrain": "Arid border zone, reinforced security perimeter",
    "probable_region": "Western Sector Border Zone"
  },
  "executive_summary": "Coordinated mobilization call depicting tactical reconnaissance against border infrastructure."
}
```

---

## 6. Pillar 5: Narrative & Information Warfare Analysis (DISARM Framework)

```mermaid
flowchart TD
    TEXT[Corpus of Posts & Transcripts] --> EMB[Dense Embeddings BGE / MPNet]
    EMB --> UMAP[UMAP Dimensionality Reduction]
    UMAP --> HDBSCAN[HDBSCAN Clustering]
    HDBSCAN --> BERTopic[Dynamic Temporal Topic Evolution]
    BERTopic --> DISARM[DISARM TTP Classification]
```

### A. Dynamic Topic & Narrative Evolution
* **BERTopic with Temporal Modeling:** Automatically isolates emerging narrative clusters without predefined keyword lists.
* **Lifecycle Tracking:** Quantifies narrative stages (*Seeding $\rightarrow$ Incubation $\rightarrow$ Coordinated Surge $\rightarrow$ Mainstream Penetration $\rightarrow$ Decay*).

### B. Copypasta & Narrative Cloning Detection
* State-backed psychological operations deploy identical or near-identical talking points across distributed troll accounts.
* **Technique:** **MinHash / Locality-Sensitive Hashing (LSH)** combined with cosine similarity thresholds on sentence embeddings to cluster synthetic copypasta campaigns.

### C. DISARM (Disinformation Analysis & Response Management) Mapping
* Classifies detected influence operations against standardized defense TTPs:
  * **T0048:** Manufacture Inauthentic Outrage.
  * **T0015:** Exploit Existing Social Cleavages.
  * **T0043:** Distort Legitimate Facts / Recontextualize Media.
  * **T0088:** Flooding the Information Space (Denial of Attention).

---

## 7. Pillar 6: Authorship Stylometry & Identity Resolution

Adversaries operate multi-account networks across platforms to mitigate takedowns and simulate consensus.

### A. Authorship Stylometry (Linguistic DNA)
* Extracts subconscious psycholinguistic writing features:
  * Character and word n-gram frequency distributions.
  * Punctuation syntax (spacing before punctuation, multiple exclamation marks, ellipsis usage).
  * Emoji combinations and syntactic placement.
  * Vocabulary richness metrics (Yule’s Characteristic $K$, Simpson’s Diversity Index $D$).
* **Defense Objective:** Attribute anonymous sockpuppet accounts on X, Facebook, and Instagram to the same physical operator.

### B. Multi-Modal Profile Resolution
* Evaluates cross-platform composite matching scores:
  * Alias similarity (Jaro-Winkler / Levenshtein distance on `username` and `full_name`).
  * Bio vector embedding cosine similarity.
  * Profile picture facial embedding vector matching via `InsightFace` / `ArcFace`.

---

## 8. Pillar 7: Geospatial & Toponym Intelligence (GEOINT)

```mermaid
flowchart LR
    TEXT[Captions & Comments] --> NER[GeoNER Toponym Extraction]
    NER --> DISAMB[GeoNames / OSM Coordinate Disambiguation]
    DISAMB --> HEATMAP[Regional Tension & Threat Heatmap]
```

* **Toponym Extraction (GeoNER):** Identifies mentions of bases, checkpoints, administrative buildings, strategic bridges, and border regions.
* **Coordinate Disambiguation:** Resolves colloquial and dialect place names against the `GeoNames` database.
* **Choropleth Heatmapping:** Aggregates threat scores, narrative volume, and sentiment geographically to highlight regional escalation zones.

---

## 9. Pillar 8: Composite Threat Scoring & Automated SITREP Engine

### A. Composite Threat Formulation

$$\text{Threat Index} = w_1 \cdot S_{\text{threat}} + w_2 \cdot V_{\text{burst}} + w_3 \cdot C_{\text{inauthentic}} + w_4 \cdot I_{\text{centrality}} + w_5 \cdot M_{\text{vlm\_risk}}$$

Where:
* $S_{\text{threat}}$ = Toxic/violent incitement score ($0-100$)
* $V_{\text{burst}}$ = Temporal velocity burst multiplier ($0-100$)
* $C_{\text{inauthentic}}$ = Coordinated inauthentic behavior confidence ($0-100$)
* $I_{\text{centrality}}$ = Network centrality & reach weight ($0-100$)
* $M_{\text{vlm\_risk}}$ = VLM visual threat & weaponry assessment ($0-100$)

### B. Alert Tiers
* **Threat Score $\ge 85$:** Immediate Alert (P1) — Active physical mobilization, direct operational threats, or massive coordinated botnet attack.
* **Threat Score $60 - 84$:** Monitored (P2) — Coordinated influence campaign, synthetic amplification, or emerging disinformation narrative.
* **Threat Score $< 60$:** Ambient (P3) — Routine organic chatter.

### C. Automated Intelligence SITREP Generation
Feed top anomalous clusters, high-threat posts, network graphs, and VLM findings into an air-gapped LLM (e.g., `Llama-3-70B-Instruct` or `Command-R+`) with strict military reporting templates:
1. **Executive Threat Assessment & Current Level**
2. **Dominant Adversarial Narratives & Tactical Objectives**
3. **Primary Targeted Entities & Critical Infrastructure**
4. **Identified Infrastructure & Amplification Botnets**
5. **Key Influencers, Seed Accounts & Attribution Leads**
6. **Recommended Counter-Measures & Warning Indicators**

---

## 10. Technical Stack & Hardware Sizing

### A. Component Mapping

| Domain | Technology / Libraries |
| :--- | :--- |
| **Multimodal Vision-Language** | `Qwen2.5-VL-7B-Instruct` / `Qwen2.5-VL-72B`, `vLLM`, `SGLang` |
| **NLP & Emotion** | `transformers`, `spacy`, `setfit`, `detoxify`, `sentence-transformers` |
| **Topic & Disinformation** | `bertopic`, `umap-learn`, `hdbscan`, `datasketch` (MinHash/LSH) |
| **Graph & Networks (SNA)** | `networkx`, `cugraph` (GPU accelerated), `pyvis`, `neo4j` |
| **Audio Processing** | `faster-whisper` (Large-v3), `pyannote.audio` |
| **Time-Series & Velocity** | `scipy`, `statsmodels`, `ruptures` (Change-point detection) |
| **Storage & Vector Search** | `duckdb`, `clickhouse`, `milvus` / `qdrant` |

### B. Hardware Deployment Profiles

* **Tactical / Edge Profile (Single Workstation):**
  * GPU: $1\times$ NVIDIA RTX 4090 (24GB VRAM) or RTX 3090.
  * Engine: `Qwen2.5-VL-7B-Instruct` (4-bit AWQ via vLLM) + `faster-whisper` + `SetFit`.
  * Throughput: ~25–40 posts + media files per minute.
* **Command / Enterprise Profile (Multi-GPU Server):**
  * GPU: $4\times$ NVIDIA A100 (80GB) or $4\times$ H100.
  * Engine: `Qwen2.5-VL-72B` (Tensor Parallelism = 4) + Full-scale CuGraph + Real-time Streaming Pipeline.
  * Throughput: ~500–1,000 posts + media files per minute.
