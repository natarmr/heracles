# The cue has to land before the next rep

*Building RepCoach — the fastest, most honest squat coach I could measure*

**TL;DR:** I built a webcam squat coach that watches knees and hips, counts the rep, and speaks one cue — ten words max — before your next rep starts. The HUD shows TTFT, total latency and tok/s because speed *is* the product. Mock (offline, 2026-11-21, n=10): TTFT median 30.5 ms, total 88.6 ms. Live Cerebras Kimi (`moonshotai-kimi-k3.1-pro-trial`, 2026-11-22, 16 tries): two successes at 4371.9 ms and 8875.9 ms TTFT, fourteen 429/timeouts. The mock is fast enough. The live trial, that day, was not.

---

![Placeholder: HUD with TTFT / total / tok/s during a set](placeholder-hud.jpg)
*Figure 1 — Three numbers between a good rep and a bad one. If the cue is late, it is commentary.*

## Why speed is the spec

If the cue arrives after you have started the next squat, it is not a correction. That constraint decided the architecture: local MediaPipe pose (no cloud round-trip for the body), streaming LLM so I can mark time-to-first-token, a hard 10-word clip so speaking time stays bounded, and two single-slot daemon workers so the camera thread never waits for network or speaker.

Four interfaces — `capture`, `pose`, `speak`, `llm` — each with a mock. Real math lives in `angles.py`, `reps.py`, `metrics.py` and `config.py` because tests need it.

## In the order it happened

**Hour 0: git before code.** I ran `git init` and wrote `.gitignore` before any feature. The brief wanted a reconstructable timeline. It felt pedantic. It saved this post.

![Placeholder: `git log --oneline` from 042f4af upward](placeholder-gitlog.jpg)
*Figure 2 — One logical commit at a time. The commit log is the timeline.*

**Config + redacted logs.** First real code was `config.py` (env → frozen `Settings`, `safe_dict()` never prints the key) and `metrics.py` (redacted JSONL `SessionLogger` + `summarize()`). Getting redaction right before any LLM call felt like hygiene. It became the best bug of the build.

