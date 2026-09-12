# Trinetra Dashboard — Frontend & UI/UX Generation Agent

## Mission

Redesign the **entire Trinetra OSINT dashboard frontend** into a premium, modern, highly aesthetic intelligence workstation.

The goal is not to make the interface look like a generic SaaS admin dashboard. It should feel like a **high-precision OSINT / cyber-intelligence command center**: sophisticated, calm, information-dense, fast to scan, and visually memorable.

Use the existing product capabilities and the attached UI/UX audit as the functional foundation. The current product contains areas such as the OSINT resolution workbench, entities, handles, story clusters, knowledge graph, HITL review, and audit/governance workflows.

## Existing Product Context

The current frontend is a monolithic vanilla HTML/CSS/JavaScript dashboard served by FastAPI, with Cytoscape.js used for the knowledge graph. The audit identifies major UX issues including flat navigation, destructive modals, lack of persistent investigation state, weak loading/error states, nested scrollbars, poor responsive behavior, inconsistent typography, and an overly saturated color system.

Do not remove backend functionality simply to make the UI cleaner. Preserve existing functionality and improve its presentation, interaction model, and usability.

## Core Design Direction

Create a visual language combining:

- Premium intelligence workstation
- Editorial data visualization
- Modern enterprise software
- Subtle cyber/defense aesthetics
- Linear-level polish and restraint
- High information density without visual clutter
- Strong hierarchy and excellent readability

Avoid the cliché "hacker dashboard" aesthetic.

### Absolutely Avoid

- Neon cyberpunk everywhere
- Excessive glow
- Excessive glassmorphism
- Rainbow dashboards
- Huge gradients
- Generic Bootstrap/admin-dashboard appearance
- Giant rounded cards
- Excessive empty whitespace
- Excessive animations
- Decorative elements that reduce analytical clarity
- Repeated nested cards inside cards
- Browser-native `prompt()` dialogs
- Raw JSON as the primary presentation format
- Multiple independent scrollbars inside every card

---

# 1. Color System

The primary palette MUST be built around:

- **Silver**
- **Off-white**
- **Black**
- **Light red**
- **Light orange**

The interface should feel predominantly monochrome and sophisticated, with red/orange used as semantic accents rather than decoration.

### Suggested Palette

Use CSS variables/design tokens so the palette can be adjusted globally:

```css
:root {
  --black: #080808;
  --black-soft: #111111;
  --graphite: #181818;
  --charcoal: #222222;

  --silver-100: #f4f4f2;
  --silver-200: #deded9;
  --silver-300: #b9b9b2;
  --silver-400: #92928b;
  --silver-500: #6f6f68;

  --off-white: #f7f6f1;
  --off-white-soft: #eeede7;

  --red-light: #f3aaa4;
  --red: #df756d;
  --red-deep: #b84e48;

  --orange-light: #f5c18a;
  --orange: #e69a4d;
  --orange-deep: #bd7130;

  --border-subtle: rgba(255,255,255,.10);
  --border-strong: rgba(255,255,255,.18);

  --text-primary: #f4f4f2;
  --text-secondary: #b9b9b2;
  --text-muted: #7f7f79;

  --success: #b9d6c0;
  --danger: var(--red-light);
  --warning: var(--orange-light);
}
```

The exact shades may be refined if needed, but the overall visual identity MUST remain centered on **silver + off-white + black with restrained light-red/light-orange accents**.

### Color Rules

- Black/dark graphite should anchor the application shell.
- Off-white/silver should provide readable primary content.
- Silver should establish hierarchy, borders, inactive controls, and secondary information.
- Light red should communicate danger, negative constraints, rejected items, failures, and critical alerts.
- Light orange should communicate ambiguity, pending review, warnings, and attention-required states.
- Do not introduce a large set of unrelated accent colors.
- Use color semantically and consistently.
- Do not make every component colorful.

---

# 2. Typography

Use a premium, highly legible type system.

Preferred:

- UI / headings: `Inter`, `Geist Sans`, or another modern grotesk sans-serif.
- Technical information: `JetBrains Mono` or `Fira Code`.

Use monospace for:

- Entity IDs
- Wikidata QIDs
- URLs
- Hashes
- Timestamps
- Technical identifiers
- Connector names
- Query strings
- System telemetry

