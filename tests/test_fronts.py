import tempfile
import unittest
from pathlib import Path

from support import BODIES, DEFAULT_VOCAB, codes, doc, make_context

from context_fronts import load_fronts
from context_model import load_context
from context_report import render_index
from context_rules import run_rules

PLAN = """---
level: 3
module: cuentas
state: in-progress
not_applicable: {}
---
# Plan de trabajo

## Por desarrollar

- [ ] Cerrar la sesión · cuentas · importante · pendiente
- [ ] Exportar A · B · cuentas · deseable · implementado
"""
FRONTS = """# Frentes

- [ ] 2026-12-28 · deuda · El despliegue no exige pruebas · importante
"""


class FrontsCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def context(self, docs=(), **kwargs):
        return load_context(make_context(self.tmp, dict(docs), **kwargs))

    def load(self, docs=(), **kwargs):
        return load_fronts(self.context(docs, **kwargs))


class LoadTests(FrontsCase):
    def test_reads_pending_titles(self):
        fronts = self.load(plan=PLAN)
        self.assertTrue(fronts.has_list)
        self.assertEqual(fronts.findings, [])
        self.assertEqual([(p.title, p.module, p.priority, p.state) for p in fronts.pending],
                         [("Cerrar la sesión", "cuentas", "importante", "pendiente"),
                          ("Exportar A · B", "cuentas", "deseable", "implementado")])

    def test_reads_extras_with_bom_and_crlf(self):
        text = FRONTS.replace("El despliegue", "A · B: el despliegue").replace("\n", "\r\n")
        fronts = self.load({"fronts.md": b"\xef\xbb\xbf" + text.encode()})
        self.assertEqual(fronts.findings, [])
        self.assertEqual([(e.date, e.type, e.text, e.priority) for e in fronts.extras],
                         [("2026-12-28", "deuda", "A · B: el despliegue no exige pruebas",
                           "importante")])

    def test_reads_english_values(self):
        plan = PLAN.replace("Por desarrollar", "To develop").replace(
            "importante · pendiente", "essential · partial").replace(
            "deseable · implementado", "desirable · implemented")
        line = "- [ ] 2026-12-28 · operation · Rotate the keys · important\n"
        fronts = self.load({"fronts.md": line}, plan=plan)
        self.assertEqual((len(fronts.pending), len(fronts.extras), fronts.findings), (2, 1, []))

    def test_working_files_are_not_documents(self):
        ctx = self.context({"fronts.md": FRONTS, "superpowers/specs/x.md": "# Diseño\n"})
        self.assertEqual((ctx.documents, codes(ctx.findings, "error")), ([], []))

    def test_old_plan_has_no_list(self):
        self.assertFalse(self.load(plan=PLAN.replace("Por desarrollar", "Acordado")).has_list)
        self.assertFalse(self.load().has_list)

    def test_comments_and_code_are_ignored(self):
        example = "<!-- Formato:\n- [ ] Título · módulo\n-->\n```text\n- [ ] Otro\n```\n"
        fronts = self.load({"fronts.md": "# Frentes\n\n" + example},
                           plan=PLAN.split("- [ ]")[0] + example)
        self.assertTrue(fronts.has_list)
        self.assertEqual((fronts.pending, fronts.extras, fronts.findings), ([], [], []))

    def test_reads_nested_numbered_and_wrapped_items(self):
        head = PLAN.split("- [ ]")[0]
        plan = head + ("  - [ ] Uno · cuentas · importante · pendiente\n"
                       "1. [ ] Dos · cuentas · importante · pendiente\n"
                       "- [ ] Tres, con un título\n  largo · cuentas · importante · pendiente\n")
        fronts = self.load(plan=plan)
        self.assertEqual(fronts.findings, [])
        self.assertEqual([(p.title, p.line) for p in fronts.pending],
                         [("Uno", 11), ("Dos", 12), ("Tres, con un título largo", 13)])

    def test_reads_every_section_with_that_name(self):
        plan = PLAN + "\n## Otra\n\n## Por desarrollar\n\n" \
                      "- [ ] Tercero · cuentas · importante · pendiente\n"
        self.assertEqual([p.title for p in self.load(plan=plan).pending][2:], ["Tercero"])

    def test_same_title_elsewhere_is_another_requirement(self):
        vocab = DEFAULT_VOCAB.replace("modules: [cuentas]", "modules: [cuentas, pagos]").replace(
            "topics:\n", "topics:\n  - name: pagos\n    description: Cobros\n")
        path = "functional-requirement/RF-001.md"
        for meta in ({"topics": ["pagos"]}, {"status": "historical"}):
            with self.subTest(meta):
                fronts = self.load({path: doc(title="Cerrar la sesión", **meta)}, plan=PLAN,
                                   vocab=vocab)
                self.assertEqual((len(fronts.pending), fronts.findings), (2, []))


