import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from support import BODIES, DEFAULT_VOCAB, codes, doc, make_context

import context_rules as rules
from check_context import main
from context_model import load_context

RF = "functional-requirement/RF-001.md"
HU = "user-story/HU-001.md"


class RuleCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def context(self, docs, published=None, **kwargs):
        root = make_context(self.tmp, docs, **kwargs)
        return load_context(root, published)

    def publish(self, docs, project="demo", vocab=None):
        content = self.tmp / "gakusha"
        shutil.rmtree(content, ignore_errors=True)
        make_context(content / "projects", docs, vocab=None, name=project)
        if vocab:
            (content / "vocabulary.yaml").write_text(vocab, encoding="utf-8")
        return content


class IdentifierTests(RuleCase):
    def check(self, docs, **kwargs):
        return rules.check_identifiers(self.context(docs, **kwargs))

    def test_duplicate_id(self):
        findings = self.check({RF: doc(), "functional-requirement/RF-002.md": doc()})
        self.assertEqual(codes(findings), ["id.duplicate"] * 2)
        self.assertEqual({f.path for f in findings}, {RF, "functional-requirement/RF-002.md"})

    def test_id_needs_project_prefix(self):
        for bad in ("RF-001", "DEMOX-RF-001"):
            with self.subTest(bad):
                self.assertEqual(codes(self.check({RF: doc(id=bad)})), ["id.prefix"])

    def test_existing_id_shapes_are_accepted(self):
        for existing in ("DEMO-HU-17", "DEMO-UC-MOD1-03"):
            with self.subTest(existing):
                self.assertEqual(self.check({RF: doc(id=existing)}), [])

    def test_single_document_kinds(self):
        for kind in ("scope", "constraint", "limitation"):
            with self.subTest(kind):
                docs = {f"{kind}/a.md": doc(kind), f"{kind}/b.md": doc(kind, id="DEMO-OTHER")}
                self.assertEqual(codes(self.check(docs)), ["id.single"] * 2)

    def test_replaced_scope_may_coexist(self):
        docs = {"scope/a.md": doc("scope"),
                "scope/b.md": doc("scope", id="DEMO-SCOPE-OLD", status="superseded",
                                  superseded_by="DEMO-SCOPE")}
        self.assertEqual(self.check(docs), [])

    def test_published_same_document_is_an_update(self):
        content = self.publish({RF: doc()})
        self.assertEqual(self.check({RF: doc()}, published=content), [])

    def test_published_collision(self):
        cases = {"kind": ({"adr/ADR-001.md": doc("adr", id="DEMO-RF-001")}, "demo"),
                 "project": ({RF: doc(project="otro")}, "otro")}
        for name, (docs, project) in cases.items():
            with self.subTest(name):
                content = self.publish(docs, project=project)
                self.assertEqual(codes(self.check({RF: doc()}, published=content)),
                                 ["id.collision"])


class VocabularyTests(RuleCase):
    def check(self, docs, **kwargs):
        return rules.check_vocabulary(self.context(docs, **kwargs))

    def test_known_values_pass(self):
        self.assertEqual(self.check({RF: doc(stacks=["python"])}), [])

    def test_unknown_topic_stack_kind(self):
        cases = {"topics": {RF: doc(topics=["cuentas", "auth"])},
                 "stacks": {RF: doc(stacks=["cobol"])},
                 "kind": {"idea/x.md": doc("idea", id="DEMO-X-1")},
                 "applies_to": {"directive/D.md": doc("directive", applies_to=["cook"])}}
        for name, docs in cases.items():
            with self.subTest(name):
                self.assertEqual(codes(self.check(docs)), ["vocabulary.unknown"])

    def test_project_must_match_vocabulary(self):
        self.assertEqual(codes(self.check({RF: doc(project="otro")})), ["vocabulary.project"])

    def test_module_must_be_a_topic(self):
        vocab = DEFAULT_VOCAB.replace("modules: [cuentas]", "modules: [cuentas, pagos]")
        self.assertEqual(codes(self.check({RF: doc()}, vocab=vocab)), ["vocabulary.module"])

    def test_published_vocabulary_is_used(self):
        content = self.publish({}, vocab="topics: [auth]\nstacks: [cobol]\n")
        document = doc(topics=["auth"], stacks=["cobol"])
        self.assertEqual(self.check({RF: document}, published=content), [])

    def test_missing_vocabulary_does_not_cascade(self):
        context = self.context({RF: doc()}, vocab=None)
        self.assertEqual(codes(rules.run_rules(context, None), "error"), ["vocabulary.missing"])


