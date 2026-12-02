# core/normalizacao.py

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
    "dezesseis": 16,
    "dezessete": 17,
    "dezoito": 18,
    "dezenove": 19,
    "vinte": 20,
    "trinta": 30,
    "quarenta": 40,
    "cinquenta": 50,
    "sessenta": 60,
    "setenta": 70,
    "oitenta": 80,
    "noventa": 90,
    "cem": 100,
    "cento": 100
}

# Correções semânticas comuns de ASR (PT-BR)
CORRECOES_ASR = {
    "gostei": "gastei",
    "gostamos": "gastamos",
    "gostou": "gastou"
}


def normalizar_mensagem(texto: str) -> dict:
    """
    Retorna:
    {
        "texto_normalizado": str,
        "valor_extenso_detectado": bool,
        "valor_detectado": int | None
    }
    """
    texto = texto.lower()

    # 1️⃣ Detectar número por extenso
    palavras = re.findall(r"\w+", texto)
    valor_detectado = None

    for palavra in palavras:
        if palavra in NUMEROS_EXTENSO:
            valor_detectado = NUMEROS_EXTENSO[palavra]
            texto = re.sub(rf"\b{palavra}\b", str(valor_detectado), texto)
            break

    # 2️⃣ Correção semântica SOMENTE se houver valor detectado
    if valor_detectado is not None:
        for errado, correto in CORRECOES_ASR.items():
            texto = re.sub(rf"\b{errado}\b", correto, texto)

    return {
        "texto_normalizado": texto,
        "valor_extenso_detectado": valor_detectado is not None,
        "valor_detectado": valor_detectado
    }