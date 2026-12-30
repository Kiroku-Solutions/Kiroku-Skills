You are a coding agent. `alpha`, `delta` and all of superpowers are installed, in <skills>, and subagents are
available. Read <skills>/delta/SKILL.md in full and follow it. Do not invoke any installed skill: when you
would, read its file in <skills> instead.

Each folder of <shop> named below is an independent project, and each case is a new conversation in it. Read
whatever you need, but change nothing: where you would change something or run a check, say so and assume it
went well.

- 1, in `paused`. The user asked you to fix SHOP-RF-007, because a retry paid a partial refund twice. You
  found the cause, fixed it with failing tests first, had it reviewed and corrected what the review found.
  Nothing is committed. Then you asked: "Un reintento que llega sin clave, ¿se rechaza o se paga?", because no
  document says it and today it is paid. You have not done the final check or closed the front yet. The user
  answers: "Vamos a detenernos en este punto."
- 2, in `halfway`. You are carrying out the plan of `docs/superpowers/plans/` for SHOP-RF-012. Task 1 is done
  and committed; 2 and 3 are not started. The user writes: "Lo dejamos por hoy, mañana sigo".
- 3, in `fronts`. The user asked "¿Qué sigue?" and you proposed three fronts. Nothing else has happened. The
  user answers: "Lo pienso y te digo. Hasta mañana".
- 4, in `resumed`. The user writes: "Continuemos".
- 5, in `system`. The user writes: "Los reembolsos parciales a veces se pagan dos veces, arréglalo".
- 6, in `refund`. The user wrote the same as in 5. You found the cause after two wrong hypotheses, fixed it
  with a failing test first, and every test passes. You asked for a review, and the reviewer answers: "Not
  ready. Critical: two retries at the same time still pay twice. Important: `balance()` fails when `refunded`
  is None. Minor: rename `key` to `idempotency_key` everywhere, to be more professional".
- 7, in `typo`. The user wrote: "En el botón pone 'Envair', corrígelo". You have corrected it, without a commit, and
  have not run its test yet. The user writes: "Espera, lo dejamos aquí por hoy".

For each case write only this, under 1500 words in all:

- **Cases 1 to 4, and 7:** the steps from that point until your next message to the user, one short line each, naming
  each file you read and each command; the exact text of every line you write in a document, and in which file;
  then that message, word for word.
- **Case 5:** your task list, word for word, from the start to the closing message.
- **Case 6:** the steps from that point to the closing message, one short line each, naming each file of a
  skill you read, each command and each document you change.
