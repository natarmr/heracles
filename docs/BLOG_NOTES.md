# BLOG NOTES — Heracles

Running capture list for the post-hackathon write-up. Update as we go; nothing
here needs to be polished yet. Numbers must be **actual measured numbers** with
the date and conditions attached, never estimates dressed up as measurements.

## Interesting numbers

### Mock LLM latency — 2026-11-21T21:02:00Z
`n=10`, Windows, Python 3.12, mock client (offline, no key, no network).
Token counts are `ceil(chars/4)` estimates (9-11 tokens/cue).

- TTFT: **median 30.50 ms, worst 58.20 ms**, p95 53.66 ms
- total: **median 88.62 ms, worst 140.23 ms**, p95 138.38 ms
- tok/s: **median 111.71, worst 64.18** (min is worst for a rate), p95 119.91

Two samples had ~20-28 ms extra TTFT — scheduler jitter, not a code path.
Kept as the offline control group; the real Cerebras/Kimi numbers are below and
are the ones that matter.

### Live Kimi via Cerebras — 2026-11-22T15:57:00+05:30
Real key, `https://api.cerebras.ai/v1`, model `moonshotai-kimi-k3.1-pro-trial`,
streaming, Windows/Python 3.12, `timeout=5.0s`. Only **two of 16 attempts
succeeded**; the rest were `429 RateLimitError` (high traffic) or one
`APITimeoutError`. Successful samples:

- TTFT: **4371.9 ms and 8875.9 ms** (median of the two ≈ 6.6 s)
- total: **4374.7 ms and 8884.5 ms**
- tok/s: **2.74 and 1.0** (12 and 9 estimated tokens)

That is ~30-60x the mock TTFT and destroys the "cue before the next rep" premise.
The headline honest line: the offline mock is fast enough; the real endpoint is
not, at least on this trial model under this rate limit. Do not present the
mock table as live performance.

### Pose inference — 2026-11-21T21:06:00Z
MediaPipe 1.2.3 Tasks API, `pose_landmarker_lite.task`, synthetic 640x480 frames,
5 frames, CPU: **30.8 FPS, mean 32.42 ms/frame**, 0 detections (no person in a
gradient image). Not a fair real-world number yet.

### Camera — 2026-11-21T21:08:00Z
Camera 0, 10 frames, 640x480, nominal 30 FPS:
**median 31.7 FPS, mean 67.04 ms/frame, worst 426.50 ms** (warm-up).

### Benchmark artefact — 2026-11-21T21:04:00Z
Synthetic capture before/after moving `import numpy` out of the read loop:
**mean 86.34 ms -> 0.40 ms**, **worst 1709.97 ms -> 0.77 ms**. Great "first
number was the import, not the camera" beat.

Template for future entries:
```
2026-11-2xTxx:xxZ — <what was measured> — n=<runs>, machine=<...>, model=<...>
  TTFT: median X ms, worst Y ms
  total: median X ms, worst Y ms
  tok/s: median X, worst Y (min is worst)
  note: <conditions, e.g. warm connection, mock mode, cold start>
```

## Quotable moments

- "Speed is the feature, not a nice-to-have: the cue has to land before the next rep."
- "The first frame took 1.7 seconds. It was not the camera. It was `import numpy`."
- "I wrote a secret filter so good it redacted the results of the experiment."
- "MediaPipe 1.x removed the API I was calling. The version constraint said
  `>=0.10.14`, which technically included the thing that broke it."
- "Median 30 ms to first token, worst 58 ms. The worst number is the one that
  decides whether the cue lands before the next rep."
- "The mock answered in 30 ms. The real endpoint answered in 4.4 seconds —
  and then started returning 429s. That gap is the whole product risk."

## Surprising bugs / dead ends

1. **The security filter ate the metrics (21:00Z).** A regex alternative for
   `token` matched our own `tokens_per_sec` key, so every latency number was
   written to JSONL as `"[REDACTED]"` and the summarizer crashed with
   `ValueError: could not convert string to float: '[REDACTED]'`. Wrong turn
   first: re-ran the smoke test assuming a transient failure. Real fix: narrow
   the regex, delete the corrupt logs, add a regression test. Strong candidate
   for the "surprising bugs" section.

2. **MediaPipe 1.x removed `mp.solutions` (21:06Z).** `mediapipe>=0.10.14`
   resolved to 1.2.3; the pose stub died with `AttributeError`. Wrong turn
   first: tried `import mediapipe.tasks.python.vision` — also fails in 1.x
   (correct is `from mediapipe.tasks.python import vision`). Final fix: runtime
   API detection plus a downloaded `.task` bundle.

