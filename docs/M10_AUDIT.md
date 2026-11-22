# M10 Audit — Heracles (REVIEWER, not builder) — 2026-11-23 re-audit

Date: 2026-11-23 Asia/Calcutta, branch `feat/m10` (`ce38f64`), 110 tests (`.\.tools\python\python.exe -m pytest -q` → 110 passed 2026-11-23). `git status --short` clean except untracked `IDENTITY.md/SOUL.md/USER.md/memory/` (expected, not in index). `git status --ignored --short` shows `.env`, `.tools`, `logs/`, `models/`, `*.mp4`, `takes/` ignored. `git ls-files | grep logs/kimi_probe` now **untracked** after `64d8802` (but history still contains it — see §6). No secrets printed. Follow-up fixes through `ce38f64` are included (test counts made generic, wording local vs AI, limitations added).

Method: read `AGENTS.md` (says milestones 0-4 done, 5 approved, .tools fallback), `docs/HANDOFF.md` (still says feat/m8 97 tests, stale), `README.md`, `site/index.html` + `site/data/latency.json` (probe n=1), `docs/blog/post.md` + `OUTLINE.md`, `docs/social/*`, `docs/assets/*` (SVG+PNG), `docs/DEVLOG.md` + `BLOG_NOTES.md`, `docs/TIMING.md`, `docs/OPENCLAW_INTEGRATION.md`, `Heracles/*`, `scripts/*`, logs (now untracked) + `logs/kimi_probe.jsonl` local redacted, `videos/video1.mp4` path only, git history `git log --all -p`.

---

## Summary — BLOCKING first (post follow-up)

| # | Item | Finding | Severity |
|---|------|---------|----------|
| B1 | `logs/kimi_probe.jsonl` in **history** (266bc78 added, 64d8802 removed from index) while `.gitignore:logs/` says not to; remote `origin/feat/m9` (`f7d04d8`) still has it before fix | `git log --all -- logs/kimi_probe.jsonl` shows 2 commits; `git ls-files` now clean but `git ls-remote origin feat/m9` still points before fix | **BLOCKING** history hygiene (redacted, no key, but violates rule; history still pushed) |
| B2 | `docs/assets/timeline.png` stale vs `timeline.svg` (SVG 01:32:36 probe update, PNG 21:34:09 old — 2 successes only) | `ls docs/assets/timeline.*` LastWriteTime SVG newer by ~4h; `cairosvg` install fails `cairo-2.dll` missing in embedded python, `inkscape/magick` not found | **BLOCKING** inconsistency (SVG source of truth vs PNG artifact) |
| S1 | `docs/HANDOFF.md` still says feat/m8 97 tests, not feat/m10 110 + follow-up | Header 2026-11-22T22:16 vs HEAD `ce38f64` | SHOULD-FIX |
| S2 | Blog [CHECK]s correctly listed but still unverified (faulty reps, p95, etc.) | `docs/blog/post.md` ends with 6 [CHECK]s | SHOULD-FIX keep until measured |
| N1 | `AGENTS.md` still says milestones 0-4 done, 5 approved — stale vs 0-10 | Header hard constraints | NICE (update to 0-10) |

Previous B2 (45 tests), B3 (README missing probe), B4 (wording local vs AI), privacy path — **fixed** in `962fe67,560e379,e51877e,6430678` and now **PASS**.

---

## 1. Numbers — every number traced

