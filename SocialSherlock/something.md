This architecture establishes an end-to-end **OSINT & Narrative Intelligence Pipeline** that couples news grounding with social network extraction, multimodal content verification, and coordinated behavior detection.

---

## 1. End-to-End System Architecture

```
[ Seed Keyword / Topic ]
           │
           ▼
┌─────────────────────────────────────────────────────────────┐
│ 1. Ground Truth & Knowledge Graph Engine                    │
│    • News Ingestion (GNews, NewsAPI, RSS Feeds)             │
│    • NER & Entity Linking (Person, Place, Event, Bill/Law)  │
│    • OSINT Handle Discovery (Cross-platform resolution)     │
│    • Human-in-the-Loop Validation Gate                      │
└──────────────────────────┬──────────────────────────────────┘
                           │ Discovered Handles, Hashtags, Keywords
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ 2. Distributed Scraper Swarm (Producer-Consumer)            │
│    • X, Instagram, Facebook, Reddit, YouTube, Telegram      │
│    • Collects: Root Posts, Video/Images, Full Comments      │
└─────────────┬─────────────────────────────────┬─────────────┘
              │ Root Media & Metadata           │ Raw Comments & Users
              ▼                                 ▼
┌──────────────────────────────┐  ┌───────────────────────────┐
│ 3. Multimodal Context Engine │  │ 4. "Imposter" & CIB Engine│
│    • OCR (PaddleOCR / EasyOCR│  │    • T1: NLP & Sentiment  │
│    • ASR (Whisper) for Audio │  │      (DistilBERT, MiniLM) │
│    • Frame & Image Captioning│  │    • T2: Temporal SimHash │
│    • Root Context Summary    │  │      (Copy-pasta/Brigades)│
└─────────────┬────────────────┘  │    • Slur & Emoji Decoders│
              │                   └─────────────┬─────────────┘
              └────────────────┬────────────────┘
                               │ Contextual Ground Truth + Comment Signals
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ 5. Scoring, Flagging & Graph Aggregation                    │
│    • Inauthentic Behavior Score (Temporal + Textual Replica)│
│    • Hate Speech Severity (Contextualized via Root Post)    │
│    • Narrative Share of Voice (SoV) & Propagation Velocity  │
│    • Neo4j / NetworkX Knowledge Graph & Analyst Dashboard   │
└─────────────────────────────────────────────────────────────┘

```

---

## 2. Key Subsystem Specifications

### Phase 1: News Entity Linking & Ground Truth Knowledge Graph

Instead of treating news as isolated text snippets, parse news into a structured knowledge graph that directly informs your scraping queue.

* **Named Entity Recognition (NER) & Relation Extraction:**
Extract structured entity nodes using a specialized NER pipeline (such as spaCy `en_core_web_trf` or structured LLM JSON outputs):
* `PERSON`: Political figures, journalists, executives.
* `GPE / LOC`: Cities, borders, legislative buildings.
* `EVENT`: Protests, elections, rallies, press conferences.
* `LAW / BILL`: Specific bill names, statutory acts, penal codes.


* **OSINT Handle Resolver:**
Query search engine APIs (e.g., Google CSE, DuckDuckGo) with `"<entity name>" site:twitter.com OR site:instagram.com OR site:t.me` to discover official social handles.
* **Knowledge Graph Schema (Neo4j / GraphML):**

```
(:Person {name: "..."}) -[:SPONSORS]-> (:Bill {name: "..."})
(:Person {name: "..."}) -[:ATTENDED]-> (:Event {date: "..."})
(:Person {name: "..."}) -[:OWNS_HANDLE]-> (:SocialAccount {platform: "x", handle: "..."})

```

---

### Phase 2: Multimodal Root Contextualization

Comments cannot be accurately flagged for hate speech, misinformation, or sarcasm in a vacuum. The media in the root post sets the semantic baseline.

1. **Audio/Video Ingestion:** Extract audio tracks via `ffmpeg` and transcribe with `Whisper` to obtain timestamped text.
2. **Visual Ingestion:** Run OCR (`PaddleOCR` or `EasyOCR`) over keyframes and static images to catch text embedded in memes or banners.
3. **Context Vector Creation:** Concatenate `[News Fact Sheet] + [Root Caption] + [OCR Text] + [ASR Transcript]`. This acts as the anchor prompt against which comments are compared.

---

### Phase 3: "Finding the Imposters" (CIB & Botnet Detection)

Coordinated Inauthentic Behavior (CIB) and astroturfing rely on temporal clustering and message duplication.

#### 1. Temporal Analysis & Duplicate Detection (SimHash)

