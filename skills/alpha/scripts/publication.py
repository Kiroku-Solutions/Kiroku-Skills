"""Build what Gakusha receives: the context/ of one commit, checked and read from Git."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Iterator

import yaml

from context_model import (ASSETS, IGNORED_FOLDERS, WORKING_FILES, Context, Finding, load_context,
                           read_text)
from context_rules import redact, run_rules

# A checkout that runs none of the project's code and keeps the files as Git has them.
_PLAIN = ("-c", "core.autocrlf=false", "-c", "core.longpaths=true", "-c", "core.fsmonitor=false")


class PublicationError(Exception):
    """Why nothing can be published; `findings` holds what the checker said, if it ran."""

    def __init__(self, message: str, findings: list[Finding] | None = None):
        super().__init__(message)
        self.findings = findings or []


def _run(root: Path, *args: str) -> subprocess.CompletedProcess:
    command = ["git", "-C", str(root), *args]
    environment = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"}
    try:
        return subprocess.run(command, capture_output=True, env=environment)
    except FileNotFoundError:
        raise PublicationError("Git is not installed or is not in PATH.") from None


def _git(root: Path, *args: str) -> bytes:
    result = _run(root, *args)
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise PublicationError(redact(f"Git failed: {message}"))
    return result.stdout


def _line(root: Path, *args: str) -> str:
    return _git(root, *args).decode("utf-8", errors="replace").rstrip("\r\n")


def _prefix(project_root: Path) -> str:
    """Where the project sits inside its repository: empty, or ending in `/`."""
    return _line(project_root, "rev-parse", "--show-prefix")


def _discard(project_root: Path, copy: Path) -> None:
    remove = (*_PLAIN, "worktree", "remove", "--force", "--force", str(copy))
    _run(project_root, *remove)
    shutil.rmtree(copy.parent, ignore_errors=True)
    # If Git refused a half-made copy, it drops the registration now that the folder is gone.
    # Never `worktree prune`: it would also drop registrations that are not ours.
    _run(project_root, *remove)


@contextmanager
def checkout(project_root: Path, commit: str) -> Iterator[Path]:
    """Extract the commit to a temporary folder and give the project's root inside it."""
    prefix = _prefix(project_root)
    temp = Path(tempfile.mkdtemp(prefix="alpha-publish-"))
    copy = temp / "copy"
    try:
        no_hooks = f"core.hooksPath={temp / 'no-hooks'}"
        _git(project_root, *_PLAIN, "-c", no_hooks, "worktree", "add", "--detach", str(copy),
             commit)
        yield copy / prefix
    finally:
        _discard(project_root, copy)


def _is_document(path: str) -> bool:
    """Whether load_context would read this path, relative to context/."""
    parts = PurePosixPath(path).parts
    return (path.lower().endswith(".md") and path not in WORKING_FILES
            and parts[0] not in IGNORED_FOLDERS and not any(p.startswith(".") for p in parts))


def _known(project_root: Path, commit: str) -> bool:
    return _run(project_root, "rev-parse", "--verify", "--quiet", "--end-of-options",
                f"{commit}^{{commit}}").returncode == 0


def commits_by_path(project_root: Path, base: str | None, commit: str) -> dict[str, list[dict]]:
    """Say who changed each document after `base`, newest first, deleted documents included."""
    folder = f"{_prefix(project_root)}context/"
    revisions = f"{base}..{commit}" if base and _known(project_root, base) else commit
    # -c lists what a merge changed itself; --full-history keeps the branches it discarded.
    output = _git(project_root, "log", "-z", "-c", "--name-status", "--no-renames", "--root",
                  "--full-history", "--no-show-signature", "--encoding=UTF-8",
                  "--format=%x01%H%x00%an%x00%aI", revisions, "--", "context")
    tokens = iter(output.decode("utf-8", errors="replace").split("\0"))
    changes: dict[str, list[dict]] = {}
    entry: dict = {}
    for token in tokens:
        if token.startswith("\x01"):
            entry = {"commit": token[1:], "author": next(tokens), "date": next(tokens)}
        elif token.strip():  # A status; its path follows.
            path = next(tokens).removeprefix(folder)
            if _is_document(path):
                changes.setdefault(path, []).append(entry)
    return changes


def _check(project_root: Path, commit: str) -> tuple[Context, list[Finding]]:
    folder = project_root / "context"
    if not folder.is_dir():
        raise PublicationError(f"Commit {commit[:7]} has no context/ folder.")
    context = load_context(folder)
    findings = run_rules(context, project_root)
    errors = sum(f.level == "error" for f in findings)
    if errors:
        raise PublicationError(f"The context of commit {commit[:7]} has {errors} errors.",
                               findings)
    if not context.documents:
        raise PublicationError(f"Commit {commit[:7]} has no documents in context/.", findings)
    return context, findings


def _content(project_root: Path, commit: str, path: str) -> str:
    # From Git, not from a folder: line endings and the BOM must arrive as committed.
    return _git(project_root, "cat-file", "blob", f"{commit}:./context/{path}").decode("utf-8")


def _shared_vocabulary() -> dict:
    shared = yaml.safe_load(read_text(ASSETS / "vocabulary.yaml"))
    kinds = [{key: kind[key] for key in ("name", "code", "description")}
             for kind in shared["kinds"]]
    return {"kinds": kinds, "taskTypes": shared["task_types"]}


def build(project_root: Path, commit: str, branch: str, base: str | None,
          accept_rewrite: bool) -> dict:
    """Return the body of the publication, or raise PublicationError."""
    commit = _line(project_root, "rev-parse", "--verify", "--end-of-options",
                   f"{commit}^{{commit}}")
    with checkout(project_root, commit) as copy:
        context, findings = _check(copy, commit)
    return {
        "commit": commit,
        "branch": branch,
        "baseCommit": base,
        "acceptRewrite": accept_rewrite,
        "vocabulary": _content(project_root, commit, "vocabulary.yaml"),
        "sharedVocabulary": _shared_vocabulary(),
        "documents": [{"path": d.rel, "content": _content(project_root, commit, d.rel)}
                      for d in context.documents],
        "staleDocuments": sorted({f.path for f in findings if f.code == "source.changed"}),
        "changes": commits_by_path(project_root, base, commit),
    }
