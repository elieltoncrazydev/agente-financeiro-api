from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from banco import day_range
from infra.repositories import Repositories, hash_message
from interpretador import InterpretadorHibrido, interpretar
from validacoes import TransactionIn, transaction_data


def registrar_transacao(
    user_id: str,
    transacao: TransactionIn,
    repositories: Repositories,
) -> dict[str, Any]:
    if not user_id:
        raise ValueError("user_id obrigatório")
    return repositories.transactions.create(user_id, transaction_data(transacao))


def listar_transacoes(
    user_id: str,
    repositories: Repositories,
    data_inicio: str | None = None,
    data_fim: str | None = None,
    categoria: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    return repositories.transactions.list(
        user_id,
        data_inicio=data_inicio,
        data_fim=data_fim,
        categoria=categoria,
        limit=limit,
        offset=offset,
    )


def resumo_periodo(
    user_id: str,
    repositories: Repositories,
    data_inicio: date | datetime | str,
    data_fim: date | datetime | str,
) -> dict[str, Any]:
    start, _ = day_range(data_inicio)
    _, end = day_range(data_fim)
    return repositories.transactions.summary(user_id, start, end)


def saldo(user_id: str, repositories: Repositories) -> Decimal:
    return repositories.transactions.balance(user_id)


def salvar_orcamento(user_id: str, valor: Decimal, repositories: Repositories) -> Decimal:
    repositories.budgets.save(user_id, valor)
    return valor


def obter_orcamento(user_id: str, repositories: Repositories) -> Decimal | None:
    return repositories.budgets.get(user_id)


def processar_mensagem(
    user_id: str,
    mensagem: str,
    repositories: Repositories,
    interpreter: InterpretadorHibrido | None = None,
) -> dict[str, Any]:
    if not user_id:
        raise ValueError("user_id obrigatório")
    pending = repositories.pending.get_open(user_id)
    normalized = mensagem.strip().lower()
    if pending:
        if normalized in {"sim", "s", "confirmar", "confirmado"}:
            repositories.pending.close(pending["id"], user_id, "confirmado")
            payload = TransactionIn.model_validate(pending["payload"])
            saved = registrar_transacao(user_id, payload, repositories)
            repositories.audit.register(user_id, "confirmar", pending["payload"], saved)
            return {"tipo": "confirmado", "transacao": saved}
        if normalized in {"cancelar", "cancelei", "nao", "não", "n"}:
            repositories.pending.close(pending["id"], user_id, "cancelado")
            repositories.audit.register(user_id, "cancelar", pending["payload"])
            return {"tipo": "cancelado"}
        return {"tipo": "pendente", "reply": "Responda com Sim ou Cancelar."}

    payload = interpretar(mensagem, interpreter)
    if payload is None:
        return {"tipo": "nao_entendido", "reply": "Não entendi sua mensagem."}
    validated = TransactionIn.model_validate(payload)
    data = transaction_data(validated)
    pending_id = repositories.pending.create(user_id, data)
    repositories.audit.register(user_id, "criar_pendente", depois=data)
    return {
        "tipo": "lancamento",
        "pendencia_id": pending_id,
        "payload": data,
        "reply": f"Confirmar {data['tipo']} de R$ {validated.valor:.2f}? (Sim/Cancelar)",
    }


def processar_webhook(
    user_id: str,
    mensagem: str,
    message_id: str,
    repositories: Repositories,
) -> dict[str, Any]:
    if not message_id:
        raise ValueError("message_id obrigatório")
    message_hash = hash_message(user_id, message_id)
    if not repositories.processed_messages.register(user_id, message_hash):
        return {"tipo": "duplicado", "reply": "Mensagem já processada."}
    try:
        return processar_mensagem(user_id, mensagem, repositories)
    except Exception:
        repositories.processed_messages.unregister(user_id, message_hash)
        raise


def formatar_data_exibicao(value: str) -> str:
    return datetime.fromisoformat(value).strftime("%d/%m/%Y")