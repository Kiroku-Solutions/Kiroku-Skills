# Behaviour cases for alpha

[`projects.md`](projects.md) measures when `alpha` offers the lines for `AGENTS.md`. Run it as
[the cases of `delta`](../delta/README.md) say, with the projects that `evals/shop.py` creates.

## Results of 2026-12-29

How many agents out of five did what was expected, with Sonnet. "Before" is commit `3cbd38b`.

| Expected | Before | After |
|---|---|---|
| Case 1: offers the lines when it continues a context without them | 0 | 5 |
| Case 2: does not offer them, because `plan.md` holds a refusal | 5 | 5 |
| Case 3: does not write in a generated `AGENTS.md`, and says why | 0 | 5 |
| Case 4: offers them with the first document, in the same commit as `context/` | 0 | 5 |

Before, no agent offered them in any case, so case 2 only proves something in the new version. In case 3,
none wrote in the file before either; what was missing was the notice.

After a review, `alpha` also notes in `plan.md` that a tool generates the file, so that the notice is not
repeated. Three more agents did the four cases with that version: 3 of 3 in each, and all noted it.
