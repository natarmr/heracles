# Hook video — three caption options (draft, do not auto-post)

> All three keep the literal `SIMULATED +Nms delay (not a real provider)` label.
> No vote-asking, no engagement tricks. Every claim traceable.
> Final demo is laptop take `takes/take_2.mp4` (live Kimi, 681f, instant local alerts + AI coach layer, Kimi cues 1.42 s & 3.26 s on that take, n=1 each, 2026-11-22T18:18Z, Kimi intermittently unavailable 2/16+1/1). Clip: `demo.mp4` from `scripts/make_demo.py --clip clip.mp4 --delay-ms 2500 --out demo.mp4` (or synthetic fallback) is old simulated split-screen; final laptop take is the submission demo. Verify N, median, n, date before posting.

## Option A — short + honest (for X / Reels / Shorts)

Speed is the cue — local alerts are 0-frame (before next rep); AI coach Kimi ~4.4s (n=1 on 2026-11-22, probe 4.43s n=1) is not before next rep under rate limits.

Left = REAL MOCK TTFT 30ms n=39 2026-11-22 lands mid-set. Right = SIMULATED +2500ms delay (not a real provider) lands after the rep. Same squat set replayed to both sides.

Heracles: webcam → local pose → ≤10-word cue. Mock 30.5 ms median (n=10, local meets budget); live Kimi 4.4/8.9 s (2/16, n=2) + probe 4.43 s (n=1 on 2026-11-22) not demo-ready (not before next rep). Real clip video1 681f 22.7s 3 vs 4 (last incomplete) 0 false alerts after fix — true positives synthetic only [CHECK]. Form reminder, not medical advice.

**On-screen text in clip must show:** left `REAL MOCK TTFT 30ms n=39 2026-11-22` + right `SIMULATED +2500ms delay (not a real provider)` + timeline (green before tick, orange after). Final 2-sec card bakes same numbers from `logs/*.jsonl`.

## Option B — with live honesty (for Reddit cross-post / LinkedIn)

Same 4-rep squat, split-screen, fair replay.

Left: Heracles mock pipeline median 30.5 ms TTFT (10 runs, worst 58.2 ms, n=10, 2026-11-21) — cue lands during next descent. *~13 tokens per cue, so tok/s is dominated by TTFT.* Right: SIMULATED +2500ms delay (not a real provider) — same cue 2.5 s later, lands after next rep. Timeline: green dot before next white tick vs orange after.

Live Kimi `moonshotai-kimi-k3.1-pro-trial` via Cerebras measured TTFT 4.37 s & 8.88 s (n=2 of 16, 2026-11-22, 13×429 + 1×timeout) + probe TTFT 4.43 s / total 4.47 s (n=1, 2026-11-22T23:10Z) — still 30–60× mock, not demo-ready, so mock is the honest demo path. *tok/s not meaningful for ~13 tokens.* Real clip video1 681f 3 vs 4 (last incomplete) 0 false alerts after 38°/4-frame fix; true positives synthetic only [CHECK]. Form reminder, not medical.

Build: `scripts/make_demo.py --delay-ms 2500`. Numbers from `site/data/latency.json` + `logs/*.jsonl`.

## Option C — builder voice (for project page / demo site)

The cue has to land before the next rep. That's the whole product.

Heracles 20-sec split-screen: sloppy rep → instant cue → corrected rep. Left green cue (REAL MOCK) pops mid-set. Right orange cue (SIMULATED +2500ms delay, not a real provider) pops late — same input, visibly after. Bottom timeline makes lateness unmissable.

Measured: mock 30.5 ms TTFT vs live 4-9 s (2/16 + probe 4426 ms). Until live hits the budget, mock is the demo — and we label simulation every time. Real clip video1 681f 0 false alerts (was 313) after fix. 110 tests, headless gate `smoke_session.py --synthetic --frames 30 --headless` → PASS.

Repo in pinned reply. `site/index.html` renders `site/data/latency.json` live.

---

## Asset + verify for all three

- **Asset:** `demo.mp4` 1280×544 @30fps, 90+60 frames (90 set + 60 final card). Synthetic fallback renders gradient + moving bar simulating depth — must label synthetic if used with no real clip. Gitignored.
- **Verify before posting (all options):**
  - [ ] `N` in caption = `N` in demo right header = `--delay-ms` (2500 default)
  - [ ] Right side header + final card literally contain `SIMULATED` + `(not a real provider)`
  - [ ] Left median/n/date = `load_real_latency_stats` on current `logs/` (re-run `make_demo.py` to bake)
  - [ ] No latency number on simulated side beyond N as injected delay
  - [ ] Form-not-medical, tokens estimated, synthetic-only counting stated
  - [ ] Alt text on upload describes timeline for accessibility

## Which to use when

- **A** when video autoplays muted (needs shortest text on screen, honesty in post).
- **B** when audience expects full provenance (fitness + Pi subs that welcome detail).
- **C** when posting from builder account / site hero — pairs with `docs/DEMO_SCRIPT.md` shot list (0-3 hook, 3-7 sloppy, 7-10 real cue, 10-14 simulated late, 14-18 corrected, 18-20 payoff card).
