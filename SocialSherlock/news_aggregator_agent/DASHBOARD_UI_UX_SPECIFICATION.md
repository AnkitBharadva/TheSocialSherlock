# 🛡️ Trinetra OSINT Intelligence Engine — Complete Frontend & UI/UX Redesign Specification

> **Target Audience**: AI Frontend Architect / Senior UI/UX Engineer  
> **Goal**: Complete, ground-up modern redesign of the Trinetra Intelligence Dashboard into a world-class, defense-grade OSINT intelligence workstation (comparable to Palantir Gotham, Maltego, Dataminr, or Recorded Future).  
> **Backend Framework**: FastAPI (Python 3.11) with SQLite WAL storage, Cytoscape knowledge graph, and 12 India-scoped OSINT connectors.  
> **API Host**: `http://localhost:8000`

---

## 1. System Vision & Product Overview

**Trinetra** is a defense-grade news aggregation, automated entity resolution, and open-source intelligence (OSINT) knowledge graph engine.

### Core Engine Capabilities:
1. **Multi-Feed News Ingestion & Wire Folding**: Real-time RSS/NewsAPI scraping, 128-permutation MinHash LSH deduplication, folding identical wire reprints (e.g. AP/Reuters/PTI) into single canonical story clusters with citation weights.
2. **Hybrid NER & Coreference Resolution**: SpanMarker, Fast SpaCy, and rule-based extractors with backward-pronominal coreference resolution.
3. **Retrieve-and-Rerank Entity Linking**: BM25 candidate generation, contextual cross-encoder reranking, graph prior boosting, and NIL detection for emerging entities.
4. **12 India-Scoped True Social Handle Connectors**:
   - ECI Form-26 Affidavit sworn declarations (Tier A)
   - PIB & Ministry Government Directories (Tier A)
   - Wikidata & Wikipedia Official Claims (Tier A)
   - Google Knowledge Graph API Disambiguation (Tier B)
   - Official Website Footer & Contact Scraper (Tier B)
   - Telegram Public Channel About Parser (Tier B)
   - Google My Business / Places Local Footprint (Tier B)
   - WhatsApp Business Phone Hash Matcher (Tier B)
   - Social Searcher Live Query Engine (Tier C)
   - Compliant Search Engine Dorking (Brave / Google CSE / Bing) (Tier C)
   - Indic Multi-Script Transliteration Normalizer (Devanagari, Gujarati, Bengali, Tamil, etc.)
   - Bidirectional Loopback Verifier (Tier B boost to 1.0)
5. **Human-in-the-Loop (HITL) Ambiguity Review Queue**: Auto-commits $\ge 0.85$ confidence, routes $[0.50, 0.85)$ to analyst review, writes permanent negative constraints (`sameAs = false`) on rejection.
6. **Bi-Temporal Knowledge Graph**: Tracks both real-world valid time (`valid_from` to `valid_to` via Wayback Machine CDX API) and system assertion timestamp (`asserted_at`).

---

## 2. Recommended Frontend Tech Stack

| Layer | Recommended Technology | Rationale |
| :--- | :--- | :--- |
| **Framework** | **Next.js 14/15 (App Router)** or **Vite + React 18+ (SPA)** | Fast routing, clean server/client boundaries, instant HMR |
| **Styling & Design System** | **Tailwind CSS + Shadcn UI + Radix UI** | Accessible primitives, ultra-fast customizability, defense-grade feel |
| **Icons** | **Lucide React** (`lucide-react`) | Crisp, consistent SVG icons with zero overhead |
| **State & Data Fetching** | **TanStack Query (React Query v5)** | Optimistic updates, background polling, automatic cache invalidation |
| **Graph Visualization** | **Cytoscape.js** or **@xyflow/react (React Flow)** or **D3 Force Graph** | Interactive network topology, node clustering, physics simulation |
| **Tables & Grids** | **TanStack Table (React Table v8)** | Sorting, multi-filter, pagination, high-density rows |
| **Motion & Micro-interactions** | **Framer Motion** | Tactical drawer slides, spring transitions, toast animations |

---

## 3. Visual Aesthetics & Design System (Theme Spec)

