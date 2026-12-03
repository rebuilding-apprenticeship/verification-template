"""Where things are, and which variant each exercise was started in."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[3]  # course/checks/harness/ -> the repository


def variant_of(ex: str) -> str:
    path = REPO / ex / "VARIANT"
    if not path.exists():
        raise LookupError(
            f"{ex} hasn't been started, so the checks don't know which language you chose.\n"
            f"Expected: a file {ex}/VARIANT containing py or ts.\n"
            f"Fix: run  python run.py start {ex} --variant py  (or VARIANT=ts)."
        )
    value = path.read_text(encoding="utf-8").strip()
    if value not in ("py", "ts"):
        raise LookupError(f"{ex}/VARIANT says '{value}'. It should say py or ts. Run python run.py start {ex} --variant py (or ts).")
    return value


def words(text: str) -> int:
    return len([w for w in text.replace("…", " ").split() if any(c.isalnum() for c in w)])
