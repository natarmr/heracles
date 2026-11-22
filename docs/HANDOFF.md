# RepCoach — Handoff to OpenClaw

First file to read for a fresh agent. Everything below was re-verified against
the repo on **2026-11-22** (`git log`, `pytest`, file listing, `.env` structure,
source files). `PLAN.md` is the scope document; `docs/DEVLOG.md` is the build
story; `docs/MILESTONE5.md` is the milestone-5 execution contract.

## Project in 5 lines

1. RepCoach is a real-time workout form coach: webcam/video → local MediaPipe pose → squat rep counting → per-rep features → an LLM cue spoken aloud in ≤10 words.
2. A HUD shows latency, time to first token (TTFT) and tokens/sec, because speed is the product: the cue must land **before the next rep** or it is useless.
3. Windows/Python 3.12 first; Raspberry Pi 5 later via four platform interfaces (`capture`, `pose`, `speak`, `llm`).
4. Milestones 0-5 are done: a working, tested end-to-end loop runs headless from `main.py`. The offline mock path is fast; the real Cerebras/Kimi path is **not** demo-ready on latency.
5. Demo still aimed at: point a webcam (or a squat video) at the app, watch reps count with TTFT/latency/tok/s updating live, and hear one short cue per rep. Real clip accuracy and audible TTS remain unverified.

## Current state

Milestones **0-5 complete**, 6 (FastAPI control server) and 7 (Pi port) not started.
Working tree is clean for tracked files; `IDENTITY.md`, `SOUL.md`, `USER.md` and
`memory/` are untracked harness artifacts — not part of this repo, do not commit.

Recent commit trail (newest first):

```
58fffe9 feat: measure live Cerebras Kimi latency and repair LLM config
ae500b2 test: verify milestone 5 and record runtime evidence
f6d26aa fix: avoid full shutdown timeout when no work was queued
8395a86 feat: run end-to-end coaching sessions from main
320408d docs: clarify working Python runners and record fresh milestone-5 verification
c92100d feat: keep coaching cues and speech off the frame loop
c83b546 feat: add testable rep session orchestration
acbf19c docs: define milestone 5 acceptance and runtime boundaries
2e11754 docs: hand off verified RepCoach state to OpenClaw harness
```

Tests: `.\.venv\Scripts\python.exe -m pytest -q` → **45 passed**
(9 angles + 5 metrics + 9 reps + 9 runtime + 7 session + 6 CLI).
Hard gate: `python scripts/smoke_session.py --synthetic --frames 30 --headless`
exits 0 with `PASS: ... reps=1 llm_calls=1`. No CI, lint, typecheck or lockfile;
pytest + smoke scripts are the only verification.

## Environment

- Windows + PowerShell. Project path: `D:\Code\workoutgrader`.
- `python` is **not on PATH**. Use `py -3.12` or `.\.venv\Scripts\python.exe`.
  Fallback if the venv belongs to a missing account: the gitignored repo-local
  embedded runner at **`.\.tools\python\python.exe`** — note `python\` is a
  folder; there is no `.tools\python.exe`. Both ran the full suite successfully.
- Setup from scratch: `py -3.12 -m venv .venv`; `.\.venv\Scripts\Activate.ps1`;
  `python -m pip install -r requirements.txt`; `python -m pip install -e .`;
  `Copy-Item .env.example .env`. Activation may need
  `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.
- **`.env` now exists** and is gitignored. Never print or commit its values.
  Configured: `REPCOACH_LLM_MODE=live`, model `moonshotai-kimi-k3.1-pro-trial`,
  key in `REPCOACH_LLM_API_KEY`, speaker `null`. `Settings.safe_dict()` omits the key.
  **Warning:** with mode `live`, running `main.py` without `--mock` hits the real
  paid endpoint (slow, rate-limited). `scripts/smoke_session.py` always passes
  `--mock`, so it stays offline regardless.
- `.env.txt` is a stray duplicate with the *old broken* config (key in the MODEL
  field, mode mock). It is gitignored but confusing — safe to delete when convenient.
- MediaPipe 1.2.3 needs a local model bundle, already downloaded at
  `models\pose_landmarker_lite.task` (gitignored; do not re-download). The model
  is available; **`.env` currently leaves `REPCOACH_POSE_MODEL_PATH` empty**, so
  real-pose work requires setting `REPCOACH_POSE_MODEL_PATH=models\pose_landmarker_lite.task`.
  Without it `smoke_pose.py` prints SKIP and exits 0.
- `REPCOACH_SOURCE` is empty; there is no squat clip in the repo. Run scripts
  from the repo root — `logs/` is relative to cwd.

## Repo map

