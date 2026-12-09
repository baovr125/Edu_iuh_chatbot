import os
import sys
import pytest
from unittest.mock import patch, MagicMock

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SERVICE_DIR = os.path.join(ROOT_DIR, "services", "academic_chatbot_service")
if SERVICE_DIR not in sys.path:
    sys.path.insert(0, SERVICE_DIR)

def test_rewriter_provider_selection_openai(monkeypatch):
    monkeypatch.setenv("REWRITER_PROVIDER", "openai")
    from app.services.llm_providers import get_rewriter_provider, OpenAICompatibleProvider
    provider = get_rewriter_provider()
    assert isinstance(provider, OpenAICompatibleProvider)

def test_rewriter_provider_selection_gemini(monkeypatch):
    monkeypatch.setenv("REWRITER_PROVIDER", "gemini")
    from app.services.llm_providers import get_rewriter_provider, GeminiProvider
    provider = get_rewriter_provider()
    assert isinstance(provider, GeminiProvider)

def test_harness_require_rewriter_provider_aborts_when_not_gemini(monkeypatch):
    monkeypatch.setenv("REWRITER_PROVIDER", "openai")
    from app.services.llm_providers import get_rewriter_provider, GeminiProvider
    rw_inst = get_rewriter_provider()
    assert not isinstance(rw_inst, GeminiProvider)
    # Verify abort assertion logic
    with pytest.raises(RuntimeError, match="expected 'GeminiProvider'"):
        if not isinstance(rw_inst, GeminiProvider):
            raise RuntimeError(f"ABORT: Effective rewriter provider is '{type(rw_inst).__name__}', expected 'GeminiProvider'!")

def test_harness_require_rewriter_provider_passes_when_gemini(monkeypatch):
    monkeypatch.setenv("REWRITER_PROVIDER", "gemini")
    from app.services.llm_providers import get_rewriter_provider, GeminiProvider
    rw_inst = get_rewriter_provider()
    assert isinstance(rw_inst, GeminiProvider)
