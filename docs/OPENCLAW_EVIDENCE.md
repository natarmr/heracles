# OpenClaw Evidence — RepCoach (M11)

**Branch:** `feat/m10` (`46e2b1f`), 110 tests. No auto-post; you post.

## How OpenClaw is used

- **Gateway:** OpenClaw Gateway `local` mode, `loopback` bind, `port 18789`, `auth mode token` (from `C:\Users\A2-E8\.openclaw\openclaw.json: gateway`). Verified via `openclaw --help` + `openclaw channels list` (0 channels, gateway reachable loopback).
- **Skill path:** Repo sanitized copy `openclaw/skills/repcoach/SKILL.md` → installed at `~/.openclaw/plugin-skills/repcoach/SKILL.md` (copied via `Copy-Item`, verified `Get-Content`). Skill maps natural phrases via `system.run` curl (allowed per `gateway.nodes.commands.allow` includes `system.run`) to localhost control server — no separate MCP server (alternative B marked [CHECK] not used).
- **Control server:** `repcoach/server.py` FastAPI, `127.0.0.1` only, `REPCOACH_SERVER_TOKEN` env (name only, never value, `Settings.safe_dict` style). Endpoints: `POST /start {exercise, strictness:easy|normal|strict, source}`, `POST /stop`, `GET /status`, `GET /summary` (recap with MOCK label), `GET /snapshot` (stub). Single session (409 if busy, 401 if token mismatch, 400 if bad strictness), background `SessionRunner` thread (never blocks).

## What was verified

- **Direct HTTP (verified):** `TestClient` against `create_app()` on `feat/m10` — `POST /start` strict 70 ms, `GET /status` 200, `GET /summary` after 1.2s mock 60 frames @421 FPS `1 rep` 7 ms, `POST /stop` 200, `strictness` thresholds `easy 130/155`, `normal 125/160`, `strict 120/165`, `MOCK` label + `1 rep` grammar, `auth 401` when token set, `409` busy. Tests: `tests/test_server.py` 4 passed on `.tools/python`. Transcript redacted (no token values) in `docs/OPENCLAW_INTEGRATION.md` §7.3.
- **OpenClaw webchat (verified as NOT through gateway for Gate 7):** Gate 7 transcript was **direct `TestClient`**, honestly noted as `not via OpenClaw webchat gateway` in `docs/OPENCLAW_INTEGRATION.md` (webchat `direct` per `inbound_meta`). **CANNOT VERIFY** that the same `POST` via `system.run` curl from webchat would succeed in this account (gateway `system.run` is allowed per config, but no live webchat-to-gateway curl was demonstrated in this run). Skill file exists and is small/readable.

**Transcript (redacted, direct):**
```
> POST /start {"exercise":"squat","strictness":"strict","source":"mock"} → 200 70ms {"thresholds":{"down_deg":120,"up_deg":165}}
> GET /status → 200 {"state":"running"|"stopped","rep_count":1,"strictness":"strict"}
> GET /summary → 200 7ms {"recap":"Session … — 1 rep at 421 FPS (MOCK). MOCK latency … Strictness strict."}
> POST /stop → 200
```
No `REPCOACH_SERVER_TOKEN` value shown; `Authorization: Bearer $REPCOACH_SERVER_TOKEN` is env-only.

## 5-step reproduction for a judge (Windows, PowerShell, no secrets posted)

1. **Set token in BOTH shells** (uvicorn + gateway): ` $env:REPCOACH_SERVER_TOKEN="choose-random"` or `setx ...` then reopen — see `docs/DEMO_RUNBOOK.md` “Where to set token”. Verify `curl -H "Authorization: Bearer $env:REPCOACH_SERVER_TOKEN" http://127.0.0.1:8000/status` → 200 with token, 401 without.
2. **Start control server (shell A):** `cd workoutgrader; $env:REPCOACH_SERVER_TOKEN="..."; .\.tools\python\python.exe -m uvicorn repcoach.server:create_app --factory --host 127.0.0.1 --port 8000`
3. **In OpenClaw webchat (shell B):** say `start a squat set, strict form` → skill does `system.run curl POST http://127.0.0.1:8000/start {"exercise":"squat","strictness":"strict","source":"mock"}` → expect `200 thresholds 120/165`.
4. **Say** `how did that go?` → skill does `GET /summary` → expect `200 recap` with `MOCK` and `Strictness strict`.
5. **Say** `stop` → `POST /stop` → `200`. Or directly `curl` the 4 endpoints as in `README:OpenClaw control`.

Mark [CHECK]: Webchat → `system.run` path is config-allowed but not live-demonstrated in this isolated account; direct HTTP is verified. Standard OpenClaw build vs speed-patched build for public footage is **unknown** — state as unknown.

## Files

- Skill: `openclaw/skills/repcoach/SKILL.md` (repo) → `~/.openclaw/plugin-skills/repcoach/SKILL.md` (installed)
- Research: `docs/OPENCLAW_INTEGRATION.md` (gateway 18789, channels 0, [CHECK] for hosted docs)
- Server: `repcoach/server.py`, tests `tests/test_server.py`
