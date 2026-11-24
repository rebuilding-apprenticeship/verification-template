"""VER-05 · Properties, not examples.

What these checks verify:
  1. A property test file for each of the three components, each with at least two properties
     (Python: tests decorated with @given; TypeScript: fc.assert(fc.property(...))).
  2. Your properties pass on a correct build of all three components (sealed here). A property that
     fails on it asserts something the contract doesn't promise.
  3. Each component's properties fail on the build under test (the one `python run.py run VER-05` uses).
     Each component there breaks its contract somewhere.
  4. Not vacuous: each component's properties fail on two weakened builds, one that returns nothing
     (`[]`, `""`) and one that returns its input more or less unchanged.
  5. properties.md has, for each component, at least two properties with your reasons, and the
     shrunk counterexample with an explanation, plus a reflection.

What they cannot judge (your reviewer will): whether a property is meaningful or restates the
implementation, whether your generators reach the risky inputs on purpose or by luck, and whether
your explanation of each counterexample is right.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO, words
from ver05 import runner

DOC = REPO / "VER-05" / "properties.md"


def _files(variant):
    missing = [f for f in runner.FILES[variant].values() if not (runner.FOLDER[variant] / f).exists()]
    if missing:
        pytest.fail(f"Missing in VER-05/{variant}/: {', '.join(missing)}\nFix: python run.py start VER-05 --variant {variant} creates them.", pytrace=False)


def _run(variant, build):
    with tempfile.TemporaryDirectory() as tmp:
        return runner.run(variant, runner.write_build(build, variant, Path(tmp)))


def test_property_files(ver05_variant):
    _files(ver05_variant)
    thin = []
    for comp, f in runner.FILES[ver05_variant].items():
        n = runner.property_count(ver05_variant, f)
        if n < 2:
            thin.append(f"{f}: {n} propert{'y' if n == 1 else 'ies'} ({comp})")
    how = "tests decorated with @given" if ver05_variant == "py" else "tests that call fc.assert(fc.property(...))"
    assert not thin, f"Each component needs at least two properties ({how}). Found:\n  " + "\n  ".join(thin)


def test_properties_pass_on_a_correct_build(ver05_variant):
    _files(ver05_variant)
    r = _run(ver05_variant, "clean")
    ran = {f: t for f, t in r.passed.items()}
    missing = [f for f in runner.FILES[ver05_variant].values() if not ran.get(f)]
    assert not missing, ("These files ran no tests (a syntax error, or no tests yet?):\n  " + "\n  ".join(missing)
                         + "\nEnd of the output:\n" + r.output[-2500:])
    failed = [f"{f}::{t}" for f, tests in ran.items() for t, ok in tests.items() if not ok]
    assert not failed, (
        "These properties fail on a build that keeps every promise in VER-05/contracts.md:\n  " + "\n  ".join(failed) + "\n"
        "So they assert something the contract doesn't promise (an order, a particular split, a stricter rule), or the\n"
        "test itself is wrong. Read the contract again; the failing example is in the output:\n" + r.output[-2500:]
    )


def test_each_component_fails_on_the_build_under_test(ver05_variant):
    _files(ver05_variant)
    r = _run(ver05_variant, "shipped")
    quiet = [f"{comp} ({f})" for comp, f in runner.FILES[ver05_variant].items() if all(r.passed.get(f, {"": True}).values())]
    assert not quiet, (
        "Every component in the build under test breaks its contract somewhere, but no property fails for:\n  " + "\n  ".join(quiet) + "\n"
        "Expected: at least one property per component fails (run python run.py run VER-05 to see).\n"
        "Look at which inputs your generators can produce, and which rules in the contract you haven't turned into properties."
    )


@pytest.mark.parametrize("weak", ["weak-empty", "weak-identity"])
def test_properties_are_not_vacuous(ver05_variant, weak):
    _files(ver05_variant)
    r = _run(ver05_variant, weak)
    what = {"weak-empty": "returns nothing ([] or an empty string) whatever the input",
            "weak-identity": "returns its input more or less unchanged ([amount, 0, …], one page holding everything, the name as given)"}[weak]
    survived = [f"{comp} ({f})" for comp, f in runner.FILES[ver05_variant].items() if all(r.passed.get(f, {"": True}).values())]
    assert not survived, (
        f"A build that {what} passes every property of:\n  " + "\n  ".join(survived) + "\n"
        "Those properties are too weak to tell a broken implementation from a working one. Which rule in the contract would that build break?"
    )


def test_properties_md():
    if not DOC.exists():
        pytest.fail("VER-05/properties.md doesn't exist yet.\nFix: python run.py start VER-05 --variant py (or ts) creates it.", pytrace=False)
    text = DOC.read_text(encoding="utf-8")
    secs = md.sections(text)
    tmpl = (REPO / "VER-05" / "properties-template.md").read_text(encoding="utf-8")
    problems = []
    for comp in runner.COMPONENTS:
        s = md.find(secs, comp, comp.replace("_", ""))
        if s is None:
            problems.append(f"no '## {comp}' section")
            continue
        props = [i for i in md.list_items(s) if words(i) >= 8 and i.strip() not in tmpl]
        if len(props) < 2:
            problems.append(f"{comp}: needs at least two properties, each with why it matters (8 words or more)")
        m = re.search(r"counterexample[^\n]*?[:*]+\s*(.*)", s.text, flags=re.I | re.S)
        if not m or words(re.split(r"\n#", m.group(1))[0]) < 12:
            problems.append(f"{comp}: needs the shrunk counterexample and what it tells you, after **Counterexample:** (12 words or more)")
    r = md.find(secs, "reflection")
    if r is None or words(" ".join(md.own_words(r, tmpl))) < 40:
        problems.append("Reflection: needs a paragraph of your own (40 words or more)")
    assert not problems, "VER-05/properties.md isn't finished:\n  " + "\n  ".join(problems)
