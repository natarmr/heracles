# NOTICE / Credits — Heracles

This project (MIT, 2026, holder TBD per M11 decision) uses third-party components. Licenses verified where possible; mark [CHECK] where not yet verified in this checkout.

| Component | License | Notes |
|-----------|---------|-------|
| MediaPipe 1.2.3 (`mediapipe`) | Apache 2.0 | Verified via `pip show mediapipe` license field and Google GitHub. Local inference only. |
| `pose_landmarker_lite.task` | Apache 2.0 (Google MediaPipe Models) | Downloaded from `storage.googleapis.com/mediapipe-models`, gitignored, not committed. |
| `pyttsx3` 2.90 | LGPL-3.0 / Mozilla? [CHECK] — `pip show` says GPL-compatible, needs re-check on Pi (espeak fallback). Not used with `--speaker null` in CI. |
| OpenCV `opencv-python` 4.9 | Apache 2.0 | Verified via PyPI. |
| `numpy` 1.24-3 | BSD 3-Clause |  |
| `python-dotenv` 1.0 | BSD 3-Clause |  |
| `openai` 1.30+ | Apache 2.0 / MIT [CHECK] — PyPI says Apache 2.0, SDK used for Cerebras OpenAI-compatible endpoint. |
| `fastapi` 0.110 + `uvicorn` 0.29 | MIT | Verified via PyPI. Control server `Heracles/server.py`. |
| `pytest` 8.0 | MIT |  |
| Fonts `Inter` + `JetBrains Mono` via `fonts.googleapis.com` | SIL OFL 1.1 | Publishable, via CDN, no local copy. |
| Icons / logo / banner / social card | Original, no third-party logo, hand-authored SVG — owned. |
| Site `Inter`/`JetBrains Mono` via Google Fonts | OFL — see above |  |
| Cerebras + Moonshot Kimi (`moonshotai-kimi-k3.1-pro-trial`) | Proprietary API, trial quota (429s observed) — not a library license; usage via OpenAI-compatible endpoint. |

If you add a local font file, vendor it with its OFL text. If you replace `pyttsx3` on Pi with `espeak`, note `GPL-3.0`.

*Holder name to be filled when you tell it; year 2026 per M11.*
