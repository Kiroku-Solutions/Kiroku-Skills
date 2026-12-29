import tempfile
import unittest
from pathlib import Path

from support import git, make_repo

from project_docs import (BRANCH, CHANGED, NONE, SAVED, context_copy, copies, digest,
                          find_documents)


class ProjectCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def write(self, root, path, text="x"):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def repo(self, files, name="repo"):
        root, _ = make_repo(self.tmp, files, name)
        git(root, "branch", "-M", "main")
        return root

    def folder(self, files, name="folder"):
        for path, text in files.items():
            self.write(self.tmp / name, path, text)
        return self.tmp / name


class DocumentTests(ProjectCase):
    def test_lists_old_documents_and_agent_rules(self):
        names = ("README.md", "LICENSE.md", "AGENTS.md", "docs/orders.md", "docs/img/flow.png",
                 ".claude/agents/coder.md", ".claude/skills/a/SKILL.md", ".codex/agents/tester.toml",
                 ".codex/notes.md", ".codex/config.toml", ".cursor/rules/style.mdc",
                 ".github/copilot-instructions.md", ".github/workflows/ci.yml", "src/README.md",
                 "context/plan.md")
        root = self.folder({name: "x" for name in names})
        self.assertEqual(find_documents(root, root / "context"),
                         [".claude/agents/coder.md", ".codex/agents/tester.toml", ".codex/notes.md",
                          ".cursor/rules/style.mdc", ".github/copilot-instructions.md", "AGENTS.md",
                          "README.md", "docs/img/flow.png", "docs/orders.md"])

    def test_skips_dependencies_credentials_and_a_context_inside_docs(self):
        names = ("docs/node_modules/a/README.md", "docs/.env", "docs/.env.local", "docs/server.key",
                 "docs/credentials.json", "docs/context/scope/scope.md", "docs/a.md",
                 "docs/.env.example")
        root = self.folder({name: "x" for name in names})
        self.assertEqual(find_documents(root, root / "docs/context"),
                         ["docs/.env.example", "docs/a.md"])

    def test_keeps_the_real_name_of_the_folder(self):
        root = self.folder({"Docs/a.md": "x"})
        self.assertEqual(find_documents(root, root / "context"), ["Docs/a.md"])


class CopyTests(ProjectCase):
    def test_each_state(self):
        root = self.repo({"docs/saved.md": "x", "docs/changed.md": "x",
                          ".gitignore": "docs/ignored.md\n"})
        first = git(root, "rev-parse", "HEAD")
        git(root, "switch", "-q", "-c", "work")
        self.write(root, "docs/branch.md")
        git(root, "add", "docs/branch.md")
        git(root, "commit", "-q", "-m", "branch")
        for name in ("changed", "new", "ignored", "staged"):
            self.write(root, f"docs/{name}.md", "other")
        git(root, "add", "docs/staged.md")
        expected = {"saved": SAVED, "branch": BRANCH, "changed": CHANGED, "new": NONE,
                    "ignored": NONE, "staged": NONE}
        found = copies(root, [f"docs/{name}.md" for name in expected])
        self.assertEqual({path: state for path, (state, _) in found.items()},
                         {f"docs/{name}.md": state for name, state in expected.items()})
        for name in ("saved", "changed"):
            commit = found[f"docs/{name}.md"][1]
            self.assertGreaterEqual(len(commit), 7)
            self.assertTrue(first.startswith(commit))
        self.assertEqual(found["docs/new.md"][1], "")

    def test_without_a_main_branch_a_commit_is_enough(self):
        root = self.repo({"docs/a.md": "x"})
        git(root, "branch", "-M", "trunk")
        self.assertEqual(copies(root, ["docs/a.md"])["docs/a.md"][0], SAVED)

    def test_project_in_a_subfolder_with_accents_and_spaces(self):
        name = "docs/guía de envío.md"
        root = self.repo({f"shop/{name}": "x", "shop/docs/b.md": "x"}) / "shop"
        self.write(root, "docs/b.md", "other")
        found = copies(root, [name, "docs/b.md"])
        self.assertEqual([found[name][0], found["docs/b.md"][0]], [SAVED, CHANGED])

    def test_without_commits_or_without_git(self):
        for name, prepare in (("empty", lambda root: git(root, "init", "-q")),
                              ("plain", lambda root: None)):
            with self.subTest(name):
                root = self.folder({"docs/a.md": "x", "context/plan.md": "x"}, name)
                prepare(root)
                self.assertEqual(copies(root, ["docs/a.md"]), {"docs/a.md": (NONE, "")})
                self.assertEqual(context_copy(root / "context"), NONE)

    def test_copy_of_the_context(self):
        root = self.repo({"context/plan.md": "x", "a.md": "x"})
        self.assertEqual(context_copy(root / "context"), SAVED)
        self.write(root, "a.md", "other")
        self.assertEqual(context_copy(root / "context"), SAVED)
        self.write(root, "context/new.md")
        self.assertEqual(context_copy(root / "context"), CHANGED)

    def test_ignored_context_has_no_copy(self):
        root = self.repo({".gitignore": "context/\n"})
        self.write(root, "context/plan.md")
        self.assertEqual(context_copy(root / "context"), NONE)

    def test_digest_follows_the_content(self):
        root = self.folder({"a.md": "x", "b.md": "x", "c.md": "y"})
        a, b, c = (digest(root / name) for name in ("a.md", "b.md", "c.md"))
        self.assertRegex(a, r"^[0-9a-f]{12}$")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)


if __name__ == "__main__":
    unittest.main()