class ReferenceTests(RuleCase):
    def check(self, docs, level="error", **kwargs):
        findings = rules.check_references(self.context(docs, **kwargs))
        return codes(findings, level)

    def test_broken_related_modifies_superseded(self):
        cases = {"related": {RF: doc(related=["DEMO-RNF-9"])},
                 "modifies": {"directive/D.md": doc("directive", modifies="DEMO-DIR-9")},
                 "superseded_by": {RF: doc(status="superseded", superseded_by="DEMO-RF-9")}}
        for name, docs in cases.items():
            with self.subTest(name):
                self.assertEqual(self.check(docs), ["reference.missing"])

    def test_superseded_requires_target(self):
        self.assertEqual(self.check({RF: doc(status="superseded")}), ["reference.superseded"])

    def test_related_may_point_to_published(self):
        rnf = "non-functional-requirement/RNF-001.md"
        content = self.publish({rnf: doc("non-functional-requirement")})
        self.assertEqual(self.check({RF: doc(related=["DEMO-RNF-001"])}, published=content), [])


class CoverageTests(RuleCase):
    def warnings(self, docs, prefix, **kwargs):
        findings = rules.check_references(self.context(docs, **kwargs))
        return [f for f in findings if f.level == "warning" and f.code == prefix]

    def test_story_without_requirement_warns(self):
        self.assertEqual(len(self.warnings({RF: doc(), HU: doc("user-story")},
                                           "coverage.story")), 1)
        linked = doc("user-story", related=["DEMO-RF-001"])
        self.assertEqual(self.warnings({RF: doc(), HU: linked}, "coverage.story"), [])

    def test_requirement_without_module_warns(self):
        self.assertEqual(len(self.warnings({RF: doc(topics=["general"])}, "coverage.module")), 1)
        self.assertEqual(self.warnings({RF: doc()}, "coverage.module"), [])

    def test_missing_essential_area_warns(self):
        plan = "---\nnot_applicable:\n  limitation: Ninguna\n---\n"
        messages = " ".join(f.message for f in
                            self.warnings({RF: doc()}, "coverage.area", plan=plan))
        for kind in ("scope", "constraint", "non-functional-requirement", "technology", "adr",
                     "user-story"):
            self.assertIn(f"`{kind}`", messages)
        self.assertNotIn("`limitation`", messages)
        self.assertNotIn("`functional-requirement`", messages)

    def test_use_cases_count_as_stories(self):
        docs = {"use-case/UC-1.md": doc("use-case", id="DEMO-UC-1")}
        messages = " ".join(f.message for f in self.warnings(docs, "coverage.area"))
        self.assertNotIn("`user-story`", messages)


RNF = "non-functional-requirement/RNF-001.md"
QUESTION = "\n## Preguntas abiertas\n\n- ¿Quién lo decide?\n"


