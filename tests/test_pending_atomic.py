from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from infra.repositories import SQLitePendingRepository
from servicos import processar_mensagem
from validacoes import TransactionIn, transaction_data


def _payload(valor="12.50"):
    return transaction_data(
        TransactionIn(
            tipo="despesa",
            valor=Decimal(valor),
            categoria="mercado",
            conta="principal",
        )
    )


def test_dupla_confirmacao_gera_uma_transacao(repositories):
    pending_id = repositories.pending.create("alice", _payload())
    first = repositories.pending.confirm_pending("alice", pending_id)
    second = repositories.pending.confirm_pending("alice", pending_id)
    assert first is not None
    assert second is None
    assert len(repositories.transactions.list("alice")) == 1


def test_falha_no_insert_mantem_pendente(repositories, monkeypatch):
    pending_id = repositories.pending.create("alice", _payload())
    with repositories.database.connection() as connection:
        connection.execute(
            """
            CREATE TRIGGER falha_confirmacao
            BEFORE INSERT ON transactions
            BEGIN
                SELECT RAISE(ABORT, 'falha no insert');
            END
            """
        )
    with pytest.raises(Exception, match="falha no insert"):
        repositories.pending.confirm_pending("alice", pending_id)
    assert repositories.pending.get_open("alice") is not None


def test_pendente_expirada_e_cancelada_com_auditoria(repositories):
    pending_id = repositories.pending.create("alice", _payload())
    old = (datetime.now() - timedelta(minutes=11)).strftime("%Y-%m-%d %H:%M:%S")
    with repositories.database.connection() as connection:
        connection.execute(
            "UPDATE pending_transactions SET criado_em=? WHERE id=?",
            (old, pending_id),
        )
    assert repositories.pending.get_open("alice") is None
    with repositories.database.connection() as connection:
        row = connection.execute(
            "SELECT status FROM pending_transactions WHERE id=?", (pending_id,)
        ).fetchone()
        audit = connection.execute(
            "SELECT acao FROM audit_logs WHERE user_id='alice' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    assert row["status"] == "cancelado"
    assert audit["acao"] == "expirar"


def test_usuario_b_nao_confirma_pendencia_de_a(repositories):
    pending_id = repositories.pending.create("alice", _payload())
    assert repositories.pending.confirm_pending("bob", pending_id) is None
    assert repositories.pending.get_open("alice") is not None


def test_mensagem_durante_pendencia_repete_resumo(repositories):
    processar_mensagem("alice", "gastei 12,50 mercado", repositories)
    response = processar_mensagem("alice", "qualquer coisa", repositories)
    assert response["tipo"] == "pendente"
    assert "12.50" in response["reply"]
    assert "mercado" in response["reply"]