import re
import unittest

import yaml
from support import SCRIPTS

ALPHA = SCRIPTS.parent
SKILL = ALPHA.parent / "delta"
# The superpowers skills the design relies on. Any other name would point nowhere.
SUPERPOWERS = {"brainstorming", "writing-plans", "executing-plans", "subagent-driven-development",
               "systematic-debugging", "test-driven-development", "verification-before-completion",
               "finishing-a-development-branch", "requesting-code-review"}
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
        for text in ("alters no criterion", "everything the documents say is still true",
                     "Leave out the table, the states, the sources and the checker",
                     "A delicate fix always follows the numbered steps",
                     "If a document is no longer true, follow the numbered steps"):
            with self.subTest(text):
                self.assertIn(text, short)

    def test_a_delicate_fix_is_reviewed_without_superpowers(self):
        row = next(line for line in self.text.splitlines() if line.startswith("| superpowers |"))
        self.assertIn("A delicate fix is still reviewed", row)

    def test_work_already_started_is_a_warning(self):
        choose = " ".join(self.text.split("## 2. ")[1].split("## 3. ")[0].split())
        commits = " ".join(self.text.split("**Commits.**")[1].split("**Who wins:**")[0].split())
        outside = " ".join(self.text.split("## 7. ")[1].split("## 8. ")[0].split())
        for text in ("also when the user named the front", "`git worktree list`", "local and remote",
                     "clearly deals with the same thing", "It is a warning, not a lock",
                     "If it is the branch you are on, go on without asking"):
            with self.subTest(text):
                self.assertIn(text, choose)
        self.assertIn("includes the identifier", commits)
        self.assertIn("the message of the first commit", commits)
        self.assertIn("leave identifiers out of the code, the tests, the branches and the commits", outside)

    def test_a_refusal_of_the_agents_lines_is_remembered(self):
        alpha = " ".join((ALPHA / "SKILL.md").read_text(encoding="utf-8").split())
        delta = " ".join(self.text.split("## 7. ")[1].split("## 8. ")[0].split())
        for name, text in (("alpha", alpha), ("delta", delta)):
            for expected in ("- [x] Sin bloque en AGENTS.md (2026-12-29)", "- [x] No block in AGENTS.md (2026-12-29)",
                             "a tool generated it", "the same commit"):
                with self.subTest(name, expected=expected):
                    self.assertIn(expected, text)

    def test_only_known_superpowers_skills(self):
        named = set(re.findall(r"superpowers:([\w-]+)", self.text + self.closing))
        self.assertEqual(named - SUPERPOWERS, set())
        self.assertLessEqual({"brainstorming", "systematic-debugging", "test-driven-development",
                              "finishing-a-development-branch"}, named)


if __name__ == "__main__":
    unittest.main()
