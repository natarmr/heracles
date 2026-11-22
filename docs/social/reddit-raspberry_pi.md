# Reddit draft — r/raspberry_pi (do not auto-post)

> Draft only. Human verifies rules + numbers, then posts manually. No vote-asking, no engagement bait.

## Angle tailored to this subreddit

Pi portability / offline-first interfaces — not fitness advice, not LLM benchmark brag. Focus on: four ABC seams (`capture`/`pose`/`speak`/`llm`), Windows → Pi 5 path, local MediaPipe pose, headless synthetic gate, same tests on both platforms.

## Rules to check before posting (mods change rules — re-read that day)

- [ ] Read `r/raspberry_pi` Rules + Sidebar today: self-promotion/project share rule (often Rule 6 — limits on self-promo, requires comment engagement, no spam), no low-effort or duplicate posts, must be Pi-relevant (explain Pi 5 relevance explicitly).
- [ ] Flair as `Project` / `Show-and-Tell` if available; follow title formatting.
- [ ] No affiliate links, no key/secret, no video committed to repo (gitignored `*.mp4` / `models/`).
- [ ] If cross-posting same project elsewhere, stagger and tailor — do not copy-paste across subs same hour.
- [ ] Be ready to answer comments — low-effort OP absent is often removed.

## Asset plan

- **Primary:** 10-12 sec screen recording of `scripts/make_demo.py` building `demo.mp4` (synthetic fallback is fine) + final card. Or photo of Pi 5 + webcam if hardware present. No rendered mockup passed off as Pi.
- **Fallback:** screenshot of `pytest -q` 45 passed + `smoke_session.py --synthetic --headless` PASS + `summarize_logs.py`.
- **Posting time (manual):** Weekday 19:00-21:00 IST suggested; verify latency.json fresh.

## Verify before posting

- [ ] State Pi port is next (milestones 6/7 not started), Windows/Python 3.12 is what's running today.
- [ ] Keep honesty lines: mock 30.5 ms vs live 4.4/8.9 s (2/16) not demo-ready; demo right side is SIMULATED +2500ms delay (not a real provider); counting synthetic-only; form not medical.

---

**Title:** Heracles on Pi 5 path — local MediaPipe pose + streaming LLM cue, same seams on Windows and Pi (mock demo, live not demo-ready)

**Body (markdown):**

Hi all — building Heracles, a realtime squat form reminder: webcam → local MediaPipe pose → RepCounter (EMA/hysteresis/min-dwell) → per-rep features → streaming LLM cue ≤10 words spoken aloud. HUD shows TTFT/tok/s because the cue has to land before the next rep (~2 s) or it's late. **Form reminder, not medical advice.**

**Why posting here:** Windows/Python 3.12 is what's running today (45 tests, headless gate passes). Pi 5 port is next and the whole point of the post — same four seams: `capture` (OpenCV → picamera2), `pose` (MediaPipe Tasks — same bundle), `speak` (pyttsx3 SAPI → eSpeak), `llm` (same streaming client). Each interface has a mock/null in the same module so dev stays offline. No code rewrite for the loop, just swapped impls. Stubs for FastAPI control server exist (`server.py`) but milestone 6 is not started.

**What's honest about speed:**

- `site/data/latency.json` + `logs/*.jsonl`, 2026-11-22:
  - Mock LLM (offline, n=10, 2026-11-21): TTFT median **30.5 ms** / worst 58.2 ms, total 88.6 ms (n=10) — ~11–13 tokens per cue, so tok/s is dominated by TTFT and isn't meaningful (tokens `ceil(chars/4)` estimates, not tokenizer).
  - Live Kimi `moonshotai-kimi-k3.1-pro-trial` via Cerebras `https://api.cerebras.ai/v1` (16 attempts, n=2, 2026-11-22): **2 successes** — TTFT **4371.9 ms** (total 4374.7 ms) and **8875.9 ms** (total 8884.5 ms), n=2; **14 failed** (13×429 RateLimit, 1×timeout). Probe TTFT 4426 ms / total 4470 ms (n=1, 2026-11-22T23:10Z). Not demo-ready — mock is the honest demo path right now. *tok/s not meaningful for ~13 tokens.*
  - Pose (MediaPipe 1.2.3 `pose_landmarker_lite.task`, 5 synthetic 640×480 frames, CPU): 30.8 FPS / 32.42 ms, 0 detections — gradient frames have no person, so not a real-person rate. Logged in `docs/DEVLOG.md`.

**Demo video honesty:** split-screen of same squat set (replayed frames). Left = REAL MOCK TTFT 30ms n=39 2026-11-22. Right = **SIMULATED +2500ms delay (not a real provider)** — we inject +2500 ms into the same cue. No latency number on the right; N is `--delay-ms` param (`scripts/make_demo.py --delay-ms 2500`), not a provider measurement. Timeline strip: white rep ticks, green real cue before next rep, orange simulated cue after. Final 2-sec card bakes median/n/date/source from `logs/`. Build it with or without `--clip clip.mp4` (synthetic fallback renders 90 gradient frames so headless CI passes).

**Headless gate anyone can run (no camera/key):**

```bash
python scripts/smoke_session.py --synthetic --frames 30 --headless
# PASS: status=ok reps=1 llm_calls=1
python scripts/summarize_logs.py
```

Same command is the gate on Pi — `python3 -m venv .venv && pip install -r requirements.txt && pip install -e . && cp .env.example .env` then synthetic. Real clip path needs `REPCOACH_POSE_MODEL_PATH=models/pose_landmarker_lite.task` (5.7 MB bundle, gitignored) and `REPCOACH_SOURCE`.

Open questions for Pi folks before I port: MediaPipe Tasks Lite on Pi 5 CPU headroom at 640×480/720p 30fps? `picamera2` vs OpenCV VideoCapture latency you’ve seen? Happy to share `pose.py` Tasks detection path if useful.

Repo + setup in pinned comment. No secrets in `.env` are logged (`Settings.safe_dict()`), JSONL is redacted before write. Counting is still synthetic-only — real-person accuracy needs a real clip and is open.

---
*Word count ~420. Keep SIMULATED phrase intact. Flair: Project.*
