# Commands and setup

Everyday commands for Heracles. Run all commands from the repository root on Windows/PowerShell. For a live camera and live Kimi demo, follow `docs/DEMO_RUNBOOK.md` instead.

## Python runner

There is no `python` on `PATH`. Use the venv:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

If the venv is unusable in an isolated account (it can point at a missing `ramra` Python), use the repo-local fallback. Note the executable is inside the `python` folder; `.tools\python.exe` does not exist:

```powershell
.\.tools\python\python.exe -m pytest -q
```

To activate the venv instead:

```powershell
.\.venv\Scripts\Activate.ps1
```

If activation is blocked, run this once per shell: `Set-ExecutionPolicy -Scope Process Bypass`.

## First-time setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env          # edit .env; never commit it
```

MediaPipe 1.x needs a local model bundle. MediaPipe 0.10.x does not; the code detects the API at runtime:

```powershell
New-Item -ItemType Directory -Force -Path models | Out-Null
Invoke-WebRequest -Uri "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task" -OutFile models\pose_landmarker_lite.task
```

Then set `REPCOACH_POSE_MODEL_PATH=models\pose_landmarker_lite.task` in `.env`. The `models/` directory is gitignored, and the model is already present locally in this checkout, so do not re-download it unless starting from a clean clone.

## Verification

Pytest is the only verification. There is no CI, lint, typecheck, or lockfile. `pyproject.toml` already sets `addopts = -q`.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Focused tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_reps.py -q
.\.venv\Scripts\python.exe -m pytest tests/test_reps.py::test_full_squat_counts_exactly_one_rep -q
```

The headless end-to-end gate needs no key and no camera and should print `PASS: status=ok reps=1 llm_calls=1`:

```powershell
python scripts/smoke_session.py --synthetic --frames 30 --headless
```

Run this before every commit.

## Smoke scripts

With the venv activated:

```powershell
python scripts/smoke_camera.py                         # live camera; exits cleanly if none
python scripts/smoke_pose.py                            # MediaPipe on camera
python scripts/smoke_pose.py --source clip.mp4          # video-file mode
python scripts/smoke_pose.py --synthetic --frames 5     # no person or camera needed
python scripts/smoke_llm_latency.py                     # mock mode, about 10 streams
python scripts/smoke_llm_latency.py --n 20              # more samples
python scripts/smoke_tts.py --speaker null              # silent speaker
python scripts/smoke_session.py --synthetic --frames 30 --headless
python scripts/summarize_logs.py                        # readable summary of logs/*.jsonl
python scripts/preflight.py                             # readiness checks; camera FAIL expected headless
python scripts/ui_demo.py --bench                       # HUD render benchmark (SIMULATED)
```

`smoke_llm_latency.py` appends redacted JSONL to `logs/`; use `--no-log` to disable. To measure the real endpoint, set `REPCOACH_LLM_MODE=live` and a key in `.env`. Call it with `--pause` and only when asked, since the trial model is heavily rate-limited. Use `REPCOACH_SPEAKER=null` while measuring so audio does not pollute the numbers.

## Running the app

```powershell
python main.py --source clip.mp4 --frames 300 --display   # windowed on a clip
python main.py --list-exercises                            # registry and validation status
```

Headless is the default; `--display` opens an OpenCV window. `--source ''` or `camera` selects the webcam. `--synthetic` bypasses MediaPipe with a geometric fixture and cannot be combined with `--source`. Other flags: `--exercise`, `--mock`, `--llm`, `--no-hud`, `--speaker`, `--realtime`, `--log-dir`, `--record-state`, `--demo`, and `--record-take`.

## Config and secrets

All settings come from `REPCOACH_*` environment variables, optionally loaded from `.env`. The complete variable list with defaults is in `.env.example`; anything printed from code should go through `Settings.safe_dict()`, which omits the API key. Never commit `.env`, paste a key into a doc, or log raw environment. A live run with any non-Kimi model id is refused; mock mode is exempt.

## Control server

The FastAPI server binds `127.0.0.1` and allows one session at a time. Auth uses `REPCOACH_SERVER_TOKEN`; set it in both the server and gateway shells. The chat skill lives at `openclaw/skills/repcoach/SKILL.md`; the installed copy under `~/.openclaw/` is the source of truth. For startup commands and the full demo flow, see `docs/DEMO_RUNBOOK.md`. Integration notes and reproduction steps are in `docs/OPENCLAW_INTEGRATION.md` and `docs/OPENCLAW_EVIDENCE.md`.
