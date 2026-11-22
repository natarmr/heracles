"""Environment-driven configuration for RepCoach.

All settings come from ``REPCOACH_*`` environment variables (optionally loaded
from a local ``.env`` file). The API key is deliberately kept out of any
string representation of :class:`Settings` so it cannot leak into logs or the
DEVLOG. Use :meth:`Settings.safe_dict` when a printable summary is needed.

TODO(impl): validate ranges (e.g. confidence in [0, 1]) and add a CLI override
layer once ``main.py`` grows argument parsing.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Mapping

try:  # python-dotenv is a declared dependency; keep import tolerant for smoke tests.
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - only hit if deps are not installed
    load_dotenv = None  # type: ignore[assignment]

PREFIX = "REPCOACH_"
_TRUTHY = {"1", "true", "yes", "on", "y"}


def is_kimi_model(model: str) -> bool:
    """Return True iff model id contains 'kimi' (case-insensitive)."""
    return "kimi" in (model or "").lower()


def _get(env: Mapping[str, str], name: str, default: str) -> str:
    return env.get(PREFIX + name, default)


def _as_bool(value: str) -> bool:
    return value.strip().lower() in _TRUTHY


def _as_float(value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _as_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


@dataclass(frozen=True)
class Settings:
    """Typed snapshot of process environment at startup."""

    llm_mode: str = "mock"
    llm_base_url: str = "https://api.cerebras.ai/v1"
    llm_model: str = "kimi-instruct"
    llm_api_key: str = ""
    llm_timeout_s: float = 5.0
    max_cue_words: int = 10

    camera_index: int = 0
    source: str = ""
    target_fps: int = 30

    pose_model: str = "complexity=1"
    pose_model_path: str = ""  # Tasks API .task bundle (MediaPipe 1.x)
    min_detection_confidence: float = 0.5

    speaker: str = "null"
    tts_rate: int = 180

    log_dir: Path = Path("logs")
    hud: bool = True

    @property
    def is_mock_llm(self) -> bool:
        """True when the offline mock client should be used."""
        return self.llm_mode.strip().lower() in {"mock", "offline", "none", ""}

    def assert_kimi_guard(self) -> None:
        """Refuse to run live with a non-Kimi model id.

        Kimi-only is a compliance requirement: any live model that does not
        contain 'kimi' (case-insensitive) is rejected with a clear error.
        Mock/offline modes are exempt so tests and offline demos stay green.
        """
        if self.is_mock_llm:
            return
        if not is_kimi_model(self.llm_model):
            raise RuntimeError(
                f"Refusing live run: model '{self.llm_model}' does not contain 'kimi' "
                "(case-insensitive). Set REPCOACH_LLM_MODEL to a Kimi model "
                "(e.g. 'moonshotai-kimi-k3.1-pro-trial'). Mock mode is exempt."
            )

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        """Build settings from a mapping, or from ``os.environ`` + ``.env``."""
        if env is None:
            if load_dotenv is not None:
                load_dotenv(override=False)
            env = os.environ

        return cls(
            llm_mode=_get(env, "LLM_MODE", "mock"),
            llm_base_url=_get(env, "LLM_BASE_URL", "https://api.cerebras.ai/v1"),
            llm_model=_get(env, "LLM_MODEL", "kimi-instruct"),
            llm_api_key=_get(env, "LLM_API_KEY", ""),
            llm_timeout_s=_as_float(_get(env, "LLM_TIMEOUT_S", "5.0")),
            max_cue_words=_as_int(_get(env, "MAX_CUE_WORDS", "10")),
            camera_index=_as_int(_get(env, "CAMERA_INDEX", "0")),
            source=_get(env, "SOURCE", ""),
            target_fps=_as_int(_get(env, "TARGET_FPS", "30")),
            pose_model=_get(env, "POSE_MODEL", "complexity=1"),
            pose_model_path=_get(env, "POSE_MODEL_PATH", ""),
            min_detection_confidence=_as_float(
                _get(env, "MIN_DETECTION_CONFIDENCE", "0.5")
            ),
            speaker=_get(env, "SPEAKER", "null"),
            tts_rate=_as_int(_get(env, "TTS_RATE", "180")),
            log_dir=Path(_get(env, "LOG_DIR", "logs")),
            hud=_as_bool(_get(env, "HUD", "1")),
        )

    def safe_dict(self) -> dict[str, Any]:
        """Return a loggable dict with the API key removed entirely."""
        data = asdict(self)
        data.pop("llm_api_key", None)
        data["llm_mode"] = "mock" if self.is_mock_llm else "live"
        data["log_dir"] = str(data["log_dir"])
        return data
