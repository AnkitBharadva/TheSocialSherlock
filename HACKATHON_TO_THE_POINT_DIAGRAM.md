# SOCIAL SHERLOCK: END-TO-END TECHNICAL ARCHITECTURE

```
====================================================================================================================
                          SOCIAL SHERLOCK: END-TO-END TECHNICAL ARCHITECTURE
====================================================================================================================

┌──────────────────────────────────────────────────────┐    ┌──────────────────────────────────────────────────────┐
│ 0A. ON-DEMAND ANALYST FRONT DOOR                     │    │ 0B. 24/7 AUTONOMOUS AUTO-FETCHING TREND RADAR        │
│ Analyst inputs Topic / Target Keyword Query          │    │ Continuous Crawlers across News RSS & Social         │
└──────────────────────────┬───────────────────────────┘    │ Rolling 24h                                          │
                           │                                └──────────────────────────┬───────────────────────────┘
                           ▼                                                           │ (Auto-Detected Spikes)
┌──────────────────────────────────────────────────────┐    ┌──────────────────────────────────────────────────────┐
│ 1A. AGENTIC ENTITY & HANDLE RESOLUTION               │    │ 1B. HUMAN APPROVAL GATE (RESPONSIBLE AI HITL)        │
│ • Disambiguates Homonyms, Targets & Parodies         │    │ • Analyst reviews & confirms target handles          │
│ • Discovers Target Handles & Telegram Vectors        │    │ • Prevents collateral scraping / false leads         │
└──────────────────────────┬───────────────────────────┘    └──────────────────────────┬───────────────────────────┘ (Analyst confirms auto-fetched spike or ad-hoc query)
                           │                                                           │ Approved Query Plan
                           └───────────────────────────────────────────────────────────┴────────────────────────────
                                                         │
                                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. TRI-MODE INGESTION FLEET ( Multi-Platform Stealth Swarm)                                                      │
├─────────────────────────────────────┬──────────────────────────────────────┬─────────────────────────────────────┤
│ MODE A: RAPID INTEL ENGINE          │ MODE B: N-DAY TEMPORAL SLICER        │ MODE C: OSAM STEALTH FLEET          │
│ • Fast Google News RSS & Reddit     │ • Time based Micro-Partitions        │ • Headless Anti-Fingerprint Swarm   │
│                                     │ • Date-Bounded Queries (after/bef)   │                                     │
│ • Real-Time Threat Signal Spike     │                                      │ • Full Nested Comments & Media Stream │
└─────────────────────────────────────┴──────────────────────────────────────┴─────────────────────────────────────┘
                                                         │ Unified Raw Candidate Streams (Text, Audio, Video & Images)
                                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 3. COMMAND & CONTROL API GATEWAY & PIPELINE CONTROLLER                                                           │
│ FastAPI ASGI Core                                                                                                │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                         │ Clean Disambiguated Candidates & Harvested Media Streams
                                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 4. COGNITIVE FORENSICS, DeBERTa-v3 NLP & MULTIMODAL ENGINES                                                      │
├─────────────────────────────────────┬──────────────────────────────────────┬─────────────────────────────────────┤
│ ASTROTURF BOTNET DETECTOR           │ FINE-TUNED DeBERTa-v3 NLP ENGINE     │ MULTIMODAL VLM & TEMPORAL ENGINE    │
│                                     │ • Contextual Stance & Emotion Vector │ • Audio STT: Whisper Speech-to-Text │
│ • Bot Discount: Wi <= 0.15          │   E = [Supp, Agst, Exct, Anx, Sarc]  │   transcribes podcast & video audio │
│ • Hybrid Near-Duplicate:            │ • Fine-Tuned Sentiment & Toxicity    │ • Vision VLM: Qwen 3-VL (4B) for    │
│   SimHas + Qdrant 384-Dim Cosine    │   Classification                     │   meme OCR & video frame forensics  │
│                                     │ • Emoji Dissonance Sarcasm Invert    │ • Temporal Velocity and Viral Half-Life │
│ • MD5 Exact Hash Pre-Filter         │                                      │                                     │
└─────────────────────────────────────┴──────────────────────────────────────┴─────────────────────────────────────┘
                                                         │ Structured Analytics & Coordinated Graph Edges
                                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 5. SOVEREIGN TRI-DATABASE VAULT (100% On-Premise Air-Gapped // Zero Cloud Leakage)                               │
├─────────────────────────────────────┬──────────────────────────────────────┬─────────────────────────────────────┤
│ POSTGRESQL 16 ENTERPRISE            │ FALKORDB GRAPH ENGINE (:6379)        │ QDRANT VECTOR DATABASE (:6333)      │
│ • Relational ACID Master Vault      │ • Louvain Community Clustering on    │ • 384-Dim all-MiniLM-L6-v2 Vectors  │
│ • Full Dossiers, Posts, Comments    │   Coordinated Edges:                 │ • HNSW Cosine Distance Index        │
│ • Cryptographic Evidence Trail      │   (Co-posting , Shared text          │ • Contextual Semantic Deduplication │
│ • JSONB Indexed Temporal Curves     │    SimHash, Co-Retweets)             │ • Air-Gapped RAG Dossier Retrieval  │
└─────────────────────────────────────┴──────────────────────────────────────┴─────────────────────────────────────┘
                                                         │ Real-Time Streaming Telemetry
                                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 6. EXECUTIVE COMMAND HUD                                                                                         │
│ Interactive Cytoscape Network Graph  •  Live Z-Score Radar  •  PDF Dossier Generator                             │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                         │
                                                         ▼
====================================================================================================================
 7. OPERATIONAL DELIVERABLES // WHAT THE ANALYST GETS:
 • Flagged Inauthentic Accounts   : Accounts mathematically discounted (W_i <= 0.15) & identified as bot brigade.
 • Emotion AND STANCE Curves      : Chronological evolution of Supportive, Against, Excitement, Anxiety & Sarcasm.
 • Coordinated Botnet Ring Graph  : FalkorDB cluster visualization proving coordinated inauthentic timing & text.
 • Multimodal Threat Intelligence : Whisper spoken dialogue transcripts + Qwen 3-VL (4B) meme OCR & frame forensics.
 • Verified Evidence Dossier      : Instant intelligence dossier with cryptographic verification & chain of custody.
====================================================================================================================
```

