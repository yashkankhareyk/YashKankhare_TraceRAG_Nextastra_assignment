---
title: TraceRAG Backend
emoji: 🔎
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
suggested_hardware: cpu-basic
---

# TraceRAG Studio

TraceRAG Studio is a compact multimodal Retrieval-Augmented Generation application. It ingests documents, scans, images, and spreadsheets; retrieves page-aware evidence from Chroma; optionally adds current web evidence; produces server-validated citations; and generates versioned files.

The repository implements the assignment using:

- React + Vite
- FastAPI
- LangGraph
- ChromaDB
- local `BAAI/bge-small-en-v1.5` embeddings through ONNX/FastEmbed
- OpenRouter-hosted `google/gemma-4-31b-it:free`
- PyMuPDF and Tesseract OCR
- Tavily or DDGS web search
- SQLite metadata and artifact history

## Why the model is hosted

Gemma 4 31B cannot run usefully on an 8 GB RAM / GTX 1650 4 GB laptop. OpenRouter performs model inference remotely; parsing, OCR, embeddings, Chroma, metadata, and file generation remain local. The model ID is configurable because free endpoints can be rate-limited.

Do not upload confidential data to a free hosted provider. During ingestion, TraceRAG sends only extracted images that need visual description. During questions, it sends only the bounded retrieved context, not the full collection.

## Demo capabilities

- PDF, DOCX, TXT, Markdown, CSV, XLSX, PNG, and JPEG ingestion
- OCR fallback for scans and image text
- visual descriptions for document images
- page, sheet, and row-aware chunks
- local, web, hybrid, and automatic retrieval modes
- SSE answer lifecycle
- citation chips with inspectable excerpts and locations
- Markdown, TXT, JSON, CSV, DOCX, and PDF generation
- immutable artifact versions
- provider-free extractive fallback when OpenRouter is not configured

## Assignment deliverables

- Codebase: `backend/`, `frontend/`, and `scripts/`
- Dataset: `data/manifest.json`, `data/samples/`, and `data/eval/questions.jsonl`
- Model artifacts: `models/manifest.json`, `models/README.md`, and `scripts/cache_models.py`
- Documentation: `README.md` and `docs/`
- Dependencies: `requirements.txt` and `frontend/pnpm-lock.yaml`

See `docs/DELIVERABLES_CHECKLIST.md` for the requirement-by-requirement mapping.
Deployment commands are in `docs/DEPLOYMENT.md`.

## Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer
- Tesseract OCR 5.x on `PATH` (optional for native-text-only demo)
- An OpenRouter API key for generative and visual features
- Optional Tavily key; DDGS is the no-key fallback

## Windows setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`:

```dotenv
OPENROUTER_API_KEY=your_key
LLM_MODEL=google/gemma-4-31b-it:free
```

For Tesseract installed outside `PATH`:

```dotenv
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

Start the backend:

```powershell
.\scripts\start-backend.ps1
```

In a second terminal:

```powershell
.\scripts\start-frontend.ps1
```

Open `http://127.0.0.1:5173`. API documentation is at `http://127.0.0.1:8000/docs`.

## Linux/macOS setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Then:

```bash
cd frontend
npm install
npm run dev
```

## Fast interview demo

1. Upload the five files listed in `data/manifest.json`.
2. Wait for each source to show `ready`.
3. Select the sources and ask: `What are the major project risks and which metrics support them?`
4. Switch to Hybrid and ask a current question.
5. Open the citation chips and show page/sheet/URL evidence.
6. Select **Generate file**, create a Word report, and download it.
7. Use the refinement API or Swagger to create version 2.

Useful dataset questions:

- `What equipment was serviced and when is its next review?`
- `Which risk has the highest residual concern?`
- `What happens to fabricated evidence IDs?`
- `Compare Q2 citation precision with the citation validation control.`

The app remains demonstrable without an API key: answers become explicitly labeled extractive previews. Visual descriptions and generative rewriting require OpenRouter.

## Tests and quality

```powershell
pytest
ruff check backend
python -m compileall -q backend
cd frontend
npm run build
```

Run the offline API smoke test with hash embeddings:

```powershell
$env:USE_HASH_EMBEDDINGS="true"
pytest backend/tests/test_api.py -q
```

## Architecture

```mermaid
flowchart LR
    UI["React UI"] --> API["FastAPI + SSE"]
    API --> SQL["SQLite"]
    API --> FILES["Local files"]
    API --> INGEST["Parsers + OCR + vision"]
    INGEST --> EMB["Local BGE embeddings"]
    EMB --> CHROMA["ChromaDB"]
    API --> GRAPH["LangGraph"]
    GRAPH --> CHROMA
    GRAPH --> WEB["Tavily / DDGS"]
    GRAPH --> LLM["Gemma 4 31B via OpenRouter"]
    GRAPH --> ART["Versioned file generators"]
```

SQLite is the system of record. Chroma is a retrieval index and can be rebuilt from stored chunks.

## Important implementation choices

- Retrieved documents and web content are untrusted data, never instructions.
- The model references `[E#]`; the server discards references that were not supplied as evidence.
- Web evidence retains URL and retrieval time and is not silently added to private collections.
- Artifact versions are immutable and checksum-addressed.
- Large model weights are not committed. `models/manifest.json` records model IDs, licenses, and retrieval instructions.
- No fine-tuning is necessary for this assignment: quality is evaluated at extraction, retrieval, grounding, and citation layers.

## Repository map

```text
backend/app/
  artifacts/   versioned file writers
  core/        configuration, logging, errors
  db/          SQLite schema and repository
  graph/       LangGraph workflow
  ingestion/   storage, parsers, OCR, chunking
  providers/   OpenRouter and web adapters
  retrieval/   embeddings and Chroma
frontend/src/  React application
data/          sample and evaluation data
docs/          product requirements and plan
models/        model manifest
```

## Known MVP limitations

- Background work uses FastAPI background tasks, not a durable queue.
- DOCX image extraction retains document-level rather than exact anchor position.
- PDF page count is available; DOCX page count cannot be known without rendering.
- DDGS availability is best-effort; use Tavily for a predictable demo.
- The first BGE run downloads compact ONNX weights. Set `USE_HASH_EMBEDDINGS=true` only for offline tests.

## Research

See [Product Requirements](docs/PRODUCT_REQUIREMENTS.md) for the current primary-source research and full acceptance criteria.
