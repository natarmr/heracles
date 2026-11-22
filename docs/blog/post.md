# The cue has to land before the next rep

*Building Heracles — the fastest, most honest form coach I could measure (now beyond just squats)*

**TL;DR:** I built a webcam form coach that watches pose, counts the rep, and speaks one cue — ten words max — local alerts are 0-frame (instant) and the HUD shows TTFT and total latency because speed *is* the product. It started as a squat coach; it now handles squat (VALIDATED on one side-view clip) plus bicep-curl, push-up, overhead-press and plank as EXPERIMENTAL (see `repcoach/exercises.py` registry — thresholds are hypotheses until a labelled real clip passes counting and zero-false-alert checks). Mock (offline, 2026-11-21, n=10): TTFT median 30.5 ms, total 88.6 ms (meets before-next-rep). Live Cerebras Kimi (`moonshotai-kimi-k3.1-pro-trial`, 2026-11-22, 16 tries): two successes at 4371.9 ms and 8875.9 ms TTFT, fourteen 429/timeouts; probe `kimi_probe` (same contract, 2026-11-22T23:10Z, **n=1**) one more success at 4426 ms TTFT / 4470 ms total — still 30–60× mock, not before next rep. *Cue outputs are ~11–13 tokens, so tok/s is dominated by TTFT and isn't meaningful at this length.* One real clip `videos/video1.mp4` (681 frames, 22.7 s, 1280×720, 678/681 pose 99.5%) counted 3 vs 4 labeled — last rep incomplete at frame 681, still at bottom ~90°, not a miss — and 0 false alerts after the fix (phase-gated 38° / 4-frame hold / 18-frame hold). True positives are synthetic only. The mock is fast enough. The live trial, that day, was not.

---

![Placeholder: HUD with TTFT / total during a set](placeholder-hud.jpg)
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

**Angles and reps, tested without a human — then with one.** `angles.py` does knee/hip geometry with EMA smoothing and rolling median. `reps.py` is a hysteresis state machine (`down_deg`/`up_deg`, `min_dwell`, `min_depth`). No squat clip lives in the repo, so the first tests are synthetic angle sweeps that go down, hold, and come up. Nine angle tests, nine rep tests, five redaction tests — 22 green before any camera ran. Thresholds are still defaults (down 125°, up 160°, alpha 0.4). Later `videos/video1.mp4` (681 frames, 22.7 s, side-on 1280×720) gave the first real footage check: 678/681 frames with pose (99.5%), 3 reps counted vs 4 labeled — the last rep is incomplete at frame 681 (still at bottom ~90°), not a miss — and is covered by `tests/test_video1.py` [CHECK: labeled count 4 is human annotation, not an independent ground-truth rig].

**Smoke scripts that stream and log.** `smoke_camera.py`, `smoke_pose.py`, `smoke_llm_latency.py`, `smoke_tts.py` — they time with `perf_counter`, write one redacted JSONL line per call, and let `summarize_logs.py` replay them. `smoke_llm_latency.py --n 10` on mock is the baseline I keep citing.

**Story 2 — the 1.7 s frame that was an import.** `smoke_camera.py --synthetic --frames 20` reported mean 86.34 ms and worst 1709.97 ms for a loop that only allocates arrays. Cause: `SyntheticCapture.read()` called `import numpy as np` on every frame; the first call paid the whole cold-import cost as "frame time." Fix: import once in `__init__`. After: mean 0.40 ms, worst 0.77 ms. The purest "measure before you optimise" beat.

![Placeholder: two runs — worst 1709 ms then 0.77 ms](placeholder-import.jpg)
*Figure 4 — The first number was the import, not the camera.*

