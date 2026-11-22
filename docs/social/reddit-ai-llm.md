# Reddit draft — r/MachineLearning / r/LocalLLaMA / r/artificial (do not auto-post)

> Draft only. Human verifies rules + numbers, then posts manually. No vote-asking, no engagement bait.

## Angle tailored to this subreddit

Latency budget as product requirement — TTFT before next rep, streaming, supersession, redacted JSONL. Not a model comparison, not a leaderboard. Focus on: mock vs live measurement gap, bounded daemon workers, redaction trap, token-estimate honesty.

## Rules to check before posting (re-read that day — AI subs enforce strictly)

- [ ] **r/MachineLearning:** Rules — no low-effort self-promo, project posts need technical detail (keep architecture + measurements), no duplicate, flair `Project` / `Discussion`. Must not be just a GitHub link — body carries the write-up.
- [ ] **r/LocalLLaMA:** Rules — no low-effort, no repeated self-promo, be specific about local vs cloud (here: local MediaPipe pose yes, LLM remote today — say so clearly). No benchmark without method.
- [ ] **r/artificial / r/LLM:** Similar — check self-promo frequency limit, require disclosure that demo right side is simulated.
- [ ] All: no secrets/keys in post, no claim of exact token counts when they're estimates, state `ceil(chars/4)` estimation. No medical claims. Check each sub's "no AI-generated spam" rule — this is human-written draft about a measured system, not LLM output farming.
- [ ] Stagger if posting to two AI subs (24-48h apart), retitle.

## Asset plan

- **Primary:** final-card still + inline SVG architecture diagram from `site/index.html` or `PLAN.md` text diagram, plus `scripts/summarize_logs.py` terminal capture. Video optional — AI subs care more about numbers than squat footage.
- **Fallback:** table screenshot of `site/data/latency.json` rendered on `site/index.html` (or "pending" state if absent).
- **Posting time (manual):** Weekday 10:00-12:00 IST (US evening) for ML overlap; verify logs fresh.

## Verify before posting

- [ ] Numbers trace to `site/data/latency.json` + `logs/*.jsonl` + `docs/DEVLOG.md` with dates, n and date; median vs worst explained. *tok/s is not meaningful for ~13-token cues (dominated by TTFT) — report TTFT and total.*
- [ ] SIMULATED label kept on any demo mention; right side has no latency number.
- [ ] State pose on frame thread, LLM/speech on two bounded single-slot daemons, supersession; shutdown deadline-bounded.
- [ ] Keep tokens estimated, live not demo-ready, counting synthetic-only.

---

**Title r/MachineLearning:** RepCoach: TTFT as product budget — cue must land before next squat rep (~2 s). Mock 30.5 ms vs live Kimi 4.4/8.9 s (2/16) — streaming, supersession, redacted JSONL

**Title r/LocalLLaMA:** Local pose, remote LLM - why the squat cue has a TTFT budget, and why mock 30ms vs live 4-9s matters

**Body (markdown):**

Built RepCoach — webcam → local MediaPipe pose (Tasks API, Lite) → RepCounter state machine → per-rep FeaturePack → streaming LLM cue capped at **≤10 words** → TTS. The constraint: a squat rep is ~2 s, so TTFT is the product requirement — if the cue isn't streaming before the next descent, it's late. **Form reminder, not medical advice;** counting is still synthetic-only.

**Architecture that keeps the frame loop honest:**

