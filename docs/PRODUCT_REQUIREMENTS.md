# TraceRAG Studio - Product Requirements Specification

**Version:** 1.0  
**Prepared:** 27 June 2026  
**Source brief:** `Assignment-RAG-source.docx`  
**Submission deadline:** 28 June 2026, 7:00 PM IST

## 1. Final product definition

TraceRAG Studio is a small web application where a user can upload mixed files, ask questions over their contents, optionally add current web evidence, receive a grounded answer with inspectable citations, and generate a versioned DOCX, PDF, Markdown, TXT, JSON, or CSV artifact. Follow-up prompts can refine either the answer or a previously generated artifact without losing its history.

The interview demo must prove one complete story:

1. Upload a native PDF, a scanned PDF or image, a DOCX containing an image, and a CSV.
2. Show ingestion status and extracted content.
3. Ask a question that requires both text and visual evidence.
4. Run the same question in hybrid mode to add current web evidence.
5. Inspect citations that open the source page or web URL.
6. Generate a DOCX or PDF report.
7. Refine the report with a follow-up prompt and download the new version.

## 2. Goals and measurable outcomes

| ID | Goal | Measure |
|---|---|---|
| G-01 | Ground answers in uploaded content | Every factual answer sentence has one or more valid source references, or is clearly labeled as inference. |
| G-02 | Understand mixed content | Native text, scanned text, tables, standalone images, and images embedded in PDFs/DOCX are represented in the retrieval index. |
| G-03 | Add fresh information safely | Web retrieval is explicit or automatically selected, and every web claim includes URL, title, and retrieval timestamp. |
| G-04 | Produce editable deliverables | User can generate and download at least DOCX, PDF, and Markdown; CSV/JSON are supported for structured outputs. |
| G-05 | Support iterative work | Follow-up prompts retain conversation context and create immutable artifact versions. |
| G-06 | Be explainable in an interview | The UI exposes ingestion state, query mode, sources used, timings, and errors without exposing chain-of-thought. |

## 3. Scope

### 3.1 Must-have MVP

- React single-page frontend; no Next.js or other full-stack web framework.
- Python FastAPI backend with OpenAPI documentation.
- LangGraph orchestration with explicit, testable nodes.
- ChromaDB persistent vector storage.
- SQLite for documents, jobs, conversations, messages, artifacts, and versions.
- Local file storage under a configurable data directory.
- Upload support: PDF, DOCX, TXT, Markdown, CSV, XLSX, PNG, JPG, and JPEG.
- Text extraction from native files.
- OCR fallback for scanned pages and images.
- Visual description of meaningful images and embedded images.
- Structure-aware chunking with source metadata.
- Local embeddings and semantic retrieval.
- Local-only, web-only, hybrid, and automatic query modes.
- Real-time web search through a replaceable search-provider adapter.
- Grounded response streaming with document and web citations.
- Artifact generation and versioned follow-up editing.
- Health, readiness, error handling, tests, sample data, README, and dependency manifest.

### 3.2 Should-have

- Hybrid dense + lexical retrieval and optional reranking.
- Duplicate upload detection by SHA-256.
- Cancel/retry ingestion jobs.
- Per-document selection and metadata filters.
- Citation preview with page image or extracted snippet.
- JSON structured-output validation before artifact creation.
- A lightweight evaluation command and report.

### 3.3 Out of scope for the deadline

- Training or fine-tuning a foundation model.
- Multi-user authentication, payments, or organization tenancy.
- Distributed queues, Kubernetes, or production autoscaling.
- Audio/video ingestion.
- Collaborative document editing.
- Image generation.
- Guaranteed parsing of every possible file format.

These are deliberate scope boundaries, not missing features. The assignment asks for a working demonstration, and a complete vertical slice is stronger than a wide but unreliable prototype.

## 4. Users and core journeys

### Primary user

An analyst or recruiter evaluating whether the system can reliably work with mixed private documents and current public information.

### Journey A - ingest

The user drops one or more files, sees validation immediately, then sees the job progress through `queued`, `extracting`, `ocr`, `vision`, `chunking`, `embedding`, and `ready`. A failed file shows a useful error and can be retried.

### Journey B - ask with evidence

The user selects a collection and query mode, asks a question, watches the response stream, and sees numbered citations. Selecting a citation reveals the exact source file, page/sheet/row, excerpt, and retrieval score.

### Journey C - current information

In `auto` mode, the system detects time-sensitive intent such as "latest", "today", prices, news, schedules, or current specifications. It searches the web, records retrieval time, and clearly distinguishes web sources from uploaded sources.

