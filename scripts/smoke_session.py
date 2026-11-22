#!/usr/bin/env python3
"""Headless end-to-end smoke of the milestone-5 coaching session.

Usage::

    python scripts/smoke_session.py --synthetic --frames 30 --headless
    python scripts/smoke_session.py --source clip.mp4 --frames 60 --headless

Runs the real ``main.py`` orchestration with the offline mock LLM and a null
speaker, then inspects the JSONL it wrote: a clean ``session_end``, one rep
record and one terminal LLM record. ``--headless`` is accepted explicitly so
automation can state its intent; this script never passes ``--display`` and
therefore never opens a GUI window.

This verifies wiring and logging only. It says nothing about real squat
counting accuracy or live Cerebras/Kimi latency.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import run as run_session  # noqa: E402
from repcoach.metrics import read_records, summarize  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", help="video file path or camera index")
    parser.add_argument("--frames", type=int, default=30, help="stop after N frames")
    parser.add_argument(
        "--synthetic", action="store_true", help="geometric pose fixture, not MediaPipe"
    )
    parser.add_argument(
        "--headless", action="store_true", help="explicit no-GUI mode (the default)"
    )
    parser.add_argument("--speaker", choices=("null", "pyttsx3"), default="null")
    parser.add_argument("--log-dir", default=None)
    args = parser.parse_args()

    if args.frames < 1:
        print("FAIL: --frames must be positive")
        return 1
    if args.synthetic and args.source:
        print("FAIL: --synthetic and --source are mutually exclusive")
        return 1

    cli = ["--frames", str(args.frames), "--speaker", args.speaker, "--mock"]
    if args.synthetic:
        cli.append("--synthetic")
    if args.source:
        cli += ["--source", args.source]
    if args.log_dir:
        cli += ["--log-dir", args.log_dir]
    # No --display: the harness must never open a webcam window.

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        exit_code = run_session(cli)
    output = buffer.getvalue()
    print(output, end="")

    summary: dict | None = None
    try:
        # main.run() pretty-prints its summary; parse from the first brace.
        summary = json.loads(output[output.index("{"):])
    except ValueError:
        pass
    if exit_code != 0 or summary is None:
        print("FAIL: session did not complete successfully")
        return 1

    path = Path(summary["log_path"])
    if not path.exists():
        print(f"FAIL: missing session log: {path}")
        return 1
    records = list(read_records(path))
    types = [record.get("type") for record in records]
    if "session_start" not in types or "session_end" not in types:
        print("FAIL: session lifecycle records are missing")
        return 1
    end = next(record for record in records if record["type"] == "session_end")
    if end.get("status") != "ok":
        print(f"FAIL: session_end status is {end.get('status')!r}")
        return 1

    stats = summarize(records)
    if stats["rep_count"] < 1 or stats["llm_call_count"] < 1:
        print("FAIL: expected at least one rep and one terminal LLM record")
        return 1
    cues = [record.get("cue", "") for record in records if record["type"] == "llm_call"]
    if any(len(cue.split()) > 10 for cue in cues):
        print("FAIL: a cue exceeded the 10-word limit")
        return 1

    raw = path.read_text(encoding="utf-8")
    key = os.environ.get("REPCOACH_LLM_API_KEY", "")
    if key and key in raw:
        # Never echo the key itself; report only that a leak was detected.
        print("FAIL: API key value appeared in the session log")
        return 1

    print(
        f"PASS: synthetic={args.synthetic} frames={summary['frames_read']} "
        f"reps={stats['rep_count']} llm_calls={stats['llm_call_count']} "
        f"status={end['status']} log={path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
