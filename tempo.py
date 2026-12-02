from __future__ import annotations

import os
from datetime import date, datetime
from zoneinfo import ZoneInfo


TIMEZONE = os.getenv("TIMEZONE", "America/Sao_Paulo")


def agora() -> datetime:
    return datetime.now(ZoneInfo(TIMEZONE))


def hoje() -> date:
    return agora().date()


def iso_local() -> str:
    return agora().replace(microsecond=0, tzinfo=None).isoformat(sep=" ")