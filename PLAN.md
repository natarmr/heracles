# Heracles — Plan

> Scope and scaffold document for the 24-hour hackathon. This is a living plan;
> changes are logged in `docs/DEVLOG.md`.

## What this is

A real-time workout form coach. A webcam (or video file) feeds local MediaPipe
pose estimation. An angle state machine counts reps and derives per-rep features
(joint angles, depth, tempo, drift vs earlier reps). Those features go to a fast
LLM (Kimi via an OpenAI-compatible Cerebras endpoint) which returns a spoken
coaching cue of **≤10 words**, ideally before the next rep starts. A HUD shows
latency, time to first token and tokens/sec, because inference speed is the point.

## Scope

### Must (hackathon-critical)
- Webcam capture + `--source path.mp4` video-file input.
- MediaPipe pose locally, behind a `PoseEstimator` interface.
- Squat rep counting: angle state machine with smoothing + hysteresis.
- Per-rep features: angles, depth, tempo, drift vs earlier reps.
- LLM client against OpenAI-compatible streaming API, plus `mock` mode.
- ≤10-word cue constraint enforced client-side.
- HUD: latency, TTFT, tok/s.
- Spoken cue via a `Speaker` interface, with a silent/null speaker for dev.
- `.env` config (never committed, never logged), `.env.example` provided.
- Platform-specific code isolated: `capture`, `pose`, `speak`, `llm`.
- Structured JSONL session logs in `logs/`, secrets redacted.
- Runnable smoke scripts + synthetic tests for angle math and rep state machine.

### Should (if time allows)
- FastAPI control server (`start` / `stop` / `status` / `summary`) for OpenClaw.
- Drift calculation that actually compares a rep to a rolling baseline.
- `scripts/summarize_logs.py` with percentiles, not just means.
- On-screen rep timeline / sparkline of tempo.
- Graceful degradation when MediaPipe or a camera is unavailable.

