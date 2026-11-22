"""RepCoach HUD — demo-ready overlay.

Consumes HudState (contract.py) when available and falls back to the
legacy runner.call signature. All sizes scale from window height.
Theme is single-sourced in ui_theme.py.

Performance budget: <5 ms per frame on top of pipeline.
"""

from __future__ import annotations

import math
import time
from collections import deque
from typing import Any, Deque, List, Optional

from .ui_theme import THEME

# MediaPipe 33-point skeleton topology (subset for workout clarity)
POSE_CONNECTIONS: list[tuple[int, int]] = [
    (11, 12),  # shoulders
    (11, 13), (13, 15),  # left arm
    (12, 14), (14, 16),  # right arm
    (11, 23), (12, 24), (23, 24),  # torso
    (23, 25), (25, 27), (27, 29), (29, 31),  # left leg
    (24, 26), (26, 28), (28, 30), (30, 32),  # right leg
    # hips to knees to ankles already above; add hip line clarity
]

# Joints for angle arcs
KNEE_JOINTS = [(23, 25, 27), (24, 26, 28)]  # hip-knee-ankle per side
HIP_JOINTS = [(11, 23, 25), (12, 24, 26)]  # shoulder-hip-knee per side


def _clamp01(v: float) -> float:
    return 0.0 if v < 0 else 1.0 if v > 1 else float(v)


