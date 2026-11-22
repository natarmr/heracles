#!/usr/bin/env python3
"""Measure streaming LLM latency: TTFT, total time and approximate tok/s.

Runs a short completion ~10 times (configurable), prints every run plus median
and worst, and appends one redacted JSONL line per call to ``logs/``.

Usage::

    python scripts/smoke_llm_latency.py              # mock mode, offline
    python scripts/smoke_llm_latency.py --n 20
    python scripts/smoke_llm_latency.py --no-log     # don't write JSONL
    # live mode: set REPCOACH_LLM_MODE=live and key in .env, then run again
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.config import Settings  # noqa: E402
from repcoach.llm import create_client  # noqa: E402
from repcoach.metrics import (  # noqa: E402
    SessionLogger,
    Stats,
    approximate_tokens,
    new_session_id,
)

PROMPT = '{"exercise":"squat","rep":1,"knee_deg":95,"tempo_s":2.1,"depth_deg":82,"drift_deg":-3}'


def one_run(client: object, prompt: str) -> tuple[float, float, int, float, str]:
    """Return (ttft_ms, total_ms, tokens, tok/s, text) for one stream."""
    start = time.perf_counter()
    first: float | None = None
    chunks: list[str] = []
    for chunk in client.stream(prompt):  # type: ignore[attr-defined]
        if first is None:
            first = time.perf_counter()
        chunks.append(chunk)
    end = time.perf_counter()
    ttft_ms = (first - start) * 1000 if first is not None else 0.0
    total_ms = (end - start) * 1000
    text = "".join(chunks)
    tokens = approximate_tokens(text)
    tok_s = tokens / (total_ms / 1000) if total_ms > 0 else 0.0
    return ttft_ms, total_ms, tokens, tok_s, text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=10, help="number of streams")
    parser.add_argument("--no-log", action="store_true", help="skip JSONL logging")
    parser.add_argument(
        "--pause", type=float, default=0.0,
        help="seconds to wait between calls (useful when the endpoint rate-limits)",
    )
    args = parser.parse_args()

    settings = Settings.from_env()
    try:
        client = create_client(settings)
    except Exception as exc:
        print(f"FAIL: cannot create LLM client: {type(exc).__name__}: {exc}")
        return 1

    logger = None if args.no_log else SessionLogger(settings.log_dir, new_session_id())
    print(f"client={client.name} runs={args.n} timeout={settings.llm_timeout_s}s")
    print(f"{'run':>3}  {'TTFT ms':>9}  {'total ms':>9}  {'tokens':>6}  {'tok/s':>7}  cue")
    print("-" * 68)

    ttfts: list[float] = []
    totals: list[float] = []
    rates: list[float] = []
    failures = 0
    for index in range(1, args.n + 1):
        try:
            ttft, total, tokens, rate, text = one_run(client, PROMPT)
        except Exception as exc:
            # A rate limit or transport error is a measurement too: record it
            # and keep going instead of losing the whole run's statistics.
            failures += 1
            print(f"{index:>3}  {'ERROR':>9}  {type(exc).__name__}: {exc}")
            if logger is not None:
                logger.log_llm_call(
                    index,
                    prompt_chars=len(PROMPT),
                    ttft_ms=0,
                    total_ms=0,
                    tokens=0,
                    cue="",
                    model=client.name,
                    error=f"{type(exc).__name__}: {exc}",
                )
            if args.pause > 0:
                time.sleep(args.pause)
            continue
        ttfts.append(ttft)
        totals.append(total)
        rates.append(rate)
        print(f"{index:>3}  {ttft:>9.1f}  {total:>9.1f}  {tokens:>6}  {rate:>7.1f}  {text[:40]}")
        if logger is not None:
            logger.log_llm_call(
                index,
                prompt_chars=len(PROMPT),
                ttft_ms=ttft,
                total_ms=total,
                tokens=tokens,
                cue=text,
                model=client.name,
            )
        if args.pause > 0:
            time.sleep(args.pause)

    def show(label: str, stats: Stats, higher_is_better: bool = False) -> None:
        worst = stats.min if higher_is_better else stats.max
        kind = "worst(min)" if higher_is_better else "worst(max)"
        print(f"{label:<22} median={stats.median:8.2f}  {kind}={worst:8.2f}  p95={stats.p95:8.2f}")

    print("-" * 68)
    print(f"successful={len(ttfts)}  failed={failures}")
    if ttfts:
        show("time to first token", Stats.from_values(ttfts))
        show("total latency", Stats.from_values(totals))
        show("tokens / second", Stats.from_values(rates), higher_is_better=True)
    else:
        print("no successful streams; no latency statistics")
    if logger is not None:
        print(f"logged to: {logger.path}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
