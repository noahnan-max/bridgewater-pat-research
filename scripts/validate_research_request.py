#!/usr/bin/env python3
import sys

from pat_core import cli_result, load_json, validate_request


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: validate_research_request.py REQUEST.json")
    raise SystemExit(cli_result(lambda: validate_request(load_json(sys.argv[1]))))
