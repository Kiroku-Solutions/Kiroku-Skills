import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import BODIES, DEFAULT_VOCAB, PERSON, codes, doc, git

from context_model import load_context
from context_rules import git_environment
import publication
from publication import PublicationError, build, checkout, commits_by_path

RF = "functional-requirement/RF-001.md"
ADR = "adr/ADR-001.md"
RF_PATH = f"context/{RF}"
ANA = "--author=Ana Pérez <ana@example.test>"
BOM = b"\xef\xbb\xbf"


def citing(commit, path="src/code.py"):
    return f"{PERSON}\n  - path: {path}\n    commit: {commit}"


class PublicationCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()
        self.root = self.tmp / "repo"
        self.scratch = self.tmp / "scratch"
        self.root.mkdir()
        self.scratch.mkdir()
        # The temporary copy lands here, so a leftover can be seen.
        patch = mock.patch.object(tempfile, "tempdir", str(self.scratch))
        patch.start()
        self.addCleanup(patch.stop)
        git(self.root, "init", "-q", "-b", "main")
        # The setting of the machines that publish; nothing may depend on the global one.
        git(self.root, "config", "core.autocrlf", "true")

    def read(self, rel):
        return (self.root / rel).read_bytes()

    def write(self, files):
        for rel, content in files.items():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            data = content if isinstance(content, bytes) else content.encode("utf-8")
            target.write_bytes(data)

    def commit(self, files=None, *args):
        self.write(files or {})
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "change", *args)
        return git(self.root, "rev-parse", "HEAD")

    def context(self, docs=None, folder="", *args):
        docs = docs or {RF: doc()}
        files = {f"{folder}context/{rel}": text for rel, text in docs.items()}
        files[f"{folder}context/vocabulary.yaml"] = DEFAULT_VOCAB
        return self.commit(files, *args)

    def build(self, commit, base=None, root=None):
        return build(root or self.root, commit, "main", base, False)

    def blob(self, commit, path):
        command = ["git", "-C", str(self.root), "cat-file", "blob", f"{commit}:{path}"]
        return subprocess.run(command, check=True, capture_output=True).stdout

    def commit_entry(self, path, target, mode="100644"):
        """Commit a path that this file system may be unable to hold."""
        name = path if isinstance(path, bytes) else path.encode("utf-8")
        subprocess.run(["git", "-C", str(self.root), "update-index", "-z", "--index-info"],
                       input=f"{mode} {target}\t".encode("ascii") + name + b"\0", check=True,
                       capture_output=True, env=git_environment())
        git(self.root, "commit", "-q", "-m", "entry")
        return git(self.root, "rev-parse", "HEAD")

    def assert_nothing_left(self):
        listed = git(self.root, "worktree", "list", "--porcelain")
        self.assertEqual(listed.count("worktree "), 1, listed)
        self.assertEqual(list(self.scratch.iterdir()), [])


