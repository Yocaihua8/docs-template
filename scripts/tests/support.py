"""Load the same CLI modules shipped to users and isolate all generated data."""

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


init = load("init-docs")
links = load("check-doc-links")
placeholders = load("check-placeholders")
consistency = load("check-docs-consistency")
package = load("package-skill")


def cli(module, *args, code=0):
    output = io.StringIO()
    with patch.object(sys, "argv", [module.__file__, *map(str, args)]), contextlib.redirect_stdout(
        output
    ), contextlib.redirect_stderr(output):
        try:
            actual = init.run(module.main, io_code=5 if module in (init, package) else 2)
        except SystemExit as error:
            actual = error.code
    if actual != code:
        raise AssertionError(f"{args}: expected {code}, got {actual}\n{output.getvalue()}")
    return output.getvalue()


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="docs-probe-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.target = self.root / "本地 [docs] (1)"
        self.args = (
            "--profile",
            "personal",
            "--project-name",
            "试验 & Demo",
            "--owner",
            "甲",
            "--target",
            self.target,
            "--date",
            "2024-02-29",
        )

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def snapshot(self):
        return {
            p.relative_to(self.target).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in self.target.rglob("*")
            if p.is_file()
        }
