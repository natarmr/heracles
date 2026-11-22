"""Rep counting for squats: smoothed angle state machine with hysteresis.

The signal is the knee angle (degrees; ~175 standing, ~90 at the bottom of a
squat). Two thresholds prevent noisy double-counts:

* enter the "down" phase only after the angle stays at/below ``down_deg`` for
  ``min_dwell`` samples;
* count the rep only after the angle climbs back to ``up_deg`` for ``min_dwell``
  samples.

``down_deg`` is deliberately lower than ``up_deg`` — that gap is the hysteresis.

Per-rep outputs: bottom angle, standing baseline, depth (degrees of knee
flexion), tempo (seconds from descent start to ascent exit), drift versus the
rolling median depth of earlier reps, and a validity flag.

Local fault note: shallow depth is depth < min_depth_deg (45 deg by default);
forward lean is torso_lean_deg > 30 deg (see angles._torso_lean_deg) —
both evaluated without LLM so HUD shows them same-frame even when Kimi is down.
TODO(impl): add per-side valgus/asymmetry.
"""

from __future__ import annotations

import statistics
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from .angles import AngleSmoother, AngleWindow


@dataclass(frozen=True)
class RepEvent:
    """One completed repetition."""

    rep_index: int
    bottom_angle_deg: float
    stand_angle_deg: float
    depth_deg: float
    tempo_s: float
    drift_deg: float | None = None
    valid: bool = True
    angles: dict[str, float] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a log-friendly dict (no secrets, no objects)."""
        return {
            "rep_index": self.rep_index,
            "bottom_angle_deg": round(self.bottom_angle_deg, 2),
            "stand_angle_deg": round(self.stand_angle_deg, 2),
            "depth_deg": round(self.depth_deg, 2),
            "tempo_s": round(self.tempo_s, 3),
            "drift_deg": None if self.drift_deg is None else round(self.drift_deg, 2),
            "valid": self.valid,
            "angles": {k: round(v, 2) for k, v in self.angles.items()},
        }


class RepCounter:
    """Count squats from a stream of knee angles.

    Args:
        down_deg: smoothed angle at/below which the descent begins.
        up_deg: smoothed angle at/above which the ascent completes.
        min_dwell: consecutive samples required to commit a phase change.
        alpha: EMA smoothing factor (1.0 disables smoothing).
        min_depth_deg: shallower reps than this are flagged invalid.
        history_size: number of prior depths used for drift.
        clock: injectable time source (tests pass a fake).
    """

    def __init__(
        self,
        down_deg: float = 125.0,
        up_deg: float = 160.0,
        min_dwell: int = 3,
        alpha: float = 0.4,
        min_depth_deg: float = 45.0,
        history_size: int = 10,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if down_deg >= up_deg:
            raise ValueError("down_deg must be lower than up_deg (hysteresis)")
        if min_dwell < 1:
            raise ValueError("min_dwell must be >= 1")
        self.down_deg = down_deg
        self.up_deg = up_deg
        self.min_dwell = min_dwell
        self.min_depth_deg = min_depth_deg
        self.clock = clock
        self.smoother = AngleSmoother(alpha=alpha)
        self.standing = AngleWindow(size=30)
        self._history: deque[float] = deque(maxlen=history_size)

        self.state = "up"
        self._below = 0
        self._above = 0
        self._phase_start = 0.0
        self._stand_baseline: float | None = None
        self._bottom = 0.0
        self._count = 0

    @property
    def count(self) -> int:
        """Number of reps counted so far."""
        return self._count

    def reset(self) -> None:
        """Clear all state (new session)."""
        self.smoother.reset()
        self.standing.clear()
        self._history.clear()
        self.state = "up"
        self._below = self._above = 0
        self._stand_baseline = None
        self._count = 0

    def update(
        self,
        raw_angle: float,
        now_s: float | None = None,
        angles: Mapping[str, float] | None = None,
    ) -> RepEvent | None:
        """Feed one knee-angle sample; return an event only when a rep completes."""
        now = self.clock() if now_s is None else now_s
        angle = self.smoother.update("knee", float(raw_angle))

        if self.state == "up":
            if angle <= self.down_deg:
                if self._below == 0:
                    # Freeze the pre-descent baseline; aborted attempts must not
                    # contaminate the baseline for a later valid repetition.
                    self._stand_baseline = self.standing.median()
                self._below += 1
                if self._below >= self.min_dwell:
                    self.state = "down"
                    self._phase_start = now
                    self._bottom = angle
                    self._above = 0
            else:
                self.standing.append(angle)
                self._below = 0
            return None

        # state == "down"
        self._bottom = min(self._bottom, angle)
        if angle >= self.up_deg:
            self._above += 1
            if self._above < self.min_dwell:
                return None
            return self._complete(now, angles)
        self._above = 0
        return None

    def _complete(self, now: float, angles: Mapping[str, float] | None) -> RepEvent:
        baseline = self._stand_baseline or self.standing.median() or 175.0
        depth = max(0.0, baseline - self._bottom)
        tempo = max(0.0, now - self._phase_start)
        drift = None
        if self._history:
            drift = depth - statistics.median(self._history)
        self._history.append(depth)

        self._count += 1
        event = RepEvent(
            rep_index=self._count,
            bottom_angle_deg=self._bottom,
            stand_angle_deg=baseline,
            depth_deg=depth,
            tempo_s=tempo,
            drift_deg=drift,
            valid=depth >= self.min_depth_deg,
            angles=dict(angles or {}),
        )

        self.state = "up"
        self._below = self._above = 0
        self.standing.append(self.smoother.get("knee") or baseline)
        return event