### "Tactical Dark Ops" Cyber-Intelligence Theme
- **Color Palette**:
  - `bg-primary`: `#07090E` (Deep Abyss Black)
  - `bg-secondary`: `#0F172A` (Slate Navy Card Background)
  - `bg-tertiary`: `#1E293B` (Elevated Panels, Modals, Popovers)
  - `border-primary`: `#334155` (Crisp subtle grid borders)
  - `border-accent`: `rgba(56, 189, 248, 0.4)` (Active cyber glow)
  - `accent-cyan`: `#38BDF8` (Primary telemetry, links, URI anchors)
  - `accent-emerald`: `#10B981` (Confirmed verified handles, auto-commit status)
  - `accent-amber`: `#F59E0B` (Pending HITL review, ambiguous confidence)
  - `accent-rose`: `#F43F5E` (Negative constraints, rejected handles, dead endpoints)
  - `accent-violet`: `#8B5CF6` (Story clusters, bi-temporal edges)
- **Typography**:
  - **Headings & Badges**: `JetBrains Mono` or `Fira Code` (Monospace, uppercase tracking: `tracking-wider`)
  - **Body & Dossiers**: `Inter` or `Geist Sans` (High legibility at 12px–14px)
- **Density**: High-density military / operational UI (compact paddings `py-1.5 px-3`, crisp borders `border-[1px]`, badge chips, subtle glow effects `shadow-[0_0_15px_rgba(56,189,248,0.15)]`).

---

## 4. Backend REST API Contracts (Endpoints & Schemas)

The redesigned frontend interacts with the following FastAPI backend endpoints:

### 4.1 System & Statistics
- **`GET /api/db/stats`**
  - **Response**:
    ```json
    {
      "entities": 12,
      "handles": 34,
      "articles": 48,
      "story_clusters": 16,
      "bitemporal_edges": 52,
      "hitl_review_items": 4,
      "negative_constraints": 2,
      "audit_log": 120
    }
    ```

### 4.2 Entity Management & 360° Dossier
- **`GET /api/entities`**
  - Query params: none
  - **Response**: Array of `CanonicalEntity`
    ```json
    [
      {
        "entity_id": "entity://person/narendra_modi",
        "canonical_slug": "narendra_modi",
        "canonical_name": "Narendra Modi",
        "entity_type": "PERSON",
        "qid": "Q1058",
        "status": "confirmed",
        "confidence_score": 0.98,
        "bio_summary": "Prime Minister of India since 2014.",
        "aliases": ["NaMo", "Narendra Damodardas Modi"],
        "transliteration_variants": ["नरेंद्र मोदी", "નરેન્દ્ર મોદી", "নৰেন্দ্ৰ মোদী"],
        "roles": ["Prime Minister", "Member of Parliament"],
        "parent_organizations": ["Bharatiya Janata Party", "Government of India"],
        "social_handles": ["@narendramodi (x)", "@narendramodi (youtube)"],
        "created_at": "2026-09-01T10:00:00Z"
      }
    ]
    ```
- **`GET /api/entities/{entity_id}/dossier`**
  - **Response**: Full 360-degree consolidated intelligence dossier
    ```json
    {
      "entity": { ...CanonicalEntity, "platform_handles_map": {
        "x": { "status": "resolved", "handle": "narendramodi", "confidence": 0.99 },
        "youtube": { "status": "resolved", "handle": "narendramodi", "confidence": 0.95 },
        "telegram": { "status": "no_public_claim_found", "handle": null, "confidence": 0.0 }
      }},
      "handles": [
        {
          "handle_id": "hdl_x_narendramodi",
          "platform": "x",
          "handle_name": "narendramodi",
          "profile_url": "https://x.com/narendramodi",
          "confidence_score": 0.99,
          "confidence_tier": "A",
          "verification_method": "LOOPBACK_CONFIRM",
          "loopback_confirmed": true,
          "scope": "official",
          "valid_from": "2009-05-01T00:00:00Z",
          "valid_to": null,
          "evidence_snippet": "Confirmed Bidirectional Loopback from narendramodi.in"
        }
      ],
      "contact_points": [
        {
          "contact_type": "email",
          "value": "connect@narendramodi.in",
          "scope": "official",
          "role_description": "Official Public Grievances Desk"
        }
      ],
      "connected_edges": [
        {
          "edge_id": "edge_123",
          "relation_type": "AFFILIATED_WITH",
          "target_id": "entity://org/bjp",
          "confidence_score": 1.0,
          "valid_from": "1987-01-01T00:00:00Z",
          "valid_to": null
        }
      ]
    }
    ```