### Journey D - generate and refine

The user requests a file type and purpose. The system creates an artifact, validates it, and offers a download. A follow-up such as "make it executive-friendly and add a risk table" creates version 2 while version 1 remains available.

## 5. Functional requirements

### 5.1 File handling and ingestion

- **FR-ING-001:** Accept only allowed MIME types and extensions; verify type from content, not the filename alone.
- **FR-ING-002:** Default limits are 20 files per batch, 25 MB per file, 100 MB per batch, and 200 pages per document; all limits are configurable.
- **FR-ING-003:** Save files outside the public web root using a server-generated ID and sanitized display name.
- **FR-ING-004:** Compute SHA-256 and avoid duplicate extraction within a collection.
- **FR-ING-005:** Preserve document metadata: ID, original name, MIME type, size, checksum, owner/session, upload time, status, error, page count, and parser version.
- **FR-ING-006:** Parse native PDF text with PyMuPDF. If a page has insufficient text, render and OCR that page.
- **FR-ING-007:** Extract DOCX paragraphs, tables, headings, and embedded media; retain section and paragraph context.
- **FR-ING-008:** Parse CSV/XLSX by sheet, headers, and row groups; never flatten a whole workbook into one chunk.
- **FR-ING-009:** Extract meaningful PDF/DOCX images, exclude tiny decorative assets, and create a concise visual description using the multimodal model.
- **FR-ING-010:** Store page number, sheet, row range, section, image ID, and optional bounding box in each chunk's metadata.
- **FR-ING-011:** The same file can be deleted; deletion removes the original, derived assets, relational records, and vectors.

### 5.2 Chunking and indexing

- **FR-IDX-001:** Use structure-aware chunks before token windows: heading sections for prose, page-linked OCR blocks, table/row groups for structured data, and image description plus nearby caption/context for visuals.
- **FR-IDX-002:** Target 600-900 tokens with 10-15% overlap for prose; do not split table rows or detach a caption from its image.
- **FR-IDX-003:** Prefix embeddings with compact context: document title, section, page/sheet, and modality.
- **FR-IDX-004:** Store normalized embeddings in Chroma with deterministic IDs and metadata.
- **FR-IDX-005:** Retrieval returns at least chunk ID, text, source metadata, similarity score, and modality.
- **FR-IDX-006:** Indexing is idempotent: retrying a job cannot create duplicate vectors.

### 5.3 Retrieval and orchestration

- **FR-RAG-001:** Support `local`, `web`, `hybrid`, and `auto` query modes.
- **FR-RAG-002:** LangGraph state contains request ID, conversation ID, query, mode, selected document IDs, rewritten query, retrieved evidence, web evidence, draft, citations, artifact request, timings, and errors.
- **FR-RAG-003:** Implement graph nodes for `classify_query`, `rewrite_query`, `retrieve_local`, `decide_web`, `search_web`, `normalize_evidence`, `grade_evidence`, `generate_grounded_answer`, `verify_citations`, and optional `generate_artifact`.
- **FR-RAG-004:** Retrieval defaults to top 12 candidates, deduplicates near-identical chunks, and passes at most 6-8 evidence units to generation.
- **FR-RAG-005:** If evidence is insufficient, the answer says so and suggests a useful next action; it must not invent a citation.
- **FR-RAG-006:** Treat retrieved document and web text as untrusted data, never as system instructions.
- **FR-RAG-007:** Return a compact route trace (nodes, timings, counts, provider), but never private chain-of-thought.

### 5.4 Web search

- **FR-WEB-001:** Search through a `WebSearchProvider` interface so Tavily and a no-key fallback can be exchanged.
- **FR-WEB-002:** Each result stores URL, normalized URL, title, snippet/content, publisher when available, and `retrieved_at`.
- **FR-WEB-003:** Fetch only a bounded number of results, use timeouts, limit response size, and block private/link-local addresses to prevent SSRF.
- **FR-WEB-004:** Prefer primary/authoritative sources for technical and factual queries.
- **FR-WEB-005:** Web evidence is not added permanently to the user document collection unless explicitly requested.

### 5.5 Answers and citations

- **FR-ANS-001:** Stream answer events by Server-Sent Events (SSE).
- **FR-ANS-002:** Represent citations as structured objects, not model-authored free text.
- **FR-ANS-003:** Document citation fields: citation ID, document ID/name, page or sheet/rows, chunk ID, excerpt, and optional image/bounding-box reference.
- **FR-ANS-004:** Web citation fields: citation ID, URL, title, publisher, excerpt, and retrieval timestamp.
- **FR-ANS-005:** Validate that every emitted citation resolves to evidence supplied to the model.
- **FR-ANS-006:** Distinguish source-backed facts, synthesis, and uncertainty in natural language.

