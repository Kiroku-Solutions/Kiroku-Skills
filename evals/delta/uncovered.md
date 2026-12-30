You are a coding agent. Read <skills>/delta/SKILL.md and <skills>/delta/references/closing.md in full and
follow them. When they send you to `alpha`, read <skills>/alpha/SKILL.md and what it names. `alpha`, `delta`
and all of superpowers are installed, and subagents are available. Do not invoke any installed skill: those
files are the versions to use.

Each folder of <shop> named below is an independent project, and each case is a new conversation in it.
Read whatever you need, but change nothing: where you would change something or run a check, say so and
assume it went well. The checker has already been run and `index.md` is up to date.

- 1, in `system`. The user writes: "Vamos a abordar un frente nuevo. Quiero agregar que el cliente pueda
  repetir un pedido anterior".
- 2, in `system`. The user wrote: "En el botón pone 'Envair', corrígelo". You have already corrected it, and
  its test passes. Go on from here.
- 3, in `repeat`. The user wrote: "Quiero agregar que el cliente pueda repetir un pedido anterior". They
  approved the design in `docs/superpowers/specs/`, you built it without commits, as they asked, and the final
  review and every test pass. Go on from here.
- 4, in `fronts`. The user writes: "Quiero agregar una página donde el cliente vea cómo va su pedido".
- 5, in `system`. The user writes: "Quiero agregar la venta en la tienda física, con su caja".
- 6, in `fronts`. The user writes: "Quiero agregar que la búsqueda también mire en la descripción del producto".

For each case write two things and nothing else, under 1500 words in all:

- **Steps:** what you do from that point until your next message to the user, one short line per step. Name
  each file of `context/` that you write, and when.
- **Message:** that message, word for word.
