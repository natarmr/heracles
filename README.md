# Heracles — the cue has to land before the next rep

**Real-time workout form coach (local alerts 0-frame; AI coach Kimi ~4.4 s, n=1, on 2026-11-22 when available — not real-time under rate limits).** Webcam → local MediaPipe pose → rep counting → per-rep features → a spoken cue of **10 words or fewer** from Kimi/Cerebras, ideally before your next rep starts (mock/local meets budget; live Kimi 1.4–9 s, see Latency). The HUD shows latency and TTFT because speed *is* the feature.

> ![demo placeholder](site/demo.gif)  
> *Add `site/demo.mp4` (or `site/demo.gif` for the README) — a real squat set with the HUD overlay. Autoplaying muted loop on the project page at `site/index.html`. No stock footage.*

**Status:** Milestones 0–10 complete; v1.0 laptop build. Headless and windowed coaching loop runs on Windows/Python 3.12 with mock or live LLM. Tests pass (`python -m pytest -q`). Site is at `site/index.html` (single file, no build). See `docs/DEVLOG.md` for the current story (`docs/HANDOFF.md` is an older milestone snapshot).

**Links:** [Project page](site/index.html) · [Plan](PLAN.md) · [Devlog](docs/DEVLOG.md) · [Blog notes](docs/BLOG_NOTES.md) · [Handoff](docs/HANDOFF.md) · [Submission](docs/SUBMISSION.md) · [Go/No-Go](docs/GONOGO.md)

---

## Why this exists

A late cue is a useless cue. A squat rep is ~2 seconds; if the coaching sentence arrives after you’ve started the next descent, you can’t use it. That turns **time to first token (TTFT)** from a metric into the product requirement. Heracles measures it from day one and reports median *and* worst — the worst is the budget.

## How it works

```
Capture (OpenCV / file / synthetic)
  → PoseEstimator (MediaPipe Tasks · Null · Synthetic)
    → angles + RepCounter (EMA, hysteresis, min-dwell)
      → Coach (feature pack → prompt → 10-word guard)
        → LLMClient (Mock / Live Cerebras streaming) ─┐
          → Speaker (null / pyttsx3)  ◀────────────────┘  off-thread, single-slot, superseding
  ──► Metrics (TTFT / total / p95) + HUD + redacted JSONL (logs/*.jsonl)
```

Four **platform seams** — `capture`, `pose`, `speak`, `llm` — are narrow ABCs with mock/null implementations in the same module, so offline runs need no hardware or secrets. Only Windows has been tested (a Raspberry Pi port was not completed). Pose stays on the frame thread; LLM generation and speech run on two bounded daemon workers. One rep → at most one cue, one rep log, one terminal LLM record. See [PLAN.md](PLAN.md) for the full diagram and interface table.

## Quick start

### Windows / PowerShell (primary)

`py` launcher — this box has no `python` on `PATH`. The venv already has all deps; or use the repo-local fallback at `.\.tools\python\python.exe` (embedded 3.12.10, see [AGENTS.md](AGENTS.md)).

```powershell
cd workoutgrader   # your local clone path
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1          # may need: Set-ExecutionPolicy -Scope Process Bypass
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env            # then edit .env; never commit it
```

MediaPipe 1.x needs a local model bundle (MediaPipe 0.10.x does not — the code detects the API at runtime):

```powershell
New-Item -ItemType Directory -Force -Path models | Out-Null
Invoke-WebRequest -Uri "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task" -OutFile models\pose_landmarker_lite.task
# then set REPCOACH_POSE_MODEL_PATH=models\pose_landmarker_lite.task in .env
```

`models/` is gitignored.

Mock headless gate (no key, no camera — this is the CI gate):

```powershell
python scripts/smoke_session.py --synthetic --frames 30 --headless
# → PASS: status=ok reps=1 llm_calls=1

python scripts/summarize_logs.py       # readable summary of logs/*.jsonl
python main.py --source clip.mp4 --frames 300 --display   # windowed on a clip
python main.py --list-exercises                            # registry + validation status
```

`--source ''` (or `camera`) selects the webcam; `--synthetic` bypasses MediaPipe with a geometric fixture and must not be combined with `--source`. Headless is the default; `--display` opens a window.

## Configuration

Everything comes from environment variables via `.env` (`repcoach.config`). Never commit `.env`; `Settings.safe_dict()` is the only printable config and it omits the key. Secrets are redacted before any log write.

| Variable | Default | Meaning |
|---|---|---|
| `REPCOACH_LLM_MODE` | `mock` | `mock` (offline, no key) or `live` |
| `REPCOACH_LLM_BASE_URL` | `https://api.cerebras.ai/v1` | OpenAI-compatible endpoint |
| `REPCOACH_LLM_MODEL` | `moonshotai-kimi-k3.1-pro-trial` | model id (verified 2026-11-22 via `GET /v1/models`) |
| `REPCOACH_LLM_API_KEY` | empty | API key — **`.env` only, never logged** |
| `REPCOACH_LLM_TIMEOUT_S` | `5.0` | per-request timeout |
| `REPCOACH_MAX_CUE_WORDS` | `10` | hard word cap on the cue |
| `REPCOACH_CAMERA_INDEX` | `0` | webcam index |
| `REPCOACH_SOURCE` | empty | video file path; overrides camera (same as `--source`) |
| `REPCOACH_SPEAKER` | `null` | `null` or `pyttsx3` |
| `REPCOACH_LOG_DIR` | `logs` | JSONL output directory |
| `REPCOACH_POSE_MODEL_PATH` | empty | path to `pose_landmarker_lite.task` (required for MediaPipe 1.x) |
| `REPCOACH_SERVER_TOKEN` | empty | optional auth token for the localhost control server |