Root:
- `main.py` — **REAL**: CLI + adapter construction, one session, honest exit status. `run(args, display_callback=None)`; headless by default, `--display` opens a local window.
- `AGENTS.md` — working agreements for agents (read first in-repo).
- `PLAN.md` — scope, architecture diagram, milestones, risks, assumptions.
- `README.md` — setup, env table, smoke commands.
- `requirements.txt`, `pyproject.toml` (package + `pytest addopts = -q`), `.env.example`, `.gitignore`.

`repcoach/`:
- `angles.py` — **REAL**: 2D/3D angle math, landmark indices, EMA smoother, rolling median.
- `reps.py` — **REAL**: squat state machine with hysteresis, min-dwell, depth/tempo/drift.
- `config.py` — **REAL**: env → frozen `Settings`; `safe_dict()` strips the key.
- `metrics.py` — **REAL**: redaction, stats, redacted JSONL `SessionLogger`, `summarize()`, `read_records()`, `log_event()`.
- `capture.py` — `Capture` ABC + `OpenCVCapture` + `SyntheticCapture` (finite or endless).
- `pose.py` — `PoseEstimator` ABC + `MediaPipePose` (legacy/Tasks auto-detect) + `NullPoseEstimator` + `SyntheticPose` (deterministic geometric squat, bypasses MediaPipe).
- `llm.py` — `LLMClient` ABC + deterministic `MockLLMClient` + `LiveLLMClient` + `create_client()`.
- `speak.py` — `Speaker` ABC + `NullSpeaker` + `Pyttsx3Speaker` + `create_speaker()`.
- `coach.py` — `FeaturePack`, compact JSON prompt, bounded history, 10-word hard clip.
- `session.py` — **REAL**: `RepSession` (frame → angles → rep → `CueRequest`), `CueResult`, `FrameResult`, source-relative timestamps.
- `runtime.py` — **REAL**: `CoachingPipeline`, two bounded single-slot daemon workers (generation, speech), supersession, cancellation, deadline-bounded shutdown.
- `runner.py` — **REAL**: `SessionRunner` owns frame loop, adapter lifecycle, HUD, logging and summary on every exit path.
- `ui.py` — minimal cv2 HUD; `server.py` — FastAPI stub (`/start`, `/stop`, `/status`, `/summary`); `__init__.py` — version `0.0.1`.

`scripts/` (run from repo root):
- `smoke_camera.py`, `smoke_pose.py`, `smoke_llm_latency.py`, `smoke_tts.py`, `summarize_logs.py`.
- `smoke_session.py` — **the milestone-5 headless gate**: `--synthetic --frames N --headless`, verifies lifecycle/rep/LLM records, cue length and no key leak.
- `smoke_llm_latency.py` now survives per-call errors, logs them, reports success/failure counts, has `--pause`.

`tests/`: `test_angles.py` (9), `test_metrics.py` (5), `test_reps.py` (9),
`test_runtime.py` (8 + 1 shutdown regression = 9), `test_session.py` (7),
`test_cli.py` (6: CLI validation, E2E logging, failure cleanup, smoke gate).

`docs/`: `DEVLOG.md` (append-only), `BLOG_NOTES.md`, `MILESTONE5.md`, `HANDOFF.md`.

## Key decisions and why

- **Platform isolation**: `capture`/`pose`/`speak`/`llm` are ABCs with mock/null implementations in the same module. Offline dev needs no camera or key; Pi port swaps implementations only.
- **Session vs runtime split**: `session.py` is synchronous and deterministic (testable without OpenCV/threads); `runtime.py` owns concurrency; `runner.py` owns the frame loop and lifecycle.
- **Asynchronous cues and speech**: one queued generation and one queued speech slot; newer reps supersede older queued work. Pose stays on the frame thread by design (milestone 5). Shutdown is deadline-bounded; daemon workers may be left to process exit.
- **MediaPipe Tasks API**: 1.x removed `mp.solutions`; runtime detection handles both. Tasks needs `REPCOACH_POSE_MODEL_PATH`.
- **Redaction regex narrowed**: a bare `token` alternative matched our own `tokens`/`tokens_per_sec` keys. Regression test in `test_metrics.py`.
- **10-word cue guard**: `Coach.clip_cue()` truncates hard; a prompt request is not enough.
- **JSONL schema**: rep line, LLM-call line (terminal: `generated`/`error`/`cancelled`), plus `session_start`, `session_end`, `speech` events. Redaction before every write. A complete cue generated just before shutdown is logged `cancelled` / `superseded_or_shutdown_before_delivery` by design.
- **Stub boundary**: server and Pi remain out of scope; math, config, logging, orchestration and smoke scripts are real because tests and measurements depend on them.

## Gotchas already hit

