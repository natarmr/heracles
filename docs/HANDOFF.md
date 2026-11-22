# Heracles — Handoff to OpenClaw

First file to read for a fresh agent. Re-verified **2026-11-22T22:16 IST** on `feat/m8` (`f01819d`, 97 tests) before Gate 8 diagnostics. `master` is at `7630cf1` (Gate7 merge); `feat/m8` is 1 ahead — do not merge to `master` until user confirms.

## Project in 5 lines
1. Webcam/video → local MediaPipe pose → rep counting → per-rep features → LLM cue ≤10 words, spoken. HUD shows TTFT/tok/s — speed is the feature.
2. Mock LLM is fast (TTFT ~30 ms); live Kimi via Cerebras is ~30-60× slower and heavily rate-limited (see TIMING.md) — honest demo uses mock.
3. Windows/Python 3.12 + `.\.tools\python\python.exe` (fallback when venv owner missing); only Windows has been tested; a Raspberry Pi port wasn't completed; capture, pose, speech and LLM client sit behind interfaces so other platforms could be supported.
4. Control server `Heracles/server.py` is real (localhost 127.0.0.1, `REPCOACH_SERVER_TOKEN` env, single session, 401/409, `POST /start|/stop`, `GET /status|/summary|/snapshot`), skill at `openclaw/skills/Heracles/SKILL.md`.
5. Demo goal: `main.py --source camera --llm mock|live --record-state states.jsonl` with HUD, preflight, and one-command launcher `scripts/run_demo.ps1`.

## Current state (feat/m8)
- **Milestones:** 0-5 done, **6 (TIMING `docs/TIMING.md` with 3 live windows) done**, `video1` real-clip regression `tests/test_video1.py` (3 counted vs 4 labeled, last rep incomplete at clip end, derived `tests/data/video1_knees.json`), **7 (OpenClaw `docs/OPENCLAW_INTEGRATION.md` research + server 7.1/7.2 + transcript 7.3) done**, **8 trimmed on feat/m8**: HUD `ui.py/ui_theme.py` (<5 ms avg, mode badge LIVE/MOCK/SIMULATED + DEGRADED) + **local fault alerts** `angles.py:torso_lean_deg`, `coach.py:local_faults`, `ui.py:_draw_alerts`, `runner.py:_publish_hud_state+alert logging` (0-frame forward lean 30°/shallow 45°, logged to `logs/*.jsonl` + `takes/take_*.alerts.jsonl`, shown even when Kimi DEGRADED), verified on `videos/video1.mp4` (681f, 22.7s, 99.5% pose, 3 reps, 313 lean alerts first at 121, clip `takes/review_clip.mp4` + `demo_hud_real.mp4` 1280x720 30fps), `scripts/preflight.py` (6 checks, ONE `models.list` 828 ms management — not inference — redacted), graceful Kimi `Heracles/llm.py` retry-once respects `Retry-After` capped 5s/backoff separate, `scripts/kimi_probe.py` slow watcher (max 3 calls), secrets scan clean, `docs/DEMO_RUNBOOK.md` + `scripts/run_demo.ps1`.
- **Tests:** `.\.tools\python\python.exe -m pytest -q` → **108 passed** (80 + 17 `test_llm_graceful.py` + 11 `test_kimi_guard.py`, all mock, no burst). `scripts/preflight.py` exit 1 headless (camera FAIL expected, fallback `--synthetic`).
- **Recent commits (feat/m8 HEAD):** hud-faults (this), `f01819d` HUD+preflight+graceful+scan, `80ff81e` Gate7 strictness/MOCK fixes, `3b0c44e` Gate7 transcript, `416c480` 7.1/7.2 server, `14e2075` video1 knees, `f8f92e8` TIMING 6.2; `master` at `7630cf1` merge.
- **Branch:** `feat/m8` ahead of `master`; `agent/review` merged, other `agent/*` not merged without telling user. Keep working on `feat/m8`.

## Environment
- `D:\Code\workoutgrader`, `REPCOACH_LLM_MODE=live` (`.env` live, `Settings.safe_dict()` hides key), model `moonshotai-kimi-k3.1-pro-trial`, token `REPCOACH_SERVER_TOKEN` (name only, set in **both** uvicorn and gateway shells or via `setx` — see DEMO_RUNBOOK; skill fails 401 with clear message if gateway lacks it), `REPCOACH_POSE_MODEL_PATH=models/pose_landmarker_lite.task` (5.8 MB, `models/` gitignored, `pose_model_path` empty in .env but set via env for real pose).
- Fallback runner `.\.tools\python\python.exe` (embedded 3.12.10, fastapi installed) — `python` not on PATH. `videos/video1.mp4` (11 MB, 681f, 22.7s, gitignored) + `tests/ground_truth/video1.json` (4 labeled, 3 completed).

