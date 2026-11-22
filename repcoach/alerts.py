"""Bounded, phase-aware fault events rather than per-frame fault flags."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class AlertEvent:
    exercise: str
    fault_type: str
    text: str
    frame_number: int
    timestamp_ms: int
    phase: str
    rep_index: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "type": "alert", "source": "local", "exercise": self.exercise,
            "fault_type": self.fault_type, "text": self.text, "alert": self.text,
            "frame_idx": self.frame_number, "timestamp_ms": self.timestamp_ms,
            "timestamp": self.timestamp_ms, "phase": self.phase,
            "rep_index": self.rep_index, "rep": self.rep_index,
        }


@dataclass(frozen=True)
class FaultRule:
    name: str
    field: str
    phase: str
    threshold: float
    direction: str = "gt"
    consecutive_frames: int = 4
    hold_frames: int = 18
    cooldown_s: float = 0.6
    cue: str = ""


class AlertEngine:
    """N consecutive violations and one event per fault/rep, then a short hold."""

    def __init__(self, exercise: str, rules: tuple[FaultRule, ...]) -> None:
        self.exercise = exercise
        self.rules = rules
        self.reset()

    @property
    def active(self) -> list[AlertEvent]:
        return [event for event, _ in self._active]

    def update(self, angles: Mapping[str, float], phase: str, rep_index: int,
               frame_number: int, timestamp_ms: int, rep_completed: bool = False) -> list[AlertEvent]:
        new: list[AlertEvent] = []
        for rule in self.rules:
            value = angles.get(rule.field)
            phase_matches = phase == rule.phase or (rep_completed and rule.phase == "rep_completed")
            passed = False
            if value is not None and phase_matches:
                if rule.direction == "lt":
                    passed = value < rule.threshold
                elif rule.direction == "abs_gt":
                    passed = abs(value) > rule.threshold
                elif rule.direction == "abs_lt":
                    passed = abs(value) < rule.threshold
                else:
                    passed = value > rule.threshold
            self._streak[rule.name] = self._streak[rule.name] + 1 if passed else 0
            cooldown_ok = timestamp_ms - self._last_fired_ms.get(rule.name, -10**9) >= rule.cooldown_s * 1000
            if (self._streak[rule.name] >= rule.consecutive_frames
                    and (rep_index, rule.name) not in self._fired and cooldown_ok):
                event = AlertEvent(self.exercise, rule.name, rule.cue,
                                   frame_number, timestamp_ms, phase, rep_index)
                self._fired[(rep_index, rule.name)] = frame_number
                self._last_fired_ms[rule.name] = timestamp_ms
                self.events.append(event)
                self._active.append((event, rule.hold_frames))
                new.append(event)
                self._streak[rule.name] = 0
        return new

    def tick(self, phase: str) -> None:
        self._active = [(event, remaining - 1) for event, remaining in self._active
                        if remaining - 1 > 0 and phase == event.phase]

    def reset(self) -> None:
        self._streak = {rule.name: 0 for rule in self.rules}
        self._fired: dict[tuple[int, str], int] = {}
        self._last_fired_ms: dict[str, int] = {}
        self._active: list[tuple[AlertEvent, int]] = []
        self.events: list[AlertEvent] = []
