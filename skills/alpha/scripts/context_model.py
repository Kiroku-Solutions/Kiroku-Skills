"""Read a context folder: documents, vocabulary and working plan."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ASSETS = Path(__file__).resolve().parents[1] / "assets"
WORKING_FILES = {"index.md", "plan.md", "fronts.md"}
IGNORED_FOLDERS = {"superpowers"}  # Designs and plans of work in progress.
OPEN_QUESTIONS = ("Preguntas abiertas", "Open questions")
STATE = ("Estado", "State")
IMPLEMENTED = ("implementado", "implemented")
STATES = IMPLEMENTED + ("parcial", "partial", "pendiente", "pending")
PRIORITY = ("Prioridad", "Priority")
PRIORITIES = ("imprescindible", "essential", "importante", "important", "deseable", "desirable")
ORIGIN = re.compile(r"_\((?:origen|source):\s*(.+?)\)_", re.I)

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FIELD = re.compile(r"^(?:[-*+] )?\*\*(.+?):\*\*\s*(.*)$")
_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)


@dataclass(frozen=True)
class Finding:
    level: str
    code: str
    path: str
    line: int
    message: str
    fix: str


@dataclass
class Section:
    title: str
    text: str
    line: int


def fold(text: str) -> str:
    """Lowercase without accents, so headings match however they are typed."""
    plain = unicodedata.normalize("NFD", text)
    return "".join(c for c in plain if not unicodedata.combining(c)).casefold().strip()


def visible(text: str) -> str:
    """Blank out code fences and HTML comments, keeping the line numbers."""
    lines, fence = [], ""
    for line in text.split("\n"):
        match = _FENCE.match(line)
        if fence:
            closes = match and match[1].startswith(fence) and not match[2].strip()
            fence = "" if closes else fence
            lines.append("")
        elif match:
            fence = match[1]
            lines.append("")
        else:
            lines.append(line)
    return _COMMENT.sub(lambda m: "\n" * m[0].count("\n"), "\n".join(lines))


@dataclass
class Document:
    path: Path
    rel: str
    meta: dict
    body: str
    body_line: int

    @property
    def id(self) -> str:
        value = self.meta.get("id")
        return value if isinstance(value, str) else ""

    @property
    def kind(self) -> str:
        value = self.meta.get("kind")
        return value if isinstance(value, str) else ""

    def items(self, name: str) -> list:
        value = self.meta.get(name)
        return value if isinstance(value, list) else []

    def sections(self) -> list[Section]:
        found: list[Section] = []
        for offset, line in enumerate(visible(self.body).split("\n")):
            if line.startswith("## "):
                found.append(Section(line[3:].strip(), "", self.body_line + offset))
            elif found:
                found[-1].text += line + "\n"
        return found

    def section(self, *names: str) -> Section | None:
        wanted = {fold(n) for n in names}
        return next((s for s in self.sections() if fold(s.title) in wanted), None)

    def field(self, *names: str) -> tuple[str, int]:
        """Return the value and line of the first `**Name:** value` found, or ("", 1)."""
        found: dict[str, tuple[str, int]] = {}
        for offset, line in enumerate(visible(self.body).split("\n")):
            match = _FIELD.match(line)
            if match:
                found.setdefault(fold(match[1]), (match[2].strip(), self.body_line + offset))
        return next((found[fold(n)] for n in names if fold(n) in found), ("", 1))

    def has_open_questions(self) -> bool:
        section = self.section(*OPEN_QUESTIONS)
        return bool(section and section.text.strip())


@dataclass
class Vocabulary:
    project: str = ""
    prefix: str = ""
    language: str = ""
    modules: set[str] = field(default_factory=set)
    topics: set[str] = field(default_factory=set)
    stacks: set[str] = field(default_factory=set)
    kinds: dict[str, str] = field(default_factory=dict)
    task_types: set[str] = field(default_factory=set)


@dataclass
class Context:
    root: Path
    documents: list[Document]
    vocabulary: Vocabulary
    not_applicable: dict[str, str]
    plan_questions: str
    published: dict[str, tuple[str, str]]
    findings: list[Finding]


def _load_yaml(text: str):
    # BaseLoader keeps every scalar as text: 0123456 is a commit, not a number.
    return yaml.load(text, Loader=yaml.BaseLoader)


def split_metadata(text: str) -> tuple[str | None, str, int]:
    """Return frontmatter, body and the line where the body starts."""
    lines = text.split("\n")
    if lines[0].rstrip() == "---":
        for number, line in enumerate(lines[1:], start=1):
            if line.rstrip() == "---":
                return "\n".join(lines[1:number]), "\n".join(lines[number + 1:]), number + 2
    return None, text, 1


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _error(code: str, path: str, message: str, fix: str, line: int = 1) -> Finding:
    return Finding("error", code, path, line, message, fix)


def _parse(path: Path, rel: str, findings: list[Finding]) -> Document | None:
    try:
        header, body, body_line = split_metadata(read_text(path))
    except UnicodeDecodeError:
        findings.append(_error("file.encoding", rel, "The file is not UTF-8.",
                               "Save it again as UTF-8."))
        return None
    if header is None:
        findings.append(_error("metadata.missing", rel, "The document has no metadata block.",
                               "Start it with the fields in references/metadata.md."))
        return None
    try:
        meta = _load_yaml(header)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        findings.append(_error("metadata.invalid", rel, "The metadata is not valid YAML.",
                               "Fix the syntax near this line.", mark.line + 2 if mark else 1))
        return None
    if not isinstance(meta, dict):
        findings.append(_error("metadata.invalid", rel, "The metadata is not a list of fields.",
                               "Write one `field: value` per line."))
        return None
    return Document(path, rel, meta, body, body_line)


def _names(value) -> set[str]:
    """Accept both `[a, b]` and a list of mappings with a `name`."""
    items = value if isinstance(value, list) else []
    return {i["name"] if isinstance(i, dict) and "name" in i else i
            for i in items if isinstance(i, str) or (isinstance(i, dict) and "name" in i)}


def _merge(vocabulary: Vocabulary, data: dict) -> None:
    vocabulary.topics |= _names(data.get("topics"))
    vocabulary.stacks |= _names(data.get("stacks"))
    vocabulary.task_types |= _names(data.get("task_types"))
    for kind in data.get("kinds") or []:
        if isinstance(kind, dict) and kind.get("name"):
            vocabulary.kinds.setdefault(kind["name"], kind.get("code", ""))
        elif isinstance(kind, str):
            vocabulary.kinds.setdefault(kind, "")


def _load_vocabulary(root: Path, findings: list[Finding]) -> Vocabulary:
    vocabulary = Vocabulary()
    _merge(vocabulary, _load_yaml(read_text(ASSETS / "vocabulary.yaml")))
    path = root / "vocabulary.yaml"
    if not path.is_file():
        findings.append(_error("vocabulary.missing", path.name,
                               "The context has no vocabulary.yaml.",
                               "Create it from assets/templates/vocabulary.yaml."))
        return vocabulary
    try:
        data = _load_yaml(read_text(path))
    except (yaml.YAMLError, UnicodeDecodeError):
        data = None
    missing = [k for k in ("project", "prefix", "language")
               if not isinstance(data, dict) or not data.get(k)]
    if missing:
        findings.append(_error("vocabulary.invalid", path.name,
                               f"The vocabulary cannot be read or lacks: {', '.join(missing)}.",
                               "Complete it following assets/templates/vocabulary.yaml."))
        return vocabulary
    vocabulary.project = data["project"]
    vocabulary.prefix = data["prefix"]
    vocabulary.language = data["language"]
    vocabulary.modules = _names(data.get("modules"))
    _merge(vocabulary, data)
    return vocabulary


def _load_plan(root: Path, findings: list[Finding]) -> tuple[dict[str, str], str]:
    path = root / "plan.md"
    if not path.is_file():
        return {}, ""
    try:
        header, body, line = split_metadata(read_text(path))
        meta = _load_yaml(header or "") or {}
    except (yaml.YAMLError, UnicodeDecodeError):
        findings.append(_error("plan.invalid", path.name, "plan.md cannot be read.",
                               "Fix its metadata block and save it as UTF-8."))
        return {}, ""
    skipped = meta.get("not_applicable") if isinstance(meta, dict) else None
    plan = Document(path, path.name, {}, body, line)
    section = plan.section(*OPEN_QUESTIONS)
    return (skipped if isinstance(skipped, dict) else {}), (section.text.strip() if section else "")


def _load_published(content: Path) -> dict[str, tuple[str, str]]:
    found = {}
    for path in sorted((content / "projects").glob("*/*/**/*.md")):
        # Its problems belong to the published folder, so they are not reported here.
        document = _parse(path, path.name, [])
        if document and document.id:
            found[document.id] = (document.meta.get("project"), document.kind)
    return found


def load_context(root: Path, published: Path | None = None) -> Context:
    root = Path(root)
    findings: list[Finding] = []
    documents = []
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root)
        if (relative.as_posix() in WORKING_FILES or relative.parts[0] in IGNORED_FOLDERS
                or any(p.startswith(".") for p in relative.parts)):
            continue
        document = _parse(path, relative.as_posix(), findings)
        if document:
            documents.append(document)
    vocabulary = _load_vocabulary(root, findings)
    if published and (published / "vocabulary.yaml").is_file():
        _merge(vocabulary, _load_yaml(read_text(published / "vocabulary.yaml")) or {})
    not_applicable, questions = _load_plan(root, findings)
    return Context(root, documents, vocabulary, not_applicable, questions,
                   _load_published(published) if published else {}, findings)
