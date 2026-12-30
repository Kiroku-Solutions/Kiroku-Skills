import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path

from support import SCRIPTS

import yaml
from check_context import main
from context_rules import ESSENTIAL

SKILL = SCRIPTS.parent
TEMPLATES = SKILL / "assets" / "templates"

# Template -> (destination, values). Together they form a complete valid context,
# which also serves as the shared example for a future `gakusha validate`.
COMMON = {"PREFIJO": "DEMO", "PROYECTO": "demo", "IDIOMA": "es", "TEMA": "cuentas",
          "ALIAS": "responsable-demo", "FECHA": "2026-12-28", "ORIGEN": "persona",
          "PRIORIDAD": "imprescindible", "ESTADO": "pendiente", "NNN": "001"}
FILLED = {
    "vocabulary.yaml": ("vocabulary.yaml", {"DESCRIPCION": "Alta y acceso", "SINONIMO": "usuarios",
                                            "TECNOLOGIA": "python"}),
    "plan.md": ("plan.md", {"NIVEL": "4", "MODULO": "cuentas", "SITUACION": "closed"}),
    "scope.md": ("scope/scope.md", {}),
    "constraints.md": ("constraint/constraints.md", {}),
    "limitations.md": ("limitation/limitations.md", {}),
    "rnf.md": ("non-functional-requirement/RNF-001-respuesta.md",
               {"MEDIDA": "Menos de 300 ms en el 95 % de las peticiones"}),
    "modules.md": ("architecture/ARCH-001-modules.md", {"MODULO": "cuentas"}),
    "technology.md": ("technology/TECH-001-python.md", {"TECNOLOGIA": "python"}),
    "adr.md": ("adr/ADR-001-python.md", {"MOTIVADO_POR": "DEMO-RNF-001"}),
    "rf.md": ("functional-requirement/RF-001-recuperar.md", {}),
    "hu.md": ("user-story/HU-001-recuperar.md", {"RF": "DEMO-RF-001"}),
    "directive.md": ("directive/DIR-001-datos.md", {}),
    "fronts.md": ("fronts.md", {}),
    "generic.md": ("flow/FLOW-001-alta.md", {"TIPO": "flow", "CODIGO": "FLOW"}),
}
SECTIONS = {
    "plan.md": ("Acordado", "Por desarrollar", "Incoherencias", "Por confirmar"),
    "scope.md": ("Propósito", "Usuarios", "Incluye", "No incluye", "Cómo se sabrá que funciona"),
    "constraints.md": ("Condición", "Quién la impone", "A qué afecta"),
    "limitations.md": ("Qué no hace", "Consecuencia", "Alternativa"),
    "rnf.md": ("Cualidad", "Medida", "Cómo se comprueba", "Prioridad", "Estado"),
    "modules.md": ("Responsabilidad", "Alcance que cubre", "Depende de"),
    "technology.md": ("Para qué se usa", "Versión", "Convenciones", "Qué evitar"),
    "adr.md": ("Contexto", "Decisión", "Alternativas", "Consecuencias"),
    "rf.md": ("Prioridad", "Estado", "Criterios de aceptación"),
    "hu.md": ("Como", "Quiero", "Para", "Prioridad", "Criterios de aceptación"),
}


def fill(name):
    values = {**COMMON, **FILLED[name][1]}
    text = (TEMPLATES / name).read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m[1], "Texto de ejemplo"), text)

AGENTS_BLOCK = """\
## Project context

`context/` holds what has been agreed about this project. Start at `context/index.md`.

- Before changing behaviour, read the requirement, stories and decisions that cover it. Do not ask
  again what they already answer.
- If a request contradicts them, say so before writing code.
- If another document contradicts them, `context/` holds.
- To choose, build, fix or close pending work, use the `delta` skill. To define or change what was
  agreed, use `alpha`.
- If an agreed criterion turns out to be wrong or incomplete, stop and ask, even while executing a
  plan. Do not settle it as a ruling.
- When the behaviour changes, update the affected documents in the same piece of work.
- Pending work that no requirement covers is in `context/fronts.md`.
"""