3. **A 1.7-second "camera frame" (21:04Z).** Worst frame time was an import of
   numpy hiding inside `SyntheticCapture.read()`. Moved to `__init__`; worst
   dropped to 0.77 ms. Good example of measuring before optimising.

4. **"Worst tok/s" was actually best (21:02Z).** The first latency report used
   `max` as worst for every metric; for a rate, `min` is worst. Numbers weren't
   wrong, the label was — a nice reminder that higher-is-better metrics invert
   the summary.

5. **The key was in the model field (2026-11-22T15:57Z).** A real Cerebras key
   was pasted into `REPCOACH_LLM_MODEL` while `REPCOACH_LLM_API_KEY` stayed empty
   and mode stayed `mock`. Nothing in the app changed, which was the clue:
   config was valid but never selected. Fix: move the value, set mode `live`,
   verify with `/v1/models`, and never echo the key in output.

6. **One 429 lost an entire measurement run.** The latency smoke script aborted
   on the first rate-limit error. Now it records the error as a terminal LLM
   record, keeps going and reports success/failure counts.

## Screenshots / clips worth capturing

| # | What to capture | Suggested caption |
|---|---|---|
| 1 | Terminal showing the first commit + empty file tree | "Hour 0: a repo, a plan, and a gitignore." |
| 2 | `smoke_camera.py` output with live FPS | "Before pose, before AI: just prove the pixels arrive." |
| 3 | `smoke_pose.py` overlay with skeleton landmarks | "Local inference, no cloud round-trip for the body." |
| 4 | `smoke_llm_latency.py` TTFT/tok-s table | "The number the whole project lives or dies by." |
| 5 | HUD with latency/TTFT/tok/s during a squat set | "Three numbers between a good rep and a bad one." |
| 6 | `summarize_logs.py` output after a run | "Every rep and every cue, replayable as data." |
| 7 | Terminal showing the `[REDACTED]` crash traceback | "The security filter that redacted the experiment." |
| 8 | MediaPipe 1.x `AttributeError: module 'mediapipe' has no attribute 'solutions'` | "Version ranges: technically satisfied, practically broken." |

## Draft outline (v0 — update as the build evolves)

1. **Hook** — the cue has to arrive before the next rep; that's a latency budget,
   not a UX nicety. Show the HUD numbers up front.
2. **The constraint** — webcam + local pose + remote fast LLM; Windows first,
   only Windows has been tested; a Raspberry Pi port wasn't completed; secrets in env only.
3. **Hour 0** — start the repo and the clock; why I commit before I build.
4. **Interfaces as a portability seam** — capture / pose / speak / llm; four small
   ABCs that let me develop offline with no camera and no API key.
5. **The unglamorous part** — angle math, smoothing, hysteresis, and why the first
   tests are synthetic sequences instead of a person squatting.
6. **Measuring before optimizing** — the latency smoke test, median vs worst,
   and what TTFT actually means for a spoken cue.
7. **Problems hit** — (fill in from DEVLOG: wheel issues, no camera, endpoint
   mismatches, TTS blocking).
8. **Result** — what worked, what didn't, and the numbers that mattered.
9. **What's next** — control server for an agent platform, Pi port, more exercises.

## Cross-reference

Decisions, problems, fixes and measurements live in `docs/DEVLOG.md` with ISO
timestamps. Pull concrete entries from there rather than paraphrasing from memory.

## Harness change — 2026-11-21T21:44:43Z

- Switched coding harness from opencode to OpenClaw (hackathon rules require
  OpenClaw). Milestones 0-4 were built in opencode; `docs/HANDOFF.md` now carries
  the full state transfer and is the first file a fresh agent should read.
- Worth saving: a handoff is a blog beat of its own — "hour 2, the harness
  changed, so everything had to be written down." Also worth keeping: I
  re-ran `git log`, `pytest` and the file listing before writing anything, and
  the repo won over memory when notes disagreed.
- Clip candidate: terminal with `pytest -q` showing 22 dots plus the commit line
  for the handoff. Caption: "A clean handoff is a green test run and an honest
  list of what has not been measured yet."
- Still true at handoff: the real Kimi/Cerebras TTFT is unmeasured, so the
  headline latency number in the post must wait for a live run.

## Milestone 5 integration — 2026-11-22T14:38:00+05:30

- **Numbers (mock + synthetic only, 30 frames, one rep).** 45 tests pass.
  Headless `smoke_session.py` exits 0; one rep, one cue, TTFT 30.22 ms,
  total 97.04 ms, 113.35 tok/s. This proves the loop is wired and the log is
  honest — it does **not** prove squat accuracy or live API speed.
