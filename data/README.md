# Sample and evaluation data

The committed submission dataset is defined in `manifest.json`. Its five synthetic files cover:

- unstructured Markdown;
- structured CSV;
- native-text PDF;
- scanned PDF without a text layer;
- standalone visual diagram.

Synthetic files listed in the manifest are released under CC0-1.0 and contain no confidential or personal information. Rebuild the binary samples with:

```powershell
.\.venv\Scripts\python.exe .\scripts\build_sample_dataset.py
```

`eval/questions.jsonl` maps questions to expected source files and modalities.

`samples/React Interview Q&A.pdf` is user-provided and intentionally excluded from the submission manifest. Add it to a public repository only if you own or have permission to redistribute it.
