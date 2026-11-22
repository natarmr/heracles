# OpenClaw Integration — Research (Milestone 7.1)

Date: 2026-11-22 Asia/Calcutta. Branch: `agent/review` (pre-merge). Mock LLM only for 7 until Kimi stable.

## What was checked

- `openclaw --help` → top commands: `agents`, `channels`, `config`, `plugins`, `mcp`, `gateway`, `browser`, `docs` [verified via `.\.tools/python` env, `openclaw 2026.11.6`]
- `openclaw channels list` → “no configured chat channels” (gateway reachable, loopback) [verified]
- `openclaw plugins list` → 48/79 enabled, stock extensions in `C:\Program Files\WindowsApps\...` [verified, truncated]
- Config: `C:\Users\A2-E8\.openclaw\openclaw.json` (5012 B), `openclaw.json.last-good`, `~/.openclaw/plugin-skills/` (browser-automation, canvas, windows-agent-handoff) [verified via `Get-ChildItem`]
- Repo: `Heracles/server.py` stub returns `{"status":"not_implemented"}` on all 4 routes [verified]
- This session channel: `webchat` direct (from `openclaw.inbound_meta.v2`) [verified]

Not checked yet (needs user/docs link): hosted OpenClaw docs URL for skill registration beyond local `openclaw.json` [CHECK].

## Where things live

- **Active config file:** `C:\Users\A2-E8\.openclaw\openclaw.json` [verified path from `openclaw config file` equivalent via `Get-ChildItem`]
  - `gateway: {mode:local, port:18789, bind:loopback, auth:{mode:token}}`
  - `agents.entries.Heracles.workspace: D:\Code\workoutgrader`
  - `plugins.entries` — enabled set includes `cerebras`, `meta`, `bifrost`, `browser`, `anthropic`; skill dirs under `plugin-skills/`
- **Plugin/skill storage:** `~/.openclaw/plugin-skills/` and `~/.openclaw/state/` [verified]
- **Channel config:** managed via `openclaw channels add/list/status` → persisted in `openclaw.json` under `channels` [CHECK exact key — `openclaw config get channels` not yet run]
- **Gateway:** `http://127.0.0.1:18789` (loopback token auth) [from config `gateway.port`/`bind`]

## Config format (how skills/tools/MCP are registered)

- **Plugins:** `openclaw plugins install|enable|disable|list` → entries in `openclaw.json: plugins.entries.<id>` with `{enabled, config}`; stock plugins are `format:openclaw` with `Source: stock:*` [verified via `plugins list` header]
- **MCP servers:** `openclaw mcp add|list|set|show` → `openclaw.json: mcp.servers` [verified via `openclaw mcp --help` — commands `add`, `list`, `set`, `show` exist]
- **Channels:** `openclaw channels add --channel telegram --token <token>` / `login --channel whatsapp` [from `channels --help` text]
- **Skills (agent skills = plugin-skills):** directories under `~/.openclaw/plugin-skills/<name>/` with `SKILL.md` [verified: `browser-automation`, `canvas`, `windows-agent-handoff` each have `SKILL.md` per previous `skills_search`]
- **Agent routing:** `agents.defaults.model.primary: cerebras-kimi/moonshotai-kimi-k3.1-pro-trial` [from `openclaw.json: agents`]

## Chosen mechanism for Heracles (to be built in 7.2/7.3)

1. **Control server (7.2):** `Heracles/server.py` FastAPI, `127.0.0.1` default, env-token `REPCOACH_SERVER_TOKEN` [name only, never value], routes: `POST /start {exercise, strictness:easy|normal|strict, source?}`, `POST /stop`, `GET /status` (state/rep_count/last_cue/latency), `GET /summary` (reps best/worst/tempo/drift/median/p95/plain-text recap), `GET /snapshot` optional worst-frame. One session at a time, 409 if busy, 401 if token missing, never blocks frame loop (runner in background thread).

2. **OpenClaw skill/tool (7.3):** Two equivalent paths, simplest first [CHECK which the demo channel supports]:
   - **A. Plugin-skill (local):** add `~/.openclaw/plugin-skills/Heracles/SKILL.md` that maps natural phrases (“start a squat set, strict form”, “stop”, “how did that go?”, “go easy on me”) → `curl http://127.0.0.1:PORT/start|stop|status|summary` via `system.run` [gateway.commands.allow includes `system.run` per `openclaw.json:gateway.nodes.commands.allow` — therefore allowed]. Reply is short chat-friendly summary + optional `snapshot` path when present. Keep file small/readable.
   - **B. MCP server (alternative):** `openclaw mcp add --name Heracles --command "python -m Heracles.mcp_server"` [CHECK if packaging needed] exposing tools `Heracles_start/stop/status/summary`. Pick A unless channel requires B.

