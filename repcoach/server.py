"""FastAPI control surface for an agent platform (OpenClaw) — STUB.

Milestone 6 will wire these endpoints to a live session:

* ``POST /start``  — begin a session (optional video source)
* ``POST /stop``   — end the session and flush logs
* ``GET  /status`` — current state, rep count, recent latency numbers
* ``GET  /summary``— stats from the session JSONL

FastAPI is imported lazily so importing this module never requires the server
dependencies. All routes currently return 501 with an explicit TODO marker.

TODO(impl): add a session manager, auth, and a websocket for live HUD state.
"""

from __future__ import annotations

from typing import Any


def create_app() -> Any:
    """Build the FastAPI app (stub routes only)."""
    try:
        from fastapi import FastAPI
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("fastapi is required for the control server") from exc

    app = FastAPI(title="RepCoach", version="0.0.1")
    not_ready = {"status": "not_implemented", "detail": "milestone 6"}

    @app.post("/start")
    def start() -> dict[str, Any]:
        # TODO(impl): create SessionRunner in a background thread.
        return not_ready

    @app.post("/stop")
    def stop() -> dict[str, Any]:
        # TODO(impl): signal the runner to stop and join the thread.
        return not_ready

    @app.get("/status")
    def status() -> dict[str, Any]:
        # TODO(impl): report session state + rolling latency stats.
        return not_ready

    @app.get("/summary")
    def summary() -> dict[str, Any]:
        # TODO(impl): read logs/ via metrics.summarize().
        return not_ready

    return app
