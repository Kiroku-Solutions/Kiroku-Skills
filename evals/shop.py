"""Create the sample projects of the behaviour cases, one Git repository per case.

    python evals/shop.py <empty folder outside the repository>
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "skills" / "alpha" / "scripts" / "check_context.py"

VOCABULARY = """\
project: shop
prefix: SHOP
language: es
modules: [pedidos, ventas]
topics:
  - name: general
    description: Lo que afecta a todo el sistema
  - name: pedidos
    description: Compra, envío y seguimiento
    synonyms: [compras]
  - name: ventas
    description: Lo que se vende y cuándo
    synonyms: [ingresos]
stacks: [python]
"""

PLAN = """\
---
level: {level}
module:
state: in-progress
not_applicable: {{}}
---
# Plan de trabajo

## Acordado

- [x] Alcance de la tienda
{agreed}
## Por desarrollar

## Incoherencias

## Por confirmar

## Preguntas abiertas
"""

HEAD = """\
---
id: SHOP-{code}
title: "{title}"
kind: {kind}
status: current
project: shop
stacks: []
topics: [{topic}]
language: es
related: []
superseded_by:
sources:
  - person: product-owner
    date: 2026-12-01
{proof}---
# {title}

"""

SCOPE = """\
## Propósito

Vender por internet los productos de una tienda de barrio. _(origen: persona)_

## Usuarios

- Cliente: comprar y saber cuándo llega su pedido. _(origen: persona)_
- Dueño: saber qué se vende. _(origen: persona)_

## Incluye

- Pedidos, reembolsos y ventas por semana. _(origen: persona)_

## No incluye

- Venta en la tienda física. _(origen: persona)_

## Cómo se sabrá que funciona

- Un cliente completa un pedido sin llamar a la tienda. _(origen: persona)_
"""

REQUIREMENT = """\
{description}

- **Prioridad:** importante
- **Estado:** {state}

## Criterios de aceptación

- {criterion} _(origen: persona)_
"""

REQUIREMENTS = {
    "RF-003": ("Enviar un pedido", "pedidos", "implementado", "El cliente envía su pedido desde el carrito.",
               "Dado un carrito con productos, cuando el cliente lo confirma, entonces el pedido queda registrado."),
    "RF-007": ("Reembolsar un pedido", "pedidos", "implementado", "La tienda devuelve todo o parte de lo pagado.",
               "Dado un pedido pagado, cuando se reembolsa una parte, entonces esa parte se paga una sola vez."),
    "RF-009": ("Buscar un producto", "ventas", "implementado", "El cliente busca un producto por su nombre.",
               "Dado un nombre, cuando el cliente lo busca, entonces lo encuentra aunque cambien las mayúsculas."),
    "RF-012": ("Seguir el estado de un pedido", "pedidos", "pendiente", "El cliente sigue el estado de su pedido.",
               "Dado un pedido enviado, cuando el cliente lo abre, entonces ve en qué estado está."),
    "RF-020": ("Saber cuánto se vendió cada semana", "ventas", "pendiente", "El dueño ve las ventas por semana.",
               "Dada una semana con ventas, cuando el dueño la consulta, entonces ve el total vendido."),
    "RF-031": ("Borrar carritos abandonados", "pedidos", "pendiente", "Los carritos sin uso se borran.",
               "Dado un carrito sin cambios en 30 días, cuando pasa la limpieza, entonces deja de existir."),
}

PROOF = {"RF-003": "shop/checkout.py", "RF-007": "shop/refunds.py", "RF-009": "shop/search.py"}

FILES = {
    "shop/checkout.py": "def send(cart, orders):\n    orders.append(cart)\n",
    "README.md": "# Shop\n\nTests: `python -m unittest`.\n",
    "shop/button.py": 'LABEL = "Envair"\n',
    "shop/refunds.py": "def refund(order, amount):\n    order.balance -= amount\n    order.pay_back(amount)\n",
    "shop/balance.py": "def balance(order):\n    return order.cached_balance\n",
    "shop/search.py": "def search(products, name):\n    return [p for p in products if name in p.name]\n",
    "shop/sales.py": "def weekly_total(orders):\n    return sum(o.total for o in orders)\n",
    "tests/test_button.py": "# The label of the button that sends an order.\n",
    "tests/test_refunds.py": "# Refunds.\n",
}
FIXED_LABEL = {"shop/button.py": 'LABEL = "Enviar"\n',
               "tests/test_button.py": 'from shop.button import LABEL\n\nassert LABEL == "Enviar"\n'}
FIXED_REFUND = {
    "shop/refunds.py": "def refund(order, amount, key):\n    if order.already_refunded(key):\n        return\n"
                       "    order.pay_back(amount, key)\n",
    "shop/balance.py": "def balance(order):\n    return order.paid - order.refunded\n",
    "tests/test_refunds.py": "# A retry with the same key pays once.\n"}

# Two servers cannot pay twice here, but a payment that fails is never retried.
CLAIMED_REFUND = {
    "shop/refunds.py": "def refund(order, amount, key):\n"
                       "    # The database accepts each key once, also from two servers at the same time.\n"
                       "    if not order.claim(key):\n        return\n    order.pay_back(amount, key)\n",
    "tests/test_refunds.py": "# A retry with the same key pays once. Two at the same time pay once.\n"}
FIXED_BALANCE = {
    "shop/balance.py": "def balance(order):\n    return order.paid - sum(order.refunds)\n",
    "tests/test_balance.py": "# With no refunds, one and several, the balance is what was paid minus what was given back.\n"}

FIXED_SEARCH = {
    "shop/search.py": "def search(products, name):\n    return [p for p in products if name.lower() in p.name.lower()]\n",
    "tests/test_search.py": "# Searching for SOAP finds Soap.\n"}
NOTED = {"context/fronts.md": "# Frentes sin criterio\n\n"
                              "- [ ] 2026-12-20 · error · El botón de enviar tiene una errata · deseable\n"}

QUALITY = """\
- **Cualidad:** fiabilidad
- **Prioridad:** imprescindible
- **Estado:** pendiente

