"""Small formatting helpers for report metadata."""

from pathlib import PurePath
import json
from typing import Any


def format_bytes(size: int) -> str:
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def safe_download_name(filename: str) -> str:
    stem = PurePath(filename).stem.strip() or "pitchguard-report"
    safe_stem = "".join(char for char in stem if char.isalnum() or char in {"-", "_"})
    return f"{safe_stem or 'pitchguard-report'}-analysis.json"


def serialize_report(report: dict[str, Any]) -> bytes:
    """Serialize the complete API response without dropping report fields."""
    return json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8")
