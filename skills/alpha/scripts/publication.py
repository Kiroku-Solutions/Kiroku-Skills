"""Build what Gakusha receives: the context/ of one commit, checked and read from Git."""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path, PurePosixPath
from typing import Iterator

import yaml

from context_model import ASSETS, Context, Finding, is_left_out, load_context, read_text
from context_rules import git_environment, redact, run_rules

# A checkout that keeps the files as Git has them. With hooksPath and --no-checkout it runs no hook
# kept in files and no post-checkout one; other hooks in the user's own configuration may still run.
_PLAIN = ("-c", "core.autocrlf=false", "-c", "core.longpaths=true", "-c", "core.fsmonitor=false",
          "-c", "core.sparseCheckout=false")
# Windows keeps a file locked for a moment after a program closes it.
_WAITS = (0.1, 0.3, 0.6)


class PublicationError(Exception):
    """Why nothing can be published; `findings` holds what the checker said, if it ran."""

    def __init__(self, message: str, findings: list[Finding] | None = None):
        super().__init__(message)
        self.findings = findings or []


def run_git(root: Path, *args: str) -> subprocess.CompletedProcess:
    command = ["git", "-C", str(root), *args]
    environment = {**git_environment(), "GIT_LFS_SKIP_SMUDGE": "1"}
    try:
        return subprocess.run(command, capture_output=True, env=environment)
    except FileNotFoundError:
        raise PublicationError("Git is not installed or is not in PATH.") from None


def git_output(root: Path, *args: str) -> bytes:
    result = run_git(root, *args)
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise PublicationError(redact(f"Git failed: {message}"))
    return result.stdout


def git_line(root: Path, *args: str) -> str:
    return git_output(root, *args).decode("utf-8", errors="replace").rstrip("\r\n")


def project_prefix(project_root: Path) -> str:
    """Where the project sits inside its repository: empty, or ending in `/`."""
    return git_line(project_root, "rev-parse", "--show-prefix")


def _discard(project_root: Path, copy: Path) -> None:
    remove = (*_PLAIN, "worktree", "remove", "--force", "--force", str(copy))
    with contextlib.suppress(PublicationError):
        run_git(project_root, *remove)
    shutil.rmtree(copy.parent, ignore_errors=True)
    for wait in _WAITS:
        if not copy.parent.exists():
            break
        time.sleep(wait)
        shutil.rmtree(copy.parent, ignore_errors=True)
    if copy.parent.exists():  # Said, not raised: it would hide what stopped the publication.
        print(f"The temporary copy could not be removed: {copy.parent}", file=sys.stderr)
    # If Git refused a half-made copy, it drops the registration now that the folder is gone.
    # Never `worktree prune`: it would also drop registrations that are not ours.
    with contextlib.suppress(PublicationError):
        run_git(project_root, *remove)


@contextlib.contextmanager
def checkout(project_root: Path, commit: str) -> Iterator[Path]:
    """Extract the commit to a temporary folder and give the project's root inside it."""
    prefix = project_prefix(project_root)
    temp = Path(tempfile.mkdtemp(prefix="ap-"))
    copy = temp / "c"  # Short, for the path limit of Windows.
    try:
        plain = (*_PLAIN, "-c", f"core.hooksPath={temp / 'no-hooks'}")
        # Hooks set in the configuration ignore hooksPath and run when `worktree add` checks
        # out, so the files are written afterwards.
        git_output(project_root, *plain, "worktree", "add", "--no-checkout", "--detach", str(copy),
                   commit)
        # The reset overwrites files: never without proof that it acts on the copy.
        if not os.path.samefile(git_line(copy, "rev-parse", "--show-toplevel"), copy):
            raise PublicationError("Git does not see the temporary copy as its own checkout.")
        git_output(copy, *plain, "reset", "--hard", "--quiet", "--no-recurse-submodules")
        yield copy / prefix
    finally:
        _discard(project_root, copy)


def is_document(path: str) -> bool:
    """Whether load_context would read this path, relative to context/."""
    return path.lower().endswith(".md") and not is_left_out(PurePosixPath(path))


