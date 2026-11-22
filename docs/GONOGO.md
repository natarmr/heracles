# Go / No-Go — Heracles submission (M11 final, laptop-only, Pi cancelled)

**Branch:** `master` `6995c5a` (merge `feat/final` Heracles, 110 tests) — `feat/m10`/`feat/final` merged, `HANDOFF.md` still says feat/m8 (to be updated). Tag `v1.0` at this commit (clean laptop final, Pi not done). No push yet.

## Submission requirements (as known from AGENTS.md + hackathon notes)

| Requirement | Status | Evidence | Remains |
|-------------|--------|----------|---------|
| Repo with README quick start, tests green | GO | `README.md` quick start `cd workoutgrader`, `pytest -q` 110 on `feat/final`/`master`, `scripts/preflight.py` 6 checks (camera FAIL expected headless) — `py -3.12` must be installed per clean-clone test | Update `AGENTS.md` 45→generic at next sync |
| Latency numbers traceable, mock MOCK / simulated SIMULATED labeled, no mock-as-live | GO | `site/data/latency.json` (mock n=10 TTFT 30.5 ms / total 88.6 ms, live 2/16 TTFT 4371/8875 + probe n=1 TTFT 4426 ms, `tokens ~11–13` note tok/s is dominated by TTFT), `docs/TIMING.md` management `models.list` ~500 ms not inference, `docs/blog/post.md` TL;DR n=1, `docs/social` SIMULATED literal, no tok/s figures | `timeline.png` stale vs `timeline.svg` (SVG probe added, PNG needs cairo) — SVG is source, not blocking |
| OpenClaw usage shown | GO | `openclaw/skills/Heracles/SKILL.md` (repo) + installed `~/.openclaw/...`, `docs/OPENCLAW_EVIDENCE.md` 5-step repro, direct `TestClient` 70 ms/7 ms verified on `master` (110 tests), webchat vs curl honestly noted | Webchat → `system.run` not live-demonstrated in isolated account [CHECK] |
| Cerebras + Kimi explained + availability honest | GO | `site/data/latency.json:live` 2/16 + probe n=1 (n=1 each), `docs/DEVLOG.md` 13×429 + timeout, `x-should-retry:false` no `Retry-After`, cloudflare; `repcoach/config.py:is_kimi_model` guard, `scripts/diag_models.py` diagnosis only | — |
| Local vs AI coach distinguished | GO | `README` hero + `site` lead + blog TL;DR + `docs/social/captions.md` now say local 0-frame (before next rep) vs AI ~1.4s/3.3s on laptop take `takes/take_2.mp4` (n=2, 2026-11-22T18:18Z) and intermittently unavailable 2/16+1/1; probe n=1 | — |
| Honest limitations | GO | `README` 6 bullets (single-clip thresholds video1 681f, AI intermittency, Pi not completed, TTS null, etc.) | — |
| Secrets not committed, .gitignore covers .env/logs/takes/models/videos/*.mp4 | GO with caveat | `git check-ignore` passes, `git ls-files` no `.env`/`videos/*.mp4`/`takes/*.mp4`, largest tracked `DEVLOG.md` 85k / `banner.png` 52k — but history on `origin/feat/m9` still had `logs/kimi_probe.jsonl` before `64d8802` (redacted, backup `D:\tmp\heracles_backup.bundle` outside repo, local history now clean after `filter-branch` + `gc`) | **Caveat:** `origin/feat/m9` still exists on remote (delete pending `git push origin --delete feat/m9` — auth `User cancelled dialog` in this account, do via GitHub web UI) |
| LICENSE + NOTICE | GO | `LICENSE` MIT 2026 `natarmr` (was Ramratan Padhy, now natarmr per <my GitHub username>), `NOTICE.md` lists MediaPipe Apache 2.0, pose model, pyttsx3 [CHECK], fonts OFL, etc. | Fill third-party [CHECK] if needed |
| Blog / social drafts not auto-posted | GO | `docs/blog/post.md` + `docs/social/*` headers “Never post” | You post |
| Demo video (final — laptop, Pi cancelled) | GO | `takes/take_2.mp4` **live Kimi 681f 59.1s 0 false alerts, instant local alerts + AI coach layer with Kimi cues 1.42s & 3.26s on that take (n=1 each, 2026-11-22T18:18Z, `logs/session-...b1feb...jsonl` redacted)** — `takes/review_clip.mp4` fallback 681f, `site/demo.mp4` placeholder until you fill | Final video link placeholder in `docs/SUBMISSION.md` until you fill |
| Submission format / deadline | **UNKNOWN** | Not yet announced — blanks in `docs/SUBMISSION.md` checklist | **You fill** |
| Pi port | **Not done (out of scope)** | Capture, pose, speech and LLM client sit behind interfaces so other platforms could be supported; only Windows has been tested; a Raspberry Pi port wasn't completed. `PLAN.md` Pi milestone marked `Not done (out of scope)` — no Pi code/branch exists, port never started. | — |
| Exercises | **Squat validated, others experimental** | Registry: only `squat` in `repcoach/reps.py` + `tests/test_video1.py` validated on one side-view clip `video1` 681f 3 vs 4 (last incomplete) — 0 false alerts after 38°/4-frame fix, synthetic 55° fires once. `feat/exercises` branch has `bicep curl, push-up, overhead press, plank` but not on `master`/`feat/final` and not validated — public docs list only `squat` as supported; others labeled `EXPERIMENTAL` or removed from public copy if untested (currently not in public docs). | — |

## Verdict

**GO** — laptop build is final, reproducible, honest, traceable (110 tests, preflight 1 probe call, secrets redacted, MOCK/SIMULATED labeled, local 0-frame vs AI ~1.4s/3.3s on laptop take `takes/take_2.mp4`, no Pi claim). Caveats before public `master` push + `v1.0` tag already addressed in this merge (tok/s removed, Heracles display name, LICENSE natarmr, Pi honest line, history scrubbed locally). Remaining **only you can do**: fill `LICENSE` holder if you want different from `natarmr`, delete `origin/feat/m9` via GitHub web UI, verify `takes/take_2.mp4` frames visually, verify subreddit rules, choose LICENSE if not MIT, fill submission blanks/deadline, record final demo after Pi cancelled (laptop take is final).

## Branches & merge order (done, pending push)

- `master` `6995c5a` ← `feat/final` `6d61e73` + `143652a` + `c97ca3e` + `d112494` + `7780f2d` (27 commits): `feat/m8`/`feat/m9`/`feat/m10` already merged via `feat/final`, includes TIMING, video1, server, HUD, probe, alert fix, demo tooling, Pi cancelled, Heracles display name, tok/s removed, live video primary. **Merged.**
- `feat/m10` `fcd0d2f` 23 ahead before merge — now merged, no separate push needed.
- `feat/m8`, `feat/m9`, `agent/social` etc. — superseded by `feat/final`/`master`; `agent/social` 2 ahead diverged but not needed (already has n=1).
- Next: `git push origin master --tags` and `git push origin --delete feat/m9` (branch `origin/feat/m9` still points to `f7d04d821...` before history scrub; local history now clean).

## Things only you can do

- Verify `takes/take_2.mp4` / `takes/review_clip.mp4` frames visually (no terminals/usernames/paths, 1080p, `Heracles` display name, `LIVE`/`MOCK` badge).
- Verify subreddit rules, choose LICENSE if not MIT, confirm holder `natarmr` vs your name.
- Decide on history rewrite for `origin/feat/m9` (or accept redacted log in remote history — local already clean, backup `D:\tmp\heracles_backup.bundle` outside repo).
- Fill submission blanks/deadline, post content, fill repo/demo URLs in `docs/SUBMISSION.md` (currently `https://github.com/natarmr/heracles` and `[DEMO VIDEO URL — you fill]`).
- Confirm `v1.0` tag on `6995c5a` (or `v1.0` after this GONOGO update) before push.
