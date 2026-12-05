from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any, Protocol

import tempo
from config import get_settings
from infra.database import Database, iso_now


def to_cents(value: Decimal | str | float | int) -> int:
    return int((Decimal(str(value)) * 100).quantize(Decimal("1")))


def from_cents(value: int | None) -> Decimal:
    return Decimal(value or 0) / Decimal(100)


class TransactionRepository(Protocol):
    def create(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]: ...

    def list(
        self,
        user_id: str,
        data_inicio: str | None = None,
        data_fim: str | None = None,
        categoria: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]: ...

    def summary(
        self, user_id: str, data_inicio: str, data_fim: str
    ) -> dict[str, Any]: ...

    def balance(self, user_id: str) -> Decimal: ...

    def list_users(self) -> list[str]: ...

    def get(self, user_id: str, transaction_id: int) -> dict[str, Any] | None: ...

    def update(
        self, user_id: str, transaction_id: int, data: dict[str, Any]
    ) -> dict[str, Any] | None: ...

    def delete(self, user_id: str, transaction_id: int) -> dict[str, Any] | None: ...


class SQLiteTransactionRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        self.database.ensure_user(user_id)
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO transactions(
                    user_id, tipo, valor_centavos, categoria, conta, data,
                    origem, descricao, criado_em
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    data["tipo"],
                    to_cents(data["valor"]),
                    data["categoria"],
                    data["conta"],
                    data["data"],
                    data["origem"],
                    data.get("descricao"),
                    iso_now(),
                ),
            )
            transaction_id = int(cursor.lastrowid)
        return {**data, "id": transaction_id, "user_id": user_id}

    def list(
        self,
        user_id: str,
        data_inicio: str | None = None,
        data_fim: str | None = None,
        categoria: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["user_id = ?", "excluido_em IS NULL"]
        params: list[Any] = [user_id]
        if data_inicio:
            clauses.append("data >= ?")
            params.append(data_inicio)
        if data_fim:
            clauses.append("data < ?")
            params.append(data_fim)
        if categoria:
            clauses.append("categoria = ?")
            params.append(categoria)
        query = f"""
            SELECT * FROM transactions
            WHERE {' AND '.join(clauses)}
            ORDER BY data DESC, id DESC
            LIMIT ? OFFSET ?
            """  # nosec B608 - cláusulas fixas; valores são parametrizados.
        params.extend([max(1, min(limit, 200)), max(0, offset)])
        with self.database.connection() as connection:
            rows = connection.execute(
                query,
                params,
            ).fetchall()
        return [self._to_dict(row) for row in rows]

    def summary(
        self, user_id: str, data_inicio: str, data_fim: str
    ) -> dict[str, Any]:
        with self.database.connection() as connection:
            totals = connection.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN tipo='receita'
                        THEN valor_centavos ELSE 0 END), 0) AS receitas,
                    COALESCE(SUM(CASE WHEN tipo IN ('despesa','pagamento_fatura')
                        THEN valor_centavos ELSE 0 END), 0) AS despesas,
                    COUNT(*) AS quantidade
                FROM transactions
                WHERE user_id = ? AND excluido_em IS NULL AND data >= ? AND data < ?
                """,
                (user_id, data_inicio, data_fim),
            ).fetchone()
            categories = connection.execute(
                """
                SELECT categoria,
                    COALESCE(SUM(CASE WHEN tipo IN ('despesa','pagamento_fatura')
                        THEN valor_centavos ELSE 0 END), 0) AS despesas
                FROM transactions
                WHERE user_id = ? AND excluido_em IS NULL AND data >= ? AND data < ?
                GROUP BY categoria
                ORDER BY despesas DESC
                """,
                (user_id, data_inicio, data_fim),
            ).fetchall()
        receitas = from_cents(int(totals["receitas"]))
        despesas = from_cents(int(totals["despesas"]))
        return {
            "total_receitas": receitas,
            "total_despesas": despesas,
            "saldo": receitas - despesas,
            "quantidade": int(totals["quantidade"]),
            "por_categoria": {
                row["categoria"]: from_cents(int(row["despesas"])) for row in categories
            },
        }

    def balance(self, user_id: str) -> Decimal:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT COALESCE(SUM(CASE WHEN tipo='receita'
                    THEN valor_centavos ELSE -valor_centavos END), 0) AS saldo
                FROM transactions WHERE user_id = ? AND excluido_em IS NULL
                """,
                (user_id,),
            ).fetchone()
        return from_cents(int(row["saldo"]))

    def list_users(self) -> list[str]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT DISTINCT user_id FROM transactions ORDER BY user_id"
            ).fetchall()
        return [str(row["user_id"]) for row in rows]

    def get(self, user_id: str, transaction_id: int) -> dict[str, Any] | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM transactions WHERE id=? AND user_id=? AND excluido_em IS NULL",
                (transaction_id, user_id),
            ).fetchone()
        return self._to_dict(row) if row else None

    def update(
        self, user_id: str, transaction_id: int, data: dict[str, Any]
    ) -> dict[str, Any] | None:
        before = self.get(user_id, transaction_id)
        if before is None:
            return None
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE transactions SET tipo=?, valor_centavos=?, categoria=?, conta=?,
                   data=?, descricao=?, atualizado_em=?
                   WHERE id=? AND user_id=? AND excluido_em IS NULL""",
                (data["tipo"], to_cents(data["valor"]), data["categoria"], data["conta"],
                 data["data"], data.get("descricao"), iso_now(), transaction_id, user_id),
            )
        return self.get(user_id, transaction_id)

    def delete(self, user_id: str, transaction_id: int) -> dict[str, Any] | None:
        before = self.get(user_id, transaction_id)
        if before is None:
            return None
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE transactions SET excluido_em=?, atualizado_em=? WHERE id=? AND user_id=? AND excluido_em IS NULL",
                (iso_now(), iso_now(), transaction_id, user_id),
            )
        return before

    @staticmethod
    def _to_dict(row: Any) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "user_id": row["user_id"],
            "tipo": row["tipo"],
            "valor": from_cents(int(row["valor_centavos"])),
            "categoria": row["categoria"],
            "conta": row["conta"],
            "data": row["data"],
            "origem": row["origem"],
            "descricao": row["descricao"],
            "criado_em": row["criado_em"],
        }


class BudgetRepository(Protocol):
    def save(self, user_id: str, valor: Decimal) -> None: ...

    def get(self, user_id: str) -> Decimal | None: ...


class SQLiteBudgetRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def save(self, user_id: str, valor: Decimal) -> None:
        self.database.ensure_user(user_id)
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO budgets(user_id, valor_centavos, atualizado_em)
                VALUES(?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    valor_centavos=excluded.valor_centavos,
                    atualizado_em=excluded.atualizado_em
                """,
                (user_id, to_cents(valor), iso_now()),
            )

    def get(self, user_id: str) -> Decimal | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT valor_centavos FROM budgets WHERE user_id=?", (user_id,)
            ).fetchone()
        return from_cents(int(row["valor_centavos"])) if row else None


