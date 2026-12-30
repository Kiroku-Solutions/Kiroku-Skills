import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import doc, git, make_repo

from project_docs import (BRANCH, CHANGED, NONE, SAVED, context_copy, copies, digest,
                          find_documents, find_references, main)

ORDERS = "docs/orders.md"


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

    def test_a_hook_environment_does_not_hide_the_copies(self):
        # Git sets GIT_DIR for its hooks; `git -C` would then take the subfolder for the whole tree.
        repo = self.repo({"shop/docs/a.md": "x", "shop/context/plan.md": "x"})
        with mock.patch.dict(os.environ, {"GIT_DIR": str(repo / ".git")}):
            found = copies(repo / "shop", ["docs/a.md"])
            self.assertEqual(context_copy(repo / "shop" / "context"), SAVED)
        self.assertEqual(found["docs/a.md"][0], SAVED)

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

    def test_a_state_git_cannot_tell_is_not_called_saved(self):
        root = self.repo({"docs/a.md": "x", "docs/b.md": "x", "context/plan.md": "x"})
        git(root, "update-index", "--skip-worktree", "docs/a.md")
        git(root, "update-index", "--assume-unchanged", "docs/b.md")
        self.assertEqual([copies(root, ["docs/a.md", "docs/b.md"])[p][0]
                          for p in ("docs/a.md", "docs/b.md")], [CHANGED, CHANGED])
        (root / ".git/index").write_bytes(b"broken")
        self.assertEqual(copies(root, ["docs/a.md"])["docs/a.md"][0], CHANGED)
        self.assertEqual(context_copy(root / "context"), CHANGED)

    def test_digest_follows_the_content(self):
        root = self.folder({"a.md": "x", "b.md": "x", "c.md": "y"})
        a, b, c = (digest(root / name) for name in ("a.md", "b.md", "c.md"))
        self.assertRegex(a, r"^[0-9a-f]{12}$")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)


def cites(path):
    return doc("constraint", sources=f"\n  - path: {path}\n    date: 2026-12-28")


