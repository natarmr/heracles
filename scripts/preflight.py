#!/usr/bin/env python3
"""Pre-flight checklist before demo: camera, model, env, TTS, API, server.

Checks (trimmed M8 spec):
  1. camera 0 opens (cv2.VideoCapture)
  2. pose model file present (models/pose_landmarker_lite.task or REPCOACH_POSE_MODEL_PATH)
  3. env var NAMES present (never values) via Settings.safe_dict()
  4. TTS works (repcoach.speak.create_speaker)
  5. API reachable with ONE real round trip (OpenAI(...).models.list) when live; mock = no call
  6. server starts (repcoach.server.create_app import)
Exits 0 on all green, 1 otherwise. Copy-pasteable on Windows:
  .\\.tools\\python\\python.exe scripts/preflight.py
Never prints secret values; errors are redacted and truncated.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# Ensure repo root on path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.config import Settings
from repcoach.metrics import redact

GREEN = "[OK]"
RED = "[FAIL]"


def check_camera():
    try:
        import cv2

        cap = cv2.VideoCapture(0)
        ok = cap.isOpened()
        cap.release()
        if ok:
            return True, "camera 0 opened"
        return False, "camera 0 not available (virtual camera or no device)"
    except Exception as exc:
        return False, f"cv2 unavailable: {exc}"


def check_model(settings: Settings):
    candidates = []
    if settings.pose_model_path:
        candidates.append(Path(settings.pose_model_path))
    candidates.append(Path("models/pose_landmarker_lite.task"))
    for p in candidates:
        if p.is_file() and p.stat().st_size > 1_000_000:
            return True, f"model {p} ({p.stat().st_size/1e6:.1f} MB)"
    return False, f"no .task bundle found (checked {', '.join(str(c) for c in candidates)}); pose will SKIP"


def check_env(settings: Settings):
    lines = []
    ok = True
    # Never print values, only NAMES and whether SET/MISSING.
    sd = settings.safe_dict()
    # Show safe_dict keys (names only) for audit
    lines.append(f"  safe_dict keys: {', '.join(sorted(sd.keys()))}")
    if "llm_api_key" in sd:
        lines.append("  safe_dict leaks key!")
        ok = False
    else:
        lines.append("  safe_dict: key not leaked (good)")
    # Per-var presence (names only, no values)
    var_names = [
        "REPCOACH_LLM_MODE",
        "REPCOACH_LLM_BASE_URL",
        "REPCOACH_LLM_MODEL",
        "REPCOACH_LLM_API_KEY",
        "REPCOACH_SERVER_TOKEN",
        "REPCOACH_POSE_MODEL_PATH",
        "REPCOACH_SPEAKER",
    ]
    for name in var_names:
        v = os.environ.get(name, "")
        status = "SET" if v else "not set"
        # For API key and token, never show length/value, just SET/MISSING
        if name in ("REPCOACH_LLM_API_KEY", "REPCOACH_SERVER_TOKEN"):
            lines.append(f"  {name}: {status} (value never shown)")
        else:
            # For non-secrets, still only show name + SET, not value, per spec
            lines.append(f"  {name}: {status}")
    # Validate live mode has key
    if not settings.is_mock_llm and not settings.llm_api_key:
        lines.append("  live mode requires REPCOACH_LLM_API_KEY")
        ok = False
    elif settings.is_mock_llm:
        lines.append("  mock mode: no API key required")
    return ok, "\n".join(lines)


def check_tts(settings: Settings):
    try:
        from repcoach.speak import create_speaker

        speaker = create_speaker(settings)
        # Try silent say
        speaker.say("preflight check")
        speaker.close()
        return True, f"speaker={settings.speaker} OK (null always passes)"
    except Exception as exc:
        # pyttsx3 missing is RED unless speaker is null
        if settings.speaker == "null":
            return True, f"null speaker (no audio, ok for measurement)"
        return False, f"TTS {settings.speaker} failed: {exc}"


def check_api(settings: Settings):
    if settings.is_mock_llm:
        return True, "mock mode: no network call (ONE call skipped, live would do models.list)"
    # Live: exactly ONE real round trip — models.list with short timeout, redacted
    try:
        from openai import OpenAI

        client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key or "dummy", timeout=5.0)
        start = time.monotonic()
        # Use models.list which is cheap; exactly one call per spec
        resp = client.models.list()
        elapsed = (time.monotonic() - start) * 1000
        count = len(resp.data) if hasattr(resp, "data") else 0
        return True, f"API reachable via ONE models.list ({elapsed:.0f}ms, {count} models)"
    except Exception as exc:
        raw = f"{type(exc).__name__}: {exc}"
        # Redact any secret shapes and truncate (never leak key)
        msg = str(redact(raw))[:200]
        if "401" in msg or "Unauthorized" in msg:
            return False, f"API 401 unauthorized (key wrong or expired): {msg}"
        if "429" in msg or "RateLimit" in msg:
            return False, f"API 429 rate-limited (live will be slow): {msg}"
        if "timeout" in msg.lower() or "Timeout" in msg:
            return False, f"API timeout: {msg}"
        return False, f"API unreachable: {msg}"


def check_server():
    """Verify server module imports and create_app() succeeds (no network bind)."""
    try:
        from repcoach.server import create_app

        app = create_app()
        # basic sanity: FastAPI app has title
        title = getattr(app, "title", "")
        if title:
            return True, f"server create_app() OK (title={title})"
        return True, "server create_app() OK"
    except Exception as exc:
        return False, f"server create_app() failed: {type(exc).__name__}: {exc}"


def main() -> int:
    settings = Settings.from_env()
    print("RepCoach preflight - GREEN=all good, RED=fix before demo\n")
    print(f"Settings (safe): {settings.safe_dict()}\n")

    checks = [
        ("Camera", check_camera),
        ("Pose model", lambda: check_model(settings)),
        ("Env / keys", lambda: check_env(settings)),
        ("TTS", lambda: check_tts(settings)),
        ("API reachability", lambda: check_api(settings)),
        ("Server (create_app)", check_server),
    ]
    all_ok = True
    for name, fn in checks:
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"check crashed: {exc}"
        icon = GREEN if ok else RED
        print(f"{icon} {name}:")
        for line in detail.splitlines():
            print(f"   {line}")
        print()
        if not ok:
            all_ok = False

    # Summary
    if all_ok:
        print(f"{GREEN} Preflight PASS - ready to demo (use --synthetic --llm mock for offline guarantee)")
        return 0
    else:
        print(f"{RED} Preflight has RED items - fix above before demo; fallback is --synthetic --llm mock")
        # Don't fail CI hard if camera missing but synthetic works
        # Exit 1 to signal degraded
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
