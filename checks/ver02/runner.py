"""Run your split_refund tests against an implementation: tally's own, or a sealed variant."""

from __future__ import annotations

import os
import re
import secrets
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from harness import tally
from harness.repo import REPO
from harness.sealed import unseal

FOLDER = {"py": REPO / "VER-02" / "py", "ts": REPO / "VER-02" / "ts"}
TESTS = {"py": "test_split_refund.py", "ts": "splitRefund.test.ts"}
SEALED = Path(__file__).parent / "variants.sealed"


@dataclass
class Result:
    passed: dict[str, bool]
    output: str


def run(variant: str, impl: Path | None = None) -> Result:
    folder = FOLDER[variant]
    report = folder / f".junit-{secrets.token_hex(4)}.xml"
    env = dict(os.environ)
    env.pop("SPLIT_REFUND_IMPL", None)
    if impl:
        env["SPLIT_REFUND_IMPL"] = str(impl)
    if variant == "py":
        cmd = [tally.tally_python(), "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}", TESTS["py"]]
    else:
        cmd = [tally.node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-reporter=spec",
               "--test-reporter-destination=stdout", "--test-reporter=junit", f"--test-reporter-destination={report}", TESTS["ts"]]
    r = subprocess.run(cmd, cwd=folder, env=env, capture_output=True, text=True, timeout=120)
    passed = {}
    if report.exists():
        try:
            for case in ET.parse(report).getroot().iter("testcase"):
                if any(c.tag == "skipped" for c in case):
                    continue
                passed[case.get("name", "")] = not any(c.tag in ("failure", "error") for c in case)
        except ET.ParseError:
            pass
        report.unlink()
    return Result(passed, r.stdout + r.stderr)


def variants(variant: str, tmp: Path) -> list[tuple[str, Path]]:
    """Write the five sealed implementations out to tmp. Returns (name, path) pairs."""
    money = (REPO / "tally" / "ts" / "src" / "money.ts").resolve().as_uri()
    out = []
    for name, sources in sorted(unseal(SEALED).items()):
        path = tmp / (f"{name.lower()}.py" if variant == "py" else f"{name.lower()}.ts")
        path.write_text(sources[variant].replace("{{MONEY}}", money))
        out.append((name, path))
    return out


def would_catch(variant: str) -> dict[str, bool]:
    """For each test in the file: is there a `would catch:` comment in its block (the test and the
    comment lines just above it)?"""
    path = FOLDER[variant] / TESTS[variant]
    lines = path.read_text(encoding="utf-8").splitlines()
    start = re.compile(r"^\s*def (test\w*)\(" if variant == "py" else r"""^\s*(?:test|it)\(\s*(["'`])(.+?)\1""")
    found = []
    for i, line in enumerate(lines):
        m = start.match(line)
        if m:
            found.append((i, m.group(1) if variant == "py" else m.group(2)))
    out = {}
    for n, (i, name) in enumerate(found):
        top = i
        while top > 0 and (lines[top - 1].strip().startswith(("#", "//", "@")) or not lines[top - 1].strip()):
            top -= 1
        end = found[n + 1][0] if n + 1 < len(found) else len(lines)
        out[name] = "would catch:" in "\n".join(lines[top:end]).lower()
    return out
