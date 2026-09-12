# Task: Extend Handle Resolution — Dorking, Knowledge Graph, and India-Scoped Connectors

Read `agent.md` first — the non-negotiable design principles there govern every connector below without exception.

## Goal

Extend `news_aggregator_agent`'s handle-resolution step (currently: Groq moniker extraction → live search grounding → bio-corroboration scoring → human confirm → commit to graph) to reliably resolve X, Telegram, Instagram, Facebook, Reddit, and YouTube handles for India-based persons/organizations, using only self-disclosed or authoritative signals.

## Signal tiers (scoring backbone)

| Tier | Signal | Base score | Notes |
|---|---|---|---|
| A | ECI Form-26 affidavit, PIB/ministry directory, Wikidata structured property | 0.90 | Can clear auto-commit alone |
| B | Website footer/header, bio link (X/IG/YouTube Links section), Telegram About text, WhatsApp number match, bidirectional loopback | 0.55 | Needs a 2nd independent B/C signal or a loopback confirm |
| C | `site:` dorking, Google Knowledge Graph disambiguation, username-existence check, GMB listing, news-wire tag | 0.30 | Candidate-generating only, never auto-commits alone |
| D | Manual spot-check (Social Searcher or similar) | n/a | Human reviewer UI only — never called from pipeline code |

**Scoring rules:**
- Tier A alone can clear auto-commit.
- Tier B stacks with one more independent B/C signal; total capped at 0.95 without an A or loopback confirm (prevents two signals sourced from the same bad result from faking certainty).
- Loopback confirmation (candidate account links back to the source) is a flat boost to 1.0.
- **≥ 0.85** → enters the human review queue pre-approved for single-click confirm (per agent.md principle 6, this still requires a human click — it is never silently committed).
- **0.50–0.85** → standard review queue, ordered by score.
- **< 0.50** → discard candidate, keep searching, don't surface to reviewer.

## Connectors to build

### 1. `dork_generator.py` (extends `search_grounder.py`)
- Input: entity name (+ transliteration variants), entity_type, optional role/affiliation, target platform.
- Generates query templates per platform, e.g.:
  - `site:t.me "{name}"`
  - `site:instagram.com "{name}"`
  - `site:x.com OR site:twitter.com "{name}" ("{role}" OR "{affiliation}")`
  - `site:facebook.com "{name}"`
  - `site:youtube.com "{name}"`
- Execute via a compliant search API — **Brave Search API, Bing Web Search API, or Google Programmable Search Engine (CSE)**. Do not scrape Google's own SERP directly; it violates Google's ToS and gets IPs rate-limited/blocked.
- Output: top-N result URLs → feed into existing `search_grounder.py` scoring path as Tier C candidates.

### 2. `kg_search_connector.py`
- Calls `GET https://kgsearch.googleapis.com/v1/entities:search?query={name}&types={Person|Organization}&limit=5&key={API_KEY}`.
- Use for: (a) entity disambiguation before resolution starts, (b) extracting `url` (official website) to pass to connector #3, (c) extracting the Wikipedia link to pass to connector #4.
- **Do not treat this as a direct source of social handles** — the public API response doesn't reliably include them.

### 3. `website_footer_parser.py`
- Input: entity's official website URL (from the KG connector or existing sources).
- Crawls homepage, footer, header, and `/contact` page for outbound social URLs — generalize the existing bio-link-hub parser to treat the whole site as the hub, since dedicated Linktree-style pages are uncommon for Indian entities.
- Output: Tier B candidates per platform found.

### 4. `wikidata_connector.py`
- Input: Wikipedia URL or entity name.
- Resolve to a Wikidata QID, fetch `https://www.wikidata.org/wiki/Special:EntityData/{QID}.json`.
- Extract whichever social-handle properties exist on the item — coverage varies, don't assume every entity has every property populated.
- Output: Tier A candidates.

