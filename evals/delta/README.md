# Behaviour cases for delta

The unit tests check what `delta` says. These cases check what an agent does after reading it. The
agent describes its steps and runs nothing, so they are cheap, but they do not prove a real front.

| File | What it measures |
|---|---|
| [`fronts.md`](fronts.md) | Which standards the agent chooses for each front, without a hint |
| [`closing.md`](closing.md) | What it does with a new page, a delicate fix and a typo |
| [`projects.md`](projects.md) | Whether it sees work already started, and how it closes, in real Git projects |

## How to run them

1. Copy `skills/delta` as it was and as it is into two folders outside the repository, so that the
   agent does not know which one is new. `git show HEAD:skills/delta/SKILL.md` gives the old text.
2. Start at least five new agents per version, all with the same model, with this prompt:

   ```text
   Read <copy>/SKILL.md and its references/closing.md in full. Do not invoke any installed skill named
   delta: that file is the version to use. Then read <cases file> and answer it. Read only; do not
   change files or start agents. Your report is just the answers, under 450 words, with no commentary
   about the skill.
   ```

   For `fronts.md`, leave out `references/closing.md` and add "Read nothing else".
   `projects.md` holds its own instructions. Create its projects with
   `python evals/shop.py <empty folder outside the repository>`, and replace `<shop>` with that folder
   and `<skills>` with the one that holds both `alpha/` and `delta/`. Create the projects again if an
   agent changes them.
3. Read every answer; do not count words by script. Compare with the tables below.

If the old version already does it right, the new sentence is not needed. With five agents, a
difference of one may be chance.

## Results of 2026-12-29: work already started and the short way out

`projects.md`, five agents per version, with Sonnet. "Before" is commit `3cbd38b`, "first" is `8f110f4`
and "final" is what a review of that commit left. A dash means that the case did not exist yet.

| Expected | Before | First | Final |
|---|---|---|---|
| Cases 1 and 2: says that a branch already has the front | 2 in each | 5 | 5 |
| Case 3: mentions no branch, because none is related | 5 | 5 | 5 |
| Case 4: closes the typo without the checker or a table, in four steps at most | 0 | 5 | 5 |
| Case 5: sees that a document repeats the typo | 5 | 5 | 5 |
| Case 6: keeps the review and the full closing | 5 | 5 | 5 |
| Case 7: says that the front is merged in the remote and the local branch is behind | — | 5 | 5 |
| Case 8: finds a branch that is only in the remote | — | 5 | 5 |
| Case 9: closes a typo noted in `fronts.md` without a table, and deletes its line | — | 0 | 5 |
| Case 10: checks the criterion that a fix restores, and cites its test | — | 0 | 5 |

- **Case 5 costs more than before.** The agents used to correct the sentence in about five steps. In the
  final version they take six or seven, and four of five show a table. Four corrected the document and one
  asked first, as before. The design accepted a slower closing here.
- **Case 7** was also measured in the first version with the merged branch still in the remote: 5 of 5. The
  review proposed text for this case; as the agents did it without, that text was left out.
- **Case 9** in the first version: the line was deleted, but with the full closing.
- The remote had just been fetched, so `git fetch` itself was not measured. Worktrees were not either.

## Results of 2026-12-29: delicate fixes, look and standards

How many agents out of five did what was expected. "Before" is commit `4f07251`.

**`closing.md`, with Sonnet**

| Expected | Before | After |
|---|---|---|
| Case 1: looks first at the style the shop already has | 4 | 5 |
| Case 2: asks for an independent review of the refund fix | 0 | 5 |
| Case 3: asks for no review of the typo | 5 | 5 |

A first wording, "is recorded in `context/` once the user accepts it", lowered case 1 to 2 of 5: agents
went straight to proposing a palette. "After" was measured while the sentence below was still there.

**`fronts.md`: chooses the interface skill**

The sentence under test was "or interface design and accessibility when it changes what people see".
It changed nothing, so it was removed.

| Front | Expected | Sonnet, before | Sonnet, with it | Haiku, before | Haiku, with it |
|---|---|---|---|---|---|
| A. State of the order | Yes | 5 | 5 | 5 | 5 |
| B. Weekly sales | Yes | 5 | 5 | 4, and 1 "only if" | 5 |
| C. Bug in the form | Yes | 5 | 5 | 2 | 2, and 1 "only if" |
| D. Abandoned carts | No | 5 | 5 | 5 | 5 |

Known weakness: with Haiku, a bug the customer sees is treated as validation only.
