"""Compare real vs simulated-delayed cue timelines for demo honesty.

The demo replays the *same* recorded input to two side-by-side pipelines:
- LEFT: the real pipeline (mock or live) with measured TTFT / total latency.
- RIGHT: an artificially delayed baseline that is SIMULATED and labelled as such.

Only the real side may show real latency numbers. The simulated side adds a
fixed ``delay_ms`` to each real cue's TTFT/total and is clearly labelled
``SIMULATED +Nms delay (not a real provider)`` on screen and in post text.
No fabricating of provider performance: N is an explicit param.

This module is deliberately small, deterministic, and testable without OpenCV.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
import statistics
from datetime import datetime, timezone


SIMULATED_LABEL_TEMPLATE = "SIMULATED +{delay_ms}ms delay (not a real provider)"
REAL_LABEL_TEMPLATE = "{mode} pipeline — median TTFT {median_ttft_ms:.0f} ms (n={n_calls}, {date})"


@dataclass(frozen=True)
class CueEvent:
    """One cue with measured timing, correlated to a rep."""

    rep_index: int
    frame_number: int
    timestamp_ms: int
    cue: str
    ttft_ms: float
    total_ms: float
    frame_to_ttft_ms: float
    mode: str = "mock"  # live | mock | simulated


@dataclass(frozen=True)
class ComparePair:
    """One real cue and its artificially delayed counterpart."""

    real: CueEvent
    simulated: CueEvent
    delay_ms: int


def simulated_label(delay_ms: int) -> str:
    """Honest on-screen label for the delayed baseline."""
    return SIMULATED_LABEL_TEMPLATE.format(delay_ms=delay_ms)


def real_label(mode: str, median_ttft_ms: float, n_calls: int, date: str) -> str:
    """Honest on-screen label for the real side (numbers trace to logs)."""
    safe_mode = mode if mode in ("live", "mock") else "mock"
    return REAL_LABEL_TEMPLATE.format(
        mode=safe_mode.upper(), median_ttft_ms=median_ttft_ms, n_calls=n_calls, date=date
    )


def delay_cue(event: CueEvent, delay_ms: int) -> CueEvent:
    """Return a SIMULATED copy of *event* delayed by *delay_ms*."""
    if delay_ms < 0:
        raise ValueError("delay_ms must be >= 0")
    return CueEvent(
        rep_index=event.rep_index,
        frame_number=event.frame_number,
        timestamp_ms=event.timestamp_ms + delay_ms,
        cue=event.cue,
        ttft_ms=event.ttft_ms + delay_ms,
        total_ms=event.total_ms + delay_ms,
        frame_to_ttft_ms=event.frame_to_ttft_ms + delay_ms,
        mode="simulated",
    )


def build_compare_pairs(real_events: list[CueEvent], delay_ms: int) -> list[ComparePair]:
    """Pair each real cue with its simulated delayed version."""
    if delay_ms < 0:
        raise ValueError("delay_ms must be >= 0")
    pairs: list[ComparePair] = []
    for ev in real_events:
        sim = delay_cue(ev, delay_ms)
        pairs.append(ComparePair(real=ev, simulated=sim, delay_ms=delay_ms))
    return pairs


def load_real_latency_stats(log_dir: str | Path = "logs") -> dict[str, Any]:
    """Read real latency stats from JSONL logs.

    Returns dict with ``median_ttft_ms``, ``median_total_ms``, ``n_calls``,
    ``date`` (ISO date of newest log), ``mode`` (live if any live call found,
    else mock). Only counts ``llm_call`` records with a non-empty cue and
    ``ttft_ms > 0`` (successful generations). If no logs, returns mock-like
    defaults with today as date and n_calls=0 — caller should note SIMULATED.

    All numbers trace to logs; no fabrication.
    """
    log_path = Path(log_dir)
    today = datetime.now(timezone.utc).date().isoformat()
    # Also fixed date for demo reproducibility: 2026-11-22 per DEVLOG live measurement
    # If today differs, still return today's actual date but demos may pin to 2026-11-22
    result: dict[str, Any] = {
        "median_ttft_ms": 0.0,
        "median_total_ms": 0.0,
        "median_tok_s": 0.0,
        "n_calls": 0,
        "date": today,
        "mode": "mock",
        "source": "no logs",
    }
    if not log_path.exists():
        return result

    from .metrics import read_records  # lazy import to avoid cycle

    ttfts: list[float] = []
    totals: list[float] = []
    tok_s: list[float] = []
    newest_date = ""
    live_count = 0
    mock_count = 0
    for jsonl in sorted(log_path.glob("session-*.jsonl")):
        try:
            records = list(read_records(jsonl))
        except Exception:
            continue
        if records:
            # date from filename if possible
            name = jsonl.name
            # session-YYYYMMDDTHHMMSSZ-...
            try:
                datestr = name.split("T")[0].split("-")[-1]
                if len(datestr) == 8:
                    newest_date = f"{datestr[0:4]}-{datestr[4:6]}-{datestr[6:8]}"
            except Exception:
                pass
        for r in records:
            if r.get("type") != "llm_call":
                continue
            # Only count successful generations: cue non-empty and not error/cancelled with 0 ttft
            if not r.get("cue"):
                continue
            ttft = r.get("ttft_ms", 0)
            try:
                ttft_f = float(ttft)
            except Exception:
                continue
            if ttft_f <= 0:
                continue
            ttfts.append(ttft_f)
            total_f = float(r.get("total_ms", 0) or 0)
            totals.append(total_f)
            try:
                tok = float(r.get("tokens_per_sec", 0) or 0)
                if tok > 0:
                    tok_s.append(tok)
            except Exception:
                pass
            model = str(r.get("model", ""))
            if model and model != "mock":
                live_count += 1
            else:
                mock_count += 1

    if not ttfts:
        if newest_date:
            result["date"] = newest_date
        return result

    result["median_ttft_ms"] = float(statistics.median(ttfts))
    result["median_total_ms"] = float(statistics.median(totals)) if totals else 0.0
    result["median_tok_s"] = float(statistics.median(tok_s)) if tok_s else 0.0
    result["n_calls"] = len(ttfts)
    result["mode"] = "live" if live_count > mock_count else "mock"
    result["source"] = f"{len(ttfts)} successful llm_call records in {log_dir}"
    if newest_date:
        result["date"] = newest_date
    else:
        result["date"] = today
    return result


def timeline_positions(
    frame_count: int,
    pairs: list[ComparePair],
    rep_frames: list[int] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Return normalized [0,1] x positions for timeline rendering.

    ``frame_count`` is total frames in the clip. ``pairs`` provide cue
    appearance frames (real timestamp -> frame mapping). ``rep_frames`` is
    optional list of frame numbers where reps completed.

    Returned dict has ``reps`` and ``cues_real`` / ``cues_sim`` each as list
    of ``{frame, x}`` with x in [0,1].
    """
    if frame_count <= 0:
        return {"reps": [], "cues_real": [], "cues_sim": []}
    denom = max(frame_count, 1)

    def _norm(f: int) -> float:
        return max(0.0, min(1.0, f / denom))

    reps = [{"frame": f, "x": _norm(f)} for f in (rep_frames or [])]
    cues_real = [{"frame": p.real.frame_number, "x": _norm(p.real.frame_number), "ttft_ms": p.real.ttft_ms} for p in pairs]
    # Simulated cue appears later: map delay to additional frames at 30 fps approx, or just use delay_ms as time.
    # For x position we offset by delay interpreted at 30 fps (~33ms/frame) so visual gap is proportional.
    # But spec says timeline strip showing when each cue appeared relative to rep phase — so x = real frame + delay.
    cues_sim = []
    for p in pairs:
        # Convert delay_ms to frames at nominal 30 fps
        extra_frames = round(p.delay_ms / 33.333)
        sim_frame = p.real.frame_number + extra_frames
        # If clip is short, clamp but keep distinct
        cues_sim.append({"frame": sim_frame, "x": _norm(sim_frame), "ttft_ms": p.simulated.ttft_ms})
    return {"reps": reps, "cues_real": cues_real, "cues_sim": cues_sim}
