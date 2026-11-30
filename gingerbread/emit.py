"""Gingerbread emitter: CheckedProgram -> readable Python (see docs/SPEC.md)."""

import hashlib


def header_hash(body: str) -> str:
    """First 16 hex chars of SHA-256 over the UTF-8 bytes of `body` (line 3 to end of the file)."""
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
