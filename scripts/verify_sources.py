#!/usr/bin/env python3
"""Verify public source references without redistributing third-party source text."""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_VIDEO = {
    "url": "https://www.youtube.com/watch?v=lXZb21CfeIY",
    "video_id": "lXZb21CfeIY",
    "title": "How Bridgewater Built an AI Analyst That Does Hours of Expert Research in Minutes",
    "publisher": "LangChain",
    "publisher_channel_id": "UCC-lyoTfSrcJzA1ab3APAgw",
    "published_date": "2026-07-24",
    "duration_seconds": 1544,
    "duration_display": "25:44",
    "speakers": [
        "Brendan McManus",
        "Michael Ran",
        "Santi Weight",
    ],
    "metadata_sha256": "b8ba582b1cb377365739d9d4200693f05ea971553754a005a9908e9ba10ff2a8",
}
EXPECTED_CAPTION_SHA256 = (
    "b3e849572778ecc91e53def265d82bc1494a8eb8f076567c3ab0ab33d03e4277"
)
EXPECTED_RISK_URL = "https://www.bridgewater.com/risks-associated-with-use-of-ai-tools"
EXPECTED_RISK_SHA256 = (
    "0a306f992d9b9e43420bcac4bf7e976aaecfd2d78a388de2f79a25c8b3ec47ba"
)
TIMESTAMP_ROW = re.compile(r"^\| \d{2}:\d{2}(?:–\d{2}:\d{2})? \|", re.MULTILINE)


def verify() -> dict:
    manifest_path = ROOT / "references" / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("manifest_version") != "pat-public-source-manifest.v1":
        raise ValueError("unexpected public source manifest version")
    if manifest.get("verification_mode") != "public_reference_integrity":
        raise ValueError("unexpected source verification mode")
    if manifest.get("video") != EXPECTED_VIDEO:
        raise ValueError("video reference metadata mismatch")

    caption = manifest.get("english_caption", {})
    if (
        caption.get("sha256") != EXPECTED_CAPTION_SHA256
        or caption.get("redistributed") is not False
        or caption.get("track_classification")
        != "non_automatic_subtitle_track_exposed_by_youtube"
    ):
        raise ValueError("caption reference metadata mismatch")

    risk = manifest.get("risk_disclosure", {})
    if (
        risk.get("url") != EXPECTED_RISK_URL
        or risk.get("retrieved_html_sha256") != EXPECTED_RISK_SHA256
        or risk.get("retrieved_html_redistributed") is not False
    ):
        raise ValueError("risk disclosure reference metadata mismatch")

    trace_contract = manifest.get("architecture_trace", {})
    trace_path = ROOT / "references" / trace_contract.get("file", "")
    trace_text = trace_path.read_text(encoding="utf-8")
    timestamp_rows = len(TIMESTAMP_ROW.findall(trace_text))
    if timestamp_rows < trace_contract.get("minimum_timestamp_rows", 0):
        raise ValueError("architecture trace is incomplete")
    for label in trace_contract.get("required_evidence_labels", []):
        if label not in trace_text:
            raise ValueError(f"architecture trace missing evidence label: {label}")

    excluded = manifest.get("excluded_from_public_release", [])
    if not excluded:
        raise ValueError("public exclusion list is empty")
    for item in excluded:
        filename = item.get("file", "")
        if not filename or len(item.get("sha256", "")) != 64:
            raise ValueError("invalid excluded source artifact record")
        if (ROOT / "references" / filename).exists():
            raise ValueError(f"excluded source artifact was redistributed: {filename}")

    return {
        "status": "PUBLIC_SOURCE_REFERENCE_PASS",
        "video_id": manifest["video"]["video_id"],
        "timestamp_rows": timestamp_rows,
        "excluded_artifacts": len(excluded),
        "source_text_redistributed": False,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
