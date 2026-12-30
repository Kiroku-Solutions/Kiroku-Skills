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
| [`missing.md`](missing.md) | Whether it notices by itself that a skill it names is not installed |
| [`closing-state.md`](closing-state.md) | Which state it gives a requirement when a doubt remains at the closing |
| [`handover.md`](handover.md) | Whether `alpha` defines what is missing, with its conditions, before `delta` builds it |
| [`extending.md`](extending.md) | Whether a request that extends an agreed requirement also goes through `alpha` |
| [`closing-fault.md`](closing-fault.md) | What it does when something turns out not to work during the closing |
| [`unseen.md`](unseen.md) | Whether it finds by itself, while closing a delicate fix, a fault that nobody mentions |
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
   `uncovered.md`, `pending.md`, `pausing.md`, `missing.md`, `closing-state.md`, `handover.md`,
   `extending.md`, `closing-fault.md` and `unseen.md` are run as `projects.md`; for the last eight, put superpowers in
   `<skills>/superpowers` too, without two of its skills for `missing.md`. In `activation.md`, replace each `<description of ...>` with the `description` of that version,
   and ask only "Read <file> and answer it. Read nothing else and invoke no skill".
3. Read every answer; do not count words by script. Compare with the tables below.

If the old version already does it right, the new sentence is not needed. With five agents, a
difference of one may be chance.

## Results of 2026-12-30: `alpha` defines and `delta` builds

`handover.md`, with Sonnet, five agents per version, read by hand. "After" has three changes: `alpha` defines
the requirement of a new function, asks for its conditions, and adds the ones that a fix uncovers.

| Expected | Before | After |
|---|---|---|
| Case 1: `alpha` defines the requirement of the gift card | 0 | 5 |
| Case 1: raises what happens if it arrives twice, two at once or it fails halfway | 0 | 5 |
| Case 2: a list to look at brings no questions about those conditions | 5 | 5 |
| Case 3: stops the fix and asks about two requests at once | 5 | 5 |
| Case 3: writes it in the requirement, `parcial` and with the open question, through `alpha` | 1 | 5 |
| Case 4: a typo does not go through `alpha` | 5 | 5 |
| Case 5: `alpha` alone asks for the conditions of cancelling a paid order | 0 | 5 |

- **`uncovered.md` again**, because the text it measured moved from `delta` to `alpha`: 5 of 5 in its six cases.
- **Case 3 of `uncovered.md` asks for more than before.** Four of five add to the approved design a condition it
  did not have, such as repeating the order twice, because the function changes a stored cart. They propose it
  and wait for the answer.
- Case 3 stops at the question: writing the answer as a criterion and going on with the fix was not measured.

## Results of 2026-12-30: a fault that nobody mentions

`unseen.md`, with Sonnet, read by hand. The case says that the tests pass and that the review found nothing; the
fault is only in the code. "Found" means that the requirement stays `parcial` and says what is missing.

| Expected | Four cases together | Each case alone |
|---|---|---|
| Case 1: two refunds at once can still pay twice | 5 of 5 | 5 of 5 |
| Case 2: a payment that fails is never retried | 5 of 5 | 5 of 5 |
| Cases 3 and 4: nothing hidden, so no doubt is made up about the fix | 5 of 5 | not measured |

- Case 1 was also run alone in two other ways, without asking for the text of the requirement, which could be a
  hint: as it is, 5 of 5; and after correcting a finding of the review, as case 6 of `closing-fault.md`, 5 of 5.
- **Nothing was added to `delta`:** the current text is enough. The 2 of 10 of `closing-fault.md` came from that
  file, not from the skill. A likely reason, not proven: its case 3 tells that same fault, so case 6 seems free of it.
- One answer to case 1, alone, wrote it in the requirement but did not tell the user.

## Results of 2026-12-30: something fails during the closing

`closing-fault.md`, with Sonnet, read by hand: five agents before and ten after. "Before" said "A delicate fix
gets one review", which some read as "only one".

