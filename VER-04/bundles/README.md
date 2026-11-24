# The eight failures

Each folder is one red build from tally's CI history, in both languages. Read the variant you
chose (`python run.py start VER-04 --variant py` records it).

| File | What it is |
|---|---|
| `ci.<v>.log` | the failing build's log, from container start-up to clean-up |
| `previous-green.<v>.log` | the last green build before it, on `main` |
| `change.<v>.diff` | what this build changed, against tally 1.0 |
| `build.json` | build number, branch, commit, runner, service configuration |

`python run.py run VER-04 --bundle 3` rebuilds that commit (tally 1.0 + `change.<v>.diff`) under
`repro/` and runs its test suite on your machine. `REPEAT=20` runs it twenty times and counts.
Your machine is not the CI runner: a failure that doesn't reproduce here is evidence, not an answer.

The test output in each log is real: these commits were built and their suites run to make them.
The CI framing (runner lines, timestamps, paths) is reconstructed so it reads like a CI log.
