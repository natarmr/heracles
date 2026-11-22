"""Single-source visual theme for RepCoach HUD.

All colors, fonts, opacities and scale factors are defined here so a
theme switch is one-file. Every size in ui.py is derived from window
height via Theme.scale().

Palette: dark, high-contrast, single accent (cyan/teal). Mirrors
modern workout HUDs — dark background, white primary text, muted
secondary, single accent for "good", amber/red for degraded form.
"""

from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Theme:
    """One coherent dark theme. Edit here to reskin the HUD."""

    # Core palette (BGR for OpenCV)
    bg: tuple[int, int, int] = (16, 16, 20)            # near-black panel
    bg_panel: tuple[int, int, int] = (26, 26, 32)       # card / strip
    bg_panel_alpha: float = 0.82
    text_primary: tuple[int, int, int] = (245, 245, 245)
    text_secondary: tuple[int, int, int] = (175, 175, 185)
    text_dim: tuple[int, int, int] = (115, 115, 125)
    # accent is info/cyan, distinct from success green — 2m readability
    accent: tuple[int, int, int] = (235, 175, 35)       # cyan-blue (BGR: B235 G175 R35)
    accent_bright: tuple[int, int, int] = (245, 205, 75) # brighter cyan
    success: tuple[int, int, int] = (90, 210, 90)       # green — only for good form
    warning: tuple[int, int, int] = (60, 185, 255)      # amber (BGR: orange)
    danger: tuple[int, int, int] = (60, 60, 235)        # red
    skeleton_glow: tuple[int, int, int] = (210, 220, 255)  # soft warm glow
    grid: tuple[int, int, int] = (40, 40, 48)
    # depth bar
    depth_track: tuple[int, int, int] = (40, 40, 48)
    depth_fill: tuple[int, int, int] = (235, 175, 35)

    # Mode badges
    badge_live: tuple[int, int, int] = (90, 210, 90)    # green
    badge_mock: tuple[int, int, int] = (200, 205, 55)   # teal (distinct from accent)
    badge_sim: tuple[int, int, int] = (180, 150, 255)   # purple

    # Fonts (OpenCV Hershey)
    font: int = 0  # cv2.FONT_HERSHEY_SIMPLEX
    font_bold: int = 0

    # Opacities
    glow_alpha: float = 0.18
    overlay_alpha: float = 0.88

    # Geometry base — all sizes multiplied by scale()
    base_h: int = 720

    def scale(self, h: int) -> float:
        """Scale factor from window height; 720p == 1.0."""
        return max(0.45, min(2.0, h / float(self.base_h)))

    def big_scale(self, h: int) -> float:
        """Scale for demo/big-mode — ~1.35x for 2-3m viewing."""
        return self.scale(h) * 1.35

    # Color ramp: form_score 0..100 -> BGR
    def form_color(self, score: float | None) -> tuple[int, int, int]:
        """Green (100) -> amber (50) -> red (0). None -> neutral grey."""
        if score is None:
            return (160, 160, 170)
        s = max(0.0, min(100.0, float(score)))
        if s >= 50:
            t = (100 - s) / 50.0
            return (
                int(self.success[0] + t * (self.warning[0] - self.success[0])),
                int(self.success[1] + t * (self.warning[1] - self.success[1])),
                int(self.success[2] + t * (self.warning[2] - self.success[2])),
            )
        t = (50 - s) / 50.0
        return (
            int(self.warning[0] + t * (self.danger[0] - self.warning[0])),
            int(self.warning[1] + t * (self.danger[1] - self.warning[1])),
            int(self.warning[2] + t * (self.danger[2] - self.warning[2])),
        )

    def form_status(self, score: float | None) -> tuple[str, str]:
        """Return (icon, label) for a11y — not color-only."""
        if score is None:
            return ("○", "NO DATA")
        s = float(score)
        if s >= 70:
            return ("✓", "DEPTH OK")
        if s >= 45:
            return ("!", "SHALLOW")
        return ("✕", "LOW")


THEME = Theme()