**Story 1 — the filter that ate the metrics.** `_SECRET_KEY_PATTERN` had a bare `token` alternative. It matched our own stat keys `tokens` and `tokens_per_sec`, replaced every latency number with `[REDACTED]`, and `summarize_logs.py` crashed: `ValueError: could not convert string to float: '[REDACTED]'`. I re-ran the smoke test assuming a transient failure. The log was already corrupt. Fix: narrow the pattern to `api_key`/`auth_token` and friends, delete `logs/`, regenerate, add `tests/test_metrics.py` that asserts `tokens` survives while `api_key` does not. Quote I will keep: "I wrote a secret filter so good it redacted the results of the experiment." [CHECK: author's own line from BLOG_NOTES, not a participant quote.]

![Placeholder: traceback `ValueError: could not convert string to float: '[REDACTED]'`](placeholder-redacted.jpg)
*Figure 3 — The crash was the clue. Security code needs tests too.*

**Angles and reps, tested without a human.** `angles.py` does knee/hip geometry with EMA smoothing and rolling median. `reps.py` is a hysteresis state machine (`down_deg`/`up_deg`, `min_dwell`, `min_depth`). No squat clip lives in the repo, so the first tests are synthetic angle sweeps that go down, hold, and come up. Nine angle tests, nine rep tests, five redaction tests — 22 green before any camera ran. Thresholds are still defaults (down 125°, up 160°, alpha 0.4) and are [CHECK: not validated on real footage].

**Smoke scripts that stream and log.** `smoke_camera.py`, `smoke_pose.py`, `smoke_llm_latency.py`, `smoke_tts.py` — they time with `perf_counter`, write one redacted JSONL line per call, and let `summarize_logs.py` replay them. `smoke_llm_latency.py --n 10` on mock is the baseline I keep citing.

**Story 2 — the 1.7 s frame that was an import.** `smoke_camera.py --synthetic --frames 20` reported mean 86.34 ms and worst 1709.97 ms for a loop that only allocates arrays. Cause: `SyntheticCapture.read()` called `import numpy as np` on every frame; the first call paid the whole cold-import cost as "frame time." Fix: import once in `__init__`. After: mean 0.40 ms, worst 0.77 ms. The purest "measure before you optimise" beat.

![Placeholder: two runs — worst 1709 ms then 0.77 ms](placeholder-import.jpg)
*Figure 4 — The first number was the import, not the camera.*

**Story 3 — `mp.solutions` is gone.** `requirements.txt` said `mediapipe>=0.10.14`; pip gave me 1.2.3. `smoke_pose.py` printed `SKIP: module 'mediapipe' has no attribute 'solutions'`. I tried `import mediapipe.tasks.python.vision` — also wrong on 1.x. Correct is `from mediapipe.tasks.python import vision`. `pose.py` now detects legacy vs. Tasks at runtime; Tasks needs `REPCOACH_POSE_MODEL_PATH=models/pose_landmarker_lite.task` (5.8 MB, gitignored). On five synthetic gradient frames it did 30.8 FPS, mean 32.42 ms/frame, 0 detections — expected, no person in a gradient.

![Placeholder: AttributeError `module 'mediapipe' has no attribute 'solutions'`](placeholder-mediapipe.jpg)
*Figure 5 — Version ranges: technically satisfied, practically broken.*

**Mock baseline.** On 2026-11-21T21:02:00Z, Windows/Python 3.12, offline mock (no key), `n=10`, tokens `ceil(chars/4)` (9–11 tok/cue): TTFT median 30.50 ms / worst 58.20 ms, total 88.62 / 140.23 ms, tok/s 111.71 / 64.18 (**min** is worst — I had `max` wrong at first). A later synthetic session (30 frames, one rep) logged 30.22 / 97.04 ms, 113.35 tok/s.

**Milestone 5 — keep the frame thread selfish.** I split the loop into deterministic `RepSession` (frame → angles → rep → `CueRequest`, no OpenCV in tests) and `CoachingPipeline` with two bounded single-slot daemon workers (generation, speech). New reps supersede queued old work; in-flight HTTP cannot be safely cancelled in Python, so shutdown is deadline-bounded. Pose stays on the frame thread for a truthful `frame_to_ttft`. Tests: 45 (9 angles + 5 metrics + 9 reps + 9 runtime + 7 session + 6 CLI).

**The 1 s shutdown that waited for nothing.** The first synthetic session took ~2.1 s for 21 frames — `finish()` waited the full `timeout=1.0` on `_speech_done`, an `Event` created unset and only set when speech was queued. Fix: both events start set ("nothing in flight") and workers clear them when work starts. Sessions dropped to ~0.1 s.

**Live Kimi — the honest numbers.** On 2026-11-22T15:57+05:30 the key was briefly in the wrong field (`REPCOACH_LLM_MODEL` while mode stayed `mock`) — nothing changed. Fixed: `REPCOACH_LLM_MODE=live`, model `moonshotai-kimi-k3.1-pro-trial`. `GET /v1/models` listed three models for this key.

`smoke_llm_latency.py --n 10` got one success (TTFT 8875.9 ms) then `429`. A second run `--n 6 --pause 5` got one success (4371.9 ms), one timeout, four more 429s. Two successes in sixteen: **4371.9 ms and 8875.9 ms TTFT** (~30–60× mock 30.5 ms), heavy rate limiting that day. Client `timeout=5.0` did not cap the slower call. I patched the script to log each error as a terminal `llm_call` record and continue. No credential value appeared in any of the 15 `logs/*.jsonl` files.

**Honest demo — same frames, two clocks.** `repcoach/compare.py` + `scripts/make_demo.py` replay the *same* frames to both sides of a split-screen. Left is the real pipeline — mock TTFT measured with `perf_counter` and a median from `logs/` via `load_real_latency_stats` (successful `llm_call` records, traced to date + source). Right is the same cue shifted by `+Nms` via `delay_cue()` and labelled on screen as `SIMULATED +Nms delay (not a real provider)` — never a latency number, just the injected delay. A 36-px timeline strip shows white rep ticks, green real cue dots, orange simulated dots, yellow playhead. Headless CI falls back to 90 synthetic frames so the video builds without a clip. On this repo the final card read `REAL MOCK TTFT 30ms n=39 2026-11-22` (mock mode, 39 successful calls); live 4.4/8.9 s numbers are intentionally not the demo median.

![Placeholder: split-screen — green cue mid-set left, orange after next rep right, timeline strip](placeholder-split.jpg)
*Figure 6 — Same input, two clocks. Lateness is visible.*

---

## Measured numbers (no estimates dressed as measurements)

Tokens are `ceil(chars/4)` estimates, not tokenizer output. `tok/s` worst = min.

| what | when / how | result | trace |
|---|---|---|---|
| Mock TTFT | 2026-11-21T21:02Z, `n=10`, offline mock, Win Py3.12 | median 30.50 ms, worst 58.20 ms | `DEVLOG` 21:02Z; `logs/*.jsonl` |
| Mock total | same | median 88.62 ms, worst 140.23 ms | same |
| Mock tok/s | same | median 111.71, worst 64.18 | same |
| Synthetic session | 30 frames, 1 rep, mock | TTFT 30.22 ms, total 97.04 ms, 113.35 tok/s | `DEVLOG` 14:38Z |
| Demo median (mock) | logs 2026-11-22, n=39 successes | median TTFT 30.4 ms, mode mock | `compare.load_real_latency_stats` |
| **Live Kimi** | 2026-11-22T15:57+05:30, model `moonshotai-kimi-k3.1-pro-trial`, streaming, `timeout=5.0`, 16 tries | **2 successes**: TTFT **4371.9 ms** (12 tok, 2.74 tok/s) + **8875.9 ms** (9 tok, 1.0 tok/s); **14 failures**: 13×429 + 1 timeout | `DEVLOG` 15:57Z; `logs/*.jsonl` error records |
| Pose | MediaPipe 1.2.3 Tasks, 5×640×480 gradient, CPU | 30.8 FPS, mean 32.42 ms, 0 detections | `DEVLOG` 21:06Z |
| Camera | cam 0, 10 frames, 640×480, 30 FPS nominal | median 31.7 FPS, mean 67.04 ms, worst 426.50 ms (warm-up) | `DEVLOG` 21:08Z |
| Capture artefact | Synthetic before → after import fix | mean 86.34→0.40 ms, worst 1709.97→0.77 ms | `DEVLOG` 21:04Z |

I do not present the mock table as live performance.

## What didn't work

- **Live latency fails the product budget.** Two points do not make a p95; the 429s themselves are a signal about trial limits, not just model speed. Other models on this key (`gpt-oss-120b`, `qwen-3.8-27b`) are [CHECK: not measured yet].
- **Real squat accuracy is unverified.** No clip with ground-truth count; synthetic sweeps prove the state machine, not the detector on a human.
- **Real TTS audibility is unmeasured.** All measured runs used `--speaker null`; `pyttsx3` is wired but not profiled.
- **Camera 0 may be virtual.** Confirm on a real webcam before trusting 31.7 FPS.
- Thresholds are defaults — not tuned on real footage. No medical claims: RepCoach counts depth/tempo/drift for phrasing; it does not diagnose form or injury.

## What's next

Out of scope until the user says so: FastAPI control server and Pi 5 port (`docs/MILESTONE5.md`). For the demo path, honest options are: sweep the other available models, shorten the prompt / cache canned cues, or use mock for the hackathon and report live numbers as measured — which this post does. Then bring a real clip (`REPCOACH_POSE_MODEL_PATH=models/pose_landmarker_lite.task` + `main.py --source clip.mp4`) and a real pair of ears for TTS.

## Closing

The best feature I shipped was a one-line label: `SIMULATED +Nms delay (not a real provider)`. Keep the HUD, keep the logs redacted, and keep the frame thread selfish — it should never wait for the network.

---

### [CHECK] — things I am not sure about

- Real-world squat accuracy — no ground-truth video measured.
- Whether camera 0 was a real webcam or a virtual device.
- Live p95 / tok/s stability — only two live successes.
- Whether `gpt-oss-120b` or `qwen-3.8-27b` would be faster — not measured.
- Real TTS latency / audibility with `pyttsx3` — not measured.
- No invented participant quotes; quoted lines are the author's own or from `DEVLOG`/`BLOG_NOTES`.

*Numbers trace to `docs/DEVLOG.md` (ISO timestamps), `docs/BLOG_NOTES.md`, and `logs/*.jsonl` via `scripts/summarize_logs.py` and `repcoach/compare.py:load_real_latency_stats`. No `.env` values are printed; `Settings.safe_dict()` is the only printable config.*
