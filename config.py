from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

MIN_SECRET_LENGTH = 32
# Valores que já estiveram no repositório público: nunca podem ser usados.
INSECURE_VALUES = {"dev-api-key-change-me", "dev-webhook-secret-change-me"}
# Textos típicos de "exemplo" que alguém esquece de trocar.
INSECURE_MARKERS = ("change-me", "changeme", "troque", "exemplo", "example")
GERAR_SEGREDO = 'python -c "import secrets; print(secrets.token_urlsafe(32))"'


class ConfigError(RuntimeError):
    """Configuração insegura ou incompleta. A API não deve iniciar."""


def _secret_problem(value: str) -> str | None:
    """Devolve o motivo de um segredo ser fraco, ou None se estiver ok.
    O motivo NUNCA inclui o valor, para não vazar segredo em logs."""
    if not value:
        return "está vazio"
    if value in INSECURE_VALUES or any(m in value.lower() for m in INSECURE_MARKERS):
        return "é um valor de exemplo"
    if len(value) < MIN_SECRET_LENGTH:
        return f"tem menos de {MIN_SECRET_LENGTH} caracteres"
    if len(set(value)) < 8:
        return "é repetitivo demais"
    return None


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
    api_key: str = ""
    api_keys: dict[str, str] = field(default_factory=dict)
    default_user_id: str = "local-user"
    webhook_secret: str = ""
    whatsapp_webhook_secret: str = ""
    telegram_webhook_secret: str = ""
    cors_origins: tuple[str, ...] = ("*",)
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_timeout_seconds: float = 8.0
    max_message_length: int = 2000
    pending_ttl_minutes: int = 10
    timezone: str = "America/Sao_Paulo"
    max_body_bytes: int = 64 * 1024
    rate_limit_per_minute: int = 30
    allow_user_header_with_shared_key: bool = False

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
            api_key=os.getenv("API_KEY", "").strip(),
            api_keys=_parse_api_keys(os.getenv("API_KEYS", "")),
            default_user_id=os.getenv("DEFAULT_USER_ID", "local-user"),
            webhook_secret=os.getenv("WEBHOOK_SECRET", "").strip(),
            whatsapp_webhook_secret=os.getenv("WHATSAPP_WEBHOOK_SECRET", "").strip(),
            telegram_webhook_secret=os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip(),
            cors_origins=origins or ("*",),
            llm_provider=os.getenv("LLM_PROVIDER", "").strip().lower(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_model=os.getenv("LLM_MODEL", "").strip(),
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "8")),
            max_message_length=int(os.getenv("MAX_MESSAGE_LENGTH", "2000")),
            pending_ttl_minutes=int(os.getenv("PENDING_TTL_MINUTES", "10")),
            timezone=os.getenv("TIMEZONE", "America/Sao_Paulo").strip(),
            max_body_bytes=int(os.getenv("MAX_BODY_BYTES", str(64 * 1024))),
            rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "30")),
            allow_user_header_with_shared_key=_as_bool(
                os.getenv("ALLOW_USER_HEADER_WITH_SHARED_KEY"), False
            ),
        )

    def validate_secrets(self) -> None:
        """Recusa iniciar com segredo vazio, fraco ou de exemplo.
        Chamado pela API ao iniciar (o CLI não precisa disso)."""
        problemas: list[str] = []

        if self.api_key:
            motivo = _secret_problem(self.api_key)
            if motivo:
                problemas.append(f"API_KEY {motivo}")
        elif not self.api_keys:
            problemas.append("API_KEY está vazio (ou defina API_KEYS por usuário)")

        for token in self.api_keys:
            motivo = _secret_problem(token)
            if motivo:
                problemas.append(f"um token em API_KEYS {motivo}")

        motivo = _secret_problem(self.webhook_secret)
        if motivo:
            problemas.append(f"WEBHOOK_SECRET {motivo}")

        for nome, valor in (
            ("WHATSAPP_WEBHOOK_SECRET", self.whatsapp_webhook_secret),
            ("TELEGRAM_WEBHOOK_SECRET", self.telegram_webhook_secret),
        ):
            if valor:
                motivo = _secret_problem(valor)
                if motivo:
                    problemas.append(f"{nome} {motivo}")

        if problemas:
            raise ConfigError(
                "Configuração insegura, a API não vai iniciar:\n  - "
                + "\n  - ".join(problemas)
                + f"\nGere um segredo forte com:\n  {GERAR_SEGREDO}"
            )

    def webhook_secret_for(self, provider: str) -> str:
        if provider == "whatsapp":
            return self.whatsapp_webhook_secret or self.webhook_secret
        if provider == "telegram":
            return self.telegram_webhook_secret or self.webhook_secret
        return self.webhook_secret


def get_settings() -> Settings:
    return Settings.from_env()