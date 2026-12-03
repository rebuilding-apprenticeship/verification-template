# Verification (VER)

Weeks 5–16. Given a change, how do you establish that it is right? You practise the habits that answer that: choosing the level to test at, building the case that breaks a change, reading a failure all the way through, and distrusting a passing test. Most of it happens in **defect hunts**: pull requests with planted defects of increasing subtlety, where you find what's wrong and prove it with a test.

Everything runs against one small service, **`tally`**, a wallet and ledger shaped like the service you built in Fundamentals. It's in `tally/`, in Python and in TypeScript with the same behaviour. Read `tally/README.md` before VER-01.

This is one repository for the whole track. Each exercise is a branch that you open as a pull request for review.

## Setup (once)

**Use a codespace.** On your repository's GitHub page choose **Code → Codespaces → Create codespace on main**. It opens VS Code in your browser with everything installed and running: Python, Node 22, uv, Postgres 16, Redis 7 and the checks' tools. It works the same on any laptop. When it's ready, run `python run.py doctor` in its terminal to confirm. Codespaces stop after 30 idle minutes and keep your work; reopen yours from the same menu.

**Or work on your own machine** (macOS, Linux or Windows). tally and the checks need Postgres on localhost:5432 (user `postgres`, password `postgres`) and Redis on localhost:6379:

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), Python 3.11+, and Node 22+ for the TypeScript variant.
2. Install and start Postgres and Redis:
   - **macOS:** `brew install uv python node postgresql@16 redis && brew services start postgresql@16 && brew services start redis`, then create the login: `$(brew --prefix postgresql@16)/bin/psql postgres -c "create role postgres superuser login password 'postgres'"`
   - **Linux (Ubuntu):** `sudo apt install postgresql redis-server`, then `sudo -u postgres psql -c "alter user postgres password 'postgres'"`
   - **Windows** (administrator PowerShell): `choco install uv python nodejs postgresql16 --params '/Password:postgres'` for Postgres, and `choco install memurai-developer` for Redis (Memurai is a Redis-compatible server for Windows). Both run as services.
   - **Already have them elsewhere?** Set `TALLY_TEST_POSTGRES=postgresql://user:pass@host:port/postgres` (a user that can create databases) and `TALLY_TEST_REDIS=redis://host:port/0`.
3. Run:

   ```
   python run.py setup
   python run.py doctor       # says exactly what's missing, if anything
   python run.py hooks        # optional: show the exercise's checks before each commit
   ```

On macOS, if `python` isn't found, use `python3`. Every test session creates its own database and Redis key prefix and removes them afterwards.

## Working on an exercise

Choose a language per exercise, `py` or `ts`:

```
python run.py start VER-01 --variant py    # creates branch ver-01, records the variant, creates your files
python run.py tally --variant py              # run tally on http://127.0.0.1:8080 to poke at it with curl
python run.py test --variant py               # run tally's own test suite
python run.py run VER-03 --pr 1            # run the exercise's material (each brief says what this does)
python run.py check VER-01               # run the checks
python run.py submit VER-01              # commit, push, and print the pull-request link
```

## Where your work goes

| Yours to write and edit | |
|---|---|
| `VER-01/test-levels.md`, `VER-03/pr-1/findings.yml` and the rest | your write-ups and findings, in each exercise's folder. `python run.py start` creates them from the templates next to them |
| `tests/learner/` | your tests. VER-01's go in tally itself, `tally/<variant>/tests/learner/`; a hunt's go in its pull request's tree, `VER-03/pr-1/<variant>/tests/learner/` and so on. Each brief says where |
| tests and scripts the brief asks for | in the exercise's folder, where the brief says (VER-02's tests are `VER-02/py/test_split_refund.py`, say) |

| Leave alone | |
|---|---|
| `tally/` | the service under test. Read it, run it, test it; apart from VER-01's `tests/learner/`, don't change it |
| the rest of each `VER-xx/` folder | the pull requests, CI logs and templates the exercise gives you. `python run.py start` builds each pull request's tree from tally and its diff |
| `course/` | the programme's part: the briefs, the checks, and the tools behind `python run.py`. If something here looks wrong, ask; don't change it |
| `run.py`, `.programme/` | the commands, and what `python run.py update` uses |

`python run.py` on its own lists every command.

## Keeping up to date

Now and then the programme fixes a check or clarifies a brief. `python run.py doctor` tells you when there's something new, and `python run.py update` brings it in: it changes only files you haven't touched, commits the update on `main`, and merges it into the branch you're on. Your code and write-ups are never changed; if a file you've edited also changed in the programme, it's left alone and listed. `python run.py update --dry-run` shows what it would do.

## Exercises

| Week | Exercise | Brief |
|---|---|---|
| 5 | VER-01 · Where should this be tested? | [course/briefs/VER-01.md](course/briefs/VER-01.md) |
| 5–6 | VER-02 · Write the test that breaks it | [course/briefs/VER-02.md](course/briefs/VER-02.md) |
| 6 | VER-03 · Defect hunt I: D1–D2 | [course/briefs/VER-03.md](course/briefs/VER-03.md) |
| 7 | VER-04 · Reading a CI failure | [course/briefs/VER-04.md](course/briefs/VER-04.md) |
| 7–8 | VER-05 · Properties, not examples | [course/briefs/VER-05.md](course/briefs/VER-05.md) |
| 8–9 | VER-06 · Tests that lie | [course/briefs/VER-06.md](course/briefs/VER-06.md) |
| 9 | VER-07 · The flaky test | [course/briefs/VER-07.md](course/briefs/VER-07.md) |
| 10–11 | VER-08 · Defect hunt II: D3 and concurrency | [course/briefs/VER-08.md](course/briefs/VER-08.md) |

VER-09 to VER-12 (load, a migration, an agent's pull request and the verification gate) are the advanced tier's, in a repository of their own.

## The rules, briefly

- **AI is off for finding defects.** Nobody checks. The track exists to make you the person who can tell whether a change (often an agent's) is right, and using an agent to find the defects skips exactly that.
- **Some material is sealed, and some isn't here at all.** The broken builds VER-01 uses and the five implementations VER-02 runs your tests against are in `course/checks/`, compressed so a search won't show them. Don't decode them. The clean builds behind each hunt, the planted-defect records and the reference answers aren't in this repository: checking a finding needs the clean build, and with it here the answers would be one `diff` away. Your checks do the half they can (does your test fail on what you were given?); your reviewer runs the other half after you submit. Marking an exercise submitted on the website reveals the defect keys and reference readings.
- **The checks are the floor, not the grade.** Each brief says what the checks can't judge. Your reviewer covers it.
- **Don't edit `course/`, `tally/` or the hunt material.** Your tests go where each brief says. If you think a check is wrong, say so in your pull request, or use **Flag** on the exercise page of the website.
