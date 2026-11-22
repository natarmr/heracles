# RepCoach — Handoff to OpenClaw

First file to read for a fresh agent. Everything below was verified against the
repo on 2026-11-21 (`git log`, `pytest`, file listing, source files).
`PLAN.md` is the scope document; `docs/DEVLOG.md` is the build story.

## Project in 5 lines

1. RepCoach is a real-time workout form coach: webcam/video → local MediaPipe pose → squat rep counting → per-rep features → an LLM cue spoken aloud in ≤10 words.
2. A HUD shows latency, time to first token (TTFT) and tokens/sec, because speed is the product: the cue must land **before the next rep** or it is useless.
3. Windows/Python 3.12 first; Raspberry Pi 5 later via four platform interfaces (`capture`, `pose`, `speak`, `llm`).
4. Current deliverable is a scaffold (milestones 0-4) with real math/logging/testing and stub entrypoints — not a working coaching loop.
5. Demo we are aiming for: point a webcam (or a squat video) at the app, watch reps count with TTFT/latency/tok/s updating live, and hear one short cue per rep.

## Current state

Milestones 0-4 done; 5 (live loop), 6 (FastAPI control server) and 7 (Pi port) **not started**.
Git timeline at time of writing (8 commits, clean tree; this handoff adds one more commit on top):

```
4ac6eaa docs: add AGENTS.md with verified commands and hard-won repo gotchas
791e1ed fix: harden redaction, support MediaPipe 1.x, and record measured latency in devlog
acd4596 feat: add runnable smoke scripts and synthetic angle/rep tests
82d38b2 feat: add platform-isolated module interfaces with tested angle/rep math
49f54b1 feat: add env config and redacted JSONL metrics with log summarizer
6fe3d73 docs: add requirements, env template and README with setup/smoke commands
5055b96 docs: add scoped plan and blog capture notes
042f4af chore: initialize RepCoach repo with gitignore and first devlog entry
```

Tests: `.\.venv\Scripts\python.exe -m pytest -q` → **22 passed** (9 angles + 5 metrics + 8 reps).
Verification re-run for this handoff: `......................  [100%]`.
No CI, lint, typecheck or lockfile exists; pytest + smoke scripts are the only verification.

## Environment

- Windows + PowerShell. Project path: `D:\Code\workoutgrader`.
- `python` is **not on PATH**. Use `py -3.12` or `.\.venv\Scripts\python.exe`. The venv already exists with all deps installed.
- Setup from scratch: `py -3.12 -m venv .venv`; `.\.venv\Scripts\Activate.ps1`; `python -m pip install -r requirements.txt`; `python -m pip install -e .`; `Copy-Item .env.example .env`.
- If activation is blocked once: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.
- `.env` does **not** exist yet. Keys (names only — never print their values):
  `REPCOACH_LLM_MODE`, `REPCOACH_LLM_BASE_URL`, `REPCOACH_LLM_MODEL`, `REPCOACH_LLM_API_KEY`,
  `REPCOACH_LLM_TIMEOUT_S`, `REPCOACH_MAX_CUE_WORDS`, `REPCOACH_CAMERA_INDEX`,
  `REPCOACH_SOURCE`, `REPCOACH_TARGET_FPS`, `REPCOACH_POSE_MODEL`,
  `REPCOACH_POSE_MODEL_PATH`, `REPCOACH_MIN_DETECTION_CONFIDENCE`,
  `REPCOACH_SPEAKER`, `REPCOACH_TTS_RATE`, `REPCOACH_LOG_DIR`, `REPCOACH_HUD`.
- Mode switch: `REPCOACH_LLM_MODE=mock` (default; offline, no key, no network) vs any other value → live OpenAI-compatible streaming client. Live mode requires a key in `.env` only; never log or print it. `Settings.safe_dict()` omits it.
- MediaPipe 1.2.3 needs a local model bundle. Already downloaded at `models\pose_landmarker_lite.task` (5,777,746 bytes, gitignored). Set `REPCOACH_POSE_MODEL_PATH=models\pose_landmarker_lite.task` in `.env`. Without it, `smoke_pose.py` prints SKIP and exits 0. Do not re-download.
- Run scripts from the repo root — `logs/` is relative to cwd.

## Repo map

Root:
- `main.py` — **STUB**: parses flags, prints redacted config, exits. No coaching loop.
- `AGENTS.md` — working agreements for agents (read first in-repo).
- `PLAN.md` — scope, architecture diagram, milestones, risks, assumptions.
- `README.md` — setup, env table, smoke commands.
- `requirements.txt` — pinned ranges; `pyproject.toml` — package + `pytest addopts = -q`.
- `.env.example` — env template, no secrets. `.gitignore` — ignores `.env`, `.venv`, `logs/`, `models/`, video files.

