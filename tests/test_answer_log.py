"""Offline tests for the anonymous answer log and its privacy notice."""
import importlib
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from core.answer_log import COLUMNS, AnswerLog
from scripts import export_answers


def test_record_truncates_time_and_stores_no_identity(tmp_path):
    now = [datetime(2026, 12, 29, 8, 47, 13, tzinfo=timezone.utc)]
    log = AnswerLog(tmp_path / "data" / "answers.db", retention_days=30, clock=lambda: now[0])
    log.record("free", "What is a heat rate?", "The fuel energy per kWh.", "response: model-a", 1234.6,
               "success")
    rows = log.rows()
    assert rows == [{
        "id": 1, "asked_hour": "2026-12-29T08:00Z", "tier": "free",
        "question": "What is a heat rate?", "answer": "The fuel energy per kWh.",
        "models": "response: model-a", "latency_ms": 1234, "status": "success",
    }]
    with sqlite3.connect(tmp_path / "data" / "answers.db") as db:
        columns = [row[1] for row in db.execute("PRAGMA table_info(answers)")]
    assert tuple(columns) == COLUMNS
    assert not {"ip", "address", "user_agent", "user_id", "client"} & set(columns)


def test_rows_older_than_retention_are_deleted(tmp_path):
    now = [datetime(2026, 12, 1, tzinfo=timezone.utc)]
    log = AnswerLog(tmp_path / "answers.db", retention_days=30, clock=lambda: now[0])
    log.record("free", "old", "a", "", 1, "success")
    now[0] += timedelta(days=29)
    log.record("free", "recent", "b", "", 1, "success")
    now[0] += timedelta(days=2)
    log.record("free", "new", "c", "", 1, "success")
    assert [row["question"] for row in log.rows()] == ["new", "recent"]
    assert [row["question"] for row in log.rows(limit=1)] == ["new"]
    with pytest.raises(ValueError):
        AnswerLog(tmp_path / "x.db", retention_days=0)


def test_export_script_writes_csv(tmp_path, capsys):
    log = AnswerLog(tmp_path / "answers.db")
    log.record("premium", "q", "a, with comma", "context: m", 5, "success")
    assert export_answers.main(["--db", str(tmp_path / "answers.db")]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == ",".join(COLUMNS)
    assert '"a, with comma"' in out[1]
    assert export_answers.main(["--db", str(tmp_path / "missing.db")]) == 1


def _server(monkeypatch, tmp_path, **env):
    monkeypatch.chdir(tmp_path)
    for name in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "RAZIEL_API_KEYS",
                 "RAZIEL_SAVE_ANSWERS", "RAZIEL_PRIVACY_NOTICE", "RAZIEL_ANSWERS_DB"):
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
    monkeypatch.setattr(server.raziel_logic, "process", lambda message, **kwargs: {
        "response": "answer to " + message, "sefer_context": "", "mandate_check": "ok",
        "timestamp": "2026-01-01T00:00:00", "status": "success",
        "models_used": ["context: model-c", "response: model-r"],
    })
    return server


@pytest.fixture
def restore_server():
    original = sys.modules.get("core.server")
    yield
    sys.modules.pop("core.server", None)
    if original is not None:
        sys.modules["core.server"] = original


def test_server_saves_answers_and_shows_notice(monkeypatch, tmp_path, restore_server):
    db = tmp_path / "answers.db"
    server = _server(monkeypatch, tmp_path, RAZIEL_PUBLIC_MODE="true", RAZIEL_SAVE_ANSWERS="true",
                     RAZIEL_ANSWERS_DB=str(db), RAZIEL_ANSWERS_RETENTION_DAYS="7",
                     RAZIEL_TRUSTED_PROXY_HOPS="1")
    with TestClient(server.app) as client:
        privacy = client.get("/privacy").json()
        assert privacy["saves_answers"] is True and privacy["retention_days"] == 7
        assert "7 days" in privacy["notice"]
        result = client.post("/ask", headers={"X-Forwarded-For": "198.51.100.20",
                                              "User-Agent": "synthetic-browser"},
                             json={"message": "hello", "user_id": "synthetic-user"})
        assert result.status_code == 200
    rows = AnswerLog(db).rows()
    assert len(rows) == 1
    row = rows[0]
    assert row["question"] == "hello" and row["answer"] == "answer to hello"
    assert row["models"] == "context: model-c, response: model-r"
    stored = " ".join(str(value) for value in row.values())
    for identifying in ("198.51.100", "synthetic-browser", "synthetic-user"):
        assert identifying not in stored


def test_server_without_log_stores_nothing(monkeypatch, tmp_path, restore_server):
    server = _server(monkeypatch, tmp_path, RAZIEL_PUBLIC_MODE="true")
    with TestClient(server.app) as client:
        assert client.get("/privacy").json() == {
            "saves_answers": False, "retention_days": 0, "notice": ""}
        assert client.post("/ask", json={"message": "hello"}).status_code == 200
    assert server.answer_log is None
    assert not list(tmp_path.rglob("*.db"))


def test_custom_notice_text(monkeypatch, tmp_path, restore_server):
    server = _server(monkeypatch, tmp_path, RAZIEL_SAVE_ANSWERS="true",
                     RAZIEL_ANSWERS_DB=str(tmp_path / "a.db"),
                     RAZIEL_PRIVACY_NOTICE="Se guardan {days} dias.")
    with TestClient(server.app) as client:
        assert client.get("/privacy").json()["notice"] == "Se guardan 30 dias."


def test_save_failure_does_not_break_the_answer(monkeypatch, tmp_path, restore_server):
    server = _server(monkeypatch, tmp_path, RAZIEL_SAVE_ANSWERS="true",
                     RAZIEL_ANSWERS_DB=str(tmp_path / "a.db"))

    def broken(**kwargs):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(server.answer_log, "record", broken)
    with TestClient(server.app) as client:
        assert client.post("/ask", json={"message": "hello"}).status_code == 200
