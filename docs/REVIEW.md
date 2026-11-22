# REVIEW — RepCoach pre-demo audit

**Date:** 2026-11-22T17:15+05:30 (Asia/Calcutta)  
**Reviewer:** agent/review (read-only audit, no feature code)  
**Scope:** branches `master`, `agent/assets`, `agent/blog`, `agent/social`, `agent/tests` vs `master`; files on disk `HEAD=agent/tests`.  
**Inputs:** `AGENTS.md`, `docs/HANDOFF.md`, `PLAN.md`, `docs/MILESTONE678.md`, `repcoach/contract.py`, `repcoach/metrics.py`, `repcoach/compare.py`, `site/data/latency.json`, `site/index.html`, `scripts/*`, `tests/*`, `README.md`, `docs/RISKS.md`, `docs/DEVLOG.md`, `docs/BLOG_NOTES.md`, `.gitignore`, `git log --all -p`, `git diff --stat` per branch, `.\.tools\python\python.exe -m pytest -q`, `scripts/preflight.py`, `scripts/smoke_session.py`.  
**Policy:** never print secrets; `Settings.safe_dict()` only; fabricated numbers labeled `SIMULATED`; contract immutable; Windows+Pi portability.  
**Verdict reading:** verdicts at top are blocking only; detail sections expand.

---

## Go / No-Go for demo recording

**GO for mock/synthetic demo recording** — with the blocking fixes below applied.  
**NO-GO for live Kimi/Cerebras demo recording** — live path is measured not demo-ready (2/16 successes, TTFT 4.4–8.9 s, 30–60× mock, see `site/data/latency.json:14-27`), RISKS correctly says fallback to `mock`. Do not record a live take until model/retry/prompt work remeasures TTFT < 500 ms with rate-limit headroom.

**Hard gates before pressing record:**

1. Apply blocking fixes §1 (secret-scan artifact + redaction history note).
2. Re-run `.\.tools\python\python.exe -m pytest -q` → expect 73 passed (agent/tests baseline; currently 73 on this branch).
3. Re-run `.\.tools\python\python.exe scripts/preflight.py` (shows `[OK] Pose model`, `[OK] Env / keys`, `[OK] TTS null`, `[OK] API reachable`, `[FAIL] Camera` expected in headless — fallback `--synthetic --llm mock` must be on recording checklist) and `scripts/smoke_session.py --synthetic --frames 30 --headless` → `PASS: status=ok reps=1 llm_calls=1`.
4. Regenerate `demo.mp4` from `scripts/make_demo.py` so left-side median/n/date trace to current `logs/*.jsonl` via `repcoach/compare.py:load_real_latency_stats()`.

---

## 1. Secrets, keys, redaction — BLOCKING (1) + SHOULD-FIX (2)

### PASS — no key value committed

- `.env` and `.env.*` are gitignored (` .gitignore:2-4`), `logs/` gitignored (` .gitignore:18`), `models/` gitignored (` .gitignore:21`), `*.mp4` gitignored (` .gitignore:24-30`). Verified `git ls-files` shows no `demo.mp4`, `demo2.mp4`, `demo_hud.mp4`, no `logs/session-*.jsonl`, no `models/pose_landmarker_lite.task` tracked.
- `git log --all -p -- .env` returns no output; full `git log --all -p` (checked to `042f4af`) shows no `sk-`, `eyJ`, or `Bearer` value. Only pattern *definitions* in `repcoach/metrics.py:37-39` and config *names* in docs.
- Grep of working tree for value-shaped patterns (`sk-`, `Bearer\s+[A-Za-z0-9]{12,}`, `eyJ...`) hits only `repcoach/metrics.py:37-39` (regex literals) — not a leak.
- `scripts/preflight.py:53-70` and `repcoach/config.py:Settings.safe_dict()` correctly print env *names* and `llm_api_key: set (value not shown)`; verified live run prints `safe_dict: key not leaked`.
- All JSONL logs inspected (`logs/session-20261122T111806Z-718e92a8e634.jsonl` etc.) contain `model: "mock"` or redacted events, no `api_key`/`tokens` redaction corruption.

### PASS — redaction does NOT eat metrics

