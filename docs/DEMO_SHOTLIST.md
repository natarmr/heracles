# DEMO_SHOTLIST — 20-sec recording structure (feat/m9)

> Clean demo HUD only (demo mode: --demo). No split-screen simulation.
> Truthful captions: say what's LOCAL vs AI COACH, don't claim speed unless from real logged live call with date.

## 20-sec structure — good rep -> faulty rep with immediate LOCAL alert -> corrected rep with green flash

Total 20 sec, horizontal 1080p (or native) at 30 fps, single continuous take. The story is **the local path is instant**: a bad rep gets an immediate on-device alert, then the athlete corrects.

| Sec | Action (what athlete does) | What viewer sees on HUD | What to say / caption |
|-----|---------------------------|------------------------|----------------------|
| 0–3 | **Hook + setup.** Stand tall, full body in frame, 3-2-1 countdown (demo mode). | Countdown 3-2-1 centered, then clean HUD with mode badge (MOCK or LIVE) and rep counter at 0. | "Heracles — local form cues. Watch the red LOCAL alerts." |
| 3–8 | **Rep 1 — GOOD.** One clean squat to depth, chest tall, knees out. | Skeleton green, form ring ~80-95, rep ticks to 1, no alert. If AI coach enabled, occasional AI COACH cue may appear ("Nice depth") after the rep — labeled AI COACH. | "First rep is clean — no nag." |
| 8–13 | **Rep 2 — FAULTY.** Intentionally shallow OR forward-lean (pick one, not both). | **Immediate red LOCAL pill** ("LOCAL • SHALLOW DEPTH" or "LOCAL • FORWARD LEAN") on same frame as fault, held ~1.2 s. Still MOCK/LIVE badge visible; if live failed, DEGRADED pill shows. | "Second rep is shallow — LOCAL alert is instant, on-device." |
| 13–18 | **Rep 3 — CORRECTED.** Visibly deeper, chest up, knees out. | Athlete corrects. Red alert clears. Rep ticks to 3. **Green flash** on rep counter (+0.45 s), form ring jumps to green, skeleton goes green. No repeat alert. | "Corrected. No nag — the cue did its job." |
| 18–20 | **Payoff.** Hold standing, show final rep count. DEMO badge + LOCAL label still visible. | HUD holds at 3 reps, form score green, latency strip shows TTFT/tok/s and mode badge. If live, numbers are from real `logs/kimi_probe.jsonl` with date; otherwise MOCK numbers labeled MOCK. | Final card: "Local faults 0-frame. AI coach is extra — live when Kimi answers, DEGRADED when it doesn't." |

**Reps to perform:** 3 reps total (good -> faulty -> corrected). Tempo ~2 s per rep, standing pause ~1 s between.
**Camera:** side-on, hip height, 1.5–2 m, tripod fixed (no pan/zoom mid-set).
**HUD recording:** `takes/take_N.mp4` already annotated; just play it or screen-record the demo window. Don't record terminals.

---

## Camera placement, framing, lighting, clothing, background, speaker, how many takes

- **Placement:** Tripod, side-on (profile), lens at hip height (~0.9–1.0 m), 1.5–2 m from athlete so head to ankle stays in frame for the whole set. Mark floor with tape so distance is repeatable.
- **Framing:** Horizontal 16:9, 1080p if camera supports (else native — runner will not invent pixels). Keep full body plus ~10% margin on all sides. No 9:16 crop.
- **Lighting:** Soft even front/side light on the athlete (window or softbox in front, not behind). No backlight window, no harsh overhead spot causing shadow on knees. Plain wall background if possible.
- **Clothing:** Fitted but not black-on-black (HUD skeleton needs contrast). Avoid loose hoodie that hides knees/hips. Shoes visible (ankle landmark).
- **Background:** Plain, uncluttered, no other people moving (pose picks the most visible person). No mirror that doubles the skeleton.
- **Speaker:** `null` is fine for silent HUD demo (TTS not captured — see runbook). If you want voice, use `pyttsx3` and capture system audio separately (OBS).
- **How many takes:** Plan **3–5 takes**. Review with `scripts/review_takes.py` after each; keep the cleanest one where lean alert fires at the same time as the fault (0-frame) and the corrected rep is visibly deeper. Delete bad takes (`rm takes/take_N.*`) to save disk.