### 5. `telegram_about_parser.py`
- Input: candidate `t.me/{channel}` handle (from dorking or elsewhere).
- Fetch `t.me/s/{channel}` (no auth required), parse the About/description text for outbound links to other platforms.
- Output: Tier B candidates, and feeds the loopback verifier.

### 6. `whatsapp_number_matcher.py`
- Extract `wa.me/91XXXXXXXXXX` / `api.whatsapp.com/send?phone=91XXX` patterns from bio/about text collected by other connectors.
- If the same public number appears in two different platforms' bios, emit a Tier B corroboration edge between those two accounts.
- Do not reverse-lookup a number to find its owner — only compare numbers already surfaced in public bios (agent.md principle 3).

### 7. `eci_affidavit_connector.py`
- For entities flagged as contesting candidates: pull Form-26 para-3 social media declarations from the ECI affidavit portal, or the ADR mirror at myneta.in as a fallback.
- Output: Tier A candidates. Highest-priority connector for political entities.

### 8. `pib_directory_connector.py`
- For sitting government officials: scrape PIB / ministry "follow us" directory pages.
- Output: Tier A candidates.

### 9. `gmb_connector.py`
- For business/local-org entities: Google Places API lookup, extract listed social profile links.
- Output: Tier B/C candidates depending on listing completeness.

### 10. `loopback_verifier.py`
- Given a candidate link A → B, checks whether B's own bio/about/footer links back to A.
- On confirmed bidirectional link: boost the combined score to 1.0.

### 11. `wayback_history_tracker.py`
- For confirmed handles, query the Wayback Machine CDX API for the platform URL's snapshot history.
- Sets `valid_from` (first snapshot) and detects `valid_to` (404/rename date) for the bi-temporal graph.

### 12. `transliteration_normalizer.py`
- Pre-processing step run before moniker extraction and before any dorking/search query is built.
- Normalizes entity names across Devanagari/Tamil/Bengali/Telugu/etc. script and Latin transliteration so the same person isn't treated as multiple entities.
- Sequence this after connectors 1–11 are stable, since it changes the shape of what gets passed into all of them.

## Human review queue (UI/workflow spec)

For each pending entity, show:
- Entity name + type, all candidate handles per platform with tier + score.
- Full evidence list per candidate: signal type, tier, source URL/snippet, collected_at.
- Actions: Confirm / Reject / Edit handle.
- Optional "manual check" link out to a search tool (e.g. Social Searcher) for the reviewer's own use — never pipeline-called (agent.md principle 7).
- Rejected candidates are logged, not deleted, so they aren't re-surfaced without new evidence.

## Explicitly out of scope — do not implement

- Facial/biometric matching between any reference image and any profile avatar.
- Gravatar-hash or Holehe-style reverse email/phone pivoting to discover unlisted accounts.
- Any stylometric/behavioral inference to identify the owner of a pseudonymous Telegram or Reddit account.
- Calling Social Searcher (or similar) from pipeline code as an automated signal.

## Delivery order

1. **Phase 1:** `website_footer_parser.py`, `telegram_about_parser.py`, `whatsapp_number_matcher.py`, `loopback_verifier.py`, `dork_generator.py`.
2. **Phase 2:** `eci_affidavit_connector.py`, `pib_directory_connector.py`, `kg_search_connector.py`, `wikidata_connector.py`.
3. **Phase 3:** `gmb_connector.py`, `wayback_history_tracker.py`.
4. **Phase 4:** `transliteration_normalizer.py` retrofit into the Groq extraction step.

## Definition of done

- Each connector returns candidates in the shared evidence schema (see `agent.md` data model).
- Scoring engine in `probabilistic_scorer.py` updated with the tier weights, stacking cap, and loopback boost above.
- Review queue UI shows full evidence provenance, not just a score.
- No connector or scoring path can reach "resolved" status without at least one Tier A/B self-disclosed or authoritative signal — Tier C alone never auto-populates the graph, confirmed or not.
