

---

## 2026-11-22T20:57:41Z — EX-01 registry base and clip request

- `v1.0-laptop` and its base are absent locally; created `feat/exercises` from `feat/m10` as the authorized fallback. No Pi files changed.
- Added a frozen `ExerciseDefinition`, explicit status enum, aliases and registry. Squat defaults are identical: knee, down 125/up 160, dwell 3, EMA 0.4; status VALIDATED only for the single-clip scope already measured. Threaded definition selection through CLI/session/runner/HUD and API so HUD is no longer hard-coded to squat.
- Venv Python target does not exist; use documented `.tools/python/python.exe`. Baseline full suite completed successfully with this runner.
- Requested side-view, hip-height, full-body real clips with true counts for curl/push-up/press/plank, plus valid hold intervals for plank. New thresholds remain hypotheses and new exercises EXPERIMENTAL until supplied real evidence.
