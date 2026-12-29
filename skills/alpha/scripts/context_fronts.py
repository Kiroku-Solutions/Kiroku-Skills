"""Pending work: agreed requirements without a document, and what no requirement covers."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import quote

from context_model import (IMPLEMENTED, ORIGIN, PRIORITIES, PRIORITY, STATE, STATES, Context,
                           Document, Finding, fold, read_text, split_metadata, visible)

TO_DEVELOP = ("Por desarrollar", "To develop")
TYPES = ("error", "deuda", "debt", "operación", "operation")
SEPARATOR = " · "

_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
_OPEN = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[ \] (.*)$")


@dataclass(frozen=True)
class Pending:
    """An agreed requirement that has no document yet."""

    title: str
    module: str
    priority: str
    state: str
    line: int


@dataclass(frozen=True)
class Extra:
    """Work that no requirement covers."""

    date: str
    type: str
    text: str
    priority: str
    line: int


@dataclass
class Fronts:
    pending: list[Pending] = field(default_factory=list)
    extras: list[Extra] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    has_list: bool = False
    unread: int = 0


def _known(value: str, values: tuple[str, ...]) -> bool:
    return fold(value) in {fold(v) for v in values}


def _is_date(value: str) -> bool:
    try:
        return len(value) == 10 and bool(date.fromisoformat(value))
    except ValueError:
        return False


def _entries(text: str, first_line: int):
    """Yield (line number, text or None) per entry; None when it is not an open task.

    Anything else that is written there counts as an entry, so that no work is lost in silence.
    """
    entry: tuple[int, str] | None = None
    for number, line in enumerate(visible(text).split("\n"), start=first_line):
        line = line.rstrip()
        if entry and line[:1].isspace() and not _ITEM.match(line):
            entry = entry[0], f"{entry[1]} {line.strip()}"  # The entry goes on in this line.
            continue
        if entry:
            yield entry
            entry = None
        match = _OPEN.match(line)
        if match:
            entry = number, match[1]
        elif line.strip() and not line.startswith("#"):
            yield number, None
    if entry:
        yield entry


def _read(ctx: Context, name: str) -> Document | None:
    path = ctx.root / name
    if not path.is_file():
        return None
    _, body, line = split_metadata(read_text(path))
    return Document(path, name, {}, body, line)


def _pending(text: str | None, line: int, modules: set[str]) -> Pending | str:
    """Return the entry, or what is wrong with it."""
    # From the right, because a title may contain the separator.
    parts = [p.strip() for p in (text or "").rsplit(SEPARATOR, 3)]
    if len(parts) != 4 or not all(parts):
        return "It is not `- [ ] title · module · priority · state`."
    entry = Pending(*parts, line)
    if entry.module not in modules:
        return f"The module `{entry.module}` is not in vocabulary.yaml."
    if not _known(entry.priority, PRIORITIES):
        return f"The priority `{entry.priority}` is not valid."
    if not _known(entry.state, STATES):
        return f"The state `{entry.state}` is not valid."
    return entry


def _extra(text: str | None, line: int) -> Extra | str:
    parts = [p.strip() for p in (text or "").split(SEPARATOR, 2)]
    parts = parts[:2] + [p.strip() for p in parts[-1].rsplit(SEPARATOR, 1)]
    if len(parts) != 4 or not all(parts):
        return "It is not `- [ ] date · type · what happens · priority`."
    entry = Extra(*parts, line)
    if not _is_date(entry.date):
        return f"`{entry.date}` is not a date like 2026-12-28."
    if not _known(entry.type, TYPES):
        return f"The type `{entry.type}` is not valid."
    if not _known(entry.priority, PRIORITIES):
        return f"The priority `{entry.priority}` is not valid."
    return entry


def _requirements(ctx: Context) -> list[Document]:
    return [d for d in ctx.documents if d.meta.get("status") not in ("superseded", "historical")
            and d.kind in ("functional-requirement", "non-functional-requirement")]


def _modules(document: Document, ctx: Context) -> list[str]:
    return [t for t in document.items("topics")
            if isinstance(t, str) and t in ctx.vocabulary.modules]


def _document_of(entry: Pending, ctx: Context) -> Document | None:
    """Two modules may have a requirement with the same title, so the title is not enough."""
    return next((d for d in _requirements(ctx)
                 if fold(str(d.meta.get("title", ""))) == fold(entry.title)
                 and entry.module in (_modules(d, ctx) or [entry.module])), None)


def load_fronts(ctx: Context) -> Fronts:
    fronts = Fronts()

    def keep(entry, target: list, code: str, name: str, number: int) -> None:
        if isinstance(entry, str):
            fronts.unread += 1
            fronts.findings.append(Finding("warning", code, name, number, entry,
                                           "Correct the line, or delete it if it is done."))
        elif isinstance(entry, Pending) and (document := _document_of(entry, ctx)):
            fronts.findings.append(Finding(
                "warning", code, name, number, f"`{document.rel}` has the same title and module.",
                "Delete the line if it is the same requirement. If not, change its title."))
        else:
            target.append(entry)

    try:
        plan = _read(ctx, "plan.md")
    except UnicodeDecodeError:
        plan = None  # Already reported as plan.invalid.
    wanted = {fold(name) for name in TO_DEVELOP}
    for section in plan.sections() if plan else []:
        if fold(section.title) not in wanted:
            continue
        fronts.has_list = True
        for number, text in _entries(section.text, section.line + 1):
            keep(_pending(text, number, ctx.vocabulary.modules), fronts.pending,
                 "plan.pending", "plan.md", number)
    try:
        extras = _read(ctx, "fronts.md")
    except UnicodeDecodeError:
        keep("The file is not UTF-8.", [], "fronts.line", "fronts.md", 1)
        return fronts
    if extras:
        for number, text in _entries(extras.body, extras.body_line):
            keep(_extra(text, number), fronts.extras, "fronts.line", "fronts.md", number)
    return fronts


def _rank(priority: str, state: str) -> tuple[int, int]:
    """Most urgent first; at the same priority, finish what is half done before starting."""
    names = [fold(p) for p in PRIORITIES]
    known = fold(priority) in names
    # Each priority is there twice, in Spanish and in English.
    urgency = names.index(fold(priority)) // 2 if known else len(names)
    states = [fold(s) for s in STATES]
    return urgency, states.index(fold(state)) // 2 if fold(state) in states else len(states)


def _cells(*values: str) -> str:
    return f"| {' | '.join(value.replace('|', chr(92) + '|') for value in values)} |"


def render_fronts(ctx: Context, text: dict) -> list[str]:
    """Return the section of the index that lists what is left to build or fix."""
    fronts = load_fronts(ctx)
    rows = []
    for document in _requirements(ctx):
        state, priority = (ORIGIN.sub("", document.field(*names)[0]).strip()
                           for names in (STATE, PRIORITY))
        if not _known(state, STATES) or _known(state, IMPLEMENTED):
            continue
        name = document.id or document.rel
        rows.append((_rank(priority, state), name, _cells(
            f"[{name}]({quote(document.rel, safe='/()')}) {document.meta.get('title', '')}",
            ", ".join(_modules(document, ctx)) or "—",
            priority if _known(priority, PRIORITIES) else "—", state,
            text["yes"] if document.has_open_questions() else text["no"])))
    built = [p for p in fronts.pending if _known(p.state, IMPLEMENTED)]
    rows += [(_rank(p.priority, p.state), p.title, _cells(
        f"{p.title} ({text['undetailed']})", p.module, p.priority, p.state, "—"))
        for p in fronts.pending if p not in built]
    rows += [(_rank(e.priority, e.type), e.text, _cells(e.text, "—", e.priority, e.type, "—"))
             for e in fronts.extras]

    notes = []
    if built:
        notes.append(f"- {text['built'].format(len(built))}")
    covered = {m for d in _requirements(ctx) for m in _modules(d, ctx)}
    empty = sorted(ctx.vocabulary.modules - covered - {p.module for p in fronts.pending})
    if empty and "functional-requirement" not in ctx.not_applicable:
        notes.append(f"- {text['empty_modules']}: {', '.join(empty)}.")
    if fronts.unread:
        notes.append(f"- {text['unread'].format(fronts.unread)}")
    old_plan = not fronts.has_list and (ctx.root / "plan.md").is_file()
    if old_plan:
        notes.append(f"- {text['old_plan']}")

    lines = [f"## {text['fronts']}", ""]
    if rows:
        lines += [_cells(*text["front_columns"]), "|---|---|---|---|---|",
                  *(row for _, _, row in sorted(rows)), ""]
    elif not fronts.unread and not old_plan:
        lines += [text["none"], ""]
    return lines + (notes + [""] if notes else [])
