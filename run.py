"""Verification (VER): every command for this repository. Run `python run.py` to see them.

Works the same on macOS, Linux and Windows. Needs Python 3.11+ to start; the checks' own tools
are installed by uv (`python run.py setup`). Most commands are carried out by course/tools/ver.py.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent
COURSE = REPO / "course"  # the programme's briefs, checks and tools
TRACK = "VER"

# Postgres and Redis: the ones in your codespace, or the ones you installed (README.md, "Setup").
# Already set in your environment? Those win.
SERVICES = {
    "TALLY_TEST_POSTGRES": os.environ.get("TALLY_TEST_POSTGRES", "postgresql://postgres:postgres@localhost:5432/postgres"),
    "TALLY_TEST_REDIS": os.environ.get("TALLY_TEST_REDIS", "redis://localhost:6379/0"),
}

HELP = """Usage: python run.py <command>

  setup                             install everything (needs uv; Node 22+ for TypeScript)
  doctor                            check that everything this track needs is installed and running
  update                            bring the programme's files up to date (never touches your work)
  start VER-01 --variant py|ts      start an exercise: branch, the language, your files
                                    (VER-12: also --pr 1 or 2, as your reviewer says)
  tally [--variant py|ts]           serve tally on http://127.0.0.1:8080
  test [--variant py|ts] [paths]    run tally's own test suite
  run [VER-03] [options] [paths]    run the exercise's material; each brief says how, e.g.
                                      run VER-03 --pr 1            a pull request's test suite
                                      run VER-04 --bundle 3 --repeat 20
                                      run VER-09 seed | serve | load --rate 100 --duration 120 | test
                                      run VER-10 snapshot | rehearse | test
                                      run VER-12 save-plan
  check [VER-01]                    run an exercise's checks (default: the exercise of the current branch)
  check-all                         run the checks of every exercise you've started
  hooks                             run the current exercise's checks before each commit
  submit [VER-01]                   commit, push and print the review pull-request link"""

STUBS = {  # deliverables created from their templates by `start`, never overwriting yours ({v}: the variant)
    "VER-01": [("VER-01/test-levels-template.md", "VER-01/test-levels.md")],
    "VER-02": [("VER-02/results-template.md", "VER-02/results.md")],
    "VER-03": [("VER-03/findings-template.yml", f"VER-03/pr-{n}/findings.yml") for n in (1, 2, 3)]
              + [("VER-03/HUNT-NOTES-template.md", "VER-03/HUNT-NOTES.md")],
    "VER-04": [("VER-04/ci-triage-template.md", "VER-04/ci-triage.md")],
    "VER-05": [("VER-05/properties-template.md", "VER-05/properties.md")],
    "VER-06": [("VER-06/lying-tests-template.md", "VER-06/lying-tests.md")],
    "VER-07": [("VER-07/findings-template.yml", "VER-07/build/findings.yml"), ("VER-07/flaky-report-template.md", "VER-07/flaky-report.md")],
    "VER-08": [(f"VER-08/{t}-template.{e}", f"VER-08/pr-{n}/{t}.{e}") for n in (1, 2, 3) for t, e in (("findings", "yml"), ("plan", "md"))],
    "VER-09": [("VER-09/findings-template.yml", "VER-09/pr/findings.yml"), ("VER-09/load-report-template.md", "VER-09/load-report.md"),
               ("VER-09/scenario-template.py", "VER-09/load/scenario.py")],
    "VER-10": [("VER-10/findings-template.yml", "VER-10/pr/findings.yml"), ("VER-10/migration-report-template.md", "VER-10/migration-report.md")],
    "VER-11": [("VER-11/findings-template.yml", "VER-11/pr/findings.yml")]
              + [(f"VER-11/{f}-template.md", f"VER-11/{f}.md") for f in ("triage", "test-assessment", "review-comment")],
    "VER-12": [(f"VER-12/{t}-template.{e}", f"VER-12/pr-{{pr}}/{t}.{e}") for t, e in (("findings", "yml"), ("plan", "md"), ("verdict", "md"))],
}
VARIANT_STUBS = {
    "VER-02": {"py": [("VER-02/py/test_split_refund.template.py", "VER-02/py/test_split_refund.py")],
               "ts": [("VER-02/ts/splitRefund.test.template.ts", "VER-02/ts/splitRefund.test.ts")]},
    "VER-05": {"py": [(f"VER-05/py/test_{f}_props.template.py", f"VER-05/py/test_{f}_props.py") for f in ("split_refund", "paginate", "display_name")],
               "ts": [(f"VER-05/ts/{f}.props.test.template.ts", f"VER-05/ts/{f}.props.test.ts") for f in ("splitRefund", "paginate", "displayName")]},
}
MATERIALISED = {"VER-03", "VER-06", "VER-07", "VER-08", "VER-09", "VER-10", "VER-11", "VER-12"}  # tally with each PR applied
OPS = {"VER-09", "VER-10", "VER-12"}  # `run` takes an action word: seed, serve, load, test, snapshot, rehearse, save-plan


def say(msg: str) -> None:
    print(msg, flush=True)


def fail(msg: str) -> int:
    print(msg, file=sys.stderr)
    return 1


def uv() -> str:
    found = shutil.which("uv")
    if not found:
        sys.exit("uv is not installed. Install it: https://docs.astral.sh/uv/getting-started/installation/\n"
                 "Then run: python run.py setup")
    return found


def call(cmd: list[str], cwd: Path = REPO, env: dict | None = None) -> int:
    return subprocess.call(cmd, cwd=cwd, env={**os.environ, **SERVICES, **(env or {})})


def in_checks(*args: str, cwd: Path = REPO) -> int:
    """Run a command with the checks' Python environment."""
    return call([uv(), "run", "--project", str(COURSE / "checks"), "--quiet", *args], cwd=cwd)


