from __future__ import annotations

import ast
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = PROJECT_ROOT / "src" / "policy_pipeline"
QUERY_ROOT = SOURCE_ROOT / "application" / "queries"
COMMAND_ROOT = SOURCE_ROOT / "application" / "commands"
MUTATING_METHODS = {"add", "add_all", "delete", "flush", "commit", "rollback"}
MUTATING_SQL_NAMES = {"delete", "insert", "update"}


def test_production_modules_stay_below_300_lines():
    oversized = {
        path.relative_to(PROJECT_ROOT).as_posix(): _line_count(path)
        for path in SOURCE_ROOT.rglob("*.py")
        if _line_count(path) > 300
    }

    assert oversized == {}


def test_queries_do_not_change_persistence_state():
    violations: list[str] = []
    for path in QUERY_ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in MUTATING_METHODS:
                    violations.append(f"{path.name}:{node.lineno}:{node.func.attr}")
            if isinstance(node, ast.ImportFrom):
                imported = {alias.name for alias in node.names}
                if imported & MUTATING_SQL_NAMES:
                    violations.append(f"{path.name}:{node.lineno}:mutating SQL")

    assert violations == []


def test_commands_do_not_import_query_handlers():
    violations: list[str] = []
    for path in COMMAND_ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (
                node.module or ""
            ).startswith("policy_pipeline.application.queries"):
                violations.append(f"{path.name}:{node.lineno}:{node.module}")

    assert violations == []


def test_core_mvp_has_no_story_specific_module():
    story_modules = [
        path.relative_to(SOURCE_ROOT).as_posix()
        for path in SOURCE_ROOT.rglob("*.py")
        if "story" in path.stem.lower()
    ]

    assert story_modules == []


def _line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())