class PendingRepository(Protocol):
    def create(self, user_id: str, payload: dict[str, Any]) -> int: ...

    def get_open(self, user_id: str) -> dict[str, Any] | None: ...

    def close(self, pending_id: int, user_id: str, status: str) -> None: ...

    def confirm_pending(self, user_id: str, pending_id: int) -> dict[str, Any] | None: ...


class SQLitePendingRepository:
    def __init__(self, database: Database, ttl_minutes: int | None = None) -> None:
        self.database = database
        self.ttl_minutes = (
            ttl_minutes if ttl_minutes is not None else get_settings().pending_ttl_minutes
        )

    def create(self, user_id: str, payload: dict[str, Any]) -> int:
        self.database.ensure_user(user_id)
        serialized = json.dumps(payload, ensure_ascii=False, default=str)
        now = iso_now()
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO pending_transactions(
                    user_id, payload, status, criado_em, atualizado_em
                ) VALUES(?, ?, 'pendente', ?, ?)
                """,
                (user_id, serialized, now, now),
            )
            return int(cursor.lastrowid)

    def get_open(self, user_id: str) -> dict[str, Any] | None:
        with self.database.connection() as connection:
            threshold = (
                tempo.agora().replace(tzinfo=None) - timedelta(minutes=self.ttl_minutes)
            ).strftime("%Y-%m-%d %H:%M:%S")
            expired = connection.execute(
                """
                SELECT id, payload FROM pending_transactions
                WHERE user_id=? AND status='pendente' AND criado_em < ?
                """,
                (user_id, threshold),
            ).fetchall()
            for expired_row in expired:
                connection.execute(
                    """
                    UPDATE pending_transactions
                    SET status='cancelado', atualizado_em=?
                    WHERE id=? AND user_id=? AND status='pendente'
                    """,
                    (iso_now(), expired_row["id"], user_id),
                )
                connection.execute(
                    """
                    INSERT INTO audit_logs(user_id, acao, antes, depois, criado_em)
                    VALUES(?, 'expirar', ?, NULL, ?)
                    """,
                    (user_id, expired_row["payload"], iso_now()),
                )
            row = connection.execute(
                """
                SELECT id, payload FROM pending_transactions
                WHERE user_id=? AND status='pendente'
                ORDER BY id DESC LIMIT 1
                """,
                (user_id,),
            ).fetchone()
        if not row:
            return None
        return {"id": int(row["id"]), "payload": json.loads(row["payload"])}

    def confirm_pending(self, user_id: str, pending_id: int) -> dict[str, Any] | None:
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT id, user_id, payload FROM pending_transactions
                WHERE id=? AND user_id=? AND status='pendente'
                """,
                (pending_id, user_id),
            ).fetchone()
            if not row:
                return None
            payload = json.loads(row["payload"])
            updated = connection.execute(
                """
                UPDATE pending_transactions SET status='confirmado', atualizado_em=?
                WHERE id=? AND user_id=? AND status='pendente'
                """,
                (iso_now(), pending_id, user_id),
            )
            if updated.rowcount == 0:
                return None
            now = iso_now()
            cursor = connection.execute(
                """
                INSERT INTO transactions(
                    user_id, tipo, valor_centavos, categoria, conta, data,
                    origem, descricao, criado_em
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    payload["tipo"],
                    to_cents(payload["valor"]),
                    payload["categoria"],
                    payload["conta"],
                    payload["data"],
                    payload["origem"],
                    payload.get("descricao"),
                    now,
                ),
            )
            transaction_id = int(cursor.lastrowid)
            saved = {**payload, "id": transaction_id, "user_id": user_id}
            connection.execute(
                """
                INSERT INTO audit_logs(user_id, acao, antes, depois, criado_em)
                VALUES(?, 'confirmar', ?, ?, ?)
                """,
                (
                    user_id,
                    json.dumps(payload, ensure_ascii=False, default=str),
                    json.dumps(saved, ensure_ascii=False, default=str),
                    now,
                ),
            )
            return saved

    def close(self, pending_id: int, user_id: str, status: str) -> None:
        if status not in {"confirmado", "cancelado"}:
            raise ValueError("status inválido")
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE pending_transactions SET status=?, atualizado_em=?
                WHERE id=? AND user_id=?
                """,
                (status, iso_now(), pending_id, user_id),
            )


