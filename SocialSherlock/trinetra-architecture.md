# Trinetra — Local-First, Defense-Grade Architecture
### React + Node, all databases local, tuned for an RTX 5050 (8GB VRAM)

This document replaces the Streamlit/Supabase pieces of the original roadmap with a React + Node stack running entirely on your own machine, folds in the fuller discovery → OCR → scoring pipeline from your whiteboard sketch, and treats security as a first-class architectural layer instead of an afterthought — which is what "defense-grade" means here. If you meant something more specific (an actual compliance target like SOC 2 or FedRAMP), say so — that's a different and much heavier scope than a solo build, and worth flagging before it quietly creeps in.

Three diagrams were shared alongside this document in the conversation: the five-tier system overview, the discovery-and-scraping pipeline (topic → LLM+RAG discovery → human review gate → scraping agents), and the context-aware scoring pipeline (comments + media context → T1/T2 analysis → scoring → dashboard). This document captures the same design in text, with the reasoning behind each piece.

Everything from the original roadmap that's model/algorithm logic (NER, alias normalization, the hate-speech classifier, coordination-detection heuristics) is unchanged and backend-agnostic. This doc is about the shell around it: how the pieces talk to each other, where data lives, and how the system defends itself.

---

## 1. Layered overview

Five tiers, top to bottom:

1. **React dashboard** — the only thing outside the local network boundary (it's just the browser).
2. **Node API gateway** — the single ingress point. Everything else is unreachable from outside.
3. **Job queue** — Redis + BullMQ, the backbone that turns your scrapers and agents into resumable, rate-limited, monitorable jobs instead of scripts you babysit.
4. **Workers** — discovery agents, your platform scrapers, media analysis, and the context-aware scoring workers.
5. **Postgres + pgvector** — one local database for structured data and vector similarity search.

Everything except the browser and the API gateway's published port lives on an internal-only Docker network. Nothing reaches Postgres, Redis, or any worker except through the gateway.

---

## 2. Component breakdown

### 2.1 Client — React dashboard
- **Vite + React 18 + TypeScript**
- **TanStack Query** for server state, **Zustand** for local UI state
- **Tailwind + shadcn/ui** for components
- **Recharts** for score distributions/timelines; **React Flow** (or D3) for the entity relationship graph and coordinated-cluster views
- **Socket.io client** for live pipeline progress
- **Auth storage**: short-lived JWT access token in memory, refresh token in an `httpOnly` cookie — never `localStorage`, which is readable by any injected script

### 2.2 API gateway — Node.js
- **Fastify** over Express — built-in JSON-schema validation, faster, and the plugin model keeps auth/rate-limit/logging composable. Express + a shared `zod` schema package is a fine substitute if you know it better.
- **tRPC** if web + api share a monorepo — end-to-end TypeScript types with no manual API-contract maintenance.
- **Middleware**: `@fastify/helmet`, `@fastify/rate-limit` (per-IP and per-key), schema validation on every route, a centralized error handler that never leaks stack traces to the client.
- **AuthN**: JWT with short access-token TTL + rotating refresh, `argon2` password hashing, TOTP 2FA.
- **AuthZ**: `admin` / `reviewer` / `viewer` roles, enforced in route middleware *and* Postgres row-level security — two independent gates.
- **Audit-by-default**: every mutating route writes to an append-only `audit_log` table.

### 2.3 Job orchestration — Redis + BullMQ
Queues now cover the full pipeline, not just ingestion:

```
rag.discover        handle.discover      review.gate
ingest.news          ingest.reddit         ingest.youtube        ingest.telegram
media.ocr             media.transcribe      media.frames
ner.extract           dedup.minhash          embed.generate
sentiment.score       hatespeech.score       coordination.detect
llm.assist             (routed through the provider abstraction — §2.7)
```

- **Bull Board** mounted behind auth for a local job dashboard.
- GPU-bound queues (`llm.assist`, and `media.transcribe` if you run Whisper on GPU) get **concurrency: 1** — see §2.6 for why.
- `review.gate` isn't really a queue job so much as a state: entities sit in a `pending_review` status until a human acts, and nothing downstream reads them until that flips to `confirmed`.

### 2.4 Discovery agents — the "topic in, entities out" stage
This is the LLM+RAG piece from your whiteboard, upgraded from the original roadmap's simpler alias-dict NER pass:

1. **`rag.discover`**: given a topic, search the web (NewsAPI + RSS, same as the original roadmap), pull full text via `trafilatura`, chunk and embed it into pgvector, then have the LLM extract candidate entities, organizations, and hashtags from the retrieved context — retrieval grounds the extraction instead of the model guessing from parametric memory.
2. **`handle.discover`**: for each candidate entity, a second agent pass searches the web again specifically for that entity's social media handles, and writes candidates to a `pending_review` table alongside the source that suggested each handle.
3. **Human review gate**: the dashboard shows the candidate entity list and their proposed handles. Nothing moves to scraping until a reviewer confirms or rejects each one. This is the first of two human gates in the system — the second is the existing "confirm before it's flagged as hateful/coordinated" gate from Phase 5 of the original roadmap. Together they mean a human signs off both on *who* gets watched and on *what gets called out* about them.

Only confirmed entities/handles are handed to the scraper queues.

### 2.5 Scraping agents
Unchanged in spirit from the original roadmap — PRAW, YouTube Data API, Telethon, discord.py — just reframed as one BullMQ worker per platform behind a common `Comment`/`Post` schema, so adding or dropping a platform doesn't touch the pipeline around it. (Your note says the scrapers are already built and working — this section is about the interface they plug into, not a request to rebuild them. Same caveat your own roadmap already raised still applies to Instagram/Facebook specifically: Graph API only covers accounts you manage, so whatever approach you're using there is worth a legal gut-check independent of this architecture.)

