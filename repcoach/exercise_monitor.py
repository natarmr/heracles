"""Synthetic-testable angle monitors for curls, push-ups and presses.

The counter uses the shipped hysteresis/dwell semantics. Faults are only emitted
after sustained misalignment; partial range is assessed at completed lockout.
All thresholds are experimental until labelled clips establish otherwise.
"""

from __future__ import annotations

import statistics
from collections import deque
from typing import Any

from .alerts import AlertEngine, AlertEvent, FaultRule
from .exercises import ExerciseDefinition
from .reps import RepCounter


class ExerciseMonitor:
    def __init__(self, definition: ExerciseDefinition) -> None:
        self.definition = definition
        rules: list[FaultRule] = []
        if definition.name == "push-up":
            rules = [
                FaultRule("hip_sag", "body_deviation", "bottom", 12, cue="raise your hips, keep body aligned"),
                FaultRule("hip_pike", "body_deviation", "bottom", -12, direction="lt", cue="lower your hips, keep body aligned"),
                FaultRule("partial_depth", "bottom_angle_deg", "rep_completed", 90, direction="gt", consecutive_frames=1, cue="lower to full depth"),
            ]
        elif definition.name == "overhead-press":
            rules = [
                FaultRule("lean_back", "torso_lean_deg", "bottom", 15, cue="keep your torso upright"),
                FaultRule("incomplete_lockout", "top_angle_deg", "rep_completed", 170, direction="lt", consecutive_frames=1, cue="finish the lockout"),
            ]
        elif definition.name == "bicep-curl":
            rules = [
                FaultRule("torso_swing", "torso_swing", "bottom", 0.035, cue="keep your torso still"),
                FaultRule("elbow_drift", "elbow_drift", "bottom", 0.04, cue="keep your elbow anchored"),
                FaultRule("partial_range", "bottom_angle_deg", "rep_completed", 50, direction="gt", consecutive_frames=1, cue="reach full curl"),
            ]
        self.engine = AlertEngine(definition.name, tuple(rules))
        self.counter = RepCounter(down_deg=definition.down_deg, up_deg=definition.up_deg,
                                  min_dwell=definition.min_dwell, alpha=definition.smoothing,
                                  min_depth_deg=definition.up_deg - definition.down_deg)
        self.baseline: deque[float] = deque(maxlen=30)
        self.elbow_baseline: float | None = None

    def _context(self, angles: dict[str, float], bottom_angle: float, top_angle: float) -> dict[str, float]:
        context = dict(angles)
        context["body_deviation"] = angles.get("body_line", 180.0) - 180.0
        context["bottom_angle_deg"] = bottom_angle
        context["top_angle_deg"] = top_angle
        shoulder_x, hip_x = angles.get("shoulder_x", 0.0), angles.get("hip_x", 0.0)
        torso_length = max(abs(angles.get("shoulder_y", 0.0) - angles.get("hip_y", 0.0)), 0.001)
        relative = (shoulder_x - hip_x) / torso_length
        if self.counter.state == "up":
            self.baseline.append(relative)
            if "elbow_x" in angles:
                elbow_x = abs(angles["elbow_x"] - shoulder_x) / torso_length
                self.elbow_baseline = elbow_x if self.elbow_baseline is None else 0.95 * self.elbow_baseline + 0.05 * elbow_x
        baseline = statistics.median(self.baseline) if len(self.baseline) >= 5 else 0.0
        context["torso_swing"] = abs(relative - baseline)
        drift = abs(angles.get("elbow_x", shoulder_x) - shoulder_x) / torso_length
        context["elbow_drift"] = abs(drift - (self.elbow_baseline or 0.0))
        return context

    def update(self, angles: dict[str, float], frame_number: int,
               timestamp_ms: int) -> tuple[list[AlertEvent], dict[str, Any]]:
        event = self.counter.update(angles[self.definition.tracked_angle],
                                    now_s=timestamp_ms / 1000.0, angles=angles)
        bottom_angle = event.bottom_angle_deg if event is not None else angles[self.definition.tracked_angle]
        top_angle = event.stand_angle_deg if event is not None else angles[self.definition.tracked_angle]
        # For non-completion frames, bottom/top are same as current angle; for completion, use event values
        if event is None:
            bottom_angle = angles[self.definition.tracked_angle]
            top_angle = angles[self.definition.tracked_angle]
        context = self._context(angles, bottom_angle, top_angle)
        phase = "bottom" if self.counter.state == "down" else "extended"
        rep_index = event.rep_index if event else self.counter.count + 1
        events = self.engine.update(context, phase, rep_index, frame_number,
                                    timestamp_ms, rep_completed=event is not None)
        self.engine.tick("rep_completed" if event is not None else phase)
        return events, {"phase": "bottom" if self.counter.state == "down" else "standing",
                        "rep": event, "angles": angles}


class PlankMonitor:
    """Clock-independent hold segments: time accrues only in valid alignment."""

    def __init__(self, definition: ExerciseDefinition, tolerance_deg: float = 12.0) -> None:
        self.definition = definition
        self.tolerance_deg = tolerance_deg
        self.engine = AlertEngine(definition.name, (
            FaultRule("hip_sag", "body_deviation", "hold", tolerance_deg, cue="raise your hips, keep body aligned"),
            FaultRule("hip_pike", "body_deviation", "hold", -tolerance_deg, direction="lt", cue="lower your hips, keep body aligned"),
        ))
        self.reset_hold()

    def update(self, angles: dict[str, float], frame_number: int,
               timestamp_ms: int) -> tuple[list[AlertEvent], dict[str, Any]]:
        deviation = angles.get("body_line", 180.0) - 180.0
        valid = abs(deviation) <= self.tolerance_deg
        dt = 0.0 if self._previous_timestamp_ms is None else max(0.0, (timestamp_ms - self._previous_timestamp_ms) / 1000.0)
        self._previous_timestamp_ms = timestamp_ms
        if valid:
            self.total_hold_s += dt
            self.current_hold_s += dt
            self.longest_hold_s = max(self.longest_hold_s, self.current_hold_s)
        else:
            self.current_hold_s = 0.0
        context = dict(angles) | {"body_deviation": deviation}
        events = self.engine.update(context, "hold", 0, frame_number, timestamp_ms)
        self.engine.tick("hold")
        return events, {"phase": "hold", "rep": None, "angles": angles,
                        "hold_s": self.current_hold_s, "hold_state": "holding" if valid else "paused",
                        "total_hold_s": self.total_hold_s, "longest_hold_s": self.longest_hold_s}

    def reset_hold(self) -> None:
        self.total_hold_s = self.longest_hold_s = self.current_hold_s = 0.0
        self._previous_timestamp_ms: int | None = None
        self.engine.reset()

    def summary(self) -> dict[str, float | int]:
        return {"rep_count": 0, "total_hold_s": round(self.total_hold_s, 3),
                "longest_valid_hold_s": round(self.longest_hold_s, 3)}
