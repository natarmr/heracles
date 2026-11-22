#!/usr/bin/env python3
"""Slow live Kimi probe — one minimal streaming cue every 4-6 min (randomized).

This is the ONLY live probe in the repo. It is never auto-run in tests; the
user starts it manually:  ``.\\.tools\\python\\python.exe scripts/kimi_probe.py``

Behavior:
* One streaming chat.completions.create per attempt, never more than one at a
  time, never retry within an attempt, respects Ctrl+C.
* Uses the exact cue contract: SYSTEM_PROMPT from repcoach/llm.py and the
  compact JSON FeaturePack prompt from repcoach/coach.py so the server sees the
  same shape as a real rep.
* Attempts are spaced 4-6 min randomized (240-360s). On the first success it
  prints a LOUD banner and beeps (winsound), then collects at most 2 more
  spaced successes 60s apart to gather real TTFT/tok-s, then stops.
* Each attempt is appended (redacted) to logs/kimi_probe.jsonl.

max_tokens / reasoning_effort defaults (documented why):
* max_tokens=128 — a cue is at most 10 words (~13 tokens ceil(chars/4)); 128 is
  the smallest budget that comfortably contains a complete cue plus streaming
  overhead while keeping server time minimal. Larger budgets increase latency and
  cost without improving the cue contract.
* reasoning_effort="low" — Kimi K3.1 is a reasoning model; "low" asks for the
  fastest path that still respects SYSTEM_PROMPT. Higher effort would inflate
  TTFT (mock baseline is ~30ms, live Kimi ~4-9s already) and is not needed for
  a 10-word imperative cue.

No secrets are logged: records pass through repcoach.metrics.redact.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.coach import Coach, FeaturePack  # noqa: E402
from repcoach.config import Settings  # noqa: E402
from repcoach.llm import SYSTEM_PROMPT  # noqa: E402
from repcoach.metrics import approximate_tokens, redact  # noqa: E402

# Tunables — documented above why these values
MAX_TOKENS = 128
REASONING_EFFORT = "low"  # Kimi reasoning effort; keep low for TTFT
DEFAULT_MIN_S = 240  # 4 min
DEFAULT_MAX_S = 360  # 6 min
POST_SUCCESS_GAP_S = 60  # gap between the extra successes after first hit
LOG_PATH = Path("logs/kimi_probe.jsonl")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _beep() -> None:
    try:
        import winsound  # type: ignore

        # Two-tone beep: prefer Beep, fallback to MessageBeep
        try:
            winsound.Beep(1000, 400)
            winsound.Beep(1400, 700)
        except RuntimeError:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except Exception:
        # Fallback: terminal bell (may be silent headless)
        try:
            print("\a", end="", flush=True)
        except Exception:
            pass


def _loud_first_success(attempt: int, cue: str, ttft_ms: float, total_ms: float, tok_s: float) -> None:
    banner = "=" * 64
    msg = (
        f"\n{banner}\n"
        f"  *** KIMI LIVE SUCCESS #{attempt} ***\n"
        f"  cue: {cue!r}\n"
        f"  TTFT {ttft_ms:.1f} ms  total {total_ms:.1f} ms  tok/s {tok_s:.1f}\n"
        f"  Next: at most 2 more successes 60s apart, then stop.\n"
        f"{banner}\n"
    )
    print(msg, flush=True)
    _beep()


def _redact_snippet(text: str, limit: int = 300) -> str:
    return redact(text[:limit])


def _append_log(record: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Redact before write
    safe = redact(record)
    line = json.dumps(safe, ensure_ascii=False, sort_keys=True)
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _interruptible_sleep(seconds: float) -> bool:
    """Sleep, but return False if interrupted via KeyboardInterrupt."""
    try:
        time.sleep(seconds)
        return True
    except KeyboardInterrupt:
        return False


def one_attempt(settings: Settings, prompt: str, attempt: int) -> dict:
    """Single streaming attempt with no internal retry. Returns log record."""
    ts = _utc_now()
    start = time.perf_counter()
    first: float | None = None
    chunks: list[str] = []
    error = ""
    status = "error"
    # OpenAI client is lazy — only live path should reach here
    try:
        from openai import OpenAI  # type: ignore
    except ImportError as exc:
        error = f"openai not installed: {exc}"
        rec = {
            "ts": ts,
            "attempt": attempt,
            "status": status,
            "model": settings.llm_model,
            "error": _redact_snippet(error),
            "max_tokens": MAX_TOKENS,
            "reasoning_effort": REASONING_EFFORT,
        }
        _append_log(rec)
        print(f"[{ts}] attempt {attempt}: ERROR openai missing", flush=True)
        return rec

    client = OpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout_s,
    )

    # Build kwargs: keep exact cue contract; max_tokens + reasoning_effort
    kwargs: dict = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "stream": True,
        "max_tokens": MAX_TOKENS,
    }
    # Kimi via Cerebras accepts reasoning_effort as top-level param on newer
    # SDKs; older SDKs will reject it so we probe and fall back gracefully.
    # We try with reasoning_effort first, then without.
    try:
        probe_kwargs = dict(kwargs)
        probe_kwargs["reasoning_effort"] = REASONING_EFFORT  # type: ignore
        stream = client.chat.completions.create(**probe_kwargs)  # type: ignore[arg-type]
    except TypeError as exc:
        if "reasoning_effort" in str(exc):
            try:
                stream = client.chat.completions.create(**kwargs)  # type: ignore[arg-type]
            except Exception as e2:
                err = _redact_snippet(f"{type(e2).__name__}: {e2}")
                ttft_ms = 0.0
                total_ms = (time.perf_counter() - start) * 1000
                rec = {
                    "ts": ts,
                    "attempt": attempt,
                    "status": "error",
                    "model": settings.llm_model,
                    "prompt_chars": len(prompt),
                    "prompt": _redact_snippet(prompt),
                    "ttft_ms": round(ttft_ms, 2),
                    "total_ms": round(total_ms, 2),
                    "tokens": 0,
                    "tokens_per_sec": 0.0,
                    "cue": "",
                    "error": err,
                    "max_tokens": MAX_TOKENS,
                    "reasoning_effort": REASONING_EFFORT,
                }
                _append_log(rec)
                print(f"[{ts}] attempt {attempt}: ERROR {err}", flush=True)
                return rec
        else:
            err = _redact_snippet(f"{type(exc).__name__}: {exc}")
            rec = {
                "ts": ts,
                "attempt": attempt,
                "status": "error",
                "model": settings.llm_model,
                "prompt_chars": len(prompt),
                "prompt": _redact_snippet(prompt),
                "ttft_ms": 0.0,
                "total_ms": round((time.perf_counter() - start) * 1000, 2),
                "tokens": 0,
                "tokens_per_sec": 0.0,
                "cue": "",
                "error": err,
                "max_tokens": MAX_TOKENS,
                "reasoning_effort": REASONING_EFFORT,
            }
            _append_log(rec)
            print(f"[{ts}] attempt {attempt}: ERROR {err}", flush=True)
            return rec
    except Exception as exc:
        err = _redact_snippet(f"{type(exc).__name__}: {exc}")
        rec = {
            "ts": ts,
            "attempt": attempt,
            "status": "error",
            "model": settings.llm_model,
            "prompt_chars": len(prompt),
            "prompt": _redact_snippet(prompt),
            "ttft_ms": 0.0,
            "total_ms": round((time.perf_counter() - start) * 1000, 2),
            "tokens": 0,
            "tokens_per_sec": 0.0,
            "cue": "",
            "error": err,
            "max_tokens": MAX_TOKENS,
            "reasoning_effort": REASONING_EFFORT,
        }
        _append_log(rec)
        print(f"[{ts}] attempt {attempt}: ERROR {err}", flush=True)
        return rec

    # Stream iteration — single attempt, no retry within
    try:
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta and getattr(delta, "content", None):
                piece = delta.content  # type: ignore
                if not isinstance(piece, str):
                    raise ValueError(f"malformed_chunk:{type(piece).__name__}")
                if first is None:
                    first = time.perf_counter()
                chunks.append(piece)
        end = time.perf_counter()
        ttft_ms = (first - start) * 1000 if first is not None else 0.0
        total_ms = (end - start) * 1000
        text = "".join(chunks)
        if not text.strip():
            raise ValueError("empty cue (no content)")
        tokens = approximate_tokens(text)
        tok_s = tokens / (total_ms / 1000) if total_ms > 0 else 0.0
        status = "success"
        print(
            f"[{ts}] attempt {attempt}: SUCCESS TTFT {ttft_ms:.1f} ms total {total_ms:.1f} ms tok/s {tok_s:.1f} cue={text[:60]!r}",
            flush=True,
        )
        rec = {
            "ts": ts,
            "attempt": attempt,
            "status": status,
            "model": settings.llm_model,
            "prompt_chars": len(prompt),
            "prompt": _redact_snippet(prompt),
            "ttft_ms": round(ttft_ms, 2),
            "total_ms": round(total_ms, 2),
            "tokens": tokens,
            "tokens_per_sec": round(tok_s, 2),
            "cue": _redact_snippet(text, 500),
            "error": "",
            "max_tokens": MAX_TOKENS,
            "reasoning_effort": REASONING_EFFORT,
        }
        _append_log(rec)
        return rec
    except KeyboardInterrupt:
        raise
    except Exception as exc:
        end = time.perf_counter()
        ttft_ms = (first - start) * 1000 if first is not None else 0.0
        total_ms = (end - start) * 1000
        err = _redact_snippet(f"{type(exc).__name__}: {exc}")
        # Try to capture 429 details redacted if possible
        try:
            from repcoach.llm import extract_429_details  # type: ignore

            details = extract_429_details(exc)
            if details.get("body_snippet"):
                err = _redact_snippet(details["body_snippet"])
        except Exception:
            pass
        rec = {
            "ts": ts,
            "attempt": attempt,
            "status": "error",
            "model": settings.llm_model,
            "prompt_chars": len(prompt),
            "prompt": _redact_snippet(prompt),
            "ttft_ms": round(ttft_ms, 2),
            "total_ms": round(total_ms, 2),
            "tokens": approximate_tokens("".join(chunks)) if chunks else 0,
            "tokens_per_sec": 0.0,
            "cue": _redact_snippet("".join(chunks), 500) if chunks else "",
            "error": err,
            "max_tokens": MAX_TOKENS,
            "reasoning_effort": REASONING_EFFORT,
        }
        _append_log(rec)
        print(f"[{ts}] attempt {attempt}: ERROR {err}", flush=True)
        return rec


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-s", type=float, default=DEFAULT_MIN_S, help="min gap between probes (s)")
    parser.add_argument("--max-s", type=float, default=DEFAULT_MAX_S, help="max gap between probes (s)")
    args = parser.parse_args()

    settings = Settings.from_env()
    if settings.is_mock_llm:
        print(
            "Refusing: REPCOACH_LLM_MODE is mock/offline. "
            "Set REPCOACH_LLM_MODE=live and REPCOACH_LLM_API_KEY to run the live probe.",
            file=sys.stderr,
        )
        return 2
    if not settings.llm_api_key:
        print("Refusing: REPCOACH_LLM_API_KEY is empty (live mode needs a key).", file=sys.stderr)
        return 2

    print(
        f"kimi_probe live model={settings.llm_model} base={settings.llm_base_url} "
        f"max_tokens={MAX_TOKENS} reasoning_effort={REASONING_EFFORT} log={LOG_PATH}",
        flush=True,
    )
    print(f"SLOW WATCHER: one attempt every {args.min_s:.0f}-{args.max_s:.0f}s, then 2×60s after first success. Ctrl+C to stop.", flush=True)

    coach = Coach(settings)
    # Compact JSON feature pack identical to real cue path
    fp = FeaturePack(rep_index=2, angles={"knee": 95.0, "hip": 88.0}, depth_deg=82.0, tempo_s=2.1, drift_deg=-3.0, valid=True)
    prompt = coach.build_prompt(fp)
    print(f"prompt: {prompt}", flush=True)

    attempt = 0
    successes = 0
    extra_after_first = 0  # count of post-first successes

    try:
        while True:
            attempt += 1
            rec = one_attempt(settings, prompt, attempt)
            is_success = rec.get("status") == "success"
            cue_text = str(rec.get("cue", ""))

            if is_success:
                successes += 1
                if successes == 1:
                    ttft = float(rec.get("ttft_ms", 0))
                    total = float(rec.get("total_ms", 0))
                    tok_s = float(rec.get("tokens_per_sec", 0))
                    _loud_first_success(attempt, cue_text.strip()[:80], ttft, total, tok_s)
                    # After first success, collect at most 2 more spaced successes 60s apart
                    # We attempt up to 2 more times, 60s gap, then stop regardless.
                    for extra_idx in range(1, 3):
                        print(f"Post-success gap {POST_SUCCESS_GAP_S}s before extra attempt {extra_idx}/2 ... (Ctrl+C to stop)", flush=True)
                        if not _interruptible_sleep(POST_SUCCESS_GAP_S):
                            print("Interrupted during post-success gap — exiting.", flush=True)
                            return 0
                        attempt += 1
                        rec2 = one_attempt(settings, prompt, attempt)
                        if rec2.get("status") == "success":
                            extra_after_first += 1
                            cue2 = str(rec2.get("cue", "")).strip()[:80]
                            ttft2 = float(rec2.get("ttft_ms", 0))
                            total2 = float(rec2.get("total_ms", 0))
                            tok2 = float(rec2.get("tokens_per_sec", 0))
                            print(f"  -> extra success {extra_after_first}/2: TTFT {ttft2:.1f} ms total {total2:.1f} ms tok/s {tok2:.1f} cue={cue2!r}", flush=True)
                        else:
                            print(f"  -> extra attempt {attempt} failed (still counts toward at-most 2 successes)", flush=True)
                    print(f"Done: first success + {extra_after_first}/2 extra successes gathered. Log at {LOG_PATH}", flush=True)
                    return 0

            # No success yet — wait 4-6 min randomized before next try
            gap = random.uniform(float(args.min_s), float(args.max_s))
            print(f"  sleeping {gap:.0f}s until next attempt ({args.min_s:.0f}-{args.max_s:.0f}s randomized) ... Ctrl+C to stop", flush=True)
            if not _interruptible_sleep(gap):
                print("Interrupted — exiting.", flush=True)
                return 0
    except KeyboardInterrupt:
        print("\nInterrupted by user (Ctrl+C) — exiting cleanly.", flush=True)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