### 2.6 Media analysis — OCR, transcription, and context propagation
This is the piece your whiteboard calls out as a major part, and it's genuinely doing two jobs: extracting text/audio content from posts, and turning that into *context* that makes comment scoring more accurate.

**Per-post media pipeline** (`media.ocr`, `media.transcribe`, `media.frames`):

| Input | Tool | Runs on | Output |
|---|---|---|---|
| Photos | EasyOCR / pytesseract | CPU | embedded text, hashtags visible in the image |
| Audio | `faster-whisper` (Whisper, CTranslate2 backend) | CPU by default; GPU if you need speed and nothing else is using it | transcript |
| Video | `ffmpeg` extracts keyframes + audio track, then OCR on frames + Whisper on audio | CPU | transcript + frame text |
| Any post | platform API fields | n/a | publisher name, follower count, post description, publish date |

All of this gets assembled into one `post_context` record per post: `{ hashtags, ocr_text, transcript, publisher_metadata }`.

**Context-aware comment scoring — the part your note about "feed it in as context" is describing:**

Running every comment through the LLM with its full post context would be accurate but far too slow and GPU-hungry at scale on an 8GB card. So this is a two-path design:

- **Fast path (default, CPU)**: the fine-tuned DistilBERT/MiniLM classifier scores the comment text alone, same as the original roadmap's Phase 3. This handles the large majority of comments at low cost.
- **Escalation path (GPU, `llm.assist`)**: comments where the fast-path classifier's confidence falls in an ambiguous band get re-scored by the LLM *with* the joined `post_context` — this is where sarcasm, in-jokes, and coded references that only make sense next to the post's hashtags or transcript actually get caught. Because this path is expensive, it only runs on the subset that needs it, not on every comment.

This keeps the GPU-bound LLM calls proportional to genuine ambiguity rather than to total comment volume — important given the RTX 5050's 8GB ceiling.

**Sentiment analysis** (also on your whiteboard, under T1): a lightweight auxiliary signal, not a second fine-tuning project. A small pretrained sentiment classifier (e.g. a RoBERTa-base social-media sentiment model) runs alongside the hate-speech classifier on CPU and feeds an extra feature into scoring — useful for catching hostile-but-not-hateful comments that the hate-speech model alone would miss, and for context in the reviewer UI.

**Emoji & slur contextualization**: unchanged from the original roadmap — a lexicon-based post-processing signal, not the primary classifier.

### 2.7 LLM provider abstraction — local Ollama or Groq, per task
Both options run behind one interface; which one handles a given call is a config decision, not a code fork:

```ts
type Task =
  | "rag_discovery"     // web search + entity/hashtag extraction — public news content
  | "handle_discovery"  // public web search for social handles
  | "hate_escalation"   // comment text + post context — touches real accounts
  | "cluster_reason"    // coordinated-cluster summary — touches multiple handles
  | "media_summarize";  // transcript/OCR summarization — may contain personal content

const taskPolicy: Record<Task, { sensitivity: "public" | "sensitive"; defaultProvider: "local" | "groq" }> = {
  rag_discovery:    { sensitivity: "public",    defaultProvider: "groq"  },
  handle_discovery: { sensitivity: "public",    defaultProvider: "groq"  },
  hate_escalation:  { sensitivity: "sensitive", defaultProvider: "local" },
  cluster_reason:   { sensitivity: "sensitive", defaultProvider: "local" },
  media_summarize:  { sensitivity: "sensitive", defaultProvider: "local" },
};

async function routeLLM(task: Task, prompt: string, opts: { forceProvider?: "local" | "groq"; cloudConsent?: boolean }) {
  const policy = taskPolicy[task];
  const provider = opts.forceProvider ?? policy.defaultProvider;

  if (provider === "groq" && policy.sensitivity === "sensitive" && !opts.cloudConsent) {
    throw new Error(`Task '${task}' touches sensitive data — requires explicit cloudConsent to route to Groq`);
  }
  return provider === "groq" ? groqComplete(prompt) : ollamaComplete(prompt);
}
```

