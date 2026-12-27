"""Inject partial writes and interleavings into real directories, never the source tree."""

import contextlib
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from support import ROOT, Workspace, cli, init
from lib import transaction as tx
from lib.doclib import STATE, Problem


class Publication(Workspace):
    def setUp(self):
        super().setUp()
        self.plan = {
            path: tx.plan_file(self.target, path, path.encode()) for path in ("a", "nested/b", "nested/sub/c", STATE)
        }

    def test_fail_before_every_publication_then_retry(self):
        publish = tx.publish
        order = []

        def fault(out, created):
            order.append(out.path.relative_to(self.target).as_posix())
            if len(order) == position:
                raise OSError("injected failure")
            publish(out, created)

        for position in range(1, 9):
            order.clear()
            with patch.object(tx, "publish", fault):
                self.assertIn("injected failure", cli(init, *self.args, code=5))
            self.assertEqual(len(order), position)
            self.assertFalse(self.target.exists(), order)
        self.assertEqual(order[-1], STATE)
        cli(init, *self.args)
        self.assertTrue((self.target / STATE).is_file())

    def test_hardlink_publication_works_without_a_replacing_rename(self):
        with patch.object(tx, "EXCLUSIVE_RENAME", False), patch.object(tx.os, "link", wraps=os.link) as link:
            tx.apply(self.target, self.plan)
        self.assertEqual(link.call_count, 4)
        self.assertEqual(set(self.snapshot()), set(self.plan))
        for name in self.plan:
            self.assertEqual((self.target / name).read_bytes(), name.encode())

    def test_a_second_process_cannot_adopt_files_its_peer_may_roll_back(self):
        publish = tx.publish

        def interleave(out, created):
            publish(out, created)
            if len(created) == 1:
                second = subprocess.run(
                    [sys.executable, "-BEsS", "-X", "utf8", init.__file__, *map(str, self.args)],
                    capture_output=True,
                    encoding="utf8",
                    timeout=15,
                )
                self.assertEqual(second.returncode, 3, second.stdout + second.stderr)
                self.assertIn("busy", second.stderr)
                self.assertFalse((self.target / STATE).exists())
                if fail:
                    raise OSError("first writer interrupted")

        for fail in (True, False):
            with self.subTest(fail=fail), patch.object(tx, "publish", interleave):
                cli(init, *self.args, code=5 if fail else 0)
                if fail:
                    self.assertFalse(self.target.exists())
                else:
                    self.assertEqual(len(self.snapshot()), 8)
                    self.assertIn(STATE, self.snapshot())
        self.assertIn("UNCHANGED 8", cli(init, *self.args))

    def test_recover_after_a_child_exits_without_running_cleanup(self):
        # End only the dedicated child, after real publications but before the state marker.
        child = """
import os, runpy, sys
sys.path.insert(0, "scripts")
from lib import transaction
real = transaction.publish
def interrupt(out, created):
    real(out, created)
    if len(created) == 3:
        os._exit(86)
transaction.publish = interrupt
runpy.run_path("scripts/init-docs.py", run_name="__main__")
"""
        result = subprocess.run(
            [sys.executable, "-BEsS", "-X", "utf8", "-c", child, *map(str, self.args)],
            cwd=ROOT,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 86, result.stderr)
        partial = self.snapshot()
        self.assertEqual(len(partial), 3)
        self.assertNotIn(STATE, partial)
        self.assertIn("UNCHANGED 3", cli(init, *self.args, "--dry-run"))
        self.assertEqual(self.snapshot(), partial)
        cli(init, *self.args)
        final = self.snapshot()
        self.assertTrue(all(final[key] == value for key, value in partial.items()))
        self.assertEqual(len(final), 8)
        self.assertIn("UNCHANGED 8", cli(init, *self.args, "--dry-run"))

    def test_error_after_stage_does_not_leave_temp_files(self):
        publish_op = "rename" if os.name == "nt" else "link"
        self.write(self.target / "unrelated.txt", b"user")
        before = self.snapshot()
        with patch.object(tx.os, publish_op, side_effect=PermissionError("injected")):
            with self.assertRaises(PermissionError):
                tx.apply(self.target, self.plan)
        self.assertEqual(self.snapshot(), before)

    def test_later_competing_writer_wins_without_being_overwritten(self):
        publish_op = "rename" if os.name == "nt" else "link"
        commit = getattr(tx.os, publish_op)

        def race(stage, destination):
            if destination.name == "c":
                destination.write_bytes(b"concurrent")
            commit(stage, destination)

        with patch.object(tx.os, publish_op, race), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(Problem) as raised:
                tx.apply(self.target, self.plan)
        self.assertEqual(raised.exception.code, 3)
        self.assertEqual(set(self.snapshot()), {"nested/sub/c"})
        self.assertEqual((self.target / "nested/sub/c").read_bytes(), b"concurrent")

    def test_rollback_never_deletes_new_neighbors_edits_or_replacements(self):
        publish = tx.publish

        def race(out, created):
            if out.path.name == "c":
                self.write(self.target / "a", b"changed in place")
                other = self.write(self.root / "other", b"nested/b")
                os.replace(other, self.target / "nested/b")
                self.write(self.target / "nested/sub/note.md", "from user")
                raise KeyboardInterrupt
            publish(out, created)

        errors = io.StringIO()
        with patch.object(tx, "publish", race), contextlib.redirect_stderr(errors):
            with self.assertRaises(KeyboardInterrupt):
                tx.apply(self.target, self.plan)
        self.assertIn("RETAINED", errors.getvalue())
        self.assertEqual(
            {name: x[0] for name, x in self.snapshot().items()},
            {"a": b"changed in place", "nested/b": b"nested/b", "nested/sub/note.md": b"from user"},
        )

    def test_marker_is_withheld_if_a_managed_file_changes_after_plan(self):
        self.write(self.target / "a", b"a")
        self.plan["a"] = tx.plan_file(self.target, "a", b"a")
        self.write(self.target / "a", b"mine")
        with self.assertRaises(Problem) as caught:
            tx.apply(self.target, self.plan)
        self.assertEqual(caught.exception.code, 3)
        self.assertEqual(set(self.snapshot()), {"a"})
        self.assertFalse((self.target / STATE).exists())

    def test_retain_original_directories_and_unmanaged_files(self):
        (self.target / "nested").mkdir(parents=True)
        self.write(self.target / "nested/sub", "blocking file")
        self.write(self.target / "untouched", "user")
        before = self.snapshot()
        with self.assertRaises(OSError):
            tx.apply(self.target, self.plan)
        self.assertEqual(self.snapshot(), before)

    def test_root_ancestors_children_and_existing_nondirectories_rejected(self):
        block = self.write("not-a-dir", b"x")
        for path in (
            ROOT,
            ROOT.parent,
            ROOT / "child",
            Path(self.root.anchor),
            block,
            block / "grandchild",
            self.root / "missing" / "grandchild",
            self.root / ".git",
        ):
            with self.subTest(path=path), self.assertRaises(Problem):
                tx.target_path(str(path), ROOT)
        self.assertEqual(tx.target_path(str(self.target), ROOT), self.target)

    def test_linked_parent_cannot_redirect_initialization(self):
        real = self.root / "real"
        real.mkdir()
        alias = self.root / "linked"
        try:
            alias.symlink_to(real, target_is_directory=True)
        except OSError:
            if os.name != "nt" or not shutil.which("pwsh"):
                self.skipTest("No local link or junction support")
            subprocess.run(
                [
                    "pwsh",
                    "-NoProfile",
                    "-Command",
                    "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:ALIAS "
                    "-Target $env:REAL | Out-Null",
                ],
                env=dict(os.environ, REAL=str(real), ALIAS=str(alias)),
                check=True,
                timeout=15,
            )
        try:
            for value in (alias / "demo", alias / ".." / "demo", self.root / "missing" / ".." / "linked" / "demo"):
                cli(init, *self.args, "--target", value, code=2)
            self.assertEqual(list(real.iterdir()), [])
        finally:
            if os.name == "nt":
                alias.rmdir()
            else:
                alias.unlink()
