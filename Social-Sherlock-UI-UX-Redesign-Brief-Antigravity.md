# SOCIAL SHERLOCK — FRONTEND UI/UX REDESIGN BRIEF

> **For:** Antigravity (coding agent executing this brief)
> **From:** Design audit by a Senior Product Designer / Front-End Architect, Palantir-style operational software (Gotham / Foundry / AIP design language)
> **Based on:** Frame-by-frame analysis of a 70-second screen recording of the live app (`localhost:5173`) covering 11 views: Command Center, Investigation Vault, Trend Radar, Vault Explorer, Fleet Studio, Data Vault, Network Intelligence, Auto-Sync Engine, Cookie Pool, Proxy Hub, System Configuration, Target Management.
> **Project:** Social Sherlock — AI-powered social media intelligence platform. Real-time OSINT collection, entity investigation, multidimensional sentiment/emotion analysis, network intelligence, trend monitoring, and audience intelligence (estimated, aggregate only). Sources: X, Telegram, Instagram, Facebook, Reddit, YouTube, news wire. Local inference (Qwen), PostgreSQL 16, Qdrant, FalkorDB.

---

## 0. HOW TO USE THIS FILE (READ FIRST, AGENT)

1. **This is a redesign of the presentation layer only.** Do NOT change backend APIs, API contracts, route paths, data-fetching logic, state shape, database calls, scraper logic, or business logic. If a visual change would require an API change, skip it and leave a `// TODO(design):` comment instead.
2. **Step 0 is inspection, not code.** Before editing, explore the repo: read `package.json`, the router, the global CSS / Tailwind config, and the shared components folder. Identify the actual framework, CSS approach, chart library, and icon library already in use, and work *with* them. Do not install a new UI framework. You may add `inter` / `JetBrains Mono` font files if fonts are not already managed.
3. **Work in the phases in §11, in order.** Complete one phase, run the build, and verify it compiles before starting the next. Commit (or clearly checkpoint) per phase if the environment supports it.
4. **Where this brief gives a token value, class pattern, or copy string — use it exactly.** Where it gives a principle, apply the principle and be consistent.
5. **When in doubt, choose the quieter option.** Fewer colours, fewer borders, fewer badges, less text. This product's problem is excess, not lack.
6. **Final verification (§12) is mandatory.** Do not declare completion until every checkbox you can test passes, and list any you could not verify.

**Hard rules — never violate:**

- The product name is **Social Sherlock**. The word `TRINETRA` must not appear anywhere — not in UI, comments added by you, alt text, or placeholder copy.
- Audience data is **estimated and aggregate**. Any audience/demographic UI must carry the word "Estimated" and must never present inferred demographics as measured fact (see §8.2).
- Trend features are **monitoring**, not prediction. Remove copy that claims prediction ("predictive analytics", "Trajectory Prediction") unless the underlying feature genuinely forecasts, and replace with monitoring language (see §9 copy table).
- No invented metrics. Do not add stats, percentages, or counts that are not already in the data.
- No gradients, no glow/neon effects, no glassmorphism, no decorative background grids — anywhere (see §4).
- Do not remove any existing feature or data point. Redesign = reorganise, re-hierarchy, re-style. Everything the user can do today must still be doable after.

---

## 1. EXECUTIVE VERDICT

**The backend capability is impressive. The frontend is hiding it.**

Social Sherlock does serious things — multi-platform collection, entity synthesis, network topology on 4,510 nodes, three-tier sentiment. But the UI reads as a "hacker dashboard template," not as an intelligence product an analyst would trust. In the recording, a trained eye cannot answer the platform's three core questions within 5 seconds on any screen:

1. *What am I looking at?* (object / target / topic)
2. *What matters / what changed?*
3. *What can I trust, and what do I do next?*

Everything instead shouts at once: ~15 accent colours on one screen, all-caps micro-labels at 9–10px, cards inside cards inside cards, pills inside pills, and internal engineering codenames ("Osam", "Deep Dorks", "90D Slicer") presented as if they were user-facing features.

**The Palantir lesson is not "dark theme." It is this: an operational interface earns trust through restraint, hierarchy, and provenance.** Gotham/Foundry are mostly monochrome. Colour is reserved for *meaning* (status, selection, alert). Every object is a first-class entity with a detail view. Every claim links to its evidence. Density is high — but it is *structured* density, aligned to a grid, with one obvious primary action per view.

This redesign therefore does four things, in this order:

| # | Move | Why |
|---|------|-----|
| 1 | **Impose a design system** — neutral base, ONE accent, semantic colour only, real type scale | Kills the visual noise in one stroke |
| 2 | **Fix the shell** — sidebar, top bar, page header pattern | Every page currently re-invents its header; the brand itself is cut off |
| 3 | **Re-architect Investigation Vault** — from one endless scroll into a tabbed object page with an evidence rail | This is the product's core screen and currently its worst |
| 4 | **Separate Analyst workspace from Operator/Admin tooling** | Cookies, proxies and session leases do not belong at the same level as investigations |

Everything else is polish on top of those four moves.

---

## 2. FRAME-BY-FRAME AUDIT — WHAT THE VIDEO ACTUALLY SHOWS

Timestamps refer to the source recording. These are observed defects, not opinions — fix each one.

### 2.1 Global / shell (visible in every frame)

| Defect | Evidence |
|---|---|
| **Brand is truncated.** The sidebar logo reads "SOCIAL SHERL" — the wordmark overflows its container on every screen. | 0:00–1:10, all frames |
| **Sidebar telemetry eats navigation space.** A "Platform Telemetry" card is permanently pinned at the bottom of the nav, pushing nav items and partially clipping ("Fleet Workers / Personas" cut off at the viewport edge). | All frames |
| **Three navigation taxonomies fight.** "Command & Analytics", "Osam ScrapeFleet", "System & Control" group analyst tools, scraper infrastructure, and system admin as peers. An analyst and a sysadmin are different users. | Left nav, all frames |
| **No global time context.** Intelligence is time-sensitive, yet there is no global time-range control, no timezone, and freshness is one tiny grey string ("Indexed: 05:17:27 PM") buried mid-page. | Investigation view |
| **No visible global search / command entry** in the app itself (the browser's find bar is not the app's). For an intelligence tool, ⌘K search across targets, posts and topics is table stakes. | All frames |

