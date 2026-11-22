"""Video capture interface — the Windows/Pi portability seam.

Implementations:

* :class:`OpenCVCapture` — webcam index or video file on Windows/Linux.
* :class:`SyntheticCapture` — generated frames for smoke tests with no camera.

TODO(impl): add a ``picamera2``-backed implementation for the Raspberry Pi 5.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from .config import Settings


class CameraUnavailable(RuntimeError):
    """Raised when no frame source can be opened."""


class Capture(ABC):
    """Minimal frame source contract used by the coaching loop."""

    @abstractmethod
    def read(self) -> Any | None:
        """Return the next frame (BGR ndarray), or None at end-of-stream."""

    @property
    @abstractmethod
    def fps(self) -> float:
        """Nominal frames per second."""

    @property
    @abstractmethod
    def size(self) -> tuple[int, int]:
        """Frame size as (width, height)."""

    @abstractmethod
    def release(self) -> None:
        """Release the underlying device/file."""

    def __enter__(self) -> "Capture":
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


class OpenCVCapture(Capture):
    """OpenCV-backed camera or video-file source."""

    def __init__(self, source: int | str = 0, target_fps: int = 30) -> None:
        try:
            import cv2
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise CameraUnavailable("opencv-python is not installed") from exc
        self._cv2 = cv2
        self._cap = cv2.VideoCapture(source)
        if not self._cap.isOpened():
            self._cap.release()
            raise CameraUnavailable(f"could not open video source: {source!r}")
        self._target_fps = target_fps
        self.source = source

    def read(self) -> Any | None:
        ok, frame = self._cap.read()
        return frame if ok else None

    @property
    def fps(self) -> float:
        value = float(self._cap.get(self._cv2.CAP_PROP_FPS) or 0.0)
        return value if value > 0 else float(self._target_fps)

    @property
    def size(self) -> tuple[int, int]:
        width = int(self._cap.get(self._cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(self._cap.get(self._cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        return width, height

    def release(self) -> None:
        self._cap.release()


class SyntheticCapture(Capture):
    """Deterministic gradient frames — no camera, no file, no dependencies."""

    def __init__(self, width: int = 640, height: int = 480, frames: int | None = 90, fps: int = 30) -> None:
        self.width, self.height = width, height
        # ``None`` is an intentionally endless source for webcam-like tests;
        # finite smoke runs pass an explicit frame count.
        self._frames = frames
        self._fps = fps
        self._index = 0
        # Import once at construction. Importing numpy inside read() put a ~1.7 s
        # cold-import spike into the first frame of smoke_camera measurements.
        try:
            import numpy as np
        except ImportError:  # pragma: no cover
            np = None  # type: ignore[assignment]
        self._np = np

    def read(self) -> Any | None:
        if self._frames is not None and self._index >= self._frames:
            return None
        self._index += 1
        np = self._np
        if np is None:  # pragma: no cover
            raise CameraUnavailable("numpy is required for synthetic frames")
        row = (self._index * 4) % 255
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        frame[:, :, 0] = row
        frame[:, :, 1] = 128
        return frame

    @property
    def fps(self) -> float:
        return float(self._fps)

    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    def release(self) -> None:
        if self._frames is not None:
            self._index = self._frames


def create_capture(settings: Settings, source_override: str | None = None) -> Capture:
    """Build a capture from settings; ``source_override`` wins over env values.

    TODO(impl): detect Pi at runtime and return the picamera2 implementation.
    """
    source = source_override or settings.source
    if source:
        path = Path(source)
        value: int | str = int(source) if source.isdigit() else str(path)
        return OpenCVCapture(value, settings.target_fps)
    return OpenCVCapture(settings.camera_index, settings.target_fps)
