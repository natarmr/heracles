Param(
  [switch]$Mock,
  [string]$Source = "camera",
  [int]$Frames = 0
)
# One-command live demo launcher: preflight, then live (or mock) with --record-state
# Copy-pasteable on Windows / PowerShell. Env var names only, never values.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
Write-Host "== RepCoach run_demo.ps1 ==" -ForegroundColor Cyan
Write-Host "Preflight..." -ForegroundColor Yellow
& ".\.tools\python\python.exe" scripts/preflight.py
if ($LASTEXITCODE -ne 0) {
  Write-Host "Preflight has RED items — fallback is --synthetic --llm mock" -ForegroundColor Red
  Write-Host "Continuing with requested mode anyway. Fix RED before recording." -ForegroundColor Yellow
}
$llm = if ($Mock) { "mock" } else { "live" }
$env:REPCOACH_LLM_MODE = $llm
if (-not $env:REPCOACH_POSE_MODEL_PATH) { $env:REPCOACH_POSE_MODEL_PATH = "models/pose_landmarker_lite.task" }
Write-Host "Starting: --source $Source --llm $llm --record-state states.jsonl" -ForegroundColor Green
$args = @("main.py", "--source", $Source, "--llm", $llm, "--record-state", "states.jsonl")
if ($Frames -gt 0) { $args += @("--frames", "$Frames") }
Write-Host "Command: .\.tools\python\python.exe $args"
& ".\.tools\python\python.exe" @args
exit $LASTEXITCODE
