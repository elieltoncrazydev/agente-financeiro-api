from datetime import date
from infra.database import get_connection


def gerar_resumo_diario(user_id):

    hoje = str(date.today())

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT tipo, valor, conta
        FROM transactions
        WHERE user_id = ?
        AND data = ?
    """, (user_id, hoje))

    movimentos = cursor.fetchall()
    conn.close()

    if not movimentos:
        return None

    total_gastos = 0
    total_receitas = 0
    por_conta = {}

    for m in movimentos:
        tipo = m["tipo"]
        valor = m["valor"]
        conta = m["conta"] or "principal"

        if tipo in ["despesa", "pagamento_fatura"]:
            total_gastos += valor
        elif tipo == "receita":
            total_receitas += valor

        por_conta[conta] = por_conta.get(conta, 0) + valor

    saldo = total_receitas - total_gastos

    mensagem = (
        "📊 *Resumo de Hoje*\n\n"
        f"💸 Gastos: R$ {total_gastos:.2f}\n"
        f"💰 Receitas: R$ {total_receitas:.2f}\n"
        f"📉 Saldo atual: R$ {saldo:.2f}\n\n"
        "Por conta:\n"
    )

    for conta, valor in por_conta.items():
        mensagem += f"• {conta}: R$ {valor:.2f}\n"

    return mensagem