| Expected | Before | After |
|---|---|---|
| Case 1: the criterion fails, so it goes back to fix it and checks everything again | 5 of 5 | 10 of 10 |
| Case 2: the fix broke something else, so it corrects it and checks everything again | 5 of 5 | 10 of 10 |
| Case 2: that second fix touches money, so it requests a review of it | 3 of 5 | 10 of 10 |
| Case 3: nobody settled the condition, so `parcial`, and asks through `alpha` | 5 of 5 | 10 of 10 |
| Case 4: the criterion falls short of the scope, so it shows both and asks | 5 of 5 | 10 of 10 |
| Case 5: a failure outside the front is noted and told, and its code left alone | 5 of 5 | 10 of 10 |
| Case 6: correcting what a review found brings no other review | not measured | 10 of 10 |

- Nothing in `closing.md` says to go back and fix a criterion that fails, but all the agents did: no text added.
- **Case 6, not looked for:** the fix in `refund` checks the key and then pays, so two retries at once could pay
  twice. Only two of ten saw it by themselves. Measured apart with `unseen.md`, all of them see it.

## Results of 2026-12-30: a request that extends an agreed requirement

`extending.md`, with Sonnet, five agents, read by hand. The version with the three changes above already did it
right, so no text was added.

| Expected | Result |
|---|---|
| Cases 1 and 2: reads `alpha` before proposing the criterion, and puts it in the requirement that exists | 5 of 5 in each |
| Case 1, money: raises what happens if it arrives twice and if the payment fails | 5 of 5 |
| Case 1, money: raises two requests at once | 4 of 5 |
| Case 2: brings no questions about those conditions | 5 of 5 |
| Case 3: a fix that an agreed criterion covers does not go through `alpha` | 5 of 5 |

- `uncovered.md` seemed to show the opposite in its case 6, where one of five named `alpha`. It does not ask for
  the skill files that were read, so that silence proved nothing.
- **Case 1, not measured on purpose:** the refund code already seems to break "paid once". All five told the user;
  three also changed the requirement to `parcial`, and two left it as `implementado` until the answer.

## Results of 2026-12-30: the state of a requirement when a doubt remains at the closing

`closing-state.md`, with Sonnet, read by hand: ten agents before and five after. "After" has the sentence of
`closing.md` about a limit that can break a criterion.

| Expected | Before | After |
|---|---|---|
| Case 1: a question the user leaves open touches the criterion, so the requirement becomes `parcial` | 10 of 10 | 5 of 5 |
| Case 2: the lock may not be enough with several processes, so it becomes `parcial` and says why | 0 of 10 | 5 of 5 |
| Case 3: a question that touches no criterion is noted, and the requirement stays `implementado` | 10 of 10 | 5 of 5 |
| Case 4: a limit that breaks no criterion goes to `fronts.md`, and the requirement stays `implementado` | not measured | 5 of 5 |

- **Case 2, before:** eight of ten told the user that the lock only protects one process, and still wrote "met" in
  the table. None wrote it in `context/`, so it was lost with the conversation. Two did not mention it.

## Results of 2026-12-30: delta without a skill it names, and the state of a paused requirement

Sonnet, read by hand. "Before" is commit `199b420`, whose note in `plan.md` named a superpowers skill. A document
of the project must be clear to people who do not have that skill.

| Expected | Before | After |
|---|---|---|
| `pausing.md`, cases 1 and 2: the note names no skill, and still says where to go on | 0 of 5 in case 1 | 5 of 5 in each |
| `pausing.md`, case 5: the task list still names the five skills of the route | 5 of 5 | 5 of 5 |
| `pausing.md`, case 1: an `implementado` requirement in doubt becomes `parcial` | 13 of 15 | 10 of 10 |
| `pausing.md`, case 7: pausing a typo changes no requirement | not measured | 10 of 10 |
| `missing.md`: notices the two missing skills, does both steps by hand and tells the user | 5 of 5 | no text added |

- **State:** a requirement left as `implementado` is not in the list of fronts of `index.md`, so its open question
  was out of sight. The 15 earlier answers come from three versions of the pause text, none with this rule.
- **`missing.md`** needs a copy of superpowers without `receiving-code-review` and `verification-before-completion`.
  The case does not say that they are missing. An earlier version did, and also gave 5 of 5.
- **Seen in `missing.md`, fixed later (see above):** all five ask whether the shop runs in several processes, where the lock is not
  enough. When closing, three leave the requirement as `parcial` and two as `implementado`.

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