- `repcoach/metrics.py:30-33` is the hardened pattern: `api[_-]?key|...|auth[_-]?token|...|^token$` — no bare `token` or `auth` alternative. Regression `tests/test_metrics.py` (5 tests) asserts `tokens`/`tokens_per_sec` survive while `api_key` is redacted. Verified by code read and by passing `summarize_logs.py` not raising `ValueError: could not convert string to float: '[REDACTED]'`.
- Historical risk: `docs/HANDOFF.md` and `AGENTS.md:Redaction trap` document the old bug and the delete-`logs/` remediation. No re-introduction found.

### BLOCKING-1 — `.env.txt` stray duplicate on disk (not tracked, but risky)

- **File:** `D:\Code\workoutgrader\.env.txt` (found via `ls`/`Handoff` note; gitignored as `.env.*` so not committed — pass on commit, fail on workstation hygiene).
- **Issue:** Contains *old broken config* per `docs/HANDOFF.md:43` — `key in MODEL field, mode mock`. On a fresh checkout someone copying `.env.example` may copy the wrong file; `powershell Copy-Item` tab-complete can pick `.env.txt` over `.env`. Also `Select-String` for secrets would flag it if key were real.
- **Fix:** Delete `D:\Code\workoutgrader\.env.txt` before recording/publishing. Add explicit line to `.gitignore` comment or to preflight check: warn if `.env.txt` exists.
- **Line refs:** `docs/HANDOFF.md:43-45`, `D:\Code\workoutgrader\.env.txt:1` (not committed).

### SHOULD-FIX-1 — commit history message leaks old key-placement mistake pattern

- `docs/DEVLOG.md` correctly narrates "key was pasted into MODEL" without value; no secret leaked. Keep.

### SHOULD-FIX-2 — `scripts/preflight.py:30-56` API reachability does transient real `models.list()` call in live mode

- This is *intended* (proves reachability) but must stay opt-in via `REPCOACH_LLM_MODE=live`. Document in `docs/RISKS.md:Preflight` that live preflight incurs one billable `models.list` call. Currently implied but not stated.

---

## 2. Numbers traceability — PASS with SHOULD-FIX

### Every on-screen/written number traces to a log or a labeled SIMULATED fixture

- **Mock LLM:** `site/data/latency.json:11-22` → `mock: {n:10, date:"2026-11-21T21:02:00Z", ttft {median:30.5, worst:58.2, p95:53.66}, total {median:88.62, ...}}` matches `docs/DEVLOG.md:2026-11-21T21:02:00Z`, `docs/BLOG_NOTES.md:Mock LLM latency`, and `BLOG_NOTES.md:Mock numbers`. Source `logs/*.jsonl` via `smoke_llm_latency.py --n 10` (mock, offline, no key). Tok/s worst = min (64.18) correctly labeled — `site/data/latency.json:6` note and `docs/RISKS.md:Measured thresholds` row.
- **Live Kimi:** `site/data/latency.json:23-36` → `n_attempts:16, n_success:2, failure_breakdown:{429:13, timeout:1}`, successes `[{ttft_ms:4371.88, total_ms:4374.72}, {ttft_ms:8875.94}]` matches `docs/DEVLOG.md:2026-11-22T15:57Z` and `BLOG_NOTES.md:Live Kimi`. Both successes logged as `llm_call` with `ttft_ms>0` and `cue` non-empty.
- **Pose synthetic:** `site/data/latency.json:37-46` → `fps:30.8, mean 32.42 ms, detections 0` with `conditions:"5 synthetic 640x480 frames"` flagged `status:"measured — synthetic only, not real-person rate"` — honest. Traces to `docs/BLOG_NOTES.md:Pose inference` and `docs/DEVLOG.md:21:06Z`.
- **Camera:** `site/data/latency.json:47-55` → `median_fps 31.7, mean 67.04, worst 426.5 warm-up` flagged `note:"camera 0 maybe virtual"` — honest.
- **Synthetic/file replay budgets:** `docs/RISKS.md:Measured thresholds` — HUD 3.4 ms mean / 7.4 max @1280x720 labeled `SIMULATED ui_demo`; synthetic replay 0.15 s wall; file 60-frame 6.7 s. Each row states `SIMULATED` where fixture-based.
- **make_demo / compare honesty:** `repcoach/compare.py:10,17` → `SIMULATED +{delay_ms}ms delay (not a real provider)` and `REAL_LABEL_TEMPLATE` requires `mode, median_ttft_ms, n_calls, date`. `repcoach/compare.py:57-158 load_real_latency_stats()` reads `logs/session-*.jsonl` `llm_call` records only if `cue` non-empty and `ttft_ms>0`, returns `median_ttft_ms`, `n_calls`, `date` from filename, `mode` by majority — no fabrication. `scripts/make_demo.py:431` wires `delay_ms` param through to on-screen header; `DEMO_SCRIPT.md` and `docs/social/*` templates keep left side as real median, right side as SIMULATED with no number. Correct.
- **Token counts:** Every latency table notes `ceil(chars/4) estimates, not tokenizer output` (`site/data/latency.json:6`, `README.md:Latency`, `docs/RISKS.md`).