Create a consistent type scale rather than arbitrary font sizes.

Recommended:

- Micro: 11px
- Caption: 12px
- Body: 13–14px
- Subheading: 15px
- Heading: 18–20px
- Display/KPI: 24–32px

Typography should communicate **precision, hierarchy, and authority**.

---

# 3. Layout Architecture

Build a responsive application shell.

## Desktop

Use:

```text
┌─────────────────────────────────────────────────────────────┐
│ Command / Status Header                                     │
├────────────┬────────────────────────────────────────────────┤
│            │                                                │
│ Collapsed │              Main Investigation Area            │
│ /Expanded  │                                                │
│ Navigation │                                                │
│            │                                                │
├────────────┴────────────────────────────────────────────────┤
│ Optional contextual telemetry / activity / status layer      │
└─────────────────────────────────────────────────────────────┘
```

### Navigation

Replace the flat navigation list with grouped workflows:

- Intelligence
  - Overview
  - Entities
  - Handles
  - Story Clusters
- Investigation
  - OSINT Workbench
  - Knowledge Graph
- Governance
  - HITL Review
  - Audit Trail
  - Configuration

Navigation must support:

- Collapsing
- Tooltips in collapsed mode
- Clear active state
- Keyboard navigation
- Persistent selection
- Responsive off-canvas behavior on smaller screens

---

# 4. Command Header

Create a premium command center at the top.

Include:

- Trinetra product identity
- System status
- Ingestion status
- Database/telemetry health
- Global search
- `Ctrl/Cmd + K` command palette
- Quick actions
- Refresh/state controls where appropriate

The command palette should allow rapid navigation/search across:

- Entities
- Handles
- Articles
- Clusters
- Investigations
- Workbench actions

The header should remain visually restrained and should not consume excessive vertical space.

---

# 5. KPI / Telemetry Ribbon

Create a compact, interactive telemetry ribbon.

Possible metrics:

- Entities
- Handles
- Story Clusters
- Reviews Pending
- Active Investigations
- Connector Health

Each metric should be:

- Easy to scan
- Interactive when useful
- Able to act as a filter where appropriate
- Visually differentiated through typography and subtle semantic accents

Avoid making KPIs look like giant marketing statistics.

---

# 6. OSINT Investigation Workbench

This is the flagship interface.

Design it as a **Tactical Investigation Console** rather than a conventional form.

Use a three-zone architecture:

### Left — Investigation Input

Include:

- Entity/topic input
- Entity type
- Validation feedback
- Search/resolve controls
- Useful presets
- Recent investigations
- Investigation metadata

Replace browser `prompt()` flows with proper inline forms, dialogs, or sheets.

### Center — Resolution Pipeline

Display connector execution as a clear live waterfall/stepper.

Example:

```text
RSS Fetch
   ↓
MinHash Folding
   ↓
NER Linking
   ↓
Graph Commit
```

For the connector system, show:

- Connector name
- Status
- Running state
- Success/failure
- Duration
- Result count
- Retry action
- Error details

The analyst must always understand **what the system is doing right now**.

### Right — Results Deck

Display candidate entities and resolution results with:

- Confidence
- Tier
- Evidence
- Source
- Verification state
- Contradictions
- Loopback confirmation
- Commit-to-graph action

Use light red/orange sparingly for uncertainty and conflicts.

---

# 7. Entity Explorer

Create a dense but elegant entity explorer.

Primary view:

- Data table
- Search
- Filters
- Sort
- Pagination
- Column visibility
- Density control

Optional view:

- Card/Kanban mode

Do not force everything into cards.

Technical fields should use monospace typography.

---

# 8. 360° Entity Dossier

Do NOT use a screen-blocking generic modal for complex dossiers.

Use a **right-side slide-over drawer / sheet**.

Recommended width:

- ~520–680px depending on viewport

The drawer should preserve the underlying investigation context.

Include:

- Entity identity
- Canonical slug
- Wikidata QID
- Confidence
- Platform presence
- Handles
- Contact points
- Affiliations
- Historical timeline
- Evidence
- Related stories
- Source links
- Graph relationships

Allow the analyst to continue navigating the underlying workspace.

Support:

- Back
- Close
- Deep-linking
- Multi-step inspection without destroying previous context

---

# 9. Story Clusters

