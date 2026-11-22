# diagnosis only, never used by the product
"""
Diagnostics script: model probing for Cerebras endpoint.

This file is diagnosis only, never used by the product. The product itself
only runs Kimi models (see repcoach/config.py is_kimi_model guard and
repcoach/llm.py LiveLLMClient compliance check). The gpt-oss and qwen model
IDs below are listed solely to verify what the management API advertises and
to measure their latency/emptiness during troubleshooting — they are never
imported or defaulted by product code. See docs/DEVLOG.md compliance guard.

Usage: .\\.tools\\python\\python.exe scripts/diag_models.py [--list-only]
Requires REPCOACH_LLM_API_KEY and live endpoint; mock mode skips network.
"""
from __future__ import annotations

import argparse
import os
import time

# Diagnosis only — these IDs are never used by product defaults or code paths.
DIAGNOSTIC_MODELS = [
    "moonshotai-kimi-k3.1-pro-trial",
    "gpt-oss-120b",
    "qwen-3-27b",  # canonical is qwen-3-27b / qwen-3.8-27b variant depending on Cerebras listing
    "qwen-3.8-27b",
]

KIMI_MODEL = "moonshotai-kimi-k3.1-pro-trial"


def _redact(text: str) -> str:
    # never print key
    return text[:120].replace(os.environ.get("REPCOACH_LLM_API_KEY", ""), "[REDACTED]") if text else text


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnosis only: probe Cerebras model list and optional cue")
    parser.add_argument("--list-only", action="store_true", help="only list models, no cue")
    args = parser.parse_args()

    try:
        from openai import OpenAI
    except ImportError:
        print("openai not installed — diagnosis unavailable")
        return

    from repcoach.config import Settings

    settings = Settings.from_env()
    if settings.is_mock_llm:
        print("mode=mock — diagnosis skipped (requires live)")
        return

    client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key, timeout=5.0)

    # Management API probe — not inference latency
    try:
        t0 = time.perf_counter()
        models = client.models.list()
        dt = (time.perf_counter() - t0) * 1000
        ids = sorted([m.id for m in getattr(models, "data", [])])
        print(f"models.list {dt:.0f}ms: {ids}")
        # Check that endpoint lists diagnostic models but product uses only Kimi
        for m in DIAGNOSTIC_MODELS:
            if m in ids:
                print(f"  diagnostic: {m} listed (not used by product)")
    except Exception as exc:  # noqa: BLE001
        print(f"models.list failed: {type(exc).__name__}: {_redact(str(exc))[:200]}")

    if args.list_only:
        return

    # Optional single diagnostic cue per model — still diagnosis only, not product path.
    for model in DIAGNOSTIC_MODELS:
        try:
            t0 = time.perf_counter()
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Say hello in one short sentence."}],
                stream=False,
                max_tokens=256,
                extra_body={"reasoning_effort": "low"},
            )
            dt = (time.perf_counter() - t0) * 1000
            content = ""
            try:
                content = resp.choices[0].message.content or ""  # type: ignore
            except Exception:
                content = str(resp)[:200]
            empty = not content.strip()
            tag = "EMPTY (reasoning may have consumed budget)" if empty else "ok"
            print(f"{model} {dt:.0f}ms {tag}: {_redact(content.strip()[:120])}")
            time.sleep(0.5)
        except TypeError:
            # retry without extra_body for older clients
            try:
                t0 = time.perf_counter()
                resp = client.chat.completions.create(  # type: ignore
                    model=model,
                    messages=[{"role": "user", "content": "Say hello."}],
                    max_tokens=256,
                )
                dt = (time.perf_counter() - t0) * 1000
                print(f"{model} {dt:.0f}ms fallback ok")
            except Exception as exc2:  # noqa: BLE001
                print(f"{model} failed: {type(exc2).__name__}: {_redact(str(exc2))[:200]}")
        except Exception as exc:  # noqa: BLE001
            print(f"{model} failed: {type(exc).__name__}: {_redact(str(exc))[:200]}")
            time.sleep(0.5)


if __name__ == "__main__":
    main()
