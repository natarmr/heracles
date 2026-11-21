"""Deterministic session orchestration tests: no pose engine or camera needed."""

from __future__ import annotations

from dataclasses import dataclass

from repcoach.config import Settings
from repcoach.reps import RepCounter
from repcoach.session import RepSession, prompt_with_history

INDICES = {"shoulder": 11, "hip": 23, "knee": 25, "ankle": 27}


@dataclass(frozen=True)
class Landmark:
    x: float
    y: float
    z: float = 0.0


def landmarks(knee_degrees: float) -> list[Landmark]:
    """Build geometrically valid paired hip-knee-ankle landmarks."""
    import math

    radians = math.radians(knee_degrees)
    hip = (math.cos(radians), math.sin(radians))
    points = [Landmark(0, 0) for _ in range(33)]
    for offset in (0, 1):
        points[INDICES["hip"] + offset] = Landmark(*hip)
        points[INDICES["knee"] + offset] = Landmark(0, 0)
        points[INDICES["ankle"] + offset] = Landmark(1, 0)
        points[INDICES["shoulder"] + offset] = Landmark(*hip)
    return points


def feed(session: RepSession, angles: list[float | None], start_ms: int | None = None) -> list:
    start_ms = session.last_timestamp_ms + 100 if start_ms is None else start_ms
    return [
        session.process_frame(
            None if angle is None else landmarks(angle),
            timestamp_ms=start_ms + index * 100,
        )
        for index, angle in enumerate(angles)
    ]


SQUAT = [178.0] * 5 + [124, 110, 95, 95, 95] + [130, 165, 178, 178, 178]
SMOOTHED_SQUAT = [178.0] * 5 + [124, 110, 95, 95, 95] + [130, 165] + [178] * 5


def unit_session() -> RepSession:
    """Disable smoothing only where the existing raw-angle squat is reused."""
    return RepSession(Settings(), counter=RepCounter(alpha=1.0))


def test_session_emits_exactly_one_rep_and_prompt() -> None:
    timestamps = iter(range(16))
    session = RepSession(
        Settings(), counter=RepCounter(alpha=1.0), clock=lambda: next(timestamps) / 10
    )
    results = feed(session, SQUAT, start_ms=0)
    requests = [result.cue_request for result in results if result.cue_request]
    assert session.rep_count == 1
    assert len(requests) == 1
    assert requests[0].rep_index == 1
    assert requests[0].timestamp_ms == 1300
    assert '"depth_deg":83.0' in requests[0].prompt
    import pytest
    assert requests[0].features.tempo_s == pytest.approx(0.6)


def test_default_smoother_counts_with_realistic_standing_tail() -> None:
    session = RepSession(Settings())
    results = feed(session, SMOOTHED_SQUAT)
    requests = [r.cue_request for r in results if r.cue_request]
    assert len(requests) == 1
    assert results[-2].cue_request is not None


def test_missing_pose_does_not_update_rep_state() -> None:
    session = unit_session()
    feed(session, [178] * 5 + [124] * 2)
    feed(session, [None] * 8)
    assert session.rep_count == 0
    assert session.counter.state == "up"
    feed(session, SQUAT)
    assert session.rep_count == 1
    assert session.frames_with_pose == 22


def test_missing_or_short_landmarks_are_safe() -> None:
    session = RepSession(Settings())
    assert not session.process_frame([], timestamp_ms=0).pose_detected
    assert not session.process_frame(None, timestamp_ms=1).pose_detected


def test_session_requires_monotonic_source_time_and_frames() -> None:
    session = RepSession(Settings())
    session.process_frame(None, timestamp_ms=100)
    try:
        session.process_frame(None, timestamp_ms=99)
    except ValueError as exc:
        assert "nondecreasing" in str(exc)
    session.process_frame(None, timestamp_ms=100, frame_number=5)
    try:
        session.process_frame(None, timestamp_ms=101, frame_number=5)
    except ValueError as exc:
        assert "increase" in str(exc)


def test_reset_clears_frame_and_pose_counters() -> None:
    session = unit_session()
    feed(session, SQUAT)
    session.reset()
    assert (session.rep_count, session.frame_number, session.frames_with_pose) == (0, 0, 0)
    assert session.rep_history == []


def test_context_prompt_has_bounded_previous_rep_history() -> None:
    session = unit_session()
    first = [r.cue_request.features for r in feed(session, SQUAT) if r.cue_request]
    second = [r.cue_request.features for r in feed(session, SQUAT) if r.cue_request]
    prompt = prompt_with_history(second[0], first)
    assert "previous_reps" in prompt
    assert "Prioritize one actionable correction" in prompt
