# AGENTS.md — RepCoach

Scaffold-only hackathon repo. Read `PLAN.md` before changing code.

## Hard constraints
- Milestones 0-4 are done. Milestone 5 was approved on 2026-11-22; follow `docs/MILESTONE5.md`. The FastAPI server and Pi port remain NOT started — do not implement them until the user says so.
- `docs/DEVLOG.md` and `docs/BLOG_NOTES.md` are deliverables: append an ISO-timestamped entry for every decision, problem, fix, measurement or plan change.
- Commit one logical step at a time with descriptive messages; the commit log is part of the requested timeline.
- Never print or commit secrets. There is no `.env` yet; mock mode needs none. Use `Settings.safe_dict()` for printable config.

## Commands (verified)
- No `python` on PATH on this Windows box. Use `py -3.12` or `.\.venv\Scripts\python.exe`; the venv already has all deps installed. Alternatively activate it with `.\.venv\Scripts\Activate.ps1` (may need `Set-ExecutionPolicy -Scope Process Bypass` once).
- Fallback runner: if the venv is unusable in an isolated Windows account, use the gitignored repo-local `.\.tools\python\python.exe` (embedded Python 3.12.10, pytest 9.2.0). The executable is inside the `python\` folder — it is NOT at `.tools\python.exe`. Both runners passed the full suite on 2026-11-22.
- No CI, lint, typecheck or lockfile. Verification = `python -m pytest -q` (45 tests: 9 angles + 5 metrics + 9 reps + 9 runtime + 7 session + 6 CLI) plus smoke scripts. `pyproject.toml` already sets `addopts = -q`.
- Focused tests: `python -m pytest tests/test_reps.py -q`, or `python -m pytest tests/test_reps.py::test_full_squat_counts_exactly_one_rep -q`.
- Run scripts from the repo root: `python scripts/smoke_camera.py --synthetic --frames 20`, `python scripts/smoke_pose.py --synthetic --frames 5`, `python scripts/smoke_llm_latency.py --n 10`, `python scripts/smoke_tts.py --speaker null`, `python scripts/smoke_session.py --synthetic --frames 30 --headless`, `python scripts/summarize_logs.py`.
- `smoke_llm_latency.py` appends redacted JSONL to `logs/` (relative to cwd); `--no-log` disables it. `--source` overrides `.env` on main and camera scripts.

## Architecture gotchas
- Platform seams are ABC interfaces in `capture.py`, `pose.py`, `speak.py`, `llm.py`, each with a mock/null implementation in the same module. `angles.py`, `reps.py`, `metrics.py`, `config.py` are real; `main.py` + `runner.py` wire the milestone-5 loop; `coach.py` is partial; `server.py` is a stub and `ui.py` a minimal HUD.
- MediaPipe 1.2.3 is installed and removed `mp.solutions`; `pose.py` detects legacy vs Tasks API at runtime. Tasks mode needs `REPCOACH_POSE_MODEL_PATH` — the model is already at `models/pose_landmarker_lite.task` (gitignored); don't re-download. Without it, `smoke_pose.py` SKIPs with guidance.
- Redaction trap: never add a bare `token` or `auth` alternative to `_SECRET_KEY_PATTERN` in `metrics.py` — it matches our own `tokens`/`tokens_per_sec` keys and silently replaces measurements with `[REDACTED]`. Regression test: `tests/test_metrics.py`.
- If `summarize_logs.py` raises `ValueError: could not convert string to float: '[REDACTED]'`, the log was written by the old regex; delete `logs/` and re-run the smoke script.
- Latency semantics: for rate metrics (tok/s) worst = min, not max. Token counts are `ceil(chars/4)` estimates, not tokenizer output — don't report them as exact.
- Mock LLM baseline (10 streams): TTFT median 30.5 ms, total median 88.6 ms. Real Cerebras/Kimi measured 2026-11-22: TTFT 4371.9 / 8875.9 ms on two successful calls; 14 others failed with 429/timeouts. `.env` now has mode=live, model `moonshotai-kimi-k3.1-pro-trial`, key in `REPCOACH_LLM_API_KEY`. Never print its value. Live path is not demo-ready on latency.

## Harness handoff
- First file for a fresh agent: `docs/HANDOFF.md` — verified repo state, commands, measurements, open questions.
- OpenClaw is the harness from here; opencode built milestones 0-4. Keep the devlog/blog cadence and ask before starting milestone 5.
- Run `.\.venv\Scripts\python.exe -m pytest -q` before every commit.
