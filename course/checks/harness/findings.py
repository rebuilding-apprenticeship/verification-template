"""Reading finding records (VER-03 and later hunts). The grader in the reference repo uses the
same rules, so what passes here is what it reads."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

CLASSES = {"BND", "ERR", "RACE", "IDEM", "TIME", "ENC", "NUM", "ISO", "CACHE", "LEAK", "AUTH", "PERF", "VAC", "FLAKY", "CFG", "MIG"}
CONFIDENCE = {"low", "medium", "high"}


@dataclass
class Finding:
    title: str
    file: str
    lines: tuple[int, int]
    class_guess: str
    explanation: str
    exposing_test: str  # "" means none
    confidence: str


def load(path: Path) -> tuple[list[Finding], list[str]]:
    """The findings in a file, and a list of problems (empty if it's well formed)."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return [], [f"isn't valid YAML: {str(e).splitlines()[0]}"]
    raw = data.get("findings") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return [], ["should have a top-level `findings:` list"]
    out, problems = [], []
    for i, f in enumerate(raw, 1):
        where = f"finding {i}"
        if not isinstance(f, dict):
            problems.append(f"{where}: should be a mapping with title, location, explanation, exposing_test, confidence")
            continue
        loc = f.get("location") or {}
        lines = loc.get("lines") if isinstance(loc, dict) else None
        if isinstance(lines, int):
            lines = [lines, lines]
        ok_lines = isinstance(lines, list) and len(lines) == 2 and all(isinstance(n, int) and n > 0 for n in lines) and lines[0] <= lines[1]
        test = str(f.get("exposing_test") or "").strip()
        cls = str(f.get("class_guess") or "").strip().upper()
        conf = str(f.get("confidence") or "").strip().lower()
        for field, bad in (
            ("title", not str(f.get("title") or "").strip()),
            ("location.file", not isinstance(loc, dict) or not str(loc.get("file") or "").strip()),
            ("location.lines ([first, last], from 1)", not ok_lines),
            ("explanation", len(str(f.get("explanation") or "").split()) < 8),
            ("exposing_test (a test id, or none)", not test),
            ("confidence (low, medium or high)", conf not in CONFIDENCE),
            ("class_guess (a class code from the template, or leave it empty)", cls and cls not in CLASSES),
        ):
            if bad:
                problems.append(f"{where}: {field} is missing or not valid")
        if problems and problems[-1].startswith(where):
            continue
        out.append(Finding(str(f["title"]).strip(), str(loc["file"]).strip(), (lines[0], lines[1]), cls,
                           str(f["explanation"]).strip(), "" if test.lower() == "none" else test, conf))
    return out, problems
