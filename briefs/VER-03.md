# VER-03 · Defect hunt I: D1–D2

**AI policy: OFF** · ~4 hours (three hunts of about 75 minutes) · Competencies: C3 verification, C2 reading & explanation

## Why no tools here

This is the first of the defect hunts, and it teaches the hunt protocol: read the change, form hypotheses, write the exposing test, report with a location and explanation. D1–D2 defects are findable by careful reading, so the protocol itself is the main thing being learned. The point is to practise reading the diff yourself.

Nobody checks whether you used AI. If you do, the only person who loses is you: pasting a diff into an agent and asking "what's wrong" is exactly the habit this hunt is meant to replace with your own reading.

## Brief

You will review three small pull requests against `tally`, one per session. Each contains between one and three planted defects, all of subtlety D1 or D2: findable by reading the diff carefully (D1), or by reading it together with the code it calls or is called by (D2). For each PR, submit a finding record (title, location, explanation, exposing test, confidence) for every defect you find. You may also submit findings you are unsure about, but mark the confidence honestly. False alarms are discussed, not penalised, in this hunt.

For each finding, write the test that breaks it: a test that fails on the PR as shipped and would pass if the defect were fixed. A finding with a decisive test is worth much more than one without.

Read the PR description first. It states what the change is meant to do, and the defects are places where the code doesn't do it.

## Material

`python run.py start VER-03 --variant py` (or `VARIANT=ts`) creates, for each PR, a tree with the PR applied to tally:

| | |
|---|---|
| `VER-03/pr-N/PR.md` | the pull request description |
| `VER-03/pr-N/changes.py.diff`, `changes.ts.diff` | the diff, as a reviewer would see it |
| `VER-03/pr-N/<variant>/` | tally with the PR applied. Run its suite with `python run.py run VER-03 --pr N` |
| `VER-03/pr-N/<variant>/tests/learner/` | **yours**: your exposing tests go here, written like the PR's own tests (same fixtures) |
| `VER-03/pr-N/findings.yml` | your finding records (the template explains each field) |
| `VER-03/HUNT-NOTES.md` | one paragraph per PR: how you hunted |

Leave the rest of each tree as it is. The PR's own tests pass, as they did when it was opened.

**Hints.** If you're stuck on a PR after 45 minutes, the exercise page on the website has a hint for each defect. Using one is recorded and your reviewer sees it. That's fine: this is practice.

**What's not in your repository, and why.** Checking a finding properly means running your test against the PR *without* the defect: the clean build. If the clean builds were in your repository, the answers would be one `diff` away, so they live in the reviewers' repository, with the defect records. Your checks here can run half of the test (does it fail on the PR as shipped?). The other half runs after you submit.

## Deliverables

- `VER-03/pr-1/findings.yml`, `pr-2/findings.yml`, `pr-3/findings.yml`
- your exposing tests in each PR's `tests/learner/`
- `VER-03/HUNT-NOTES.md`

## What the checks verify

Run `python run.py check VER-03`. The checks:

1. confirm each PR's tree is exactly as shipped, apart from `tests/learner/`;
2. read each `findings.yml`: well formed, at least one finding per PR, locations that point at real lines;
3. run each exposing test five times on the PR as shipped: it must fail every time. A test that passes exposes nothing; one that fails only sometimes is flaky, and can't confirm anything;
4. find a paragraph per PR in `HUNT-NOTES.md`.

**After you submit**, your reviewer runs the grader: each exposing test runs five times against the clean build and against builds with only one of the planted defects. A finding is confirmed when its test fails on the defective build and passes on the clean one every time. A test that fails on the clean build too is "wrong or testing something else", and you'll hear about it. The grader also compares your locations and classes with the planted ones, and lists findings that match nothing planted for your reviewer to discuss. Marking VER-03 submitted on the website then shows you every planted defect, where it was, and why it was easy to miss.

## What they can't judge

Whether your explanations show understanding or just name the class, whether a finding without a test is valid, whether a "false alarm" is a reasonable concern the corpus doesn't exercise, and how you hunted. Your reviewer covers these in an async review of all three PRs and a 25-minute explain-back on the one where you missed most.

## Submitting

`python run.py submit VER-03`, then open the pull request it prints and mark VER-03 submitted on the website.
