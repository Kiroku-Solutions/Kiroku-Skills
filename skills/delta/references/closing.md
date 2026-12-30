# Closing a front

States and sources are facts you have checked, so change them without asking and say so. Anything that
changes the **meaning** of a document needs the user's yes.

## The short way out

For a change that touches nothing a criterion covers, such as a typo, a colour or a comment. A fix that
makes a criterion true again, and any delicate fix, follow the numbered steps. A new function never closes
this way, even when no criterion covers it.

1. Run the test of the change. If it has none, say how you checked it.
2. Search `context/` for the path of each file you touched, for the old text or value, and for what you
   changed by its name.
3. If the change was a line in `fronts.md`, delete it and run the checker with `--write-index`. This is
   the only case that needs the checker.
4. If everything the documents say is still true, stop here: say what changed and offer the commit.
   Leave out the table, the states and the sources.
   If section 7 of `SKILL.md` says to offer the lines for `AGENTS.md`, do it in the last sentence.

If a document is no longer true, follow the numbered steps, in order, as for any other change.

## 1. Check every criterion

**If a new function has no requirement**, propose it now, as section 2 of `SKILL.md` says, with the
criteria of the approved design. Check them and show the table in that same message. The front stays open
in `context/` until the user answers: with a yes, `alpha` records it and you follow the next steps; with a
no, say that only the design describes it.

List the criteria of the requirement **and those of the stories that detail it**, which name it in
`related`. When a story serves several requirements, count only its criteria about this one. Run the
check of each one now, and show the table:

| Criterion | Test or check | Result |
|---|---|---|
| Rejects an order for an unknown shop | `tests/test_api.py::test_unknown_shop` | Met |
| The customer sees what is missing | By hand: sent the form without a phone | Met |
| The shop sees a clear notice | `tests/test_api.py::test_notice` | Partly: the page is missing |
| The shop hears a sound | — | Not met: not built |

Read each criterion literally and compare it with what the test asserts. If the test only covers half
of it, or the person in the criterion cannot see the result yet because its screen does not exist,
write "partly" and what is missing. It does not count as met. A criterion you could not check is
"not checked".

A limit you would tell the user about, and that can break a criterion, makes it "partly": write it in the
requirement, not only in the message.

**A non-functional requirement** has no list of criteria: it is closed by the criterion agreed with
the user, written under "Cómo se comprueba" ("How it is checked"). Run that check in the agreed
conditions and put the figure you got in the table, next to the one in "Medida" ("Measure"). If no
criterion was agreed, propose one and wait for the answer; never decide it yourself, not even when
the figure looks good. If the check cannot run here, such as one that needs production or a month of
use, say so and leave it as "not checked".

For a small fix, list the criteria the fix touches in full and the rest in one line with their known
state.

## 2. Update the state

- `implementado` needs all of them met, including the ones of the stories. In a non-functional
  requirement, it needs the closing criterion agreed with the user to be met.
- Otherwise `parcial`, and the document says which are missing.
- Correct any sentence that described the old behaviour, such as "today this fails".
- If `plan.md` repeats the state of this requirement, remove it there: the document holds it.

Stories have no state of their own.

## 3. Cite the evidence

Add to `sources` the code and the test that prove the requirement:

- `commit:` with the hash that contains them, when they are committed. Commit the code first, then
  the documents, because a commit cannot cite itself.
- `date:` with today's date, when they are not. The checker will say when they can become a commit.

Replace the old reference to the same file; do not leave both. If the work is uncommitted and the
project allows commits, offer one now: it saves reviewing the same files later.

## 4. Review the other documents

Search `context/` for the path of each file this front modified. Do not rely on the checker alone: it
reports `changed since` and `is committed now`, but says nothing about a source cited by `date`
while its file has uncommitted changes. Read each document that cites one of those files, even if it
is about something else, and the change:

- **No longer true:** if it only describes the present, such as "this does not exist yet", correct it
  and say so. If it says what was agreed, correct it with the user.
- **Still true, and the code is committed:** cite the new commit.
- **Still true, but the code is not committed:** leave the reference alone. Whoever catches up after
  the commit will update it once, instead of touching every document twice.

Once committed, finish with none of those warnings left from your change. Otherwise, tell the user
that they remain and that you reviewed them. The ones that were there before are not yours: say how
many there are. If a commit no longer exists because history was rewritten, find the
current one for that file, check it in the same way and cite it.

## 5. Look for wider effects

Does the change remove a limitation, add or upgrade a technology, or go against a decision? Propose
the correction to the user. A decision that is hard to reverse becomes an ADR, with `alpha`.

Read the design of this front too, if there is one. Whatever still holds and is only there goes, with
the user, to an ADR or to the conventions of its technology. What was left undone goes to the
requirement or to `fronts.md`.

## 6. Tidy the list and the index

- If the front was a line in `fronts.md`, delete it: Git and the tests keep the history.
- Delete the line of the front under `## En curso` in `plan.md`, if it was paused.
- If you found something outside the front, check that it is noted, once:

  ```markdown
  - [ ] 2026-12-28 · error · The weekly average fails when there are no orders · importante
  ```

  Date, type (`error`, `deuda` or `operación`), what happens, and priority (`imprescindible`,
  `importante` or `deseable`). In an English project, `error`, `debt`, `operation`, `essential`,
  `important` and `desirable`.
- Run the checker with `--write-index`. It must end with 0 errors. Never remove a correct reference
  to get there.

## 7. Tell the user and hand over

Say what works now, show the table, and list what changed in `context/` and what you noted for
later. Then:

- **On a branch with commits:** commit the documents in it and continue with
  `superpowers:finishing-a-development-branch`. A squash or a rebase changes the hashes you cited; if
  the user chooses one, cite the new ones afterwards.
- **Uncommitted:** say so and offer the commit, unless the user already said no.

**The design and the plan of this front** have done their job when the requirement ends `implementado`,
and left in the project they may mislead the next agent. Ask what to do with them: keep them, delete
them or back them up first. Whoever works on the project decides; do not require a commit, and delete
nothing without a yes. So that they can decide, look first and tell them:

- Whether Git holds a copy of each one: `git ls-tree --name-only HEAD -- <file>` shows the file and
  `git status --short -- <file>` shows nothing. If not, say that deleting it is final.
- That a squash would leave them out of the history, if they are only in this branch.
- What still names them: search the project for their path, and fix it if they go.

Ask about the ones of this front only. Do not ask while it is `parcial`, because they are still needed,
nor when the front had neither. Older ones are cleaned up with `alpha`.

Propose the next front, or stopping, in one sentence.

A person can publish `context/` to Gakusha after merging into the reference branch, with
`publish_context.py` of `alpha`; mention it, and never run it yourself.
