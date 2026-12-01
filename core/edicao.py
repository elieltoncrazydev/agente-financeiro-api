def aplicar_edicao(payload: dict, mensagem: str) -> dict:
    palavras = mensagem.split()

    if palavras[0] == "valor" and len(palavras) >= 2:
        payload["valor"] = float(palavras[1])

    elif palavras[0] == "categoria" and len(palavras) >= 2:
        payload["categoria"] = palavras[1].capitalize()

    elif palavras[0] == "data" and len(palavras) >= 2:
        if palavras[1] == "ontem":
            payload["data"] = "2026-02-27"
        elif palavras[1] == "hoje":
            payload["data"] = "2026-02-28"

    return payload