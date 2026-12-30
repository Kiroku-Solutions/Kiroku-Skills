"""List the documents of a project, if Git holds a copy, and what still uses them. Read only.

Exit code: 0 done, 1 a document given to --check cannot be deleted yet, 2 cannot run.
"""

from __future__ import annotations

import argparse
import codecs
import hashlib
import os
import posixpath
import re
import subprocess
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

from check_context import _use_utf8, resolve_project_root  # First: it explains a missing PyYAML.
from context_model import ORIGIN, load_context, split_metadata, visible
from context_rules import git_environment

SAVED, BRANCH, CHANGED, NONE = "saved", "branch", "changed", "none"

# Folder -> name patterns of what counts as a document in it. `.codex` also holds settings.
AGENT_FOLDERS = {".claude/agents": "*", ".codex/agents": "*", ".codex": "*.md",
                 ".cursor/rules": "*"}
COPILOT = ".github/copilot-instructions.md"
CREDENTIALS = (".env*", "*.pem", "*.key", "*.pfx", "*.p12", "auth.json", "credentials*")
DEPENDENCIES = {"node_modules", ".git"}
# Only for projects without Git, where nothing else says what is generated.
GENERATED = {"__pycache__", ".venv", "venv", "bin", "obj", "dist", "build", "target", "coverage",
             ".next", ".svelte-kit", "worktrees"}
TEXT_DOCUMENTS = {".md", ".mdx", ".mdc", ".markdown", ".rst", ".adoc"}
LARGEST = 1_000_000
COPY_WARNINGS = {NONE: "has no copy in Git", CHANGED: "has unsaved changes",
                 BRANCH: "is only saved in this branch"}

_LINKS = re.compile(r"""\]\(\s*(?:<([^>\n]*)>|((?:[^()\s]|\([^()\s]*\))+))  # [text](target), <target>
                        |^[ \t]*\[[^\]\n]+\]:[ \t]*(\S+)       # [name]: target
                        |\b(?:src|href)=["']([^"'\n]+)["']
                        |(?<![\w@/.])@([\w./-]+\.md)\b           # @import""", re.M | re.X)
_ADDRESS = re.compile(r"^(?:[a-z][a-z0-9+.-]*:(?!\d+$)|//|#|$)", re.I)
# A path may come after `./`, `../` or a variable, but not after another folder.
_START = r"(?<![\w/\\.$-])(?:\$\w+[/\\]|(?:\.{0,2}[/\\])*)"


@dataclass(frozen=True, order=True)
class Reference:
    """Something that names a document: `cited` by the context, `linked` or `used`."""

    target: str
    source: str
    line: int
    kind: str


def _git(root: Path, *args: str) -> str | None:
    """Return the output of a Git command, or None when it fails or Git is missing."""
    command = ["git", "--literal-pathspecs", "-C", str(root), *args]
    try:
        result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace",
                                env=git_environment())
    except FileNotFoundError:
        return None
    return result.stdout if result.returncode == 0 else None


def _names(output: str | None) -> set[str]:
    return set(filter(None, (output or "").split("\0")))


def _holds_credentials(name: str) -> bool:
    name = name.lower()
    return name != ".env.example" and any(fnmatch(name, pattern) for pattern in CREDENTIALS)


def _label(root: Path, context: Path, path: Path) -> str:
    """Name a file from the project, or as `context/...` when the context is somewhere else."""
    if path.is_relative_to(root):
        return path.relative_to(root).as_posix()
    return f"context/{path.relative_to(context).as_posix()}"


def _place(root: Path, context: Path, label: str) -> Path:
    if label.startswith("context/") and not context.is_relative_to(root):
        return context / label.removeprefix("context/")
    return root / label


def find_documents(root: Path, context: Path) -> list[str]:
    """Return the documents and the rules for agents, relative to the project."""
    root, context = Path(root).resolve(), Path(context).resolve()
    designs = context / "superpowers"  # Where `delta` keeps them when the context is outside.
    found = {p for p in root.iterdir()
             if p.suffix.lower() == ".md" and p.name.lower() != "license.md"}
    found.add(root / COPILOT)
    for folder in root.iterdir():
        if folder.name.lower() == "docs" and folder.is_dir():
            found.update(folder.rglob("*"))
    for folder, pattern in AGENT_FOLDERS.items():
        found.update((root / folder).rglob(pattern))
    found = {p for p in found if not p.is_relative_to(context)} | set(designs.rglob("*"))
    return sorted(_label(root, context, p) for p in found
                  if p.is_file() and not DEPENDENCIES.intersection(p.parts)
                  and not _holds_credentials(p.name))


