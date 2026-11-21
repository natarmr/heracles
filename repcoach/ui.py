"""Heads-up display: draw the three numbers the project lives by.

Rendered values: end-to-end latency, time to first token, tokens/sec, plus rep
count and the latest cue. OpenCV is imported lazily so headless tests still work.

TODO(impl): add a tempo sparkline and a color threshold when TTFT exceeds the
spoken-cue budget.
"""

from __future__ import annotations

from typing import Any


class HUD:
    """Overlay for a BGR frame."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def render(
        self,
        frame: Any,
        *,
        rep_count: int = 0,
        ttft_ms: float = 0.0,
        latency_ms: float = 0.0,
        tokens_per_sec: float = 0.0,
        cue: str = "",
        fps: float = 0.0,
    ) -> Any:
        """Draw metrics onto ``frame`` and return it (or return unchanged if off)."""
        if not self.enabled or frame is None:
            return frame
        try:
            import cv2
        except ImportError:  # pragma: no cover
            return frame

        lines = [
            f"REPS {rep_count}",
            f"TTFT {ttft_ms:6.0f} ms",
            f"LAT  {latency_ms:6.0f} ms",
            f"TOK/S {tokens_per_sec:5.1f}",
            f"FPS  {fps:5.1f}",
        ]
        for index, line in enumerate(lines):
            cv2.putText(
                frame, line, (12, 28 + index * 24), cv2.FONT_HERSHEY_SIMPLEX,
                0.65, (0, 255, 0), 2, cv2.LINE_AA,
            )
        if cue:
            cv2.putText(frame, cue[:60], (12, frame.shape[0] - 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 0), 1, cv2.LINE_AA)
        return frame
