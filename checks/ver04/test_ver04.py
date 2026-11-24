"""VER-04 · Reading a CI failure.

What these checks verify:
  1. ci-triage.md has a section for each of the eight failures, each with a classification from
     the brief's five, evidence, a next step, and what would change your mind.
  2. Each section's evidence quotes at least one line that appears, word for word, in that
     failure's bundle (log, previous green log, diff or build.json). Evidence you can't quote
     isn't evidence.
  3. An Experiments section covers two failures, with what you ran and what happened.
  4. There is a reflection.

What they cannot judge: whether your classifications are right (they're compared with the
reference after you submit, and your reviewer goes through the ambiguous one with you), whether
the evidence you quoted supports what you say, and whether your next steps are real experiments.
"""

from __future__ import annotations

import re

import pytest

from harness import markdown as md
from harness.repo import REPO, words

DOC = REPO / "VER-04" / "ci-triage.md"
BUNDLES = REPO / "VER-04" / "bundles"
CLASSES = {
    "environment": ("environment", "infra", "flaky infrastructure"),
    "elsewhere": ("elsewhere", "exposed"),
    "test": ("test defect", "defect in the test", "test is wrong", "test bug"),
    "change": ("in the change", "defect in the change", "real defect in"),
    "unknown": ("unknown", "unsure", "can't tell", "cannot tell"),
}
FIELDS = {"classification": "Classification", "evidence": "Evidence", "next step": "Next step", "change my mind": "What would change my mind"}


def classify(text: str) -> str | None:
    t = text.lower()
    for name in ("elsewhere", "environment", "unknown", "test", "change"):
        if any(k in t for k in CLASSES[name]):
            return name
    return None


def _sections():
    if not DOC.exists():
        pytest.fail("VER-04/ci-triage.md doesn't exist yet.\nFix: python run.py start VER-04 --variant py (or ts) creates it.", pytrace=False)
    return md.sections(DOC.read_text(encoding="utf-8"))


def _fields(section) -> dict[str, str]:
    """`- **Name:** text` items, with any lines that follow an item up to the next one."""
    out, current = {}, None
    for line in section.lines:
        m = re.match(r"^\s*[-*]\s*\*\*(.+?):?\*\*:?\s*(.*)$", line)
        if m:
            current = next((k for k in FIELDS if k in m.group(1).lower()), None)
            if current:
                out[current] = m.group(2).strip()
            continue
        if current:
            out[current] += "\n" + line
    return {k: v.strip() for k, v in out.items()}


def _quotes(text: str) -> list[str]:
    found = re.findall(r"`([^`\n]{12,})`", text)
    found += [l.strip()[1:].strip() for l in text.splitlines() if l.strip().startswith(">")]
    in_fence = False
    for l in text.splitlines():
        if l.strip().startswith("```"):
            in_fence = not in_fence
        elif in_fence:
            found.append(l)
    return [q.strip() for q in found if len(q.strip()) >= 12]


def _bundle_text(n: int, variant: str) -> str:
    folder = BUNDLES / f"{n:02d}"
    parts = [folder / f"ci.{variant}.log", folder / f"previous-green.{variant}.log", folder / f"change.{variant}.diff", folder / "build.json"]
    return "\n".join(p.read_text(encoding="utf-8") for p in parts if p.exists())


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _failure(secs, n):
    return next((s for s in secs if re.fullmatch(rf"failure\s*{n}", md.norm(s.title))), None)


def test_eight_entries_complete():
    secs = _sections()
    problems = []
    for n in range(1, 9):
        s = _failure(secs, n)
        if s is None:
            problems.append(f"Failure {n}: no '## Failure {n}' section")
            continue
        f = _fields(s)
        for key, label in FIELDS.items():
            if words(f.get(key, "")) < (1 if key == "classification" else 6):
                problems.append(f"Failure {n}: '{label}' is missing or too short")
        if f.get("classification") and classify(f["classification"]) is None:
            problems.append(f"Failure {n}: classification '{f['classification'][:60]}' isn't one of the five in the brief")
    assert not problems, "VER-04/ci-triage.md isn't finished:\n  " + "\n  ".join(problems)


def test_evidence_is_quoted_from_the_bundle(ver04_variant):
    secs = _sections()
    problems = []
    for n in range(1, 9):
        s = _failure(secs, n)
        if s is None:
            problems.append(f"Failure {n}: no section")
            continue
        quotes = _quotes(_fields(s).get("evidence", ""))
        haystack = _norm(_bundle_text(n, ver04_variant))
        if not quotes:
            problems.append(f"Failure {n}: no quoted evidence. Quote at least one line (12+ characters) in `backticks` or a > block quote")
        elif not any(_norm(q) in haystack for q in quotes):
            problems.append(f"Failure {n}: none of your quotes appear word for word in bundle {n:02d} ({ver04_variant}). First one: {quotes[0][:80]!r}")
    assert not problems, (
        "Evidence should be lines you can point at in the bundle, copied exactly:\n  " + "\n  ".join(problems) +
        "\nThe checks look in ci, previous-green, the diff and build.json for your variant."
    )


def test_two_experiments():
    secs = _sections()
    exp = md.find(secs, "experiments")
    assert exp is not None, "VER-04/ci-triage.md has no Experiments section."
    subs = [s for s in secs if s.level == exp.level + 1 and re.search(r"failure\s*\d", md.norm(s.title))
            and s in secs[secs.index(exp):]]
    good = [s for s in subs if words(" ".join(md.own_words(s))) >= 40]
    numbers = {re.search(r"\d+", s.title).group() for s in good}
    assert len(numbers) >= 2, (
        f"The Experiments section needs two '### Failure N' parts with what you ran and what happened (40+ words each); found {len(numbers)}."
    )


def test_reflection():
    refl = md.find(_sections(), "reflection")
    assert refl is not None and words(" ".join(md.own_words(refl))) >= 20, "VER-04/ci-triage.md needs a reflection (a few sentences)."
