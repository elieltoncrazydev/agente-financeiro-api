import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOVO_CODIGO = (
    "api.py",
    "servicos.py",
    "interpretador.py",
    "banco.py",
    "validacoes.py",
    "config.py",
    "main.py",
)


def test_codigo_novo_nao_importa_core():
    for relative in NOVO_CODIGO:
        tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert all(not name == "core" and not name.startswith("core.") for name in names), relative


def test_legado_foi_mantido_com_leia_me():
    readme = ROOT / "legado" / "LEIA-ME.md"
    assert readme.exists()
    content = readme.read_text(encoding="utf-8")
    assert "código antigo, quebrado, guardado como referência" in content
    assert "Não é importado." in content


def test_dependencias_de_execucao_estao_separadas():
    runtime = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "pytest" not in runtime
    assert "httpx" not in runtime
    assert "-r requirements.txt" in dev
    assert "pytest" in dev