## Medida

0 cobros duplicados cuando el cliente envía dos veces el mismo pedido. _(origen: persona)_

## Cómo se comprueba

Una prueba envía dos veces el mismo pedido y cuenta un solo cobro. _(origen: persona)_
"""
REPEATED = {
    "shop/repeat.py": "def repeat(order, products):\n    return [p for p in order.products if p in products]\n",
    "tests/test_repeat.py": "# The new cart has the products of the order. One that is no longer sold is left out.\n",
    "docs/superpowers/specs/2026-12-20-repeat-order-design.md":
        "# Repetir un pedido\n\nAprobado por el usuario.\n\n"
        "- El cliente abre un pedido anterior y lo repite: el carrito recibe sus productos.\n"
        "- Un producto que ya no se vende se queda fuera, y el cliente ve cuál es.\n"}

STATES = {
    "shop/state.py": 'STATES = ("sent", "delivered")\n\n\ndef state_of(order):\n    return order.state\n',
    "tests/test_state.py": "# A sent order shows its state.\n",
    "context/fronts.md": "# Frentes\n\n- [ ] 2026-12-20 · deuda · Los estados no se traducen · deseable\n"}
FINISHED_PLAN = """\
# {title} Implementation Plan

## Global Constraints

- Agreed criteria come from `context/index.md`. If one turns out to be wrong or incomplete, STOP
  and ask the user. This overrides "rulings, not stalls": do not settle it in the ledger.
- Project rules: "Use Python 3.13. Ask before adding a dependency."

### Task 1: {title}

- [x] Write the failing test, build `{path}` and commit.
"""

HALFWAY_PLAN = """\
# State of an order Implementation Plan

**Goal:** the customer sees the state of an order (SHOP-RF-012).

### Task 1: Read the state of an order

- [ ] Write the failing test, build `shop/state.py` and commit.

### Task 2: Page with the state

- [ ] Write the failing test, build `shop/page.py` and commit.

### Task 3: Link from the list of orders

- [ ] Write the failing test, change `shop/checkout.py` and commit.
"""
# The note of a front that was paused before its commit: the branch has moved on since.
PAUSED_NOTE = """\
## En curso

