"""
security.py

Helpers for Ship 6:
- compute canonical JSON bytes
- compute SHA-256 checksum
- write/read checksum file (path.sha256)
- verify checksum for a JSON file
"""

import json
import hashlib
from typing import Any
from pathlib import Path


def canonical_json_bytes(obj: Any) -> bytes:
    """
    Produce canonical JSON bytes for stable checksum:
    - sort keys
    - no extra whitespace
    - ensure ASCII is preserved (use ensure_ascii=False for readability, but keep canonical)
    """
    # Use separators without spaces and sort keys for canonical form
    text = json.dumps(obj, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
    return text.encode("utf-8")


def sha256_of_bytes(b: bytes) -> str:
    h = hashlib.sha256()
    h.update(b)
    return h.hexdigest()


def checksum_for_file(path: str) -> str:
    """
    Compute checksum of JSON file content by reading it and canonicalizing.
    """
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    b = canonical_json_bytes(data)
    return sha256_of_bytes(b)


def checksum_write(path: str, checksum_hex: str) -> None:
    Path(path + ".sha256").write_text(checksum_hex, encoding="utf-8")


def checksum_read(path: str) -> str | None:
    p = Path(path + ".sha256")
    if not p.exists():
        return None
    return p.read_text(encoding="utf-8").strip()


def verify_checksum_file(path: str) -> bool:
    """
    Return True if checksum file exists and matches calculated checksum.
    If checksum file does not exist, return True (no integrity metadata to check).
    """
    stored = checksum_read(path)
    if stored is None:
        return True
    try:
        current = checksum_for_file(path)
    except Exception:
        # Can't read/parse file -> integrity fail
        return False
    return stored == current
