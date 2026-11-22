# RepCoach Blog — Outline

## TL;DR

I built RepCoach, a real-time squat coach that has to talk before your next rep. Webcam → local MediaPipe pose → knee/hip angles → rep detector → LLM cue spoken aloud, with a HUD that shows exactly how late the cue was. The offline mock path is fast: TTFT median 30.5 ms, total ~89 ms. The live Cerebras Kimi path on `moonshotai-kimi-k3.1-pro-trial` was not: two successes at 4.37 s and 8.88 s TTFT out of 16 tries (plus probe 4426 ms / 4470 ms / 2.5 tok/s, same 30–60× mock), the rest rate-limited. One real clip `videos/video1.mp4` (681f, 22.7 s, 678/681 pose 99.5%, 3 counted vs 4 labeled last incomplete) has 0 false alerts after phase-gated 38°/4-frame fix — true positives synthetic only. The most useful work was getting the measurement honest — redaction that ate its own metrics, a 1.7 s `import numpy` counted as camera latency, and a MediaPipe API that disappeared between 0.10 and 1.2.

## Outline

1. **Hook — speed is the feature** (why a cue after the next rep is useless; the HUD numbers)
2. **Constraints up front** (Windows first, Pi later; four interfaces; secrets never in repo)
3. **Build in the order it actually happened**
   - 0) Repo, plan, and a `.gitignore` before any code
   - 1) Config + redacted logs — and the regex that redacted the experiment
   - 2) Angle math + hysteresis rep counter (synthetic sweeps first, no human yet)
   - 3) Smoke scripts that actually stream and log
   - 4) The 1.7 s frame that was really an import
   - 5) MediaPipe 0.10 → 1.2 break and the Tasks migration
   - 6) Mock latency baseline (10 offline streams)
   - 7) Milestone 5 — split the world into deterministic session vs. async runtime
   - 8) The 1-second shutdown that waited for nothing
   - 9) Live Kimi measurement (16 tries, 2 successes + probe 4426 ms) and the hard truth
   - 10) Honest demo — same frames, two sides, simulated delay labelled on screen
   - 11) Real clip video1 — 681f, 0 false alerts after 38°/4-frame phase-gated fix (true positives synthetic only)
4. **Three stories that almost made me quit**
   - Redaction ate `tokens_per_sec`
   - `import numpy` inside `read()`
   - `mp.solutions` is gone
5. **Measured numbers, labelled** (mock vs. live vs probe vs video1 table; pose/camera artefact numbers; what they trace to)
6. **What didn't work / what we didn't measure** (video1 0 false alerts but synthetic-only true positives, real TTS audibility, camera is maybe virtual, live rate limits)
7. **What's next** (control server, Pi, threshold tuning on real clips, prompt shortening / model sweep)
8. **Closing — measure honestly, cut to 10 words, stay on the frame thread**

Word count target: 1200–1800 for `post.md`.
Source of numbers: `docs/DEVLOG.md` (timestamps), `docs/BLOG_NOTES.md`, `logs/*.jsonl` + `logs/kimi_probe.jsonl` + `videos/video1.mp4` (681f, 678 pose) via `scripts/summarize_logs.py`, and `repcoach/compare.py:load_real_latency_stats`. No estimates presented as measurements.
