from __future__ import annotations

import re
import json
from datetime import datetime
from typing import Callable, Protocol

from normalizacao import normalizar_mensagem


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


class InterpretadorLocal:
    def interpretar(self, texto: str) -> dict | None:
        normalized = normalizar_mensagem(texto)["texto_normalizado"]
        match = re.search(
            r"\b(recebi|gastei|paguei)\b\s+(?:r\$\s*)?"
            r"([0-9]+(?:[,.][0-9]{1,2})?)",
            str(normalized),
        )
        if not match:
            return None
        action, value = match.groups()
        tipo = (
            "receita"
            if action == "recebi"
            else "pagamento_fatura"
            if "fatura" in str(normalized)
            else "despesa"
        )
        words = str(normalized).split()
        categoria = "fatura" if tipo == "pagamento_fatura" else (
            words[2] if len(words) > 2 else "geral"
        )
        return {
            "tipo": tipo,
            "valor": value.replace(",", "."),
            "categoria": categoria[:80],
            "conta": "principal",
            "data": datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S"),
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