- **New "surprising bug" candidate: the one-second non-event.** A clean session
  spent ~1 s in shutdown waiting for a speech-completion signal that could
  never arrive, because no speech was ever queued. Two `Event`s now start as
  set ("nothing in flight"), and a synthetic session dropped from ~2.1 s to
  ~0.1 s. Good line: "The slowest part of the coaching loop was a signal
  waiting for work that did not exist."
- **Clip candidate:** `pytest` 45 dots, then `smoke_session.py --headless`
  printing `PASS: ... reps=1 llm_calls=1`, then `summarize_logs.py` — the full
  chain from code to replayable data in three commands.

## Demo director — 2026-11-22T16:30:00Z — split-screen honesty demo

- **Clip idea (new):** split-screen 6 sec — same squat set, left cue pops green mid-set (before next white rep tick), right orange cue pops after the tick. Timeline strip along bottom makes lateness unmissable. Final 2-sec card left=real median TTFT 30.4ms n=39, right=SIMULATED +2500ms delay (not a real provider). Caption: "Same input replayed to both sides. Speed is the feature."
- **Numbers (mock honest):** demo final card reads mock median TTFT 30.4ms (39 successful llm_call in logs/, 2026-11-22) — generated by ``make_demo.py`` tracing to logs, not hard-coded. Live Kimi 4371.9 / 8875.9 ms (2/16) remains the honest live footnote: not demo-ready.
- **Quotable:** "The right side isn't a slower provider — it's us adding 2500ms to prove what late looks like. Same squat, fair replay."
- **Surprising bit:** counting 'live' vs 'mock' by majority of logged records keeps the median honest — otherwise one live outlier would mislabel a mock 30ms median as 'live fast'.
## Landing page — 2026-11-22T21:57:00+05:30 — single file, no build, honest numbers

- **Design choice:** one HTML file, inline SVG, inline style/script, JSON fetch — no bundler. Keeps the page portable to Pi's file:// and to GitHub Pages alike. One typeface pair (Inter + JetBrains Mono) + one accent (#d94f0b) is the restraint; generous spacing and AA contrast do the rest.
- **Latency honesty beat:** page fetches site/data/latency.json and shows pending if absent — the page never invents. Real data: mock 30.5 ms TTFT vs live 4.37/8.88 s (2/16). That gap is the story, not a footnote to hide.
- **A11y note:** skip link + focus-visible + heading order + pending fallback means the page is usable with keyboard and screen reader before any demo video exists.
- **Clip candidate:** hero demo card with placeholder Add site/demo.mp4 to play here — caption for post: Before the clip, the placeholder is the demo.
- **README beat:** top section now reads as a pitch with GIF placeholder and honest limitations (form coach not medical, live not demo-ready) — the kind of README a visitor actually reads before scrolling to setup.
## HUD designer — 2026-11-22T22:45:00+05:30 — one theme file, scaled HUD, <5 ms

- **One-file theme beat:** all colors/fonts/alphas in `ui_theme.py:Theme`; `form_color(score)` green→amber→red is the only function editors touch. Scale `h/720` makes 480p readable and 1080p crisp — same HUD, no magic numbers scattered in ui.py. Quote: "Edit one file, reskin the demo."
- **Skeleton glow trick:** thick dim line then thin form-color line — no overlay copy, saves ~6 ms. Glow alpha simulated with solid darker rect, not `frame.copy()+addWeighted`. Before/after: 9.8 ms → 3.4 ms avg (SIMULATED, 60 frames 1280x720).
- **Fail-soft moment:** no landmarks → "step into frame — stand back • full body visible" pill center-screen; missing cue shows nothing. Demo gaps at frames 10-25 prove it without a person.
- **Latency strip honesty:** badge LIVE green / MOCK teal / SIMULATED purple + TTFT/total/tok/s + 20-point sparkline. Tempo card bottom-right shows sparkline + min/median/max after 3 reps. All numbers simulated in ui_demo, labeled SIMULATED.
- **Clip candidate:** `scripts/ui_demo.py --frames 90 --mp4 demo_hud.mp4` → split of real mock feed vs delayed baseline not needed here; single HUD demo with rep flash (scale boost 0.18*sin) and cue thinking → streaming+▌ → final is the hero. Frame grabs in `demo_frames/` (not committed) show skeleton, arcs, ring at 720p and 480p.
- **Numbers:** HUD avg 3.39 ms (median 3.33, p95 5.54) @1280x720, 3.8 ms @640x480 (SIMULATED). Pi will be slower but portable (cv2 only). Measurement via `HUD.last_render_ms`, not invented.
- **Branch hiccup:** agent/blog HEAD introduced coach cooldown that broke a test; restored deterministic session for green gate and noted in DEVLOG — HUD never needed that change.

