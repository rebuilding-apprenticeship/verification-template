# VER-04 checks

Run with `python run.py check VER-04`.

| Check | What it verifies |
|---|---|
| `test_eight_entries_complete` | eight `## Failure N` sections, each with a classification from the brief and the evidence, next step and "what would change my mind" in your words |
| `test_evidence_is_quoted_from_the_bundle` | each entry quotes (in `backticks` or a `>` block) at least one line of 12+ characters that appears word for word in that bundle's log, previous green log, diff or build.json, for your variant |
| `test_two_experiments` | `## Experiments` has two `### Failure N` parts with what you ran and what happened |
| `test_reflection` | there's a reflection |

**Not here:** your classifications aren't compared with the reference in your repository (with five possible answers, any hidden key could be guessed). Your reviewer's grader compares them after you submit, and the result is discussion material, not a pass or fail.

**Cannot judge:** whether the quoted evidence supports your reading, whether your next steps are real experiments, and whether a PR author could act on each entry.