### 2.2 Command Center (0:00–0:01)

- Four unrelated panels (Emerging Topics, Sentiment Timeline, Demographics, KOLs) are squeezed into one viewport with equal visual weight — so none of them reads as important.
- The sentiment area chart uses teal + pink filled areas with no legible axis values and no legend a user can act on.
- Demographic bar chart shows ~5 bars in 5 different colours for a single metric — colour encoding nothing.
- KOL table percentages are right-aligned in red/green with no explanation of what the % means.

### 2.3 Investigation Vault (0:02–0:38) — the core screen, and the biggest problem

This single page consumes **36 of the 70 seconds** of the recording, almost all of it scrolling. Specifics:

1. **Four competing action rows before any content.** Row 1: vault stats bar + "Browse Raw Database Vault". Row 2: search input + `Rapid Intel` / `Osam Fleet` / `90D Slicer` toggles + `Force Rescan` + `Dispatch Mission` (primary blue) + `Target Scrape` (primary gold). Row 3: saved-dossier chips (including junk entries: "test query", "test query", "fcra", "fcra" — test data is visible in the production UI). Row 4: `Rapid Intel Harvest` + `Instant Vault Hit (< 200ms)` status chips. That is **at least 4 primary-styled buttons and 10+ controls before the first insight**.
2. **KPI strip colour chaos.** 10 (green), 26 (orange), 12 (blue), 3 (white), 0% (red). Five numbers, five colours, no semantic reason. The red `0% Threat / Bot Risk` visually screams *danger* for the safest possible value.
3. **Nine sections stacked in one scroll:** Executive Brief → Topic Clusters → Dorks & Artifacts → Timeline & Velocity → Emotion Timeline → Audience Demographics → Knowledge Graph → News Wire (18) → Social Feed (26) → DB Vault. The tab bar that lists them truncates mid-word ("Audience Demograp…") and functions as anchor links, so the user scrolls past ~8 screens of content to reach the feed.
4. **Synthesis without provenance.** "Executive Intelligence Synthesis" and "Strategic Assessment" present LLM-generated narrative as authoritative text. There are no inline citations, no "based on N posts" links that jump to evidence, no confidence indicator. For an intelligence product this is a trust bug, not a styling bug.
5. **Self-contradicting badges.** "Declassified • Level 2", "Official Use Only", "Creator Sector", "STATUS: POSITIVE TRACTION" — classification-theatre labels that mean nothing, in four different colours, on one card.
6. **Emotion timeline is rainbow spaghetti.** 6+ overlapping lines (supportive, against, sarcasm, anxiety, excitement…) with tiny legend chips, no isolation on click, no tooltip discipline, axis text at ~9px.
7. **Audience section buries its own caveat.** Age cohorts show "25–34 years: 96.2%" / "Other: 3.8%" — a distribution with effectively one bar, rendered as a chart. The important facts (this is *inferred*, N = 26 authors, K-anonymity ≥ 5) are present but styled as decorative green pills in the corner instead of as a clear, honest caption attached to the data.
8. **News / Social Feed cards waste space and hide the object.** Long rows of "• • •" separator dots, duplicated post text (the same ANI post appears twice), engagement numbers with no platform identity at a glance, and the one useful action ("Inspect Discussion & Likers") floating detached at the far right.
9. **Entity graph section renders empty** in-flow ("Entity & Target Intelligence Graph" panel shows nothing / a stray Telegram handle watermark) — a broken-looking panel inside the main scroll damages confidence in everything around it.

### 2.4 Post Intelligence Dossier modal (0:27–0:37)

- A data-dense "dossier" is squeezed into a narrow centred modal over a heavy blur — the background becomes unreadable smear, and the modal itself then needs *its own* internal tabs (Full Comment Thread / Likers & Engagers / Post Content & Media / Multimodal Intelligence / Raw Scraped Payload) and internal scroll.
- Default tab is an empty state ("No comments matched this filter") — the user's first experience of the dossier is that it contains nothing, even though the header says 48 likes / 6 comments / 14 shares.
- Raw internal IDs (`ID: x_422538e7`) and raw JSON payload are one tab away from the summary with no visual distinction between "analyst view" and "raw data view".

### 2.5 Trend Radar (0:39–0:43)

- Header stats repeat the KPI colour chaos: 39 Topics (blue), 34 Signals (green), 0 Exploding (orange — again alarming for zero), 9 Cross-Platform (purple).
- **Badge soup on every card:** `#1` + `POLITICS & GOVERNANCE` + `MASTER (7 EVENTS)` + `PEAK SATURATION` + `IN INDIA` + `EMERGING BREAKOUT` — up to 5 pills per card, each a different colour, several mutually contradictory (how is one topic both "Peak Saturation" and "Emerging"?).
- A score "61 /100" appears with no label explaining what the score *is*.
- Velocity / Momentum / Sentiment are three different formats on one card (`+7.4/hr`, `0x Accel`, `BALANCED`) — incomparable at a glance.
- Filter rows stack three deep (trajectory pills, then category dropdown + search, then platform pills with counts) before the first card.

### 2.6 Vault Explorer (0:44–0:46)

- A wall of near-identical small cards with green/red status text at ~10px. No table view, no density toggle, no obvious sort. This is tabular data forced into cards — the single most common dashboard anti-pattern.

### 2.7 Fleet Studio + Data Vault (0:47–0:53)

- "Launch Scrape Mission" form uses consumer-app language ("Mission", "Deploy Scrape Mission") for an admin operation, with platform tiles (Instagram / X / Facebook) that read as decoration.
- Data Vault post list: cards ~200px tall for 2 lines of text, lines of placeholder dots, hashtags as body text, no author avatar / platform icon prominence, no media thumbnail. Long Hindi/Hinglish post text truncates mid-sentence with no expand affordance.

### 2.8 Network Intelligence (0:54–1:01)

- Graph canvas sits **empty and black for several seconds** with a "Computing relationship topology…" message — no skeleton, no progressive render, no node count progress. It then pops in as a rainbow hairball: 4,510 nodes rendered at once, no cluster labels, no legend visible, no way to know what a colour means.
- Controls are jargon: `Floating`, `Impulse`, `Replay Cascade`. A new user cannot predict what any of them does.
- The genuinely valuable outputs — Key Opinion Leaders, bridge nodes, cross-target bridges (currently "0") — are *below* the graph, off-screen.