**Story 3 — `mp.solutions` is gone.** `requirements.txt` said `mediapipe>=0.10.14`; pip gave me 1.2.3. `smoke_pose.py` printed `SKIP: module 'mediapipe' has no attribute 'solutions'`. I tried `import mediapipe.tasks.python.vision` — also wrong on 1.x. Correct is `from mediapipe.tasks.python import vision`. `pose.py` now detects legacy vs. Tasks at runtime; Tasks needs `REPCOACH_POSE_MODEL_PATH=models/pose_landmarker_lite.task` (5.8 MB, gitignored). On five synthetic gradient frames it did 30.8 FPS, mean 32.42 ms/frame, 0 detections — expected, no person in a gradient.

![Placeholder: AttributeError `module 'mediapipe' has no attribute 'solutions'`](placeholder-mediapipe.jpg)
*Figure 5 — Version ranges: technically satisfied, practically broken.*

**Mock baseline.** On 2026-11-21T21:02:00Z, Windows/Python 3.12, offline mock (no key), `n=10`, tokens `ceil(chars/4)` (9–11 tok/cue, ~13 tokens per cue so tok/s is dominated by TTFT): TTFT median 30.50 ms / worst 58.20 ms, total 88.62 / 140.23 ms. A later synthetic session (30 frames, one rep) logged TTFT 30.22 ms / total 97.04 ms.

**Milestone 5 — keep the frame thread selfish.** I split the loop into deterministic `RepSession` (frame → angles → rep → `CueRequest`, no OpenCV in tests) and `CoachingPipeline` with two bounded single-slot daemon workers (generation, speech). New reps supersede queued old work; in-flight HTTP cannot be safely cancelled in Python, so shutdown is deadline-bounded. Pose stays on the frame thread for a truthful `frame_to_ttft`. Tests: 45 (9 angles + 5 metrics + 9 reps + 9 runtime + 7 session + 6 CLI).

**The 1 s shutdown that waited for nothing.** The first synthetic session took ~2.1 s for 21 frames — `finish()` waited the full `timeout=1.0` on `_speech_done`, an `Event` created unset and only set when speech was queued. Fix: both events start set ("nothing in flight") and workers clear them when work starts. Sessions dropped to ~0.1 s.

**Live Kimi — the honest numbers.** On 2026-11-22T15:57+05:30 the key was briefly in the wrong field (`REPCOACH_LLM_MODEL` while mode stayed `mock`) — nothing changed. Fixed: `REPCOACH_LLM_MODE=live`, model `moonshotai-kimi-k3.1-pro-trial`. `GET /v1/models` listed three models for this key.

`smoke_llm_latency.py --n 10` got one success (TTFT 8875.9 ms) then `429`. A second run `--n 6 --pause 5` got one success (4371.9 ms), one timeout, four more 429s. Two successes in sixteen: **4371.9 ms and 8875.9 ms TTFT** (~30–60× mock 30.5 ms), heavy rate limiting that day. A later single `scripts/kimi_probe.py` streaming cue (same `SYSTEM_PROMPT` + compact FeaturePack, `max_tokens 128`, `reasoning low`) got one more success: **TTFT 4426 ms / total 4470 ms (n=1, 2026-11-22T23:10Z, redacted `logs/kimi_probe.jsonl`)** — still 30–60× mock and consistent with the earlier window, not a new regime. *tok/s is not meaningful for ~13-token cues.* Client `timeout=5.0` did not cap the slower 8.9 s call. I patched the smoke script to log each error as a terminal `llm_call` record and continue. No credential value appeared in any of the 15 `logs/*.jsonl` files.

**Honest demo — same frames, two clocks.** `Heracles/compare.py` + `scripts/make_demo.py` replay the *same* frames to both sides of a split-screen. Left is the real pipeline — mock TTFT measured with `perf_counter` and a median from `logs/` via `load_real_latency_stats` (successful `llm_call` records, traced to date + source). Right is the same cue shifted by `+Nms` via `delay_cue()` and labelled on screen as `SIMULATED +Nms delay (not a real provider)` — never a latency number, just the injected delay. A 36-px timeline strip shows white rep ticks, green real cue dots, orange simulated dots, yellow playhead. Headless CI falls back to 90 synthetic frames so the video builds without a clip. On this repo the final card read `REAL MOCK TTFT 30ms n=39 2026-11-22` (mock mode, 39 successful calls); live 4.4/8.9 s (plus probe 4.43 s) numbers are intentionally not the demo median.

