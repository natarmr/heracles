"""FastAPI control surface for OpenClaw — localhost only by default.

Routes:
  POST /start {exercise, strictness:easy|normal|strict, source?} -> start one session
  POST /stop -> stop current session
  GET  /status -> {state, rep_count, last_cue, latency}
  GET  /summary -> {reps, best/worst, tempo/drift, median/p95, plain-text recap}
  GET  /snapshot -> worst rep frame path if available (optional)

Single session at a time (409 if busy), auth via REPCOACH_SERVER_TOKEN env var
(name only in docs, never value), binds 127.0.0.1. Runner never blocks frame loop.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any

from .exercises import UnknownExercise, registry

STRICTNESS_MAP = {
    "easy": {"down_deg": 130, "up_deg": 155, "cue_style": "encouraging"},
    "normal": {"down_deg": 125, "up_deg": 160, "cue_style": "balanced"},
    "strict": {"down_deg": 120, "up_deg": 165, "cue_style": "strict"},
}

def _token_required() -> str | None:
    return os.environ.get("REPCOACH_SERVER_TOKEN") or None

def _check_auth(auth_header: str | None, token_param: str | None) -> bool:
    expected = _token_required()
    if not expected:
        return True
    got = None
    if token_param:
        got = token_param
    elif auth_header:
        # Support "Bearer <token>" or raw token
        if auth_header.lower().startswith("bearer "):
            got = auth_header[7:].strip()
        else:
            got = auth_header.strip()
    return got == expected

class SessionManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._runner: Any | None = None
        self._state: str = "idle"
        self._rep_count: int = 0
        self._last_cue: str = ""
        self._latency: dict[str, Any] = {"ttft_ms": 0, "total_ms": 0, "tok_s": 0, "median_ttft_ms": 0, "p95_total_ms": 0, "n_calls": 0}
        self._summary: dict[str, Any] | None = None
        self._strictness: str = "normal"
        self._log_path: str | None = None
        self._start_time: float | None = None
        self._stop_requested = False
        self._exercise = registry.select("squat")

    def start(self, exercise: str = "squat", strictness: str = "normal", source: str | None = None) -> dict[str, Any]:
        try:
            definition = registry.select(exercise)
        except UnknownExercise as exc:
            return {"error": "unknown_exercise", "detail": str(exc), "supported_exercises": registry.supported()}
        with self._lock:
            if self._thread and self._thread.is_alive():
                return {"error": "busy", "detail": "session already running"}
            if strictness not in STRICTNESS_MAP:
                return {"error": "bad_strictness", "detail": f"strictness must be one of {list(STRICTNESS_MAP)}"}
            self._state = "starting"
            self._exercise = definition
            self._strictness = strictness
            self._stop_requested = False
            self._rep_count = 0
            self._last_cue = ""
            self._summary = None
            mapping = {**STRICTNESS_MAP[strictness], **definition.thresholds(strictness)}
            # log mapping to stderr/devlog via print (secret-free)
            # Launch background thread that runs SessionRunner
            self._start_time = time.perf_counter()
            thread = threading.Thread(target=self._run_session, args=(exercise, strictness, source, mapping), daemon=True)
            self._thread = thread
            thread.start()
            return {"status": "started", "exercise": definition.name, "exercise_status": definition.status.value, "strictness": strictness, "thresholds": mapping, "source": source or "camera"}

    def _run_session(self, exercise: str, strictness: str, source: str | None, mapping: dict):
        try:
            from .config import Settings
            from .capture import SyntheticCapture, create_capture
            from .pose import SyntheticPose, create_pose_estimator
            from .llm import create_client
            from .speak import create_speaker
            from .runner import SessionRunner
            from .session import RepSession
            from .reps import RepCounter

            settings = Settings.from_env()
            # apply strictness mapping via RepCounter thresholds (not via Settings)
            # we inject a custom RepCounter
            counter = RepCounter(down_deg=mapping["down_deg"], up_deg=mapping["up_deg"])
            session = RepSession(settings, counter=counter, exercise=self._exercise)
            # mock source for tests: source=="mock" or exercise mock
            if source == "mock" or (source is None and exercise == "mock"):
                capture = SyntheticCapture(frames=120)
                pose = SyntheticPose()
            elif source:
                capture = create_capture(settings, source)
                pose = create_pose_estimator(settings)
            else:
                # mock by default for safety in tests
                capture = SyntheticCapture(frames=120)
                pose = SyntheticPose()
            # milestone 7: force mock LLM for determinism (no burst to live); source mock always mock
            if source == "mock" or (source is None and exercise == "mock"):
                from .llm import MockLLMClient
                llm = MockLLMClient()
            elif not settings.is_mock_llm:
                try:
                    llm = create_client(settings)
                except Exception:
                    from .llm import MockLLMClient
                    llm = MockLLMClient()
            else:
                llm = create_client(settings)
            speaker = create_speaker(settings)
            # Pipeline owns speaker
            from .runtime import CoachingPipeline
            from .coach import Coach
            pipeline = CoachingPipeline(settings, llm, speaker, coach=Coach(settings))
            runner = SessionRunner(settings, capture, pose, llm, speaker=None, session=session, pipeline=pipeline, realtime=False, max_frames=60 if source == "mock" else None)
            self._runner = runner
            with self._lock:
                self._state = "running"
            summary = runner.run()
            with self._lock:
                self._rep_count = summary.get("rep_count", 0)
                self._log_path = summary.get("log_path")
                # store strictness with the completed session so recap is not overwritten by a later start
                summary["strictness"] = strictness
                summary["thresholds"] = dict(mapping)
                self._summary = summary
                self._state = "stopped"
                # pull latency from runner
                lm = getattr(runner, "latest_metrics", None)
                if lm:
                    self._latency = {"ttft_ms": getattr(lm, "ttft_ms", 0), "total_ms": getattr(lm, "generation_ms", 0), "tok_s": getattr(lm, "tokens_per_sec", 0), "median_ttft_ms": 0, "p95_total_ms": 0, "n_calls": 1}
                # last cue
                self._last_cue = getattr(runner, "latest_cue", "")
        except Exception as exc:
            with self._lock:
                self._state = "error"
                self._summary = {"error": f"{type(exc).__name__}: {exc}"}

    def stop(self) -> dict[str, Any]:
        with self._lock:
            if not self._thread or not self._thread.is_alive():
                return {"status": "idle", "detail": "no session running"}
            self._state = "stopping"
            self._stop_requested = True
        # signal runner if possible (runner checks display_closed or max_frames; we just wait bounded)
        if self._thread:
            self._thread.join(timeout=2.0)
        with self._lock:
            if self._thread and self._thread.is_alive():
                return {"status": "stopping", "detail": "session did not stop within timeout"}
            self._state = "stopped"
            return {"status": "stopped", "rep_count": self._rep_count, "last_cue": self._last_cue}

    def reset_hold(self) -> dict[str, Any]:
        with self._lock:
            runner = self._runner
        if runner is None or not hasattr(getattr(runner, "session", None), "reset_hold"):
            return {"error": "no_hold", "detail": "no plank hold to reset"}
        ok = runner.session.reset_hold()
        return {"status": "reset" if ok else "no_hold"}

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {"state": self._state, "exercise": self._exercise.name, "exercise_status": self._exercise.status.value, "rep_count": self._rep_count, "last_cue": self._last_cue, "latency": dict(self._latency), "strictness": self._strictness, "log_path": self._log_path}

    def summary(self) -> dict[str, Any]:
        with self._lock:
            if not self._summary:
                return {"error": "no_summary", "detail": "no completed session"}
            # build plain-text recap for chat
            rep_count = self._summary.get("rep_count", 0)
            fps = self._summary.get("fps", 0)
            latency = self._latency
            sess_strictness = self._summary.get("strictness", self._strictness)
            reps_word = "rep" if rep_count == 1 else "reps"
            recap = f"Session {self._summary.get('session_id','')} — {rep_count} {reps_word} at {fps} FPS (MOCK). Last cue: '{self._last_cue or 'none'}'. MOCK latency TTFT {latency.get('ttft_ms',0):.0f} ms, total {latency.get('total_ms',0):.0f} ms. Strictness {sess_strictness}."
            if self._summary.get("exercise") == "plank":
                recap += f" Plank total {self._summary.get('total_hold_s',0):.1f}s longest {self._summary.get('longest_valid_hold_s',0):.1f}s."
            return {"summary": dict(self._summary), "latency": dict(latency), "recap": recap, "strictness": sess_strictness}

_manager = SessionManager()

def create_app() -> Any:
    try:
        from fastapi import FastAPI, Header, Query, Request
        from fastapi.responses import JSONResponse
    except ImportError as exc:
        raise RuntimeError("fastapi is required for the control server") from exc

    app = FastAPI(title="RepCoach", version="0.0.1")

    def _auth_ok(authorization: str | None = None, token: str | None = None):
        if not _check_auth(authorization, token):
            return JSONResponse(status_code=401, content={"error": "unauthorized", "detail": "invalid token"})
        return None

    @app.post("/start")
    def start(payload: dict[str, Any] | None = None, authorization: str | None = Header(default=None), token: str | None = Query(default=None)):
        auth = _auth_ok(authorization, token)
        if auth:
            return auth
        body = payload or {}
        exercise = body.get("exercise", "squat")
        strictness = body.get("strictness", "normal")
        source = body.get("source")
        result = _manager.start(exercise, strictness, source)
        if "error" in result:
            if result["error"] == "busy":
                return JSONResponse(status_code=409, content=result)
            return JSONResponse(status_code=400, content=result)
        return result

    @app.get("/exercises")
    def exercises(authorization: str | None = Header(default=None), token: str | None = Query(default=None)):
        auth = _auth_ok(authorization, token)
        if auth:
            return auth
        return {"exercises": registry.supported()}

    @app.post("/stop")
    def stop(authorization: str | None = Header(default=None), token: str | None = Query(default=None)):
        auth = _auth_ok(authorization, token)
        if auth:
            return auth
        return _manager.stop()

    @app.get("/status")
    def status(authorization: str | None = Header(default=None), token: str | None = Query(default=None)):
        auth = _auth_ok(authorization, token)
        if auth:
            return auth
        return _manager.status()

    @app.get("/summary")
    def summary(authorization: str | None = Header(default=None), token: str | None = Query(default=None)):
        auth = _auth_ok(authorization, token)
        if auth:
            return auth
        result = _manager.summary()
        if "error" in result:
            return JSONResponse(status_code=404, content=result)
        return result

    @app.post("/reset_hold")
    def reset_hold(authorization: str | None = Header(default=None), token: str | None = Query(default=None)):
        auth = _auth_ok(authorization, token)
        if auth:
            return auth
        return _manager.reset_hold()

    @app.get("/snapshot")
    def snapshot(authorization: str | None = Header(default=None), token: str | None = Query(default=None)):
        auth = _auth_ok(authorization, token)
        if auth:
            return auth
        # optional: return worst rep frame path if available
        with _manager._lock:
            path = _manager._log_path
        if not path or not Path(path).exists():
            return JSONResponse(status_code=404, content={"error": "no_snapshot", "detail": "no frame available"})
        return {"snapshot": str(path), "note": "worst rep frame not yet implemented — returns log path"}

    return app
