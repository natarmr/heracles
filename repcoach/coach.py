"""Turn rep features into a compact LLM prompt, and guard the cue length.

The full coaching policy (which cue to pick from which feature) is a milestone-5
task. What exists now is the small, testable plumbing: a feature dataclass, a
compact JSON prompt and a hard word cap so no cue can exceed the 10-word budget.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from .config import Settings
from .exercises import select_exercise

LEAN_THRESHOLD_DEG = 38.0
DEPTH_THRESHOLD_DEG = 45.0
# Alert event tuning: must be big enough that a good squat (video1 max lean ~37°) does NOT fire,
# but a clear bad rep (55° lean) does. Baseline is ~0-2° when standing, so delta threshold 35° => baseline+35≈37°,
# clamped to absolute 38°. Consecutive frames required to reject jitter.
LEAN_DELTA_THRESHOLD_DEG = 35.0
LEAN_ABSOLUTE_THRESHOLD_DEG = 38.0
LEAN_CONSECUTIVE_FRAMES = 4
ALERT_HOLD_FRAMES = 18  # 0.6s @30fps
ALERT_COOLDOWN_REPS = 1


def lean_threshold(baseline: float | None) -> float:
    """Effective lean threshold given an upright baseline (or None)."""
    if baseline is None:
        return LEAN_ABSOLUTE_THRESHOLD_DEG
    return max(baseline + LEAN_DELTA_THRESHOLD_DEG, LEAN_ABSOLUTE_THRESHOLD_DEG)


def local_faults(
    angles: dict[str, float] | None,
    torso_lean_deg: float | None = None,
    rep_event=None,
    baseline_lean: float | None = None,
) -> list[str]:
    """Return immediate local fault strings (no LLM).

    When baseline_lean is provided, lean is compared to baseline+delta (realistic
    squat delta ~35°) clamped to absolute 38°, so good reps (max ~37° on video1)
    do not fire. Without baseline, absolute threshold is used.
    """
    faults: list[str] = []
    th = lean_threshold(baseline_lean)
    if torso_lean_deg is not None and torso_lean_deg > th:
        faults.append(f"forward lean {torso_lean_deg:.0f}°")
    elif angles is not None and angles.get("torso_lean_deg") is not None:
        tl = float(angles["torso_lean_deg"])
        if tl > th:
            faults.append(f"forward lean {tl:.0f}°")
    if rep_event is not None:
        try:
            depth = float(getattr(rep_event, "depth_deg", 0))
            valid = bool(getattr(rep_event, "valid", True))
            if not valid or depth < DEPTH_THRESHOLD_DEG:
                faults.append(f"shallow depth {depth:.0f}°")
            tempo = float(getattr(rep_event, "tempo_s", 0) or 0)
            if tempo and tempo < 0.8:
                faults.append(f"fast tempo {tempo:.1f}s")
        except Exception:
            pass
    return faults


@dataclass(frozen=True)
class FeaturePack:
    """Per-rep summary sent to the LLM."""

    rep_index: int
    angles: dict[str, float]
    depth_deg: float
    tempo_s: float
    drift_deg: float | None
    valid: bool


class Coach:
    """Builds prompts and enforces the spoken-cue contract."""

    def __init__(self, settings: Settings, exercise: str = "squat") -> None:
        self.settings = settings
        self.exercise = select_exercise(exercise)

    def build_prompt(self, features: FeaturePack, exercise: str | None = None) -> str:
        """Compact JSON stats plus bounded, deterministic exercise-specific hints."""
        definition = select_exercise(exercise or self.exercise.name)
        payload = {
            "ex": definition.name,
            "exercise": definition.name,
            "rep": features.rep_index,
            "rep_index": features.rep_index,
            "depth": round(features.depth_deg, 1),
            "depth_deg": round(features.depth_deg, 1),
            "tempo": round(features.tempo_s, 2),
            "tempo_s": round(features.tempo_s, 2),
            "drift": None if features.drift_deg is None else round(features.drift_deg, 1),
            "drift_deg": None if features.drift_deg is None else round(features.drift_deg, 1),
            "valid": features.valid,
            "knee": round(features.angles.get("knee", 0), 1),
            "hip": round(features.angles.get("hip", 0), 1),
            "angles": {k: round(v, 1) for k, v in features.angles.items()},
        }
        if definition.name != "squat":
            payload["cue_hints"] = list(definition.cue_wording_hints)
        return json.dumps(payload, separators=(",", ":"), sort_keys=True)

    def clip_cue(self, text: str, max_words: int | None = None) -> str:
        """Truncate to the configured word cap (default 10), preserving order."""
        limit = self.settings.max_cue_words if max_words is None else max_words
        words = text.strip().split()
        if len(words) <= limit:
            return " ".join(words)
        return " ".join(words[: max(1, limit)])

    def should_cue(self, features: FeaturePack, cooldown_ok: bool = True) -> bool:
        """Decide whether to request an LLM cue for this rep."""
        if not cooldown_ok:
            return False
        is_good = features.valid and features.depth_deg >= 45 and (features.drift_deg is None or abs(features.drift_deg) < 8)
        if is_good:
            return features.rep_index % 3 == 1
        return True
