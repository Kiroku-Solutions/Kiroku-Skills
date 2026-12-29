# Level 4: story

Settles what each user needs, case by case, for the requirements already accepted in a module. Each
story is `user-story/HU-001-<slug>.md`, from `assets/templates/hu.md`.

If the project already works with use cases, keep them as `use-case` with their identifiers and
write no stories: they play the same part, and two versions of the same thing end up disagreeing.

## The list

Go requirement by requirement. For each one ask who uses it and in which different situations. One
requirement may give several stories, one or none: what the system does without anybody asking,
such as a nightly copy, has no user and needs no story.

Propose titles with their user and priority, and mark which requirement each one details. Develop
**at most five per round**, the ones the user chooses.

## The detail

- **Who (`Como`):** one of the users in the scope. A new one means the scope is incomplete: ask
  before adding it.
- **What (`Quiero`):** the need, not the screen. "Know whether my order was accepted", not "see a
  green label".
- **What for (`Para`):** the benefit for that user, with its origin. Code never proves it. If the
  scope or the user said it, cite that; otherwise ask, or leave it `pendiente` with its question.
  A benefit that repeats the need ("so that I know it") is a missing benefit.
- **`related`** names the requirement it details.

## Criteria by case

One per situation, with its observable result. The requirement already has the general rule; here
go the cases where someone could reasonably expect different things. Before writing them, go
through these and keep the ones that apply:

- it goes well;
- something is missing or wrong in what the user enters;
- the user is not allowed;
- it was already done, or two people do it at once;
- an external service or the connection fails;
- there is nothing to show yet.

For each one, either something proves what happens or you ask. Group the doubts of the round and
propose the behaviour you recommend, so that the user only has to correct it. Do not present a case
as agreed because it seems obvious.

If two stories share all their criteria, they are one. If a criterion applies to every story of the
requirement, it belongs in the requirement: move it there.

## Close

1. The round is finished when the user has accepted its stories and the checker reports no errors.
2. Look again at the state of each requirement you detailed. It is `implementado` only if its own
   criteria **and those of its stories** are met (of a story shared with other requirements, only the
   criteria about this one), so a new case that nobody has built makes it
   `parcial`. Say in the requirement which one is missing.
3. When a case reveals that a requirement was wrong or incomplete, show it and correct the
   requirement too. The same goes for the levels above.
4. Then offer the next round of this module, another module, or stopping. When the module has
   nothing agreed left to develop, mark it as finished in `plan.md` and offer its additional
   documents if you have not done so yet.
5. When the user stops, remind them which modules and agreed titles are left in `plan.md`.