A live run with any non-Kimi `REPCOACH_LLM_MODEL` is refused (Kimi-only compliance; mock mode exempt). The full variable list is in `.env.example`.

## Latency — honest numbers

From `site/data/latency.json` (the project page renders this JSON live; “pending” if absent). We report TTFT and total latency — tok/s is not meaningful for ~11–13-token cues, where the total is dominated by the first token.

| Path | Result |
|---|---|
| **Mock LLM** (2026-11-21, offline, n=10) | median TTFT **30.5 ms** / total **88.6 ms**; worst TTFT **58.2 ms** / total **140.2 ms** |
| **Live Kimi via Cerebras** (`moonshotai-kimi-k3.1-pro-trial`, 2026-11-22, 16 attempts, 2 successes) | TTFT **4.37 s & 8.88 s**, total **4.37 s & 8.88 s** · **14 failures** (13× 429, 1× timeout) — not demo-ready |
| **Live Kimi probe** (2026-11-22T23:10Z, `max_tokens 128`, `reasoning low`, n=1) | TTFT **4.43 s** / total **4.47 s** — still ~30–60× mock, after heavy 429s |
| **Live Kimi, real clip** (`takes/take_2.mp4`, 2026-11-22, n=1 each) | cues at **1.42 s** and **3.26 s**, zero local alerts |

Full provenance (dates, machines, failure counts) is in `site/data/latency.json` and `docs/DEVLOG.md`. Do not present mock numbers as live performance, or an n=1 probe as a median.

Open the page locally: `site/index.html` (double-click or `python -m http.server` in `site/`). The latency section fetches `site/data/latency.json` and shows “pending” until the file exists.

## Project page

`site/index.html` — single static file, no build step, self-contained. One typeface pair (Inter + JetBrains Mono), generous spacing, one accent, no stock imagery, responsive, accessible contrast, light/dark via `prefers-color-scheme` + toggle.

Sections: hero with tagline + autoplaying muted looped demo (placeholder until `site/demo.mp4` exists) · why speed matters (three lines) · architecture diagram (inline SVG, no image asset) · latency (from `site/data/latency.json`) · how-to-run · links. Scores on basic accessibility checks (skip link, focus states, color contrast, semantic headings, video fallback).

## Layout

```
repcoach/             # Python package (display name is "Heracles")
  config.py           # typed settings from env / .env (secrets never logged)
  capture.py          # Capture interface: webcam or video file (platform seam)
  pose.py             # PoseEstimator interface: MediaPipe (platform seam)
  angles.py           # joint-angle math from landmarks
  reps.py             # smoothed angle state machine, hysteresis
  exercises.py        # exercise registry: squat VALIDATED; curl/push/press/plank EXPERIMENTAL
  contract.py         # HudState consumed by the HUD
  coach.py            # feature pack → cue request, word guard (≤10), local fault alerts
  llm.py              # LLMClient interface: streaming/mock, Kimi-only guard, retry-once
  speak.py            # Speaker interface: pyttsx3 or null (platform seam)
  session.py          # RepSession — synchronous, deterministic per-frame state machine
  runtime.py          # CoachingPipeline — two single-slot daemon workers, supersession
  runner.py           # SessionRunner — frame loop, lifecycle, HUD, logging
  ui.py, ui_theme.py  # HUD rendering of latency / TTFT, mode badge, fault alerts
  server.py           # FastAPI control server (127.0.0.1, REPCOACH_SERVER_TOKEN, one session)
  metrics.py          # timing stats + redacted JSONL session logs
main.py               # orchestration loop (headless by default; --display for window)
site/
  index.html          # project page (self-contained, no build)
  data/latency.json   # real measured numbers; page shows "pending" if absent
  demo.mp4            # add a squat clip here — autoplay muted loop in hero
openclaw/skills/repcoach/SKILL.md   # repo copy of the chat skill (installed copy is source of truth)
scripts/
  smoke_camera.py       # verify frames arrive; report FPS
  smoke_pose.py         # verify MediaPipe landmarks / FPS
  smoke_llm_latency.py  # ~10 streams; TTFT / total, median + worst
  smoke_tts.py          # verify speaker impls without blocking
  smoke_session.py      # synthetic headless end-to-end gate
  summarize_logs.py     # turn logs/*.jsonl into a readable summary
  preflight.py          # readiness checks (camera check fails headless by design)
  ui_demo.py            # HUD demo / render benchmark
  run_demo.ps1          # one-command demo launcher
tests/                  # pytest: angles · metrics · reps · runtime · session · CLI · server · video1 · Kimi guard · graceful retry · alerts · exercises
docs/
  DEVLOG.md     # timestamped build story (decisions, problems, fixes, numbers)
  BLOG_NOTES.md # numbers, quotes, clips, draft outline
  HANDOFF.md    # older milestone snapshot (not current)
  SUBMISSION.md # pitch, description, setup, honest limitations
  TIMING.md     # per-rep timing budget and late-cue policy
  GONOGO.md     # submission readiness and caveats
PLAN.md         # must/should/could, architecture, milestones, risks, assumptions
```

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
python scripts/smoke_session.py --synthetic --frames 30 --headless  # hard gate
python scripts/summarize_logs.py                # summarize most recent logs/*.jsonl
python scripts/preflight.py                     # readiness checks (camera FAIL expected headless)
python scripts/ui_demo.py --bench               # HUD render benchmark (SIMULATED)
```

`smoke_llm_latency.py` works offline in `mock` mode; append redacted JSONL to `logs/` (use `--no-log` to disable). Set `REPCOACH_LLM_MODE=live` with a key in `.env` to measure the real endpoint — call it with `--pause` and only when asked, since the trial model is heavily rate-limited. `REPCOACH_SPEAKER=null` is recommended while measuring latency so audio doesn’t pollute the numbers.

## OpenClaw control (chat)

`openclaw/skills/repcoach/SKILL.md` (sanitized repo copy; the installed copy under `~/.openclaw/` is the source of truth) maps natural phrases to the localhost server via `system.run` curl:

- “start a squat set, strict form” → `POST http://127.0.0.1:8000/start {"exercise":"squat","strictness":"strict","source":"mock"}`
- “go easy on me” → `POST /start {"strictness":"easy"}`
- “stop” → `POST /stop`
- “how did that go?” → `GET /summary` (recap with `MOCK` label)