### 2.9 Auto-Sync / Cookie Pool / Proxy Hub (1:02–1:07)

- Raw session cookie files, mutex leases, proxy egress and archived session files are exposed as top-level product screens with archive tables listing `facebook_..._2d.txt`-style filenames. This is operator infrastructure — useful, but it must live behind an **Admin / Operator** boundary with destructive actions guarded, not beside "Investigation Vault" in the main nav.
- Cookie Pool header stat cards show `0 / 0 / 0` — empty chrome occupying a third of the screen.

### 2.10 System Configuration (1:08) — keep this pattern

- This is the best-designed screen in the app: left configuration index + right form panel, one primary action ("Save & Apply"), clear section title. **Use it as the structural reference for the redesign.** Remaining fixes: slider value labels, helper text contrast, and monospace styling for URLs/model names.

### 2.11 Target Management (1:09)

- A nearly empty page ("No targets configured") whose empty state gives the user no example, no import path, and no explanation of what a target *is* — despite targets being the object the entire platform revolves around.

---

## 3. DESIGN PRINCIPLES (THE PALANTIR OPERATING SYSTEM)

Apply these six principles to every decision not explicitly covered below.

1. **Objects, not dashboards.** The domain objects are: **Target, Post, Topic/Cluster, Author/KOL, Mission (collection job), Source**. Every object gets: a canonical header (name, type icon, key status), a detail view, and links to related objects. If a screen is not *about* an object or a list of objects, question why it exists.
2. **Monochrome by default, colour by exception.** The UI is neutral greys + white text. Colour appears only for: (a) the single interactive accent (selection, links, primary action), (b) semantic status (ok / warning / critical / running), (c) data series inside a chart — muted, ≤ 5 series. If colour doesn't encode meaning, remove it.
3. **Hierarchy through type and space, not boxes.** A heading, 16px of whitespace, and a hairline rule beat a bordered glowing card. Nesting depth in any view: **maximum 1** (a panel may contain rows; a panel may not contain panels that contain panels).
4. **Density with alignment.** Analysts want density — but on a strict 4px grid, with consistent row heights, column alignment, and tabular numbers. Dense ≠ cramped: minimum body text is 13px (§5.2).
5. **Provenance on everything.** Every number, synthesis paragraph, and chart carries: source(s), N (sample size), and freshness (relative time, e.g. "12 min ago"). Generated text carries citations to the posts/articles it summarises. Trust is the product.
6. **One primary action per view.** Exactly one filled accent button per screen region. Everything else is secondary (outlined) or tertiary (ghost/text). If two actions both look primary, neither is.

---

## 4. WHAT TO REMOVE (DELETION LIST — DO THESE FIRST)

Search the codebase and remove / replace all of the following:

- [ ] All CSS `linear-gradient` / `radial-gradient` backgrounds on panels, headers and buttons.
- [ ] All `box-shadow` glows / coloured shadows (`shadow-[0_0_...]`, neon drop-shadows). Shadows are permitted only as a subtle elevation shadow on modals/menus (§5.4).
- [ ] All decorative background grid/dot patterns behind content.
- [ ] Backdrop `blur` overlays heavier than `backdrop-blur-sm` — and never blur + darken so much that context is lost (see dossier fix, §8.3).
- [ ] Border radii > 8px on panels/cards (pills are allowed *only* for status chips and filter chips, §6.4).
- [ ] Rainbow / per-item random colours on KPI numbers, bars, badges, and table values.
- [ ] Classification-theatre copy: "Declassified • Level 2", "Official Use Only" (unless a real classification system exists), "Instant Vault Hit (< 200ms)", "90D Slicer". (Full copy replacements in §9.)
- [ ] Test/junk data rendered in UI chrome: saved-query chips like "test query", "fcra" duplicates must be deduped and truncated with a "+N more" pattern — do not hard-delete user data, but the chip row must cap at 5 visible + overflow menu.
- [ ] Duplicate content rendering (the same post rendered twice in News/Social feed — dedupe by post ID at render).
- [ ] Placeholder dot-rows ("• • • •") used as separators in post cards — replace with real metadata or nothing.
- [ ] Emoji in UI labels, buttons, and section headers. (Emoji inside *user-generated post content* stays untouched.)

---

## 5. DESIGN TOKENS (IMPLEMENT EXACTLY)

Create / overwrite the theme with these tokens. Names assume Tailwind CSS variables; if the project uses plain CSS or another system, create the same tokens as CSS custom properties under the same names.

### 5.1 Colour

```css
:root {
  /* Base — neutral, slightly blue-grey. No pure black, no pure white text. */
  --bg-app:        #0a0c10;  /* page background */
  --bg-surface:    #10131a;  /* panels */
  --bg-surface-2:  #161a23;  /* raised / hover / inset wells */
  --bg-overlay:    #1c212c;  /* menus, modals */
  --border:        #232833;  /* hairline, 1px everywhere */
  --border-strong: #303845;  /* inputs, emphasised dividers */

  /* Text */
  --text-primary:   #e6eaf2; /* headings, key values — contrast ≥ 12:1 on bg-surface */
  --text-secondary: #9aa4b2; /* body, labels — ≥ 5.5:1 */
  --text-muted:     #646e7e; /* metadata only, never body copy — ≥ 3.8:1, large/metadata only */

  /* THE accent — one interactive colour for the whole product (Palantir/Blueprint blue) */
  --accent:         #2e72d2;
  --accent-hover:   #4687dd;
  --accent-active:  #2963b8;
  --accent-tint:    rgba(46, 114, 210, 0.14); /* selected rows, active tabs, focus wash */

  /* Semantic — status ONLY, never decoration */
  --ok:       #238551;
  --warning:  #d9822b;
  --critical: #cd4246;
  --running:  var(--accent);

  /* Chart categorical palette — muted, colourblind-safer, max 5 series + grey */
  --chart-1: #4c90d9;  /* blue   */
  --chart-2: #3bb68f;  /* teal-green */
  --chart-3: #d9a441;  /* ochre  */
  --chart-4: #b07cc6;  /* muted purple */
  --chart-5: #d96c5f;  /* muted red */
  --chart-other: #5c6675; /* grey for "Other / rest" */
}
```

