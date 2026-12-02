import json
import hashlib
from infra.database import get_connection


# ========= ANTI-DUPLICIDADE =========

def gerar_hash_mensagem(user_id: str, mensagem: str) -> str:
    base = f"{user_id}:{mensagem}"
    return hashlib.sha256(base.encode()).hexdigest()


def mensagem_ja_processada(user_id: str, mensagem: str) -> bool:
    message_hash = gerar_hash_mensagem(user_id, mensagem)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM processed_messages WHERE user_id = ? AND message_hash = ?",
        (user_id, message_hash)
    )
    existe = cursor.fetchone() is not None
    conn.close()
    return existe


def registrar_mensagem_processada(user_id: str, mensagem: str):
    message_hash = gerar_hash_mensagem(user_id, mensagem)

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO processed_messages (user_id, message_hash) VALUES (?, ?)",
            (user_id, message_hash)
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


# ========= CONFIRMAÇÃO =========

def usuario_tem_pendencia(user_id: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM pending_transactions WHERE user_id = ? AND status = 'pendente'",
        (user_id,)
    )
    existe = cursor.fetchone() is not None
    conn.close()
    return existe


def criar_pendente(user_id: str, payload: dict):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO pending_transactions (user_id, payload) VALUES (?, ?)",
        (user_id, json.dumps(payload, ensure_ascii=False))
    )
    conn.commit()
    conn.close()


def obter_pendente(user_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, payload FROM pending_transactions
        WHERE user_id = ? AND status = 'pendente'
        ORDER BY criado_em DESC LIMIT 1
        """,
        (user_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return {"id": row["id"], "payload": json.loads(row["payload"])} if row else None


def atualizar_pendente(pendente_id: int, novo_payload: dict):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE pending_transactions SET payload = ? WHERE id = ?",
        (json.dumps(novo_payload, ensure_ascii=False), pendente_id)
    )
    conn.commit()
    conn.close()


def confirmar_pendente(pendente_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE pending_transactions SET status = 'confirmado' WHERE id = ?",
        (pendente_id,)
    )
    conn.commit()
    conn.close()


def cancelar_pendente(pendente_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE pending_transactions SET status = 'cancelado' WHERE id = ?",
        (pendente_id,)
    )
    conn.commit()
    conn.close()