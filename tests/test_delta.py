import re
import unittest

import yaml
from support import SCRIPTS

ALPHA = SCRIPTS.parent
SKILL = ALPHA.parent / "delta"
# The superpowers skills the design relies on. Any other name would point nowhere.
SUPERPOWERS = {"brainstorming", "writing-plans", "executing-plans", "subagent-driven-development",
               "systematic-debugging", "test-driven-development", "verification-before-completion",
               "finishing-a-development-branch", "requesting-code-review", "receiving-code-review"}
PLAN_RULES = """\
- Agreed criteria come from `<context>/index.md`. If one turns out to be wrong or incomplete, STOP
  and ask the user. This overrides "rulings, not stalls": do not settle it in the ledger.
- Project rules: <literal quotes from AGENTS.md that affect this work>
- Standards to read before writing code: <name> — <path> (one line each; omit when none applies)
"""


class DeltaTests(unittest.TestCase):
    def setUp(self):
        self.text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.closing = (SKILL / "references/closing.md").read_text(encoding="utf-8")

    def assertSays(self, text, sentences):
        # Whole instructions: a fragment would survive a change of its meaning.
        for sentence in sentences:
            with self.subTest(sentence):
                self.assertIn(sentence, text)

    def test_frontmatter(self):
        meta = yaml.safe_load(self.text.split("---\n")[1])
        self.assertEqual(set(meta), {"name", "description"})
        self.assertEqual(meta["name"], "delta")
        self.assertLessEqual(len(meta["description"]), 1024)
        self.assertNotRegex(meta["description"], "[<>]")

    def test_is_short_enough(self):
        self.assertLess(len(self.text.split("\n")), 500)

    def test_named_files_exist(self):
        named = set(re.findall(r"\b(?:references|assets)/[\w./-]+\.md", self.text + self.closing))
        self.assertIn("references/closing.md", named)
        self.assertIn("assets/agents-block.md", named)
        self.assertIn("assets/fronts.md", named)
        for name in named:
            with self.subTest(name):
                self.assertTrue((SKILL / name).is_file())

    def test_shared_files_match_alpha(self):
        for name, original in (("fronts.md", "templates/fronts.md"),
                               ("agents-block.md", "agents-block.md")):
            with self.subTest(name):
                self.assertEqual((SKILL / "assets" / name).read_bytes(),
                                 (ALPHA / "assets" / original).read_bytes())

    def test_plan_rules_are_literal(self):
        self.assertIn(PLAN_RULES, self.text)

    def test_context_elsewhere_is_the_folder_the_user_names(self):
        alpha = (ALPHA / "SKILL.md").read_text(encoding="utf-8")
        for name, text in (("alpha", alpha), ("delta", self.text), ("closing", self.closing)):
            with self.subTest(name):
                self.assertNotIn("GAKUSHA_CONTENT_DIR", text)
                self.assertNotIn("--published", text)
        self.assertIn("1. The folder the user names.", alpha)
        self.assertIn("the folder the user names;", self.text)
        self.assertIn("--project-root <project>", self.text)

    def test_closing_searches_for_the_changed_paths(self):
        # The checker is silent about a dated source while its file has uncommitted changes.
        review = " ".join(self.closing.split("## 4. ")[1].split("## 5. ")[0].split())
        for text in ("Search `context/` for the path", "`changed since`", "`is committed now`"):
            self.assertIn(text, review)

    def test_user_agrees_when_a_quality_is_closed(self):
        prepare = " ".join(self.text.split("## 3. ")[1].split("### Standards")[0].split())
        first = " ".join(self.closing.split("## 1. ")[1].split("## 2. ")[0].split())
        state = " ".join(self.closing.split("## 2. ")[1].split("## 3. ")[0].split())
        level = " ".join((ALPHA / "references/level-2-system.md").read_text(encoding="utf-8").split())
        self.assertIn("agree with the user when it will count as closed", prepare)
        self.assertIn("non-functional requirement", first)
        self.assertIn("never decide it yourself", first)
        self.assertIn("the closing criterion agreed with the user", state)
        self.assertIn("**Agree when it is closed.**", level)

    def test_design_and_plan_are_the_users_to_keep_or_delete(self):
        effects = " ".join(self.closing.split("## 5. ")[1].split("## 6. ")[0].split())
        hand_over = " ".join(self.closing.split("## 7. ")[1].split())
        self.assertIn("the design of this front", effects)
        for text in ("Whoever works on the project decides; do not require a commit, and delete nothing "
                     "without a yes.", "keep them, delete them or back them up first", "squash",
                     "Do not ask while it is `parcial`", "git status --short -- <file>",
                     "git ls-tree --name-only HEAD -- <file>"):
            with self.subTest(text):
                self.assertIn(text, hand_over)

    def test_nothing_is_committed_before_the_execution_is_approved(self):
        commits = " ".join(self.text.split("**Commits.**")[1].split("**Who wins:**")[0].split())
        self.assertIn("leave the design and the plan uncommitted until the execution is approved",
                      commits)

    def test_the_look_is_reused_or_recorded_in_the_context(self):
        standards = " ".join(self.text.split("### Standards")[1].split("## 4. ")[0].split())
        self.assertIn("**Reuse the look the code already has**", standards)
        self.assertIn("record it in `context/` with `alpha`, not in files of the standard's own",
                      standards)
        # Only installed skills count, so naming one would point nowhere for most people.
        self.assertNotIn("ui-ux-pro-max", self.text + self.closing)

    def test_a_delicate_fix_is_reviewed_before_closing(self):
        build = " ".join(self.text.split("## 4. ")[1].split("## 5. ")[0].split())
        close = " ".join(self.text.split("## 6. ")[1].split("## 7. ")[0].split())
        for text in ("permissions, money or stored data", "more than one hypothesis",
                     "`superpowers:requesting-code-review`", "`git diff HEAD -- <files>`",
                     "Any other fix goes straight to closing"):
            with self.subTest(text):
                self.assertIn(text, build)
        self.assertIn("after its review, if it needs one, and "
                      "`superpowers:verification-before-completion`", close)

    def test_a_change_that_alters_nothing_closes_short(self):
        self.assertLess(self.closing.index("## The short way out"), self.closing.index("## 1. "))
        short = " ".join(self.closing.split("## The short way out")[1].split("## 1. ")[0].split())
        self.assertSays(short, (
            "For a change that touches nothing a criterion covers, such as a typo, a colour or a comment.",
            "A fix that makes a criterion true again, and any delicate fix, follow the numbered steps.",
            "Run the test of the change. If it has none, say how you checked it.",
            "Search `context/` for the path of each file you touched, for the old text or value, and for what "
            "you changed by its name.",
            "If the change was a line in `fronts.md`, delete it and run the checker with `--write-index`.",
            "If everything the documents say is still true, stop here: say what changed and offer the commit. "
            "Leave out the table, the states and the sources.",
            "If section 7 of `SKILL.md` says to offer the lines for `AGENTS.md`, do it in the last sentence.",
            "If a document is no longer true, follow the numbered steps"))

    def test_a_failure_fixed_after_the_review_gets_its_own(self):
        build = " ".join(self.text.split("## 4. ")[1].split("## 5. ")[0].split())
        self.assertSays(build, (
            "**A delicate fix is reviewed before it is closed.**",
            "A failure that you find and fix after that review, also while closing, is another fix: if it is delicate, "
            "request a review of it too.",
            "Correcting what a review found needs no other."))

    def test_a_delicate_fix_is_reviewed_without_superpowers(self):
        row = next(line for line in self.text.splitlines() if line.startswith("| superpowers |"))
        self.assertIn("A delicate fix is still reviewed, as section 4 says.", row)

    def test_work_already_started_is_a_warning(self):
        choose = " ".join(self.text.split("## 2. ")[1].split("## 3. ")[0].split())
        commits = " ".join(self.text.split("**Commits.**")[1].split("**Who wins:**")[0].split())
        outside = " ".join(self.text.split("## 7. ")[1].split("## 8. ")[0].split())
        self.assertSays(choose, (
            "**Look first for work already started**, also when the user named the front",
            "If there is a remote, run `git fetch` first; if it fails, go on and say that you could not check it.",
            "`git worktree list`", "`git branch -a --no-merged <main>`",
            "carries its identifier, in the name or in the message of a commit", "clearly deals with the same thing",
            "Say which branch it is and the date of its last commit, and ask whether to go on there or choose "
            "another front.",
            "It is a warning, not a lock", "If it is the branch you are on, go on without asking.",
            "If there is none, do not mention it.",
            "Without Git or without commits, skip all this."))
        self.assertSays(commits, (
            "Its name follows the project's custom and includes the identifier",
            "If a tool chooses the name, put the identifier in the message of the first commit."))
        self.assertIn("leave identifiers out of the code, the tests, the branches and the commits", outside)

    def test_the_agents_lines_are_written_only_when_they_should(self):
        alpha = (ALPHA / "SKILL.md").read_text(encoding="utf-8").split("### The lines for `AGENTS.md`")[1]
        alpha = " ".join(alpha.split("## 6. ")[0].split())
        delta = " ".join(self.text.split("## 7. ")[1].split("## 8. ")[0].split())
        for text in (alpha, delta):
            self.assertSays(text, (
                "it only after a yes",
                "Do not offer it when `plan.md` says that there is no block",
                "If `AGENTS.md` says that a tool generated it, do not write there: the next update would erase "
                "the block. Say so once instead of offering it.",
                "If the user declines, or a tool generates the file, add it to `plan.md` under what was agreed, "
                "so that nobody asks again: `- [x] Sin bloque en AGENTS.md (2026-12-29)`, or in English "
                "`- [x] No block in AGENTS.md (2026-12-29)`.",
                "If `context/` is not in Git, say that both must go in the same commit."))
        self.assertIn("Leave it out of the questions you ask again when they go unanswered.", alpha)

    def test_alpha_defines_and_delta_builds(self):
        choose = " ".join(self.text.split("## 2. ")[1].split("## 3. ")[0].split())
        on_the_way = " ".join(self.text.split("## 5. ")[1].split("## 6. ")[0].split())
        self.assertSays(choose, (
            "**When no requirement covers a new function, `alpha` defines one before you design it**, whatever level "
            "it has reached.",
            "If the request extends an agreed requirement, the criterion goes in that one instead.",
            "A fix, or a change that lets nobody do anything new, needs no requirement.",
            "Read `<folder of the skills>/alpha/SKILL.md` and follow what it says, in \"Record\", about what "
            "`delta` sends.",
            "`alpha` settles what must be met and in which conditions; you build it and check it.",
            "If the user prefers to build without it, go on, and offer it again when you close."))
        self.assertIn("| A fix uncovers a condition that no document settles, such as two requests at once | Stop. The "
                      "requirement becomes `parcial`, with the condition as an open question. `alpha` asks it as "
                      "section 2 says and writes the answer as a criterion; then go on with the fix |", on_the_way)

    def test_alpha_asks_for_the_conditions(self):
        alpha = " ".join((ALPHA / "SKILL.md").read_text(encoding="utf-8").split())
        module = " ".join((ALPHA / "references/level-3-module.md").read_text(encoding="utf-8").split())
        detail = module.split("## The detail")[1].split("## One requirement for `delta`")[0]
        one = module.split("## One requirement for `delta`")[1].split("## Additional documents")[0]
        self.assertSays(alpha, (
            "What `delta` sends, a new function or a condition that a fix uncovered, is defined this way, at any level: "
            "follow \"One requirement for `delta`\" in `references/level-3-module.md`, and only that.",
            "Leave `level` in `plan.md` as it is"))
        self.assertSays(detail, (
            "**Conditions**, only when it moves money, grants permissions or changes stored data.",
            "it arrives twice; two arrive at once, also at different processes or servers; it fails halfway.",
            "Each answer becomes a criterion; what the user does not know, an open question."))
        self.assertSays(one, (
            "two or three criteria: situation, action and result",
            "the quality requirements and limits that affect it, by name and identifier",
            "Propose a new quality only when the request brings a demand that the whole system must meet.",
            "With a yes, write it as `pendiente` and go back to `delta`."))

    def test_a_new_function_never_closes_short(self):
        short = " ".join(self.closing.split("## The short way out")[1].split("## 1. ")[0].split())
        first = " ".join(self.closing.split("## 1. ")[1].split("## 2. ")[0].split())
        self.assertIn("A new function never closes this way, even when no criterion covers it.", short)
        self.assertSays(first, (
            "**If a new function has no requirement**, propose it now",
            "The front stays open in `context/` until the user answers"))

    def test_nothing_is_published_while_the_front_is_open(self):
        close = " ".join(self.text.split("## 6. ")[1].split("## 7. ")[0].split())
        self.assertSays(close, (
            "**While the closing is pending, push nothing and open no pull request, also when the user asks for "
            "it:** close first, and wait for any answer that the closing needs.",
            "If they already know and prefer not to wait, do what they ask."))

    def test_the_route_of_a_fix_names_every_skill(self):
        row = next(line for line in self.text.splitlines() if line.startswith("| Something fails"))
        self.assertEqual(re.findall(r"superpowers:([\w-]+)", row), [
            "systematic-debugging", "test-driven-development", "requesting-code-review",
            "receiving-code-review", "verification-before-completion"])
        build = " ".join(self.text.split("## 4. ")[1].split("## 5. ")[0].split())
        self.assertIn("Give each skill of the route its own step in your task list, with its name.", build)

    def test_a_limit_found_at_the_closing_reaches_the_requirement(self):
        closing = " ".join((SKILL / "references/closing.md").read_text(encoding="utf-8").split())
        check = closing[closing.index("## 1. Check every criterion"):closing.index("## 2. Update the state")]
        self.assertIn("A limit you would tell the user about, and that can break a criterion, makes it \"partly\": "
                      "write it in the requirement, not only in the message.", check)

    def test_a_paused_front_leaves_a_note(self):
        pause = " ".join(self.text.split("### Pausing before the front is closed")[1].split("## 7. ")[0].split())
        tidy = " ".join(self.closing.split("## 6. ")[1].split("## 7. ")[0].split())
        self.assertSays(pause, (
            "When the user stops a front that has started, write in `context/` what the next session needs, "
            "before you answer.",
            "If nothing has been built or decided yet, write nothing.",
            "If it said `implementado` and one of its criteria fails, was not checked after the change, or depends "
            "on an open question, it becomes `parcial`: otherwise it leaves the list of fronts.",
            "Only closing makes it `implementado`.",
            "Write there what the product does and lacks; the final check, the closing and the commit are work, "
            "and go in step 3.",
            "**A decision nobody has taken** goes there too, as an open question: `plan.md` is not published.",
            "one line in `plan.md`, under `## En curso` (`## In progress`)",
            "Replace the line that the front already had.",
            "Name each step by what it does, not by a skill: whoever goes on may not have it.",
            "Run the checker with `--write-index`."))
        self.assertNotIn("superpowers:", pause)
        self.assertIn("Delete the line of the front under `## En curso` in `plan.md`, if it was paused.", tidy)

    def test_the_description_covers_new_work_and_goes_first(self):
        meta = yaml.safe_load(self.text.split("---\n")[1])["description"]
        for text in ("add", "vamos a abordar un frente nuevo", "quiero agregar",
                     "Invoke it before superpowers:brainstorming or superpowers:systematic-debugging"):
            with self.subTest(text):
                self.assertIn(text, meta)

    def test_only_known_superpowers_skills(self):
        named = set(re.findall(r"superpowers:([\w-]+)", self.text + self.closing))
        self.assertEqual(named - SUPERPOWERS, set())
        self.assertLessEqual({"brainstorming", "systematic-debugging", "test-driven-development",
                              "finishing-a-development-branch"}, named)


if __name__ == "__main__":
    unittest.main()
