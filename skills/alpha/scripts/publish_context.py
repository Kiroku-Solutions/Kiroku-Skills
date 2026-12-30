"""Publish to Gakusha the context/ that a project has pushed to its reference branch.

Exit code: 0 published, unchanged or dry run; 1 refused; 2 usage, configuration or no connection.
"""

from __future__ import annotations

import argparse
import contextlib
import math
import os
import re
import sys
import unicodedata
from pathlib import Path

from check_context import use_utf8  # First: it explains a missing PyYAML.
import yaml

from context_model import Finding, load_context
from context_rules import redact
from gakusha_client import (LIMIT, Answer, Client, TooLarge, Unreachable, check_token,
                            check_url)
from publication import (PublicationError, build, git_line, git_output, has_commit,
                         is_published, project_prefix, run_git)

DEFAULT_URL = "http://127.0.0.1:8080"
ATTEMPTS = 3
# What ssh says when it could not ask. It does not translate its messages.
_SSH_QUESTIONS = (b"Permission denied (", b"Host key verification failed")
_USER_IN_ADDRESS = re.compile(r"(?<=://)[^/\s'\"]*@")
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class Stop(Exception):
    """Why the command ends early, and its exit code."""

    def __init__(self, code: int, message: str, findings: list[tuple[str, str]] | None = None):
        super().__init__(message)
        self.code = code
        self.findings = findings or []  # (document, line about it)


def _one_line(text: object) -> str:
    """Text from a server or a file, unable to move the cursor or fake a line."""
    return "".join("?" if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") else c
                   for c in str(text))


class Console:
    """Every line goes through here, so that no credential is shown."""

    def __init__(self) -> None:
        self.token = ""
        self.sent = False  # Whether Gakusha may hold what this run sent.

    def clean(self, text: str) -> str:
        if self.token:
            text = text.replace(self.token, "[credential]")
        # Git may quote the address of the remote, user and password included, and both Git and
        # the server can send control characters.
        text = "\n".join(_one_line(line.rstrip("\r")) for line in text.split("\n"))
        return redact(_USER_IN_ADDRESS.sub("", text))

    def say(self, text: str) -> None:
        print(self.clean(text))

    def warn(self, text: str) -> None:
        print(self.clean(text), file=sys.stderr)

    def findings(self, findings: list[tuple[str, str]]) -> None:
        documents: dict[str, list[str]] = {}
        for path, line in findings:
            documents.setdefault(_one_line(path), []).append(_one_line(line))
        for path in sorted(documents):
            self.warn("\n".join([path, *(f"  {line}" for line in documents[path])]))


def _errors(findings: list[Finding]) -> list[tuple[str, str]]:
    return [(f.path, f"{f.code} (line {f.line}): {f.message} → {f.fix}")
            for f in findings if f.level == "error"]


# --- What the repository says ---

def _project_name(root: Path) -> str:
    name = load_context(root / "context").vocabulary.project
    if not isinstance(name, str) or name in ("", ".", ".."):
        raise Stop(2, f"Cannot read the project name from context/vocabulary.yaml in {root}. Give "
                      "the folder of the project, the one that holds context/.")
    return name


def _check_repository(root: Path, remote: str) -> None:
    found = run_git(root, "rev-parse", "--git-dir")
    if found.returncode:
        reason = found.stderr.decode("utf-8", errors="replace").strip()
        raise Stop(2, f"{root} is not a Git repository that can be read. Git says: {reason}")
    remotes = git_line(root, "remote").splitlines()
    if remote.startswith("-") or remote not in remotes:
        raise Stop(2, f"This repository has no remote `{_one_line(remote)}`. Its remotes: "
                      f"{', '.join(remotes) or 'none'}. Choose one with --remote.")


def _check_branch(root: Path, branch: str) -> None:
    """Refuse what Git could read as an option or as something other than a branch."""
    checked = run_git(root, "check-ref-format", "--branch", branch)
    if (branch.startswith("-") or checked.returncode
            or checked.stdout.decode("utf-8", errors="replace").strip() != branch):
        raise Stop(2, f"`{_one_line(branch)}` is not a valid branch name.")


def _check_remote_prefix(root: Path, remote: str, branch: str) -> None:
    """Catch `origin/main` written for `main`, unless a branch is really called that."""
    if not branch.startswith(f"{remote}/"):
        return
    listed = run_git(root, "ls-remote", "--exit-code", remote, f"refs/heads/{branch}")
    if listed.returncode == 2:
        raise Stop(2, f"The remote `{remote}` has no branch `{branch}`. Write its name without "
                      f"the remote: --branch {branch.removeprefix(f'{remote}/')}")


