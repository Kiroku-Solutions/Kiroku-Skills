import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from support import BODIES, codes, doc, make_context

from check_context import main
from context_model import load_context
from context_report import readiness, render_index
from context_rules import run_rules

RF = "functional-requirement/RF-001.md"
RNF = "non-functional-requirement/RNF-001.md"
HU = "user-story/HU-001.md"
QUESTION = "\n## Preguntas abiertas\n\n- ¿Quién lo decide?\n"


def with_question(kind):
    return BODIES[kind] + QUESTION


class ReportCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def load(self, docs, published=None, **kwargs):
        ctx = load_context(make_context(self.tmp, docs, **kwargs), published)
        return ctx, run_rules(ctx, None)

    def ready(self, docs, **kwargs):
        result = readiness(*self.load(docs, **kwargs))
        return {i for i, reasons in result.items() if not reasons}

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main([str(a) for a in argv])
        return code, out.getvalue()

    def chain(self, rnf_body=None):
        return {HU: doc("user-story", related=["DEMO-RF-001"]),
                RF: doc(related=["DEMO-RNF-001"]),
                RNF: doc("non-functional-requirement", body=rnf_body)}

    def broken_chain(self):
        return self.chain() | {RNF: doc("non-functional-requirement", topics=["desconocido"])}


class ReadinessTests(ReportCase):
    def test_document_without_questions_is_ready(self):
        self.assertEqual(self.ready({RF: doc()}), {"DEMO-RF-001"})

    def test_open_question_does_not_block(self):
        docs = self.chain(with_question("non-functional-requirement"))
        self.assertEqual(self.ready(docs), {"DEMO-HU-001", "DEMO-RF-001", "DEMO-RNF-001"})

    def test_error_blocks_document_with_questions(self):
        docs = {RF: doc(topics=["desconocido"], body=with_question("functional-requirement"))}
        self.assertEqual(self.ready(docs), set())

    def test_error_blocks_document(self):
        docs = {RF: doc(topics=["desconocido"]), RNF: doc("non-functional-requirement")}
        self.assertEqual(self.ready(docs), {"DEMO-RNF-001"})

    def test_warning_does_not_block(self):
        self.assertEqual(self.ready({RF: doc(topics=["general"])}), {"DEMO-RF-001"})

    def test_unreadable_document_is_held(self):
        result = readiness(*self.load({RF: "# Sin metadatos\n"}))
        self.assertEqual(list(result), [RF])
        self.assertTrue(result[RF])

    def test_broken_vocabulary_holds_everything(self):
        self.assertEqual(self.ready({RF: doc()}, vocab=None), set())

    def test_block_propagates_through_related(self):
        self.assertEqual(len(self.ready(self.chain())), 3)
        self.assertEqual(self.ready(self.broken_chain()), set())

    def test_reason_names_the_blocker(self):
        reasons = readiness(*self.load(self.broken_chain()))
        self.assertIn("DEMO-RNF-001", " ".join(reasons["DEMO-RF-001"]))

    def test_cycle_in_related_is_ready(self):
        docs = {RF: doc(related=["DEMO-RNF-001"]),
                RNF: doc("non-functional-requirement", related=["DEMO-RF-001"])}
        self.assertEqual(self.ready(docs), {"DEMO-RF-001", "DEMO-RNF-001"})

    def test_published_reference_counts_as_ready(self):
        content = self.tmp / "gakusha"
        make_context(content / "projects", {RNF: doc("non-functional-requirement")},
                     vocab=None, name="demo")
        docs = {RF: doc(related=["DEMO-RNF-001"])}
        self.assertEqual(self.ready(docs, published=content), {"DEMO-RF-001"})

    def test_plan_questions_do_not_block(self):
        self.assertEqual(self.ready({RF: doc()}, plan="# Plan\n" + QUESTION), {"DEMO-RF-001"})

    def test_ready_copy_has_no_broken_references(self):
        docs = self.chain()
        docs["adr/ADR-001.md"] = doc("adr", topics=["desconocido"])
        docs["functional-requirement/RF-002.md"] = doc(id="DEMO-RF-002", related=["DEMO-ADR-001"])
        ctx, findings = self.load(docs)
        ready = {i for i, reasons in readiness(ctx, findings).items() if not reasons}
        self.assertEqual(ready, {"DEMO-HU-001", "DEMO-RF-001", "DEMO-RNF-001"})
        copy = make_context(self.tmp, {}, name="copy")
        for document in ctx.documents:
            if document.id in ready:
                target = copy / document.rel
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(document.path, target)
        copied = load_context(copy)
        self.assertEqual(codes(run_rules(copied, None), "error"), [])

    def test_ready_output(self):
        root = make_context(self.tmp, {RF: doc(), RNF: doc(
            "non-functional-requirement", topics=["desconocido"])})
        code, output = self.run_main(root, "--ready")
        self.assertEqual(code, 1)
        self.assertIn(f"READY DEMO-RF-001 {RF}", output)
        self.assertRegex(output, r"HELD DEMO-RNF-001 .+")


