"""End-to-end CLI and lifecycle tests for the milestone-5 session loop."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from main import build_parser, run

from repcoach.config import Settings
from repcoach.llm import MockLLMClient
from repcoach.metrics import SessionLogger, read_records, summarize
from repcoach.pose import NullPoseEstimator
from repcoach.runner import SessionRunner
from repcoach.speak import NullSpeaker

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_parser_exposes_milestone5_flags() -> None:
    help_text = build_parser().format_help()
    for flag in ("--source", "--frames", "--synthetic", "--display", "--speaker", "--log-dir"):
        assert flag in help_text


def test_cli_rejects_bad_frames_and_conflicting_sources(tmp_path, capsys) -> None:
    assert run(["--frames", "0", "--log-dir", str(tmp_path)]) == 2
    assert run(["--synthetic", "--source", "clip.mp4", "--log-dir", str(tmp_path)]) == 2
    assert "FAIL" in capsys.readouterr().out
    assert not list(tmp_path.glob("session-*.jsonl"))


def test_synthetic_cli_runs_one_rep_and_writes_complete_log(tmp_path, capsys) -> None:
    code = run([
        "--synthetic", "--frames", "21", "--speaker", "null", "--mock",
        "--log-dir", str(tmp_path),
    ])
    assert code == 0
    output = capsys.readouterr().out
    summary = json.loads(output[output.index("{"):])
    assert summary["status"] == "ok"
    assert summary["stop_reason"] == "frame_limit"
    assert summary["frames_read"] == 21
    assert summary["rep_count"] == 1
    assert "cue rep=1:" in output

    records = list(read_records(summary["log_path"]))
    types = [record["type"] for record in records]
    assert types.count("session_start") == 1
    assert types.count("rep") == 1
    assert types.count("llm_call") == 1
    assert types.count("session_end") == 1
    assert records[-1]["status"] == "ok"

    llm_record = next(record for record in records if record["type"] == "llm_call")
    assert 1 <= len(llm_record["cue"].split()) <= 10
    assert summarize(records)["llm_call_count"] == 1


class EmptyCapture:
    fps = 30

    def read(self):
        return None

    def release(self) -> None:
        self.released = True


class SingleFrameCapture:
    fps = 30

    def __init__(self) -> None:
        self.reads = 0
        self.released = False

    def read(self):
        self.reads += 1
        return object() if self.reads == 1 else None

    def release(self) -> None:
        self.released = True


class ExplodingPose:
    def __init__(self) -> None:
        self.closed = False

    def estimate(self, frame, timestamp_ms=None):
        raise RuntimeError("pose exploded")

    def close(self) -> None:
        self.closed = True


def runner_for(settings, capture, pose, logger):
    return SessionRunner(
        settings, capture, pose, MockLLMClient(), NullSpeaker(), logger=logger
    )


def test_empty_source_is_a_fatal_cleanly_logged_error(tmp_path) -> None:
    capture = EmptyCapture()
    settings = replace(Settings(), log_dir=tmp_path)
    runner = runner_for(settings, capture, NullPoseEstimator(), SessionLogger(tmp_path))

    result = runner.run()

    assert result["status"] == "error"
    assert result["stop_reason"] == "no_frames"
    assert result["error"] == "empty_video_source"
    assert capture.released
    records = list(read_records(result["log_path"]))
    assert records[-1]["status"] == "error"
    assert records[-1]["stop_reason"] == "no_frames"


def test_component_error_releases_adapters_and_returns_failure(tmp_path) -> None:
    capture = SingleFrameCapture()
    pose = ExplodingPose()
    settings = replace(Settings(), log_dir=tmp_path)
    runner = runner_for(settings, capture, pose, SessionLogger(tmp_path))

    result = runner.run()

    assert result["status"] == "error"
    assert result["stop_reason"] == "component_error"
    assert "RuntimeError: pose exploded" in result["error"]
    assert pose.closed
    assert capture.released
    records = list(read_records(result["log_path"]))
    assert records[-1]["status"] == "error"
    assert "RuntimeError" in records[-1]["error"]


def test_required_headless_smoke_script_passes() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/smoke_session.py", "--synthetic", "--frames", "21", "--headless"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS:" in result.stdout
    assert "FAIL" not in result.stdout
