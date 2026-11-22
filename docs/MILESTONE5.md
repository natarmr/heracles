# Milestone 5 — working live coaching loop

Status: implementation approved 2026-11-22. This is the execution contract for
milestone 5; `PLAN.md` remains the product scope. The FastAPI server and Pi port
remain out of scope.

## Acceptance

`main.py --source <video>` must run capture -> local pose -> knee/hip angles ->
rep events -> asynchronous LLM streaming -> asynchronous speech -> HUD/logging,
and exit cleanly at end-of-video, `q`, Ctrl-C, or a fatal component error.

Functional done means:

- Mock mode works offline, with no API key.
- One rep produces at most one cue request and one rep log record.
- Cue requests and audio never stop frame processing.
- Slow or failed cues cannot crash or deadlock the frame loop; shutdown is bounded.
- Cues contain at most ten words. Missing pose is handled without inventing reps.
- A headless path can exercise the real orchestration deterministically.
- Automated tests cover orchestration, concurrency, failures, CLI, and logging;
  the original 22 tests still pass.
- Logs contain one rep record per completion, one terminal LLM record per accepted
  cue request (including `error` or `cancelled`), and useful lifecycle errors.
- A real clip establishes counting accuracy; a live endpoint establishes its own
  latency. A synthetic/mock success does not claim either result.

## Runtime design

`session.py` owns a synchronous deterministic `RepSession` state machine. Its
per-frame method accepts `(pose_landmarks, timestamp_ms, frame_number)`,
computes angles, updates `RepCounter`, and emits domain events. LLM and speaker
objects are injected; OpenCV never becomes a test dependency.

`runtime.py` adapts factories to that state machine and provides two single-slot
daemon workers (cue generation and speech). New cues supersede queued older cues;
an in-flight LLM stream is bounded by its request timeout. Speech is stale before
the next rep and is dropped, never queued behind several stale corrections.
Shutdown stops intake, drains the latest permitted work with a deadline, closes
resources in reverse order, and reports a timeout rather than hanging.

First version deliberately keeps inference on the frame thread: pose and one
rep update happen synchronously, while cue/speech work is offloaded. This gives
a truthful frame-to-cue metric and avoids a second pose pipeline in milestone 5.
If profiling shows frame stalls, pose parallelism is a separately measured change.

`CueResult` records queue wait, generation TTFT/total, speaking start/end,
dropped/error/cancelled status, and approximate token count. `frame_to_ttft_ms`
starts at the rep-completing frame; existing LLM measurements keep their meaning.
`latest cue` in the HUD remains the latest complete cue until superseded.

CLI supports existing flags plus `--frames N`, `--display` (default false),
`--synthetic`, and `--speaker null|pyttsx3`; synthetic mode uses an injectable
deterministic pose fixture. Headless video is the default because the harness GUI
is not the user's desktop. `--display` is an explicit local demonstration option,
not needed for automated verification.

## Delivery sequence

1. Record scope and repair a private project-local Python test runner.
   **Commit:** `docs: define milestone 5 acceptance and runtime boundaries`.
2. Pure session events, deterministic cue collection, and tests.
   **Commit:** `feat: add testable rep session orchestration`.
3. Bounded asynchronous cue and speech workers, cancellation/error semantics,
   concurrency tests.
   **Commit:** `feat: keep coaching cues and speech off the frame loop`.
4. Wire real adapters, CLI, HUD, logging, shutdown, synthetic smoke, and tests.
   **Commit:** `feat: run end-to-end coaching sessions from main`.
5. Full tests, headless smoke, log inspection; document measured limitations.
   **Commit:** `test: verify milestone 5 and record runtime evidence`.
6. Once environment blockers are resolved, test a real squat clip (ground-truth
   count) and live endpoint (10 calls with actual TTFT). Neither is required to
   falsely claim those tests passed; they are required for the real-world demo.

## Hard gates

- Full pytest before each commit; no commits that hide a failing suite.
- `scripts/smoke_session.py --synthetic --frames ... --headless` exits zero;
  generated session logs summarize without warnings or leaked secrets.
- No real video/audio artifact is recorded unless explicitly authorized; no
  webcam window is opened by the isolated development agent.
- Real-person detection accuracy, real TTS audibility, live Cerebras/Kimi latency,
  and real-camera FPS remain named blockers until actually observed.

## Step 6 status — 2026-11-22T15:57:02+05:30

The live endpoint **was** exercised: 16 attempted streams against
`moonshotai-kimi-k3.1-pro-trial`, two successes (TTFT 4371.9 ms and 8875.9 ms)
and 14 failures (mostly `429 RateLimitError`, one `APITimeoutError`). This is a
real measurement, not a claim of success: the latency budget fails and the demo
is **not** ready on the live path. Steps 1-5 remain complete and verified (45
tests, headless smoke, clean logs). Real clip accuracy and TTS audibility are
still unmeasured.
