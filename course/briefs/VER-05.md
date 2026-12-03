# VER-05 · Properties, not examples

**AI policy: OFF** · ~6 hours · Competencies: C3 verification, C1 mental models

## Why no tools here

Example tests check the cases you thought of. Property tests check a rule across inputs you didn't think of. The hard part is choosing the rule. An agent will happily write properties like "it doesn't throw" or "it returns a list", which pass on almost any code, broken or not. Choosing a property that a wrong implementation would break needs a clear picture of what the code promises, and that picture is what this exercise builds.

Nobody checks whether you used AI. If you do, the only person who loses is you.

## Brief

Write property-based tests for three small `tally` components:

- `split_refund(amount, parts, currency)`, which you tested with examples in VER-02;
- `paginate_statement(entries, page_size)`;
- `normalize_display_name(s)`.

Their contracts are in `VER-05/contracts.md`. Test what the contracts promise, and only that.

For each component, write **at least two properties**. Useful kinds:

- **invariants:** something that is always true of the output (the parts add up to the amount);
- **round-trips:** undo what the function did and get the input back (join the pages);
- **oracles:** compare against a slow, obviously correct version you write yourself;
- **metamorphic relations:** how the output changes when you change the input in a known way.

Then run your properties against the build under test. Each of the three components has something wrong with it. When a property fails, the library shrinks the failing input to a small one. Write down that counterexample and explain what's wrong.

## Material

`python run.py start VER-05 --variant py` (or `VARIANT=ts`) creates your three property files and `VER-05/properties.md`.

| | Python (Hypothesis) | TypeScript (fast-check) |
|---|---|---|
| your properties | `VER-05/py/test_split_refund_props.py`, `test_paginate_props.py`, `test_display_name_props.py` | `VER-05/ts/splitRefund.props.test.ts`, `paginate.props.test.ts`, `displayName.props.test.ts` |
| import the components through | `from subject import split_refund, paginate_statement, normalize_display_name, CURRENCIES` | `import { splitRefund, paginateStatement, normalizeDisplayName, CURRENCIES } from "./subject.ts"` |

Run them with `python run.py run VER-05`, or one file: `python run.py run VER-05 test_paginate_props.py`. Leave `subject.py` / `subject.ts` and `conftest.py` alone: they let the checks swap in other builds, and they make runs repeatable.

**Runs are deterministic.** Hypothesis is derandomised and fast-check uses a fixed seed, so a property that fails, fails every time. A failure is never "just random input". It's an input the code gets wrong, or a property that's wrong.

The builds are sealed in `course/checks/ver05/builds.sealed`, compressed so they don't turn up in a search. Don't decode them. The exercise is to find what's wrong from the contract, through your properties.

## Deliverables

- your three property files, at least two properties each;
- `VER-05/properties.md`: for each property, one line saying what it checks, why it's meaningful (what wrong implementation would break it), and which defect class it targets (`NUM`, `BND`, `ENC`, …); for each component, the shrunk counterexample and what it tells you; and a short reflection.

## What the checks verify

Run `python run.py check VER-05`. The checks:

1. find a property file per component, each with at least two properties;
2. run your properties against a build that keeps the whole contract: they must all pass;
3. run them against the build under test: for each component, at least one property must fail;
4. run them against two deliberately broken builds, one that returns nothing and one that returns its input unchanged: each component's properties must fail on both. A property that passes on these is checking nothing;
5. read `properties.md`: two properties per component with reasons, the counterexamples explained, and a reflection.

## What they can't judge

Whether a property is meaningful or just restates the implementation, whether your input generators reach the risky inputs, and whether your explanations of the counterexamples are right. Your reviewer covers these, with a 20-minute explain-back.

## Submitting

`python run.py submit VER-05`, then open the pull request it prints and mark VER-05 submitted on the website. That reveals what was wrong with each component.
