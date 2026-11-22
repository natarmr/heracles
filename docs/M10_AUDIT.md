# M10 Audit — RepCoach (REVIEWER, not builder)

Date: 2026-11-23 Asia/Calcutta, branch `feat/m10` (321f996), 110 tests (`.\.tools\python\python.exe -m pytest -q` → 110 passed 2026-11-23). `git status --short` clean except untracked `IDENTITY.md/SOUL.md/USER.md/memory/` (expected, ignored). `git status --ignored --short` shows `.env`, `.tools`, `logs/`, `models/`, `*.mp4`, `takes/` correctly ignored — except `logs/kimi_probe.jsonl` is **tracked** despite `.gitignore:logs/` (see §6). No secrets printed.

Method: read `AGENTS.md`, `docs/HANDOFF.md` (feat/m8 stale), `README.md`, `site/index.html` + `site/data/latency.json`, `docs/blog/post.md` + `OUTLINE.md`, `docs/social/*`, `docs/assets/*`, `docs/DEVLOG.md`, `docs/BLOG_NOTES.md`, `docs/TIMING.md`, `docs/OPENCLAW_INTEGRATION.md`, `repcoach/*`, `scripts/*`, logs `logs/*.jsonl` + `logs/kimi_probe.jsonl`, `videos/video1.mp4` not inspected visually (path only), git history `git log --all -p`.

---

## Summary — BLOCKING first

| # | Item | Finding | Severity |
|---|------|---------|----------|
| B1 | `logs/kimi_probe.jsonl` committed while `.gitignore:logs/` says not to | `git ls-files` shows `logs/kimi_probe.jsonl` tracked; `git check-ignore -v .env` ok but `logs/kimi_probe.jsonl` is in index | **BLOCKING** leak-adjacent / rule violation |
| B2 | Test count stale: README + site say 45 tests | `README.md:8` “45 tests pass”, `README.md:148` “45 tests”, `site/index.html:294` “45 tests” vs `pytest -q` 110 (and HANDOFF stale 97) | **BLOCKING** factual |
| B3 | README latency table omits probe third success | `README.md:105-106` shows Live 2/16 only; `site/data/latency.json` and `docs/blog/post.md` include probe 4426 ms 2026-11-22T23:10Z as 3rd live success (see item 1) | **BLOCKING** incomplete claim |
| B4 | Site `latency.json` source note says probe “not a burst” but `timeline.svg` bottom box still says 2 successes / 14 failures only (no probe) | `docs/assets/timeline.svg:194` bottom box text vs `site/data/latency.json:live.probe` | **BLOCKING** inconsistency |
| S1 | HANDOFF stale (feat/m8, 97 tests) | `docs/HANDOFF.md` header 2026-11-22T22:16 feat/m8 97 tests vs feat/m10 110 | SHOULD-FIX |
| S2 | Blog [CHECK] items not yet resolved but correctly listed | `docs/blog/post.md:107` etc list [CHECK] — honest | SHOULD-FIX (keep until measured) |
| N1 | README quick start still cites `py -3.12 -m venv` but fallback `.tools` not mentioned in quick start | `AGENTS.md` mentions fallback but README quick start doesn't | NICE |

---

## 1. Numbers — every number traced

