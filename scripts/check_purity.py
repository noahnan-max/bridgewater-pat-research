#!/usr/bin/env python3
"""Reject inherited framework markers without embedding them as plain text."""

from __future__ import annotations

import ast
import importlib.util
import sys
import sysconfig
from pathlib import Path


FORBIDDEN_HEX = (
    "4130e28093413132",
    "41302d413132",
    "e98193e5b1b1",
    "42756666657474",
    "44434620342e31",
    "49435f5245414459",
    "4d41535445522050415353",
    "4c312f4c322f4c33",
    "696e766573746d656e742d72657365617263682d636f6d70696c6572",
    "6578706572742d776f726b666c6f772d636f6d70696c6572",
)
LOCAL_PATH_MARKER_HEX = (
    "2f55736572732f",
    "2f686f6d652f",
    "2f6f70742f",
    "2f707269766174652f",
)
SKIP_NAMES = {
    "transcript.en.vtt",
    "transcript.en.md",
    "transcript.zh.reviewed.md",
    "check_purity.py",
    "validate_schemas.py",
}


def check(root: Path) -> list[str]:
    forbidden = [bytes.fromhex(value).decode("utf-8") for value in FORBIDDEN_HEX]
    violations: list[str] = []
    local_modules = {
        path.stem for path in (root / "scripts").glob("*.py") if path.is_file()
    }
    stdlib_root = Path(sysconfig.get_paths()["stdlib"]).resolve()

    def is_stdlib(module: str) -> bool:
        if module == "__future__":
            return True
        spec = importlib.util.find_spec(module)
        if spec is None:
            return False
        if spec.origin in {None, "built-in", "frozen"}:
            return True
        try:
            origin = Path(spec.origin).resolve()
            return origin.is_relative_to(stdlib_root) and "site-packages" not in origin.parts
        except (OSError, TypeError, ValueError):
            return False
    for path in sorted(root.rglob("*")):
        if any(
            part in {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
            for part in path.parts
        ):
            continue
        if path.is_symlink():
            violations.append(f"{path.relative_to(root)}: symlink forbidden")
            continue
        if not path.is_file() or path.name in SKIP_NAMES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for term in forbidden:
            if term.lower() in text.lower():
                violations.append(f"{path.relative_to(root)}: forbidden inherited marker")
        if path.suffix == ".py":
            try:
                tree = ast.parse(text, filename=str(path))
            except SyntaxError:
                violations.append(f"{path.relative_to(root)}: Python syntax error")
                continue
            for node in ast.walk(tree):
                imported: list[str] = []
                if isinstance(node, ast.Import):
                    imported = [alias.name.split(".", 1)[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imported = [node.module.split(".", 1)[0]]
                    if node.module.split(".", 1)[0] == "importlib" and any(
                        alias.name
                        in {
                            "import_module",
                            "spec_from_file_location",
                            "module_from_spec",
                        }
                        for alias in node.names
                    ):
                        violations.append(
                            f"{path.relative_to(root)}: dynamic Python dependency loading forbidden"
                        )
                for module in imported:
                    if not is_stdlib(module) and module not in local_modules:
                        violations.append(
                            f"{path.relative_to(root)}: external Python dependency {module}"
                        )
                if isinstance(node, ast.Call):
                    dynamic_import = (
                        isinstance(node.func, ast.Name)
                        and node.func.id
                        in {
                            "__import__",
                            "import_module",
                            "eval",
                            "exec",
                            "getattr",
                            "vars",
                            "globals",
                            "locals",
                        }
                    ) or (
                        isinstance(node.func, ast.Attribute)
                        and node.func.attr
                        in {
                            "import_module",
                            "spec_from_file_location",
                            "module_from_spec",
                            "exec_module",
                        }
                    )
                    if dynamic_import:
                        violations.append(
                            f"{path.relative_to(root)}: dynamic Python dependency loading forbidden"
                        )
                if isinstance(node, ast.Attribute) and node.attr in {
                    "import_module",
                    "spec_from_file_location",
                    "module_from_spec",
                    "exec_module",
                }:
                    violations.append(
                        f"{path.relative_to(root)}: dynamic Python dependency reference forbidden"
                    )
        if path.suffix in {".py", ".md", ".yaml", ".yml", ".json"}:
            for encoded in LOCAL_PATH_MARKER_HEX:
                match = bytes.fromhex(encoded).decode("utf-8")
                if match in text:
                    violations.append(
                        f"{path.relative_to(root)}: absolute local dependency path"
                    )
    return violations


if __name__ == "__main__":
    skill_root = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).resolve().parents[1]
    failures = check(skill_root)
    if failures:
        print("\n".join(failures))
        raise SystemExit(2)
    print("purity: PASS")