* **SimHash Fingerprinting:** Generate 64-bit SimHash fingerprints for every comment payload.
* **Hamming Distance Threshold:** Calculate the bitwise distance between comments posted across different accounts within a short sliding window $\Delta t$ (e.g., 5 to 15 minutes).

$$\text{HammingDistance}(h_1, h_2) \le 3 \implies \text{Near-duplicate payload}$$


* **Bot Cluster Metric:** When multiple distinct accounts post near-duplicate SimHashes within $\Delta t$, flag the cluster as a **coordinated brigade / imposter botnet**.

#### 2. Context-Aware Sentiment & Slur Normalization

* **T1 Lightweight Filtering:** Use `DistilBERT` or `all-MiniLM-L6-v2` for high-throughput initial sentiment and toxicity scoring ($> 500\text{ items/sec}$).
* **Contextual LMM Evaluation:** Send ambiguous or borderline toxic comments to the LLM along with the **Root Context Summary**. This prevents false positives on satire and catches coded hate speech (e.g., dogwhistles, sarcastic emojis like 🤡, 🪳, or platform-specific evasion spellings).

---

## 3. Data Model Schema for News & Graph Ingestion

To keep the pipeline aligned with your existing Pydantic v2 data models, add models for news articles and entity links:

```python
from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime

class EntityNode(BaseModel):
    name: str
    category: str  # "PERSON", "ORGANIZATION", "LOCATION", "EVENT", "BILL"
    social_handles: dict = Field(default_factory=dict)  # {"x": "@handle", "instagram": "@handle"}
    confidence_score: float = 1.0

class EntityRelation(BaseModel):
    source_entity: str
    target_entity: str
    relation_type: str  # "MENTIONED_WITH", "OPPOSES", "SPONSORS", "INVOLVED_IN"

class NewsContext(BaseModel):
    article_id: str
    source_domain: str
    title: str
    url: str
    published_at: str
    full_text: str
    summary: str
    entities: List[EntityNode] = []
    relations: List[EntityRelation] = []
    target_hashtags: List[str] = []
    scraped_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

class ImposterScore(BaseModel):
    post_or_comment_id: str
    account_id: str
    simhash_fingerprint: str
    is_coordinated_duplicate: bool = False
    cluster_id: Optional[str] = None
    hate_speech_score: float = 0.0
    contextual_flags: List[str] = []
    risk_level: str = "LOW"  # "LOW", "MEDIUM", "HIGH", "CRITICAL"

```

---

## 4. Pipeline Execution & Queue Flow

```python
import queue
import threading

# Producer: News & Entity Resolver
def news_entity_producer(topic: str, target_queue: queue.Queue):
    # 1. Fetch News & perform NER
    news_items = fetch_and_extract_entities(topic)
    
    for item in news_items:
        # 2. Store to Knowledge Graph / Vector DB
        save_to_knowledge_graph(item)
        
        # 3. Feed targets to the social scraper swarm
        for entity in item.entities:
            for platform, handle in entity.social_handles.items():
                target_queue.put({
                    "platform": platform,
                    "target": handle,
                    "type": "profile",
                    "context_id": item.article_id
                })
        for tag in item.target_hashtags:
            target_queue.put({
                "platform": "x",
                "target": tag,
                "type": "hashtag",
                "context_id": item.article_id
            })

# Consumer: Worker Agent Execution (BaseScraper instances)
def scraper_consumer(target_queue: queue.Queue, worker_id: int, cookie_file: str):
    while True:
        task = target_queue.get()
        if task is None:
            break
        
        # Executes platform scraper with assigned isolated cookie & session
        run_isolated_scrape(task, cookie_file)
        target_queue.task_done()

```

---

## 5. Computing Share of Voice & Narrative Spread

To calculate how an entity or narrative spreads across platforms:

1. **Entity Share of Voice ($\text{SoV}_e$):**

$$\text{SoV}_e = \frac{\sum \text{Engagements of Posts Mentioning Entity } e}{\sum \text{Total Category Engagements}} \times 100$$


2. **Inauthentic Volume Ratio ($\text{IVR}$):**

$$\text{IVR} = \frac{\text{Comments identified as SimHash Duplicates / Bot Clusters}}{\text{Total Comments Collected}} \times 100$$



*If $\text{IVR} > 25\%$, the narrative spike is primarily driven by coordinated inorganic amplification.*

---

What specific database (e.g., Neo4j, Qdrant/Chroma, PostgreSQL) are you planning to use for storing the knowledge graph and cross-platform entity relationships?