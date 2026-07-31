#!/usr/bin/env python3
import sys

from pat_core import cli_result, load_json, validate_teach_case


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: validate_teach_case.py TEACH_CASE.json")
    raise SystemExit(cli_result(lambda: validate_teach_case(load_json(sys.argv[1]))))