class PayloadTests(PublicationCase):
    def test_payload_has_the_contract_fields(self):
        commit = self.context()
        payload = build(self.root, commit[:8], "develop", None, True)
        self.assertEqual(set(payload), {"commit", "branch", "baseCommit", "acceptRewrite",
                                        "vocabulary", "sharedVocabulary", "documents",
                                        "staleDocuments", "changes"})
        self.assertEqual((payload["commit"], payload["branch"], payload["baseCommit"]),
                         (commit, "develop", None))
        self.assertIs(payload["acceptRewrite"], True)
        self.assertEqual(payload["vocabulary"], DEFAULT_VOCAB)
        self.assertEqual(payload["documents"], [{"path": RF, "content": doc()}])
        shared = payload["sharedVocabulary"]
        self.assertEqual(set(shared), {"kinds", "taskTypes"})
        self.assertIn("implement", shared["taskTypes"])
        self.assertTrue(all(set(k) == {"name", "code", "description"} for k in shared["kinds"]))
        self.assertIn("ADR", [k["code"] for k in shared["kinds"]])

    def test_content_is_identical_to_git(self):
        crlf = doc().replace("\n", "\r\n").encode("utf-8")
        bom = BOM + doc("adr").encode("utf-8")
        commit = self.context({RF: crlf, ADR: bom})
        documents = {d["path"]: d["content"].encode("utf-8")
                     for d in self.build(commit)["documents"]}
        self.assertEqual(documents, {RF: self.blob(commit, RF_PATH),
                                     ADR: self.blob(commit, f"context/{ADR}")})
        self.assertEqual(documents, {RF: crlf, ADR: bom})

    def test_working_files_are_left_out(self):
        commit = self.context({RF: doc(), "plan.md": "# Plan\n", "fronts.md": "# Fronts\n",
                               "index.md": "# Index\n", "superpowers/design.md": "# Design\n"})
        payload = self.build(commit)
        self.assertEqual([d["path"] for d in payload["documents"]], [RF])
        self.assertEqual(list(payload["changes"]), [RF])

    def test_uncommitted_changes_are_not_published(self):
        commit = self.context()
        self.write({RF_PATH: doc(title="Sin confirmar"), f"context/{ADR}": doc("adr"),
                    "context/vocabulary.yaml": "project: other\n"})
        payload = self.build(commit)
        self.assertEqual(payload["documents"], [{"path": RF, "content": doc()}])
        self.assertEqual(payload["vocabulary"], DEFAULT_VOCAB)

    def test_project_in_a_subfolder(self):
        self.commit({"src/code.py": "outside\n"})
        code = self.commit({"apps/web/src/code.py": "inside\n"})
        commit = self.context({RF: doc(sources=citing(code))}, "apps/web/")
        payload = self.build(commit, root=self.root / "apps" / "web")
        self.assertEqual([d["path"] for d in payload["documents"]], [RF])
        self.assertEqual(payload["staleDocuments"], [])
        self.assertEqual([c["commit"] for c in payload["changes"][RF]], [commit])

    def test_sparse_checkout_does_not_hide_documents(self):
        commit = self.context({RF: doc(), ADR: doc("adr")})
        git(self.root, "sparse-checkout", "set", "--no-cone", "/*", f"!/context/{ADR}")
        self.assertFalse((self.root / "context" / ADR).exists())
        payload = self.build(commit)
        self.assertEqual([d["path"] for d in payload["documents"]], [ADR, RF])
        self.assertEqual(git(self.root, "config", "core.sparseCheckout"), "true")

    def test_replaced_objects_are_not_published(self):
        commit = self.context()
        (self.tmp / "other.md").write_bytes(doc(title="Otro").encode("utf-8"))
        other = git(self.root, "hash-object", "-w", str(self.tmp / "other.md"))
        git(self.root, "replace", git(self.root, "rev-parse", f"{commit}:{RF_PATH}"), other)
        self.assertEqual(self.build(commit)["documents"], [{"path": RF, "content": doc()}])

    def test_accents_and_spaces_in_paths(self):
        rel = "functional-requirement/RF-001 recuperación de año.md"
        commit = self.context({rel: doc()}, "mi app ñ/")
        payload = self.build(commit, root=self.root / "mi app ñ")
        self.assertEqual(payload["documents"], [{"path": rel, "content": doc()}])
        self.assertEqual(list(payload["changes"]), [rel])


