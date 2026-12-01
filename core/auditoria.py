import json
from infra.database import get_connection


def registrar_auditoria(
    user_id: str,
    acao: str,
    antes: dict | None = None,
    depois: dict | None = None
):
    """
    Registra um evento de auditoria.
    - user_id: identificador do usuário
    - acao: tipo da ação (create_pendente, editar_pendente, confirmar, cancelar, ignorado)
    - antes: estado antes da ação
    - depois: estado depois da ação
    """

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO audit_logs (user_id, acao, antes, depois)
        VALUES (?, ?, ?, ?)
        """,
        (
            user_id,
            acao,
            json.dumps(antes, ensure_ascii=False) if antes else None,
            json.dumps(depois, ensure_ascii=False) if depois else None,
        )
    )

    conn.commit()
    conn.close()