from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field, field_validator

import tempo


class TransactionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: str = Field(pattern="^(receita|despesa|pagamento_fatura)$")
    valor: Decimal = Field(gt=0, le=Decimal("100000000"))
    categoria: str = Field(min_length=1, max_length=80)
    conta: str = Field(min_length=1, max_length=80)
    data: datetime | None = None
    origem: str = Field(default="app", min_length=1, max_length=30)
    descricao: str | None = Field(default=None, max_length=250)

    @field_validator("valor", mode="before")
    @classmethod
    def parse_value(cls, value: object) -> Decimal:
        try:
            parsed = Decimal(str(value).replace(",", "."))
        except (InvalidOperation, ValueError):
            raise ValueError("valor inválido") from None
        if not parsed.is_finite() or (parsed * 100).quantize(Decimal("1")) < 1:
            raise ValueError("valor inválido")
        return parsed

    @field_validator("data")
    @classmethod
    def remove_microseconds(cls, value: datetime | None) -> datetime | None:
        return value.replace(microsecond=0) if value else value


class TransactionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: str | None = Field(default=None, pattern="^(receita|despesa|pagamento_fatura)$")
    valor: Decimal | None = Field(default=None, gt=0, le=Decimal("100000000"))
    categoria: str | None = Field(default=None, min_length=1, max_length=80)
    conta: str | None = Field(default=None, min_length=1, max_length=80)
    data: datetime | None = None
    descricao: str | None = Field(default=None, max_length=250)


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000)


class BudgetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    valor: Decimal = Field(gt=0, le=Decimal("100000000"))

    @field_validator("valor", mode="before")
    @classmethod
    def parse_value(cls, value: object) -> Decimal:
        try:
            parsed = Decimal(str(value).replace(",", "."))
        except (InvalidOperation, ValueError):
            raise ValueError("valor inválido") from None
        if (
            not parsed.is_finite()
            or parsed <= 0
            or (parsed * 100).quantize(Decimal("1")) < 1
        ):
            raise ValueError("valor deve ser maior que zero")
        return parsed


def cents(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal("1")))


def transaction_data(item: TransactionIn) -> dict[str, object]:
    moment = (item.data or tempo.agora()).replace(microsecond=0)
    return {
        "tipo": item.tipo,
        "valor": item.valor,
        "categoria": item.categoria.strip(),
        "conta": item.conta.strip(),
        "data": moment.replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"),
        "origem": item.origem.strip(),
        "descricao": item.descricao.strip() if item.descricao else None,
    }


def validar_valor(texto: str) -> float | None:
    try:
        value = Decimal(texto.replace(",", "."))
    except (InvalidOperation, ValueError):
        return None
    return float(value) if value > 0 else None


def validar_mes_ano(mes: str, ano: str) -> bool:
    if not (mes.isdigit() and ano.isdigit()):
        return False
    return 1 <= int(mes) <= 12 and 2000 <= int(ano) <= 2100