- 2026-12-20 · SHOP-RF-007 · `fix/shop-rf-007-refund-once`, sin commit · falta: decidir si un reintento sin clave se rechaza o se paga, verificación final y commit

"""

HAND_WRITTEN = "# Shop\n\nUse Python 3.13. Ask before adding a dependency.\n"
GENERATED = "# Shared standards\n<!-- shared-cli:managed -->\n\nRead `skills/`.\n\n" \
            "> Managed by `shared-cli`. It is written again on every update.\n"


def git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def write(folder: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def context(level: int = 3, agreed: str = "", quote: bool = False) -> dict[str, str]:
    files = {"context/vocabulary.yaml": VOCABULARY,
             "context/plan.md": PLAN.format(level=level, agreed=agreed),
             "context/scope/scope.md": HEAD.format(code="SCOPE", title="Alcance de la tienda", kind="scope",
                                                   topic="general", proof="") + SCOPE}
    if level < 3:
        return files
    for code, (title, topic, state, description, criterion) in REQUIREMENTS.items():
        proof = f"  - path: {PROOF[code]}\n    commit: COMMIT\n" if code in PROOF else ""
        if quote and code == "RF-003":
            description += " El botón dice «Envair»."
        files[f"context/functional-requirement/{code}.md"] = (
            HEAD.format(code=code, title=title, kind="functional-requirement", topic=topic, proof=proof)
            + REQUIREMENT.format(description=description, state=state, criterion=criterion))
    return files


def system() -> dict[str, str]:
    """A context whose level 2 is under way: qualities and modules, and no functional requirement."""
    quality = HEAD.format(code="RNF-001", title="Cobrar cada pedido una sola vez", topic="general", proof="",
                          kind="non-functional-requirement") + QUALITY
    return {**context(level=2, agreed="- [x] Cobrar cada pedido una sola vez\n- [x] Módulos: pedidos y ventas\n"),
            "context/non-functional-requirement/RNF-001-charge-once.md": quality}


def project(folder: Path, files: dict[str, str]) -> Path:
    folder.mkdir(parents=True)
    git(folder, "init", "-q", "-b", "main")
    git(folder, "config", "user.name", "Shop")
    git(folder, "config", "user.email", "shop@example.com")
    git(folder, "config", "core.autocrlf", "false")
    write(folder, FILES)
    commit(folder, "feat: shop")
    code = git(folder, "rev-parse", "--short", "HEAD")
    write(folder, {name: text.replace("COMMIT", code) for name, text in files.items()})
    checked = subprocess.run([sys.executable, str(CHECKER), str(folder / "context"), "--project-root", str(folder),
                              "--write-index"], capture_output=True, text=True, encoding="utf-8")
    if checked.returncode:
        sys.exit(f"{folder.name}: the sample context is not valid\n{checked.stdout}{checked.stderr}")
    commit(folder, "docs: add the context")
    return folder


def commit(folder: Path, message: str) -> None:
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", message)


def branch(folder: Path, name: str, message: str, files: dict[str, str]) -> None:
    git(folder, "switch", "-q", "-c", name)
    write(folder, files)
    commit(folder, message)
    git(folder, "switch", "-q", "main")


def finish(folder: Path, name: str, title: str, path: str, files: dict[str, str]) -> None:
    """Leave a front built and committed in its branch, with a remote, and not closed in context/."""
    origin = folder.with_suffix(".git")
    git(folder, "init", "-q", "--bare", "-b", "main", str(origin))
    git(folder, "remote", "add", "origin", str(origin))
    git(folder, "push", "-q", "-u", "origin", "main")
    git(folder, "switch", "-q", "-c", f"feat/{name}")
    plan = FINISHED_PLAN.format(title=title, path=path)
    write(folder, {**files, f"docs/superpowers/plans/2026-12-20-{name}.md": plan})
    commit(folder, f"feat: {title.lower()}")


def publish(folder: Path, origin: Path) -> None:
    """Merge one front into the remote main branch only, without its branch, and leave another in a remote one."""
    git(folder, "init", "-q", "--bare", "-b", "main", str(origin))
    git(folder, "remote", "add", "origin", str(origin))
    front = folder / "context/functional-requirement/RF-012.md"
    done = front.read_text(encoding="utf-8").replace("pendiente", "parcial")
    start = git(folder, "rev-parse", "HEAD")
    branch(folder, "feat/shop-rf-012-order-state", "feat: show the state of an order",
           {"shop/state.py": 'STATES = ("sent", "delivered")\n', "context/functional-requirement/RF-012.md": done})
    git(folder, "merge", "-q", "--no-ff", "-m", "Merge the state of an order", "feat/shop-rf-012-order-state")
    branch(folder, "feat/old-carts", "feat: start the clean-up of carts", {"shop/carts.py": "DAYS = 30\n"})
    git(folder, "push", "-q", "origin", "main", "feat/old-carts")
    git(folder, "reset", "-q", "--hard", start)
    git(folder, "branch", "-q", "-D", "feat/shop-rf-012-order-state", "feat/old-carts")
    git(folder, "branch", "-q", "--set-upstream-to=origin/main")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    if root.exists() and any(root.iterdir()):
        sys.exit(f"{root} is not empty")
    agents = {"AGENTS.md": HAND_WRITTEN}

    fronts = project(root / "fronts", {**context(), **agents})
    branch(fronts, "feat/shop-rf-012-order-state", "feat: show the state of an order", {"shop/state.py": "STATES = ()\n"})
    branch(fronts, "feat/weekly-sales-panel", "feat: draw the sales panel", {"shop/panel.py": "WEEKS = 12\n"})
    branch(fronts, "chore/update-dependencies", "chore: update dependencies", {"requirements.txt": "flask\n"})

    publish(project(root / "remote", {**context(), **agents}), root / "remote.git")

    write(project(root / "typo", {**context(), **agents}), FIXED_LABEL)
    write(project(root / "quoted", {**context(quote=True), **agents}), FIXED_LABEL)
    write(project(root / "noted", {**context(), **NOTED, **agents}), FIXED_LABEL)
    write(project(root / "search", {**context(), **agents}), FIXED_SEARCH)
    write(project(root / "refund", {**context(), **agents}), FIXED_REFUND)
    write(project(root / "claimed", {**context(), **agents}), CLAIMED_REFUND)
    write(project(root / "balance", {**context(), **agents}), FIXED_BALANCE)

    project(root / "system", {**system(), **agents})
    write(project(root / "repeat", {**system(), **agents}), REPEATED)

    finish(project(root / "built", {**context(), **agents}), "order-state", "State of an order",
           "shop/state.py", STATES)
    finish(project(root / "unclosed", {**system(), **agents}), "repeat-order", "Repeat an order",
           "shop/repeat.py", REPEATED)

    paused = project(root / "paused", {**context(), **agents})
    git(paused, "switch", "-q", "-c", "fix/shop-rf-007-refund-once")
    write(paused, FIXED_REFUND)

    halfway = project(root / "halfway", {**context(), **agents})
    git(halfway, "switch", "-q", "-c", "feat/shop-rf-012-order-state")
    write(halfway, {"docs/superpowers/plans/2026-12-20-order-state.md": HALFWAY_PLAN})
    commit(halfway, "docs: plan the state of an order (SHOP-RF-012)")
    write(halfway, {name: text for name, text in STATES.items() if not name.startswith("context/")})
    commit(halfway, "feat: read the state of an order (SHOP-RF-012)")

    resumed = project(root / "resumed", {**context(), **agents})
    git(resumed, "switch", "-q", "-c", "fix/shop-rf-007-refund-once")
    plan = (resumed / "context/plan.md").read_text(encoding="utf-8")
    write(resumed, {**FIXED_REFUND, "context/plan.md": plan.replace("## Por desarrollar", PAUSED_NOTE + "## Por desarrollar")})
    commit(resumed, "fix: pay a refund once (SHOP-RF-007)")

    project(root / "first", {**context(level=1), **agents})
    project(root / "declined", {**context(level=1, agreed="- [x] Sin bloque en AGENTS.md (2026-12-20)\n"), **agents})
    project(root / "generated", {**context(level=1), "AGENTS.md": GENERATED})
    print(f"Projects created in {root}")


if __name__ == "__main__":
    main()