**Colour rules (enforce in code review of your own work):**

- KPI numbers are `--text-primary`. Always. A KPI gets a coloured element only when it *is* a status (e.g. a critical alert count), and then the colour is a small status dot/icon next to it — never the number itself.
- Platform identity (X, Telegram, Instagram…) is shown with the platform's **icon in monochrome** + name. Do not colour-code platforms with brand colours across the UI. (Exception: the tiny platform icon inside a post card may use its brand glyph, monochrome rendering preferred.)
- Sentiment: positive = `--chart-2`, negative = `--chart-5`, neutral = `--chart-other`. Everywhere. No exceptions, no pink/teal area fills.
- A zero value is neutral, never red/orange. `0% bot risk` and `0 exploding trends` are *good/normal* states and must look calm.

### 5.2 Typography

```css
/* UI font: Inter (fallback: system-ui). Data/IDs/hashes/timestamps-in-tables: JetBrains Mono. */
--font-ui:   "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
--font-mono: "JetBrains Mono", ui-monospace, "SF Mono", Consolas, monospace;
```

| Role | Size / Line-height | Weight | Usage |
|---|---|---|---|
| Page title | 20 / 28 | 600 | One per page, in page header |
| Section title | 14 / 20 | 600 | Panel / section headers |
| Body | 13 / 20 | 400 | Default text, post content, synthesis |
| Body small | 12 / 18 | 400 | Secondary descriptions, table cells (dense) |
| Label / overline | 11 / 16, uppercase, `letter-spacing: 0.06em` | 600, `--text-muted` | Eyebrow labels, column headers, KPI labels |
| KPI value | 24 / 28 | 600, tabular-nums | KPI strip numbers |
| Mono data | 12 / 18 | 400 | IDs, URLs, model names, file names, code |

**Type rules:**

- **Nothing below 11px anywhere.** The current UI's 9–10px text is the #1 readability failure in the video.
- All numbers in tables/KPIs use `font-variant-numeric: tabular-nums`.
- All-caps is allowed ONLY for the 11px overline style above. Sentences, buttons, badges and card titles are sentence case. (This alone will remove ~50% of the "shouting".)
- Max line length for synthesis/narrative text: `65ch`. Long-form LLM output must not stretch full-width.

### 5.3 Spacing, radius, layout grid

```css
/* 4px base grid — use only these steps: 4, 8, 12, 16, 24, 32, 48 */
--radius-sm: 4px;  /* inputs, chips inner, small buttons */
--radius-md: 6px;  /* buttons, cards, panels — the default */
--radius-lg: 8px;  /* modals, large containers — the maximum */
--sidebar-w: 232px;
--sidebar-w-collapsed: 56px;
--topbar-h: 48px;
--page-padding: 24px;
--panel-padding: 16px;
```

- Page content max-width: **none** (operational tool — use the full width), but panels align to a 12-column grid with 16px gutters.
- Consistent panel anatomy: `16px padding`, header row (title left, actions right), `1px solid var(--border)`, `background: var(--bg-surface)`, `border-radius: var(--radius-md)`.
- Row heights: table rows 36px (comfortable) / 32px (dense), list rows min 40px, nav items 32px, buttons 32px (sm 28px, lg 36px). Minimum click target 28px height, 32px preferred.

### 5.4 Elevation

```css
--shadow-menu:  0 4px 16px rgba(0,0,0,0.40);
--shadow-modal: 0 12px 32px rgba(0,0,0,0.50);
```

No other shadows. Elevation is communicated by background step (`surface → surface-2 → overlay`) + border, not shadow.

### 5.5 Focus & interaction states (accessibility floor)

- Every interactive element gets a visible focus ring: `outline: 2px solid var(--accent); outline-offset: 1px` on `:focus-visible`.
- Hover states: background shifts one step (`--bg-surface-2`), never a colour change to text alone.
- Disabled: `opacity: 0.45`, `cursor: not-allowed`, no hover.
- All text/background pairs must meet **WCAG AA** (4.5:1 body, 3:1 large). `--text-muted` is for metadata/overlines only.
- Never encode meaning by colour alone — status always pairs colour + icon or text label.

---

## 6. SHARED COMPONENTS (BUILD THESE BEFORE TOUCHING PAGES)

Create/replace these in the shared components directory. Pages must be rebuilt from these primitives — do not hand-roll per-page variants.

### 6.1 `PageHeader`
Anatomy: `[Type icon] Title (20px) — subtitle (13px, secondary, one line)` on the left; right side: freshness indicator (`Updated 12 min ago` + refresh icon-button) and page actions (max 1 primary). Below: optional stat strip or filter bar. Used identically on every page. The current per-page hero banners (big rounded gradient header blocks on Trends / Network / Config) are deleted and replaced by this.

### 6.2 `KpiStrip` / `StatCard`
- Label (11px overline) / Value (24px, primary colour, tabular) / Delta-or-context line (12px, secondary) — e.g. `↑ 12% vs previous 24h` or the plain-English meaning (`Multi-platform thread tracking`).
- No icon-in-coloured-box. An optional small status dot is the only colour allowed.
- A strip is a single panel divided by hairlines, NOT N separate floating cards.

### 6.3 `Button`
Variants: `primary` (accent fill, white text — max 1 per view region), `secondary` (surface-2 fill, border-strong), `ghost` (transparent, secondary text), `danger` (critical fill — destructive only), each in sm/md/lg. Icon + label buttons keep icon at 14px, gap 6px. Toggle actions (e.g. Force Rescan) are switches or checkbox-buttons, visually distinct from action buttons — today toggles and CTAs are indistinguishable.

### 6.4 `Chip` / `Badge` taxonomy (this fixes badge soup)
Only four chip types may exist. Anything that doesn't fit one of these becomes plain text.

| Type | Style | Used for | Example |
|---|---|---|---|
| Status | Dot + text, semantic colour tint bg | Lifecycle/health | `● Running`, `● Failed` |
| Type | Neutral surface-2, secondary text | Object/category type | `News article`, `Reddit thread` |
| Filter | Outlined, removable (×) | Active filters only | `Platform: X ×` |
| Count | Neutral, mono numbers | Attached to tabs/labels | `News Wire · 18` |

