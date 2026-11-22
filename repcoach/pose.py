"""Pose estimation interface — MediaPipe behind a small contract.

The detector is local: no video frames leave the machine. Implementations:

* :class:`MediaPipePose` — supports both MediaPipe 0.10.x ``solutions.pose`` and
  the 1.x Tasks Vision ``PoseLandmarker`` (needs a local ``.task`` model file).
* :class:`NullPoseEstimator` — always returns None (offline plumbing checks).

TODO(impl): expose landmark visibility scores to the coach for low-confidence
frames, and add the ``picamera2`` capture counterpart for the Pi port.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from dataclasses import dataclass
import math

from .config import Settings


class PoseEstimator(ABC):
    """Contract: frame in, pose landmarks out (or None when no person)."""

    @abstractmethod
    def estimate(self, frame: Any, timestamp_ms: int | None = None) -> Any | None:
        """Return landmarks or None; optional acquisition time is for VIDEO mode."""

    @abstractmethod
    def close(self) -> None:
        """Free detector resources."""


class NullPoseEstimator(PoseEstimator):
    """No-op estimator for interface tests."""

    def estimate(self, frame: Any) -> None:
        return None

    def close(self) -> None:
        return None


@dataclass(frozen=True)
class SyntheticLandmark:
    """Minimal landmark object exposing MediaPipe-compatible x/y/z fields."""

    x: float
    y: float
    z: float = 0.0


class SyntheticPose(PoseEstimator):
    """Deterministic geometric squat for orchestration tests, not pose accuracy.

    Produces a standing baseline, a smoothed descent and enough standing frames
    to pass the hysteresis dwell. This bypasses MediaPipe deliberately: only
    ``scripts/smoke_pose.py --source real-video`` can validate pose estimation.
    """

    _ANGLES = tuple(
        [178.0] * 6 + [124.0, 110.0, 95.0, 95.0, 95.0, 130.0, 165.0]
        + [178.0] * 7 + [None]
    )

    def __init__(self) -> None:
        self.index = 0

    def estimate(self, frame: Any, timestamp_ms: int | None = None) -> Any | None:
        angle = self._ANGLES[min(self.index, len(self._ANGLES) - 1)]
        self.index += 1
        if angle is None:
            return None
        radians = math.radians(angle)
        hip = (math.cos(radians), math.sin(radians))
        points = [SyntheticLandmark(0, 0) for _ in range(33)]
        for offset in (0, 1):
            points[11 + offset] = SyntheticLandmark(*hip)
            points[23 + offset] = SyntheticLandmark(*hip)
            points[25 + offset] = SyntheticLandmark(0, 0)
            points[27 + offset] = SyntheticLandmark(1, 0)
        return points

    def close(self) -> None:
        return None


class MediaPipePose(PoseEstimator):
    """MediaPipe pose detector, initialized lazily.

    MediaPipe 1.x removed ``mp.solutions``. We detect which API is installed and
    either use the legacy Pose solution or the Tasks Vision PoseLandmarker,
    which requires ``model_path`` pointing to a downloaded ``.task`` bundle.
    """

    def __init__(
        self,
        model_complexity: int = 1,
        min_detection_confidence: float = 0.5,
        model_path: str = "",
    ) -> None:
        try:
            import cv2
            import mediapipe as mp
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RuntimeError("mediapipe and opencv-python are required for pose") from exc
        self._cv2 = cv2
        self._mp = mp
        self._mode = ""
        self._legacy_pose: Any = None
        self._landmarker: Any = None
        self._last_video_ms = 0

        if hasattr(mp, "solutions") and hasattr(mp.solutions, "pose"):
            self._mode = "solutions"
            self._legacy_pose = mp.solutions.pose.Pose(
                static_image_mode=False,
                model_complexity=model_complexity,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=0.5,
            )
            return

        if not model_path or not Path(model_path).is_file():
            raise RuntimeError(
                "MediaPipe 1.x needs REPCOACH_POSE_MODEL_PATH pointing to a "
                "pose_landmarker.task model file (see .env.example)"
            )
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision

        options = vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=min_detection_confidence,
        )
        self._mode = "tasks"
        self._landmarker = vision.PoseLandmarker.create_from_options(options)

    @property
    def mode(self) -> str:
        """Which MediaPipe API is in use ('solutions' or 'tasks')."""
        return self._mode

    def estimate(self, frame: Any, timestamp_ms: int | None = None) -> Any | None:
        if self._mode == "solutions":
            rgb = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2RGB)
            result = self._legacy_pose.process(rgb)
            return result.pose_landmarks.landmark if result.pose_landmarks else None

        rgb = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        now_ms = timestamp_ms if timestamp_ms is not None else int(time.monotonic() * 1000)
        timestamp = max(now_ms, self._last_video_ms + 1)
        self._last_video_ms = timestamp
        result = self._landmarker.detect_for_video(image, timestamp)
        return result.pose_landmarks[0] if result.pose_landmarks else None

    def close(self) -> None:
        if self._legacy_pose is not None:
            self._legacy_pose.close()
        if self._landmarker is not None:
            self._landmarker.close()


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
        model_path=settings.pose_model_path,
    )