## Repo map
- `Heracles/`: `contract.py` (HudState 33 Landmarks), `mock_feed.py` (LatestState thread-safe), `angles/reps/coach` (clip ≤10, cooldown 1.2s), `llm.py` (Mock + Live with `parse_retry_after`, redacted 429 headers/`x-should-retry:false`, no Retry-After from Kimi), `runtime.py` (single-slot supersede, backoff not in `generation_ms`), `runner.py` (publishes HudState + `states.jsonl`), `ui.py/ui_theme.py` (HUD), `server.py` (FastAPI), `compare.py` (SIMULATED demo), `metrics.py` (redact).
- `scripts/`: `smoke_*`, `summarize_logs.py`, `make_demo.py`, `ui_demo.py` (bench <5 ms), `preflight.py` (ONE `models.list` ~828 ms management, not inference), `run_demo.ps1`, `diag_models.py`/`diag2.py` (diagnostics, spaced 10s, not for project).
- `site/`: `index.html` + `data/latency.json` (mock 30.5 ms vs live 4371/8875 ms — TIMING.md labels live vs mock, no 5078ms inference).
- `openclaw/skills/Heracles/SKILL.md` (repo sanitized copy, installed at `~/.openclaw/...`), `docs/`: `TIMING.md` (per-rep budget, late-cue drop, clarifies `models.list` ~500 ms is management API not TTFT), `OPENCLAW_INTEGRATION.md` (research + Gate7 transcript direct TestClient 70 ms start/7 ms summary, not webchat), `DEMO_RUNBOOK.md`, `MILESTONE678.md` etc.

## Measured numbers (all real, labeled)
- Mock `n=10` TTFT 30.50/58.20 total 88.62/140.23 tok/s 111.71/64.18; mock demo `n=39` median TTFT 30.4 ms; headless 30f TTFT 30.22 total 97.04.
- Live Kimi `16 attempts` 2 success TTFT 4371.9/8875.9 total 4374.7/8884.5 (30-60× mock); diagnostics 2026-11-22T22:16: `gpt-oss-120b` 200 in 621 ms ("Hey there, friend"), `qwen-3.8-27b` 200 in 465 ms empty (reasoning truncated), `kimi` 429 in 341 ms, headers `retry-after: none`, `x-should-retry:false`, no `rate-limit`/`reset` — limit type not disclosed, cloudflare.
- Management API `models.list` ~828 ms (live, 3 models) — **not inference latency**, labeled as such in DEMO_RUNBOOK/DEVLOG/TIMING — do not mistake for TTFT.
- Pose synthetic 30.8 FPS 32.42 ms, camera median 31.7 FPS, HUD 3.34 ms avg (SIMULATED, 60f 1280x720, p95 6.27) with alerts <5ms; real video1 pose 25.86 FPS, 678/681 detection, 3 reps.
- Real-footage HUD 2026-11-22T23:15 IST: video1 681f 22.7s, lean min 0.0 max 37.1° (bottom 30-37°, standing 0-5°), 313 forward-lean alerts (threshold 30°) first at frame 121 ts 3993 ms, fault->alert 0 frames/0 ms (local), clip `takes/review_clip.mp4` 1280x720 30fps 681 frames.

## What's left (not done, needs you)
1. **Real camera live run (optional)** — with `REPCOACH_POSE_MODEL_PATH` set, good light side-on, verify rep counting live vs `video1` 3/4, HUD <5 ms live (video1 already verified: 678/681, 3 reps, HUD 3.34ms).
2. **Live Kimi cue quality on faults** — spaced single calls only when you ask (no burst); graceful retry + DEGRADED already handles 429. Local faults now show even when Kimi down (0-frame), so live quality is enhancement not blocker.
3. **Recording** — `takes/review_clip.mp4` (real-footage HUD, 22.7s, 681f, 313 lean alerts) + `demo_hud_real.mp4` copy are ready locally (gitignored); `scripts/ui_demo.py --mp4 demo_hud.mp4` and `make_demo.py` remain.
4. **Content** — blog/social drafts on `agent/blog`/`agent/social` not merged; will be merged only when you say.

## Working agreements
- Mock for all of 8 until you ask for live; single spaced calls ≥10s, never burst; never log values (names only, `redact` before write).
- Tests green before every commit; `feat/m8` only, no merge to `master` without your confirm.
- `docs/DEVLOG.md` has Gate 8 TODO for video1 3 vs 4 revisit at end.