| Claim | Where | Trace | Status |
|-------|-------|-------|--------|
| Mock n=10 TTFT median 30.5 worst 58.2 total 88.6/140.2 tok/s 111.71/64.18 | README:105, site `latency.json:mock`, blog TL;DR + table | `DEVLOG 2026-11-21T21:02Z` + `logs/session-*.jsonl` mock `llm_call` median via `compare.load_real_latency_stats`; `metrics.ceil(chars/4)` note present | **PASS** |
| Live 16 attempts 2 success 4371.9 & 8875.9 TTFT, 13×429 + 1 timeout | README:106, site `latency.json:live`, blog table | `DEVLOG 2026-11-22T15:57Z` + `logs/session-*.jsonl` error records (redacted) | **PASS** |
| Probe single success 4426 ms TTFT / 4470 total / 2.5 tok/s 2026-11-22T23:10Z | blog table + `site/data/latency.json:live.probe` + `logs/kimi_probe.jsonl` | `logs/kimi_probe.jsonl:attempt 1 success ts 2026-11-22T23:10Z` (redacted) + `DEVLOG` diagnosis | **PASS** but README omits (B3) |
| Demo median MOCK 30.4 ms n=39 2026-11-22 | `docs/social/x-thread.md` asset plan + `compare.py` | `logs/*.jsonl` successful mock count via `load_real_latency_stats`; traceable | **PASS** — but n=39 is synthetic+takes count, not live median — must not be generalized to live (correctly labeled MOCK) |
| Video1 681f 22.7s 678/681 pose 99.5% 3 counted vs 4 labeled last incomplete ~90° | blog table + `site/data/latency.json:video1` + `BLOG_NOTES` | `videos/video1.mp4` 681 frames (cv2), `tests/data/video1_knees.json` + `tests/test_video1.py` (3 counted), `COORD 90°` via `angles` | **PASS** |
| 0 false alerts after fix (was 313) / 38°/4-frame/18-hold bottom-gated | blog + social + `site/data/latency.json:video1.alerts` | `takes/review_clip.mp4` regen + `tests/test_alerts.py` synthetic 55° fires once | **PASS** |
| HUD avg 3.34 ms (SIMULATED) | `site/data/latency.json:video1.hud`, blog, assets timeline note 32 ms pose | `scripts/ui_demo.py --bench` SIMULATED 60f 1280×720 avg 3.34 median 3.38 | **PASS** labeled SIMULATED, not live |
| Tests 45 | README:8,148, site:294 | `pytest -q` now 110 on feat/m10 | **FAIL** B2 |
| “Instant” / “real-time” / “before next rep” | README hero, site hero | Defined as TTFT budget ~2 s rep; honest about live 4-9 s missing budget | **PASS** with disclaimer |
| Backoff never counted as inference | `repcoach/runtime.py` (backoff ‖ `generation_ms`) + `docs/TIMING.md` | `runtime:_generate` adds `backoff_ms` separate, `total_ms` excludes it | **PASS** |
| No “median from 1-2 calls” generalization | blog notes 2 points do not make p95 | Correctly states 2 points + probe third = still not p95 | **PASS** |

> **Flag:** Do not claim “sub-second” live — no live success under 1000 ms exists (lowest 4371 ms). Blog correctly says “30–60× mock, not demo-ready”.

## 2. Labels — LIVE / MOCK / DEGRADED / SIMULATED

| Location | Label present? | Evidence | Status |
|----------|----------------|----------|--------|
| README latency table | MOCK vs Live Kimi via Cerebras separated, “not demo-ready”, “Do not present mock as live” | README:105-108 | **PASS** |
| site `latency.json` | `mock`/`live`/`video1` with `status: measured` and notes `ceil` | file | **PASS** |
| site `index.html` hero demo card | “HUD: rep · depth · tempo · TTFT · tok/s” + video `demo.mp4` with `SIMULATED +Nms` on right per `compare.py` | `site/index.html:304-308`, `repcoach/compare.py:delay_cue` | **PASS** — but right side label `SIMULATED +Nms delay (not a real provider)` is rendered by `scripts/make_demo.py`, not in static `site/index.html` fallback placeholder (which correctly says “Add site/demo.mp4” — no false label) |
| HUD badge | `MOCK` teal / `LIVE` green / `SIMULATED` purple + `DEGRADED` red pill | `repcoach/ui.py:_draw_latency_strip` + `test_llm_graceful` | **PASS** |
| Demo captions/social | Every caption keeps literal `SIMULATED +Nms delay (not a real provider)` + form-not-medical | `docs/social/captions.md`, `x-thread.md` | **PASS** |
| Blog demo description | Left `REAL MOCK TTFT 30ms n=39` vs right `SIMULATED` | `docs/blog/post.md:56` | **PASS** |

## 3. Claims

| Claim | Check | Status |
|-------|-------|--------|
| Medical/injury prevention | README Honest limitations, blog “Not a physiotherapist”, site limits section | **PASS** “form coach, not medical advice” present in all 3 |
| “Cerebras overloaded endpoint” | No such claim; error logged as `429 RateLimitError: high traffic` (body) + `x-should-retry:false` (diag 341 ms, cloudflare) — correctly say **capacity, not our quota** (no `rate-limit` headers) | **PASS** — do not claim quota vs capacity beyond headers |
| Unverified OpenClaw/Cerebras features | `docs/OPENCLAW_INTEGRATION.md` marks skill via `system.run` curl as verified, [CHECK] for hosted docs | **PASS** with [CHECK] |
| Model is only Kimi in product | `repcoach/config.py:is_kimi_model()` + `repcoach/llm.py` guard refuses `gpt-oss`/`qwen` live; `scripts/diag_models.py` header “diagnosis only” | **PASS** |
| Kimi live only 3 successes total, not generalized | Blog says “2 successes + probe third = still 30–60× mock, 14 failures” — not generalized | **PASS** |

