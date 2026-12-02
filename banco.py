from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path

from infra.database import Database, iso_now
from infra.repositories import Repositories
import tempo


def get_database(path: str | Path | None = None) -> Database:
    return Database(path)


def get_repositories(path: str | Path | None = None) -> Repositories:
    database = get_database(path)
    database.initialize()
    return Repositories.create(database)


def init_db(reset: bool = False, path: str | Path | None = None) -> Database:
    database = get_database(path)
    database.initialize(reset=reset)
    return database


def day_range(value: date | datetime | str | None = None) -> tuple[str, str]:
    if value is None:
        target = tempo.hoje()
    elif isinstance(value, datetime):
        target = value.date()
    elif isinstance(value, date):
        target = value
    else:
        target = datetime.strptime(value[:10], "%Y-%m-%d").date()
    start = datetime.combine(target, time.min)
    end = start + timedelta(days=1)
    return start.isoformat(sep=" "), end.isoformat(sep=" ")


def normalize_datetime(value: datetime | date | str | None = None) -> str:
    if value is None:
        return iso_now()
    if isinstance(value, datetime):
        return value.replace(tzinfo=None, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return datetime.combine(value, time.min).strftime("%Y-%m-%d %H:%M:%S")
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19], fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    raise ValueError("data deve usar ISO 8601")


__all__ = [
    "Database",
    "Repositories",
    "day_range",
    "get_database",
    "get_repositories",
    "init_db",
    "iso_now",
    "normalize_datetime",
]