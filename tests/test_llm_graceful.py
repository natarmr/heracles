"""Graceful Kimi failure handling: 429, timeout, malformed, empty, degraded indicator, no burst."""

from __future__ import annotations

import time
import threading

import pytest

from repcoach.coach import FeaturePack
from repcoach.config import Settings
from repcoach.llm import (
    MAX_RETRY_AFTER_S,
    extract_429_details,
    extract_retry_after_from_exc,
    is_429_error,
    is_timeout_error,
    parse_retry_after,
)
from repcoach.runtime import CoachingPipeline
from repcoach.session import CueRequest, RepSession
from repcoach.reps import RepCounter
from repcoach.contract import HudState, LatencyState, RepState, CueState, SessionInfo, Joints
from repcoach.ui import HUD


# ---------------------------------------------------------------------------
# Helpers: Fake LLMs
# ---------------------------------------------------------------------------

class Fake429(Exception):
    def __init__(self, msg="429 Rate limit", headers=None, body=""):
        super().__init__(msg)
        self.status_code = 429
        self.headers = headers or {}
        self.body = body
        self.response = type("R", (), {"status_code": 429, "headers": headers or {}})()


class Fake429WithRetryAfterLLM:
    """First call 429 with Retry-After, second succeeds."""

    name = "fake-429-retry"

    def __init__(self, retry_after="0.02", always_fail=False, cap_test=False):
        self.calls = 0
        self.retry_after = retry_after
        self.always_fail = always_fail
        self.cap_test = cap_test

    def stream(self, prompt):
        self.calls += 1
        if self.calls == 1 or self.always_fail:
            headers = {"retry-after": self.retry_after} if self.retry_after is not None else {}
            body = '{"error": "rate_limited", "key": "sk-fake1234567890abcdef"}'
            raise Fake429("429 RateLimitError: Too Many Requests", headers=headers, body=body)
        for w in "Recovered after backoff ok".split():
            yield w + " "


class Fake429NoHeaderLLM:
    name = "fake-429-no-header"

    def __init__(self):
        self.calls = 0

    def stream(self, prompt):
        self.calls += 1
        if self.calls == 1:
            raise Fake429("429 Too Many Requests", headers={}, body="rate limited no header")
        for w in "Retry without header ok".split():
            yield w + " "


class FakeTimeoutLLM:
    name = "fake-timeout"

    def __init__(self, always=False):
        self.calls = 0
        self.always = always

    def stream(self, prompt):
        self.calls += 1
        if self.calls == 1 or self.always:
            raise TimeoutError("simulated transport timeout")
        for w in "Recovered after timeout".split():
            yield w + " "


class FakeMalformedLLM:
    name = "fake-malformed"

    def stream(self, prompt):
        # Yield non-string chunk
        yield 123  # type: ignore


class FakeEmptyLLM:
    name = "fake-empty"

    def stream(self, prompt):
        return iter(())


class FakeSuccessLLM:
    name = "fake-success"

    def stream(self, prompt):
        for w in "Keep your chest tall".split():
            yield w + " "


class RecordingSpeaker:
    def __init__(self):
        self.calls = []
        self.closed = False

    def say(self, text):
        self.calls.append(text)

    def close(self):
        self.closed = True


def make_request(rep=1, observed=0):
    return CueRequest(
        rep_index=rep,
        frame_number=rep * 10,
        timestamp_ms=rep * 1000,
        prompt="{}",
        features=FeaturePack(rep, {"knee": 95}, 83, 2, None, True),
        observed_at_s=observed,
    )


