# Pinned reply — short, with repo link + setup (draft, do not auto-post)

> Human posts this as first reply / pinned comment after verifying repo link + commands.
> No vote-asking, no engagement bait. Keep form-not-medical and SIMULATED honesty.

## Verify before posting

- [ ] Link points to correct repo + commit/branch (update after push).
- [ ] Commands smoke-tested: `smoke_session.py --synthetic --headless` still PASS, `site/index.html` latency renders or shows "pending".
- [ ] If demo uses SIMULATED side, reply retains that label (do not imply both sides are real providers).

---

**Pinned reply text (copy, fill LINK):**

Repo: LINK (branch `agent/social` drafts in `docs/social/`)

Quick start (no camera/key, Windows):

```powershell
Copy-Item .env.example .env   # keep REPCOACH_LLM_MODE=mock for offline
python scripts/smoke_session.py --synthetic --frames 30 --headless
# PASS: status=ok reps=1 llm_calls=1
python scripts/summarize_logs.py
```

Live pose needs `models/pose_landmarker_lite.task` + `REPCOACH_POSE_MODEL_PATH=models\pose_landmarker_lite.task` (MediaPipe 1.2.3 Lite, 5.7 MB, gitignored).

Demo: `python scripts/make_demo.py --clip clip.mp4 --delay-ms 2500 --out demo.mp4` — left REAL MOCK median from `logs/*.jsonl`, right SIMULATED +2500ms delay (not a real provider), same frames replayed. Without `--clip` it renders synthetic fallback. Site: `site/index.html` + `site/data/latency.json` (mock 30.5 ms / live 4.4 & 8.9 s 2/16 + probe 4426 ms / 4470 ms — live not demo-ready). Real clip `videos/video1.mp4` 681f 22.7s 3 vs 4 (last incomplete) 0 false alerts after 38°/4-frame fix — demo HUD `demo_hud_real.mp4` 681f @30fps. `python -m pytest -q` 110 passed.

Form reminder, not medical advice. True positives synthetic only until a faulty-rep clip is recorded [CHECK]; live speed is open. Logs are redacted (`Settings.safe_dict()`); no secrets in repo. See `PLAN.md`, `docs/HANDOFF.md`, `docs/DEVLOG.md`.

---
*Character count ~820 (fits X reply + Reddit pinned comment). For X, trim to link + two commands if needed; keep SIMULATED + form-not-medical lines.*
