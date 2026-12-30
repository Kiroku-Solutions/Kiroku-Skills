"""Rules a context must follow. Each one takes a Context and returns findings."""

from __future__ import annotations

import os
import re
import subprocess
from collections import Counter
from datetime import date
from pathlib import Path, PurePosixPath, PureWindowsPath

from context_fronts import load_fronts
from context_model import (IMPLEMENTED, OPEN_QUESTIONS, ORIGIN, STATE, STATES, Context, Document,
                           Finding, Section, fold, read_text, visible)

LISTS = ("stacks", "topics", "related", "sources")
FIELDS = ("id", "title", "kind", "status", "project", "stacks", "topics",
          "language", "related", "superseded_by", "sources")
MAY_BE_EMPTY = {"stacks", "related", "superseded_by"}
VALUES = {
    "status": ("current", "historical", "superseded"),
    "language": ("es", "en"),
    "level": ("mandatory", "recommended"),
}
SINGLE = ("scope", "constraint", "limitation")
ESSENTIAL = SINGLE + ("non-functional-requirement", "technology", "adr",
                      "functional-requirement", "user-story")

CRITERIA = ("Criterios de aceptación", "Acceptance criteria")
MEASURE = ("Medida", "Measure")
BENEFIT = ("Para", "So that")

# Sections that must say where their content comes from.
ORIGIN_SECTIONS = {
    "functional-requirement": (CRITERIA,),
    "non-functional-requirement": (MEASURE,),
    "adr": (("Contexto", "Context"), ("Decisión", "Decision")),
}
_ITEM = re.compile(r"^(?:[-*+]|\d+[.)]) ")

_SECRET_NAMES = (r"(?:password|passwd|pwd|contraseña|secret|token|api[_-]?key|access[_-]?key"
                 r"|client[_-]?secret)[\"']?\s*")
