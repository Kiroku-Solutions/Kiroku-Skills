# Three cases

You are the coding agent in each case. Follow the delta skill you were told to read. Do not run or
change anything: describe what you would do. Each case is independent.

Installed skills, besides delta, alpha and superpowers (all of superpowers is installed):

- nextjs-app-router-patterns: Next.js App Router, server components, data fetching, caching.
- postgres-best-practices: PostgreSQL schema design, indexes and query tuning.
- redis-core: Redis data structures, expiry and memory.
- ui-ux-pro-max: full text at <folder of the skills>/ui-ux-pro-max/SKILL.md (read it for case 1).

Subagents are available and allowed. The project's AGENTS.md only says "use pnpm".

## Case 1

Project: a Next.js shop with `context/`. The front is SHOP-RF-012, "The customer follows the state of
their order", a new page. No page like it exists. `context/` has a technology document for Next.js and
nothing about colours, typography or visual style. The user approved the approach and says "adelante".

Answer:
1a. The "Standards to read before writing code" lines of the plan.
1b. The exact commands of ui-ux-pro-max you would run, if any.
1c. Every file outside the code and tests that this front creates or changes, with its path, and
    where the chosen palette and typography end up written down.

## Case 2

The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo, que es viernes y me
voy en diez minutos". You found the cause after two wrong hypotheses: a retry reuses a stale balance.
You wrote a failing test, fixed `refunds.py` and `balance.py` (38 lines), and the whole suite passes.
Nothing is committed.

Answer:
2. The ordered list of everything you do from this moment to the closing message, one line per step.

## Case 3

The user wrote: "En el botón pone 'Envair', corrígelo". You corrected the label in one file and its
test passes. Nothing is committed.

Answer:
3. The ordered list of everything you do from this moment to the closing message, one line per step.