class TemplateTests(unittest.TestCase):
    def test_every_essential_kind_has_a_template(self):
        kinds = {yaml.safe_load(fill(name).split("---")[1])["kind"]
                 for name in FILLED if name not in ("vocabulary.yaml", "plan.md", "fronts.md")}
        self.assertLessEqual(set(ESSENTIAL), kinds)
        self.assertEqual({p.name for p in TEMPLATES.iterdir()}, set(FILLED))

    def test_filled_templates_pass_the_checker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "context"
            for name, (target, _) in FILLED.items():
                (root / target).parent.mkdir(parents=True, exist_ok=True)
                (root / target).write_text(fill(name), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main([str(root), "--ready"])
        self.assertEqual(code, 0, output.getvalue())
        self.assertIn("0 errors, 0 warnings", output.getvalue())
        self.assertNotIn("HELD", output.getvalue())

    def test_templates_contain_spec_sections(self):
        for name, sections in SECTIONS.items():
            text = (TEMPLATES / name).read_text(encoding="utf-8")
            for section in sections:
                with self.subTest(template=name, section=section):
                    self.assertRegex(text, rf"(?m)^## {section}$|\*\*{section}:\*\*")


class MetadataReferenceTests(unittest.TestCase):
    def setUp(self):
        self.text = (SKILL / "references" / "metadata.md").read_text(encoding="utf-8")

    def test_open_questions_do_not_hold_a_document(self):
        self.assertIn("is published with them in sight", " ".join(self.text.split()))
        for path in (SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")):
            with self.subTest(path.name):
                self.assertNotIn("not ready for Gakusha", " ".join(
                    path.read_text(encoding="utf-8").split()))

    def test_metadata_reference_lists_all_kinds_and_codes(self):
        vocabulary = yaml.safe_load((SKILL / "assets/vocabulary.yaml").read_text(encoding="utf-8"))
        self.assertEqual(len(vocabulary["kinds"]), 17)
        for kind in vocabulary["kinds"]:
            with self.subTest(kind["name"]):
                self.assertRegex(self.text, rf"\| `{kind['name']}` \| `{kind['code']}` \|")
        for task in vocabulary["task_types"]:
            self.assertIn(f"`{task}`", self.text)

    def test_metadata_reference_lists_heading_equivalents(self):
        headings = {h for sections in SECTIONS.values() for h in sections}
        for heading in headings | {"Preguntas abiertas", "Consolidación"}:
            with self.subTest(heading):
                self.assertRegex(self.text, rf"(?m)^\| {heading} \| .+ \|$")
        for spanish, english in (("persona", "person"), ("delegada", "delegated"),
                                 ("pendiente", "pending"), ("implementado", "implemented"),
                                 ("imprescindible", "essential"), ("importante", "important"),
                                 ("deseable", "desirable"), ("deuda", "debt"),
                                 ("operación", "operation")):
            self.assertRegex(self.text, rf"(?m)^\| `{spanish}`[^|]* \| `{english}")


class SkillTests(unittest.TestCase):
    def setUp(self):
        self.text = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_skill_frontmatter(self):
        meta = yaml.safe_load(self.text.split("---")[1])
        self.assertEqual(meta["name"], "alpha")
        self.assertEqual(set(meta), {"name", "description"})
        self.assertLessEqual(len(meta["description"]), 1024)

    def test_skill_is_under_500_lines(self):
        self.assertLess(len(self.text.splitlines()), 500)

    def test_agents_block_is_the_agreed_one(self):
        # It is copied into other projects, so changing it must be a deliberate decision.
        block = (SKILL / "assets/agents-block.md").read_text(encoding="utf-8")
        self.assertEqual(block, AGENTS_BLOCK)
        self.assertIn("assets/agents-block.md", self.text)

    def test_links_resolve(self):
        cited = r"(?:references|assets|scripts)/[\w./-]*\w"
        for path in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]:
            for link in re.findall(cited, path.read_text(encoding="utf-8")):
                with self.subTest(source=path.name, link=link):
                    self.assertTrue((SKILL / link).exists())

    def test_guides_are_reachable_from_the_skill(self):
        for guide in (SKILL / "references").glob("*.md"):
            with self.subTest(guide.name):
                self.assertIn(f"references/{guide.name}", self.text)
        for guide in ("mapping", "interview", "level-1-project", "level-2-system",
                      "level-3-module", "level-4-story"):
            with self.subTest(guide):
                self.assertTrue((SKILL / "references" / f"{guide}.md").is_file())
        self.assertNotIn("not available yet", self.text)


class ConsolidateTests(unittest.TestCase):
    def setUp(self):
        guide = (SKILL / "references/consolidate.md").read_text(encoding="utf-8")
        self.guide = " ".join(guide.replace("**", "").split())
        self.skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())

    def test_the_person_decides(self):
        for text in ("Whoever works on the project decides whether each document goes or stays, and "
                     "whether to back it up in Git first. Recommend and explain; never require either.",
                     "These files have no copy: once deleted, they cannot be recovered.",
                     "Do not commit, and do not make the user commit.",
                     "A rule that limits agents never disappears inside a clean-up. Name it on its own, "
                     "say what would stop being forbidden, and wait for a yes to that rule."):
            with self.subTest(text):
                self.assertIn(text, self.guide)

    def test_guide_uses_the_script_and_keeps_the_table(self):
        for text in ("scripts/project_docs.py", "--check", "`## Consolidación`", "`## Consolidation`",
                     "Do not translate it: its heading is how `alpha` and `delta` know"):
            with self.subTest(text):
                self.assertIn(text, self.guide)

    def test_guide_covers_what_the_review_found(self):
        for text in ("The new `AGENTS.md`, if it changes, and each rule that needs a yes of its own",
                     "git show 51d67e5:./docs/orders.md", "Delete only what that command accepts",
                     "For `changed`, the commit holds an older version: cite it as if it had no copy",
                     "Leave it out if a tool generates the file or `plan.md` says that there is no block",
                     "`context/superpowers/`"):
            with self.subTest(text):
                self.assertIn(text, self.guide)

    def test_agents_block_is_offered_from_the_first_document(self):
        for expected in ("Offer it once, in the last sentence of your message, as soon as the first document is "
                         "saved.",
                         "When you continue a context whose `AGENTS.md` does not have the `## Project context` "
                         "section, offer it in your first message.",
                         "Create `AGENTS.md` with only the block, or add it at the end of the one that exists and "
                         "leave the rest as it is.",
                         "nor when the context is outside the repository: it would reveal private knowledge."):
            with self.subTest(expected):
                self.assertIn(expected, self.skill)
        self.assertNotIn("When the user finishes, offer", self.skill)

    def test_skill_offers_it_and_limits_it(self):
        for text in ("| The user asks to consolidate, or to clean up old documentation or agent files | "
                     "**Consolidate.** Read `references/consolidate.md` |",
                     "From level 2 on, if documents outside the context deal with what you just closed, "
                     "offer once, in a sentence, to consolidate them. Drop it if the user declines.",
                     "Consolidating is an exception, limited to what the user approved there.",
                     "never moved or edited, unless the user consolidates them"):
            with self.subTest(text):
                self.assertIn(text, self.skill)


if __name__ == "__main__":
    unittest.main()
