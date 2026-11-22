# DEMO_RUNBOOK — Live demo with real camera + live Kimi (feat/m9 -- demo recording tooling)

> Copy-pasteable on Windows / PowerShell. Mock is the fallback; live Kimi is rate-limited (see TIMING.md) so keep live calls to a handful spaced as in step 7.
> Secrets: never paste values into chat, never commit .env. Env var **names only** below.

## What you need

- Repo on `feat/m9` (from `feat/m8`), `.\.tools\python\python.exe` has deps, `models/pose_landmarker_lite.task` present, `videos/video1.mp4` for offline check, real camera for live
- Env: `REPCOACH_LLM_MODE`, `REPCOACH_LLM_BASE_URL`, `REPCOACH_LLM_MODEL`, `REPCOACH_LLM_API_KEY`, `REPCOACH_SERVER_TOKEN`, `REPCOACH_POSE_MODEL_PATH`
- Two PowerShell terminals: **A = uvicorn (control server)** and **B = OpenClaw gateway/chat** — both must see `REPCOACH_SERVER_TOKEN` (they are separate processes)

## Where to set REPCOACH_SERVER_TOKEN so both processes see it

Setting it only in the uvicorn shell (`$env:REPCOACH_SERVER_TOKEN="..."` in terminal A) **does not** make the OpenClaw gateway (terminal B / background service) see it. Do **one** of these so both see the same token:

**Option 1 — set in both shells (simplest for local demo):**
```powershell
# In terminal A (uvicorn) and also in terminal B (where you run `openclaw` or start gateway):
$env:REPCOACH_SERVER_TOKEN="a-random-token-string"
# verify (names only, value redacted in logs):
echo "token set: $($env:REPCOACH_SERVER_TOKEN.Length) chars"
```

**Option 2 — persistent for this Windows user (both new terminals inherit):**
```powershell
setx REPCOACH_SERVER_TOKEN "a-random-token-string"
# close and reopen both terminals, then verify:
[Environment]::GetEnvironmentVariable("REPCOACH_SERVER_TOKEN","User")
```

**Option 3 — gateway config (if you run OpenClaw as a service):** set the env in the service’s environment (e.g. systemd `Environment=` or Windows service env), then restart gateway.

The skill (`openclaw/skills/Heracles/SKILL.md` and `~/.openclaw/plugin-skills/Heracles/SKILL.md`) reads `REPCOACH_SERVER_TOKEN` at runtime and sends `Authorization: Bearer $REPCOACH_SERVER_TOKEN`. If missing while server expects a token, the skill calls fail with:
```
401 {"error":"unauthorized","detail":"invalid token"}
```
and the skill should reply: **“Heracles server token missing or wrong — set REPCOACH_SERVER_TOKEN in both the uvicorn and gateway shells (see DEMO_RUNBOOK).”** No value is ever written into SKILL.md or the repo.

## Preflight (do this first, every time)

In repo root `D:\Code\workoutgrader`, either terminal:

```powershell
.\.tools\python\python.exe scripts/preflight.py
```

Checks (GREEN/RED): camera 0, `models/pose_landmarker_lite.task` (~5.8 MB), env var **names** (`Settings.safe_dict()` — API key not shown), TTS (`null` OK), **API reachable with one real round trip** (`OpenAI(...).models.list()` → `...ms, N models`), server `create_app()` import. Exit `0` = all green (fallback still ` --synthetic --llm mock`); `1` = fix RED before recording. This does **one** live call only when `REPCOACH_LLM_MODE=live`; otherwise mock.

## Live demo — exact commands

### Terminal A — start control server (keeps running)

```powershell
cd D:\Code\workoutgrader
# set token so this process and gateway both see it (see above)
$env:REPCOACH_SERVER_TOKEN="a-random-token-string"
$env:REPCOACH_POSE_MODEL_PATH="models/pose_landmarker_lite.task"
$env:REPCOACH_LLM_MODE="live"   # or "mock" for offline guarantee
# ensure model/key are in .env (names only here); do not paste values
.\.tools\python\python.exe -m uvicorn Heracles.server:create_app --factory --host 127.0.0.1 --port 8000 --log-level info
# -> Uvicorn running on http://127.0.0.1:8000
```

Leave A running.

### Terminal B — chat control + run app live (mock-first, then live when you ask)

Chat phrases (webchat direct, via the Heracles skill at `~/.openclaw/plugin-skills/Heracles/SKILL.md`):

- `start a squat set, strict form` → `POST http://127.0.0.1:8000/start {"exercise":"squat","strictness":"strict","source":"mock"}` (or `"source":"camera"` for real camera)
- `go easy on me` → `POST /start {"strictness":"easy"}`
- `stop` → `POST /stop`
- `how did that go?` → `GET /summary` → recap with `MOCK` label when mock, `LIVE` when live