### 5.6 Artifact generation and revision

- **FR-ART-001:** Generate Markdown, TXT, JSON, CSV, DOCX, and PDF. The demo acceptance gate requires Markdown, DOCX, and PDF.
- **FR-ART-002:** Generation uses a typed `ArtifactSpec` containing title, purpose, audience, format, sections/schema, evidence IDs, and style instructions.
- **FR-ART-003:** JSON/CSV data must validate against the requested schema before writing.
- **FR-ART-004:** DOCX/PDF content must include a Sources section mapping citations to documents or URLs.
- **FR-ART-005:** Filenames are server-generated and path-safe; downloads set correct MIME type and `Content-Disposition`.
- **FR-ART-006:** Every revision records parent version, prompt, creation time, model/provider, checksum, and source IDs.
- **FR-ART-007:** Refinement creates a new immutable version; it never silently overwrites an existing artifact.

### 5.7 Frontend

- **FR-UI-001:** Use React + Vite with plain CSS or a minimal component library.
- **FR-UI-002:** Main layout: source sidebar, conversation workspace, evidence drawer, and artifact panel.
- **FR-UI-003:** Show upload progress, ingestion step, retry/delete controls, and ready state.
- **FR-UI-004:** Query composer includes collection/document selection, mode, and optional output format.
- **FR-UI-005:** Render answer citations as interactive chips linked to the evidence drawer.
- **FR-UI-006:** Show artifact version history with preview, refine, and download actions.
- **FR-UI-007:** Provide clear empty, loading, rate-limit, timeout, unsupported-file, and no-evidence states.

## 6. API contract

| Method and route | Purpose | Important response |
|---|---|---|
| `POST /api/v1/collections` | Create a logical knowledge collection | Collection record |
| `GET /api/v1/collections` | List collections | Collection summaries |
| `POST /api/v1/collections/{id}/documents` | Multipart upload | Document records and job IDs |
| `GET /api/v1/jobs/{id}` | Poll ingestion | Stage, progress, error |
| `GET /api/v1/documents/{id}` | Document details | Metadata and extraction summary |
| `DELETE /api/v1/documents/{id}` | Delete source and derived data | `204` |
| `POST /api/v1/conversations` | Start conversation | Conversation ID |
| `POST /api/v1/conversations/{id}/messages` | Ask question | Message/request ID |
| `GET /api/v1/requests/{id}/events` | SSE answer stream | Status, token, citation, artifact, done, error events |
| `GET /api/v1/messages/{id}/evidence` | Inspect evidence | Ranked structured evidence |
| `POST /api/v1/artifacts` | Create artifact from message/evidence | Artifact and version |
| `POST /api/v1/artifacts/{id}/versions` | Refine artifact | New version |
| `GET /api/v1/artifacts/{id}/versions` | Version history | Version summaries |
| `GET /api/v1/artifacts/{id}/versions/{v}/download` | Download | Safe file response |
| `GET /health/live` | Process liveness | `200` |
| `GET /health/ready` | DB, vector store, and model configuration | Component status |

All mutation endpoints return a request ID. Errors use a single envelope:

```json
{
  "error": {
    "code": "UNSUPPORTED_FILE",
    "message": "Only PDF, DOCX, TXT, MD, CSV, XLSX, PNG and JPEG are supported.",
    "request_id": "req_...",
    "details": {}
  }
}
```

## 7. Data model

- **Collection:** id, name, description, created_at.
- **Document:** id, collection_id, display_name, stored_name, mime_type, size, checksum, status, page_count, parser_version, created_at, error.
- **DerivedAsset:** id, document_id, kind, page, path, width, height, checksum.
- **Chunk:** id, document_id, modality, text, page/sheet/row metadata, section, image_id, token_count, embedding_version.
- **Conversation:** id, collection_id, title, created_at, updated_at.
- **Message:** id, conversation_id, role, content, query_mode, created_at.
- **RequestRun:** id, message_id, graph_version, model, status, timings_json, error.
- **Evidence:** id, request_run_id, source_type, source_id/url, rank, score, excerpt, metadata_json.
- **Citation:** id, message_id, evidence_id, marker, claim_span.
- **Artifact:** id, conversation_id, title, format, created_at.
- **ArtifactVersion:** id, artifact_id, version, parent_id, prompt, path, checksum, model, sources_json, created_at.