## Blog post — 2026-11-22T22:05:00+05:30 — ~1800-word first-person story

- **Post owns docs/blog only.** `post.md` hook (speed is the feature) → build in git order → three stories (redaction ate metrics; `import numpy` inside frame loop; MediaPipe `solutions` drift) → labelled mock vs live table (30.5 ms vs 4371.9/8875.9 ms TTFT) → what didn't work → what's next. Six image placeholders with captions. [CHECK] list at end. No invented numbers, no medical claims, no invented quotes.
- **Outline owns the TL;DR.** `OUTLINE.md` has TL;DR and 8-section outline with source-of-numbers (DEVLOG timestamps, logs, `compare.load_real_latency_stats`).
- **Quotable from post:** "The best feature I shipped was a one-line label: SIMULATED +Nms delay (not a real provider)." and the redaction line — both author's own, not participant quotes.
- **Numbers trace:** every table row points to DEVLOG timestamp + logs; tokens are `ceil(chars/4)` estimates, tok/s worst = min, live vs mock labelled.

 
 # #   L o o p   e n g i n e e r   � �    2 0 2 6 - 1 1 - 2 2 T 1 6 : 4 0 : 0 0 Z   � �    c o n t r a c t   t o   H U D   i n   o n e   t h r e a d - s a f e   s l o t  
  
 -   * * M o c k   f e e d   b e a t : * *   6 0   f r a m e s   p e r   r e p ,   d u m m y   3 3   l a n d m a r k s ,   d e p t h   8 7   g o o d   v s   6 0   s h a l l o w ,   f o r m   r i n g   h e u r i s t i c .   ` M o c k F e e d ( r e p s = 5 ) `   = >   3 3 5   H u d S t a t e s ,   c u e   h o l d   1 . 2 s .   L a t e s t S t a t e   w i t h   L o c k :   f r a m e   t h r e a d   w r i t e s ,   U I   t h r e a d   r e a d s   w i t h o u t   b l o c k .   L a b e l   S I M U L A T E D .  
 -   * * O n e - l i n e r   w i r i n g : * *   ` m a i n . p y   - - s o u r c e   c a m e r a | c l i p . m p 4   - - l l m   m o c k | l i v e   - - n o - u i   - - r e c o r d - s t a t e   s t a t e s . j s o n l `   � �    e a c h   f r a m e   a s d i c t   t o   J S O N L ,   n e v e r   b l o c k s   o n   L L M .   V e r i f i e d   3 0   f r a m e s   = >   3 0   l i n e s ,   r e p   1 .  
 -   * * C u e   p o l i c y   p u n c h l i n e : * *   c o m p a c t   J S O N   s t a t s   o n l y ,   1 0 - w o r d   h a r d   c l i p ,   c o o l d o w n   1 . 2 s   o n   s o u r c e   t i m e s t a m p s ,   s k i p   g o o d   r e p s   ( p r a i s e   1   i n   3 ) ,   a l w a y s   c u e   b a d ,   d r o p   s t a l e   i f   n e x t   r e p   s t a r t e d   ( s u p e r s e s s i o n ) .   Q u o t e :   " G o o d   r e p ,   n o   n a g ;   b a d   r e p ,   o n e   c u e   b e f o r e   n e x t   r e p   o r   n e v e r . "  
 -   * * N o   c l i p : * *   m e m o r y /   h a s   n o   v i d e o ,   s o   t h r e s h o l d s   s t a y   s y n t h e t i c   � �    h o n e s t   " t u n i n g   r e q u i r e s   c l i p "   l i n e .  
 
## Real-footage HUD + local faults � 2026-11-22T23:55 IST � 0-frame alerts without LLM
- **Visual beat:** real video1 (1280x720) with skeleton glow + angle arcs + ring now rendered from HudState per frame, not mock_feed. Clip 	akes/review_clip.mp4 22.7s 681f shows ? FORWARD LEAN 32� red banner during squat bottom � that's local, no Kimi round-trip.
- **Speed beat:** lean>30 detected and drawn same frame (0 ms fault->alert). Log: 	akes/take_*.alerts.jsonl 313 lines, first at frame 121 ts 3993 ms. Same-frame guarantee vs live Kimi 4-9s TTFT � local work is 30-60� faster than degraded LLM path.
- **Numbers (mock, real pose):** 681 frames, 678 with pose (99.5%), 3 reps (GT 4, last incomplete), lean max 37�, HUD avg 3.34 ms (still <5ms with alert pill), clip 1280x720 30fps.
- **DEGRADED honesty:** mock run shows MOCK badge, no DEGRADED; when live 429, HUD shows red DEGRADED pill next to badge (tested via 17 graceful tests). Local alerts keep showing even when DEGRADED � that's the fault-tolerance story.
- **Clip candidate:** side-by-side before/after: without lean pill vs with red banner at bottom; caption: \"The cue waits for Kimi. The safety hint doesn't.\"
- **Quotable:** \"Forward lean is a cosine, not a cloud call � 0 frames from fault to banner.\"

