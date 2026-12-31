"""Offline tests for review approval detection and configurable stage temperatures."""
import logging
from types import SimpleNamespace

import pytest

from adapters import free_llm
from core.logic import RazielLogic, is_review_approval


@pytest.mark.parametrize("reply", [
    "APPROVED",
    "approved",
    "Approved.",
    "**APPROVED**",
    "*Approved!*",
    "`APPROVED`",
    "### APPROVED",
    "__approved__",
    "APROVED",
    "aproved",
    "Aproved.",
    "APROBADO",
    "aprobado!",
    "APROVADO",
    "GENEHMIGT",
    "genehmigt.",
    "OK",
    "ok",
    "Ok.",
    "Approved, looks good.",
    "APPROVED - no issues found.",
    "<think>Checked the calculation.\nNo correction needed.</think>\nAPPROVED",
    "<think>First pass</think>\n<think>Second pass</think>\nOK",
])
def test_is_review_approval_accepts_short_approvals(reply):
    assert is_review_approval(reply) is True


@pytest.mark.parametrize("reply", [
    "",
    "   ",
    "Note: Reactive power Q should be negative for a capacitive load.",
    "Note: APPROVED is not right; the formula is missing sin(phi).",
    "APPROVED. Note: missing units on Q (var).",
    "OK, except the reactive-power sign is inverted.",
    "Not approved: incomplete derivation.",
    "Approved, looks good. Note: fix the units.",
    "<think>Reasoning</think>\nNote: correct the sign.",
    "<think>Incomplete reasoning\nAPPROVED",
    "APPROVED <think>Note: correct the sign.</think>",
])
def test_is_review_approval_rejects_empty_and_corrections(reply):
    assert is_review_approval(reply) is False


def _make_logic_with_fake_review(reply_text: str) -> RazielLogic:
    """Construct a RazielLogic instance without touching live providers."""
    logic = RazielLogic.__new__(RazielLogic)
    logic.claude_available = True
    logic.review_stage = SimpleNamespace(
        llm=SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content=reply_text))
    )
    return logic


@pytest.mark.parametrize("reply", [
    "APPROVED",
    "APROVED",
    "APROBADO",
    "APROVADO",
    "GENEHMIGT",
    "OK",
    "**Approved.**",
    "Approved, looks good.",
    "APPROVED - no issues found.",
    "<think>Checked the answer.</think>\nAPPROVED",
])
def test_enhance_with_claude_does_not_append_approvals(reply):
    logic = _make_logic_with_fake_review(reply)
    state = {
        "user_input": "What is reactive power?",
        "final_response": "Reactive power is Q = V I sin(phi).",
        "claude_enhancement": "",
    }
    updated = logic._enhance_with_claude(state)
    assert updated["final_response"] == "Reactive power is Q = V I sin(phi)."
    assert updated["claude_enhancement"] == reply.strip()


@pytest.mark.parametrize("reply", [
    "Note: Define Q in var and specify the sign convention.",
    "APPROVED. Note: missing unit (var) for reactive power.",
    "<think>Reasoning</think>\nNote: correct the sign.",
])
def test_enhance_with_claude_appends_real_corrections(reply):
    logic = _make_logic_with_fake_review(reply)
    base = "Reactive power is Q = V I sin(phi)."
    state = {
        "user_input": "What is reactive power?",
        "final_response": base,
        "claude_enhancement": "",
    }
    updated = logic._enhance_with_claude(state)
    assert updated["final_response"] == f"{base}\n\n{reply}"


def test_resolve_stage_temperature_defaults_and_overrides(monkeypatch):
    monkeypatch.delenv("RESPONSE_TEMPERATURE", raising=False)
    assert free_llm.resolve_stage_temperature("RESPONSE", 0.3) == 0.3

    monkeypatch.setenv("RESPONSE_TEMPERATURE", "  ")
    assert free_llm.resolve_stage_temperature("RESPONSE", 0.3) == 0.3

    monkeypatch.setenv("RESPONSE_TEMPERATURE", "0.15")
    assert free_llm.resolve_stage_temperature("RESPONSE", 0.3) == 0.15

    monkeypatch.setenv("RESPONSE_TEMPERATURE", "0")
    assert free_llm.resolve_stage_temperature("RESPONSE", 0.3) == 0.0


@pytest.mark.parametrize("bad_value", ["not-a-number", "-0.1", "2.5", "nan", "inf"])
def test_resolve_stage_temperature_invalid_falls_back_with_warning(monkeypatch, caplog, bad_value):
    monkeypatch.setenv("CONTEXT_TEMPERATURE", bad_value)
    with caplog.at_level(logging.WARNING):
        result = free_llm.resolve_stage_temperature("CONTEXT", 0.7)
    assert result == 0.7
    assert any("CONTEXT_TEMPERATURE" in rec.message for rec in caplog.records)


def test_raziel_logic_stage_temperatures_default_and_env(monkeypatch):
    captured: dict[str, float] = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setattr(free_llm, "ChatOpenAI", FakeChatOpenAI)
    for stage in ("CONTEXT", "RESPONSE", "REVIEW"):
        monkeypatch.setenv(f"{stage}_PROVIDER", "ollama")
        monkeypatch.delenv(f"{stage}_TEMPERATURE", raising=False)

    logic_default = RazielLogic()
    assert logic_default.context_stage.llm.kwargs["temperature"] == 0.7
    assert logic_default.response_stage.llm.kwargs["temperature"] == 0.3
    assert logic_default.review_stage.llm.kwargs["temperature"] == 0.5

    monkeypatch.setenv("CONTEXT_TEMPERATURE", "0.4")
    monkeypatch.setenv("RESPONSE_TEMPERATURE", "0.1")
    monkeypatch.setenv("REVIEW_TEMPERATURE", "0.2")

    logic_custom = RazielLogic()
    captured["CONTEXT"] = logic_custom.context_stage.llm.kwargs["temperature"]
    captured["RESPONSE"] = logic_custom.response_stage.llm.kwargs["temperature"]
    captured["REVIEW"] = logic_custom.review_stage.llm.kwargs["temperature"]
    assert captured == {"CONTEXT": 0.4, "RESPONSE": 0.1, "REVIEW": 0.2}


def test_empty_review_is_logged_as_not_reviewed(caplog):
    """An empty reply (e.g. token budget spent on reasoning) is not an approval."""
    logic = _make_logic_with_fake_review("")
    state = {"user_input": "question", "final_response": "answer", "claude_enhancement": ""}
    with caplog.at_level("INFO", logger="core.logic"):
        result = logic._enhance_with_claude(state)
    assert result["final_response"] == "answer"
    assert "was not reviewed" in caplog.text
    assert "approved" not in caplog.text
