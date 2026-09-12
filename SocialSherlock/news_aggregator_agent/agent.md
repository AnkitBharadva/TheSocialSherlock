# Agent Context — Trinetra Handle Resolution

## Project

Trinetra (codebase: `news_aggregator_agent`) is a solo-built pipeline that takes a topic/hashtag, identifies the key persons and organizations tied to it, resolves their real social media handles, then scrapes their posts and comments across platforms to detect hate speech and coordinated/imposter account activity. Results are scored, flagged, and shown on a dashboard.

## Existing pipeline (upstream/downstream of this task)

1. LLM+RAG step (Groq) searches the web and a news API for the input topic, stores results in a vector DB.
2. Extracts key hashtags and important persons/organizations.
3. **[This task's scope]** Resolves and human-confirms each entity's social media handles.
4. Multiple agents scrape posts and comments for confirmed handles across Instagram, Facebook, X, Discord, Reddit, Telegram, YouTube comments, and news channels.
5. Posts get OCR + photo/audio/video analysis + publisher metadata extraction.
6. Comments are scored for hate speech (DistilBERT, finetuned MiniLM, hate-speech classification LLM, emoji/slur contextualization) and for coordination/impersonation (temporal analysis + SimHash).
7. Results are scored, flagged, and shown on a dashboard.

## This task's scope

Handle resolution only, for six platforms, in this priority order: **X, Telegram** (priority), then Instagram, Facebook, Reddit, YouTube. Entity landscape is India-focused — expect Hindi/regional-script names, Indian political and business entities, and low usage of Linktree-style bio aggregators.

## Non-negotiable design principles

These apply to every connector, every platform, and every future extension of this pipeline. They are architectural constraints, not suggestions.

1. **Self-disclosure or authority only.** A handle is resolved only from a signal the entity chose to publish (bio link, website footer, WhatsApp number, Wikidata property) or an authoritative public record (ECI affidavit, PIB directory). Never from behavioral, stylistic, or topical inference.
2. **No biometric matching.** Never compare a reference photo (news, Wikipedia) against a profile avatar to confirm identity — not for any entity, not as a tiebreaker, not "just to boost confidence."
3. **No reverse identity pivoting.** No Gravatar-hash lookups, no Holehe-style email/phone existence probing to unmask an account that hasn't linked itself elsewhere. Comparing two *already-public* numbers/emails that both appear in bios is fine (that's corroboration); looking up a private identifier to find hidden accounts is not.
4. **No deanonymizing pseudonymous accounts.** Telegram and Reddit specifically host a lot of intentionally pseudonymous, legitimate use (journalists, activists, ordinary people). Never infer who runs an account there via writing style, posting pattern, or topic overlap. If it isn't self-linked, it stays unresolved.
5. **Unresolved is a valid, expected output.** When no public/self-disclosed/authoritative signal exists for a platform, log `no_public_claim_found` for that platform — never a low-confidence guess left in the graph for someone to later treat as fact.
6. **Human confirmation is mandatory**, not optional, for every first-time entity resolution, regardless of automated score. Automated scoring exists to prioritize the review queue, not to replace the human step.
7. **Embedded-search wrapper tools (e.g. Social Searcher) are reviewer aids only.** They may appear as an optional manual link in the human confirmation UI. They must never be called as an automated pipeline signal — their methodology is an embedded Google search wrapper, so they duplicate the dorking signal rather than adding independent corroboration.

## Conventions

- Module naming follows the existing snake_case `*.py` pattern (`search_grounder.py`, `probabilistic_scorer.py`, `bitemporal_graph.py`).
- LLM calls go through Groq, consistent with the existing moniker/persona extraction step.
- New connectors are additive to `search_grounder.py`'s scoring inputs — they don't replace it.
- `email_finder.py`, if reused, is for corroborating an entity's own publicly listed contact email against other public listings — not for reverse lookup/pivoting. Do not extend it toward that use.

## Data model (target shape)

```
Entity
├── canonical_name (+ transliteration variants)
├── entity_type: person | organization
├── platform_handles: {
│     platform: {
│       handle: str | null,
│       status: "resolved" | "unresolved" | "no_public_claim_found",
│       confidence: float,
│       confidence_tier: "A" | "B" | "C",
│       evidence: [ { signal, tier, source_url, snippet, collected_at } ],
│       valid_from: date,
│       valid_to: date | null,
│       confirmed_by_human: bool,
│       confirmed_at: date
│     }
│   }
```

## Full task spec

See `prompt.md` in this same handoff for the concrete build task, connector interfaces, scoring formula, and delivery phasing.
