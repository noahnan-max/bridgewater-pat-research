#!/usr/bin/env python3
"""Run the publication-safe repository acceptance suite."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
EX = ROOT / "examples" / "validated-oil-investigation"
SCRIPTS = ROOT / "scripts"
EXCLUDED_NAMES = {
    "transcript.en.vtt",
    "transcript.en.md",
    "transcript.zh.reviewed.md",
    "bridgewater-ai-risk.html",
    "video-metadata.snapshot.json",
}
MARKDOWN_LINK = re.compile(r"(?<!!)\[[^]]+\]\(([^)]+)\)")
PUBLIC_MARKERS_HEX = (
    "2f55736572732f",
    "2f686f6d652f",
    "736b685f",
    "67686f5f",
    "424547494e2050524956415445204b4559",
)


def run(name: str, command: list[str]) -> dict:
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=ENV,
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "name": name,
        "exit_code": completed.returncode,
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
        "passed": completed.returncode == 0,
    }


def validate_frontmatter() -> dict:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    passed = (
        len(lines) > 4
        and lines[0] == "---"
        and "---" in lines[1:]
        and any(line.startswith("name: bridgewater-pat-research") for line in lines)
        and any(line.startswith("description:") for line in lines)
    )
    return {"name": "skill_frontmatter", "passed": passed}


def validate_json() -> dict:
    failures: list[str] = []
    files = sorted(ROOT.rglob("*.json"))
    for path in files:
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            failures.append(f"{path.relative_to(ROOT)}: {exc}")
    return {
        "name": "json_parse",
        "count": len(files),
        "failures": failures,
        "passed": not failures,
    }


def validate_public_safety() -> dict:
    failures: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if any(
            part in {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
            for part in path.parts
        ):
            continue
        if path.is_symlink():
            failures.append(f"{path.relative_to(ROOT)}: symlink")
        if not path.is_file():
            continue
        if path.name in EXCLUDED_NAMES:
            failures.append(f"{path.relative_to(ROOT)}: excluded source artifact")
        if path.suffix in {".pyc", ".pyo"} or "__pycache__" in path.parts:
            failures.append(f"{path.relative_to(ROOT)}: bytecode artifact")
        if path.name in {".env", "id_rsa", "id_ed25519"}:
            failures.append(f"{path.relative_to(ROOT)}: sensitive filename")
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for encoded in PUBLIC_MARKERS_HEX:
            marker = bytes.fromhex(encoded).decode("utf-8")
            if marker in text:
                failures.append(f"{path.relative_to(ROOT)}: forbidden public marker")
    return {
        "name": "public_safety",
        "failures": sorted(set(failures)),
        "passed": not failures,
    }


def validate_markdown_links() -> dict:
    failures: list[str] = []
    checked = 0
    for path in sorted(ROOT.rglob("*.md")):
        if any(part in {".git", ".venv", "venv"} for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8")
        for target in MARKDOWN_LINK.findall(text):
            target = target.strip().strip("<>")
            if (
                not target
                or target.startswith(("#", "http://", "https://", "mailto:"))
            ):
                continue
            relative = target.split("#", 1)[0]
            if not relative:
                continue
            checked += 1
            if not (path.parent / relative).resolve().exists():
                failures.append(f"{path.relative_to(ROOT)} -> {target}")
    return {
        "name": "markdown_links",
        "checked": checked,
        "failures": failures,
        "passed": not failures,
    }


def main() -> int:
    checks: list[dict] = [
        validate_frontmatter(),
        validate_json(),
        validate_public_safety(),
        validate_markdown_links(),
        run("source_references", [PYTHON, str(SCRIPTS / "verify_sources.py")]),
        run("purity", [PYTHON, str(SCRIPTS / "check_purity.py"), str(ROOT)]),
        run("self_test", [PYTHON, str(SCRIPTS / "self_test.py")]),
        run("json_schemas", [PYTHON, str(SCRIPTS / "validate_schemas.py")]),
        run(
            "request",
            [PYTHON, str(SCRIPTS / "validate_research_request.py"), str(EX / "request.json")],
        ),
        run(
            "plan",
            [
                PYTHON,
                str(SCRIPTS / "validate_analysis_plan.py"),
                str(EX / "plan.json"),
                str(EX / "request.json"),
            ],
        ),
        run(
            "dag",
            [
                PYTHON,
                str(SCRIPTS / "compile_dag.py"),
                str(EX / "plan.json"),
                str(EX / "request.json"),
            ],
        ),
        run(
            "result",
            [
                PYTHON,
                str(SCRIPTS / "validate_task_result.py"),
                str(EX / "result.json"),
                str(EX / "plan.json"),
                str(EX / "request.json"),
            ],
        ),
        run(
            "package",
            [
                PYTHON,
                str(SCRIPTS / "validate_research_package.py"),
                str(EX / "package.json"),
                str(EX / "plan.json"),
                str(EX / "request.json"),
            ],
        ),
        run(
            "teach",
            [PYTHON, str(SCRIPTS / "validate_teach_case.py"), str(EX / "teach_case.json")],
        ),
        run(
            "cache_impact",
            [
                PYTHON,
                str(SCRIPTS / "analyze_cache_impact.py"),
                str(EX / "plan.json"),
                str(EX / "later_plan.json"),
                str(EX / "request.json"),
                str(EX / "later_request.json"),
            ],
        ),
    ]
    passed = all(item["passed"] for item in checks)
    print(
        json.dumps(
            {
                "status": "PUBLIC_RELEASE_PASS" if passed else "PUBLIC_RELEASE_FAIL",
                "passed": sum(bool(item["passed"]) for item in checks),
                "total": len(checks),
                "failures": [
                    {
                        "name": item["name"],
                        "stderr": item.get("stderr", ""),
                        "details": item.get("failures", []),
                    }
                    for item in checks
                    if not item["passed"]
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