**Real clip — video1, one honest count.** `videos/video1.mp4` (22.7 s, 681 frames, 1280×720, 30 fps, gitignored) is the first real squat set in the repo.

**Beyond squats — stitched reel.** Two more clips arrived (`videos/video2.mp4` 240×426, 444f, 14.8s + `videos/video3.mp4` 864×480, 495f, 16.5s) covering other movements. I stitched all three into one Heracles reel: `takes/stitched_three.mp4` (1629 frames @30fps, 54.3s, 18.4 MB, also copied to `site/demo.mp4`) — `video1` as `squat` (VALIDATED), `video2` as `bicep-curl` and `video3` as `push-up` (both EXPERIMENTAL, 0 reps on current thresholds, shown with HUD and instant local alerts + Kimi layer where available). The post is no longer “just squats” — the exercise registry now lists 5 exercises, only `squat` is VALIDATED on real footage (video1 3 vs 4, 0 false alerts); the other four remain EXPERIMENTAL until a labelled real clip passes. MediaPipe Tasks `pose_landmarker_lite.task` gave 678/681 frames with pose (99.5%). `RepSession` counted **3 vs 4 labeled** — the last rep is incomplete at frame 681 (still at bottom, knee ~90°), so not counting it is correct. Local fault `FORWARD LEAN` went from 313 frame-alerts (one per frame where lean>30°, held 36 frames, spilled into standing) to **0 false alerts** after the fix: threshold **38°** (good bottom is 30–37°), **4 consecutive frames**, **phase-gated to bottom only**, **18-frame hold (0.6 s)**, cleared on standing, at most once per rep (`tests/test_alerts.py`). True positives are **synthetic only** — a 55° lean for 10 frames during bottom fires exactly once in the right phase — until a faulty-rep clip is recorded [CHECK: no real faulty rep measured]. `takes/review_clip.mp4` / `demo_hud_real.mp4` (681 frames, 1280×720 @30fps) are the HUD re-renders, gitignored.

![Placeholder: split-screen — green cue mid-set left, orange after next rep right, timeline strip](placeholder-split.jpg)
*Figure 6 — Same input, two clocks. Lateness is visible.*

---

## Measured numbers (no estimates dressed as measurements)

Tokens are `ceil(chars/4)` estimates, not tokenizer output. `tok/s` worst = min.

| what | when / how | result | trace |
|---|---|---|---|
| Mock TTFT | 2026-11-21T21:02Z, `n=10`, offline mock, Win Py3.12 | median 30.50 ms, worst 58.20 ms | `DEVLOG` 21:02Z; `logs/*.jsonl` |
| Mock total | same | median 88.62 ms, worst 140.23 ms | same |
| Synthetic session | 30 frames, 1 rep, mock | TTFT 30.22 ms, total 97.04 ms (n=1, 30 frames) | `DEVLOG` 14:38Z |
| Demo median (mock) | logs 2026-11-22, n=39 successes | median TTFT 30.4 ms, mode mock | `compare.load_real_latency_stats` |
| **Live Kimi** | 2026-11-22T15:57+05:30, model `moonshotai-kimi-k3.1-pro-trial`, streaming, `timeout=5.0`, 16 tries, n=2 | **2 successes**: TTFT **4371.9 ms** (total 4374.7 ms) + **8875.9 ms** (total 8884.5 ms); **14 failures**: 13×429 + 1 timeout | `DEVLOG` 15:57Z; `logs/*.jsonl` error records |
| **Live Kimi probe** | 2026-11-22T23:10Z, same model, single `kimi_probe` cue, `max_tokens 128` `reasoning low`, n=1 | **1 success (n=1)**: TTFT **4426 ms / total 4470 ms** (11 tok est); heavy 429s before | `logs/kimi_probe.jsonl` (redacted) |
| **Real clip video1** | 2026-11-22T23:59Z, `videos/video1.mp4` 681f 22.7s 1280×720 30fps | **678/681 pose 99.5%**, **3 counted vs 4 labeled** (last incomplete at frame 681), **0 false alerts** after fix (was 313); alert rule 38°/4-frame/bottom-gated/18-hold; true positives synthetic only (55° fires once) | `DEVLOG` 23:59Z; `takes/review_clip.mp4`; `tests/test_alerts.py` |
| Pose | MediaPipe 1.2.3 Tasks, 5×640×480 gradient, CPU | 30.8 FPS, mean 32.42 ms, 0 detections | `DEVLOG` 21:06Z |
| Camera | cam 0, 10 frames, 640×480, 30 FPS nominal | median 31.7 FPS, mean 67.04 ms, worst 426.50 ms (warm-up) | `DEVLOG` 21:08Z |
| Capture artefact | Synthetic before → after import fix | mean 86.34→0.40 ms, worst 1709.97→0.77 ms | `DEVLOG` 21:04Z |

