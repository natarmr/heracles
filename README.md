# RepCoach

**Real-time workout form coach (hackathon scaffold).**

A webcam watches you exercise; MediaPipe estimates your pose locally; an angle
state machine counts reps and derives per-rep features; a fast LLM returns a
spoken coaching cue of **10 words or fewer**, ideally before your next rep.
A live HUD shows the numbers that matter for a real-time system: **latency**,
**time to first token (TTFT)**, and **tokens/sec**.

> Current status: **scaffold only**. Interfaces, stubs, tests and smoke scripts
> exist. The full coaching loop (`main.py`) is intentionally not implemented yet.
> See [PLAN.md](PLAN.md) for scope and milestones.

## Why this exists

The interesting constraint is the deadline, not the feature list. A cue that
arrives after the next rep has started is useless. That turns TTFT from a metric
into the product requirement, so the project measures it from day one.

## Layout

```
repcoach/
  config.py     # typed settings from env / .env (secrets never logged)
  capture.py    # Capture interface: webcam or video file (platform seam)
  pose.py       # PoseEstimator interface: MediaPipe (platform seam)
  angles.py     # joint-angle math from landmarks           [implemented]
  reps.py       # smoothed angle state machine, hysteresis   [implemented]
  coach.py      # feature pack -> cue request, word guard
  llm.py        # LLMClient interface: streaming or mock     (platform seam)
  speak.py      # Speaker interface: pyttsx3 or null         (platform seam)
  ui.py         # HUD rendering of latency / TTFT / tok/s
  server.py     # FastAPI start/stop/status/summary (later)
  metrics.py    # timing stats + redacted JSONL session logs [implemented]
main.py         # orchestration loop (stub — do not use yet)
scripts/
  smoke_camera.py       # verify frames arrive; report FPS
  smoke_pose.py         # verify MediaPipe landmarks / FPS
  smoke_llm_latency.py  # ~10 streams; TTFT / total / tok/s, median + worst
  smoke_tts.py          # verify speaker impls without blocking
  summarize_logs.py     # turn logs/*.jsonl into a readable summary
tests/          # synthetic angle + rep state machine tests
docs/
  DEVLOG.md     # timestamped build story (decisions, problems, fixes, numbers)
  BLOG_NOTES.md # numbers, quotes, clips, draft outline
PLAN.md         # must/should/could, architecture, milestones, risks, assumptions
```

The four **platform seams** — `capture`, `pose`, `speak`, `llm` — are small
interfaces so the Windows-first build can be ported to a Raspberry Pi 5 by
swapping implementations, not rewriting the loop.

## Setup (Windows / PowerShell)

Python 3.12 via the `py` launcher (this machine has no `python` on `PATH`):

```powershell
cd D:\Code\workoutgrader
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env   # then edit .env; never commit it
```

MediaPipe 1.x (what `pip` currently resolves) needs a local model bundle for the
pose smoke test. Download it once and point `.env` at it:

```powershell
New-Item -ItemType Directory -Force -Path models | Out-Null
Invoke-WebRequest -Uri "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task" -OutFile models\pose_landmarker_lite.task
# then set REPCOACH_POSE_MODEL_PATH=models\pose_landmarker_lite.task in .env
```

`models/` is gitignored. MediaPipe 0.10.x works without this step: the code
detects the installed API at runtime.

If PowerShell blocks the activation script for the first time:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

On Linux / Raspberry Pi (later): `python3 -m venv .venv && source .venv/bin/activate`.

## Configuration

Everything comes from environment variables, loaded from `.env` by
`repcoach.config`. Nothing secret is ever printed or written to logs.

| Variable | Default | Meaning |
|---|---|---|
| `REPCOACH_LLM_MODE` | `mock` | `mock` (offline, no key) or `live` |
| `REPCOACH_LLM_BASE_URL` | `https://api.cerebras.ai/v1` | OpenAI-compatible endpoint |
| `REPCOACH_LLM_MODEL` | `kimi-instruct` | model id |
| `REPCOACH_LLM_API_KEY` | empty | API key — **`.env` only** |
| `REPCOACH_LLM_TIMEOUT_S` | `5.0` | per-request timeout |
| `REPCOACH_MAX_CUE_WORDS` | `10` | hard word cap on the cue |
| `REPCOACH_CAMERA_INDEX` | `0` | webcam index |
| `REPCOACH_SOURCE` | empty | video file path; overrides camera |
| `REPCOACH_SPEAKER` | `null` | `null` or `pyttsx3` |
| `REPCOACH_LOG_DIR` | `logs` | JSONL output directory |

## Running the smoke tests

With the venv activated, from the repo root:

```powershell
python scripts/smoke_camera.py                 # live camera, prints FPS; exits cleanly if none
python scripts/smoke_pose.py                    # MediaPipe on camera or --source file
python scripts/smoke_pose.py --source clip.mp4  # video-file mode
python scripts/smoke_pose.py --synthetic --frames 5  # no person / no camera needed
python scripts/smoke_llm_latency.py             # mock mode, ~10 streams, median + worst
python scripts/smoke_llm_latency.py --n 20      # more samples
python scripts/smoke_tts.py                     # exercises null + pyttsx3 speakers
python scripts/summarize_logs.py                # summarize most recent logs/*.jsonl
```

`smoke_llm_latency.py` works offline in `mock` mode; set `REPCOACH_LLM_MODE=live`
and a key in `.env` to measure the real endpoint. It prints **TTFT, total time
and approximate tokens/sec** for every run plus median and worst.

`REPCOACH_SPEAKER=null` is recommended while measuring latency so audio doesn't
pollute the numbers.

## Tests

```powershell
python -m pytest -q
```

Tests cover knee-angle math and the rep state machine using synthetic angle
sequences (full squat, partial rep, noisy/hysteresis case) — no camera needed.

## Logging

At runtime the app appends JSONL to `logs/`:

- one line per rep: `session_id`, `rep_index`, angles, depth, tempo, drift
- one line per LLM call: `session_id`, `rep_index`, prompt size, TTFT, total
  latency, tok/s, cue text

A redaction pass removes keys and value patterns that look like secrets before
anything is written. `scripts/summarize_logs.py` reads those files back.

## Architecture notes

See the text diagram and interface table in [PLAN.md](PLAN.md). The development
story — including decisions, dead ends and measured numbers — is in
[docs/DEVLOG.md](docs/DEVLOG.md).
