# Level 2: system

Settles how well the system must work, which parts it has, what it is built with and why. The
order matters, because each step conditions the next: a quality can rule out a technology, and a
decision usually concerns one or more parts.

| Step | Document | File | Template |
|---|---|---|---|
| 1. Qualities | `non-functional-requirement` | `RNF-001-<slug>.md`, one each | `assets/templates/rnf.md` |
| 2. Modules | `architecture` | `ARCH-001-modules.md`, a single one | `assets/templates/modules.md` |
| 3. Technologies | `technology` | `TECH-001-<slug>.md`, one each | `assets/templates/technology.md` |
| 4. Decisions | `adr` | `ADR-001-<slug>.md`, one each | `assets/templates/adr.md` |

Take one step at a time, with its list first. Before the first, go through `plan.md`: what was
left for this level under `## Incoherencias` and `## Por confirmar` comes before anything new.

## 1. Qualities (RNF)

Start from the scope and the constraints: what would make this project useless even if every
function worked? Between three and six is usual. Look at security and privacy, availability,
speed, data loss, capacity, accessibility and ease of maintenance, and propose only those that
matter here, with the reason.

Each one needs **a figure and its conditions**. Users rarely have one ready, so propose it in
their terms and say what it costs: "Losing at most the last hour of orders is a daily copy plus
an hourly one; losing none needs a second server". A figure the user accepts is theirs
(`persona`); one they leave to you is `delegada`; without either, it is an open question.

What the code does today is not the requirement. A 30-second timeout in the configuration proves
there is a timeout, not that anyone wants 30 seconds.

**Agree when it is closed.** A figure does not say how it will be checked. Propose the check, its
conditions and the result that is enough ("ten restores from the hourly copy, none loses more than
an hour"), and write under "Cómo se comprueba" what the user accepts, with its origin. If they do
not know yet, leave it as an open question: `delta` will ask before building it.

**State.** `implementado` needs that criterion to be met and a file that proves it, ideally the test
that measures it. If some of it is missing, it is `parcial`, and the text says what is missing.

## 2. Modules

A module is a part of the system that can be described and worked on by itself. Name it as the
user would ("orders", "accounts"), not by its technical layer ("controllers", "database"). Between
two and eight; a small project may have only one.

Propose the list with the responsibility of each and the scope items it covers. Then check it both
ways: every item in "Includes" belongs to a module, and every module covers some item. What does
not fit is a question for the user, either about the scope or about the module.

When they accept it, add each module to `modules` and to `topics` in `vocabulary.yaml`, with the
same name. Requirements will use it.

This document cites the scope in `related`.

## 3. Technologies

Document the ones that **shape how code is written**: language, framework, database, messaging, an
external service with its own rules. Leave out libraries that are only a dependency. Add each to
`stacks`.

Take versions from the manifest and conventions from the code or the project's own rules, citing
where you saw them. A habit seen in two files is not a convention: ask, or leave it out. "What to
avoid" is only for what the project or the user really avoids; without anything, remove the
section.

A document that gives only the name and the version guides nobody. If you find no conventions,
propose two or three that follow from what is already agreed, such as where the business rules
live or how errors are answered, and let the user accept or drop each one.

Write what is particular to this project and its exceptions to the usual practice. If a skill
installed in the project already gives the general conventions of that technology, name it and do
not repeat them: the copy would grow old. When the project departs from it, say so here, because
this document is what wins.

In a project with no code, choose them here: offer two or three options per need with what each
one costs, against the qualities and constraints already agreed.

## 4. Decisions (ADR)

An ADR records a choice that is **hard to reverse, had real alternatives and someone will ask
about**. Not one per technology: "PostgreSQL for the orders" may deserve one, "a linter" does not.
Propose the list of candidates with one line each, including decisions that took shape during this
level.

- **The reason is what matters**, and it is hardly ever in the code. Ask for it. If nobody
  remembers, write the context with origin `pendiente` and the question; do not reconstruct a
  plausible story.
- **Alternatives** are those that were really considered. If they are unknown, say so instead of
  inventing one to discard it.
- **`related`** names the requirement or constraint that motivated it.
- Without a decision there is no ADR. An undecided matter is an open question.

**ADRs that already exist** in the project, for example in `docs/adr/`, stay as they are until the
user asks to consolidate. For each one that still holds, write a short document here that summarises
it, with the same number and the file in `sources`. If the project has a rule that new ones go there
too, ask where to write them before the first.

An accepted ADR is not rewritten when the decision changes. Write a new one, and in the old one
set `status: superseded` and `superseded_by`.

## Close

Besides the closing steps of the skill:

1. **Review the limitations.** The decisions of this level usually bring some: what the chosen
   technology does badly, what a quality leaves out. Propose them and update
   `limitation/limitations.md`. If it was in `not_applicable`, remove it from there.
2. **Check it against level 1.** Typical clashes: a paid service with no budget for one, a date
   that the chosen option does not meet, a quality nobody can measure. Show both sides and agree on
   which one changes.
3. **Offer additional documents**, only if something important has no place yet: the general
   architecture, the data model, an operating procedure or a rule for agents (`directive`). A short
   list with the reason for each; write the ones they approve, from
   `assets/templates/generic.md` or `assets/templates/directive.md`.
4. **Ask which module to detail first**, and recommend one: the one that carries most of the
   purpose, or the one with most doubts.
