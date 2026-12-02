from __future__ import annotations

import pytest
from dataclasses import replace
from fastapi.testclient import TestClient

from banco import get_repositories
from infra.database import Database
from segredos_teste import TEST_API_KEY, TEST_WEBHOOK_SECRET


@pytest.fixture
def database(tmp_path):
    database = Database(tmp_path / "test.db")
    database.initialize(reset=True)
    return database


@pytest.fixture
def repositories(database):
    from infra.repositories import Repositories

    return Repositories.create(database)


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "api.db"))
    monkeypatch.setenv("API_KEY", TEST_API_KEY)
    monkeypatch.setenv("WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
    import api
    api._rate_limit_events.clear()

    api.settings = replace(
        api.settings,
        database_path=tmp_path / "api.db",
        api_key=TEST_API_KEY,
        webhook_secret=TEST_WEBHOOK_SECRET,
        whatsapp_webhook_secret="",
        allow_user_header_with_shared_key=True,
    )
    api.database = Database(tmp_path / "api.db")
    api.database.initialize(reset=True)
    from infra.repositories import Repositories

    api.repositories = Repositories.create(api.database)
    return TestClient(api.app)