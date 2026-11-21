# BLOG NOTES — RepCoach

Running capture list for the post-hackathon write-up. Update as we go; nothing
here needs to be polished yet. Numbers must be **actual measured numbers** with
the date and conditions attached, never estimates dressed up as measurements.

## Interesting numbers

_Empty for now. First real entries should come from `smoke_llm_latency.py`
(TTFT, total time, tok/s — median and worst) and `smoke_camera.py` (FPS)._

Template for an entry:
```
2026-11-2xTxx:xxZ — <what was measured> — n=<runs>, machine=<...>, model=<...>
  TTFT: median X ms, worst Y ms
  total: median X ms, worst Y ms
  tok/s: median X, worst Y
  note: <conditions, e.g. warm connection, mock mode, cold start>
```

## Quotable moments

- "Speed is the feature, not a nice-to-have: the cue has to land before the next rep."
- Add real ones here as they happen — especially failures and surprises.

## Surprising bugs / dead ends

_None yet. Record symptom, cause, fix, and the wrong turn taken first._

## Screenshots / clips worth capturing

| # | What to capture | Suggested caption |
|---|---|---|
| 1 | Terminal showing the first commit + empty file tree | "Hour 0: a repo, a plan, and a gitignore." |
| 2 | `smoke_camera.py` output with live FPS | "Before pose, before AI: just prove the pixels arrive." |
| 3 | `smoke_pose.py` overlay with skeleton landmarks | "Local inference, no cloud round-trip for the body." |
| 4 | `smoke_llm_latency.py` TTFT/tok-s table | "The number the whole project lives or dies by." |
| 5 | HUD with latency/TTFT/tok/s during a squat set | "Three numbers between a good rep and a bad one." |
| 6 | `summarize_logs.py` output after a run | "Every rep and every cue, replayable as data." |

## Draft outline (v0 — update as the build evolves)

1. **Hook** — the cue has to arrive before the next rep; that's a latency budget,
   not a UX nicety. Show the HUD numbers up front.
2. **The constraint** — webcam + local pose + remote fast LLM; Windows first,
   Raspberry Pi later; secrets in env only.
3. **Hour 0** — start the repo and the clock; why I commit before I build.
4. **Interfaces as a portability seam** — capture / pose / speak / llm; four small
   ABCs that let me develop offline with no camera and no API key.
5. **The unglamorous part** — angle math, smoothing, hysteresis, and why the first
   tests are synthetic sequences instead of a person squatting.
6. **Measuring before optimizing** — the latency smoke test, median vs worst,
   and what TTFT actually means for a spoken cue.
7. **Problems hit** — (fill in from DEVLOG: wheel issues, no camera, endpoint
   mismatches, TTS blocking).
8. **Result** — what worked, what didn't, and the numbers that mattered.
9. **What's next** — control server for an agent platform, Pi port, more exercises.

## Cross-reference

Decisions, problems, fixes and measurements live in `docs/DEVLOG.md` with ISO
timestamps. Pull concrete entries from there rather than paraphrasing from memory.