The reasoning behind the default split:

- **RAG/handle discovery → Groq by default.** This step is just searching public news and the open web for a topic — nothing sensitive, and Groq's speed makes the discovery step feel snappy. Using cloud here costs you nothing privacy-wise.
- **Hate-speech escalation, cluster reasoning, media summarization → local by default.** These touch actual scraped comment text and account handles tied to real people you haven't necessarily gotten consent from. Keeping that on the RTX 5050 by default is the same reasoning as §2.6 in the original security section: don't send data about real people to a third party unless you've explicitly decided to.
- **`cloudConsent: true` is a real override, not a formality** — it's there for when you want Groq's larger models on a hard case, or you're running the dashboard on a laptop away from the GPU. It should be an explicit, logged choice each time, not a default flipped once and forgotten (the `audit_log` from §2.2 is a natural place to record it).

**Model recommendation unchanged from before**: `Qwen3 8B` or `Llama 3.3 8B` at `Q4_K_M` via Ollama for the local path (~5GB VRAM, room for the OS and your dev tools). Groq's free tier (Llama models) covers the cloud path with no separate account setup beyond what the original roadmap already had you register in Phase 0.

### 2.8 Data layer — everything local

| Store | Role |
|---|---|
| **PostgreSQL 16 + pgvector** | entities, handles (with `pending_review`/`confirmed` status), posts, `post_context`, comments, scores, clusters, audit log, embeddings for RAG + dedup |
| **Redis** | BullMQ backing store, cache, rate-limit counters |
| **Neo4j Community** *(optional)* | entity relationship graph — only once a Postgres `entity_relations` table + recursive CTEs actually becomes the bottleneck |
| **MinIO** *(optional, local S3-compatible)* | raw media files (photos/audio/video), screenshots, raw scrape JSON |

SQLite is dropped entirely — Postgres from day one avoids a migration and gives you row-level security plus real concurrency for multiple queue workers.

---

## 3. Security — defense-in-depth, made concrete

1. **Network segmentation** — internal-only Docker network for Postgres/Redis/Neo4j/workers; only the API gateway publishes a host port.
2. **Secrets management** — API keys, the Telegram `api_hash`/session file, and the Groq API key go in Docker secrets or an `age`/`sops`-encrypted `.env` — never committed, never logged in plaintext.
3. **AuthN/Z, twice** — JWT + RBAC at the API layer, Postgres RLS as an independent second check.
4. **Input handling** — schema validation on every route, parameterized queries only, React's default JSX escaping left intact for anything rendering scraped text.
5. **Encryption at rest** — full-disk encryption on the volume holding your Docker volumes; `pgcrypto` on top for the columns you'd least want exposed if that disk were lost.
6. **Tamper-evident audit trail** — `audit_log` is `INSERT`-only for the app's DB role. Every entity confirmation, flag review, *and* every `cloudConsent: true` LLM call gets a row.
7. **PII minimization** — hash handles you don't need to re-identify; set a retention window and a purge job.
8. **Rate limiting & abuse resistance** — per-IP and per-token limits, even as a single-user tool today.
9. **Dependency hygiene** — `npm audit` / `pip-audit` in CI, pinned versions.
10. **Model supply chain** — pull Ollama/HuggingFace models with checksum verification.
11. **LLM provider routing** — the §2.7 policy table is itself a security control: sensitive-task calls default local, and any cloud routing for sensitive data requires an explicit, audited `cloudConsent` flag rather than a global on/off switch.

---

## 4. Deployment topology

```yaml
services:
  postgres:       # internal only — pgvector extension enabled
  redis:          # internal only — queue + cache
  neo4j:          # internal only — optional, profile: graph
  minio:          # internal only — optional, profile: evidence-store
  ollama:         # internal only — GPU passthrough (--gpus all)
  ml-service:     # internal only — FastAPI: NER, hate-speech, sentiment, OCR, Whisper; calls ollama or groq
  worker:         # internal only — BullMQ workers: discovery agents + scrapers + pipeline stages
  api:            # PUBLISHES a port — Fastify gateway, the only ingress
  web:            # dev: vite dev server / prod: static build served by api or nginx
```

`ollama` needs `--gpus all` (or the Compose GPU device reservation stanza) plus the NVIDIA Container Toolkit on the host for the RTX 5050 to be visible inside the container. If you run `faster-whisper` on GPU as well, put it behind the same `concurrency: 1` discipline as the LLM queue so the two don't contend for VRAM at the same moment.

