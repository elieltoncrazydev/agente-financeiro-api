from decimal import Decimal


def formatar_reais(valor) -> str:
    """Devolve o valor no padrão brasileiro: 1234.5 -> 'R$ 1.234,50'."""
    texto = f"{Decimal(str(valor)):,.2f}"  # 1,234.50 (padrão americano)
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"