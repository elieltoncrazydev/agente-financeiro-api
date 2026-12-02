from __future__ import annotations

import re
import json
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Callable, Protocol

from normalizacao import normalizar_mensagem
import tempo


class Interpretador(Protocol):
    def interpretar(self, texto: str) -> dict | None: ...


class FallbackJsonEstrito:
    """Valida a resposta JSON de um provedor LLM antes de entrar no domínio."""

    def __init__(self, request_json: Callable[[str], str]) -> None:
        self.request_json = request_json

    def interpretar(self, texto: str) -> dict | None:
        raw = self.request_json(texto)
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("fallback LLM deve retornar um objeto JSON")
        required = {"tipo", "valor", "categoria", "conta"}
        if not required.issubset(payload):
            raise ValueError("JSON do fallback não possui os campos obrigatórios")
        if payload["tipo"] not in {"receita", "despesa", "pagamento_fatura"}:
            raise ValueError("tipo retornado pelo fallback é inválido")
        return payload


def parse_valor_br(texto: str) -> Decimal | None:
    if not isinstance(texto, str):
        return None
    raw = re.sub(r"\s+", " ", texto.strip().lower())
    raw = re.sub(r"r\$\s*", "", raw).replace("reais", "").strip()
    if raw.startswith("-") or not re.fullmatch(r"\+?\d[\d.,]*", raw):
        return None
    raw = raw.lstrip("+")
    try:
        if "." in raw and "," in raw:
            decimal_sep = "." if raw.rfind(".") > raw.rfind(",") else ","
            thousands_sep = "," if decimal_sep == "." else "."
            integer, decimal = raw.rsplit(decimal_sep, 1)
            if not 1 <= len(decimal) <= 2:
                return None
            raw = integer.replace(thousands_sep, "") + "." + decimal
        elif "," in raw:
            if raw.count(",") != 1:
                return None
            integer, decimal = raw.split(",")
            if not 1 <= len(decimal) <= 2:
                return None
            raw = integer + "." + decimal
        elif "." in raw:
            if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", raw):
                raw = raw.replace(".", "")
            elif not re.fullmatch(r"\d+\.\d{1,2}", raw):
                return None
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        return None
    return value if value.is_finite() and value > 0 else None


def _plain(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    ).lower()


CATEGORIAS = {
    "supermercado": "mercado", "mercado": "mercado", "padaria": "padaria",
    "restaurante": "restaurante", "ifood": "ifood", "uber": "uber",
    "gasolina": "gasolina", "aluguel": "aluguel", "luz": "luz",
    "internet": "internet", "farmacia": "farmacia", "salario": "salario",
    "fatura": "fatura",
}
CONTAS = ("mercado pago", "nubank", "itau", "renner", "riachuelo", "inter", "bradesco", "santander", "caixa", "c6")
STOPWORDS = {"no", "na", "em", "de", "do", "da", "um", "uma", "para", "pra", "com", "reais", "r$", "o", "a"}


def _categoria(texto: str, depois: str) -> str:
    plain = _plain(texto)
    for keyword, category in CATEGORIAS.items():
        if re.search(rf"\b{re.escape(keyword)}\b", plain):
            return category
    for word in re.findall(r"[A-Za-zÀ-ÿ]+", depois):
        if _plain(word) not in STOPWORDS:
            return _plain(word)[:80]
    return "geral"


def _conta(texto: str) -> str:
    plain = _plain(texto)
    for account in CONTAS:
        if re.search(rf"\b{re.escape(account)}\b", plain):
            return account
    return "principal"


class InterpretadorLocal:
    def interpretar(self, texto: str) -> dict | None:
        normalized = normalizar_mensagem(texto)["texto_normalizado"]
        action = re.search(r"\b(recebi|gastei|paguei)\b", str(normalized))
        if not action:
            return None
        rest = str(normalized)[action.end() :]
        candidates = list(re.finditer(r"[+-]?\d+(?:[.,]\d+)*", rest))
        if len(candidates) != 1:
            return None
        value = parse_valor_br(candidates[0].group(0))
        if value is None:
            return None
        tipo = (
            "receita"
            if action.group(1) == "recebi"
            else "pagamento_fatura"
            if "fatura" in str(normalized)
            else "despesa"
        )
        categoria = _categoria(str(normalized), rest[candidates[0].end() :])
        return {
            "tipo": tipo,
            "valor": str(value),
            "categoria": categoria,
            "conta": _conta(str(normalized)),
            "data": tempo.agora().replace(microsecond=0, tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"),
            "origem": "interpretador_local",
        }


class InterpretadorHibrido:
    def __init__(self, local: Interpretador | None = None, fallback=None) -> None:
        self.local = local or InterpretadorLocal()
        self.fallback = fallback

    def interpretar(self, texto: str) -> dict | None:
        result = self.local.interpretar(texto)
        if result is not None or self.fallback is None:
            return result
        return self.fallback.interpretar(texto)


def interpretar(texto: str, interpreter: Interpretador | None = None) -> dict | None:
    return (interpreter or InterpretadorHibrido()).interpretar(texto)


def aplicar_regras(texto: str) -> dict | None:
    return interpretar(texto)