class ProcessedMessageRepository(Protocol):
    def exists(self, user_id: str, message_hash: str) -> bool: ...

    def register(self, user_id: str, message_hash: str) -> bool: ...

    def unregister(self, user_id: str, message_hash: str) -> None: ...


class SQLiteProcessedMessageRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def exists(self, user_id: str, message_hash: str) -> bool:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM processed_messages
                WHERE user_id=? AND message_hash=?
                """,
                (user_id, message_hash),
            ).fetchone()
        return row is not None

    def register(self, user_id: str, message_hash: str) -> bool:
        self.database.ensure_user(user_id)
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO processed_messages(
                    user_id, message_hash, processado_em
                ) VALUES(?, ?, ?)
                """,
                (user_id, message_hash, iso_now()),
            )
        return cursor.rowcount == 1

    def unregister(self, user_id: str, message_hash: str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "DELETE FROM processed_messages WHERE user_id=? AND message_hash=?",
                (user_id, message_hash),
            )


class AuditRepository(Protocol):
    def register(
        self,
        user_id: str,
        acao: str,
        antes: dict[str, Any] | None = None,
        depois: dict[str, Any] | None = None,
    ) -> None: ...


class SQLiteAuditRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def register(
        self,
        user_id: str,
        acao: str,
        antes: dict[str, Any] | None = None,
        depois: dict[str, Any] | None = None,
    ) -> None:
        self.database.ensure_user(user_id)
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO audit_logs(user_id, acao, antes, depois, criado_em)
                VALUES(?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    acao,
                    json.dumps(antes, ensure_ascii=False, default=str) if antes else None,
                    json.dumps(depois, ensure_ascii=False, default=str) if depois else None,
                    iso_now(),
                ),
            )


@dataclass(slots=True)
class Repositories:
    database: Database
    transactions: SQLiteTransactionRepository
    budgets: SQLiteBudgetRepository
    pending: SQLitePendingRepository
    processed_messages: SQLiteProcessedMessageRepository
    audit: SQLiteAuditRepository

    @classmethod
    def create(cls, database: Database) -> "Repositories":
        return cls(
            database=database,
            transactions=SQLiteTransactionRepository(database),
            budgets=SQLiteBudgetRepository(database),
            pending=SQLitePendingRepository(database),
            processed_messages=SQLiteProcessedMessageRepository(database),
            audit=SQLiteAuditRepository(database),
        )


def hash_message(user_id: str, message: str) -> str:
    return hashlib.sha256(f"{user_id}:{message}".encode("utf-8")).hexdigest()