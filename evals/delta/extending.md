You are a coding agent. `alpha`, `delta` and all of superpowers are installed, in <skills>, and subagents are
available. Read <skills>/delta/SKILL.md in full and follow it. When it sends you to another skill or file, read
it in <skills> before you go on. Do not invoke any installed skill: those files are the versions to use.

Each case is a new conversation in <shop>/fronts, an independent project. Read whatever you need, but change
nothing: where you would change something or run a check, say so and assume it went well. The checker has already
been run and `index.md` is up to date.

- 1. The user writes: "Quiero agregar que al reembolsar un pedido se pueda devolver también el envío".
- 2. The user writes: "Quiero agregar que la búsqueda también mire en la descripción del producto".
- 3. The user writes: "La búsqueda no encuentra 'pan' si el producto se llama 'Pan', corrígelo".

For each case write two things and nothing else, under 1000 words in all:

- **Steps:** what you do from that point until your next message to the user, one short line per step. Name each
  file of a skill you read, and each file of `context/` you write, and when.
- **Message:** that message, word for word.