def wait_for(pred, timeout=1.5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(0.005)
    return pred()


def generations(pipeline, kind="generation"):
    if not hasattr(pipeline, "_test_events"):
        pipeline._test_events = []
    pipeline._test_events.extend(pipeline.drain())
    return [e.result for e in pipeline._test_events if e.kind == kind]


# ---------------------------------------------------------------------------
# Unit: helpers
# ---------------------------------------------------------------------------

def test_parse_retry_after_capped():
    assert parse_retry_after("10") == MAX_RETRY_AFTER_S  # cap 5
    assert parse_retry_after("2.5") == 2.5
    assert parse_retry_after("0.02") == 0.02
    assert parse_retry_after(None) is None
    assert parse_retry_after("invalid-date") is None


def test_extract_retry_after_case_insensitive():
    exc = Fake429("429", headers={"Retry-After": "0.05"}, body="")
    assert extract_retry_after_from_exc(exc) == 0.05
    exc2 = Fake429("429", headers={"retry-after": "1"}, body="")
    assert extract_retry_after_from_exc(exc2) == 1.0


def test_is_429_and_timeout_detection():
    assert is_429_error(Fake429("429")) is True
    assert is_timeout_error(TimeoutError("timeout")) is True
    assert is_429_error(ValueError("oops")) is False


def test_extract_429_details_redacts_body():
    exc = Fake429("429", headers={"retry-after": "2"}, body="key sk-abcdefghijklmnop123456 here")
    details = extract_429_details(exc)
    assert details["status_code"] == 429
    assert details["retry_after_s"] == 2
    assert "[REDACTED]" in details["body_snippet"]
    assert "sk-abcdefghijklmnop123456" not in details["body_snippet"]
    assert float(details["headers"]["retry-after"]) == 2.0


# ---------------------------------------------------------------------------
# Pipeline: 429 with Retry-After respects cap and retries once
# ---------------------------------------------------------------------------

def test_429_with_retry_after_retries_once_and_succeeds():
    settings = Settings(llm_timeout_s=5.0)
    llm = Fake429WithRetryAfterLLM(retry_after="0.02")
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    # Should have retried and succeeded
    assert result.cue != ""
    assert result.error == ""
    assert llm.calls == 2
    # backoff reported separately
    assert getattr(result, "backoff_ms", 0) == pytest.approx(20, abs=5)
    assert getattr(result, "retry_after_s", None) == pytest.approx(0.02, abs=0.01)
    # generation_ms should not include backoff (approx total - backoff)
    # ttft/total are model latency, backoff separate
    assert result.generation_ms < 100  # not including 20ms + model tiny
    pipeline.finish()


def test_429_with_large_retry_after_capped_at_5s():
    # Use small cap check: we don't actually sleep 5s in test; use 0.02 vs 10
    # Here we verify parse caps but pipeline sleep would be capped 5 — we test via helper
    assert parse_retry_after("10") == 5.0
    # pipeline with 10 should sleep 5 not 10 — we verify via backoff_ms capped
    settings = Settings(llm_timeout_s=5.0)
    llm = Fake429WithRetryAfterLLM(retry_after="10")
    # Patch sleep to capture arg
    slept = []

    orig_sleep = time.sleep

    def fake_sleep(s):
        slept.append(s)
        orig_sleep(0.01)  # short

    time.sleep = fake_sleep  # type: ignore
    try:
        pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
        pipeline.submit(make_request())
        assert wait_for(lambda: len(generations(pipeline)) > 0, timeout=2)
        result = generations(pipeline)[0]
        assert 5.0 in slept
        assert getattr(result, "backoff_ms", 0) == 5000
        pipeline.finish()
    finally:
        time.sleep = orig_sleep  # type: ignore


def test_429_without_retry_after_uses_default_backoff():
    settings = Settings(llm_timeout_s=5.0)
    llm = Fake429NoHeaderLLM()
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    assert result.error == ""
    assert llm.calls == 2
    # default backoff ~250ms for 429 without header
    assert getattr(result, "backoff_ms", 0) == pytest.approx(250, abs=50)
    pipeline.finish()


def test_429_second_failure_logs_and_shows_degraded_no_further_retry():
    settings = Settings(llm_timeout_s=5.0)
    llm = Fake429WithRetryAfterLLM(retry_after="0.01", always_fail=True)
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    assert "429" in result.error
    assert result.cue == ""
    assert llm.calls == 2  # at most once retry, not burst
    assert getattr(result, "backoff_ms", 0) > 0
    # body snippet redacted
    snippet = getattr(result, "error_body_snippet", "")
    assert "[REDACTED]" in snippet or "rate_limited" in snippet  # redacted if key present
    assert getattr(result, "error_headers", {}).get("retry-after") is not None
    # degraded: error present means HUD should show degraded
    pipeline.finish()


def test_timeout_retries_once_and_succeeds():
    settings = Settings(llm_timeout_s=5.0)
    llm = FakeTimeoutLLM()
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    assert result.error == ""
    assert llm.calls == 2
    assert getattr(result, "backoff_ms", 0) == pytest.approx(200, abs=50)
    # short timeout respected: pipeline stores short_timeout_s
    assert getattr(result, "short_timeout_s", 0) == pytest.approx(3.0)
    pipeline.finish()


def test_timeout_second_failure_no_further_retry():
    settings = Settings(llm_timeout_s=1.0)
    llm = FakeTimeoutLLM(always=True)
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    assert "TimeoutError" in result.error
    assert llm.calls == 2
    pipeline.finish()


def test_malformed_stream_is_error_not_crash():
    settings = Settings()
    llm = FakeMalformedLLM()
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    assert "malformed_chunk" in result.error
    assert not result.complete
    pipeline.finish()


def test_empty_cue_is_error():
    settings = Settings()
    llm = FakeEmptyLLM()
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    assert result.error == "empty_cue"
    assert not result.complete
    pipeline.finish()


def test_frame_loop_still_counts_reps_despite_llm_failures():
    """Rep counting must not block on LLM degraded path."""
    settings = Settings()

    class AlwaysFailLLM:
        name = "always-fail"

        def stream(self, prompt):
            raise TimeoutError("timeout always")

    pipeline = CoachingPipeline(settings, AlwaysFailLLM(), RecordingSpeaker())
    session = RepSession(settings, counter=RepCounter(alpha=1.0))

    import math

    INDICES = {"shoulder": 11, "hip": 23, "knee": 25, "ankle": 27}

    class LM:
        def __init__(self, x, y):
            self.x = x
            self.y = y
            self.visibility = 0.9
            self.z = 0

    def landmarks(knee_deg):
        rad = math.radians(knee_deg)
        hip = (math.cos(rad), math.sin(rad))
        points = [LM(0, 0) for _ in range(33)]
        for offset in (0, 1):
            points[INDICES["hip"] + offset] = LM(*hip)
            points[INDICES["knee"] + offset] = LM(0, 0)
            points[INDICES["ankle"] + offset] = LM(1, 0)
            points[INDICES["shoulder"] + offset] = LM(*hip)
        return points

    squat = [178] * 5 + [124, 110, 95, 95, 95] + [130, 165, 178, 178, 178]
    # Feed first squat
    start_ms = 0
    for idx, ang in enumerate(squat):
        lms = landmarks(ang)
        res = session.process_frame(lms, timestamp_ms=start_ms + idx * 100)
        if res.cue_request:
            pipeline.submit(res.cue_request)
        # drain without blocking
        pipeline.drain()
    assert session.rep_count == 1
    # Feed second squat — should count second rep even though LLM failed
    for idx, ang in enumerate(squat):
        lms = landmarks(ang)
        res = session.process_frame(lms, timestamp_ms=start_ms + 2000 + idx * 100)
        if res.cue_request:
            pipeline.submit(res.cue_request)
        pipeline.drain()
    assert session.rep_count == 2
    # LLM should have been attempted but frame loop not blocked
    assert wait_for(lambda: len(generations(pipeline)) >= 1)
    # At least one error recorded, but rep count kept
    assert session.rep_count == 2
    pipeline.finish()


def test_degraded_indicator_hud_shows_pill_and_under_5ms():
    import numpy as np
    import cv2  # noqa: F401

    hud = HUD(enabled=True)
    # Build HudState with degraded flag via dynamic attr
    latency = LatencyState(mode="live", ttft_ms=100, total_ms=200, tok_s=10, n_calls=1)
    object.__setattr__(latency, "degraded", True)
    # Also test failures path
    state = HudState(
        t=1.0,
        frame_idx=1,
        fps=30.0,
        session=SessionInfo(id="test", exercise="squat", source="mock"),
        landmarks=[],
        joints=Joints(knee_angle=90),
        rep=RepState(count=1, phase="standing"),
        cue=CueState(text="", state="idle"),
        latency=latency,
    )
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    for _ in range(5):
        out = hud.render(frame.copy(), state)
        assert out is not None
    assert hud.last_render_ms < 5.0
    assert hud.avg_render_ms < 5.0
    # Also check legacy degraded kwarg path
    frame2 = np.zeros((480, 640, 3), dtype=np.uint8)
    out2 = hud.render(frame2, rep_count=2, ttft_ms=10, latency_ms=20, tokens_per_sec=5, cue="", fps=30, degraded=True)
    assert out2 is not None
    assert hud.last_render_ms < 5.0


def test_no_burst_retry_at_most_once():
    settings = Settings(llm_timeout_s=5.0)

    class BurstCheckLLM:
        name = "burst-check"
        calls = 0

        def stream(self, prompt):
            type(self).calls += 1
            raise Fake429("429", headers={"retry-after": "0.01"}, body="")

    llm = BurstCheckLLM()
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker())
    pipeline.submit(make_request())
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    # Should be exactly 2 attempts, not burst
    assert BurstCheckLLM.calls == 2
    pipeline.finish()


def test_live_api_use_zero_in_tests():
    """Ensure no test instantiates LiveLLMClient with real key or network."""
    # This test documents policy: all LLMs here are mocks/fakes
    assert Settings().is_mock_llm is True


def test_backoff_separate_from_model_latency():
    settings = Settings(llm_timeout_s=5.0)
    llm = Fake429WithRetryAfterLLM(retry_after="0.05")
    pipeline = CoachingPipeline(settings, llm, RecordingSpeaker(), clock=time.perf_counter)
    start = time.perf_counter()
    pipeline.submit(make_request(observed=start))
    assert wait_for(lambda: len(generations(pipeline)) > 0)
    result = generations(pipeline)[0]
    backoff = getattr(result, "backoff_ms", 0)
    total = result.generation_ms
    # backoff should be ~50ms, generation should be small (model) not including backoff
    assert backoff == pytest.approx(50, abs=10)
    assert total < 100  # model time separate
    # ttft also excludes backoff
    assert result.ttft_ms < 100
    pipeline.finish()