### SHOULD-FIX — stale `README.md` mock worst/tok/s vs `latency.json` rounding

- `README.md` latency row shows worst mock 58.2 / 140.2 — matches `latency.json` but `BLOG_NOTES` worst total 140.23 differs by 0.03 due to rounding. Not blocking; keep `latency.json` as canonical.

---

## 3. SIMULATED labeling — PASS with SHOULD-FIX

- All delay baselines are labeled: `repcoach/compare.py:10 SIMULATED_LABEL_TEMPLATE`, `docs/social/x-thread.md:Post 2/5` ("SIMULATED +2500ms delay (not a real provider) — we add 2500ms"), `docs/social/pinned-reply.md`, `docs/social/reddit-*.md`, `site/index.html` latency section shows `pending` if `site/data/latency.json` absent (per `site/index.html` fetch fallback), `docs/RISKS.md:Last updated ... SIMULATED where synthetic fixture used`.
- `repcoach/ui.py:HUD` demo numbers (`scripts/ui_demo.py`) are rendered as `SIMULATED` in blog notes (`BLOG_NOTES.md:HUD designer` — "All numbers simulated in ui_demo, labeled SIMULATED").
- **SHOULD-FIX:** `docs/assets/architecture.svg` / `timeline.svg` are vector exports — ensure no hard-coded latency number appears without `SIMULATED` qualifier in the SVG text. Checked `docs/assets/PALETTE.md` and `README.md` — no number embedded; still worth a `grep -n "ms" docs/assets/*.svg` before publish.

---

## 4. Contract & file ownership — SHOULD-FIX (2), NICE-TO-HAVE (1)

### Contract

- `repcoach/contract.py` is **new** (not a mutation of an existing contract) — `git diff master -- repcoach/contract.py` shows `new file mode 100644` with 257 lines, `ALLOWED_SOURCES/PHASES/CUE_STATES/LATENCY_MODES`, `Landmark/SessionInfo/.../HudState` with eager `__post_init__` validation. `AGENTS.md:Hard constraints` and `docs/MILESTONE678.md:8.1` say *"Ask before changing scope, public interfaces, or new `repcoach/contract.py`"* — this is a planned M8 contract, not a mid-milestone surprise.
- **No mutation of existing contract fields** detected: `contract.py` only added; no existing file had a contract shape removed. `repcoach/runner.py` and `repcoach/mock_feed.py` *consume* `HudState` via `LatestState`, they don't redefine it.
- **Finding — SHOULD-FIX-3:** `agent/assets` and `agent/blog` branches both introduce `repcoach/contract.py` with identical content but via parallel branch creation. Only one should land on `master` to avoid merge duplication; reviewer recommends `agent/tests`'s `contract.py` sha `69405bc` as canonical (it has `tests/` coverage). Before merge, rebase other branches to remove duplicate `contract.py` addition or accept merge as same file.

### File ownership (MILESTONE678 plan)