---

## 5. Suggested repo structure

```
trinetra/
├── apps/
│   ├── web/               # React + Vite + TS dashboard
│   └── api/                # Fastify gateway (+ tRPC router if used)
├── services/
│   ├── ml/                  # FastAPI: NER, hate-speech, sentiment, OCR, Whisper, LLM router
│   └── workers/            # BullMQ workers: discovery agents + platform scrapers
├── packages/
│   └── shared/              # zod schemas / TS types shared by web + api
├── infra/
│   ├── docker-compose.yml
│   ├── .env.example
│   └── postgres/init.sql    # pgvector extension, RLS policies, audit_log DDL
└── docs/
    └── model-card.md        # from Phase 3 of the original roadmap
```

---

## 6. End-to-end data flow

1. Analyst enters a topic in the dashboard → API gateway enqueues `rag.discover`.
2. The discovery agent searches the web/news, embeds retrieved context into pgvector, and extracts candidate entities + hashtags. `handle.discover` then finds candidate social handles for each entity. Both write to `pending_review`.
3. **Gate 1**: reviewer confirms/rejects candidate entities and handles in the dashboard. Only confirmed ones proceed.
4. Confirmed handles/topics fan out to the per-platform scraping agents (`ingest.*`), which write posts and comments into Postgres.
5. Each post also runs through `media.ocr` / `media.transcribe` / `media.frames`, producing a `post_context` record joined to it.
6. Comments join with their post's `post_context` and flow through `sentiment.score` and `hatespeech.score` (fast path, CPU). Ambiguous cases escalate to `llm.assist` with full context (GPU or Groq, per the §2.7 policy).
7. In parallel, `coordination.detect` runs SimHash + burst detection (T2) on the same comment stream.
8. Combined heuristic score written per flagged item, with evidence (source, timestamp, snippet, and which `post_context` fields contributed) and `reviewed: false`.
9. **Gate 2**: reviewer approves/rejects in the dashboard — same as the original roadmap's Phase 5, now with richer evidence attached. Every action writes an `audit_log` row.
10. Dashboard renders entities, flagged comments/clusters, and the coordination graph from Postgres via the gateway.

---

## 7. Updated tech stack

| Layer | Original roadmap | This version | Why |
|---|---|---|---|
| Dashboard | Streamlit | React + TypeScript + Vite | requested; real component/state architecture as the tool grows |
| API | implicit | Node.js + Fastify (or Express) | a real boundary between UI and pipeline |
| Vector store / DB | Chroma → Supabase pgvector | Postgres 16 + pgvector, local, from day one | one local engine, no migration later |
| Entity extraction | spaCy NER + alias dict | spaCy NER **+** LLM/RAG discovery agent | matches your whiteboard's agent-driven discovery step |
| Job handling | ad hoc scripts | Redis + BullMQ | retries, rate limits, monitoring |
| Media analysis | *(not in original v1 scope)* | EasyOCR/pytesseract (images) + `faster-whisper` (audio/video) + `ffmpeg` (frame/audio extraction) | your whiteboard's OCR/audio/video branch |
| LLM calls | Groq/Gemini free tier only | **Both**: Ollama (local, GPU) + Groq, routed per task by sensitivity (§2.7) | your explicit ask — both options, wired safely rather than as a blanket toggle |
| Hate-speech / coordination logic | as in original roadmap | unchanged, now with context-aware escalation path | backend-agnostic; nothing here invalidates that work |

---

## 8. Suggested build order

You already have working scrapers, so this wraps and extends what exists rather than rebuilding it:

1. Wrap the existing scrapers as BullMQ jobs behind the common `Comment`/`Post` schema.
2. Stand up Postgres + pgvector locally; port the entity/comment schema, add `post_context` and the `pending_review`/`confirmed` status fields.
3. Build the Fastify API gateway with auth/RBAC/audit-log from the start.
4. Build the LLM provider router (§2.7) early, even before wiring in Ollama — start with Groq-only and a stub local path, so the sensitivity-policy plumbing exists before you're tempted to skip it.
5. Add the discovery agents (`rag.discover`, `handle.discover`) and Gate 1 in the dashboard.
6. Add the media analysis service (OCR/Whisper) and the `post_context` join into scoring.
7. Do a dedicated security pass against the §3 checklist before calling this "done."
8. Swap the local path over to Ollama on the RTX 5050 last, once everything upstream is stable.

---

*Scope note, unchanged from before: this is a defense-in-depth architecture appropriate for a solo tool handling sensitive, identity-linked data — not a certified "defense-grade" system in the compliance sense (SOC 2, FedRAMP, etc.). Being able to explain that distinction clearly is itself a good interview signal.*
