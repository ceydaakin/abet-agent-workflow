"""The pipeline only points one way: a stage may import itself and earlier stages."""

import ast
from pathlib import Path

PACKAGE = Path(__file__).parents[1] / "src" / "abet_agent"
ORDER = [
    "domain",
    "config",
    "data",
    "ingestion",
    "agents",
    "workflows",
    "evaluation",
    "demo",
    "cli",
]


def imported_stages(source: str) -> set[str]:
    names: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports hide the stage"
            names += [f"{node.module}.{alias.name}" for alias in node.names]
    return {name.split(".")[1] for name in names if name.startswith("abet_agent.")}


def test_every_import_form_is_seen() -> None:
    for source in (
        "from abet_agent.cli import main",
        "from abet_agent import cli",
        "import abet_agent.cli",
    ):
        assert imported_stages(source) == {"cli"}


def test_no_stage_imports_a_later_one() -> None:
    files = [file for file in PACKAGE.rglob("*.py") if file.name != "__init__.py"]
    assert files
    for file in files:
        stage = file.relative_to(PACKAGE).parts[0].removesuffix(".py")
        for imported in imported_stages(file.read_text()):
            assert ORDER.index(imported) <= ORDER.index(stage), f"{file} imports {imported}"


def test_the_agent_cannot_reach_approvals() -> None:
    for file in (PACKAGE / "agents").rglob("*.py"):
        assert "workflows" not in imported_stages(file.read_text())