Max **2 chips per card header**. Trend cards currently carry 5 — reduce to: category (Type) + one trajectory status (Status). Everything else moves into the card body as labelled rows.

### 6.5 `Tabs`
Underline style (2px accent underline for active, no filled pill backgrounds), 13px text, count suffix in `--text-muted`. Tabs must never truncate: if they overflow, they scroll horizontally or collapse into a "More" menu — `Audience Demograp…` is a failing state. Investigation tabs become **real tabs** (content switches) not anchor links down an endless page — see §8.2.

### 6.6 `DataTable` (default for lists of >10 homogeneous items)
- Sticky header, 11px overline column labels, row hairlines (no zebra striping, no card-per-row), sortable columns with arrow affordance, right-aligned numerics, row hover → surface-2, row click → opens object in inspector (§6.8).
- Density toggle (Comfortable / Compact) in the table toolbar, persisted to localStorage.
- Vault Explorer, Scan Audit Logs, Cookie/Proxy admin tables, and KOL lists all migrate to this component. Cards are reserved for heterogeneous, narrative content (trend topics, posts).

### 6.7 `PostCard` (social/news item)
Anatomy, in order, no exceptions:
```
[Platform icon] Author handle (13px, 600) · Platform name · Relative time     [Status chips ≤1]
Post text (13px, max 3 lines, "Show more" expands in place)
[Media thumbnail  (if any) — 16:9, radius-sm, left, 160px wide]
♥ 1,374   💬 212   ↗ 48   👁 12.4k        (icon + tabular number, secondary, one row)
                                    [ Inspect › ]  (ghost button, bottom-right, part of the card footer)
```
No dot-separator rows. No duplicated text. Author, platform and time must be scannable in <1s. Non-English text (Hindi/Hinglish posts are common in this dataset) gets `lang` handling and must not truncate mid-word without an expand control.

### 6.8 `Inspector` (right slide-over detail panel) — replaces centre modals for objects
Width 480px (560px for the Post Dossier), slides over content from the right, header with object title + close (Esc), its own tabs inside if needed, independent scroll, background content remains visible and legible (scrim at 40% black, **no blur**). Opening a post, author, topic or node anywhere in the app opens the Inspector — one consistent pattern instead of modals here, pages there, expansion elsewhere.

### 6.9 States: `EmptyState`, `LoadingSkeleton`, `ErrorState`
- **EmptyState:** icon (24px, muted), one-line explanation of *why it's empty*, one primary next action. Target Management's "No targets" and Cookie Pool's `0/0/0` are the reference failures — an empty state must teach, not just declare.
- **LoadingSkeleton:** grey blocks matching the final layout's geometry (panels, rows, chart area). Mandatory for: Network graph (with live progress text: "Loading 4,510 nodes…"), Investigation synthesis, Vault lists. No full-screen spinners; no blank black canvases.
- **ErrorState:** what failed, whether data shown is stale, and a Retry button. Never a silent empty panel (the in-flow entity graph at 0:17 currently fails silently — it must show skeleton → content, or an explicit error/empty state).

### 6.10 `Chart` wrapper rules (applies to every chart, any library)
- Every chart gets: title (14px), subtitle stating **metric + unit + time range + N** ("Sentiment score, −1 to +1, last 24h, 3,935 comments"), legend (interactive: click isolates a series, hover highlights), axis labels ≥ 11px in `--text-secondary`, gridlines `--border` horizontal only.
- Area charts: max 2 filled series, fill opacity ≤ 0.25, line 2px on top. Line charts: max 5 series by default; additional series behind a "Show all" toggle (fixes the emotion spaghetti — default to Supportive / Against / Neutral, rest opt-in).
- No chartjunk: no 3D, no gradients in fills, no rounded bar caps larger than 2px, bars for a single metric use ONE colour (`--chart-1`), colour varies only when the category *is* the encoding and a legend explains it.
- Tooltips: surface-overlay background, mono numbers, series dot + name + value. Consistent across all charts.
- Sparklines in KPI cards: 1px line, `--chart-1`, no fill, no axes.

---

## 7. THE SHELL (APP FRAME)

### 7.1 Sidebar — rebuild
```
┌─────────────────────────────┐
│ ◉ SOCIAL SHERLOCK           │  ← wordmark must fit: 15px, 700, letter-spacing 0.04em.
│   Social Intelligence       │     If it doesn't fit at 232px, stack the subtitle — never clip.
├─────────────────────────────┤
│ WORKSPACE                   │  (11px overline group labels)
│  ◈ Command Center           │
│  ◎ Investigation Vault      │
│  ↗ Trend Radar              │
│  ▦ Vault Explorer           │
│ COLLECTION                  │
│  ⚡ Collection Studio       │  ← renamed from Fleet Studio (§9)
│  ▤ Data Vault               │
│  ◉ Network Intelligence     │
│  ↻ Auto-Sync                │
│ ADMIN                       │  ← visually separated; consider collapsed by default
│  ⚙ System Configuration     │
│  ⌖ Target Registry          │
│  ≣ Scan Audit Logs          │
│  💬 RAG Chat  /  👥 Users    │
│  🔑 Sessions & Cookies      │  ← Cookie Pool + Proxy Hub move here, renamed (§9)
│  🌐 Proxy & Egress          │
├─────────────────────────────┤
│ ● All systems operational › │  ← ONE-LINE health footer, opens a popover with
└─────────────────────────────┘     DB / Vector / Workers detail (replaces the
                                    permanent telemetry card)
```
- Active item: `--accent-tint` background + 2px accent left bar + primary text. Inactive: secondary text, icon 16px muted.
- Sidebar is collapsible to 56px icon rail (persist preference). At <1280px viewport it defaults to collapsed.
- The browser tab title / favicon and the in-app brand must match: "Social Sherlock".

### 7.2 Top bar (new — 48px, all pages)
Left: breadcrumb or current object context. Centre-left: **global search** input (`Search targets, posts, topics…  ⌘K`, min width 320px) that opens a command-palette style results panel grouped by object type. Right: **global time-range selector** (`Last 24h ▾` — presets 1h / 24h / 7d / 30d / Custom; this value is shared state across Command Center, Investigation, Trends), environment/status indicator, user avatar menu. This bar is why per-page filter chaos can be deleted: time and search live once, globally.

