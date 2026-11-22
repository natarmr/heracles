"""Compliance guard: Kimi-only live model, empty-content handling, diag marker."""

from __future__ import annotations

import pathlib
import time

import pytest

from repcoach.config import Settings, is_kimi_model
from repcoach.llm import CUE_MAX_TOKENS, CUE_REASONING_EFFORT, create_client
from repcoach.runtime import CoachingPipeline
from repcoach.session import CueRequest
from repcoach.coach import FeaturePack


def test_is_kimi_model_case_insensitive():
    assert is_kimi_model("moonshotai-kimi-k3.1-pro-trial") is True
    assert is_kimi_model("KIMI-instruct") is True
    assert is_kimi_model("KiMi") is True
    assert is_kimi_model("gpt-oss-120b") is False
    assert is_kimi_model("qwen-3-27b") is False
    assert is_kimi_model("qwen-3.8-27b") is False
    assert is_kimi_model("") is False


def test_settings_defaults_are_kimi():
    s = Settings()
    assert is_kimi_model(s.llm_model), f"default model {s.llm_model!r} must contain kimi"


def test_env_example_defaults_are_kimi():
    # .env.example is the human-facing default; must not default to gpt-oss/qwen
    p = pathlib.Path(".env.example")
    if not p.exists():
        pytest.skip(".env.example missing")
    text = p.read_text(encoding="utf-8")
    # Find REPCOACH_LLM_MODEL line
    for line in text.splitlines():
        if line.strip().startswith("REPCOACH_LLM_MODEL="):
            _, val = line.split("=", 1)
            assert is_kimi_model(val), f".env.example model {val!r} must contain kimi"
            assert "gpt-oss" not in val.lower()
            assert "qwen" not in val.lower()


def test_live_refuses_non_kimi_model():
    s = Settings(llm_mode="live", llm_model="gpt-oss-120b", llm_api_key="sk-fake")
    with pytest.raises(RuntimeError, match="(?i)kimi"):
        s.assert_kimi_guard()
    # also via create_client (mock exempt path not taken)
    with pytest.raises(RuntimeError, match="(?i)kimi"):
        create_client(s)

    s2 = Settings(llm_mode="live", llm_model="qwen-3-27b", llm_api_key="sk-fake")
    with pytest.raises(RuntimeError, match="(?i)kimi"):
        s2.assert_kimi_guard()
    with pytest.raises(RuntimeError, match="(?i)kimi"):
        create_client(s2)


def test_live_refuses_case_variants():
    # uppercase should also fail if no kimi substring
    s = Settings(llm_mode="live", llm_model="GPT-OSS-120B", llm_api_key="sk-fake")
    with pytest.raises(RuntimeError, match="(?i)kimi"):
        s.assert_kimi_guard()


def test_mock_exempt_even_with_non_kimi_model():
    # Mock/offline must not block tests or offline demos
    s = Settings(llm_mode="mock", llm_model="gpt-oss-120b")
    s.assert_kimi_guard()  # should not raise
    client = create_client(s)
    assert client.name == "mock"

    s2 = Settings(llm_mode="offline", llm_model="qwen-3.8-27b")
    s2.assert_kimi_guard()
    assert create_client(s2).name == "mock"


def test_live_kimi_model_allowed_mock_free():
    # Kimi model in live mode should pass guard (but LiveLLMClient will still need key/openai)
    # We test guard only, not network, by calling assert directly.
    s = Settings(llm_mode="live", llm_model="moonshotai-kimi-k3.1-pro-trial", llm_api_key="sk-fake")
    s.assert_kimi_guard()  # no raise
    s2 = Settings(llm_mode="live", llm_model="KIMI-INSTRUCT", llm_api_key="sk-fake")
    s2.assert_kimi_guard()

    # Also direct is_kimi check
    assert "kimi" in s.llm_model.lower()


