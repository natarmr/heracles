#!/usr/bin/env python3
"""Verify that frames arrive and measure capture FPS.

Usage::

    python scripts/smoke_camera.py
    python scripts/smoke_camera.py --source clip.mp4
    python scripts/smoke_camera.py --synthetic   # no camera needed

If no camera is available the script falls back to synthetic frames and says so.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.capture import CameraUnavailable, SyntheticCapture, create_capture  # noqa: E402
from repcoach.config import Settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", help="video file or camera index")
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()

    settings = Settings.from_env()
    source = args.source or settings.source
    synthetic = args.synthetic

    if synthetic:
        capture = SyntheticCapture(frames=args.frames)
        label = "synthetic"
    else:
        try:
            capture = create_capture(settings, source)
            label = source or f"camera {settings.camera_index}"
        except CameraUnavailable as exc:
            print(f"WARN: {exc}; falling back to synthetic frames (use --source for a video file)")
            capture = SyntheticCapture(frames=args.frames)
            label = "synthetic (fallback)"

    deltas: list[float] = []
    frames_read = 0
    with capture:
        print(f"source={label} nominal_fps={capture.fps:.1f} size={capture.size}")
        for _ in range(args.frames):
            start = time.perf_counter()
            frame = capture.read()
            if frame is None:
                print("end of stream reached early")
                break
            deltas.append((time.perf_counter() - start) * 1000)
            frames_read += 1

    if not frames_read:
        print("FAIL: no frames read")
        return 1
    instantaneous = [1000.0 / d for d in deltas if d > 0]
    print(f"frames read     : {frames_read}")
    print(f"mean frame time : {statistics.mean(deltas):.2f} ms")
    print(f"median FPS      : {statistics.median(instantaneous):.1f}" if instantaneous else "")
    print(f"worst frame time: {max(deltas):.2f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
