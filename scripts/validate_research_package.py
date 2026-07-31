#!/usr/bin/env python3
import sys

from pat_core import cli_result, load_json, validate_research_package


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(
            "usage: validate_research_package.py PACKAGE.json PLAN.json REQUEST.json"
        )
    raise SystemExit(
        cli_result(
            lambda: validate_research_package(
                load_json(sys.argv[1]), load_json(sys.argv[2]), load_json(sys.argv[3])
            )
        )
    )