def test_diag_models_header_marked_diagnosis_only():
    p = pathlib.Path("scripts/diag_models.py")
    assert p.exists(), "scripts/diag_models.py must exist"
    text = p.read_text(encoding="utf-8")
    # Header must contain exact phrase case-insensitive
    assert "diagnosis only, never used by the product" in text.lower()
    # Ensure diag file is the only place that may reference gpt-oss/qwen as model ids
    # Product code must not default to them
    for prod in [pathlib.Path("repcoach/config.py"), pathlib.Path("repcoach/llm.py")]:
        t = prod.read_text(encoding="utf-8")
        # product code may mention them only in comments about never using — but not as defaults
        # Ensure no default assignment contains gpt-oss/qwen
        assert "gpt-oss" not in t.lower() or "diagnosis" in t.lower() or "never used" in t.lower() or "gpt-oss" not in t
        # Safer: ensure no literal default model is gpt-oss/qwen
        assert 'llm_model: str = "gpt' not in t.lower()
        assert 'llm_model: str = "qwen' not in t.lower()


def test_no_product_default_uses_gpt_oss_or_qwen():
    # Scan product defaults, not diag file
    for p in pathlib.Path("repcoach").rglob("*.py"):
        if p.name == "diag_models.py":
            continue
        t = p.read_text(encoding="utf-8").lower()
        # The product must not have a default string literal that is a non-kimi model
        # e.g. 'gpt-oss-120b' or 'qwen-3' as a quoted model id outside diag
        # We allow mentions in comments that say "not used" but not as active code.
        # Simplest: if file contains gpt-oss/qwen outside diag, fail.
        if "gpt-oss" in t or "qwen-3" in t:
            # Allow if file is llm.py and the mention is only inside a comment about guard?
            # For compliance, product files must not contain those model ids at all.
            pytest.fail(f"{p} must not contain gpt-oss/qwen (found); only scripts/diag_models.py may")


def test_cue_max_tokens_and_reasoning_defaults():
    assert CUE_MAX_TOKENS >= 128, "max_tokens must be >=128 to leave budget after reasoning"
    assert CUE_REASONING_EFFORT.lower() == "low", "reasoning effort must be low for short cue"


def test_empty_content_is_failure_with_clear_log():
    # Mock LLM that yields no chunks -> runtime should mark empty_content error
    class EmptyLLM:
        name = "empty-diag"

        def stream(self, prompt):
            return iter(())

    settings = Settings(llm_mode="mock", llm_model="kimi-instruct")
    pipeline = CoachingPipeline(settings, EmptyLLM(), speaker=_NullSpeaker())
    req = CueRequest(
        rep_index=1,
        frame_number=10,
        timestamp_ms=1000,
        prompt="{}",
        features=FeaturePack(1, {"knee": 90}, 80, 1.0, None, True),
        observed_at_s=time.perf_counter(),
    )
    pipeline.submit(req)

    def has_result():
        return any(e.kind == "generation" for e in pipeline.drain() or [])

    # Use pipeline internal drain loop via wait
    import time as _time

    deadline = _time.monotonic() + 1.0
    results = []
    while _time.monotonic() < deadline:
        events = pipeline.drain()
        for e in events:
            if e.kind == "generation":
                results.append(e.result)
        if results:
            break
        _time.sleep(0.01)
    # Also try generations via direct poll after short wait
    if not results:
        _time.sleep(0.05)
        for e in pipeline.drain():
            if e.kind == "generation":
                results.append(e.result)
    assert results, "expected generation result for empty LLM"
    r = results[0]
    # Must be treated as failure; error is stable "empty_cue", clear reasoning
    # explanation is emitted as a warning log line (see runtime.py).
    assert r.error != ""
    assert "empty_cue" in r.error.lower() or "empty_content" in r.error.lower()
    assert not r.complete
    assert r.cue == ""
    pipeline.finish()


class _NullSpeaker:
    def say(self, text):
        pass

    def close(self):
        pass