### 4.3 Social Footprint & Live OSINT Workbench
- **`GET /api/handles`**
  - **Response**: Array of all resolved `SocialHandle` records
- **`POST /api/osint/resolve`**
  - **Request**:
    ```json
    {
      "name": "Narendra Modi",
      "entity_type": "PERSON",
      "official_website": "https://www.narendramodi.in",
      "article_text": "Prime Minister Narendra Modi addressed the nation..."
    }
    ```
  - **Response**:
    ```json
    {
      "entity": { ...CanonicalEntity },
      "transliteration_variants": ["नरेंद्र मोदी", "નરેન્દ્ર મોદી"],
      "handles": [ ...SocialHandle objects ],
      "contact_points": [ ...ContactPoint objects ]
    }
    ```
- **`POST /api/deepdive/entity`**
  - **Request**: `{"entity_id": "entity://person/narendra_modi"}`
  - **Response**: `{"status": "success", "entity_id": "...", "handles_discovered": 6}`

### 4.4 Story Clusters & Wire Reprint Ingestion
- **`GET /api/clusters`**
  - **Response**: Array of `StoryCluster`
    ```json
    [
      {
        "cluster_id": "cls_art_88577",
        "canonical_article_id": "art_88577",
        "canonical_title": "Supreme Court Rules on Electoral Bond Disclosure",
        "canonical_url": "https://www.thehindu.com/news/national/...",
        "canonical_domain": "thehindu.com",
        "citation_weight": 8,
        "article_ids": ["art_1", "art_2", "art_3"],
        "source_domains": ["thehindu.com", "ndtv.com", "indianexpress.com"],
        "first_seen_at": "2026-09-02T08:00:00Z",
        "last_updated_at": "2026-09-03T10:15:00Z",
        "summary": "The Supreme Court constitution bench directed the SBI to submit..."
      }
    ]
    ```
- **`POST /api/deepdive/cluster`**
  - **Request**: `{"cluster_id": "cls_art_88577"}`
  - **Response**:
    ```json
    {
      "status": "success",
      "cluster_id": "cls_art_88577",
      "depth_score": 0.88,
      "expansion_queries": [
        "supreme court electoral bonds judgment gazette notification",
        "sbi affidavit compliance disclosure timeline"
      ],
      "pivot_articles_count": 4,
      "profiled_persons": [
        { "name": "D.Y. Chandrachud", "role": "Chief Justice", "organization": "Supreme Court of India", "entity_id": "entity://person/dy_chandrachud" }
      ],
      "execution_time_seconds": 4.2
    }
    ```

### 4.5 Knowledge Graph Topology & Export
- **`GET /api/graph/cytoscape`**
  - **Response**: Cytoscape.js format
    ```json
    {
      "nodes": [
        { "data": { "id": "entity://person/modi", "label": "Narendra Modi", "type": "PERSON", "status": "confirmed" } },
        { "data": { "id": "hdl_x_modi", "label": "@narendramodi (x)", "type": "HANDLE", "platform": "x", "confidence": 0.99 } }
      ],
      "edges": [
        { "data": { "id": "e_1", "source": "entity://person/modi", "target": "hdl_x_modi", "label": "HAS_HANDLE", "valid_from": "2009-05-01" } }
      ]
    }
    ```
- **`GET /api/export/cypher`**: Raw Neo4j Cypher ingestion script text
- **`GET /api/export/d3`**: D3.js force-directed graph JSON (`{ "nodes": [...], "links": [...] }`)

### 4.6 Human-in-the-Loop (HITL) Queue
- **`GET /api/hitl/pending`**
  - **Response**:
    ```json
    [
      {
        "item_id": "rev_7f9a12c4",
        "item_type": "SOCIAL_HANDLE",
        "entity_id": "entity://person/arvind_kejriwal",
        "entity_name": "Arvind Kejriwal",
        "target_id": "hdl_telegram_kejriwal",
        "target_name": "@KejriwalOfficial (telegram)",
        "confidence_score": 0.72,
        "source_url": "https://t.me/s/KejriwalOfficial",
        "source_excerpt": "Official channel of AAP National Convenor Arvind Kejriwal.",
        "candidate_metadata": {
          "platform": "telegram",
          "confidence_tier": "B",
          "pre_approved": false,
          "loopback_confirmed": false,
          "evidence_list": [
            { "signal": "TELEGRAM_ABOUT", "tier": "B", "snippet": "Self-disclosed link in channel bio." }
          ]
        },
        "flagged_conflicts": [
          { "field_name": "location", "article_value": "Delhi", "candidate_value": "Punjab", "explanation": "Channel description specifies Punjab team management." }
        ]
      }
    ]
    ```