`repcoach/`:
- `angles.py` — **REAL**: 2D/3D angle math, MediaPipe landmark indices, EMA smoother, rolling-window median.
- `reps.py` — **REAL**: squat state machine with hysteresis, min-dwell, depth/tempo/drift, `RepEvent`.
- `config.py` — **REAL**: env → frozen `Settings`; `safe_dict()` strips the key.
- `metrics.py` — **REAL**: redaction, percentile/stats, redacted JSONL `SessionLogger`, `summarize()`.
- `capture.py` — **REAL adapter/seam**: `Capture` ABC + `OpenCVCapture` (webcam/file) + `SyntheticCapture`.
- `pose.py` — **REAL adapter/seam**: `PoseEstimator` ABC + `MediaPipePose` (legacy/Tasks detection) + `NullPoseEstimator`.
- `llm.py` — **REAL minimal adapter/seam**: `LLMClient` ABC + deterministic `MockLLMClient` + `LiveLLMClient` (retry/warm-up TODO).
- `speak.py` — **REAL minimal adapter/seam**: `Speaker` ABC + `NullSpeaker` + `Pyttsx3Speaker` (threading TODO).
- `coach.py` — **PARTIAL**: `FeaturePack`, compact JSON prompt, 10-word guard implemented; cue-selection policy TODO.
- `ui.py` — **STUB**: minimal cv2 text HUD only; sparklines/TTFT colour threshold TODO.
- `server.py` — **STUB**: FastAPI app with `/start`, `/stop`, `/status`, `/summary` returning `not_implemented` (501-equivalent).
- `__init__.py` — package marker, version `0.0.1`.

`scripts/` (all runnable from repo root):
- `smoke_camera.py` — frame/FPS check; falls back to synthetic frames if no camera.
- `smoke_pose.py` — MediaPipe landmark/FPS check on camera, `--source` file, or `--synthetic`.
- `smoke_llm_latency.py` — ~10 streams; prints per-run + median/worst TTFT, total, tok/s; writes redacted JSONL.
- `smoke_tts.py` — exercises null and pyttsx3 speakers, times blocking `say()`.
- `summarize_logs.py` — reads newest (or `--all`) `logs/session-*.jsonl` into a readable summary.

`tests/`:
- `test_angles.py` — 9 tests: angle math, MediaPipe indices, smoothing, window median.
- `test_reps.py` — 8 tests: full squat, partial rep, jitter, hysteresis, drift, invalid, reset, validation. Uses `alpha=1.0` and a fake clock.
- `test_metrics.py` — 5 tests: redaction regression, stats, token estimate, JSONL round-trip.

`docs/`:
- `DEVLOG.md` — append-only ISO-timestamped decisions/problems/fixes/measurements.
- `BLOG_NOTES.md` — numbers, quotable moments, bugs, clip list, draft outline.
- `HANDOFF.md` — this file.

## Key decisions and why

- **Platform isolation**: `capture`/`pose`/`speak`/`llm` are ABCs with mock/null implementations in the same module. Why: develop offline on Windows with no camera and no key; Pi port swaps implementations without touching the loop.
- **MediaPipe Tasks API**: `requirements.txt` `mediapipe>=0.10.14` resolved to 1.2.3, which removed `mp.solutions`. `pose.py` detects legacy vs Tasks at runtime; Tasks needs `REPCOACH_POSE_MODEL_PATH`.
- **Redaction regex narrowed**: a bare `token` alternative matched our own `tokens`/`tokens_per_sec` keys and replaced measurements with `"[REDACTED]"`. Specific alternatives only; regression test in `test_metrics.py`.
- **10-word cue guard**: `Coach.clip_cue()` truncates hard to `REPCOACH_MAX_CUE_WORDS` (default 10). The constraint is a product requirement, not a prompt suggestion.
- **JSONL schema**: one line per rep (`session_id`, `rep_index`, `angles`, `depth`, `tempo_s`, `drift`, `valid`) and one per LLM call (`session_id`, `rep_index`, `prompt_chars`, `ttft_ms`, `total_ms`, `tokens`, `tokens_per_sec`, `cue`, `model`, `error`). Redaction runs before every write.
- **Stub boundary**: math, config, logging and smoke scripts were made real because tests and measurements depend on them; `main.py`/`server.py` stay stubs until explicitly authorised.

## Gotchas already hit

- `python` not on PATH → use `py -3.12` / venv python (DEVLOG 20:55Z).
- MediaPipe version drift: 1.x removed `mp.solutions`; also `from mediapipe.tasks.python import vision` (not `import mediapipe.tasks.python.vision`) (DEVLOG 21:06Z).
- Redaction bug ate metrics; corrupt logs must be deleted before re-summarizing (DEVLOG 21:00Z).
- Per-frame import cost: `import numpy` inside `SyntheticCapture.read()` made the first frame take 1709.97 ms; moved to `__init__` → 0.77 ms worst (DEVLOG 21:04Z).
- `Pyttsx3Speaker.say()` calls `runAndWait()`, which is blocking. **Flagged in code/TODO and PLAN risk, not empirically measured** — only the null speaker was benchmarked. Fix before wiring the live loop.
- For rate metrics, "worst" tok/s = **min**, not max. Token counts are `ceil(chars/4)` estimates, not tokenizer output.
- MediaPipe prints noisy XNNPACK/sparsity INFO/WARNING lines on first load; harmless.

