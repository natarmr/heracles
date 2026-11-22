"""Exercise definitions and validation status.

Starting thresholds are hypotheses until a labelled real clip passes counting and
zero-false-alert checks. EXPERIMENTAL is deliberately visible in every surface.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping


class ExerciseStatus(str, Enum):
    VALIDATED = "VALIDATED"
    EXPERIMENTAL = "EXPERIMENTAL"


@dataclass(frozen=True)
class ExerciseDefinition:
    name: str
    tracked_landmarks: tuple[str, ...]
    tracked_angle: str
    down_deg: float
    up_deg: float
    hysteresis_deg: float
    min_dwell: int
    smoothing: float
    fault_rules: Mapping[str, Any] = field(default_factory=dict)
    per_strictness_overrides: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    cue_wording_hints: tuple[str, ...] = ()
    camera_view_required: str = "side"
    status: ExerciseStatus = ExerciseStatus.EXPERIMENTAL
    aliases: tuple[str, ...] = ()
    counts_reps: bool = True

    def thresholds(self, strictness: str = "normal") -> dict[str, Any]:
        try:
            overrides = self.per_strictness_overrides[strictness]
        except KeyError as exc:
            names = ", ".join(self.per_strictness_overrides)
            raise ValueError(f"strictness must be one of: {names}") from exc
        return {"down_deg": self.down_deg, "up_deg": self.up_deg, **overrides}

    def public_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "camera_view_required": self.camera_view_required,
            "aliases": list(self.aliases),
            "counts_reps": self.counts_reps,
        }


class UnknownExercise(ValueError):
    """An exercise name absent from the registry."""


class ExerciseRegistry:
    def __init__(self) -> None:
        self._items: dict[str, ExerciseDefinition] = {}
        self._aliases: dict[str, str] = {}

    def register(self, definition: ExerciseDefinition) -> None:
        key = definition.name.strip().lower()
        if key in self._items:
            raise ValueError(f"duplicate exercise: {key}")
        self._items[key] = definition
        for alias in (key, *definition.aliases):
            normalized = alias.strip().lower().replace("_", "-")
            if normalized in self._aliases:
                raise ValueError(f"duplicate exercise alias: {normalized}")
            self._aliases[normalized] = key

    def select(self, name: str) -> ExerciseDefinition:
        normalized = str(name).strip().lower().replace("_", "-")
        key = self._aliases.get(normalized)
        if key is None:
            supported = ", ".join(f"{d.name} ({d.status.value})" for d in self.list())
            raise UnknownExercise(f"Unknown exercise {name!r}. Supported: {supported}.")
        return self._items[key]

    def get(self, name: str) -> ExerciseDefinition:
        return self.select(name)

    def list(self) -> tuple[ExerciseDefinition, ...]:
        return tuple(self._items.values())

    def supported(self) -> list[dict[str, Any]]:
        return [definition.public_dict() for definition in self.list()]


def _strictness(down: float, up: float) -> dict[str, dict[str, Any]]:
    return {
        "easy": {"down_deg": down + 5, "up_deg": up - 5},
        "normal": {},
        "strict": {"down_deg": down - 5, "up_deg": up + 5},
    }


SQUAT = ExerciseDefinition(
    name="squat",
    tracked_landmarks=("shoulder", "hip", "knee", "ankle"),
    tracked_angle="knee",
    down_deg=125.0,
    up_deg=160.0,
    hysteresis_deg=35.0,
    min_dwell=3,
    smoothing=0.4,
    fault_rules={
        "forward_lean": {"threshold_deg": 38, "baseline_delta_deg": 35, "consecutive_frames": 4},
        "shallow_depth": {"min_depth_deg": 45},
        "fast_tempo": {"min_s": 0.8},
    },
    per_strictness_overrides=_strictness(125, 160),
    cue_wording_hints=("keep your chest tall", "control the bottom", "drive through your heels"),
    camera_view_required="side",
    status=ExerciseStatus.VALIDATED,
)
registry = ExerciseRegistry()
registry.register(SQUAT)
registry.register(ExerciseDefinition(
    name="bicep-curl", aliases=("curl", "curls", "bicep curl", "bicep curls"),
    tracked_landmarks=("shoulder", "elbow", "wrist", "hip"), tracked_angle="elbow",
    down_deg=50.0, up_deg=160.0, hysteresis_deg=110.0, min_dwell=3, smoothing=0.4,
    fault_rules={"torso_swing_deg": 0.035, "elbow_drift_deg": 0.04, "partial_range_target_deg": 50},
    per_strictness_overrides=_strictness(50, 160),
    cue_wording_hints=("keep your torso still", "keep your elbow anchored", "reach full curl"),
    camera_view_required="side", status=ExerciseStatus.EXPERIMENTAL,
))
registry.register(ExerciseDefinition(
    name="push-up", aliases=("pushup", "pushups", "push up", "push-ups"),
    tracked_landmarks=("shoulder", "elbow", "wrist", "hip", "ankle"), tracked_angle="elbow",
    down_deg=90.0, up_deg=160.0, hysteresis_deg=70.0, min_dwell=3, smoothing=0.4,
    fault_rules={"body_line_deviation_deg": 12, "partial_depth_target_deg": 90},
    per_strictness_overrides=_strictness(90, 160),
    cue_wording_hints=("keep shoulders hips ankles aligned", "lower to full depth"),
    camera_view_required="side, level floor", status=ExerciseStatus.EXPERIMENTAL,
))
registry.register(ExerciseDefinition(
    name="overhead-press", aliases=("press", "shoulder-press", "shoulder press", "overhead press"),
    tracked_landmarks=("shoulder", "elbow", "wrist", "hip"), tracked_angle="elbow",
    down_deg=90.0, up_deg=170.0, hysteresis_deg=80.0, min_dwell=3, smoothing=0.4,
    fault_rules={"lean_back_deg": 15, "lockout_target_deg": 170},
    per_strictness_overrides=_strictness(90, 170),
    cue_wording_hints=("keep your torso upright", "finish the lockout"),
    camera_view_required="side", status=ExerciseStatus.EXPERIMENTAL,
))


registry.register(ExerciseDefinition(
    name="plank", aliases=("planks",),
    tracked_landmarks=("shoulder", "hip", "ankle"), tracked_angle="body_line",
    down_deg=168.0, up_deg=180.0, hysteresis_deg=12.0, min_dwell=4, smoothing=0.4,
    fault_rules={"body_line_deviation_deg": 12}, per_strictness_overrides={
        "easy": {"body_line_deviation_deg": 16}, "normal": {},
        "strict": {"body_line_deviation_deg": 8},
    }, cue_wording_hints=("keep shoulders hips ankles aligned",),
    camera_view_required="side, level floor", status=ExerciseStatus.EXPERIMENTAL,
    counts_reps=False,
))


def select_exercise(name: str = "squat") -> ExerciseDefinition:
    return registry.select(name)


__all__ = [
    "ExerciseDefinition", "ExerciseStatus", "ExerciseRegistry", "UnknownExercise",
    "registry", "select_exercise", "SQUAT",
]