### Could (stretch / post-hackathon)
- Other platform support (e.g. Raspberry Pi — capture, pose, speech and LLM client sit behind interfaces so other platforms could be supported; only Windows has been tested; a Raspberry Pi port wasn't completed).
- More exercises (push-ups, overhead press) as pluggable rep definitions.
- Local tiny-model fallback for cue generation when the API is unreachable.
- Recording of annotated clips for the blog post.
- Authenticated multi-user sessions in the FastAPI server.

### Explicitly out of scope for this hackathon
- Training or fine-tuning any model.
- Mobile app, cloud deployment, persistent storage beyond local JSONL.
- Medical / diagnostic claims. This is a form *coach*, not a physiotherapist.

## Architecture (text diagram)

```
                       ┌──────────────────────────────────────────────────┐
                       │                    main.py                       │
                       │              orchestration loop only             │
                       └───────┬──────────┬──────────┬──────────┬──────────┘
                               │          │          │          │
              ┌────────────────▼──┐  ┌────▼────┐ ┌───▼────┐ ┌────▼─────────┐
              │ capture.Capture    │  │ pose.   │ │ reps.  │ │ coach.Coach  │
              │ (camera | file,    │─▶│ PoseEsti│▶│RepCount│▶│ feature pack │
              │  platform-isolated)│  │ mator   │ │ er     │ │ + cue policy │
              └────────────────────┘  └────┬────┘ └───┬────┘ └──────┬───────┘
                                           │         │             │
                                    angles.py      │        ┌──────▼───────┐
                                    (angle math)   │        │ llm.LLMClient│
                                                   │        │ stream/mock  │
                                                   │        └──────┬───────┘
                                                   │               │
                                                   │        ┌──────▼───────┐
                                                   │        │ speak.Speaker│
                                                   │        │ (SAPI|null)  │
                                                   │        └──────────────┘
                                                   │
   ┌───────────────┐   ┌──────────────────┐   ┌────▼──────────┐   ┌─────────────┐
   │ config.py     │   │ metrics.py       │   │ ui.HUD        │   │ server.py   │
   │ env -> typed  │   │ TTFT/tok-s/p95   │◀──│ latency view  │   │ FastAPI     │
   │ settings      │   │ JSONL redaction  │   └───────────────┘   │ (later)     │
   └───────────────┘   └──────────────────┘                       └─────────────┘
                                  │
                          logs/*.jsonl  (one line/rep, one line/LLM call)
```

Data flow per frame: `Capture.read() -> frame`; `PoseEstimator.estimate(frame) ->
landmarks`; `angles.compute(landmarks) -> joint angles`; `RepCounter.update(angle)
-> rep event or None`; on rep event `Coach.build_prompt(features)`;
`LLMClient.stream(prompt) -> cue tokens`; `Speaker.say(cue)`; `Metrics.record(...)`
writes both the rep line and the LLM line; `HUD.render(...)` shows the numbers.

## Interfaces (the portability seam)

| Interface | Module | Windows impl | Other platforms |
|---|---|---|---|
| `Capture` | `capture.py` | OpenCV `VideoCapture` | Capture, pose, speech and the LLM client sit behind interfaces so other platforms could be supported; only Windows has been tested. |
| `PoseEstimator` | `pose.py` | MediaPipe Tasks Vision | same |
| `Speaker` | `speak.py` | `pyttsx3` (SAPI) | same |
| `LLMClient` | `llm.py` | streaming HTTP | same |

Each is a small `Protocol`/ABC with a docstring and a TODO for full wiring.
Mock/null implementations live in the same modules so offline dev never needs
hardware or secrets.

## Milestones

| # | Milestone | Done when |
|---|---|---|
| 0 | Repo + plan | `git log` shows the init commit; PLAN.md, DEVLOG.md, BLOG_NOTES.md exist and commit. |
| 1 | Config + logging skeleton | `.env.example` and `requirements.txt` exist; `metrics.py` writes redacted JSONL; `scripts/summarize_logs.py` turns a sample log into readable text. |
| 2 | Interfaces + stubs | All 11 `Heracles/*.py` modules import cleanly; every public symbol has a docstring and a TODO where implementation is pending. |
| 3 | Smoke scripts runnable | All four `smoke_*.py` run on Windows with no camera/key required for at least the mock paths; `smoke_llm_latency.py` prints median + worst TTFT, total time, tok/s over ~10 streams. |
| 4 | Angle + rep math tested | `py -3.12 -m pytest -q` passes synthetic knee-angle sequences including a full squat, partial rep, and hysteresis/noise case. |
| 5 | Live loop (IN PROGRESS) | `main.py --source ...` counts squats from a video and speaks/dumps a cue per rep with HUD numbers visible. Detailed execution contract: `docs/MILESTONE5.md`. |
| 6 | Control server (NOT STARTED) | FastAPI `/start`, `/stop`, `/status`, `/summary` drive a session and `/summary` returns the JSONL stats. |
| 7 | Pi port | **Not done (out of scope for submission)** — capture, pose, speech and LLM client sit behind interfaces so other platforms could be supported; only Windows has been tested; a Raspberry Pi port wasn't completed. |

Milestones 0–4 are complete. Milestone 5 was explicitly approved on 2026-11-22;
its implementation and verification follow `docs/MILESTONE5.md`.

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| MediaPipe API drift on Python 3.12 | Blocks pose entirely — **hit during scaffolding**: `mediapipe>=0.10.14` resolved to 1.2.3, which removed `mp.solutions` | Runtime API detection (legacy `solutions` vs Tasks `PoseLandmarker`); `REPCOACH_POSE_MODEL_PATH` for the `.task` bundle; `smoke_pose.py` isolates the check and SKIPs with guidance. Python 3.11 remains a fallback. |
| No webcam on this machine | Can't validate capture | `--source` video mode; `smoke_camera.py` reports cleanly when no device exists. |
| Cerebras/Kimi endpoint or model name differs from assumption | LLM calls 401/404 | All three values env-driven; mock mode works offline; log redacted error metadata only. |
| API TTFT too slow for "before next rep" | Core value prop fails | **Risk realised 2026-11-22:** live Kimi TTFT was 4.4–8.9 s on two successes; 14/16 calls failed with 429/timeouts. Mock baseline remains 30.5 ms. Mitigation now requires a product decision: different model, shorter prompt, cached cues, or mock-only demo. |
| `pyttsx3` blocking the loop on `say()` | Adds perceived latency | Call TTS on a worker thread; `null` speaker for measurement runs. |
| Secrets leaking into logs or DEVLOG | Security / blog embarrassment | Redaction helper in `metrics.py`; `.env` gitignored; no raw env dumps. |
| Over-counting reps from noisy angles | Wrong stats -> bad cues | Smoothing + hysteresis + min-dwell, exercised by synthetic tests. |
| Timebox: 24h | Scope creep | Must-list is small; server and Pi are explicitly later. |

## Assumptions made (no blocking questions asked)

1. **LLM transport**: OpenAI-compatible streaming chat completions at
   `REPCOACH_LLM_BASE_URL` (default `https://api.cerebras.ai/v1`), model
   `REPCOACH_LLM_MODEL`, key `REPCOACH_LLM_API_KEY`. Verified 2026-11-22:
   the real Kimi model ID is `moonshotai-kimi-k3.1-pro-trial`; the old
   `kimi-instruct` guess was wrong. Only `.env` changed — no code change.
2. **Prompt/cue contract**: we send a compact JSON feature pack and ask for one
   short imperative sentence; client truncates to 10 words as a hard guard.
3. **TTS**: `pyttsx3` on Windows (SAPI voices already installed); a `null`
   speaker exists for benchmarking so audio doesn't pollute latency numbers.
4. **Camera index 0** by default; no camera is a non-fatal condition.
5. **Squat signal**: knee angle (hip-knee-ankle) is primary; hip angle is
   secondary. "Bottom" is below a configurable angle threshold, with hysteresis
   so small jitters don't re-trigger a rep.
6. **Units**: angles in degrees, tempo in seconds per rep, depth in degrees of
   knee flexion at the bottom, drift as delta vs a rolling median of prior reps.
7. **Python**: 3.12 via the `py` launcher on Windows; code avoids 3.13-only
   syntax so 3.11 remains viable for MediaPipe wheel compatibility.
8. **Logging**: JSON Lines, one object per line; rep events and LLM calls are
   separate line types joined by `session_id` + `rep_index`.
9. **No full coaching loop this session** — stubs and small tested utilities only,
   per the brief.