def _ssh_needs_terminal() -> bool:
    """Whether ssh could not ask, and can if Git shares the terminal.

    Git keeps the input and output of ssh for itself. On Windows, if the errors are kept too, ssh
    sees no terminal. On the other systems it opens the terminal by its name.
    """
    return os.name == "nt" and sys.stdin.isatty() and sys.stderr.isatty()


def _fetch(console: Console, root: Path, remote: str, branch: str) -> str:
    """Bring the branch from the remote and return its commit. No local branch moves."""
    tracking = f"refs/remotes/{remote}/{branch}"
    fetch = ("fetch", "--quiet", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head",
             remote, f"+refs/heads/{branch}:{tracking}")
    fetched = run_git(root, *fetch)
    # A passphrase, or whether to trust a new server.
    unasked = any(sign in (fetched.stderr or b"") for sign in _SSH_QUESTIONS)
    if fetched.returncode and unasked and _ssh_needs_terminal():
        console.warn("SSH may need an answer from you, such as the passphrase of your key:")
        if run_git(root, *fetch, terminal=True).returncode:
            raise Stop(2, f"Cannot fetch `{branch}` from `{remote}`. Git says why above.")
    elif fetched.returncode:
        listed = run_git(root, "ls-remote", "--exit-code", remote, f"refs/heads/{branch}")
        if listed.returncode == 2:  # The remote answered, and it has no such branch.
            raise Stop(2, f"The remote `{remote}` has no branch `{branch}`. Push it first with "
                          f"git push {remote} {branch}, or name another with --branch.")
        reason = fetched.stderr.decode("utf-8", errors="replace").strip()
        if unasked:
            reason += ("\nIf SSH has to ask you something, such as the passphrase of your key, run "
                       "this command yourself in a terminal.")
        raise Stop(2, f"Cannot fetch `{branch}` from `{remote}`. Git says: {reason}")
    return git_line(root, "rev-parse", "--verify", "--end-of-options", f"{tracking}^{{commit}}")


def _follows(root: Path, older: str, newer: str) -> bool:
    if not has_commit(root, older):
        return False
    result = run_git(root, "merge-base", "--is-ancestor", older, newer)
    if result.returncode not in (0, 1):
        raise PublicationError("Git cannot compare the published commit with the new one.")
    return result.returncode == 0


def _check_identifiers(commit: str) -> None:
    if len(commit) != 40:
        raise Stop(1, "This repository names its commits with SHA-256, and Gakusha accepts only "
                      "SHA-1 ones, of 40 digits. It cannot be published.")


def _check_history(root: Path, published: str, commit: str, branch: str) -> None:
    if _follows(root, published, commit):
        return
    start = f"Gakusha has commit {published[:7]}, and "
    if git_line(root, "rev-parse", "--is-shallow-repository") == "true":
        raise Stop(1, start + "this clone does not hold enough history to compare it. Run "
                              "git fetch --unshallow and try again.")
    raise Stop(1, start + f"{commit[:7]} of `{branch}` does not come after it: the branch was "
                          "rewritten or went back, or Gakusha was just moved to another branch. "
                          "If that is intended, run again with --accept-rewrite.")


def _check_depth(root: Path, published: str | None, commit: str) -> None:
    """Refuse when a shallow clone would give wrong authors.

    Git sees the commits where the clone was cut as the ones that created every file.
    """
    if git_line(root, "rev-parse", "--is-shallow-repository") != "true":
        return
    if published and has_commit(root, published):
        # A merged branch can bring older history although the published commit is here. It then
        # reaches a commit without parents: the first of the project, or one where Git cut.
        if not git_line(root, "rev-list", "--max-parents=0", f"{published}..{commit}"):
            return
    raise Stop(1, "This clone does not hold enough history to say who wrote each document. Run "
                  "git fetch --unshallow and try again.")


def _names(output: bytes) -> list[str]:
    return [name for name in output.decode("utf-8", errors="replace").split("\0") if name]


def _what_happened(codes: list[str]) -> str:
    """Say in one word what the codes of `git status` or `git diff` tell about a file."""
    code = codes[0]
    # Two codes: out of the index and still in the folder. The others are merge conflicts.
    if len(codes) > 1 or "U" in code or code in ("AA", "DD"):
        return "changed"
    if code == "??" or "A" in code:
        return "new"
    return "deleted" if "D" in code else "changed"