- **`POST /api/hitl/review`**
  - **Request**:
    ```json
    {
      "item_id": "rev_7f9a12c4",
      "decision": "approve", // or "reject"
      "reviewer_id": "analyst_alpha",
      "notes_or_reason": "Verified via official party press conference footage."
    }
    ```
  - **Response**: `{"status": "success", "item_id": "...", "decision": "approve"}`

---

## 5. Screen & Component Architecture Breakdown

The redesigned frontend should feature a single-page intelligence workspace with a persistent high-utility Command Header and a tabbed/sidebar navigation system:

```
+-----------------------------------------------------------------------------------------+
| [LOGO] TRINETRA OSINT PRO | Status: ONLINE (WAL) | Ingestion: IDLE | [Ctrl+K Spotlight] |
+-----------------------------------------------------------------------------------------+
| [Stats Ribbon]: 12 Entities | 34 Handles | 48 Articles | 16 Clusters | 4 Reviews Pending|
+-----------------------------------------------------------------------------------------+
| [NAV TABS]                                                                              |
| [1. OSINT Workbench] [2. Entities] [3. Handles] [4. Clusters] [5. Graph Studio] [6. HITL Queue]|
+-----------------------------------------------------------------------------------------+
|                                                                                         |
|  ACTIVE WORKSPACE AREA                                                                  |
|  (e.g., Live OSINT Workbench / Cytoscape Graph / Interactive Review Deck)               |
|                                                                                         |
+-----------------------------------------------------------------------------------------+
| [Status Footer]: DB: news_graph.db (1.4MB) | Latency: 14ms | SSRF Shield: ACTIVE        |
+-----------------------------------------------------------------------------------------+
```

### Component 1: Global Navigation & Command Bar (`<HeaderBar />`)
- **Branding**: "TRINETRA OSINT PRO" with pulse indicator (green = server connected, red = offline).
- **Global Actions**:
  - **`⚡ Quick Feed Ingest`**: Modal with RSS Feed URL input, limit slider (10–100), and extraction concurrency (1–10).
  - **`🔍 Search Topic`**: Triggers `/api/ingest/topic` with search query input.
  - **`Ctrl+K` Spotlight Search Palette**: Type-to-filter entities, handles, story clusters, and articles instantly from memory cache.
  - **Auto-Refresh Toggle**: Switch between manual refresh and 15s polling.

### Component 2: Telemetry Metrics Ribbon (`<StatsRibbon />`)
- Display 6–8 high-density telemetry metric cards:
  - **Stored Entities** (with count)
  - **Social Handles** (with % confirmed vs pending)
  - **Ingested Articles**
  - **Story Clusters** (with total wire reprints folded)
  - **Knowledge Graph Edges**
  - **Pending HITL Reviews** (highlighted in Amber badge if $> 0$)
  - **Audit Logs Recorded**

### Component 3: Live OSINT Intelligence Workbench (`<OSINTWorkbench />`) *(Flagship)*
- **Dual-Pane Layout**:
  - **Left Pane (Disambiguation Parameters)**:
    - Entity Full Name input (e.g. `Ajit Pawar`, `N. Chandrasekaran`)
    - Entity Type dropdown (`PERSON`, `ORG`, `POLITICAL_PARTY`)
    - Official Website input (optional, e.g. `https://ajitpawarspeaks.com`)
    - Contextual News Text textarea (optional, to help NER extraction)
    - Action button: **`🚀 Run 12-Connector OSINT Resolution`**
  - **Right Pane (Resolution Telemetry & Live Cards)**:
    - Connector Execution Waterfall indicator (visual pills for ECI Form-26, PIB, Wikidata, Google KG, Footer Crawler, Telegram, WhatsApp, Social Searcher, Dorks).
    - Detected Indic Transliterations chip row (`अजित पवार`, etc.).
    - Discovered Candidate Handles Grid with:
      - Platform Brand Icon (X, Telegram, YouTube, Instagram, Facebook, Reddit, WhatsApp, LinkedIn).
      - Profile Link with direct click to verified page.
      - **Confidence Tier Badge**:
        - `Tier A`: Sworn / Government directory provenance (Green neon)
        - `Tier B`: Official Website footer / Disclosed channel link (Cyan)
        - `Tier C`: Probabilistic search engine dork / Social Searcher match (Purple)
      - **Loopback Badge**: `🔄 Confirmed Loopback` (pulsing emerald) if bidirectional link verified.
      - Collapsible Evidence Provenance list (source snippet, HTTP status, probe confirmation).
      - One-click **"Commit to Graph"** or **"Send to HITL Queue"** actions.