def git(*args: str, check: bool = True) -> str:
    res = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if check and res.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{res.stderr.strip()}")
    return res.stdout.strip()


def code(arg: str) -> str | None:
    m = re.fullmatch(rf"(?:{TRACK}-?)?(\d{{1,2}})", arg.strip(), re.I)
    return f"{TRACK}-{int(m.group(1)):02d}" if m else None


def exercise(args: list[str]) -> tuple[str, list[str]]:
    """The exercise named first in args (RDG-01, rdg-01, 01 or 1), or the current branch's; and the rest of args."""
    if args and code(args[0]):
        ex, rest = code(args[0]), args[1:]
    else:
        branch = git("rev-parse", "--abbrev-ref", "HEAD", check=False)
        if not re.fullmatch(rf"{TRACK.lower()}-\d\d", branch):
            sys.exit(f"Say which exercise, e.g. python run.py check {TRACK}-01 (you're on branch '{branch}').")
        ex, rest = branch.upper(), args
    if not (COURSE / "briefs" / f"{ex}.md").exists():
        sys.exit(f"No exercise called {ex}. See course/briefs/.")
    return ex, rest


def started() -> list[str]:
    path = REPO / ".exercises"
    return [l.strip() for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def checks_dir(ex: str) -> Path:
    return COURSE / "checks" / ex.lower().replace("-", "")


def ver(*args: str) -> int:
    return in_checks("python", "course/tools/ver.py", *args)


def option(args: list[str], name: str) -> tuple[str, list[str]]:
    """The value after --name, and args without the two."""
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1], args[:i] + args[i + 2:]
        sys.exit(f"{name} needs a value.")
    return "", args


# Commands ------------------------------------------------------------------------------------


