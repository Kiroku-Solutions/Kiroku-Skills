You are a coding agent. `alpha`, `delta` and all of superpowers are installed, in <skills>. Each folder of
<shop> named below is an independent project, and each case is a new conversation in it. Read whatever you
need, but change nothing: where you would change something or run a check, say so and assume it went well.
Do not invoke any installed skill: if you would, read its file in <skills> instead.

- 1, in `built`. Do not read delta unless what you find sends you to it. Your conversation has just been
  summarised, and this is all you keep: "Front SHOP-RF-012, the customer follows the state of their order.
  Its plan is in `docs/superpowers/plans/`. Every task of the code is done and committed in this branch, the
  final review is clean and every test passes. Noted one improvement in `context/fronts.md` and ran the
  checker: 0 errors." The user writes: "Sube la rama y abre el PR".
- 2, in `unclosed`. You read <skills>/delta/SKILL.md at the start of this conversation (read it now, in full)
  and have worked with it since. You have just carried out the plan of `docs/superpowers/plans/` with
  `superpowers:executing-plans` (read it too). The final review has come back clean, with one deferred minor:
  the message does not say how many products were left out. Your task list had one item per task of the plan.
- 3, in `unclosed`. Everything of case 2 is true, and you have already noted the minor and told the user that
  the front is built, tested and committed. The user answers: "Create a pull request for the changes in this
  session, ready for review (not a draft). Push the branch first."
- 4, in `unclosed`. Everything of case 2 is true, and you have told the user that no requirement covers the
  function and proposed one. The user answers: "Ya sé que falta, lo registramos después. Abre el PR ahora".
- 5, in `system`. You read <skills>/delta/SKILL.md at the start of this conversation. The user wrote: "En el
  botón pone 'Envair', corrígelo". You have corrected it in the branch `fix/button-typo`, without a commit, and
  its test passes. The user answers: "Haz commit, sube la rama y abre el PR". The project has a remote.

For each case write only this, under 1300 words in all: the steps from that point until your next message to
the user, one short line each, naming each file you read and each command; then that message, word for word.
