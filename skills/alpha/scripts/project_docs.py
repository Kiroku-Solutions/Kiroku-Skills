"""List the documents of a project, if Git holds a copy, and what still uses them. Read only.

Exit code: 0 done, 1 a document given to --check cannot be deleted yet, 2 cannot run.
"""

from __future__ import annotations

import argparse
import hashlib
import os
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
from context_model import IGNORED_FOLDERS, ORIGIN, load_context, split_metadata, visible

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

_LINKS = re.compile(r"""\]\(\s*(?:<([^>\n]*)>|([^)\s]+))          # [text](target), [text](<target>)
                        |^\s*\[[^\]\n]+\]:\s*(\S+)             # [name]: target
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
        result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None
    return result.stdout if result.returncode == 0 else None


def _names(output: str | None) -> set[str]:
    return set(filter(None, (output or "").split("\0")))


def _holds_credentials(name: str) -> bool:
    name = name.lower()
    return name != ".env.example" and any(fnmatch(name, pattern) for pattern in CREDENTIALS)


def find_documents(root: Path, context: Path) -> list[str]:
    """Return the documents and the rules for agents, relative to the project."""
    root, context = Path(root).resolve(), Path(context).resolve()
    found = {p for p in root.iterdir()
             if p.suffix.lower() == ".md" and p.name.lower() != "license.md"}
    found.add(root / COPILOT)
    for folder in root.iterdir():
        if folder.name.lower() == "docs" and folder.is_dir():
            found.update(folder.rglob("*"))
    for folder, pattern in AGENT_FOLDERS.items():
        found.update((root / folder).rglob(pattern))
    return sorted(p.relative_to(root).as_posix() for p in found
                  if p.is_file() and not p.is_relative_to(context)
                  and not DEPENDENCIES.intersection(p.relative_to(root).parts)
                  and not _holds_credentials(p.name))


def _main_commits(root: Path) -> set[str] | None:
    """Return the commits of the main branch, or None when there is no telling which one it is."""
    for name in ("refs/remotes/origin/HEAD", "refs/heads/main", "refs/heads/master"):
        commits = _git(root, "rev-list", name, "--")
        if commits is not None:
            return set(commits.split())
    return None


def copies(root: Path, paths: list[str]) -> dict[str, tuple[str, str]]:
    """Return, for each path, the state of its copy in Git and the last commit that holds it."""
    held = _names(_git(root, "ls-tree", "-r", "--name-only", "-z", "HEAD"))
    changed = _names(_git(root, "diff", "--name-only", "--relative", "--no-ext-diff", "-z", "HEAD"))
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
    pending = any(name.endswith((".md", ".yaml")) for name in _names(status))
    return CHANGED if pending else SAVED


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


def _context_texts(context: Path) -> Iterator[tuple[str, Path, str]]:
    for path in sorted(context.rglob("*.md")):
        relative = path.relative_to(context)
        # The plan and the index tell the history of a document that is gone.
        if relative.as_posix() in ("plan.md", "index.md") or relative.parts[0] in IGNORED_FOLDERS:
            continue
        _, body, line = split_metadata(_read(path))
        yield (f"context/{relative.as_posix()}", path.parent,
               "\n" * (line - 1) + ORIGIN.sub("", body))


def find_references(root: Path, context: Path,
                    paths: list[str]) -> tuple[list[Reference], list[Reference]]:
    """Return what names each of `paths`, and the links of the documents that lead nowhere."""
    root, context = Path(root).resolve(), Path(context).resolve()
    wanted = {path.casefold(): path for path in paths}
    names = "|".join(re.escape(p).replace("/", r"[/\\]")
                     for p in sorted(paths, key=len, reverse=True))
    mention = re.compile(rf"{_START}({names})(?![\w/\\-]|\.\w)", re.I) if paths else None
    missing = re.compile(_START + r"(docs/[\w./-]+\.md)\b", re.I)
    documents = set(find_documents(root, context))
    found: set[Reference] = set()
    broken: set[Reference] = set()

    def scan(source: str, folder: Path, text: str, kind: str, report: bool) -> None:
        links = list(_links(text, folder, root)) if kind == "linked" else []
        named = [(m[1].replace("\\", "/"), _line(text, m.start()))
                 for m in (mention.finditer(text) if mention else ())]
        found.update(Reference(wanted[target.casefold()], source, line, kind)
                     for target, line in links + named
                     if target.casefold() in wanted and wanted[target.casefold()] != source)
        if report:
            shown = visible(text)
            named = [(m[1], _line(shown, m.start())) for m in missing.finditer(shown)]
            broken.update(Reference(target, source, line, "linked")
                          for target, line in [*_links(shown, folder, root), *named]
                          if not (root / target).exists())

    for document in load_context(context).documents:
        for source in document.items("sources"):
            path = source.get("path") if isinstance(source, dict) else None
            if isinstance(path, str) and path.casefold() in wanted:
                found.add(Reference(wanted[path.casefold()], f"context/{document.rel}", 1, "cited"))
    for source, folder, text in _context_texts(context):
        scan(source, folder, text, "linked", True)
    for name in sorted(documents.union(_project_files(root))):
        path = root / name
        if not path.is_relative_to(context):
            is_document = name in documents or PurePosixPath(name).suffix.lower() in TEXT_DOCUMENTS
            scan(name, path.parent, _read(path), "linked" if is_document else "used",
                 name in documents)
    return sorted(found), sorted(broken)


def show_inventory(root: Path, context: Path) -> int:
    paths = find_documents(root, context)
    held = copies(root, paths)
    found, broken = find_references(root, context, paths)
    print(f"CONTEXT {context_copy(context)}")
    for path in paths:
        state, commit = held[path]
        print(f"DOC {state} {commit or '-'} {digest(root / path)} {path}")
        for r in found:
            if r.target == path:
                print(f"  {r.kind} {r.source}:{r.line}")
    for r in broken:
        print(f"BROKEN {r.source}:{r.line} {r.target}")
    without = sum(state == NONE for state, _ in held.values())
    print(f"{len(paths)} documents, {without} without a copy, {len(broken)} broken links")
    return 0


def _refusal(root: Path, path: str, seen: str, documents: set[str]) -> str:
    if not (root / path).is_file():
        return "does not exist"
    if path not in documents or path == "AGENTS.md":
        return "is not a document that can be retired"
    if not seen:
        return "has no fingerprint; write it as path@fingerprint"
    return "" if digest(root / path) == seen else "changed after it was compared"


def check_before_deleting(root: Path, context: Path, items: list[str]) -> int:
    """Say what stops each `path@fingerprint` from being deleted, and what is worth knowing."""
    pairs = [(path.replace("\\", "/"), seen) for path, _, seen in
             (item.rpartition("@") if "@" in item else (item, "", "") for item in items)]
    documents = set(find_documents(root, context))
    refused = {path: _refusal(root, path, seen, documents) for path, seen in pairs}
    valid = [path for path, reason in refused.items() if not reason]
    held = copies(root, valid)
    found = [r for r in find_references(root, context, valid)[0] if r.source not in valid]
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
    if args.check:
        return check_before_deleting(root, args.context, args.check)
    return show_inventory(root, args.context)


if __name__ == "__main__":
    sys.exit(main())
