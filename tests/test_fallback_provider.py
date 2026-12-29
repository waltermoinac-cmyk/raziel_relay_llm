"""Offline tests for the optional per-stage fallback provider."""
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from adapters import free_llm


def _fake_chat(**kwargs):
    """Stand-in for ChatOpenAI: the Groq endpoint fails, every other one answers."""
    def call(messages):
        if "groq" in kwargs["base_url"]:
            raise RuntimeError("429 daily quota exhausted")
        return AIMessage(content=f"answer from {kwargs['model']}")
    return RunnableLambda(call)


def _clear(monkeypatch):
    for name in ("RESPONSE_MODEL", "RESPONSE_FALLBACK_PROVIDER", "RESPONSE_FALLBACK_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(free_llm, "ChatOpenAI", _fake_chat)
    monkeypatch.setenv("GROQ_API_KEY", "synthetic")
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setenv("RESPONSE_PROVIDER", "groq")


def test_fallback_answers_when_primary_fails(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("RESPONSE_FALLBACK_PROVIDER", "gemini")
    stage = free_llm.build_stage_model("RESPONSE")
    assert stage.available
    assert "fallback gemini/gemini-3.5-flash-lite" in stage.label
    assert stage.llm.invoke([]).content == "answer from gemini-3.5-flash-lite"


def test_fallback_model_override(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("RESPONSE_FALLBACK_PROVIDER", "gemini")
    monkeypatch.setenv("RESPONSE_FALLBACK_MODEL", "gemini-3.1-flash-lite")
    stage = free_llm.build_stage_model("RESPONSE")
    assert stage.llm.invoke([]).content == "answer from gemini-3.1-flash-lite"


def test_fallback_used_alone_when_primary_has_no_key(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.delenv("GROQ_API_KEY")
    monkeypatch.setenv("RESPONSE_FALLBACK_PROVIDER", "gemini")
    stage = free_llm.build_stage_model("RESPONSE")
    assert stage.provider == "gemini"
    assert stage.llm.invoke([]).content == "answer from gemini-3.5-flash-lite"


def test_no_fallback_keeps_single_provider(monkeypatch):
    _clear(monkeypatch)
    stage = free_llm.build_stage_model("RESPONSE")
    assert stage.label == "groq/openai/gpt-oss-120b"


def test_unusable_fallback_is_ignored(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("RESPONSE_FALLBACK_PROVIDER", "unknown")
    stage = free_llm.build_stage_model("RESPONSE")
    assert stage.label == "groq/openai/gpt-oss-120b"


def test_fallback_chain_in_order(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.delenv("GEMINI_API_KEY")  # second link unavailable, third answers
    monkeypatch.setenv("RESPONSE_FALLBACK_PROVIDER", "gemini,ollama")
    monkeypatch.setenv("RESPONSE_FALLBACK_MODEL", ",qwen2.5:3b")
    stage = free_llm.build_stage_model("RESPONSE")
    assert stage.label.endswith("(fallback ollama/qwen2.5:3b)")
    assert stage.llm.invoke([]).content == "answer from qwen2.5:3b"


def test_local_provider_gets_long_timeout_without_retries(monkeypatch):
    captured = {}

    def fake(**kwargs):
        captured.update(kwargs)
        return RunnableLambda(lambda messages: AIMessage(content="ok"))

    monkeypatch.setattr(free_llm, "ChatOpenAI", fake)
    monkeypatch.setenv("RESPONSE_PROVIDER", "ollama")
    monkeypatch.delenv("OLLAMA_TIMEOUT", raising=False)
    for name in ("RESPONSE_MODEL", "RESPONSE_FALLBACK_PROVIDER", "RESPONSE_FALLBACK_MODEL"):
        monkeypatch.delenv(name, raising=False)
    free_llm.build_stage_model("RESPONSE")
    assert captured["timeout"] == 300.0 and captured["max_retries"] == 0
    monkeypatch.setenv("OLLAMA_TIMEOUT", "600")
    free_llm.build_stage_model("RESPONSE")
    assert captured["timeout"] == 600.0
    monkeypatch.setenv("RESPONSE_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic")
    free_llm.build_stage_model("RESPONSE")
    assert captured["timeout"] == 60.0 and captured["max_retries"] == 2
