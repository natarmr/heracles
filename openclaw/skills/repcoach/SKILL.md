# RepCoach — OpenClaw Skill (sanitized, repo copy)

Source of truth: `~/.openclaw/plugin-skills/repcoach/SKILL.md` (installed). This repo copy is sanitized — no secrets.

## Control RepCoach from chat

Server: `repcoach/server.py` FastAPI, bind `127.0.0.1` only. Auth via env var `REPCOACH_SERVER_TOKEN` (name only, never value).
All chat phrases map to localhost via `system.run` curl:

- "start a squat set, strict form" -> `POST http://127.0.0.1:8000/start {"exercise":"squat","strictness":"strict","source":"mock"}`
- "go easy on me" -> `POST /start {"strictness":"easy"}`
- "stop" -> `POST /stop`
- "how did that go?" -> `GET /summary` (returns plain-text `recap` with MOCK label)

Token: skill reads `REPCOACH_SERVER_TOKEN` from environment at runtime, sends `Authorization: Bearer $REPCOACH_SERVER_TOKEN`. Never write token into `SKILL.md` or repo. See README demo steps.

Use `--llm mock` for milestone 7.
