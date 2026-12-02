from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_gitignore_contem_entradas_de_seguranca_obrigatorias():
    entries = {
        line.strip()
        for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    assert {
        ".env",
        ".venv/",
        "venv/",
        "*.db",
        "*.db-shm",
        "*.db-wal",
        "*.backup-*",
        "__pycache__/",
        ".pytest_cache/",
        ".ruff_cache/",
        ".mypy_cache/",
        ".vscode/",
    } <= entries


def test_env_e_backups_sao_ignorados():
    import subprocess

    for name in (".env", "banco.backup-antes-fase.db"):
        result = subprocess.run(
            ["git", "check-ignore", "--no-index", name],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr