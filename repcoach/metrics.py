"""Timing statistics and structured, secret-redacted JSONL session logging.

Two record types are written to the same log file, joined by ``session_id`` and
``rep_index``:

* ``{"type": "rep", ...}``  — angles, depth, tempo, drift for one rep
* ``{"type": "llm_call", ...}`` — prompt size, TTFT, total latency, tok/s, cue

Everything passes through :func:`redact` before being serialized. Redaction is
key-name based (secret-looking keys are dropped) plus a value-pattern pass for
common credential shapes. TODO(impl): add scrubbing of free-text cue content if
users ever type secrets into prompts.
"""

from __future__ import annotations

import json
import math
import re
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Sequence

# --- Redaction ---------------------------------------------------------------

# NOTE: keep alternatives specific. A bare `token|auth` matches our own
# `tokens` / `tokens_per_sec` stat keys and silently destroys measurements.
_SECRET_KEY_PATTERN = re.compile(
    r"(api[_-]?key|secret|password|passwd|authorization|credential|cookie"
    r"|access[_-]?key|refresh[_-]?token|auth[_-]?token|bearer[_-]?token"
    r"|session[_-]?key|private[_-]?key|^token$)",
    re.IGNORECASE,
)
_SECRET_VALUE_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),          # OpenAI-style keys
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),  # JWT
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{12,}\b", re.IGNORECASE),
)
_REDACTED = "[REDACTED]"


def redact(value: Any) -> Any:
    """Recursively remove secret-looking keys and values from ``value``."""
    if isinstance(value, Mapping):
        return {
            key: _REDACTED
            if _SECRET_KEY_PATTERN.search(str(key))
            else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        result = value
        for pattern in _SECRET_VALUE_PATTERNS:
            result = pattern.sub(_REDACTED, result)
        return result
    return value


# --- Statistics --------------------------------------------------------------

def approximate_tokens(text: str) -> int:
    """Cheap token estimate (~4 chars/token) used when no tokenizer is present."""
    return max(1, math.ceil(len(text) / 4))


def percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile; ``q`` in [0, 1]. Empty -> 0.0."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * min(max(q, 0.0), 1.0)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    weight = position - lower
    return float(ordered[lower] * (1 - weight) + ordered[upper] * weight)


@dataclass(frozen=True)
class Stats:
    """Summary of a numeric sample: count, median, p95, min, max, mean."""

    count: int
    median: float
    p95: float
    min: float
    max: float
    mean: float

    @classmethod
    def from_values(cls, values: Iterable[float]) -> "Stats":
        items = [float(v) for v in values]
        return cls(
            count=len(items),
            median=percentile(items, 0.5),
            p95=percentile(items, 0.95),
            min=min(items) if items else 0.0,
            max=max(items) if items else 0.0,
            mean=sum(items) / len(items) if items else 0.0,
        )

    def as_dict(self) -> dict[str, float | int]:
        return asdict(self)


# --- JSONL logging -----------------------------------------------------------

def new_session_id() -> str:
    """Short unique id for a coaching session."""
    return uuid.uuid4().hex[:12]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class SessionLogger:
    """Append-only JSONL writer for rep and LLM-call records."""

    def __init__(self, log_dir: str | Path = "logs", session_id: str | None = None) -> None:
        self.log_dir = Path(log_dir)
        self.session_id = session_id or new_session_id()
        self.log_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.path = self.log_dir / f"session-{stamp}-{self.session_id}.jsonl"

    def _write(self, record: Mapping[str, Any]) -> None:
        payload = {"ts": _utc_now(), "session_id": self.session_id, **dict(record)}
        line = json.dumps(redact(payload), ensure_ascii=False, sort_keys=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def log_rep(
        self,
        rep_index: int,
        *,
        angles: Mapping[str, float],
        depth: float,
        tempo_s: float,
        drift: float | None = None,
        valid: bool = True,
        **extra: Any,
    ) -> None:
        """Write one rep line."""
        self._write(
            {
                "type": "rep",
                "rep_index": rep_index,
                "angles": dict(angles),
                "depth": depth,
                "tempo_s": tempo_s,
                "drift": drift,
                "valid": valid,
                **extra,
            }
        )

    def log_event(self, event_type: str, **fields: Any) -> None:
        """Write a non-secret lifecycle/speech event through the same redactor."""
        self._write({"type": event_type, **fields})

    def log_llm_call(
        self,
        rep_index: int,
        *,
        prompt_chars: int,
        ttft_ms: float,
        total_ms: float,
        tokens: int,
        cue: str,
        model: str = "",
        error: str = "",
        **extra: Any,
    ) -> None:
        """Write one LLM-call line. Never pass a key here; redaction is a backstop."""
        self._write(
            {
                "type": "llm_call",
                "rep_index": rep_index,
                "prompt_chars": prompt_chars,
                "ttft_ms": round(ttft_ms, 2),
                "total_ms": round(total_ms, 2),
                "tokens": tokens,
                "tokens_per_sec": round(tokens / (total_ms / 1000), 2) if total_ms > 0 else 0.0,
                "cue": cue,
                "model": model,
                "error": error,
                **extra,
            }
        )


def read_records(path: str | Path) -> Iterator[dict[str, Any]]:
    """Yield parsed, non-empty lines from a JSONL log file."""
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                yield json.loads(line)


def summarize(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate rep and LLM-call records into printable stats."""
    reps: list[Mapping[str, Any]] = []
    calls: list[Mapping[str, Any]] = []
    for record in records:
        if record.get("type") == "rep":
            reps.append(record)
        elif record.get("type") == "llm_call":
            calls.append(record)

    call_stats = {
        name: Stats.from_values([float(c[name]) for c in calls]).as_dict()
        for name in ("ttft_ms", "total_ms", "tokens_per_sec")
    }
    return {
        "rep_count": len(reps),
        "valid_rep_count": sum(1 for r in reps if r.get("valid", True)),
        "llm_call_count": len(calls),
        "median_tempo_s": Stats.from_values(
            [float(r["tempo_s"]) for r in reps if r.get("tempo_s") is not None]
        ).median,
        "median_depth": Stats.from_values(
            [float(r["depth"]) for r in reps if r.get("depth") is not None]
        ).median,
        "calls": call_stats,
    }
