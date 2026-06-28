# Sample and evaluation data

The committed submission dataset is defined in `manifest.json`. It covers:

- unstructured Markdown;
- native-text PDF;
- scanned or mixed PDF;
- standalone visual diagrams;
- structured JSONL evaluation records.

Files marked `synthetic: true` are released under CC0-1.0. Files marked
`redistribution_status: user_must_confirm` were supplied by the user and should
be committed publicly only when their redistribution rights are confirmed.

Rebuild the project-generated visual samples with:

```powershell
.\.venv\Scripts\python.exe .\scripts\build_sample_dataset.py
```

`eval/questions.jsonl` maps questions to expected source files and modalities.

`samples/React Interview Q&A.pdf` is user-provided and intentionally excluded from the submission manifest. Add it to a public repository only if you own or have permission to redistribute it.
