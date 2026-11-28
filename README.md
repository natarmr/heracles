# Heracles

A real-time workout form coach. It watches you through a webcam (or a video file), counts reps with local MediaPipe pose estimation, and speaks a coaching cue of ten words or fewer. The cue should land before your next rep starts, so this project treats time to first token as the product requirement, not just a metric.

There is a local layer that flags faults immediately and an AI layer (Kimi via Cerebras) that phrases the cue. The local layer is instant and dependable; the AI layer is slower and intermittently rate-limited, so the honest demo leans on mock mode. Both are described below.

Status: milestones 0 through 10 are complete, and this is the v1.0 laptop build. It runs on Windows with Python 3.12, headless or in a window. Tests pass with `python -m pytest -q`. The project page is a single self-contained file at `site/index.html` with no build step.

See `docs/COMMANDS.md` for setup, commands, flags, and verification. For the live camera and live Kimi demo, see `docs/DEMO_RUNBOOK.md`.

## Why this exists

A late cue is a useless cue. A squat rep takes about two seconds. If the coaching sentence arrives after you have started your next descent, you cannot use it. That is why the HUD shows latency and time to first token, and why we report the worst case as well as the median: the worst case is the budget.

## How it works

The pipeline is a straight line with four replaceable seams at the edges:

Capture reads frames from a webcam, a video file, or a synthetic fixture. Pose estimation turns each frame into landmarks using MediaPipe, with null and synthetic stand-ins for offline work. Angle math and a rep counter smooth the signal, apply hysteresis, and decide when a rep is complete. The coach packages the rep features into a prompt, enforces the ten-word limit, and generates local fault alerts. An LLM client streams a cue from Kimi or returns one from a deterministic mock. A speaker says it aloud, or stays silent with the null implementation.

Capture, pose, speech, and the LLM client are narrow interfaces with mock implementations beside them, so offline runs need no hardware or secrets. Pose runs on the frame thread; LLM generation and speech run on two bounded workers that supersede stale cues. One rep produces at most one cue, one rep log line, and one LLM log line. Logs are JSONL with secrets redacted before anything is written. Only Windows has been tested, and a Raspberry Pi port was not completed. See `PLAN.md` for the full architecture and interface table.

## Latency, honestly

The numbers below come from `site/data/latency.json`, which the project page renders live. We report time to first token and total latency. Tokens per second is not meaningful for an eleven-to-thirteen-token cue, where the total is dominated by the first token, so it has been dropped from published figures.

| Path | Measured |
| --- | --- |
| Mock LLM, offline, n=10 | Median first token 30.5 ms, total 88.6 ms. Worst first token 58.2 ms, total 140.2 ms. |
| Live Kimi via Cerebras, 16 attempts, 2 successes | First token 4.37 s and 8.88 s, about the same total. The other 14 calls failed with 13 rate-limit errors and one timeout. Not demo-ready. |
| Live Kimi probe, n=1 | First token 4.43 s, total 4.47 s, after heavy rate limiting. One call is not a median. |
| Live Kimi on a real clip, n=1 each | Cues at 1.42 s and 3.26 s, with zero local fault alerts. |

Full provenance, including dates, machines, and failure counts, is in `site/data/latency.json` and `docs/DEVLOG.md`. Do not present mock numbers as live performance, or a single call as a median.

The project page at `site/index.html` shows a placeholder until you add `site/demo.mp4`. It renders latency from `site/data/latency.json` and shows a pending state if that file is absent.

## Configuration

Settings come from `REPCOACH_*` environment variables, loaded from a local `.env` that is never committed. The full list of variables and defaults is in `.env.example`; `Settings.safe_dict()` is the only printable form of the config and it omits the API key. A live run refuses any model id that does not contain "kimi"; mock mode is exempt.

## What is actually validated

Squat is the only validated exercise. Its thresholds were tuned against one side-view clip, `videos/video1.mp4`, where the counter found three completed reps out of four labeled, with the last rep incomplete at the end of the clip. Bicep curl, push-up, overhead press, and plank are in the registry but marked experimental; they are listed by `GET /exercises` and `python main.py --list-exercises`. A passing synthetic test is not real-clip validation.

The local layer flags forward lean and shallow depth from measured angles and shows even when the AI layer is degraded. It is a form reminder, not medical advice. Heracles does not diagnose, treat, or prevent injury, and thresholds tuned on one clip are not proven across lifters or camera angles. Real-person accuracy, webcam robustness, and audible speech still need a person in frame and ears in the room.

## Project layout

The Python package is `repcoach`, even though the display name is Heracles. It holds the platform interfaces, angle and rep math, exercise registry, coach, session state machine, runtime workers, HUD, control server, and metrics. `main.py` wires them into one session. The `site/` folder holds the static project page and latency data. `scripts/` holds smoke tests, preflight, demo tooling, and log summarization. `tests/` holds the pytest suite. `docs/` holds the development log, blog notes, submission package, and other write-ups.

## More reading

- `docs/COMMANDS.md`: setup, commands, flags, and verification
- `docs/DEMO_RUNBOOK.md`: the live demo flow
- `docs/DEVLOG.md`: decisions, problems, fixes, and measurements
- `docs/BLOG_NOTES.md`: numbers, quotes, and draft outline
- `docs/TIMING.md`: per-rep timing budget and late-cue policy
- `docs/GONOGO.md` and `docs/SUBMISSION.md`: submission readiness and pitch
- `PLAN.md`: scope, architecture, risks, and assumptions
- `NOTICE.md`: third-party license notes

MediaPipe provides local pose, Cerebras and Moonshot Kimi provide the LLM, pyttsx3 provides speech, and OpenCV provides capture. There is no training or fine-tuning, just fast infrastructure wired around a latency budget.
