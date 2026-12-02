import hashlib
import hmac
import json


def auth(user_id="alice"):
    return {"Authorization": "Bearer test-token", "X-User-ID": user_id}


def test_api_health(api_client):
    response = api_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_auth_and_transaction(api_client):
    payload = {
        "tipo": "receita",
        "valor": "100.00",
        "categoria": "salario",
        "conta": "principal",
        "data": "2026-03-01T10:00:00",
    }
    assert api_client.post("/transactions", json=payload).status_code == 401
    response = api_client.post("/transactions", json=payload, headers=auth())
    assert response.status_code == 201
    assert response.json()["user_id"] == "alice"
    assert response.json()["data"] == "2026-03-01 10:00:00"


def test_api_key_header(api_client):
    response = api_client.get(
        "/balance", headers={"X-API-Key": "test-token", "X-User-ID": "alice"}
    )
    assert response.status_code == 200
    assert "saldo" in response.json()


def test_api_isolamento(api_client):
    payload = {
        "tipo": "despesa",
        "valor": 50,
        "categoria": "mercado",
        "conta": "principal",
    }
    api_client.post("/transactions", json=payload, headers=auth("alice"))
    response = api_client.get("/transactions", headers=auth("bob"))
    assert response.status_code == 200
    assert response.json() == []


def test_webhook_com_assinatura_e_idempotencia(api_client):
    body = {"message": "gastei 12,50 mercado", "message_id": "abc-1"}
    raw = json.dumps(body, separators=(",", ":")).encode()
    signature = hmac.new(
        b"dev-webhook-secret-change-me", raw, hashlib.sha256
    ).hexdigest()
    headers = {**auth("alice"), "X-Webhook-Signature": signature}
    first = api_client.post("/webhooks/whatsapp", content=raw, headers=headers)
    second = api_client.post("/webhooks/whatsapp", content=raw, headers=headers)
    assert first.status_code == 200
    assert first.json()["tipo"] == "lancamento"
    assert second.json()["tipo"] == "duplicado"