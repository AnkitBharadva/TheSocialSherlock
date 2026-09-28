# 🕵️‍♂️ Social Sherlock — Enterprise OSINT & Cognitive Warfare Engine

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 16](https://img.shields.io/badge/Database-PostgreSQL_16-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Qdrant](https://img.shields.io/badge/Vector_DB-Qdrant_6333-dc2626?logo=qdrant&logoColor=white)](https://qdrant.tech/)
[![React 18](https://img.shields.io/badge/Frontend-React_18_%2B_Vite-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Version](https://img.shields.io/badge/Version-3.0.0--ENTERPRISE-green)](https://github.com/)

**Social Sherlock** is an enterprise-grade, distributed cyber-investigation and real-time social intelligence platform. Engineered for cognitive warfare defense, disinformation detection, and cross-platform OSINT harvesting, the system autonomously gathers, vectorizes, cross-correlates, and mathematically models influence operations across Instagram, X (Twitter), Facebook, Reddit, Telegram, and mainstream digital news.

---

## 🏗️ System Architecture Overview

```
                               ┌────────────────────────────────────────────────────────┐
                               │       SCRAPEFLEET INGESTION RUNTIME (OSAM :8080)       │
                               │  Instagram • X • Facebook • Reddit • Telegram • RSS    │
                               └───────────────────────────┬────────────────────────────┘
                                                           │ Raw JSON / Artifacts
                                                           ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                       SOCIAL SHERLOCK FASTAPI CORE (:8000)                                       │
│                                                                                                                  │
│  ┌───────────────────────────┐   ┌───────────────────────────┐   ┌───────────────────────────────────────────┐  │
│  │     INSPECTION PIPELINE   │   │   NEURAL VECTOR ENGINE    │   │           ANALYTICAL SUITE                │  │
│  │  - Target Profiler        │   │  - MiniLM-L6-v2 (384-dim) │   │  - Organic Credibility Sentiment (W_i)    │  │
│  │  - Bot / Astroturf Scorer │   │  - Qdrant Client (:6333)  │   │  - Sarcasm & Emoji Inversion Engine       │  │
│  │  - Entity Disambiguation  │   │  - RAG Semantic Search    │   │  - Temporal Latency Cascade Matrix (ΔT)   │  │
│  │  - Knowledge Graph Linker │   │  - Clustered Trend Radar  │   │  - Momentum Decay Half-Life (t_1/2)       │  │
│  └─────────────┬─────────────┘   └─────────────┬─────────────┘   └─────────────────────┬─────────────────────┘  │
└────────────────┼───────────────────────────────┼───────────────────────────────────────┼────────────────────────┘
                 │                               │                                       │
                 ▼                               ▼                                       ▼
┌─────────────────────────────────┐ ┌─────────────────────────────────┐ ┌──────────────────────────────────────────┐
│   POSTGRESQL 16 VAULT (:5436)   │ │      QDRANT VECTOR DB (:6333)   │ │      CYBER COMMAND DASHBOARD (:5173)   │
│  - investigations               │ │  - social_sherlock_vault        │ │  - Live Telemetry & Event Wire         │
│  - social_posts & post_comments │ │    (384-dim dense vectors)      │ │  - Cross-Platform Cascade Stepper      │
│  - knowledge_nodes & edges      │ │  - HNSW cosine similarity index │ │  - Interactive Cytoscape Graph 3D/2D   │
│  - demographic_profiles         │ │  - Payload metadata filters     │ │  - Organic Sentiment & Anomaly Radar   │
└─────────────────────────────────┘ └─────────────────────────────────┘ └──────────────────────────────────────────┘
```

---

## ⚡ Core Mathematical & Analytical Formulations

### 1. Organic Credibility-Weighted Sentiment
Raw social sentiment is vulnerable to bot swarms and copypasta astroturfing. Social Sherlock computes an individual credibility weight $W_i$ for each comment $i$:
$$W_i = (1 - 0.85 \cdot P_{\text{bot}, i}) \times (1 - 0.65 \cdot P_{\text{copypasta}, i})$$

The system calculates dual indices:
- **Raw Sentiment**: $S_{\text{raw}} = \frac{1}{N}\sum_{i=1}^N s_i$
- **Organic Sentiment**: $S_{\text{org}} = \frac{\sum_{i=1}^N s_i \cdot W_i}{\sum_{i=1}^N W_i}$
- **Astroturf Divergence Index**: $\Delta_{\text{astro}} = |S_{\text{raw}} - S_{\text{org}}|$

*(A divergence $\Delta_{\text{astro}} > 0.15$ triggers an automatic AstroTurf Skew alert).*

### 2. Emotion Engine with Sarcasm & Emoji Dissonance Inversion
- **Emoji Sentiment Weighting**: Emojis receive calibrated polarity modifiers (e.g., 😂 +0.35, 💀 -0.20, 🤡 -0.65).
- **Emoji-Text Polarity Dissonance**: If $\text{sign}(S_{\text{text}}) \ne \text{sign}(S_{\text{emoji}})$ and $|S_{\text{emoji}}| \ge 0.4$, dissonance is flagged.
- **Sarcasm Inversion**: When sarcasm indicators (e.g., *"yeah right"*, *"masterpiece /s"*, *"great job 🤡"*) are detected, positive text polarity is mathematically inverted:
$$S_{\text{final}} = -0.70 \times |S_{\text{text}}| + S_{\text{emoji}}$$
- **Negation Lookahead**: Dynamic 3-token lookahead window reverses valence upon encountering negators (`not`, `never`, `hardly`, `scarcely`, `bilkul nahi`).

### 3. Cross-Platform Temporal Latency & Diffusion Cascades
Information spreads through digital ecosystems across identifiable propagation vectors. Social Sherlock groups cross-platform posts into 15-minute sliding windows and computes platform latency matrix $\Delta T$:
$$\Delta T_{A \to B} = t_{\text{earliest}}(B) - t_{\text{earliest}}(A)$$
- **Patient Zero Identification**: The platform with $\min(t_{\text{earliest}})$ is marked as the outbreak origin.
- **Diffusion Order Ranking**: Sequential cascade pipeline (e.g., Telegram $\to$ X (Twitter) $\to$ Reddit $\to$ News).

### 4. Viral Momentum Half-Life ($t_{1/2}$)
To predict narrative longevity, the engine fits an exponential velocity decay:
$$V(t) = V_{\text{peak}} \cdot e^{-\lambda t}$$
$$\lambda = \frac{-\ln(V_{\text{current}} / V_{\text{peak}})}{\Delta t}, \quad t_{1/2} = \frac{\ln(2)}{\lambda}$$

---

## 🛠️ Sandbox Directory Structure

```text
sandbox/
├── app/
│   ├── core/                      # Core configuration and security
│   ├── db/                        # Database connectivity & models
│   │   ├── database.py            # SQLAlchemy engine (PostgreSQL 16 :5436)
│   │   ├── models_vault.py        # Enterprise schema (investigations, posts, comments)
│   │   └── qdrant_client.py       # Qdrant client (:6333) with auto-collection bootstrap
│   ├── scrapers/
│   │   └── social/
│   │       ├── authenticated_fleet.py # Osam integration and cookie management
│   │       ├── osam_bridge.py         # Synchronization bridge to PostgreSQL
│   │       └── social_engine.py       # Platform orchestration dispatch
│   ├── services/
│   │   ├── analysis/
│   │   │   ├── comment_analyzer.py    # Organic sentiment & bot weighting (W_i)
│   │   │   ├── emotion_engine.py      # Emoji dissonance & sarcasm inversion
│   │   │   ├── temporal_analyzer.py   # Latency matrix (ΔT) & Half-Life (t_1/2)
│   │   │   ├── graph_builder.py       # Cytoscape knowledge graph construction
│   │   │   ├── semantic_trend_engine.py # Embedding clustering & velocity radar
│   │   │   └── trend_store.py         # Trend persistence & telemetry buffer
│   │   ├── analytics_routes.py        # Advanced analytics REST endpoints
│   │   ├── trends_routes.py           # Real-Time Trend Radar REST endpoints
│   │   ├── investigate.py             # Investigation pipeline coordinator
│   │   ├── news_routes.py             # News aggregation endpoints
│   │   └── chat_routes.py             # Vector RAG conversational chatbot
│   └── scheduler.py               # Autonomous trend and intelligence polling
├── frontend/                      # React 18 + Vite Web Application
│   ├── src/
│   │   ├── components/
│   │   │   ├── CyberCommandDashboard.jsx # SOC Live Telemetry & Event Wire
│   │   │   ├── InvestigationVaultView.jsx# Deep-dive investigation dossier
│   │   │   ├── RealTimeTrendRadar.jsx    # Real-time cluster radar & velocity
│   │   │   ├── CytoscapeGraph.jsx        # Interactive node-link entity network
│   │   │   ├── IntelligenceChat.jsx      # Vector RAG conversational assistant
│   │   │   └── IngestionSourcesModal.jsx # Source management modal
│   │   ├── api.js                 # Axios API client bindings
│   │   ├── App.jsx                # Main application navigation & routing
│   │   └── main.jsx               # React DOM entrypoint
│   ├── package.json               # Frontend dependencies & build scripts
│   └── vite.config.js             # Vite proxy and build configuration
├── tests/                         # Automated test suites
│   ├── test_advanced_analytics.py # Rigorous mathematical validation suite
│   └── test_osam_bridge.py        # Database ingestion validation suite
├── main.py                        # FastAPI application entrypoint
├── requirements.txt               # Backend Python dependencies
└── .env                           # Environment configuration
```

---

## 🔌 API Endpoints Reference

### 1. Advanced Analytics & Temporal Dynamics
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/analytics/temporal-dynamics/{investigation_id}` | Complete temporal dynamics: platform cascade matrix ($\Delta T$), Patient Zero, viral half-life ($t_{1/2}$), organic sentiment, and variance changepoints |
| `GET` | `/api/analytics/global-temporal-telemetry` | Platform-wide aggregation of propagation velocities, active cascade alerts, and network half-lives |
| `GET` | `/api/analytics/investigation/{id}/temporal` | Normalized timeline distribution of cross-platform posts and comments |
| `GET` | `/api/analytics/investigation/{id}/emotions` | Fine-grained emotional radar breakdown (Joy, Anger, Fear, Sadness, Disgust, Surprise, Neutral) |

### 2. Real-Time Trend Radar
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/trends/clusters` | Live semantic narrative clusters with velocity, acceleration, and cross-platform spread |
| `GET` | `/api/trends/summary` | Global trend metrics: active narratives, peak velocity, average coherence |
| `POST` | `/api/trends/refresh` | Force manual re-indexing and semantic clustering cycle |

### 3. Investigation & Knowledge Vault
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/investigate/start` | Launch full multi-platform OSINT scan for a target handle or topic |
| `GET` | `/api/investigate/vault/list` | List all historical investigations with threat scores and status |
| `GET` | `/api/investigate/vault/{id}` | Detailed dossier with demographics, sentiment, entity graph, and posts |
| `GET` | `/api/investigate/vault/{id}/graph` | Cytoscape JSON payload for interactive knowledge graph rendering |

### 4. Vector RAG Chatbot
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/chat/query` | Conversational RAG query against ingested Qdrant vectors with local LLM fallback |

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.10+ (Conda environment `tri` recommended)
- Node.js 18+ and npm
- PostgreSQL 16 (running on port `5436`)
- Qdrant Vector Engine (running on port `6333`)
- LM Studio / Ollama (optional, for local LLM inference on port `1234`)

### 1. Environment Configuration
Ensure `.env` in `sandbox/` is properly configured:
```ini
# Core Server
PORT=8000
HOST=0.0.0.0
DEBUG=True

# Relational Database (PostgreSQL 16)
DATABASE_URL=postgresql+psycopg2://postgres:1234@localhost:5436/social_sherlock_vault

# Qdrant Vector Database
QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_COLLECTION_NAME=social_sherlock_vault

# LLM Providers (LM Studio / Groq)
LM_STUDIO_URL=http://localhost:1234/v1
GROQ_API_KEY=your_groq_api_key_here
LLM_FALLBACK_ORDER=local,groq,mock
```

### 2. Start Backend Server
```bash
# Activate your environment
conda activate tri

# From sandbox/ directory:
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Start Frontend Dashboard
```bash
cd frontend
npm install
npm run dev
```
Access the Cyber Command Center at **`http://localhost:5173`**.

### 4. Run Test Suites
Verify all analytical formulas and integration pipelines:
```bash
python -m pytest tests/test_advanced_analytics.py -v
```

---

## 🔒 Security & Defensive Scope
This platform is engineered exclusively for authorized defensive intelligence analysis, academic OSINT research, and proactive counter-disinformation monitoring. All operators must adhere to applicable digital communications legislation, privacy regulations, and responsible disclosure standards.
