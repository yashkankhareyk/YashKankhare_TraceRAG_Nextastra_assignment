$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Create .venv and install requirements first. See README.md."
}
Set-Location $root
& $python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

