#!/usr/bin/env python3
"""Trim a take video via ffmpeg if installed, else OpenCV. States which backend.

Usage:
  .\\.tools\\python\\python.exe scripts/make_clip.py --take 1 --start 2.0 --end 12.0 --out takes/clip_take1.mp4
  --take 1  trims takes/take_1.mp4
  --in takes/take_1.mp4 --start 2 --end 12  (explicit)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def _trim_ffmpeg(inp: Path, out: Path, start: float, end: float | None) -> bool:
    if shutil.which("ffmpeg") is None:
        return False
    cmd = ["ffmpeg", "-y", "-ss", str(start), "-i", str(inp)]
    if end is not None:
        cmd += ["-to", str(end)]
    cmd += ["-c", "copy" if False else "copy", str(out)]
    # try copy first; if that fails fall back to re-encode via opencv path
    # For accurate trim without re-encode artifacts we prefer -c copy when possible;
    # use -c:v libx264 for frame accuracy if user wants it — here we try copy then re-encode fallback.
    # Keep simple: re-encode for frame-accurate cut (fast 1080p).
    cmd_re = ["ffmpeg", "-y", "-ss", str(start), "-i", str(inp)]
    if end is not None:
        cmd_re += ["-to", str(end)]
    cmd_re += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", str(out)]
    print(f"  ffmpeg: {' '.join(cmd_re)}", flush=True)
    try:
        r = subprocess.run(cmd_re, capture_output=True, text=True, timeout=60)
        if r.returncode == 0 and out.exists():
            print(f"  backend: ffmpeg (re-encode libx264)")
            return True
        print(f"  ffmpeg failed: {r.stderr[:500]}", flush=True)
    except Exception as e:
        print(f"  ffmpeg error: {e}", flush=True)
    return False


def _trim_opencv(inp: Path, out: Path, start: float, end: float | None) -> bool:
    try:
        import cv2
    except ImportError:
        print("  opencv not available — cannot trim without ffmpeg or cv2", flush=True)
        return False
    cap = cv2.VideoCapture(str(inp))
    if not cap.isOpened():
        print(f"  cannot open {inp}", flush=True)
        return False
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1920)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur = n / fps if n and fps else 0
    print(f"  source: {w}x{h} {fps:.1f}fps {dur:.1f}s {n} frames", flush=True)
    s_frame = int(max(0, start) * fps)
    e_frame = int(end * fps) if end is not None else n
    e_frame = min(e_frame, n) if n else e_frame
    out.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out), fourcc, fps, (w, h))
    if not writer.isOpened():
        print(f"  cannot open writer {out}", flush=True)
        cap.release()
        return False
    cap.set(cv2.CAP_PROP_POS_FRAMES, s_frame)
    written = 0
    for fi in range(s_frame, e_frame):
        ok, frame = cap.read()
        if not ok or frame is None:
            break
        writer.write(frame)
        written += 1
    cap.release()
    writer.release()
    print(f"  backend: opencv (mp4v, {written} frames {written/fps:.1f}s -> {out})")
    return out.exists() and written > 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--take", help="take id (N) for takes/take_N.mp4")
    ap.add_argument("--in", dest="inp", help="input mp4 path")
    ap.add_argument("--out", help="output mp4 path (default: takes/clip_takeN.mp4 or takes/clip.mp4)")
    ap.add_argument("--start", type=float, default=0.0, help="start seconds")
    ap.add_argument("--end", type=float, default=None, help="end seconds (exclusive)")
    args = ap.parse_args()

    if args.inp:
        inp = Path(args.inp)
    elif args.take:
        inp = Path(f"takes/take_{args.take}.mp4")
    else:
        print("Need --take N or --in path", file=sys.stderr)
        return 2
    if not inp.exists():
        print(f"Input not found: {inp}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else (Path(f"takes/clip_take{args.take}.mp4") if args.take else Path("takes/clip.mp4"))

    backend = "ffmpeg" if shutil.which("ffmpeg") else "opencv"
    print(f"Trim {inp} [{args.start}s .. {args.end if args.end is not None else 'end'}] -> {out} (backend: {backend})")
    ok = False
    if shutil.which("ffmpeg"):
        ok = _trim_ffmpeg(inp, out, args.start, args.end)
        if not ok:
            print("  ffmpeg failed, trying opencv fallback...", flush=True)
            ok = _trim_opencv(inp, out, args.start, args.end)
    else:
        print("  ffmpeg not found — using opencv fallback", flush=True)
        ok = _trim_opencv(inp, out, args.start, args.end)

    if ok:
        print(f"Done: {out}")
        return 0
    print("Trim failed (see above)", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
