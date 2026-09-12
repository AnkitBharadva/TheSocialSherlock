```markdown
# 🌐 Autonomous Multi-Agent OSINT & Intelligence Pipeline

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-orange)](https://github.com/langchain-ai/langgraph)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Qdrant](https://img.shields.io/badge/Vector_DB-Qdrant-dc2626?logo=qdrant&logoColor=white)](https://qdrant.tech/)
[![React](https://img.shields.io/badge/Frontend-React_18_%2B_Vite-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Tor](https://img.shields.io/badge/Privacy-Tor_Circuits-7D4698?logo=tor-browser&logoColor=white)](https://www.torproject.org/)

An enterprise-grade, distributed OSINT pipeline engineered for autonomous multi-source intelligence harvesting, multimodal payload extraction, stealth network routing, and offline Retrieval-Augmented Generation (RAG).

Built on **LangGraph**, **FastAPI**, **Qdrant Vector DB**, and **React + Vite**, this architecture automates the lifecycle of reconnaissance: probing endpoints via rotated Tor circuits, breaking down unstructured multimedia into normalized data schemas, indexing vector embeddings, and serving intelligence via local LLMs.

---

## 🏗️ Architecture Flow

```text
                                  +-----------------------+
                                  |   Target Ingestion    |
                                  | (CLI / UI / Scheduler)|
                                  +-----------+-----------+
                                              |
                                              v
                              +-------------------------------+
                              |    Stealth Routing Layer      |
                              |  (Tor Circuits + Spoof Proxy) |
                              +---------------+---------------+
                                              |
                     +------------------------+------------------------+
                     |                        |                        |
                     v                        v                        v
             +---------------+        +---------------+        +---------------+
             |  Scout Node   |        |  Sniper Node  |        |Scavenger Node |
             | (Recon & Map) |        | (DOM Capture) |        | (Deep Harvest)|
             +-------+-------+        +-------+-------+        +-------+-------+
                     |                        |                        |
                     +------------------------+------------------------+
                                              |
                                              v
                              +-------------------------------+
                              |   Multimodal Extraction Hub   |
                              |  - HTML Parser (DOM Structure)|
                              |  - OCR Engine (Tesseract)     |
                              |  - Video Processing (Frames)  |
                              +---------------+---------------+
                                              |
                                              v
                              +-------------------------------+
                              |     Evaluation & Normalizer   |
                              |   - Sanitization & Scrubbing  |
                              |   - Deduplication & Schema    |
                              +---------------+---------------+
                                              |
                                              v
                              +-------------------------------+
                              |  Classifier & Vectorizer Node |
                              |  (Dense Vector Embeddings)    |
                              +---------------+---------------+
                                              |
                     +------------------------+------------------------+
                     |                                                 |
                     v                                                 v
        +-------------------------+                       +-------------------------+
        |  Structured Persistence |                       |   Vector Database       |
        |  (PostgreSQL / SQLite)  |                       |   (Qdrant Collection)   |
        +------------+------------+                       +------------+------------+
                     |                                                 |
                     +------------------------+------------------------+
                                              |
                                              v
                              +-------------------------------+
                              |   FastAPI Orchestrator Engine |
                              +---------------+---------------+
                                     |                |
                     +---------------+                +---------------+
                     v                                                v
        +-------------------------+                      +-------------------------+
        | Analyst Web Dashboard   |                      |  RAG Intelligence Chat  |
        | (React + Vite + Tailwind)                      |  (Local LLM / LM Studio)|
        +-------------------------+                      +-------------------------+

