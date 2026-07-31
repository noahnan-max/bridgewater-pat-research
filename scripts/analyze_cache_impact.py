#!/usr/bin/env python3
import sys

from pat_core import analyze_cache_impact, cli_result, load_json


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(
            "usage: analyze_cache_impact.py OLD_PLAN.json NEW_PLAN.json "
            "OLD_REQUEST.json NEW_REQUEST.json"
        )
    raise SystemExit(
        cli_result(
            lambda: analyze_cache_impact(
                load_json(sys.argv[1]),
                load_json(sys.argv[2]),
                load_json(sys.argv[3]),
                load_json(sys.argv[4]),
            )
        )
    )
