#!/usr/bin/env python3
"""Pre-flight checklist before demo: camera, model, env, TTS, API reachability.

Prints GREEN/RED per check and exits 0 only if all green. Never prints secret values.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# Ensure repo root on path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repcoach.config import Settings

GREEN = "[OK]"
RED = "[FAIL]"
YELLOW = "[WARN]"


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
    mode = settings.llm_mode
    lines.append(f"  LLM mode={mode} model={settings.llm_model} base={settings.llm_base_url}")
    if settings.is_mock_llm:
        lines.append("  mock mode: no key required")
    else:
        has_key = bool(settings.llm_api_key)
        if has_key:
            lines.append("  REPCOACH_LLM_API_KEY: set (value not shown)")
        else:
            lines.append("  REPCOACH_LLM_API_KEY: MISSING (live mode needs it)")
            ok = False
    # Check other keys are names only
    sd = settings.safe_dict()
    if "llm_api_key" in sd:
        lines.append("  safe_dict leaks key!")
        ok = False
    else:
        lines.append("  safe_dict: key not leaked")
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
        return True, "mock mode: no network call"
    # Live: try to list models with short timeout, without printing key
    try:
        from openai import OpenAI

        client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key or "dummy", timeout=5.0)
        start = time.monotonic()
        # Use models.list which is cheap; handle 401 gracefully
        resp = client.models.list()
        elapsed = (time.monotonic() - start) * 1000
        count = len(resp.data) if hasattr(resp, "data") else 0
        return True, f"API reachable ({elapsed:.0f}ms, {count} models)"
    except Exception as exc:
        msg = f"{type(exc).__name__}: {exc}"
        msg = msg[:200]
        if "401" in msg or "Unauthorized" in msg:
            return False, f"API 401 unauthorized (key wrong or expired): {msg}"
        if "429" in msg or "RateLimit" in msg:
            return False, f"API 429 rate-limited (live will be slow): {msg}"
        if "timeout" in msg.lower() or "Timeout" in msg:
            return False, f"API timeout: {msg}"
        return False, f"API unreachable: {msg}"


def main() -> int:
    settings = Settings.from_env()
    print("RepCoach preflight - GREEN=all good, RED=fix before demo, YELLOW=degraded\n")
    print(f"Settings (safe): {settings.safe_dict()}\n")

    checks = [
        ("Camera", check_camera),
        ("Pose model", lambda: check_model(settings)),
        ("Env / keys", lambda: check_env(settings)),
        ("TTS", lambda: check_tts(settings)),
        ("API reachability", lambda: check_api(settings)),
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
