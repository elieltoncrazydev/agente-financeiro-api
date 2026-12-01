import sqlite3
from pathlib import Path
from datetime import date

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = (BASE_DIR / "financeiro.db").resolve()

print("📂 BANCO UTILIZADO:", DB_PATH)


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def criar_tabelas():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            tipo TEXT,
            valor REAL,
            categoria TEXT,
            conta TEXT,
            data TEXT,
            origem TEXT,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT UNIQUE,
            valor REAL
        )
    """)

    conn.commit()
    conn.close()


# =========================
# CONSULTAS
# =========================

def obter_gastos_do_dia(user_id, dia: date):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM transactions
        WHERE user_id = ?
        AND tipo IN ('despesa', 'pagamento_fatura')
        AND date(data) = date(?)
    """, (user_id, dia))

    dados = cursor.fetchall()
    conn.close()
    return dados


def obter_receitas_do_dia(user_id, dia: date):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM transactions
        WHERE user_id = ?
        AND tipo = 'receita'
        AND date(data) = date(?)
    """, (user_id, dia))

    dados = cursor.fetchall()
    conn.close()
    return dados


def obter_saldo(user_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) -
            SUM(CASE WHEN tipo IN ('despesa','pagamento_fatura') THEN valor ELSE 0 END)
        FROM transactions
        WHERE user_id = ?
    """, (user_id,))

    saldo = cursor.fetchone()[0] or 0
    conn.close()
    return saldo


def listar_usuarios():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT DISTINCT user_id FROM transactions")
    usuarios = [row[0] for row in cursor.fetchall()]

    conn.close()
    return usuarios


# =========================
# ORÇAMENTO
# =========================

def salvar_orcamento(user_id, valor):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO budgets (user_id, valor)
        VALUES (?, ?)
        ON CONFLICT(user_id)
        DO UPDATE SET valor = excluded.valor
    """, (user_id, valor))

    conn.commit()
    conn.close()


def obter_orcamento(user_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT valor FROM budgets WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()

    conn.close()
    return row["valor"] if row else None