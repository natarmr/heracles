"""Deterministic per-frame coaching state, independent of hardware and concurrency.

A ``RepSession`` consumes a frame timestamp and optional MediaPipe landmarks.
It owns only the synchronous part of the product: angles -> rep event -> cue
prompt. Adapter lifecycle, background inference and speech live in ``runtime``.

TODO(future): use landmark visibility and camera perspective to tune exercise-
specific form features on real, labelled squat footage.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any, Callable

from .angles import joint_angles
from .coach import Coach, FeaturePack
from .config import Settings
from .exercises import ExerciseDefinition, select_exercise
from .reps import RepCounter, RepEvent

@dataclass(frozen=True)
class CueRequest:
    """A completed rep that should trigger exactly one cue-generation attempt."""

    rep_index: int
    frame_number: int
    timestamp_ms: int
    prompt: str
    features: FeaturePack
    observed_at_s: float = 0.0


@dataclass(frozen=True)
class FrameResult:
    """Observable outcome of processing one video frame."""

    frame_number: int
    timestamp_ms: int
    rep: RepEvent | None = None
    cue_request: CueRequest | None = None
    pose_detected: bool = False
    angles: dict[str, float] | None = None
    alert_events: list[Any] | None = None
    hold_s: float | None = None
    hold_state: str | None = None
    phase: str | None = None


@dataclass(frozen=True)
class CueResult:
    """Terminal outcome for one cue request, including unsuccessful requests."""

    rep_index: int
    frame_number: int
    timestamp_ms: int
    cue: str = ""
    ttft_ms: float = 0.0
    generation_ms: float = 0.0
    frame_to_ttft_ms: float = 0.0
    tokens: int = 0
    tokens_per_sec: float = 0.0
    error: str = ""
    cancelled: bool = False
    model: str = ""
    speech_started_ms: float | None = None
    speech_total_ms: float | None = None
    speech_cancelled: bool = False

    @property
    def complete(self) -> bool:
        """Whether a non-empty cue was generated without generation failure."""
        return bool(self.cue) and not self.error and not self.cancelled


class RepSession:
    """Transform pose frames into rep and cue-request events.

    ``landmarks`` may be real MediaPipe output or ``None`` for an undetected
    person. Missing detections have no effect on the angle state machine: gaps
    must not look like a standing pose and accidentally complete repetitions.
    """

    def __init__(
        self,
        settings: Settings,
        counter: RepCounter | None = None,
        coach: Coach | None = None,
        clock: Callable[[], float] = time.perf_counter,
        exercise: str | ExerciseDefinition = "squat",
    ) -> None:
        self.settings = settings
        self.exercise = exercise if isinstance(exercise, ExerciseDefinition) else select_exercise(exercise)
        self.counter = counter if counter is not None else RepCounter(
            down_deg=self.exercise.down_deg,
            up_deg=self.exercise.up_deg,
            min_dwell=self.exercise.min_dwell,
            alpha=self.exercise.smoothing,
        )
        self.coach = coach if coach is not None else Coach(settings)
        from .exercise_monitor import ExerciseMonitor, PlankMonitor
        self.monitor = None if self.exercise.name == "squat" else (
            PlankMonitor(self.exercise) if self.exercise.name == "plank" else ExerciseMonitor(self.exercise)
        )
        if self.monitor is not None and hasattr(self.monitor, "counter"):
            self.counter = self.monitor.counter
        self.clock = clock
        self.started_at_s = self.clock()
        self.frame_number = 0
        self.frames_with_pose = 0
        self.last_timestamp_ms = 0
        self.rep_history: list[FeaturePack] = []
        self._last_cue_timestamp_ms: int | None = None
        self._last_cue_time_s: float | None = None
        self._cooldown_s = 1.2

    @property
    def rep_count(self) -> int:
        return self.counter.count if self.exercise.counts_reps else 0

    def hold_snapshot(self) -> dict[str, float | int]:
        if self.monitor is None or not hasattr(self.monitor, "summary"):
            return {}
        return self.monitor.summary()

    def process_frame(
        self,
        landmarks: Any | None,
        *,
        timestamp_ms: int,
        frame_number: int | None = None,
    ) -> FrameResult:
        """Process one pose result; emit a cue request only on a completed rep.

        Video timestamps should be monotonic and based on the source rather than
        the arrival rate of frames. ``timestamp_ms`` is acquisition time in
        milliseconds from session start, used only by MediaPipe VIDEO mode.
        Rep tempo uses wall time because file decoding is not source playback.
        """
        if timestamp_ms < self.last_timestamp_ms:
            raise ValueError("frame timestamps must be nondecreasing")
        observed_at_s = self.clock()
        number = self.frame_number + 1 if frame_number is None else frame_number
        if number <= self.frame_number:
            raise ValueError("frame numbers must increase")
        self.frame_number = number
        self.last_timestamp_ms = timestamp_ms
        if landmarks is None:
            return FrameResult(number, timestamp_ms)

        angles = joint_angles(landmarks)
        if not angles:
            return FrameResult(number, timestamp_ms)
        self.frames_with_pose += 1
        if self.monitor is not None:
            events, details = self.monitor.update(angles, number, timestamp_ms)
            rep = details.get("rep")
            if rep is None or self.exercise.name == "plank":
                return FrameResult(number, timestamp_ms, rep=rep, pose_detected=True,
                                   angles=angles, alert_events=events, hold_s=details.get("hold_s"),
                                   hold_state=details.get("hold_state"), phase=details.get("phase"))
            features = FeaturePack(rep_index=rep.rep_index, angles=rep.angles, depth_deg=rep.depth_deg, tempo_s=rep.tempo_s, drift_deg=rep.drift_deg, valid=rep.valid)
            self.rep_history.append(features)
            if self._last_cue_timestamp_ms is None:
                cooldown_ok = True
            else:
                cooldown_ok = (timestamp_ms - self._last_cue_timestamp_ms) / 1000.0 >= self._cooldown_s
            should = self.coach.should_cue(features, cooldown_ok=cooldown_ok) if len(self.rep_history) > 2 else cooldown_ok
            if not should:
                return FrameResult(number, timestamp_ms, rep=rep, pose_detected=True, angles=angles, alert_events=events, hold_s=details.get("hold_s"), hold_state=details.get("hold_state"), phase=details.get("phase"))
            self._last_cue_timestamp_ms = timestamp_ms
            self._last_cue_time_s = observed_at_s
            prompt = self.coach.build_prompt(features, exercise=self.exercise.name)
            request = CueRequest(rep.rep_index, number, timestamp_ms, prompt, features, observed_at_s)
            return FrameResult(number, timestamp_ms, rep=rep, cue_request=request, pose_detected=True, angles=angles, alert_events=events, hold_s=details.get("hold_s"), hold_state=details.get("hold_state"), phase=details.get("phase"))
        rep = self.counter.update(
            angles[self.exercise.tracked_angle],
            now_s=observed_at_s - self.started_at_s,
            angles=angles,
        )
        result = FrameResult(
            number, timestamp_ms, rep=rep, pose_detected=True, angles=angles
        )
        if rep is None:
            return result

        features = FeaturePack(
            rep_index=rep.rep_index,
            angles=rep.angles,
            depth_deg=rep.depth_deg,
            tempo_s=rep.tempo_s,
            drift_deg=rep.drift_deg,
            valid=rep.valid,
        )
        self.rep_history.append(features)
        if self._last_cue_timestamp_ms is None:
            cooldown_ok = True
        else:
            cooldown_ok = (timestamp_ms - self._last_cue_timestamp_ms) / 1000.0 >= self._cooldown_s
        if len(self.rep_history) <= 2:
            if not cooldown_ok:
                return FrameResult(
                    number, timestamp_ms, rep=rep, cue_request=None,
                    pose_detected=True, angles=angles,
                )
        else:
            if not self.coach.should_cue(features, cooldown_ok=cooldown_ok):
                return FrameResult(
                    number, timestamp_ms, rep=rep, cue_request=None,
                    pose_detected=True, angles=angles,
                )
        self._last_cue_timestamp_ms = timestamp_ms
        self._last_cue_time_s = observed_at_s
        prompt = self.coach.build_prompt(features, exercise=self.exercise.name)
        request = CueRequest(
            rep.rep_index, number, timestamp_ms, prompt, features, observed_at_s
        )
        return FrameResult(
            number, timestamp_ms, rep=rep, cue_request=request,
            pose_detected=True, angles=angles,
        )

    def reset_hold(self) -> bool:
        """Reset an exercise hold clock without ending the capture session."""
        if self.monitor is None or not hasattr(self.monitor, "reset_hold"):
            return False
        self.monitor.reset_hold()
        return True

    def reset(self) -> None:
        """Reset counters for a new session; adapter lifetimes are external."""
        if self.monitor is not None and hasattr(self.monitor, "reset_hold"):
            self.monitor.reset_hold()
        self.counter.reset()
        self.started_at_s = self.clock()
        self.frame_number = self.frames_with_pose = self.last_timestamp_ms = 0
        self.rep_history.clear()
        self._last_cue_timestamp_ms = None
        self._last_cue_time_s = None


def prompt_with_history(features: FeaturePack, history: list[FeaturePack]) -> str:
    """Return compact JSON with up to three previous reps for contextual cues.

    At most three previous reps are included to bound prompt growth.
    """
    import json

    return json.dumps(
        {
            "exercise": "squat",
            "current": asdict(features),
            "previous_reps": [asdict(item) for item in history[-3:]],
            "instructions": "Prioritize one actionable correction using depth, tempo, drift or valid. No diagnosis.",
        },
        sort_keys=True,
        separators=(",", ":"),
    )
