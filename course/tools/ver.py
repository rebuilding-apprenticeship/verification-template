"""Helpers behind `python run.py tally`, `python run.py test`, `python run.py run` and VER-03's `python run.py start`.

    python course/tools/ver.py serve --variant py
    python course/tools/ver.py test --variant py [paths…]
    python course/tools/ver.py run VER-03 --pr 1 [paths…]
    python course/tools/ver.py materialise --variant py
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import psycopg  # noqa: E402
from psycopg import sql  # noqa: E402

from harness import tally as t  # noqa: E402

REPO = t.REPO
PRS = (1, 2, 3)
HUNTS = ("VER-06", "VER-07", "VER-08", "VER-09", "VER-10", "VER-11", "VER-12")


def variant_for(ex: str | None, given: str | None) -> str:
    if given in ("py", "ts"):
        return given
    if ex and (REPO / ex / "VARIANT").exists():
        return (REPO / ex / "VARIANT").read_text().strip()
    raise SystemExit(f"Say which variant: VARIANT=py or VARIANT=ts" + (f" (or run python run.py start {ex} first)" if ex else ""))


def suite_cmd(build: t.Build, paths: list[str]) -> list[str]:
    if build.variant == "py":
        return [t.tally_python(), "-m", "pytest", *paths]
    return [t.node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-concurrency=1", *(paths or ["tests/**/*.test.ts"])]


def run_in(build: t.Build, cmd: list[str], cwd: Path | None = None) -> int:
    try:
        t.check_services()
    except t.Unavailable as e:
        print(e)
        return 2
    return subprocess.run(cmd, cwd=cwd or build.root, env=build.env()).returncode


# --- serve ---------------------------------------------------------------------------------------

def serve(variant: str) -> int:
    build = t.shipped(variant)
    t.check_services()
    name = "tally"
    with psycopg.connect(t.PG_ADMIN, autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    env = {**build.env(), "DATABASE_URL": t.database_url(name), "REDIS_URL": t.REDIS_URL,
           "TALLY_TOKENS_FILE": str(REPO / "tally" / "dev-tokens.json")}
    print("tally on http://127.0.0.1:8080  (tokens: tally/dev-tokens.json; Ctrl-C to stop)")
    os.chdir(build.root)
    os.execvpe(build.command("serve", "--port", "8080")[0], build.command("serve", "--port", "8080"), env)


# --- VER-03 trees --------------------------------------------------------------------------------

def tree(pr: int, variant: str) -> Path:
    return REPO / "VER-03" / f"pr-{pr}" / variant


def hunt_slots(ex: str, variant: str) -> list[str]:
    """The pull requests (or prepared builds) an exercise ships: folders holding changes.<variant>.diff."""
    return sorted(d.name for d in (REPO / ex).iterdir() if (d / f"changes.{variant}.diff").is_file()) if (REPO / ex).is_dir() else []


def apply_diff(diff: Path, dest: Path) -> None:
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=REPO, capture_output=True, text=True)
    if top.returncode == 0:
        root = Path(top.stdout.strip()).resolve()
        cmd, cwd = ["git", "apply", f"--directory={dest.resolve().relative_to(root)}", str(diff.resolve())], root
    else:
        cmd, cwd = ["git", "apply", str(diff.resolve())], dest
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        r2 = subprocess.run(["patch", "-p1", "-s", "-d", str(dest), "-i", str(diff.resolve())], capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit(f"Couldn't apply {diff}:\n{r.stderr}{r2.stderr}")


def materialise(variant: str, ex: str = "VER-03", only: str = "") -> int:
    for slot in hunt_slots(ex, variant):
        if only and slot != only:
            continue
        dest = REPO / ex / slot / variant
        diff = REPO / ex / slot / f"changes.{variant}.diff"
        where = f"{ex}/{slot}/{variant}/"
        if dest.exists():
            print(f"{where} already exists; leaving it as it is.")
            continue
        shutil.copytree(REPO / "tally" / variant, dest,
                        ignore=shutil.ignore_patterns(".venv", "node_modules", "__pycache__", ".pytest_cache", ".junit-*"))
        learner = dest / "tests" / "learner"
        shutil.rmtree(learner, ignore_errors=True)
        apply_diff(diff, dest)
        learner.mkdir(parents=True, exist_ok=True)
        (learner / ".gitkeep").touch()
        helpers = REPO / ex / "helpers" / variant
        if helpers.is_dir():  # the exercise's test helpers, yours to use and change
            for f in helpers.iterdir():
                shutil.copy2(f, learner / f.name)
        if variant == "ts":
            (dest / "node_modules").symlink_to(os.path.relpath(REPO / "tally" / "ts" / "node_modules", dest))
        what = "the PR applied" if (REPO / ex / slot / "PR.md").exists() else "this exercise's changes applied"
        print(f"Created {where}: tally with {what}." + (f" Read {ex}/{slot}/PR.md first." if "PR applied" in what else ""))
    return 0


def run_ops(ex: str, variant: str, pr: str, args: list[str], paths: list[str]) -> int:
    """VER-09: seed, serve, load. VER-10: snapshot, rehearse. VER-12: save-plan."""
    if ex == "VER-12":
        return save_plan(args)
    import ops

    action, rest = args[0], args[1:]
    build = t.Build(variant, REPO / ex / "pr" / variant)
    if not build.root.exists():
        raise SystemExit(f"{ex}/pr/{variant}/ doesn't exist yet. Run: python run.py start {ex} --variant {variant}")
    if ex == "VER-09":
        db = "tally_ver09"
        if action == "seed":
            return ops.seed(ex, build, db)
        if action == "serve":
            port = int(rest[rest.index("--port") + 1]) if "--port" in rest else ops.PORT
            return ops.serve(ex, build, db, port)
        if action == "load":
            return ops.load(ex, build, db, rest)
        if action == "test":
            return run_in(build, suite_cmd(build, paths))
        raise SystemExit("VER-09: ARGS=seed | serve | \"load --rate 100 --duration 120\" | test")
    import rehearse

    if action == "snapshot":
        return rehearse.snapshot(rest)
    if action == "rehearse":
        return rehearse.rehearse(variant, build, rest)
    if action == "test":
        return run_in(build, suite_cmd(build, paths))
    raise SystemExit("VER-10: ARGS=snapshot | rehearse | test")


def save_plan(args: list[str]) -> int:
    if args[0] != "save-plan":
        raise SystemExit("VER-12: ARGS=save-plan")
    gate = (REPO / "VER-12" / "GATE").read_text().split() if (REPO / "VER-12" / "GATE").exists() else []
    if not gate:
        raise SystemExit("VER-12 hasn't been started. Run: python run.py start VER-12 --variant py --pr <n>")
    src, dest = REPO / "VER-12" / f"pr-{gate[0]}" / "plan.md", REPO / "VER-12" / f"pr-{gate[0]}" / "plan-v1.md"
    if dest.exists():
        raise SystemExit(f"Your first plan is already saved ({dest.relative_to(REPO)}). Keep editing plan.md.")
    from datetime import datetime, timezone

    started = datetime.fromisoformat(gate[1].replace("Z", "+00:00"))
    minutes = (datetime.now(timezone.utc) - started).total_seconds() / 60
    dest.write_text(f"<!-- saved {datetime.now(timezone.utc).isoformat(timespec='seconds')}, {minutes:.0f} minutes after start -->\n" + src.read_text())
    print(f"Saved your first plan as {dest.relative_to(REPO)}, {minutes:.0f} minutes after you started. Now hunt.")
    return 0


def run_hunt(ex: str, variant: str, pr: str, paths: list[str]) -> int:
    slots = hunt_slots(ex, variant)
    gate = REPO / "VER-12" / "GATE"
    if ex == "VER-12" and not pr and gate.exists():  # the gate PR you were given, recorded by start
        pr = gate.read_text().split()[0]
    if len(slots) > 1:
        if f"pr-{pr}" not in slots:
            raise SystemExit(f"Say which pull request: python run.py run {ex} --pr 1 (one of: {', '.join(s.split('-')[1] for s in slots)})")
        slot = f"pr-{pr}"
    else:
        slot = slots[0]
    build = t.Build(variant, REPO / ex / slot / variant)
    if not build.root.exists():
        raise SystemExit(f"{ex}/{slot}/{variant}/ doesn't exist yet. Run: python run.py start {ex} --variant {variant}")
    return run_in(build, suite_cmd(build, paths))


# --- VER-04 reproductions ------------------------------------------------------------------------

def reproduce(bundle: str, variant: str, repeat: int, paths: list[str]) -> int:
    folder = REPO / "VER-04" / "bundles" / bundle.zfill(2)
    if not folder.is_dir():
        raise SystemExit(f"No bundle {bundle}. They're in VER-04/bundles/01 … 08.")
    meta = json.loads((folder / "repro.json").read_text())
    dest = REPO / "repro" / f"VER-04-{folder.name}" / variant
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(REPO / "tally" / variant, dest,
                    ignore=shutil.ignore_patterns(".venv", "node_modules", "__pycache__", ".pytest_cache", "learner"))
    diff = folder / f"change.{variant}.diff"
    if diff.read_text().strip():
        apply_diff(diff, dest)
    if variant == "ts":
        (dest / "node_modules").symlink_to(REPO / "tally" / "ts" / "node_modules")
    build = t.Build(variant, dest)
    print(f"Rebuilt bundle {folder.name}'s commit in repro/VER-04-{folder.name}/{variant}/ (tally 1.0 + change.{variant}.diff).")
    if meta.get("note"):
        print(f"Note: {meta['note']}")
    env = {**build.env(), **meta.get("env", {})}
    results = []
    for i in range(repeat):
        r = subprocess.run(suite_cmd(build, paths or meta.get("paths", {}).get(variant, [])), cwd=dest, env=env,
                           capture_output=repeat > 1, text=True)
        results.append(r.returncode)
        if repeat > 1:
            print(f"run {i + 1}/{repeat}: {'pass' if r.returncode == 0 else 'FAIL'}")
    if repeat > 1:
        print(f"{results.count(0)} of {repeat} runs passed.")
    return 0 if all(c == 0 for c in results) else 1


# --- VER-05 ----------------------------------------------------------------------------------

def run_ver05(variant: str, paths: list[str]) -> int:
    """Run the learner's property tests against the build under test (unsealed into a temp dir)."""
    import tempfile

    from ver05 import runner

    if variant == "ts":
        runner.node_ready()
    folder = runner.FOLDER[variant]
    files = [Path(p).name for p in paths] or [f for f in runner.FILES[variant].values() if (folder / f).exists()]
    if not files:
        raise SystemExit(f"No property files in VER-05/{variant}/ yet. Run: python run.py start VER-05 --variant {variant}")
    with tempfile.TemporaryDirectory() as tmp:
        impl = runner.write_build("shipped", variant, Path(tmp))
        env = {**os.environ, "VER05_IMPL": str(impl)}
        if variant == "py":
            cmd = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--rootdir", str(folder), *files]
        else:
            cmd = [t.node(), "--experimental-strip-types", "--no-warnings", "--test", *files]
        return subprocess.run(cmd, cwd=folder, env=env).returncode