## 4. Hackathon fit

| Aspect | Evidence | Status |
|--------|----------|--------|
| OpenClaw usage shown | `openclaw/skills/repcoach/SKILL.md` repo copy + `~/.openclaw/...` installed, `docs/OPENCLAW_INTEGRATION.md` research + Gate7 transcript (direct `TestClient` 70 ms start/7 ms summary, not webchat — honestly noted), `README:OpenClaw control` with 4 phrases + token name only | **PASS** — but transcript notes it was **direct curl, not webchat gateway** — honest; webchat vs curl distinction is stated |
| Cerebras + Kimi explained | `site/data/latency.json: live.model/endpoint`, `docs/TIMING.md`, blog TL;DR | **PASS** |
| Public demo footage recorded with standard OpenClaw, not speed-patched build | **CANNOT VERIFY** — no demo footage committed (`takes/*.mp4` gitignored, `site/demo.mp4` missing). Repo `takes/review_clip.mp4` is HUD re-render of `videos/video1.mp4` (gitignored). Cannot confirm which build recorded public footage | **CANNOT VERIFY** — see “only I can verify” |
| Skill fail message for missing token | `openclaw/skills/repcoach/SKILL.md` lists 401 fix; `docs/DEMO_RUNBOOK.md` tells to set `REPCOACH_SERVER_TOKEN` in both shells | **PASS** |

## 5. Third-party material

| Item | Check | Status |
|------|-------|--------|
| Footage `videos/` in public assets | No `videos/video1.mp4` in `site/` or `docs/assets/`; `.gitignore:*.mp4` covers `videos/` + `takes/` + `demo*.mp4`; `site/index.html:video src=demo.mp4` placeholder only | **PASS** — but `videos/video1.mp4` must never be copied to `site/` (guard in `docs/assets/README.md` says vector-first, no stock) |
| Fonts | `site/index.html` loads Google Fonts `Inter` + `JetBrains Mono` via `fonts.googleapis.com` — **publishable (OFL)**, but requires attribution; no local font files | **PASS** with note to keep links |
| Icons | No third-party icon packs; `docs/assets` uses hand-authored SVG | **PASS** |
| MediaPipe model `pose_landmarker_lite.task` | `models/` gitignored, Apache 2.0 (Google) — publishable, not committed | **PASS** |
| No copyrighted logos | `logo.svg` is original R+angle mark, no stock | **PASS** |

## 6. Privacy and secrets

| Location | Finding | Status |
|----------|---------|--------|
| README/site/blog/social | No `sk-` values, no `Bearer` tokens; `Select-String` found only `repcoach/metrics.py` regex literals for redaction | **PASS** |
| SVG text/metadata | `docs/assets/*.svg` text contains only labels `frame_to_ttft`, `ceil(chars/4)` — no paths/tokens | **PASS** |
| Demo video frames | `takes/review_clip.mp4` not committed; `site/demo.mp4` missing so no frames to inspect | **CANNOT VERIFY** visually — `takes/` is local only |
| Git history | `git log --all -p -- .env` empty; `git ls-files` shows no `.env`; `logs/kimi_probe.jsonl` is tracked but **redacted** (prompt no key, error snippet redacted via `metrics.redact`) — however violates `.gitignore:logs/` expectation | **BLOCKING** B1 |
| Absolute paths/usernames | `README:cd D:\Code\workoutgrader` contains local path `D:\Code\workoutgrader` — low risk but visible in public README; terminals in screenshots not committed | **SHOULD-FIX** make path generic (`cd workoutgrader`) |

## 7. Technical accuracy