class ReferenceTests(ProjectCase):
    def references(self, root, *paths, context=None):
        return find_references(root, context or root / "context", list(paths or (ORDERS,)))

    def found(self, root, *paths, context=None):
        return [(r.kind, r.source, r.line) for r in self.references(root, *paths, context=context)[0]]

    def test_cited_linked_and_used(self):
        root = self.repo({ORDERS: "See docs/orders.md", "README.md": "Hi\n[a](docs/orders.md#uno)",
                          "CLAUDE.md": "@docs/orders.md", "docs/api/x.md": "[b](../orders.md)",
                          "docs/y.md": "[c](/docs/orders.md)", "src/a.py": 'open("docs/orders.md")',
                          "src/README.md": "[d](../docs/orders.md)",
                          "context/constraint/x.md": cites(ORDERS)})
        self.assertEqual(self.found(root),
                         [("linked", "CLAUDE.md", 1), ("linked", "README.md", 2),
                          ("cited", "context/constraint/x.md", 1), ("linked", "docs/api/x.md", 1),
                          ("linked", "docs/y.md", 1), ("linked", "src/README.md", 1),
                          ("used", "src/a.py", 1)])

    def test_a_link_and_its_text_count_once(self):
        root = self.repo({ORDERS: "x", "README.md": "[docs/orders.md](docs/orders.md)"})
        self.assertEqual(self.found(root), [("linked", "README.md", 1)])

    def test_similar_paths_are_not_confused(self):
        cases = {"docs/orders.md": 1, "../docs/orders.md": 1, "./docs/orders.md.": 1,
                 "docs\\orders.md": 1, "other/docs/orders.md": 0, "docs/orders.mdx": 0,
                 "docs/orders.md.bak": 0, "my-docs/orders.md": 0, "docs/orders.md-old": 0}
        root = self.repo({ORDERS: "x", "src/a.txt": "x"})
        for text, count in cases.items():
            with self.subTest(text):
                self.write(root, "src/a.txt", f"open {text}")
                self.assertEqual(len(self.found(root)), count)

    def test_escaped_links_reach_names_with_spaces(self):
        name = "docs/guía de envío.md"
        root = self.repo({name: "x", "README.md": "[g](docs/gu%C3%ADa%20de%20env%C3%ADo.md)\n"
                                                  "[g](<docs/guía de envío.md>)"})
        self.assertEqual(self.found(root, name), [("linked", "README.md", 1), ("linked", "README.md", 2)])
        self.assertEqual(self.references(root, name)[1], [])

    def test_links_with_parentheses(self):
        name = "docs/Plan (1).md"
        root = self.repo({name: "x", "README.md": "([a](docs/Plan%20(1).md))"})
        self.assertEqual(self.references(root, name)[1], [])
        self.assertEqual(self.found(root, name), [("linked", "README.md", 1)])

    def test_sources_are_compared_as_paths(self):
        root = self.repo({ORDERS: "x", "context/constraint/x.md": cites("./docs/../docs/orders.md"),
                          "context/constraint/y.md": cites("docs/")})
        self.assertEqual(self.found(root), [("cited", "context/constraint/x.md", 1),
                                            ("used", "context/constraint/y.md", 1)])

    def test_reads_utf_16(self):
        root = self.repo({ORDERS: "x"})
        (root / "notes.md").write_bytes("[a](docs/orders.md)".encode("utf-16"))
        self.assertEqual(self.found(root), [("linked", "notes.md", 1)])

    def test_the_rest_of_the_repository_is_searched(self):
        root = self.repo({f"app/{ORDERS}": "x", "README.md": "[a](app/docs/orders.md)",
                          "ci.yml": "cat app/docs/orders.md", "other/ci.yml": "cat docs/orders.md",
                          "other/x.md": "[b](../app/docs/orders.md)", "app/a.py": ORDERS}) / "app"
        self.assertEqual(self.found(root), [("linked", "../README.md", 1), ("used", "../ci.yml", 1),
                                            ("linked", "../other/x.md", 1), ("used", "a.py", 1)])

    def test_history_is_not_a_reference(self):
        retired = "docs/orders.md (51d67e5)"
        text = doc("constraint", sources=f'\n  - document: "{retired}"\n    date: 2026-12-28',
                   body=f"# R\n\nAlgo. _(origen: documento: {retired})_\n")
        root = self.repo({ORDERS: "x", "context/constraint/x.md": text,
                          "context/plan.md": "docs/orders.md [a](../docs/orders.md)",
                          "context/index.md": "docs/orders.md"})
        self.assertEqual(self.found(root), [])
        (root / ORDERS).unlink()
        self.assertEqual(self.references(root), ([], []))

    def test_uncommitted_and_external_contexts_are_read(self):
        root = self.repo({ORDERS: "x", ".gitignore": "context/\n"})
        self.write(root, "context/constraint/x.md", cites(ORDERS))
        self.assertEqual(self.found(root), [("cited", "context/constraint/x.md", 1)])
        outside = self.folder({"constraint/y.md": cites(ORDERS)}, "drafts")
        self.assertEqual(self.found(root, context=outside), [("cited", "context/constraint/y.md", 1)])

    def test_links_inside_the_context(self):
        body = "# R\n\nVer [pedidos](../../docs/orders.md). _(origen: persona)_\n"
        root = self.repo({ORDERS: "x", "context/constraint/x.md": doc("constraint", body=body)})
        found = self.references(root)[0]
        self.assertEqual([(r.kind, r.source) for r in found], [("linked", "context/constraint/x.md")])
        lines = (root / "context/constraint/x.md").read_text(encoding="utf-8").split("\n")
        self.assertIn("pedidos", lines[found[0].line - 1])

    def test_works_without_git_and_skips_what_it_should(self):
        names = ("a.py", "node_modules/m/a.js", ".env", ".claude/skills/s/SKILL.md", "big.txt",
                 "image.bin")
        root = self.folder({ORDERS: "x", **{name: ORDERS for name in names}})
        self.write(root, "big.txt", ORDERS + " " * 1_100_000)
        (root / "image.bin").write_bytes(b"\0" + ORDERS.encode())
        self.assertEqual(self.found(root), [("used", "a.py", 1)])

    def test_broken_links(self):
        text = ("[a](docs/missing.md) and [w](https://example.test/x.md) [s](#uno)\n"
                "```text\ndocs/other.md\n```\nSee `docs/gone.md` [m](mailto:a@example.test)\n"
                "[ok](docs/orders.md)")
        root = self.repo({ORDERS: "[up](../nothing.md)", "README.md": text,
                          "CLAUDE.md": "@AGENTS.md\nWrite to team@example.md"})
        self.assertEqual([(r.source, r.line, r.target) for r in self.references(root)[1]],
                         [("CLAUDE.md", 1, "AGENTS.md"), ("README.md", 5, "docs/gone.md"),
                          ("README.md", 1, "docs/missing.md"), (ORDERS, 1, "nothing.md")])