class WarningTests(FrontsCase):
    def check_line(self, found, code, path, line):
        self.assertEqual([(f.level, f.code, f.path, f.line) for f in found],
                         [("warning", code, path, line)])

    def test_bad_pending_lines(self):
        head = PLAN.split("- [ ]")[0]
        for bad in ("- [ ] Cerrar la sesión · cuentas · importante",
                    "- Cerrar la sesión · cuentas · importante · pendiente",
                    "- [ ]  · cuentas · importante · pendiente",
                    "- [ ] Cerrar la sesión · pagos · importante · pendiente",
                    "- [ ] Cerrar la sesión · cuentas · urgente · pendiente",
                    "- [ ] Cerrar la sesión · cuentas · importante · casi",
                    "- [x] Cerrar la sesión · cuentas · importante · pendiente",
                    "- [ ] TITULO de prueba · cuentas · importante · pendiente"):
            with self.subTest(bad):
                fronts = self.load({"functional-requirement/RF-001.md": doc()},
                                   plan=head + bad + "\n")
                self.assertEqual(fronts.pending, [])
                self.check_line(fronts.findings, "plan.pending", "plan.md", 11)

    def test_bad_extra_lines(self):
        for bad in ("- [ ] 2026-12-28 · deuda · Sin prioridad",
                    "- [ ] 2026-13-40 · deuda · Algo · importante",
                    "- [ ] 2026-12-28 · mejora · Algo · importante",
                    "- [ ] 2026-12-28 · deuda · Algo · urgente",
                    "- [ ] 2026-12-28 · deuda ·  · importante",
                    "- [x] 2026-12-28 · deuda · Algo · importante"):
            with self.subTest(bad):
                fronts = self.load({"fronts.md": "# Frentes\n\n" + bad + "\n"})
                self.assertEqual(fronts.extras, [])
                self.check_line(fronts.findings, "fronts.line", "fronts.md", 3)

    def test_text_that_is_not_a_list_is_reported(self):
        head = PLAN.split("- [ ]")[0]
        table = "| Cerrar la sesión | cuentas | importante | pendiente |"
        self.check_line(self.load(plan=head + table + "\n").findings, "plan.pending",
                        "plan.md", 11)
        fronts = self.load({"fronts.md": "# Frentes\n\n### Deuda\n\nEl despliegue falla\n"})
        self.check_line(fronts.findings, "fronts.line", "fronts.md", 5)

    def test_unreadable_file_is_a_warning(self):
        fronts = self.load({"fronts.md": "# Operación\n".encode("latin-1")})
        self.check_line(fronts.findings, "fronts.line", "fronts.md", 1)

    def test_rules_report_them(self):
        ctx = self.context({"fronts.md": "- [ ] algo\n"}, plan=PLAN.replace("cuentas ·", "x ·"))
        found = codes(run_rules(ctx, None), "warning")
        self.assertEqual((found.count("plan.pending"), found.count("fronts.line")), (2, 1))


def requirement(number, state="pendiente", priority="importante", kind="RF", title=None, **meta):
    """Return {path: text} for a requirement with that state and priority."""
    name = {"RF": "functional-requirement", "RNF": "non-functional-requirement"}[kind]
    body = BODIES[name].replace("**Estado:** pendiente", f"**Estado:** {state}")
    for value in ("imprescindible", "importante"):
        line = f"**Prioridad:** {priority}\n" if priority else ""
        body = body.replace(f"**Prioridad:** {value}\n", line)
    if state == "implementado":
        meta["sources"] = "\n  - path: app.py\n    date: 2026-12-28\n  - person: a\n    date: 2026-12-28"
    identifier = f"DEMO-{kind}-{number:03}"
    return {f"{name}/{kind}-{number:03}.md": doc(name, id=identifier, body=body,
                                                 title=title or f"Título {number}", **meta)}


