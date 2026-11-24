"""Run your VER-05 property tests against one build: the build under test, or one of the checks'."""

from __future__ import annotations

import os
import re
import secrets
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from harness import tally
from harness.repo import REPO
from harness.sealed import unseal

FOLDER = {"py": REPO / "VER-05" / "py", "ts": REPO / "VER-05" / "ts"}
SEALED = Path(__file__).parent / "builds.sealed"
COMPONENTS = ("split_refund", "paginate_statement", "normalize_display_name")
FILES = {
    "py": {"split_refund": "test_split_refund_props.py", "paginate_statement": "test_paginate_props.py",
           "normalize_display_name": "test_display_name_props.py"},
    "ts": {"split_refund": "splitRefund.props.test.ts", "paginate_statement": "paginate.props.test.ts",
           "normalize_display_name": "displayName.props.test.ts"},
}


@dataclass
class Result:
    passed: dict[str, dict[str, bool]]  # file -> test name -> passed
    output: str


def node_ready() -> None:
    tally.node()
    if not (FOLDER["ts"] / "node_modules" / "fast-check").is_dir():
        raise tally.Unavailable("fast-check isn't installed for VER-05.\nFix: run `python run.py setup` (it runs npm ci in VER-05/ts).")


def write_build(name: str, variant: str, dest: Path) -> Path:
    src = unseal(SEALED)[name][variant]
    path = dest / (f"build_{name.replace('-', '_')}.py" if variant == "py" else f"build_{name}.ts")
    path.write_text(src)
    return path


def run(variant: str, impl: Path, files: list[str] | None = None, timeout: int = 300) -> Result:
    folder = FOLDER[variant]
    files = files or [f for f in FILES[variant].values() if (folder / f).exists()]
    report = folder / f".junit-{secrets.token_hex(4)}.xml"
    env = {**os.environ, "VER05_IMPL": str(impl)}
    if variant == "py":
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(folder), f"--junitxml={report}", *files]
    else:
        cmd = [tally.node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-reporter=spec",
               "--test-reporter-destination=stdout", "--test-reporter=junit", f"--test-reporter-destination={report}", *files]
    try:
        r = subprocess.run(cmd, cwd=folder, env=env, capture_output=True, text=True, timeout=timeout)
        out = r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        out = f"(timed out after {timeout} s)"
    passed: dict[str, dict[str, bool]] = {}
    if report.exists():
        try:
            for case in ET.parse(report).getroot().iter("testcase"):
                if any(c.tag == "skipped" for c in case):
                    continue
                file = case.get("file") or case.get("classname", "")
                file = Path(file).name if variant == "ts" else file.split(".")[-1] + ".py"
                passed.setdefault(file, {})[case.get("name", "")] = not any(c.tag in ("failure", "error") for c in case)
        except ET.ParseError:
            pass
        report.unlink()
    return Result(passed, out)


def property_count(variant: str, file: str) -> int:
    text = (FOLDER[variant] / file).read_text(encoding="utf-8")
    if variant == "py":
        return len(re.findall(r"^\s*@given\(", text, flags=re.M))
    return len(re.findall(r"fc\.assert\(", text))
