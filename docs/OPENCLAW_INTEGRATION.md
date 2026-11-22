# OpenClaw Integration — Research (Milestone 7.1)

Date: 2026-11-22 Asia/Calcutta. Branch: `agent/review` (pre-merge). Mock LLM only for 7 until Kimi stable.

## What was checked

- `openclaw --help` → top commands: `agents`, `channels`, `config`, `plugins`, `mcp`, `gateway`, `browser`, `docs` [verified via `.\.tools/python` env, `openclaw 2026.11.6`]
- `openclaw channels list` → “no configured chat channels” (gateway reachable, loopback) [verified]
- `openclaw plugins list` → 48/79 enabled, stock extensions in `C:\Program Files\WindowsApps\...` [verified, truncated]
- Config: `C:\Users\A2-E8\.openclaw\openclaw.json` (5012 B), `openclaw.json.last-good`, `~/.openclaw/plugin-skills/` (browser-automation, canvas, windows-agent-handoff) [verified via `Get-ChildItem`]
- Repo: `repcoach/server.py` stub returns `{"status":"not_implemented"}` on all 4 routes [verified]
- This session channel: `webchat` direct (from `openclaw.inbound_meta.v2`) [verified]

Not checked yet (needs user/docs link): hosted OpenClaw docs URL for skill registration beyond local `openclaw.json` [CHECK].

## Where things live

- **Active config file:** `C:\Users\A2-E8\.openclaw\openclaw.json` [verified path from `openclaw config file` equivalent via `Get-ChildItem`]
  - `gateway: {mode:local, port:18789, bind:loopback, auth:{mode:token}}`
  - `agents.entries.repcoach.workspace: D:\Code\workoutgrader`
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

## Chosen mechanism for RepCoach (to be built in 7.2/7.3)

1. **Control server (7.2):** `repcoach/server.py` FastAPI, `127.0.0.1` default, env-token `REPCOACH_SERVER_TOKEN` [name only, never value], routes: `POST /start {exercise, strictness:easy|normal|strict, source?}`, `POST /stop`, `GET /status` (state/rep_count/last_cue/latency), `GET /summary` (reps best/worst/tempo/drift/median/p95/plain-text recap), `GET /snapshot` optional worst-frame. One session at a time, 409 if busy, 401 if token missing, never blocks frame loop (runner in background thread).

2. **OpenClaw skill/tool (7.3):** Two equivalent paths, simplest first [CHECK which the demo channel supports]:
   - **A. Plugin-skill (local):** add `~/.openclaw/plugin-skills/repcoach/SKILL.md` that maps natural phrases (“start a squat set, strict form”, “stop”, “how did that go?”, “go easy on me”) → `curl http://127.0.0.1:PORT/start|stop|status|summary` via `system.run` [gateway.commands.allow includes `system.run` per `openclaw.json:gateway.nodes.commands.allow` — therefore allowed]. Reply is short chat-friendly summary + optional `snapshot` path when present. Keep file small/readable.
   - **B. MCP server (alternative):** `openclaw mcp add --name repcoach --command "python -m repcoach.mcp_server"` [CHECK if packaging needed] exposing tools `repcoach_start/stop/status/summary`. Pick A unless channel requires B.

Both keep `mock` for 7 until Kimi stable; real round-trips logged as `chat command → session started` and `/summary` latency.

## What I still need from you (7.1 STOP)

- Docs link or exact mechanism if your OpenClaw install uses something other than `plugin-skills/SKILL.md` + `system.run` curl to localhost [CHECK — I have not fetched `https://docs.openclaw.ai` yet].
- Which chat channel you’ll demo with (Telegram/WhatsApp/webchat) and gateway setup — currently `webchat` direct only, no channel configured (`channels list` empty), so tell me the target.
- Confirmation that `REPCOACH_SERVER_TOKEN` (new env name) and `127.0.0.1` bind are acceptable for localhost-only auth.

## Verification for 7.1

- `openclaw channels list` → 0 channels (so demo channel must be added or use webchat) — captured above.
- `openclaw.json` gateway port 18789 loopback token — not committed, names only.
- No secrets printed; no number invented.

*Next: 7.2 implements `server.py` per this doc, tested via `TestClient` with mock source/LLM; 7.3 adds the skill file and end-to-end mock transcript.*
