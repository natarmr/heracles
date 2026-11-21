"""Synthetic tests for joint-angle math and smoothing helpers."""

from types import SimpleNamespace

import pytest

from repcoach.angles import AngleSmoother, AngleWindow, angle_degrees, joint_angles


def pt(x: float, y: float, z: float = 0.0) -> SimpleNamespace:
    return SimpleNamespace(x=x, y=y, z=z)


def test_angle_degrees_right_angle() -> None:
    assert angle_degrees(pt(0, 0), pt(1, 0), pt(1, 1)) == pytest.approx(90.0)


def test_angle_degrees_straight_line() -> None:
    assert angle_degrees(pt(0, 0), pt(1, 0), pt(2, 0)) == pytest.approx(180.0)


def test_angle_degrees_degenerate_is_zero() -> None:
    assert angle_degrees(pt(1, 1), pt(1, 1), pt(2, 2)) == pytest.approx(0.0)


def test_angle_degrees_accepts_plain_tuples() -> None:
    assert angle_degrees((0, 0), (1, 0), (1, 1)) == pytest.approx(90.0)


def test_joint_angles_uses_mediapipe_indices() -> None:
    landmarks = [pt(0, 0) for _ in range(33)]
    # knee at origin; hip above; ankle to the side -> 90 degrees at the knee
    landmarks[23] = pt(0, 1)   # left hip
    landmarks[25] = pt(0, 0)   # left knee
    landmarks[27] = pt(1, 0)   # left ankle
    landmarks[24] = pt(0, 1)   # right hip
    landmarks[26] = pt(0, 0)   # right knee
    landmarks[28] = pt(-1, 0)  # right ankle

    result = joint_angles(landmarks)
    assert result["left_knee"] == pytest.approx(90.0)
    assert result["right_knee"] == pytest.approx(90.0)
    assert result["knee"] == pytest.approx(90.0)
    assert "left_hip" in result and "right_hip" in result


def test_joint_angles_short_landmark_list_returns_empty() -> None:
    assert joint_angles([pt(0, 0)] * 10) == {}


def test_angle_smoother_ema_and_reset() -> None:
    smoother = AngleSmoother(alpha=0.5)
    assert smoother.update("knee", 100) == pytest.approx(100.0)
    assert smoother.update("knee", 200) == pytest.approx(150.0)
    assert smoother.get("knee") == pytest.approx(150.0)
    assert smoother.get("unknown") is None
    smoother.reset()
    assert smoother.get("knee") is None


def test_angle_smoother_rejects_bad_alpha() -> None:
    with pytest.raises(ValueError):
        AngleSmoother(alpha=0.0)


def test_angle_window_median() -> None:
    window = AngleWindow(size=4)
    assert window.median() is None
    for value in (170, 175, 180, 172):
        window.append(value)
    assert window.median() == pytest.approx(173.5)
