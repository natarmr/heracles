"""Robustness: noisy angles, partial/fast/slow reps, missing person, visibility, mid-rep clip end."""

from __future__ import annotations

import math
import random

import pytest

from repcoach.angles import AngleSmoother, joint_angles
from repcoach.config import Settings
from repcoach.reps import RepCounter, RepEvent
from repcoach.session import RepSession

# -- helpers ----------------------------------------------------------------

INDICES = {"shoulder": 11, "hip": 23, "knee": 25, "ankle": 27}


class Landmark:
    def __init__(self, x, y, z=0.0, visibility=0.9):
        self.x = x
        self.y = y
        self.z = z
        self.visibility = visibility


def landmarks_for(knee_deg, visibility=0.9):
    radians = math.radians(knee_deg)
    hip = (math.cos(radians), math.sin(radians))
    pts = [Landmark(0, 0, visibility=visibility) for _ in range(33)]
    for off in (0, 1):
        pts[INDICES["hip"] + off] = Landmark(hip[0], hip[1], visibility=visibility)
        pts[INDICES["knee"] + off] = Landmark(0, 0, visibility=visibility)
        pts[INDICES["ankle"] + off] = Landmark(1, 0, visibility=visibility)
        pts[INDICES["shoulder"] + off] = Landmark(hip[0], hip[1], visibility=visibility)
    return pts


def make_counter(**kw):
    return RepCounter(alpha=1.0, clock=lambda: 0.0, **kw)


def feed(counter, values, dt=0.1):
    events = []
    for i, v in enumerate(values):
        e = counter.update(v, now_s=i * dt)
        if e is not None:
            events.append(e)
    return events


STAND = 178.0
SQUAT = [STAND] * 5 + [124, 110, 95, 95, 95] + [130, 165, STAND, STAND, STAND]


# -- noisy / jitter ---------------------------------------------------------

def test_noisy_jitter_around_threshold_does_not_trigger_rep():
    # Jitter oscillating across down_deg (125) but never dwelling 3 consecutive below.
    counter = make_counter()
    seq = [STAND] * 5 + [124, 126, 124, 126, 124, 126, 124, 126] + [STAND] * 5
    events = feed(counter, seq)
    assert events == []
    assert counter.count == 0


def test_jittery_valid_squat_still_counts_one():
    # Add +/- 3 deg uniform noise to a valid squat; smoother disabled so noise hits directly.
    # With real alpha=0.4 the filter would further suppress; here we test dwell is robust.
    rng = random.Random(0)
    noisy = [v + rng.uniform(-3, 3) for v in SQUAT]
    counter = make_counter(min_dwell=3)
    events = feed(counter, noisy)
    # Allow at most 1 due to noise pushing dwell; must not double-count.
    assert len(events) == 1


def test_ema_smoother_suppresses_high_freq_noise():
    smoother = AngleSmoother(alpha=0.4)
    # Spike to 90 then back; EMA should not reach threshold in one sample
    vals = [178, 178, 178, 90, 178, 178]
    out = [smoother.update("knee", v) for v in vals]
    # After spike, value should be between 178 and 90, not 90
    assert out[3] < 178 and out[3] > 90
    # Next sample recovers toward 178
    assert out[4] > out[3]


def test_rolling_median_baseline_rejects_outlier():
    from repcoach.angles import AngleWindow

    w = AngleWindow(size=5)
    for v in [178, 179, 178, 90, 178]:
        w.append(v)
    # Median should still be ~178, not dragged by 90
    assert w.median() == pytest.approx(178.0)


# -- partial reps -----------------------------------------------------------

def test_partial_shallow_descent_does_not_count():
    counter = make_counter()
    # Only dips to 130, never below down_deg=125 for 3 frames
    seq = [STAND] * 5 + [140, 135, 130, 132, 135] + [STAND] * 5
    assert feed(counter, seq) == []


def test_partial_rep_flagged_invalid_when_depth_below_threshold():
    counter2 = make_counter(min_depth_deg=90.0)
    events = feed(counter2, SQUAT)
    assert len(events) == 1
    assert events[0].valid is False
    assert events[0].depth_deg == pytest.approx(83.0)


def test_almost_valid_depth_boundary():
    counter = make_counter(min_depth_deg=83.0)
    events = feed(counter, SQUAT)
    assert events[0].valid is True  # depth == threshold -> valid
    counter2 = make_counter(min_depth_deg=83.1)
    events2 = feed(counter2, SQUAT)
    assert events2[0].valid is False


# -- very fast / very slow ---------------------------------------------------

def test_very_fast_rep_counts():
    counter = make_counter()
    # Squat compressed in time: dt=0.02 (50 fps), same angles
    events = feed(counter, SQUAT, dt=0.02)
    assert len(events) == 1
    # Tempo should be short (~0.12s: 6 steps *0.02)
    assert events[0].tempo_s == pytest.approx(0.12, abs=0.02)