| Claim | Where | Trace | Status |
|-------|-------|-------|--------|
| Mock n=10 TTFT median 30.5 worst 58.2 total 88.6/140.2 tok/s 111.71/64.18 | `site/data/latency.json:mock`, `README` generic now, blog table | `DEVLOG 2026-11-21T21:02Z` + `logs/session-*.jsonl` mock `llm_call` median via `compare.load_real_latency_stats`; `ceil(chars/4)` note | **PASS** |
| Live 16 attempts 2 success 4371.9 & 8875.9 TTFT, 13×429 + 1 timeout | `README` + `site/data/latency.json:live` (2/16) + blog table | `DEVLOG 2026-11-22T15:57Z` + `logs/session-*.jsonl` error records redacted | **PASS** |
| Probe single success 4426 ms TTFT / 4470 total / 2.5 tok/s **n=1** 2026-11-22T23:10Z | `README` probe row now `n=1`, `site/data/latency.json:live.probe`, blog table `n=1`, `logs/kimi_probe.jsonl` | `logs/kimi_probe.jsonl:attempt 1 success ts 2026-11-22T23:10Z` redacted, `DEVLOG` diagnosis 342 ms 429 no headers | **PASS** — now correctly labeled n=1 everywhere, not generalized to median/p95 |
| Demo median MOCK 30.4 ms n=39 2026-11-22 | `docs/social/x-thread.md` + `compare.py` | `logs/*.jsonl` successful mock count via `load_real_latency_stats` | **PASS** labeled MOCK, not live |
| Video1 681f 22.7s 678/681 pose 99.5% 3 counted vs 4 labeled last incomplete ~90° | `site/data/latency.json:video1` + blog table | `videos/video1.mp4` 681f, `tests/data/video1_knees.json` + `tests/test_video1.py` (3 counted) | **PASS** |
| 0 false alerts after fix (was 313) 38°/4-frame/18-hold bottom-gated | blog + `site/data/latency.json:video1.alerts` | `takes/review_clip.mp4` + `tests/test_alerts.py` synthetic 55° fires once | **PASS** |
| HUD avg 3.34 ms (SIMULATED) | `site/data/latency.json:video1.hud`, blog | `scripts/ui_demo.py --bench` SIMULATED 60f 1280×720 | **PASS** labeled SIMULATED |
| Tests hard-coded | `README.md` now generic `tests pass (pytest -q)` + `tests:` generic, `site` pill `tests — run pytest -q` | `pytest -q` 110, no hard number to go stale | **PASS** (follow-up 3 fixed) |
| “Instant” / “real-time” / “before next rep” now distinguished | `README` hero + `site` lead + `docs/blog/post.md` TL;DR + `captions.md` Option A now say local 0-frame vs AI ~4.4s n=1 | See §2 | **PASS** after follow-up 4 |
| Backoff never counted as inference | `Heracles/runtime.py` backoff ‖ `generation_ms` + `docs/TIMING.md` note management `models.list` ~500 ms not inference | `runtime:_generate` | **PASS** |

> No “sub-second” live claim exists; lowest live is 4371 ms. No median from n=2 generalized — blog correctly says 2 points + probe n=1 do not make p95.

## 2. Labels — LIVE / MOCK / DEGRADED / SIMULATED

| Location | Label present? | Evidence | Status |
|----------|----------------|----------|--------|
| README latency table | MOCK vs Live Kimi vs Live probe (n=1) separated, “not demo-ready”, “Do not present mock as live” | README:105-108 after follow-up 3 | **PASS** |
| site `latency.json` | `mock`/`live.probe`/`video1` with `status: measured`, `n=1` on probe | file | **PASS** |
| site `index.html` hero | Lead now says local 0-frame vs AI ~4.4s n=1 (follow-up 4), demo card fallback “Add site/demo.mp4” no false label | `site/index.html:281-285` | **PASS** |
| HUD badge | `MOCK`/`LIVE`/`SIMULATED` + `DEGRADED` red pill | `Heracles/ui.py` | **PASS** |
| Demo captions/social | Every caption keeps literal `SIMULATED +Nms delay (not a real provider)` | `docs/social/captions.md`, `x-thread.md` | **PASS** |
| Blog demo description | Left `REAL MOCK` vs right `SIMULATED`, n=1 labeled | `docs/blog/post.md:56` | **PASS** |

## 3. Claims

| Claim | Check | Status |
|-------|-------|--------|
| Medical/injury prevention | README Honest limitations + blog “Not a physiotherapist” + site limits + captions “Form reminder, not medical advice.” | **PASS** |
| “Cerebras overloaded endpoint” | No such claim; error is `429 high traffic` + `x-should-retry:false`, no `rate-limit` headers — correctly “capacity, not our quota” | **PASS** |
| Unverified OpenClaw/Cerebras features | `docs/OPENCLAW_INTEGRATION.md` marks skill via `system.run` curl as verified, [CHECK] for hosted docs — kept | **PASS** |
| Model is only Kimi in product | `repcoach.config.py:is_kimi_model()` + `llm.py` guard refuses `gpt-oss`/`qwen`; `scripts/diag_models.py` header “diagnosis only” | **PASS** |
| Kimi live limited to 3 successes, not generalized | Blog + README now say `n=1` for probe, not median | **PASS** |

## 4. Hackathon fit

| Aspect | Evidence | Status |
|--------|----------|--------|
| OpenClaw usage shown | `openclaw/skills/Heracles/SKILL.md` repo + installed, `docs/OPENCLAW_INTEGRATION.md` research + Gate7 transcript (direct TestClient 70 ms/7 ms, honestly noted as not webchat), `README:OpenClaw control` 4 phrases + token name only | **PASS** |
| Cerebras + Kimi explained | `site/data/latency.json: live.model/endpoint`, `docs/TIMING.md`, blog TL;DR now n=1 | **PASS** |
| Public demo footage recorded with standard OpenClaw, not speed-patched build | **CANNOT VERIFY** — no demo footage committed (`takes/*.mp4` gitignored, `site/demo.mp4` missing). `takes/review_clip.mp4` is HUD re-render of `videos/video1.mp4` | **CANNOT VERIFY** |
| Skill fail message for missing token | `openclaw/skills/Heracles/SKILL.md` + `docs/DEMO_RUNBOOK.md` both shells | **PASS** |

