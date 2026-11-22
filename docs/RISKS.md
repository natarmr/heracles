# RISKS — RepCoach demo and product risks

Last updated: 2026-11-22T16:40+05:30 (Asia/Calcutta). Numbers are **measured** where noted, otherwise SIMULATED where synthetic fixture used. Never present mock numbers as live.

## Preflight (2026-11-22)

Run `python scripts/preflight.py` before every demo. It checks:

- Camera (cv2.VideoCapture 0) — RED in headless env (no webcam), fallback is `--synthetic`.
- Pose model (`models/pose_landmarker_lite.task`) — GREEN 5.8 MB found.
- Env keys (`safe_dict()` never leaks value) — GREEN live mode with key set.
- TTS — GREEN null silent (good for measurement); `pyttsx3` would need audible check.
- API (`api.cerebras.ai/v1` models.list) — GREEN 485 ms, 3 models (live reachable).

If any RED, use `--synthetic --llm mock` for guaranteed offline demo.

## Measured thresholds (real)

| Source | Metric | Median | Worst/p95 | n | Notes |
|---|---|---|---|---|---|
| Mock LLM (2026-11-21) | TTFT | 30.5 ms | 58.2 ms worst, 53.66 p95 | 10 | offline, no network |
| Mock LLM | total | 88.62 ms | 140.23 ms worst | 10 | tok/s median 111.71 worst 64.18 (min is worst) |
| Live Kimi `moonshotai-kimi-k3.1-pro-trial` | TTFT | 4371.9 / 8875.9 ms | — | 2/16 success | 13×429, 1×timeout; ~30-60× mock |
| Pose synthetic 5 frames | infer | 32.42 ms mean | 30.8 FPS | 5 | no person (0 detections) |
| Camera 10 frames | frame | 67.04 ms mean | 426.5 ms worst warm-up | 10 | camera 0 maybe virtual |
| SyntheticCapture post-fix | frame | 0.40 ms mean | 0.77 ms worst | 20 | was 1709 ms before numpy import fix |
| HUD render 1280x720 | render | 3.4 ms mean | 7.4 ms max | 60 | SIMULATED ui_demo; 640x480 3.8 ms |
| Synthetic replay 30 frames E2E | wall | ~0.15 s | avg 5 ms/frame | 30 | mock LLM 5 ms TTFT, 1 rep |
| File replay 60 frames (demo.mp4) | wall | ~6.7 s | avg <120 ms/frame | 60 | pose + LLM mock, with model |

**Stall budgets used in tests:**

- Synthetic E2E: wall <2.0 s for 30 frames (≈66 ms/frame budget).
- File replay: per-frame <500 ms (pose 32 ms + HUD 3.4 ms + LLM ~30 ms + decode).
- If live LLM used without mock, TTFT 4-9 s blows budget — not demo-ready.

Token counts are `ceil(chars/4)` estimates, not tokenizer output.

## Robustness coverage (new in agent/tests)

- **Noisy/jittery angles:** EMA α=0.4 suppresses spikes; min_dwell=3 prevents single-sample false down. Tests: jitter around 125 deg does not enter down, ±3 deg noise on valid squat still 1 rep, EMA smoother outlier test, median baseline rejects 90 deg outlier.
- **Partial reps:** descent to 130 never reaches down_deg → 0 reps; depth threshold boundary (83 deg depth vs 83.0 min_depth) correctly valid/invalid. Shallow reps flagged invalid but still logged for coach context.
- **Very fast / very slow:** dt=0.02 (50 fps) still counts 1 rep tempo ~0.12 s; dt=0.5 with 10-frame hold counts 1 rep tempo >1 s. Tempo uses wall clock (perf_counter), not source timestamp gaps — verified.
- **Missing person for N frames:** 20 missing frames mid-sequence do not fabricate standing; long gap before first rep does not invent baseline; missing after descent requires re-ascent to count (no auto-complete).
- **Low visibility landmarks:** visibility=0.0 still computes angles (joint_angles ignores visibility) — degraded but no crash; empty list / short list safe (pose_detected false). Future: expose visibility to coach for real footage.
- **Clip ends mid-rep:** descent-only or mid-ascent sequences count 0; two full reps + partial third counts 2.