def _local_changes(prefix: str, entries: list[tuple[str, str]]) -> list[str]:
    """Describe what happened to each file that Gakusha would receive, from (code, path)."""
    codes: dict[str, list[str]] = {}
    for code, path in entries:
        name = path.removeprefix(prefix)
        if is_published(name.removeprefix("context/")):
            codes.setdefault(name, []).append(code)
    return [f"{name} ({_what_happened(codes[name])})" for name in sorted(codes)]


def _left_out(root: Path, commit: str) -> tuple[list[str], list[str]]:
    """The local changes that are not committed, and those committed only outside `commit`."""
    prefix = project_prefix(root)
    status = git_output(root, "--no-optional-locks", "status", "--porcelain", "-z", "-uall",
                        "--no-renames", "--", "context")
    uncommitted = _local_changes(prefix, [(entry[:2], entry[3:]) for entry in _names(status)])
    if not has_commit(root, "HEAD"):
        return uncommitted, []
    changed = git_output(root, "log", "-z", "--name-only", "--no-renames", "--no-relative",
                         "--format=", "--no-show-signature", f"{commit}..HEAD", "--", "context")
    # A squash or a cherry-pick publishes the same content in another commit.
    different = _names(git_output(root, "diff", "-z", "--name-status", "--no-renames",
                                  "--no-relative", "--no-ext-diff", commit, "HEAD", "--",
                                  "context"))
    mine = set(_names(changed))
    return uncommitted, _local_changes(prefix, [
        (code, path) for code, path in zip(different[::2], different[1::2]) if path in mine])


def _warn_left_out(console: Console, root: Path, commit: str, branch: str) -> None:
    uncommitted, unpublished = _left_out(root, commit)
    lines = []
    for files, where in ((uncommitted, "Not committed"),
                         (unpublished, "Committed, but not in the published commit (push them, or "
                                       f"merge them into `{branch}`)")):
        if files:
            lines += [f"  {where}:", *(f"    {_one_line(file)}" for file in files)]
    if lines:
        console.warn("\n".join(["These local changes are not published; Gakusha gets the version "
                                "that was pushed:", *lines]))


# --- What Gakusha says ---

def _refused(answer: Answer, project: str, branch: str, url: str) -> Stop:
    """Say in plain words why Gakusha did not accept a request."""
    status, data = answer.status, answer.data or {}
    error = data.get("error") if isinstance(data.get("error"), str) else ""
    if 300 <= status < 400:
        return Stop(1, f"{url} answered with a redirect, which is not followed: the token would "
                       "travel to another address. Set GAKUSHA_URL to the final address.")
    explanations = {
        "project-not-found": f"Gakusha has no project `{project}`, or this token has no permission "
                             "for it. Ask whoever runs Gakusha.",
        "branch-mismatch": f"Gakusha publishes another branch of `{project}`. To change it, run on "
                           f"the server: gakusha project set-branch {project} {branch}",
        "base-mismatch": f"Someone else kept publishing `{project}`. Run this command again later.",
        "commit-superseded": "Gakusha served this commit before and later replaced it, so running "
                             "again will not help. To publish it anyway, add --accept-rewrite.",
        "prefix-unavailable": "Gakusha cannot use the identifier prefix of this project. Ask "
                              "whoever runs Gakusha.",
        "reindex-required": "Gakusha must rebuild its index before it accepts publications. Ask "
                            "whoever runs it.",
        "too-large": "Gakusha refused the publication as too large.",
        "invalid": "Gakusha rejected the documents.",
        "malformed": "Gakusha did not understand the request. Musubi and Gakusha may be of "
                     "different versions: update both.",
        "embeddings-unavailable": "Gakusha cannot compute its search vectors now"
                                  f" ({_one_line(data.get('reason') or 'no reason given')}). "
                                  "Nothing was published.",
        "database-unavailable": "Gakusha cannot reach its database. Nothing was published; try "
                                "again later.",
    }
    if status == 401:
        message = ("Gakusha did not accept the token. Check GAKUSHA_PUBLISH_TOKEN: it may be "
                   "wrong, expired or revoked.")
    elif status == 403:
        message = (f"This token cannot publish `{project}`. Ask whoever runs Gakusha for one with "
                   "permission to publish.")
    elif status == 413:
        message = explanations["too-large"]
    elif error:
        message = explanations.get(error, f"Gakusha refused the request ({_one_line(error)}).")
    elif status >= 500:
        message = f"Gakusha failed (HTTP {status}). Try again later, or check its logs."
    else:
        return _not_gakusha(answer, url)
    if isinstance(data.get("message"), str):
        message += f"\nGakusha says: {_one_line(data['message'])}"
    listed = data.get("findings") if isinstance(data.get("findings"), list) else []
    findings = [(f.get("path") or "(no document)", f"{f.get('code')}: {f.get('message')}")
                for f in listed if isinstance(f, dict)]
    return Stop(1, message, findings)


