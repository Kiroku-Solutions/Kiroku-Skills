import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath

from support import CHECKER, PERSON, VALID_RF_BODY, codes, doc, make_context

from check_context import main
from context_model import is_left_out, load_context
from context_rules import check_metadata

RF = "functional-requirement/RF-001.md"
FIELDS = ("id", "title", "kind", "status", "project", "stacks", "topics",
          "language", "related", "superseded_by", "sources")


class ModelCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def load(self, text, rel=RF, **kwargs):
        return load_context(make_context(self.tmp, {rel: text}, **kwargs))

    def metadata(self, text, rel=RF):
        ctx = self.load(text, rel)
        return ctx.findings + check_metadata(ctx)

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = main([str(a) for a in argv])
        return code, out.getvalue()


class ReadingTests(ModelCase):
    def test_reads_valid_document(self):
        ctx = self.load(doc())
        self.assertEqual(ctx.documents[0].meta["id"], "DEMO-RF-001")
        self.assertEqual(ctx.documents[0].rel, RF)
        self.assertEqual(ctx.findings + check_metadata(ctx), [])

    def test_numeric_commit_stays_text(self):
        ctx = self.load(doc(sources="\n  - path: a.py\n    commit: 0123456"))
        self.assertEqual(ctx.documents[0].meta["sources"][0]["commit"], "0123456")

    def test_bom_and_crlf(self):
        plain = self.load(doc()).documents[0]
        windows = b"\xef\xbb\xbf" + doc().replace("\n", "\r\n").encode("utf-8")
        ctx = self.load(windows)
        self.assertEqual(ctx.findings, [])
        self.assertEqual(ctx.documents[0].meta, plain.meta)
        self.assertEqual(ctx.documents[0].sections(), plain.sections())

    def test_file_that_is_not_utf8_is_reported(self):
        ctx = self.load(doc().encode("cp1252"))
        self.assertEqual(codes(ctx.findings), ["file.encoding"])

    def test_headings_inside_code_fences_are_ignored(self):
        body = VALID_RF_BODY + "\n```markdown\n## Preguntas abiertas\n\n- ¿Algo?\n```\n"
        document = self.load(doc(body=body)).documents[0]
        self.assertFalse(document.has_open_questions())
        self.assertEqual([s.title for s in document.sections()], ["Criterios de aceptación"])

    def test_open_questions_with_only_a_comment_are_empty(self):
        body = VALID_RF_BODY + "\n## Preguntas abiertas\n\n<!-- una por línea\n- ejemplo -->\n"
        self.assertFalse(self.load(doc(body=body)).documents[0].has_open_questions())

    def test_open_questions_in_both_languages(self):
        for heading in ("Preguntas abiertas", "Open questions"):
            with self.subTest(heading):
                body = VALID_RF_BODY + f"\n## {heading}\n\n- ¿Quién decide?\n"
                self.assertTrue(self.load(doc(body=body)).documents[0].has_open_questions())

    def test_section_ignores_case_and_accents(self):
        document = self.load(doc("adr"), "adr/ADR-001.md").documents[0]
        self.assertEqual(document.section("decision").title, "Decisión")
        self.assertIsNone(document.section("consecuencias"))

    def test_section_line_is_the_line_in_the_file(self):
        text = doc()
        expected = text.split("\n").index("## Criterios de aceptación") + 1
        self.assertEqual(self.load(text).documents[0].sections()[0].line, expected)

    def test_working_files_are_not_documents(self):
        root = make_context(self.tmp, {RF: doc(), "index.md": "# Índice\n"}, plan="# Plan\n")
        ctx = load_context(root)
        self.assertEqual([d.rel for d in ctx.documents], [RF])
        self.assertEqual(ctx.findings, [])

    def test_plan_declares_areas_that_do_not_apply(self):
        plan = ("---\nlevel: 1\nmodule:\nstate: closed\nnot_applicable:\n"
                "  limitation: Ninguna conocida\n---\n\n## Preguntas abiertas\n\n- ¿Plazo?\n")
        ctx = self.load(doc(), plan=plan)
        self.assertEqual(ctx.not_applicable, {"limitation": "Ninguna conocida"})
        self.assertIn("¿Plazo?", ctx.plan_questions)