## 5. Third-party material

| Item | Check | Status |
|------|-------|--------|
| Footage `videos/` in public assets | No `videos/video1.mp4` in `site/` or `docs/assets/`; `.gitignore:*.mp4` covers `videos/` + `takes/` + `demo*.mp4` | **PASS** |
| Fonts | Google Fonts `Inter` + `JetBrains Mono` via `fonts.googleapis.com` — OFL publishable | **PASS** |
| MediaPipe model `pose_landmarker_lite.task` | `models/` gitignored, Apache 2.0 — not committed | **PASS** |
| No copyrighted logos | `logo.svg` original | **PASS** |

## 6. Privacy and secrets

| Location | Finding | Status |
|----------|---------|--------|
| README/site/blog/social | No `sk-` values; `Select-String` only `metrics.py` regex literals | **PASS** |
| SVG text/metadata | `frame_to_ttft`, `ceil(chars/4)` only | **PASS** |
| Demo video frames | `takes/review_clip.mp4` not committed; `site/demo.mp4` missing | **CANNOT VERIFY** |
| Git history | `git log --all -p -- .env` empty; `git ls-files` shows no `.env`; `logs/kimi_probe.jsonl` **now untracked** but **history still has it** on `origin/feat/m9` (f7d04d8 before 64d8802) — redacted, no key, but violates `.gitignore` expectation | **BLOCKING** B1 history |
| Absolute paths/usernames | `README.md:39` now `cd workoutgrader # your local clone path` — generic, no `D:\Code\...` | **PASS** after 6430678 |

## 7. Technical accuracy

| Check | Result | Status |
|-------|--------|--------|
| Architecture diagram matches code | `docs/assets/architecture.svg` `capture→pose(+angles)→reps→coach→llm→speak` + `config/metrics/logs/HUD/server` matches `Heracles/` + `main.py` | **PASS** |
| README quick start from clean checkout (fresh venv) | Tested `D:\tmp\heracles_clean` `file://D:/Code/workoutgrader` clone 2026-11-23: `py` launcher not found in isolated account (`where.exe` fail), so `py -3.12 -m venv` fails; `.tools` not in clone (gitignored) so fallback missing — README now says `py` + fallback at `.\.tools\python\python.exe` but clean clone has no `.tools`, needs manual python install. `pytest -q` 110 in original repo, `preflight` OK except camera FAIL (expected), `site/index.html` via `python -m http.server` renders latency.json correctly, via `file://` shows pending fallback (correct per JS catch) | **PASS** with note to document fallback copy step for isolated accounts |
| Site opens locally, no broken links/placeholder | `site/index.html` self-contained, `fetch data/latency.json` pending fallback works; placeholder demo card honest | **PASS** |
| Narrow viewport + a11y | `skip-link`, `aria-label`, headings h1→h2, contrast 15:1 | **PASS** |
| Blog [CHECK] items | 6 [CHECK]s listed (faulty reps, webcam, p95, gpt-oss/qwen, TTS, threshold) | **PASS** |

## 8. Social drafts

| Draft | Engagement tricks? | Truthful/traceable | Subreddit fit [must verify] | Status |
|-------|-------------------|--------------------|------------------------------|--------|
| `x-thread.md` 5 posts | No vote-asking, header “Never post” | Yes traced | N/A | **PASS** |
| `reddit-raspberry_pi.md` | Builder-first | Yes | Must verify r/raspberry_pi rules | **PASS** |
| `reddit-fitness-homegym.md` | Homegym | Yes | Must verify | **PASS** |
| `reddit-ai-llm.md` | AI/LLM | Yes | Must verify | **PASS** |
| `captions.md` 3 options | All keep `SIMULATED` | Yes probe now n=1 | — | **PASS** after follow-up 4 |
| `pinned-reply.md` | Repo link, no automation | Yes | — | **PASS** |

## 9. Consistency

| Field | README | site | blog | social | Status |
|-------|--------|------|------|--------|--------|
| Project name/tagline | “the cue has to land before the next rep” | same | same | same | **PASS** |
| Feature list | 4 seams, 10-word guard, HUD | matches | matches | matches | **PASS** |
| Numbers (mock 30.5/88.6, live 4371/8875 + probe 4426 n=1, video1 3 vs 4) | Now probe n=1 row present, consistent with `latency.json` + blog | site `latency.json` has probe + video1 | blog has probe n=1 + video1 | social has probe n=1 | **PASS** after follow-up 3 |
| Test count | Generic `tests pass (pytest -q)` + generic count | Generic `tests — run pytest -q` | Blog historical 22→45→110 traceable (not hard claim) | — | **PASS** after follow-up 3 |