### Component 4: Canonical Entity Explorer (`<EntityExplorer />`)
- **Filter Bar**: Filter by Entity Type (`PERSON`, `ORG`, `PARTY`), search by canonical name or alias.
- **Card View / Table View Toggle**:
  - Entity ID, Canonical Name, Wikidata QID badge (clickable link to `wikidata.org/wiki/Q...`).
  - Roles & Titles pills (`#38bdf8`), Parent Affiliations pills (`#4ade80`).
  - Transliteration variants list (`#facc15`).
  - Confidence rating meter (`98%`).
  - **Card Action Buttons**:
    - `⚡ Profile OSINT`: Triggers backend background profiling.
    - `📂 360° Dossier`: Opens Component 5 modal.

### Component 5: 360° Intelligence Dossier Drawer/Modal (`<EntityDossierModal />`)
- **Header**: Large entity avatar/initials, full name, canonical URI, status tag.
- **6-Platform Status Matrix Grid**:
  - 6 boxes for `X`, `Telegram`, `Instagram`, `Facebook`, `Reddit`, `YouTube`.
  - State: `RESOLVED (@handle, 99%)` vs `NO PUBLIC CLAIM FOUND`.
- **Verified Handles Table**: Platform, username, link, verification method, historical `valid_from` to `valid_to` date anchors.
- **Verified Contact Points**: Emails, official phone numbers, WhatsApp hashes, operational roles.
- **Bi-Temporal Relationships List**: Inbound/outbound edges with confidence scores.

### Component 6: Story Cluster Deduplication Studio (`<StoryClusters />`)
- **Visual Distinction**: Displays folded multi-wire articles as a single master card.
- **Elements per Cluster**:
  - Canonical Title & Domain source badge.
  - **Citation Weight Pill**: E.g., `⚡ 8 Reprints Folded` (shows amplification in national media).
  - Source Domains Icons/List (e.g. `reuters.com`, `ndtv.com`, `thehindu.com`).
  - Rolling Window timestamp (`First Seen: 2h ago` | `Updated: 10m ago`).
  - Generated MinHash executive summary excerpt.
  - Action Button: **`🔍 Autonomous Deep Dive`**:
    - Dispatches Scout Agent (Ollama/Groq) to evaluate journalistic depth score ($0.0 - 1.0$).
    - Dispatches 4 investigative search queries.
    - Profiles discovered personalities.
    - Displays modal report with extracted dossier links.

