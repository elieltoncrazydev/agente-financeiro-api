from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import time
from collections import defaultdict, deque
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from banco import day_range
from config import Settings, get_settings
from infra.database import Database
from infra.repositories import Repositories
from servicos import (
    listar_transacoes,
    obter_orcamento,
    processar_webhook,
    resumo_periodo,
    salvar_orcamento,
    saldo,
    registrar_transacao,
)
from validacoes import BudgetIn, MessageIn, TransactionIn, TransactionPatch, transaction_data
import tempo

settings = get_settings()
settings.validate_secrets()  # recusa iniciar com segredo fraco
database = Database(settings.database_path)
database.initialize()
repositories = Repositories.create(database)
bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)
_rate_limit_events: dict[str, deque[float]] = defaultdict(deque)

app = FastAPI(title="Agente Financeiro API", version="1.0.0")


@app.exception_handler(Exception)
async def internal_error_handler(request: Request, exc: Exception) -> JSONResponse:
    user = request.headers.get("X-User-ID", "")
    masked_user = f"***{user[-4:]}" if user else "***"
    logger.error(
        "erro interno no request; identificador=%s; tipo=%s",
        masked_user,
        type(exc).__name__,
    )
    return JSONResponse(status_code=500, content={"detail": "erro interno"})
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "X-API-Key",
        "Content-Type",
        "X-User-ID",
        "X-Webhook-Signature",
    ],
)


def _user_id(
    token: str | None,
    header_user_id: str | None,
    current_settings: Settings,
) -> str:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token ou X-API-Key obrigatório",
        )
    mapped = current_settings.api_keys.get(token)
    shared_ok = bool(current_settings.api_key) and hmac.compare_digest(
        token, current_settings.api_key
    )
    if not mapped and not shared_ok:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")
    if mapped:
        user_id = mapped
    elif current_settings.allow_user_header_with_shared_key:
        user_id = header_user_id
    else:
        user_id = current_settings.default_user_id
    if not user_id and current_settings.allow_user_header_with_shared_key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-User-ID obrigatório")
    if len(user_id) > 120 or not user_id.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="user_id inválido")
    return user_id


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    x_api_key: Annotated[str | None, Header()] = None,
    x_user_id: Annotated[str | None, Header()] = None,
) -> str:
    token = credentials.credentials if credentials else x_api_key
    if credentials and credentials.scheme.lower() != "bearer":
        token = None
    return _user_id(token, x_user_id, settings)


def _json_value(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return value


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/transactions", status_code=201)
def create_transaction(item: TransactionIn, user_id: str = Depends(current_user)):
    return _json_value(registrar_transacao(user_id, item, repositories))


@app.patch("/transactions/{transaction_id}")
def update_transaction(
    transaction_id: int,
    item: TransactionPatch,
    user_id: str = Depends(current_user),
):
    before = repositories.transactions.get(user_id, transaction_id)
    if before is None:
        raise HTTPException(status_code=404, detail="transação não encontrada")
    editable = {"tipo", "valor", "categoria", "conta", "data", "descricao"}
    merged = {
        key: before[key]
        for key in editable
    }
    merged.update(item.model_dump(exclude_unset=True))
    validated = TransactionIn.model_validate(merged)
    after = repositories.transactions.update(user_id, transaction_id, transaction_data(validated))
    if after is None:
        raise HTTPException(status_code=404, detail="transação não encontrada")
    repositories.audit.register(user_id, "editar", before, after)
    return _json_value(after)


@app.delete("/transactions/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: int, user_id: str = Depends(current_user)):
    before = repositories.transactions.delete(user_id, transaction_id)
    if before is None:
        raise HTTPException(status_code=404, detail="transação não encontrada")
    repositories.audit.register(user_id, "apagar", before)


@app.get("/transactions")
def get_transactions(
    user_id: str = Depends(current_user),
    categoria: str | None = Query(default=None, max_length=80),
    data_inicio: date | None = None,
    data_fim: date | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    start = data_inicio.isoformat() + " 00:00:00" if data_inicio else None
    end = (data_fim + timedelta(days=1)).isoformat() + " 00:00:00" if data_fim else None
    return _json_value(listar_transacoes(user_id, repositories, start, end, categoria, limit, offset))


@app.get("/summary")
def get_summary(
    user_id: str = Depends(current_user),
    data_inicio: date | None = None,
    data_fim: date | None = None,
):
    start = data_inicio or tempo.hoje()
    end = data_fim or start
    return _json_value(resumo_periodo(user_id, repositories, start, end))


@app.get("/balance")
def get_balance(user_id: str = Depends(current_user)):
    return {"saldo": str(saldo(user_id, repositories))}


@app.post("/budget")
def set_budget(item: BudgetIn, user_id: str = Depends(current_user)):
    return {"valor": str(salvar_orcamento(user_id, item.valor, repositories))}


@app.get("/budget")
def get_budget(user_id: str = Depends(current_user)):
    value = obter_orcamento(user_id, repositories)
    return {"valor": str(value) if value is not None else None}


@app.post("/interpret")
def interpret_message(item: MessageIn, user_id: str = Depends(current_user)):
    from interpretador import interpretar

    return _json_value(interpretar(item.message)) or {"tipo": "nao_entendido"}


@app.post("/webhooks/{provider}")
async def webhook(
    provider: str,
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    x_api_key: Annotated[str | None, Header()] = None,
    x_user_id: Annotated[str | None, Header()] = None,
    x_webhook_signature: Annotated[str | None, Header()] = None,
):
    if provider not in {"whatsapp", "telegram"}:
        raise HTTPException(status_code=404, detail="provider não suportado")
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.max_body_bytes:
                raise HTTPException(status_code=413, detail="corpo excede o limite")
        except ValueError:
            pass
    body = await request.body()
    if len(body) > settings.max_body_bytes:
        raise HTTPException(status_code=413, detail="corpo excede o limite")
    secret = settings.webhook_secret_for(provider)
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    supplied = (x_webhook_signature or "").removeprefix("sha256=")
    if not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="assinatura inválida")
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="JSON inválido") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="JSON deve ser um objeto")
    user_id = payload.get("user_id")
    if not isinstance(user_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:@+\-]{1,120}", user_id):
        raise HTTPException(status_code=422, detail="user_id inválido")
    message_id = payload.get("message_id")
    if not isinstance(message_id, str) or not message_id.strip():
        raise HTTPException(status_code=422, detail="message_id obrigatório")
    token = credentials.credentials if credentials else x_api_key
    _user_id(token, settings.default_user_id, settings)
    now = time.monotonic()
    events = _rate_limit_events[user_id]
    while events and now - events[0] >= 60:
        events.popleft()
    if len(events) >= settings.rate_limit_per_minute:
        raise HTTPException(status_code=429, detail="limite de requisições excedido")
    events.append(now)
    message = payload.get("message") or payload.get("text")
    if not isinstance(message, str) or not message.strip():
        raise HTTPException(status_code=422, detail="message obrigatório")
    if len(message) > settings.max_message_length:
        raise HTTPException(status_code=422, detail="message excede o limite")
    result = processar_webhook(user_id, message, message_id, repositories)
    return _json_value(result)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api:app", host=os.getenv("HOST", "127.0.0.1"), port=8000)