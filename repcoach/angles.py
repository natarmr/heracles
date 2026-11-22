"""Joint-angle math from pose landmarks.

MediaPipe Pose landmark indices used here (0-based):

======  ==========
Point   Index
======  ==========
L shoulder 11, R shoulder 12
L hip 23,      R hip 24
L knee 25,     R knee 26
L ankle 27,    R ankle 28
======  ==========

Knee angle = angle at the knee between hip and ankle; roughly 175-180 degrees
when standing and ~90 degrees at the bottom of a squat. Hip angle is computed at
the hip between shoulder and knee and is useful as a secondary signal.

All angles are degrees in [0, 180]. TODO(impl): add torso-lean and ankle
dorsiflexion metrics for richer cues once the basic loop works.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any, Sequence

LANDMARK_INDEX = {
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_hip": 23,
    "right_hip": 24,
    "left_knee": 25,
    "right_knee": 26,
    "left_ankle": 27,
    "right_ankle": 28,
}


def _as_point(landmark: Any) -> tuple[float, float, float]:
    """Accept MediaPipe landmarks (x/y/z) or plain 2-3 element sequences."""
    if hasattr(landmark, "x"):
        return float(landmark.x), float(landmark.y), float(getattr(landmark, "z", 0.0))
    seq = tuple(landmark)
    z = float(seq[2]) if len(seq) > 2 else 0.0
    return float(seq[0]), float(seq[1]), z


def angle_degrees(a: Any, b: Any, c: Any) -> float:
    """Return the angle at point ``b`` formed by ``a -> b -> c`` in degrees.

    Returns 0.0 for degenerate (zero-length) vectors.
    """
    ax, ay, az = _as_point(a)
    bx, by, bz = _as_point(b)
    cx, cy, cz = _as_point(c)
    bax, bay, baz = ax - bx, ay - by, az - bz
    bcx, bcy, bcz = cx - bx, cy - by, cz - bz
    dot = bax * bcx + bay * bcy + baz * bcz
    na = (bax * bax + bay * bay + baz * baz) ** 0.5
    nb = (bcx * bcx + bcy * bcy + bcz * bcz) ** 0.5
    if na == 0.0 or nb == 0.0:
        return 0.0
    cosine = max(-1.0, min(1.0, dot / (na * nb)))
    return math.degrees(math.acos(cosine))


def _torso_lean_deg(landmarks: Sequence[Any]) -> float | None:
    """Torso lean from vertical (0 upright, ~30 forward)."""
    try:
        ls = _as_point(landmarks[LANDMARK_INDEX["left_shoulder"]])
        rs = _as_point(landmarks[LANDMARK_INDEX["right_shoulder"]])
        lh = _as_point(landmarks[LANDMARK_INDEX["left_hip"]])
        rh = _as_point(landmarks[LANDMARK_INDEX["right_hip"]])
    except Exception:
        return None
    sx, sy = (ls[0] + rs[0]) / 2, (ls[1] + rs[1]) / 2
    hx, hy = (lh[0] + rh[0]) / 2, (lh[1] + rh[1]) / 2
    dx = hx - sx
    dy = hy - sy
    mag = (dx * dx + dy * dy) ** 0.5
    if mag == 0:
        return 0.0
    c = max(-1.0, min(1.0, dy / mag))
    return math.degrees(math.acos(c))


def joint_angles(landmarks: Sequence[Any]) -> dict[str, float]:
    """Compute knee and hip angles for both sides from a landmark sequence."""
    if landmarks is None or len(landmarks) < 29:
        return {}
    idx = LANDMARK_INDEX
    angles: dict[str, float] = {}
    for side in ("left", "right"):
        hip, knee, ankle = (
            landmarks[idx[f"{side}_hip"]],
            landmarks[idx[f"{side}_knee"]],
            landmarks[idx[f"{side}_ankle"]],
        )
        shoulder = landmarks[idx[f"{side}_shoulder"]]
        angles[f"{side}_knee"] = angle_degrees(hip, knee, ankle)
        angles[f"{side}_hip"] = angle_degrees(shoulder, hip, knee)
    angles["knee"] = (angles["left_knee"] + angles["right_knee"]) / 2
    angles["hip"] = (angles["left_hip"] + angles["right_hip"]) / 2
    for side in ("left", "right"):
        shoulder = landmarks[idx[f"{side}_shoulder"]]
        elbow = landmarks[idx[f"{side}_elbow"]]
        wrist = landmarks[idx[f"{side}_wrist"]]
        hip = landmarks[idx[f"{side}_hip"]]
        ankle = landmarks[idx[f"{side}_ankle"]]
        angles[f"{side}_elbow"] = angle_degrees(shoulder, elbow, wrist)
        angles[f"{side}_body_line"] = angle_degrees(shoulder, hip, ankle)
    angles["elbow"] = (angles["left_elbow"] + angles["right_elbow"]) / 2
    angles["body_line"] = (angles["left_body_line"] + angles["right_body_line"]) / 2
    angles["shoulder_x"] = sum(_as_point(landmarks[idx[f"{side}_shoulder"]])[0] for side in ("left", "right")) / 2
    angles["hip_x"] = sum(_as_point(landmarks[idx[f"{side}_hip"]])[0] for side in ("left", "right")) / 2
    angles["shoulder_y"] = sum(_as_point(landmarks[idx[f"{side}_shoulder"]])[1] for side in ("left", "right")) / 2
    angles["hip_y"] = sum(_as_point(landmarks[idx[f"{side}_hip"]])[1] for side in ("left", "right")) / 2
    angles["elbow_x"] = sum(_as_point(landmarks[idx[f"{side}_elbow"]])[0] for side in ("left", "right")) / 2
    tl = _torso_lean_deg(landmarks)
    if tl is not None:
        angles["torso_lean_deg"] = tl
    return angles


class AngleSmoother:
    """Exponential moving average per named angle, to reject landmark jitter."""

    def __init__(self, alpha: float = 0.4) -> None:
        if not 0.0 < alpha <= 1.0:
            raise ValueError("alpha must be in (0, 1]")
        self.alpha = alpha
        self._values: dict[str, float] = {}

    def update(self, name: str, value: float) -> float:
        """Feed a raw angle and return the smoothed value."""
        previous = self._values.get(name)
        smoothed = value if previous is None else self.alpha * value + (1 - self.alpha) * previous
        self._values[name] = smoothed
        return smoothed

    def get(self, name: str) -> float | None:
        """Return the last smoothed value, or None if unseen."""
        return self._values.get(name)

    def reset(self) -> None:
        """Forget all smoothed values."""
        self._values.clear()


class AngleWindow:
    """Small rolling window used for baselines (e.g. standing angle)."""

    def __init__(self, size: int = 30) -> None:
        self._items: deque[float] = deque(maxlen=max(1, size))

    def append(self, value: float) -> None:
        self._items.append(value)

    def median(self) -> float | None:
        if not self._items:
            return None
        ordered = sorted(self._items)
        mid = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[mid]
        return (ordered[mid - 1] + ordered[mid]) / 2

    def clear(self) -> None:
        self._items.clear()
