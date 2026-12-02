from decimal import Decimal

import pytest

from interpretador import InterpretadorLocal, parse_valor_br
from normalizacao import normalizar_mensagem


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("1.234,56", Decimal("1234.56")),
        ("1234,56", Decimal("1234.56")),
        ("1.234", Decimal("1234")),
        ("1234.56", Decimal("1234.56")),
        ("50", Decimal("50")),
        ("50,5", Decimal("50.5")),
        ("R$ 1.500", Decimal("1500")),
        ("50 reais", Decimal("50")),
    ],
)
def test_parse_valor_br(texto, esperado):
    assert parse_valor_br(texto) == esperado


@pytest.mark.parametrize("texto", ["0", "-5", "abc", ""])
def test_parse_valor_br_recusa_invalido(texto):
    assert parse_valor_br(texto) is None


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("cinquenta e cinco", "55"),
        ("cento e vinte", "120"),
        ("mil e quinhentos", "1500"),
        ("dois mil", "2000"),
    ],
)
def test_normaliza_sequencia_inteira_por_extenso(texto, esperado):
    assert normalizar_mensagem(texto)["texto_normalizado"] == esperado


@pytest.mark.parametrize(
    ("texto", "valor", "tipo", "categoria", "conta"),
    [
        ("gastei 1.234,56 mercado", "1234.56", "despesa", "mercado", "principal"),
        ("gastei R$ 1.500", "1500", "despesa", "geral", "principal"),
        ("gastei cinquenta e cinco mercado", "55", "despesa", "mercado", "principal"),
        ("paguei 50 no mercado", "50", "despesa", "mercado", "principal"),
        ("gastei 25,90 mercado", "25.90", "despesa", "mercado", "principal"),
        ("recebi 1000 salario", "1000", "receita", "salario", "principal"),
        (
            "paguei fatura nubank 350",
            "350",
            "pagamento_fatura",
            "fatura",
            "nubank",
        ),
    ],
)
def test_interpretador_local_valores_categorias_e_contas(
    texto, valor, tipo, categoria, conta
):
    result = InterpretadorLocal().interpretar(texto)
    assert result is not None
    assert Decimal(result["valor"]) == Decimal(valor)
    assert result["tipo"] == tipo
    assert result["categoria"] == categoria
    assert result["conta"] == conta


@pytest.mark.parametrize("texto", ["gastei 0", "gastei -5", "texto sem valor"])
def test_interpretador_recusa_valor_invalido_ou_ausente(texto):
    assert InterpretadorLocal().interpretar(texto) is None


def test_valor_ambiguo_nao_e_chutado():
    assert InterpretadorLocal().interpretar("gastei 50 e 20 mercado") is None