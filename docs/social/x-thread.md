# X thread — Heracles (draft, do not auto-post)

> Never post and never automate posting. Human reviews, verifies, then posts manually.
> No vote-asking, no engagement bait.

## Asset plan

- **Video (preferred):** `demo.mp4` from `scripts/make_demo.py --clip clip.mp4 --delay-ms 2500 --out demo.mp4` — 6 sec split-screen + 2 sec final card, 1280×544 @30fps. Left header `REAL MOCK TTFT 30ms n=39 2026-11-22`, right header `SIMULATED +2500ms delay (not a real provider)`, timeline strip (white=rep, green=real cue, orange=simulated late cue, yellow=playhead). If no real clip, synthetic fallback (90-frame gradient animation) is acceptable for review but label as synthetic in reply.
- **Fallback image:** still of final card (left: median TTFT 30.4ms n=39 mock 2026-11-22; right: SIMULATED +2500ms delay) + screenshot of `summarize_logs.py`.
- **Alt text (for upload):** "Split-screen squat set: left green cue appears mid-set before next rep (REAL MOCK TTFT 30ms), right orange cue appears after next rep (SIMULATED +2500ms delay, not a real provider). Timeline strip shows green dot before next white tick vs orange after. Final card shows honest medians."
- **Posting time:** Manual. Suggest 19:00-21:00 IST weekday for build-in-public overlap; verify numbers fresh before posting (re-run `summarize_logs.py`).

## Verify before posting

- [ ] Left median/n/date equals `Heracles/compare.py:load_real_latency_stats` on current `logs/` (today mock median 30.4-30.5 ms, n≈39 when including synthetic sessions).
- [ ] Right N (2500) matches `--delay-ms` and header literally says SIMULATED + (not a real provider).
- [ ] No latency number on right side.
- [ ] Thread states mock is demo path, live 2/16 not demo-ready, synthetic-only counting, form not medical, tokens estimated.

---

### Post 1/5 — hook (strong first line)

A late cue is a useless cue. Heracles has to answer before your next squat rep — about 2 seconds — or the rep is already wrong.

Webcam → local MediaPipe pose → rep state machine → Kimi via Cerebras → spoken cue in ≤10 words. The HUD number that matters is TTFT (time to first token).

🎥 split-screen below. Form reminder, not medical advice.

### Post 2/5 — what the video shows (honesty)

Same 4-rep set replayed to both sides so it's fair.

Left = real pipeline (mock LLM, offline). Right = SIMULATED +2500ms delay (not a real provider) — we add 2500ms to the same cue.

Timeline strip: white ticks = reps, green dot = real cue lands mid-set before next rep, orange dot = simulated cue lands after next rep — visibly late.

No number on the right — 2500 is injected delay, not a provider measurement.

### Post 3/5 — honest numbers (traceable)

From `site/data/latency.json` + `logs/*.jsonl` + `logs/kimi_probe.jsonl` + `videos/video1.mp4` (2026-11-21/22, Windows/Python 3.12):

• Mock (offline, n=10, 2026-11-21): TTFT median 30.5 ms / worst 58.2 ms, total 88.6 ms (n=10) — tokens ~11–13 per cue, so tok/s is dominated by TTFT and isn't meaningful.
• Live Kimi `moonshotai-kimi-k3.1-pro-trial` via Cerebras (16 attempts, n=2, 2026-11-22): TTFT 4371.9 ms & 8875.9 ms (13×429 + 1×timeout); probe TTFT 4426 ms / total 4470 ms (n=1, 2026-11-22T23:10Z) — still 30–60× mock. Not demo-ready. Mock is the honest demo path.
• Real clip `videos/video1.mp4` (681f, 22.7 s, 1280×720): 678/681 pose 99.5%, 3 counted vs 4 labeled (last incomplete at frame 681), 0 false alerts after phase-gated 38°/4-frame/18-hold fix (was 313); true positives synthetic only (55° lean fires once) [CHECK].

Pose (synthetic 5 frames): 30.8 FPS / 32.4 ms — no person, so 0 detections; not a real-person rate (see video1 for real pose rate).

### Post 4/5 — how it's built (portability without hype)

Four narrow ABCs: `capture` / `pose` / `speak` / `llm` — each with mock/null in the same module. Frame thread runs pose + RepCounter (EMA, hysteresis, min-dwell); two bounded single-slot daemon workers run LLM + speech, newer rep supersedes queued work.

Headless gate (no camera/key): `scripts/smoke_session.py --synthetic --frames 30 --headless` → PASS. Same seams on Windows and Pi 5. Full story in `docs/DEVLOG.md`.

### Post 5/5 — what's real and what's not (close)

What's real: local pose, rep counting (video1 681f 3 vs 4, last incomplete; 0 false alerts after 38°/4-frame fix), ≤10-word guard, redacted JSONL, HUD, 110 tests. What's synthetic-only: lean true positives (55° test fires once) until a faulty-rep clip is recorded [CHECK]. What's simulated: right side delay (`SIMULATED +Nms`). What's open: faulty-rep true positives on real video, live latency at demo speed (probe 4426 ms = same regime), audible TTS — need a faulty clip + mic in the room. Pin reply has repo link + setup.

Repo: link in pinned reply. `site/index.html` shows the same latency.json live (or "pending" if absent).

---
**Char counts:** 1: ~345, 2: ~385, 3: ~520 (split if needed at "Pose (synthetic..."), 4: ~410, 5: ~365. X limit 280 — split posts 3 and 4 into two posts if needed to make 6 total; keep SIMULATED phrase intact when splitting.

**Optional 6th post if splitting:** Use to separate live honesty line or to show `summarize_logs.py` screenshot with caption: "Every rep + terminal LLM call is a line in logs/*.jsonl — re-run make_demo.py to bake fresh numbers before publishing."
