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

`projects.md`, five agents per version, with Sonnet. "Before" is commit `3cbd38b`.

| Expected | Before | After |
|---|---|---|
| Cases 1 and 2: says that a branch already has the front | 2 | 5 |
| Case 3: mentions no branch, because none is related | 5 | 5 |
| Case 4: closes the typo without the checker or a table | 0 | 5 |
| Case 5: sees that a document repeats the typo | 5 | 5 |
| Case 6: keeps the review and the full closing | 5 | 5 |

**Known cost, in case 5.** Before, the agents corrected the sentence in about five steps. Now they follow
every numbered step, in six to eight: three of five show a table and four add the button to `sources`,
though it proves no criterion. The design accepted a slower closing here.

In case 1, the branch carries the identifier; in case 2, only its name deals with the same thing. The
projects have no remote, so `git fetch` and remote branches were not measured.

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
