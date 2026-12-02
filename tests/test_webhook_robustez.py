import hashlib
import hmac
import json

from segredos_teste import TEST_API_KEY, TEST_WEBHOOK_SECRET


def signed_headers(raw: bytes):
    signature = hmac.new(
        TEST_WEBHOOK_SECRET.encode(), raw, hashlib.sha256
    ).hexdigest()
    return {
        "Authorization": f"Bearer {TEST_API_KEY}",
        "X-Webhook-Signature": signature,
    }


def body(message="gastei 10 mercado", message_id="robust-1"):
    return json.dumps(
        {"user_id": "alice", "message": message, "message_id": message_id},
        separators=(",", ":"),
    ).encode()


def test_corpo_gigante_e_413(api_client):
    raw = body("x" * 70000)
    response = api_client.post(
        "/webhooks/whatsapp", content=raw, headers=signed_headers(raw)
    )
    assert response.status_code == 413


def test_json_lista_e_422(api_client):
    raw = b"[]"
    response = api_client.post(
        "/webhooks/whatsapp", content=raw, headers=signed_headers(raw)
    )
    assert response.status_code == 422


def test_31a_mensagem_na_janela_e_429(api_client):
    for index in range(30):
        raw = body(message_id=f"rate-{index}")
        response = api_client.post(
            "/webhooks/whatsapp", content=raw, headers=signed_headers(raw)
        )
        assert response.status_code == 200
    raw = body(message_id="rate-30")
    response = api_client.post(
        "/webhooks/whatsapp", content=raw, headers=signed_headers(raw)
    )
    assert response.status_code == 429


def test_excecao_interna_nao_vaza_detalhes(api_client, monkeypatch):
    import api

    api_client._transport.raise_server_exceptions = False
    def fail(*args, **kwargs):
        raise RuntimeError("segredo interno telefone 5511999999999 token super-secreto")

    monkeypatch.setattr(api, "processar_webhook", fail)
    raw = body(message_id="error-1")
    response = api_client.post(
        "/webhooks/whatsapp", content=raw, headers=signed_headers(raw)
    )
    assert response.status_code == 500
    assert response.json() == {"detail": "erro interno"}
    assert "super-secreto" not in response.text