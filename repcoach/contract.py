"""Data contract for RepCoach HUD.

Defines the immutable shape pushed from the loop (runner) to the UI
and API. All types are stdlib dataclasses — no cv2, numpy or other
platform-specific deps so the module imports on both Windows and Pi.

Validation is eager (``__post_init__`` raises :class:`ValueError` on
constraint violation) and deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


# ---------------------------------------------------------------------------
# Allowed value sets
# ---------------------------------------------------------------------------
ALLOWED_SOURCES = ("camera", "file", "mock")
ALLOWED_PHASES = ("standing", "descending", "bottom", "ascending", "hold", "paused")
ALLOWED_CUE_STATES = ("idle", "pending", "streaming", "final")
ALLOWED_LATENCY_MODES = ("live", "mock", "simulated")


# ---------------------------------------------------------------------------
# Leaf types
# ---------------------------------------------------------------------------

@dataclass
class Landmark:
    """Single pose landmark, normalized to [0, 1].

    Attributes:
        x: Normalized x coordinate in [0, 1].
        y: Normalized y coordinate in [0, 1].
        visibility: Confidence / visibility score in [0, 1].
    """

    x: float
    y: float
    visibility: float

    def __post_init__(self) -> None:
        for name in ("x", "y", "visibility"):
            v = getattr(self, name)
            if not isinstance(v, (int, float)):
                raise ValueError(f"Landmark.{name} must be a number, got {type(v).__name__}")
            if not 0.0 <= float(v) <= 1.0:
                raise ValueError(f"Landmark.{name} must be in [0, 1], got {v}")


@dataclass
class SessionInfo:
    """Identifies the current workout session.

    Attributes:
        id: Opaque session identifier.
        exercise: Exercise name (e.g. ``"squat"``).
        source: Frame source — one of ``camera`` | ``file`` | ``mock``.
    """

    id: str
    exercise: str
    source: str

    def __post_init__(self) -> None:
        if self.source not in ALLOWED_SOURCES:
            raise ValueError(f"source must be one of {ALLOWED_SOURCES}, got {self.source!r}")


@dataclass
class Joints:
    """Derived joint angles in degrees.

    ``None`` means the angle could not be computed for this frame
    (e.g. low visibility / no person).

    Attributes:
        knee_angle: Knee flexion angle in degrees.
        hip_angle: Hip flexion angle in degrees.
        torso_lean_deg: Torso lean from vertical in degrees.
    """

    knee_angle: Optional[float] = None
    hip_angle: Optional[float] = None
    torso_lean_deg: Optional[float] = None


@dataclass
class LastRep:
    """Summary of the most recently completed rep.

    Attributes:
        index: 1-based rep index.
        depth_deg: Minimum knee angle reached (degrees).
        tempo_s: Duration of the rep in seconds.
        drift_deg: Knee drift / valgus proxy in degrees.
        form_score: Heuristic UI score in [0, 100], not medical advice.
    """

    index: int
    depth_deg: float
    tempo_s: float
    drift_deg: float
    form_score: float

    def __post_init__(self) -> None:
        if not 0.0 <= float(self.form_score) <= 100.0:
            raise ValueError(f"form_score must be in [0, 100], got {self.form_score}")


@dataclass
class RepState:
    """Rep counter and phase machine.

    Attributes:
        count: Total completed reps.
        phase: Current phase — one of ``standing`` | ``descending`` |
            ``bottom`` | ``ascending``.
        last: Summary of the last completed rep, or ``None`` before
            the first rep.
    """

    count: int = 0
    phase: str = "standing"
    last: Optional[LastRep] = None

    def __post_init__(self) -> None:
        if self.phase not in ALLOWED_PHASES:
            raise ValueError(f"phase must be one of {ALLOWED_PHASES}, got {self.phase!r}")
        if not isinstance(self.count, int) or self.count < 0:
            raise ValueError(f"count must be a non-negative int, got {self.count!r}")


@dataclass
class CueState:
    """Coach cue / LLM streaming state.

    Attributes:
        text: Current cue text (empty when idle).
        state: Streaming state — one of ``idle`` | ``pending`` |
            ``streaming`` | ``final``.
        age_ms: Age of the current cue in milliseconds.
    """

    text: str = ""
    state: str = "idle"
    age_ms: float = 0.0

    def __post_init__(self) -> None:
        if self.state not in ALLOWED_CUE_STATES:
            raise ValueError(f"cue state must be one of {ALLOWED_CUE_STATES}, got {self.state!r}")


@dataclass
class LatencyState:
    """LLM / pipeline latency snapshot.

    Attributes:
        mode: Measurement mode — one of ``live`` | ``mock`` | ``simulated``.
        ttft_ms: Time-to-first-token in ms for the last call.
        total_ms: Total call time in ms for the last call.
        tok_s: Tokens-per-second for the last call.
        median_ttft_ms: Rolling median TTFT in ms.
        p95_total_ms: p95 total latency in ms.
        n_calls: Number of calls in the current window.
    """

    mode: str = "mock"
    ttft_ms: float = 0.0
    total_ms: float = 0.0
    tok_s: float = 0.0
    median_ttft_ms: float = 0.0
    p95_total_ms: float = 0.0
    n_calls: int = 0

    def __post_init__(self) -> None:
        if self.mode not in ALLOWED_LATENCY_MODES:
            raise ValueError(f"latency mode must be one of {ALLOWED_LATENCY_MODES}, got {self.mode!r}")


# ---------------------------------------------------------------------------
# Top-level HUD state
# ---------------------------------------------------------------------------

@dataclass
class HudState:
    """Top-level state pushed to the HUD / API each frame.

    Deterministic and JSON-serialisable (via ``dataclasses.asdict``).

    Attributes:
        t: Wall / session time in seconds.
        frame_idx: Monotonically increasing frame index.
        fps: Instantaneous or rolling FPS estimate.
        session: Session identity + source.
        landmarks: 33 normalized landmarks, or empty list if no person
            detected. When non-empty, length must be exactly 33.
        joints: Derived joint angles.
        rep: Rep counter and phase.
        cue: Coach cue state.
        latency: Latency / throughput snapshot.
    """

    t: float
    frame_idx: int
    fps: float
    session: SessionInfo
    landmarks: List[Landmark] = field(default_factory=list)
    joints: Joints = field(default_factory=Joints)
    rep: RepState = field(default_factory=RepState)
    cue: CueState = field(default_factory=CueState)
    latency: LatencyState = field(default_factory=LatencyState)
    hold_s: Optional[float] = None
    hold_state: Optional[str] = None

    def __post_init__(self) -> None:
        # landmarks: must be 0 or 33 entries
        if len(self.landmarks) not in (0, 33):
            raise ValueError(f"landmarks must have length 0 or 33, got {len(self.landmarks)}")
        # Landmark element validation is handled by Landmark.__post_init__
        # but also accept plain dicts that may come from deserialization
        # — normalize them eagerly so downstream code always sees Landmark.
        normalized: List[Landmark] = []
        for i, lm in enumerate(self.landmarks):
            if isinstance(lm, dict):
                try:
                    lm = Landmark(x=float(lm["x"]), y=float(lm["y"]), visibility=float(lm["visibility"]))
                except KeyError as exc:
                    raise ValueError(f"landmarks[{i}] missing key {exc}") from exc
                normalized.append(lm)
            elif isinstance(lm, Landmark):
                normalized.append(lm)
            else:
                raise ValueError(f"landmarks[{i}] must be Landmark or dict, got {type(lm).__name__}")
        # Replace in-place so asdict / consumers see Landmark objects
        if normalized or len(self.landmarks) == 0:
            # Only reassign if we actually normalized dicts or need to
            # ensure type consistency; assign anyway (cheap).
            object.__setattr__(self, "landmarks", normalized)

        # form_score validation is in LastRep; phase/source/mode in sub-objects.


__all__ = [
    "ALLOWED_SOURCES",
    "ALLOWED_PHASES",
    "ALLOWED_CUE_STATES",
    "ALLOWED_LATENCY_MODES",
    "Landmark",
    "SessionInfo",
    "Joints",
    "LastRep",
    "RepState",
    "CueState",
    "LatencyState",
    "HudState",
]