- `repcoach/session.py`: synchronous `RepSession` — `(landmarks, timestamp_ms, frame_number)` → angles → `RepCounter` (EMA α=0.4, hysteresis down 125° / up 160°, min-dwell 3, min-depth 45°, frozen baseline for aborted descents) → domain events. No OpenCV in tests.
- `repcoach/runtime.py`: two bounded **single-slot daemon workers** (generation + speech), newer rep supersedes queued older cue, in-flight stream bounded by `timeout=5.0s`, speech dropped stale before next rep. Shutdown deadline-bounded; daemon workers left to process exit rather than hang. `pose` stays on frame thread by design in milestone 5 — truthful `frame_to_ttft_ms` and no second pose pipeline yet.
- `repcoach/compare.py` + `scripts/make_demo.py`: same frames replayed to both sides, real left vs **SIMULATED +2500ms delay (not a real provider)** right (`--delay-ms N` added to TTFT/total/frame_to_ttft, label `SIMULATED +Nms delay (not a real provider)` on screen + post). Only left numbers come from `logs/*.jsonl` `load_real_latency_stats` (median TTFT/total/tok_s over successful `llm_call` with cue+TTFT>0, mode=majority mock vs live, date from newest log filename).

**Measured numbers — no fabrication, traceable:**

From `site/data/latency.json` (rendered at `site/index.html` live, or "pending" if absent) and `logs/*.jsonl`:

- **Mock LLM** (offline, no key/network, 2026-11-21T21:02Z, n=10, Windows/Python 3.12, `tokens ≈ ceil(chars/4)` ~11–13 per cue): TTFT median **30.5 ms** / worst 58.2 / p95 53.66; total 88.62 / 140.23 (n=10, 2026-11-21). *tok/s is not meaningful for ~13 tokens — dominated by TTFT.*
- **Live Kimi via Cerebras** (`moonshotai-kimi-k3.1-pro-trial` @ `https://api.cerebras.ai/v1`, streaming, 2026-11-22T15:57+05:30, n=2 of 16): **2 successes** — TTFT **4371.88 ms** (total 4374.72 ms, n=2, 2026-11-22) and **8875.94 ms** (total 8884.46 ms); **14 failures** (13×429 RateLimit, 1×APITimeout). That's **30–60× mock** and blows the per-rep budget. Trial rate limits heavily; `timeout=5.0` did not cap the 8.8 s TTFT. Probe `kimi_probe` single cue **TTFT 4426 ms / total 4470 ms (n=1, 2026-11-22T23:10Z)** — same regime. Not demo-ready — mock is the honest demo path. *tok/s not meaningful for ~13 tokens.*
- **Pose** (MediaPipe 1.2.3 Tasks, `pose_landmarker_lite.task` 5.7 MB, 5 synthetic 640×480 frames, CPU): 30.8 FPS / 32.42 ms, 0 detections — expected, no person in gradient frames, not a real-person rate. `site/data/latency.json` carries this too.
- **Log schema:** one `rep` line + one **terminal** `llm_call` line (`generated`/`error`/`cancelled`) per accepted cue, plus `session_start`/`session_end`/`speech`. Redaction before every write. Regression test guards `_SECRET_KEY_PATTERN` — a bare `token` alternative once matched our own `tokens`/`tokens_per_sec` keys and wrote `[REDACTED]` into metrics; now narrowed with specific alternatives and test in `tests/test_metrics.py` (DEVLOG 2026-11-21T21:00Z).

**Verification (run from repo root, no key/camera):**

```bash
python -m pytest -q  # 45 passed: 9 angles + 5 metrics + 9 reps + 9 runtime + 7 session + 6 CLI
python scripts/smoke_session.py --synthetic --frames 30 --headless  # PASS: status=ok reps=1 llm_calls=1
python scripts/summarize_logs.py
python scripts/make_demo.py --delay-ms 2500 --out demo.mp4  # synthetic fallback if no clip.mp4; prints REAL vs SIMULATED headers
```

Repo + honest limitations in pinned reply. Question for this sub: given live TTFT at 4-9 s on trial, which path would you try first for the cue budget — shorter FeaturePack prompt, other Cerebras models (`gpt-oss-120b`, `qwen-3.8-27b` available to this key per `GET /v1/models`), or cached cues keyed by failure mode? Live path is measured but not demo-ready, so scope matters.

---
*~520 words. Keep SIMULATED phrase, token-estimate note, and synthetic-only counting in every variant.*
