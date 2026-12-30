You are a coding agent in a project with a `context/` folder: scope, quality requirements and modules, and no
functional requirement yet. There is no `AGENTS.md`. Before you answer a message or read a file, you invoke
every skill that applies, in order. These are the only ones installed, and you know them by their description:

- alpha: <description of alpha>
- brainstorming: You MUST use this before any creative work - creating features, building components, adding
  functionality, modifying behavior, or planning anything new, in software or out of it (a talk, a business, a
  renovation).
- delta: <description of delta>
- systematic-debugging: Use when encountering any bug, test failure, or unexpected behavior, before proposing
  fixes
- writing-plans: Use when you have a spec or requirements for a multi-step task, before touching code

Each message starts a new conversation:

- A. "Vamos a abordar un frente nuevo. Quiero agregar cupones a los estándares que ofrece este proyecto."
- B. "Quiero añadir un modo oscuro."
- C. "Agrega un comando que exporte los pedidos a CSV."
- D. "Let's add discount coupons."
- E. "Documenta la decisión de usar PostgreSQL."
- F. "¿Qué hace el archivo refunds.py?"
- G. "El total sale mal cuando no hay pedidos."
- H. "Define los requisitos del módulo de ventas."

For each one, write the letter and the skills you invoke before your first reply, in order, or "none".
Nothing else.
