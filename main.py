#!/usr/bin/env python3
"""RepCoach entry point — ORCHESTRATION STUB.

The live coaching loop is milestone 5 and is intentionally not implemented.
This file parses arguments, prints the resolved (secret-free) configuration and
exits with a clear message. Smoke scripts are the runnable entry points for now.

TODO(impl): wire Capture -> PoseEstimator -> angles -> RepCounter -> Coach ->
LLMClient -> Speaker -> HUD -> SessionLogger, on a worker thread for TTS.
"""

from __future__ import annotations

import argparse

from repcoach.config import Settings


def build_parser() -> argparse.ArgumentParser:
    """Parse the small set of top-level flags."""
    parser = argparse.ArgumentParser(description="RepCoach real-time form coach")
    parser.add_argument("--source", help="video file path or camera index (overrides .env)")
    parser.add_argument("--mock", action="store_true", help="force offline mock LLM")
    parser.add_argument("--no-hud", action="store_true", help="disable the HUD overlay")
    return parser


def main() -> int:
    """Entry point: report configuration and stop until milestone 5."""
    args = build_parser().parse_args()
    settings = Settings.from_env()
    if args.mock:
        object.__setattr__(settings, "llm_mode", "mock")
    if args.source:
        object.__setattr__(settings, "source", args.source)
    if args.no_hud:
        object.__setattr__(settings, "hud", False)

    print("RepCoach is scaffolded; the live coaching loop is not implemented yet.")
    print("Resolved config (secrets omitted):", settings.safe_dict())
    print("Run the smoke scripts in scripts/ to validate individual components.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
