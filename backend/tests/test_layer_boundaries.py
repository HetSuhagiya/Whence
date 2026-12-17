import ast
from pathlib import Path

FORBIDDEN_WEB_MODULES = {"fastapi", "starlette", "httpx", "requests", "aiohttp", "flask", "django"}
FORBIDDEN_LLM_MODULES = {
    "openai",
    "anthropic",
    "google.generativeai",
    "groq",
    "cohere",
    "langchain",
}


def _check_no_imports(pkg_dir: Path, forbidden: set[str], label: str) -> None:
    for py_file in pkg_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, (
                        f"Forbidden import '{alias.name}' in {py_file.name}:{node.lineno} ({label})"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden, (
                    f"Forbidden import '{node.module}' in {py_file.name}:{node.lineno} ({label})"
                )


def test_domain_and_adapter_layer_boundaries() -> None:
    """Generalised layer boundary check: domain & adapters must not import web or LLM frameworks."""
    app_dir = Path(__file__).resolve().parent.parent / "app"
    _check_no_imports(app_dir / "explain", FORBIDDEN_WEB_MODULES | FORBIDDEN_LLM_MODULES, "explain")
    _check_no_imports(
        app_dir / "adapters", FORBIDDEN_WEB_MODULES | FORBIDDEN_LLM_MODULES, "adapters"
    )
