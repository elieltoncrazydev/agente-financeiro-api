import hashlib
import hmac
import json
from dataclasses import replace

from segredos_teste import TEST_API_KEY, TEST_WEBHOOK_SECRET


def _signed_webhook(api_client, body, extra_headers=None):
    raw = json.dumps(body, separators=(",", ":")).encode()
    signature = hmac.new(
        TEST_WEBHOOK_SECRET.encode(), raw, hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {TEST_API_KEY}",
        "X-Webhook-Signature": signature,
        **(extra_headers or {}),
    }
    return api_client.post("/webhooks/whatsapp", content=raw, headers=headers)


def test_header_ignorado_quando_flag_desativada(api_client):
    import api

    api.settings = replace(api.settings, allow_user_header_with_shared_key=False)
    response = api_client.post(
        "/transactions",
        json={
            "tipo": "despesa",
            "valor": "10.00",
            "categoria": "mercado",
            "conta": "principal",
        },
        headers={
            "Authorization": f"Bearer {TEST_API_KEY}",
            "X-User-ID": "mallory",
        },
    )
    assert response.status_code == 201
    assert response.json()["user_id"] == api.settings.default_user_id


def test_user_id_do_corpo_assinado_e_usado(api_client):
    import api

    response = _signed_webhook(
        api_client,
        {
            "user_id": "bob",
            "message": "gastei 12,50 mercado",
            "message_id": "corpo-1",
        },
    )
    assert response.status_code == 200
    assert api.repositories.pending.get_open("bob") is not None
    assert api.repositories.pending.get_open("alice") is None


def test_alterar_user_id_no_corpo_invalida_assinatura(api_client):
    original = {
        "user_id": "alice",
        "message": "gastei 12,50 mercado",
        "message_id": "adulterado-1",
    }
    raw_original = json.dumps(original, separators=(",", ":")).encode()
    signature = hmac.new(
        TEST_WEBHOOK_SECRET.encode(), raw_original, hashlib.sha256
    ).hexdigest()
    adulterado = {**original, "user_id": "bob"}
    response = api_client.post(
        "/webhooks/whatsapp",
        content=json.dumps(adulterado, separators=(",", ":")).encode(),
        headers={
            "Authorization": f"Bearer {TEST_API_KEY}",
            "X-Webhook-Signature": signature,
        },
    )
    assert response.status_code == 401


def test_header_x_user_id_nao_muda_usuario_no_webhook(api_client):
    import api

    response = _signed_webhook(
        api_client,
        {
            "user_id": "alice",
            "message": "gastei 12,50 mercado",
            "message_id": "header-1",
        },
        {"X-User-ID": "bob"},
    )
    assert response.status_code == 200
    assert api.repositories.pending.get_open("alice") is not None
    assert api.repositories.pending.get_open("bob") is None


def test_user_id_invalido_no_webhook_e_422(api_client):
    response = _signed_webhook(
        api_client,
        {
            "user_id": "usuario com espaço",
            "message": "gastei 12,50 mercado",
            "message_id": "invalido-1",
        },
    )
    assert response.status_code == 422


def test_token_mapeado_nao_aceita_troca_de_identidade(api_client):
    import api

    api.settings = replace(api.settings, api_keys={"token-alice": "alice"})
    response = api_client.post(
        "/transactions",
        json={
            "tipo": "despesa",
            "valor": "10.00",
            "categoria": "mercado",
            "conta": "principal",
        },
        headers={
            "Authorization": "Bearer token-alice",
            "X-User-ID": "bob",
        },
    )
    assert response.status_code == 201
    assert response.json()["user_id"] == "alice"