## 2. Mermaid Flowchart Diagram

```mermaid
flowchart TD
    classDef box fill:#131a2a,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;
    classDef hitl fill:#131a2a,stroke:#34d399,stroke-width:2px,color:#f8fafc;
    classDef cog fill:#131a2a,stroke:#fbbf24,stroke-width:2px,color:#f8fafc;
    classDef db fill:#131a2a,stroke:#a855f7,stroke-width:2px,color:#f8fafc;
    classDef out fill:#0f172a,stroke:#f43f5e,stroke-width:2px,color:#f8fafc;

    subgraph S0["FRONT DOOR & RESPONSIBLE AI"]
        D0A["0A. ON-DEMAND ANALYST FRONT DOOR<br/>Analyst inputs Topic / Target Keyword Query"]:::box
        D0B["0B. 24/7 AUTONOMOUS AUTO-FETCHING TREND RADAR<br/>Continuous Crawlers across News RSS & Social<br/>Rolling 24h"]:::box
        D1A["1A. AGENTIC ENTITY & HANDLE RESOLUTION<br/>• Disambiguates Homonyms, Targets & Parodies<br/>• Discovers Target Handles & Telegram Vectors"]:::box
        D1B["1B. HUMAN APPROVAL GATE (RESPONSIBLE AI HITL)<br/>• Analyst reviews & confirms target handles<br/>• Prevents collateral scraping / false leads"]:::hitl
        D0A --> D1A --> D1B
        D0B -->|"Auto-Detected Spikes"| D1B
    end

    subgraph S1["2. TRI-MODE INGESTION FLEET ( Multi-Platform Stealth Swarm)"]
        direction LR
        M_A["MODE A: RAPID INTEL ENGINE<br/>• Fast Google News RSS & Reddit<br/>• Real-Time Threat Signal Spike"]:::box
        M_B["MODE B: N-DAY TEMPORAL SLICER<br/>• Time based Micro-Partitions<br/>• Date-Bounded Queries (after/bef)"]:::box
        M_C["MODE C: OSAM STEALTH FLEET<br/>• Headless Anti-Fingerprint Swarm<br/>• Full Nested Comments & Media Stream"]:::box
    end

    subgraph S2["3. COMMAND & CONTROL API GATEWAY & PIPELINE CONTROLLER"]
        GW["FastAPI ASGI Core"]:::box
    end

    subgraph S3["4. COGNITIVE FORENSICS, DeBERTa-v3 NLP & MULTIMODAL ENGINES"]
        direction LR
        C1["ASTROTURF BOTNET DETECTOR<br/>• Bot Discount: Wi &le; 0.15<br/>• Hybrid Near-Duplicate: SimHas + Qdrant 384-Dim Cosine<br/>• MD5 Exact Hash Pre-Filter"]:::cog
        C2["FINE-TUNED DeBERTa-v3 NLP ENGINE<br/>• Contextual Stance & Emotion Vector E = [Supp, Agst, Exct, Anx, Sarc]<br/>• Fine-Tuned Sentiment & Toxicity Classification<br/>• Emoji Dissonance Sarcasm Invert"]:::cog
        C3["MULTIMODAL VLM & TEMPORAL ENGINE<br/>• Audio STT: Whisper Speech-to-Text transcribes podcast & video audio<br/>• Vision VLM: Qwen 3-VL (4B) for meme OCR & video frame forensics<br/>• Temporal Velocity and Viral Half-Life"]:::cog
    end

    subgraph S4["5. SOVEREIGN TRI-DATABASE VAULT (100% On-Premise Air-Gapped // Zero Cloud Leakage)"]
        direction LR
        DB1["POSTGRESQL 16 ENTERPRISE<br/>• Relational ACID Master Vault<br/>• Full Dossiers, Posts, Comments<br/>• Cryptographic Evidence Trail<br/>• JSONB Indexed Temporal Curves"]:::db
        DB2["FALKORDB GRAPH ENGINE (:6379)<br/>• Louvain Community Clustering on Coordinated Edges:<br/>(Co-posting , Shared text SimHash, Co-Retweets)"]:::db
        DB3["QDRANT VECTOR DATABASE (:6333)<br/>• 384-Dim all-MiniLM-L6-v2 Vectors<br/>• HNSW Cosine Distance Index<br/>• Contextual Semantic Deduplication<br/>• Air-Gapped RAG Dossier Retrieval"]:::db
    end

    subgraph S5["6. EXECUTIVE COMMAND HUD"]
        HUD["Interactive Cytoscape Network Graph • Live Z-Score Radar • PDF Dossier Generator"]:::box
    end

    subgraph S6["7. OPERATIONAL DELIVERABLES // WHAT THE ANALYST GETS"]
        DEL["• Flagged Inauthentic Accounts : Accounts mathematically discounted (W_i &le; 0.15) & identified as bot brigade.<br/>• Emotion AND STANCE Curves : Chronological evolution of Supportive, Against, Excitement, Anxiety & Sarcasm.<br/>• Coordinated Botnet Ring Graph : FalkorDB cluster visualization proving coordinated inauthentic timing & text.<br/>• Multimodal Threat Intelligence : Whisper spoken dialogue transcripts + Qwen 3-VL (4B) meme OCR & frame forensics.<br/>• Verified Evidence Dossier : Instant intelligence dossier with cryptographic verification & chain of custody."]:::out
    end

    D1B -->|"Approved Query Plan"| M_A & M_B & M_C
    M_A & M_B & M_C -->|"Unified Raw Candidate Streams (Text, Audio, Video & Images)"| GW
    GW -->|"Clean Disambiguated Candidates & Harvested Media Streams"| C1 & C2 & C3
    C1 & C2 & C3 -->|"Structured Analytics & Coordinated Graph Edges"| DB1 & DB2 & DB3
    DB1 & DB2 & DB3 -->|"Real-Time Streaming Telemetry"| HUD
    HUD --> DEL
```
