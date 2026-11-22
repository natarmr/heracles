# TIMING.md — Per-rep timing budget (Milestone 6.2)

All numbers are **real measured values**, labeled with mode, date and conditions.
Mock = offline deterministic (`MockLLMClient`); Live = Kimi `moonshotai-kimi-k3.1-pro-trial` via `https://api.cerebras.ai/v1` streaming; [CHECK] marks assumptions until real squat clips land (Milestone 6.3).

Source of truth: `scripts/smoke_llm_latency.py` + `scripts/smoke_session.py` + `scripts/ui_demo.py --bench` → `logs/session-*.jsonl` → `site/data/latency.json`. `frame_to_ttft_ms` starts at the rep-completing frame (see `Heracles/session.py:observed_at_s` + `Heracles/runtime.py:CueResult.frame_to_ttft_ms`).

## 1. Per-rep timeline

```
rep end detected (pose -> angles -> RepCounter)  →  prompt built  →  request sent  →  first token (TTFT)  →  cue complete  →  speech starts  →  speech ends
|<- pose ~32ms ->|<-  <1ms  ->|<- ----- TTFT ----- ->|<- streaming ->|<- queue 0ms ->|<- TTS ->|
```

Measured edges (ms unless noted):

| Edge | Mock (LIVE-labeled MOCK) | Live Kimi (LIVE) | How measured |
|---|---|---|---|
| `rep end → prompt built` | <1 ms (`Coach.build_prompt()` compact JSON + `prompt_with_history()` ≤3 prev reps, `json.dumps` separators, deterministic) | same (<1 ms) — no model call | `time.perf_counter` around `Coach.build_prompt` in `session.py`; negligible vs TTFT |
| `prompt built → request sent` (client overhead) | ~0 ms (mock streams in-process) | <5 ms before socket — `LLMClient.stream()` enters `OpenAI(...).chat.completions.create(stream=True)` immediately; overhead is `OpenAI` client setup, not network | code path `Heracles/llm.py:LiveLLMClient.stream`; separated from TTFT by `first_s - started_s` in `runtime.py:_generate` |
| `request sent → first token (TTFT)` | **median 30.50 ms**, worst 58.20, p95 53.66 — `n=10`, 2026-11-21T21:02Z, Windows/Python 3.12, `MockLLMClient(first_token_delay 30ms + 8ms/word)` | **Window 1** (2026-11-22T15:57+05:30): 2 successes TTFT **4371.9**, **8875.9** ms, `n_attempts=16`, `13×429 RateLimitError + 1×APITimeoutError`; **Window 2** (user-reported, ~2026-11-22T16:38+05:30): 1 success ~4400 ms, 1 timeout, 4×429 (`n=6`); **Window 3** (2026-11-22T16:32+05:30 IST, this session): `n=20` + `n=6 --pause 5` → 0/20 + 0/6, all `429 high traffic` | `smoke_llm_latency.py:one_run` — `perf_counter` at `client.stream(prompt)` start → first `yield`; `runtime.py:_generate` `ttft_s = first_s - started_s`; logged as `llm_call.ttft_ms` |
| `first token → cue complete (streaming)` | total median **88.62**, worst 140.23, p95 138.38 → streaming ≈ **58 ms** (total−TTFT); demo `n=39` mock median TTFT 30.4 ms confirms | Window 1 totals **4374.7**, **8884.5** ms → streaming ≈ **3–9 ms** after TTFT (short ≤10-word cue, 9/12 tokens); Window 2 ~4400 ms total | same `total_ms = (ended - started)*1000`, `generation_ms` in `CueResult` |
| `cue complete → speech starts` (queue wait) | 0 ms (single-slot `CoachingPipeline._speech_queue`, mock cue immediate) | 0 ms if no stale queued speech; stale superseded → `superseded_before_speech` logged, not spoken | `SpeechResult.wait_ms = started_s - completed_at_s` in `runtime.py:_speech_loop` |
| `speech starts → speech ends` (TTS) | `NullSpeaker` 0 ms; `Pyttsx3Speaker` not measured in CI — worker thread so never blocks frame loop | same — daemon thread, bounded timeout | `SpeechResult.total_ms`, `scripts/smoke_tts.py` |
| `pose` per frame | **32.42 ms mean**, 30.8 FPS, 5 synthetic 640×480 CPU, 0 detections — **synthetic only** (2026-11-21T21:06Z, mediapipe 1.2.3 `pose_landmarker_lite.task`) | same | `smoke_pose.py` INF time |
| `HUD render` per frame | **3.4 ms avg / 3.33 median / 5.54 p95 / 7.4 max** (1280×720, 60f, `ui_demo.py --bench`, `HUD.last_render_ms`) — **SIMULATED** | same | `scripts/ui_demo.py --bench` on `.tools/python/python.exe` |
| `capture` per frame | **67.04 ms mean / worst 426.5 warm-up**, 31.7 FPS median (camera 0, 10f, 2026-11-21T21:08Z, synthetic fallback 0.40 ms) | same | `smoke_camera.py` |

Token counts: `ceil(chars/4)` estimates, 9–12 tokens/cue; tok/s worst = min: mock median **111.71** worst 64.18; live Window 1 **2.74 / 1.0**.

## 2. Total per rep vs rep duration

