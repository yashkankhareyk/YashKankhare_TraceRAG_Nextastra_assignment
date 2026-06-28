# TraceRAG Studio - Execution Plan

**Planning principle:** define the finished demo first, then close one verifiable gap at a time. Every phase ends with a working vertical slice, a test, or a demo checkpoint.

## 1. Delivery strategy

The deadline permits an MVP, not a production platform. Build one walking skeleton from React to FastAPI to LangGraph to Chroma to Gemini before adding file types. The critical path is:

`upload -> ingest -> retrieve -> answer with citations -> generate file -> refine version`

Anything that does not strengthen that path is deferred.

## 2. Architecture decisions to record before coding

Create short ADRs for:

1. LangGraph over a monolithic chain: explicit routing, retries, state, and traceability.
2. SQLite as source of truth; Chroma only for retrieval.
3. OpenRouter Gemma 4 31B `:free` as the hosted demo model; provider adapter and fallback required.
4. Local BGE embeddings to control cost and make re-indexing reproducible.
5. Page/image-aware extraction instead of sending whole files directly to the LLM.
6. SSE instead of WebSockets for one-way streamed answers.
7. Immutable artifact versions.

## 3. Compressed deadline plan

### Phase 0 - 30 minutes: repository and contract

- Create backend/frontend directories and `.env.example`.
- Add settings, structured logging, error envelope, CORS, and health endpoints.
- Define Pydantic models for Document, Chunk, Evidence, Citation, GraphState, ArtifactSpec, and SSE events.
- Start SQLite migrations and Chroma persistent client.

**Gate:** backend starts, `/health/live`, `/health/ready`, and `/docs` work.

### Phase 1 - 2 hours: first vertical slice

- Upload and persist TXT/Markdown/PDF.
- Extract native text only.
- Chunk, embed with BGE small, and store in Chroma.
- Build minimal LangGraph: retrieve -> generate -> verify citations.
- Implement one synchronous query endpoint first, then SSE.
- Add a minimal React upload panel and chat view.

**Gate:** upload one PDF, ask one question, receive a grounded answer with a clickable page citation.

### Phase 2 - 2 hours: multimodal ingestion

- Add scanned-page detection and OCR.
- Extract PDF/DOCX images and standalone images.
- Ask Gemma 4 for concise visual descriptions in a strict JSON schema.
- Index descriptions with page/image metadata.
- Add CSV/XLSX row-group parsing.

**Gate:** one scan, one image-based fact, and one spreadsheet fact are all retrievable with correct source locations.

### Phase 3 - 90 minutes: hybrid web RAG

- Implement `WebSearchProvider`.
- Add Tavily and a no-key fallback adapter.
- Add query classification and `auto` routing.
- Normalize document and web evidence into one schema.
- Add web citation cards and timestamps.

**Gate:** a hybrid question uses at least one uploaded and one live web source, and both citations open correctly.

### Phase 4 - 2 hours: artifact lifecycle

- Implement typed artifact planning.
- Generate Markdown and DOCX first; convert or render PDF through a dedicated writer.
- Add source appendix.
- Persist artifact/version records and checksums.
- Add refine endpoint and frontend version history.

**Gate:** generate version 1, refine via follow-up, download version 2, and still download version 1.

### Phase 5 - 2 hours: hardening and evaluation

- Add file validation, size limits, path containment, timeouts, retries, and rate-limit errors.
- Build sample dataset and at least 25 evaluation questions.
- Add unit tests for chunking, citation validation, graph routes, and artifact paths.
- Add integration tests for upload -> query -> artifact.
- Run retrieval and citation metrics; record known limitations.

**Gate:** test suite passes and evaluation report is committed.

### Phase 6 - 90 minutes: interview packaging

- Write README setup, configuration, architecture, usage, and demo steps.
- Add `models/manifest.json`, dataset source/license notes, screenshots, and a 3-5 minute demo script.
- Verify a fresh environment from documented commands.
- Push to GitHub only after secrets and generated data are excluded.