class HUD:
    """Overlay for a BGR frame. Supports HudState or legacy kwargs."""

    def __init__(self, enabled: bool = True, demo: bool = False) -> None:
        self.enabled = enabled
        self.demo = demo
        # animation / history state
        self._last_rep_count: int = 0
        self._flash_until: float = 0.0
        self._cue_anim_t: float = 0.0
        self._last_cue_text: str = ""
        self._latency_hist: Deque[float] = deque(maxlen=30)
        self._tempo_hist: List[float] = []
        self._last_tempo_rep: int = 0
        self._last_render_ms: float = 0.0
        self._frame_times: Deque[float] = deque(maxlen=60)

    # ------------------------------------------------------------------
    # Public API — new + legacy
    # ------------------------------------------------------------------

    def render(
        self,
        frame: Any,
        hud_state: Any | None = None,
        *,
        rep_count: int | None = None,
        ttft_ms: float | None = None,
        latency_ms: float | None = None,
        tokens_per_sec: float | None = None,
        cue: str | None = None,
        fps: float | None = None,
        cue_state: str | None = None,
        mode: str | None = None,
        degraded: bool | None = None,
        demo: bool | None = None,
    ) -> Any:
        """Draw HUD onto frame.

        Preferred: ``render(frame, hud_state)`` where hud_state is HudState.
        Legacy: ``render(frame, rep_count=..., ttft_ms=..., ...)`` as called
        from runner.py.
        """
        if not self.enabled or frame is None:
            return frame
        t0 = time.perf_counter()
        try:
            import cv2  # noqa: F401
        except ImportError:  # pragma: no cover
            return frame

        # Normalize inputs
        use_demo = demo if demo is not None else self.demo
        state = self._normalize_state(
            hud_state, rep_count, ttft_ms, latency_ms, tokens_per_sec, cue, fps, cue_state, mode, degraded
        )
        state["demo"] = bool(use_demo)
        out = self._render_frame(frame, state)
        self._last_render_ms = (time.perf_counter() - t0) * 1000.0
        self._frame_times.append(self._last_render_ms)
        return out

    @property
    def last_render_ms(self) -> float:
        return self._last_render_ms

    @property
    def avg_render_ms(self) -> float:
        return sum(self._frame_times) / len(self._frame_times) if self._frame_times else 0.0

    # ------------------------------------------------------------------
    # Normalization
    # ------------------------------------------------------------------

    def _normalize_state(self, hud_state, rep_count, ttft_ms, latency_ms, tokens_per_sec, cue, fps, cue_state, mode, degraded: bool | None = None):
        """Return dict with canonical fields."""
        if hud_state is not None:
            # HudState dataclass
            try:
                landmarks = getattr(hud_state, "landmarks", [])
                joints = getattr(hud_state, "joints", None)
                rep = getattr(hud_state, "rep", None)
                c = getattr(hud_state, "cue", None)
                lat = getattr(hud_state, "latency", None)
                sess = getattr(hud_state, "session", None)
                # Extract
                rep_cnt = rep.count if rep else 0
                phase = rep.phase if rep else "standing"
                form_score = rep.last.form_score if rep and rep.last else None
                # joints angles
                knee_angle = getattr(joints, "knee_angle", None) if joints else None
                hip_angle = getattr(joints, "hip_angle", None) if joints else None
                torso_lean = getattr(joints, "torso_lean_deg", None) if joints else None
                # cue
                cue_text = c.text if c else ""
                cue_st = c.state if c else "idle"
                # latency
                ttft = lat.ttft_ms if lat else 0.0
                total = lat.total_ms if lat else 0.0
                tps = lat.tok_s if lat else 0.0
                lat_mode = lat.mode if lat else "mock"
                # misc
                fps_v = getattr(hud_state, "fps", 0.0)
                t = getattr(hud_state, "t", 0.0)
                last_rep = rep.last if rep and rep.last else None
                tempo_s = last_rep.tempo_s if last_rep else None
                alerts = getattr(hud_state, "alerts", None)
                if alerts is None:
                    alerts = []
                # degraded: explicit flag or n_calls vs failures heuristic
                deg = False
                try:
                    # 1) explicit degraded attr on latency or hud_state
                    if getattr(lat, "degraded", None) is True:
                        deg = True
                    elif getattr(hud_state, "degraded", None) is True:
                        deg = True
                    else:
                        # 2) failures count vs n_calls (if present)
                        failures = getattr(lat, "failures", getattr(lat, "n_failures", None))
                        if isinstance(failures, int) and failures > 0:
                            deg = True
                        elif getattr(lat, "error", None):
                            deg = True
                        # fallback: check dynamic degraded on latency
                        elif getattr(lat, "_degraded", None) is True:
                            deg = True
                except Exception:
                    deg = False
                # also respect passed degraded kwarg
                if degraded is True:
                    deg = True
                return {
                    "landmarks": landmarks,
                    "knee_angle": knee_angle,
                    "hip_angle": hip_angle,
                    "torso_lean_deg": torso_lean,
                    "rep_count": rep_cnt,
                    "phase": phase,
                    "form_score": form_score,
                    "cue_text": cue_text,
                    "cue_state": cue_st,
                    "ttft_ms": ttft,
                    "total_ms": total,
                    "tok_s": tps,
                    "mode": lat_mode,
                    "fps": fps_v,
                    "t": t,
                    "last_rep": last_rep,
                    "frame_idx": getattr(hud_state, "frame_idx", 0),
                    "exercise": getattr(sess, "exercise", "squat") if sess else "squat",
                    "exercise_status": getattr(hud_state, "exercise_status", None),
                    "hold_s": getattr(hud_state, "hold_s", None),
                    "hold_state": getattr(hud_state, "hold_state", None),
                    "degraded": deg,
                    "alerts": list(alerts) if isinstance(alerts, (list, tuple)) else [],
                }
            except Exception:
                pass
        # legacy fallback
        is_degraded = bool(degraded) if degraded is not None else False
        return {
            "landmarks": [],
            "knee_angle": None,
            "hip_angle": None,
            "torso_lean_deg": None,
            "rep_count": rep_count if rep_count is not None else 0,
            "phase": "standing",
            "form_score": None,
            "cue_text": cue if cue is not None else "",
            "cue_state": cue_state if cue_state is not None else ("final" if cue else "idle"),
            "ttft_ms": ttft_ms if ttft_ms is not None else 0.0,
            "total_ms": latency_ms if latency_ms is not None else 0.0,
            "tok_s": tokens_per_sec if tokens_per_sec is not None else 0.0,
            "mode": (mode or "mock").lower(),
            "fps": fps if fps is not None else 0.0,
            "t": 0.0,
            "last_rep": None,
            "frame_idx": 0,
            "exercise": "squat",
            "exercise_status": "VALIDATED",
            "degraded": is_degraded,
            "alerts": [],
        }

    # ------------------------------------------------------------------
    # Core renderer
    # ------------------------------------------------------------------

    def _render_frame(self, frame, s: dict) -> Any:
        import cv2
        import numpy as np

        h, w = frame.shape[:2]
        is_demo = bool(s.get("demo", False))
        sc = THEME.big_scale(h) if is_demo else THEME.scale(h)
        now = time.perf_counter()

        # track rep flash + tempo history
        rep_count = int(s["rep_count"])
        if rep_count != self._last_rep_count and rep_count > 0:
            self._flash_until = now + 0.45
            # record tempo if available
            lr = s.get("last_rep")
            if lr is not None and lr.index != self._last_tempo_rep:
                try:
                    self._tempo_hist.append(float(lr.tempo_s))
                    self._last_tempo_rep = int(lr.index)
                except Exception:
                    pass
        self._last_rep_count = rep_count

        # track latency sparkline
        tot = float(s["total_ms"] or 0)
        if tot > 0:
            self._latency_hist.append(tot)

        # cue animation
        cue_text = s["cue_text"] or ""
        if cue_text != self._last_cue_text:
            self._cue_anim_t = now
        self._last_cue_text = cue_text

        # --- skeleton ---
        landmarks = s["landmarks"]
        has_person = bool(landmarks) and len(landmarks) == 33
        form_score = s["form_score"]
        # if no form_score but we have knee angle, derive rough score
        if form_score is None and s["knee_angle"] is not None:
            try:
                # deeper knee (smaller angle) = better up to 80 deg
                ka = float(s["knee_angle"])
                # map 180->0, 80->100
                form_score = max(0, min(100, (180 - ka) / 100 * 100))
            except Exception:
                pass
        skel_color = THEME.form_color(form_score)

        if has_person:
            self._draw_skeleton(frame, landmarks, skel_color, sc)
            self._draw_angle_arcs(frame, landmarks, s, sc, demo=is_demo)
            self._draw_depth_bar(frame, s, form_score, sc, demo=is_demo)
        else:
            self._draw_no_person(frame, sc)

        # --- exercise identity + rep counter / plank hold ---
        self._draw_exercise_badge(frame, s, sc)
        if s.get("exercise") == "plank":
            self._draw_plank_hold(frame, s, sc, now, demo=is_demo)
        else:
            self._draw_rep_counter(frame, rep_count, form_score, s["phase"], sc, now, demo=is_demo)

        # --- local fault alerts (immediate, no LLM) ---
        alerts = s.get("alerts") or []
        if alerts:
            self._draw_alerts(frame, alerts, sc, demo=is_demo)

        # --- cue caption (LOCAL vs AI COACH in demo) ---
        self._draw_cue(frame, cue_text, s["cue_state"], sc, now, demo=is_demo, form_score=form_score)

        # --- latency strip (bottom) — mode badge LIVE/MOCK/DEGRADED ---
        self._draw_latency_strip(frame, s, sc, demo=is_demo)

        # --- tempo sparkline (above latency strip, right side) — hidden in demo for clean HUD ---
        if not is_demo:
            self._draw_tempo_sparkline(frame, sc)

        # --- top bar: fps + phase — hidden in demo for clean HUD ---
        if not is_demo:
            self._draw_top_bar(frame, s, sc)

        return frame

    # ------------------------------------------------------------------
    # Components
    # ------------------------------------------------------------------

    def _draw_skeleton(self, frame, landmarks, color, sc: float):
        import cv2

        h, w = frame.shape[:2]
        pts = []
        for lm in landmarks:
            try:
                x = int(_clamp01(float(lm.x)) * w)
                y = int(_clamp01(float(lm.y)) * h)
                v = float(getattr(lm, "visibility", 1.0))
                pts.append((x, y, v))
            except Exception:
                pts.append((0, 0, 0.0))

        # soft glow: draw thicker dim line first, then core line — no overlay copy
        glow_w = max(2, int(7 * sc))
        line_w = max(1, int(3 * sc))
        glow_color = THEME.skeleton_glow
        for a, b in POSE_CONNECTIONS:
            if a >= len(pts) or b >= len(pts):
                continue
            xa, ya, va = pts[a]
            xb, yb, vb = pts[b]
            if va < 0.3 or vb < 0.3:
                continue
            cv2.line(frame, (xa, ya), (xb, yb), glow_color, glow_w, cv2.LINE_AA)
        # core lines
        for a, b in POSE_CONNECTIONS:
            if a >= len(pts) or b >= len(pts):
                continue
            xa, ya, va = pts[a]
            xb, yb, vb = pts[b]
            if va < 0.3 or vb < 0.3:
                continue
            cv2.line(frame, (xa, ya), (xb, yb), color, line_w, cv2.LINE_AA)

        # joints
        r = max(2, int(4 * sc))
        r_small = max(2, int(3 * sc))
        for idx, (x, y, v) in enumerate(pts):
            if v < 0.35:
                continue
            # emphasize knees/hips/shoulders
            rad = r if idx in (11, 12, 23, 24, 25, 26) else r_small
            cv2.circle(frame, (x, y), rad, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, (x, y), rad, color, 1, cv2.LINE_AA)

    def _draw_angle_arcs(self, frame, landmarks, s, sc: float, demo: bool = False):
        return self._draw_angle_arcs_impl(frame, landmarks, s, sc, demo=demo)

    def _draw_angle_arcs_with_demo(self, frame, landmarks, s, sc: float, demo: bool = False):
        # legacy alias
        return self._draw_angle_arcs_impl(frame, landmarks, s, sc, demo=demo)

    def _draw_angle_arcs_impl(self, frame, landmarks, s, sc: float, demo: bool = False):
        import cv2
        import math

        h, w = frame.shape[:2]

        def lm_xy(idx: int):
            lm = landmarks[idx]
            return (_clamp01(float(lm.x)) * w, _clamp01(float(lm.y)) * h)

        # Collect knee angles for both sides, pick deepest (smallest angle = most flexion)
        knee_angles: list[tuple[float, int, int]] = []  # (angle, cx, cy)
        for side, (a, b, c) in enumerate(KNEE_JOINTS):
            try:
                ax, ay = lm_xy(a)
                bx, by = lm_xy(b)
                cx, cy = lm_xy(c)
                ang = self._angle_between(ax, ay, bx, by, cx, cy)
                knee_angles.append((ang, int(bx), int(by)))
            except Exception:
                continue
        # Also consider precomputed knee_angle from HudState if available (single value)
        # If we have it and no per-side computed, use it near first knee
        if not knee_angles and s.get("knee_angle") is not None:
            try:
                ang = float(s["knee_angle"])
                # place near center knee
                cx, cy = lm_xy(25)
                knee_angles.append((ang, int(cx), int(cy)))
            except Exception:
                pass

        if not knee_angles:
            return
        # Show only the worst/deepest knee (smallest angle) to reduce clutter
        knee_angles.sort(key=lambda x: x[0])
        best_ang, best_cx, best_cy = knee_angles[0]
        # In demo, slightly larger label
        self._arc_with_label(frame, best_cx, best_cy, best_ang, sc * (1.25 if demo else 1.0), is_knee=True)
        # Hip: hidden in demo to declutter; in non-demo show only one faint secondary if needed
        if not demo and len(knee_angles) == 2:
            # Optionally show hip only when visibly different — skip for clean HUD
            pass

    # keep old name alias for tests that might call it
    def _draw_angle_arcs_old(self, frame, landmarks, s, sc: float):
        return self._draw_angle_arcs_impl(frame, landmarks, s, sc, demo=False)

    def _angle_between(self, ax, ay, bx, by, cx, cy) -> float:
        bax, bay = ax - bx, ay - by
        bcx, bcy = cx - bx, cy - by
        dot = bax * bcx + bay * bcy
        na = math.hypot(bax, bay)
        nb = math.hypot(bcx, bcy)
        if na == 0 or nb == 0:
            return 0.0
        c = max(-1.0, min(1.0, dot / (na * nb)))
        return math.degrees(math.acos(c))

    def _arc_with_label(self, frame, cx: int, cy: int, angle: float, sc: float, is_knee: bool):
        import cv2
        r = int((18 if is_knee else 16) * sc)
        thickness = max(1, int(2 * sc))
        # arc
        cv2.ellipse(frame, (cx, cy), (r, r), 0, -60, 60, (245, 245, 245), thickness, cv2.LINE_AA)
        # label
        txt = f"{angle:.0f}\u00B0"
        fs = 0.38 * sc
        th = max(1, int(1.2 * sc))
        (tw, th2), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, fs, th)
        lx = cx + r + 4
        ly = cy - r - 2 if is_knee else cy + r + 12
        # clamp to frame
        h, w = frame.shape[:2]
        lx = max(2, min(w - tw - 2, lx))
        ly = max(th2 + 2, min(h - 4, ly))
        # bg pill
        pad = int(3 * sc)
        cv2.rectangle(frame, (lx - pad, ly - th2 - pad), (lx + tw + pad, ly + pad), (18, 18, 22), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (lx - pad, ly - th2 - pad), (lx + tw + pad, ly + pad), (90, 90, 100), 1, cv2.LINE_AA)
        cv2.putText(frame, txt, (lx, ly), cv2.FONT_HERSHEY_SIMPLEX, fs, (245, 245, 245), th, cv2.LINE_AA)

    def _draw_depth_bar(self, frame, s: dict, form_score, sc: float, demo: bool = False):
        """Vertical depth bar on left edge: 0% standing (180deg) -> 100% deep (~70deg)."""
        import cv2
        h, w = frame.shape[:2]
        # Estimate depth pct from knee_angle or form_score
        pct = None
        ka = s.get("knee_angle")
        if ka is not None:
            try:
                pct = max(0.0, min(1.0, (180.0 - float(ka)) / (180.0 - 70.0)))
            except Exception:
                pct = None
        if pct is None and form_score is not None:
            try:
                pct = max(0.0, min(1.0, float(form_score) / 100.0))
            except Exception:
                pct = None
        if pct is None:
            pct = 0.0
        # Phase tint
        phase = s.get("phase", "standing")
        # Geometry: thin bar left of rep card, full height minus top/bottom
        bar_w = int((10 if demo else 7) * sc)
        bar_h = int(140 * sc) if demo else int(110 * sc)
        x0 = int(6 * sc)
        y0 = int(120 * sc) if demo else int(116 * sc)
        # Clamp to not overlap latency strip
        max_y1 = h - int(44 * sc)
        y1 = min(y0 + bar_h, max_y1)
        bar_h = y1 - y0
        if bar_h < 10:
            return
        # Track
        cv2.rectangle(frame, (x0, y0), (x0 + bar_w, y1), THEME.depth_track, -1, cv2.LINE_AA)
        cv2.rectangle(frame, (x0, y0), (x0 + bar_w, y1), THEME.grid, 1, cv2.LINE_AA)
        # Fill from bottom
        fill_h = int(bar_h * pct)
        if fill_h > 0:
            col = THEME.form_color(form_score)
            # Phase color hint: bottom = success tint
            cv2.rectangle(frame, (x0, y1 - fill_h), (x0 + bar_w, y1), col, -1, cv2.LINE_AA)
        # Target line at ~78% (approx parallel thigh ~90deg knee ≈ depth target)
        target_pct = 0.78
        ty = y1 - int(bar_h * target_pct)
        cv2.line(frame, (x0 - int(2*sc), ty), (x0 + bar_w + int(2*sc), ty), (255, 255, 255), max(1, int(1.2*sc)), cv2.LINE_AA)
        # Small DEPTH label
        label = "DEPTH"
        fsl = 0.24 * sc
        (twl, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, fsl, 1)
        cv2.putText(frame, label, (x0 + (bar_w - twl)//2, y0 - int(4*sc)), cv2.FONT_HERSHEY_SIMPLEX, fsl, THEME.text_dim, 1, cv2.LINE_AA)

    def _draw_exercise_badge(self, frame, s: dict, sc: float):
        import cv2
        label = str(s.get("exercise", "squat")).replace("-", " ").upper()
        if s.get("exercise_status") == "EXPERIMENTAL":
            label += " · EXPERIMENTAL"
        cv2.putText(frame, label, (int(164 * sc), int(30 * sc)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.38 * sc, THEME.warning if "EXPERIMENTAL" in label else THEME.text_secondary, 1, cv2.LINE_AA)

    def _draw_plank_hold(self, frame, s: dict, sc: float, now: float, demo: bool = False):
        import cv2
        hold = s.get("hold_s")
        state = (s.get("hold_state") or "paused").upper()
        txt = f"{hold:.1f}s" if isinstance(hold, (int,float)) else "--"
        col = THEME.accent if state == "HOLDING" else THEME.warning
        x0, y0 = int(14*sc), int(18*sc)
        cv2.putText(frame, f"HOLD {txt} {state}", (x0, y0), cv2.FONT_HERSHEY_SIMPLEX, 0.42*sc, col, 1, cv2.LINE_AA)

    def _draw_rep_counter(self, frame, rep_count: int, form_score, phase: str, sc: float, now: float, demo: bool = False):
        import cv2
        h, w = frame.shape[:2]
        # position: top-left card — larger in demo for 2-3m viewing
        card_w = int(176 * sc) if demo else int(150 * sc)
        card_h = int(108 * sc) if demo else int(96 * sc)
        x0, y0 = int(12 * sc), int(12 * sc)
        # In demo with depth bar present, shift card right to avoid overlap
        if demo:
            x0 = int(24 * sc)
        # flash
        flashing = now < self._flash_until
        flash_t = max(0.0, 1 - (self._flash_until - now) / 0.45) if flashing else 1.0

        # card bg — solid for speed
        bg_col = (38, 38, 44) if flashing else THEME.bg_panel
        cv2.rectangle(frame, (x0, y0), (x0 + card_w, y0 + card_h), bg_col, -1, cv2.LINE_AA)
        # border accent
        border_col = THEME.accent_bright if flashing else THEME.accent
        cv2.rectangle(frame, (x0, y0), (x0 + card_w, y0 + card_h), border_col, max(1, int(1.5 * sc)), cv2.LINE_AA)

        # form ring (right side of card)
        cx = x0 + card_w - int(36 * sc)
        cy = y0 + int(44 * sc)
        rad = int(28 * sc)
        thick = max(2, int(4 * sc))
        # track
        cv2.circle(frame, (cx, cy), rad, (55, 55, 62), thick, cv2.LINE_AA)
        # progress arc
        score = 0 if form_score is None else max(0, min(100, float(form_score)))
        col = THEME.form_color(score)
        icon, status_label = THEME.form_status(score if form_score is not None else None)
        if score > 0:
            ang = 360 * score / 100.0
            cv2.ellipse(frame, (cx, cy), (rad, rad), -90, 0, ang, col, thick, cv2.LINE_AA)
        # score text inside ring — icon + number
        txt_s = f"{icon} {score:.0f}"
        fs = 0.46 * sc
        th = max(1, int(1.4 * sc))
        (tw, th2), _ = cv2.getTextSize(txt_s, cv2.FONT_HERSHEY_SIMPLEX, fs, th)
        cv2.putText(frame, txt_s, (cx - tw // 2, cy + th2 // 2), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), th, cv2.LINE_AA)
        # small label with status (a11y not color-only)
        lbl = f"FORM {status_label}"
        fs2 = 0.24 * sc
        (tw2, _), _ = cv2.getTextSize(lbl, cv2.FONT_HERSHEY_SIMPLEX, fs2, 1)
        cv2.putText(frame, lbl, (cx - tw2 // 2, cy + rad + int(12 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fs2, col, 1, cv2.LINE_AA)

        # rep number (large)
        # animate scale on flash
        scale_boost = 0.18 * math.sin(flash_t * math.pi) if flashing else 0.0
        fs_rep = (1.55 + scale_boost) * sc if demo else (1.35 + scale_boost) * sc
        rep_txt = str(rep_count)
        th_rep = max(2, int(2.2 * sc))
        (twr, thr), _ = cv2.getTextSize(rep_txt, cv2.FONT_HERSHEY_SIMPLEX, fs_rep, th_rep)
        rx = x0 + int(14 * sc)
        ry = y0 + int(52 * sc)
        # flash glow behind number
        if flashing:
            cv2.putText(frame, rep_txt, (rx, ry), cv2.FONT_HERSHEY_SIMPLEX, fs_rep, (255, 255, 255), th_rep + 2, cv2.LINE_AA)
        cv2.putText(frame, rep_txt, (rx, ry), cv2.FONT_HERSHEY_SIMPLEX, fs_rep, (255, 255, 255), th_rep, cv2.LINE_AA)
        # label
        lab = "REPS"
        fsl = 0.38 * sc if demo else 0.34 * sc
        cv2.putText(frame, lab, (rx, y0 + int(18 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fsl, THEME.text_secondary, 1, cv2.LINE_AA)
        # phase
        phase_txt = phase.upper()
        fsp = 0.32 * sc if demo else 0.30 * sc
        phase_col = THEME.text_secondary
        if phase == "bottom":
            phase_col = THEME.warning
        elif phase == "ascending":
            phase_col = THEME.accent
        cv2.putText(frame, phase_txt, (rx, y0 + card_h - int(10 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fsp, phase_col, 1, cv2.LINE_AA)

    def _draw_demo_countdown(self, frame, number, sc: float):
        import cv2
        h, w = frame.shape[:2]
        txt = str(number)
        fs = 4.0 * sc
        th = max(3, int(6 * sc))
        (tw, th2), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, fs, th)
        x = (w - tw) // 2
        y = (h + th2) // 2
        cv2.putText(frame, txt, (x + 4, y + 4), cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 0, 0), th + 2, cv2.LINE_AA)
        cv2.putText(frame, txt, (x, y), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), th, cv2.LINE_AA)
        sub = "GET READY"
        fs2 = 0.55 * sc
        (tw2, _), _ = cv2.getTextSize(sub, cv2.FONT_HERSHEY_SIMPLEX, fs2, 2)
        cv2.putText(frame, sub, ((w - tw2)//2, y + int(40*sc)), cv2.FONT_HERSHEY_SIMPLEX, fs2, (200, 210, 45), 2, cv2.LINE_AA)
        return frame

    def _draw_cue(self, frame, cue_text: str, cue_state: str, sc: float, now: float, demo: bool = False, form_score=None):
        import cv2
        h, w = frame.shape[:2]
        if cue_state == "idle" and not cue_text:
            return
        # bottom-center caption
        # animate in: slide up + fade (simulate with alpha via overlay)
        anim_age = now - self._cue_anim_t
        slide = max(0.0, 1.0 - min(1.0, anim_age / 0.28))
        y_off = int(10 * sc * slide)

        # choose text
        display = cue_text
        prefix = ""
        if cue_state == "pending":
            # thinking dots
            dots = "." * (int(now * 3) % 4)
            display = f"Thinking{dots}"
            prefix = ""
        elif cue_state == "streaming" and cue_text:
            display = cue_text + "▌"

        if not display:
            return

        # wrap/truncate for width
        max_w = w - int(32 * sc)
        fs = (0.68 * sc) if demo else 0.52 * sc
        th = max(1, int(1.8 * sc) if demo else int(1.6 * sc))
        # bold feel: draw twice or thicker
        # auto-shrink if too wide
        (tw, th2), _ = cv2.getTextSize(display, cv2.FONT_HERSHEY_SIMPLEX, fs, th)
        min_fs = 0.42 * sc if demo else 0.30 * sc
        while tw > max_w and fs > min_fs:
            fs -= 0.05 * sc
            (tw, th2), _ = cv2.getTextSize(display, cv2.FONT_HERSHEY_SIMPLEX, fs, th)

        source_label = ""
        if demo:
            source_label = "AI COACH" if cue_text else ""
        # pill bg
        pad_x, pad_y = (int(18 * sc), int(10 * sc)) if demo else (int(14 * sc), int(8 * sc))
        pill_w = tw + pad_x * 2
        pill_h = th2 + pad_y * 2
        x0 = (w - pill_w) // 2
        y0 = h - int(64 * sc) - pill_h + y_off if demo else h - int(56 * sc) - pill_h + y_off
        y0 = max(int(110 * sc), y0)  # don't overlap rep card
        # draw pill — solid
        cv2.rectangle(frame, (x0, y0), (x0 + pill_w, y0 + pill_h), (22, 22, 26), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (x0, y0), (x0 + pill_w, y0 + pill_h), THEME.accent if cue_state in ("streaming", "final", "pending") else (80, 80, 90), max(1, int(1.2 * sc)), cv2.LINE_AA)
        # text
        col = (255, 255, 255) if cue_state != "pending" else THEME.text_secondary
        cv2.putText(frame, display, (x0 + pad_x, y0 + pill_h - pad_y - 2), cv2.FONT_HERSHEY_SIMPLEX, fs, col, th, cv2.LINE_AA)

        lbl = source_label if (demo and source_label) else "COACH"
        fsl = 0.32 * sc if demo else 0.28 * sc
        (twl, _), _ = cv2.getTextSize(lbl, cv2.FONT_HERSHEY_SIMPLEX, fsl, 1)
        cv2.putText(frame, lbl, (x0 + (pill_w - twl) // 2, y0 - int(6 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fsl, THEME.text_dim, 1, cv2.LINE_AA)

    def _draw_latency_strip(self, frame, s, sc: float, demo: bool = False):
        import cv2
        h, w = frame.shape[:2]
        strip_h = int(32 * sc) if demo else int(28 * sc)
        y0 = h - strip_h
        # bg — solid
        cv2.rectangle(frame, (0, y0), (w, h), THEME.bg_panel, -1)
        cv2.line(frame, (0, y0), (w, y0), THEME.grid, 1, cv2.LINE_AA)

        mode = (s["mode"] or "mock").lower()
        if mode == "live":
            badge_col, badge_txt = THEME.badge_live, "LIVE"
        elif mode == "simulated":
            badge_col, badge_txt = THEME.badge_sim, "SIMULATED"
        else:
            badge_col, badge_txt = THEME.badge_mock, "MOCK"
        # badge pill left — larger in demo for visibility on video
        fs = (0.42 * sc) if demo else 0.36 * sc
        th = 1
        (tw, th2), _ = cv2.getTextSize(badge_txt, cv2.FONT_HERSHEY_SIMPLEX, fs, th)
        pad = int(6 * sc)
        bx0, by0 = int(8 * sc), y0 + (strip_h - (th2 + pad)) // 2
        bx1, by1 = bx0 + tw + pad * 2, by0 + th2 + pad
        cv2.rectangle(frame, (bx0, by0), (bx1, by1), badge_col, -1, cv2.LINE_AA)
        # text contrast: dark on light badges
        txt_col = (20, 20, 20) if mode != "simulated" else (255, 255, 255)
        cv2.putText(frame, badge_txt, (bx0 + pad, by1 - pad // 2 - 1), cv2.FONT_HERSHEY_SIMPLEX, fs, txt_col, th, cv2.LINE_AA)
        # degraded pill — small, high-contrast, <5ms (single rect + text)
        is_degraded = bool(s.get("degraded", False))
        if is_degraded:
            d_txt = "DEGRADED"
            (dtw, dth), _ = cv2.getTextSize(d_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.30 * sc, 1)
            d_pad = int(4 * sc)
            dx0 = bx1 + int(6 * sc)
            dy0 = by0
            dx1 = dx0 + dtw + d_pad * 2
            dy1 = by1
            # cap to not overflow strip
            if dx1 < w - int(72 * sc):
                cv2.rectangle(frame, (dx0, dy0), (dx1, dy1), THEME.danger, -1, cv2.LINE_AA)
                cv2.putText(frame, d_txt, (dx0 + d_pad, dy1 - d_pad // 2 - 1), cv2.FONT_HERSHEY_SIMPLEX, 0.30 * sc, (255, 255, 255), 1, cv2.LINE_AA)
                # shift metrics start past degraded pill
                bx1 = dx1


        # metrics — in demo show minimal (badge + fps only), hide dev numbers
        if demo:
            # demo: keep strip clean, only badge + degraded + fps; no TTFT/TOTAL/Tok/s clutter
            # fps tiny right already below, just sparkline minimal
            self._draw_sparkline(frame, int(w - int(72 * sc)), y0 + int(4 * sc), int(64 * sc), strip_h - int(8 * sc), self._latency_hist, THEME.accent, sc)
            fsl = 0.28 * sc
            fps_txt = f"{s['fps']:.0f} FPS"
            (twf, _), _ = cv2.getTextSize(fps_txt, cv2.FONT_HERSHEY_SIMPLEX, fsl, 1)
            cv2.putText(frame, fps_txt, (w - twf - int(8 * sc), y0 - int(6 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fsl, THEME.text_dim, 1, cv2.LINE_AA)
            return
        x = bx1 + int(14 * sc)
        fsv = 0.34 * sc
        fsl = 0.28 * sc
        metrics = [
            ("TTFT", f"{s['ttft_ms']:.0f} ms"),
            ("TOTAL", f"{s['total_ms']:.0f} ms"),
            ("TOK/S", f"{s['tok_s']:.1f}"),
        ]
        for label, val in metrics:
            (twl, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, fsl, 1)
            (twv, thv), _ = cv2.getTextSize(val, cv2.FONT_HERSHEY_SIMPLEX, fsv, 1)
            if x + twl + twv + int(18 * sc) > w - int(80 * sc):
                break
            cv2.putText(frame, label, (x, y0 + strip_h // 2 - 4), cv2.FONT_HERSHEY_SIMPLEX, fsl, THEME.text_dim, 1, cv2.LINE_AA)
            cv2.putText(frame, val, (x, y0 + strip_h - int(6 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fsv, THEME.text_primary, 1, cv2.LINE_AA)
            x += max(twl, twv) + int(18 * sc)

        # sparkline (right side)
        self._draw_sparkline(frame, int(w - int(72 * sc)), y0 + int(4 * sc), int(64 * sc), strip_h - int(8 * sc), self._latency_hist, THEME.accent, sc)

        # fps tiny right
        fps_txt = f"{s['fps']:.1f} FPS"
        (twf, _), _ = cv2.getTextSize(fps_txt, cv2.FONT_HERSHEY_SIMPLEX, fsl, 1)
        cv2.putText(frame, fps_txt, (w - twf - int(8 * sc), y0 - int(6 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fsl, THEME.text_dim, 1, cv2.LINE_AA)

    def _draw_sparkline(self, frame, x0, y0, w, h, values, color, sc):
        import cv2
        if len(values) < 2:
            return
        vals = list(values)[-20:]
        mn, mx = min(vals), max(vals)
        span = max(1.0, mx - mn)
        # grid
        cv2.rectangle(frame, (x0, y0), (x0 + w, y0 + h), THEME.grid, 1, cv2.LINE_AA)
        pts = []
        for i, v in enumerate(vals):
            x = x0 + int(i / max(1, len(vals) - 1) * (w - 2)) + 1
            y = y0 + h - 1 - int((v - mn) / span * (h - 2))
            pts.append((x, y))
        for i in range(1, len(pts)):
            cv2.line(frame, pts[i - 1], pts[i], color, max(1, int(1.2 * sc)), cv2.LINE_AA)
        # dot on last
        if pts:
            cv2.circle(frame, pts[-1], max(1, int(2 * sc)), color, -1, cv2.LINE_AA)

    def _draw_tempo_sparkline(self, frame, sc: float):
        import cv2
        if len(self._tempo_hist) < 1:
            return
        h, w = frame.shape[:2]
        # small card bottom-right above latency strip
        card_w, card_h = int(96 * sc), int(42 * sc)
        x0 = w - card_w - int(10 * sc)
        y0 = h - int(28 * sc) - card_h - int(10 * sc)
        if y0 < int(110 * sc):
            return
        cv2.rectangle(frame, (x0, y0), (x0 + card_w, y0 + card_h), THEME.bg_panel, -1, cv2.LINE_AA)
        cv2.rectangle(frame, (x0, y0), (x0 + card_w, y0 + card_h), THEME.grid, 1, cv2.LINE_AA)
        # title
        cv2.putText(frame, "TEMPO s", (x0 + int(6 * sc), y0 + int(12 * sc)), cv2.FONT_HERSHEY_SIMPLEX, 0.28 * sc, THEME.text_dim, 1, cv2.LINE_AA)
        # sparkline
        self._draw_sparkline(frame, x0 + int(6 * sc), y0 + int(16 * sc), card_w - int(12 * sc), card_h - int(20 * sc), self._tempo_hist, THEME.accent_bright, sc)
        # min/median/max
        if len(self._tempo_hist) >= 1:
            vals = sorted(self._tempo_hist)
            mn, mx = vals[0], vals[-1]
            med = vals[len(vals) // 2] if len(vals) % 2 == 1 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2
            # show last value big? no, show summary if >2 reps
            if len(vals) >= 3:
                txt = f"{mn:.1f}/{med:.1f}/{mx:.1f}"
            else:
                txt = f"{self._tempo_hist[-1]:.1f}s"
            cv2.putText(frame, txt, (x0 + int(6 * sc), y0 + card_h - int(4 * sc)), cv2.FONT_HERSHEY_SIMPLEX, 0.28 * sc, THEME.text_secondary, 1, cv2.LINE_AA)

    def _draw_top_bar(self, frame, s, sc: float):
        import cv2
        h, w = frame.shape[:2]
        # already have rep card top-left; add top-right info: time + mode details
        # subtle: show render time if >5ms warn
        txt = f"HUD {self._last_render_ms:.1f}ms"
        col = THEME.text_dim if self._last_render_ms < 5 else THEME.warning
        fs = 0.28 * sc
        (tw, _), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, fs, 1)
        cv2.putText(frame, txt, (w - tw - int(8 * sc), int(14 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fs, col, 1, cv2.LINE_AA)

    def _draw_alerts(self, frame, alerts: list[str], sc: float, demo: bool = False):
        import cv2
        h, w = frame.shape[:2]
        txt = "  \u2022  ".join(str(a)[:28] for a in alerts[:2])
        if not txt:
            return
        prefix = "LOCAL \u2022 " if demo else ""
        txt = "\u26A0 " + prefix + txt.upper()
        fs = 0.40 * sc
        th = max(1, int(1.4 * sc))
        (tw, th2), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, fs, th)
        pad_x, pad_y = int(10 * sc), int(6 * sc)
        pill_w = tw + pad_x * 2
        pill_h = th2 + pad_y * 2
        x0 = (w - pill_w) // 2
        y0 = int(14 * sc)
        card_bottom = int(12 * sc) + int(96 * sc)
        if y0 < card_bottom + int(6 * sc) and pill_w > w - 200 * sc:
            y0 = card_bottom + int(6 * sc)
        y0 = max(int(8 * sc), min(h - pill_h - int(40 * sc), y0))
        cv2.rectangle(frame, (x0, y0), (x0 + pill_w, y0 + pill_h), THEME.danger, -1, cv2.LINE_AA)
        cv2.rectangle(frame, (x0, y0), (x0 + pill_w, y0 + pill_h), (255, 255, 255), max(1, int(1.2 * sc)), cv2.LINE_AA)
        cv2.putText(frame, txt, (x0 + pad_x, y0 + pill_h - pad_y - 2), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), th, cv2.LINE_AA)

    def _draw_no_person(self, frame, sc: float):
        import cv2
        h, w = frame.shape[:2]
        msg = "step into frame"
        fs = 0.62 * sc
        th = max(1, int(1.6 * sc))
        (tw, th2), _ = cv2.getTextSize(msg, cv2.FONT_HERSHEY_SIMPLEX, fs, th)
        x0 = (w - tw) // 2
        y0 = h // 2
        # pill
        pad = int(12 * sc)
        cv2.rectangle(frame, (x0 - pad, y0 - th2 - pad), (x0 + tw + pad, y0 + pad), (26, 26, 32), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (x0 - pad, y0 - th2 - pad), (x0 + tw + pad, y0 + pad), THEME.text_dim, 1, cv2.LINE_AA)
        cv2.putText(frame, msg, (x0, y0), cv2.FONT_HERSHEY_SIMPLEX, fs, THEME.text_secondary, th, cv2.LINE_AA)
        # hint
        hint = "stand back \u2022 full body visible"
        fsh = 0.32 * sc
        (twh, _), _ = cv2.getTextSize(hint, cv2.FONT_HERSHEY_SIMPLEX, fsh, 1)
        cv2.putText(frame, hint, ((w - twh) // 2, y0 + int(20 * sc)), cv2.FONT_HERSHEY_SIMPLEX, fsh, THEME.text_dim, 1, cv2.LINE_AA)