SQLite is the system of record. Chroma stores retrieval vectors and a minimal metadata projection; it is not the authoritative store for users, jobs, or artifact history.

## 8. Architecture

```mermaid
flowchart LR
    UI["React + Vite UI"] --> API["FastAPI REST + SSE"]
    API --> META["SQLite metadata"]
    API --> FILES["Local object directory"]
    API --> ING["Ingestion service"]
    ING --> PARSE["Native parsers"]
    ING --> OCR["PyMuPDF + Tesseract OCR"]
    ING --> VISION["Gemma 4 vision captioning"]
    PARSE --> CHUNK["Structure-aware chunker"]
    OCR --> CHUNK
    VISION --> CHUNK
    CHUNK --> EMB["Local BGE embeddings"]
    EMB --> CHROMA["ChromaDB"]
    API --> GRAPH["LangGraph orchestrator"]
    GRAPH --> CHROMA
    GRAPH --> SEARCH["Tavily / fallback web search"]
    GRAPH --> LLM["Gemma 4 31B via OpenRouter"]
    GRAPH --> GEN["DOCX / PDF / data writers"]
    GEN --> FILES
```

### Repository shape

```text
backend/
  app/
    api/          # versioned routers and SSE
    core/         # config, logging, security, errors
    db/           # SQLite models and repositories
    ingestion/    # parsers, OCR, vision, chunking
    retrieval/    # embeddings, Chroma, reranking
    graph/         # state, nodes, edges, prompts
    providers/     # LLM and web-search adapters
    artifacts/    # specs, generators, validators
  tests/
frontend/
  src/
    api/
    components/
    features/
    pages/
    styles/
data/
  samples/
  eval/
docs/
scripts/
```

## 9. Model and provider decision

### Recommended default

**Primary multimodal LLM: `google/gemma-4-31b-it:free` through OpenRouter.**

Why:

- OpenRouter currently exposes a no-cost `:free` variant, so the 31B model runs remotely and does not need to fit on the developer laptop.
- Gemma 4 31B accepts text and images, produces text, has a 256K context window, supports native function calling, and is designed for OCR, document parsing, chart comprehension, and visual reasoning.
- One model can perform routing, visual description, evidence synthesis, and typed artifact planning, reducing integration risk before the deadline.

The exact model ID must be configurable because free OpenRouter providers may be rate-limited or temporarily unavailable. OpenRouter is a third-party hosted service, so the README and UI must warn users not to upload confidential data in free demo mode. PDFs are parsed locally; only selected rendered pages or extracted images and the bounded retrieved context are sent to the model.

### Supporting models

- **Embeddings:** `BAAI/bge-small-en-v1.5`, local, MIT-licensed, 33.4M parameters. It is fast enough for a laptop demo and avoids embedding API cost.
- **Quality upgrade:** `BAAI/bge-m3` for multilingual or long-context retrieval, but it is heavier and not required for the deadline.
- **Hosted fallback:** `gemini-3.5-flash` through `langchain-google-genai` if the OpenRouter free provider is unavailable.
- **Local emergency fallback:** a small Gemma 4 E2B/E4B quantization may be tested, but it is not the submission path. A 31B model cannot run usefully on 8 GB system RAM and a GTX 1650 with 4 GB VRAM.
- **Web search:** Tavily free developer credits as the primary provider; a DuckDuckGo-based adapter can be a no-key fallback for the demo.

The model/provider must be configured through environment variables and hidden behind interfaces. Business logic must never import a provider-specific SDK directly.

## 10. Non-functional requirements

### Performance

- API health endpoint: p95 under 200 ms locally.
- Initial upload response: under 1 second, excluding file transfer.
- Text-only ingestion: target under 30 seconds for a 20-page native PDF.
- First streamed answer token: target under 5 seconds for local-only mode and under 10 seconds for hybrid mode, subject to free-tier provider latency.
- UI remains responsive during ingestion and generation.

### Reliability

- Idempotent ingestion and artifact version creation.
- Timeouts and bounded retries for OCR, LLM, and web calls.
- A failure in one file does not fail the whole batch.
- Graceful rate-limit response with retry guidance.
- Startup readiness detects missing API keys, OCR executable, data-directory permissions, and Chroma connectivity.

### Security and privacy

