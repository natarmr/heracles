# Demo Script — Heracles 20-sec X video

**Goal:** viewers see the same squat set split-screen, left = real pipeline
(mid-set cue), right = artificially delayed baseline (cue lands after the rep).
Speed is the point — the cue must land before the next rep.

**Honesty rule:** the delayed side is **SIMULATED +Nms delay (not a real provider)**
on screen and in post text. Only the left side shows real latency numbers,
taken from actual ``logs/session-*.jsonl`` ``llm_call`` records. Same input
frames are replayed to both sides so the comparison is fair.

**Generator:** ``python scripts/make_demo.py --clip clip.mp4 --delay-ms 2500 --out demo.mp4``
``--delay-ms`` is explicit; default 2500. Output includes a bottom timeline
strip (rep tick + green real cue vs orange simulated cue) and a 2-sec final
frame with real median TTFT, n, date and the SIMULATED label. Regenerate after
each latency measurement so numbers stay honest.

**Real numbers that must appear (trace to logs, 2026-11-22):**
- Mock baseline (10 streams, offline, Windows/Python 3.12): TTFT median **30.5 ms**,
  worst 58.2 ms, total median 88.6 ms, tok/s median 111.7 (``logs/session-20261121T210247Z-*.jsonl``).
- Live Kimi ``moonshotai-kimi-k3.1-pro-trial`` via Cerebras (2026-11-22): only
  **2 of 16 succeeded** — TTFT **4371.9 ms** and **8875.9 ms** (totals 4374.7 / 8884.5 ms);
  14 failed 429/timeout. Demo today uses **mock 30 ms** as the real side because
  live is not demo-ready — say so. Do not present mock as live.
- Demo run's own median (written in ``demo.mp4`` final frame and stdout) must
  equal ``median(ttft_ms)`` of successful ``llm_call`` records in ``logs/``
  at generation time — see ``Heracles/compare.py:load_real_latency_stats``.

---

## What to capture

**Camera/pose:** tripod, **side-on, hip height**, lens ~1.5–2 m from subject so
full body (head to ankle) stays in frame for the whole set. Good even light on
the subject (no backlight window), plain background if possible. 720p or 1080p,
30 FPS, **horizontal**. Keep the camera fixed — no pan or zoom mid-set; the
split-screen replay needs identical framing on both sides.

**Clip length & content (for this script):** one short squat set, 3–4 reps,
~12–15 sec at natural tempo (tempo_s ~2 sec per rep). Include at least one
**sloppy rep** (shallow depth or knees-in or forward lean) so the cue has
something specific to correct, then a visibly **corrected rep**.

**Angle/lighting DO/DON'T:**
- DO side-on hip height, 1.5–2 m, soft front/side light, plain wall.
- DON'T shoot from front, don't crouch low, don't back-light, don't hand-hold,
  don't cut off feet or head. Don't use a 9:16 crop — the split-screen is 32:9.

**File:** save as ``clip.mp4`` in repo root (gitignored). Do not commit video.
If no camera/clip is available, ``make_demo.py`` without ``--clip`` renders a
synthetic squat animation so the demo still builds and can be verified headless.

---

## 20-second shot list (X video)

Total 20 sec. Pace: 0–3 hook, 3–12 sloppy→cue, 12–18 correction, 18–20 payoff + honesty card.
Captions are burned-in plus X post text. Spoken VO is optional if you add TTS
audio — keep each cue ≤10 words.