def _not_gakusha(answer: Answer, url: str) -> Stop:
    return Stop(2, f"The answer from {url} is not one from Gakusha (HTTP {answer.status}). "
                   "Check GAKUSHA_URL.")


def _published_state(client: Client, project: str, branch: str) -> dict | None:
    """What Gakusha serves now, or None when the project was never published."""
    try:
        answer = client.state(project)
    except Unreachable as error:
        raise Stop(2, f"Cannot connect to Gakusha at {client.url} ({_one_line(error)}). Check that "
                      "it is running, or set GAKUSHA_URL.") from None
    data = answer.data or {}
    if answer.status == 404 and data.get("error") == "not-published":
        return None
    if answer.status != 200:
        raise _refused(answer, project, branch, client.url)
    commit = data.get("commit")
    if not (isinstance(data.get("branch"), str) and isinstance(commit, str)
            and _COMMIT.fullmatch(commit)):
        raise _not_gakusha(answer, client.url)
    return data


def _choose_branch(state: dict | None, wanted: str | None, project: str, root: Path) -> str:
    if state is None:
        if not wanted:
            raise Stop(2, f"Gakusha has not published `{project}` yet. Say which branch is the "
                          "reference one, for example:\n"
                          f"  python \"{Path(__file__).resolve()}\" \"{root}\" --branch main")
        return wanted
    if wanted and wanted != state["branch"]:
        raise Stop(1, f"Gakusha publishes `{_one_line(state['branch'])}` of `{project}`, not "
                      f"`{_one_line(wanted)}`. To change it, run on the server: "
                      f"gakusha project set-branch {project} {_one_line(wanted)}")
    return state["branch"]


def _report(console: Console, answer: Answer, project: str, branch: str, commit: str,
            url: str) -> None:
    data = answer.data or {}
    if "revision" not in data:
        raise Stop(2, f"The answer from {url} is not one from Gakusha, so it is not known whether "
                      "it was published. Check GAKUSHA_URL; running this command again is safe.")
    where = f"revision {_one_line(data['revision'])}, branch {branch}, commit {commit[:7]}"
    if answer.status == 200:
        console.say(f"`{project}` was already published: {where}.")
    else:
        added, changed, retired = (data.get(k, 0) for k in ("added", "changed", "retired"))
        console.say(f"Published `{project}`: {where}: {added} added, {changed} changed, "
                    f"{retired} removed.")


def _describe(console: Console, body: dict, state: dict | None, project: str) -> None:
    now = f"commit {state['commit'][:7]}" if state else "nothing"
    console.say("Dry run: nothing was sent.")
    console.say(f"Project {project}, branch {body['branch']}, commit {body['commit'][:7]}. "
                f"Published now: {now}.")
    console.say(f"Documents ({len(body['documents'])}):")
    for document in body["documents"]:
        console.say(f"  {_one_line(document['path'])}")
    authors = sorted({c["author"] for changes in body["changes"].values() for c in changes})
    console.say(f"Authors: {', '.join(map(_one_line, authors)) or 'none since then'}")


# --- The command ---