### 7.3 Page layout template
```
<TopBar/>
<PageHeader/>            ← title, subtitle, freshness, ≤1 primary action
[FilterBar if needed]    ← one row max, sticky under header on scroll
[Content: 12-col grid]   ← panels, tables, charts
```
Pages must not invent their own hero banners, stat rainbows, or filter stacks outside this template.

---

## 8. PAGE-BY-PAGE SPECIFICATION

### 8.1 Command Center (`/`)
**Job of the page:** answer "what changed in the last 24h?" in 10 seconds. It is a briefing, not a mini-version of every other page.
- Row 1: `KpiStrip` — Posts indexed · Comments · Active trends · High-risk items (status dot only if > 0).
- Row 2 (2fr / 1fr): **Emerging topics** ranked list (rank, topic, momentum sparkline, source count — click → Trend Radar filtered) | **Needs attention** list (failed syncs, exploding trends, toxicity spikes — each with severity Status chip; empty state: "Nothing needs attention").
- Row 3 (1fr / 1fr): Sentiment timeline (2-series area chart per §6.10, with time-range inherited from TopBar) | Top KOLs table (5 rows: author, reach, Δ influence — with the % *labelled*, e.g. "Influence Δ 7d").
- Demographics do NOT belong here (they're per-target, estimated, and deep) — remove from Command Center; they live in Investigation → Audience tab.
- Every panel header has a "View all ›" link to the owning page. No dead panels.

### 8.2 Investigation Vault (`/investigate`) — PRIORITY 1, rebuild fully
This is the product. Restructure from mega-scroll to an **object page**:

```
<PageHeader: target name as title, e.g. "Rahul Gandhi" · Type chip: Person · 
            subtitle: "Investigation · 41 missions · Updated 12 min ago"     [↻ Rescan] [Export brief]>

[Target switcher: search/select — replaces the search+toggles+chips pile-up]
  One search input. Saved dossiers become a dropdown in the switcher (deduped,
  capped, searchable) — not a chip wall. Collection options (Rapid Intel etc.)
  move into ONE "Collection options" popover next to Rescan.

<KpiStrip: Wire articles 10 · Social discussions 26 · Search artifacts 12 ·
           Topic clusters 3 · Bot risk 0% (label: "Toxicity index 0.0")>

<Tabs (real tabs, content swaps, URL-synced ?tab=)> 
  Brief | Topics (3) | Timeline | Emotion | Audience | Graph | News (18) | Posts (26) | Artifacts (12)
```

- **Brief tab (default):** two-column — main column (max 65ch): Strategic Assessment summary, then Executive Synthesis. Synthesis paragraphs get **citation markers** `[1] [2]` that scroll/highlight the evidence in the right rail. Right rail (320px): "Key signals" panel (Bot/astroturf ratio, Community toxicity, Copypasta clusters, Organic sentiment — as labelled rows with plain-language captions, not 4 mini-cards) + "Evidence" list (the posts/articles behind the synthesis; click → Inspector).
  - Verdict language like "Positive traction" becomes a Status chip with a one-line basis ("Positive traction — 58% positive of 26 discussions"), never a bare green banner.
- **Topics tab:** topic list as table/rows (topic, evidence points, sentiment split bar, trajectory). Selecting a topic expands its synthesis inline. The single segmented sentiment bar (Pos/Neu/Neg in chart colours, with % labels) replaces the current corner widget.
- **Timeline tab:** volume + velocity chart (§6.10) with event markers; below it, a chronological event list.
- **Emotion tab:** line chart, default 3 series, "Show all emotions" toggle, click legend to isolate. State the model in the subtitle: "Emotion — 3-tier pipeline (heuristics → DeBERTa-v3 → Qwen), 3,935 comments".
- **Audience tab:** header caption, always visible, before any chart:
  > "Estimated from public author bios, location fields and language signals. Aggregate cohorts only · N = 26 authors · Cohorts smaller than 5 are suppressed."
  Then: Age / Geography / Language / Profession as four simple horizontal bar panels, one colour each (`--chart-1`), % + count labels. A distribution with <3 meaningful buckets renders as a **sentence**, not a chart ("96% of identified authors appear to be 25–34" + note). This honesty is a feature — faculty/evaluators reward it.
- **Graph tab:** the §8.5 network component, scoped to this target.
- **News / Posts tabs:** `PostCard` lists (§6.7) with platform filter chips (Filter type, removable) and sort control. Deduped by ID.
- **Artifacts tab:** the "Dorks & Docs" content renamed **Search Artifacts** — a `DataTable` (query, engine, results, captured time) with the raw payload available per-row in the Inspector's "Raw data" section.
- Sticky mini-header on scroll within the page: target name + tabs remain reachable; the user must never scroll-hunt for navigation again.

### 8.3 Post Intelligence Dossier → Inspector (replaces the modal)
Convert the centred modal to the §6.8 Inspector. Header: platform icon, author, post ID in mono with copy button. Stat row (Likes / Comments / Shares / Reach as labelled values, not coloured boxes). Tabs inside: **Discussion** (default — and default to the tab that HAS content; if comments = 0, default to Content), **Engagers**, **Content & Media**, **Analysis** (multimodal/sentiment), **Raw data** (JSON in a mono code block with copy button, clearly labelled raw). Empty discussion state: one line + the ingest action as a secondary button ("Ingest full comment thread") — not a gold primary banner.

### 8.4 Trend Radar (`/trends`)
- Header per template; stats into the `KpiStrip` (all values primary-coloured; "Exploding" gets a warning status dot only when > 0).
- Filters collapse to ONE row: trajectory segmented control (`All · Emerging · Surging · Peaking · Fading`) + category select + search. Platform filtering becomes a multi-select dropdown with counts inside it — not a second pill row.
- Trend card redesign:
  ```
  #2 · Entertainment & Culture                          Score 57 — Momentum (labelled!)
  Viral Indian Social Media Mixes Political Satire…     [Status: Emerging]
  ────────────────────────────────────────────────
  Summary (3 lines max, clamp, expand)
  Velocity +10.8/hr   Momentum 1.3×   Sentiment Balanced (split bar)
  Sources: X · YouTube          6 sub-events ▾ (expands in card)
                              [View timeline] [Deep scrape →] (one secondary, one ghost)
  ```
  Define the score in a tooltip/label — if it's momentum, call it "Momentum score". Remove MASTER/PEAK/IN INDIA badge stacks; region and event count become plain metadata text.
- Grid: 3 columns ≥1600px, 2 columns ≥1100px, 1 below. Equal card heights per row; summary clamped so cards align.

### 8.5 Network Intelligence (`/fleet/network`)
- Layout: graph canvas (flex) + **right rail (320px) always visible**: Legend (node colour = platform / community — pick ONE encoding and label it), Selected node summary (empty state: "Select a node to inspect"), Top KOLs & Bridges list (moved UP from below the fold — this is the insight, the graph is the exploration).
- Loading: skeleton panel + progress text with counts; render progressively (clusters first) if the library supports it; never a silent black canvas > 1s.
- Controls renamed to verbs a user can predict: `Floating / Impulse` → Layout: `Force / Radial / Hierarchy` segmented control; `Replay Cascade` → `Replay spread` with a play icon and a plain tooltip. Zoom/fit/reset as icon buttons with tooltips, bottom-right of canvas.
- At 4,510 nodes, default to **cluster/aggregated view** (community bubbles sized by members, labelled) with "Expand cluster" on click — a hairball helps no one. Provide node search (in the rail) that highlights and centres a node.
- Header stats as KpiStrip: Nodes 4,510 · Edges 4,513 · Monitored targets 34 · Cross-target bridges 0 (with caption "No bridges detected between monitored targets" when 0, so zero reads as a finding, not a bug).
- Export buttons (Maltego CSV / Gephi GEXF) become one secondary `Export ▾` menu in the PageHeader.

### 8.6 Vault Explorer (`/vault`)
Replace the card wall with `DataTable` (§6.6): columns Type icon · Title/summary (2-line clamp) · Platform · Target · Sentiment (split-dot or labelled value) · Captured (relative time, mono on hover-full) · Status. Toolbar: search, platform filter, type filter, density toggle, result count ("3,856 posts"). Row click → Inspector. Keep a card/grid view only if it already exists as a toggle — table is the default.

### 8.7 Collection Studio (Fleet Studio) + Data Vault
- Rename per §9. The launch form becomes a standard settings-style form: Target/handle input, Platform multi-select (checkbox rows with monochrome icons, not decorative tiles), Depth/options, Schedule — then ONE primary `Start collection`. Active missions become a `DataTable` with Status chips and progress bars (thin, accent, with % label) instead of near-empty panels. ("Mission Terminal: Live Scrape Stream" → a collapsible log panel, mono 12px, with pause/copy.)
- Data Vault post list migrates to `PostCard` (§6.7) — killing the 200px-tall empty cards.

### 8.8 Auto-Sync, Sessions & Cookies, Proxy & Egress (Admin)
- Move under the **Admin** nav group (§7.1). Add a one-line page subtitle explaining risk ("Session files grant account access. Handle as credentials.").
- Auto-Sync: monitored targets as `DataTable` (Target · Platform · Cadence · Last run · Status chip · actions). Schedule editor as a form, not a hero banner ("7 Days" as a giant stat is deleted). Destructive actions (disable all, delete target) require a confirm dialog naming the consequence.
- Sessions & Cookies: file names in mono, pool stats as a simple labelled row (no 0/0/0 hero cards when empty → EmptyState), "Health check" result inline. Never render cookie *values* in the UI — file names and metadata only.
- Proxy Hub: same table treatment; empty pool → EmptyState with "Add proxy" primary action and a one-line explanation of format.

### 8.9 System Configuration (`/config`) — polish only
Keep the two-pane structure. Fixes: form labels 12px secondary + helper text where a value is non-obvious; inputs get `--bg-surface-2` + border-strong + radius-sm; URLs/model names/keys in mono font; sliders show their value bubble/label inline (Temperature `0.25`, Max tokens `400`) with min/max captions; section nav (left) uses the same active style as the main sidebar; "Save & Apply" stays the single primary, "Reset to defaults" becomes ghost + confirm dialog; add a "Test connection" result inline (success Status chip / error ErrorState) instead of silent click. Secrets fields: password-type inputs with reveal toggle.

### 8.10 Target Registry (`/targets`)
- Empty state redesign: explanation ("A target is a person, organisation or topic Social Sherlock monitors continuously."), an example target card (clearly labelled Example), and primary `Add your first target` + secondary `Import from investigation`.
- Populated state: `DataTable` (Name · Type · Platforms · Last collected · Status · ⋯ menu). Add-target becomes a slide-over form (Name, Type select, Handles per platform, Keywords) — not a bare 3-field strip on an empty page.

---

## 9. COPY & NAMING (RENAME TABLE — APPLY GLOBALLY)

Intelligence products use plain, precise language. Internal codenames are not UI. Apply with find/replace across all UI strings (do NOT rename internal code identifiers, API fields, or file names — display strings only):

| Current UI string | Replace with |
|---|---|
| Osam ScrapeFleet / Osam Fleet | Collection |
| Fleet Studio | Collection Studio |
| Launch / Deploy Scrape Mission | Start collection |
| Dispatch Mission | Run investigation |
| Target Scrape (button) | Scrape target |
| Osam Scrape (button) | Scrape |
| Rapid Intel Harvest | Quick collect |
| Instant Vault Hit (< 200ms) | Served from index (status text, or remove) |
| Deep Dorks & Docs | Search Artifacts |
| Dorks & Artifacts | Search Artifacts |
| 90D Slicer | (remove from UI — if it is a time-window, label it "Last 90 days") |
| Cookie Pool | Sessions & Cookies |
| Proxy Hub | Proxy & Egress |
| Platform Telemetry | System status |
| Threat / Bot Risk 0% | Bot risk: None detected |
| Declassified • Level 2 / Official Use Only | (delete, unless a real classification exists) |
| "Real-time OSINT collection, predictive analytics & entity intelligence" | "Real-time OSINT collection, entity investigation & trend monitoring" |
| "predictive analytics" / "Trajectory Prediction" | "trend monitoring" / "Momentum & trajectory" |
| Key Opinion Leaders (KOL) & Bridges | Influential accounts & bridges |
| Mission Terminal: Live Scrape Stream | Collection log |

Voice rules: sentence case; verbs on buttons (`Start collection`, not `Deploy`); no exclamation marks; no "AI-powered" in UI chrome; every abbreviation expanded on first use per page (KOL → "Key Opinion Leaders (KOL)" in a tooltip or first mention).

---

## 10. ACCESSIBILITY, RESPONSIVENESS & PERFORMANCE (NON-NEGOTIABLE)

- [ ] WCAG AA contrast for all text (§5.5). Run an automated check (axe or Lighthouse) on Investigation and Trends; zero critical violations.
- [ ] Full keyboard path: sidebar, tabs, tables, inspector (Esc closes, focus trapped in menus/modals, focus returns to trigger).
- [ ] All icon-only buttons have `aria-label` + tooltip.
- [ ] Charts have a text alternative: an accompanying data summary or a "View as table" toggle on the Emotion and Sentiment charts.
- [ ] `prefers-reduced-motion`: disable graph physics animation intro and panel transitions.
- [ ] Target viewport: desktop-first, fully usable at **1280×800** without horizontal scroll or clipped brand/nav; functional (stacked) at 1024px. Mobile is out of scope for this pass — do not break the desktop experience chasing it.
- [ ] Perceived performance: skeleton states (§6.9) on every async panel; route-level code-splitting if the router supports it; the Network graph must show progressive feedback within 300ms of navigation.
- [ ] Truncation discipline: any truncated string (handles, titles, tab labels) gets `title`/tooltip with the full value. Tabs and brand must never hard-clip (§6.5, §7.1).

---

## 11. IMPLEMENTATION PLAN (EXECUTE IN THIS ORDER)

**Phase 0 — Inventory (no visual changes)**
List the framework, CSS system, chart/graph libraries, icon set, and the file locations of: theme tokens, sidebar, page headers, and each page component. Output this as a comment at the top of your working notes / PR description. Confirm route paths and keep them unchanged.

**Phase 1 — Tokens & shell**
Implement §5 tokens as the single source of theme truth; delete gradients/glows per §4; rebuild sidebar (§7.1) and add TopBar with global search UI + time-range selector (§7.2) wired to existing state where available (if global time state doesn't exist, implement as shared context consumed by Command Center + Investigation + Trends only). Fix the truncated brand. Replace the telemetry card with the one-line health footer + popover (reuse existing telemetry data).

**Phase 2 — Shared components**
Build §6 components (PageHeader, KpiStrip, Button, Chip, Tabs, DataTable, PostCard, Inspector, state components, Chart wrapper conventions) alongside existing ones. Migrate buttons/chips app-wide to the new variants via find/replace of the old classes.

**Phase 3 — Investigation Vault (Priority 1)**
Rebuild per §8.2: object-page header, target switcher, tabbed content (URL-synced), Brief with evidence rail + citations, Audience honesty caption, dedupe, chip cap. Convert Post Dossier modal → Inspector (§8.3).

**Phase 4 — Trends + Network**
Trend card redesign + single filter row (§8.4). Network: right rail, legend, cluster-first rendering, renamed controls, loading skeleton (§8.5).

**Phase 5 — Lists & Admin**
Vault Explorer → DataTable (§8.6). Collection Studio + Data Vault (§8.7). Admin group: Auto-Sync, Sessions & Cookies, Proxy & Egress (§8.8). Config polish (§8.9). Targets empty state (§8.10). Command Center restructure (§8.1) last, reusing finished components.

**Phase 6 — Copy sweep + QA**
Apply §9 rename table to all display strings. Run §12 checklist. Run build + lint. Screenshot every page at 1440×900 and 1280×800 and compare against §12.

**Constraints throughout:** no API/route/logic changes (§0.1); no new UI framework; no feature removal; if a spec item conflicts with the existing data shape, implement the visual pattern with the data that exists and note the gap — do not fabricate data.

---

## 12. ACCEPTANCE CHECKLIST (VERIFY BEFORE DECLARING DONE)

**System**
- [ ] "SOCIAL SHERLOCK" wordmark fully visible at 1280px and in collapsed rail (icon only).
- [ ] Zero gradients, zero glow shadows, zero radii > 8px in the shipped CSS (grep to prove it).
- [ ] No text below 11px; no KPI number in a decorative colour; zero values render neutral.
- [ ] Exactly one primary (accent-filled) button per view region on every page.
- [ ] Max 2 chips on any card header; tabs never truncate.
- [ ] `TRINETRA` appears nowhere (grep the repo's UI strings).

**Investigation**
- [ ] Page loads on the Brief tab; switching tabs does not scroll the page; tab state is in the URL.
- [ ] Synthesis paragraphs show citation markers; clicking one highlights evidence.
- [ ] Audience tab shows the "Estimated… N = … cohorts < 5 suppressed" caption above the charts.
- [ ] No duplicate posts; saved-dossier list capped with overflow.

**Trends / Network**
- [ ] Trend score is labelled with what it measures; one filter row only.
- [ ] Network shows skeleton + progress within 300ms; legend and KOL/bridges rail visible without scrolling; cluster view is the default.

**General**
- [ ] Every list of >10 homogeneous items is a DataTable with sort + density.
- [ ] Every empty state explains + offers a next action; every async panel has a skeleton; the entity graph can no longer render as a silent blank.
- [ ] Post Dossier opens as a right Inspector; Esc closes it; background stays legible.
- [ ] Lighthouse/axe: no critical a11y violations on Investigation and Trends.
- [ ] Build and lint pass clean.

---

## 13. REFERENCE — THE LOOK IN ONE PARAGRAPH

If every screenshot of the finished product were printed in greyscale, it should still look designed: clear titles, aligned numbers, hairline structure, obvious primary actions. Colour, when it appears, should startle slightly — because it means something. Think Palantir Gotham's object views, Foundry's Workshop modules, Linear's restraint, and a broadsheet newspaper's grid. Not a cyberpunk poster, not a crypto dashboard, not a template. **Quiet surface, serious data, evidence one click away.**

*End of brief.*