class IndexTests(ReportCase):
    def test_index_lists_documents_gaps_and_questions(self):
        docs = {RF: doc(title="Recuperar | cuenta", body=with_question("functional-requirement"))}
        plan = "---\nnot_applicable:\n  limitation: Ninguna conocida\n---\n" + \
               QUESTION.replace("¿Quién lo decide?", "¿Qué plazo hay?")
        index = render_index(*self.load(docs, plan=plan))
        for expected in ("DEMO-RF-001", f"]({RF})", "Recuperar \\| cuenta", "¿Quién lo decide?",
                         "¿Qué plazo hay?", "`scope`", "Ninguna conocida"):
            with self.subTest(expected):
                self.assertIn(expected, index)

    def test_index_says_which_documents_have_questions(self):
        from support import DEFAULT_VOCAB
        docs = {RF: doc(title="Uno", body=with_question("functional-requirement")),
                RNF: doc("non-functional-requirement", title="Dos")}
        for language, header, yes in (("es", "| Vigencia | Preguntas abiertas |", "Sí"),
                                      ("en", "| Status | Open questions |", "Yes")):
            with self.subTest(language):
                vocab = DEFAULT_VOCAB.replace("language: es", f"language: {language}")
                index = render_index(*self.load(docs, vocab=vocab))
                rows = {line.split("|")[2].strip(): line for line in index.splitlines()
                        if f"]({RF})" in line or f"]({RNF})" in line}
                self.assertIn(header, index)
                self.assertTrue(rows["Uno"].endswith(f"| {yes} |"), rows["Uno"])
                self.assertTrue(rows["Dos"].endswith("| No |"), rows["Dos"])
                self.assertNotIn("Gakusha", index)

    def test_index_groups_by_level(self):
        docs = self.chain()
        docs["scope/scope.md"] = doc("scope")
        docs["reference/REF-001.md"] = doc("reference")
        index = render_index(*self.load(docs)).split("## Proyecto", 1)[1]
        order = [index.index(i) for i in ("DEMO-SCOPE", "DEMO-RNF-001", "DEMO-RF-001",
                                          "DEMO-HU-001", "DEMO-REF-001")]
        self.assertEqual(order, sorted(order))

    def test_index_follows_the_project_language(self):
        from support import DEFAULT_VOCAB
        english = DEFAULT_VOCAB.replace("language: es", "language: en")
        self.assertIn("Open questions", render_index(*self.load({RF: doc()}, vocab=english)))
        self.assertIn("Preguntas abiertas", render_index(*self.load({RF: doc()})))

    def test_index_hides_credentials(self):
        secret = "gh" + "p_" + "a1" * 18
        body = BODIES["functional-requirement"] + QUESTION.replace("decide", secret)
        self.assertNotIn(secret, render_index(*self.load({RF: doc(body=body)})))

    def test_index_is_stable(self):
        root = make_context(self.tmp, self.chain())
        self.run_main(root, "--write-index")
        first = (root / "index.md").read_bytes()
        self.run_main(root, "--write-index")
        self.assertEqual((root / "index.md").read_bytes(), first)
        self.assertNotIn(b"\r", first)

    def test_write_index_only_touches_index(self):
        root = make_context(self.tmp, self.chain(), plan="# Plan\n")
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.run_main(root)
        self.assertFalse((root / "index.md").exists())
        self.run_main(root, "--write-index")
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.assertEqual(set(after) - set(before), {root / "index.md"})
        self.assertEqual({p: after[p] for p in before}, before)

    def test_index_written_even_with_errors(self):
        root = make_context(self.tmp, {RF: doc(topics=["desconocido"])})
        self.assertEqual(self.run_main(root, "--write-index")[0], 1)
        self.assertTrue((root / "index.md").is_file())


if __name__ == "__main__":
    unittest.main()
