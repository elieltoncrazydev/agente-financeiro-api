from __future__ import annotations

import re

NUMEROS_EXTENSO = {
    "zero": 0,
    "um": 1,
    "uma": 1,
    "dois": 2,
    "duas": 2,
    "três": 3,
    "tres": 3,
    "quatro": 4,
    "cinco": 5,
    "seis": 6,
    "sete": 7,
    "oito": 8,
    "nove": 9,
    "dez": 10,
    "onze": 11,
    "doze": 12,
    "treze": 13,
    "quatorze": 14,
    "catorze": 14,
    "quinze": 15,
    "vinte": 20,
    "trinta": 30,
    "quarenta": 40,
    "cinquenta": 50,
    "cem": 100,
}

CORRECOES_ASR = {"gostei": "gastei", "gostamos": "gastamos", "gostou": "gastou"}


def normalizar_mensagem(texto: str) -> dict[str, object]:
    texto = re.sub(r"\s+", " ", texto.strip().lower())
    valor_detectado = None
    for palavra in re.findall(r"\w+", texto):
        if palavra in NUMEROS_EXTENSO:
            valor_detectado = NUMEROS_EXTENSO[palavra]
            texto = re.sub(rf"\b{re.escape(palavra)}\b", str(valor_detectado), texto)
            break
    if valor_detectado is not None:
        for errado, correto in CORRECOES_ASR.items():
            texto = re.sub(rf"\b{errado}\b", correto, texto)
    return {
        "texto_normalizado": texto,
        "valor_extenso_detectado": valor_detectado is not None,
        "valor_detectado": valor_detectado,
    }