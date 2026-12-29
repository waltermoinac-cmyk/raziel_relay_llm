"""Offline tests for anonymous public mode, concurrency and per-request pipeline state."""
import importlib
import sys
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from core.public_access import (
    DAY, ConcurrencyGate, PublicLimiter, client_address, env_flag, non_negative_int, positive_int,
)


def test_settings_parsing():
    assert env_flag("true") and env_flag(" YES ") and env_flag("1") and env_flag("on")
    assert not env_flag("") and not env_flag(None) and not env_flag("false")
    assert positive_int(None, 5, "X") == 5
    assert positive_int(" 7 ", 5, "X") == 7
    assert non_negative_int("0", 3, "X") == 0
    with pytest.raises(ValueError):
        positive_int("0", 5, "X")
    with pytest.raises(ValueError):
        non_negative_int("-1", 0, "X")


def test_client_address_trusts_only_configured_hops():
    assert client_address("10.0.0.1", "1.1.1.1, 2.2.2.2", 0) == "10.0.0.1"
    assert client_address("10.0.0.1", "spoofed, 2.2.2.2", 1) == "2.2.2.2"
    assert client_address("10.0.0.1", "spoofed, 3.3.3.3, 10.0.0.9", 2) == "3.3.3.3"
    assert client_address("10.0.0.1", "", 1) == "10.0.0.1"
    assert client_address(None, None, 0) == "unknown"


def _status(callable_, *args):
    with pytest.raises(HTTPException) as exc:
        callable_(*args)
    return exc.value


def test_per_client_minute_and_day_limits():
    now = [0.0]
    limiter = PublicLimiter(per_minute=2, per_day=3, global_per_day=100, clock=lambda: now[0])
    limiter.charge("a")
    limiter.charge("a")
    error = _status(limiter.charge, "a")
    assert error.status_code == 429 and error.headers["Retry-After"] == "60"
    limiter.charge("b")  # other clients are independent
    now[0] = 61.0
    limiter.charge("a")
    error = _status(limiter.charge, "a")
    assert error.status_code == 429 and "Daily limit" in error.detail
    assert int(error.headers["Retry-After"]) == DAY - 61
    now[0] = DAY + 1.0
    limiter.charge("a")


def test_global_daily_limit():
    now = [0.0]
    limiter = PublicLimiter(per_minute=10, per_day=10, global_per_day=3, clock=lambda: now[0])
    for address in ("a", "b", "c"):
        limiter.charge(address)
    error = _status(limiter.charge, "d")
    assert error.status_code == 429 and "public server" in error.detail
    now[0] = DAY + 1.0
    limiter.charge("d")


def test_client_table_is_bounded():
    now = [0.0]
    limiter = PublicLimiter(per_minute=5, per_day=5, global_per_day=100, max_clients=2,
                            clock=lambda: now[0])
    limiter.charge("a")
    limiter.charge("b")
    assert _status(limiter.charge, "c").status_code == 429
    now[0] = DAY + 1.0  # idle clients are pruned to make room
    limiter.charge("c")


def test_concurrency_gate():
    gate = ConcurrencyGate(1)
    with gate:
        error = _status(gate.__enter__)
        assert error.status_code == 503 and error.headers["Retry-After"] == "10"
    with gate:
        pass


def _load_server(monkeypatch, tmp_path, **env):
    monkeypatch.chdir(tmp_path)
    for name in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "OLLAMA_BASE_URL",
                 "RAZIEL_API_KEYS", "RAZIEL_CORS_ORIGINS"):
        monkeypatch.delenv(name, raising=False)
    for stage in ("CONTEXT", "RESPONSE", "REVIEW"):
        monkeypatch.setenv(f"{stage}_PROVIDER", "groq")
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    from core import security

    monkeypatch.setattr(security.RazielSecurity, "load_keys", lambda self: True)
    sys.modules.pop("core.server", None)
    server = importlib.import_module("core.server")
    monkeypatch.setattr(server.raziel_security, "sign_message", lambda text: "synthetic")
    monkeypatch.setattr(server.raziel_security, "verify_signature", lambda text, sig: True)
    return server


@pytest.fixture
def public_server(monkeypatch, tmp_path):
    original = sys.modules.get("core.server")
    server = _load_server(
        monkeypatch, tmp_path,
        RAZIEL_PUBLIC_MODE="true", RAZIEL_PUBLIC_PER_MINUTE="2", RAZIEL_PUBLIC_PER_DAY="10",
        RAZIEL_PUBLIC_GLOBAL_PER_DAY="100", RAZIEL_MAX_MESSAGE_CHARS="50",
        RAZIEL_MAX_CONCURRENT="1", RAZIEL_TRUSTED_PROXY_HOPS="1",
        RAZIEL_API_KEYS="synthetic-owner", RAZIEL_RATE_LIMIT_PER_MINUTE="100",
    )

    def process(message, **kwargs):
        return {"response": "answer to " + message, "sefer_context": "", "mandate_check": "ok",
                "timestamp": "2026-01-01T00:00:00", "status": "success"}

    monkeypatch.setattr(server.raziel_logic, "process", process)
    try:
        yield server
    finally:
        sys.modules.pop("core.server", None)
        if original is not None:
            sys.modules["core.server"] = original


