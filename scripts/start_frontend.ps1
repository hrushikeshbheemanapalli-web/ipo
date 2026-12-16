# Start React Vite Frontend (Windows 11 PowerShell)
$FrontendDir = Join-Path $PSScriptRoot "..\frontend"
Set-Location $FrontendDir
npm.cmd run dev
