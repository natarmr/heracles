"""Adapter lifecycle and synchronous video loop for milestone 5.

No OpenCV window is required: headless video is the normal CLI/default. The
optional ``display`` callback is injected by ``main.py`` for a deliberate local
GUI demonstration. Capture, pose, cue generation and speech are cleaned up on
all exit paths, including Ctrl-C and initialization failures.
"""

from __future__ import annotations

import time
from typing import Callable

from .capture import Capture
from .llm import LLMClient
from .metrics import SessionLogger
from .pose import PoseEstimator
from .runtime import CoachingPipeline, PipelineEvent, SpeechResult
from .session import CueResult, RepSession
from .ui import HUD


class SessionRunner:
    """Run capture -> pose -> rep state -> asynchronous coaching and logging."""

    def __init__(
        self,
        settings,
        capture: Capture,
        pose: PoseEstimator,
        llm: LLMClient,
        speaker,
        *,
        session: RepSession | None = None,
        pipeline: CoachingPipeline | None = None,
        logger: SessionLogger | None = None,
        hud: HUD | None = None,
        display: Callable | None = None,
        realtime: bool = False,
        max_frames: int | None = None,
        allow_empty: bool = False,
        on_cue: Callable[[str], None] | None = None,
    ) -> None:
        self.settings = settings
        self.capture = capture
        self.pose = pose
        self.session = session if session is not None else RepSession(settings)
        self.pipeline = pipeline if pipeline is not None else CoachingPipeline(
            settings, llm, speaker, coach=self.session.coach, clock=time.perf_counter
        )
        self.logger = logger if logger is not None else SessionLogger(settings.log_dir)
        self.hud = hud if hud is not None else HUD(settings.hud)
        self.display = display
        self.realtime = realtime
        self.max_frames = max_frames
        self.allow_empty = allow_empty
        self.on_cue = on_cue
        self.latest_cue = ""
        self.latest_metrics = CueResult(0, 0, 0)
        self._fps = 0.0
        self.frames_read = 0
        self.processed_frames = 0
        self.stop_reason = "end_of_video"
        self.speech_results: list[SpeechResult] = []

    def run(self) -> dict:
        """Process frames until end-of-source, frame cap or injected stop.

        Exceptions in pose/angle/rep processing are fatal session errors: they
        emit a lifecycle record, release resources and return a failed summary
        instead of quietly continuing with misleading angles.
        """
        wall_started = time.perf_counter()
        next_frame_deadline = wall_started
        status = "ok"
        error = ""
        try:
            while self.max_frames is None or self.frames_read < self.max_frames:
                frame = self.capture.read()
                if frame is None:
                    break
                self.frames_read += 1
                # Capture timestamp is taken before pose work and used only for
                # MediaPipe VIDEO ordering. Frame pacing is optional for files.
                timestamp_ms = self.session.last_timestamp_ms + max(
                    1, round(1000 / max(self.capture.fps, 1))
                )
                landmarks = self.pose.estimate(frame, timestamp_ms=timestamp_ms)
                result = self.session.process_frame(
                    landmarks, timestamp_ms=timestamp_ms
                )
                self.processed_frames += 1
                if result.rep is not None:
                    self.logger.log_rep(
                        result.rep.rep_index,
                        angles=result.rep.angles,
                        depth=result.rep.depth_deg,
                        tempo_s=result.rep.tempo_s,
                        drift=result.rep.drift_deg,
                        valid=result.rep.valid,
                        frame_number=result.frame_number,
                        bottom_angle_deg=result.rep.bottom_angle_deg,
                        stand_angle_deg=result.rep.stand_angle_deg,
                    )
                    self.latest_cue = ""
                if result.cue_request is not None:
                    self.pipeline.submit(result.cue_request)
                self._consume_events(self.pipeline.drain())

                elapsed = max(time.perf_counter() - wall_started, 1e-9)
                self._fps = self.frames_read / elapsed
                rendered = self.hud.render(
                    frame,
                    rep_count=self.session.rep_count,
                    ttft_ms=self.latest_metrics.ttft_ms,
                    latency_ms=self.latest_metrics.generation_ms,
                    tokens_per_sec=self.latest_metrics.tokens_per_sec,
                    cue=self.latest_cue,
                    fps=self._fps,
                )
                if self.display is not None and self.display(rendered) is False:
                    self.stop_reason = "display_closed"
                    break
                if self.realtime and self.capture.fps > 0:
                    next_frame_deadline += 1 / self.capture.fps
                    time.sleep(max(0.0, next_frame_deadline - time.perf_counter()))
            else:
                self.stop_reason = "frame_limit"
        except KeyboardInterrupt:
            self.stop_reason = "interrupted"
            status = "stopped"
        except Exception as exc:
            status = "error"
            error = f"{type(exc).__name__}: {exc}"
            self.stop_reason = "component_error"
        finally:
            if status == "ok" and self.frames_read == 0 and not self.allow_empty:
                status = "error"
                error = "empty_video_source"
                self.stop_reason = "no_frames"
            # A finite deadline protects video cleanup from a blocked LLM/TTS.
            self._consume_events(self.pipeline.finish(timeout=1.0))
            try:
                self.pose.close()
            except Exception as exc:
                error = self._cleanup_error(error, exc)
                status = "error"
            try:
                self.capture.release()
            except Exception as exc:
                error = self._cleanup_error(error, exc)
                status = "error"
            self.logger.log_event(
                "session_end", status=status, stop_reason=self.stop_reason,
                frames_read=self.frames_read, frames_with_pose=self.session.frames_with_pose,
                rep_count=self.session.rep_count, error=error,
            )
        summary = self.summary()
        summary.update(status=status, error=error)
        return summary

    def _consume_events(self, events: list[PipelineEvent]) -> None:
        for event in events:
            if event.kind == "generation":
                assert isinstance(event.result, CueResult)
                result = event.result
                self.latest_metrics = result
                self.logger.log_llm_call(
                    result.rep_index,
                    # The immutable prompt is correlated by its rep request;
                    # no user text or key is reconstructed at completion time.
                    prompt_chars=0,
                    ttft_ms=result.ttft_ms,
                    total_ms=result.generation_ms,
                    tokens=result.tokens,
                    cue=result.cue,
                    model=result.model,
                    error=result.error,
                    cancelled=result.cancelled,
                    frame_number=result.frame_number,
                    frame_to_ttft_ms=result.frame_to_ttft_ms,
                    status=(
                        "cancelled" if result.cancelled
                        else "error" if result.error else "generated"
                    ),
                )
                if result.cue:
                    self.latest_cue = result.cue
                    if self.on_cue is not None:
                        self.on_cue(result.cue)
            elif event.kind == "speech":
                assert isinstance(event.result, SpeechResult)
                result = event.result
                self.speech_results.append(result)
                self.logger.log_event(
                    "speech", rep_index=result.rep_index, cue=result.cue,
                    queue_wait_ms=round(result.wait_ms, 2),
                    total_ms=round(result.total_ms, 2),
                    error=result.error, cancelled=result.cancelled,
                    status=(
                        "cancelled" if result.cancelled
                        else "error" if result.error else "spoken"
                    ),
                )

    @staticmethod
    def _cleanup_error(existing: str, exc: Exception) -> str:
        text = f"cleanup_{type(exc).__name__}: {exc}"
        return f"{existing}; {text}" if existing else text

    def summary(self) -> dict:
        """Return JSON-serializable, secret-free session facts."""
        return {
            "session_id": self.logger.session_id,
            "log_path": str(self.logger.path),
            "frames_read": self.frames_read,
            "frames_with_pose": self.session.frames_with_pose,
            "rep_count": self.session.rep_count,
            "fps": round(self._fps, 2),
            "stop_reason": self.stop_reason,
            "speech_count": sum(1 for item in self.speech_results if not item.error and not item.cancelled),
            "speech_errors": sum(1 for item in self.speech_results if item.error),
        }
