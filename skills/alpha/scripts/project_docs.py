"""List the documents of a project, whether Git holds a copy, and what still uses them. Read only."""

from __future__ import annotations

import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatch
from pathlib import Path

SAVED, BRANCH, CHANGED, NONE = "saved", "branch", "changed", "none"

# Folder -> name patterns of what counts as a document in it. `.codex` also holds settings.
AGENT_FOLDERS = {".claude/agents": "*", ".codex/agents": "*", ".codex": "*.md", ".cursor/rules": "*"}
COPILOT = ".github/copilot-instructions.md"
CREDENTIALS = (".env*", "*.pem", "*.key", "*.pfx", "*.p12", "auth.json", "credentials*")
DEPENDENCIES = {"node_modules", ".git"}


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
