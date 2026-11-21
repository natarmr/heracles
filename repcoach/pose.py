"""Pose estimation interface — MediaPipe behind a small contract.

The detector is local: no video frames leave the machine. Implementations:

* :class:`MediaPipePose` — MediaPipe Solutions Pose landmarker (lazy import).
* :class:`NullPoseEstimator` — always returns None (offline plumbing checks).

TODO(impl): switch to MediaPipe Tasks Vision ``PoseLandmarker`` for the Pi port
and expose landmark visibility scores to the coach.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from .config import Settings


class PoseEstimator(ABC):
    """Contract: frame in, pose landmarks out (or None when no person)."""

    @abstractmethod
    def estimate(self, frame: Any) -> Any | None:
        """Return a landmark sequence with ``.x/.y/.z`` attributes, or None."""

    @abstractmethod
    def close(self) -> None:
        """Free detector resources."""


class NullPoseEstimator(PoseEstimator):
    """No-op estimator for interface tests."""

    def estimate(self, frame: Any) -> None:
        return None

    def close(self) -> None:
        return None


class MediaPipePose(PoseEstimator):
    """MediaPipe Solutions pose detector, initialized lazily."""

    def __init__(self, model_complexity: int = 1, min_detection_confidence: float = 0.5) -> None:
        try:
            import cv2
            import mediapipe as mp
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RuntimeError("mediapipe and opencv-python are required for pose") from exc
        self._cv2 = cv2
        self._solution = mp.solutions.pose
        self._pose = self._solution.Pose(
            static_image_mode=False,
            model_complexity=model_complexity,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=0.5,
        )

    def estimate(self, frame: Any) -> Any | None:
        rgb = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2RGB)
        result = self._pose.process(rgb)
        return result.pose_landmarks.landmark if result.pose_landmarks else None

    def close(self) -> None:
        self._pose.close()


def _model_complexity(value: str) -> int:
    """Parse settings like ``complexity=1`` into an int."""
    try:
        return int(value.split("=", 1)[-1].strip())
    except (ValueError, AttributeError):
        return 1


def create_pose_estimator(settings: Settings) -> PoseEstimator:
    """Build the configured pose estimator."""
    return MediaPipePose(
        model_complexity=_model_complexity(settings.pose_model),
        min_detection_confidence=settings.min_detection_confidence,
    )