def cmd_setup(args: list[str]) -> int:
    for project in ("course/checks", "tally/py"):
        if call([uv(), "sync", "--project", project, "--quiet"]) != 0:
            return fail(f"Installing {project}'s tools failed. Run `python run.py doctor` to see what's missing.")
    npm = shutil.which("npm")
    major = version(["node", "--version"], r"v(\d+)") if shutil.which("node") else None
    if npm and major and major >= 22:
        for d in ("tally/ts", "VER-05/ts"):
            if (REPO / d / "package-lock.json").exists() and call([npm, "ci", "--silent", "--no-audit", "--no-fund"], cwd=REPO / d) != 0:
                return fail(f"npm ci in {d} failed.")
        say("Installed the TypeScript dependencies.")
    else:
        say("Node 22+ not found: skipping the TypeScript variant (fine if you work in Python).")
    say("Ready. Run `python run.py doctor` to check Postgres and Redis, then: python run.py start VER-01 --variant py   (or --variant ts)")
    return 0


def cmd_start(args: list[str]) -> int:
    if not args or not code(args[0]):
        return fail("Say which exercise: python run.py start VER-01 --variant py")
    ex, rest = exercise(args)
    variant, rest = option(rest, "--variant")
    pr, rest = option(rest, "--pr")
    vfile = REPO / ex / "VARIANT"
    variant = variant or (vfile.read_text().strip() if vfile.exists() else "")
    if variant not in ("py", "ts"):
        return fail(f"Choose the language for this exercise: python run.py start {ex} --variant py (or ts)")
    gate = REPO / "VER-12" / "GATE"
    if ex == "VER-12":
        if pr not in ("1", "2"):
            return fail(f"Your reviewer tells you which gate pull request is yours: python run.py start VER-12 --variant {variant} --pr 1 (or 2)")
        if gate.exists() and gate.read_text().split()[0] != pr:
            return fail(f"VER-12 was started with --pr {gate.read_text().split()[0]}. Ask your reviewer before switching.")

    if ex not in started():
        with open(REPO / ".exercises", "a") as f:
            f.write(ex + "\n")
    if git("rev-parse", "--git-dir", check=False):
        branch = ex.lower()
        exists = subprocess.run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=REPO).returncode == 0
        git("switch", "--quiet", *([] if exists else ["-c"]), branch)
        say(f"On branch {branch}.")
    if vfile.exists() and vfile.read_text().strip() != variant:
        say(f"Note: {ex} was started as '{vfile.read_text().strip()}'. Switching it to '{variant}'.")
    vfile.write_text(variant + "\n")

    if ex == "VER-12" and not gate.exists():
        gate.write_text(f"{pr}\n{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n")
    if ex in MATERIALISED and ver("materialise", "--ex", ex, "--variant", variant, *(["--only", f"pr-{pr}"] if ex == "VER-12" else [])) != 0:
        return fail(f"Couldn't create {ex}'s pull requests. Run `python run.py doctor`.")
    for template, dest in STUBS.get(ex, []) + VARIANT_STUBS.get(ex, {}).get(variant, []):
        dest = REPO / dest.format(pr=pr)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / template, dest)
            say(f"Created {dest.relative_to(REPO).as_posix()}")
    if ex == "VER-01":
        (REPO / "tally" / variant / "tests" / "learner").mkdir(parents=True, exist_ok=True)
        say(f"Your three tests go in tally/{variant}/tests/learner/ (see course/briefs/VER-01.md).")
    if ex == "VER-12":
        say(f"The clock started at {gate.read_text().split()[1]}. Save your first plan at 30 minutes: python run.py run VER-12 save-plan")
    say(f"\nVariant: {variant}\nBrief:   course/briefs/{ex}.md\nWhen you're ready: python run.py check {ex}")
    return 0


def cmd_tally(args: list[str]) -> int:
    variant, _ = option(args, "--variant")
    return ver("serve", "--variant", variant)


def cmd_test(args: list[str]) -> int:
    variant, rest = option(args, "--variant")
    return ver("test", "--variant", variant, *rest)


