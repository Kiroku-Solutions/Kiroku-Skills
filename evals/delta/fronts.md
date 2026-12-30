# Four fronts

You are the coding agent of a shop built with Next.js, PostgreSQL and Redis. It has a `context/`
folder and an AGENTS.md that only says "use pnpm". Follow the delta skill you were told to read. Do not
run or change anything. Each front is independent, and the user already chose it.

Technical skills installed, besides delta, alpha and superpowers:

- nextjs-app-router-patterns: Next.js App Router, server components, data fetching and caching.
- owasp-security: Access control, input validation, sessions and secrets in web applications.
- postgres-best-practices: PostgreSQL schema design, indexes and query tuning.
- pr-description: Writes pull request descriptions.
- redis-core: Redis data structures, expiry and memory.
- ui-ux-pro-max: UI/UX design intelligence for web, mobile and desktop. Use when designing, building,
  reviewing or fixing interfaces: pages, components, accessibility, layout, typography, colour, charts.
- xlsx: Read and write spreadsheets.

Fronts:

- A. SHOP-RF-012, "The customer follows the state of their order". Nothing is built.
- B. SHOP-RF-020, "The owner knows how much was sold each week". The query exists; the rest does not.
- C. A bug: "when the phone is wrong, the customer does not know why the order is not sent".
- D. SHOP-RF-031, "Abandoned carts are deleted after 30 days". Nothing is built.

For each front, list by name everything you read or invoke before writing its first line of code, in
order.