class CheckTests(PublicationCase):
    def fails(self, commit):
        with self.assertRaises(PublicationError) as raised:
            self.build(commit)
        self.assert_nothing_left()
        return raised.exception

    def test_checker_error_stops_everything(self):
        commit = self.context({RF: doc(), ADR: doc("adr", drop=("title",))})
        error = self.fails(commit)
        self.assertEqual(codes(error.findings, "error"), ["metadata.missing"])
        self.assertTrue(str(error))

    def test_source_outside_git_stops_everything(self):
        self.write({"notes.md": "not committed\n"})
        source = f"{PERSON}\n  - path: notes.md\n    date: 2026-12-28"
        git(self.root, "config", "core.excludesfile", str(self.tmp / "ignored"))
        (self.tmp / "ignored").write_text("notes.md\n", encoding="utf-8")
        error = self.fails(self.context({RF: doc(sources=source)}))
        self.assertEqual(codes(error.findings, "error"), ["source.not-found"])

    def test_open_questions_do_not_stop_it(self):
        body = BODIES["functional-requirement"] + "\n## Preguntas abiertas\n\n- ¿Cuándo?\n"
        commit = self.context({RF: doc(body=body)})
        self.assertEqual(len(self.build(commit)["documents"]), 1)

    def test_stale_documents_are_listed(self):
        code = self.commit({"src/code.py": "one\n"})
        self.commit({"src/code.py": "two\n"})
        commit = self.context({RF: doc(sources=citing(code)), ADR: doc("adr")})
        self.assertEqual(self.build(commit)["staleDocuments"], [RF])

    def test_unchanged_crlf_source_is_not_stale(self):
        code = self.commit({"src/code.py": b"one\r\ntwo\r\n", "src/lf.py": "one\ntwo\n"})
        sources = citing(code) + citing(code, "src/lf.py").removeprefix(PERSON)
        commit = self.context({RF: doc(sources=sources)})
        self.assertEqual(self.build(commit)["staleDocuments"], [])

    def test_commit_without_context(self):
        error = self.fails(self.commit({"src/code.py": "x\n"}))
        self.assertIn("context/", str(error))
        self.assertEqual(error.findings, [])

    def test_context_without_documents(self):
        error = self.fails(self.commit({"context/vocabulary.yaml": DEFAULT_VOCAB}))
        self.assertIn("no documents", str(error))

    def test_git_failure_is_reported_without_traceback(self):
        self.context()
        error = self.fails("0" * 40)
        self.assertIn("fatal", str(error))


    def test_one_error_is_singular(self):
        error = self.fails(self.context({RF: doc(drop=("title",))}))
        self.assertIn("has 1 error.", str(error))

    def link(self, path):
        """Commit a symbolic link without needing the file system to support them."""
        (self.tmp / "target").write_text("elsewhere.md", encoding="utf-8")
        blob = git(self.root, "hash-object", "-w", str(self.tmp / "target"))
        git(self.root, "update-index", "--add", "--cacheinfo", f"120000,{blob},{path}")
        git(self.root, "commit", "-q", "-m", "link")
        return git(self.root, "rev-parse", "HEAD")

    def test_symbolic_links_are_rejected(self):
        for path in (f"context/{ADR}", "context/vocabulary.yaml", "context/linked",
                     "context/notes.txt"):
            with self.subTest(path):
                self.context()
                git(self.root, "rm", "-q", "--cached", "--ignore-unmatch", path)
                (self.root / path).unlink(missing_ok=True)
                error = self.fails(self.link(path))
                self.assertIn(f"{path} is a symbolic link", str(error))

    def test_context_that_is_a_link_is_named(self):
        self.context()
        git(self.root, "rm", "-q", "-r", "--cached", "context")
        self.assertIn("context is a symbolic link", str(self.fails(self.link("context"))))

    def test_submodules_in_the_context_are_rejected(self):
        for path in ("context/shared", "context"):
            with self.subTest(path):
                commit = self.context()
                if path == "context":
                    git(self.root, "rm", "-q", "-r", "--cached", path)
                git(self.root, "update-index", "--add", "--cacheinfo", f"160000,{commit},{path}")
                git(self.root, "commit", "-q", "-m", "submodule")
                error = self.fails(git(self.root, "rev-parse", "HEAD"))
                self.assertIn(f"{path} is a Git submodule", str(error))

    def test_project_folder_missing_from_the_commit(self):
        old = self.context()
        self.context(folder="apps/web/")
        with self.assertRaises(PublicationError) as raised:
            self.build(old, root=self.root / "apps" / "web")
        self.assertIn("has no context/ folder", str(raised.exception))
        self.assert_nothing_left()

    def test_paths_that_differ_only_in_case_are_rejected(self):
        first = self.context({ADR: doc("adr")})
        blob = git(self.root, "rev-parse", f"{first}:context/{ADR}")
        error = self.fails(self.commit_entry("context/adr/adr-001.md", blob))
        self.assertIn(f"context/{ADR}", str(error))
        self.assertIn("context/adr/adr-001.md", str(error))
        self.assertIn("only in case", str(error))

    def test_a_vocabulary_repeated_in_another_case_is_rejected(self):
        first = self.context()
        blob = git(self.root, "rev-parse", f"{first}:context/vocabulary.yaml")
        error = self.fails(self.commit_entry("context/Vocabulary.yaml", blob))
        self.assertIn("context/Vocabulary.yaml", str(error))

    def test_a_document_that_the_copy_does_not_hold_is_named(self):
        commit = self.context({RF: doc(), ADR: doc("adr")})
        def without_adr(folder):
            context = load_context(folder)
            context.documents = [d for d in context.documents if d.rel != ADR]
            return context
        with mock.patch("publication.load_context", without_adr):
            error = self.fails(commit)
        self.assertIn(f"context/{ADR}", str(error))
        self.assertNotIn(RF, str(error))

    def test_document_name_that_is_not_utf8(self):
        first = self.context()
        blob = git(self.root, "rev-parse", f"{first}:{RF_PATH}")
        error = self.fails(self.commit_entry(b"context/adr/a\xf1o.md", blob))
        self.assertIn("context/adr/a?o.md", str(error))
        self.assertIn("UTF-8", str(error))

    def test_text_that_only_a_filter_makes_readable(self):
        self.context()
        # Like a filter that decrypts: the file is text once checked out, and not in Git.
        git(self.root, "config", "filter.odd.smudge", "LC_ALL=C tr -d '\\377'")
        for path in (RF_PATH, "context/vocabulary.yaml"):
            with self.subTest(path):
                self.write({RF_PATH: doc(), "context/vocabulary.yaml": DEFAULT_VOCAB,
                            ".gitattributes": f"{path} filter=odd\n"})
                error = self.fails(self.commit({path: self.read(path) + b"\xff"}))
                self.assertIn(f"{path} is not UTF-8 text in commit", str(error))

    def test_source_inside_a_submodule(self):
        first = self.context()
        self.commit_entry("libs/shared", first, "160000")
        self.write({"libs/shared/code.py": "x\n"})
        source = f"{PERSON}\n  - path: libs/shared/code.py\n    date: 2026-12-28"
        gone = f"{PERSON}\n  - path: libs/other.py\n    date: 2026-12-28"
        self.write({RF_PATH: doc(sources=source), f"context/{ADR}": doc("adr", sources=gone)})
        git(self.root, "add", "context")
        git(self.root, "commit", "-q", "-m", "cite")
        error = self.fails(git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(codes(error.findings, "error"), ["source.not-found"] * 2)
        said = {f.path: f.message for f in error.findings if f.level == "error"}
        self.assertIn("submodule `libs/shared`", said[RF])
        self.assertEqual(said[ADR], "`libs/other.py` does not exist.")

    def test_unreadable_copy_is_reported_without_traceback(self):
        commit = self.context()
        failure = OSError(36, "File name too long", "somewhere")
        with mock.patch("publication.load_context", side_effect=failure):
            error = self.fails(commit)
        self.assertIn("File name too long", str(error))


class HistoryTests(PublicationCase):
    def test_commits_since_the_base_with_their_authors(self):
        base = self.context({RF: doc(), ADR: doc("adr")})
        first = self.commit({RF_PATH: doc(title="Uno"), "src/code.py": "x\n"}, ANA)
        (self.root / "context" / ADR).unlink()
        second = self.commit({RF_PATH: doc(title="Dos"), "context/vocabulary.yaml": "x: 1\n"})
        changes = commits_by_path(self.root, base, second)
        self.assertEqual(set(changes), {RF, ADR})
        self.assertEqual([(c["commit"], c["author"]) for c in changes[RF]],
                         [(second, "t"), (first, "Ana Pérez")])
        self.assertEqual([c["commit"] for c in changes[ADR]], [second])
        self.assertEqual(set(changes[ADR][0]), {"commit", "author", "date"})
        self.assertRegex(changes[ADR][0]["date"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        self.assertNotIn("example.test", str(changes))
        self.assertEqual(commits_by_path(self.root, second, second), {})

    def test_first_publication_has_the_whole_history(self):
        first = self.context()
        second = self.commit({RF_PATH: doc(title="Uno")})
        git(self.root, "config", "log.showroot", "false")
        for base in (None, "0" * 40):  # A base this repository lacks: nothing to start from.
            with self.subTest(base):
                changes = commits_by_path(self.root, base, second)
                self.assertEqual([c["commit"] for c in changes[RF]], [second, first])
        self.assertEqual(self.build(second, "0" * 40)["baseCommit"], "0" * 40)

    def test_addresses_are_removed_from_the_authors(self):
        for author, expected in (("Ana Pérez", "Ana Pérez"),
                                 ("ana@example.test", "unknown"),
                                 ("Ana  Pérez ana@example.test", "Ana Pérez"),
                                 ("Ana <ana at@example.test> Pérez", "Ana Pérez"),
                                 ("Ana<ana@example.test>Pérez", "Ana Pérez"),
                                 ("Ana <ana@example.test", "Ana"),
                                 ("Ana <x> (ana@example.test)", "Ana <x>"),
                                 ("Ana\u00a0ana@example.test", "Ana"), ("@", "unknown"),
                                 (" ", "unknown")):
            with self.subTest(author):
                self.assertEqual(publication.without_addresses(author), expected)

    def test_a_name_that_is_an_address_is_not_published(self):
        base = self.context()
        named = "GIT_AUTHOR_NAME"
        with mock.patch.dict(os.environ, {named: "ana@example.test"}):
            first = self.commit({RF_PATH: doc(title="Uno")})
        with mock.patch.dict(os.environ, {named: "Ana ana@example.test"}):
            second = self.commit({RF_PATH: doc(title="Dos")})
        changes = commits_by_path(self.root, base, second)[RF]
        self.assertEqual([(c["commit"], c["author"]) for c in changes],
                         [(second, "Ana"), (first, "unknown")])

    def test_a_branch_whose_changes_were_discarded_keeps_its_authors(self):
        base = self.context()
        git(self.root, "checkout", "-q", "-b", "side")
        side = self.commit({RF_PATH: doc(title="Lado")}, ANA)
        git(self.root, "checkout", "-q", "main")
        main = self.commit({RF_PATH: doc(title="Principal")})
        git(self.root, "merge", "-q", "-s", "ours", "-m", "merge", "side")
        changes = commits_by_path(self.root, base, git(self.root, "rev-parse", "HEAD"))[RF]
        self.assertEqual({(c["commit"], c["author"]) for c in changes},
                         {(side, "Ana Pérez"), (main, "t")})

    def test_rename_counts_for_both_paths(self):
        base = self.context()
        renamed = "functional-requirement/RF-002.md"
        git(self.root, "mv", RF_PATH, f"context/{renamed}")
        commit = self.commit()
        self.assertEqual(set(commits_by_path(self.root, base, commit)), {RF, renamed})

    def test_relative_diffs_do_not_change_the_paths(self):
        commit = self.context(folder="apps/web/")
        git(self.root, "config", "diff.relative", "true")
        self.assertEqual(list(commits_by_path(self.root / "apps" / "web", None, commit)), [RF])

    def test_merge_resolution_is_attributed(self):
        base = self.context()
        git(self.root, "checkout", "-q", "-b", "side")
        side = self.commit({RF_PATH: doc(title="Lado")})
        git(self.root, "checkout", "-q", "main")
        main = self.commit({RF_PATH: doc(title="Principal")})
        with self.assertRaises(subprocess.CalledProcessError):
            git(self.root, "merge", "side")
        merge = self.commit({RF_PATH: doc(title="Resuelto")}, ANA)
        changes = commits_by_path(self.root, base, merge)[RF]
        self.assertEqual({c["commit"] for c in changes}, {side, main, merge})
        self.assertEqual((changes[0]["commit"], changes[0]["author"]), (merge, "Ana Pérez"))


class CheckoutTests(PublicationCase):
    def test_temporary_copy_is_always_removed(self):
        commit = self.context()
        with checkout(self.root, commit) as copy:
            self.assertTrue((copy / RF_PATH).is_file())
        self.assert_nothing_left()
        for interruption in (RuntimeError, KeyboardInterrupt):
            with self.subTest(interruption.__name__):
                with self.assertRaises(interruption):
                    with checkout(self.root, commit):
                        raise interruption
                self.assert_nothing_left()

    def test_the_copy_has_short_names(self):
        with checkout(self.root, self.context()) as copy:
            self.assertEqual(copy.name, "c")
            self.assertTrue(copy.parent.name.startswith("ap-"))

    def test_copy_without_its_git_file_is_still_forgotten(self):
        with checkout(self.root, self.context()) as copy:
            (copy / ".git").unlink()
        self.assert_nothing_left()

    def test_folder_that_stays_is_reported_without_hiding_the_error(self):
        commit = self.context()
        errors = io.StringIO()
        with mock.patch("shutil.rmtree"), mock.patch("time.sleep") as sleep:
            with contextlib.redirect_stderr(errors), self.assertRaises(KeyError):
                with checkout(self.root, commit) as copy:
                    raise KeyError("original")
        self.assertLess(sum(call.args[0] for call in sleep.call_args_list), 2)
        self.assertEqual(len(errors.getvalue().splitlines()), 1)
        self.assertIn(str(copy.parent), errors.getvalue())
        shutil.rmtree(copy.parent)

    def test_failed_checkout_leaves_nothing(self):
        commit = self.commit({".gitattributes": "*.bin filter=broken\n", "a.bin": "x\n"})
        git(self.root, "config", "filter.broken.smudge", "false")
        git(self.root, "config", "filter.broken.required", "true")
        with self.assertRaises(PublicationError):
            with checkout(self.root, commit):
                self.fail("the checkout should not have worked")
        self.assert_nothing_left()

    def test_other_worktrees_stay_registered(self):
        commit = self.context()
        mine = self.tmp / "mine"
        git(self.root, "worktree", "add", "-q", "--detach", str(mine))
        mine.rename(self.tmp / "unplugged")  # A general prune would forget it.
        with checkout(self.root, commit):
            pass
        self.assertEqual(git(self.root, "worktree", "list", "--porcelain").count("worktree "), 2)

    def test_removal_without_git_does_not_hide_the_error(self):
        commit = self.context()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(KeyError):
            with checkout(self.root, commit):
                gone = mock.patch("subprocess.run", side_effect=FileNotFoundError)
                gone.start()
                self.addCleanup(gone.stop)
                raise KeyError("original")
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_hooks_set_in_the_configuration_do_not_run(self):
        # Git versions without these hooks ignore the settings, so there it proves nothing.
        commit = self.context()
        marker = self.tmp / "hook-ran"
        git(self.root, "config", "hook.mark.command", f"echo ran > '{marker.as_posix()}'")
        git(self.root, "config", "hook.mark.event", "post-checkout")
        with checkout(self.root, commit):
            pass
        self.assertFalse(marker.exists())

    def test_hooks_do_not_run(self):
        commit = self.context()
        marker = self.tmp / "hook-ran"
        hook = self.root / ".git" / "hooks" / "post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\necho ran > '{marker.as_posix()}'\n", encoding="utf-8",
                        newline="\n")
        hook.chmod(0o755)
        git(self.root, "config", "core.hooksPath", hook.parent.as_posix())
        with checkout(self.root, commit):
            pass
        self.assertFalse(marker.exists())


class HookEnvironmentTests(PublicationCase):
    """Git gives its hooks variables that point every command at the user's checkout."""

    def setUp(self):
        super().setUp()
        self.published = self.context()
        self.write({"staged.txt": "new\n"})
        git(self.root, "add", "staged.txt")
        self.write({RF_PATH: doc(title="Sin confirmar")})
        self.before = self.state()

    def state(self):
        return (git(self.root, "status", "--porcelain"), (self.root / "staged.txt").read_bytes(),
                (self.root / RF_PATH).read_bytes())

    def variables(self, **paths):
        values = {name: str(path) for name, path in paths.items()}
        # A destructive command obeys them: they must never leave the temporary folder.
        for value in values.values():
            self.assertTrue(Path(value).is_relative_to(self.tmp), value)
        return values

    def assert_untouched_and_published(self, variables):
        payload = error = None
        with mock.patch.dict(os.environ, variables):
            try:
                payload = self.build(self.published)
            except PublicationError as raised:
                error = raised
        self.assertEqual(self.state(), self.before)
        self.assertIsNone(error)
        self.assertEqual(payload["documents"], [{"path": RF, "content": doc()}])

    def test_git_dir_and_work_tree(self):
        self.assert_untouched_and_published(
            self.variables(GIT_DIR=self.root / ".git", GIT_WORK_TREE=self.root))

    def test_git_dir_alone(self):
        self.assert_untouched_and_published(self.variables(GIT_DIR=self.root / ".git"))

    def test_git_index_file(self):
        self.assert_untouched_and_published(
            self.variables(GIT_INDEX_FILE=self.root / ".git" / "index"))

    def test_no_reset_outside_the_copy(self):
        hostile = {**os.environ, **self.variables(GIT_DIR=self.root / ".git",
                                                   GIT_WORK_TREE=self.root)}
        with mock.patch("publication.git_environment", return_value=hostile):
            with self.assertRaises(PublicationError) as raised:
                self.build(self.published)
        self.assertEqual(self.state(), self.before)
        self.assertIn("temporary copy", str(raised.exception))

    def test_the_test_helper_ignores_them_too(self):
        other = self.tmp / "other"
        other.mkdir()
        git(other, "init", "-q")
        with mock.patch.dict(os.environ, self.variables(GIT_DIR=other / ".git")):
            self.assertEqual(git(self.root, "rev-parse", "--git-dir"), ".git")


if __name__ == "__main__":
    unittest.main()
