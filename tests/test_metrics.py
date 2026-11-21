"""Tests for redaction, stats and JSONL round-tripping."""

from __future__ import annotations

import json

from repcoach.metrics import (
    SessionLogger,
    Stats,
    approximate_tokens,
    percentile,
    read_records,
    redact,
    summarize,
)


def test_redact_removes_secret_keys_but_keeps_stat_keys() -> None:
    value = {
        "api_key": "do-not-log-me",
        "Authorization": "Bearer abcdefghijklmnop",
        "tokens": 12,
        "tokens_per_sec": 111.5,
        "cue": "Keep your chest tall.",
    }
    result = redact(value)
    assert result["api_key"] == "[REDACTED]"
    assert result["Authorization"] == "[REDACTED]"
    assert result["tokens"] == 12
    assert result["tokens_per_sec"] == 111.5
    assert result["cue"] == "Keep your chest tall."


def test_redact_scrubs_secret_shaped_values_in_free_text() -> None:
    result = redact({"cue": "key sk-abcdefghijklmnopqrstuvwxyz posted online"})
    assert "[REDACTED]" in result["cue"]


def test_stats_median_and_worst() -> None:
    stats = Stats.from_values([10, 20, 30, 40])
    assert stats.median == percentile([10, 20, 30, 40], 0.5)
    assert stats.min == 10
    assert stats.max == 40
    assert stats.mean == 25


def test_approximate_tokens_is_at_least_one() -> None:
    assert approximate_tokens("") == 1
    assert approximate_tokens("abcd") == 1
    assert approximate_tokens("abcde") == 2


def test_session_logger_writes_rep_and_llm_lines(tmp_path: object) -> None:
    logger = SessionLogger(str(tmp_path), session_id="test-session")
    logger.log_rep(1, angles={"knee": 95.0}, depth=83.0, tempo_s=2.1, drift=None)
    logger.log_llm_call(
        1, prompt_chars=80, ttft_ms=30.5, total_ms=90.0, tokens=10, cue="Stand tall.",
        api_key="secret-should-never-appear",
    )
    records = list(read_records(logger.path))
    assert len(records) == 2
    assert {r["type"] for r in records} == {"rep", "llm_call"}
    assert "secret-should-never-appear" not in logger.path.read_text(encoding="utf-8")
    summary = summarize(records)
    assert summary["rep_count"] == 1
    assert summary["llm_call_count"] == 1
    assert summary["calls"]["ttft_ms"]["median"] == 30.5
    # every line is valid JSON with a session id
    for line in logger.path.read_text(encoding="utf-8").splitlines():
        assert json.loads(line)["session_id"] == "test-session"
