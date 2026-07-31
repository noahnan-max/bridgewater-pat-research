#!/usr/bin/env python3
import sys

from pat_core import cli_result, load_json, validate_plan


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: validate_analysis_plan.py PLAN.json REQUEST.json")
    raise SystemExit(
        cli_result(lambda: validate_plan(load_json(sys.argv[1]), load_json(sys.argv[2])))
    )