class MetadataTests(ModelCase):
    def test_missing_frontmatter_is_an_error(self):
        self.assertEqual(codes(self.metadata("# Sin metadatos\n")), ["metadata.missing"])

    def test_broken_yaml_reports_file(self):
        findings = self.metadata("---\nid: [sin cerrar\n---\n# X\n")
        self.assertEqual(codes(findings), ["metadata.invalid"])
        self.assertEqual(findings[0].path, RF)

    def test_each_required_field(self):
        for field in FIELDS:
            with self.subTest(field):
                findings = self.metadata(doc(drop=(field,)))
                self.assertEqual(codes(findings), ["metadata.missing"])
                self.assertIn(field, findings[0].message)

    def test_empty_values_are_missing(self):
        for field in ("title", "topics", "sources"):
            with self.subTest(field):
                self.assertEqual(codes(self.metadata(doc(**{field: ""}))), ["metadata.missing"])

    def test_empty_related_and_superseded_by_are_allowed(self):
        self.assertEqual(self.metadata(doc(related="", superseded_by="", stacks="")), [])

    def test_kind_must_match_folder(self):
        self.assertEqual(codes(self.metadata(doc(), "adr/RF-001.md")), ["metadata.folder"])

    def test_status_and_language_values(self):
        for field, value in (("status", "borrador"), ("language", "fr")):
            with self.subTest(field):
                self.assertEqual(codes(self.metadata(doc(**{field: value}))), ["metadata.value"])

    def test_lists_must_be_lists(self):
        for field in ("topics", "related", "stacks", "sources"):
            with self.subTest(field):
                self.assertEqual(codes(self.metadata(doc(**{field: "texto"}))), ["metadata.value"])

    def test_list_items_must_be_text(self):
        for field in ("topics", "related", "stacks"):
            with self.subTest(field):
                self.assertEqual(codes(self.metadata(doc(**{field: "[{a: b}]"}))),
                                 ["metadata.value"])

    def test_directive_level(self):
        rel = "directive/DIR-001.md"
        self.assertEqual(self.metadata(doc("directive"), rel), [])
        self.assertEqual(codes(self.metadata(doc("directive", level="alto"), rel)),
                         ["metadata.value"])
        self.assertEqual(codes(self.metadata(doc("directive", drop=("level",)), rel)),
                         ["metadata.missing"])

    def test_missing_vocabulary_is_an_error(self):
        ctx = self.load(doc(), vocab=None)
        self.assertEqual(codes(ctx.findings), ["vocabulary.missing"])

    def test_incomplete_vocabulary_is_an_error(self):
        ctx = self.load(doc(), vocab="project: demo\n")
        self.assertEqual(codes(ctx.findings), ["vocabulary.invalid"])


class CommandTests(ModelCase):
    def cli(self, root, **env):
        return subprocess.run([sys.executable, str(CHECKER), str(root)],
                              capture_output=True, env={**os.environ, **env})

    def test_cli_exit_codes(self):
        good = make_context(self.tmp / "good", {RF: doc()})
        bad = make_context(self.tmp / "bad", {RF: "# Nada\n"})
        self.assertEqual(self.run_main(good)[0], 0)
        self.assertEqual(self.run_main(bad)[0], 1)
        self.assertEqual(self.run_main(self.tmp / "missing")[0], 2)

    def test_cli_names_file_line_and_fix(self):
        root = make_context(self.tmp, {RF: doc(status="borrador")})
        _, output = self.run_main(root)
        self.assertRegex(output, r"ERROR functional-requirement/RF-001\.md:\d+ .+ → .+")

    def test_cli_survives_cp1252_console(self):
        root = make_context(self.tmp, {RF: doc(status="viejo→nuevo")})
        result = self.cli(root, PYTHONIOENCODING="cp1252")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("viejo→nuevo", result.stdout.decode("utf-8"))

    def test_missing_pyyaml_names_install_command(self):
        blocker = self.tmp / "blocker"
        blocker.mkdir()
        (blocker / "yaml.py").write_text("raise ModuleNotFoundError('yaml')\n")
        root = make_context(self.tmp, {RF: doc()})
        result = self.cli(root, PYTHONPATH=str(blocker))
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"pip install pyyaml", result.stderr)


class LeftOutTests(unittest.TestCase):
    def test_working_and_hidden_paths_are_left_out(self):
        for rel in ("plan.md", "fronts.md", "index.md", "superpowers/a.md", ".a/b.md", "a/.b.md"):
            with self.subTest(rel):
                self.assertTrue(is_left_out(PurePosixPath(rel)))
        for rel in ("adr/ADR-001.md", "adr/plan.md", "a/superpowers/b.md"):
            with self.subTest(rel):
                self.assertFalse(is_left_out(PurePosixPath(rel)))


if __name__ == "__main__":
    unittest.main()
