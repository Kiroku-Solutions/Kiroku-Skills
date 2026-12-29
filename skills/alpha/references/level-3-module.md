# Level 3: module

Settles what one module must do. Levels 3 and 4 are walked module by module: the user picks one,
and the others can wait or never be detailed. Write its name in `module` in `plan.md`.

Each requirement is `functional-requirement/RF-001-<slug>.md`, from `assets/templates/rf.md`.
Numbers run through the whole project, not per module.

## The list

1. Settle first what `plan.md` keeps for this module: inconsistencies and points to confirm.
2. In an existing project, read the code and tests of this module now, in full. Until here you had
   only sampled it. New contradictions are asked like any others.
3. Propose the complete list as a table: title, priority and state. Include what the scope promises
   and the code lacks, and mark what the code does and nobody asked for.
4. Ask what is missing, what is left over and which priorities change. Save the agreed list in
   `plan.md` under `## Por desarrollar`, one line each:

   ```markdown
   - [ ] Reject an order with its reason · orders · importante · pendiente
   ```

   The checker reads those lines and shows them in the index as work to do, so keep the four
   fields. When you write the document of one, delete its line: from then on its state lives in the
   document, and a second copy would end up saying something else.

A good title says what the system does: "Reject an order with its reason", not "Order management".
If it needs an "and", it is probably two. If it only makes sense inside another, it is a criterion
of that one.

Priorities are `imprescindible` (without it the project does not fulfil its purpose), `importante`
and `deseable`. If everything is essential, ask what they would drop to meet the deadline.

## The detail

Develop **at most five per round**, starting with the essential ones, and let the user see them
before the next round. Five can be reviewed with attention; twenty are approved unread.

- **What it must do**, in one or two sentences, without saying how it is built. Technology belongs
  to level 2.
- **Criteria** that check the general rule: situation, action and observable result. Two or three
  are usually enough; the particular cases go in the stories.
- **State:** `implementado` with the code or test that proves it in `sources`; `parcial` when it
  does only a part, saying which is missing; `pendiente` when there is nothing.
  Code that breaks one of the criteria makes it `parcial` too, even if the rest works.
- **`topics`** carries the module. `related` names a quality or decision only if this requirement
  rests on it.

The criterion says what **must** happen. If the code does something else, do not lower the
criterion to match it or assume a defect: show the difference and ask which one is right.

When the user has not said what should happen in a situation, propose the behaviour and ask. A
criterion you made up looks exactly like an agreed one once it is written.

## Additional documents

While reading a module, things appear that are not requirements. At the end of the module, propose
the ones worth keeping, with the reason, and write only those approved:

| What you found | Kind |
|---|---|
| A rule of the business that several requirements share | `business-rule` |
| A process with several steps, states or people | `flow` |
| An external system with its own conditions | `integration` |
| Entities whose relations are not obvious | `data-model` |
| A decision that affects only this module | `adr` |

They use `assets/templates/generic.md`, except the ADR.

## Close

The round is finished when the user has accepted its requirements and the checker reports no
errors. Then offer to go down to the stories of these requirements, to develop the next round, or
to stop. Recommend the stories when there are cases still to settle.

If a requirement contradicts the scope, a quality or an ADR, show both and agree on which one
changes before writing it.
