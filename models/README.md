# Model artifacts

This project does not fine-tune a foundation model. The assignment is a RAG system, so the reproducible model deliverable consists of:

1. `manifest.json` - model IDs, roles, licenses, and hosting mode.
2. `scripts/cache_models.py` - downloads and validates the local embedding checkpoint.
3. `.env.example` - selects the hosted multimodal model.

Cache the local embedding model:

```powershell
.\.venv\Scripts\python.exe .\scripts\cache_models.py
```

Do not commit cached weights or a 31B checkpoint to GitHub. The local embedding weights are downloaded into the standard FastEmbed/Hugging Face cache. Gemma 4 31B is invoked through OpenRouter and therefore has no local model file.

This is preferable to a fake “trained model” file: there was no task-specific training, and the exact runtime artifacts remain reproducible from pinned model IDs.