```

---

## ⚡ Key Capabilities

* **Agentic Graph Workflow**: Cyclic graph coordination powered by LangGraph to control specialized worker nodes (`Scout`, `Sniper`, `Scavenger`, `Normalizer`, `Classifier`, `Vectorizer`).
* **Stealth Scraping Layer**: Native Tor circuit integration (`tor-stealth.Dockerfile`) and dynamic header/fingerprint spoofing to prevent network blocks.
* **Multimodal Data Extraction**:
* **HTML/DOM**: Structural scraping, link-graph generation, and entity mapping.
* **OCR Engine**: Tesseract-based optical text recovery from banners, screenshots, and embedded images.
* **Video Telemetry**: Audio extraction and frame-sampling pipelines.


* **Semantic Vector Retrieval**: Dense vector ingestion into **Qdrant** collections for cosine-similarity search and semantic clustering.
* **Decoupled Sandbox Probing**: Dual-process isolation with `host_orchestrator.py` controlling untrusted workloads inside `guest_scanner.py`.
* **Analyst Console & Local RAG**: Fast visual telemetry dashboard combined with a private, offline RAG system hooked to OpenAI-compatible endpoints (LM Studio, vLLM, Ollama).

---

## 🧩 Agent Node Fleet

| Agent Node | Responsibility | Execution Profile |
| --- | --- | --- |
| **`Scout`** | Initial host discovery, network intel, HTTP header fingerprinting | High-speed, lightweight probe |
| **`Sniper`** | Precision DOM harvesting, viewport screenshot capture | Dynamic browser automation |
| **`Scavenger`** | Deep recursive link extraction, media scraping | High-throughput, multi-threaded |
| **`Parser Hub`** | Dispatches inputs across HTML, OCR, and Video extraction sub-pipelines | Multimodal processing |
| **`Normalizer`** | Payload scrubbing, PII stripping, schema validation | Deterministic data formatting |
| **`Classifier`** | Relevance scoring, threat taxonomy categorisation | Context-aware semantic labeling |
| **`Vectorizer`** | Vector embedding generation and batch upload to Qdrant | Dense vector ingestion |
| **`Storage`** | Relational state recording and trace persistence | ACID SQL transactions |

---

## 🛠️ Project Structure

```text
.
├── app/
│   ├── admin/               # Administrative & session management endpoints
│   ├── chatbot/             # Vector RAG pipelines & analytical query logic
│   ├── db/                  # SQL models, database session, & Qdrant client
│   ├── graph/               # LangGraph state definitions, edges, and workflow
│   ├── nodes/               # Specialized worker nodes (Scout, Sniper, etc.)
│   ├── utils/               # Stealth proxies, Tor runners, sanitizers
│   └── scheduler.py         # Autonomous recurring crawl scheduler
├── frontend/                # React 18 + Vite + Tailwind CSS web dashboard
├── guest_scanner.py         # Sandboxed target scanner
├── host_orchestrator.py     # Main host controller
├── LM_STUDIO_SETUP.md       # Configuration steps for local LLM inference
├── tor-stealth.Dockerfile   # Tor proxy container configuration
├── torrc                    # SOCKS & control port definitions for Tor
├── docker-compose.yml       # Qdrant and Tor runtime stack
└── requirements.txt         # Backend Python dependencies

```

---

## 🚀 Getting Started

### Prerequisites

* Python 3.10 or higher
* Node.js 18+ and npm
* Docker & Docker Compose
* Local Inference Server (LM Studio, Ollama, or vLLM)

### 1. Clone & Python Environment

```bash
git clone [https://github.com/](https://github.com/)<your-username>/<your-repo-name>.git
cd <your-repo-name>

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

```

### 2. Environment Variables

```bash
cp .env.example .env

```

Configure your `.env` settings:

```ini
# Application Server
PORT=8000
HOST=0.0.0.0
DEBUG=True

# Database & Qdrant Vector Engine
DATABASE_URL=sqlite:///./osint_pipeline.db
QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_COLLECTION_NAME=osint_intelligence

# Local LLM Inference (LM Studio / vLLM)
OPENAI_API_BASE=http://localhost:1234/v1
OPENAI_API_KEY=lm-studio
LLM_MODEL_NAME=mistral-7b-instruct

# Stealth Routing
USE_TOR_PROXY=True
TOR_SOCKS_PROXY=socks5://127.0.0.1:9050
TOR_CONTROL_PORT=9051

```

### 3. Launch Qdrant & Tor Gateway

Spin up the vector storage engine and the stealth Tor proxy via Docker Compose:

```bash
docker compose up -d qdrant tor-proxy

```

### 4. Setup Local LLM (LM Studio)

1. Launch **LM Studio** and download an instruct model (e.g., `Mistral-7B-Instruct`, `Llama-3-8B-Instruct`).
2. Navigate to the **Local Server** tab (`<->`).
3. Set the port to `1234` and start the server.
4. Test availability by hitting `http://localhost:1234/v1/models`.

*(Refer to [LM_STUDIO_SETUP.md](https://www.google.com/search?q=LM_STUDIO_SETUP.md) for context window sizing and GPU offload parameters).*

### 5. Start Backend Services

```bash
# Apply migrations / initialize schemas
python scripts/migrate_v2.py

# Run the FastAPI server
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

```

### 6. Run the Analyst Dashboard

In a separate terminal:

```bash
cd frontend
npm install
npm run dev

```

Open `http://localhost:5173` in your browser to access the analyst console.

---

## 📡 API Overview

| Endpoint | Method | Summary |
| --- | --- | --- |
| `/api/admin/login` | `POST` | Authenticates session tokens for admin access. |
| `/api/scan/trigger` | `POST` | Queues and starts a targeted multi-agent investigation. |
| `/api/scan/status/{scan_id}` | `GET` | Fetches runtime progress, graph transitions, and logs. |
| `/api/chatbot/query` | `POST` | Executes RAG query against ingested vector collections. |
| `/api/admin/targets` | `GET/POST` | Manages target lists, schedules, and crawl parameters. |

---

## 🛡️ Security & Ethical Use Notice

This tool is designed exclusively for authorized cybersecurity research, digital forensics, defensive intelligence monitoring, and academic research. Users are solely responsible for ensuring compliance with applicable regional and international computer security laws, organizational acceptable-use policies, and target terms of service prior to running active crawls.

```

```
