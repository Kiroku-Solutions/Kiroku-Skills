import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from support import DEFAULT_VOCAB, SCRIPTS, doc, git

import gakusha_client
import publication
from gakusha_client import Answer
from publish_context import _refused, main

RF = "functional-requirement/RF-001.md"
ADR = "adr/ADR-001.md"
TOKEN = "gk" + "s_" + "fake0token" * 3
# Not shaped like any known credential, so only knowing it can hide it.
PLAIN_TOKEN = "plain-fake-token-for-tests"
ROOT = Path(__file__).resolve().parents[1]


def not_published(code="not-published"):
    return 404, {"error": code, "message": "none", "findings": []}


def served(commit, branch="main", revision=3):
    return 200, {"branch": branch, "commit": commit, "revision": revision}


def created(status=201, added=2, changed=0, retired=0):
    return status, {"revision": 4, "commit": "0" * 40, "added": added, "changed": changed,
                    "retired": retired, "embedded": 0}


def refusal(status, error, message="Said by the server.", **more):
    return status, {"error": error, "message": message, "findings": [], **more}


COMMIT = re.compile(r"[0-9a-f]{40}")
DATE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:\d\d)")


def drift(raw):
    """Say how a body differs from what the real server accepts, or None."""
    def texts(value):
        return isinstance(value, list) and all(isinstance(v, str) for v in value)

    def rows(value, *names):
        return isinstance(value, list) and all(
            isinstance(row, dict) and set(row) == set(names) and texts(list(row.values()))
            for row in value)

    try:
        body = json.loads(raw.decode("utf-8"))
    except ValueError:
        return "it is not JSON in UTF-8"
    checks = {
        "commit": lambda v: isinstance(v, str) and COMMIT.fullmatch(v),
        "branch": lambda v: isinstance(v, str) and v.strip(),
        "baseCommit": lambda v: v is None or isinstance(v, str) and COMMIT.fullmatch(v),
        "acceptRewrite": lambda v: isinstance(v, bool),
        "vocabulary": lambda v: isinstance(v, str),
        "sharedVocabulary": lambda v: (isinstance(v, dict) and set(v) == {"kinds", "taskTypes"}
                                       and rows(v["kinds"], "name", "code", "description")
                                       and texts(v["taskTypes"])),
        "documents": lambda v: v and rows(v, "path", "content"),
        "staleDocuments": lambda v: texts(v) and set(v) <= {d["path"] for d in body["documents"]},
        "changes": lambda v: isinstance(v, dict) and all(
            rows(commits, "commit", "author", "date")
            and all(COMMIT.fullmatch(c["commit"]) and DATE.fullmatch(c["date"]) for c in commits)
            for commits in v.values()),
    }
    if not isinstance(body, dict) or set(body) != set(checks):
        return "its members are not the nine of the contract"
    return next((f"`{name}` is not valid" for name, valid in checks.items()
                 if not valid(body[name])), None)


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        server = self.server
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        server.requests.append((self.command, self.path, dict(self.headers), body))
        if self.command == "PUT" and drift(body):
            server.drifts.append(drift(body))
        queue = server.answers[self.command]
        status, data = queue.pop(0) if len(queue) > 1 else queue[0]
        if status == "drop":
            self.close_connection = True
            return
        if status == "hang":
            server.release.wait(10)
            return
        raw = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
        self.send_response(status)
        if 300 <= status < 400:
            self.send_header("Location", server.location)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_PUT = answer

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass  # A client that stops waiting is part of some tests.


def start_server(case):
    server = Server(("127.0.0.1", 0), Handler)
    server.requests = []
    server.drifts = []
    case.addCleanup(lambda: case.assertEqual(server.drifts, []))
    server.answers = {"GET": [not_published()], "PUT": [created()]}
    server.release = threading.Event()
    server.location = ""
    server.url = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
    thread.start()
    case.addCleanup(server.server_close)
    case.addCleanup(server.shutdown)
    case.addCleanup(server.release.set)
    return server


def write(root, files):
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")


def commit(root, files=None):
    write(root, files or {})
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", "change")
    return git(root, "rev-parse", "HEAD")


def context_files(docs, vocabulary=DEFAULT_VOCAB):
    files = {f"context/{rel}": text for rel, text in docs.items()}
    return {**files, "context/vocabulary.yaml": vocabulary}


def setUpModule():
    """Make the pushed project once: each test gets a copy, which is much faster."""
    global TEMPLATE, FIRST
    temp = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(temp.cleanup)
    TEMPLATE = Path(temp.name).resolve()
    remote, root = TEMPLATE / "remote.git", TEMPLATE / "repo"
    remote.mkdir()
    root.mkdir()
    with mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"):
        git(remote, "init", "-q", "--bare", "-b", "main")
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "core.autocrlf", "true")
        git(root, "remote", "add", "origin", "../remote.git")  # Relative: a copy keeps working.
        FIRST = commit(root, context_files({RF: doc()}))
        git(root, "push", "-q", "origin", "main")


