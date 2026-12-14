"""Offline tests for answer-language detection, engineering routing and the Premium tier."""
import importlib
import sys

import pytest
from fastapi.testclient import TestClient

from core.language import FALLBACK, detect_language
from core.router import IntelligentRouter, QueryComplexity, route_query


@pytest.mark.parametrize("text,expected", [
    ("¿Por qué una turbina de gas pierde potencia en los días calurosos?", "Spanish"),
    ("Why does a gas turbine lose power on hot days?", "English"),
    ("Warum verliert eine Gasturbine an heißen Tagen Leistung?", "German"),
    ("なぜガスタービンは暑い日に出力が低下するのですか？", "Japanese"),
    ("为什么燃气轮机在炎热的天气里会损失功率？", "Chinese"),
    ("가스터빈은 왜 더운 날에 출력이 떨어지나요?", "Korean"),
    ("Pourquoi une turbine à gaz perd-elle de la puissance quand il fait chaud?", "French"),
    ("Por que uma turbina a gás perde potência nos dias quentes?", "Portuguese"),
])
def test_detect_language(text, expected):
    assert detect_language(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "12345", "LM2500"])
def test_detect_language_falls_back_when_unsure(text):
    assert detect_language(text) == FALLBACK


@pytest.mark.parametrize("query", [
    "¿Cuál es la capacidad de un generador síncrono para entregar o absorber potencia reactiva?",
    "How do I size a capacitor bank to correct the power factor of a generator?",
    "Warum verliert eine Gasturbine an heißen Tagen Leistung und wie wird das ausgeglichen?",
    "なぜガスタービンは暑い日に出力が低下するのですか？どのように補償しますか？",
    "为什么燃气轮机在炎热的天气里会损失功率？如何补偿？",
])
def test_engineering_questions_reach_the_response_model(query):
    decision = route_query(query)
    assert decision.complexity in (QueryComplexity.MODERATE, QueryComplexity.COMPLEX)
    assert decision.use_gpt4o is True


def test_cjk_sentences_are_not_counted_as_one_word():
    router = IntelligentRouter()
    assert router._word_count("今日はとても良い天気ですね、散歩に行きましょう") > 5
    assert router._word_count("hello world") == 2


@pytest.mark.parametrize("query", ["Hola", "¿Cómo estás?", "こんにちは"])
def test_greetings_stay_simple(query):
    assert route_query(query).complexity == QueryComplexity.SIMPLE


@pytest.fixture
def local_server(monkeypatch, tmp_path):
    # No API keys configured; forbid calls to live providers.
    monkeypatch.chdir(tmp_path)
    for name in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "OLLAMA_BASE_URL",
                 "RAZIEL_API_KEYS"):
        monkeypatch.delenv(name, raising=False)
    for stage in ("CONTEXT", "RESPONSE", "REVIEW"):
        monkeypatch.setenv(f"{stage}_PROVIDER", "groq")
    from core import security

    monkeypatch.setattr(security.RazielSecurity, "load_keys", lambda self: True)
    original = sys.modules.pop("core.server", None)
    server = importlib.import_module("core.server")
    calls = []

    def process(message, **kwargs):
        calls.append(kwargs)
        return {
            "response": "synthetic answer", "sefer_context": "", "mandate_check": "ok",
            "timestamp": "2026-01-01T00:00:00", "status": "success",
        }

    monkeypatch.setattr(server.raziel_logic, "process", process)
    monkeypatch.setattr(server.raziel_security, "sign_message", lambda text: "synthetic")
    monkeypatch.setattr(server.raziel_security, "verify_signature", lambda text, sig: True)
    try:
        yield server, calls
    finally:
        sys.modules.pop("core.server", None)
        if original is not None:
            sys.modules["core.server"] = original


def test_premium_runs_the_full_pipeline_even_for_simple_queries(local_server):
    server, calls = local_server
    with TestClient(server.app) as client:
        result = client.post("/ask", json={"message": "Hola", "tier": "premium"})
    assert result.status_code == 200, result.text
    assert calls == [{"skip_gemini": False, "skip_gpt4o": False, "skip_claude": False}]
    assert result.json()["tier_used"].startswith("Premium")


def test_free_tier_keeps_router_decision(local_server):
    server, calls = local_server
    with TestClient(server.app) as client:
        result = client.post("/ask", json={"message": "Hola", "tier": "free"})
    assert result.status_code == 200, result.text
    assert calls == [{"skip_gemini": False, "skip_gpt4o": True, "skip_claude": True}]
