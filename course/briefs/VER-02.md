# VER-02 · Write the test that breaks it

**AI policy: OFF** · ~5 hours · Competencies: C3 verification, C1 mental models

## Why no tools here

Confirmation tests are written by people hoping the code works. Breaking tests are written by people trying to find out. The second habit is what verification needs, and it can be practised: list the ways a function could be wrong, then build the input that would show it. Asking an agent for "edge cases" gives you a generic list. Building the specific case comes from reasoning about this code, and that reasoning is what we want you to practise.

Nobody checks whether you used AI. If you do, the only person who loses is you.

## Brief

`tally` has a new function, `split_refund(amount, parts, currency)` (`splitRefund` in TypeScript), which splits a refund into `parts` instalments. It is used when a merchant refunds in stages. Its docstring says:

> Returns a list of `parts` amounts, in minor units, whose sum equals `amount`; no part differs from another by more than one minor unit; negative or zero `parts` raises `ValueError` (`RangeError` in TypeScript).

Write the smallest set of tests that would convince a sceptical colleague that this function is correct. For each test, write one line saying what wrong implementation it would catch. Then run your tests against five sealed implementations (some correct, some not) and explain each result.

Test what the docstring promises, and only that. If you find yourself asserting something it doesn't say, write down the assumption.

## Material

`python run.py start VER-02 --variant py` (or `VARIANT=ts`) creates your test file and `VER-02/results.md`.

| | Python | TypeScript |
|---|---|---|
| the function | `tally/py/tally/money.py` | `tally/ts/src/money.ts` |
| your tests | `VER-02/py/test_split_refund.py` | `VER-02/ts/splitRefund.test.ts` |
| import it through | `from subject import split_refund` | `import { splitRefund } from "./subject.ts"` |

Run your tests against tally's implementation with `python run.py run VER-02`. Leave `subject.py` / `subject.ts` alone: they let the checks swap in other implementations.

**The five sealed implementations** live in `course/checks/ver02/variants.sealed`, compressed so they don't turn up when you search the repository. The checks unpack them into a temporary directory and run your tests against each, as V1 to V5. Don't decode the file. The exercise is to work out, from which of your tests fail, what each one does wrong. That's the skill.

## Deliverables

- your test file, every test with a `would catch:` comment (in the test or just above it)
- `VER-02/results.md`: for V1 to V5, which tests failed and what that tells you (is it wrong? is your test?), and a reflection

## What the checks verify

Run `python run.py check VER-02`. The checks:

1. find at least two tests, each with a `would catch:` comment;
2. run them against tally's own `split_refund`: they must pass;
3. run them against V1 to V5 and print the **kill matrix** (also written to `VER-02/KILL-MATRIX.md`). Every implementation that breaks a promise in the docstring must fail at least one of your tests, and no test may fail on an implementation that keeps every promise. The checks tell you how many of each kind there are, not which is which;
4. find a few sentences of yours for each of V1 to V5 and the reflection in `results.md`.

## What they can't judge

Whether your set is the smallest convincing one, whether each `would catch:` line is true of its test, whether your explanations of V1 to V5 are right, and what the docstring leaves unsaid. Your reviewer covers these, with a 20-minute explain-back.

## Submitting

`python run.py submit VER-02`, then open the pull request it prints and mark VER-02 submitted on the website. That reveals what each of V1 to V5 does.
