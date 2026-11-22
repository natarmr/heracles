# Milestones 6/7/8 — fleshed-out plan (DO NOT EXECUTE YET)

Source brief: `docs/MILESTONE678.txt` (2026-11-22, user-authored).
Status: **planning only** — no code, no runs, no commits for 6/7/8 in this step.
Milestones 0-5 are done (45 tests green on `.\.tools\python\python.exe`).

This file turns the brief into an ordered build plan with STOP gates,
file lists, test strategy, and gate checklists. When execution is approved,
work strictly in order 6 → 7 → 8, with a user OK at each gate. Do not start
milestone 9 or later. Anything outside 6/7/8 goes in `docs/REQUESTS.md`
(new file, created on first need).

## 0. Baseline (read-only, before any 6/7/8 work)

Repo state verified 2026-11-22 for planning (no runs in this step):

- HEAD `3b74be4`, clean for tracked files; untracked harness-only:
  `IDENTITY.md`, `SOUL.md`, `USER.md`, `memory/` — never commit.
- `docs/MILESTONE678.txt` present as new brief (untracked until committed).
- Modules: `repcoach/` has `angles`, `reps`, `config`, `metrics`, `capture`,
  `pose`, `llm`, `speak`, `coach` (partial), `session`, `runtime`, `runner`,
  `ui` (minimal), `server` (stub), `__init__`.
- Tests: 45 (9 angles + 5 metrics + 9 reps + 9 runtime + 7 session + 6 CLI).
- Scripts: `smoke_camera`, `smoke_pose`, `smoke_llm_latency` (now survives
  per-call errors, `--pause`), `smoke_tts`, `smoke_session` (milestone-5 gate),
  `summarize_logs`.
- `.env` exists (gitignored, mode live per AGENTS.md — never print values).
  Model bundle at `models/pose_landmarker_lite.task` (gitignored).
- Known live baseline (DEVLOG 2026-11-22T15:57+05:30): Kimi
  `moonshotai-kimi-k3.1-pro-trial`, 2/16 success, TTFT 4371.9 / 8875.9 ms —
  not demo-ready. Mock baseline: TTFT median 30.5 ms.

Global rules for execution (from brief, restated as checklist):

- [ ] `git status`, `git log --oneline -5`, `python -m pytest -q` green before
  each milestone; fix green first, log it.
- [ ] Never print/log/screenshot/commit secrets. Env names only.
  `Settings.safe_dict()` for printable config.
- [ ] Never fabricate a measurement. Label MOCK / SIMULATED / LIVE with
  date, conditions, n.
- [ ] One logical commit per step, tests pass before every commit. Keep
  `py -3.12` Windows working; keep `capture/pose/speak/llm` behind interfaces.
- [ ] DEVLOG entry per decision/bug/measurement/plan change (ISO). BLOG_NOTES
  for quotes/numbers/clip ideas with captions.
- [ ] Ask before changing scope, public interfaces, or new
  `repcoach/contract.py`.

