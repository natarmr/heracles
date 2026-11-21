"""Synthetic angle-sequence tests for the rep state machine.

No camera, no MediaPipe, no human required. A fake clock keeps tempo exact.
"""

from __future__ import annotations

from typing import Iterable

import pytest

from repcoach.reps import RepCounter, RepEvent

STAND = 178.0


def make_counter(**kwargs: object) -> RepCounter:
    return RepCounter(alpha=1.0, clock=lambda: 0.0, **kwargs)  # type: ignore[arg-type]


def feed(counter: RepCounter, values: Iterable[float], dt: float = 0.1) -> list[RepEvent]:
    events: list[RepEvent] = []
    for index, value in enumerate(values):
        event = counter.update(value, now_s=index * dt)
        if event is not None:
            events.append(event)
    return events


SQUAT = [STAND] * 5 + [124, 110, 95, 95, 95] + [130, 165, STAND, STAND, STAND]


def test_full_squat_counts_exactly_one_rep() -> None:
    counter = make_counter()
    events = feed(counter, SQUAT)

    assert counter.count == 1
    assert len(events) == 1
    event = events[0]
    assert event.valid is True
    assert event.bottom_angle_deg == pytest.approx(95.0)
    assert event.depth_deg == pytest.approx(83.0)
    assert event.tempo_s == pytest.approx(0.6)  # down at 0.7s, up at 1.3s


def test_partial_squat_does_not_count() -> None:
    counter = make_counter()
    # never descends past the down threshold (125 deg)
    feed(counter, [STAND] * 5 + [140, 130, 138, 132] + [STAND] * 5)
    assert counter.count == 0


def test_jitter_below_threshold_does_not_enter_down_phase() -> None:
    counter = make_counter()  # min_dwell defaults to 3
    feed(counter, [STAND] * 5 + [124, 130, 124, 130, 124] + [STAND] * 5)
    assert counter.count == 0


def test_hysteresis_gap_prevents_extra_rep_near_up_threshold() -> None:
    counter = make_counter()
    events = feed(counter, SQUAT + [155, 158, 156, 159, 155])
    assert len(events) == 1


def test_second_rep_drift_compares_to_prior_depth() -> None:
    counter = make_counter()
    shallow = [STAND] * 5 + [124, 115, 110, 110, 110] + [130, 165, STAND, STAND, STAND]
    events = feed(counter, SQUAT + shallow)

    assert len(events) == 2
    assert events[0].drift_deg is None
    assert events[1].drift_deg is not None
    assert events[1].drift_deg < 0  # shallower than the first rep


def test_shallow_rep_is_flagged_invalid() -> None:
    counter = make_counter(min_depth_deg=100.0)
    events = feed(counter, SQUAT)
    assert len(events) == 1
    assert events[0].valid is False


def test_reset_clears_state() -> None:
    counter = make_counter()
    feed(counter, SQUAT)
    assert counter.count == 1
    counter.reset()
    assert counter.count == 0
    assert counter.state == "up"


def test_down_must_be_lower_than_up() -> None:
    with pytest.raises(ValueError):
        RepCounter(down_deg=170, up_deg=160)


def test_aborted_descent_does_not_replace_frozen_standing_baseline() -> None:
    counter = make_counter()
    feed(counter, [STAND] * 5 + [124, 130] + [STAND] * 5)
    shallow = [124, 110, 110, 110, 110] + [130, 165, STAND, STAND, STAND]
    events = feed(counter, shallow, dt=0.1)
    # Existing synthetic fixtures restart their fake clock at zero on each call;
    # validate the frozen baseline/depth rather than cross-call wall-clock tempo.
    assert len(events) == 1
    assert events[0].stand_angle_deg == STAND
    assert events[0].depth_deg == 68.0