| Sec | Visual (split-screen unless noted) | On-screen captions / HUD | VO / what to say |
|-----|---|---|---|
| 0–3 | **Hook — full-screen title over frozen squat bottom** then push to split-screen. Left label: ``REAL MOCK TTFT 31ms n=... 2026-11-22``. Right label: ``SIMULATED +2500ms delay (not a real provider)``. Same subject, same rep. | ``Speed is the cue. Before the next rep or it's late.`` | “The cue has to land before the next rep — that's the whole product.” |
| 3–7 | **Rep 1 — sloppy (shallow knees-in) on both sides.** Rep tick appears on timeline strip (white). Depth ~125° not deep enough. | Timeline: white tick at rep. No cue yet. | “First rep is shallow —” |
| 7–10 | **Left side: green CUE box pops mid-set, during rep 2 descent.** e.g. “Drive your knees out, keep your chest tall.” Right side still blank. Timeline: green dot lands well before next rep tick. | Left green cue badge, right empty. | “— left hears it *now*, before the next rep.” |
| 10–14 | **Right side: orange CUE (SIMULATED) pops late, after rep 2 completes.** Same text but delayed. Timeline: orange dot lands after white tick, visually late. | Right orange ``CUE (DELAYED)``. Bottom banner: ``SIMULATED +2500ms delay (not a real provider)`` persistent. | “Right is the same set, same model — just 2.5 seconds later. Still the same squat. Just late.” |
| 14–18 | **Rep 3 — corrected (deeper, knees out).** Subject visibly corrects. No new cue or brief praise on left. Timeline shows wider gap. | Left cue fades. Pose skeleton (if HUD) goes green. | “ Corrected. No nag — the cue did its job.” |
| 18–20 | **Payoff — 2-sec final card (full width).** Left box: real median TTFT, n, date, “from logged llm_call”. Right box: ``SIMULATED +2500ms delay (not a real provider)`` + “Same input replayed to both sides.” | Final frame numbers = logs. See generator stdout. | “Same input, fair replay. Left is measured. Right is simulated. Speed is the feature.” Hold 2 sec before cut. |

**Cue timing relative to rep phase (what the timeline strip shows):**
- Real green dot: appears ~30 ms TTFT + generation, i.e. **during descent of the next rep**
  (before bottom). In the strip it sits just after the white rep tick but well
  before the next rep's white tick.
- Simulated orange dot: appears **+N ms later**, in the strip it lands **after
  the next rep's white tick** (or overlapping the following rep), making lateness
  visually obvious.

---

## Captions (X post text — keep SIMULATED label)

**Option A (short):**
> Heracles cue speed: left = real pipeline (median TTFT 31ms, n=11, 2026-11-22) lands mid-set;
> right = SIMULATED +2500ms delay (not a real provider) lands after the rep. Same squat set replayed to both sides. Speed is the feature.

**Option B (with live honesty):**
> Same 4-rep squat, split-screen. Left: Heracles mock pipeline median 30.5ms TTFT (10 runs) — cue mid-set.
> Right: SIMULATED +2500ms delay (not a real provider) — cue after the rep. Live Kimi measured 4.4/8.9s TTFT (2/16 succeeded, 2026-11-22) — not demo-ready, so mock is the honest demo path.

Never drop the ``SIMULATED … (not a real provider)`` phrase. Never show a latency
number on the right side. Only left numbers trace to ``logs/``.

---

## How to record & build

1. Set up side-on hip-height tripod, good light, 720p30, horizontal, 2 m distance.
   Record 3–4 reps with one intentional shallow rep, then a clean rep (see above).
   Save as ``clip.mp4`` (repo root, gitignored).

2. Verify pose sees you: ``.\.tools\python\python.exe scripts/smoke_pose.py --source clip.mp4``
   should report detections. If 0 detections, move closer, improve light.

3. Build demo: ``.\.tools\python\python.exe scripts/make_demo.py --clip clip.mp4 --delay-ms 2500 --out demo.mp4``
   (fallback without clip: omit ``--clip`` — synthetic demo still builds).
   Check stdout: “Honesty: left=real … right=SIMULATED …”.

4. Play ``demo.mp4``: confirm split-screen, green left cue before orange right
   cue, timeline strip moves, final 2-sec card shows real median TTFT + date +
   SIMULATED label on right. If numbers look off, rerun ``scripts/summarize_logs.py`` and compare.

5. Post with caption that keeps the SIMULATED label and the real N. Do not
   claim live performance with mock numbers.

---

## Checklist before posting

- [ ] ``__delay_ms`` in right header equals ``--delay-ms`` param (2500 default) and post text N matches.
- [ ] Right side header literally contains ``SIMULATED`` and ``(not a real provider)``.
- [ ] Left median TTFT / n / date equal ``Heracles.compare.load_real_latency_stats`` on current ``logs/``.
- [ ] Final frame left box numbers = ``summarize_logs.py`` on same ``logs/``.
- [ ] Both sides show identical frames (same rep) at same wall time until cues diverge.
- [ ] Timeline strip has white rep ticks, green real dots, orange simulated dots, yellow playhead.

*Written 2026-11-22. All numbers are placeholders for generator output — rerun
``make_demo.py`` to bake current logs into ``demo.mp4`` before publishing.*