Runner note (AGENTS.md): `.\.venv\Scripts\python.exe` is broken on the
`A2-E8` account (points at missing `ramra` Python). Use
`.\.tools\python\python.exe` (embedded 3.12.10). Path is `python\python.exe`
inside `.tools\`, not `.tools\python.exe`.

---

## Milestone 6: Real-world validation

Goal: replace mock numbers with LIVE numbers; make cues correct and fast
enough to land before the next rep.

### 6.1 Live LLM measurement — STOP first

**STOP gate:** ask user to confirm `.env` names only:
`REPCOACH_LLM_BASE_URL`, `REPCOACH_LLM_MODEL`, `REPCOACH_LLM_API_KEY`,
`REPCOACH_LLM_MODE=live`. Ask which model the hackathon track allows if not
in AGENTS.md. Do not proceed without explicit confirm.

Work:

1. Update `scripts/smoke_llm_latency.py` (or add `--prompt-file`) to use the
   **actual coaching prompt shape**: `Coach.build_prompt()` /
   `session.prompt_with_history()` compact JSON + ≤10-word cue, not the toy
   `PROMPT`. Measure **client-side overhead before request leaves**
   (prompt-build → first byte sent) separately from TTFT.
2. Run `scripts/smoke_llm_latency.py --n 20` in live mode **at two different
   times**; note wall-clock, network type, reasoning-effort setting.
   Record median, p95, worst for TTFT, total, tok/s + overhead.
3. Reasoning sweep: try reasoning on vs low/off (whatever the endpoint
   exposes via model name or extra param — document what was tried). Keep
   lowest-latency setting that still gives good cues. Log each attempt.
4. Robustness: confirm 10-word cap holds (`Coach.clip_cue`), handle empty /
   over-long / non-English replies (clip, flag, never crash). Add tests in
   `tests/test_coach.py` (new) or extend CLI tests.
5. Write LIVE numbers to DEVLOG + BLOG_NOTES with date/time/conditions.
   Never present mock as live.

Files likely touched:

- `scripts/smoke_llm_latency.py` (prompt shape, overhead timer, reasoning flag)
- `repcoach/coach.py` (empty/long/non-English guards if missing)
- `repcoach/llm.py` (only if retry/timeout needed for measurement; keep minimal)
- `tests/test_coach.py` (new) — cap, empty, over-long, non-English
- `docs/DEVLOG.md`, `docs/BLOG_NOTES.md`

Proposed commits:

- `feat: measure live LLM with real coaching prompt and overhead`
- `fix: harden cue cap for empty/long/non-English replies + tests`

### 6.2 Timing budget → `docs/TIMING.md` (new)

1. From 6.1 real numbers, write `docs/TIMING.md` per-rep timeline:

   ```
   rep end detected → prompt built → request sent → first token →
   cue complete → speech starts → speech ends
   ```

   Fill each edge with measured ms (median/p95/worst, LIVE-labeled) + how
   measured (which clock). State fraction of typical rep duration consumed.
   Typical rep duration comes from 6.3 clips (tempo_s median) or state
   assumption explicitly marked [CHECK] until clips land.
2. Policy for late cues (arrive after next rep started): pick **drop /
   shorten / queue** — recommended: drop stale (already the runtime default:
   supersede queued), never queue behind. Implement + tests if gap found
   (e.g. `runtime.py` already supersedes; verify policy covers
   in-flight-slow-LLM case with deadline, log `superseded_or_shutdown…`).
3. Tests: `tests/test_runtime.py` additions for late-cue policy; summarizer
   must handle new `cancelled` reasons.

Files: `docs/TIMING.md` (new), `repcoach/runtime.py` (only if policy gap),
`tests/test_runtime.py`, `docs/DEVLOG.md`.

Proposed commit: `docs: add per-rep timing budget with live numbers and late-cue policy`

### 6.3 Real clips and tuning — STOP first

**STOP gate:** ask user for clips in a known folder:
side-on, hip height, good light; ≥1 good-form set + fault sets
(shallow, knees-caving, forward-lean, fast-tempo). Ask for per-clip
description + approximate true rep counts / boundaries. Videos never enter
git (`.gitignore` already covers `*.mp4/*.avi/*.mov/*.mkv/*.webm` — verify).

Work:

1. For each clip: `python scripts/smoke_pose.py --source <clip>` →
   detection rate (frames-with-person/total), visibility gaps, angle noise.
   Log per-clip table in DEVLOG.
2. Tune `RepCounter(down_deg, up_deg, min_dwell, alpha)` + `min_depth_deg`
   so counted == true. Keep hysteresis (down < up) + dwell; use
   `tests/test_reps.py` as regression. Record before/after thresholds.
3. Regression without video: store **small derived angle sequences or
   metadata** per clip in `tests/data/` (new, git-allowed — numbers only,
   no video) + `tests/test_clips.py` (new) asserting expected counts.
   Videos stay local-only.
4. Honest per-clip report: counted vs true, including failures. Failures
   documented = acceptable for gate; silent failures = not.

Files:

- `repcoach/reps.py` (threshold defaults only if justified by clips)
- `tests/data/*.json` (new, derived angles/metadata, tiny)
- `tests/test_clips.py` (new)
- `scripts/smoke_pose.py` (only if logging gaps found)
- `docs/DEVLOG.md`, `docs/BLOG_NOTES.md` (clip ideas + captions)

Proposed commits (per clip batch to keep log readable):

- `feat: tune rep thresholds against real clips (clip set A)`
- `test: add clip-derived rep regression without video`

### 6.4 Cue quality

1. Improve prompt: few-shot examples in `coach.py` /
   `session.prompt_with_history()` so cues are specific, imperative, varied
   (“Knees out.” “Chest up, go deeper.”) + occasional brief praise on good
   reps. Keep ≤10-word hard clip.
2. Policy: cooldown + no-repeat window + “don’t nag on consecutive good
   reps”. Implement in `Coach` or `RepSession` (prefer `Coach` pure + tested;
   do not leak policy into `runtime.py` threads). Log what changed.
3. Evaluate on fault clips from 6.3: per-clip cue list in DEVLOG. No medical
   claims; cues reference only measured stats (depth/tempo/drift/valid).

Files: `repcoach/coach.py`, `repcoach/session.py` (history use only),
`tests/test_coach.py`, `docs/DEVLOG.md`.

Proposed commit: `feat: specific varied cues with cooldown and no-nag rule`

### Gate 6 checklist (show user, wait for OK → 7)

- [ ] `pytest -q` green (count reported, e.g. 45 + new).
- [ ] `docs/TIMING.md` exists with LIVE numbers (median/p95/worst + conditions).
- [ ] Per-clip table: clip → true count → counted → detection rate → cues.
  All match or failures documented.
- [ ] DEVLOG entries for 6.1–6.4; BLOG_NOTES numbers/quotes/clips updated.
- [ ] Summary table shown; explicit user OK before milestone 7.

**Needs from user at Gate 6:** OK to proceed + any threshold/cue-style veto.

---

## Milestone 7: OpenClaw integration

Goal: drive RepCoach from chat, get summary back.

### 7.1 Research first — STOP if undocumented

1. Find how skills/tools/MCP servers register in **this** OpenClaw install:
   repo/docs, `openclaw --help`, config dir. Write findings incl. file paths
   + config format in `docs/OPENCLAW_INTEGRATION.md` (new) **before building**.
   Mark guesses `[CHECK]`.
2. **STOP:** ask for docs link / exact mechanism if not found; ask which chat
   channel for demo (Telegram/WhatsApp/webchat) + gateway setup.

Files: `docs/OPENCLAW_INTEGRATION.md` (new only). No code.

Proposed commit: `docs: document OpenClaw integration mechanism with CHECKs`

### 7.2 Control server (`repcoach/server.py`, FastAPI, localhost-only)

Spec (from brief, frozen here unless user changes scope):

- `POST /start {exercise, strictness: easy|normal|strict, source}` — one
  session at a time; 409 if busy; strictness maps to thresholds + cue style
  (log mapping).
- `POST /stop` — graceful stop, flush logs, join thread bounded.
- `GET /status` — state, rep_count, last_cue, live latency stats (rolling).
- `GET /summary` — reps, best/worst rep + timestamps, tempo trend, drift
  trend, median/p95 latency, plain-text recap for chat.
- Optional `GET /snapshot` — worst rep’s frame saved locally (path only,
  no video commit).
- Cross-cutting: bind `127.0.0.1` default; auth token from env var
  (name in docs, never value); clear error JSON; never block frame loop;
  `SessionRunner` in background thread owned by server module.

Tests: `tests/test_server.py` (new) with FastAPI `TestClient`, mock source +
mock LLM. Cover start/stop/status/summary, busy-409, stop-idle, auth-401,
strictness mapping.

Files: `repcoach/server.py`, `tests/test_server.py`,
`docs/OPENCLAW_INTEGRATION.md` (endpoint table update),
`docs/DEVLOG.md`.

Proposed commits:

- `feat: add localhost control server with auth and one-session guard`
- `test: cover control server with mock source`

### 7.3 OpenClaw skill/tool

1. Implement via mechanism from 7.1. Phrases:
   “start a squat set, strict form”, “stop”, “how did that go?”,
   “go easy on me” → endpoints. Replies short, chat-friendly, include
   summary text + snapshot if supported. Keep skill file small/readable.
2. E2E: mock source first, then live source, **through OpenClaw**.
   Record round-trip times: chat-command → session-started; `/summary`
   latency. Log real numbers.
3. Fallback rule: if an OpenClaw feature ≠ docs, log it, pick simplest
   working alternative, tell user. Demo never depends on unverified.

Files: skill/tool file(s) per 7.1 (location TBD — do not guess; `[CHECK]`),
`docs/OPENCLAW_INTEGRATION.md` (transcript + timings),
`docs/DEVLOG.md`, `docs/BLOG_NOTES.md`.

### Gate 7 checklist (show transcript, wait for OK → 8)

- [ ] Full chat transcript (1 interaction: start → stop → summary),
  secrets redacted.
- [ ] Round-trip times logged (command→started, /summary).
- [ ] Tests green; server binds localhost + auth verified.
- [ ] Explicit user OK before milestone 8.

**Needs from user at Gate 7:** chat channel access + OK.

---

## Milestone 8: Polish and robustness

### 8.1 HUD (`repcoach/ui.py`, new `repcoach/ui_theme.py`, contract-first)

- New `repcoach/contract.py` (or `repcoach/hud_state.py` — name frozen only
  after user OK since AGENTS.md requires ask before new public interfaces):
  `HudState` dataclass consumed by UI only.
- Required HUD: glowing skeleton green→amber→red by form quality; knee/hip
  arcs + degrees; big rep counter + form-score ring + flash on rep; cue
  caption (pending/streaming/final); latency strip (TTFT/total/tok-s) +
  mode badge LIVE/MOCK/SIMULATED; tempo sparkline; “step into frame” state;
  end-of-session summary card. Single dark high-contrast theme, one accent,
  sizes scale from window height (480p + 1080p).
- Perf: per-frame render < 5 ms measured + logged.
- `scripts/ui_demo.py` (new): mock feed → live HUD → export 10-s clip for
  review (local only, never committed).
- Docs: `form_score` is UI heuristic, not medical — say so in docs + code.

Tests: `tests/test_ui.py` (new, headless: contract mapping, render-time
budget with fake clock, badge states). No cv2 window in tests.

Proposed commits:

- `feat: add HudState contract and themed HUD`
- `feat: add HUD demo script exporting review clip`

### 8.2 Failure handling

Inject + test (each must keep counting, show degraded indicator, never
crash/freeze; short-timeout retries so one slow call ≠ stall):

- API timeout, 401, malformed stream, empty response
- TTS failure, camera disconnect, person leaves mid-rep, clip ends mid-rep

Files: `repcoach/runtime.py`, `repcoach/runner.py`, `repcoach/llm.py`
(retry only), `repcoach/ui.py` (degraded badge), `tests/test_runtime.py` /
`tests/test_runner.py` (new if needed), `docs/DEVLOG.md`.

Proposed commit: `feat: degrade gracefully on API/TTS/camera/person loss`

### 8.3 Preflight — `scripts/preflight.py` (new)

Green/red checklist, exit non-zero on red. Checks:

- camera opens, pose model file present, env var **names** present
  (never values), TTS works, API reachable with real round-trip time,
  server starts, OpenClaw channel reachable, free disk for recordings.

Test: `tests/test_preflight.py` (new, mocked) + one real run logged.

### 8.4 Hygiene

1. Secrets scan: working tree + full `git log -p` for key patterns, `.env`,
   `logs/`. Confirm redaction doesn’t eat `tokens`/`tokens_per_sec`
   (existing regression must stay green). Confirm `.gitignore` covers
   `.env`, `logs/`, videos, `models/`.
2. README quick-start verified from clean checkout in fresh venv (steps
   logged; fix drift).
3. `docs/HANDOFF.md` updated to new state (tests, numbers, gates, blockers).

### Gate 8 checklist (final report, then STOP)

- [ ] Tests green (final count reported).
- [ ] `preflight.py` all green (real run attached).
- [ ] HUD 10-s clip reviewed, render < 5 ms logged.
- [ ] Secrets scan clean (command + result quoted).
- [ ] HANDOFF + README current.
- [ ] Final status report shown. **Do NOT begin demo recording/content.**

---

## Sequencing / STOP summary (what I need from you)

1. **Before 6.1:** confirm `.env` names + `MODE=live` + allowed model.
2. **Before 6.3:** provide clip folder + per-clip truth (counts/boundaries).
3. **At Gate 6:** summary table → your OK.
4. **At 7.1:** docs link/mechanism if not found + demo channel + gateway info.
5. **At Gate 7:** full chat transcript → your OK.
6. **At Gate 8:** final report → stop. No demo work.

## Explicit non-goals (goes to `docs/REQUESTS.md`, not built)

- Milestone 9+.
- Authenticated multi-user server, cloud deploy, mobile app.
- Training/fine-tuning models; medical/diagnostic claims.
- Pi 5 port (PLAN milestone 7 — now renumbered? flag as scope question:
  brief’s 7/8 ≠ PLAN’s 6/7; PLAN.md renumber needed at execution start).

## Risks / open questions

- Live latency may stay > rep duration → TIMING.md may force
  mock-or-cached-cue demo; decide at Gate 6, not earlier.
- Clip pose quality unknown until 6.3; thresholds may need per-camera tuning.
- OpenClaw mechanism unknown until 7.1 — do not build server skill shape
  before `OPENCLAW_INTEGRATION.md`.
- `contract.py` is a new public interface → requires explicit scope OK.
- README + HANDOFF already stale on milestone numbers (PLAN says 6=server,
  7=Pi; brief says 6=validation, 7=integration, 8=polish). Reconcile at
  execution start and log plan change.

*Planned 2026-11-22 (Asia/Calcutta). No implementation in this step.*
