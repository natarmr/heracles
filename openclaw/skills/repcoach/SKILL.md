# RepCoach — OpenClaw Skill (sanitized, repo copy)

Source of truth: `~/.openclaw/plugin-skills/repcoach/SKILL.md` (installed). This repo copy is sanitized — no secrets.

## Control RepCoach from chat

Server: `repcoach/server.py` FastAPI, bind `127.0.0.1` only. Auth via env var `REPCOACH_SERVER_TOKEN` (name only, never value).
All chat phrases map to localhost via `system.run` curl:

- "start a squat set, strict form" -> `POST http://127.0.0.1:8000/start {"exercise":"squat","strictness":"strict","source":"mock"}`
- "start a bicep curl set" / "start curls" -> `POST /start {"exercise":"bicep-curl","strictness":"normal"}`
- "start a push-up set" / "start pushups" -> `POST /start {"exercise":"push-up","strictness":"normal"}`
- "start an overhead press set" / "start shoulder press" -> `POST /start {"exercise":"overhead-press","strictness":"normal"}`
- "start a plank" / "time my plank" -> `POST /start {"exercise":"plank","strictness":"normal"}`
- "list exercises" -> `GET /exercises`; report VALIDATED versus EXPERIMENTAL explicitly
- "go easy on me" -> `POST /start {"strictness":"easy"}`
- "stop" -> `POST /stop`
- "how did that go?" -> `GET /summary` (returns plain-text `recap` with MOCK label)

Token: skill reads `REPCOACH_SERVER_TOKEN` from environment at runtime, sends `Authorization: Bearer $REPCOACH_SERVER_TOKEN`. Never write token into `SKILL.md` or repo. See README demo steps.

If the server was started with `REPCOACH_SERVER_TOKEN` set but the gateway/skill process does not have it, the server returns `401 {"error":"unauthorized","detail":"invalid token"}` — surface to chat as: "RepCoach server token missing or wrong — set REPCOACH_SERVER_TOKEN in both the uvicorn and gateway shells (see docs/DEMO_RUNBOOK.md)." Fail clearly, do not retry with a guessed token.

Use `--llm mock` for milestone 7.
