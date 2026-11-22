Param(
  [switch]$Mock,
  [switch]$Demo,
  [switch]$Live,
  [string]$Source = "camera",
  [int]$Frames = 0,
  [string]$RecordTake = ""
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
Write-Host "== RepCoach run_demo.ps1 ==" -ForegroundColor Cyan
Write-Host "Preflight..." -ForegroundColor Yellow
& ".\.tools\python\python.exe" scripts/preflight.py
if ($LASTEXITCODE -ne 0) {
  Write-Host "Preflight has RED items -- fallback is --synthetic --llm mock" -ForegroundColor Red
  Write-Host "Continuing with requested mode anyway. Fix RED before recording." -ForegroundColor Yellow
}
$llm = "live"
if ($Mock) { $llm = "mock" }
elseif ($Live) { $llm = "live" }
if ($Demo -and ($llm -eq "live")) {
  $probePath = "logs/kimi_probe.jsonl"
  $freshMin = 30
  $hasRecentSuccess = $false
  $lastStatus = "missing"
  $lastAgo = "never"
  if (Test-Path $probePath) {
    try {
      $lines = Get-Content $probePath | Where-Object { $_.Trim() -ne "" } | Select-Object -Last 20
      $now = Get-Date
      foreach ($line in $lines) {
        try { $rec = $line | ConvertFrom-Json } catch { continue }
        if ($rec.status -eq "success" -and $rec.ts) {
          try {
            $ts = [DateTime]::Parse($rec.ts, $null, [System.Globalization.DateTimeStyles]::AssumeUniversal)
            $ageMin = ($now.ToUniversalTime() - $ts.ToUniversalTime()).TotalMinutes
            if ($ageMin -le $freshMin) { $hasRecentSuccess = $true; $lastStatus = "success"; $lastAgo = "{0:N1} min ago" -f $ageMin; break }
            else { $lastStatus = "success"; $lastAgo = "{0:N1} min ago (stale >${freshMin}m)" -f $ageMin }
          } catch { }
        } else {
          $lastStatus = $rec.status
          $lastAgo = $rec.ts
        }
      }
      $lastLine = $lines | Select-Object -Last 1
      if ($lastLine) { try { $lastRec = $lastLine | ConvertFrom-Json; $lastStatus = $lastRec.status; $lastAgo = $lastRec.ts } catch {} }
    } catch { }
  }
  if ($hasRecentSuccess) {
    Write-Host "Kimi probe: recent success within ${freshMin}m ($lastAgo) -- starting LIVE." -ForegroundColor Green
  } else {
    Write-Host "Kimi probe: NO recent success within ${freshMin}m (last: $lastStatus @ $lastAgo)." -ForegroundColor Yellow
    Write-Host "  Logs: $probePath" -ForegroundColor Yellow
    Write-Host "  AI coach may be DEGRADED or off. Continue with LIVE (DEGRADED pill will show) or switch to MOCK?" -ForegroundColor Yellow
    $ans = Read-Host "Record with AI coach DEGRADED/off? [y/N] (N = switch to --llm mock)"
    if ($ans -notmatch '^[Yy]') {
      Write-Host "Switching to MOCK for this recording (honest: mock as mock)." -ForegroundColor Cyan
      $llm = "mock"
    } else {
      Write-Host "Continuing LIVE with DEGRADED/off -- badge will show DEGRADED if calls fail." -ForegroundColor Yellow
    }
  }
}
$env:REPCOACH_LLM_MODE = $llm
if (-not $env:REPCOACH_POSE_MODEL_PATH) { $env:REPCOACH_POSE_MODEL_PATH = "models/pose_landmarker_lite.task" }
$demoFlag = if ($Demo) { " --demo" } else { "" }
$takeFlag = if ($RecordTake) { " --record-take $RecordTake" } else { "" }
Write-Host "Starting: --source $Source --llm $llm$demoFlag$takeFlag --record-state states.jsonl" -ForegroundColor Green
if ($Demo) { Write-Host "DEMO mode: clean HUD, 3-2-1 countdown, mode badge LIVE/MOCK/DEGRADED, LOCAL vs AI COACH labels. TTS not captured -- use OBS/Game Bar with system audio, record HUD window only." -ForegroundColor Cyan }
if ($RecordTake) { Write-Host "Recording take $RecordTake -> takes/take_${RecordTake}.mp4 + .states.jsonl + .alerts.jsonl (takes/ gitignored)" -ForegroundColor Cyan }
$args = @("main.py", "--source", $Source, "--llm", $llm, "--record-state", "states.jsonl")
if ($Demo) { $args += "--demo" }
if ($RecordTake) { $args += @("--record-take", "$RecordTake") }
if ($Frames -gt 0) { $args += @("--frames", "$Frames") }
Write-Host "Command: .\.tools\python\python.exe $args"
& ".\.tools\python\python.exe" @args
exit $LASTEXITCODE
