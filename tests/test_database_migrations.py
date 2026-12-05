import sqlite3
from pathlib import Path

import pytest

from infra.database import SCHEMA_VERSION, Database


def _create_database(path: Path, version: int | None = SCHEMA_VERSION) -> None:
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE users (id TEXT PRIMARY KEY, criado_em TEXT NOT NULL);
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            tipo TEXT NOT NULL,
            valor_centavos INTEGER NOT NULL,
            categoria TEXT NOT NULL,
            conta TEXT NOT NULL,
            data TEXT NOT NULL,
            origem TEXT NOT NULL,
            descricao TEXT,
            criado_em TEXT NOT NULL
        );
        """
    )
    if version is not None:
        connection.execute(
            "CREATE TABLE schema_meta (id INTEGER PRIMARY KEY, version INTEGER NOT NULL, updated_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO schema_meta VALUES (1, ?, '2026-01-01 00:00:00')",
            (version,),
        )
    connection.execute(
        "INSERT INTO users VALUES ('alice', '2026-01-01 00:00:00')"
    )
    connection.execute(
        "INSERT INTO transactions VALUES (1, 'alice', 'despesa', 1250, 'mercado', 'principal', '2026-01-01 10:00:00', 'teste', NULL, '2026-01-01 10:00:00')"
    )
    connection.commit()
    connection.close()


def test_initialize_repetido_preserva_dados(tmp_path):
    path = tmp_path / "financeiro.db"
    database = Database(path)
    database.initialize()
    database.ensure_user("alice")
    with database.connection() as connection:
        connection.execute(
            "INSERT INTO transactions(user_id, tipo, valor_centavos, categoria, conta, data, origem, descricao, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("alice", "despesa", 100, "cafe", "principal", "2026-01-01 10:00:00", "teste", None, "2026-01-01 10:00:00"),
        )
    database.initialize()
    with database.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 1


def test_banco_legado_sem_schema_meta_preserva_transactions(tmp_path):
    path = tmp_path / "legado.db"
    _create_database(path, version=None)
    Database(path).initialize()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 1
        assert connection.execute("SELECT version FROM schema_meta WHERE id=1").fetchone()[0] == SCHEMA_VERSION


def test_versao_futura_recusa_sem_apagar_dados(tmp_path):
    path = tmp_path / "futuro.db"
    _create_database(path, version=SCHEMA_VERSION + 1)
    with pytest.raises(RuntimeError, match="maior do que a suportada"):
        Database(path).initialize()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 1


def test_migracao_com_dados_cria_backup(tmp_path):
    path = tmp_path / "com-dados.db"
    _create_database(path, version=0)
    Database(path).initialize()
    backups = list(tmp_path.glob("com-dados.db.bak-*"))
    assert len(backups) == 1
    assert backups[0].stat().st_size > 0