def main() -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--variant", default="")
    te = sub.add_parser("test")
    te.add_argument("--variant", default="")
    te.add_argument("paths", nargs="*")
    r = sub.add_parser("run")
    r.add_argument("ex")
    r.add_argument("--pr", default="")
    r.add_argument("--bundle", default="")
    r.add_argument("--repeat", type=int, default=1)
    r.add_argument("--args", default="")
    r.add_argument("paths", nargs="*")
    m = sub.add_parser("materialise")
    m.add_argument("--variant", required=True)
    m.add_argument("--ex", default="VER-03")
    m.add_argument("--only", default="")
    a = p.parse_args()

    try:
        if a.cmd == "serve":
            return serve(variant_for(None, a.variant))
        if a.cmd == "test":
            build = t.shipped(variant_for(None, a.variant))
            return run_in(build, suite_cmd(build, a.paths))
        if a.cmd == "materialise":
            return materialise(a.variant, a.ex, a.only)
        variant = variant_for(a.ex, None)
        if a.ex == "VER-01":
            build = t.shipped(variant)
            return run_in(build, suite_cmd(build, a.paths or ["tests/learner"] if variant == "py" else a.paths or ["tests/learner/*.test.ts"]))
        if a.ex == "VER-02":
            build = t.shipped(variant)
            target = ["VER-02/py/test_split_refund.py"] if variant == "py" else ["VER-02/ts/splitRefund.test.ts"]
            cmd = suite_cmd(build, target)
            return subprocess.run(cmd + (["-p", "no:cacheprovider", "-q"] if variant == "py" else []), cwd=REPO, env=build.env()).returncode
        if a.ex == "VER-05":
            return run_ver05(variant, a.paths)
        if a.ex == "VER-03":
            if a.pr not in ("1", "2", "3"):
                raise SystemExit("Say which pull request: python run.py run VER-03 --pr 1 (or 2, 3)")
            build = t.Build(variant, tree(int(a.pr), variant))
            if not build.root.exists():
                raise SystemExit(f"VER-03/pr-{a.pr}/{variant}/ doesn't exist yet. Run: python run.py start VER-03 --variant {variant}")
            return run_in(build, suite_cmd(build, a.paths))
        if a.ex in ("VER-09", "VER-10", "VER-12") and a.args.split():
            return run_ops(a.ex, variant, a.pr, a.args.split(), a.paths)
        if a.ex in HUNTS:
            return run_hunt(a.ex, variant, a.pr, a.paths)
        if a.ex == "VER-04":
            if not a.bundle:
                raise SystemExit("Say which failure: python run.py run VER-04 --bundle 3 [REPEAT=20]")
            return reproduce(a.bundle, variant, a.repeat, a.paths)
        raise SystemExit(f"Nothing to run for {a.ex}.")
    except t.Unavailable as e:
        print(e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
