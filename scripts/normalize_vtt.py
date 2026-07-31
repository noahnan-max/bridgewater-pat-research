#!/usr/bin/env python3
"""Convert a VTT caption file to a stable timestamped Markdown transcript."""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path


TIMESTAMP = re.compile(
    r"(?P<start>\d{2}:\d{2}:\d{2}\.\d{3}) --> "
    r"(?P<end>\d{2}:\d{2}:\d{2}\.\d{3})"
)
TAG = re.compile(r"<[^>]+>")


def normalize(input_path: Path, output_path: Path, title: str) -> None:
    lines = input_path.read_text(encoding="utf-8-sig").splitlines()
    cues: list[tuple[str, str, str]] = []
    index = 0
    while index < len(lines):
        match = TIMESTAMP.match(lines[index].strip())
        if not match:
            index += 1
            continue
        index += 1
        text_lines: list[str] = []
        while index < len(lines) and lines[index].strip():
            text_lines.append(lines[index].strip())
            index += 1
        text = html.unescape(" ".join(text_lines))
        text = TAG.sub("", text)
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            cues.append((match.group("start"), match.group("end"), text))
    body = [
        f"# {title}",
        "",
        "Normalized deterministically from the stored English VTT. Timestamps are preserved;",
        "punctuation and wording follow the caption track and may contain caption errors.",
        "",
    ]
    body.extend(f"- `{start}–{end}` {text}" for start, end, text in cues)
    body.append("")
    output_path.write_text("\n".join(body), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: normalize_vtt.py INPUT.vtt OUTPUT.md TITLE")
    normalize(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