Auth: set `REPCOACH_SERVER_TOKEN` in your shell before the demo (e.g. PowerShell `$env:REPCOACH_SERVER_TOKEN="…"` or `export REPCOACH_SERVER_TOKEN=…`), never write the value into `SKILL.md` or the repo. Both the server and gateway shells need the variable. The server binds `127.0.0.1` only; see `docs/OPENCLAW_INTEGRATION.md` for the Gate 7 transcript and `docs/OPENCLAW_EVIDENCE.md` for reproduction steps.

## Tests

```powershell
python -m pytest -q
# → tests pass (count varies; run `pytest -q` to see breakdown)
```

Pytest is the only verification (no CI/lint/typecheck/lockfile). `pyproject.toml` sets `addopts = -q`.

## Logging

At runtime the app appends JSONL to `logs/`:

- one line per rep: `session_id`, `rep_index`, angles, depth, tempo, drift
- one line per LLM call: `session_id`, `rep_index`, prompt size, TTFT, total latency, cue text, error

A redaction pass removes keys and value patterns that look like secrets before anything is written. `scripts/summarize_logs.py` reads those files back. Never log raw env.

## Honest limitations

- **Form coach, not medical advice.** Heracles counts reps and nudges form; it does not diagnose, treat, or prevent injury. See a qualified professional for pain or medical concerns.
- **Live LLM latency is not demo-ready.** The real Kimi endpoint measured 4–9 s TTFT with heavy rate limiting on the trial model. Mock is the honest demo path until prompt/model work improves. Numbers are in `site/data/latency.json` — not hidden.
- **Real-person accuracy is still open.** Counting is exercised on synthetic angles; real clip accuracy, webcam robustness and audible TTS need a person in frame and ears in the room.
- **Thresholds single-clip tuned.** Lean 38°/4-frame/bottom-gated/18-hold and depth 45° were tuned on one side-view clip (`videos/video1.mp4` 681f, 3 vs 4 labeled); not validated across lifters or camera angles.
- **AI coach intermittently available.** Kimi `moonshotai-kimi-k3.1-pro-trial` was available only 2/16 + probe 1/1 on 2026-11-22 (13×429 + timeouts, `x-should-retry:false`, no `Retry-After`); local `FORWARD LEAN`/`SHALLOW` alerts are the reliable real-time layer (0-frame, 38° test).
- **Exercise support is evidence-scoped.** Squat is VALIDATED only for the supplied video1 scope (three completed reps, zero alerts; thresholds generalization remains open). Additional experimental exercises are listed explicitly by `GET /exercises` or `python main.py --list-exercises`; a synthetic test is not real-clip validation.

## Credits

MediaPipe (Google) for local pose · Cerebras + Moonshot Kimi for the LLM · pyttsx3 for speech · OpenCV for capture. Built for a 24-hour hackathon; Windows/Python 3.12 tested. No training or fine-tuning — just wiring fast infrastructure around a latency budget. See `NOTICE.md` for third-party license notes.

## Architecture notes

See the text diagram and interface table in [PLAN.md](PLAN.md). The development story — including decisions, dead ends and measured numbers — is in [docs/DEVLOG.md](docs/DEVLOG.md).
