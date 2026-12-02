from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from config import get_settings

SCHEMA_VERSION = 1

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    version INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('receita', 'despesa', 'pagamento_fatura')),
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),
    categoria TEXT NOT NULL,
    conta TEXT NOT NULL,
    data TEXT NOT NULL,
    origem TEXT NOT NULL,
    descricao TEXT,
    criado_em TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS budgets (
    user_id TEXT PRIMARY KEY,
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),
    atualizado_em TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS pending_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente'
        CHECK (status IN ('pendente', 'confirmado', 'cancelado')),
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS processed_messages (
    user_id TEXT NOT NULL,
    message_hash TEXT NOT NULL,
    processado_em TEXT NOT NULL,
    PRIMARY KEY (user_id, message_hash),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    acao TEXT NOT NULL,
    antes TEXT,
    depois TEXT,
    criado_em TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS idx_transactions_user_data
    ON transactions(user_id, data);
CREATE INDEX IF NOT EXISTS idx_transactions_user_categoria
    ON transactions(user_id, categoria);
CREATE INDEX IF NOT EXISTS idx_pending_user_status
    ON pending_transactions(user_id, status);
CREATE INDEX IF NOT EXISTS idx_audit_user_data
    ON audit_logs(user_id, criado_em);
"""


def iso_now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


class Database:
    def __init__(self, path: str | Path | None = None) -> None:
        configured = path or os.getenv("DATABASE_PATH") or get_settings().database_path
        self.path = Path(configured).resolve()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self, reset: bool = False) -> None:
        if reset:
            for suffix in ("", "-wal", "-shm"):
                candidate = Path(f"{self.path}{suffix}")
                if candidate.exists():
                    candidate.unlink()
        with self.connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            current = self._schema_version(connection)
            has_transactions = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='transactions'"
            ).fetchone()
            if (current is not None and current != SCHEMA_VERSION) or (
                current is None and has_transactions
            ):
                self._drop_tables(connection)
            connection.executescript(SCHEMA_SQL)
            connection.execute(
                """
                INSERT INTO schema_meta(id, version, updated_at)
                VALUES(1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET version=excluded.version,
                    updated_at=excluded.updated_at
                """,
                (SCHEMA_VERSION, iso_now()),
            )

    @staticmethod
    def _schema_version(connection: sqlite3.Connection) -> int | None:
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_meta'"
        ).fetchone()
        if not table:
            return None
        row = connection.execute("SELECT version FROM schema_meta WHERE id=1").fetchone()
        return int(row[0]) if row else None

    @staticmethod
    def _drop_tables(connection: sqlite3.Connection) -> None:
        for table in (
            "audit_logs",
            "processed_messages",
            "pending_transactions",
            "budgets",
            "transactions",
            "users",
            "schema_meta",
        ):
            connection.execute(f"DROP TABLE IF EXISTS {table}")

    def ensure_user(self, user_id: str) -> None:
        with self.connection() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO users(id, criado_em) VALUES(?, ?)",
                (user_id, iso_now()),
            )