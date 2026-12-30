# Behaviour cases for delta

The unit tests check what `delta` says. These cases check what an agent does after reading it. The
agent describes its steps and runs nothing, so they are cheap, but they do not prove a real front.

| File | What it measures |
|---|---|
| [`fronts.md`](fronts.md) | Which standards the agent chooses for each front, without a hint |
| [`closing.md`](closing.md) | What it does with a new page, a delicate fix and a typo |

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
3. Read every answer; do not count words by script. Compare with the tables below.

If the old version already does it right, the new sentence is not needed. With five agents, a
difference of one may be chance.

## Results of 2026-12-29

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
