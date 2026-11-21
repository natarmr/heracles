#!/usr/bin/env python3
"""Turn a RepCoach JSONL session log into a readable summary.

Usage::

    python scripts/summarize_logs.py                 # newest logs/*.jsonl
    python scripts/summarize_logs.py path/to/log.jsonl
    python scripts/summarize_logs.py --all           # every log file

This is intentionally small and dependency-free beyond the standard library.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.metrics import read_records, summarize  # noqa: E402


def _latest_log(log_dir: Path) -> Path:
    files = sorted(log_dir.glob("session-*.jsonl"))
    if not files:
        raise SystemExit(f"No session logs found in {log_dir}/ — run a smoke test first.")
    return files[-1]


def _print_summary(path: Path) -> None:
    records = list(read_records(path))
    if not records:
        print(f"{path}: empty log")
        return
    summary = summarize(records)

    print(f"\n=== {path.name} ({len(records)} lines) ===")
    print(f"session_id          : {records[0].get('session_id', '?')}")
    print(f"reps (valid)        : {summary['rep_count']} ({summary['valid_rep_count']} valid)")
    print(f"LLM calls           : {summary['llm_call_count']}")
    print(f"median tempo (s)    : {summary['median_tempo_s']:.2f}")
    print(f"median depth (deg)  : {summary['median_depth']:.2f}")
    print()
    for metric, stats in summary["calls"].items():
        print(
            f"{metric:<18}: n={stats['count']:>3} "
            f"median={stats['median']:>8.2f}  p95={stats['p95']:>8.2f}  "
            f"min={stats['min']:>8.2f}  max={stats['max']:>8.2f}"
        )
    cues = [str(r.get("cue", "")) for r in records if r.get("type") == "llm_call"]
    if cues:
        print("\ncues:")
        for cue in cues[:10]:
            print(f"  - {cue}")
        if len(cues) > 10:
            print(f"  ... and {len(cues) - 10} more")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, help="JSONL log file")
    parser.add_argument("--log-dir", type=Path, default=Path("logs"))
    parser.add_argument("--all", action="store_true", help="summarize every session log")
    args = parser.parse_args()

    if args.all:
        paths = sorted(args.log_dir.glob("session-*.jsonl"))
        if not paths:
            raise SystemExit(f"No session logs found in {args.log_dir}/")
    else:
        paths = [args.path or _latest_log(args.log_dir)]

    for path in paths:
        _print_summary(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
