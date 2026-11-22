# Reddit draft — r/Fitness + r/homegym (do not auto-post)

> Draft only. Human verifies rules + numbers, then posts manually. No vote-asking, no engagement bait.
> For r/Fitness and r/homegym — tailor title; body shared with minor edits. Do not post to both within the same hour.

## Angle tailored to this subreddit

Squat form nudge / cue timing — not weight advice, not program, not medical. Focus on: shallow depth / knees-in / forward lean detected via knee/hip angles + tempo/drift, one ≤10-word cue per rep, cue before next rep matters more than cleverness. Honest that counting is synthetic-only so far.

## Rules to check before posting (re-read that day — fitness subs moderate strictly)

- [ ] **r/Fitness:** Read Rules + Wiki — no medical advice, no form-check without required info (if you show your own form, you must follow Form Check rules — this draft does NOT ask for a form check so avoids that rule, but verify), no self-promotion spam, no duplicate/low-effort. A text post with project context is usually allowed; video-only self-promo less so. Add **Form reminder, not medical advice** disclaimer and keep it.
- [ ] **r/homegym:** Rules — be homegym-relevant (explain webcam in garage gym), no affiliate links, no dealer spam. Flair `Build` / `Project` if available.
- [ ] Both subs: no before/after medical claims, no injury diagnosis. Do not claim accuracy on real lifts.
- [ ] If you include your own squat clip in demo.mp4, blur face if you prefer, and state it is your clip with consent — do not use someone else's clip.
- [ ] Stagger posts if posting to both subs (24h apart recommended) and rewrite title.

## Asset plan

- **Primary:** `demo.mp4` split-screen 6+2 sec, side-on hip-height 1.5-2 m framing (per `docs/DEMO_SCRIPT.md` angle guide). Left green cue mid-set, right orange SIMULATED late cue. Show one shallow rep then one corrected rep — viewers see correction.
- **Fallback (if no person clip):** explicitly say "synthetic animation placeholder — no real lifter yet" and show HUD screenshot + `summarize_logs.py`. Do not present synthetic skeleton as a real person.
- **Posting time (manual):** Early morning or evening IST when US homegym crowd is active; verify numbers fresh.

## Verify before posting

- [ ] Say counting is synthetic-only (RepCounter hysteresis/dwell exercised on synthetic angles; 45 tests pass but no real-person ground truth yet).
- [ ] Keep mock vs live honesty and SIMULATED label on demo.
- [ ] Keep ≤10-word cue guard and 2-sec rep window explained.
- [ ] Keep form-not-medical line.

---

**Title r/Fitness:** Built a webcam squat cue that has to answer before your next rep — 10 words or less, local pose, honest about what's synthetic

**Title r/homegym:** Garage-gym webcam squat coach (Pi later) — local rep counting + ≤10-word cue before the next rep, same input split-screen demo

**Body (markdown) — shared:**

Hey — I built Heracles for my garage setup because a cue that lands after the next rep is useless. It's a **form reminder, not medical advice** — it counts reps and nudges "knees out / chest tall / depth," it does not diagnose or prevent injury. See a pro for pain.

**How it works in plain English:**

Webcam (or `clip.mp4`) → local MediaPipe pose (no cloud for the body) → knee/hip angles with EMA smoothing → RepCounter state machine (hysteresis: down 125° / up 160°, min-dwell 3, alpha 0.4, min-depth 45°) → per-rep features (angles, depth, tempo ~2 s, drift vs earlier reps) → LLM returns **≤10 words** ("Drive your knees out, keep chest tall") → spoken aloud. One rep → at most one cue, one rep log, one terminal LLM record. HUD shows TTFT and total latency (tok/s not meaningful for ~13 tokens) because speed is the feature.

**What that 10-word / 2-second budget means:**

A squat rep is ~2 seconds. If the cue arrives after you've started the next descent you can't use it. That's why TTFT (time to first token) is the product metric — median and worst both matter. Demo is split-screen: **same 4-rep set replayed to both sides** so it's fair. Left = real mock pipeline (green cue before next rep). Right = **SIMULATED +2500ms delay (not a real provider)** — same cue, 2.5 s later, orange and late on the timeline strip (white ticks = reps, green before next tick, orange after). No latency number on the right; 2500 is injected delay (`--delay-ms 2500`), not a provider measurement.

**Honest numbers (not selling):**

- Mock LLM (offline, no network, n=10, 2026-11-21): TTFT median **30.5 ms** / worst 58.2 ms, total 88.6 ms (n=10, 2026-11-21, ~13 tokens per cue, tok/s not meaningful). Tokens are `ceil(chars/4)` estimates.
- Live Kimi `moonshotai-kimi-k3.1-pro-trial` via Cerebras (2026-11-22, 16 attempts): **only 2 succeeded** — TTFT **4.37 s and 8.88 s**; 14 failed (13×429 rate limit, 1 timeout). Not demo-ready. So the honest demo uses mock; live is logged but not claimed.
- Real-person counting: **still synthetic-only.** `pytest -q` 45 passed on synthetic squat sequences (full/partial/hysteresis cases). Real clip accuracy needs a person in frame — that's the blocker, not a claim. Same with live camera FPS and audible TTS.

**For homegym folks:**

Runs headless with no hardware: `scripts/smoke_session.py --synthetic --frames 30 --headless` → PASS. Needs `models/pose_landmarker_lite.task` + `REPCOACH_POSE_MODEL_PATH` for real pose, and side-on hip-height tripod at 1.5-2 m for best landmarks (per `docs/DEMO_SCRIPT.md`). No video is committed to the repo (`*.mp4` gitignored). Setup in pinned reply.

Happy to hear what 10-word cues actually helped you — "knees out," "chest up," "sit back" — and whether a before-next-rep budget feels right for tempo work. Not asking for upvotes — just building in the open.

---
*Keep Form-not-medical line in every cross-post. ~430 words.*
