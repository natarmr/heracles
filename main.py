#!/usr/bin/env python3
"""Run RepCoach end to end from a webcam, video file or synthetic fixture.

Headless is the default. ``--display`` opens a local OpenCV window when a
person runs the program interactively; automated/harness verification remains
headless. ``--synthetic`` bypasses MediaPipe with an explicit geometric squat
fixture and therefore tests orchestration, never real pose accuracy.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace

from repcoach.capture import SyntheticCapture, create_capture
from repcoach.coach import Coach
from repcoach.config import Settings
from repcoach.exercises import UnknownExercise, registry, select_exercise
from repcoach.llm import create_client
from repcoach.metrics import SessionLogger
from repcoach.pose import SyntheticPose, create_pose_estimator
from repcoach.runner import SessionRunner
from repcoach.session import RepSession
from repcoach.speak import create_speaker


def build_parser() -> argparse.ArgumentParser:
    """Parse session flags, preserving the milestone-0 CLI names."""
    parser = argparse.ArgumentParser(description="RepCoach real-time form coach")
    parser.add_argument("--source", help="video file path, 'camera' for webcam, or camera index (overrides .env)")
    parser.add_argument("--exercise", default="squat", help="registered exercise (default: squat)")
    parser.add_argument("--list-exercises", action="store_true", help="list exercises and validation status")
    parser.add_argument("--mock", action="store_true", help="force offline mock LLM")
    parser.add_argument("--llm", choices=("mock", "live"), default=None, help="LLM mode (overrides .env)")
    parser.add_argument("--no-hud", action="store_true", help="disable rendered HUD overlay")
    parser.add_argument("--no-ui", action="store_true", help="alias for --no-hud (disable HUD)")
    parser.add_argument("--frames", type=int, default=None, help="stop after N frames")
    parser.add_argument("--synthetic", action="store_true", help="geometric pose fixture, not MediaPipe")
    parser.add_argument("--display", action="store_true", help="show local OpenCV window")
    parser.add_argument("--speaker", choices=("null", "pyttsx3"), default=None)
    parser.add_argument("--realtime", action="store_true", help="pace video-file processing at nominal FPS")
    parser.add_argument("--log-dir", default=None, help="write this session's JSONL here")
    parser.add_argument("--record-state", default=None, help="write HudState JSONL per frame to this path")
    parser.add_argument("--demo", action="store_true", help="demo recording mode: clean full-window HUD, 3-2-1 countdown, mode badge, LOCAL/AI COACH labels")
    parser.add_argument("--record-take", default=None, help="save annotated take: takes/take_N.mp4, takes/take_N.states.jsonl, takes/take_N.alerts.jsonl")
    return parser


def run(args=None, *, display_callback=None) -> int:
    """Construct adapters, run one session, and return an honest exit status.

    Optional ``display_callback`` is primarily for automated tests; if supplied,
    ``--display`` is not necessary and no GUI is opened.
    """
    parsed = build_parser().parse_args(args)
    if parsed.list_exercises:
        for item in registry.supported():
            print(f"{item['name']} [{item['status']}] — {item['camera_view_required']} view")
        return 0
    try:
        definition = select_exercise(parsed.exercise)
    except UnknownExercise as exc:
        print(f"FAIL: {exc}")
        return 2
    settings = Settings.from_env()
    if parsed.mock:
        settings = replace(settings, llm_mode="mock")
    if parsed.llm:
        settings = replace(settings, llm_mode=parsed.llm)
    source_val = parsed.source
    if source_val == "camera":
        source_val = ""
    if source_val is not None:
        if source_val != "":
            settings = replace(settings, source=source_val)
        else:
            settings = replace(settings, source="")
    if parsed.no_hud or parsed.no_ui:
        settings = replace(settings, hud=False)
    if parsed.speaker:
        settings = replace(settings, speaker=parsed.speaker)
    if parsed.log_dir:
        settings = replace(settings, log_dir=parsed.log_dir)
    if parsed.frames is not None and parsed.frames < 1:
        print("FAIL: --frames must be positive")
        return 2
    if parsed.synthetic and parsed.source:
        print("FAIL: --synthetic and --source are mutually exclusive")
        return 2

    capture = pose = speaker = pipeline = None
    logger = None
    try:
        logger = SessionLogger(settings.log_dir)
        logger.log_event(
            "session_start", mode="synthetic" if parsed.synthetic else "live",
            source="synthetic" if parsed.synthetic else (parsed.source or settings.source or settings.camera_index),
            model=settings.llm_model if not settings.is_mock_llm else "mock",
            speaker=settings.speaker, display=bool(parsed.display or display_callback),
            realtime=parsed.realtime, max_frames=parsed.frames,
        )
        capture = (
            SyntheticCapture(frames=parsed.frames or 120)
            if parsed.synthetic
            else create_capture(settings, parsed.source)
        )
        pose = SyntheticPose() if parsed.synthetic else create_pose_estimator(settings)
        llm = create_client(settings)
        speaker = create_speaker(settings)
        pipeline = None
        from repcoach.runtime import CoachingPipeline

        pipeline = CoachingPipeline(
            settings, llm, speaker, coach=Coach(settings, definition.name)
        )
        speaker = None
        session = RepSession(settings, exercise=definition)

        def on_cue(text: str) -> None:
            print(f"cue rep={session.rep_count}: {text}", flush=True)

        display = display_callback
        if parsed.display and display is None:
            display = _cv2_display
        if parsed.demo and display is None and not parsed.synthetic:
            try:
                import cv2  # noqa: F401
                display = _cv2_display
            except ImportError:
                display = None

        from repcoach.mock_feed import latest_state as hud_latest
        record_arg = parsed.record_state or getattr(parsed, 'record_state', None)
        runner = SessionRunner(
            settings, capture, pose, llm, speaker=None,
            session=session, pipeline=pipeline, logger=logger,
            display=display,
            realtime=parsed.realtime or (not parsed.source and not parsed.synthetic),
            max_frames=parsed.frames,
            on_cue=on_cue,
            record_state_path=record_arg,
            latest_state=hud_latest,
            demo=bool(parsed.demo),
            record_take=parsed.record_take,
        )
        capture = pose = pipeline = None
        result = runner.run()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["status"] in {"ok", "stopped"} else 1
    except KeyboardInterrupt:
        print("Session interrupted.", flush=True)
        return 130
    except Exception as exc:
        print(f"FAIL: cannot run session: {type(exc).__name__}: {exc}", flush=True)
        return 1
    finally:
        if pipeline is not None:
            pipeline.finish()
        if pose is not None:
            pose.close()
        if capture is not None:
            capture.release()
        if speaker is not None:
            speaker.close()
        if logger is not None:
            if capture is not None or pose is not None or pipeline is not None:
                logger.log_event("session_end", status="error", stop_reason="initialization_failed")


def _cv2_display(frame) -> bool:
    """Show a frame in an explicitly requested local window."""
    import cv2

    cv2.imshow("RepCoach", frame)
    key = cv2.waitKey(1) & 0xFF
    return key != ord("q")


if __name__ == "__main__":
    raise SystemExit(run())
