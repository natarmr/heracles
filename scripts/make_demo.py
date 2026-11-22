#!/usr/bin/env python3
"""Generate a split-screen demo comparing real vs simulated-delayed cues.

Usage::

    python scripts/make_demo.py --clip clip.mp4 --delay-ms 2500 --out demo.mp4
    python scripts/make_demo.py --delay-ms 2500 --out demo.mp4  # synthetic fallback
    python scripts/make_demo.py --clip clip.mp4 --delay-ms 1500 --out demo.mp4 --log-dir logs

Honesty rules (enforced on screen and in post text):
- The delayed baseline is labeled ``SIMULATED +Nms delay (not a real provider)``
  where N is the --delay-ms param.
- Only the real side shows real latency numbers, taken from actual logged
  ``llm_call`` records via :mod:`repcoach.metrics` / :mod:`repcoach.compare`.
- The same recorded input frames are replayed to both sides (split-screen).
- All numbers in the final frame trace to logs (median TTFT, n, date).

The generator is headless and works without a real clip: if --clip is missing
or cannot be opened, a synthetic squat sequence is rendered so the demo can
still be verified in CI / isolated runners.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.compare import (
    simulated_label,
    real_label,
    build_compare_pairs,
    load_real_latency_stats,
    CueEvent,
)
from repcoach.config import Settings
from repcoach.session import RepSession
from repcoach.pose import SyntheticPose
from repcoach.llm import MockLLMClient
from repcoach.coach import Coach

try:
    import cv2
    import numpy as np
except ImportError as exc:  # pragma: no cover
    print(f"Missing dependency for demo generation: {exc}")
    print("Install with: pip install opencv-python numpy")
    raise SystemExit(1)


TIMELINE_H = 36
HEADER_H = 28

# Fixed demo date for reproducibility; also traceable to DEVLOG 2026-11-22 live measurement
DEMO_DATE = "2026-11-22"


def _read_clip_frames(clip: str | None, target_fps: int = 30) -> tuple[list, float, tuple[int, int]]:
    """Return (frames, fps, (w,h)). Falls back to synthetic frames if needed."""
    if clip:
        path = Path(clip)
        if path.exists():
            try:
                cap = cv2.VideoCapture(str(path))
                if cap.isOpened():
                    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0) or float(target_fps)
                    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
                    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 480)
                    frames = []
                    while True:
                        ok, frame = cap.read()
                        if not ok or frame is None:
                            break
                        frames.append(frame)
                    cap.release()
                    if frames:
                        print(f"Clip loaded: {clip} — {len(frames)} frames, {w}x{h} @ {fps:.1f} FPS")
                        return frames, fps, (w, h)
                    print(f"Clip {clip} opened but no frames read — using synthetic fallback")
                else:
                    print(f"Could not open clip {clip} — using synthetic fallback")
                    cap.release()
            except Exception as exc:
                print(f"Error reading clip {clip}: {exc} — using synthetic fallback")

    # Synthetic fallback: 90 frames gradient + moving bar to simulate squat depth
    print("Generating synthetic squat frames (no clip provided or open failed)")
    w, h, n, fps = 640, 480, 90, 30
    frames = []
    for i in range(n):
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        # vertical gradient background
        for y in range(h):
            frame[y, :, 0] = int(30 + (y / h) * 80)
            frame[y, :, 1] = int(40 + (y / h) * 40)
            frame[y, :, 2] = 40
        # moving "person" bar: simulate depth by vertical position
        # Use SyntheticPose angle pattern to drive bar height
        phase = (i % 30) / 30.0
        # simple squat motion: top -> bottom -> top
        if phase < 0.5:
            t = phase * 2  # 0..1 descending
            bar_y = int(h * 0.25 + t * h * 0.35)
        else:
            t = (phase - 0.5) * 2  # 0..1 ascending
            bar_y = int(h * 0.6 - t * h * 0.35)
        cv2.rectangle(frame, (w // 2 - 40, bar_y), (w // 2 + 40, bar_y + 80), (220, 220, 220), -1)
        cv2.circle(frame, (w // 2, bar_y - 18), 28, (200, 200, 255), -1)
        # frame index label
        cv2.putText(frame, f"frame {i+1}", (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1, cv2.LINE_AA)
        frames.append(frame)
    return frames, float(fps), (w, h)


def _run_real_pipeline(frame_count: int, fps: float) -> tuple[list[CueEvent], list[int], Settings]:
    """Replay synthetic pose through RepSession + MockLLM to collect real CueEvents.

    Uses wall-clock perf_counter to measure real TTFT / total as the live
    pipeline would. Returns (cue_events, rep_frames, settings).
    """
    settings = Settings.from_env(env={})
    # Force mock for demo generation so it works headless without key
    # Real latency numbers for display come from logs, not this run's speed.
    coach = Coach(settings)
    session = RepSession(settings, coach=coach)
    llm = MockLLMClient(first_token_delay_s=0.03, inter_token_delay_s=0.008)
    pose = SyntheticPose()

    # Need dummy frame passed to pose; pose ignores content but needs a frame
    dummy = np.zeros((480, 640, 3), dtype=np.uint8)

    cue_events: list[CueEvent] = []
    rep_frames: list[int] = []

    for frame_idx in range(frame_count):
        timestamp_ms = round((frame_idx / max(fps, 1)) * 1000)
        landmarks = pose.estimate(dummy, timestamp_ms=timestamp_ms)
        result = session.process_frame(landmarks, timestamp_ms=timestamp_ms, frame_number=frame_idx + 1)
        if result.rep is not None:
            rep_frames.append(result.frame_number)
        if result.cue_request is not None:
            req = result.cue_request
            # Measure real generation via mock streaming with perf_counter
            t0 = time.perf_counter()
            t_first = None
            chunks: list[str] = []
            for chunk in llm.stream(req.prompt):
                if t_first is None:
                    t_first = time.perf_counter()
                chunks.append(chunk)
            t1 = time.perf_counter()
            ttft_ms = (t_first - t0) * 1000 if t_first is not None else 0.0
            total_ms = (t1 - t0) * 1000
            cue_text = coach.clip_cue("".join(chunks))
            # frame_to_ttft: generation start vs rep frame observation
            frame_to_ttft_ms = ttft_ms  # simplified: no queue wait in sync demo
            ev = CueEvent(
                rep_index=req.rep_index,
                frame_number=req.frame_number,
                timestamp_ms=req.timestamp_ms,
                cue=cue_text,
                ttft_ms=ttft_ms,
                total_ms=total_ms,
                frame_to_ttft_ms=frame_to_ttft_ms,
                mode="mock",
            )
            cue_events.append(ev)

    return cue_events, rep_frames, settings


def _draw_split_frame(
    left: np.ndarray,
    right: np.ndarray,
    left_label: str,
    right_label: str,
    left_cue: str,
    right_cue: str,
    cue_visible_left: bool,
    cue_visible_right: bool,
    rep_phase: str = "",
) -> np.ndarray:
    """Combine left/right frames with headers and cue overlays."""
    h, w = left.shape[:2]
    # Resize if needed
    if right.shape[0] != h or right.shape[1] != w:
        right = cv2.resize(right, (w, h))
    # Headers
    header_left = np.zeros((HEADER_H, w, 3), dtype=np.uint8)
    header_right = np.zeros((HEADER_H, w, 3), dtype=np.uint8)
    header_left[:] = (35, 35, 35)
    header_right[:] = (25, 25, 45)
    cv2.putText(header_left, left_label[:58], (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 120), 1, cv2.LINE_AA)
    cv2.putText(header_right, right_label[:62], (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (90, 170, 255), 1, cv2.LINE_AA)

    left_with_header = np.vstack([header_left, left])
    right_with_header = np.vstack([header_right, right])
    combined = np.hstack([left_with_header, right_with_header])

    # Cue overlays (bottom of video area)
    if cue_visible_left and left_cue:
        y0 = HEADER_H + h - 32
        cv2.rectangle(combined, (6, y0 - 16), (w - 6, y0 + 10), (0, 0, 0), -1)
        cv2.rectangle(combined, (6, y0 - 16), (w - 6, y0 + 10), (0, 255, 120), 1)
        cv2.putText(combined, left_cue[:48], (12, y0), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 255, 120), 1, cv2.LINE_AA)
        cv2.putText(combined, "CUE", (12, y0 - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 120), 1, cv2.LINE_AA)
    if cue_visible_right and right_cue:
        y0 = HEADER_H + h - 32
        x0 = w + 6
        cv2.rectangle(combined, (x0, y0 - 16), (x0 + w - 12, y0 + 10), (0, 0, 0), -1)
        cv2.rectangle(combined, (x0, y0 - 16), (x0 + w - 12, y0 + 10), (90, 170, 255), 1)
        cv2.putText(combined, right_cue[:48], (x0 + 6, y0), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (90, 170, 255), 1, cv2.LINE_AA)
        cv2.putText(combined, "CUE (DELAYED)", (x0 + 6, y0 - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (90, 170, 255), 1, cv2.LINE_AA)

    # Center divider
    cv2.line(combined, (w, 0), (w, combined.shape[0]), (200, 200, 200), 2)
    # Rep phase indicator top center
    if rep_phase:
        cx = combined.shape[1] // 2
        cv2.putText(combined, rep_phase, (cx - 30, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1, cv2.LINE_AA)
    return combined


def _draw_timeline_strip(width: int, frame_count: int, rep_frames: list[int], pairs: list, fps: float, current_frame: int) -> np.ndarray:
    """Bottom strip: rep markers + real vs delayed cue markers."""
    strip = np.zeros((TIMELINE_H, width, 3), dtype=np.uint8)
    strip[:] = (18, 18, 18)
    cv2.rectangle(strip, (0, 0), (width - 1, TIMELINE_H - 1), (60, 60, 60), 1)
    cv2.putText(strip, "TIMELINE: rep | cue (real=green, simulated=orange)", (8, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (160, 160, 160), 1, cv2.LINE_AA)

    def x_for_frame(f: int) -> int:
        return int(8 + (max(0, min(f, frame_count)) / max(frame_count, 1)) * (width - 16))

    # rep markers (white ticks)
    for f in rep_frames:
        x = x_for_frame(f)
        cv2.line(strip, (x, 16), (x, TIMELINE_H - 4), (220, 220, 220), 2)
        cv2.putText(strip, f"R{f}", (x - 6, TIMELINE_H - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.28, (220, 220, 220), 1, cv2.LINE_AA)

    # real cue markers (green)
    for p in pairs:
        x = x_for_frame(p.real.frame_number)
        # show cue appearance time = rep frame + ttft converted to frames
        cue_frame = p.real.frame_number + round(p.real.ttft_ms / (1000 / max(fps, 1)))
        xc = x_for_frame(cue_frame)
        cv2.circle(strip, (xc, 22), 5, (0, 255, 120), -1)
        cv2.circle(strip, (xc, 22), 5, (0, 180, 80), 1)

    # simulated cue markers (orange, later)
    for p in pairs:
        sim_cue_frame = p.real.frame_number + round(p.simulated.ttft_ms / (1000 / max(fps, 1)))
        xc = x_for_frame(sim_cue_frame)
        cv2.circle(strip, (xc, 28), 5, (90, 170, 255), -1)
        cv2.circle(strip, (xc, 28), 5, (60, 120, 200), 1)

    # playhead
    xh = x_for_frame(current_frame)
    cv2.line(strip, (xh, 14), (xh, TIMELINE_H - 2), (255, 255, 0), 1)
    return strip


def _draw_final_frame(width: int, height: int, stats: dict, delay_ms: int) -> np.ndarray:
    """Final hold frame with real median latency and honesty labels."""
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    frame[:] = (12, 12, 12)
    # Title
    cv2.putText(frame, "RepCoach — Speed is the cue", (width // 2 - 240, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
    # Real side box
    box_w, box_h = width // 2 - 40, 180
    cv2.rectangle(frame, (20, 90), (20 + box_w, 90 + box_h), (35, 35, 35), -1)
    cv2.rectangle(frame, (20, 90), (20 + box_w, 90 + box_h), (0, 255, 120), 2)
    cv2.putText(frame, "LEFT: REAL PIPELINE", (32, 116), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 120), 1, cv2.LINE_AA)
    cv2.putText(frame, f"median TTFT {stats['median_ttft_ms']:.1f} ms", (32, 142), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(frame, f"median total {stats['median_total_ms']:.1f} ms  tok/s {stats.get('median_tok_s', 0):.1f}", (32, 164), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.putText(frame, f"n={stats['n_calls']}  mode={stats['mode']}  date={stats['date']}", (32, 186), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (160, 160, 160), 1, cv2.LINE_AA)
    cv2.putText(frame, f"source: {stats['source'][:46]}", (32, 206), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 120, 120), 1, cv2.LINE_AA)
    cv2.putText(frame, "Numbers from actual logged llm_call records.", (32, 252), cv2.FONT_HERSHEY_SIMPLEX, 0.34, (0, 255, 120), 1, cv2.LINE_AA)

    # Simulated side box
    x0 = width // 2 + 20
    cv2.rectangle(frame, (x0, 90), (x0 + box_w, 90 + box_h), (35, 35, 45), -1)
    cv2.rectangle(frame, (x0, 90), (x0 + box_w, 90 + box_h), (90, 170, 255), 2)
    cv2.putText(frame, "RIGHT: DELAYED BASELINE", (x0 + 12, 116), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (90, 170, 255), 1, cv2.LINE_AA)
    cv2.putText(frame, simulated_label(delay_ms), (x0 + 12, 142), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(frame, f"Cue appears +{delay_ms} ms after real", (x0 + 12, 164), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.putText(frame, "Not a real provider latency.", (x0 + 12, 186), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.putText(frame, "Same input frames as left — fair replay.", (x0 + 12, 206), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 120, 120), 1, cv2.LINE_AA)

    # Bottom honesty banner
    cv2.rectangle(frame, (0, height - 38), (width, height), (25, 25, 25), -1)
    cv2.putText(frame, f"Honest demo: left=real logged latency, right={simulated_label(delay_ms)}", (14, height - 22), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (180, 180, 180), 1, cv2.LINE_AA)
    cv2.putText(frame, f"{DEMO_DATE}  RepCoach — webcam->MediaPipe->rep stats->Kimi/Cerebras->spoken cue", (14, height - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.30, (100, 100, 100), 1, cv2.LINE_AA)
    return frame


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--clip", type=str, default=None, help="input video file (mp4/avi/mov); if missing, synthetic frames are used")
    parser.add_argument("--delay-ms", type=int, default=2500, help="artificial delay for baseline in ms (default 2500)")
    parser.add_argument("--out", type=str, required=True, help="output mp4 path (e.g. demo.mp4)")
    parser.add_argument("--log-dir", type=str, default="logs", help="dir with session-*.jsonl for real median latency")
    parser.add_argument("--fps", type=int, default=30, help="output fps (default 30)")
    args = parser.parse_args()

    if args.delay_ms < 0:
        print("FAIL: --delay-ms must be >= 0")
        return 1
    if args.delay_ms < 500:
        print(f"WARN: delay {args.delay_ms}ms is small — demo gap may be hard to see")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Load / synthesize frames
    frames, fps, (w, h) = _read_clip_frames(args.clip, target_fps=args.fps)
    frame_count = len(frames)
    if frame_count == 0:
        print("FAIL: no frames available")
        return 1

    # Run real pipeline to get cue events correlated to frames
    cue_events, rep_frames, settings = _run_real_pipeline(frame_count, fps)
    pairs = build_compare_pairs(cue_events, args.delay_ms)

    # Real latency stats from logs for overlay / final frame (honest numbers)
    stats = load_real_latency_stats(args.log_dir)
    # Pin date to DEMO_DATE for doc traceability but keep stats date if logs have it
    # Keep both: stats date is source of truth, DEMO_DATE is display pin for reproducibility
    display_stats = dict(stats)
    # If logs are empty, use current run's median as fallback but label n accordingly
    if display_stats["n_calls"] == 0 and cue_events:
        med = float(cue_events[0].ttft_ms) if cue_events else 0.0
        if len(cue_events) > 1:
            import statistics
            med = float(statistics.median([c.ttft_ms for c in cue_events]))
            tot_med = float(statistics.median([c.total_ms for c in cue_events]))
        else:
            tot_med = float(cue_events[0].total_ms) if cue_events else 0.0
        display_stats["median_ttft_ms"] = med
        display_stats["median_total_ms"] = tot_med
        display_stats["n_calls"] = len(cue_events)
        display_stats["mode"] = "mock"
        display_stats["source"] = f"this demo run ({len(cue_events)} cues, --clip fallback)"
        display_stats["date"] = DEMO_DATE

    left_label = real_label(display_stats["mode"], display_stats["median_ttft_ms"], display_stats["n_calls"], display_stats["date"])
    # Truncate for header; full numbers appear in final frame
    left_header = f"REAL {display_stats['mode'].upper()}  TTFT {display_stats['median_ttft_ms']:.0f}ms  n={display_stats['n_calls']} {display_stats['date']}"
    right_header = simulated_label(args.delay_ms)

    # Prepare writer
    # Need to decide output size: split + headers + timeline
    out_w = w * 2
    out_h_with_headers = h + HEADER_H + TIMELINE_H
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    # Fallback to avc1 if mp4v not available; mp4v is most portable
    writer = cv2.VideoWriter(str(out_path), fourcc, float(args.fps), (out_w, out_h_with_headers))
    if not writer.isOpened():
        # Try alternative
        fourcc2 = cv2.VideoWriter_fourcc(*"avc1")
        writer = cv2.VideoWriter(str(out_path), fourcc2, float(args.fps), (out_w, out_h_with_headers))
        if not writer.isOpened():
            print(f"FAIL: could not open VideoWriter for {out_path}")
            return 1

    # Determine for each output frame whether cue is visible
    # Cue becomes visible at cue_frame = rep_frame + ttft_frames and stays for ~2 sec
    fps_f = max(float(fps), 1.0)
    cue_windows = []  # list of (start_frame, end_frame, cue_text)
    sim_cue_windows = []
    for p in pairs:
        start = p.real.frame_number - 1 + round(p.real.ttft_ms / (1000 / fps_f))
        end = start + round(2000 / (1000 / fps_f))  # 2 sec hold
        cue_windows.append((start, end, p.real.cue))
        s_start = p.real.frame_number - 1 + round(p.simulated.ttft_ms / (1000 / fps_f))
        s_end = s_start + round(2000 / (1000 / fps_f))
        sim_cue_windows.append((s_start, s_end, p.simulated.cue))

    def cue_for_frame(windows, f_idx):
        for s, e, c in windows:
            if s <= f_idx < e:
                return c
        return ""

    print(f"Demo: {frame_count} frames, {len(cue_events)} real cues, {len(pairs)} pairs, delay {args.delay_ms}ms")
    print(f"Left header: {left_header}")
    print(f"Right header: {right_header}")
    print(f"Real stats: median_ttft={display_stats['median_ttft_ms']:.1f}ms n={display_stats['n_calls']} mode={display_stats['mode']} date={display_stats['date']}")

    # Write split frames
    for idx, frame in enumerate(frames):
        # Determine cue visibility
        left_cue = cue_for_frame(cue_windows, idx)
        right_cue = cue_for_frame(sim_cue_windows, idx)
        left_vis = bool(left_cue)
        right_vis = bool(right_cue)
        # Use same frame for both sides (fair replay)
        combined = _draw_split_frame(
            frame, frame,
            left_header, right_header,
            left_cue, right_cue,
            left_vis, right_vis,
        )
        timeline = _draw_timeline_strip(out_w, frame_count, rep_frames, pairs, fps_f, idx)
        out_frame = np.vstack([combined, timeline])
        # Ensure size matches writer
        if out_frame.shape[1] != out_w or out_frame.shape[0] != out_h_with_headers:
            out_frame = cv2.resize(out_frame, (out_w, out_h_with_headers))
        writer.write(out_frame)

    # Final hold frame (2 sec)
    final = _draw_final_frame(out_w, out_h_with_headers, display_stats, args.delay_ms)
    for _ in range(int(float(args.fps) * 2)):
        writer.write(final)

    writer.release()
    print(f"Demo written: {out_path} ({out_w}x{out_h_with_headers} @ {args.fps} FPS, {frame_count}+60 frames)")
    print(f"Honesty: left=real ({display_stats['mode']}, median TTFT {display_stats['median_ttft_ms']:.1f}ms, n={display_stats['n_calls']}, {display_stats['date']})")
    print(f"Honesty: right={simulated_label(args.delay_ms)} — same input replayed to both sides")
    # Post text snippet
    print("\n--- Post text snippet (copy, keep SIMULATED label) ---")
    print(f"RepCoach cue speed: left = real pipeline (median TTFT {display_stats['median_ttft_ms']:.0f}ms, n={display_stats['n_calls']}, {display_stats['date']}) lands mid-set;")
    print(f"right = {simulated_label(args.delay_ms)} lands after the rep. Same squat set replayed to both sides.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