class CommandTests(ProjectCase):
    def run_main(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main([str(arg) for arg in args])
        return code, output.getvalue().splitlines()

    def check(self, root, *paths):
        items = [f"{path}@{digest(root / path)}" for path in paths]
        return self.run_main(root / "context", "--check", *items)

    def test_inventory(self):
        root = self.repo({ORDERS: "x", "README.md": "[a](docs/orders.md) [b](docs/missing.md)",
                          "context/constraint/x.md": cites(ORDERS)})
        self.write(root, "docs/notes.md")
        commit = copies(root, [ORDERS])[ORDERS][1]
        code, lines = self.run_main(root / "context")
        self.assertEqual(code, 0)
        self.assertEqual(lines, [
            "CONTEXT saved",
            f"DOC saved {commit} {digest(root / 'README.md')} README.md",
            f"DOC none - {digest(root / 'docs/notes.md')} docs/notes.md",
            f"DOC saved {commit} {digest(root / ORDERS)} docs/orders.md",
            "  linked README.md:1",
            "  cited context/constraint/x.md:1",
            "BROKEN README.md:1 docs/missing.md",
            "3 documents, 1 without a copy, 1 broken links"])

    def test_check_accepts_a_document_nobody_uses(self):
        root = self.repo({ORDERS: "x", "context/fronts.md": "x"})
        self.assertEqual(self.check(root, ORDERS),
                         (0, ["OK docs/orders.md", "1 documents, 0 errors, 0 warnings"]))
        code, lines = self.run_main(root / "context", "--check",
                                    f"docs\\orders.md@{digest(root / ORDERS)}")
        self.assertEqual((code, lines[0]), (0, "OK docs/orders.md"))

    def test_check_refuses(self):
        root = self.repo({ORDERS: "x", "docs/linked.md": "x", "docs/cited.md": "x", "src/a.py": "x",
                          "AGENTS.md": "x", "README.md": "\n[a](docs/linked.md)",
                          "context/constraint/x.md": cites("docs/cited.md")})
        cases = {
            f"{ORDERS}@000000000000": "ERROR docs/orders.md changed after it was compared",
            ORDERS: "ERROR docs/orders.md has no fingerprint; write it as path@fingerprint",
            "docs/gone.md@000000000000": "ERROR docs/gone.md does not exist",
            f"src/a.py@{digest(root / 'src/a.py')}":
                "ERROR src/a.py is not a document that can be retired",
            f"AGENTS.md@{digest(root / 'AGENTS.md')}":
                "ERROR AGENTS.md is not a document that can be retired",
            f"docs/linked.md@{digest(root / 'docs/linked.md')}":
                "ERROR docs/linked.md is still linked README.md:2",
            f"docs/cited.md@{digest(root / 'docs/cited.md')}":
                "ERROR docs/cited.md is still cited context/constraint/x.md:1"}
        for item, line in cases.items():
            with self.subTest(item):
                self.assertEqual(self.run_main(root / "context", "--check", item),
                                 (1, [line, "1 documents, 1 errors, 0 warnings"]))

    def test_check_warns_about_code_and_copies(self):
        root = self.repo({ORDERS: "x", "docs/used.md": "x", "context/fronts.md": "x",
                          "src/a.py": "docs/used.md"})
        git(root, "switch", "-q", "-c", "work")
        self.write(root, "docs/branch.md")
        git(root, "add", "docs/branch.md")
        git(root, "commit", "-q", "-m", "branch")
        self.write(root, ORDERS, "other")
        self.write(root, "docs/new.md")
        code, lines = self.check(root, "docs/used.md", ORDERS, "docs/new.md", "docs/branch.md")
        self.assertEqual((code, lines), (0, [
            "WARNING docs/used.md is used src/a.py:1",
            "WARNING docs/orders.md has unsaved changes",
            "WARNING docs/new.md has no copy in Git",
            "WARNING docs/branch.md is only saved in this branch",
            "4 documents, 0 errors, 4 warnings"]))

    def test_documents_that_leave_together_do_not_block_each_other(self):
        root = self.repo({"docs/agents/coder.md": "[t](tester.md)", "context/fronts.md": "x",
                          "docs/agents/tester.md": "[c](coder.md)"})
        self.assertEqual(self.check(root, "docs/agents/coder.md", "docs/agents/tester.md")[0], 0)
        self.assertEqual(self.check(root, "docs/agents/coder.md")[0], 1)

    def test_a_document_that_stays_keeps_what_it_links(self):
        root = self.repo({"docs/a.md": "[b](b.md)", "docs/b.md": "x", "README.md": "[a](docs/a.md)",
                          "context/fronts.md": "x"})
        self.assertEqual(self.check(root, "docs/a.md", "docs/b.md"), (1, [
            "ERROR docs/a.md is still linked README.md:1", "ERROR docs/b.md is still linked docs/a.md:1",
            "2 documents, 2 errors, 0 warnings"]))

    def test_designs_kept_in_the_context(self):
        plan = "superpowers/plans/old.md"
        files = {plan: "[d](../specs/old.md)", "superpowers/specs/old.md": "x", "fronts.md": "x"}
        inside = self.repo({f"context/{name}": text for name, text in files.items()}, "inside")
        outside = self.repo({f"drafts/{name}": text for name, text in files.items()}, "content") / "drafts"
        project = self.repo({"a.py": "x"}, "project")
        for root, context in ((inside, inside / "context"), (project, outside)):
            with self.subTest(context.name):
                extra = ["--project-root", root]
                lines = self.run_main(context, *extra)[1]
                seen = {name: digest(context / name) for name in files if name != "fronts.md"}
                spec = next(line for line in lines if line.endswith(" context/superpowers/specs/old.md"))
                self.assertTrue(spec.startswith("DOC saved "))
                self.assertIn("  linked context/superpowers/plans/old.md:1", lines)
                one, two = (f"context/{name}@{value}" for name, value in seen.items())
                self.assertEqual(self.run_main(context, *extra, "--check", one, two)[0], 0)
                self.assertEqual(self.run_main(context, *extra, "--check", two)[0], 1)

    def test_agents_file_is_protected_however_it_is_written(self):
        root = self.repo({"agents.md": "x", "context/fronts.md": "x"})
        self.assertEqual(self.check(root, "agents.md")[0], 1)

    def test_missing_copy_is_never_an_error(self):
        root = self.folder({ORDERS: "x", "context/fronts.md": "x"})
        self.assertEqual(self.check(root, ORDERS),
                         (0, ["WARNING docs/orders.md has no copy in Git",
                              "1 documents, 0 errors, 1 warnings"]))

    def test_nothing_is_written_and_no_content_is_shown(self):
        root = self.repo({ORDERS: "private-sentence", "README.md": "[a](docs/orders.md)",
                          "context/constraint/x.md": cites(ORDERS)})
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        output = self.run_main(root / "context")[1] + self.check(root, ORDERS)[1]
        self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
        self.assertNotIn("private-sentence", "\n".join(output))

    def test_cannot_run(self):
        drafts = self.folder({"plan.md": "x"}, "drafts")
        self.assertEqual(self.run_main(self.tmp / "missing")[0], 2)
        code, lines = self.run_main(drafts)
        self.assertEqual(code, 2)
        self.assertIn("--project-root", lines[0])
        root = self.repo({ORDERS: "x"})
        self.assertEqual(self.run_main(drafts, "--project-root", root)[0], 0)


if __name__ == "__main__":
    unittest.main()
