#!/usr/bin/env python3
"""HUD demo on mock feed — no camera or API key required.

Generates synthetic HudState sequence and renders HUD to frames.
Can export MP4 or PNG sequence for review and measures per-frame cost.

Usage:
  python scripts/ui_demo.py --frames 300 --display        # live preview
  python scripts/ui_demo.py --mp4 demo.mp4 --frames 300  # export video
  python scripts/ui_demo.py --png-dir out --frames 60    # export images
  python scripts/ui_demo.py --bench --frames 300         # just measure
"""

from __future__ import annotations

import argparse
import math
import random
import time
from pathlib import Path
from dataclasses import dataclass

import cv2
import numpy as np


def build_mock_hud_states(n_frames: int, fps: int = 30):
    """Yield HudState-like objects without importing contract (keeps demo portable)."""
    from repcoach.contract import HudState, SessionInfo, Joints, RepState, LastRep, CueState, LatencyState, Landmark

    random.seed(42)
    cues = ["Drive knees out", "Chest up", "Depth looks great", "Control the descent", "Nice tempo keep going"]
    phases = ["standing", "descending", "bottom", "ascending"]
    rep_count = 0
    tempo_hist = []
    cue_text = ""
    cue_state = "idle"
    cue_age = 0
    pending_until = -1
    streaming_until = -1
    final_until = -1

    for i in range(n_frames):
        t = i / fps
        # rep every ~90 frames (~3s)
        if i > 0 and i % 90 == 0 and i < n_frames - 10:
            rep_count += 1
            tempo = random.uniform(2.1, 3.4)
            tempo_hist.append(tempo)
            depth = random.uniform(82, 96)
            form = random.uniform(68, 96)
            last = LastRep(index=rep_count, depth_deg=depth, tempo_s=tempo, drift_deg=random.uniform(0, 6), form_score=form)
            # trigger cue cycle
            pending_until = i + 6
            streaming_until = pending_until + 8
            final_until = streaming_until + 45
            cue_text = random.choice(cues)
            cue_state = "pending"
        # cue state machine
        if i == pending_until:
            cue_state = "streaming"
        elif i == pending_until + 3 and cue_state == "streaming":
            # partial streaming text
            cue_state = "streaming"
        elif i == streaming_until:
            cue_state = "final"
        elif i == final_until:
            cue_state = "idle"
            cue_text = ""
        # partial streaming display
        display_cue = cue_text
        if cue_state == "streaming" and cue_text:
            # reveal progressively
            prog = min(len(cue_text), max(1, (i - pending_until) * 2))
            display_cue = cue_text[:prog]

        phase = phases[(i // 12) % 4] if rep_count >= 0 else "standing"
        # joints vary with phase
        if phase == "standing":
            knee = 170 + random.uniform(-4, 4)
            hip = 172 + random.uniform(-4, 4)
        elif phase == "descending":
            knee = 130 + random.uniform(-15, 15)
            hip = 110 + random.uniform(-12, 12)
        elif phase == "bottom":
            knee = 88 + random.uniform(-10, 10)
            hip = 78 + random.uniform(-10, 10)
        else:
            knee = 135 + random.uniform(-15, 15)
            hip = 125 + random.uniform(-12, 12)

        # landmarks: simulate a person centered, swaying slightly
        landmarks = []
        # if we want "no person" gaps for fail-soft demo: frames 10-25 no person
        no_person = 10 <= i < 26 or (n_frames > 200 and 150 <= i < 165)
        if no_person:
            landmarks = []
        else:
            cx, cy = 0.50 + 0.02 * math.sin(t * 0.8), 0.50 + 0.02 * math.cos(t * 0.6)
            # generate 33 landmarks roughly human shaped scaled
            for j in range(33):
                # spread
                x = cx + (random.uniform(-0.08, 0.08) if j > 10 else random.uniform(-0.04, 0.04))
                y = cy + (j / 33 * 0.5 - 0.25) + random.uniform(-0.02, 0.02)
                x = max(0.05, min(0.95, x))
                y = max(0.05, min(0.95, y))
                landmarks.append(Landmark(x=float(x), y=float(y), visibility=0.95))
            # force key joints to plausible positions for arc demo
            # hips at ~0.5,0.55 knees 0.5,0.70 ankles 0.5,0.90
            def set_lm(idx, x, y):
                landmarks[idx] = Landmark(x=float(max(0.01, min(0.99, x))), y=float(max(0.01, min(0.99, y))), visibility=0.98)
            set_lm(11, 0.44, 0.38); set_lm(12, 0.56, 0.38)
            set_lm(23, 0.45, 0.55); set_lm(24, 0.55, 0.55)
            set_lm(25, 0.45, 0.72); set_lm(26, 0.55, 0.72)
            set_lm(27, 0.44, 0.90); set_lm(28, 0.56, 0.90)

        joints = Joints(knee_angle=float(max(60, min(180, knee))), hip_angle=float(max(60, min(180, hip))), torso_lean_deg=float(random.uniform(0, 8)))

        # form score
        if rep_count > 0 and tempo_hist:
            form_score = 88 + random.uniform(-12, 8)
            last = LastRep(index=rep_count, depth_deg=85, tempo_s=tempo_hist[-1], drift_deg=2.0, form_score=float(max(0, min(100, form_score))))
        else:
            # before first rep, no last
            last = None

        rep_state = RepState(count=rep_count, phase=phase, last=last)

        # latency varying
        ttft = 28 + 12 * math.sin(i * 0.07) + random.uniform(-6, 6)
        total = ttft + 55 + random.uniform(-8, 8)
        tok_s = 110 + 20 * math.sin(i * 0.05) + random.uniform(-10, 10)
        lat = LatencyState(mode="mock", ttft_ms=float(max(8, ttft)), total_ms=float(max(20, total)), tok_s=float(max(30, tok_s)), median_ttft_ms=30.5, p95_total_ms=138.0, n_calls=rep_count)

        cue = CueState(text=display_cue, state=cue_state, age_ms=float((i - (pending_until - 6)) * (1000 / fps)) if cue_state != "idle" else 0.0)

        hs = HudState(
            t=float(t),
            frame_idx=i,
            fps=float(fps),
            session=SessionInfo(id="demo", exercise="squat", source="mock"),
            landmarks=landmarks,
            joints=joints,
            rep=rep_state,
            cue=cue,
            latency=lat,
        )
        yield hs


def make_background(h: int, w: int, frame_idx: int) -> np.ndarray:
    """Dark gradient background with subtle vignette."""
    # vertical gradient
    bg = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        t = y / max(1, h)
        # dark to slightly lighter
        v = int(14 + 18 * t)
        bg[y, :] = (v + 4, v, v + 8)
    # subtle moving highlight
    cx = int(w * 0.5 + math.sin(frame_idx * 0.02) * w * 0.08)
    cy = int(h * 0.45)
    cv2.circle(bg, (cx, cy), int(w * 0.35), (22, 22, 30), -1)
    # blend circle softly by adding overlay
    overlay = bg.copy()
    cv2.circle(overlay, (cx, cy), int(w * 0.35), (28, 28, 38), -1)
    cv2.addWeighted(overlay, 0.35, bg, 0.65, 0, bg)
    return bg


def main():
    ap = argparse.ArgumentParser(description="HUD demo on mock feed")
    ap.add_argument("--frames", type=int, default=300, help="frames to generate (default 300 ~10s @30fps)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--mp4", type=str, default=None, help="export MP4 path")
    ap.add_argument("--png-dir", type=str, default=None, help="export PNG sequence to dir")
    ap.add_argument("--display", action="store_true", help="show live preview window")
    ap.add_argument("--bench", action="store_true", help="only benchmark, no export")
    args = ap.parse_args()

    from repcoach.ui import HUD

    hud = HUD(enabled=True)
    w, h = args.width, args.height

    # prepare writers
    writer = None
    if args.mp4:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(args.mp4, fourcc, args.fps, (w, h))
        if not writer.isOpened():
            print(f"FAIL: cannot open VideoWriter for {args.mp4}")
            return 1

    png_dir = Path(args.png_dir) if args.png_dir else None
    if png_dir:
        png_dir.mkdir(parents=True, exist_ok=True)

    render_times = []
    n = args.frames

    print(f"HUD demo: {n} frames {w}x{h} @ {args.fps}fps  (SIMULATED)")

    for hs in build_mock_hud_states(n, fps=args.fps):
        frame = make_background(h, w, hs.frame_idx)
        t0 = time.perf_counter()
        out = hud.render(frame, hs)
        dt = (time.perf_counter() - t0) * 1000
        render_times.append(dt)

        if writer:
            writer.write(out)
        if png_dir and (hs.frame_idx % max(1, n // 30) == 0 or hs.frame_idx < 3):
            p = png_dir / f"frame_{hs.frame_idx:04d}.png"
            cv2.imwrite(str(p), out)

        if args.display:
            cv2.imshow("RepCoach HUD demo (q to quit)", out)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        # For bench mode we still iterate

    if writer:
        writer.release()
        print(f"Wrote MP4: {args.mp4}")

    if png_dir:
        print(f"Wrote PNGs to: {png_dir}")

    if render_times:
        import statistics
        avg = sum(render_times) / len(render_times)
        mx = max(render_times)
        mn = min(render_times)
        med = statistics.median(render_times)
        p95 = sorted(render_times)[int(len(render_times) * 0.95)]
        print(f"HUD render: avg {avg:.2f} ms  median {med:.2f} ms  p95 {p95:.2f} ms  min {mn:.2f} ms  max {mx:.2f} ms  (SIMULATED)")
        if mx > 5:
            print(f"WARN: max {mx:.2f} ms exceeds 5 ms budget")
        else:
            print("PASS: HUD under 5 ms budget")
        # throughput hint
        print(f"HUD overhead ~ {avg:.2f} ms/frame on top of pipeline")

    if args.display:
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
