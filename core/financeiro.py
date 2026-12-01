from datetime import date
import re
from infra.database import get_connection

# ==========================
# LISTA DE BANCOS / CONTAS
# ==========================
BANCOS = [
    "itau",
    "itaú",
    "nubank",
    "mercado pago",
    "renner",
    "riachuelo"
]


# ==========================
# PROCESSAMENTO PRINCIPAL
# ==========================
def processar_mensagem(user_id, mensagem=None, payload_confirmado=None):

    if payload_confirmado:
        salvar_transacao(user_id, payload_confirmado)
        return {"tipo": "confirmado"}

    if not mensagem:
        return None

    texto = mensagem.lower().strip()
    palavras = texto.split()

    # RECEITA
    if "recebi" in palavras:
        valor = extrair_valor(texto)
        conta = extrair_conta(texto)
        categoria = extrair_categoria(texto)

        payload = {
            "tipo": "receita",
            "valor": valor,
            "categoria": categoria,
            "conta": conta,
            "data": str(date.today()),
            "origem": "whatsapp"
        }

        return {"tipo": "lancamento", "payload": payload}

    # PAGAMENTO DE FATURA
    if "paguei" in palavras and "fatura" in palavras:
        valor = extrair_valor(texto)
        conta = extrair_conta(texto)

        payload = {
            "tipo": "pagamento_fatura",
            "valor": valor,
            "categoria": "fatura",
            "conta": conta,
            "data": str(date.today()),
            "origem": "whatsapp"
        }

        return {"tipo": "lancamento", "payload": payload}

    # DESPESA
    if "gastei" in palavras:
        valor = extrair_valor(texto)
        conta = extrair_conta(texto)
        categoria = extrair_categoria(texto)

        payload = {
            "tipo": "despesa",
            "valor": valor,
            "categoria": categoria,
            "conta": conta,
            "data": str(date.today()),
            "origem": "whatsapp"
        }

        return {"tipo": "lancamento", "payload": payload}

    return {"reply": "Não entendi sua mensagem."}


# ==========================
# EXTRAÇÃO DE VALOR (SUPORTE , E .)
# ==========================
def extrair_valor(texto):

    match = re.search(r"\d+[.,]?\d*", texto)

    if not match:
        return 0.0

    valor_str = match.group()
    valor_str = valor_str.replace(",", ".")

    try:
        return float(valor_str)
    except:
        return 0.0


# ==========================
# EXTRAÇÃO DE CONTA
# ==========================
def extrair_conta(texto):
    for banco in BANCOS:
        if banco in texto:
            return banco
    return "principal"


# ==========================
# EXTRAÇÃO DE CATEGORIA
# ==========================
def extrair_categoria(texto):
    palavras = texto.split()
    if len(palavras) >= 3:
        return palavras[2]
    return "geral"


# ==========================
# SALVAR TRANSAÇÃO
# ==========================
def salvar_transacao(user_id, payload):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO transactions (
            user_id,
            tipo,
            valor,
            categoria,
            conta,
            data,
            origem
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        payload["tipo"],
        payload["valor"],
        payload["categoria"],
        payload["conta"],
        payload["data"],
        payload["origem"]
    ))

    conn.commit()
    conn.close()