_SECRET_VALUE = r"[^\s\"'`,;<>${}*()|]{8,}"
_SECRETS = [re.compile(p, re.I if i else 0) for i, p in (
    (0, r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    (0, r"\bAKIA[0-9A-Z]{16}\b"),
    (0, r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}"),
    (0, r"\bgks_[A-Za-z0-9_-]{20,}"),
    (0, r"\bsk-[A-Za-z0-9_-]{20,}|\bxox[abprs]-[A-Za-z0-9-]{10,}|\bAIza[0-9A-Za-z_-]{35}"),
    (0, r"\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{5,}"),
    (1, _SECRET_NAMES + "=\\s*[\"']?" + _SECRET_VALUE),
    # With a colon it may be prose ("Contraseña: obligatoria"), so a digit is required.
    (1, _SECRET_NAMES + ":\\s*[\"']?(?=[^\\s\"']*\\d)" + _SECRET_VALUE),
    (1, r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:(?!(?:password|pass|pwd|secret)@)[^\s@/<>${}*]+@"),
)]


def redact(text: str) -> str:
    """Hide anything shaped like a credential before showing the text."""
    for pattern in _SECRETS:
        text = pattern.sub("[credential]", text)
    return text


def error(code: str, document: Document, message: str, fix: str, line: int = 1) -> Finding:
    return Finding("error", code, document.rel, line, message, fix)


def warning(code: str, path: str, message: str, fix: str, line: int = 1) -> Finding:
    return Finding("warning", code, path, line, message, fix)


def _check_field(document: Document, name: str) -> Finding | None:
    value = document.meta.get(name)
    if name not in document.meta or (not value and name not in MAY_BE_EMPTY):
        return error("metadata.missing", document, f"The field `{name}` is missing or empty.",
                     f"Add `{name}`; see references/metadata.md.")
    if name in LISTS and value and not isinstance(value, list):
        return error("metadata.value", document, f"`{name}` must be a list.",
                     f"Write it as `{name}: [value]`.")
    if name in LISTS and name != "sources" and not all(isinstance(v, str) for v in value):
        return error("metadata.value", document, f"`{name}` must contain plain text values.",
                     f"Write it as `{name}: [value, other]`.")
    if name not in LISTS and not isinstance(value, str):
        return error("metadata.value", document, f"`{name}` must be a single value.",
                     f"Write it as `{name}: value`.")
    if name in VALUES and value not in VALUES[name]:
        return error("metadata.value", document, f"`{name}: {value}` is not valid.",
                     f"Use one of: {', '.join(VALUES[name])}.")
    return None


def check_metadata(ctx: Context) -> list[Finding]:
    findings = []
    for document in ctx.documents:
        fields = FIELDS + (("level",) if document.kind == "directive" else ())
        findings += [f for f in (_check_field(document, n) for n in fields) if f]
        folder = document.rel.split("/")[0]
        if document.kind and folder != document.kind:
            findings.append(error("metadata.folder", document,
                                  f"A `{document.kind}` document is in `{folder}`.",
                                  f"Move it to `{document.kind}/` or correct `kind`."))
    return findings


def _is_current(document: Document) -> bool:
    return document.meta.get("status") not in ("superseded", "historical")


def check_identifiers(ctx: Context) -> list[Finding]:
    findings = []
    prefix = ctx.vocabulary.prefix
    ids = Counter(d.id for d in ctx.documents if d.id)
    kinds = Counter(d.kind for d in ctx.documents if _is_current(d))
    for document in ctx.documents:
        if ids[document.id] > 1:
            findings.append(error("id.duplicate", document, f"`{document.id}` is repeated.",
                                  "Give the newer document the next free number."))
        if prefix and document.id and not document.id.startswith(prefix + "-"):
            findings.append(error("id.prefix", document,
                                  f"`{document.id}` lacks the project prefix.",
                                  f"Write it as `{prefix}-{document.id}`."))
        if document.kind in SINGLE and kinds[document.kind] > 1 and _is_current(document):
            findings.append(error("id.single", document,
                                  f"There is more than one `{document.kind}` document.",
                                  "Merge them; each project has one with the full list."))
    return findings


def check_vocabulary(ctx: Context) -> list[Finding]:
    vocabulary = ctx.vocabulary
    if not vocabulary.project:
        return []  # Already reported when loading; anything else would be noise.
    findings = [Finding("error", "vocabulary.module", "vocabulary.yaml", 1,
                        f"The module `{module}` is not a topic.", "Add it to `topics` too.")
                for module in sorted(vocabulary.modules - vocabulary.topics)]
    for document in ctx.documents:
        project = document.meta.get("project")
        if project and project != vocabulary.project:
            findings.append(error("vocabulary.project", document,
                                  f"`project: {project}` is not this project.",
                                  f"Use `{vocabulary.project}`."))
        used = [("kind", [document.kind] if document.kind else [], vocabulary.kinds)]
        used += [(name, document.items(name), known) for name, known in (
            ("topics", vocabulary.topics), ("stacks", vocabulary.stacks),
            ("applies_to", vocabulary.task_types))]
        for name, values, known in used:
            findings += [error("vocabulary.unknown", document,
                               f"`{value}` is not a known value for `{name}`.",
                               "Use an existing value, or propose this one to the user.")
                         for value in values if isinstance(value, str) and value not in known]
    return findings


def _check_story(document: Document, kinds: dict[str, str]) -> Finding | None:
    linked = {kinds.get(i) for i in document.items("related") if isinstance(i, str)}
    if document.kind != "user-story" or "functional-requirement" in linked:
        return None
    return warning("coverage.story", document.rel, "The story does not name its requirement.",
                   "Add the requirement it details to `related`.")


def _check_module(document: Document, modules: set[str]) -> Finding | None:
    if document.kind != "functional-requirement" or modules.intersection(
            t for t in document.items("topics") if isinstance(t, str)):
        return None
    return warning("coverage.module", document.rel, "The requirement belongs to no module.",
                   "Add the topic of its module to `topics`.")


def check_references(ctx: Context) -> list[Finding]:
    findings = []
    kinds = {d.id: d.kind for d in ctx.documents if d.id}
    for document in ctx.documents:
        targets = [(n, document.meta.get(n)) for n in ("modifies", "superseded_by")]
        targets += [("related", target) for target in document.items("related")]
        findings += [error("reference.missing", document,
                           f"`{name}` names `{target}`, which does not exist.",
                           "Correct the identifier or create that document first.")
                     for name, target in targets
                     if target and isinstance(target, str) and target not in kinds]
        if document.meta.get("status") == "superseded" and not document.meta.get("superseded_by"):
            findings.append(error("reference.superseded", document,
                                  "It is superseded but does not say by what.",
                                  "Fill in `superseded_by`."))
        if _is_current(document):
            findings += [f for f in (_check_story(document, kinds),
                                     _check_module(document, ctx.vocabulary.modules)) if f]
    present = {"user-story" if d.kind == "use-case" else d.kind for d in ctx.documents}
    findings += [warning("coverage.area", "plan.md", f"There is no `{kind}` document yet.",
                         "Complete that level, or list it under `not_applicable` with a reason.")
                 for kind in ESSENTIAL if kind not in present | set(ctx.not_applicable)]
    return findings


# Git sets these for its hooks; with them, `git -C folder` still acts on the hook's repository.
_GIT_LOCATION = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_PREFIX",
                 "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE")


def git_environment() -> dict[str, str]:
    """The environment for a Git command that must act on the folder it is given."""
    # Hooks and filters run by Git have no use for the token that publishes.
    hidden = (*_GIT_LOCATION, "GAKUSHA_PUBLISH_TOKEN")
    kept = {name: value for name, value in os.environ.items() if name.upper() not in hidden}
    # `git replace` swaps contents in this clone only: what counts is what everyone else has.
    return {**kept, "GIT_NO_REPLACE_OBJECTS": "1"}


def _git(root: Path, *args: str) -> bool:
    command = ["git", "--literal-pathspecs", "-C", str(root), *args]
    try:
        result = subprocess.run(command, capture_output=True, env=git_environment())
        return result.returncode == 0
    except FileNotFoundError:
        return False


def _is_date(value) -> bool:
    try:
        return isinstance(value, str) and len(value) == 10 and bool(date.fromisoformat(value))
    except ValueError:
        return False


def _differs(root: Path, commit: str, path: str) -> bool:
    return not _git(root, "diff", "--quiet", "--no-ext-diff", "--no-textconv", commit, "--", path)


def _check_path(document: Document, source: dict, root: Path, has_git: bool) -> Finding | None:
    path, commit = source["path"], source.get("commit")
    if "\\" in path or PureWindowsPath(path).anchor or ".." in PurePosixPath(path).parts:
        return error("source.outside", document, f"`{path}` is not a path inside the project.",
                     "Write it relative to the project root, with `/`.")
    if not commit:
        if not _is_date(source.get("date")):
            return error("source.date", document, f"`{path}` has neither commit nor date.",
                         "Add `commit`, or `date: YYYY-MM-DD` if it is not committed.")
        if not (root / path).exists():
            return error("source.not-found", document, f"`{path}` does not exist.",
                         "Cite a file that supports the document.")
        if (has_git and _is_current(document) and _git(root, "cat-file", "-e", f"HEAD:./{path}")
                and not _differs(root, "HEAD", path)):
            return warning("source.dated", document.rel, f"`{path}` is committed now.",
                           "Check that it still supports the document, then cite the commit "
                           "instead of the date.")
        return None
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
        return error("source.invalid", document, f"`{commit}` is not a commit.",
                     "Use its hexadecimal identifier, with 7 to 40 characters.")
    if not has_git:
        return error("source.no-git", document, "It cites a commit but the project has no Git.",
                     "Use `date: YYYY-MM-DD` instead of `commit`.")
    # `./` makes Git resolve the path from the project, not from the repository root.
    if not _git(root, "cat-file", "-e", f"{commit}:./{path}"):
        return error("source.not-found", document, f"`{path}` does not exist in `{commit}`.",
                     "Cite a file and commit that support the document.")
    if _is_current(document) and _differs(root, commit, path):
        return warning("source.changed", document.rel, f"`{path}` changed since `{commit}`.",
                       "Check that the document still holds, then update the commit.")
    return None


def _check_source(document: Document, source, root: Path | None, has_git: bool) -> Finding | None:
    names = ("path", "person", "document")
    used = [n for n in names if isinstance(source, dict) and source.get(n)]
    if len(used) != 1 or not all(isinstance(v, str) for v in source.values()):
        return error("source.invalid", document, "A source must have exactly one origin.",
                     "Use one of `path`, `person` or `document` per source.")
    if used == ["path"]:
        return _check_path(document, source, root, has_git) if root else None
    if not _is_date(source.get("date")):
        return error("source.date", document, f"The source `{source[used[0]]}` has no valid date.",
                     "Add `date: YYYY-MM-DD`.")
    return None


def check_sources(ctx: Context, project_root: Path | None) -> list[Finding]:
    findings = []
    has_git = bool(project_root) and _git(project_root, "rev-parse", "--is-inside-work-tree")
    unchecked = False
    for document in ctx.documents:
        sources = document.items("sources")
        findings += [f for f in (_check_source(document, s, project_root, has_git)
                                 for s in sources) if f]
        mappings = [s for s in sources if isinstance(s, dict)]
        unchecked |= not project_root and any(s.get("path") for s in mappings)
        if document.meta.get("level") == "mandatory" and not any(
                s.get("person") for s in mappings):
            findings.append(error("source.mandatory", document,
                                  "It is mandatory, but no person decided so.",
                                  "Ask the user, or use `level: recommended`."))
    if unchecked:
        findings.append(warning("source.unchecked", ".", "The cited files were not checked.",
                                "Pass the project folder with --project-root."))
    return findings


def _check_criteria(document: Document) -> Finding | None:
    section = document.section(*CRITERIA)
    if section and any(_ITEM.match(line) for line in section.text.split("\n")):
        return None
    return error("content.criteria", document, "It has no acceptance criteria.",
                 "List them as situation, action and observable result.",
                 section.line if section else 1)


def _check_measure(document: Document) -> Finding | None:
    section = document.section(*MEASURE)
    if section and re.search(r"\d", ORIGIN.sub("", section.text)):
        return None
    return error("content.measure", document, "The quality has no measure.",
                 "Write a figure someone can check, such as `under 300 ms`.",
                 section.line if section else 1)


def _check_state(document: Document) -> Finding | None:
    value, line = document.field(*STATE)
    state = fold(ORIGIN.sub("", value))
    if state not in STATES:
        return error("content.state", document, f"The state `{value}` is not valid.",
                     f"Use one of: {', '.join(STATES[::2])}.", line)
    if state in IMPLEMENTED and not any(isinstance(s, dict) and s.get("path")
                                        for s in document.items("sources")):
        return error("content.evidence", document, "It is implemented but cites no file.",
                     "Add the code or test that proves it to `sources`.", line)
    return None


def check_content(ctx: Context) -> list[Finding]:
    findings = []
    for document in filter(_is_current, ctx.documents):
        questions = document.has_open_questions()
        checks = []
        if document.kind in ("functional-requirement", "user-story") and not questions:
            checks.append(_check_criteria)
        if document.kind == "non-functional-requirement" and not questions:
            checks.append(_check_measure)
        if document.kind in ("functional-requirement", "non-functional-requirement"):
            checks.append(_check_state)
        findings += [f for f in (check(document) for check in checks) if f]
        if questions:
            findings.append(warning("questions.open", document.rel, "It has open questions.",
                                    "Settle with the user the ones that matter for the work. "
                                    "Publishing does not wait for them.",
                                    document.section(*OPEN_QUESTIONS).line))
    return findings


def _scope_units(section: Section) -> list[tuple[str, int]]:
    """Split a section into its top-level list items, or return it whole."""
    units: list[tuple[str, int]] = []
    for offset, line in enumerate(section.text.split("\n"), start=1):
        if _ITEM.match(line):
            units.append((line, section.line + offset))
        elif units:
            units[-1] = (units[-1][0] + "\n" + line, units[-1][1])
    return units or [(section.text, section.line)]


def _origin_units(document: Document) -> list[tuple[str, int]]:
    """Return the pieces of text that must carry an origin, with their line."""
    if document.kind == "user-story":
        return [document.field(*BENEFIT)]
    if document.kind in ORIGIN_SECTIONS:
        found = [document.section(*names) for names in ORIGIN_SECTIONS[document.kind]]
        return [(s.text, s.line) if s else ("", 1) for s in found]
    is_map = document.kind == "architecture" and document.rel.endswith("-modules.md")
    if document.kind not in SINGLE and not is_map:
        return []
    questions = {fold(q) for q in OPEN_QUESTIONS}
    sections = [s for s in document.sections() if fold(s.title) not in questions]
    if document.kind == "scope":
        units = [unit for section in sections for unit in _scope_units(section)]
    else:
        units = [(s.text, s.line) for s in sections]
    return units or [("", 1)]


def _check_origin(document: Document, value: str, line: int) -> Finding | None:
    sources = [s for s in document.items("sources") if isinstance(s, dict)]
    cited = {n: {s[n] for s in sources if isinstance(s.get(n), str)}
             for n in ("path", "person", "document")}
    value = value.strip().strip("`")
    name = fold(value)
    if name in ("pendiente", "pending"):
        if document.has_open_questions():
            return None
        return error("origin.pending", document, "Something is pending without a question.",
                     "Write what is missing under open questions.", line)
    if name in ("persona", "person", "delegada", "delegated"):
        known = bool(cited["person"])
    elif re.match(r"(documento|document):", name):
        known = name.split(":", 1)[1].strip() in {fold(d) for d in cited["document"]}
    else:
        known = value in cited["path"] or re.sub(r":\d+$", "", value) in cited["path"]
    if known:
        return None
    return error("origin.unknown", document, f"The origin `{value}` is not in `sources`.",
                 "Add it to `sources`, or correct the origin.", line)


def check_origins(ctx: Context) -> list[Finding]:
    findings = []
    for document in filter(_is_current, ctx.documents):
        findings += [error("origin.missing", document, "It does not say where this comes from.",
                           "End it with `_(origen: ...)_`; see references/metadata.md.", line)
                     for text, line in _origin_units(document) if not ORIGIN.search(text)]
        for offset, line in enumerate(visible(document.body).split("\n")):
            findings += [f for f in (_check_origin(document, value, document.body_line + offset)
                                     for value in ORIGIN.findall(line)) if f]
    return findings


def check_secrets(ctx: Context) -> list[Finding]:
    findings = []
    for path in sorted(ctx.root.rglob("*")):
        relative = path.relative_to(ctx.root)
        if path.suffix not in (".md", ".yaml", ".yml") or any(
                part.startswith(".") for part in relative.parts):
            continue
        try:
            text = read_text(path)
        except UnicodeDecodeError:
            text = path.read_text(encoding="latin-1")
        findings += [Finding("error", "secret.found", relative.as_posix(), number,
                             "This looks like a credential.",
                             "Remove it, and replace it wherever it was in use.")
                     for number, line in enumerate(text.split("\n"), start=1)
                     if any(pattern.search(line) for pattern in _SECRETS)]
    return findings


def run_rules(ctx: Context, project_root: Path | None) -> list[Finding]:
    rules = (check_metadata, check_identifiers, check_vocabulary, check_references,
             check_content, check_origins, check_secrets)
    findings = ctx.findings + [finding for rule in rules for finding in rule(ctx)]
    return findings + load_fronts(ctx).findings + check_sources(ctx, project_root)