For a direct live run without chat (copy-pasteable):

```powershell
cd D:\Code\workoutgrader
$env:REPCOACH_SERVER_TOKEN="a-random-token-string"
$env:REPCOACH_POSE_MODEL_PATH="models/pose_landmarker_lite.task"
# live with real camera, record HudState for replay
.\.tools\python\python.exe main.py --source camera --llm live --record-state states.jsonl
# headless mock (offline guarantee, CI gate):
.\.tools\python\python.exe main.py --synthetic --frames 30 --llm mock --record-state states.jsonl --no-ui
# or file clip:
.\.tools\python\python.exe main.py --source videos/video1.mp4 --llm mock --no-ui
```

Or one-command launcher (runs preflight, then live):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_demo.ps1
# options: -Mock, -Source camera, -Frames 120
```

### Demo recording mode (feat/m9)

See docs/DEMO_SHOTLIST.md for 20-sec structure and docs/OPENCLAW_CLIP.md for 10-sec chat clip. Use --demo for clean HUD (no debug text, 3-2-1 countdown, LIVE/MOCK/DEGRADED badge, LOCAL vs AI COACH labels). Use --record-take N for takes/take_N.mp4 (1080p if supported else native) + .states.jsonl + .alerts.jsonl (takes/ gitignored). Review with scripts/review_takes.py and trim with scripts/make_clip.py (ffmpeg else opencv). For TTS audio, use OBS Window Capture or Game Bar Win+G recording the HUD window only with system audio -- takes/take_N.mp4 is HUD video only. Kimi window: run_demo.ps1 -Demo -Live checks logs/kimi_probe.jsonl recent 30m, prompts DEGRADED/off if stale, never mock as live.

### HUD settings for recording (feat/m9 demo mode)

- HUD is in `Heracles/ui.py` via `HudState` (mode badge `LIVE`/`MOCK`/`SIMULATED`, degraded pill when last LLM failed, <5 ms via `scripts/ui_demo.py --bench`)
- Theme single-sourced at `Heracles/ui_theme.py` (accent, scale from window height — works 480p and 1080p)
- For screen recording on laptop: window 1280x720, good light, side-on hip height 1.5–2 m, 720p30 horizontal
- Export 10-sec HUD clip for review without camera: `.\.tools\python\python.exe scripts/ui_demo.py --mp4 demo_hud.mp4 --frames 300` and ` --png-dir demo_frames`

### Recording

- Use OBS / Windows Game Bar, capture the `main.py --display` window or the `site/index.html` hero
- Keep `SIMULATED` label visible on any delayed baseline (`scripts/make_demo.py --clip videos/video1.mp4 --delay-ms 2500 --out demo.mp4`)

## Checklist — verify first

- [ ] `scripts/preflight.py` → all GREEN (or only camera RED → use `--synthetic`)
- [ ] `site/data/latency.json` shows `MOCK` 30.5 ms vs `LIVE` 4–9 s (not demo-ready) — page says “pending” if missing
- [ ] `REPCOACH_SERVER_TOKEN` set in **both** terminals A and B (see above); test with `curl -H "Authorization: Bearer $env:REPCOACH_SERVER_TOKEN" http://127.0.0.1:8000/status` → 200, without header → 401
- [ ] Server `create_app()` imports (preflight checks this)
- [ ] `.\.tools\python\python.exe -m pytest -q` → 80 passed (on feat/m9 -- demo recording tooling)
- [ ] `.\.tools\python\python.exe scripts/ui_demo.py --bench` → avg <5 ms
- [ ] Disk space for `logs/*.jsonl` and `states.jsonl` + `videos/` not committed (`.gitignore` covers `*.mp4`, `.env`, `logs/`, `models/`)
- [ ] No secrets in `logs/` (redacted) — run secrets scan (see Gate 8 report)

Live API: keep to a handful of spaced single calls, only when asked. Mock is the honest demo path until Kimi rate-limit improves. See `docs/TIMING.md` for the per-rep budget and `docs/OPENCLAW_INTEGRATION.md` for the skill transcript, `docs/DEMO_SHOTLIST.md` for the 20-sec story and `docs/OPENCLAW_CLIP.md` for the 10-sec chat clip.

---

## Takes workflow quick ref (feat/m9)

preflight -> run_demo -Demo -Live -RecordTake N -> review_takes --take N -> (make_clip trim) -> caption with LOCAL vs AI COACH. Checklist: review_takes shows mode, DEGRADED periods, false-looking flags. Stills in takes/stills/ 1080p. takes/ gitignored.