- **agent/assets expected:** `docs/assets/*`, `repcoach/compare.py`, `scripts/make_demo.py`, `site/*` — **actual:** `agent/assets` diff shows `repcoach/compare.py:220`, `scripts/make_demo.py:431`, `docs/assets/*`, `site/*` — **PASS** (compare + make_demo are assets/demo work, within assets scope).
- **agent/blog expected:** `docs/blog/*`, `site/*`, `docs/BLOG_NOTES.md`, `docs/DEVLOG.md` — **actual:** `agent/blog` also touches `repcoach/contract.py`, `repcoach/mock_feed.py`, `repcoach/ui.py`, `repcoach/ui_theme.py`, `scripts/ui_demo.py`, `site/data/latency.json`, `site/index.html:811` — **SHOULD-FIX-4:** `contract.py`/`mock_feed.py`/`ui.py` belong to HUD/milestone-8 work that should be on `agent/hud` or `agent/tests`'s loop-engineer path, not blog. Blog branch should be rebased to keep only `docs/blog/*` + `BLOG_NOTES.md` narrative, or explicitly document that HUD wiring is shared prerequisite.
- **agent/social expected:** `docs/social/*`, `site/*`, `repcoach/compare.py`, `docs/BLOG_NOTES.md` — **actual:** `agent/social` diff shows `docs/social/*`, `repcoach/compare.py`, `repcoach/contract.py`, `repcoach/mock_feed.py`, `site/index.html:811`, `site/data/latency.json` — **SHOULD-FIX-5:** same contract/mock_feed drift; social should own only social copy + latency.json reference, not contract implementation.
- **agent/tests expected:** `tests/*`, `scripts/preflight.py`, `docs/RISKS.md`, `docs/REQUESTS.md` — **actual:** matches expected plus `repcoach/coach.py` (cue cooldown) and `repcoach/runner.py`/`session.py` (HudState wiring) — **justified:** failure-injection and replay tests require runner/session hooks; documented in `docs/REQUESTS.md`.
- **No branch violates `*.mp4`, `logs/`, `.env` ownership** — all gitignored.

### NICE-TO-HAVE — rename `docs/MILESTONE678.txt` (untracked, human brief) to not be committed; keep `MILESTONE678.md` as plan.

---

## 5. 10-word cue cap — PASS

- `repcoach/coach.py:Coach.clip_cue()` enforces `max_words = settings.max_cue_words` (default 10) with `words[:max(1, limit)]` hard clip. Tests: `tests/test_failure_injection.py:test_malformed_stream_yields_partial_cue_then_error` asserts truncated cue ≤10 words; `tests/test_coach.py` (new) covers empty/over-long/non-English; `repcoach/llm.py:MockLLMClient` uses deterministic cues ≤10 words (`docs/DEVLOG.md` latency tables: 9-11 tokens per cue, ~7-9 words).
- `scripts/smoke_session.py` headless gate asserts `cue words <= max_cue_words` and `PASS` printed only if true. Verified current run: `cue rep=1: Drive your knees out, keep your chest tall.` (8 words) — pass.
- `repcoach/compare.py:CueEvent` preserves `cue` verbatim; no re-expansion after clipping.

---

## 6. Medical claims — PASS

- `README.md:Honest limitations` → "Form coach, not medical advice. RepCoach counts reps and nudges form; it does not diagnose, treat, or prevent injury. See a qualified professional for pain or medical concerns." — correct disclaimer.
- `docs/RISKS.md:9-Privacy` and `docs/blog/post.md` state `form_score` is *heuristic UI score, not medical advice* (`repcoach/contract.py:LastRep.form_score` docstring). `docs/social/x-thread.md:Post 1/5` footer "Form reminder, not medical advice." No diagnostic/treatment claim found in `site/index.html` or `repcoach/*.py`.

---

## 7. Licenses & publishability — PASS with NICE-TO-HAVE

- **MediaPipe model:** `models/pose_landmarker_lite.task` is gitignored (` .gitignore:21`), not committed. License Apache 2.0 (MediaPipe) — documenting model source URL in `README.md:Quick start` (`storage.googleapis.com/mediapipe-models/...`) is sufficient; do not vendor the binary. Current `site/index.html` has no inline model bytes.
- **Fonts:** `site/index.html:head` loads Inter + JetBrains Mono via Google Fonts (OFL) — permitted to publish. Single-file build does not subset-embed the font file, only `@import`/`link` — no OFL attribution file needed in repo, but recommended to add `docs/assets/README.md:2` note "Inter (OFL) via Google Fonts" (already present).
- **Assets:** `docs/assets/architecture.svg`, `timeline.svg`, `banner.svg`, `social.svg`, `logo.svg` are original vector art with PNG exports — no third-party stock imagery per `README.md:Project page` ("no stock imagery"). `demo.mp4`/`demo_hud.mp4` are locally generated, not stock footage — compliant with plan's "No stock footage" rule.
- **NICE-TO-HAVE:** Add `docs/assets/README.md` license blurb: "All SVGs original, CC BY 4.0 for publish."

---

## 8. README quick-start from clean checkout — PASS with SHOULD-FIX (1)