def has_commit(project_root: Path, commit: str) -> bool:
    return run_git(project_root, "rev-parse", "--verify", "--quiet", "--end-of-options",
                   f"{commit}^{{commit}}").returncode == 0


def commits_by_path(project_root: Path, base: str | None, commit: str) -> dict[str, list[dict]]:
    """Say who changed each document after `base`, newest first, deleted documents included."""
    folder = f"{project_prefix(project_root)}context/"
    revisions = f"{base}..{commit}" if base and has_commit(project_root, base) else commit
    # -c lists what a merge changed itself; --full-history keeps the branches it discarded.
    output = git_output(project_root, "log", "-z", "-c", "--name-status", "--no-renames",
                        "--no-relative", "--root", "--full-history", "--no-show-signature",
                        "--encoding=UTF-8", "--format=%x01%H%x00%an%x00%aI", revisions, "--",
                        "context")
    tokens = iter(output.decode("utf-8", errors="replace").split("\0"))
    changes: dict[str, list[dict]] = {}
    entry: dict = {}
    for token in tokens:
        if token.startswith("\x01"):
            entry = {"commit": token[1:], "author": next(tokens), "date": next(tokens)}
        elif token.strip():  # A status; its path follows.
            path = next(tokens).removeprefix(folder)
            if is_document(path):
                changes.setdefault(path, []).append(entry)
    return changes


def _reject_links(project_root: Path, commit: str) -> None:
    """A link is checked through to its target, but Git holds only the target's name."""
    listed = git_output(project_root, "ls-tree", "-r", "-z", commit, "--", "context")
    for entry in listed.decode("utf-8", errors="replace").split("\0"):
        details, _, path = entry.partition("\t")
        rel = path.removeprefix("context/")
        # Any link, folders included: what lies behind one would be left out without a word.
        if details.startswith("120000") and not is_left_out(PurePosixPath(rel)):
            raise PublicationError(f"{path} is a symbolic link in commit {commit[:7]}; "
                                   "put the file itself there.")


def _check(project_root: Path, commit: str) -> tuple[Context, list[Finding]]:
    folder = project_root / "context"
    missing = f"Commit {commit[:7]} has no context/ folder."
    if not project_root.is_dir():  # The project's own folder is newer than the commit.
        raise PublicationError(missing)
    _reject_links(project_root, commit)
    if not folder.is_dir():
        raise PublicationError(missing)
    context = load_context(folder)
    findings = run_rules(context, project_root)
    errors = sum(f.level == "error" for f in findings)
    if errors:
        raise PublicationError(f"The context of commit {commit[:7]} has {errors} "
                               f"error{'s' if errors > 1 else ''}.", findings)
    if not context.documents:
        raise PublicationError(f"Commit {commit[:7]} has no documents in context/.", findings)
    return context, findings


def _content(project_root: Path, commit: str, path: str) -> str:
    # From Git, not from a folder: line endings and the BOM must arrive as committed.
    blob = f"{commit}:./context/{path}"
    return git_output(project_root, "cat-file", "blob", blob).decode("utf-8")


def _shared_vocabulary() -> dict:
    shared = yaml.safe_load(read_text(ASSETS / "vocabulary.yaml"))
    kinds = [{key: kind[key] for key in ("name", "code", "description")}
             for kind in shared["kinds"]]
    return {"kinds": kinds, "taskTypes": shared["task_types"]}


def build(project_root: Path, commit: str, branch: str, base: str | None,
          accept_rewrite: bool) -> dict:
    """Return the body of the publication, or raise PublicationError."""
    commit = git_line(project_root, "rev-parse", "--verify", "--end-of-options",
                      f"{commit}^{{commit}}")
    with checkout(project_root, commit) as copy:
        try:
            context, findings = _check(copy, commit)
        except OSError as error:
            raise PublicationError(f"The copy of commit {commit[:7]} cannot be read (a path may "
                                   f"be too long): {error}") from None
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
