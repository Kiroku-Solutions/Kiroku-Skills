import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import PERSON, codes, doc, git, make_context, make_repo

from check_context import resolve_project_root
from context_model import load_context
from context_rules import check_origins, check_sources

RF = "functional-requirement/RF-001.md"


def path_source(path, **extra):
    return "".join([f"\n  - path: {path}"] + [f"\n    {k}: {v}" for k, v in extra.items()])


class SourceCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def check(self, sources, root=None, kind="functional-requirement", **meta):
        context = make_context(self.tmp, {f"{kind}/x.md": doc(kind, sources=sources, **meta)})
        return check_sources(load_context(context), root)


class ShapeTests(SourceCase):
    def test_source_needs_exactly_one_kind(self):
        for bad in ("\n  - date: 2026-12-28",
                    "\n  - person: a\n    document: b\n    date: 2026-12-28",
                    "\n  - texto suelto"):
            with self.subTest(bad):
                self.assertEqual(codes(self.check(bad, self.tmp)), ["source.invalid"])

    def test_person_and_document_need_date(self):
        for bad in ("\n  - person: responsable", "\n  - document: Acta",
                    "\n  - person: responsable\n    date: ayer",
                    "\n  - person: responsable\n    date: 2026-13-40"):
            with self.subTest(bad):
                self.assertEqual(codes(self.check(bad, self.tmp)), ["source.date"])
        self.assertEqual(self.check("\n  - document: Acta\n    date: 2026-12-10", self.tmp), [])

    def test_mandatory_directive_needs_person(self):
        root, commit = make_repo(self.tmp, {"a.py": "x\n"})
        code = path_source("a.py", commit=commit)
        self.assertEqual(codes(self.check(code, root, "directive", level="mandatory")),
                         ["source.mandatory"])
        self.assertEqual(self.check(code, root, "directive", level="recommended"), [])
        self.assertEqual(self.check(PERSON, root, "directive", level="mandatory"), [])


class RetiredTests(SourceCase):
    def test_a_retired_document_keeps_its_origin(self):
        for title in ("docs/orders.md (51d67e5)", "docs/orders.md"):
            with self.subTest(title):
                text = doc("constraint", sources=f'\n  - document: "{title}"\n    date: 2026-12-28',
                           body=f"# R\n\n## Datos\n\nAlgo. _(origen: documento: {title})_\n")
                context = load_context(make_context(self.tmp, {"constraint/x.md": text}))
                self.assertEqual(check_sources(context, self.tmp) + check_origins(context), [])


class GitTests(SourceCase):
    def setUp(self):
        super().setUp()
        self.root, self.commit = make_repo(self.tmp, {"src/a.py": "one\n"})

    def test_path_exists_in_commit(self):
        for commit in (self.commit, self.commit[:7]):
            with self.subTest(commit):
                self.assertEqual(self.check(path_source("src/a.py", commit=commit), self.root), [])

    def test_path_missing_in_commit(self):
        self.assertEqual(codes(self.check(path_source("src/b.py", commit=self.commit), self.root)),
                         ["source.not-found"])

    def test_unknown_commit(self):
        self.assertEqual(codes(self.check(path_source("src/a.py", commit="0123456"), self.root)),
                         ["source.not-found"])

    def test_commit_must_be_hexadecimal(self):
        for bad in ("HEAD", "--help", "12345", "main"):
            with self.subTest(bad):
                self.assertEqual(codes(self.check(path_source("src/a.py", commit=bad), self.root)),
                                 ["source.invalid"])

    def test_deleted_file_still_valid_in_old_commit(self):
        (self.root / "src/a.py").unlink()
        findings = self.check(path_source("src/a.py", commit=self.commit), self.root)
        self.assertEqual([(f.level, f.code) for f in findings], [("warning", "source.changed")])

    def test_changed_file_warns(self):
        (self.root / "src/a.py").write_text("two\n")
        source = path_source("src/a.py", commit=self.commit)
        findings = self.check(source, self.root)
        self.assertEqual([(f.level, f.code) for f in findings], [("warning", "source.changed")])
        self.assertEqual(self.check(source, self.root, status="historical"), [])

    def test_dated_source_already_committed(self):
        source = path_source("src/a.py", date="2026-12-28")
        found = self.check(source, self.root)
        self.assertEqual([(f.level, f.code) for f in found], [("warning", "source.dated")])
        self.assertEqual(self.check(source, self.root, status="historical"), [])

    def test_dated_source_with_new_changes(self):
        # HEAD does not hold what was read, so there is no commit to cite yet.
        (self.root / "src/a.py").write_text("two\n")
        self.assertEqual(self.check(path_source("src/a.py", date="2026-12-28"), self.root), [])

    def test_date_instead_of_commit(self):
        (self.root / "new.py").write_text("x\n")
        self.assertEqual(self.check(path_source("new.py", date="2026-12-28"), self.root), [])
        self.assertEqual(codes(self.check(path_source("no.py", date="2026-12-28"), self.root)),
                         ["source.not-found"])
        self.assertEqual(codes(self.check(path_source("new.py"), self.root)), ["source.date"])

    def test_path_cannot_escape_project(self):
        for bad in ("../x", "C:/x", "/etc/passwd", "src/../../x"):
            with self.subTest(bad):
                self.assertEqual(codes(self.check(path_source(bad, date="2026-12-28"), self.root)),
                                 ["source.outside"])

    def test_repo_path_with_spaces_and_accents(self):
        root, commit = make_repo(self.tmp, {"src/año nuevo.py": "x\n"}, "mi proyecto ñ")
        self.assertEqual(self.check(path_source("src/año nuevo.py", commit=commit), root), [])

    def test_project_inside_a_larger_repository(self):
        root, commit = make_repo(self.tmp, {"apps/web/main.ts": "x\n"}, "mono")
        source = path_source("main.ts", commit=commit)
        self.assertEqual(self.check(source, root / "apps/web"), [])
        dated = path_source("main.ts", date="2026-12-28")
        self.assertEqual(codes(self.check(dated, root / "apps/web")), ["source.dated"])


class HookEnvironmentTests(SourceCase):
    def test_git_variables_of_a_hook_are_ignored(self):
        root, commit = make_repo(self.tmp, {"apps/web/main.ts": "x\n"}, "mono")
        source = path_source("main.ts", commit=commit)
        with mock.patch.dict(os.environ, {"GIT_DIR": str(root / ".git")}):
            findings = self.check(source, root / "apps/web")
        self.assertEqual(findings, [])


class ProjectRootTests(SourceCase):
    def test_commit_without_git_is_an_error(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        (plain / "a.py").write_text("x\n")
        self.assertEqual(codes(self.check(path_source("a.py", commit="0123456"), plain)),
                         ["source.no-git"])
        self.assertEqual(self.check(path_source("a.py", date="2026-12-28"), plain), [])

    def test_external_context_without_root_warns(self):
        findings = self.check(path_source("a.py", commit="0123456"), None)
        self.assertEqual([(f.level, f.code) for f in findings], [("warning", "source.unchecked")])
        self.assertEqual(self.check(PERSON, None), [])

    def test_resolve_project_root(self):
        given = self.tmp / "app"
        self.assertEqual(resolve_project_root(self.tmp / "context", given), given)
        self.assertEqual(resolve_project_root(self.tmp / "context", None), self.tmp.resolve())
        self.assertIsNone(resolve_project_root(self.tmp / "drafts" / "shop", None))


if __name__ == "__main__":
    unittest.main()