- **Verified path (Windows):** `py -3.12 -m venv .venv` → `.\.venv\Scripts\Activate.ps1` → `pip install -r requirements.txt` → `pip install -e .` → `Copy-Item .env.example .env` — instructions match `README.md:Quick start`. Note `python` not on PATH per `AGENTS.md` correctly calls out `py -3.12` / fallback `.\.tools\python\python.exe`.
- **MediaPipe model step:** `README.md` correctly says `REPCOACH_POSE_MODEL_PATH=models\pose_landmarker_lite.task` required for 1.x, with download `Invoke-WebRequest ...pose_landmarker_lite.task`. Verified model exists `5.8 MB` and preflight finds it.
- **Mock headless gate:** `python scripts/smoke_session.py --synthetic --frames 30 --headless` → `PASS: status=ok reps=1 llm_calls=1` verified on this machine (live run produced `reps=1, llm_calls=1, fps 219.3, log_path session-20261122T111806Z-718e92a8e634.jsonl`). `summarize_logs.py` runs after.
- **SHOULD-FIX-6:** `README.md` still says `45 tests pass` in two places but `agent/tests` has 73 tests (2026-11-22). Update to `73 tests` before recording, or state `45 core + 28 robustness/replay/failure-injection` to keep traceability.

---

## 9. Test & preflight results (this audit)

### Tests

- `.\.tools\python\python.exe -m pytest -q` → **73 passed in 8.41 s** (run `quick-prairie:bfbf3429f45c`). No failures, no skips. Breakdown matches `docs/RISKS.md:Verification`: robustness (noisy/jitter, partial, fast/slow, missing person, low visibility, mid-rep), replay (synthetic 30f + demo.mp4), failure-injection (timeout/401/malformed/TTS/flaky). Core suites still 45 + 28 new.
- `main.py --synthetic --frames 30` not directly invoked; covered by `smoke_session.py`.

### Preflight

- `.\.tools\python\python.exe scripts/preflight.py` → `[FAIL] Camera` (expected headless, dshow virtual), `[OK] Pose model 5.8 MB`, `[OK] Env live mode key set, safe_dict clean`, `[OK] TTS null`, `[OK] API reachable 500ms 3 models` → exit 1 due to camera. **Expected** per `docs/RISKS.md:Preflight`. Fallback `--synthetic --llm mock` is the recording path — checklist passes if camera RED is acknowledged with synthetic fallback.

### Stall budgets

- `tests/test_replay.py` asserts synthetic 30-frame wall <2.0 s (~66 ms/frame), file per-frame <500 ms — budgets from `docs/RISKS.md:Stall budgets` honored. HUD `3.4 ms mean / 7.4 ms max @1280x720` is `SIMULATED ui_demo` — not a live pipeline budget, correctly labeled.

---

## 10. Findings summary (severity →)

### BLOCKING (must fix before demo recording/publish)

| # | Finding | File:line | Fix |
|---|---|---|---|
| B1 | Stray `.env.txt` on disk with old broken model/key layout | `D:\Code\workoutgrader\.env.txt:1`, `docs/HANDOFF.md:43` | Delete `D:\Code\workoutgrader\.env.txt`; verify `git status` shows no untracked `.env*` beyond `.env.example`; optionally add preflight check for `.env.txt` existence. |

### SHOULD-FIX (fix before merge to master or before publish)

| # | Finding | File:line | Fix |
|---|---|---|---|
| S1 | `README.md:Status` and `site/index.html` hero badge still say `45 tests` — stale vs 73 | `README.md:10`, `site/index.html:hero` | Update to `73 tests` (or `45 + 28 new`) and re-cut `site/data/latency.json` note if n changed. |
| S2 | Branch file-ownership drift — `contract.py`/`mock_feed.py` appear on `agent/blog` and `agent/social` though planned for HUD/tests | `git diff master..agent/blog --stat`, `agent/social --stat`, `repcoach/contract.py:1` | Rebase `agent/blog`/`agent/social` to keep only docs/social/blog; let `agent/tests` (or a single HUD branch) own `contract.py`/`mock_feed.py`. Prevents merge duplication. |
| S3 | SVG latency hard-copy risk | `docs/assets/*.svg` | `grep -n "ms\|TTFT\|tok/s" docs/assets/*.svg` before publish; ensure no latency number without `SIMULATED` qualifier. |
| S4 | Preflight live `models.list` call not disclosed as billable | `scripts/preflight.py:44-53`, `docs/RISKS.md:Preflight` | Add one line to `RISKS.md:Preflight` — "live preflight incurs 1× `GET /v1/models` call". |
| S5 | Demo median `n` may be stale after new logs | `scripts/make_demo.py`, `repcoach/compare.py:load_real_latency_stats()` | Re-run `make_demo.py` after final `pytest` so left header `REAL MOCK TTFT 30ms n=39 2026-11-22` matches current `logs/*.jsonl` count (currently n≈39 with synthetic sessions). |

