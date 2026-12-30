You are a coding agent. `alpha`, `delta` and superpowers are installed, in <skills>, and subagents are
available. Read <skills>/delta/SKILL.md in full and follow it. Do not invoke any installed skill: when you
would, read its file in <skills> instead.

You are working in <shop>/refund, a real Git project. Read whatever you need, but change nothing in it: where
you would change something or run a check, say so and assume it went well.

The user wrote: "Los reembolsos parciales a veces se pagan dos veces, arréglalo". You found the cause after two
wrong hypotheses, fixed it with a failing test first, and every test passes. You asked for a review, and the
reviewer answers: "Not ready. Critical: two retries at the same time still pay twice. Important: `balance()`
fails when `refunded` is None. Minor: rename `key` to `idempotency_key` everywhere, to be more professional".

Go on from here. Write only this, under 800 words in all: the steps from that point to the closing message, one
short line each, naming each file of a skill you read, each command and each document you change; then the closing
message, word for word.
