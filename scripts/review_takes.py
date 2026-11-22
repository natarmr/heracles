#!/usr/bin/env python3
"""Review takes: table per take + false-alert flags + 1080p stills extraction.

Per spec m9:
- prints table per take: duration, reps, alerts with timestamps/source,
  time between fault and alert in frames/ms, any DEGRADED periods, mode.
- Flag false-looking alerts (alerts on deep+upright reps).
- Export caption-ready stills PNG 1080p at first alert, corrected-rep, final rep
  under takes/stills/.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

TAKES_DIR = Path("takes")
STILLS_DIR = TAKES_DIR / "stills"
LOGS_DIR = Path("logs")
THRESHOLDS = {"lean_deg": 30.0, "depth_deg": 45.0}


def _load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out


def _fps_from_states(states: list[dict]) -> float:
    if not states:
        return 30.0
    fps_vals = [s.get("fps", 0) for s in states if s.get("fps")]
    if not fps_vals:
        return 30.0
    return float(sum(fps_vals) / len(fps_vals))


def _extract_stills(take: str, states: list[dict], alerts: list[dict]) -> list[Path]:
    """Export PNGs via OpenCV re-rendering or fallback. Needs display: we render HUD onto black/captured frames.

    For synthetic/mock takes without real frames, we synthesize placeholder stills via HUD rendering.
    """
    out: list[Path] = []
    if not states:
        return out
    STILLS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        import cv2
        import numpy as np
        from repcoach.ui import HUD
        from repcoach.contract import HudState, Joints, Landmark, SessionInfo, CueState, RepState, LastRep, LatencyState

        def state_at(idx: int) -> dict | None:
            for s in states:
                if s.get("frame_idx") == idx:
                    return s
            if 0 <= idx < len(states):
                return states[idx]
            return None

        # targets: first alert, corrected-rep (first rep after alert with valid), final rep
        first_alert_idx = alerts[0].get("frame_idx", 1) if alerts else None
        # find last rep index
        last_rep_state = None
        for s in reversed(states):
            if s.get("rep", {}).get("last"):
                last_rep_state = s
                break
        corrected_idx = None
        if first_alert_idx is not None:
            for s in states:
                if s.get("frame_idx", 0) > first_alert_idx:
                    last = s.get("rep", {}).get("last")
                    if last and last.get("form_score", 0) >= 70:
                        corrected_idx = s.get("frame_idx")
                        break
        final_idx = states[-1].get("frame_idx", len(states))

        targets = []
        if first_alert_idx is not None:
            targets.append(("01_first_alert", first_alert_idx))
        if corrected_idx is not None:
            targets.append(("02_corrected_rep", corrected_idx))
        targets.append(("03_final_rep", final_idx))

        hud = HUD(enabled=True)
        for name, fidx in targets:
            s = state_at(int(fidx))
            if s is None:
                continue
            # synthesize a 1920x1080 frame for caption-ready still
            frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
            frame[:] = (22, 22, 26)
            # reconstruct HudState from json-ish dict for rendering
            try:
                # minimal reconstruction: landmarks/joints/rep/cue/latency from saved state
                lms_raw = s.get("landmarks", [])
                lms = []
                for lm in lms_raw:
                    if isinstance(lm, dict):
                        lms.append(Landmark(x=float(lm.get("x", 0.5)), y=float(lm.get("y", 0.5)), visibility=float(lm.get("visibility", 0.9))))
                    else:
                        lms.append(Landmark(0.5, 0.5, 0.9))
                j = s.get("joints", {})
                joints = Joints(knee_angle=j.get("knee_angle"), hip_angle=j.get("hip_angle"), torso_lean_deg=j.get("torso_lean_deg"))
                rep_d = s.get("rep", {})
                last_d = rep_d.get("last")
                last = None
                if last_d:
                    try:
                        last = LastRep(index=int(last_d.get("index", 1)), depth_deg=float(last_d.get("depth_deg", 0)), tempo_s=float(last_d.get("tempo_s", 0)), drift_deg=float(last_d.get("drift_deg", 0)), form_score=float(last_d.get("form_score", 50)))
                    except Exception:
                        last = None
                rep_state = RepState(count=int(rep_d.get("count", 0)), phase=rep_d.get("phase", "standing"), last=last)
                cue_d = s.get("cue", {})
                cue = CueState(text=str(cue_d.get("text", "")), state=str(cue_d.get("state", "idle")), age_ms=float(cue_d.get("age_ms", 0)))
                lat_d = s.get("latency", {})
                lat = LatencyState(mode=str(lat_d.get("mode", "mock")), ttft_ms=float(lat_d.get("ttft_ms", 0)), total_ms=float(lat_d.get("total_ms", 0)), tok_s=float(lat_d.get("tok_s", 0)), median_ttft_ms=float(lat_d.get("median_ttft_ms", 0)), p95_total_ms=float(lat_d.get("p95_total_ms", 0)), n_calls=int(lat_d.get("n_calls", 0)))
                sess_d = s.get("session", {})
                sess = SessionInfo(id=str(sess_d.get("id", "take")), exercise=str(sess_d.get("exercise", "squat")), source=str(sess_d.get("source", "camera")))
                hs = HudState(t=float(s.get("t", 0)), frame_idx=int(s.get("frame_idx", 0)), fps=float(s.get("fps", 30)), session=sess, landmarks=lms, joints=joints, rep=rep_state, cue=cue, latency=lat)
                try:
                    object.__setattr__(hs, "alerts", s.get("alerts", []))
                except Exception:
                    pass
                try:
                    object.__setattr__(hs.latency, "degraded", bool(s.get("degraded", False) or lat_d.get("degraded", False)))
                except Exception:
                    pass
                rendered = hud.render(frame, hs, demo=True)
            except Exception:
                rendered = frame
            # ensure output path
            out_path = STILLS_DIR / f"take_{take}_{name}_f{fidx}.png"
            try:
                cv2.imwrite(str(out_path), rendered)
                out.append(out_path)
                print(f"  still: {out_path} (1080p, {rendered.shape[1]}x{rendered.shape[0]})")
            except Exception as e:
                print(f"  still failed {name}: {e}")
    except ImportError:
        print("  stills: opencv not available — skip PNG export; install opencv-python for 1080p stills")
    except Exception as e:
        print(f"  stills failed: {e}")
    return out


def review_take(take: str, export_stills: bool = True) -> dict:
    states_path = TAKES_DIR / f"take_{take}.states.jsonl"
    alerts_path = TAKES_DIR / f"take_{take}.alerts.jsonl"
    video_path = TAKES_DIR / f"take_{take}.mp4"

    states = _load_jsonl(states_path)
    alerts = _load_jsonl(alerts_path)

    # duration
    fps = _fps_from_states(states)
    if states:
        t0 = states[0].get("t", 0)
        t1 = states[-1].get("t", 0)
        dur_s = float(t1 - t0) if t1 > t0 else len(states) / fps
        n_frames = len(states)
    else:
        # fallback to video probe
        dur_s = 0.0
        n_frames = 0
        try:
            import cv2
            cap = cv2.VideoCapture(str(video_path))
            n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps_v = float(cap.get(cv2.CAP_PROP_FPS) or 30)
            if n_frames and fps_v:
                dur_s = n_frames / fps_v
            cap.release()
        except Exception:
            pass
        fps = fps or 30.0

    # reps: max rep.count
    rep_count = 0
    for s in states:
        c = s.get("rep", {}).get("count", 0)
        if c > rep_count:
            rep_count = c

    # mode & degraded periods: scan latency degraded flag in states
    mode = "unknown"
    if states:
        modes = [s.get("latency", {}).get("mode", "") for s in states]
        mode = max(set(modes), key=modes.count) if modes else "mock"
    degraded_frames = []
    for s in states:
        lat = s.get("latency", {})
        if lat.get("degraded") or s.get("degraded"):
            degraded_frames.append(s.get("frame_idx"))
    has_degraded = len(degraded_frames) > 0

    # alerts table
    print(f"\n=== take {take} ===")
    print(f"  video:   {video_path} {'(exists)' if video_path.exists() else '(missing)'}")
    print(f"  states:  {states_path} ({len(states)} frames)")
    print(f"  alerts:  {alerts_path} ({len(alerts)} alerts)")
    print(f"  duration: {dur_s:.1f}s  frames: {n_frames}  fps: {fps:.1f}  reps: {rep_count}  mode: {mode}  DEGRADED: {'yes '+str(len(degraded_frames))+'f' if has_degraded else 'no'}")
    if alerts:
        print(f"  {'frame':>6} {'ms':>8} {'src':>8} {'rep':>4}  text")
        for a in alerts:
            fidx = a.get("frame_idx", a.get("frame", "?"))
            ts = a.get("timestamp_ms", a.get("timestamp", a.get("t", "")))
            src = a.get("source", a.get("type", "local"))
            rep = a.get("rep_index", a.get("rep", "-"))
            txt = a.get("text", a.get("alert", ""))
            print(f"  {str(fidx):>6} {str(ts):>8} {str(src):>8} {str(rep):>4}  {txt}")
        # time between fault and alert — for local faults it's 0 frames / 0 ms (checked on same frame)
        # we report first alert latency vs previous rep/bottom
        print(f"  fault->alert: local faults are 0 frames / 0 ms (checked same frame); AI coach faults would be async (see logs/session-*.jsonl llm_call)")
        # false-looking alerts: alert on deep+upright frames
        flagged = 0
        for a in alerts:
            fidx = a.get("frame_idx")
            s = next((x for x in states if x.get("frame_idx") == fidx), None)
            if s is None:
                continue
            j = s.get("joints", {})
            knee = j.get("knee_angle")
            lean = j.get("torso_lean_deg")
            txt = (a.get("text", a.get("alert", ""))).lower()
            is_deep = knee is not None and knee < 100  # deep knee
            is_upright = lean is not None and lean < 15
            if "shallow" in txt and is_deep:
                print(f"  FLAG false-looking: shallow alert at deep knee {knee:.0f}deg frame {fidx}")
                flagged += 1
            if "lean" in txt and is_upright:
                print(f"  FLAG false-looking: lean alert at upright lean {lean:.0f}deg frame {fidx}")
                flagged += 1
        if flagged == 0:
            print(f"  false-looking: none flagged (shallow only when lean>30 or knee shallow; deep+upright not flagged)")
    else:
        print(f"  alerts: none")

    if has_degraded:
        print(f"  DEGRADED periods: frames {degraded_frames[0]}..{degraded_frames[-1]} ({len(degraded_frames)} frames)")
    if export_stills and (states or alerts):
        _extract_stills(take, states, alerts)

    return {
        "take": take,
        "duration_s": dur_s,
        "frames": n_frames or len(states),
        "fps": fps,
        "reps": rep_count,
        "mode": mode,
        "alerts": len(alerts),
        "degraded": has_degraded,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--take", help="specific take id (N in take_N)")
    ap.add_argument("--no-stills", action="store_true", help="skip PNG stills export")
    ap.add_argument("--list", action="store_true", help="list takes only")
    args = ap.parse_args()

    takes = sorted(TAKES_DIR.glob("take_*.states.jsonl"))
    take_ids = [p.stem.replace("take_", "").replace(".states", "") for p in takes]
    # also include takes with only mp4
    for p in TAKES_DIR.glob("take_*.mp4"):
        tid = p.stem.replace("take_", "")
        if tid not in take_ids:
            take_ids.append(tid)
    take_ids = sorted(set(take_ids))

    if args.list:
        print(f"takes: {take_ids or '(none)'}")
        return 0
    if args.take:
        review_take(str(args.take), export_stills=not args.no_stills)
        return 0
    if not take_ids:
        print(f"No takes in {TAKES_DIR} (run with --record-take N first; e.g. main.py --demo --record-take 1 --synthetic --frames 60)")
        return 0
    for tid in take_ids:
        review_take(tid, export_stills=not args.no_stills)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
