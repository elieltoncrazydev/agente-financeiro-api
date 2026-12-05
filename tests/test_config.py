"""Item 1 da Fase 1: a API NÃO pode iniciar com segredo vazio, fraco ou de exemplo."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from segredos_teste import TEST_API_KEY, TEST_WEBHOOK_SECRET

from config import ConfigError, Settings

RAIZ = Path(__file__).resolve().parent.parent

VARIAVEIS = (
    "API_KEY",
    "API_KEYS",
    "WEBHOOK_SECRET",
    "WHATSAPP_WEBHOOK_SECRET",
    "TELEGRAM_WEBHOOK_SECRET",
)


@pytest.fixture
def env(monkeypatch):
    """Ambiente limpo. Define as variáveis como vazias (assim um .env real
    na sua máquina não atrapalha o teste)."""
    for nome in VARIAVEIS:
        monkeypatch.setenv(nome, "")

    def definir(**valores):
        for nome, valor in valores.items():
            monkeypatch.setenv(nome, valor)
        return Settings.from_env()

    return definir


def test_sem_default_publico():
    padrao = Settings()
    assert padrao.api_key == ""
    assert padrao.webhook_secret == ""


def test_tudo_vazio_e_recusado(env):
    with pytest.raises(ConfigError) as erro:
        env().validate_secrets()
    mensagem = str(erro.value)
    assert "API_KEY" in mensagem
    assert "WEBHOOK_SECRET" in mensagem


@pytest.mark.parametrize(
    "valor",
    [
        "dev-api-key-change-me",  # default antigo do repositório (público!)
        "dev-webhook-secret-change-me",
        "curta-demais",
        "a" * 40,  # comprimento ok, mas repetitivo
        "troque-por-um-token-bem-grande-aleatorio-123",  # texto de exemplo
    ],
)
def test_api_key_fraca_e_recusada(env, valor):
    cfg = env(API_KEY=valor, WEBHOOK_SECRET=TEST_WEBHOOK_SECRET)
    with pytest.raises(ConfigError) as erro:
        cfg.validate_secrets()
    assert "API_KEY" in str(erro.value)
    assert valor not in str(erro.value)  # nunca vazar o segredo na mensagem


def test_webhook_secret_fraco_e_recusado(env):
    cfg = env(API_KEY=TEST_API_KEY, WEBHOOK_SECRET="dev-webhook-secret-change-me")
    with pytest.raises(ConfigError) as erro:
        cfg.validate_secrets()
    assert "WEBHOOK_SECRET" in str(erro.value)


def test_segredo_por_provedor_fraco_e_recusado(env):
    cfg = env(
        API_KEY=TEST_API_KEY,
        WEBHOOK_SECRET=TEST_WEBHOOK_SECRET,
        WHATSAPP_WEBHOOK_SECRET="123",
    )
    with pytest.raises(ConfigError) as erro:
        cfg.validate_secrets()
    assert "WHATSAPP_WEBHOOK_SECRET" in str(erro.value)


def test_configuracao_forte_e_aceita(env):
    cfg = env(API_KEY=TEST_API_KEY, WEBHOOK_SECRET=TEST_WEBHOOK_SECRET)
    cfg.validate_secrets()  # não pode levantar erro


def test_somente_api_keys_por_usuario_e_aceito(env):
    cfg = env(
        API_KEYS=f"alice:{TEST_API_KEY}",
        WEBHOOK_SECRET=TEST_WEBHOOK_SECRET,
    )
    cfg.validate_secrets()


def test_token_fraco_dentro_de_api_keys_e_recusado(env):
    cfg = env(API_KEYS="alice:123", WEBHOOK_SECRET=TEST_WEBHOOK_SECRET)
    with pytest.raises(ConfigError) as erro:
        cfg.validate_secrets()
    assert "API_KEYS" in str(erro.value)


def test_importar_api_sem_segredos_falha_com_mensagem_clara():
    ambiente = {**os.environ, **{nome: "" for nome in VARIAVEIS}}
    resultado = subprocess.run(
        [sys.executable, "-c", "import api"],
        cwd=RAIZ,
        env=ambiente,
        capture_output=True,
        text=True,
    )
    assert resultado.returncode != 0
    assert "ConfigError" in resultado.stderr
    assert "API_KEY" in resultado.stderr


def test_cli_nao_exige_segredos_de_api(tmp_path):
    """O CLI (main.py) usa o banco, mas não precisa de segredos da API."""
    ambiente = {
        **os.environ,
        **{nome: "" for nome in VARIAVEIS},
        "DATABASE_PATH": str(tmp_path / "cli.db"),
    }
    resultado = subprocess.run(
        [sys.executable, "main.py", "gastei 10 mercado"],
        cwd=RAIZ,
        env=ambiente,
        capture_output=True,
        text=True,
    )
    assert resultado.returncode == 0, resultado.stderr