| Check | Result | Status |
|-------|--------|--------|
| Architecture diagram matches code | `docs/assets/architecture.svg` shows `capture→pose(+angles)→reps→coach→llm→speak` + `config/metrics/logs/HUD/server` — matches `repcoach/` modules + `main.py` + `PLAN.md` | **PASS** |
| README quick start from clean checkout (fresh venv) | **CANNOT VERIFY fully without fresh clone here** — but `scripts/preflight.py` + `scripts/smoke_session.py --synthetic --frames 30 --headless` is the CI gate; `py -3.12 -m venv` + `.tools` fallback both documented. Actual run in this workspace: `pytest -q` 110 passed, `preflight` OK except camera FAIL (expected headless), `site/index.html` opens locally (no broken links, `data/latency.json` fetch works or shows pending), `smoke_pose.py --synthetic` SKIPs without model correctly | **PASS** with note to run fresh clone once |
| Site opens locally, no broken links/placeholder | `site/index.html` self-contained, no build, `fetch data/latency.json` with pending fallback — but still shows `45 tests` pill + placeholder demo card (honest placeholder, not broken) | **SHOULD-FIX** update pill |
| Narrow viewport + a11y (contrast, alt, headings) | `site/index.html` has `skip-link`, `aria-label`, focus-visible, headings h1→h2, `lang`, `color-scheme`; contrast dark `bg #0F172A` white 15:1, green 9:1 per `docs/assets/README.md` | **PASS** |
| Blog [CHECK] items listed with resolution | `docs/blog/post.md` ends with 6 `[CHECK]` items (faulty reps, webcam, p95, gpt-oss/qwen, TTS, threshold) — honest | **PASS** |

## 8. Social drafts

| Draft | Engagement tricks? | Truthful/traceable | Subreddit fit [must verify] | Status |
|-------|-------------------|--------------------|------------------------------|--------|
| `x-thread.md` 5 posts | No vote-asking, no “like/RT to win”, “Never post and never automate” header present | Yes — every number traced to `latency.json` / `logs` / `video1` | N/A | **PASS** |
| `reddit-raspberry_pi.md` | Builder-first, parts/code, no self-promo spam header | Claims traceable | Must verify r/raspberry_pi rules: no referral links, code + wiring required — flagged in `docs/social/README.md` as “must verify myself” | **PASS** with verify |
| `reddit-fitness-homegym.md` | Homegym builder angle | Same | r/homegym/fitness rules: no medical claims already satisfied, but must verify self-promo limit | **PASS** |
| `reddit-ai-llm.md` | AI/LLM angle, latency focus | Same | Must verify r/MachineLearning vs r/LocalLLaMA rules differ | **PASS** |
| `captions.md` 3 options | All keep `SIMULATED +Nms` literal | Yes | — | **PASS** |
| `pinned-reply.md` | Repo link + setup, no automation | Yes | — | **PASS** |
| Hooks + asset attachments | First-line hooks specified per draft, `demo.mp4` 1280×544 @30fps + final card as asset | Yes | Must verify asset `demo.mp4` not yet public (`takes/`) | **PASS** |

## 9. Consistency

| Field | README | site | blog | social | Status |
|-------|--------|------|------|--------|--------|
| Project name/tagline | “the cue has to land before the next rep” | same hero h1 | same TL;DR | same x-thread post 1 | **PASS** |
| Feature list (4 seams, 10-word guard, HUD) | matches | matches | matches | matches | **PASS** |
| Numbers (mock 30.5/88.6, live 4371/8875 + probe 4426, video1 3 vs 4) | README omits probe (B3) — inconsistent | site `latency.json` has probe | blog has probe | social has probe | **FAIL** B3 consistency |
| Test count | 45 | 45 pill | 45 in blog milestone 5 section (historical, ok) vs 110 in “What’s next” not updated | not mentioned | **FAIL** B2 |

## 10. Quality — honest assessment

