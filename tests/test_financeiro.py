from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from servicos import listar_transacoes, registrar_transacao, resumo_periodo, saldo
from validacoes import TransactionIn


def tx(tipo, valor, categoria="mercado", data="2026-03-01 10:00:00"):
    return TransactionIn(
        tipo=tipo,
        valor=valor,
        categoria=categoria,
        conta="principal",
        data=datetime.fromisoformat(data),
    )


def test_isolamento_multiusuario(repositories):
    registrar_transacao("alice", tx("receita", "100.00"), repositories)
    registrar_transacao("bob", tx("receita", "900.00"), repositories)
    registrar_transacao("alice", tx("despesa", "25.50"), repositories)

    alice = listar_transacoes("alice", repositories)
    bob = listar_transacoes("bob", repositories)
    assert len(alice) == 2
    assert len(bob) == 1
    assert saldo("alice", repositories) == Decimal("74.50")
    assert saldo("bob", repositories) == Decimal("900")


def test_calculo_financeiro_por_periodo(repositories):
    registrar_transacao("alice", tx("receita", "1000", "salario"), repositories)
    registrar_transacao("alice", tx("despesa", "120.50"), repositories)
    result = resumo_periodo("alice", repositories, "2026-03-01", "2026-03-01")
    assert result["total_receitas"] == Decimal("1000")
    assert result["total_despesas"] == Decimal("120.50")
    assert result["saldo"] == Decimal("879.50")


def test_inputs_invalidos():
    with pytest.raises(ValidationError):
        tx("despesa", 0)
    with pytest.raises(ValidationError):
        TransactionIn(
            tipo="despesa",
            valor=10,
            categoria="x" * 81,
            conta="principal",
        )
    with pytest.raises(ValidationError):
        TransactionIn(
            tipo="invalido",
            valor=10,
            categoria="mercado",
            conta="principal",
        )