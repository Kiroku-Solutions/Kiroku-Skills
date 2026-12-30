"""Build what Gakusha receives: the context/ of one commit, checked and read from Git."""

from __future__ import annotations

import contextlib
import dataclasses
import os
import re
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
_LINK, _SUBMODULE = "120000", "160000"  # Modes of Git.
_BRACKETED_ADDRESS = re.compile(r"<[^<>]*@[^<>]*>")


class PublicationError(Exception):
    """Why nothing can be published; `findings` holds what the checker said, if it ran."""

    def __init__(self, message: str, findings: list[Finding] | None = None):
        super().__init__(message)
        self.findings = findings or []


def run_git(root: Path, *args: str, terminal: bool = False) -> subprocess.CompletedProcess:
    """Run Git and keep what it says. With `terminal` its messages go straight to the user."""
    command = ["git", "-C", str(root), *args]
    environment = {**git_environment(), "GIT_LFS_SKIP_SMUDGE": "1"}
    try:
        return subprocess.run(command, stdout=subprocess.PIPE,
                              stderr=None if terminal else subprocess.PIPE, env=environment)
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


def is_published(path: str) -> bool:
    """Whether Gakusha receives this path, relative to context/."""
    return path == "vocabulary.yaml" or is_document(path)


def has_commit(project_root: Path, commit: str) -> bool:
    return run_git(project_root, "rev-parse", "--verify", "--quiet", "--end-of-options",
                   f"{commit}^{{commit}}").returncode == 0


def without_addresses(author: str) -> str:
    """Remove emails from a name, with the rule of Gakusha: a name can be typed any way."""
    words = _BRACKETED_ADDRESS.sub(" ", author).split()
    return " ".join(word for word in words if "@" not in word) or "unknown"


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
            entry = {"commit": token[1:], "author": without_addresses(next(tokens)),
                     "date": next(tokens)}
        elif token.strip():  # A status; its path follows.
            path = next(tokens).removeprefix(folder)
            if is_document(path):
                changes.setdefault(path, []).append(entry)
    return changes


def _modes(project_root: Path, commit: str) -> dict[str, str]:
    """Give the mode in Git of each file of the project, by its path from the project."""
    listed = git_output(project_root, "ls-tree", "-r", "-z", commit)
    entries = listed.decode("utf-8", errors="surrogateescape").split("\0")
    return {path: details.split()[0]
            for details, _, path in (entry.partition("\t") for entry in entries if entry)}


def _documents(modes: dict[str, str], commit: str) -> set[str]:
    """List the documents of the commit, refusing names that some system cannot hold apart."""
    documents: set[str] = set()
    seen: dict[str, str] = {}
    for path, mode in modes.items():
        if path != "context" and not path.startswith("context/"):
            continue
        rel = path.removeprefix("context/")
        # Windows and macOS keep only one of the two files, and the other would be retired.
        twin = seen.setdefault(rel.lower(), rel)
        if twin != rel and (is_published(twin) or is_published(rel)):
            raise PublicationError(f"context/{twin} and {path} differ only in case in commit "
                                   f"{commit[:7]}, and some systems cannot hold both. Rename or "
                                   "delete one.")
        # A link is checked through to its target, but Git holds only the target's name. Any
        # link, folders included: what lies behind one would be left out without a word.
        if mode == _LINK and not is_left_out(PurePosixPath(rel)):
            raise PublicationError(f"{path} is a symbolic link in commit {commit[:7]}; "
                                   "put the file itself there.")
        if mode == _SUBMODULE and not is_left_out(PurePosixPath(rel)):
            raise PublicationError(f"{path} is a Git submodule in commit {commit[:7]}, which does "
                                   "not hold its files. Put the files themselves there.")
        if is_document(rel):
            documents.add(rel)
            try:
                rel.encode("utf-8")
            except UnicodeEncodeError:
                shown = path.encode("utf-8", errors="replace").decode("utf-8")
                raise PublicationError(f"The name of {shown} is not UTF-8 text in commit "
                                       f"{commit[:7]}. Rename it.") from None
    return documents


def _explain_submodule(finding: Finding, submodules: set[str]) -> Finding:
    """Such a file is in the user's folder, so `does not exist` would only puzzle."""
    cited = re.match(r"`(.+?)` does not exist", finding.message)
    if finding.code != "source.not-found" or not cited:
        return finding
    for folder in PurePosixPath(cited[1]).parents:
        if folder.as_posix() in submodules:
            return dataclasses.replace(
                finding, message=f"`{cited[1]}` is in the Git submodule `{folder}`. Files of "
                                 "submodules cannot be cited, because the commit does not hold "
                                 "them.", fix="Cite a file of this repository.")
    return finding


def _check(project_root: Path, commit: str, modes: dict[str, str],
           documents: set[str]) -> tuple[Context, list[Finding]]:
    folder = project_root / "context"
    if not folder.is_dir():
        raise PublicationError(f"Commit {commit[:7]} has no context/ folder.")
    context = load_context(folder)
    submodules = {path for path, mode in modes.items() if mode == _SUBMODULE}
    findings = [_explain_submodule(f, submodules) for f in run_rules(context, project_root)]
    errors = sum(f.level == "error" for f in findings)
    if errors:
        raise PublicationError(f"The context of commit {commit[:7]} has {errors} "
                               f"error{'s' if errors > 1 else ''}.", findings)
    different = sorted(documents ^ {d.rel for d in context.documents})
    if different:
        names = ", ".join(f"context/{rel}" for rel in different)
        raise PublicationError(f"This system does not read the same documents that commit "
                               f"{commit[:7]} holds. Check the upper and lower case of these names "
                               f"and of their folders: {names}.")
    if not context.documents:
        raise PublicationError(f"Commit {commit[:7]} has no documents in context/.", findings)
    return context, findings


def _content(project_root: Path, commit: str, path: str) -> str:
    # From Git, not from a folder: line endings and the BOM must arrive as committed.
    blob = f"{commit}:./context/{path}"
    try:
        return git_output(project_root, "cat-file", "blob", blob).decode("utf-8")
    except UnicodeDecodeError:
        raise PublicationError(f"context/{path} is not UTF-8 text in commit {commit[:7]}, although "
                               "it is once checked out: a filter changes it, for example to "
                               "decrypt it. Gakusha can only receive what Git holds.") from None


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
    modes = _modes(project_root, commit)
    documents = _documents(modes, commit)
    with checkout(project_root, commit) as copy:
        try:
            context, findings = _check(copy, commit, modes, documents)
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