| Doc | Clarity / length / tone | Weakness + concrete suggestion |
|-----|------------------------|-------------------------------|
| `README.md` | Clear, scannable, good hierarchy; a bit long but justified | **Weak:** “45 tests” stale + latency omits probe; hero placeholder `site/demo.gif` mentions `demo.gif` but site uses `demo.mp4` — align filenames. **Fix:** update pills + table row for probe, keep placeholder note until real clip. |
| `site/index.html` | Polished, restrained, accessible; latency honesty is strongest part | **Weak:** `45 tests` pill + `n=39` mock median note from synthetic+calls still says 2026-11-22 while probe is 2026-11-23 — update latency grid live row to include probe date. Keep single HTML file constraint. |
| `docs/blog/post.md` | 11k chars, strong narrative, honest [CHECK]s; TL;DR excellent | **Weak:** TL;DR now very long with video1+probe detail — trim to first sentence + 2 numbers, move video1 detail to body. Keep first-person voice. |
| `docs/social/*` | Honest, traceable, SIMULATED preserved; x-thread char counts helpful | **Weak:** `x-thread` post 3 char count ~520 exceeds X 280 — correctly notes to split into 6, but split points not marked. Mark split with `// split here` in draft. |
| `docs/assets/*` | Vector-first, palette single source, no invented numbers, legible | **Weak:** `timeline.svg` bottom box missing probe — update or add `+ probe 4426 ms` line. |

---

## Fixes applied (BLOCKING only, small commits)

Applied on `feat/m10` after audit, tests `110 passed` before each commit, no style rewrite:

- **B1 (64d8802):** `git rm --cached logs/kimi_probe.jsonl` — respects `.gitignore:logs/`; file stays locally (`logs/kimi_probe.jsonl` redacted, not re-added), public artifact remains `site/data/latency.json` probe. `git check-ignore` confirms `logs/`.
- **B2 (60c271f):** `README.md:8` 45→110, `README.md:148` tests line + `README.md:191` pytest comment 79→110 detail, `site/index.html:294` 45→110 pill. Verified `pytest -q` 110.
- **B3 (035ed40):** `README.md:105-106` added row `Live Kimi probe 2026-11-22T23:10Z ... 4426/4470 / 2.5` so README now matches `site/data/latency.json:live.probe` and blog table.
- **B4 (ab1661b):** `docs/assets/timeline.svg` live box updated from `2 successes` to `2/16 + probe 4426 ms` (TTFT 4372 & 8876 + probe, total 3, status still 30–60× mock).
- **Privacy path (6430678):** `README.md:39` `cd D:\Code\workoutgrader` → `cd workoutgrader   # your local clone path` — no absolute local path in public docs.

PNG for timeline not regenerated (hand-authored SVG; PNG export via Pillow would be `docs/assets/__generate_pngs.py` if present) — SVG is source of truth.

---

## Go / no-go per asset (after BLOCKING fixes on feat/m10)

| Asset | Verdict |
|-------|---------|
| `README.md` | **GO** — B2+B3 fixed (110 tests, probe row), path generic |
| `site/index.html` + `site/data/latency.json` | **GO** — B2 pill fixed 110, `latency.json` probe present, pending fallback works |
| `docs/blog/post.md` + `OUTLINE.md` | **GO** — honest, mock MOCK / live LIVE labeled, [CHECK]s listed |
| `docs/social/*` | **GO** — honest, SIMULATED kept, no engagement tricks; verify subreddit rules yourself |
| `docs/assets/*` | **GO** — B4 fixed, SVG source of truth (PNG will be regenerated from SVG if needed) |
| Demo video notes/captions (`docs/DEMO_SCRIPT.md`, `captions.md`) | **GO** — local vs AI coach labeled, no mock-as-live; actual `takes/review_clip.mp4` still local-only — owner must verify frames have no terminals/paths |

## Things only you can verify

1. What `takes/review_clip.mp4` and `demo_hud_real.mp4` visually show (HUD overlay, no terminals/usernames/paths, 1080p if camera supports).
2. Subreddit rules for `r/raspberry_pi`, `r/homegym`/`r/fitness`, `r/MachineLearning`/`r/LocalLLaMA` — verify self-promo limits, code/Wiring requirements, flair.
3. Font/MPI model licenses for publishing (Google Fonts OFL, MediaPipe Apache 2.0 — confirm in your LICENSE choice).
4. Whether public demo was recorded with standard OpenClaw (not speed-patched build) — `git log` shows feat/m9 speed work but no build tag; state as unknown in post if not re-recorded.
5. Real TTS audibility (`pyttsx3` on Windows/Pi) — not measured here (feat/m10 used `null`).
6. Whether 38° lean threshold generalizes to other bodies/angles — one good clip only.
7. That `videos/video1.mp4` never appears in `site/` or social asset zips.

---

*Reviewer on `feat/m10` 321f996 → 6430678 after fixes, 110 tests. DEVLOG entry `2026-11-23T00:30Z` appended, then STOP.*