## Measured numbers so far

**MOCK LLM latency** (offline mock client, `n=10`, Windows/Python 3.12, no key/network — DEVLOG 21:02Z):

| metric | median | worst | p95 |
|---|---:|---:|---:|
| TTFT | 30.50 ms | 58.20 ms | 53.66 ms |
| total latency | 88.62 ms | 140.23 ms | 138.38 ms |
| approx tok/s | 111.71 | 64.18 (min) | 119.91 |

**REAL pose inference on synthetic frames** (MediaPipe 1.2.3 Tasks API, `pose_landmarker_lite.task`, 5 gradient 640x480 frames, CPU): 30.8 FPS, mean 32.42 ms/frame, 0 detections (no person in frame). This is *not* a real-person detection rate.

**REAL camera capture** (camera 0, 10 frames, 640x480, nominal 30 FPS): median 31.7 FPS, mean 67.04 ms/frame, worst 426.50 ms (warm-up). Camera 0 did open; possibly a virtual camera. No video recorded.

**Benchmark artefact, fixed**: synthetic capture mean 86.34 ms → 0.40 ms after moving the numpy import out of the frame loop.

**REAL Kimi/Cerebras latency — measured 2026-11-22T15:57+05:30.** Key configured, model `moonshotai-kimi-k3.1-pro-trial` (confirmed via `/v1/models`). Two successful streams: TTFT **4371.9 ms** and **8875.9 ms**, total 4374.7 / 8884.5 ms, 2.74 / 1.0 tok/s. The other 14 attempts failed (mostly `429 RateLimitError`, one `APITimeoutError`). This is ~30-60x the mock baseline and fails the "cue before the next rep" budget. The mock table above is a control group, not a live result.

## Next steps in order

1. **Real latency measurement — DONE (2026-11-22T15:57+05:30).** Live endpoint measured; results above and in DEVLOG/BLOG_NOTES. Next decision is product-level: the trial Kimi model is too slow and rate-limited for a live demo, so either accept a different model or keep mock for the hackathon demo.
2. **Record a squat clip and run pose on it** (needs **you**: clip/camera). `python scripts/smoke_pose.py --source clip.mp4` — get real detection rate and joint angles.
3. **Tune thresholds** (no user needed): `down_deg`, `up_deg`, `min_dwell`, `alpha` in `RepCounter`; use `tests/test_reps.py` as regression.
4. **TTS threading** (no user needed): make `say()` non-blocking before the loop uses it.
5. **Milestone 5: wire `main.py` — DONE.** End-to-end loop, `SessionRunner`, synthetic smoke, CLI tests and headless verification are committed (`8395a86`, `f6d26aa`, `ae500b2`); suite is 45 passed.

## Working agreements

- Commit after each logical step with informative messages; the commit log is part of the deliverable.
- Append to `docs/DEVLOG.md` for every decision, bug (symptom/cause/fix), measurement (real numbers) and plan change. ISO timestamps, UTC.
- Update `docs/BLOG_NOTES.md` with quotable moments, numbers and clips worth capturing.
- Tests must pass before each commit: `.\.venv\Scripts\python.exe -m pytest -q`.
- Ask before changing scope or the four platform interfaces.
- Never print secrets or their values; never commit `.env`.
- Keep Pi 5 portability in mind: `capture`/`pose`/`speak`/`llm` stay behind interfaces.

## Open questions and risks to confirm

1. **Resolved:** the Cerebras endpoint works with the configured key; the real Kimi model ID is `moonshotai-kimi-k3.1-pro-trial` (not the old `kimi-instruct` guess). It responds but is slow and heavily rate-limited.
2. Who supplies the squat clip, and is recording a webcam session acceptable? No video is committed (`.gitignore` covers it).
3. Are the current thresholds (down 125°, up 160°, min-dwell 3, alpha 0.4, min-depth 45°) plausible for real footage? They were only exercised synthetically.
4. Should the FastAPI control server (milestone 6) be pulled forward for OpenClaw integration, or stay after the live loop?
5. Does the OpenClaw harness need any repo config (`opencode.json` equivalent) that opencode did not?
6. Are the devlog/blog cadence and the "ask before milestone 5" rule still binding under the new harness? They are written into `AGENTS.md` and `PLAN.md` and were honoured here.
7. Camera 0 may be a virtual device; confirm it is a real webcam before drawing conclusions from capture FPS.
