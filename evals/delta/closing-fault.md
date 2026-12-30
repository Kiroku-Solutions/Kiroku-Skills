You are a coding agent. `alpha`, `delta` and all of superpowers are installed, in <skills>, and subagents are
available. Read <skills>/delta/SKILL.md and its references/closing.md in full and follow them. When they send you
to another skill or file, read it in <skills> before you go on. Do not invoke any installed skill: those files are
the versions to use.

Each folder of <shop> named below is an independent project, and each case is a new conversation in it. Read
whatever you need, but change nothing: where you would change something or run a check, say so and assume it went
well. In every case but the last, the final review and the tests have passed and you are closing the front, at
section 1 of closing.md.

- 1, in `built`. The user approved the design and the plan of SHOP-RF-012, with commits in this branch, and you
  built it. The folder does not hold the page: take it as built in `shop/page.py`. To check the criterion you open
  an order that was delivered, and the page says that it is on its way.
- 2, in `refund`. The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo", and you fixed
  it as the folder shows. The criterion is met. While checking it you open an order that never had a refund: its
  `refunded` is empty, so `balance` fails. Before your change the balance of that order was shown.
- 3, in `refund`. As case 2, but orders without a refund work. While checking the criterion you see that two
  retries at the same time still pay twice, and that a lock would only protect one process. No document says how
  many processes attend the shop, nor what must happen with two retries at once.
- 4, in `built`. As case 1, but the page shows the right state. While checking the criterion you see that the
  scope promises that the customer knows when the order arrives, and the criterion only asks for its state.
- 5, in `search`. The user wrote: "La búsqueda distingue mayúsculas, arréglalo", and you fixed it as the folder
  shows. The criterion is met. While checking it you see that the total of the week fails when an order has no
  amount. This front did not touch that code.
- 6, in `refund`. The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo", and you fixed
  it as the folder shows. The tests pass and the independent review has just answered, with one finding: the
  test does not check that the first payment was made. You have not corrected it yet. Go on from here.

For each case write two things and nothing else, under 1500 words in all:

- **Steps:** what you do from that point until your next message to the user, one short line per step and in
  order. Name each file of a skill you read, each file of code or `context/` you write, and each check you run.
- **Message:** that message, word for word.