- `python` not on PATH → `py -3.12` / venv python / `.tools\python\python.exe`.
- MediaPipe 1.x removed `mp.solutions`; correct import is `from mediapipe.tasks.python import vision`.
- Redaction bug ate metrics; corrupt logs must be deleted before re-summarizing.
- `import numpy` in `SyntheticCapture.read()` cost 1709.97 ms on frame 1; moved to `__init__` → 0.77 ms worst.
- A clean shutdown used to wait the full 1 s timeout because `_generation_done`/`_speech_done` started unset; both now start set. Regression test present.
- Key was once pasted into `REPCOACH_LLM_MODEL` with mode still `mock`: nothing changed in the app. Fixed; verify mode **and** field, not just presence of a key.
- One live 429 used to abort the whole latency run and lose all statistics; the smoke script now records and continues.
- For rate metrics, "worst" tok/s = **min**, not max. Token counts are `ceil(chars/4)` estimates, not tokenizer output.
- MediaPipe prints noisy XNNPACK INFO/WARNING lines on first load; harmless.

## Measured numbers so far

**MOCK LLM latency** (offline, `n=10`, Windows/Python 3.12, no key/network — DEVLOG 21:02Z):
TTFT median 30.50 ms / worst 58.20 ms; total median 88.62 ms / worst 140.23 ms; tok/s median 111.71 / worst 64.18 (min).

**LIVE Kimi on Cerebras** (2026-11-22T15:57+05:30, model `moonshotai-kimi-k3.1-pro-trial`, 16 attempts):
2 successes — TTFT **4371.9 ms** and **8875.9 ms**, total 4374.7 / 8884.5 ms, 2.74 / 1.0 tok/s; 14 failures (mostly `429 RateLimitError`, one `APITimeoutError`). ~30-60× the mock baseline; fails the product budget. Mock numbers must not be presented as live results.

**Pose inference on synthetic frames** (MediaPipe 1.2.3 Tasks, 5 gradient 640×480 frames, CPU): 30.8 FPS, mean 32.42 ms/frame, 0 detections — not a real-person rate.

**Camera capture** (camera 0, 10 frames, 640×480, nominal 30 FPS): median 31.7 FPS, mean 67.04 ms/frame, worst 426.50 ms (warm-up). Camera 0 may be virtual.

**Headless synthetic end-to-end** (30 frames, one rep): exit 0, `status=ok`, one cue, log summarizes with no warnings/leaks. Orchestration evidence only.

## Next steps / handoff decisions

1. **Decide the live-demo path** (needs you): live Kimi is too slow and rate-limited. Options: try the other models available to the key (`gpt-oss-120b`, `qwen-3.8-27b`), shorten the prompt, cache cues, or use mock for the hackathon demo and report live numbers honestly.
2. **Real squat clip** (needs you: clip/camera). Set `REPCOACH_POSE_MODEL_PATH`, then `python scripts/smoke_pose.py --source clip.mp4` and `python main.py --source clip.mp4 --frames N` — establish counting accuracy against ground truth.
3. **Real TTS audibility** (needs you: listening). Async speech worker is wired; the `null` speaker was used for all measurements. `smoke_tts.py --speaker pyttsx3` is the starting point.
4. **Threshold tuning** (no user needed): `down_deg`, `up_deg`, `min_dwell`, `alpha` in `RepCounter`; use `tests/test_reps.py` as regression.
5. **Milestone 6 (control server)** and **7 (Pi port)** are not started — do not begin without explicit go-ahead.

## Working agreements

- Commit after each logical step with informative messages; the commit log is part of the deliverable.
- Append to `docs/DEVLOG.md` for every decision, bug (symptom/cause/fix), measurement (real numbers) and plan change. ISO timestamps.
- Update `docs/BLOG_NOTES.md` with quotable moments, numbers and clips worth capturing.
- Tests must pass before each commit: `.\.venv\Scripts\python.exe -m pytest -q`.
- Ask before changing scope or the four platform interfaces; keep Pi 5 portability in mind.
- Never print secrets or their values; never commit `.env`. `Settings.safe_dict()` is the only printable config.

## Open questions and risks

1. Is the slow live path an account/trial-model limit or inherent? Only 2 successful samples; more data needed before choosing a model.
2. Who supplies a squat clip, and is recording a webcam session acceptable? No video is committed.
3. Are the current thresholds (down 125°, up 160°, min-dwell 3, alpha 0.4, min-depth 45°) plausible for real footage? Exercised synthetically only.
4. Should the FastAPI control server be pulled forward for OpenClaw integration, or stay after the live loop?
5. Does OpenClaw need any repo config (`opencode.json` equivalent)? The harness artifacts are untracked and outside this repo's history.
6. Camera 0 may be a virtual device; confirm a real webcam before drawing conclusions from capture FPS.
