# VER-05 checks

Run with `python run.py check VER-05`. No services needed.

| Check | What it verifies |
|---|---|
| `test_property_files` | a property file per component, each with at least two properties (`@given` / `fc.assert`) |
| `test_properties_pass_on_a_correct_build` | every property passes on a build that keeps the whole contract (sealed in `builds.sealed`) |
| `test_each_component_fails_on_the_build_under_test` | for each component, at least one property fails on the build `python run.py run VER-05` uses |
| `test_properties_are_not_vacuous[weak-empty, weak-identity]` | each component's properties also fail on a build that returns nothing, and on one that returns its input |
| `test_properties_md` | `properties.md`: two properties per component with reasons, the shrunk counterexample explained, a reflection |

The builds are sealed in `builds.sealed`, compressed so they don't show up in a search. Don't decode them: the exercise is to find the defects from the contract, through properties.

Runs are deterministic: Hypothesis is derandomised (`VER-05/py/conftest.py`) and fast-check uses a fixed seed (`VER-05/ts/subject.ts`), so a property that fails, fails every time.

**Cannot judge:** whether a property is meaningful or restates the implementation, whether your generators target the risky inputs, and whether your explanations of the counterexamples are right.