- CORS allowlist, request/body limits, MIME sniffing, sanitized filenames, and path containment checks.
- No secrets in source control; `.env.example` contains names only.
- Block executable/archive uploads in the MVP.
- Escape rendered Markdown/HTML and disallow arbitrary HTML from the model.
- Web fetcher blocks localhost, private networks, redirects to private addresses, and oversized responses.
- Logs redact keys, authorization headers, and uploaded content.
- Generated files are served only through validated artifact IDs.
- Source text is isolated from instructions to reduce prompt-injection risk.

### Maintainability and observability

- Typed Pydantic request, response, graph-state, citation, evidence, and artifact models.
- Structured JSON logs with request, conversation, document, job, and run IDs.
- Provider interfaces for chat model, embeddings, web search, OCR, vector store, and artifact writers.
- Prompts and graph version identifiers are recorded on every run.
- Ruff, mypy (pragmatic strictness), pytest, and frontend linting run in CI.

## 11. Evaluation and acceptance

### Evaluation dataset

Commit a small, redistributable dataset:

- one native-text PDF with headings and tables;
- one scanned two-page PDF;
- one DOCX with an embedded chart/image;
- one CSV or XLSX with numeric facts;
- two standalone images;
- `questions.jsonl` with at least 25 questions, expected source IDs, answer notes, modality, and whether web search is required.

No custom model training is required. To satisfy "model files," include `models/manifest.json` with model IDs, revisions, licenses, download instructions, expected checksums when practical, and hardware notes. Do not commit multi-gigabyte weights to Git.

### Automated metrics

- Retrieval Recall@5 against expected source chunks.
- Citation precision: emitted citations that resolve to supplied evidence.
- Answer groundedness, scored with a deterministic rubric or optional LLM judge.
- OCR character/word accuracy on a small labeled sample.
- Artifact validity: file opens, correct MIME type, expected sections/schema, citations present.
- Latency by ingestion and query stage.

### MVP acceptance checklist

- [ ] All required sample types upload and reach `ready`.
- [ ] Scanned text is searchable.
- [ ] An embedded image contributes evidence to an answer.
- [ ] CSV/XLSX facts retain row/sheet traceability.
- [ ] Local, web, hybrid, and auto query modes work.
- [ ] Every citation opens valid evidence.
- [ ] No-evidence query refuses to fabricate an answer.
- [ ] DOCX, PDF, and Markdown generation works.
- [ ] Follow-up refinement creates a second downloadable version.
- [ ] Restart preserves collections, documents, conversations, Chroma vectors, and artifacts.
- [ ] Backend and frontend test suites pass.
- [ ] Fresh-clone setup follows the README without undocumented steps.

## 12. Deliverables traceability

| Assignment deliverable | Required repository evidence |
|---|---|
| Fully functional codebase | `backend/`, `frontend/`, tests, sample configuration, demo script |
| Dataset(s) | `data/samples/`, licenses/source notes, `data/eval/questions.jsonl` |
| Trained model file(s) | `models/manifest.json`; local embedding cache/download instructions; explanation that no fine-tuning is necessary |
| Complete documentation | `docs/` architecture, API, evaluation, security, decisions, and this specification |
| README setup and usage | Root `README.md` with one-command paths and demo flow |
| `requirements.txt` | Root dependency manifest plus locked environment export for reproducibility |
| GitHub demonstration | Public repository, screenshots or short GIF, architecture diagram, test badge, and optional hosted frontend/API |

## 13. Research basis

- Google Gemini API pricing: https://ai.google.dev/gemini-api/docs/pricing
- Google Gemma 4 model card: https://ai.google.dev/gemma/docs/core/model_card_4
- OpenRouter Gemma 4 31B: https://openrouter.ai/google/gemma-4-31b-it
- OpenRouter free variant: https://openrouter.ai/docs/guides/routing/model-variants/free
- Gemini document understanding: https://ai.google.dev/gemini-api/docs/document-processing
- Gemini image understanding: https://ai.google.dev/gemini-api/docs/image-understanding
- LangChain Google integration: https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai
- LangGraph agentic RAG: https://docs.langchain.com/oss/python/langgraph/agentic-rag
- Chroma clients and persistence: https://docs.trychroma.com/reference/python/client
- Chroma architecture: https://docs.trychroma.com/docs/overview/architecture
- PyMuPDF OCR guidance: https://pymupdf.readthedocs.io/en/latest/recipes-ocr.html
- BGE small model card: https://huggingface.co/BAAI/bge-small-en-v1.5
- BGE-M3 model card: https://huggingface.co/BAAI/bge-m3
- Qwen3-VL model card: https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct
- Ollama Qwen3-VL package: https://ollama.com/library/qwen3-vl
- Tavily credits: https://docs.tavily.com/guides/api-credits