def _publish(args: argparse.Namespace, console: Console) -> int:
    try:
        token = check_token(os.environ.get("GAKUSHA_PUBLISH_TOKEN", ""))
        console.token = token
        url = check_url(os.environ.get("GAKUSHA_URL") or DEFAULT_URL)
    except ValueError as error:
        raise Stop(2, str(error)) from None
    root = args.project_root.resolve()
    if not root.is_dir():
        raise Stop(2, f"The folder does not exist: {root}")
    project = _project_name(root)
    try:
        _check_repository(root, args.remote)
    except PublicationError as error:  # Git itself cannot run.
        raise Stop(2, str(error)) from None
    if args.branch is not None:
        _check_branch(root, args.branch)
        _check_remote_prefix(root, args.remote, args.branch)
    client = Client(url, token)

    for attempt in range(ATTEMPTS):
        state = _published_state(client, project, args.branch or "<branch>")
        branch = _choose_branch(state, args.branch, project, root)
        _check_branch(root, branch)  # The served one is someone else's text.
        commit = _fetch(console, root, args.remote, branch)
        _check_identifiers(commit)
        published = state["commit"] if state else None
        if published and not args.accept_rewrite:
            _check_history(root, published, commit, branch)
        # Before the checks: a fix that was not pushed is what would explain their errors.
        if attempt == 0:
            _warn_left_out(console, root, commit, branch)
        _check_depth(root, published, commit)
        console.warn(f"Checking commit {commit[:7]} of `{branch}`...")
        body = build(root, commit, branch, published, args.accept_rewrite)
        # The text is Git's, read as the checker reads it: every value stays text.
        named = yaml.load(body["vocabulary"].lstrip("\ufeff"), Loader=yaml.BaseLoader)["project"]
        if named != project:
            raise Stop(1, f"The published commit names the project `{_one_line(named)}`, but your "
                          f"context/vocabulary.yaml says `{project}`. Update your folder or push "
                          "your change, so that both agree.")
        if args.dry_run:
            _describe(console, body, state, project)
            return 0
        count = len(body["documents"])
        console.warn(f"Preparing to send {count} document{'s' if count != 1 else ''}; the first "
                     "time may take minutes, while Gakusha prepares its search...")
        console.sent = True
        try:
            answer = client.publish(project, body)
        except TooLarge as error:
            size = math.ceil(error.size / 1024 / 1024 * 10) / 10
            raise Stop(1, f"The publication takes {size} MB and Gakusha accepts "
                          f"{LIMIT // 1024 // 1024} MB. Nothing was sent.") from None
        except Unreachable as error:
            raise Stop(2, f"The connection to Gakusha at {url} was lost ({_one_line(error)}). It "
                          "may have been published; running this command again is safe.") from None
        if answer.status in (200, 201):
            # It is published: an output that nobody reads any more changes nothing.
            with contextlib.suppress(OSError):
                _report(console, answer, project, branch, commit, url)
            return 0
        console.sent = False  # Refused, so nothing was published.
        mismatch = answer.status == 409 and (answer.data or {}).get("error") == "base-mismatch"
        if not mismatch or attempt == ATTEMPTS - 1:
            raise _refused(answer, project, branch, url)
        console.warn("Gakusha changed while this ran; starting again.")


class _Parser(argparse.ArgumentParser):
    """argparse repeats what was typed, which may be a token."""

    console: Console

    def parse_args(self, args=None, namespace=None):
        known, unknown = self.parse_known_args(args, namespace)
        if unknown:
            options = [value.split("=", 1)[0] for value in unknown if value.startswith("--")]
            self.error(f"unrecognized arguments: {' '.join(options)}" if options else
                       "unrecognized arguments, not repeated here in case one is a credential")
        return known

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.console.warn(f"{self.prog}: error: {message}")
        sys.exit(2)


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    console = Console()
    console.token = os.environ.get("GAKUSHA_PUBLISH_TOKEN", "").strip()
    parser = _Parser(
        description=__doc__.split("\n")[0], allow_abbrev=False,
        epilog="The token is read from GAKUSHA_PUBLISH_TOKEN and the address from GAKUSHA_URL "
               f"(default {DEFAULT_URL}).")
    parser.add_argument("project_root", type=Path, help="folder of the project, with context/")
    parser.add_argument("--branch", help="reference branch; needed only the first time")
    parser.add_argument("--remote", default="origin", help="default: origin")
    parser.add_argument("--accept-rewrite", action="store_true",
                        help="publish although the branch was rewritten or went back")
    parser.add_argument("--dry-run", action="store_true", help="check and list, send nothing")
    parser.console = console
    args = parser.parse_args(argv)
    try:
        return _publish(args, console)
    except Stop as stop:
        console.findings(stop.findings)
        console.warn(str(stop))
        return stop.code
    except PublicationError as error:
        console.findings(_errors(error.findings))
        console.warn(f"{error} Nothing was published.")
        return 1
    except OSError as error:
        outcome = ("It may have been published; running this command again is safe"
                   if console.sent else "Nothing was published")
        console.warn(f"{outcome}: {_one_line(error)}")
        return 1
    except KeyboardInterrupt:
        console.warn("Interrupted. Running this command again is safe.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