def _main_commits(root: Path) -> set[str] | None:
    """Return the commits of the main branch, or None when there is no telling which one it is."""
    for name in ("refs/remotes/origin/HEAD", "refs/heads/main", "refs/heads/master"):
        commits = _git(root, "rev-list", name, "--")
        if commits is not None:
            return set(commits.split())
    return None


def _unwatched(root: Path) -> set[str]:
    """Return the files Git was told not to look at: it would never say that they changed."""
    listed = _names(_git(root, "ls-files", "-v", "-z"))
    return {entry[2:] for entry in listed if entry[0] == "S" or entry[0].islower()}


def copies(root: Path, paths: list[str]) -> dict[str, tuple[str, str]]:
    """Return, for each path, the state of its copy in Git and the last commit that holds it."""
    held = _names(_git(root, "ls-tree", "-r", "--name-only", "-z", "HEAD"))
    diff = _git(root, "diff", "--name-only", "--relative", "--no-ext-diff", "-z", "HEAD")
    # When Git cannot answer, do not promise that there is a copy.
    changed = held if diff is None else _names(diff) | _unwatched(root)
    main = _main_commits(root) if held else None

    def state(path: str) -> tuple[str, str]:
        if path not in held:
            return NONE, ""
        full, short = (_git(root, "log", "-1", "--format=%H %h", "--", path) or " ").split(" ")
        if path in changed:
            return CHANGED, short.strip()
        return (SAVED if main is None or full in main else BRANCH), short.strip()

    with ThreadPoolExecutor(8) as pool:
        return dict(zip(paths, pool.map(state, paths)))


def context_copy(context: Path) -> str:
    """Return the state of the whole context in the repository that holds it."""
    if not _names(_git(context, "ls-tree", "-r", "--name-only", "-z", "HEAD")):
        return NONE
    status = _git(context, "status", "--porcelain", "--ignored", "-uall", "-z", "--", ".")
    pending = status is None or _unwatched(context) or any(
        name.endswith((".md", ".yaml")) for name in _names(status))
    return CHANGED if pending else SAVED


def _all_copies(root: Path, context: Path, paths: list[str]) -> dict[str, tuple[str, str]]:
    """Like `copies`, but the designs of an external context are looked up in its repository."""
    inner = {} if context.is_relative_to(root) else {
        p: p.removeprefix("context/") for p in paths if p.startswith("context/")}
    held = copies(context, list(inner.values())) if inner else {}
    result = copies(root, [p for p in paths if p not in inner])
    return result | {path: held[name] for path, name in inner.items()}


