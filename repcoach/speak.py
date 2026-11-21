"""Speech output interface and implementations.

* :class:`NullSpeaker` — silent, used while measuring latency so audio doesn't
  distort the numbers.
* :class:`Pyttsx3Speaker` — offline local TTS (SAPI on Windows, eSpeak on Pi).

The interface is deliberately tiny: the coaching loop only calls ``say(text)``.
``runtime.CoachingPipeline`` schedules calls on its bounded speech worker, so
the native blocking audio engine never runs on the video/pose thread.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .config import Settings


class Speaker(ABC):
    """Contract for turning a cue string into audio (or nothing)."""

    @abstractmethod
    def say(self, text: str) -> None:
        """Speak ``text``."""

    @abstractmethod
    def close(self) -> None:
        """Release audio resources."""


class NullSpeaker(Speaker):
    """Discards text; the benchmark default."""

    def say(self, text: str) -> None:
        return None

    def close(self) -> None:
        return None


class Pyttsx3Speaker(Speaker):
    """Local, offline text-to-speech via ``pyttsx3`` (lazy import)."""

    def __init__(self, rate: int = 180) -> None:
        try:
            import pyttsx3
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RuntimeError("pyttsx3 is required for local speech") from exc
        self._engine = pyttsx3.init()
        self._engine.setProperty("rate", rate)

    def say(self, text: str) -> None:
        self._engine.say(text)
        self._engine.runAndWait()

    def close(self) -> None:
        # pyttsx3 has no portable cleanup hook; letting the engine drop is fine.
        return None


def create_speaker(settings: Settings) -> Speaker:
    """Build the configured speaker; unknown values fall back to silent."""
    if settings.speaker.strip().lower() in {"pyttsx3", "local", "sapi"}:
        return Pyttsx3Speaker(settings.tts_rate)
    return NullSpeaker()