## Failure injection (must keep counting reps)

- **API timeout** (`TimeoutError`): logged `error: TimeoutError: ...`, next rep still queued and logged as separate error — pipeline not wedged. Test: `test_api_timeout_is_logged_and_next_rep_still_counts`.
- **401 Unauthorized** (`PermissionError: 401`): degraded state, rep count increments, speech not blocked. Test: `test_401_auth_failure`.
- **Malformed stream** (yield partial then `ValueError`): clip_cue truncates to ≤10 words, error recorded, no empty spoken cue. Test: `test_malformed_stream_yields_partial_cue_then_error`.
- **TTS failure** (`RuntimeError: TTS engine failed`): `speech` record with error, generation still complete, next rep generation not blocked. Test: `test_tts_failure_is_reported_and_does_not_block_next_cue`.
- **Flaky 429 then success:** first rep error, second rep cue complete — shows recovery not permanent wedging. Test: `test_flaky_llm_first_fail_second_succeed`.
- **End-to-end degraded:** `SyntheticCapture 90 frames` with always-timeout LLM still finishes `status=ok`, rep_count≥1, llm_call records have errors, stop_reason `frame_limit`.

## Remaining risks (honest)

1. **Live API not demo-ready.** Only 2/16 succeeded; p95 unknown; 429 and timeouts dominate. Mock demo is the honest path; live needs retry/backoff, shorter prompt, or cached cues.
2. **Counting accuracy unproven on real humans.** Synthetic fixtures bypass MediaPipe; real pose detection rate, occlusion, side angle, lighting, loose clothing not measured. Need labelled clip from CONTRIBUTOR with ground-truth counts.
3. **Thresholds synthetic-only.** down 125°, up 160°, min_dwell 3, α 0.4, min_depth 45° exercised on ±3 deg noise only; real jitter/latency may need tuning after clip testing.
4. **TTS audibility not verified.** `pyttsx3` blocked audio engine not measured on this box; null speaker used for all latency numbers. `scripts/smoke_tts.py --speaker pyttsx3` needs listening test.
5. **Visibility not used.** Low-visibility landmarks currently treated as valid angles; a real low-confidence frame could drive false depth. Add visibility gate in session/pose if clip shows issue.
6. **Camera may be virtual.** FPS numbers from camera 0 may not reflect real webcam; confirm with physical device before claiming FPS.
7. **Pi port not started.** All numbers are Windows/Python 3.12. Pi 5 will be slower; pose/HUD budgets must be remeasured.
8. **Server not started.** Contract → HUD is wired (LatestState + JSONL), but FastAPI /start /stop /status /summary stub not exercised.
9. **Privacy.** No video committed (gitignored *.mp4); session logs are JSONL with redacted secrets via `safe_dict()` and `_SECRET_KEY_PATTERN` (bare `token` trap fixed).

## Demo fallback

If preflight RED: `python main.py --synthetic --frames 60 --llm mock --speaker null` (or `scripts/smoke_session.py --synthetic --frames 30 --headless`) always passes with 1 rep, 1 cue, ~97 ms total mock latency. Split-screen demo `scripts/make_demo.py --delay-ms 2500 --out demo.mp4` labels right side `SIMULATED +Nms delay (not a real provider)` and sources real median from logs.

## Verification

- `.\.tools\python\python.exe -m pytest -q` → 73 passed (2026-11-22)
- `python scripts/preflight.py` → checklist GREEN except camera in headless (expected)
- `python scripts/smoke_session.py --synthetic --frames 30 --headless` → PASS reps=1 llm_calls=1
