# Go / No-Go — Heracles submission (M11)

**Branch:** `feat/m10` `a2607a5` → `ce38f64` + `46e2b1f` (LICENSE) + `149763e` (OPENCLAW_EVIDENCE) + current (110 tests). `master` is `7630cf1` (Gate7 merge) — `feat/m10` is 23 commits ahead. `HANDOFF.md` still says feat/m8. Tag `v1.0-laptop` is placeholder until after Pi port (not completed, out of scope for submission); do not tag until merged and tests green.

## Submission requirements (as known from AGENTS.md + hackathon notes)

| Requirement | Status | Evidence | Remains |
|-------------|--------|----------|---------|
| Repo with README quick start, tests green | GO | `README.md` quick start generic `cd workoutgrader`, `pytest -q` 110 on feat/m10, `scripts/preflight.py` 6 checks (camera FAIL expected) | Update `AGENTS.md`/`HANDOFF.md` 45→generic at merge |
| Latency numbers traceable, mock MOCK / simulated SIMULATED labeled, no mock-as-live | GO | `site/data/latency.json` (mock n=10 + live 2/16 + probe n=1), `docs/TIMING.md` management `models.list` ~500 ms not inference, `docs/blog/post.md` TL;DR n=1, `docs/social` SIMULATED literal | `timeline.png` stale (SVG updated probe, PNG needs cairo) — not blocking SVG |
| OpenClaw usage shown | GO | `openclaw/skills/Heracles/SKILL.md` + `docs/OPENCLAW_EVIDENCE.md` 5-step repro, direct 70 ms/7 ms verified, webchat vs curl honestly noted | Webchat → `system.run` not live-demonstrated in isolated account [CHECK] |
| Cerebras + Kimi explained + availability honest | GO | `site/data/latency.json:live` 2/16 + probe n=1, `docs/DEVLOG.md` 13×429 + timeout, `x-should-retry:false` no Retry-After | — |
| Local vs AI coach distinguished | GO | `README` hero + `site` lead + blog TL;DR + captions Option A now say local 0-frame vs AI ~4.4s n=1 | — |
| Honest limitations | GO | `README` Honest limitations 6 bullets (single-clip thresholds, AI intermittency 2/16+1/1) | — |
| Secrets not committed, .gitignore covers .env/logs/takes/models/*.mp4 | GO with caveat | `git check-ignore` passes, `git ls-files` no `.env`/`videos/*.mp4`/`takes/*.mp4`, largest tracked `DEVLOG.md` 85k, `banner.png` 52k — but history on `origin/feat/m9` still has `logs/kimi_probe.jsonl` before `64d8802` (redacted) | **Caveat:** history rewrite proposed `filter-repo` before public master push |
| LICENSE + NOTICE | GO with caveat | `LICENSE` MIT 2026 holder `<TBD>` placeholder, `NOTICE.md` lists MediaPipe Apache 2.0, pose model, pyttsx3 [CHECK], fonts OFL, etc. | Fill holder name you will tell |
| Blog / social drafts not auto-posted | GO | `docs/blog/post.md` + `docs/social/*` headers “Never post” | You post |
| Demo video | **PLACEHOLDER** | `takes/review_clip.mp4` 681f laptop fallback exists locally (gitignored), `site/demo.mp4` missing | Final video after Pi port (not completed, out of scope for submission); keep placeholder links in `SUBMISSION.md` |
| Submission format / deadline | **UNKNOWN** | Not yet announced — leave blanks in `SUBMISSION.md` checklist | **You fill** |

## Verdict

**GO WITH CAVEATS** — laptop release is reproducible, honest, and traceable (110 tests, preflight 1 probe call, secrets redacted, MOCK/SIMULATED labeled, local vs AI distinguished). Caveats before public `master` push + `v1.0-laptop` tag:
1. Rewrite history to remove `logs/kimi_probe.jsonl` from `origin/feat/m9` history (or accept redacted log in history — your call).
2. Regenerate `docs/assets/timeline.png` from `timeline.svg` (needs `cairo-2.dll`; SVG is source of truth).
3. Fill `LICENSE` holder name (you will tell).
4. Fill submission form fields + deadline when announced (blanks in `SUBMISSION.md` checklist).
5. Update `docs/HANDOFF.md` / `AGENTS.md` stale 45 tests / feat/m8 at merge.

After your confirmation: merge `feat/m10` → `master`, re-run `pytest -q` + `preflight.py`, tag `v1.0-laptop`, report tag/commit. Do not start Pi port (not completed, out of scope for submission) until you say.

## Branches & merge order (proposed, not yet merged)

- `master` `7630cf1` ← `feat/m10` `ce38f64` + `46e2b1f` + `149763e` + current (23 commits): `feat/m8`/`feat/m9` already merged via `feat/m10`, includes TIMING, video1, server, HUD, probe, alert fix, demo tooling, wording/limits. **Proposed first.**
- `agent/social` 2 commits ahead diverged (15 behind) — already superseded by `feat/m10` social with n=1; **do not merge separately**.
- `agent/assets|blog|tests|review` 0 ahead — already in `master` via earlier merges.
- After merge, `git log --oneline master` will show `v1.0-laptop` tag at merge commit.

## Things only you can do

- Choose LICENSE holder name, verify third-party licenses for your LICENSE choice.
- Decide on history rewrite for `logs/kimi_probe.jsonl` (or accept redacted log in pushed history).
- Verify `takes/review_clip.mp4` frames visually (no terminals/paths, 1080p).
- Verify subreddit rules, record final demo after Pi port, post content, fill submission blanks and deadline.
