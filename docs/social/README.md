# docs/social — Heracles drafts

> **Drafts only. Never post and never automate posting.** A human reviews, verifies, and posts manually.
> No vote-asking, no engagement bait. Every claim below is traceable — see Verify section.

**Branch:** `agent/social` — owns `docs/social/` only.

## What is drafted

| File | What | Status |
|---|---|---|
| `x-thread.md` | X/Twitter thread 4-6 posts, strong first line, asset plan | draft |
| `reddit-raspberry_pi.md` | r/raspberry_pi post — portability / interfaces angle | draft |
| `reddit-fitness-homegym.md` | r/Fitness + r/homegym post — squat form / cue angle | draft |
| `reddit-ai-llm.md` | r/MachineLearning / r/LocalLLaMA style — latency budget angle | draft |
| `captions.md` | Three hook-video caption options (all keep SIMULATED label) | draft |
| `pinned-reply.md` | Short pinned reply with repo link + setup | draft |

## Global honesty rules (every post must keep)

- **Mock is real, live is not demo-ready.** Mock median TTFT **30.5 ms** (n=10, 2026-11-21 offline) vs live Kimi `moonshotai-kimi-k3.1-pro-trial` via Cerebras **TTFT 4371.9 ms & 8875.9 ms** (only 2 of 16 succeeded, 14 failed 13×429 + 1×timeout, n=2, 2026-11-22) + probe **TTFT 4426 ms / total 4470 ms (n=1, 2026-11-22T23:10Z)** (single `kimi_probe` cue, same contract). *~13 tokens per cue, so tok/s is dominated by TTFT and isn't meaningful.* Source: `site/data/latency.json`, `logs/*.jsonl` + `logs/kimi_probe.jsonl`, `docs/DEVLOG.md` 2026-11-21T21:02Z and 2026-11-22T15:57Z/23:10Z. Do not present mock as live.
- **Demo right side is SIMULATED.** Every demo visual + caption must contain literal text `SIMULATED +Nms delay (not a real provider)` where N equals `--delay-ms` (default 2500). Right side never shows a latency number — N is injected delay, not a provider measurement. Same input replayed to both sides; trace via `Heracles/compare.py:load_real_latency_stats` and `scripts/make_demo.py`.
- **Synthetic-only true positives; video1 0 false alerts.** `videos/video1.mp4` 681f 22.7s 678/681 pose 99.5% counted 3 vs 4 labeled (last incomplete at frame 681) — 0 false alerts after phase-gated 38°/4-frame/18-hold fix (was 313). True positives still synthetic only (55° lean fires once in bottom) [CHECK: faulty-rep clip not yet recorded]. Synthetic gate: `scripts/smoke_session.py --synthetic --frames 30 --headless` → PASS.
- **Form reminder, not medical.** Heracles counts reps and nudges form (≤10 words per cue); it does not diagnose, treat, or prevent injury. See a qualified professional for pain/medical concerns.
- **Tokens are estimates.** `ceil(chars/4)`, not tokenizer output.

## Asset plan (applies to all posts)

- **Primary asset:** `demo.mp4` built by `scripts/make_demo.py --clip clip.mp4 --delay-ms 2500 --out demo.mp4` (falls back to 90-frame synthetic animation if no clip). Gitignored (`*.mp4`) — generate locally, do not commit. Verify split-screen 1280×544 @30fps, left header `REAL MOCK TTFT 30ms n=39 2026-11-22`, right header `SIMULATED +2500ms delay (not a real provider)`, timeline strip (white rep ticks, green real dots, orange simulated dots, yellow playhead), 2-sec final card with median/n/date/source.
- **Fallback asset if no clip:** screenshot of `python scripts/summarize_logs.py` output + HUD photo + `pytest -q` 45 passed. No stock footage.
- **Poster image alternative:** still from demo final card cropped to 16:9 for X.

## Posting time note

- Drafted 2026-11-22. No auto-scheduling. Human posts when assets verified.
- Suggested manual windows (IST / UTC+5:30): weekday 19:00-21:00 IST for fitness/pi subs, weekday 10:00-12:00 IST for AI subs (US evening overlap). Weekends skew morning. These are suggestions only — poster confirms.
- Before any post: re-run `python scripts/summarize_logs.py` and `scripts/make_demo.py --delay-ms 2500` so left-side median/n/date are current; do not reuse stale numbers.

## Verify before posting (checklist)

- [ ] `logs/*.jsonl` median TTFT / n / date matches what draft + demo left side claim.
- [ ] Demo `delay_ms` in file header + post caption N matches actual `--delay-ms` used.
- [ ] Right side literally says `SIMULATED` and `(not a real provider)` on screen and in text.
- [ ] No latency number appears on simulated side.
- [ ] Post says mock is demo path, live not demo-ready, counting synthetic-only, form-not-medical, tokens estimated.
- [ ] No vote-asking, no "upvote/like/retweet/comment below" engagement tricks.
- [ ] Subreddit rules checked that day (see each reddit draft's "Rules to check" box) — mod rules change.
- [ ] Repo link points to correct commit/branch and setup command was smoke-tested.

## Editing rule

- Only `docs/social/**` is owned by this agent. No code, no docs outside.