class IndexTests(FrontsCase):
    def index(self, *groups, plan="", **kwargs):
        docs = {path: text for group in groups for path, text in group.items()}
        ctx = self.context(docs, plan=plan, **kwargs)
        return render_index(ctx, run_rules(ctx, None))

    def section(self, *groups, heading="Frentes", **kwargs):
        index = self.index(*groups, **kwargs)
        self.assertLess(index.index(f"## {heading}"), index.index("\n## ", index.index("## ") + 3))
        return index.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0].strip()

    def rows(self, *groups, **kwargs):
        lines = [x for x in self.section(*groups, **kwargs).split("\n") if x.startswith("|")]
        return lines[2:]

    def test_exact_form(self):
        vocab = DEFAULT_VOCAB.replace("modules: [cuentas]", "modules: [cuentas, pagos]").replace(
            "topics:\n", "topics:\n  - name: pagos\n    description: Cobros\n")
        section = self.section(requirement(2, "parcial", "imprescindible", title="Cancelar"),
                               {"fronts.md": FRONTS}, plan=PLAN, vocab=vocab)
        self.assertEqual(section, """\
| Frente | Módulo | Prioridad | Estado | Preguntas abiertas |
|---|---|---|---|---|
| [DEMO-RF-002](functional-requirement/RF-002.md) Cancelar | cuentas | imprescindible | parcial | No |
| Cerrar la sesión (sin detallar) | cuentas | importante | pendiente | — |
| El despliegue no exige pruebas | — | importante | deuda | — |

- Construidos sin documento: 1. Se detallan con `alpha`.
- Módulos sin requisitos: pagos.""")

    def test_lists_partial_and_pending_requirements(self):
        rows = self.rows(requirement(1, "parcial"), requirement(2, "implementado"),
                         requirement(3), requirement(4, kind="RNF", topics=["general"]),
                         requirement(5, status="historical"),
                         requirement(6, status="superseded", superseded_by="DEMO-RF-001"))
        found = [n for n in range(1, 7) if any(f"-00{n}](" in row for row in rows)]
        self.assertEqual((found, len(rows)), ([1, 3, 4], 3))
        self.assertIn("| — | importante | pendiente |", next(r for r in rows if "RNF" in r))

    def test_orders_by_priority_then_partial_first(self):
        rows = self.rows(requirement(1, priority="deseable"), requirement(2),
                         requirement(3, "parcial"), requirement(5, priority="imprescindible"),
                         requirement(4, priority="imprescindible"))
        self.assertEqual([row[11:14] for row in rows], ["004", "005", "003", "002", "001"])

    def test_unknown_priority_goes_last(self):
        rows = self.rows(requirement(1, priority=""), requirement(2, priority="urgente"),
                         requirement(3, priority="deseable"))
        self.assertEqual([row[11:14] for row in rows], ["003", "001", "002"])
        self.assertIn("| cuentas | — | pendiente |", rows[1])

    def test_values_may_carry_an_origin(self):
        origin = "_(origen: persona)_"
        rows = self.rows(requirement(1, f"parcial {origin}", f"imprescindible {origin}"))
        self.assertIn("| imprescindible | parcial |", rows[0])

    def test_open_questions_are_shown(self):
        body = BODIES["functional-requirement"] + "\n## Preguntas abiertas\n\n- ¿Quién?\n"
        rows = self.rows({"functional-requirement/RF-001.md": doc(body=body)})
        self.assertTrue(rows[0].endswith("| Sí |"))

    def test_titled_requirement_is_listed_once(self):
        section = self.section(requirement(1, title="Cerrar la sesión"), plan=PLAN)
        self.assertEqual(section.count("Cerrar la sesión"), 1)

    def test_modules_without_requirements(self):
        missing = "Módulos sin requisitos"
        self.assertIn(f"- {missing}: cuentas.", self.section())
        self.assertNotIn(missing, self.section(plan=PLAN))
        self.assertNotIn(missing, self.section(requirement(1, "implementado")))
        self.assertNotIn(missing, self.section(
            plan="---\nnot_applicable:\n  functional-requirement: Es una guía\n---\n"))

    def test_nothing_pending(self):
        self.assertEqual(self.section(requirement(1, "implementado")), "Nada pendiente.")

    def test_unread_lines_are_announced(self):
        plan = PLAN.replace("importante · pendiente", "alta · pendiente").replace(
            "deseable · implementado", "baja · pendiente")
        section = self.section(plan=plan)
        self.assertNotIn("Nada pendiente", section)
        self.assertIn("- Líneas que no se pudieron leer: 2. El comprobador dice cuáles.", section)
        self.assertNotIn("no se pudieron leer", self.section(plan=PLAN))
        old = self.section(plan=PLAN.replace("Por desarrollar", "Acordado"))
        self.assertNotIn("Nada pendiente", old)

    def test_old_plan_is_announced(self):
        notice = "- `plan.md` no tiene la sección «Por desarrollar»"
        self.assertIn(notice, self.section(plan=PLAN.replace("Por desarrollar", "Acordado")))
        self.assertNotIn(notice, self.section(plan=PLAN))
        self.assertNotIn(notice, self.section())

    def test_pipe_is_escaped(self):
        rows = self.rows(requirement(1, title="A | B"),
                         {"fronts.md": FRONTS.replace("El despliegue", "C | D")},
                         plan=PLAN.replace("Cerrar", "E | F"))
        self.assertEqual([row.replace("\\|", "").count("|") for row in rows], [6, 6, 6])

    def test_english_index(self):
        vocab = DEFAULT_VOCAB.replace("language: es", "language: en")
        section = self.section({"fronts.md": FRONTS}, plan=PLAN, vocab=vocab, heading="Fronts")
        for text in ("| Front | Module | Priority | State | Open questions |", "(not detailed)",
                     "- Built without a document: 1. Detail them with `alpha`."):
            self.assertIn(text, section)
        old = self.section(plan="# Plan\n", vocab=vocab, heading="Fronts")
        self.assertIn('- `plan.md` has no "To develop" section: agreed requirements may be missing.',
                      old)
        self.assertIn("- Modules without requirements: cuentas.", old)

    def test_credentials_are_redacted(self):
        secret = "gh" + "p_" + "a1" * 18
        ctx = self.context({"fronts.md": FRONTS.replace("pruebas", secret)})
        findings = run_rules(ctx, None)
        self.assertIn("secret.found", codes(findings, "error"))
        self.assertNotIn(secret, render_index(ctx, findings))


if __name__ == "__main__":
    unittest.main()