| Mode | Rep-completing frame → cue complete (`frame_to_ttft + streaming` ≈ `generation_ms`) | Rep-completing frame → first token (`frame_to_ttft_ms`) | Typical rep duration | Fraction |
|---|---|---|---|---|
| **Mock** (smoke_session 30f: 1 rep, 87 FPS, TTFT 30.22 total 97.04) | ~**90–140 ms** (worst 140) | ~**30–58 ms** | [CHECK] synthetic `tempo_s ≈0.6 s` (RepCounter dwell) vs real squat [CHECK] **~2–3 s** until 6.3 clips measure median `tempo_s` | mock cue is **~3–5%** of a 2–3 s rep; lands well before next rep (next rep starts ~2 s later) |
| **Live Kimi** | **~4.4–8.9 s** (Window 1); Window 3 no success (all 429) | **~4.4–8.9 s** (TTFT dominates) | same 2–3 s assumption | **~150–300%** of rep duration — cue would arrive **after** the next rep started, violates product budget. Heavy rate limiting (13–20/20 429s) further fails the demo. |

Conclusion: offline mock satisfies “cue before next rep”; live Kimi on this trial model does not. Do not present mock as live. Second live window was attempted (2026-11-22T16:32Z) but all 429s; honest median remains Window 1 (4.37/8.88 s). `site/data/latency.json` status: `measured — not demo-ready (TTFT 30-60× mock; heavy rate limiting)`.

## 3. Where latency sits (pose, stats, TTFT, streaming, speech)

```
frame 0 ──pose 32ms──┬─angles (<1ms)─┬─RepCounter (hysteresis)─┬─prompt <1ms──┬─LLM TTFT 30ms(mock)/4-9s(live)─┬─stream 58ms/3ms─┬─speech 0ms
                     HUD 3.4ms overlays on same frame (never blocks next capture)                          pipeline supersession point
```

Pose stays on the frame thread by design (Milestone 5); HUD is measured separately and must stay <5 ms avg. LLM + speech are off the frame loop (`runtime.py:CoachingPipeline` two single-slot daemon workers, `clock=time.perf_counter`).

## 4. Late-cue policy (arrive after next rep started)

**Policy: drop, never queue.** Chosen because a stale “go deeper” after the athlete already started the next squat is worse than silence, and queuing would cascade.

Implementation (already in `Heracles/runtime.py`, verified, not changed in this doc):

- **Queued work:** `submit(request)` supersedes not-yet-started work: previous `_CueWork` → `cancelled`/`superseded_before_generation`, previous `_SpeechWork` → `cancelled`/`superseded_before_speech` (`_take_nowait` + `put_nowait` on maxsize=1 queues). Bounded, non-blocking.
- **In-flight LLM stream:** cannot safely be force-killed (Python SDK thread). `finish(timeout=1.0)` waits bounded; if `version != _version` at delivery, result is published as `cancelled`/`superseded_or_shutdown_before_delivery` and **not** queued to speech (`_generation_loop`). Daemon threads may be left to process exit; `timeout` prevents hang.
- **Speech:** same single-slot supersession; late cues never become audible; `speech` events log `cancelled`/`superseded_before_speech`/`cancelled_at_shutdown` separately from generation so no duplicate inference record.

Tests covering policy: `tests/test_runtime.py` — `test_cancelled_work_is_drained_at_shutdown`, `test_shutdown_during_slow_generation_is_bounded_and_audited`, `test_new_cue_supersedes_queued_speech_and_logs_cancellation`; plus `tests/test_robustness.py` failure-injection (timeout/401/malformed/TTS) — all keep counting reps, never crash.

No change needed for 6.2 — policy matches spec. Future measurement for `TIMING.md`: if profiling shows pose stalls frame, pose parallelism is a separately measured change (not 6.2).

## 5. How to reproduce

```powershell
# mock, offline, no key
.\.tools\python\python.exe scripts/smoke_llm_latency.py --n 10
.\.tools\python\python.exe scripts/smoke_session.py --synthetic --frames 30 --headless
.\.tools\python\python.exe scripts/ui_demo.py --frames 60 --bench

# live, real prompt shape (requires .env: REPCOACH_LLM_MODE=live, BASE_URL, MODEL=moonshotai-kimi-k3.1-pro-trial, API_KEY)
.\.tools\python\python.exe scripts/smoke_llm_latency.py --n 20        # Window 1 at 15:57 +05:30 succeeded 2/16
.\.tools\python\python.exe scripts/smoke_llm_latency.py --n 6 --pause 5  # Window 2/3 — expect rate-limiting
# logs → logs/session-*.jsonl (redacted), summary → scripts/summarize_logs.py
```

Live reasoning sweep: endpoint exposes model choice only (`moonshotai-kimi-k3.1-pro-trial` is the Kimi model; `gpt-oss-120b`/`qwen-3.8-27b` also listed but not allowed per track — brief 6.1 asks lowest reasoning that gives good cues, logged as tried via model param). No extra reasoning flag found in `openai` client for this endpoint; TTFT is the observed knob.

Cue cap: `Heracles/coach.py:clip_cue()` hard 10-word truncate; empty → `error=empty_cue`, over-long/non-English → truncated, never crash. Verified via `tests/test_cli.py` + manual llm_call cues (≤10 words).

*Written 2026-11-22 Asia/Calcutta. Second window attempted 2026-11-22T16:32+05:30 IST — all 429s — so live median unchanged; Kimi-only per track, mock numbers marked MOCK, simulated delays marked SIMULATED.*

> Note: `scripts/preflight.py` reports `models.list` ~500–800 ms (e.g. 828 ms, 5078 ms seen once) — this is the **management API `GET /v1/models`** (3 models), **not inference TTFT/total**. Inference latency is only the `ttft_ms`/`total_ms` in this doc and `site/data/latency.json`.