class CommandCase(unittest.TestCase):
    """A project with its context pushed to a local bare repository, and a fake Gakusha."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()
        self.scratch = self.tmp / "scratch"
        self.scratch.mkdir()
        patch = mock.patch.object(tempfile, "tempdir", str(self.scratch))
        patch.start()
        self.addCleanup(patch.stop)
        self.server = start_server(self)
        environment = mock.patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        for name in list(os.environ):
            if name.upper().endswith("_PROXY") or name.upper().startswith("GAKUSHA_"):
                del os.environ[name]
        os.environ.update(GAKUSHA_URL=self.server.url, GAKUSHA_PUBLISH_TOKEN=TOKEN,
                          GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        shutil.copytree(TEMPLATE, self.tmp, dirs_exist_ok=True)
        self.remote, self.root, self.first = self.tmp / "remote.git", self.tmp / "repo", FIRST

    def write(self, files):
        write(self.root, files)

    def commit(self, files=None):
        return commit(self.root, files)

    def context(self, docs=None, vocabulary=DEFAULT_VOCAB):
        return self.commit(context_files(docs or {RF: doc()}, vocabulary))

    def push(self, branch="main"):
        git(self.root, "push", "-q", "-f", "origin", f"HEAD:refs/heads/{branch}")

    def run_main(self, *args, root=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main([str(root or self.root), *args])
        self.assertNotIn("Traceback", output.getvalue())
        return code, output.getvalue()

    def publish(self, *args):
        return self.run_main("--branch", "main", *args)

    def sent(self, method="PUT"):
        return [r for r in self.server.requests if r[0] == method]

    def body(self):
        return json.loads(self.sent()[-1][3])

    def assert_nothing_left(self):
        listed = git(self.root, "worktree", "list", "--porcelain")
        self.assertEqual(listed.count("worktree "), 1, listed)
        self.assertEqual(list(self.scratch.iterdir()), [])


class PublishTests(CommandCase):
    def test_publishes_the_remote_branch_not_the_local_one(self):
        self.commit({f"context/{RF}": doc(title="Sin subir")})
        branches = git(self.root, "for-each-ref", "refs/heads")
        code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.body()["commit"], self.first)
        self.assertEqual(self.body()["documents"], [{"path": RF, "content": doc()}])
        self.assertEqual(git(self.root, "for-each-ref", "refs/heads"), branches)
        self.assertFalse((self.root / ".git" / "FETCH_HEAD").exists())
        self.assert_nothing_left()

    def test_request_and_success_line(self):
        self.server.answers["PUT"] = [created(added=2, changed=1, retired=3)]
        code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertIn(f"Published `demo`: revision 4, branch main, commit {self.first[:7]}: "
                      "2 added, 1 changed, 3 removed.", output)
        method, path, headers, _ = self.sent()[0]
        self.assertEqual(path, "/projects/demo/context")
        self.assertEqual(headers["Authorization"], f"Bearer {TOKEN}")
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual((self.body()["branch"], self.body()["baseCommit"]), ("main", None))
        self.assertIs(self.body()["acceptRewrite"], False)

    def test_says_what_it_is_doing(self):
        errors = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            self.assertEqual(main([str(self.root), "--branch", "main"]), 0)
        checking, sending = errors.getvalue().splitlines()
        self.assertEqual(checking, f"Checking commit {self.first[:7]} of `main`...")
        self.assertTrue(sending.startswith("Preparing to send 1 document; the first time may take minutes"),
                        sending)
        output = self.publish("--dry-run")[1]
        self.assertIn("Checking commit", output)
        self.assertNotIn("Preparing to send", output)

    def test_nothing_of_the_users_repository_changes(self):
        other = self.tmp / "other"
        git(self.tmp, "clone", "-q", str(self.remote), str(other))
        git(other, "tag", "old", self.first)
        second = commit(other, {f"context/{ADR}": doc("adr")})
        git(other, "tag", "-a", "new", "-m", "new")
        git(other, "push", "-q", "--tags", "origin", "main")
        self.write({f"context/{RF}": doc(title="Sin confirmar"), "notes.txt": "x"})
        git(self.root, "add", "notes.txt")
        # A date the index does not know: any command allowed to would write it there.
        os.utime(self.root / "context" / "vocabulary.yaml", (1, 1))

        def state():
            files = {p.relative_to(self.root).as_posix(): p.read_bytes()
                     for p in self.root.rglob("*")
                     if p.is_file() and ".git" not in p.relative_to(self.root).parts}
            private = {name: (self.root / ".git" / name).read_bytes()
                       for name in ("index", "config", "HEAD")}
            refs = dict(line.split() for line in git(
                self.root, "for-each-ref", "--format=%(refname) %(objectname)").splitlines())
            return files, private, refs

        before = state()
        code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.body()["commit"], second)
        files, private, refs = state()
        self.assertEqual(refs.pop("refs/remotes/origin/main"), second)
        self.assertEqual(before[2].pop("refs/remotes/origin/main"), self.first)
        self.assertEqual((files, private, refs), before)
        self.assert_nothing_left()

    def test_a_sha256_repository_is_refused_before_sending(self):
        remote, root = self.tmp / "remote256.git", self.tmp / "repo256"
        git(self.tmp, "init", "-q", "--bare", "--object-format=sha256", str(remote))
        git(self.tmp, "init", "-q", "-b", "main", "--object-format=sha256", str(root))
        git(root, "remote", "add", "origin", str(remote))
        commit(root, context_files({RF: doc()}))
        git(root, "push", "-q", "origin", "main")
        for args in ([], ["--dry-run"]):
            with self.subTest(args):
                code, output = self.run_main("--branch", "main", *args, root=root)
                self.assertEqual(code, 1, output)
                self.assertIn("SHA-256", output)
                self.assertEqual(len(output.strip().splitlines()), 1, output)
        self.assertEqual(self.sent(), [])

    def test_unchanged_is_said(self):
        self.server.answers = {"GET": [served(self.first)], "PUT": [created(200, 0)]}
        code, output = self.run_main()
        self.assertEqual(code, 0, output)
        self.assertIn("`demo` was already published: revision 4", output)

    def test_first_time_requires_branch(self):
        code, output = self.run_main()
        self.assertEqual(code, 2, output)
        self.assertIn(f'python "{SCRIPTS / "publish_context.py"}" "{self.root}" --branch main',
                      output)
        self.assertEqual(self.sent(), [])

    def test_later_uses_the_served_branch(self):
        second = self.commit({f"context/{ADR}": doc("adr")})
        self.push("develop")
        self.server.answers["GET"] = [served(self.first, "develop")]
        code, output = self.run_main()
        self.assertEqual(code, 0, output)
        body = self.body()
        self.assertEqual((body["branch"], body["commit"], body["baseCommit"]),
                         ("develop", second, self.first))
        self.assertEqual(list(body["changes"]), [ADR])

    def test_another_branch_than_the_served_one(self):
        self.push("develop")
        self.server.answers["GET"] = [served(self.first)]
        code, output = self.run_main("--branch", "develop")
        self.assertEqual(code, 1, output)
        self.assertIn("gakusha project set-branch demo develop", output)
        self.assertEqual(self.sent(), [])

    def test_branch_that_is_not_on_the_remote(self):
        code, output = self.run_main("--branch", "missing")
        self.assertEqual(code, 2, output)
        self.assertIn("`missing`", output)
        self.assertIn("git push", output)
        self.assertEqual(self.sent(), [])

    def test_branch_and_remote_cannot_be_options(self):
        for args in (["--branch=--upload-pack=x"], ["--branch=@{-1}"], ["--branch=a:b"],
                     ["--branch", "main", "--remote=--upload-pack=x"],
                     ["--branch", "main", "--remote", "nowhere"]):
            with self.subTest(args):
                code, output = self.run_main(*args)
                self.assertEqual(code, 2, output)
        self.assertEqual(self.sent(), [])

    def test_served_branch_is_not_trusted(self):
        self.server.answers["GET"] = [served(self.first, "--upload-pack=x")]
        code, output = self.run_main()
        self.assertEqual(code, 2, output)
        self.assertIn("not a valid branch name", output)

    def test_credentials_in_the_remote_are_never_shown(self):
        secret = "sup3r" + "hidden"
        address = f"http://someone:{secret}@127.0.0.1:1/x.git"
        git(self.root, "remote", "set-url", "origin", address)
        for args in (["--branch", "main"], ["--branch", "main", "--remote", address]):
            with self.subTest(args):
                code, output = self.run_main(*args)
                self.assertEqual(code, 2, output)
                self.assertNotIn(secret, output)
                self.assertNotIn("someone", output)

    def test_git_messages_cannot_drive_the_terminal(self):
        failure = subprocess.CompletedProcess([], 128, b"", b"remote: \x1b[2Jgone\r\nfatal: no")
        real = publication.run_git
        def fake(root, *args):
            return failure if args[0] in ("fetch", "ls-remote") else real(root, *args)
        with mock.patch("publish_context.run_git", fake):
            code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertNotIn("\x1b", output)
        self.assertNotIn("\r", output)
        self.assertIn("remote: ?[2Jgone\nfatal: no", output)

    def ssh_refuses(self, reason, then=None):
        """Make the first download fail as ssh does; `then` answers the ones that use the terminal."""
        refused = subprocess.CompletedProcess([], 128, b"", reason)
        real, self.downloads = publication.run_git, []

        def fake(root, *args, terminal=False):
            if args[0] not in ("fetch", "ls-remote"):
                return real(root, *args)
            self.downloads.append((args[0], terminal))
            return (then or real(root, *args)) if terminal else refused
        return mock.patch("publish_context.run_git", fake)

    def test_ssh_can_ask_in_the_terminal(self):
        for reason in (b"git@host: Permission denied (publickey).", b"Host key verification failed."):
            with self.subTest(reason), self.ssh_refuses(reason), \
                    mock.patch("publish_context._ssh_needs_terminal", return_value=True):
                code, output = self.publish()
                self.assertEqual(code, 0, output)
                self.assertEqual(self.downloads, [("fetch", False), ("fetch", True)])

    def test_ssh_asked_and_it_still_fails(self):
        failed = subprocess.CompletedProcess([], 128, b"", None)
        with self.ssh_refuses(b"Permission denied (publickey).", failed), \
                mock.patch("publish_context._ssh_needs_terminal", return_value=True):
            code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertEqual(self.downloads, [("fetch", False), ("fetch", True)])  # Not asked a third time.
        self.assertIn("Git says why above", output)

    def test_ssh_cannot_ask_without_a_terminal(self):
        with self.ssh_refuses(b"Permission denied (publickey)."):
            code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertNotIn(("fetch", True), self.downloads)
        self.assertIn("run this command yourself in a terminal", output)

    def test_other_failures_do_not_use_the_terminal(self):
        with self.ssh_refuses(b"Could not resolve hostname"), \
                mock.patch("publish_context._ssh_needs_terminal", return_value=True):
            code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertNotIn(("fetch", True), self.downloads)
        self.assertNotIn("in a terminal", output)

    def test_git_shares_the_terminal_only_when_asked(self):
        with mock.patch("subprocess.run", wraps=subprocess.run) as run:
            publication.run_git(self.root, "rev-parse", "HEAD")
            publication.run_git(self.root, "rev-parse", "HEAD", terminal=True)
        self.assertEqual([call.kwargs["stderr"] for call in run.call_args_list], [subprocess.PIPE, None])

    def test_remote_name_in_the_branch(self):
        for answers in ([not_published()], [served(self.first)]):
            with self.subTest(answers[0][0]):
                self.server.answers["GET"] = answers
                code, output = self.run_main("--branch", "origin/main")
                self.assertEqual(code, 2, output)
                self.assertIn("--branch main", output)
                self.assertNotIn("set-branch", output)
        self.assertEqual(self.sent(), [])

    def test_a_branch_really_named_like_that_is_used(self):
        self.push("origin/main")
        code, output = self.run_main("--branch", "origin/main")
        self.assertEqual(code, 0, output)

    def test_git_says_why_it_cannot_use_the_repository(self):
        failure = subprocess.CompletedProcess([], 128, b"", b"fatal: detected dubious ownership")
        with mock.patch("publish_context.run_git", return_value=failure):
            code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertIn("not a Git repository", output)
        self.assertIn("dubious ownership", output)

    def test_git_does_not_receive_the_token(self):
        with mock.patch("subprocess.run", wraps=subprocess.run) as run:
            self.assertEqual(self.publish()[0], 0)
        environments = [call.kwargs.get("env") for call in run.call_args_list]
        self.assertTrue(environments)
        for environment in environments:
            self.assertIsNotNone(environment)
            self.assertNotIn("GAKUSHA_PUBLISH_TOKEN", environment)

    def test_bad_arguments_do_not_echo_a_token(self):
        os.environ["GAKUSHA_PUBLISH_TOKEN"] = PLAIN_TOKEN
        for args in (["--token", TOKEN], [f"--token={PLAIN_TOKEN}"], [PLAIN_TOKEN]):
            with self.subTest(args[0][:7]):
                output = io.StringIO()
                with contextlib.redirect_stderr(output), self.assertRaises(SystemExit) as raised:
                    main([str(self.root), *args])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("unrecognized arguments", output.getvalue())
                self.assertNotIn(TOKEN, output.getvalue())
                self.assertNotIn(PLAIN_TOKEN, output.getvalue())

    def test_unknown_arguments_are_named_without_their_values(self):
        for args, named in ((["--token", "some-secret"], "--token"),
                            (["--token=some-secret", "--other"], "--token --other"),
                            (["-t", "some-secret"], ""), (["some-secret"], "")):
            with self.subTest(args):
                output = io.StringIO()
                with contextlib.redirect_stderr(output), self.assertRaises(SystemExit) as raised:
                    main([str(self.root), *args])
                self.assertEqual(raised.exception.code, 2)
                last = output.getvalue().splitlines()[-1]
                self.assertNotIn("some-secret", output.getvalue())
                self.assertIn("unrecognized arguments", last)
                if named:
                    self.assertTrue(last.endswith(f": {named}"), last)
        self.assertEqual(self.server.requests, [])

    def test_vocabulary_with_a_project_that_is_not_a_name(self):
        for value in ("[a, b]", "{a: b}"):
            with self.subTest(value):
                self.write({"context/vocabulary.yaml":
                            DEFAULT_VOCAB.replace("project: demo", f"project: {value}")})
                code, output = self.publish()
                self.assertEqual(code, 2, output)
                self.assertIn("project name", output)

    def test_project_name_is_one_path_segment(self):
        self.context(vocabulary=DEFAULT_VOCAB.replace("project: demo", "project: a b/c?d"))
        self.push()
        self.publish("--dry-run")
        self.assertEqual(self.sent("GET")[0][1], "/projects/a%20b%2Fc%3Fd/context")

    def test_published_name_must_be_the_local_one(self):
        self.write({"context/vocabulary.yaml": DEFAULT_VOCAB.replace("demo", "other")})
        code, output = self.publish()
        self.assertEqual(code, 1, output)
        self.assertIn("`other`", output)
        self.assertIn("`demo`", output)
        self.assertEqual(self.sent(), [])

    def test_folder_that_is_not_a_project(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        code, output = self.run_main(root=empty)
        self.assertEqual(code, 2, output)
        self.assertIn("context/vocabulary.yaml", output)
        (empty / "context").mkdir()
        (empty / "context" / "vocabulary.yaml").write_text(DEFAULT_VOCAB, encoding="utf-8")
        code, output = self.run_main(root=empty)
        self.assertEqual(code, 2, output)
        self.assertIn("not a Git repository", output)
        self.assertEqual(self.server.requests, [])

    def test_git_dir_of_a_hook_is_ignored(self):
        other = self.tmp / "other"
        other.mkdir()
        git(other, "init", "-q")
        with mock.patch.dict(os.environ, {"GIT_DIR": str(other / ".git"),
                                          "GIT_WORK_TREE": str(other)}):
            code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.body()["commit"], self.first)


WARNING = ("These local changes are not published; Gakusha gets the version that was pushed:\n")
UNCOMMITTED = "  Not committed:\n"
UNPUBLISHED = ("  Committed, but not in the published commit (push them, or merge them into "
               "`main`):\n")


class LeftOutTests(CommandCase):
    def broken_on_the_remote(self):
        self.context({RF: doc(drop=("title",))})
        self.push()

    def assert_refused_with_warning(self, reason, *names):
        code, output = self.publish()
        self.assertEqual(code, 1, output)
        self.assertIn(reason, output)
        self.assertIn(WARNING, output)
        for name in names:
            self.assertIn(f"\n    {name}\n", output)
        self.assertEqual(self.sent(), [])

    def test_an_uncommitted_fix_is_named_when_the_check_fails(self):
        self.broken_on_the_remote()
        self.write({f"context/{RF}": doc()})
        self.assert_refused_with_warning("1 error", f"context/{RF} (changed)")

    def test_a_fix_not_pushed_is_named_when_the_check_fails(self):
        self.broken_on_the_remote()
        self.context()
        self.assert_refused_with_warning("1 error", f"context/{RF} (changed)")

    def test_a_context_never_committed_is_named(self):
        git(self.root, "rm", "-q", "-r", "--cached", "context")
        git(self.root, "commit", "-q", "-m", "without")
        self.push()
        self.assert_refused_with_warning("no context/ folder", f"context/{RF} (new)",
                                         "context/vocabulary.yaml (new)")

    def test_only_what_would_be_published_is_named(self):
        unpublished = ("plan.md", "index.md", "fronts.md", "notes.txt", "superpowers/design.md")
        self.commit({f"context/{name}": "x" for name in unpublished[:2]})
        self.write({f"context/{name}": "y" for name in unpublished})
        output = self.publish()[1]
        self.assertNotIn("not published", output)

    def test_local_changes_are_listed_with_what_happened_to_each(self):
        self.context({name: doc("adr", id=f"DEMO-ADR-00{number}") for number, name in
                      enumerate(("adr/a.md", "adr/b.md", "adr/c.md", "adr/d.md"), 1)})
        self.push()
        (self.root / "context/adr/b.md").unlink()
        self.commit({"context/adr/a.md": "x", "context/adr/new.md": "x"})
        (self.root / "context/adr/d.md").unlink()
        self.write({"context/adr/c.md": "x", "context/nuevo año.md": "x", "src/code.py": "x"})
        expected = (WARNING + UNCOMMITTED + "    context/adr/c.md (changed)\n"
                    "    context/adr/d.md (deleted)\n    context/nuevo año.md (new)\n"
                    + UNPUBLISHED + "    context/adr/a.md (changed)\n"
                    "    context/adr/b.md (deleted)\n    context/adr/new.md (new)\n")
        for args in ([], ["--dry-run"]):
            with self.subTest(args):
                code, output = self.publish(*args)
                self.assertEqual(code, 0, output)
                self.assertIn(expected, output)
                self.assertNotIn("src/code.py", output)
        documents = {d["path"]: d["content"] for d in self.body()["documents"]}
        self.assertEqual(documents["adr/d.md"], doc("adr", id="DEMO-ADR-004"))

    def test_staged_changes_are_listed_the_same_way(self):
        self.context({RF: doc(), ADR: doc("adr")})
        self.push()
        git(self.root, "rm", "-q", f"context/{ADR}")
        self.write({f"context/{RF}": "x", "context/adr/new.md": "x"})
        git(self.root, "add", "context")
        output = self.publish()[1]
        self.assertIn(WARNING + UNCOMMITTED + f"    context/{ADR} (deleted)\n"
                      f"    context/adr/new.md (new)\n    context/{RF} (changed)\n", output)
        self.assertNotIn(UNPUBLISHED, output)

    def test_a_file_only_removed_from_the_index_is_listed_once(self):
        git(self.root, "rm", "-q", "--cached", f"context/{RF}")
        output = self.publish()[1]
        self.assertIn(WARNING + UNCOMMITTED + f"    context/{RF} (changed)\n", output)
        self.assertEqual(output.count(RF), 1)

    def test_project_in_a_subfolder_with_several_commits_left_out(self):
        app = self.root / "apps" / "web"
        commit(self.root, {f"apps/web/{name}": text
                           for name, text in context_files({RF: doc()}).items()})
        self.push()
        commit(self.root, {f"apps/web/context/{ADR}": doc("adr")})
        commit(self.root, {"apps/web/context/adr/ADR-002.md": "x"})
        write(app, {"context/plan.md": "x"})
        code, output = self.run_main("--branch", "main", root=app)
        self.assertEqual(code, 0, output)
        for name in (ADR, "adr/ADR-002.md"):
            self.assertIn(f"\n    context/{name} (new)", output)
        self.assertNotIn("plan.md", output)
        self.assertNotIn("apps/web/context", output)

    def test_same_content_in_other_commits_is_not_warned_about(self):
        git(self.root, "commit", "-q", "--amend", "-m", "squashed elsewhere")
        output = self.publish()[1]
        self.assertNotIn("not published", output)


class HistoryTests(CommandCase):
    def rewrite(self):
        """Publish a commit, then replace it on the remote with one that does not follow it."""
        published = self.commit({f"context/{ADR}": doc("adr")})
        self.push()
        git(self.root, "reset", "-q", "--hard", self.first)
        replacement = self.commit({"src/other.py": "x"})
        self.push()
        self.server.answers["GET"] = [served(published)]
        return replacement

    def test_older_commit_is_refused_before_sending(self):
        self.rewrite()
        code, output = self.run_main()
        self.assertEqual(code, 1, output)
        self.assertIn("--accept-rewrite", output)
        self.assertEqual(self.sent(), [])
        self.assert_nothing_left()

    def test_a_commit_git_does_not_know_is_refused(self):
        self.server.answers["GET"] = [served("1" * 40)]
        code, output = self.run_main()
        self.assertEqual(code, 1, output)
        self.assertIn("--accept-rewrite", output)

    def test_a_branch_just_chosen_on_the_server_is_not_called_rewritten(self):
        published = self.commit({f"context/{ADR}": doc("adr")})
        self.push()
        git(self.root, "reset", "-q", "--hard", self.first)
        self.commit({"src/other.py": "x"})
        self.push("develop")
        self.server.answers["GET"] = [served(published, "develop")]
        code, output = self.run_main()
        self.assertEqual(code, 1, output)
        self.assertIn("moved to another branch", output)
        self.assertIn("--accept-rewrite", output)
        self.assertNotIn(f"{published[:7]} of `develop`", output)

    def test_accept_rewrite_is_sent(self):
        # The remote-tracking branch still holds the old commit: the fetch must move it back.
        replacement = self.rewrite()
        git(self.root, "update-ref", "refs/remotes/origin/main",
            self.server.answers["GET"][0][1]["commit"])
        code, output = self.run_main("--accept-rewrite")
        self.assertEqual(code, 0, output)
        self.assertIs(self.body()["acceptRewrite"], True)
        self.assertEqual(self.body()["commit"], replacement)

    def shallow_clone(self, depth=1):
        clone = self.tmp / "clone"  # From a file:// address, or Git ignores the depth.
        git(self.tmp, "clone", "-q", "--depth", str(depth), self.remote.as_uri(), str(clone))
        return clone

    def assert_needs_history(self, clone, *args):
        code, output = self.run_main(*args, root=clone)
        self.assertEqual(code, 1, output)
        self.assertIn("git fetch --unshallow", output)
        self.assertNotIn("--accept-rewrite", output)
        self.assertEqual(self.sent(), [])

    def test_shallow_clone_cannot_publish_the_first_time(self):
        self.commit({f"context/{ADR}": doc("adr")})
        self.push()
        clone = self.shallow_clone()
        for args in (["--branch", "main"], ["--branch", "main", "--accept-rewrite"],
                     ["--branch", "main", "--dry-run"]):
            with self.subTest(args):
                self.assert_needs_history(clone, *args)

    def test_shallow_clone_without_the_published_commit(self):
        self.commit({f"context/{ADR}": doc("adr")})
        self.push()
        clone = self.shallow_clone()
        self.server.answers["GET"] = [served(self.first)]
        self.assert_needs_history(clone)
        self.assert_needs_history(clone, "--accept-rewrite")

    def test_shallow_clone_with_the_published_commit_is_enough(self):
        clone = self.shallow_clone()
        second = self.commit({f"context/{ADR}": doc("adr")})
        self.push()
        self.server.answers["GET"] = [served(self.first)]
        code, output = self.run_main(root=clone)
        self.assertEqual(code, 0, output)
        changes = self.body()["changes"]
        self.assertEqual(list(changes), [ADR])
        self.assertEqual([c["commit"] for c in changes[ADR]], [second])

    def test_shallow_clone_cut_inside_a_merged_branch(self):
        git(self.root, "switch", "-q", "-c", "side")
        self.commit({f"context/{ADR}": doc("adr")})
        self.commit({"src/side.py": "x"})
        git(self.root, "switch", "-q", "main")
        published = self.commit({"src/main.py": "x"})
        git(self.root, "merge", "-q", "--no-ff", "side", "-m", "merge")
        self.push()
        # The published commit is here, but the side branch is cut: its tip would pass for the
        # author of every document.
        clone = self.shallow_clone(depth=2)
        self.server.answers["GET"] = [served(published)]
        self.assert_needs_history(clone)

    def test_an_older_branch_merged_after_the_shallow_clone(self):
        git(self.root, "switch", "-q", "-c", "side")
        self.commit({f"context/{ADR}": doc("adr")})
        git(self.root, "switch", "-q", "main")
        published = self.commit({"src/main.py": "x"})
        self.push()
        clone = self.shallow_clone()
        git(self.root, "merge", "-q", "--no-ff", "side", "-m", "merge")
        self.push()
        # The merge brings the history from before the cut, which would all pass for new.
        self.server.answers["GET"] = [served(published)]
        self.assert_needs_history(clone)

    def test_base_mismatch_starts_again(self):
        self.server.answers = {"GET": [not_published(), served(self.first)],
                               "PUT": [refusal(409, "base-mismatch"), created()]}
        code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertEqual([r[0] for r in self.server.requests], ["GET", "PUT", "GET", "PUT"])
        self.assertEqual(self.body()["baseCommit"], self.first)

    def test_base_mismatch_stops_after_three_attempts(self):
        self.server.answers["PUT"] = [refusal(409, "base-mismatch")]
        code, output = self.publish()
        self.assertEqual(code, 1, output)
        self.assertEqual(len(self.sent()), 3)
        self.assertIn("again", output)


class AnswerCase(CommandCase):
    """For what is said about an answer, a ready body saves building one each time."""

    def setUp(self):
        super().setUp()
        body = {"commit": self.first, "branch": "main", "baseCommit": None,
                "acceptRewrite": False, "vocabulary": DEFAULT_VOCAB,
                "sharedVocabulary": {"kinds": [], "taskTypes": []},
                "documents": [{"path": RF, "content": doc()}], "staleDocuments": [],
                "changes": {}}
        patch = mock.patch("publish_context.build", return_value=body)
        patch.start()
        self.addCleanup(patch.stop)


class LocalRefusalTests(CommandCase):
    def test_local_findings_are_shown_by_document(self):
        self.context({RF: doc(drop=("title",)), ADR: doc("adr", drop=("title",))})
        self.push()
        code, output = self.publish()
        self.assertEqual(code, 1, output)
        lines = output.splitlines()
        for name in (ADR, RF):
            self.assertIn("title", lines[lines.index(name) + 1])
        self.assertEqual(self.sent(), [])
        self.assert_nothing_left()



class RefusalTests(AnswerCase):
    def test_server_findings_are_shown_by_document(self):
        findings = [{"path": RF, "code": "one", "message": "First."},
                    {"path": ADR, "code": "two", "message": "Second."},
                    {"path": RF, "code": "three", "message": "Third\x1b[31m\nline."}]
        self.server.answers["PUT"] = [refusal(422, "invalid", findings=findings)]
        code, output = self.publish()
        self.assertEqual(code, 1, output)
        self.assertIn(f"{ADR}\n  two: Second.\n{RF}\n  one: First.\n  three: Third?[31m?line.",
                      output)

    def explain(self, answer):
        status, data = answer
        stop = _refused(Answer(status, data if isinstance(data, dict) else None), "demo", "main",
                        "http://gakusha")
        self.assertEqual(stop.code, 1)
        return str(stop)

    def test_other_rejections_are_explained(self):
        cases = {
            "token": ((401, None), "GAKUSHA_PUBLISH_TOKEN"),
            "permission": ((403, None), "cannot publish"),
            "project": (not_published("project-not-found"), "has no project `demo`"),
            "branch": (refusal(409, "branch-mismatch"), "set-branch demo main"),
            "superseded": (refusal(409, "commit-superseded"), "--accept-rewrite"),
            "prefix": (refusal(409, "prefix-unavailable"), "Ask whoever runs Gakusha"),
            "reindex": (refusal(409, "reindex-required"), "index"),
            "large": (refusal(413, "too-large"), "too large"),
            "large, no JSON": ((413, None), "too large"),
            "malformed": (refusal(400, "malformed"), "version"),
            "embeddings": (refusal(503, "embeddings-unavailable", reason="timeout"), "(timeout)"),
            "database": (refusal(503, "database-unavailable"), "database"),
            "new code": (refusal(409, "something-new"), "something-new"),
            "crash": ((500, None), "HTTP 500"),
        }
        for name, (answer, expected) in cases.items():
            with self.subTest(name):
                message = self.explain(answer)
                self.assertIn(expected, message)
                if answer[1]:
                    self.assertIn("Gakusha says: " + answer[1]["message"], message)

    def test_no_advice_that_cannot_work(self):
        superseded = self.explain(refusal(409, "commit-superseded"))
        self.assertIn("will not help", superseded)
        # The server's own message says what to do; "later" is wrong without credit.
        self.assertNotIn("later", self.explain(refusal(503, "embeddings-unavailable")))
        # The server also answers this for too many documents: its message says which.
        self.assertNotIn("10 MB", self.explain(refusal(413, "too-large")))

    def test_a_rejection_reaches_the_user(self):
        self.server.answers["PUT"] = [refusal(409, "reindex-required")]
        code, output = self.publish()
        self.assertEqual(code, 1, output)
        self.assertIn("index", output)
        self.assertIn("Said by the server.", output)

    def test_rejections_of_the_first_request(self):
        for answer, expected in (((401, b""), "GAKUSHA_PUBLISH_TOKEN"),
                                 (not_published("project-not-found"), "has no project"),
                                 (refusal(503, "database-unavailable"), "database")):
            with self.subTest(expected):
                self.server.answers["GET"] = [answer]
                code, output = self.publish()
                self.assertEqual(code, 1, output)
                self.assertIn(expected, output)
        self.assertEqual(self.sent(), [])

    def test_answers_that_are_not_from_gakusha(self):
        for method, answer in (("GET", (200, b"<html>")), ("GET", (404, b"Not found")),
                               ("GET", (200, [1])), ("GET", (200, {"commit": "x"})),
                               ("PUT", (201, b"OK")), ("PUT", (201, {}))):
            with self.subTest(method=method, answer=answer):
                self.server.answers = {"GET": [not_published()], "PUT": [created()]}
                self.server.answers[method] = [answer]
                code, output = self.publish()
                self.assertEqual(code, 2, output)
                said = [line for line in output.splitlines()
                        if not line.startswith(("Checking", "Preparing to send"))]
                self.assertEqual(len(said), 1, output)
                self.assertIn(self.server.url, said[0])

    def test_redirect_is_not_followed(self):
        other = start_server(self)
        self.server.location = f"{other.url}/projects/demo/context"
        for method in ("GET", "PUT"):
            for status in (302, 307):
                with self.subTest(method=method, status=status):
                    self.server.answers = {"GET": [not_published()], "PUT": [created()]}
                    self.server.answers[method] = [(status, b"")]
                    code, output = self.publish()
                    self.assertEqual(code, 1, output)
                    self.assertIn("redirect", output)
        self.assertEqual(other.requests, [])


class SizeTests(AnswerCase):
    def test_a_publication_over_the_limit_is_not_sent(self):
        body = {"commit": self.first, "branch": "main", "vocabulary": DEFAULT_VOCAB,
                "documents": [{"path": RF, "content": "x" * gakusha_client.LIMIT}], "changes": {}}
        with mock.patch("publish_context.build", return_value=body):
            code, output = self.publish()
        self.assertEqual(code, 1, output)
        self.assertIn("10.1 MB", output)
        self.assertIn("accepts 10 MB", output)
        self.assertNotIn("may have been published", output)
        self.assertEqual(self.sent(), [])

    def test_the_limit_is_counted_in_bytes(self):
        self.assertEqual(gakusha_client.LIMIT, 10 * 1024 * 1024)
        client = gakusha_client.Client("http://127.0.0.1:1", TOKEN)
        room = gakusha_client.LIMIT - len('{"a": ""}')
        with mock.patch.object(gakusha_client.Client, "_send") as send:
            client.publish("demo", {"a": "x" * room})
            with self.assertRaises(gakusha_client.TooLarge):
                client.publish("demo", {"a": "x" * (room - 1) + "ñ"})
        self.assertEqual(send.call_count, 1)


class ConnectionTests(CommandCase):
    def test_server_down_is_one_line(self):
        self.server.shutdown()
        self.server.server_close()
        code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertEqual(len(output.strip().splitlines()), 1, output)
        self.assertIn(self.server.url, output)

    def test_connection_lost_during_the_publication(self):
        self.server.answers["PUT"] = [("drop", None)]
        code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertIn("may have been published", output)
        self.assertIn("safe", output)

    def test_time_limits(self):
        self.assertEqual((gakusha_client.GET_SECONDS, gakusha_client.PUT_SECONDS), (30, 600))
        self.server.answers["PUT"] = [("hang", None)]
        with mock.patch.object(gakusha_client, "PUT_SECONDS", 0.2):
            code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertIn("may have been published", output)
        self.server.answers["GET"] = [("hang", None)]
        with mock.patch.object(gakusha_client, "GET_SECONDS", 0.2):
            code, output = self.publish()
        self.assertEqual(code, 2, output)
        self.assertNotIn("may have been published", output)

    def test_proxy_variables_are_ignored_for_a_local_address(self):
        proxy = start_server(self)
        for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "all_proxy"):
            os.environ[name] = proxy.url
        code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertEqual(proxy.requests, [])

    def test_proxy_variables_are_respected_elsewhere(self):
        os.environ["https_proxy"] = "http://127.0.0.1:1"
        def proxies(url):
            return [h.proxies for h in gakusha_client.opener(url).handlers
                    if isinstance(h, urllib.request.ProxyHandler)]
        self.assertEqual(proxies("https://gakusha.example.test")[0]["https"], "http://127.0.0.1:1")
        for url in ("https://localhost:8443", "http://127.0.0.1:8080"):
            self.assertEqual(proxies(url), [])

    def test_path_prefix_and_final_slash(self):
        os.environ["GAKUSHA_URL"] = f"{self.server.url}/gakusha/"
        self.publish()
        self.assertEqual(self.sent()[0][1], "/gakusha/projects/demo/context")

    def test_default_address(self):
        del os.environ["GAKUSHA_URL"]
        failure = gakusha_client.Unreachable("refused")
        # Nothing may be sent: a real Gakusha could be listening there.
        with mock.patch.object(gakusha_client.Client, "_send", side_effect=failure):
            output = self.publish()[1]
        self.assertIn("http://127.0.0.1:8080", output)

    def test_addresses_that_are_accepted(self):
        for url in ("http://127.0.0.1:8080", "http://localhost", "http://LOCALHOST:1/x/",
                    "https://gakusha.example.test/team"):
            with self.subTest(url):
                self.assertEqual(gakusha_client.check_url(url), url.rstrip("/"))

    def test_plain_http_to_another_host_is_refused(self):
        secret = "sup3r" + "hidden"
        urls = ("http://gakusha.example.test", "http://localhost.example.com",
                "http://127.0.0.1@example.com", "http://127.0.0.1.example.com",
                "http://localhost.", "http://[::1]:8080", "http://127.0.0.2",
                "http://example.com\\@127.0.0.1", f"https://someone:{secret}@example.test",
                "https://example.test/?a=1", "https://example.test/?", "https://example.test/#a",
                "ftp://127.0.0.1", "127.0.0.1:8080", "http://127.0.0.1:port", "https://",
                "http://127.0.0.1/a b", "https://a..example.test", "https://.example.test",
                f"https://{'a' * 64}.example.test")
        with mock.patch.object(gakusha_client.Client, "_send") as send:
            for url in urls:
                with self.subTest(url):
                    os.environ["GAKUSHA_URL"] = url
                    code, output = self.publish()
                    self.assertEqual(code, 2, output)
                    self.assertIn("GAKUSHA_URL", output)
                    self.assertNotIn(secret, output)
        send.assert_not_called()


class TokenTests(AnswerCase):
    def test_token_is_never_printed(self):
        os.environ["GAKUSHA_PUBLISH_TOKEN"] = f"  {PLAIN_TOKEN}\n"
        echo = refusal(422, "invalid", f"Bad {PLAIN_TOKEN}",
                       findings=[{"path": PLAIN_TOKEN, "code": "c", "message": PLAIN_TOKEN}])
        for answer in (echo, refusal(409, PLAIN_TOKEN), created(), (500, PLAIN_TOKEN.encode())):
            with self.subTest(answer[0]):
                self.server.answers["PUT"] = [answer]
                self.assertNotIn(PLAIN_TOKEN, self.publish()[1])
        self.assertEqual(self.sent()[0][2]["Authorization"], f"Bearer {PLAIN_TOKEN}")

    def test_token_is_not_given_to_git_as_an_argument(self):
        with mock.patch("subprocess.run", wraps=subprocess.run) as run:
            self.assertEqual(self.publish()[0], 0)
        self.assertNotIn(TOKEN, str([call.args for call in run.call_args_list]))

    def test_missing_or_unusable_token(self):
        for value in (None, "", "   ", "abc\ndef-secret", "abc def-secret", "clave-ñ-secret",
                      "abc\x7fsecret"):
            with self.subTest(value=value):
                os.environ.pop("GAKUSHA_PUBLISH_TOKEN", None)
                if value is not None:
                    os.environ["GAKUSHA_PUBLISH_TOKEN"] = value
                code, output = self.publish()
                self.assertEqual(code, 2, output)
                self.assertIn("GAKUSHA_PUBLISH_TOKEN", output)
                self.assertNotIn("secret", output)
        self.assertEqual(self.server.requests, [])


class DryRunTests(CommandCase):
    def test_dry_run_sends_nothing(self):
        second = self.commit({f"context/{ADR}": doc("adr")})
        self.push()
        code, output = self.publish("--dry-run")
        self.assertEqual(code, 0, output)
        for text in ("nothing was sent", "branch main", second[:7], f"  {ADR}", f"  {RF}",
                     "Authors: t"):
            self.assertIn(text, output)
        self.assertNotIn("example.test", output)
        self.assertEqual([r[0] for r in self.server.requests], ["GET"])
        self.assert_nothing_left()

    def test_interrupt_removes_the_temporary_copy(self):
        with mock.patch("publication.load_context", side_effect=KeyboardInterrupt):
            code, output = self.publish()
        self.assertEqual(code, 130, output)
        self.assertEqual(output.splitlines()[1:],
                         ["Interrupted. Running this command again is safe."])
        self.assertEqual(self.sent(), [])
        self.assert_nothing_left()

    def test_interrupt_during_the_publication(self):
        with mock.patch.object(gakusha_client.Client, "publish", side_effect=KeyboardInterrupt):
            code, output = self.publish()
        self.assertEqual(code, 130, output)
        self.assertIn("again is safe", output)

    def test_a_closed_output_after_publishing_is_not_a_failure(self):
        with mock.patch("publish_context.Console.say", side_effect=BrokenPipeError):
            code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertNotIn("Nothing was published", output)

    def test_a_failure_after_sending_does_not_deny_the_publication(self):
        with mock.patch.object(gakusha_client.Client, "publish", side_effect=OSError("odd")):
            code, output = self.publish()
        self.assertEqual(code, 1, output)
        self.assertNotIn("Nothing was published", output)
        self.assertIn("may have been published", output)

    def test_runs_as_a_script(self):
        command = [sys.executable, str(SCRIPTS / "publish_context.py"), str(self.root),
                   "--branch", "main", "--dry-run"]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, f"Checking commit {self.first[:7]} of `main`...\n")


class ContractTests(unittest.TestCase):
    def test_the_fake_server_notices_a_drift(self):
        commit = {"commit": "a" * 40, "author": "t", "date": "2026-12-28T10:00:00+01:00"}
        good = {"commit": "a" * 40, "branch": "main", "baseCommit": None, "acceptRewrite": False,
                "vocabulary": "x", "sharedVocabulary": {"kinds": [], "taskTypes": ["fix"]},
                "documents": [{"path": RF, "content": "x"}], "staleDocuments": [RF],
                "changes": {ADR: [commit]}}
        self.assertIsNone(drift(json.dumps(good).encode("utf-8")))
        for change in ({"extra": 1}, {"commit": "a" * 64}, {"branch": ""}, {"baseCommit": "a"},
                       {"acceptRewrite": 0}, {"vocabulary": None}, {"sharedVocabulary": {}},
                       {"documents": []}, {"staleDocuments": [ADR]},
                       {"changes": {ADR: [{**commit, "date": "2026-12-28T10:00:00"}]}},
                       {"changes": {ADR: [{**commit, "email": "x"}]}}):
            with self.subTest(change):
                self.assertIsNotNone(drift(json.dumps({**good, **change}).encode("utf-8")))


class DocumentationTests(unittest.TestCase):
    def test_no_guide_says_that_an_error_holds_back_only_some_documents(self):
        for path, said in (("SKILL.md", "one error stops the whole publication"),
                           ("references/metadata.md", "stops the whole publication"),
                           ("references/level-1-project.md", "stops the whole publication")):
            with self.subTest(path):
                text = (ROOT / "skills" / "alpha" / path).read_text(encoding="utf-8")
                self.assertIn(said, " ".join(text.split()))

    def test_the_token_prompt_is_pasted_alone(self):
        blocks = (ROOT / "README.md").read_text(encoding="utf-8").split("```")[1::2]
        prompts = [b for b in blocks if "Read-Host" in b or "read -rs" in b]
        self.assertEqual(len(prompts), 2)
        for block in prompts:
            self.assertEqual(len(block.strip().splitlines()), 2, block)  # The language and it.

    def test_readme_documents_the_command(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in ("publish_context.py", "GAKUSHA_PUBLISH_TOKEN", "GAKUSHA_URL", "--branch",
                     "--dry-run", "--accept-rewrite"):
            with self.subTest(text):
                self.assertIn(text, readme)

    def test_skills_leave_publishing_to_a_person(self):
        for path in ("skills/alpha/SKILL.md", "skills/delta/references/closing.md"):
            with self.subTest(path):
                text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
                self.assertIn("publish_context.py", text)
                self.assertIn("never run it yourself", text)


if __name__ == "__main__":
    unittest.main()