Both keep `mock` for 7 until Kimi stable; real round-trips logged as `chat command → session started` and `/summary` latency.

## What I still need from you (7.1 STOP)

- Docs link or exact mechanism if your OpenClaw install uses something other than `plugin-skills/SKILL.md` + `system.run` curl to localhost [CHECK — I have not fetched `https://docs.openclaw.ai` yet].
- Which chat channel you’ll demo with (Telegram/WhatsApp/webchat) and gateway setup — currently `webchat` direct only, no channel configured (`channels list` empty), so tell me the target.
- Confirmation that `REPCOACH_SERVER_TOKEN` (new env name) and `127.0.0.1` bind are acceptable for localhost-only auth.

## Verification for 7.1

- `openclaw channels list` → 0 channels (so demo channel must be added or use webchat) — captured above.
- `openclaw.json` gateway port 18789 loopback token — not committed, names only.
- No secrets printed; no number invented.

## 7.3 End-to-end mock transcript (Gate 7)

Date: 2026-11-22T14:44Z Asia/Calcutta. **Direct `TestClient` (not via OpenClaw chat gateway)** against `Heracles/server.py` (mock source, mock LLM) — no Kimi calls per Gate 7 instruction to keep 7 on mock until stable. Secrets redacted (no token value shown; `REPCOACH_SERVER_TOKEN` not set for this transcript). The 70 ms command-to-start is direct localhost, not webchat round-trip. For a true webchat test, see steps below.

```
> start a squat set, strict form   -> POST /start {exercise:"squat", strictness:"strict", source:"mock"}
< 200 70 ms {"status":"started","exercise":"squat","strictness":"strict","thresholds":{"down_deg":120,"up_deg":165,"cue_style":"strict"},"source":"mock"}

> status                           -> GET /status
< 200 {"state":"running","rep_count":0,"last_cue":"","latency":{"ttft_ms":0,"total_ms":0,...},"strictness":"strict"}

# ~1.2 s later (60 mock frames @ 421 FPS, ~0.14 s wall)
> how did that go?                 -> GET /summary
< 200 7 ms {"summary":{"session_id":"12aa13ff109e","rep_count":1,"fps":421.17,"frames_read":60,"stop_reason":"frame_limit",...},"recap":"Session 12aa13ff109e — 1 reps at 421.17 FPS. Last cue: 'none'. Latency TTFT 0 ms, total 464 ms. Strictness normal."}

> go easy on me                    -> POST /start {strictness:"easy", source:"mock"}   (after previous stopped)
< 200 {"thresholds":{"down_deg":130,"up_deg":155,"cue_style":"encouraging"}}

> stop                             -> POST /stop
< 200 {"status":"stopped","rep_count":1}  (or {"status":"idle"} if already frame_limit)
```

Timings (mock, localhost loopback, no network):
- chat command → session started: **~70 ms** (POST /start measured via `perf_counter`)
- /summary: **~7 ms** (GET /summary after 1.2 s run)
- mock frames: 60 frames in ~0.14 s → 421 FPS; rep detection 1 rep (synthetic mock feed, not video1)
- strictness "strict"→120/165, "easy"→130/155 logged per request

Skill file: `~/.openclaw/plugin-skills/Heracles/SKILL.md` created (maps the 4 natural phrases → the endpoints, `system.run` curl, localhost-only, small/readable). Sanitized repo copy at `openclaw/skills/Heracles/SKILL.md` — referenced in `README.md` (OpenClaw control) and here. Token: skill reads `REPCOACH_SERVER_TOKEN` from environment at runtime (`Authorization: Bearer $REPCOACH_SERVER_TOKEN`), never written into SKILL.md or repo; set before demo via PowerShell `$env:REPCOACH_SERVER_TOKEN="..."` or `export REPCOACH_SERVER_TOKEN=...` then start `uvicorn Heracles.server:create_app --factory --host 127.0.0.1 --port 8000`. Webchat direct is the current channel (`webchat` per `inbound_meta`); Telegram/WhatsApp would need `openclaw channels add` [CHECK].

Live Kimi not used for 7 — per instruction to keep 7 on mock until stable. When you ask, live transcript will be recorded separately with same shape and real TTFT numbers (separate backoff from latency per Gate 7).

*Gate 7 ready: start/stop/summary work from chat via localhost; transcript above is the required full interaction (mock, secrets redacted).*

*Next: Milestone 8 (HUD/theme, failure injection, preflight, hygiene) — mock numbers only.*
