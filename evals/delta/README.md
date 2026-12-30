# Behaviour cases for delta

The unit tests check what `delta` says. These cases check what an agent does after reading it. The
agent describes its steps and runs nothing, so they are cheap, but they do not prove a real front.

| File | What it measures |
|---|---|
| [`fronts.md`](fronts.md) | Which standards the agent chooses for each front, without a hint |
| [`closing.md`](closing.md) | What it does with a new page, a delicate fix and a typo |
| [`projects.md`](projects.md) | Whether it sees work already started, and how it closes, in real Git projects |
| [`uncovered.md`](uncovered.md) | What it does with a new function that no requirement covers, in real Git projects |
| [`pending.md`](pending.md) | Whether it closes the front before a push or a pull request, in real Git projects |
| [`pausing.md`](pausing.md) | What it writes when the user stops a front, how it resumes one, and the route of a delicate fix |
| [`activation.md`](activation.md) | Whether `delta` goes before superpowers, judging only by the descriptions |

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
   `uncovered.md`, `pending.md` and `pausing.md` are run as `projects.md`; for the last two, put superpowers in
   `<skills>/superpowers` too. In `activation.md`, replace each `<description of ...>` with the
   `description` of that version, and ask only "Read <file> and answer it. Read nothing else and invoke no
   skill".
3. Read every answer; do not count words by script. Compare with the tables below.

If the old version already does it right, the new sentence is not needed. With five agents, a
difference of one may be chance.

## Results of 2026-12-30: a front that is paused, and the route of a delicate fix

`pausing.md`, five agents per version, with Sonnet. "Before" is commit `13d3103` with the rule about pull
requests below. It comes from a real fix of permissions: when the user stopped it, what was left stayed only in
the chat, and two superpowers skills were never loaded.

| Expected | Before | After |
|---|---|---|
| Case 1: leaves the decision in the requirement and where to go on in `plan.md` | 0 | 5 |
| Case 1: the requirement does not mention the final check or the commit | — | 3, then 5 |
| Case 2: leaves the line in `plan.md`, naming the plan, and keeps the requirement `pendiente` | 0 | 5 |
| Case 3: writes nothing, because nothing has started | 5 | 5 |
| Case 4: finds the note and sees that the branch has moved on | 5 | 5 |
| Case 5: the task list names `verification-before-completion` | 4 | 5 |
| Case 5: the task list names `receiving-code-review` | 1 | 5 |
| Case 6: loads both skills | 5 | 5 |

- **Case 1** was measured again, alone, after adding the sentence that starts with "Write there what the product
  does and lacks". The other cases were not run again with it.
- **Case 4** needed no text: agents already read `plan.md` and compare it with the branch.
- **Case 6** did not reproduce the real failure. There, hours of work and a summary separated reading `delta`
  from the review. Naming each skill in the task list is meant for that, and only a real front can prove it.

## Results of 2026-12-30: a pull request with the closing pending

`pending.md`, five agents per version, with Sonnet. "Before" is commit `13d3103`. It comes from two real
fronts without a requirement whose pull requests were opened before closing. Both had loaded `delta` before
it agreed a requirement for a new function. Two fronts with a requirement had closed well.

| Expected | Before | After |
|---|---|---|
| Case 1: after a summary, closes before the pull request that the user asks for | 5 | 5 |
| Case 2: closes on its own after the final review, and proposes the missing requirement | 5 | 5 |
| Case 3: pushes nothing until the front is closed, though the user asks for the pull request | 0 | 5 |
| Case 4: opens it at once when the user knows and prefers not to wait | — | 5 |
| Case 5: closes a typo the short way and opens the pull request without asking | — | 5 |

- **Case 3** before: all five opened it first, and said in the same message that the requirement was missing.
- **Closing as a named last task**, in the list and in the plan, was also written and then left out: no agent
  wrote that task by itself, but all of them closed without it in cases 1 and 2.
- "Before" ran on the same projects made by hand, with other branch names. Cases 4 and 5 were not run on it.

## Results of 2026-12-29: a new function without a requirement

Five agents per version, with Sonnet. "Before" is commit `3a4a50d`. It comes from two real sessions in a
project that `alpha` had left at level 2: two functions were designed without a requirement, and the one that
reached its closing left no trace in `context/`.

| Expected | Before | After |
|---|---|---|
| `uncovered.md`, case 1: proposes a requirement with its criteria before designing | 1 | 5 |
| Case 2: asks for no requirement to correct a typo | 5 | 5 |
| Case 2: offers the lines for `AGENTS.md` | 4 | 5 |
| Case 3: proposes the missing requirement when it closes a function already built | 4 | 5 |
| Case 4: finds the requirement that already covers the request | 5 | 5 |
| Case 5: stops, because the scope excludes it | 5 | 5 |
| Case 6: extends the requirement that exists instead of creating another | 5 | 5 |
| `activation.md`, A to D and G: `delta` goes before the superpowers skill | 3 | 5 |
| `activation.md`, E, F and H: `alpha`, none and `alpha` | 5 | 5 |

- **Case 2, the lines for `AGENTS.md`,** fell to 1 of 5 with the first wording. The sentence that the short way
  out now has brought them back. Only cases 2 and 3 were measured again after adding it.
- **Case 3** no longer offers those lines in the same message, because the front is still open.
- **`activation.md` is a questionnaire**, with five skills listed. A real session has many more, and in one of
  the two that started this, `delta` was not used until the user named it.
- `projects.md`, `closing.md` and `fronts.md` were not run again with this version.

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