def cmd_run(args: list[str]) -> int:
    ex, rest = exercise(args)
    flags = []
    for name in ("--pr", "--bundle", "--repeat"):
        value, rest = option(rest, name)
        if value:
            flags += [name, value]
    if ex in OPS and rest:
        action = rest[0]
        if action == "test":
            return ver("run", ex, *flags, "--args", "test", *rest[1:])
        return ver("run", ex, *flags, "--args", " ".join(rest))
    return ver("run", ex, *flags, *rest)


def cmd_check(args: list[str]) -> int:
    ex, rest = exercise(args)
    if not checks_dir(ex).is_dir():
        return fail(f"No checks for {ex} yet.")
    return in_checks("pytest", str(checks_dir(ex).relative_to(REPO)), *rest)


def cmd_check_all(args: list[str]) -> int:
    if not started():
        return fail(f"No exercises started yet. Run: python run.py start {TRACK}-01 --variant py")
    status = 0
    for ex in started():
        say(f"== {ex}")
        status |= cmd_check([ex]) != 0
    return status


def cmd_check_ci(args: list[str]) -> int:
    return in_checks("python", "course/checks/harness/ci.py")


def cmd_hooks(args: list[str]) -> int:
    git("config", "core.hooksPath", ".githooks")
    say("Installed: each commit on an exercise branch runs that exercise's checks. Skip once with git commit --no-verify.")
    return 0


def cmd_submit(args: list[str]) -> int:
    ex, _ = exercise(args)
    branch = ex.lower()
    deliverables = checks_dir(ex) / "deliverables.txt"
    if deliverables.exists():
        missing = [f.strip() for f in deliverables.read_text().splitlines()
                   if f.strip() and not f.startswith("#") and not (REPO / f.strip()).exists()]
        if missing:
            return fail("Not submitted. These deliverables are missing: " + " ".join(missing))
    current = git("rev-parse", "--abbrev-ref", "HEAD")
    if current != branch:
        return fail(f"You're on '{current}'. Submit from the exercise branch: git switch {branch}")
    say(f"Running the {ex} checks first (they don't block submitting; your reviewer sees the result either way)…")
    if cmd_check([ex]) != 0:
        say("Some checks fail. Submitting anyway. Say why in the pull request.")
    report = checks_dir(ex) / "report.py"
    if report.exists() and in_checks("python", str(report.relative_to(REPO))) == 0:
        say(f"Wrote the reviewer report for {ex}.")
    git("add", "-A")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=REPO).returncode != 0:
        git("commit", "--quiet", "-m", f"{ex}: submit for review")
    n = len(git("tag", "--list", f"{branch}-submitted-*").split())
    tag = f"{branch}-submitted-{n + 1}"
    git("tag", tag)
    git("push", "--quiet", "-u", "origin", branch)
    git("push", "--quiet", "origin", tag)
    remote = re.sub(r"\.git$", "", re.sub(r"^git@github\.com:", "https://github.com/", git("remote", "get-url", "origin")))
    say(f"\nSubmitted {ex} as {tag}.\n"
        f"Open the review pull request (first submission only): {remote}/compare/main...{branch}?expand=1\n"
        f"Then mark {ex} as submitted on the website. That reveals the post-submission notes.")
    return 0


def version(cmd: list[str], pattern: str) -> int | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(pattern, out.stdout + out.stderr)
    return int(m.group(1)) if m else None


