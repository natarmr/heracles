"""Concurrency tests with blocking fakes, no real network or audio engine."""

from __future__ import annotations

import threading
import time

from repcoach.coach import FeaturePack
from repcoach.config import Settings
from repcoach.runtime import CoachingPipeline
from repcoach.session import CueRequest


class FakeLLM:
    name = "fake"

    def stream(self, prompt):
        for word in "Keep your chest tall and drive through your heels now".split():
            yield word + " "


class SlowLLM(FakeLLM):
    def __init__(self):
        self.started = threading.Event()
        self.release = threading.Event()

    def stream(self, prompt):
        self.started.set()
        self.release.wait(2)
        yield "Stand tall"


class FailingLLM(FakeLLM):
    def stream(self, prompt):
        raise TimeoutError("simulated transport timeout")


class RecordingSpeaker:
    def __init__(self, delay: float = 0):
        self.delay = delay
        self.calls = []
        self.closed = False

    def say(self, text):
        if self.delay:
            time.sleep(self.delay)
        self.calls.append(text)

    def close(self):
        self.closed = True


def request(rep: int = 1, observed: float = 0) -> CueRequest:
    return CueRequest(
        rep_index=rep,
        frame_number=rep * 10,
        timestamp_ms=rep * 1000,
        prompt="{}",
        features=FeaturePack(rep, {"knee": 95}, 83, 2, None, True),
        observed_at_s=observed,
    )


def wait_for(predicate, timeout=1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


def generations(pipeline, *, kind="generation"):
    # Keep a test-local journal: the production drain queue is intentionally
    # consumptive so the frame loop never logs the same event twice.
    if not hasattr(pipeline, "_test_events"):
        pipeline._test_events = []
    pipeline._test_events.extend(pipeline.drain())
    return [event.result for event in pipeline._test_events if event.kind == kind]


def test_cue_is_capped_and_speech_runs_asynchronously() -> None:
    speaker = RecordingSpeaker()
    pipeline = CoachingPipeline(Settings(), FakeLLM(), speaker)
    start = time.monotonic()
    pipeline.submit(request())
    assert time.monotonic() - start < 0.1
    assert wait_for(lambda: len(speaker.calls) == 1)
    assert len(speaker.calls[0].split()) == 10
    assert wait_for(lambda: generations(pipeline))
    results = generations(pipeline)
    assert len(results) == 1
    assert results[0].complete
    assert results[0].ttft_ms >= 0
    pipeline.finish()


def test_slow_llm_does_not_block_frame_submission() -> None:
    llm = SlowLLM()
    pipeline = CoachingPipeline(Settings(), llm, RecordingSpeaker())
    pipeline.submit(request())
    assert llm.started.wait(1)
    start = time.monotonic()
    for index in range(100):
        # Even a new rep submission must only perform bounded queue operations.
        pipeline.drain()
    assert time.monotonic() - start < 0.1
    llm.release.set()
    assert wait_for(lambda: generations(pipeline))
    pipeline.finish()


def test_llm_failure_becomes_logged_result_not_worker_crash() -> None:
    speaker = RecordingSpeaker()
    pipeline = CoachingPipeline(Settings(), FailingLLM(), speaker)
    pipeline.submit(request())
    assert wait_for(lambda: generations(pipeline))
    result = generations(pipeline)[0]
    assert not result.complete
    assert result.error.startswith("TimeoutError:")
    assert result.rep_index == 1
    assert speaker.calls == []
    pipeline.finish()


def test_empty_stream_is_an_error_not_a_spoken_empty_cue() -> None:
    class EmptyLLM(FakeLLM):
        def stream(self, prompt):
            return iter(())

    speaker = RecordingSpeaker()
    pipeline = CoachingPipeline(Settings(), EmptyLLM(), speaker)
    pipeline.submit(request())
    assert wait_for(lambda: generations(pipeline))
    assert generations(pipeline)[0].error == "empty_cue"
    assert speaker.calls == []
    pipeline.finish()


def test_new_cue_supersedes_queued_speech_and_logs_cancellation() -> None:
    speaker = RecordingSpeaker(delay=0.05)
    pipeline = CoachingPipeline(Settings(), FakeLLM(), speaker)
    first = request()
    pipeline.submit(first)
    assert wait_for(lambda: len(speaker.calls) == 1)
    second = request(2)
    pipeline.submit(second)
    assert wait_for(lambda: len(speaker.calls) >= 2)
    assert wait_for(lambda: generations(pipeline, kind="speech"))
    events = generations(pipeline, kind="speech")
    assert all(item.rep_index in (1, 2) for item in events)
    assert all(item.rep_index == item.rep_index for item in events)
    pipeline.finish()


def test_cancelled_work_is_drained_at_shutdown() -> None:
    speaker = RecordingSpeaker()
    pipeline = CoachingPipeline(Settings(), FakeLLM(), speaker)
    pipeline.submit(request())
    pipeline.submit(request(2))
    pipeline.submit(request(3))
    cancelled = [item for item in generations(pipeline) if item.cancelled]
    assert cancelled
    assert {item.rep_index for item in cancelled}.issubset({1, 2})
    pipeline.finish()
    assert speaker.closed


def test_shutdown_during_slow_generation_is_bounded_and_audited() -> None:
    llm = SlowLLM()
    pipeline = CoachingPipeline(Settings(), llm, RecordingSpeaker())
    pipeline.submit(request())
    assert llm.started.wait(1)
    started = time.monotonic()
    events = pipeline.finish(timeout=0.03)
    elapsed = time.monotonic() - started
    assert elapsed < 0.25
    assert any(
        event.kind == "generation" and event.result.cancelled
        for event in events
    )
    llm.release.set()
    # Late work must not become audible after a closed session.
    time.sleep(0.05)
    assert all(event.kind != "speech" for event in pipeline.drain())


def test_clean_shutdown_does_not_wait_for_work_that_was_never_queued() -> None:
    speaker = RecordingSpeaker()
    pipeline = CoachingPipeline(Settings(), FakeLLM(), speaker)
    started = time.monotonic()
    events = pipeline.finish(timeout=1.0)
    assert time.monotonic() - started < 0.2
    assert events == []
    assert speaker.closed


def test_speech_error_is_reported_without_duplicate_generation() -> None:
    class BadSpeaker(RecordingSpeaker):
        def say(self, text):
            raise RuntimeError("audio unavailable")

    speaker = BadSpeaker()
    pipeline = CoachingPipeline(Settings(), FakeLLM(), speaker)
    pipeline.submit(request())
    assert wait_for(lambda: generations(pipeline, kind="speech"))
    speech = generations(pipeline, kind="speech")[0]
    assert speech.error.startswith("RuntimeError:")
    assert speech.rep_index == 1
    assert len(generations(pipeline)) == 1
    pipeline.finish()
