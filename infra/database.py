from __future__ import annotations

import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from config import get_settings
import tempo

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

MIGRATION_2_SQL = """
ALTER TABLE transactions ADD COLUMN excluido_em TEXT;
ALTER TABLE transactions ADD COLUMN atualizado_em TEXT;
"""

SCHEMA_VERSION = 2
MIGRATIONS: dict[int, str] = {1: SCHEMA_SQL, 2: MIGRATION_2_SQL}


def iso_now() -> str:
    return tempo.iso_local()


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
            # Exclusivo para bancos descartáveis de testes; nunca usar em produção.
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
            if current is None and has_transactions:
                current = 1
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS schema_meta (id INTEGER PRIMARY KEY CHECK (id = 1), version INTEGER NOT NULL, updated_at TEXT NOT NULL)"
                )
                connection.execute(
                    "INSERT OR IGNORE INTO schema_meta(id, version, updated_at) VALUES(1, ?, ?)",
                    (1, iso_now()),
                )
                connection.commit()
            current = current or 0
            if current > SCHEMA_VERSION:
                raise RuntimeError(
                    f"versão do banco ({current}) maior do que a suportada ({SCHEMA_VERSION})"
                )
            pending_versions = [version for version in MIGRATIONS if version > current]
            if pending_versions and self.path.exists() and has_transactions:
                timestamp = tempo.agora().strftime("%Y%m%d%H%M%S")
                shutil.copy2(self.path, self.path.with_name(f"{self.path.name}.bak-{timestamp}"))
            for version in sorted(pending_versions):
                connection.execute("BEGIN IMMEDIATE")
                try:
                    for statement in MIGRATIONS[version].split(";"):
                        if statement.strip():
                            connection.execute(statement)
                    connection.execute(
                        """
                        INSERT INTO schema_meta(id, version, updated_at)
                        VALUES(1, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET version=excluded.version,
                            updated_at=excluded.updated_at
                        """,
                        (version, iso_now()),
                    )
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise

    @staticmethod
    def _schema_version(connection: sqlite3.Connection) -> int | None:
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_meta'"
        ).fetchone()
        if not table:
            return None
        row = connection.execute("SELECT version FROM schema_meta WHERE id=1").fetchone()
        return int(row[0]) if row else None

    def ensure_user(self, user_id: str) -> None:
        with self.connection() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO users(id, criado_em) VALUES(?, ?)",
                (user_id, iso_now()),
            )