I do not present the mock table as live performance.

## What didn't work

- **Live latency fails the product budget.** Two points (plus probe third at 4426 ms) do not make a p95; the 429s themselves are a signal about trial limits, not just model speed. All three successes are 4.3–8.9 s TTFT, 30–60× mock. Other models on this key (`gpt-oss-120b`, `qwen-3.8-27b`) are [CHECK: not measured yet].
- **Real squat accuracy is half-proven.** `video1` shows 0 false alerts on 4 good reps (3 counted, last incomplete) and 99.5% pose — but true positives are still synthetic only (55° lean fires once in bottom). No real shallow/lean faulty rep has been recorded [CHECK: faulty-rep clip not yet collected].
- **Real TTS audibility is unmeasured.** All measured runs used `--speaker null`; `pyttsx3` is wired but not profiled.
- **Camera 0 may be virtual.** Confirm on a real webcam before trusting 31.7 FPS.
- Thresholds still synthetic + one good clip — not tuned on faulty reps. No medical claims: Heracles counts depth/tempo/drift for phrasing; it does not diagnose form or injury. Video1 HUD is real (`demo_hud_real.mp4` 681f), but demo split-screen still uses `SIMULATED +Nms` label and must keep it.

## What's next

Out of scope until the user says so: FastAPI control server and Pi 5 port (`docs/MILESTONE5.md`). For the demo path, honest options are: sweep the other available models, shorten the prompt / cache canned cues, or use mock for the hackathon and report live numbers as measured — which this post does. Then bring a faulty-rep clip (shallow + lean) and a real pair of ears for TTS; until then keep `[CHECK]` on true positives.

## Closing

The best feature I shipped was a one-line label: `SIMULATED +Nms delay (not a real provider)`. Keep the HUD, keep the logs redacted, and keep the frame thread selfish — it should never wait for the network.

---

### [CHECK] — things I am not sure about

- Real-world squat accuracy on faulty reps — video1 proves 0 false alerts on good reps (3/4, last incomplete), but no real faulty rep has been measured; true positive is synthetic only (55°).
- Whether camera 0 was a real webcam or a virtual device.
- Live p95 / tok/s stability — only three live successes (4371.9, 8875.9, probe 4426 ms); heavy 429 rate limiting.
- Whether `gpt-oss-120b` or `qwen-3.8-27b` would be faster — not measured.
- Real TTS latency / audibility with `pyttsx3` — not measured.
- Whether 38° lean threshold holds on other bodies/angles — one good clip only.
- No invented participant quotes; quoted lines are the author's own or from `DEVLOG`/`BLOG_NOTES`.

*Numbers trace to `docs/DEVLOG.md` (ISO timestamps), `docs/BLOG_NOTES.md`, `logs/*.jsonl` + `logs/kimi_probe.jsonl` via `scripts/summarize_logs.py` and `Heracles/compare.py:load_real_latency_stats`, and `videos/video1.mp4` (681f, 678 pose). No `.env` values are printed; `Settings.safe_dict()` is the only printable config.*
