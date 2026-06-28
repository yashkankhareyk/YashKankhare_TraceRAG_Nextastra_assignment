# Deployment: Hugging Face Backend + Netlify Frontend

## 1. Hugging Face Docker Space

From the project root, replace `YOUR_HF_USERNAME`:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade huggingface_hub
.\.venv\Scripts\hf.exe auth login
.\.venv\Scripts\hf.exe repos create YOUR_HF_USERNAME/tracerag-backend --repo-type space --space-sdk docker --public --exist-ok
git remote add hf https://huggingface.co/spaces/YOUR_HF_USERNAME/tracerag-backend
git push hf main:main
.\.venv\Scripts\hf.exe spaces wait YOUR_HF_USERNAME/tracerag-backend --timeout 20m
```

If the `hf` remote already exists:

```powershell
git remote set-url hf https://huggingface.co/spaces/YOUR_HF_USERNAME/tracerag-backend
git push hf main:main
```

In the Space **Settings**, add:

### Secrets

- `OPENROUTER_API_KEY`
- `TAVILY_API_KEY` (optional)

### Variables

- `FRONTEND_ORIGINS=https://YOUR-NETLIFY-SITE.netlify.app`
- `LLM_MODEL=google/gemma-4-31b-it:free`
- `LLM_FALLBACK_MODEL=openrouter/free`

The backend URL will be:

```text
https://YOUR_HF_USERNAME-tracerag-backend.hf.space
```

Verify:

```powershell
Invoke-WebRequest https://YOUR_HF_USERNAME-tracerag-backend.hf.space/health/live
Invoke-WebRequest https://YOUR_HF_USERNAME-tracerag-backend.hf.space/health/ready
```

Free Space storage is ephemeral. Uploaded documents, SQLite records, Chroma
vectors, and generated files can disappear when the Space restarts.

## 2. Netlify frontend

Connect the GitHub repository in Netlify. `netlify.toml` supplies:

- base directory: `frontend`
- build command: `pnpm run build`
- publish directory: `frontend/dist`

Add this Netlify environment variable:

```text
VITE_API_BASE=https://YOUR_HF_USERNAME-tracerag-backend.hf.space/api/v1
```

Deploy, copy the final Netlify URL, then update the Hugging Face
`FRONTEND_ORIGINS` variable to that exact URL and restart the Space.

## 3. Production smoke test

1. Open the Netlify URL.
2. Upload a small Markdown file and a scanned PDF.
3. Confirm both reach `ready`.
4. Ask a local question and open its citation.
5. Ask a Hybrid question and verify a web citation.
6. Generate and download a DOCX.

