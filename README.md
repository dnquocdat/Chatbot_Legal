<div align="center">

# ⚖️ Legal Traffic Chatbot

**AI-powered assistant for Vietnamese road traffic law**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_DB-FF6F00)](https://www.trychroma.com)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Gemini](https://img.shields.io/badge/Gemini-2.0_Flash-4285F4?logo=google&logoColor=white)](https://ai.google.dev)

Ask questions about Vietnamese road traffic regulations and receive accurate, source-cited answers grounded in official legal documents.

</div>

---

## ✨ Features

- 🤖 **Retrieval-Augmented Generation (RAG)** — answers are grounded in actual legal text, not hallucinated
- 🔍 **Hybrid Search** — lexical keyword matching + semantic vector similarity for high recall
- 📄 **Document Management** — upload `.docx` legal documents via Admin Dashboard
- ⚡ **Background Indexing** — documents are processed, chunked, and indexed asynchronously
- 📊 **System Statistics** — monitor indexed documents, chunks, and index health in real time
- 🐳 **Docker Ready** — one-command deployment with `docker-compose`

---

## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph Frontend ["Frontend (React)"]
        A[Chat Interface] --> B[API Service]
        C[Admin Dashboard] --> D[Admin API Service]
    end

    subgraph Backend ["Backend (FastAPI)"]
        B --> E["/api/chat"]
        D --> F["/api/admin/*"]
        E --> G[VectorStoreManager]
        E --> H[LLM Service]
        F --> I[DocumentProcessor]
        F --> G
        I --> J[Raw File Index - SQLite]
    end

    subgraph Storage ["Storage Layer"]
        G --> K[(ChromaDB)]
        G --> L[Lexical Cache]
        H --> M[Gemini API]
        I --> N[Processed .txt Files]
    end

    style Frontend fill:#dbeafe,stroke:#3b82f6
    style Backend fill:#dcfce7,stroke:#22c55e
    style Storage fill:#fef3c7,stroke:#f59e0b
```

### How RAG Works

1. **Upload** — Admin uploads `.docx` legal documents
2. **Process** — `DocumentProcessor` extracts text, cleans, and splits into overlapping chunks
3. **Index** — Chunks are embedded with `all-MiniLM-L6-v2` and stored in ChromaDB; raw text is cached for lexical search
4. **Query** — User question triggers hybrid retrieval (lexical-first, then semantic)
5. **Generate** — Top-K relevant chunks are sent to Gemini 2.0 Flash with a legal QA prompt
6. **Respond** — Answer is returned with source citations and confidence score

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Backend** | [FastAPI](https://fastapi.tiangolo.com) | Async REST API framework |
| **Frontend** | [React 18](https://react.dev) + [Tailwind CSS](https://tailwindcss.com) | User interface |
| **LLM** | [Gemini 2.0 Flash](https://ai.google.dev) | Answer generation |
| **Embeddings** | [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Text embeddings (384-dim) |
| **Vector DB** | [ChromaDB](https://www.trychroma.com) | Semantic similarity search |
| **File Index** | SQLite (WAL mode) | Document & chunk metadata tracking |
| **Container** | Docker + Docker Compose | Deployment |

---

## 📁 Project Structure

```
chatbot_legal/
├── backend/                          # FastAPI backend
│   ├── app/
│   │   ├── main.py                   # Application entry point
│   │   ├── models.py                 # Pydantic request/response models
│   │   ├── dependencies.py           # Singleton service registry
│   │   ├── api/
│   │   │   ├── routes.py             # User-facing endpoints (/chat, /health)
│   │   │   └── admin_routes.py       # Admin endpoints (upload, delete, stats)
│   │   └── services/
│   │       ├── document_processor.py # .docx extraction, cleaning, chunking
│   │       ├── vector_store.py       # ChromaDB + lexical hybrid search
│   │       ├── llm_service.py        # Gemini API integration
│   │       ├── metadata_manager.py   # Document statistics manager
│   │       └── raw_file_index.py     # SQLite file/chunk index
│   ├── data/
│   │   ├── raw/                      # Uploaded .docx files
│   │   └── processed/                # Cleaned text + chunk metadata
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                         # React frontend
│   ├── src/
│   │   ├── App.jsx                   # Router & layout
│   │   ├── components/
│   │   │   ├── ChatInterface.jsx     # Chat UI with message history
│   │   │   ├── AdminDashboard.jsx    # Document management & stats
│   │   │   └── Message.jsx           # Chat bubble component
│   │   └── services/
│   │       ├── api.js                # Chat API client
│   │       └── adminApi.js           # Admin API client
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
├── .env.example                      # Environment variable template
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

- **Python** 3.10+ (with pip)
- **Node.js** 18+ (with npm)
- **Docker** & Docker Compose *(optional, for containerized deployment)*
- A **Google Gemini API key** — [Get one here](https://aistudio.google.com/apikey)

### Option 1 — Local Development

#### 1. Clone the repository

```bash
git clone https://github.com/your-username/chatbot-legal.git
cd chatbot-legal
```

#### 2. Backend setup

```bash
cd backend

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy ..\.env.example .env
# Edit .env and set your GEMINI_API_KEY

# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

#### 3. Frontend setup

```bash
cd frontend
npm install
npm start
```

The UI will open at `http://localhost:3000`.

### Option 2 — Docker Compose (Recommended)

```bash
# 1. Copy and configure environment variables
copy .env.example .env
# Edit .env and set your GEMINI_API_KEY

# 2. Build and start all services
docker-compose up --build
```

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |

---

## ⚙️ Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GEMINI_API_KEY` | ✅ | — | Google Gemini API key for answer generation |
| `BACKEND_HOST` | ❌ | `0.0.0.0` | Backend server bind address |
| `BACKEND_PORT` | ❌ | `8000` | Backend server port |
| `REACT_APP_API_URL` | ❌ | `http://localhost:8000` | Backend URL for frontend API calls |

---

## 📡 API Reference

### User Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/chat` | Send a question and receive an AI-generated answer with sources |
| `GET` | `/api/health` | Check API and vector DB health status |

#### `POST /api/chat` — Request Body

```json
{
  "question": "Vượt đèn đỏ bị phạt bao nhiêu?",
  "top_k": 5
}
```

#### `POST /api/chat` — Response

```json
{
  "answer": "Theo quy định, hành vi vượt đèn đỏ bị phạt tiền từ ...",
  "sources": ["luat_giao_thong_2024"],
  "confidence": 0.8
}
```

### Admin Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/admin/upload` | Upload a `.docx` file for background processing |
| `GET` | `/api/admin/documents` | List all uploaded documents |
| `DELETE` | `/api/admin/documents/{filename}` | Delete a document and its indexed data |
| `POST` | `/api/admin/process-all` | Re-process and re-index all documents (background) |
| `GET` | `/api/admin/stats` | Get system statistics (documents, chunks, index health) |
| `GET` | `/api/admin/index-health` | Get detailed index health from SQLite |
| `GET` | `/api/admin/health` | Admin-specific health check |

---

## 🖥️ Usage

### Chat Interface

Navigate to `http://localhost:3000` and ask questions about Vietnamese road traffic law:

- *"Vượt đèn đỏ bị phạt bao nhiêu?"* (How much is the fine for running a red light?)
- *"Quy định tốc độ trong khu dân cư?"* (Speed limits in residential areas?)
- *"Không đội mũ bảo hiểm bị xử phạt thế nào?"* (Penalties for not wearing a helmet?)

### Admin Dashboard

Navigate to `http://localhost:3000/admin` to:

- **Upload** new `.docx` legal documents
- **Monitor** indexing progress and system health
- **Delete** outdated documents
- **Re-index** all documents when needed

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is for educational and research purposes.

---

<div align="center">

Built with ❤️ using FastAPI, React, ChromaDB, and Google Gemini

</div>