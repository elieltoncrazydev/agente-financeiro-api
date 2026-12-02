from __future__ import annotations

import re

NUMEROS_EXTENSO = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2,
    "três": 3, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
    "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11,
    "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14,
    "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18,
    "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40,
    "cinquenta": 50, "sessenta": 60, "setenta": 70, "oitenta": 80,
    "noventa": 90, "cem": 100, "cento": 100, "duzentos": 200,
    "trezentos": 300, "quatrocentos": 400, "quinhentos": 500,
    "seiscentos": 600, "setecentos": 700, "oitocentos": 800,
    "novecentos": 900, "mil": 1000,
}

CORRECOES_ASR = {"gostei": "gastei", "gostamos": "gastamos", "gostou": "gastou"}

_PALAVRAS_NUMERO = "|".join(
    re.escape(word) for word in sorted(NUMEROS_EXTENSO, key=len, reverse=True)
)
_SEQUENCIA_NUMERICA = re.compile(
    rf"\b(?:{_PALAVRAS_NUMERO})(?:(?:\s+e)?\s+(?:{_PALAVRAS_NUMERO}))*\b"
)


def _valor_por_extenso(frase: str) -> int:
    total = 0
    atual = 0
    for palavra in re.findall(r"\w+", frase):
        if palavra == "e":
            continue
        valor = NUMEROS_EXTENSO.get(palavra)
        if valor is None:
            continue
        if palavra == "mil":
            total += (atual or 1) * 1000
            atual = 0
        else:
            atual += valor
    return total + atual


def normalizar_mensagem(texto: str) -> dict[str, object]:
    texto = re.sub(r"\s+", " ", texto.strip().lower())
    detectados: list[int] = []

    def substituir(match: re.Match[str]) -> str:
        value = _valor_por_extenso(match.group(0))
        detectados.append(value)
        return str(value)

    texto = _SEQUENCIA_NUMERICA.sub(substituir, texto)
    for errado, correto in CORRECOES_ASR.items():
        texto = re.sub(rf"\b{errado}\b", correto, texto)
    return {
        "texto_normalizado": texto,
        "valor_extenso_detectado": bool(detectados),
        "valor_detectado": detectados[0] if detectados else None,
    }