Present story clusters as **master events** rather than generic cards.

Show:

- Event/story title
- Citation weight
- Number of folded wire reprints
- Source breakdown
- Related entities
- Timeline
- Deep Dive action

Use editorial hierarchy inspired by professional intelligence/newsroom interfaces.

The cluster should visually distinguish:

1. Primary event
2. Supporting sources
3. Related personalities/entities
4. Analytical findings

---

# 10. Knowledge Graph Studio

Make the graph a first-class investigation workspace.

Use a full-height canvas with minimal chrome.

Provide a floating but restrained control bar for:

- Layout
- Zoom
- Fit
- Search
- Filters
- Relationship visibility
- Export

Clicking a node should open a contextual inspector/HUD containing:

- Entity identity
- Confidence
- Connected edges
- Relationship types
- Evidence
- Source count
- Resolve OSINT action
- Open dossier action

Support relationship filtering such as:

- `AFFILIATED_WITH`
- `HAS_HANDLE`
- `MENTIONED_IN`

Graph → dossier → article → entity should feel like one continuous workflow.

---

# 11. HITL Review

Design HITL as a fast **Triage Review Deck**.

Each review item should clearly show:

- Candidate
- Evidence
- Confidence
- Conflict
- Source context
- Comparison context
- Approve
- Reject
- Open verification source

For ambiguous cases, create a side-by-side comparison.

Use:

- Light orange for ambiguity/pending
- Light red for rejection/conflict
- Subtle success styling for confirmation

Approvals/rejections should use optimistic UI updates so the queue does not visibly reload or flicker.

---

# 12. Audit Trail

Replace raw JSON dumps with a structured audit timeline.

Each entry should show:

- Timestamp
- Actor
- Action
- Object
- Status

Expanding an entry should reveal a readable key/value diff.

Provide filters:

- Actor
- Action type
- Date range
- Severity/status

Technical JSON can remain accessible through an expandable "raw data" section, but should not be the default presentation.

---

# 13. Loading States

Never rely only on text such as "Loading..." or "Resolving...".

Use:

- Skeleton loaders
- Progress indicators
- Pipeline step states
- Inline status messages
- Subtle motion
- Retry controls

Long-running operations should expose meaningful progress without overwhelming the user.

---

# 14. Empty States

Empty states should be useful.

Include:

- Short explanation
- Relevant icon/visual cue
- Primary next action
- Optional example
- Clear path forward

Example:

```text
No entities in this investigation

Resolve an entity to populate the workspace.

[ Resolve Entity ]
```

---

# 15. Error States

Errors must be actionable.

Show:

- What failed
- Why it failed when known
- Which connector/component failed
- Retry
- View details
- Dismiss

Do not rely exclusively on disappearing toast notifications.

Use persistent inline errors for important failures.

---

# 16. Responsive Design

The dashboard MUST work across:

- Large desktop
- Standard laptop
- Tablet
- Small screens

Requirements:

- Sidebar becomes an off-canvas drawer
- Tables gain proper responsive behavior
- Workbench zones collapse intelligently
- Drawers adapt to viewport width
- No horizontal overflow
- No broken form wrapping
- No accidental nested scrollbars

Prefer flexible CSS Grid/Flexbox and container-aware layouts.

---

# 17. Accessibility

Build accessibility into the design.

Requirements:

- Semantic HTML
- Proper ARIA roles where needed
- Keyboard navigation
- Visible `:focus-visible`
- Escape closes overlays
- Focus trapping for modal dialogs
- Arrow-key navigation for tab systems
- Sufficient contrast
- Reduced-motion support
- Accessible labels/tooltips
- Never remove keyboard focus indicators

---

# 18. Motion & Micro-interactions

Use motion to communicate state, not as decoration.

Good examples:

- Sidebar transition
- Drawer slide-in
- Node selection
- Progress updates
- Skeleton shimmer
- Button feedback
- Status pulse
- Filter transitions

Keep animations subtle and fast.

Avoid:

- Constant pulsing
- Excessive glowing
- Long transitions
- Distracting background animations

Respect:

```css
@media (prefers-reduced-motion: reduce) {
  /* reduce or disable non-essential motion */
}
```

---

# 19. Surface & Depth System

The interface should have clear layers.

Recommended hierarchy:

