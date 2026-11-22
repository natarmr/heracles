# OPENCLAW_CLIP — optional 10-sec chat clip (feat/m9)

> Companion to DEMO_SHOTLIST.md. The main 20-sec take (DEMO_SHOTLIST.md) demos the HUD + LOCAL alerts.
> This doc describes an **optional second clip (~10 sec)** of the chat-driven flow via the Heracles skill.

## 10-sec structure — chat → start → summary

Total ~10 sec, screen-recorded (window only, not desktop). Show the **chat and the HUD** side-by-side or picture-in-picture if you have a clean layout; otherwise just the chat transcript on top of a still of the HUD — keep text readable at 1080p.

| Sec | Visual | On-screen caption | What to say / post text |
|-----|--------|-------------------|-------------------------|
| 0–2 | Frozen title: "Control it from chat." Chat input visible: `start a squat set, strict form` | `OpenClaw skill: POST /start` | "Start a set from chat." |
| 2–5 | Send message → server replies `200 {"status":"running","mode":"MOCK"}` (or LIVE) and HUD begins (rep counter animates). | Chat bubble: `start a squat set, strict form` → `Heracles running — mode MOCK` | "Skill posts to the local server; HUD runs." |
| 5–8 | One rep completes, cue appears (`AI COACH` label in demo HUD). | Chat still shows running state. HUD shows 1 rep, green cue. | "Cue is AI COACH (LLM). Local alerts are LOCAL — they run even when chat is idle." |
| 8–10 | `how did that go?` → `GET /summary` → recap: reps, form, MOCK/LIVE label, DEGRADED if any. | Chat recap: `3 reps, avg depth 82°, mode MOCK, degraded: no` | "Ask for the summary — same MOCK/LIVE label as the HUD." |

**No mock-as-live:** If the chat shows `mode: MOCK`, say MOCK. If `LIVE` but DEGRADED, show the DEGRADED pill in the HUD and say so. The skill's `REPCOACH_SERVER_TOKEN` must be set in the gateway shell or the call returns `401` (see DEMO_RUNBOOK.md).

---

## How to record

- Use OBS / Windows Game Bar: capture **chat window + HUD window** (two windows or a single composed window), not the whole desktop, not terminals with paths.
- Filter: Window Capture → select the browser/chat app and the "Heracles" OpenCV window. Hide taskbar notifications first.
- Audio: if you narrate, use OBS mic; TTS from `main.py` is **not** captured by the HUD video file — needs screen recorder with system audio (see DEMO_RUNBOOK.md recording note).
- Export: `takes/take_chat.mp4` or `takes/openclaw_clip.mp4` — keep under 15 sec, horizontal 1080p.

## Caption (one option, keep labels)

> Heracles from chat (10s): "start a squat set" → skill `POST /start` (mode MOCK/LIVE + DEGRADED when Kimi is rate-limited) → HUD runs → "how did that go?" → `GET /summary` recap. LOCAL alerts are on-device; AI COACH cues are the LLM. Token: `REPCOACH_SERVER_TOKEN` (name only) in both shells.

*Optional — only record if the main 20-sec HUD take is already good. `takes/` is gitignored.*
