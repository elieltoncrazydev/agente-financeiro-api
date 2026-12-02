from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_api_keys(raw: str) -> dict[str, str]:
    """Formato: user_id:token,outro_user:outro_token -> {token: user_id}."""
    result: dict[str, str] = {}
    for item in raw.split(","):
        item = item.strip()
        if not item or ":" not in item:
            continue
        user_id, token = (part.strip() for part in item.split(":", 1))
        if user_id and token:
            result[token] = user_id
    return result


@dataclass(frozen=True, slots=True)
class Settings:
    database_path: Path = BASE_DIR / "banco.db"
    api_key: str = "dev-api-key-change-me"
    api_keys: dict[str, str] = field(default_factory=dict)
    default_user_id: str = "local-user"
    webhook_secret: str = "dev-webhook-secret-change-me"
    whatsapp_webhook_secret: str = ""
    telegram_webhook_secret: str = ""
    cors_origins: tuple[str, ...] = ("*",)
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_timeout_seconds: float = 8.0
    max_message_length: int = 2000
    allow_user_header_with_shared_key: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        database_path = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "banco.db")))
        if not database_path.is_absolute():
            database_path = (BASE_DIR / database_path).resolve()
        origins = tuple(
            origin.strip()
            for origin in os.getenv("CORS_ORIGINS", "*").split(",")
            if origin.strip()
        )
        return cls(
            database_path=database_path,
            api_key=os.getenv("API_KEY", "dev-api-key-change-me"),
            api_keys=_parse_api_keys(os.getenv("API_KEYS", "")),
            default_user_id=os.getenv("DEFAULT_USER_ID", "local-user"),
            webhook_secret=os.getenv(
                "WEBHOOK_SECRET", "dev-webhook-secret-change-me"
            ),
            whatsapp_webhook_secret=os.getenv("WHATSAPP_WEBHOOK_SECRET", ""),
            telegram_webhook_secret=os.getenv("TELEGRAM_WEBHOOK_SECRET", ""),
            cors_origins=origins or ("*",),
            llm_provider=os.getenv("LLM_PROVIDER", "").strip().lower(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_model=os.getenv("LLM_MODEL", "").strip(),
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "8")),
            max_message_length=int(os.getenv("MAX_MESSAGE_LENGTH", "2000")),
            allow_user_header_with_shared_key=_as_bool(
                os.getenv("ALLOW_USER_HEADER_WITH_SHARED_KEY"), True
            ),
        )

    def webhook_secret_for(self, provider: str) -> str:
        if provider == "whatsapp":
            return self.whatsapp_webhook_secret or self.webhook_secret
        if provider == "telegram":
            return self.telegram_webhook_secret or self.webhook_secret
        return self.webhook_secret


def get_settings() -> Settings:
    return Settings.from_env()