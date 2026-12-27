"""Exercise the packaged skill without importing sources from the template tree."""

import io
import json
import subprocess
import sys
from zipfile import ZipFile

from support import Workspace, cli, package
from lib.doclib import STATE


class Skill(Workspace):
    def test_archive_is_stable_whitelisted_and_runnable(self):
        files = package.bundle()
        data = package.archive(files)
        self.assertEqual(package.archive(package.bundle()), data)
        self.assertTrue({"SKILL.md", "LICENSE", "agents/openai.yaml", "scripts/init-docs.py"} <= files.keys())
        for name in files:
            self.assertFalse(name.startswith((".git/", "examples/", "scripts/test", ".codex/")), name)
        for name in (
            "README.md",
            "AGENTS.md",
            STATE,
            "scripts/package-skill.py",
            ".github/workflows/docs-template-checks.yml",
            "TEMPLATE_REPOSITORY_MAINTENANCE.md",
        ):
            self.assertNotIn(name, files)
        self.assertIn(b"name: docs-template", files["SKILL.md"])
        self.assertIn(b"allow_implicit_invocation: true", files["agents/openai.yaml"])
        self.assertIn(b"$docs-template", files["agents/openai.yaml"])
        with ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(archive.namelist(), ["docs-template/" + name for name in files])
            self.assertIsNone(archive.testzip())
            archive.extractall(self.root)
        skill = self.root / "docs-template"

        def execute(script, *args):
            result = subprocess.run(
                [sys.executable, "-BEsS", "-X", "utf8", str(skill / "scripts" / script), *map(str, args)],
                cwd=self.root,
                capture_output=True,
                encoding="utf8",
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout

        raw = execute("init-docs.py", "--list-values", "--profile", "personal", "--include-pack", "tooling")
        answers = self.write(
            "values.txt", "\n".join(row + "sample" for row in raw.splitlines() if row and not row.startswith("#"))
        )
        original = self.write(self.target / "README.md", b"my project\n")
        options = [*self.args, "--include-pack", "tooling", "--values-file", answers, "--require-complete", "--json"]
        preview = json.loads(execute("init-docs.py", *options, "--dry-run"))
        self.assertEqual(preview["actions"]["README.md"], "PRESERVE")
        self.assertEqual(set(self.snapshot()), {"README.md"})
        self.assertEqual(preview["actions"], json.loads(execute("init-docs.py", *options))["actions"])
        self.assertEqual(original.read_bytes(), b"my project\n")
        self.assertFalse((self.target / "LICENSE").exists())
        execute("check-doc-links.py", self.target)
        execute("check-placeholders.py", self.target)
        self.assertEqual(set(files), {p.relative_to(skill).as_posix() for p in skill.rglob("*") if p.is_file()})

    def test_install_check_and_zip_do_not_overwrite(self):
        parent = self.root / "skills"
        parent.mkdir()
        opts = ["--skills-dir", parent]
        cli(package, "--check", *opts, code=3)
        target = parent / "docs-template"
        self.assertFalse(target.exists())
        cli(package, "--install", *opts)
        cli(package, "--check", *opts)
        original = (target / "SKILL.md").stat().st_mtime_ns
        cli(package, "--install", *opts)
        self.assertEqual(original, (target / "SKILL.md").stat().st_mtime_ns)
        file = self.write(target / "scripts/init-docs.py", b"local customization")
        cli(package, "--check", *opts, code=3)
        cli(package, "--install", *opts, code=3)
        self.assertEqual(file.read_bytes(), b"local customization")
        path = self.root / "package.zip"
        cli(package, "--zip", path)
        self.assertEqual(path.read_bytes(), package.archive(package.bundle()))
        self.write(path, b"unrelated")
        cli(package, "--zip", path, code=3)
        self.assertEqual(path.read_bytes(), b"unrelated")