def digest(path: Path) -> str:
    """Return a short fingerprint of the content, to notice later that it changed."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def _project_files(root: Path) -> list[str]:
    names = _names(_git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    if not names:
        for folder, folders, files in os.walk(root):
            folders[:] = [f for f in folders if f not in DEPENDENCIES | GENERATED]
            names.update((Path(folder) / f).relative_to(root).as_posix() for f in files)
    return [n for n in names if not re.search(r"(?:^|/)\.(?:claude|agents)/skills/", n)]


def _read(path: Path) -> str:
    """Return the text of a file, or "" when it is binary, too large or may hold credentials."""
    if _holds_credentials(path.name) or not path.is_file() or path.stat().st_size > LARGEST:
        return ""
    content = path.read_bytes()
    if content.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return content.decode("utf-16", errors="replace")
    return "" if b"\0" in content else content.decode("utf-8-sig", errors="replace")


def _line(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def _links(text: str, folder: Path, root: Path) -> Iterator[tuple[str, int]]:
    """Yield the project files a document links to, whether or not they exist."""
    for match in _LINKS.finditer(text):
        link = next(group for group in match.groups() if group is not None).strip()
        if _ADDRESS.match(link):
            continue
        link = unquote(re.sub(r"[?#].*$|:\d+$", "", link))
        base = root if link.startswith("/") else folder
        target = Path(os.path.normpath(base / link.lstrip("/")))
        if target != root and target.is_relative_to(root):
            yield target.relative_to(root).as_posix(), _line(text, match.start())


def _context_texts(root: Path, context: Path) -> Iterator[tuple[str, Path, str]]:
    for path in sorted(context.rglob("*.md")):
        # The plan and the index tell the history of a document that is gone.
        if path.relative_to(context).as_posix() not in ("plan.md", "index.md"):
            _, body, line = split_metadata(_read(path))
            yield (_label(root, context, path), path.parent,
                   "\n" * (line - 1) + ORIGIN.sub("", body))


class _Area:
    """A folder, and the documents that matter under the names they have from it."""

    def __init__(self, base: Path, names: dict[str, str]) -> None:
        self.base = base
        self.labels = {name.casefold(): label for name, label in names.items()}
        options = "|".join(re.escape(n).replace("/", r"[/\\]")
                           for n in sorted(names, key=len, reverse=True))
        self.mention = re.compile(rf"{_START}({options})(?![\w/\\-]|\.\w)", re.I) if names else None

    def find(self, text: str, folder: Path, kind: str) -> Iterator[tuple[str, int]]:
        if self.mention:
            for match in self.mention.finditer(text):
                name = match[1].replace("\\", "/").casefold()
                yield self.labels[name], _line(text, match.start())
            for target, line in _links(text, folder, self.base) if kind == "linked" else ():
                if target.casefold() in self.labels:
                    yield self.labels[target.casefold()], line


def _sources(root: Path, context: Path, paths: list[str]) -> Iterator[Reference]:
    """Yield the documents that the context cites, and warn about a cited folder that holds one."""
    for document in load_context(context).documents:
        source = _label(root, context, context / document.rel)
        for entry in document.items("sources"):
            cited = entry.get("path") if isinstance(entry, dict) else None
            if isinstance(cited, str) and cited:
                cited = posixpath.normpath(cited).casefold()
                for path in paths:
                    if path.casefold() == cited:
                        yield Reference(path, source, 1, "cited")
                    elif path.casefold().startswith(f"{cited}/"):
                        yield Reference(path, source, 1, "used")


def _outside(root: Path, context: Path) -> Iterator[tuple[Path, Path]]:
    """Yield the root of the repository and each file of it, when the project is a folder inside."""
    prefix = (_git(root, "rev-parse", "--show-prefix") or "").strip()
    if prefix:
        top = root.parents[prefix.count("/") - 1]
        for name in _project_files(top):
            path = top / name
            if not path.is_relative_to(root) and not path.is_relative_to(context):
                yield top, path


def find_references(root: Path, context: Path,
                    paths: list[str]) -> tuple[list[Reference], list[Reference]]:
    """Return what names each of `paths`, and the links of the documents that lead nowhere."""
    root, context = Path(root).resolve(), Path(context).resolve()
    places = {path: _place(root, context, path) for path in paths}

    def area(base: Path) -> _Area:
        return _Area(base, {place.relative_to(base).as_posix(): path
                            for path, place in places.items() if place.is_relative_to(base)})

    project, inner = area(root), area(context)
    missing = re.compile(_START + r"(docs/[\w./-]+\.md)\b", re.I)
    documents = set(find_documents(root, context))
    found = set(_sources(root, context, paths))
    broken: set[Reference] = set()

    def scan(source: str, folder: Path, text: str, kind: str, areas: list[_Area]) -> None:
        found.update(Reference(path, source, line, kind) for a in areas
                     for path, line in a.find(text, folder, kind) if path != source)

    def report(source: str, folder: Path, text: str) -> None:
        shown = visible(text)
        named = [(m[1], _line(shown, m.start())) for m in missing.finditer(shown)]
        broken.update(Reference(target, source, line, "linked")
                      for target, line in [*_links(shown, folder, root), *named]
                      if not (root / target).exists())

    def kind_of(name: str) -> str:
        is_document = name in documents or PurePosixPath(name).suffix.lower() in TEXT_DOCUMENTS
        return "linked" if is_document else "used"

    for source, folder, text in _context_texts(root, context):
        scan(source, folder, text, "linked", [project, inner])
        report(source, folder, text)
    for name in sorted(documents.union(_project_files(root))):
        path = root / name
        if not path.is_relative_to(context):
            text = _read(path)
            scan(name, path.parent, text, kind_of(name), [project])
            if name in documents:
                report(name, path.parent, text)
    whole = None
    for top, path in _outside(root, context):
        whole = whole or area(top)
        name = Path(os.path.relpath(path, root)).as_posix()
        scan(name, path.parent, _read(path), kind_of(name), [whole])
    return sorted(found), sorted(broken)


def show_inventory(root: Path, context: Path) -> int:
    paths = find_documents(root, context)
    held = _all_copies(root, context, paths)
    found, broken = find_references(root, context, paths)
    print(f"CONTEXT {context_copy(context)}")
    for path in paths:
        state, commit = held[path]
        print(f"DOC {state} {commit or '-'} {digest(_place(root, context, path))} {path}")
        for r in found:
            if r.target == path:
                print(f"  {r.kind} {r.source}:{r.line}")
    for r in broken:
        print(f"BROKEN {r.source}:{r.line} {r.target}")
    without = sum(state == NONE for state, _ in held.values())
    print(f"{len(paths)} documents, {without} without a copy, {len(broken)} broken links")
    return 0


def _refusal(place: Path, path: str, seen: str, documents: set[str]) -> str:
    if not place.is_file():
        return "does not exist"
    if path not in documents or path.lower() == "agents.md":
        return "is not a document that can be retired"
    if not seen:
        return "has no fingerprint; write it as path@fingerprint"
    return "" if digest(place) == seen else "changed after it was compared"


def check_before_deleting(root: Path, context: Path, items: list[str]) -> int:
    """Say what stops each `path@fingerprint` from being deleted, and what is worth knowing."""
    pairs = [(path.replace("\\", "/"), seen) for path, _, seen in
             (item.rpartition("@") if "@" in item else (item, "", "") for item in items)]
    documents = set(find_documents(root, context))
    refused = {path: _refusal(_place(root, context, path), path, seen, documents)
               for path, seen in pairs}
    valid = [path for path, reason in refused.items() if not reason]
    held = _all_copies(root, context, valid)
    found, leaving = find_references(root, context, valid)[0], set(valid)
    # A document that has to stay goes on using the ones it links, so look again without it.
    while stay := {r.target for r in found
                   if r.kind != "used" and r.source not in leaving} & leaving:
        leaving -= stay
    found = [r for r in found if r.source not in leaving]
    errors = warnings = 0
    for path, reason in refused.items():
        used = [r for r in found if r.target == path]
        stops = [reason] if reason else [f"is still {r.kind} {r.source}:{r.line}"
                                         for r in used if r.kind != "used"]
        notes = [f"is used {r.source}:{r.line}" for r in used if r.kind == "used"]
        if path in held and held[path][0] in COPY_WARNINGS:
            notes.append(COPY_WARNINGS[held[path][0]])
        for level, lines in (("ERROR", stops), ("WARNING", notes)):
            for line in lines:
                print(f"{level} {path} {line}")
        if not stops and not notes:
            print(f"OK {path}")
        errors, warnings = errors + len(stops), warnings + len(notes)
    print(f"{len(refused)} documents, {errors} errors, {warnings} warnings")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    _use_utf8()
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("context", type=Path, help="folder that holds the context")
    parser.add_argument("--project-root", type=Path,
                        help="project the documents belong to; default: the parent of context/")
    parser.add_argument("--check", nargs="+", metavar="PATH@FINGERPRINT",
                        help="right before deleting: say if each document changed or is in use")
    args = parser.parse_args(argv)

    for folder in (args.context, args.project_root):
        if folder and not folder.is_dir():
            print(f"The folder does not exist: {folder}", file=sys.stderr)
            return 2
    root = resolve_project_root(args.context, args.project_root)
    if root is None:
        print("Say which project it is with --project-root.", file=sys.stderr)
        return 2
    root, context = root.resolve(), args.context.resolve()
    if args.check:
        return check_before_deleting(root, context, args.check)
    return show_inventory(root, context)


if __name__ == "__main__":
    sys.exit(main())
