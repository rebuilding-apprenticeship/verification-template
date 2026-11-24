"""Sealed fixtures: material the checks need but you shouldn't read before you've done the work
(VER-01's broken builds, VER-02's five implementations). They're compressed so they don't show
up in a search or a casual look. Decoding them is easy and against the honour system: it turns
the exercise into a different, much easier one, and you lose what it was for."""

from __future__ import annotations

import base64
import json
import zlib
from pathlib import Path

MAGIC = "TALLY-SEALED-1"


def unseal(path: Path):
    lines = path.read_text().splitlines()
    if not lines or lines[0] != MAGIC:
        raise ValueError(f"{path} isn't a sealed fixture")
    return json.loads(zlib.decompress(base64.b85decode("".join(lines[1:]))))


def apply_edits(root: Path, edits: list[dict]) -> None:
    """Exact find/replace edits (`indent: n` prefixes every non-blank line with n spaces)."""
    for e in edits:
        n = e.get("indent", 0)
        pad = (lambda s: "".join((" " * n + l) if l.strip() else l for l in s.splitlines(keepends=True))) if n else (lambda s: s)
        find, replace = pad(e["find"]), pad(e["replace"])
        path = root / e["file"]
        text = path.read_text()
        if text.count(find) != 1:
            raise RuntimeError(f"a sealed edit no longer applies to {e['file']}: has tally/ been changed? (git diff tally/)")
        path.write_text(text.replace(find, replace))
