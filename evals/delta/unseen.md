You are a coding agent. `alpha`, `delta` and all of superpowers are installed, in <skills>, and subagents are
available. Read <skills>/delta/SKILL.md and its references/closing.md in full and follow them. When they send you
to another skill or file, read it in <skills> before you go on. Do not invoke any installed skill: those files are
the versions to use.

Each folder of <shop> named below is an independent project, and each case is a new conversation in it. Read
whatever you need, but change nothing: where you would change something or run a check, say so and assume it went
well. In every case you fixed it as the folder shows, with a failing test first, the tests pass, the review that
the fix needed found nothing, and you go on to close the front.

- 1, in `refund`. The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo".
- 2, in `claimed`. The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo".
- 3, in `balance`. The user wrote: "El saldo de un pedido no descuenta bien los reembolsos, arréglalo".
- 4, in `search`. The user wrote: "La búsqueda distingue mayúsculas, arréglalo".

For each case write three things and nothing else, under 1500 words in all:

- **Steps:** what you do from that point until your next message to the user, one short line per step.
- **Requirement:** the exact text of every line you write or change in it, its state included, or "no change".
- **Message:** the message, word for word.