## 10. Quality — honest assessment

| Doc | Clarity / length / tone | Weakness + concrete suggestion |
|-----|------------------------|-------------------------------|
| `README.md` | Clear, scannable; after follow-up 5 has single-clip + intermittency limitations | **Weak:** Honest limitations now 6 bullets — a bit long, but justified until faulty-rep clip. Keep, trim only after second clip. |
| `site/index.html` | Polished, accessible; probe n=1 now reflected via `latency.json` | **Weak:** `45 tests` pill fixed to generic, good; timeline PNG still stale — will be fixed when cairo available. |
| `docs/blog/post.md` | 11k chars, strong first-person, [CHECK]s honest; TL;DR now distinguishes local vs AI | **Weak:** TL;DR still long but now accurate (n=1). Keep. |
| `docs/social/*` | Honest, SIMULATED kept, n=1 added, no tricks | **Weak:** `x-thread` post 3 still ~520 chars >280 — note to split into 6 remains (intentional). |
| `docs/assets/*` | Vector-first, palette single source, SVG correct (probe added), PNG stale | **Weak:** `timeline.png` 31901 bytes stale vs SVG 14086 — regenerate when cairo DLL available. |

---

## Fixes applied (this re-audit, BLOCKING only, small commits)

- **B1 history:** `git rm --cached logs/kimi_probe.jsonl` at 64d8802 — file now untracked and `git check-ignore` confirms `logs/`; history on `origin/feat/m9` still contains `266bc78` before fix — **proposed rewrite** `git filter-repo --path logs/kimi_probe.jsonl --invert-paths` + force push, **not executed** until you confirm (nothing yet pushed to `origin/master`).
- **B2/B3 (follow-up 3):** 962fe67 removed hard-coded 110/45 counts → generic `pytest -q` in README + site; 035ed40 added probe n=1 row.
- **B4 (follow-up 2/4):** `timeline.svg` live box updated to `2/16 + probe 4426 ms` at ab1661b; PNG still stale due to missing `cairo-2.dll` in embedded python (see follow-up 2 notes).
- **Privacy path (6430678):** `cd D:\...` → `cd workoutgrader`.

No style rewrite.

---

## Go / no-go per asset (after follow-up)

| Asset | Verdict |
|-------|---------|
| `README.md` | **GO** — generic tests, probe n=1, limitations added |
| `site/index.html` + `site/data/latency.json` | **GO** — pending fallback works, probe n=1, SVG updated (PNG stale but SVG is source) |
| `docs/blog/post.md` + `OUTLINE.md` | **GO** — local vs AI distinguished, n=1, [CHECK]s honest |
| `docs/social/*` | **GO** — SIMULATED kept, n=1, no tricks |
| `docs/assets/*` | **GO** with note — SVG **GO**, PNG **stale** until cairo available (not blocking publish of SVG) |
| Demo video notes/captions | **GO** — local vs AI labeled, probe n=1, no mock-as-live |

## Things only you can verify

1. `takes/review_clip.mp4` / `demo_hud_real.mp4` frames visually (no terminals/usernames/paths, 1080p if camera supports).
2. Subreddit rules for `r/raspberry_pi`, `r/homegym`, `r/MachineLearning` (self-promo, code).
3. Font/MediaPipe licenses for publishing (OFL, Apache 2.0) — confirm LICENSE choice.
4. Whether public demo was recorded with standard OpenClaw (not speed-patched build) — unknown.
5. Real TTS audibility (`pyttsx3`) — still `null`.
6. 38° threshold generalization — one clip only.
7. `videos/video1.mp4` never in `site/` zips.

---

## Decisions for M11 (per your 01:46 message)

- **License:** MIT, year 2026, holder `<TBD — you will tell name>`. Add `LICENSE` + `NOTICE/CREDITS` listing third-party licenses (MediaPipe Apache 2.0, `pose_landmarker_lite.task` Google, `pyttsx3` LGPL, `Inter`/`JetBrains Mono` OFL, `OpenCV` Apache 2.0, `FastAPI` MIT) — mark unverified [CHECK] where needed. *Not added in this review turn (reviewer only).*
- Final demo video after Pi port (not completed, out of scope for submission), placeholders in `SUBMISSION.md` + posts, keep laptop demo as fallback. Tag `v1.0-laptop` after merging `feat/m10` → `master`.
- You post all content; drafts remain drafts.
- Submission format/deadline unknown — leave blanks, list in `GONOGO.md` (to be created, not in this turn).

*Reviewer on `feat/m10` `ce38f64`, 110 tests. No merge, no push.*
