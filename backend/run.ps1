# TollVision backend helper (Windows PowerShell)
#   .\run.ps1          -> create venv if missing, install deps, start API on :8000 with reload
#   .\run.ps1 test     -> run the pytest suite
#   .\run.ps1 reset    -> delete the SQLite DB (re-seeded on next start)
param([string]$cmd = "start")
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
    .\.venv\Scripts\python -m pip install --upgrade pip
    .\.venv\Scripts\python -m pip install -r requirements.txt
}
switch ($cmd) {
    "test"  { .\.venv\Scripts\python -m pytest -q }
    "reset" { Remove-Item -ErrorAction SilentlyContinue tollvision.db, tollvision.db-wal, tollvision.db-shm; Write-Host "Database removed" }
    default { .\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload }
}