---

## Pre-recording checklist

- [ ] `.\.tools\python\python.exe scripts/preflight.py` → all GREEN (or camera RED → use `--synthetic` for a mock take, but real camera is preferred for demo)
- [ ] `REPCOACH_SERVER_TOKEN` set in **both** shells (uvicorn + gateway) if you also demo the chat — `echo $env:REPCOACH_SERVER_TOKEN.Length` shows chars; header test `curl -H "Authorization: Bearer $env:REPCOACH_SERVER_TOKEN" http://127.0.0.1:8000/status` → 200
- [ ] `REPCOACH_POSE_MODEL_PATH=models/pose_landmarker_lite.task` present (~5.8 MB) — otherwise pose SKIPs
- [ ] Close notifications / hide paths: mute Slack/Discord, close file explorer showing `C:\Users\...`, hide browser tabs with secrets, set desktop wallpaper plain
- [ ] Mode badge check: run `.\\.tools\\python\\python.exe main.py --synthetic --frames 5 --demo --llm mock --no-ui` → states show `mode=mock`, HUD shows `MOCK` badge. For live, `--llm live` should show `LIVE` badge and `DEGRADED` only if probe failed (see `run_demo.ps1 -Demo -Live`)
- [ ] Disk space for `takes/*.mp4` (~10–30 MB per 20 s at 1080p) plus `takes/*.states.jsonl`
- [ ] No secrets in `logs/` or `takes/` (redacted) — secrets scan is part of Gate 8

---

## Caption options (3) — truthful: LOCAL vs AI COACH, no speed claim unless from real live log with date

**Option A — mock demo (honest, no live claim):**
> Heracles demo (20s): Rep 1 clean → Rep 2 shallow gets an instant LOCAL alert (on-device, 0-frame) → Rep 3 corrected, green flash. Red = LOCAL (pose+heuristics). Green cues labeled AI COACH are the LLM — this take is MOCK (offline, no Kimi call). Speed claim needs a logged live run with date.

**Option B — live demo with real measurement:**
> Heracles LIVE take (20s, {date} {n} logged calls): local faults still 0-frame (red LOCAL). AI coach cue landed at TTFT {ms} ms / tok/s {tok} on `moonshotai-kimi-k3.1-pro-trial` (see `logs/kimi_probe.jsonl`). When Kimi was rate-limited, HUD showed DEGRADED — local still worked. Mock is {mock_ms}ms TTFT offline.

**Option C — degraded honesty:**
> Heracles take (20s): MOCK mode — Kimi was 429/timeout in the last 30 min (`logs/kimi_probe.jsonl` @ {ts}), so the HUD shows DEGRADED and AI COACH cues are paused. LOCAL alerts (lean/shallow, 0-frame) still run on-device. Replay mock numbers only as MOCK, never as live.

**Rules:**
- Never present mock TTFT as live.
- Always label LOCAL (angles/reps heuristics) vs AI COACH (Kimi LLM) in post text.
- If you quote a live TTFT/tok/s, cite date, n, and the log file path.
- Keep the DEGRADED label visible if the probe failed — don't hide it.

---

## How to record & review (quick)

```powershell
# 1. preflight + probe-aware live check (asks DEGRADED/off if no recent success)
powershell -ExecutionPolicy Bypass -File scripts/run_demo.ps1 -Demo -Live -RecordTake 1

# 2. mock fallback (offline guarantee)
.\.tools\python\python.exe main.py --demo --record-take 1 --synthetic --frames 180

# 3. review
.\.tools\python\python.exe scripts/review_takes.py --take 1
# -> prints duration/reps/alerts with timestamps/source, DEGRADED periods, flags false-looking alerts
# -> exports takes/stills/take_1_*.png (1080p caption-ready stills)

# 4. trim (optional)
.\.tools\python\python.exe scripts/make_clip.py --take 1 --start 2 --end 18 --out takes/clip_take1.mp4
# backend printed: ffmpeg if found, else opencv

# 5. post with one of the captions above, keeping LOCAL vs AI COACH and mode badge visible in video
```

*Written 2026-11-22 for feat/m9. `takes/` is gitignored.*
