def aplicar_regras(texto: str) -> dict | None:
    """
    Analisa o texto normalizado e retorna um payload financeiro
    SEM gravar nada no banco.
    """

    palavras = texto.split()

    # exemplo simples de despesa
    if "gastei" in palavras or "paguei" in palavras:
        valor = next((int(p) for p in palavras if p.isdigit()), None)

        if not valor:
            return None

        categoria = "Outros"

        if "mercado" in palavras:
            categoria = "Alimentacao"
        elif "internet" in palavras:
            categoria = "Internet"
        elif "transporte" in palavras:
            categoria = "Transporte"

        return {
            "tipo": "despesa",
            "valor": valor,
            "categoria": categoria,
            "subcategoria": None,
            "conta": "Padrão",
            "data": "2026-02-28"  # depois tornamos automático
        }

    return None