def cmd_doctor(args: list[str]) -> int:
    problems = 0

    def row(ok: bool | None, what: str, fix: str = "") -> None:
        nonlocal problems
        print({True: "ok  ", False: "FIX ", None: "note"}[ok] + " " + what + (f"\n       {fix}" if fix and ok is not True else ""))
        problems += ok is False

    variants = {(REPO / ex / "VARIANT").read_text().strip() for ex in started() if (REPO / ex / "VARIANT").exists()}
    row(None, "running in a GitHub codespace" if os.environ.get("CODESPACES") else f"running on your own machine ({sys.platform})")
    row(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}", "Install Python 3.11 or newer.")
    row(shutil.which("git") is not None, "git", "Install git: https://git-scm.com/downloads")
    row(shutil.which("uv") is not None, "uv", "Install uv: https://docs.astral.sh/uv/getting-started/installation/")
    synced = (COURSE / "checks" / ".venv").exists()
    row(synced, "the checks' tools are installed", "Run: python run.py setup")
    major = version(["node", "--version"], r"v(\d+)") if shutil.which("node") else None
    row(major is not None and major >= 22 or (None if "ts" not in variants else False),
        f"Node {major}" if major else "Node isn't installed (needed for the TypeScript variant)",
        "Install Node 22 or newer: https://nodejs.org/en/download")
    if synced:
        probe = ("import os, psycopg, redis\n"
                 "psycopg.connect(os.environ['TALLY_TEST_POSTGRES']).close()\n"
                 "redis.Redis.from_url(os.environ['TALLY_TEST_REDIS']).ping()\n")
        for name, line in (("Postgres", 1), ("Redis", 2)):
            code_ = "\n".join(probe.splitlines()[:1] + probe.splitlines()[line:line + 1])
            res = subprocess.run([uv(), "run", "--project", "course/checks", "--quiet", "python", "-c", code_], cwd=REPO,
                                 env={**os.environ, **SERVICES}, capture_output=True, text=True)
            url = SERVICES["TALLY_TEST_POSTGRES" if name == "Postgres" else "TALLY_TEST_REDIS"]
            err = (res.stderr.strip().splitlines() or [""])[-1][:160]
            row(res.returncode == 0, f"{name} at {re.sub(r'//[^@/]*@', '//…@', url)}",
                f"Start it (README.md, 'Setup'); in a codespace: sudo service {'postgresql' if name == 'Postgres' else 'redis-server'} start. ({err})")
    free_gb = shutil.disk_usage(REPO).free / 1e9
    row(free_gb >= 2, f"{free_gb:.0f} GB free on disk", "Free up at least 2 GB.")
    print("\nAll set." if problems == 0 else f"\n{problems} thing(s) to fix above.")
    programme_note()
    return 1 if problems else 0


def programme():
    """The shared updater and this copy's template (.programme/), or (None, None) in a copy made before it existed."""
    import importlib.util
    import json
    if not (REPO / ".programme" / "update.py").exists():
        return None, None
    try:
        template = json.loads((REPO / ".programme" / "manifest.json").read_text())["template"]
    except (OSError, ValueError, KeyError):
        template = "rebuilding-apprenticeship/verification-template"  # a copy made before manifests: update.py was fetched by hand
    spec = importlib.util.spec_from_file_location("programme_update", REPO / ".programme" / "update.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, template


def programme_note() -> None:
    """For doctor: say so if the programme's files have changed since this copy was made or last updated."""
    module, template = programme()
    if module and module.newer_version(REPO, template):
        print("\nnote The programme's files have been updated since your copy. Run: python run.py update")


def cmd_update(args: list[str]) -> int:
    module, template = programme()
    if not module:
        return fail("This repository can't update itself: it was made before `python run.py update` existed, or it's an "
                    "advanced-tier repository. Ask in your cohort's channel.")
    return module.main(REPO, template, args)


COMMANDS = {"setup": cmd_setup, "doctor": cmd_doctor, "start": cmd_start, "tally": cmd_tally, "test": cmd_test,
            "run": cmd_run, "check": cmd_check, "check-all": cmd_check_all, "check-ci": cmd_check_ci,
            "hooks": cmd_hooks, "submit": cmd_submit, "update": cmd_update}


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        say(HELP)
        return 0
    if argv[0] not in COMMANDS:
        return fail(f"Unknown command '{argv[0]}'.\n\n{HELP}")
    return COMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit(f"This needs Python 3.11 or newer; this is {sys.version.split()[0]}. Run `python3 run.py`, or install a newer Python.")
    sys.exit(main(sys.argv[1:]))