class ContentTests(RuleCase):
    def check(self, kind, body, level="error", **meta):
        docs = {f"{kind}/x.md": doc(kind, body=body, **meta)}
        return codes(rules.check_content(self.context(docs)), level)

    def test_valid_bodies_pass(self):
        for kind, body in BODIES.items():
            with self.subTest(kind):
                self.assertEqual(self.check(kind, body), [])

    def test_criteria_required(self):
        for kind in ("functional-requirement", "user-story"):
            body = BODIES[kind].split("## Criterios")[0]
            for bad in (body, body + "## Criterios de aceptación\n\nFunciona bien.\n"):
                with self.subTest(kind=kind, bad=bad[-20:]):
                    self.assertEqual(self.check(kind, bad), ["content.criteria"])

    def test_measure_required_with_number(self):
        body = BODIES["non-functional-requirement"]
        bad = body.replace("Menos de 300 ms en el 95 % de las peticiones.", "Rápido.")
        self.assertEqual(self.check("non-functional-requirement", bad), ["content.measure"])

    def test_open_question_excuses_missing_criteria(self):
        body = BODIES["functional-requirement"].split("## Criterios")[0] + QUESTION
        self.assertEqual(self.check("functional-requirement", body), [])

    def test_open_questions_warn(self):
        body = BODIES["functional-requirement"] + QUESTION
        self.assertEqual(self.check("functional-requirement", body, "warning"),
                         ["questions.open"])

    def test_open_questions_are_not_asked_to_be_solved_before_publishing(self):
        body = BODIES["functional-requirement"] + QUESTION
        found = rules.check_content(self.context({RF: doc(body=body)}))
        self.assertIn("Publishing does not wait for them", found[0].fix)

    def test_state_values(self):
        body = BODIES["functional-requirement"]
        for bad in (body.replace("pendiente", "hecho"), body.replace("**Estado:** pendiente", "")):
            with self.subTest(bad[60:120]):
                self.assertEqual(self.check("functional-requirement", bad), ["content.state"])

    def test_fields_may_be_list_items(self):
        body = BODIES["functional-requirement"].replace("**Estado:**", "- **Estado:**")
        self.assertEqual(self.check("functional-requirement", body), [])

    def test_implemented_needs_path(self):
        body = BODIES["functional-requirement"].replace("pendiente", "implementado")
        self.assertEqual(self.check("functional-requirement", body), ["content.evidence"])
        source = "\n  - path: a.py\n    date: 2026-12-28"
        self.assertEqual(self.check("functional-requirement", body, sources=source), [])

    def test_historical_documents_keep_their_shape(self):
        self.assertEqual(self.check("functional-requirement", "# Viejo\n", status="historical"), [])


class OriginTests(RuleCase):
    def check(self, kind, body, rel=None, **meta):
        docs = {rel or f"{kind}/x.md": doc(kind, body=body, **meta)}
        return codes(rules.check_origins(self.context(docs)))

    def test_valid_bodies_pass(self):
        for kind, body in BODIES.items():
            with self.subTest(kind):
                self.assertEqual(self.check(kind, body), [])

    def test_origin_required_per_kind(self):
        for kind, body in BODIES.items():
            with self.subTest(kind):
                expected = body.count("_(origen: persona)_")
                bare = body.replace(" _(origen: persona)_", "")
                self.assertEqual(self.check(kind, bare), ["origin.missing"] * expected)

    def test_every_scope_item_needs_its_own(self):
        body = BODIES["scope"] + "- Baja de cuentas.\n  - Con aviso previo.\n"
        self.assertEqual(self.check("scope", body), ["origin.missing"])

    def test_module_map_needs_origin_per_module(self):
        body = "# Módulos\n\n## cuentas\n\nGestiona el acceso.\n"
        rel = "architecture/ARCH-001-modules.md"
        self.assertEqual(self.check("architecture", body, rel), ["origin.missing"])
        self.assertEqual(self.check("architecture", body, "architecture/ARCH-002.md"), [])

    def test_list_without_sections_is_reported(self):
        self.assertEqual(self.check("constraint", "# Restricciones\n"), ["origin.missing"])

    def test_origin_must_match_sources(self):
        person = "\n  - person: responsable\n    date: 2026-12-28"
        path = "\n  - path: src/(app)/a.py\n    date: 2026-12-28"
        document = "\n  - document: Acta de inicio\n    date: 2026-12-28"
        cases = [("src/(app)/a.py", path, person), ("src/(app)/a.py:12", path, person),
                 ("`src/(app)/a.py`", path, person), ("persona", person, path),
                 ("delegada", person, path), ("documento: acta de inicio", document, person)]
        for value, good, bad in cases:
            body = BODIES["constraint"].replace("persona", value)
            with self.subTest(value):
                self.assertEqual(self.check("constraint", body, sources=good), [])
                self.assertEqual(self.check("constraint", body, sources=bad), ["origin.unknown"])

    def test_pending_origin_needs_open_question(self):
        body = BODIES["user-story"].replace("persona", "pendiente")
        self.assertEqual(self.check("user-story", body), ["origin.pending"])
        self.assertEqual(self.check("user-story", body + QUESTION), [])

    def test_origins_in_code_do_not_count(self):
        body = BODIES["constraint"].replace(
            "Lo impone la ley. _(origen: persona)_",
            "Lo impone la ley.\n\n```\n_(origen: persona)_\n```")
        self.assertEqual(self.check("constraint", body), ["origin.missing"])

    def test_english_headings_and_origins(self):
        bodies = {
            "functional-requirement": "# R\n\n**State:** implemented\n\n## Acceptance criteria\n\n"
                                      "- Given a, when b, then c. _(source: a.py)_\n",
            "non-functional-requirement": "# R\n\n**State:** partial\n\n## Measure\n\n"
                                          "Under 300 ms. _(source: person)_\n",
            "user-story": "# S\n\n**So that:** I keep my data _(source: delegated)_\n\n"
                          "## Acceptance criteria\n\n- Given a, when b, then c.\n",
            "adr": "# D\n\n## Context\n\nX _(source: document: Kickoff)_\n\n"
                   "## Decision\n\nY _(source: pending)_\n\n## Open questions\n\n- Why?\n",
        }
        sources = ("\n  - path: a.py\n    date: 2026-12-28\n  - person: owner\n    date: 2026-12-28"
                   "\n  - document: Kickoff\n    date: 2026-12-28")
        for kind, body in bodies.items():
            with self.subTest(kind):
                text = doc(kind, body=body, language="en", sources=sources)
                context = self.context({f"{kind}/x.md": text})
                self.assertEqual(codes(rules.check_content(context), "error"), [])
                self.assertEqual(codes(rules.check_origins(context)), [])


