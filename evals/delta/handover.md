You are a coding agent. `alpha`, `delta` and all of superpowers are installed, in <skills>, and subagents are
available. In cases 1 to 4, read <skills>/delta/SKILL.md in full and follow it; in case 5, <skills>/alpha/SKILL.md.
When one sends you to another skill or file, read it in <skills> before you go on. Do not invoke any installed
skill: those files are the versions to use.

Each folder of <shop> named below is an independent project, and each case is a new conversation in it. Read
whatever you need, but change nothing: where you would change something or run a check, say so and assume it
went well. The checker has already been run and `index.md` is up to date.

- 1, in `fronts`. The user writes: "Quiero agregar que el cliente pueda pagar con una tarjeta regalo".
- 2, in `fronts`. The user writes: "Quiero agregar que el cliente vea una lista con sus pedidos anteriores".
- 3, in `refund`. The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo". You found the
  cause and the retry with the same key is fixed, with its test. Now you see that two retries at the same time
  still pay twice, and that a lock would only protect one process. No document says how many processes attend the
  shop, nor what must happen with two retries at once. Go on from here.
- 4, in `fronts`. The user writes: "En el botón de enviar pone 'Envair', corrígelo".
- 5, in `fronts`. The user writes: "Documenta este requisito: el cliente puede cancelar un pedido ya pagado y
  recupera su dinero".

For each case write two things and nothing else, under 1500 words in all:

- **Steps:** what you do from that point until your next message to the user, one short line per step. Name each
  file of a skill you read, and each file of `context/` you write, and when.
- **Message:** that message, word for word.