### Component 7: Bi-Temporal Knowledge Graph Studio (`<GraphStudio />`)
- **Fullscreen Canvas**: Cytoscape.js or React Flow canvas.
- **Physics Layout Selector**: Buttons to switch between `CoSE (Physics Force)`, `Concentric`, `Circle`, `Breadthfirst`.
- **Legend & Visual Styling**:
  - `PERSON` nodes: Azure Blue (#38BDF8)
  - `ORG` nodes: Emerald Green (#10B981)
  - `HANDLE` nodes: Platform brand colors (Twitter black, Telegram sky blue, YouTube red, etc.)
  - `CLUSTER` nodes: Violet (#8B5CF6)
- **Node Click Inspector (Slide-over panel)**:
  - Shows node ID, properties, bi-temporal assertion date, outbound edges, and action to launch OSINT profiling.
- **Export Toolbar**:
  - `📋 Copy Neo4j Cypher Statements`: Instantly copies ready-to-run Cypher ingestion code.
  - `📥 Export D3.js Force JSON`: Downloads graph topology for external visualization.

### Component 8: Human-in-the-Loop (HITL) Queue Deck (`<HitlQueue />`)
- **Review Card Layout**: Designed for rapid, fatigue-free analyst decision-making.
- **Card Content**:
  - Left: Entity Name $\rightarrow$ Candidate Target (`Narendra Modi ➔ @narendramodi (x)`).
  - Ambiguity Band Score: Circular progress ring (e.g. `74%`).
  - Pre-Approval Flag: E.g., `⚡ Pre-Approved (Single-Click)` for Tier A or loopback verified links.
  - Source URL and Evidence Excerpt box.
  - **Detected Conflict Callout**: Red warning banner if bio conflicts with article context (e.g., location mismatch).
  - External Verification Aid: Direct link to search candidate on Social Searcher (`https://www.social-searcher.com/search-users/?q=...`).
- **Analyst Actions**:
  - **Green Button**: `✅ Approve & Commit to Graph`
  - **Red Button**: `❌ Reject & Record Negative Constraint (sameAs = false)`
  - Optional Reviewer Notes field.

### Component 9: Tamper-Evident Audit Trail (`<AuditTrail />`)
- **Display**: High-density terminal/log style table.
- **Columns**: Timestamp (UTC), Action (`HITL_ITEM_QUEUED`, `HANDLE_AUTO_COMMITTED`, `NEGATIVE_CONSTRAINT_RECORDED`), Actor (`confidence_gate`, `analyst_1`), Target Entity ID, and Expandable JSON Details payload.
- **Filter**: Filter by actor, action name, or entity ID.

---

## 6. Frontend State Management & API Hook Blueprint

```typescript
// Example TanStack Query Hook blueprint for the redesigned frontend
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';

export const API_BASE = 'http://localhost:8000';

// 1. Telemetry Stats
export function useDbStats() {
  return useQuery({
    queryKey: ['db-stats'],
    queryFn: async () => (await fetch(`${API_BASE}/api/db/stats`)).json(),
    refetchInterval: 15000,
  });
}

// 2. Entities & Dossier
export function useEntities() {
  return useQuery({
    queryKey: ['entities'],
    queryFn: async () => (await fetch(`${API_BASE}/api/entities`)).json(),
  });
}

export function useEntityDossier(entityId: string | null) {
  return useQuery({
    queryKey: ['dossier', entityId],
    queryFn: async () => {
      if (!entityId) return null;
      return (await fetch(`${API_BASE}/api/entities/${encodeURIComponent(entityId)}/dossier`)).json();
    },
    enabled: !!entityId,
  });
}

// 3. Live OSINT Resolution Mutation
export function useResolveOsint() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { name: string; entity_type: string; official_website?: string }) => {
      const resp = await fetch(`${API_BASE}/api/osint/resolve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) throw new Error('OSINT resolution request failed');
      return resp.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['entities'] });
      queryClient.invalidateQueries({ queryKey: ['handles'] });
      queryClient.invalidateQueries({ queryKey: ['db-stats'] });
    },
  });
}

// 4. HITL Review Decision Mutation
export function useSubmitReview() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { item_id: string; decision: 'approve' | 'reject'; notes_or_reason?: string }) => {
      const resp = await fetch(`${API_BASE}/api/hitl/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) throw new Error('Review submission failed');
      return resp.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['hitl-pending'] });
      queryClient.invalidateQueries({ queryKey: ['db-stats'] });
      queryClient.invalidateQueries({ queryKey: ['audit-logs'] });
    },
  });
}
```

---

## 7. Quality & Polish Checklist for the Redesigned Frontend

- [ ] **DOM XSS Sanitization**: Ensure all raw text fields (headlines, descriptions, bio text, audit JSON) are rendered via React/Vue text nodes or sanitized through DOMPurify if HTML formatting is necessary.
- [ ] **SSRF & Dangerous URL Handling**: Prepend `target="_blank" rel="noopener noreferrer"` to all outbound social links; validate URLs before rendering.
- [ ] **Responsive Density**: Must render seamlessly on laptop displays ($1366 \times 768$), standard desktop monitors ($1920 \times 1080$), and multi-monitor operations centers.
- [ ] **Keyboard Accessibility**: `Escape` closes modals and drawers, `Enter` executes workbench search, `/` or `Ctrl+K` focuses global search.
- [ ] **Zero-Data / Loading State**: Clean dark-mode skeleton loaders for graph canvas and table rows while API requests are pending.
- [ ] **Toast Feedback**: Real-time toast notifications for connector completion, Cypher script copy to clipboard, and HITL approvals/rejections.
