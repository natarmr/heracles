"""Adapter lifecycle and synchronous video loop for milestone 5.

No OpenCV window is required: headless video is the normal CLI/default. The
optional ``display`` callback is injected by ``main.py`` for a deliberate local
GUI demonstration. Capture, pose, cue generation and speech are cleaned up on
all exit paths, including Ctrl-C and initialization failures.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

from .capture import Capture
from .coach import local_faults
from .contract import CueState, HudState, Joints, Landmark, LastRep, LatencyState, RepState, SessionInfo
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
        record_state_path: str | Path | None = None,
        latest_state: Any | None = None,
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
        self.record_state_path = Path(record_state_path) if record_state_path else None
        self.latest_state = latest_state
        self.latest_cue = ""
        self.latest_metrics = CueResult(0, 0, 0)
        self._latest_alerts: list[str] = []
        self._alert_file: Path | None = None
        self._alert_events: list[dict] = []
        self._alert_hold = 0
        self._fps = 0.0
        self.frames_read = 0
        self.processed_frames = 0
        self.stop_reason = "end_of_video"
        self.speech_results: list[SpeechResult] = []
        self._wall_started = 0.0
        self._hud_state_count = 0
        if self.record_state_path is not None:
            self.record_state_path.parent.mkdir(parents=True, exist_ok=True)
            self.record_state_path.write_text("", encoding="utf-8")
        try:
            takes_dir = Path("takes")
            takes_dir.mkdir(parents=True, exist_ok=True)
            self._alert_file = takes_dir / f"take_{self.logger.session_id}.alerts.jsonl"
            self._alert_file.write_text("", encoding="utf-8")
        except Exception:
            self._alert_file = None

    def run(self) -> dict:
        """Process frames until end-of-source, frame cap or injected stop.

        Exceptions in pose/angle/rep processing are fatal session errors: they
        emit a lifecycle record, release resources and return a failed summary
        instead of quietly continuing with misleading angles.
        """
        wall_started = time.perf_counter()
        self._wall_started = wall_started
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
                # local fault alerts (no LLM, immediate)
                try:
                    tl = None
                    if getattr(result, 'angles', None) and isinstance(result.angles, dict):
                        tl = result.angles.get('torso_lean_deg')
                    fl = local_faults(result.angles if getattr(result, 'angles', None) else {}, torso_lean_deg=tl, rep_event=None)
                    rep_faults: list[str] = []
                    if getattr(result, 'rep', None) is not None:
                        rep_faults = local_faults(result.angles, torso_lean_deg=tl, rep_event=result.rep)
                        rep_faults = [f for f in rep_faults if 'shallow' in f or 'tempo' in f]
                    alerts = list(dict.fromkeys(fl + rep_faults))
                    if alerts:
                        self._latest_alerts = alerts
                        self._alert_hold = 36
                    else:
                        if getattr(self, '_alert_hold', 0) > 0:
                            self._alert_hold -= 1
                            if self._alert_hold == 0:
                                self._latest_alerts = []
                    if alerts:
                        for a in alerts:
                            evt = {"type": "alert", "frame_idx": self.frames_read, "timestamp_ms": timestamp_ms, "alert": a, "angles": dict(result.angles) if result.angles else {}, "rep_index": getattr(result.rep, 'rep_index', None) if getattr(result, 'rep', None) else None}
                            self.logger.log_event("alert", frame_idx=self.frames_read, timestamp_ms=timestamp_ms, alert=a, angles=dict(result.angles) if result.angles else {}, rep_index=evt["rep_index"])
                            self._alert_events.append(evt)
                            if self._alert_file is not None:
                                try:
                                    with self._alert_file.open("a", encoding="utf-8") as fh:
                                        fh.write(json.dumps(evt, sort_keys=True) + "\n")
                                except Exception:
                                    pass
                except Exception:
                    pass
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
                hud_state = self._publish_hud_state(landmarks, result)

                elapsed = max(time.perf_counter() - wall_started, 1e-9)
                self._fps = self.frames_read / elapsed
                try:
                    if hud_state is not None:
                        rendered = self.hud.render(frame, hud_state)
                    else:
                        rendered = self.hud.render(
                            frame,
                            rep_count=self.session.rep_count,
                            ttft_ms=self.latest_metrics.ttft_ms,
                            latency_ms=self.latest_metrics.generation_ms,
                            tokens_per_sec=self.latest_metrics.tokens_per_sec,
                            cue=self.latest_cue,
                            fps=self._fps,
                        )
                except Exception:
                    rendered = frame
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
                # Graceful degradation telemetry: backoff separate from model latency,
                # 429 body snippet (redacted) and headers logged, capped Retry-After.
                backoff_ms = getattr(result, "backoff_ms", 0.0)
                retry_after_s = getattr(result, "retry_after_s", None)
                body_snippet = getattr(result, "error_body_snippet", "")
                err_headers = getattr(result, "error_headers", {})
                status_code = getattr(result, "status_code", None)
                self.logger.log_llm_call(
                    result.rep_index,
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
                    backoff_ms=round(float(backoff_ms), 2),
                    retry_after_s=retry_after_s,
                    error_body_snippet=body_snippet[:200] if isinstance(body_snippet, str) else "",
                    error_headers=dict(err_headers) if isinstance(err_headers, dict) else {},
                    status_code=status_code,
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

    def _publish_hud_state(self, landmarks: Any | None, result: Any) -> Any | None:
        """Build HudState for this frame and publish to thread-safe holder + JSONL."""
        try:
            t = time.perf_counter() - self._wall_started
            fps = self._fps or float(getattr(self.capture, 'fps', 30) or 30)
            lm_list: list[Landmark] = []
            if landmarks is not None:
                try:
                    if len(landmarks) == 33:
                        for lm in landmarks:
                            x = float(getattr(lm, 'x', lm[0] if isinstance(lm, (list, tuple)) else 0.5))
                            y = float(getattr(lm, 'y', lm[1] if isinstance(lm, (list, tuple)) else 0.5))
                            v = float(getattr(lm, 'visibility', getattr(lm, 'z', 0.9)))
                            v = max(0.0, min(1.0, v if 0 <= v <= 1 else 0.9))
                            x = max(0.0, min(1.0, x))
                            y = max(0.0, min(1.0, y))
                            lm_list.append(Landmark(x=x, y=y, visibility=v))
                except Exception:
                    lm_list = []
            joints = Joints()
            if getattr(result, 'angles', None):
                ang = result.angles
                joints = Joints(
                    knee_angle=ang.get('knee'),
                    hip_angle=ang.get('hip'),
                    torso_lean_deg=ang.get('torso_lean_deg'),
                )
            phase = "standing"
            try:
                phase_map = {"up": "standing", "down": "bottom"}
                phase = phase_map.get(getattr(self.session.counter, 'state', 'up'), "standing")
                if result.rep is not None:
                    phase = "standing"
            except Exception:
                pass
            last_rep = None
            if getattr(self.session.counter, 'count', 0) > 0 and getattr(result, 'rep', None) is not None:
                r = result.rep
                try:
                    last_rep = LastRep(index=r.rep_index, depth_deg=float(r.depth_deg), tempo_s=float(r.tempo_s), drift_deg=float(r.drift_deg or 0.0), form_score=85.0 if r.valid else 45.0)
                except Exception:
                    last_rep = None
            elif getattr(self.session, 'rep_history', None):
                try:
                    hist = self.session.rep_history[-1]
                    last_rep = LastRep(index=hist.rep_index, depth_deg=float(hist.depth_deg), tempo_s=float(hist.tempo_s), drift_deg=float(hist.drift_deg or 0.0), form_score=85.0 if hist.valid else 45.0)
                except Exception:
                    last_rep = None
            rep_state = RepState(count=self.session.rep_count, phase=phase, last=last_rep)
            cue_state = CueState(text=self.latest_cue, state="final" if self.latest_cue else "idle", age_ms=0.0)
            mode = "mock" if self.settings.is_mock_llm else "live"
            n_calls_val = 1 if (self.latest_metrics.cue or self.latest_metrics.error) else 0
            latency = LatencyState(mode=mode, ttft_ms=float(self.latest_metrics.ttft_ms or 0), total_ms=float(self.latest_metrics.generation_ms or 0), tok_s=float(self.latest_metrics.tokens_per_sec or 0), median_ttft_ms=float(self.latest_metrics.ttft_ms or 0), p95_total_ms=float(self.latest_metrics.generation_ms or 0), n_calls=n_calls_val)
            # degraded flag: last LLM call failed (error present) -> HUD shows pill
            try:
                is_degraded = bool(self.latest_metrics.error)
                object.__setattr__(latency, "degraded", is_degraded)
                # also expose failures count for backwards compat
                object.__setattr__(latency, "failures", 1 if is_degraded else 0)
                if is_degraded:
                    object.__setattr__(latency, "error", self.latest_metrics.error)
            except Exception:
                pass
            session_info = SessionInfo(id=self.logger.session_id, exercise="squat", source="camera")
            try:
                src = self.settings.source
                if src:
                    session_info = SessionInfo(id=self.logger.session_id, exercise="squat", source="file")
                elif getattr(self.capture, '_frames', None) is not None:
                    session_info = SessionInfo(id=self.logger.session_id, exercise="squat", source="mock")
                else:
                    session_info = SessionInfo(id=self.logger.session_id, exercise="squat", source="camera")
            except Exception:
                pass
            state = HudState(t=round(t,3), frame_idx=self.frames_read, fps=float(fps), session=session_info, landmarks=lm_list, joints=joints, rep=rep_state, cue=cue_state, latency=latency)
            try:
                alerts = list(getattr(self, '_latest_alerts', []) or [])
                object.__setattr__(state, 'alerts', alerts)
            except Exception:
                pass
            if self.latest_state is not None:
                try:
                    self.latest_state.set(state)
                except Exception:
                    pass
            if self.record_state_path is not None:
                try:
                    d = asdict(state)
                    try:
                        d['alerts'] = list(getattr(state, 'alerts', []))
                    except Exception:
                        d['alerts'] = []
                    line = json.dumps(d, sort_keys=True)
                    with self.record_state_path.open("a", encoding="utf-8") as fh:
                        fh.write(line + "\n")
                except Exception:
                    pass
            self._hud_state_count += 1
            return state
        except Exception:
            return None

    @staticmethod
    def _cleanup_error(existing: str, exc: Exception) -> str:
        text = f"cleanup_{type(exc).__name__}: {exc}"
        return f"{existing}; {text}" if existing else text

    def summary(self) -> dict:
        """Return JSON-serializable, secret-free session facts."""
        base = {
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
        try:
            base["alert_count"] = len(getattr(self, '_alert_events', []))
            if getattr(self, '_alert_file', None) is not None:
                base["alerts_path"] = str(self._alert_file)
            base["degraded"] = bool(self.latest_metrics.error)
        except Exception:
            pass
        return base