```text
Application Background
    ↓
Primary Surface
    ↓
Elevated Surface
    ↓
Overlay / Drawer
    ↓
Active / Focused Element
```

Use subtle borders, shadows, tonal changes, and occasional restrained blur.

Depth should be visible but sophisticated.

Do not turn every panel into a floating glass card.

---

# 20. Component Quality

Create reusable components/tokens for:

- Buttons
- Inputs
- Search
- Tabs
- Badges
- Tables
- Drawers
- Dialogs
- Tooltips
- Dropdowns
- Toasts
- Skeletons
- Timeline items
- Status indicators
- KPI metrics
- Command palette
- Filter controls
- Entity cards
- Evidence cards
- Connector status rows

Avoid duplicated styling and inline styles.

---

# 21. Data Visualization

All visualization should prioritize analytical readability.

For graphs, timelines, confidence meters, and telemetry:

- Use restrained visual encoding
- Avoid unnecessary decoration
- Use semantic colors
- Make labels readable
- Provide hover/focus context
- Make dense information progressively discoverable

The user should be able to understand the important information within seconds.

---

# 22. Technical Implementation Principles

If modifying an existing codebase:

1. Inspect the current frontend before changing it.
2. Preserve existing backend API contracts unless a change is genuinely required.
3. Do not fake backend data merely to make the UI look complete.
4. Do not delete working functionality.
5. Extract reusable components instead of continuing monolithic render functions.
6. Centralize design tokens.
7. Keep state predictable and scoped.
8. Preserve investigation state across navigation.
9. Add URL/deep-link state where appropriate.
10. Optimize rendering and avoid unnecessary full-page refetches.
11. Use optimistic UI updates for local actions where safe.
12. Keep the implementation maintainable.

If the existing project is still vanilla HTML/CSS/JS, improve the architecture incrementally unless the project already supports a framework/build system. Do not introduce a heavyweight stack without inspecting the repository first.

---

# 23. UX Priority Order

When tradeoffs are necessary, prioritize:

1. Analyst workflow speed
2. Information hierarchy
3. Readability
4. Investigation context preservation
5. Evidence visibility
6. Interaction clarity
7. Accessibility
8. Responsive behavior
9. Visual polish
10. Decorative aesthetics

Never sacrifice analytical usability for visual effects.

---

# 24. Final Visual Target

The final product should feel like:

> A premium OSINT intelligence workstation designed for analysts who need to investigate, correlate, verify, and pivot through large amounts of information quickly.

It should be:

**Aesthetic + Tactical + Minimal + High-Density + Premium + Calm + Precise**

The dominant visual identity is:

**BLACK × SILVER × OFF-WHITE**

with:

**LIGHT RED** for danger/conflict  
**LIGHT ORANGE** for ambiguity/warnings

The result should look intentionally designed, not like a collection of generic dashboard components.

---

# 25. Definition of Done

Before considering the frontend complete, verify:

- [ ] Every existing major workflow remains accessible.
- [ ] Navigation is grouped and collapsible.
- [ ] Command palette works with `Ctrl/Cmd + K`.
- [ ] Investigation context survives navigation where appropriate.
- [ ] Complex dossiers use slide-over sheets rather than destructive generic modals.
- [ ] OSINT resolution exposes live progress/status.
- [ ] Entity explorer supports efficient scanning/filtering.
- [ ] Knowledge graph supports contextual inspection and filtering.
- [ ] HITL review supports fast triage.
- [ ] Audit logs are readable and filterable.
- [ ] Loading, empty, and error states are intentionally designed.
- [ ] Responsive layouts work below 1280px.
- [ ] Keyboard accessibility and focus states work.
- [ ] The color system is coherent and primarily silver/off-white/black.
- [ ] Light red and light orange are used semantically.
- [ ] Typography follows a consistent scale.
- [ ] No unnecessary nested scrollbars remain.
- [ ] No browser-native prompts remain.
- [ ] No excessive neon/glow/rainbow styling remains.
- [ ] The final interface feels like a cohesive product rather than isolated redesigned screens.

## Agent Behavior

Do not stop after making one page attractive.

Think in terms of the **entire investigation experience**.

Inspect existing functionality, redesign the information architecture, establish the design system, implement reusable components, and then polish every major screen so that the dashboard feels like one coherent intelligence platform.