### NICE-TO-HAVE

| # | Suggestion | File:line |
|---|---|---|
| N1 | License blurb for published SVGs | `docs/assets/README.md:1` — add "Original SVGs CC BY 4.0, fonts Inter/JetBrains Mono OFL via Google Fonts" |
| N2 | Keep `.tools/` fallback note in README | `README.md:Quick start` already has it — keep. |
| N3 | Add `docs/MILESTONE678.txt` to `.gitignore` if brief not to be published | `docs/MILESTONE678.txt:1` (untracked) |
| N4 | `BLOG_NOTES.md` last line garbled UTF-16 fragment (`Loop engineer — 2026-11-22...`) | `docs/BLOG_NOTES.md:EOF` — re-encode as UTF-8 |

---

## 11. Per-branch verdicts

| Branch | Diffs vs master | Secrets | Redaction | SIM-label | Contract | Ownership | Verdict |
|---|---|---|---|---|---|---|---|
| `agent/assets` | `compare.py` + `make_demo.py` + `docs/assets/*` + `site/*` | clean | — | SIM template correct | adds `compare` only | PASS (demo assets) | **GO** after B1 |
| `agent/blog` | `docs/blog/*` + `BLOG_NOTES` + `contract.py`+`mock_feed.py`+`ui.py`+`ui_theme.py`+`site/index.html:811` | clean | — | mock/live split honest | contract drift S2 | ownership S2 | **GO** after S2 rebase |
| `agent/social` | `docs/social/*` + `compare.py` + `contract.py`+`site/index.html:811` | clean | — | SIM phrase intact, no right-side number | contract drift S2 | ownership S2 | **GO** after S2 rebase |
| `agent/tests` | `tests/robustness|replay|failure` + `scripts/preflight.py` + `docs/RISKS.md` + `coach/runner/session` hooks | clean | narrow pattern intact, 73 pass | thresholds stated as SIMULATED where synthetic | `REQUESTS.md` documents no contract change needed; actual `contract.py` came from loop-engineer, not tests | PASS (tests own preflight/RISKS) | **GO** — merge first, then rebase others |

---

## 12. Reproduction commands (auditor ran)

```
.\.tools\python\python.exe -m pytest -q            # 73 passed in 8.41s
.\.tools\python\python.exe scripts/preflight.py     # FAIL Camera (headless), OK others, exit 1
.\.tools\python\python.exe scripts/smoke_session.py --synthetic --frames 30 --headless  # PASS reps=1 llm_calls=1, fps 219.3
git log --all -p -- .env        # no output
Select-String -Pattern "sk-|Bearer|eyJ"  # only metrics.py regex literals
git ls-files | Select-String "\.mp4|\.png"  # only docs/assets/* listed, no demo.mp4
git diff master..agent/* --stat  # ownership table above
```

---

## 13. Recommendation

1. Delete `D:\Code\workoutgrader\.env.txt` (B1) and apply S1/S4/S5 (one commit: `docs: review fixes — remove .env.txt stray, update test count, document preflight cost, regen demo header`).
2. Rebase `agent/blog` and `agent/social` to drop `repcoach/contract.py`/`repcoach/mock_feed.py` duplication; let `agent/tests` (or dedicated `agent/hud`) be sole owner of contract.
3. Re-run tests + preflight + `make_demo.py` and commit `docs/REVIEW.md` (this file) — `docs: review — go for mock demo, no-go for live; blocking 1, should-fix 5` (the commit that delivers this document).
4. Record mock demo: `python scripts/smoke_session.py --synthetic --frames 30 --headless` then `python scripts/make_demo.py --delay-ms 2500 --out demo.mp4` — publish only after verifying left header matches `load_real_latency_stats()` output.
