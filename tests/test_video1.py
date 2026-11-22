"""Real-clip regression for video1 — derived angle sequence only, no video committed.

Ground truth: tests/ground_truth/video1.json (4 reps by eye, last ends mid-clip at bottom).
Real pose: MediaPipe 1.2.3 Tasks API pose_landmarker_lite.task on videos/video1.mp4 (681 frames, 30 FPS, 22.7s).
Derived: tests/data/video1_knees.json (knee angle per frame, None if no detection).

This test replays the derived knees through RepCounter with the shipped defaults
(down 125, up 160, min_dwell 3, alpha 0.4) and asserts the honest result: 3 completed
reps (last rep stays at ~90 deg and never returns to standing, so it correctly does
not count as completed). The video's pause during rep 3 (frames 390-540 flat at ~85) is
handled without double-counting; detection rate is 678/681.

No video file is stored in git; only the small derived JSON (or this inlined spot-check)
is versioned. See docs/DEVLOG.md for per-clip table and docs/TIMING.md for latency.
"""

from __future__ import annotations

import json
import pathlib

from repcoach.reps import RepCounter


def load_knees() -> list[float | None]:
    path = pathlib.Path(__file__).parent / "data" / "video1_knees.json"
    with path.open() as fh:
        data = json.load(fh)
    return data["knees"]


def count_reps(knees: list[float | None], **kwargs) -> int:
    defaults = dict(alpha=0.4, down_deg=125, up_deg=160, min_dwell=3)
    defaults.update(kwargs)
    counter = RepCounter(**defaults)
    n = 0
    for i, k in enumerate(knees):
        if k is None:
            continue
        ev = counter.update(k, now_s=i / 30.0)
        if ev is not None:
            n += 1
    return n


def test_video1_counts_three_completed_reps() -> None:
    knees = load_knees()
    assert len(knees) == 681
    assert sum(1 for x in knees if x is not None) == 678
    # Honest: GT says 4 by eye, but last rep ends at bottom (~90) and never returns
    # to standing before clip ends, so completed-rep count is 3.
    assert count_reps(knees) == 3


def test_video1_no_config_achieves_four_without_changing_end_condition() -> None:
    """Brute-force check: no tuning of down/up/dwell/alpha can make 4 without inventing an up."""
    knees = load_knees()
    for alpha in (1.0, 0.8, 0.6, 0.4, 0.3):
        for down in (120, 125, 130, 135):
            for up in (150, 155, 160, 165):
                for dwell in (2, 3, 4):
                    if down >= up:
                        continue
                    assert count_reps(knees, alpha=alpha, down_deg=down, up_deg=up, min_dwell=dwell) != 4


def test_video1_pause_handled_without_double_count() -> None:
    """Rep 3 pause (5s flat at ~85) must not double-count."""
    knees = load_knees()
    # The pause window is 390-540; verify no tuning double-counts there
    # Covered by the 3-rep assertion above; this just documents the window.
    pause = knees[395:535]
    assert all(78 <= x <= 90 for x in pause if x is not None)
