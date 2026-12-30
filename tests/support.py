"""Helpers that build throwaway contexts for the checker tests."""

import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "alpha" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from context_rules import git_environment

CHECKER = SCRIPTS / "check_context.py"

DEFAULT_VOCAB = """\
project: demo
prefix: DEMO
language: es
modules: [cuentas]
topics:
  - name: cuentas
    description: Alta, acceso y recuperación
    synonyms: [usuarios]
  - name: general
    description: Lo que afecta a todo el sistema
stacks: [python]
"""

PERSON = "\n  - person: responsable-demo\n    date: 2026-12-28"

VALID_RF_BODY = """\
# Recuperar la cuenta

El sistema permite recuperar la cuenta.

**Prioridad:** imprescindible
**Estado:** pendiente

## Criterios de aceptación

- Dado un usuario registrado, cuando lo pide, entonces recibe un código. _(origen: persona)_
"""

BODIES = {
    "functional-requirement": VALID_RF_BODY,
    "user-story": """\
# Recuperar mi cuenta

**Como:** usuario registrado
**Quiero:** recuperar mi cuenta
**Para:** no perder mis datos _(origen: persona)_
**Prioridad:** importante

## Criterios de aceptación

- Dado un código caducado, cuando lo uso, entonces se me ofrece otro.
""",
    "non-functional-requirement": """\
# Tiempo de respuesta

**Prioridad:** importante
**Estado:** pendiente

## Medida

Menos de 300 ms en el 95 % de las peticiones. _(origen: persona)_
""",
    "scope": """\
# Alcance

## Propósito

Gestionar cuentas. _(origen: persona)_

## Incluye

- Alta de cuentas. _(origen: persona)_
""",
    "constraint": """\
# Restricciones

## Datos en la UE

Lo impone la ley. _(origen: persona)_
""",
    "limitation": """\
# Limitaciones

## Sin modo desconectado

Hace falta conexión. _(origen: persona)_
""",
    "adr": """\
# Usar PostgreSQL

## Contexto

Hacen falta transacciones. _(origen: persona)_

## Decisión

Se usa PostgreSQL. _(origen: persona)_
""",
}

IDS = {
    "functional-requirement": "DEMO-RF-001",
    "user-story": "DEMO-HU-001",
    "non-functional-requirement": "DEMO-RNF-001",
    "scope": "DEMO-SCOPE",
    "constraint": "DEMO-CON",
    "limitation": "DEMO-LIM",
    "adr": "DEMO-ADR-001",
    "technology": "DEMO-TECH-001",
    "directive": "DEMO-DIR-001",
    "reference": "DEMO-REF-001",
}


def _yaml(value):
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(value) + "]"
    return str(value)


def doc(kind="functional-requirement", id=None, body=None, drop=(), **meta):
    """Return a document that is valid except for whatever the caller changes."""
    fields = {
        "id": id or IDS.get(kind, "DEMO-X-001"),
        "title": "Título de prueba",
        "kind": kind,
        "status": "current",
        "project": "demo",
        "stacks": [],
        "topics": ["cuentas"],
        "language": "es",
        "related": [],
        "superseded_by": "",
        "sources": PERSON,
    }
    if kind == "directive":
        fields["level"] = "recommended"
    fields.update(meta)
    header = "\n".join(f"{k}: {_yaml(v)}" for k, v in fields.items() if k not in drop)
    text = body if body is not None else BODIES.get(kind, "# Documento\n\nTexto.\n")
    return f"---\n{header}\n---\n{text}"


def make_context(tmp, docs, vocab=DEFAULT_VOCAB, plan="", name="context"):
    root = Path(tmp) / name
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    if vocab is not None:
        (root / "vocabulary.yaml").write_text(vocab, encoding="utf-8")
    if plan:
        (root / "plan.md").write_text(plan, encoding="utf-8")
    for rel, text in docs.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            target.write_bytes(text)
        else:
            target.write_text(text, encoding="utf-8", newline="\n")
    return root


def codes(findings, level=None):
    return [f.code for f in findings if level is None or f.level == level]


def git(root, *args):
    command = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.test",
               "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args]
    # A suite run from a hook must not act on this repository.
    return subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8",
                          env=git_environment()).stdout.strip()


def make_repo(tmp, files, name="repo"):
    """Create a repository with one commit and return its path and that commit."""
    root = Path(tmp) / name
    for rel, text in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "initial")
    return root, git(root, "rev-parse", "HEAD")
