# Contract — HudState hold extension

HudState adds two optional, backward-compatible fields for the plank hold timer:

- `hold_s: float | None` — current valid-hold segment in seconds (resets on invalid posture)
- `hold_state: str | None` — "holding" | "paused" | None

Both default to `None` so all existing consumers (HUD, logger, tests) continue without changes. The fields are populated only when `session.exercise == "plank"`; otherwise they remain `None`. Summary for plank reports `total_hold_s` and `longest_valid_hold_s` via `SessionManager.summary()` and `GET /summary`.
