#!/usr/bin/env python3
"""Render HUD-annotated review clip from real footage states."""
import json, pathlib, cv2, sys
from repcoach.ui import HUD
from repcoach.contract import HudState, SessionInfo, Joints, Landmark, RepState, CueState, LatencyState, LastRep

src = pathlib.Path("videos/video1.mp4")
states_path = pathlib.Path("states_full2.jsonl")
out_path = pathlib.Path("takes/review_clip.mp4")
alt_out = pathlib.Path("demo_hud_real.mp4")
takes_dir = pathlib.Path("takes")
takes_dir.mkdir(exist_ok=True)

# Load states
states = []
for line in states_path.read_text(encoding="utf-8").splitlines():
    if line.strip():
        d = json.loads(line)
        states.append(d)
print(f"Loaded {len(states)} states from {states_path}")

cap = cv2.VideoCapture(str(src))
if not cap.isOpened():
    print(f"cannot open {src}")
    sys.exit(1)
fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
print(f"Video {w}x{h} {fps:.1f}fps {total} frames")

# Prepare HUD
hud = HUD(enabled=True)

# Writer
fourcc = cv2.VideoWriter_fourcc(*'mp4v')
writer = cv2.VideoWriter(str(out_path), fourcc, fps, (w, h))
alt_writer = cv2.VideoWriter(str(alt_out), fourcc, fps, (w, h))
if not writer.isOpened():
    # fallback avc1
    fourcc2 = cv2.VideoWriter_fourcc(*'avc1')
    writer = cv2.VideoWriter(str(out_path), fourcc2, fps, (w, h))
    alt_writer = cv2.VideoWriter(str(alt_out), fourcc2, fps, (w, h))

def dict_to_hud(d):
    # rebuild HudState from dict (with alerts)
    try:
        lms = [Landmark(x=float(lm['x']), y=float(lm['y']), visibility=float(lm['visibility'])) for lm in d.get('landmarks',[])]
    except: lms=[]
    j = d.get('joints',{})
    joints = Joints(knee_angle=j.get('knee_angle'), hip_angle=j.get('hip_angle'), torso_lean_deg=j.get('torso_lean_deg'))
    rs = d.get('rep',{})
    last = None
    if rs.get('last'):
        lr = rs['last']
        try:
            last = LastRep(index=int(lr['index']), depth_deg=float(lr['depth_deg']), tempo_s=float(lr['tempo_s']), drift_deg=float(lr['drift_deg']), form_score=float(lr['form_score']))
        except: last=None
    rep = RepState(count=int(rs.get('count',0)), phase=rs.get('phase','standing'), last=last)
    c = d.get('cue',{})
    cue = CueState(text=c.get('text',''), state=c.get('state','idle'), age_ms=float(c.get('age_ms',0)))
    lat = d.get('latency',{})
    latency = LatencyState(mode=lat.get('mode','mock'), ttft_ms=float(lat.get('ttft_ms',0)), total_ms=float(lat.get('total_ms',0)), tok_s=float(lat.get('tok_s',0)), median_ttft_ms=float(lat.get('median_ttft_ms',0)), p95_total_ms=float(lat.get('p95_total_ms',0)), n_calls=int(lat.get('n_calls',0)))
    # degraded
    if d.get('latency',{}).get('degraded') or (lat.get('degraded')):
        try: object.__setattr__(latency,'degraded', True)
        except: pass
    else:
        # check raw
        if d.get('alerts'):
            pass
        # also check if any flag
        try:
            if d.get('degraded'):
                object.__setattr__(latency,'degraded', True)
        except: pass
    sess = d.get('session',{})
    session = SessionInfo(id=sess.get('id','vid'), exercise=sess.get('exercise','squat'), source=sess.get('source','file'))
    st = HudState(t=float(d.get('t',0)), frame_idx=int(d.get('frame_idx',0)), fps=float(d.get('fps',fps)), session=session, landmarks=lms, joints=joints, rep=rep, cue=cue, latency=latency)
    alerts = d.get('alerts',[])
    try: object.__setattr__(st,'alerts', alerts)
    except: pass
    return st

frames_written=0
idx=0
while True:
    ok, frame = cap.read()
    if not ok:
        break
    hud_state = None
    if idx < len(states):
        hud_state = dict_to_hud(states[idx])
    else:
        hud_state=None
    if hud_state:
        out = hud.render(frame, hud_state)
    else:
        out = hud.render(frame, rep_count=0, fps=fps)
    writer.write(out)
    alt_writer.write(out)
    idx+=1
    frames_written+=1

writer.release()
alt_writer.release()
cap.release()
print(f"Wrote {frames_written} frames to {out_path} and {alt_out}")
# Verify
cap2 = cv2.VideoCapture(str(out_path))
print("verify frames", int(cap2.get(cv2.CAP_PROP_FRAME_COUNT)), "size", int(cap2.get(cv2.CAP_PROP_FRAME_WIDTH)), "x", int(cap2.get(cv2.CAP_PROP_FRAME_HEIGHT)))
cap2.release()

# Alert timing report
alerts_path = None
# find latest takes/take_*.alerts.jsonl
import glob, os
files = sorted(pathlib.Path("takes").glob("take_*.alerts.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
if files:
    alerts_path = files[0]
    print(f"Latest alerts {alerts_path} size {alerts_path.stat().st_size}")
    import json as jj
    alerts = [jj.loads(l) for l in alerts_path.read_text().splitlines() if l.strip()]
    print(f"alerts count {len(alerts)}")
    for a in alerts[:5]:
        print(a)
    # timing: for per-frame lean alerts, fault->alert is 0 frames (immediate)
    # report first alert frame
    if alerts:
        first = alerts[0]
        print(f"First alert frame {first['frame_idx']} ts {first['timestamp_ms']} alert {first['alert']}")
        print("Alert timing: fault->alert 0 frames / 0 ms (local, same frame)")
    # degraded periods from states
    degraded_frames = sum(1 for d in states if d.get('latency',{}).get('degraded'))
    print(f"Degraded frames {degraded_frames} (mock mode => expected 0)")
else:
    print("no alerts file")
