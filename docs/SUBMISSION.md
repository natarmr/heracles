# Submission — Heracles (M11, laptop `v1.0-laptop` placeholder)

> You post; this file is copy-paste text with placeholders for video repo links. No auto-post.

## 2-sentence pitch
Heracles watches your squat through the webcam, counts reps locally with MediaPipe, and speaks a cue of ≤10 words — local alerts are 0-frame (before next rep), the AI coach Kimi via Cerebras was ~4.4s `n=1` when available. The HUD shows latency, TTFT and tokens/sec because a late cue is a useless cue.

## 150-word description
Heracles is a Windows/Python 3.12 first, Windows-tested (only Windows has been tested; a Raspberry Pi port wasn't completed) squat coach built for a 24-hour hackathon. Capture → local MediaPipe Tasks pose → `angles.py` + `RepCounter` (EMA, hysteresis, min-dwell) → per-rep features → `Coach` (compact JSON prompt, 10-word hard clip, few-shot) → `LLMClient` (Mock offline or Live Kimi `moonshotai-kimi-k3.1-pro-trial` via `https://api.cerebras.ai/v1` streaming) → `Speaker` (null/pyttsx3). Two single-slot daemon workers (LLM + speech) keep the frame thread selfish; newer rep supersedes stale work. HUD (`Heracles/ui.py` + `ui_theme.py`) via `HudState` `contract.py` shows skeleton glow, knee/hip arcs, rep counter, form-score ring, cue caption, latency strip `LIVE/MOCK/SIMULATED` + `DEGRADED`, tempo sparkline, <5 ms render. Control server `Heracles/server.py` (FastAPI `127.0.0.1`, token `REPCOACH_SERVER_TOKEN`) + skill `openclaw/skills/Heracles/SKILL.md` lets OpenClaw chat `start a squat set, strict form` → `/start`, `how did that go?` → `/summary`. Honest demo replays same frames left real vs right `SIMULATED +Nms delay (not a real provider)`. Local alerts are the reliable real-time layer (0-frame, 38° lean/4-frame/bottom-gated).

## How OpenClaw is used
Gateway `local` loopback `18789` token, skill at `openclaw/skills/Heracles/SKILL.md` installed to `~/.openclaw/plugin-skills/Heracles/SKILL.md`, `system.run` curl to `http://127.0.0.1:8000/start|stop|status|summary` (allowed per `gateway.nodes.commands.allow`). Four phrases map to endpoints; `GET /summary` recap is chat-friendly with `MOCK` label. Verified via direct `TestClient` 70 ms start / 7 ms summary on `feat/m10` (110 tests); webchat → `system.run` path is config-allowed but not live-demonstrated in this isolated account — marked unverified in `docs/OPENCLAW_EVIDENCE.md` with 5-step reproduction.

## How Kimi on Cerebras is used and what happened (only facts from logs)
Kimi `moonshotai-kimi-k3.1-pro-trial` via `https://api.cerebras.ai/v1` streaming, `SYSTEM_PROMPT` concise coach, `max_tokens 128` `reasoning low`, 10-word clip. Logs: `16 attempts` 2026-11-22T15:57Z — **2 successes (n=2)** TTFT `4371.9` & `8875.9` ms, total `4374.7`/`8884.5` ms, **14 failures** `13× 429 RateLimitError: high traffic` + `1× timeout` (headers `x-should-retry:false`, no `Retry-After`/`rate-limit`, cloudflare). Probe `logs/kimi_probe.jsonl` single streaming cue same contract 2026-11-22T23:10Z — **1 success (n=1)** TTFT `4426` ms / total `4470` ms, still 30–60× mock. *Cue outputs are ~11–13 tokens, so tok/s is dominated by TTFT and isn't meaningful at this length; we report TTFT and total instead.* All redacted via `metrics.redact`; backoff `250ms/5s cap` not counted in `generation_ms`. Other models on same key (`gpt-oss-120b` 621 ms, `qwen-3.8-27b` 465 ms) work but product is Kimi-only per `config.is_kimi_model` guard.

## What is local vs AI coach
- **Local (base layer, always):** `angles.torso_lean_deg` + `coach.local_faults` — forward lean >38° (baseline +35, 4 consecutive bottom frames, hold 18f 0.6s, at most once per rep) and shallow depth <45°/invalid — 0-frame, shown as red `⚠ FORWARD LEAN` pill even when Kimi `DEGRADED`. Verified on `videos/video1.mp4` 681f 22.7s 678/681 pose 99.5% → **0 false alerts** after fix (was 313), synthetic 55° lean fires exactly once in bottom (`tests/test_alerts.py`). No faulty real clip yet — true positives synthetic only [CHECK].
- **AI coach (optional, when Kimi available):** Streaming Kimi cue ≤10 words, `MOCK` 30.5 ms vs live ~4.4s n=1 — honest demo uses mock; live is `DEGRADED` pill when 429/timeout.

## Honest limitations
Form coach, not medical advice. Thresholds tuned on one side-view clip `video1` only; not validated across lifters/angles. Kimi intermittently available (2/16 + probe 1/1) — mock is fallback. Pose synthetic 30.8 FPS, camera median 31.7 FPS (virtual?). TTS `pyttsx3` not measured audibly (null in CI). `thresholds` [CHECK] fault clip not yet collected. Token counts `ceil(chars/4)` estimates.

## Setup / run (Windows, copy-paste)
```powershell
cd workoutgrader   # your clone path
py -3.12 -m venv .venv; .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt; python -m pip install -e .
Copy-Item .env.example .env   # set REPCOACH_LLM_MODE=mock (or live + REPCOACH_LLM_MODEL + REPCOACH_LLM_API_KEY + REPCOACH_POSE_MODEL_PATH=models/pose_landmarker_lite.task)
python -m pytest -q   # → tests pass (run to see count; no hard number)
python scripts/preflight.py   # camera FAIL expected headless → fallback --synthetic
python scripts/smoke_session.py --synthetic --frames 30 --headless   # PASS
python main.py --source videos/video1.mp4 --llm mock --record-state states.jsonl --demo --record-take 1   # HUD + takes/take_1.mp4
# control server + OpenClaw: see docs/OPENCLAW_EVIDENCE.md 5-step; token REPCOACH_SERVER_TOKEN in both shells
```
Pi: `python3 -m venv .venv && source .venv/bin/activate` — same seams.

## Repo link placeholder
`[REPO URL — you fill: https://github.com/natarmr/heracles ]` — branch `master` after merge, tag `v1.0-laptop` (clean laptop release, placeholder until after Pi port).

## Demo video (final — laptop, Pi port cancelled)
**Final demo is the laptop take `takes/take_2.mp4` (live Kimi, 681f, 59.1s, 0 false alerts, instant local alerts + AI coach layer).** Kimi cues on that take measured **TTFT 1.42 s (n=1, 2026-11-22T18:18Z, rep1) and 3.26 s (n=1, same take, rep2)** — total 1.46 s / 3.26 s, `takes/take_2.states.jsonl` + `logs/session-...b1feb...jsonl` (redacted). Kimi endpoint was intermittently unavailable during the hackathon (16 attempts 2/16 + probe 1/1: 13×429 + 1× timeout, `x-should-retry:false`, no `Retry-After`; see `site/data/latency.json` and `logs/kimi_probe.jsonl` redacted). No claim that Kimi's cue is instant or “before the next rep” — local alerts are 0-frame (before next rep), AI coach is ~1.4–3.3 s on this take when available. Fallback `takes/review_clip.mp4` (HUD re-render of video1, mock) and `demo_hud.mp4` remain gitignored. No `videos/video1.mp4` in public assets. Placeholder links below remain until you fill final URLs:
`[DEMO VIDEO URL — you fill]` and `[REPO URL — you fill: https://github.com/natarmr/heracles]` — branch `master` after merge, tag `v1.0` (clean laptop final, Pi port cancelled).

## Credits
MediaPipe (Google) Apache 2.0, `pose_landmarker_lite.task` Google, `pyttsx3` [CHECK LGPL], `Inter`/`JetBrains Mono` OFL via Google Fonts, `opencv-python` Apache 2.0, `fastapi`/`uvicorn` MIT, `numpy` BSD, `openai` SDK Apache 2.0 [CHECK]. See `NOTICE.md`. No stock footage, no copyrighted logos, original `logo.svg` R-angle mark. Site single file, no build.

---

## Checklist — what I must have ready

- [ ] Repo URL filled above, `LICENSE` holder name filled (year 2026, MIT per M11 decision — currently `<TBD>` in `LICENSE`)
- [ ] Demo video URL filled (placeholder until Pi port) — keep laptop `takes/review_clip.mp4` as fallback, ensure `site/demo.mp4` placeholder not shipped
- [ ] Submission format / fields / deadline — **unknown yet** (leave blanks, see `docs/GONOGO.md`)
- [ ] Assets: `docs/assets/*.png` regenerated from SVG (timeline.png currently stale — SVG updated probe, PNG needs cairo), `banner.png`/`social.png` for unfurl
- [ ] Secrets: `.env` not committed, `logs/kimi_probe.jsonl` history on `origin/feat/m9` still has it before 64d8802 — filter-repo if required before public master push
- [ ] Number trace: every latency claim has log (`site/data/latency.json`, `logs/*.jsonl`), mock MOCK / simulated SIMULATED labeled, probe n=1

---

## What I learned (honest)

The deadline is in the loop, not the deck — a cue after the next rep is commentary. The best bugs were hygiene: a `token` regex that ate `tokens_per_sec`, an `import numpy` inside the frame loop (1709 ms → 0.77 ms), `mp.solutions` removed in 1.2.3, a `1s` shutdown waiting for work that never existed, and a 38° threshold that needed 4 consecutive bottom frames to not fire on standing. Heavy 429s taught that local 0-frame alerts are the base layer, Kimi is the optional AI layer with honest `DEGRADED`.

## Known issues (drawn from DEVLOG)

- `videos/video1.mp4` 681f 3 counted vs 4 labeled — last rep incomplete at frame 681 still at bottom ~90°, not a miss; `TODO` revisit `expected_completed` at end (`tests/test_video1.py`, `tests/ground_truth/video1.json` 4 labeled, `tests/data/video1_knees.json` 3 counted). Single-clip tuned, needs faulty-rep clip.
- Live Kimi availability: 2/16 + probe 1/1 on 2026-11-22, `x-should-retry:false`, no `Retry-After` — intermittently available; mock is fallback, backoff separate from `generation_ms`.
- Unfinished: Pi port (not completed, out of scope for submission), real TTS audibility (`null` only), faulty-rep true positives synthetic only, `timeline.png` stale until cairo, `HANDOFF.md`/`AGENTS.md` still say feat/m8/45 tests — will be updated at merge.
