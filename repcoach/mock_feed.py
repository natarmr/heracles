"""Mock HudState feed for demo and UI development.

Emits realistic ``HudState`` streams for a full squat set without needing a
camera, MediaPipe or an LLM key. Every number is deterministic (seeded) and
follows the contract in :mod:`repcoach.contract` — import on both Windows and Pi.

Usage:
    from repcoach.mock_feed import MockFeed, LatestState
    feed = MockFeed(reps=5, fps=30)
    for state in feed:
        display(state)

    # thread-safe latest holder
    holder = LatestState()
    holder.set(state)
    current = holder.get()
"""

from __future__ import annotations

import json
import math
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Iterator, List, Optional

from .contract import (
    CueState,
    HudState,
    Joints,
    Landmark,
    LastRep,
    LatencyState,
    RepState,
    SessionInfo,
)

# ---------------------------------------------------------------------------
# Thread-safe latest-state holder
# ---------------------------------------------------------------------------

class LatestState:
    """Thread-safe single-slot holder for the latest HudState.

    The frame loop writes; the UI/server reads without blocking.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state: Optional[HudState] = None

    def set(self, state: HudState) -> None:
        with self._lock:
            self._state = state

    def get(self) -> Optional[HudState]:
        with self._lock:
            return self._state

    def get_or_default(self, default: HudState) -> HudState:
        with self._lock:
            return self._state if self._state is not None else default


# global holder for main.py/runner wiring
latest_state = LatestState()

# ---------------------------------------------------------------------------
# Angle helpers
# ---------------------------------------------------------------------------

def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t

def _squat_knee_angles(frames_per_rep: int = 60) -> List[float]:
    """Deterministic knee angle sequence for one rep (~2 s at 30 fps)."""
    # phases: standing 10, descend 15, bottom 5, ascend 15, stand 15 = 60
    standing = [175.0] * 10
    descend = [_lerp(175, 88, i / 14) for i in range(15)]
    bottom = [88.0] * 5
    ascend = [_lerp(88, 175, i / 14) for i in range(15)]
    stand = [175.0] * 15
    seq = standing + descend + bottom + ascend + stand
    # trim/pad to exact length
    if len(seq) > frames_per_rep:
        return seq[:frames_per_rep]
    return seq + [175.0] * (frames_per_rep - len(seq))

def _hip_angles_from_knee(knee: float) -> float:
    # hip flexes less: standing ~175, bottom ~70-80
    # map 175->175, 88->75
    return _lerp(175, 78, (175 - knee) / (175 - 88))

def _torso_lean(knee: float) -> float:
    # slight forward lean at bottom
    return _lerp(2.0, 18.0, (175 - knee) / (175 - 88))

def _form_score(depth: float, drift: float | None) -> float:
    # heuristic: depth 80-90 = 95, 60-80 = 75, <50 = 45, drift penalizes
    base = 95 if depth >= 80 else 75 if depth >= 60 else 55 if depth >= 45 else 35
    if drift is not None:
        base -= min(15, abs(drift) * 0.5)
    return max(0, min(100, base))

# ---------------------------------------------------------------------------
# Landmarks - dummy but valid (33 entries in [0,1])
# ---------------------------------------------------------------------------

def _dummy_landmarks(knee_angle: float) -> List[Landmark]:
    """33 landmarks with leg positions loosely correlated to knee angle."""
    lms = [Landmark(0.5, 0.5, 0.9) for _ in range(33)]
    # encode knee angle as vertical offset for visual variety
    t = (175 - knee_angle) / 87  # 0..1
    # hips slightly lower when squatting
    hip_y = 0.45 + t * 0.15
    knee_y = 0.60 + t * 0.05
    ankle_y = 0.85
    # left side
    lms[23] = Landmark(0.45, hip_y, 0.9)
    lms[25] = Landmark(0.45, knee_y, 0.9)
    lms[27] = Landmark(0.45, ankle_y, 0.9)
    lms[11] = Landmark(0.45, 0.30 + t * 0.05, 0.9)
    # right side
    lms[24] = Landmark(0.55, hip_y, 0.9)
    lms[26] = Landmark(0.55, knee_y, 0.9)
    lms[28] = Landmark(0.55, ankle_y, 0.9)
    lms[12] = Landmark(0.55, 0.30 + t * 0.05, 0.9)
    return lms

# ---------------------------------------------------------------------------
# MockFeed
# ---------------------------------------------------------------------------

MOCK_CUES = [
    "Knees out, chest tall.",
    "Go deeper, control descent.",
    "Drive through heels, stand tall.",
    "Knees track over toes.",
    "Brace core, lower with control.",
]

class MockFeed:
    """Iterable that yields HudState for a full squat set.

    Args:
        reps: number of reps to simulate.
        fps: nominal frames per second.
        session_id: opaque session id.
        exercise: exercise name.
        source: HudState source field (mock).
        bad_rep_indices: reps that are intentionally shallow (1-based).
        cue_per_bad_rep: emit cue only for bad reps? if False, cue per rep.
        start_t: initial wall time in seconds.
    """

    def __init__(
        self,
        reps: int = 5,
        fps: int = 30,
        session_id: str = "mock-session",
        exercise: str = "squat",
        source: str = "mock",
        bad_rep_indices: Optional[List[int]] = None,
        cue_per_bad_rep: bool = False,
        start_t: float = 0.0,
    ) -> None:
        self.reps = reps
        self.fps = fps
        self.session_id = session_id
        self.exercise = exercise
        self.source = source
        self.bad_rep_indices = set(bad_rep_indices or [2, 4])  # default: 2 shallow reps
        self.cue_per_bad_rep = cue_per_bad_rep
        self.start_t = start_t

    def __iter__(self) -> Iterator[HudState]:
        yield from self.stream()

    def stream(self) -> Iterator[HudState]:
        frame_idx = 0
        t = self.start_t
        dt = 1.0 / self.fps if self.fps else 0.033
        rep_count = 0
        last_rep: Optional[LastRep] = None
        n_calls = 0
        median_ttft = 32.0
        p95_total = 110.0

        # per-frame cue state machine
        cue_text = ""
        cue_state = "idle"
        cue_age_ms = 0.0
        cue_hold_frames = 0  # how long final cue stays visible
        pending_cue_idx = 0

        for rep_idx in range(1, self.reps + 1):
            is_bad = rep_idx in self.bad_rep_indices
            angles_seq = _squat_knee_angles(60)
            if is_bad:
                # shallow: bottom 115 deg instead of 88
                angles_seq = [_lerp(175, 115, (175 - a)/87) if a < 130 else a for a in angles_seq]
            for knee in angles_seq:
                hip = _hip_angles_from_knee(knee)
                joints = Joints(knee_angle=round(knee,1), hip_angle=round(hip,1), torso_lean_deg=round(_torso_lean(knee),1))
                landmarks = _dummy_landmarks(knee)

                # phase detection from knee angle
                if knee >= 160:
                    phase = "standing"
                elif knee > 120:
                    # descending if early in seq, ascending if late
                    # use frame position within rep
                    pos = angles_seq.index(knee) if knee in angles_seq else 0
                    # simpler: threshold by knee direction approximated via seq index
                    phase = "descending" if frame_idx % 60 < 30 else "ascending"
                elif knee <= 95:
                    phase = "bottom"
                else:
                    phase = "descending" if frame_idx % 60 < 30 else "ascending"

                # handle cue hold decay
                if cue_hold_frames > 0:
                    cue_hold_frames -= 1
                    cue_age_ms += dt * 1000
                    if cue_hold_frames == 0:
                        cue_text = ""
                        cue_state = "idle"
                        cue_age_ms = 0.0

                hud = HudState(
                    t=round(t, 3),
                    frame_idx=frame_idx,
                    fps=float(self.fps),
                    session=SessionInfo(id=self.session_id, exercise=self.exercise, source=self.source),
                    landmarks=landmarks,
                    joints=joints,
                    rep=RepState(count=rep_count, phase=phase, last=last_rep),
                    cue=CueState(text=cue_text, state=cue_state, age_ms=round(cue_age_ms,1)),
                    latency=LatencyState(
                        mode="mock", ttft_ms=32.0, total_ms=88.0, tok_s=110.0,
                        median_ttft_ms=median_ttft, p95_total_ms=p95_total, n_calls=n_calls
                    ),
                )
                yield hud
                frame_idx += 1
                t += dt

            # rep completed at end of sequence
            rep_count += 1
            depth = 87 if not is_bad else 60  # degrees
            tempo = 60 / self.fps
            # drift vs previous depth median
            drift = None if rep_idx == 1 else (depth - 87 if is_bad else 0.0)
            score = _form_score(depth, drift)
            last_rep = LastRep(index=rep_idx, depth_deg=float(depth), tempo_s=round(tempo,2), drift_deg=float(drift or 0.0), form_score=float(score))

            should_cue = (not self.cue_per_bad_rep) or is_bad
            # if cue_per_bad_rep and rep is good, skip cue (sometimes praise)
            if should_cue:
                n_calls += 1
                cue_text = MOCK_CUES[(rep_idx - 1) % len(MOCK_CUES)]
                # clip to 10 words already satisfied
                cue_state = "final"
                cue_age_ms = 0.0
                cue_hold_frames = int(self.fps * 1.2)  # visible ~1.2s
            else:
                # occasional praise on good rep: 30% chance
                if rep_idx % 3 == 0:
                    cue_text = "Nice depth, keep it up."
                    cue_state = "final"
                    cue_age_ms = 0.0
                    cue_hold_frames = int(self.fps * 0.8)
                    n_calls += 1
                else:
                    cue_text = ""
                    cue_state = "idle"
                    cue_age_ms = 0.0

            # emit one extra frame showing the completed rep state before next rep
            joints = Joints(knee_angle=175.0, hip_angle=175.0, torso_lean_deg=2.0)
            hud = HudState(
                t=round(t,3), frame_idx=frame_idx, fps=float(self.fps),
                session=SessionInfo(id=self.session_id, exercise=self.exercise, source=self.source),
                landmarks=_dummy_landmarks(175.0),
                joints=joints,
                rep=RepState(count=rep_count, phase="standing", last=last_rep),
                cue=CueState(text=cue_text, state=cue_state, age_ms=round(cue_age_ms,1)),
                latency=LatencyState(mode="mock", ttft_ms=32.0, total_ms=88.0, tok_s=110.0, median_ttft_ms=median_ttft, p95_total_ms=p95_total, n_calls=n_calls),
            )
            yield hud
            frame_idx += 1
            t += dt

        # tail: hold last state for a few frames
        for _ in range(self.fps):
            hud = HudState(
                t=round(t,3), frame_idx=frame_idx, fps=float(self.fps),
                session=SessionInfo(id=self.session_id, exercise=self.exercise, source=self.source),
                landmarks=_dummy_landmarks(175.0),
                joints=Joints(knee_angle=175.0, hip_angle=175.0, torso_lean_deg=2.0),
                rep=RepState(count=rep_count, phase="standing", last=last_rep),
                cue=CueState(text="", state="idle", age_ms=0.0),
                latency=LatencyState(mode="mock", ttft_ms=32.0, total_ms=88.0, tok_s=110.0, median_ttft_ms=median_ttft, p95_total_ms=p95_total, n_calls=n_calls),
            )
            yield hud
            frame_idx += 1
            t += dt

    def write_jsonl(self, path: str | Path) -> Path:
        """Write the full stream to a JSONL file (each line is HudState as dict)."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as f:
            for state in self.stream():
                d = asdict(state)
                # Landmarks are dicts already
                f.write(json.dumps(d, sort_keys=True) + "\n")
        return p

def stream_mock_states(reps: int = 5, fps: int = 30) -> Iterator[HudState]:
    """Convenience generator."""
    yield from MockFeed(reps=reps, fps=fps).stream()
