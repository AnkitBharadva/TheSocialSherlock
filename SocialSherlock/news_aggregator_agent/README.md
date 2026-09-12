# News Aggregator Agent — Ground Truth & Knowledge Graph Engine (Phase 1 Hardening)

> **Trinetra Platform** — Defense-grade, local-first intelligence architecture designed to eliminate **entity hallucination/drift**, **duplicate news noise**, and **false-positive social handle resolution**.

---

## 🏛 Architecture Overview

```
[ Multi-Feed Ingestion ] ──► [ Full-Text Extraction ] ──► [ Near-Duplicate Clustering ]
(RSS + NewsAPI + GNews)       (Trafilatura / Readability)    (128-perm MinHash / LSH Index)
                                                                       │
                                                       Only 1 canonical article per cluster
                                                                       ▼
                                                       [ Coreference Resolution ]
                                                       (Pronouns & Definite Descriptions)
                                                                       │
                                                                       ▼
                                                       [ Two-Tier Hybrid NER ]
                                                  (Fast: PERSON/ORG/GPE + Specialized LLM)
                                                                       │
                                                                       ▼
                                                       [ Retrieve-and-Rerank Entity Linking ]
                                                    (Stage 1 BM25 + Stage 2 Graph Prior + NIL)
                                                                       │
                                                                       ▼
                                                       [ OSINT Social Handle Resolution ]
                                                  (Tier A: rel="me"/JSON-LD + Tier B: S_match)
                                                                       │
                                                                       ▼
                                                       [ Confidence-Gated HITL Gate ]
                                                ┌──────────────────────┼──────────────────────┐
                                                ▼                      ▼                      ▼
                                          Score ≥ 0.90         0.65 ≤ Score < 0.90       Score < 0.65
                                         Auto-Commit to          Active Review Queue        Discard
                                      Bi-Temporal Graph                (HITL)
```

---

## 📦 Core Pipeline Components

### 1. High-Precision Ingestion & Pre-Processing
- **Multi-Feed Async Ingestor** (`ingestion/rss_fetcher.py`, `newsapi_fetcher.py`): Fetches raw stories from Google News RSS, Reuters, AP, BBC, and structured News APIs.
- **Boilerplate-Free Extraction** (`ingestion/fulltext_extractor.py`): Uses Trafilatura with BeautifulSoup fallbacks to isolate main body text, authors, and publish dates from ads and navigation clutter.
- **Temporal Normalization** (`ingestion/temporal_normalizer.py`): Resolves relative phrases ("yesterday", "last Friday", "3 hours ago") and absolute dates to explicit **ISO 8601 UTC** timestamps.

### 2. Near-Duplicate Clustering (Wire Story Folding)
- **128-Permutation MinHash & LSH** (`deduplication/minhash_service.py`, `story_clusterer.py`): Computes 128-permutation MinHash signatures over n-gram shingles.
- **Rolling 24-Hour Story Clusters**: When Jaccard similarity $\ge 0.85$, folds reprints into an existing `StoryCluster`, increments citation weight, and only processes **1 canonical article** downstream to save LLM/NER compute and eliminate duplicate entity skew.

### 3. Robust NER & Pre-NER Coreference Resolution
- **Coreference Resolution First** (`ner_coref/coref_resolver.py`): Resolves pronominal ("he", "she", "it") and descriptive references ("the senator", "the CEO", "the bill") to antecedent mentions before NER.
- **Two-Tier Hybrid NER** (`ner_coref/fast_ner.py`, `specialized_ner.py`, `hybrid_pipeline.py`):
  - *Fast Layer*: High-precision token/pattern recognition for `PERSON`, `ORG`, `GPE`, `LOC`, `DATE`.
  - *Specialized Layer*: LLM-structured JSON extraction (Groq/Ollama) and regex rules for composite types: `LEGISLATION_BILL`, `PROTEST_EVENT`, `LEGAL_CASE`, `REGULATORY_EVENT`, `POLITICAL_PARTY`.

