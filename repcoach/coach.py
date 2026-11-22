"""Turn rep features into a compact LLM prompt, and guard the cue length.

The full coaching policy (which cue to pick from which feature) is a milestone-5
task. What exists now is the small, testable plumbing: a feature dataclass, a
compact JSON prompt and a hard word cap so no cue can exceed the 10-word budget.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from .config import Settings


@dataclass(frozen=True)
class FeaturePack:
    """Per-rep summary sent to the LLM."""

    rep_index: int
    angles: dict[str, float]
    depth_deg: float
    tempo_s: float
    drift_deg: float | None
    valid: bool


class Coach:
    """Builds prompts and enforces the spoken-cue contract."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def build_prompt(self, features: FeaturePack) -> str:
        """Serialize features into a short, deterministic prompt."""
        payload = {
            "exercise": "squat",
            **asdict(features),
            "angles": {k: round(v, 1) for k, v in features.angles.items()},
        }
        # TODO(impl): include a small rolling history so drift cues are specific.
        return json.dumps(payload, separators=(",", ":"), sort_keys=True)

    def clip_cue(self, text: str, max_words: int | None = None) -> str:
        """Truncate to the configured word cap (default 10), preserving order."""
        limit = self.settings.max_cue_words if max_words is None else max_words
        words = text.strip().split()
        if len(words) <= limit:
            return " ".join(words)
        return " ".join(words[: max(1, limit)])