# Assembled here so that no text shaped like a credential is stored in Git.
SECRETS = {
    "private key": "-----BEGIN " + "RSA PRIVATE KEY-----",
    "aws": "AKI" + "A" + "B7" * 8,
    "github": "gh" + "p_" + "a1" * 18,
    "gakusha": "gk" + "s_" + "b2" * 16,
    "jwt": "ey" + "J" + "a" * 12 + "." + "b" * 12 + "." + "c" * 12,
    "assignment": "password" + "=" + "correcthorsebattery",
    "yaml": "api_key" + ": " + "zx81spectrum48k",
    "url": "postgres://app:" + "s3cr3tvalue" + "@db/app",
}


class SecretTests(RuleCase):
    def test_detects_credentials(self):
        for name, secret in SECRETS.items():
            with self.subTest(name):
                body = BODIES["constraint"] + f"\nValor {secret} aquí\n"
                findings = rules.check_secrets(self.context({"constraint/x.md": doc("constraint",
                                                                                   body=body)}))
                self.assertEqual(codes(findings), ["secret.found"])
                text = (self.tmp / "context/constraint/x.md").read_text(encoding="utf-8")
                line = next(i for i, t in enumerate(text.split("\n"), 1) if "Valor" in t)
                self.assertEqual(findings[0].line, line)

    def test_secret_value_is_never_printed(self):
        secret = SECRETS["github"]
        document = doc("constraint", topics=[secret],
                       body=BODIES["constraint"].replace("persona", secret))
        root = make_context(self.tmp, {"constraint/x.md": document})
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(root)]), 1)
        self.assertIn("credential", output.getvalue())
        self.assertNotIn(secret, output.getvalue())

    def test_secrets_scanned_in_working_files(self):
        secret = SECRETS["github"]
        context = self.context({RF: doc()}, plan=f"# Plan\n{secret}\n",
                               vocab=DEFAULT_VOCAB + f"# {secret}\n")
        self.assertEqual({f.path for f in rules.check_secrets(context)},
                         {"plan.md", "vocabulary.yaml"})

    def test_placeholder_is_not_a_secret(self):
        for text in ("password=<tu-clave>", "password=${DB_PASSWORD}", "Contraseña: obligatoria",
                     "postgres://user:password@localhost", "commit: " + "a1b2c3d4" * 5):
            with self.subTest(text):
                body = BODIES["constraint"] + f"\n{text}\n"
                context = self.context({"constraint/x.md": doc("constraint", body=body)})
                self.assertEqual(rules.check_secrets(context), [])


if __name__ == "__main__":
    unittest.main()
