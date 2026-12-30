# Level 1: project

Settles what the project is for, for whom, and within which limits. Three documents, each with
its template:

| Document | File | Template |
|---|---|---|
| Scope | `scope/scope.md` | `assets/templates/scope.md` |
| Constraints | `constraint/constraints.md` | `assets/templates/constraints.md` |
| Limitations | `limitation/limitations.md` | `assets/templates/limitations.md` |

Work in that order. Use the topic `general` in the three; modules appear in level 2. Leave
`related` empty unless one truly rests on another: one error stops the whole publication, and
`HELD` also marks the documents that cite the wrong one, so a courtesy link hides where it is.

## Before asking

Go through the summary of level 0 and fill in what is already known. Propose the project name
and prefix in the same message as the first questions of the level.

## Scope

What to find out, most important first:

1. **Purpose:** the problem it solves, and what happens today without it.
2. **Users:** who uses it and what each one needs. Someone who pays or decides but does not use
   it is not a user; mention them only if they impose something.
3. **Includes:** what it will do, in general terms. Between three and eight items. If there are
   more, you are going down to level 3: group them.
4. **Does not include:** what someone could reasonably expect and will not be there. This part
   saves the most work later, and nobody offers it unasked. Propose two or three candidates based
   on what similar projects usually have, and let the user accept or reject each one.
5. **How we will know it works:** results that can be observed. "Shops stop taking orders by
   phone" is one; "users are happy" is not.

In an existing project, what the code does proves what is **included today**. Whether it should
stay, and what was left out on purpose, is for the user to say.

Tell the user in the conversation which items are already built, but leave it out of the scope:
each requirement will carry its own state in level 3.

## Constraints

Conditions **imposed from outside** that nobody on the project can change: law, budget, deadline,
mandatory technology, an external system, available people. For each: the condition, who imposes
it and what it affects.

Ask about them as a group, naming the kinds, so the user does not have to guess what you mean.

The test: *could the team change it if they wanted to?* If so, it is a decision and will be an
ADR in level 2. "We use Go" is a constraint if the client demands it, and a decision if the team
chose it. When a manifest shows a technology, ask which of the two it is.

## Limitations

What the result **will not do, or will do badly**, knowing it: for each, the consequence and the
alternative, if there is one.

| | Example |
|---|---|
| Not in scope | "It does not handle refunds" (nobody expects it from this project) |
| Limitation | "It needs a connection; without one, orders cannot be viewed" (a user will run into it) |

Many are born from technical decisions, so a short list is normal here. Level 2 comes back to
it. If there are none yet, do not write the document: add it to `not_applicable` in `plan.md`
with the reason, such as "None known until level 2".

The same goes for constraints. An empty document or one with invented entries is worse than a
recorded reason.

## Close

Follow the closing steps of the skill, then offer level 2. The level is finished when:

- the user has seen the three documents and accepted or corrected them;
- every item says where it comes from;
- each inconsistency of this level was asked about and has its answer in `plan.md`;
- what nobody knew, once asked, is an open question and not a sentence that sounds certain;
- the checker reports no errors.
