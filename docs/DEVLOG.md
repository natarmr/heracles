# DEVLOG — RepCoach build story

Timestamps are UTC (`Z`). Local time during the hackathon is IST (+05:30).
This is a running, honest record for a later blog post: decisions and *why*,
problems, fixes (symptom / cause / fix), actual measured numbers, and plan changes.
Append-only. Never put secrets in here.

---

## 2026-11-21T20:55:11Z — Repo started

**Event.** Hackathon clock started. `git init` run in an empty `D:\Code\workoutgrader`
and `.gitignore` written before any code, so history shows the work window
starting at the beginning rather than at the first big commit.

**Decision: commit early and often, one logical step per commit.**
Why: the brief explicitly asks for a reconstructable timeline, and a blog post
needs real intermediate states, not one giant squashed commit.
Alternatives: (a) one commit at the end — rejected, destroys the timeline;
(b) commit every file individually — rejected, too noisy to read as a story.

**Decision: `py` launcher, not `python`.**
Symptom: `python --version` fails with "term not recognized" on this Windows box.
Cause: Python 3.12.0 is installed at
`C:\Users\ramra\AppData\Local\Programs\Python\Python312\python.exe` but is not on
`PATH`; only the `py` launcher is.
Fix: use `py -3.12 ...` everywhere in docs and smoke commands, and create the venv
with `py -3.12 -m venv .venv`. This is a Windows-only concern; the Pi port will use
`python3`.

**Decision: no blocking questions asked.**
The brief allowed up to 3. Nothing was genuinely blocking for *scaffolding*:
LLM endpoint, model and key are all env-driven; TTS backend, camera source and
logging format are isolated behind interfaces and recorded as assumptions in
PLAN.md. Asking would have delayed the first commit for choices that are cheap to
reverse. Revisit if a real fork appears during implementation.

**Assumptions carried forward (full list in PLAN.md):**
- Cerebras OpenAI-compatible endpoint, model and key supplied via `.env`.
- TTS: offline `pyttsx3` (SAPI on Windows, eSpeak on Pi) as the default, behind a
  `Speaker` interface; a no-op/null speaker for offline/mock runs.
- Mock LLM mode is selected with `REPCOACH_LLM_MODE=mock`, independent of keys.
- First exercise is squats; depth/tempo/drift are derived from knee/hip angles.

**Next:** write PLAN.md and BLOG_NOTES.md, then the config/logging skeleton.
