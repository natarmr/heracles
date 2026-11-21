#!/usr/bin/env python3
"""Exercise the Speaker implementations and time the blocking call.

Usage::

    python scripts/smoke_tts.py                       # null + pyttsx3 if available
    python scripts/smoke_tts.py --speaker null
    python scripts/smoke_tts.py --say "Your custom cue here"

The null speaker is the latency-benchmark default; pyttsx3 is offline local TTS
(SAPI on Windows). TODO(impl): measure queue-based non-blocking speech.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.config import Settings  # noqa: E402
from repcoach.speak import NullSpeaker, Pyttsx3Speaker, Speaker  # noqa: E402


def check(speaker: Speaker, text: str) -> None:
    start = time.perf_counter()
    speaker.say(text)
    elapsed = (time.perf_counter() - start) * 1000
    print(f"{type(speaker).__name__:<16} say() took {elapsed:8.2f} ms  text={text!r}")
    speaker.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--speaker", choices=("null", "pyttsx3", "both"), default="both")
    parser.add_argument("--say", default="Keep your chest tall and control the descent.")
    args = parser.parse_args()

    settings = Settings.from_env()
    if args.speaker in ("null", "both"):
        check(NullSpeaker(), args.say)
    if args.speaker in ("pyttsx3", "both"):
        try:
            check(Pyttsx3Speaker(settings.tts_rate), args.say)
        except Exception as exc:
            print(f"SKIP: pyttsx3 unavailable: {type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
