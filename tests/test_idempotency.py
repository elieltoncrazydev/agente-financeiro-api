import hashlib
import hmac
import json

import pytest

import servicos
from infra.repositories import hash_message
from segredos_teste import TEST_API_KEY, TEST_WEBHOOK_SECRET


def _post_webhook(api_client, body):
    raw = json.dumps(body, separators=(",", ":")).encode()
    signature = hmac.new(
        TEST_WEBHOOK_SECRET.encode(), raw, hashlib.sha256
    ).hexdigest()
    return api_client.post(
        "/webhooks/whatsapp",
        content=raw,
        headers={
            "Authorization": f"Bearer {TEST_API_KEY}",
            "X-Webhook-Signature": signature,
        },
    )


def test_message_id_ausente_e_422(api_client):
    response = _post_webhook(
        api_client,
        {"user_id": "alice", "message": "gastei 12,50 mercado"},
    )
    assert response.status_code == 422


def test_mesmo_texto_com_message_ids_diferentes_nao_e_duplicado(repositories):
    first = servicos.processar_webhook(
        "alice", "gastei 12,50 mercado", "msg-1", repositories
    )
    assert first["tipo"] == "lancamento"
    repositories.pending.close(first["pendencia_id"], "alice", "cancelado")
    second = servicos.processar_webhook(
        "alice", "gastei 12,50 mercado", "msg-2", repositories
    )
    assert second["tipo"] == "lancamento"


def test_mesmo_message_id_com_texto_diferente_e_duplicado(repositories):
    first = servicos.processar_webhook(
        "alice", "gastei 12,50 mercado", "msg-3", repositories
    )
    second = servicos.processar_webhook(
        "alice", "recebi 500 salario", "msg-3", repositories
    )
    assert first["tipo"] == "lancamento"
    assert second["tipo"] == "duplicado"
    assert repositories.processed_messages.exists(
        "alice", hash_message("alice", "msg-3")
    )


def test_sim_em_dois_lancamentos_confirmados_sao_processados(repositories):
    first = servicos.processar_webhook(
        "alice", "gastei 12,50 mercado", "expense-1", repositories
    )
    confirmed_first = servicos.processar_webhook(
        "alice", "sim", "yes-1", repositories
    )
    second = servicos.processar_webhook(
        "alice", "gastei 30 padaria", "expense-2", repositories
    )
    confirmed_second = servicos.processar_webhook(
        "alice", "sim", "yes-2", repositories
    )
    assert first["tipo"] == "lancamento"
    assert confirmed_first["tipo"] == "confirmado"
    assert second["tipo"] == "lancamento"
    assert confirmed_second["tipo"] == "confirmado"


def test_falha_no_processamento_permite_reprocessar(repositories, monkeypatch):
    def falhar(*args, **kwargs):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(servicos, "processar_mensagem", falhar)
    with pytest.raises(RuntimeError, match="falha simulada"):
        servicos.processar_webhook(
            "alice", "gastei 12,50 mercado", "retry-1", repositories
        )

    monkeypatch.undo()
    response = servicos.processar_webhook(
        "alice", "gastei 12,50 mercado", "retry-1", repositories
    )
    assert response["tipo"] == "lancamento"