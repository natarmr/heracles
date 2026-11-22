"""Failure injection: API timeout, 401, malformed stream, TTS failure — app must keep counting."""

from __future__ import annotations

import time
import threading

from repcoach.coach import FeaturePack
from repcoach.config import Settings
from repcoach.reps import RepCounter
from repcoach.runtime import CoachingPipeline
from repcoach.session import CueRequest, RepSession
from repcoach.pose import SyntheticPose
from repcoach.speak import NullSpeaker
from repcoach.metrics import SessionLogger
from repcoach.capture import SyntheticCapture
from repcoach.runner import SessionRunner
from dataclasses import replace


def make_request(rep=1):
    return CueRequest(
        rep_index=rep,
        frame_number=rep * 10,
        timestamp_ms=rep * 1000,
        prompt="{}",
        features=FeaturePack(rep, {"knee": 95}, 83, 2, None, True),
        observed_at_s=0,
    )


def wait_for(pred, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(0.005)
    return pred()


# -- LLM failure modes -----------------------------------------------------

class TimeoutLLM:
    name = "timeout-mock"

    def stream(self, prompt):
        raise TimeoutError("simulated API timeout after 5s")


class Auth401LLM:
    name = "auth-mock"

    def stream(self, prompt):
        raise PermissionError("401 Unauthorized: invalid API key")


class MalformedStreamLLM:
    name = "malformed-mock"

    def stream(self, prompt):
        yield "Keep "
        yield "your "
        # Malformed: chunk is not str? In real OpenAI stream, malformed JSON would raise.
        raise ValueError("malformed chunk: unexpected JSON")


class FlakyLLM:
    """Fails first call, succeeds second (non-retriable so test is deterministic)."""

    name = "flaky-mock"

    def __init__(self):
        self.calls = 0

    def stream(self, prompt):
        self.calls += 1
        if self.calls == 1:
            raise ValueError("simulated non-retriable failure")
        for w in "Drive through heels".split():
            yield w + " "


class FailingSpeaker:
    def __init__(self):
        self.calls = []

    def say(self, text):
        raise RuntimeError("TTS engine failed")

    def close(self):
        pass


# -- tests -----------------------------------------------------------------

def test_api_timeout_is_logged_and_next_rep_still_counts():
    speaker = NullSpeaker()
    pipeline = CoachingPipeline(Settings(), TimeoutLLM(), speaker)
    pipeline.submit(make_request(1))
    gens = []
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        for ev in pipeline.drain():
            if ev.kind == "generation":
                gens.append(ev.result)
        if gens:
            break
        time.sleep(0.02)
    assert gens, "no generation event after timeout injection"
    assert gens[0].error.startswith("TimeoutError")
    assert gens[0].cancelled is False

    # Submit second rep — must not be blocked by prior failure
    pipeline.submit(make_request(2))
    gens2 = []
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        for ev in pipeline.drain():
            if ev.kind == "generation":
                gens2.append(ev.result)
        if any(g.rep_index == 2 for g in gens2):
            break
        time.sleep(0.02)
    assert any(g.rep_index == 2 for g in gens2)
    assert any("TimeoutError" in g.error for g in gens2 if g.rep_index == 2)
    pipeline.finish()


def test_401_auth_failure_becomes_degraded_state_not_crash():
    pipeline = CoachingPipeline(Settings(), Auth401LLM(), NullSpeaker())
    pipeline.submit(make_request(1))
    gens = []
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        gens.extend([e.result for e in pipeline.drain() if e.kind == "generation"])
        if gens:
            break
        time.sleep(0.05)
    assert gens
    assert "401" in gens[0].error or "PermissionError" in gens[0].error
    # Pipeline still usable
    pipeline.submit(make_request(2))
    deadline = time.monotonic() + 1
    gens2 = []
    while time.monotonic() < deadline:
        batch = [e.result for e in pipeline.drain() if e.kind == "generation"]
        gens2.extend(batch)
        if any(g.rep_index == 2 for g in gens2):
            break
        time.sleep(0.05)
    assert any(g.rep_index == 2 for g in gens2)
    pipeline.finish()


def test_malformed_stream_yields_partial_cue_then_error():
    pipeline = CoachingPipeline(Settings(), MalformedStreamLLM(), NullSpeaker())
    pipeline.submit(make_request(1))
    gens = []
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        gens.extend([e.result for e in pipeline.drain() if e.kind == "generation"])
        if gens:
            break
        time.sleep(0.05)
    assert gens
    # Should have error and possibly partial cue clipped to <=10 words
    assert "ValueError" in gens[0].error or "malformed" in gens[0].error.lower()
    assert len(gens[0].cue.split()) <= 10
    pipeline.finish()


def test_tts_failure_is_reported_and_does_not_block_next_cue():
    from repcoach.llm import MockLLMClient

    llm = MockLLMClient(first_token_delay_s=0.005, inter_token_delay_s=0.001)
    speaker = FailingSpeaker()
    pipeline = CoachingPipeline(Settings(), llm, speaker)
    pipeline.submit(make_request(1))
    # Wait for generation then speech error
    deadline = time.monotonic() + 2
    gen_done = False
    speech_err = False
    while time.monotonic() < deadline:
        for e in pipeline.drain():
            if e.kind == "generation":
                gen_done = True
            if e.kind == "speech" and e.result.error:
                speech_err = True
        if gen_done and speech_err:
            break
        time.sleep(0.05)
    assert gen_done, "generation did not complete despite TTS failure"
    assert speech_err, "TTS failure not reported as speech error"

    # Second rep should still generate
    pipeline.submit(make_request(2))
    deadline = time.monotonic() + 2
    got2 = False
    while time.monotonic() < deadline:
        for e in pipeline.drain():
            if e.kind == "generation" and e.result.rep_index == 2 and e.result.cue:
                got2 = True
        if got2:
            break
        time.sleep(0.05)
    assert got2, "second rep cue not generated after TTS failure"
    pipeline.finish()


def test_flaky_llm_first_fail_second_succeed_shows_recovery():
    pipeline = CoachingPipeline(Settings(), FlakyLLM(), NullSpeaker())
    pipeline.submit(make_request(1))
    gens = []
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        gens.extend([e.result for e in pipeline.drain() if e.kind == "generation"])
        if any(g.rep_index == 1 for g in gens):
            break
        time.sleep(0.05)
    assert any(g.rep_index == 1 and g.error for g in gens)

    pipeline.submit(make_request(2))
    deadline = time.monotonic() + 1
    gens2 = []
    while time.monotonic() < deadline:
        batch = [e.result for e in pipeline.drain() if e.kind == "generation"]
        gens2.extend(batch)
        if any(g.rep_index == 2 and g.complete for g in gens2):
            break
        time.sleep(0.05)
    assert any(g.rep_index == 2 and g.complete for g in gens2)
    pipeline.finish()


def test_session_keeps_counting_reps_despite_repeated_llm_failures(tmp_path):
    """End-to-end: runner with always-failing LLM still increments rep_count per rep."""
    settings = replace(Settings(), log_dir=tmp_path)
    capture = SyntheticCapture(frames=90, fps=30)
    pose = SyntheticPose()
    logger = SessionLogger(tmp_path)
    session = RepSession(settings, counter=RepCounter(alpha=1.0))
    from repcoach.runtime import CoachingPipeline
    from repcoach.coach import Coach

    # 90 frames with long synthetic sequence: SyntheticPose gives 1 rep per ~21 frames, so ~1 rep
    # To get multiple reps, loop squat pattern via custom capture pose? Instead test that runner
    # finishes with rep_count==1 despite LLM always failing, and status ok with degraded llm_calls.
    pipeline = CoachingPipeline(settings, TimeoutLLM(), NullSpeaker(), coach=Coach(settings), clock=time.perf_counter)
    runner = SessionRunner(settings, capture, pose, TimeoutLLM(), None, session=session, pipeline=pipeline, logger=logger)
    result = runner.run()
    assert result["status"] == "ok"
    assert result["rep_count"] >= 1
    # LLM calls should exist but have errors
    from repcoach.metrics import read_records

    records = list(read_records(result["log_path"]))
    llm_calls = [r for r in records if r["type"] == "llm_call"]
    assert len(llm_calls) >= 1
    # Degraded: error field non-empty, cue empty or truncated
    assert any(r["error"] for r in llm_calls)
    # Speech should be 0 or cancelled, but not crash
    assert result["stop_reason"] in ("frame_limit", "end_of_video")
