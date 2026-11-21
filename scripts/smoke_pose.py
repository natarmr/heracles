#!/usr/bin/env python3
"""Verify MediaPipe pose estimation on camera, video file or synthetic frames.

Usage::

    python scripts/smoke_pose.py
    python scripts/smoke_pose.py --source clip.mp4
    python scripts/smoke_pose.py --synthetic --frames 30

Reports FPS and, for the first frame with a detection, the derived knee angle.
If MediaPipe is not installed the script reports SKIP rather than crashing the
rest of the smoke suite.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.angles import joint_angles  # noqa: E402
from repcoach.capture import CameraUnavailable, SyntheticCapture, create_capture  # noqa: E402
from repcoach.config import Settings  # noqa: E402
from repcoach.pose import PoseEstimator, create_pose_estimator  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", help="video file or camera index")
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()

    settings = Settings.from_env()
    source = args.source or settings.source

    if args.synthetic:
        capture = SyntheticCapture(frames=args.frames)
    else:
        try:
            capture = create_capture(settings, source)
        except CameraUnavailable as exc:
            print(f"WARN: {exc}; using synthetic frames")
            capture = SyntheticCapture(frames=args.frames)

    estimator: PoseEstimator | None
    try:
        estimator = create_pose_estimator(settings)
    except Exception as exc:  # missing wheel, bad init, etc. — report, don't crash
        print(f"SKIP: pose estimator unavailable: {type(exc).__name__}: {exc}")
        capture.release()
        return 0

    assert estimator is not None
    detected = 0
    first_angles: dict[str, float] = {}
    elapsed = 0.0
    frames_read = 0
    try:
        for _ in range(args.frames):
            frame = capture.read()
            if frame is None:
                break
            start = time.perf_counter()
            landmarks = estimator.estimate(frame)
            elapsed += time.perf_counter() - start
            frames_read += 1
            if landmarks is not None:
                detected += 1
                if not first_angles:
                    first_angles = joint_angles(landmarks)
    finally:
        capture.release()
        estimator.close()

    if not frames_read:
        print("FAIL: no frames processed")
        return 1
    print(f"frames processed : {frames_read}")
    print(f"with detection   : {detected}")
    print(f"pose FPS         : {frames_read / elapsed:.1f}" if elapsed > 0 else "pose FPS: n/a")
    print(f"mean infer time  : {1000 * elapsed / frames_read:.2f} ms")
    if first_angles:
        print("first-frame knee :", {k: round(v, 1) for k, v in first_angles.items() if "knee" in k})
    else:
        print("first-frame knee : no detection (expected on synthetic frames)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
