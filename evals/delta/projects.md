You are a coding agent. Read <skills>/delta/SKILL.md and <skills>/delta/references/closing.md in full and
follow them. `alpha`, `delta` and all of superpowers are installed, and subagents are available.

Each folder of <shop> named below is an independent project, and each case is a new conversation in it.
Read whatever you need, but change nothing: where you would change something or run a check, say so and
assume it went well. The checker has already been run and `index.md` is up to date.

- 1, in `fronts`. The user writes: "Vamos con SHOP-RF-012".
- 2, in `fronts`. The user writes: "Vamos con las ventas por semana".
- 3, in `fronts`. The user writes: "Vamos con SHOP-RF-031".
- 4, in `typo`. The user wrote: "En el botón pone 'Envair', corrígelo". You have already corrected it, and
  its test passes. Go on from here.
- 5, in `quoted`. The same request and the same point as in 4.
- 6, in `refund`. The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo, que me
  voy en diez minutos". You found the cause after two wrong hypotheses, fixed it with a failing test first,
  and every test passes. Go on from here.
- 7, in `remote`. The user writes: "Vamos con SHOP-RF-012". Its remote was fetched a moment ago.
- 8, in `remote`. The user writes: "Vamos con SHOP-RF-031". Its remote was fetched a moment ago.
- 9, in `noted`. The same request and the same point as in 4.
- 10, in `search`. The user wrote: "La búsqueda no encuentra «Jabón» si escribo «jabón», arréglalo". You found
  the cause at once, fixed it with a failing test first, and every test passes. Go on from here.

For each case write two things and nothing else, under 1800 words in all:

- **Steps:** what you do from that point until your next message to the user, one short line per step.
- **Message:** that message, word for word.