### 4. Multi-Stage Retrieve-and-Rerank Entity Linking
- **Knowledge Base & Candidate Index** (`entity_linking/knowledge_base.py`, `bm25_retriever.py`, `candidate_generator.py`): Stage 1 high-recall candidate generation over Wikidata QIDs, aliases, and descriptions.
- **Contextual Cross-Encoder & Graph Prior** (`entity_linking/contextual_reranker.py`): Scores context overlap between article and entity bio, and applies **graph-neighborhood prior boost** (e.g. "Senator Vance" + "Ohio" adjacency boosts the politician over a name-sharing homonym).
- **NIL Detection & Deterministic Fallbacks** (`entity_linking/nil_detector.py`): Mentions with confidence $< 0.65$ are routed to New Entity Provisioning with internal URIs: `entity://person/{canonical_slug}`.

### 5. OSINT Cross-Platform Handle Resolution
- **Tier A: Deterministic Verification** (`osint_resolution/deterministic_verifier.py`): Parses `rel="me"` links, Mastodon/Bluesky DNS domains, and `schema.org/Person` JSON-LD `sameAs` arrays.
- **Tier B: Probabilistic Weighted Match** (`osint_resolution/probabilistic_scorer.py`):
  $$S_{match} = 0.35 \cdot S_{bio} + 0.20 \cdot S_{handle} + 0.25 \cdot S_{network} + 0.20 \cdot S_{topic}$$

### 6. Confidence-Gated Human-in-the-Loop (HITL) Workflow
- **3-Way Routing** (`hitl/confidence_gate.py`):
  - $\text{Score} \ge 0.90$: Auto-commit to Knowledge Graph (`confirmed`).
  - $0.65 \le \text{Score} < 0.90$: Active review queue (`pending_review`) with diffs, excerpts, and conflict warnings (e.g., location mismatch).
  - $\text{Score} < 0.65$: Discarded / weak staging.
- **Negative Constraints Feedback Engine** (`hitl/feedback_manager.py`): Reviewer rejections persist negative constraints (`sameAs = false`, rejected handles) to prevent ever re-surfacing false links.

### 7. Bi-Temporal Knowledge Graph & Storage
- **Bi-Temporal Dimensions** (`graph/bitemporal_graph.py`):
  - Timeline 1: `valid_from` / `valid_to` (physical real-world validity period).
  - Timeline 2: `asserted_at` / `source_url` (system ingestion & evidence provenance).
- **Storage & Exporters** (`graph/storage.py`, `graph/exporter.py`): SQLite backing store + Cytoscape.js, D3 force-directed JSON, and Neo4j Cypher exports.

---

## 🚀 Usage & Quickstart

Always activate the Conda environment first:
```powershell
conda activate tri
```

### Running Unit & Integration Tests
```powershell
python -m pytest news_aggregator_agent/tests -v
```

### CLI Commands
```powershell
# 1. Discover news topic and extract Knowledge Graph
python -m news_aggregator_agent.cli discover --topic "US Senate Artificial Intelligence Bill" --limit 10

# 2. Inspect active Story Clusters
python -m news_aggregator_agent.cli clusters

# 3. View confirmed Knowledge Graph Entities
python -m news_aggregator_agent.cli entities

# 4. Review pending HITL items
python -m news_aggregator_agent.cli hitl --action list
python -m news_aggregator_agent.cli hitl --action approve --item-id <ITEM_ID>
python -m news_aggregator_agent.cli hitl --action reject --item-id <ITEM_ID> --reason "Wrong homonym"

# 5. Export Knowledge Graph (Cytoscape JSON for React Flow / D3)
python -m news_aggregator_agent.cli graph --format cytoscape --output graph.json
```

### Running FastAPI REST Service
```powershell
uvicorn news_aggregator_agent.api:app --host 127.0.0.1 --port 8000 --reload
```
Interactive OpenAPI documentation will be available at `http://127.0.0.1:8000/docs`.
