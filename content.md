# TRINETRA // SOCIAL SHERLOCK
## Keynote Presentation Deck // Narrative Script & Slide Architecture
*Written in the iconic, minimalist, and high-impact style of Steve Jobs.*
*12 Slides. Grounded strictly in the production codebase of `social_sherlock`.*

---

## Slide 1: The Reveal

### Visual Design
- **Background**: Matte black (`#0B0F19`).
- **Center**: A glowing, geometric cyan and violet ocular icon—the Trinetra emblem.
- **Typography**: Ultra-large, razor-sharp sans-serif.
- **Text on Screen**:
  # TRINETRA
  ### The Truth Beneath the Stream.
- **Bottom Subtext**: *Autonomous Multi-Vector Social Media Intelligence Framework*

### Speaker Script (Steve Jobs Cadence)

> 
> Today, humanity lives inside another ecosystem entirely: Social Media.
> Billions of humans. Millions of posts a minute. Raw emotion. Hidden communities. Narrative contagion.
> 
> But right now, we are looking at this digital universe through a cracked keyhole.
> Today, we are introducing something fundamentally new.
> 
> We call it **Trinetra: Social Sherlock**."

### Technical Grounding
- System Overview & Master Configuration: [`config.py`](file:///E:/social_sherlock/sandbox/config.py)
- Application Gateway: [`main.py`](file:///E:/social_sherlock/sandbox/main.py)

---

## Slide 2: The Blind Spot

### Visual Design
- **Split Screen Contrast**:
  - *Left (Red tint / Low opacity)*: Legacy Analytics — simple bar chart showing "+1 Positive, -1 Negative", a hashtag counter, and vanity follower counts. Labeled: **"WHAT YOU SEE TODAY: THE ILLUSION"**
  - *Right (Monochrome Void)*: Black hole with muted signals: sarcasm, state-backed bot swarms, coordinated astroturfing, hidden influencers. Labeled: **"WHAT ACTUALLY MOVES THE WORLD: INVISIBLE"**
- **Center Typography**:
  # Most analytics tools are blind.

### Speaker Script
> "Look at the tools companies and intelligence agencies use today.
> 
> What do they give you?
> They count retweets. They show you a word cloud. They run a kindergarten algorithm that sees the word *'Great'* and labels the tweet 'Positive'.
> 
> They completely miss the sarcasm.
> They miss the coordinated bot networks running synchronized campaigns.
> They have no idea who is actually influencing whom.
> And they can't tell the difference between 10,000 genuine citizens and 1 person running 10,000 script-generated profiles.
> 
> The social web is complex, emotional, and interconnected.
> Current tools treat it like a spreadsheet.
> That’s broken. And today, we fix it."

### Technical Grounding
- Lexicon & Astroturf Analysis Engine: [`comment_analyzer.py`](file:///E:/social_sherlock/sandbox/app/services/analysis/comment_analyzer.py)
- Problem Specification: Five Core AI Vectors (Timeline, Multi-Dimensional Sentiment, Demographic Profiling, Trend Detection, Link Analysis).

---

## Slide 3: The Deception (Astroturf vs. Organic)

### Visual Design
- **Single Huge Metric**:
  # 0.15
  ### The Bot Credibility Weight.
- **Graphic**: An identical copypasta phrase appearing 500 times across randomized handles (`user_84920193`, `user_29384711`), intercepted and greyed out by an MD5 hash matcher.
- **Formula highlighted in glass card**:
  $$\text{Astroturf Divergence Index} = |\text{Raw Arithmetic Sentiment} - \text{Credibility-Weighted Sentiment}|$$

### Speaker Script
> "Let me show you how deception happens on the web today.
> 
> An astroturf campaign wants you to believe there is sudden national outrage.
> They spin up five hundred bot accounts. They blast the exact same sentence with tiny variations across thousands of comments.
> Traditional tools look at that and say: *'A 90% negative consensus!'*
> 
> But it's not a consensus. It's a puppet show.
> 
> In Trinetra, we built something called the **Astroturf Divergence Index**.
> When a bot handle matches automated creation patterns, our engine penalizes its credibility down to $0.15$.
> When an MD5 copypasta hash is repeated across accounts, its weight drops to $0.35$.
> 
> Trinetra separates synthetic noise from organic human truth in milliseconds.
> For the first time, you see the real pulse of the community."

### Technical Grounding
- Regex Bot Detection (`^user_\d{6,}` $\to w=0.15$): [`CommentAnalyzer._is_bot_account`](file:///E:/social_sherlock/sandbox/app/services/analysis/comment_analyzer.py#L48-L62)
- Copypasta MD5 Deduplication ($w=0.35$): [`CommentAnalyzer.analyze_comment_corpus`](file:///E:/social_sherlock/sandbox/app/services/analysis/comment_analyzer.py#L202-L235)
- Astroturf Divergence Formula: [`CommentAnalyzer.analyze_comment_corpus`](file:///E:/social_sherlock/sandbox/app/services/analysis/comment_analyzer.py#L248-L260)

---

## Slide 4: The Trifecta

### Visual Design
- **Three Glowing Vertical Cards** (Jobs style: three products revealed as one):
  1. **Continuous Ingestion Engine** (6 Platforms, Live Timeline)
  2. **Sub-Millisecond Graph & Vector Supercomputer** (FalkorDB + Qdrant)
  3. **3-Tier Neural Cognitive Arbiter** (DeBERTa-v3 + Cognitive LLM)
- **Big Animated Transition**: The three cards fuse into a single chassis labeled:
  # TRINETRA

### Speaker Script
> "Today, we are introducing three revolutionary technologies.
> 
> First: A continuous, multi-platform ingestion engine capable of pulling live conversations and building an exact chronological timeline across six major platforms.
> 
> Second: A dual-engine intelligence core combining a Graph Supercomputer with a sub-millisecond Vector Database.
> 
> And third: A breakthrough 3-Tier Neural and Cognitive Sentiment Arbiter that understands nuance, sarcasm, and human irony.
> 
> ... An ingestion pipeline.
> A graph supercomputer.
> A neural sentiment arbiter.
> 
> These are not three separate tools.
> They are **ONE** integrated system.
> And we call it **Trinetra**."

### Technical Grounding
- Unified Orchestrator: [`tiered_sentiment_router.py`](file:///E:/social_sherlock/sandbox/app/services/analysis/tiered_sentiment_router.py)
- Scraping Fleet Manager: [`osam_bridge.py`](file:///E:/social_sherlock/sandbox/app/scrapers/social/osam_bridge.py)
- Vector & Graph Infrastructure: [`qdrant_client.py`](file:///E:/social_sherlock/sandbox/app/db/qdrant_client.py), [`falkordb_client.py`](file:///E:/social_sherlock/sandbox/app/db/falkordb_client.py)

---

## Slide 5: Pillar 1 — The Live Timeline Stream

### Visual Design
- **Dark Minimalist World Map / Pipeline Diagram**:
  - Live data flowing from **X (Twitter)** & **Telegram** (Must-Have Essentials).
  - Synchronized feeds from **Instagram**, **Facebook**, **Reddit**, and **YouTube** comments.
- **Key Badge**: *Playwright Headless Fleet • Session-Cookie Authentication • Zero-Leakage Privacy*
- **Stats Card**:
  - Ingestion Concurrency: 10 parallel workers
  - Historical Chronology: PostgreSQL 16 Immutable Audit Ledger

### Speaker Script
> "To understand an event, you have to understand its chronology.
> What was said first? Who replied? When did the narrative pivot?
> 
> Trinetra features our **Osam Scraping Fleet**.
> It operates continuously across the essentials: **X** and **Telegram**.
> And it reaches seamlessly into **Instagram**, **Facebook**, **Reddit**, and video comment threads on **YouTube**.
> 
> It doesn't rely on fragile single-point scrapers. It uses authenticated headless browser fleets with session cookie isolation, rate-limit defense, and automatic payload reconstruction.
> 
> Every post, every comment, every timestamp is indexed chronologically into PostgreSQL 16.
> You can rewind the internet to the exact second a narrative was born."

### Technical Grounding
- Ingestion Orchestrator: [`osam_bridge.py`](file:///E:/social_sherlock/sandbox/app/scrapers/social/osam_bridge.py)
- Authenticated Fleet Manager: [`authenticated_fleet.py`](file:///E:/social_sherlock/sandbox/app/scrapers/social/authenticated_fleet.py)
- Storage Schema & Models: [`models_vault.py`](file:///E:/social_sherlock/sandbox/app/db/models_vault.py#L40-L120)

---

## Slide 6: Pillar 2 — The 3-Tier Sentiment Architecture

### Visual Design
- **A 3-Tier High-Speed Cascade Diagram**:
  - **Tier 1 (Top)**: Fast Heuristic Gate | `0.015ms` | Regex, Emojis (`🤡`, `💀`), Hinglish Lexicon
  - **Tier 2 (Middle)**: Neural Transformer | `DeBERTa-v3` on CUDA FP16 | Contrastive Clauses, Parent Posts
  - **Tier 3 (Bottom)**: Cognitive LLM | `Qwen 3.5` via Local Endpoint | Cultural Subtext & Deep Irony
- **Performance Badge**: *8,000+ comments/sec throughput • Zero GPU waste on obvious text*

### Speaker Script
> "Now let's talk about Sentiment.
> 
> Other systems try to shove every single sentence through a heavy model. That's slow, expensive, and it crashes when traffic spikes.
> Or they use simple rule-matching, which fails the moment someone writes sarcasm.
> 
> We solved this by designing a **3-Tier Cascade Architecture**.
> 
> At **Tier 1**, a microsecond heuristic gate filters line-rate comments in 0.015 milliseconds. It instantly catches emoji dissonance—like praising a policy while attaching a clown emoji (`🤡`) or a skull (`💀`).
> 
> If a post has complex contrastive grammar—like *'Although the rollout was messy, the outcome was brilliant'*—or if it is a primary parent post, it automatically escalates to **Tier 2: DeBERTa-v3**, running batched on our NVIDIA GPU in FP16 precision.
> 
> And if there is a severe socio-political contradiction? It escalates to **Tier 3: Our Cognitive LLM Arbiter**, reasoning over deep ideological subtext.
> 
> The result? Unprecedented accuracy with blinding speed."

### Technical Grounding
- 3-Tier Cascade Orchestrator: [`TieredSentimentRouter`](file:///E:/social_sherlock/sandbox/app/services/analysis/tiered_sentiment_router.py#L37-L236)
- Tier 2 DeBERTa Implementation: [`DebertaSentimentClassifier`](file:///E:/social_sherlock/sandbox/app/services/analysis/deberta_classifier.py#L22-L278)
- Tier 3 Cognitive Arbiter: [`LLMSentimentArbiter`](file:///E:/social_sherlock/sandbox/app/services/analysis/llm_sentiment_arbiter.py#L48-L151)

---

## Slide 7: Nuance Over Binary — The 5-Axis Emotion Vector

### Visual Design
- **Radar / Spider Chart** showing the 5 continuous emotion vectors:
  - `Sarcasm` (Irony, mockery, satirical praise)
  - `Anxiety` (Fear, threat perception, crisis panic)
  - `Excitement` (Enthusiasm, triumph, viral celebration)
  - `Supportive` (Constructive praise, loyalty, solidarity)
  - `Against` (Dissent, boycott, hostility, protest)
- **Live Example Card**:
  - *Post*: *"What a masterstroke decision! Great work everyone 🤡💀"*
  - *Legacy Tool*: Positive (+0.85) ❌
  - *Trinetra*: Sarcasm: 1.0, Against: 0.72, Polarity: -0.39 (Organic True Dissent) ✅

### Speaker Script
> "Humans do not feel in binary.
> Nobody in this room is purely '+1' or '-1'.
> 
> When citizens debate online, they feel anxiety. They feel excitement. They offer supportive praise, or they mount sharp opposition.
> And very often, they cloak their criticism in sarcasm.
> 
> Look at this post: *'What a masterstroke decision! Great work everyone'*, with a clown and a skull emoji.
> Every standard NLP engine in the industry marks that as 'Positive'. Because it sees the words *'masterstroke'* and *'great'*.
> 
> Trinetra maps this onto a continuous **5-Axis Emotion Vector**.
> It catches the emoji polarity inversion. It measures the anxiety score, the supportive index, the dissent ratio.
> It doesn't just tell you what people are saying. It tells you **how they feel**."

### Technical Grounding
- 5-Axis Mapping Engine: [`DebertaSentimentClassifier._map_probs_to_emotions`](file:///E:/social_sherlock/sandbox/app/services/analysis/deberta_classifier.py#L194-L277)
- Emotion Rule Engine: [`EmotionEngine.analyze_emotions`](file:///E:/social_sherlock/sandbox/app/services/analysis/emotion_engine.py#L65-L140)
- Timeline Analytics API: [`analytics_routes.get_emotions_timeline`](file:///E:/social_sherlock/sandbox/app/services/analytics_routes.py#L140-L195)

---

## Slide 8: Pillar 3 — Network Topology & The KOL Nodes

### Visual Design
- **Interactive Cytoscape.js Network Graph**:
  - Dark mesh with glowing cyan nodes and directional connection rays.
  - High-degree hubs pulse in bright orange: **Nodes of High Influence (KOLs)**.
  - Distinct colored clusters identified by the **Louvain Community Detection** algorithm.
- **Top Metrics Display**:
  - PageRank Score: `0.0842` (Rank #1 Key Opinion Leader)
  - Betweenness Centrality: `0.0419` (Critical Narrative Bridge)
  - In-Degree: `42` inbound engagements

### Speaker Script
> "Content is only half the battle. The other half is: **Who is talking to whom?**
> 
> Who is the spark? Who is the megaphone?
> 
> Behind Trinetra sits **FalkorDB**—a lightning-fast graph database powered by GraphBLAS and linear algebra.
> It maps thousands of followers, replies, mentions, and quotes into a live topological graph.
> 
> We run native **PageRank** and **Betweenness Centrality** directly on the graph matrix.
> We instantly identify the **Key Opinion Leaders (KOLs)**—the individuals whose posts trigger chain reactions.
> And with **Louvain Community Detection**, Trinetra reveals isolated echo chambers and shows you exactly how a narrative jumps from one demographic cluster into the mainstream.
> 
> You can literally watch influence flow across the wire."

### Technical Grounding
- FalkorDB Engine & Cypher Queries: [`falkordb_client.py`](file:///E:/social_sherlock/sandbox/app/db/falkordb_client.py#L110-L245)
- Centrality & Community Detection: [`network_topology_engine`](file:///E:/social_sherlock/sandbox/app/services/analysis/network_topology.py#L50-L180)
- Frontend Cytoscape Canvas: [`CytoscapeGraph.jsx`](file:///E:/social_sherlock/sandbox/frontend/src/components/CytoscapeGraph.jsx)

---

## Slide 9: Pillar 4 & 5 — Real-Time Trend Radar & Demographics

### Visual Design
- **Two Glass Panels**:
  - *Left: Real-Time Trend Radar*:
    - EWMA Momentum Curve ($\beta=0.92$)
    - Burst Z-Score Anomaly Indicator ($Z \ge 3.0$ 🔥)
    - Semantic Qdrant Vector Clustering ($\tau=0.76$)
  - *Right: Automated Demographic Profiling*:
    - Anonymized aggregate breakdown: Age Brackets (`18-24`, `25-34`, `35-50`), Geographic Zones, Language distribution, Professional Personas.

### Speaker Script
> "How do you catch a trend before it goes viral?
> 
> Not by waiting for Twitter's public trending page. By the time it's on Twitter's front page, it's already old news.
> 
> Trinetra uses **Qdrant Vector Database** running sentence embeddings.
> It clusters thousands of incoming conversations semantically in high-dimensional vector space.
> We apply **Exponentially Weighted Moving Average (EWMA)** momentum and an **Anomaly Z-Score** detector.
> When a topic's velocity crosses $Z = 3.0$, our **Real-Time Trend Radar** triggers an alert. You see the wildfire while it’s still a spark.
> 
> And simultaneously, our **Demographic Profiler** analyzes public bio indicators, linguistic markers, and engagement habits to build anonymized, aggregate profiles—giving you the age brackets, geographic origin, and professional interests of the audience behind the trend.
> 
> Deep intelligence. Zero guesswork."

### Technical Grounding
- Real-Time Semantic Trend Engine: [`semantic_trend_engine.py`](file:///E:/social_sherlock/sandbox/app/services/analysis/semantic_trend_engine.py)
- Vector Store Client: [`qdrant_client.py`](file:///E:/social_sherlock/sandbox/app/db/qdrant_client.py)
- Automated Demographic Profiler: [`demographic_profiler.py`](file:///E:/social_sherlock/sandbox/app/services/analysis/demographic_profiler.py)

---

## Slide 10: The Architecture of Pure Speed & Local Sovereignty

### Visual Design
- **Hardware & Backend Topology Diagram**:
  - **FastAPI Async Engine** (Port 8000)
  - **PostgreSQL 16** (Port 5436) • **FalkorDB** (Port 6379) • **Qdrant** (Port 6333)
  - **NVIDIA GeForce RTX 5050 Laptop GPU** (8.55 GB VRAM)
- **VRAM Utilization Callout**:
  # 456 MB VRAM
  ### DeBERTa-v3 FP16 Footprint. 8.0+ GB Free.
- **Badge**: *100% On-Premise Sovereign Execution • Zero Cloud Data Leaks*

### Speaker Script
> "Now, you might think a system doing continuous multi-platform scraping, vector clustering, graph centrality, and transformer sentiment must require a server rack the size of a shipping container.
> 
> Look at this slide.
> 
> Trinetra runs right here. On a single local workstation or laptop equipped with an NVIDIA RTX GPU.
> 
> Our DeBERTa-v3 neural arbiter runs in half-precision FP16.
> It consumes just **456 Megabytes of VRAM**.
> That leaves more than eight gigabytes of VRAM completely untouched for local vector embeddings and background processes.
> 
> PostgreSQL 16 stores the ledger. FalkorDB computes the graph in RAM with GraphBLAS. Qdrant delivers sub-millisecond vector indexing.
> 
> No sensitive investigation data ever leaves your building.
> No cloud API bills. Complete operational sovereignty.
> Fast. Private. Unstoppable."

### Technical Grounding
- DeBERTa VRAM Telemetry: [`DebertaSentimentClassifier.get_status`](file:///E:/social_sherlock/sandbox/app/services/analysis/deberta_classifier.py#L110-L125)
- Live Benchmark Endpoint: [`POST /api/config/test-connection/deberta`](file:///E:/social_sherlock/sandbox/app/services/config_routes.py#L395-L404)
- Verification Results: [`walkthrough.md`](file:///C:/Users/ankit/.gemini/antigravity-cli/brain/25b9fa6d-2530-454d-821c-335d1aa23b8a/walkthrough.md#L145-L165)

---

## Slide 11: The Experience — The Unified Investigation Canvas

### Visual Design
- **High-Definition Screenshot / Mockup of the Web Dashboard** (`http://localhost:5173`):
  - Sleek Cyberpunk/Defense Intelligence Dark UI.
  - Interactive Cytoscape network with highlighted high-influence nodes.
  - Real-time Trend Radar sweeps and velocity meters.
  - Temporal Emotion Timeline showing the five emotional waves over hours and days.
  - Single-click Ingestion Control Modal and Investigation Vaults.

### Speaker Script
> "Technology is nothing if humans can't use it intuitively.
> 
> We didn't build a command-line script that spits out messy logs.
> We built a cockpit.
> 
> This is the **Trinetra Investigation Canvas**.
> In one single view, an analyst can see the live topology of a community.
> You click on a Key Opinion Leader, and the graph reveals their entire sphere of influence.
> You look at the Emotion Timeline, and you watch sarcasm turn into panic, or anxiety turn into viral excitement.
> You click into the Astroturf Radar, and the synthetic bot networks are highlighted in red, stripped of their artificial credibility.
> 
> Complex multi-vector AI intelligence, distilled into effortless clarity."

### Technical Grounding
- Frontend Main App: [`App.jsx`](file:///E:/social_sherlock/sandbox/frontend/src/App.jsx)
- Real-Time Trend Radar Component: [`RealTimeTrendRadar.jsx`](file:///E:/social_sherlock/sandbox/frontend/src/components/RealTimeTrendRadar.jsx)
- Investigation Vaults View: [`InvestigationVaultView.jsx`](file:///E:/social_sherlock/sandbox/frontend/src/components/InvestigationVaultView.jsx)

---

## Slide 12: One More Thing... Seeing the Unseen

### Visual Design
- **Minimalist Black Slide**.
- **Golden Glowing Typography**:
  # Five Vectors.
  # One Sovereign Intelligence.
  ### Social Sherlock // Trinetra
- **Bottom Summary Matrix**:
  - *Timeline Management* • *Multi-Dimensional Sentiment* • *Demographic Profiling*
  - *Real-Time Trends* • *Graph Link Analysis*

### Speaker Script
> "There is an ancient concept in Indian philosophy: *Trinetra*—the third eye.
> The eye that sees beyond the surface illusion.
> 
> When you look at social media today, don't just look at the noise.
> Look at the emotion.
> Look at the demographics.
> Look at the velocity of the ideas.
> And look at the invisible network connecting every single human being.
> 
> Continuous timelines.
> 3-Tier sentiment precision.
> Automated demographic inference.
> Real-time predictive trend detection.
> And deep topological link analysis.
> 
> That was the challenge.
> Today, it is solved.
> 
> Thank you."

### Technical Grounding
- Architectural Blueprint Artifact: [`social_sherlock_deep_dive_architecture_and_tech_stack.md`](file:///C:/Users/ankit/.gemini/antigravity-cli/brain/25b9fa6d-2530-454d-821c-335d1aa23b8a/social_sherlock_deep_dive_architecture_and_tech_stack.md)
- Walkthrough & Verification Report: [`walkthrough.md`](file:///C:/Users/ankit/.gemini/antigravity-cli/brain/25b9fa6d-2530-454d-821c-335d1aa23b8a/walkthrough.md)