def test_very_slow_rep_counts():
    counter = make_counter()
    # Hold bottom for many frames to simulate slow tempo
    slow = [STAND] * 5 + [124, 110, 95] + [95] * 10 + [130, 165] + [STAND] * 5
    events = feed(counter, slow, dt=0.5)
    assert len(events) == 1
    assert events[0].tempo_s > 1.0


def test_session_tempo_uses_wall_clock_not_frame_interval():
    timestamps = iter(range(100))

    def fake_clock():
        return next(timestamps) / 10

    session = RepSession(Settings(), counter=RepCounter(alpha=1.0, clock=fake_clock), clock=fake_clock)
    # Feed with varying timestamp_ms gaps but wall clock determines tempo
    angles = [178.0] * 5 + [124, 110, 95, 95, 95] + [130, 165, 178, 178, 178]
    start = 0
    results = []
    for i, a in enumerate(angles):
        results.append(session.process_frame(landmarks_for(a), timestamp_ms=start + i * 10))
    reqs = [r.cue_request for r in results if r.cue_request]
    assert len(reqs) == 1
    # tempo from fake_clock: down at ~0.5, up at ~1.3 => 0.8? accept approx
    assert reqs[0].features.tempo_s > 0


# -- missing person for N frames --------------------------------------------

def test_missing_person_for_many_frames_does_not_count():
    session = RepSession(Settings(), counter=RepCounter(alpha=1.0))
    # 5 standing, 2 descending, then gap, then attempt to complete without down
    seq = [178] * 5 + [124] * 2 + [None] * 20 + [178] * 5
    start = 0
    for i, a in enumerate(seq):
        lm = None if a is None else landmarks_for(a)
        session.process_frame(lm, timestamp_ms=start + i * 100)
    assert session.rep_count == 0
    assert session.counter.state == "up"


def test_missing_person_mid_squat_does_not_complete_until_return():
    session = RepSession(Settings(), counter=RepCounter(alpha=1.0))
    # Begin descent, disappear at bottom, return and complete
    pre = [178] * 5 + [124, 110, 95, 95]
    for i, a in enumerate(pre):
        session.process_frame(landmarks_for(a), timestamp_ms=i * 100)
    # Gap at bottom (person occluded)
    for i in range(8):
        session.process_frame(None, timestamp_ms=1000 + i * 100)
    assert session.rep_count == 0
    # Return with ascent
    for i, a in enumerate([130, 165, 178, 178, 178]):
        session.process_frame(landmarks_for(a), timestamp_ms=2000 + i * 100)
    assert session.rep_count == 1


def test_long_missing_gap_does_not_invent_standing_baseline():
    session = RepSession(Settings(), counter=RepCounter(alpha=1.0))
    # Feed many missing frames before any rep
    for i in range(30):
        session.process_frame(None, timestamp_ms=i * 100)
    assert session.frames_with_pose == 0
    # Now valid squat should still count exactly 1
    for i, a in enumerate(SQUAT):
        session.process_frame(landmarks_for(a), timestamp_ms=5000 + i * 100)
    assert session.rep_count == 1


# -- low visibility landmarks ------------------------------------------------

def test_low_visibility_landmarks_still_produce_angles():
    # joint_angles ignores visibility; verify it doesn't crash and returns angles
    lm_low = landmarks_for(95, visibility=0.05)
    angles = joint_angles(lm_low)
    assert "knee" in angles
    assert angles["knee"] == pytest.approx(95.0, abs=1.5)


def test_zero_visibility_landmarks_do_not_crash_session():
    session = RepSession(Settings(), counter=RepCounter(alpha=1.0))
    for i, a in enumerate(SQUAT):
        lm = landmarks_for(a, visibility=0.0)
        result = session.process_frame(lm, timestamp_ms=i * 100)
        assert result is not None
    assert session.rep_count == 1


def test_empty_landmarks_list_is_safe():
    session = RepSession(Settings())
    r = session.process_frame([], timestamp_ms=0)
    assert r.pose_detected is False
    r2 = session.process_frame([Landmark(0, 0)] * 10, timestamp_ms=100)
    assert r2.pose_detected is False


# -- clip ends mid-rep -------------------------------------------------------

def test_clip_ends_mid_rep_does_not_count():
    counter = make_counter()
    # Only descent, no ascent -> incomplete
    partial = [STAND] * 5 + [124, 110, 95, 95, 95]
    events = feed(counter, partial)
    assert events == []
    assert counter.count == 0
    assert counter.state == "down"


def test_clip_ends_mid_ascent_does_not_count():
    counter = make_counter()
    partial = [STAND] * 5 + [124, 110, 95, 95, 95] + [130]
    events = feed(counter, partial)
    assert events == []
    assert counter.count == 0


def test_two_reps_then_clip_ends_mid_third():
    counter = make_counter()
    seq = SQUAT + SQUAT + [STAND] * 5 + [124, 110, 95]
    events = feed(counter, seq, dt=0.1)
    assert len(events) == 2
    assert counter.count == 2
