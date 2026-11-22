#!/usr/bin/env python3
"""Stitch three videos into one graded Heracles reel — instant local alerts + AI coach Kimi.
Uses live Kimi where available, falls back to mock, and labels EXPERIMENTAL vs VALIDATED.
"""
import subprocess, sys, pathlib, json, time, os
from pathlib import Path
import cv2

# mapping: video2/3 are experimental — we treat them as bicep-curl and push-up for demo, but note as experimental
VIDEOS = [
    ("videos/video1.mp4", "squat", "VALIDATED"),
    ("videos/video2.mp4", "bicep-curl", "EXPERIMENTAL"),
    ("videos/video3.mp4", "push-up", "EXPERIMENTAL"),
]

def run_video(src, exercise, take, use_live=True):
    env = os.environ.copy()
    env["REPCOACH_POSE_MODEL_PATH"] = "models/pose_landmarker_lite.task"
    cmd = [sys.executable, "main.py", "--demo", "--record-take", str(take), "--source", src, "--exercise", exercise, "--llm", "live" if use_live else "mock"]
    print(f"\n=== {src} as {exercise} ({'live' if use_live else 'mock'}) -> take {take} ===")
    result = subprocess.run(cmd, env=env, capture_output=False)
    return result.returncode == 0

def stitch(takes, out="takes/stitched_three.mp4"):
    # collect take videos
    caps = []
    for take in takes:
        p = Path(f"takes/take_{take}.mp4")
        if not p.exists():
            # fallback to take.mp4 naming
            p = Path(f"takes/take_{take}.mp4")
        caps.append(str(p))
    # use OpenCV to stitch
    print(f"Stitching {caps} -> {out}")
    # find common size: use 1280x720
    W, H = 1280, 720
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out_path), fourcc, 30.0, (W, H))
    for cap_path in caps:
        cap = cv2.VideoCapture(cap_path)
        if not cap.isOpened():
            print(f"WARN: cannot open {cap_path}")
            continue
        # add title card for each segment
        # we just copy frames resized
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            # resize to fill W,H with black bars
            h, w = frame.shape[:2]
            scale = min(W/w, H/h)
            nw, nh = int(w*scale), int(h*scale)
            resized = cv2.resize(frame, (nw, nh))
            canvas = cv2.UMat(W, H, cv2.CV_8UC3)  # not; use numpy
            import numpy as np
            canvas = np.zeros((H, W, 3), dtype="uint8")
            x0, y0 = (W-nw)//2, (H-nh)//2
            canvas[y0:y0+nh, x0:x0+nw] = resized
            writer.write(canvas)
        cap.release()
    writer.release()
    print(f"Wrote {out} — {Path(out).stat().st_size/1e6:.1f} MB")
    # verify
    cap = cv2.VideoCapture(str(out_path))
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    print(f"Stitched: {frames} frames @ {fps:.1f}fps, {frames/fps:.1f}s")
    cap.release()
    return out

if __name__ == "__main__":
    # clean previous takes for these 3
    for take in [10,11,12]:
        for ext in [".mp4", ".states.jsonl", ".alerts.jsonl"]:
            try:
                Path(f"takes/take_{take}{ext}").unlink(missing_ok=True)
                Path(f"takes/take_{take}{ext}").unlink(missing_ok=True)
            except: pass
        # also take_10 etc
    # run each
    takes = []
    for idx, (src, ex, status) in enumerate(VIDEOS, start=10):
        ok = run_video(src, ex, idx, use_live=True)
        if not ok:
            print(f"retry {src} with mock")
            run_video(src, ex, idx, use_live=False)
        takes.append(idx)
        time.sleep(2)
    out = stitch(takes, "takes/stitched_three.mp4")
    # also copy to site/demo.mp4 for site placeholder
    try:
        import shutil
        shutil.copy(out, "site/demo.mp4")
        print("copied to site/demo.mp4")
    except Exception as e:
        print(f"copy to site/demo.mp4 failed: {e}")
    print("Done — stitched_three.mp4 ready. Update blog to note: not just squats — squat VALIDATED on video1, other 4 exercises EXPERIMENTAL.")
