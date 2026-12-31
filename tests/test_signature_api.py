"""The API must return signatures that a client can verify on its own."""
import base64
from types import SimpleNamespace

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from fastapi.testclient import TestClient

from core.security import RazielSecurity

ANSWER = "Respuesta de prueba: 500 °C"


@pytest.fixture
def client(monkeypatch, tmp_path):
    # Importing the server creates keys/ when missing; keep that out of the repo.
    monkeypatch.chdir(tmp_path)
    import core.server as server

    signer = RazielSecurity()
    signer.generate_keys()
    monkeypatch.setattr(server, "raziel_security", signer)
    monkeypatch.setattr(server, "route_query", lambda message, tier: SimpleNamespace(
        complexity=SimpleNamespace(value="simple"),
        use_context=False, use_response=True, use_review=False, tier="free",
    ))
    monkeypatch.setattr(server.raziel_logic, "process", lambda message, **kwargs: {
        "response": ANSWER, "sefer_context": "", "mandate_check": "ok",
        "timestamp": "2026-01-01T00:00:00", "status": "success",
    })
    monkeypatch.setattr(server.api_access, "_keys", ())
    return TestClient(server.app)


def _verify(pem, text, signature):
    serialization.load_pem_public_key(pem).verify(
        base64.b64decode(signature, validate=True),
        text.encode("utf-8"),
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        hashes.SHA256(),
    )


def test_client_can_verify_answer_with_public_key(client):
    body = client.post("/ask", json={"message": "hola"}).json()
    pem = client.get("/public-key").content
    assert b"PRIVATE" not in pem
    _verify(pem, body["response"], body["signature"])


def test_changed_answer_does_not_verify(client):
    body = client.post("/ask", json={"message": "hola"}).json()
    pem = client.get("/public-key").content
    with pytest.raises(InvalidSignature):
        _verify(pem, body["response"] + ".", body["signature"])
