# Ground Truth & Knowledge Graph Engine — Phase 1 Hardening Blueprint

To make Phase 1 virtually unbreakable and produce high-fidelity downstream scraping targets, three failure modes must be eliminated: **entity hallucination/drift**, **duplicate news noise**, and **false-positive social handle resolution**.

---

## 1. High-Precision Ingestion & Pre-Processing

Raw news feeds are noisy and repetitive — a single wire story (AP/Reuters) can be reprinted by 50+ outlets. Processing duplicates multiplies entity-extraction cost and skews importance metrics.

```
[ Multi-Feed Ingestion ]
(RSS Feeds + NewsAPI + GNews)
        │
        ▼
[ Full-Text Extraction ]  ── (Trafilatura / Readability)
        │
        ▼
[ Near-Duplicate Clustering ] ── (MinHash / LSH, SimHash)
        │
   Only 1 canonical article per story cluster
        ▼
[ Entity & Relation Extraction Pipeline ]
```

**Key techniques**

- **Full-text scraping** — News API payloads usually only return truncated (~200 char) descriptions. Use Trafilatura (faster and cleaner than BeautifulSoup or newspaper3k) to pull boilerplate-free body text, timestamps, and author metadata.
- **Near-duplicate clustering** — Compute a 128-permutation MinHash signature per article. If Jaccard similarity is above 0.85–0.88 against an article ingested in the last 24 hours, fold it into the existing `StoryCluster` and increment the cluster's citation weight instead of reprocessing it.
- **Temporal normalization** — Resolve relative timestamps ("yesterday," "last Friday") into explicit ISO 8601 UTC timestamps, anchored to the article's publish date.

---

## 2. Robust NER & Coreference Resolution

Off-the-shelf NER models miss domain-specific entities like legislative bills, committee names, and operational events.

```
Raw Text ──► Coreference Resolution ──► Hybrid NER (Span + LLM) ──► Candidate Mentions
```

- **Coreference resolution first** — Run a lightweight coreference model (`FastCoref`, `SpanBERT`, `lingmess-coref`) before NER, so pronouns and descriptive references ("he," "the senator," "the bill") resolve back to the canonical entity.
- **Two-tier hybrid extraction:**
  1. **Fast layer** — token-level models (fine-tuned RoBERTa-NER / spaCy) for high-frequency types (`PERSON`, `ORG`, `GPE`).
  2. **Specialized layer** — GLiNER or a constrained structured-output LLM (JSON-schema mode) for composite/custom types (`LEGISLATION_BILL`, `PROTEST_EVENT`, `LEGAL_CASE`, `REGULATORY_EVENT`).

---

## 3. Multi-Stage Entity Linking & Disambiguation

Never link entities by raw string matching — "Joe Biden," "President Biden," and "Biden" must not become three separate nodes. Use a retrieve-and-rerank pipeline anchored to a curated knowledge base (Wikidata QIDs or an internal canonical graph):

```
Extracted Mention ("John Doe")
        │
        ▼
Stage 1 — Candidate Generation (high recall)
  • BM25 over entity aliases / alternate names
  • Dense vector retrieval over entity descriptions
        │
        ▼ (top-K candidates)
Stage 2 — Contextual Cross-Encoder Reranking
  • Score context overlap between article and entity bio
  • Graph-neighborhood prior (co-occurring entities)
        │
        ▼
Matched canonical entity, or NIL (new entity)
```

- **Graph prior probability** — Existing graph edges boost accuracy. If an article mentions "Senator Vance" alongside "Ohio," adjacency raises the prior for the politician over a name-sharing entity in another sector.
- **NIL detection** — When candidate confidence falls below threshold, tag the mention `NIL` and route it to a New Entity Provisioning workflow rather than forcing a wrong match.
- **Deterministic fallback** — Entities too recent for Wikidata get an internal URI: `entity://person/{canonical_slug}`.

---

## 4. OSINT Cross-Platform Handle Resolution

Matching a real name to a verified social handle is the highest-risk step for identity hallucination (impostor accounts, fan pages, homonyms). Use a two-tier verification strategy.

**A. Deterministic verification (high trust)**
- Bio links to personal domains carrying `rel="me"` tags, verified Mastodon/Bluesky domains, or cross-linked handles in bios.
- Verified `schema.org/Person` JSON-LD from corporate or government sites.

**B. Probabilistic verification (weighted scoring)**

For handles discovered via search or username matching, compute a composite confidence score:

$$S_{match} = w_1 S_{bio} + w_2 S_{handle} + w_3 S_{network} + w_4 S_{topic}$$

| Signal | Feature Extracted | Weight |
|---|---|---|
| $S_{bio}$ | Name, location, and organization overlap in profile bio | 0.35 |
| $S_{handle}$ | Levenshtein similarity against known aliases | 0.20 |
| $S_{network}$ | Shared mutual connections with already-verified entities | 0.25 |
| $S_{topic}$ | Embedding similarity of posts vs. known entity domain | 0.20 |

---

## 5. Confidence-Gated Human-in-the-Loop (HITL) Workflow

Route entity merges by confidence band to avoid review bottlenecks:

```
Entity Link / Handle Discovery Confidence
                │
   ┌────────────┼────────────┐
   ▼             ▼             ▼
 Score ≥ 0.90   0.65 ≤ Score < 0.90   Score < 0.65
 Auto-commit    Active review queue    Discard / log to
 to graph       (HITL)                 weak staging
```

- **Active review interface** — Show reviewers the source excerpt, candidate entity metadata, and flagged conflicts (e.g., "handle bio says London, article says Tokyo").
- **Feedback ingestion** — Reviewer approvals/rejections immediately write negative constraints (`sameAs = false`) back to the graph, so the engine doesn't re-surface the same false link later.

---

## 6. Graph Schema: Bi-Temporal Edges

Entities change roles, handles, and affiliations over time — represent every edge with two timelines:

- **`valid_from` / `valid_to`** — the real-world period the relationship or handle was active.
- **`asserted_at` / `source_url`** — when the ingestion engine discovered the fact, and where from.

This keeps historical accounts from overwriting current handles and preserves accurate timeline reconstruction on query.
