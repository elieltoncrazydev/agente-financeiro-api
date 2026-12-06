import pytest

from formatacao import formatar_reais


@pytest.mark.parametrize(
    "valor, esperado",
    [
        ("1234.56", "R$ 1.234,56"),
        (5, "R$ 5,00"),
        ("0.5", "R$ 0,50"),
        ("1000000", "R$ 1.000.000,00"),
    ],
)
def test_formatar_reais(valor, esperado):
    assert formatar_reais(valor) == esperado