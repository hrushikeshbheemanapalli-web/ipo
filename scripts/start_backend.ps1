# Start FastAPI Backend (Windows 11 PowerShell)
$BackendDir = Join-Path $PSScriptRoot "..\backend"
Set-Location $BackendDir
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
