# VER-04 · Reading a CI failure

**AI policy: OFF** · ~4 hours · Competencies: C3 verification, C2 reading & explanation, C6 communication

## Why no tools here

Engineers lose hours to failures they misread: they fix the symptom, re-run until green, or blame the infrastructure. Reading a failure carefully is a teachable skill. Pasting a stack trace into an agent gets you a plausible guess. You need to be able to tell when the guess is wrong.

Nobody checks whether you used AI. If you do, the only person who loses is you.

## Brief

`VER-04/bundles/` holds eight CI failures from `tally`'s build history, each with the full log, the diff that triggered it, and the previous green build's log. For each one:

1. classify it: **real defect in the change**, **real defect elsewhere, exposed by the change**, **test defect**, **environment defect**, or **unknown**;
2. quote the specific lines of evidence that support your classification;
3. say what you would do next, and what result would change your mind.

Do not fix anything yet. Then pick the two you are least sure about and run the experiments you proposed.

"Flaky, re-run" is not a classification. "Unknown" is, if you say what would resolve it.

## Material

`python run.py start VER-04 --variant py` (or `VARIANT=ts`) creates `VER-04/ci-triage.md`. Each bundle has both languages; read the one you chose. `VER-04/bundles/README.md` lists the files.

`python run.py run VER-04 --bundle 3` rebuilds that failure's commit (tally 1.0 plus its diff) in `repro/` and runs its test suite on your machine; `REPEAT=20` runs it twenty times and counts the passes. You can edit the code under `repro/` freely for your experiments: it's rebuilt each time you run it.

## Deliverables

- `VER-04/ci-triage.md`: eight entries (classification, evidence, next step, what would change your mind), notes on your two experiments, and a reflection

## What the checks verify

Run `python run.py check VER-04`. The checks:

1. find the eight entries, each with one of the five classifications and the other three parts in your words;
2. find, in each entry's evidence, at least one quoted line that appears word for word in that failure's bundle (put quotes in `backticks` or a `>` block quote);
3. find two experiments, with what you ran and what happened;
4. find a reflection.

## What they can't judge

Whether your classifications are right: they're compared with the reference after you submit, and the result goes to your reviewer, not into a pass or fail. Also whether the evidence you quoted supports your reading, whether your next steps are real experiments, and whether a PR author could act on each entry. Your reviewer covers these, with a 20-minute explain-back on the ambiguous case. Marking VER-04 submitted on the website shows you the reference reading of every failure.

## Submitting

`python run.py submit VER-04`, then open the pull request it prints and mark VER-04 submitted on the website.
