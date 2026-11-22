"""Synthetic per-exercise checks: good silent, bad once, noise no flicker."""
import pytest
from repcoach.exercises import select_exercise
from repcoach.exercise_monitor import ExerciseMonitor, PlankMonitor

def run_monitor(name, angle_seq, fault_seq=None):
    mon = ExerciseMonitor(select_exercise(name)) if name != "plank" else PlankMonitor(select_exercise(name))
    events=[]
    for i, ang in enumerate(angle_seq):
        ts = i*33
        base = {"elbow": ang, "body_line": 180, "torso_lean_deg": 5, "shoulder_x": 0.5, "hip_x": 0.5, "shoulder_y": 0.3, "hip_y": 0.6, "elbow_x": 0.51}
        if fault_seq and i < len(fault_seq):
            upd = fault_seq[i]
            if upd:
                base.update(upd)
        base["elbow"] = ang
        ev,_ = mon.update(base, i+1, ts)
        events.extend(ev)
    return mon, events

def curl_rep():
    return [170]*8 + [45]*12 + [170]*14

def push_rep():
    return [170]*8 + [85]*12 + [170]*14

def press_rep():
    return [180]*8 + [85]*12 + [180]*14

def make_noise(base):
    import random
    rng=random.Random(1)
    return [b + rng.uniform(-1.5,1.5) for b in base]

def test_bicep_curl_good_silent():
    mon, ev = run_monitor("bicep-curl", curl_rep())
    assert mon.counter.count == 1
    assert len(ev)==0

def test_bicep_curl_bad_fires_once_in_bottom():
    seq = curl_rep()
    faults=[{}]*len(seq)
    for idx in range(14,20):
        faults[idx]={"shoulder_x": 0.75, "hip_x": 0.5, "shoulder_y":0.3,"hip_y":0.6}
    mon, ev = run_monitor("bicep-curl", seq, faults)
    swings=[e for e in ev if e.fault_type=="torso_swing"]
    assert len(swings)==1
    assert swings[0].phase=="bottom"

def test_bicep_curl_noise_no_flicker():
    seq = make_noise(curl_rep())
    mon, ev = run_monitor("bicep-curl", seq)
    assert mon.counter.count == 1
    assert len([e for e in ev if e.fault_type=="torso_swing"])==0

def test_pushup_good_silent():
    mon, ev = run_monitor("push-up", push_rep())
    assert mon.counter.count == 1
    assert len(ev)==0

def test_pushup_hip_sag_fires_once():
    seq = push_rep()
    faults=[{}]*len(seq)
    for idx in range(14,20):
        faults[idx]={"body_line": 160}
    mon, ev = run_monitor("push-up", seq, faults)
    sags=[e for e in ev if e.fault_type in ("hip_sag","hip_pike")]
    assert len(sags)==1
    assert sags[0].phase=="bottom"

def test_pushup_noise_no_flicker():
    seq = make_noise(push_rep())
    mon, ev = run_monitor("push-up", seq)
    assert mon.counter.count==1

def test_overhead_press_good_silent():
    seq = press_rep()
    mon, ev = run_monitor("overhead-press", seq)
    assert mon.counter.count==1
    assert len(ev)==0

def test_overhead_press_lean_back_once():
    seq = press_rep()
    faults=[{}]*len(seq)
    for idx in range(14,20):
        faults[idx]={"torso_lean_deg": 25}
    mon, ev = run_monitor("overhead-press", seq, faults)
    leans=[e for e in ev if e.fault_type=="lean_back"]
    assert len(leans)==1

def test_overhead_noise_no_flicker():
    seq = make_noise(press_rep())
    mon, ev = run_monitor("overhead-press", seq)
    assert mon.counter.count==1

def test_plank_hold_timer():
    mon = PlankMonitor(select_exercise("plank"))
    events=[]
    for i in range(90):
        ev,_=mon.update({"body_line": 180}, i+1, i*33)
        events.extend(ev)
    total_after_first = mon.total_hold_s
    assert total_after_first > 2.5
    for i in range(90,120):
        ev,_=mon.update({"body_line": 160}, i+1, i*33)
        events.extend(ev)
    for i in range(120,210):
        ev,_=mon.update({"body_line": 181}, i+1, i*33)
        events.extend(ev)
    assert mon.total_hold_s > 5.0
    assert mon.longest_hold_s >= 2.8
    sags=[e for e in events if e.fault_type in ("hip_sag","hip_pike")]
    assert len(sags)>=1
    mon.reset_hold()
    assert mon.total_hold_s==0

def test_plank_good_no_false_sag():
    mon = PlankMonitor(select_exercise("plank"))
    for i in range(60):
        ev,_=mon.update({"body_line": 180}, i+1, i*33)
        assert len([e for e in ev if e.fault_type in ("hip_sag","hip_pike")])==0

def test_plank_alerts_bounded():
    mon = PlankMonitor(select_exercise("plank"))
    events=[]
    for i in range(30):
        ev,_=mon.update({"body_line": 155}, i+1, i*33)
        events.extend(ev)
    assert len([e for e in events if e.fault_type in ("hip_sag","hip_pike")])<=2