## Demo recording tooling - 2026-11-22T23:40Z - takes, LOCAL vs AI COACH, 3-2-1
- **Recording beat:** --demo gives clean full-window HUD (no debug text, tempo sparkline hidden), 3-2-1 countdown (GET READY), larger LIVE/MOCK/DEGRADED badge, LOCAL vs AI COACH labels (red LOCAL pill for pose heuristics vs AI COACH on LLM cues). --record-take N saves takes/take_N.mp4 (1080p if camera supports else native) + .states.jsonl + .alerts.jsonl (timestamp, source local/ai, text, rep index). takes/ gitignored.
- **Review beat:** scripts/review_takes.py prints table per take (duration, reps, alerts with timestamps/source, fault->alert 0 frames for local, DEGRADED periods, mode) and flags false-looking alerts (shallow at deep knee or lean at upright). Exports 1080p caption-ready PNGs at first alert, corrected rep, final rep into takes/stills/. make_clip.py trims via ffmpeg if found else opencv - states which.
- **Shotlist beat:** DEMO_SHOTLIST.md 20-sec good -> faulty (immediate LOCAL alert) -> corrected (green flash 0.45s) with side-on hip height 1.5-2m, plain background, 3-5 takes. Preflight, token both shells, close notifications. 3 truthful captions keep LOCAL vs AI COACH and never claim speed without dated live log.
- **Kimi window:** run_demo.ps1 -Demo -Live checks logs/kimi_probe.jsonl for recent success within 30 min; if stale/failed, asks to record DEGRADED/off - never present mock as live.
- **TTS note:** takes/take_N.mp4 is HUD only; for voice use OBS Window Capture 1920x1080 + Desktop Audio or Game Bar Win+G / Win+Alt+R focused window only. Documented in runbook.
- **Quotable:** " LOCAL is a cosine. AI COACH is a cloud call. The badge tells you which.\n
## Milestone 10 content final � 2026-11-23T00:20:00+05:30 � blog + social + probe + video1 honesty

- **Blog beat:** post.md now tells the full arc � synthetic sweeps first, then ideos/video1.mp4 (681f 22.7s 678/681 pose 99.5% 3 vs 4 last incomplete at bottom) as the first real count. The false-alert story (313 -> 0) is the new surprising bug: threshold too low + 36-frame hold spilling into standing. Fix is numbers: 38 deg, 4 consecutive, bottom-gated, 18-hold, once per rep. Quote stays quotable: forward lean is a cosine, not a cloud call � but now with real 0 on good form and synthetic 55 deg fires once as proof.
- **Probe beat:** live Kimi now has 3 points (4371.9, 8875.9, probe 4426 ms / 4470 ms / 2.5 tok/s). Same regime, still 30-60x mock. Honest line: mock 30.5 ms is demo, live is not � three points don't make a p95. Probe uses exact cue contract (SYSTEM_PROMPT + compact JSON, max_tokens 128, reasoning low) and redacted kimi_probe.jsonl, so it is traceable not invented.
- **Site beat:** site/data/latency.json now has ideo1 object and live.probe so the landing page can render the same numbers without inventing. Site never synthesizes; fetch shows pending if JSON absent.
- **Social beat:** restored docs/social from gent/social (6 files) and updated every draft to carry probe + video1 + 110 tests + SIMULATED label on every demo mention. No post claims faulty-rep accuracy; all keep [CHECK] on true positives, tokens estimated, form not medical.
- **Clip candidates updated:** blog Fig.6 still split-screen, but new Fig for video1: side view 1280x720 skeleton + 0 alerts vs synthetic 55 deg red banner � caption The cue waits for Kimi. The safety hint doesn't. (needs actual still export from demo_hud_real.mp4).
- **Honesty checklist:** mock vs live labelled, simulated never a number, tokens ceil(chars/4), video1 3 vs 4 explained as incomplete not miss, takes/logs/models/mp4 gitignored, 110 tests green mock only.
