from datetime import datetime
from decimal import Decimal

from infra.database import Database, SCHEMA_VERSION
from servicos import registrar_transacao, saldo, listar_transacoes, resumo_periodo
from validacoes import TransactionIn


def tx(tipo="despesa", valor="25.00"):
    return TransactionIn(
        tipo=tipo,
        valor=Decimal(valor),
        categoria="mercado",
        conta="principal",
        data=datetime(2026, 3, 1, 10, 0),
    )


def test_migracao_2_preserva_dados(database, repositories):
    saved = registrar_transacao("alice", tx(), repositories)
    database.initialize()
    with database.connection() as connection:
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(transactions)")
        }
        assert saved["id"] in {
            row["id"] for row in connection.execute("SELECT id FROM transactions")
        }
    assert {"excluido_em", "atualizado_em"} <= columns
    assert SCHEMA_VERSION == 2


def test_soft_delete_ignora_listagem_saldo_e_resumo(repositories):
    saved = registrar_transacao("alice", tx(), repositories)
    repositories.transactions.delete("alice", saved["id"])
    assert listar_transacoes("alice", repositories) == []
    assert saldo("alice", repositories) == Decimal("0")
    summary = resumo_periodo("alice", repositories, "2026-03-01", "2026-03-01")
    assert summary["quantidade"] == 0


def test_idor_e_404_para_listar_editar_apagar(api_client):
    from segredos_teste import TEST_API_KEY
    headers_alice = {"Authorization": "Bearer " + TEST_API_KEY, "X-User-ID": "alice"}
    headers_bob = {"Authorization": "Bearer " + TEST_API_KEY, "X-User-ID": "bob"}
    created = api_client.post(
        "/transactions",
        json={"tipo": "despesa", "valor": "25", "categoria": "mercado", "conta": "principal"},
        headers=headers_bob,
    )
    transaction_id = created.json()["id"]
    assert api_client.get("/transactions", headers=headers_alice).json() == []
    assert api_client.patch(
        f"/transactions/{transaction_id}",
        json={"valor": "30"},
        headers=headers_alice,
    ).status_code == 404
    assert api_client.delete(
        f"/transactions/{transaction_id}", headers=headers_alice
    ).status_code == 404


def test_patch_extra_forbid_e_auditoria_antes_depois(api_client):
    import api

    from segredos_teste import TEST_API_KEY
    headers = {"Authorization": "Bearer " + TEST_API_KEY, "X-User-ID": "alice"}
    created = api_client.post(
        "/transactions",
        json={"tipo": "despesa", "valor": "25", "categoria": "mercado", "conta": "principal"},
        headers=headers,
    )
    transaction_id = created.json()["id"]
    assert api_client.patch(
        f"/transactions/{transaction_id}",
        json={"valor": "30", "campo_desconhecido": "x"},
        headers=headers,
    ).status_code == 422
    updated = api_client.patch(
        f"/transactions/{transaction_id}",
        json={"valor": "30", "categoria": "padaria"},
        headers=headers,
    )
    assert updated.status_code == 200
    deleted = api_client.delete(f"/transactions/{transaction_id}", headers=headers)
    assert deleted.status_code == 204
    with api.database.connection() as connection:
        rows = connection.execute(
            "SELECT acao, antes, depois FROM audit_logs WHERE user_id='alice' ORDER BY id"
        ).fetchall()
    assert any(row["acao"] == "editar" and row["antes"] and row["depois"] for row in rows)
    assert any(row["acao"] == "apagar" and row["antes"] for row in rows)