def test_public_mode_allows_anonymous_use_within_limits(public_server):
    with TestClient(public_server.app) as client:
        assert client.get("/status").status_code == 200
        first = {"X-Forwarded-For": "198.51.100.1"}
        assert client.post("/ask", headers=first, json={"message": "one"}).status_code == 200
        assert client.post("/ask", headers=first, json={"message": "two"}).status_code == 200
        limited = client.post("/ask", headers=first, json={"message": "three"})
        assert limited.status_code == 429 and int(limited.headers["Retry-After"]) > 0
        # A forged left-most entry does not give a new budget.
        forged = {"X-Forwarded-For": "203.0.113.7, 198.51.100.1"}
        assert client.post("/ask", headers=forged, json={"message": "four"}).status_code == 429
        other = {"X-Forwarded-For": "198.51.100.2"}
        assert client.post("/ask", headers=other, json={"message": "five"}).status_code == 200
        # The owner's key bypasses the public budget; a wrong key is rejected.
        owner = {**first, "X-API-Key": "synthetic-owner"}
        assert client.post("/ask", headers=owner, json={"message": "six"}).status_code == 200
        wrong = {**first, "X-API-Key": "wrong"}
        assert client.post("/ask", headers=wrong, json={"message": "seven"}).status_code == 401


def test_public_mode_validates_message(public_server):
    with TestClient(public_server.app) as client:
        assert client.post("/ask", headers={"X-Forwarded-For": "198.51.100.3"},
                           json={"message": "x" * 51}).status_code == 422
        assert client.post("/ask", headers={"X-Forwarded-For": "198.51.100.4"},
                           json={"message": ""}).status_code == 422
        assert client.post("/ask", headers={"X-Forwarded-For": "198.51.100.5"},
                           json={"message": "   "}).status_code == 400


def test_internal_errors_are_not_disclosed(public_server, monkeypatch):
    def broken(message, **kwargs):
        raise RuntimeError("secret-internal-detail")

    monkeypatch.setattr(public_server.raziel_logic, "process", broken)
    with TestClient(public_server.app) as client:
        result = client.post("/ask", headers={"X-Forwarded-For": "198.51.100.6"},
                             json={"message": "hello"})
        assert result.status_code == 500
        assert "secret-internal-detail" not in result.text


def test_slow_query_does_not_block_health_and_extra_load_gets_503(public_server, monkeypatch):
    started, release = threading.Event(), threading.Event()

    def slow(message, **kwargs):
        started.set()
        release.wait(5)
        return {"response": "slow", "sefer_context": "", "mandate_check": "ok",
                "timestamp": "2026-01-01T00:00:00", "status": "success"}

    monkeypatch.setattr(public_server.raziel_logic, "process", slow)
    with TestClient(public_server.app) as client:
        results = {}
        worker = threading.Thread(target=lambda: results.update(first=client.post(
            "/ask", headers={"X-Forwarded-For": "198.51.100.7"}, json={"message": "slow"})))
        worker.start()
        assert started.wait(5)
        begin = time.monotonic()
        assert client.get("/health").status_code == 200
        assert time.monotonic() - begin < 1.0
        busy = client.post("/ask", headers={"X-Forwarded-For": "198.51.100.8"},
                           json={"message": "busy"})
        assert busy.status_code == 503 and busy.headers["Retry-After"] == "10"
        release.set()
        worker.join(5)
        assert results["first"].status_code == 200


def test_private_mode_still_requires_keys(monkeypatch, tmp_path):
    original = sys.modules.get("core.server")
    server = _load_server(monkeypatch, tmp_path, RAZIEL_API_KEYS="synthetic-owner")
    try:
        with TestClient(server.app) as client:
            assert client.post("/ask", json={"message": "hello"}).status_code == 401
            assert client.get("/status").status_code == 401
    finally:
        sys.modules.pop("core.server", None)
        if original is not None:
            sys.modules["core.server"] = original


def test_pipeline_flags_are_per_request_and_not_retained(monkeypatch):
    for stage in ("CONTEXT", "RESPONSE", "REVIEW"):
        monkeypatch.setenv(f"{stage}_PROVIDER", "groq")
    from core.logic import RazielLogic

    logic = RazielLogic.__new__(RazielLogic)
    seen = []

    def fake(name):
        def invoke(messages):
            seen.append(name)
            time.sleep(0.05)
            return SimpleNamespace(content=f"{name} output")
        return SimpleNamespace(invoke=invoke)

    logic.gemini, logic.gpt4o = fake("context"), fake("response")
    logic.review_stage = SimpleNamespace(llm=fake("review"))
    logic.claude_available = True
    logic.app = logic._build_workflow().compile()

    results = {}
    threads = [
        threading.Thread(target=lambda: results.update(full=logic.process("full question"))),
        threading.Thread(target=lambda: results.update(light=logic.process(
            "light question", skip_context=True, skip_response=True, skip_review=True))),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results["full"]["sefer_context"] == "context output"
    assert "review output" in results["full"]["response"]
    assert results["light"]["sefer_context"] == "Context stage skipped or unavailable"
    assert "review output" not in results["light"]["response"]
    assert logic.claude_available is True
    assert logic.app.checkpointer is None
