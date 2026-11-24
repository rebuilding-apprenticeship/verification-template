# VER-02 checks

Run with `python run.py check VER-02`.

| Check | What it verifies |
|---|---|
| `test_tests_exist_and_say_what_they_catch` | at least two tests, each with a `would catch:` comment in it or just above it |
| `test_tests_pass_on_tally` | your tests pass against tally's own `split_refund` |
| `test_kill_matrix` | your tests run against five sealed implementations (V1–V5). Each one that breaks a docstring promise fails at least one test; no test fails on one that keeps every promise. The matrix is printed and written to `VER-02/KILL-MATRIX.md` |
| `test_results_explain_each_variant` | `results.md` has a few sentences of yours for V1–V5 and the reflection |

The implementations are in `variants.sealed`, compressed so they don't show up in a search; the checks unpack them into a temporary directory. Which ones are correct is part of the same sealed file. Don't decode it: the exercise is working that out from your tests' results.

**Cannot judge:** whether your set is minimal, whether each `would catch:` line is true of its test, and whether your explanations are right.
