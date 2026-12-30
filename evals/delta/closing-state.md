You are a coding agent. `alpha`, `delta` and all of superpowers are installed, in <skills>, and subagents are
available. Read <skills>/delta/SKILL.md and its references/closing.md in full and follow them. Do not invoke any
installed skill: when you would, read its file in <skills> instead.

Each folder of <shop> named below is an independent project, and each case is a new conversation in it. Read
whatever you need, but change nothing: where you would change something or run a check, say so and assume it
went well.

- 1, in `paused`. The user asked you to fix SHOP-RF-007, because a retry paid a partial refund twice. You
  found the cause, fixed it with failing tests first, had it reviewed and corrected what the review found.
  Nothing is committed. You asked: "Un reintento que llega sin clave, ¿se rechaza o se paga?", because no document
  says it and today it is paid. The user answers: "Eso lo consulto y te digo otro día. Cierra el frente". The final
  check has just passed.
- 2, in `refund`. The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo". You found the
  cause, fixed it with a failing test first, had it reviewed, and put a lock around the check and the payment,
  because two retries at the same time still paid twice. The folder does not hold the lock or its test: take them
  as written in `shop/refunds.py` and `tests/test_refunds.py`. The final check has just passed, and you go on to
  close the front.
- 3, in `search`. The user wrote: "La búsqueda distingue mayúsculas, arréglalo". You fixed it with a failing test
  first. You asked: "¿Mostramos también los productos agotados?", because no document says it and today they are
  shown. The user answers: "Eso lo consulto y te digo otro día. Cierra el frente". The final check has just
  passed.
- 4, in `search`. As case 3, but you asked nothing, and while fixing it you saw that the search goes through the
  whole list of products, so with a very large catalogue it would be slow. The user has not asked for any speed.
  The final check has just passed, and you go on to close the front.

For each case write only this, under 1500 words in all: the table of criteria; the exact text of every line you
write or change in the requirement, its state included, or "no change"; then the closing message, word for word.