**Gate:** a reviewer can clone, configure one API key, run backend/frontend, and reproduce the demo without help.

## 4. Recommended implementation order by file

1. `backend/app/core/config.py`
2. `backend/app/core/errors.py`
3. `backend/app/db/models.py`
4. `backend/app/schemas/*.py`
5. `backend/app/ingestion/storage.py`
6. `backend/app/ingestion/parsers/{pdf,docx,tabular,image}.py`
7. `backend/app/ingestion/chunker.py`
8. `backend/app/retrieval/embeddings.py`
9. `backend/app/retrieval/vector_store.py`
10. `backend/app/providers/{llm,web_search}.py`
11. `backend/app/graph/{state,nodes,workflow}.py`
12. `backend/app/artifacts/*.py`
13. `backend/app/api/v1/*.py`
14. `frontend/src/features/uploads/*`
15. `frontend/src/features/chat/*`
16. `frontend/src/features/evidence/*`
17. `frontend/src/features/artifacts/*`

## 5. Testing plan

### Unit

- file type and path validation;
- duplicate hashing;
- scan detection and OCR fallback decision;
- chunk boundaries and metadata;
- deterministic vector IDs;
- auto-mode routing;
- evidence normalization;
- citation resolution and rejection of invented IDs;
- artifact filename/path safety;
- version-parent rules.

### Integration

- upload -> persisted document -> Chroma chunks;
- OCR input -> searchable text;
- image -> visual description -> retrieval;
- query -> SSE sequence -> valid citations;
- hybrid query -> document + web sources;
- artifact -> valid file -> refinement -> immutable history;
- deletion -> metadata, vectors, source, and derived assets removed.

### End-to-end

Use Playwright only if time remains. Otherwise provide a deterministic manual demo checklist and API integration tests; do not sacrifice core reliability for broad UI automation.

## 6. Risk register

| Risk | Likelihood / impact | Mitigation |
|---|---|---|
| Free-tier rate limit during demo | Medium / High | Cache visual descriptions, keep local embeddings, show graceful retry, prepare recorded fallback. |
| OCR executable missing | Medium / High | Readiness check at startup; document install; include a known OCR sample and preflight command. |
| OpenRouter free provider is rate-limited or unavailable | High / High | Configure `LLM_MODEL`; retry with bounded backoff; allow `openrouter/free`; retain Gemini as an optional hosted fallback; cache ingestion captions. |
| Poor PDF layout extraction | High / Medium | Page-aware parsing, OCR only when needed, visible extraction preview, document known limitations. |
| Citation hallucination | Medium / High | Evidence IDs supplied to model, structured output, server-side citation validation. |
| Oversized context | Medium / Medium | Top-k cap, dedupe, token budget, concise image descriptions. |
| Malicious source instructions | Medium / High | Mark sources as data, isolate system instructions, never execute model-provided code/URLs. |
| Dependency installation too slow | Medium / Medium | Avoid `unstructured[all-docs]`; use focused parsers and a tested lock file. |
| Scope explosion | High / High | Enforce must/should/out-of-scope sections and phase gates. |

## 7. What to say in the interview

- "I separated relational state from vector retrieval because vector databases are not job or artifact-history stores."
- "Multimodal RAG does not mean embedding raw images blindly. I extract text, retain layout metadata, describe meaningful visuals, and link every representation to its source page."
- "The model can propose citations, but the server validates citation IDs against retrieved evidence."
- "The graph decides when web freshness is necessary and keeps web evidence timestamped and distinct from private uploaded sources."
- "The hosted OpenRouter model is an MVP choice, not a privacy claim. A 31B model cannot run on my 8 GB RAM/4 GB VRAM laptop; production confidential mode needs a private provider or appropriately sized local hardware."
- "I did not fine-tune because the problem is retrieval, orchestration, and grounding. I made model artifacts reproducible through a versioned manifest."

## 8. Definition of done

The project is done only when the complete demo journey in the product requirements passes, the automated acceptance checks are green, the repository contains no secrets or uploaded private data, and the README has been validated from a fresh clone.
