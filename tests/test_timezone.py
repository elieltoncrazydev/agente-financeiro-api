from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from segredos_teste import TEST_API_KEY

import tempo


def test_agora_tem_offset_de_brasilia():
    assert tempo.agora().utcoffset() == timedelta(hours=-3)


def test_lancamento_e_resumo_usam_data_de_brasilia(api_client, monkeypatch):
    local = datetime(2026, 3, 1, 1, 30, tzinfo=timezone.utc).astimezone(
        ZoneInfo("America/Sao_Paulo")
    )
    monkeypatch.setattr(tempo, "agora", lambda: local)
    monkeypatch.setattr(tempo, "hoje", lambda: local.date())
    headers = {
        "Authorization": f"Bearer {TEST_API_KEY}",
        "X-User-ID": "alice",
    }
    created = api_client.post(
        "/transactions",
        json={
            "tipo": "despesa",
            "valor": "25.90",
            "categoria": "mercado",
            "conta": "principal",
        },
        headers=headers,
    )
    assert created.status_code == 201
    assert created.json()["data"] == "2026-02-28 22:30:00"

    summary = api_client.get("/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["quantidade"] == 1