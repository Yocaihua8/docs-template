"""Execute the exact local gates embedded in a newly generated CI workflow."""

import shutil
import subprocess
import textwrap
import unittest

from support import ROOT, Workspace, cli, init, links
from lib.doclib import STATE


class SourceLinks(Workspace):
    def test_source_view_uses_project_destinations_only_for_templates(self):
        mapping, checker = links.template_view(ROOT)
        src = ROOT / "scaffold/templates/consumer-docs-README.md"
        self.assertEqual(mapping[src], ROOT / "docs/README.md")
        self.assertIsNone(checker.validate(mapping[src], "features/README.md", False))
        self.assertIsNone(checker.validate(mapping[src], "#5-已启用文档", False))
        self.assertEqual(checker.validate(mapping[src], "../SKILL.md", False), "missing-target")
        self.assertEqual(links.template_view(self.root), ({}, None))


@unittest.skipUnless(shutil.which("pwsh"), "PowerShell 7 required to execute workflow")
class ConsumerWorkflow(Workspace):
    def gate(self, script, expected):
        result = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-Command", script],
            cwd=self.target,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout

    def test_activation_only_changes_unresolved_placeholder_severity(self):
        opts = [*self.args, "--include-pack", "github-ci"]
        blank = cli(init, *opts, "--list-values")
        fields = [line for line in blank.splitlines() if line and not line.startswith("#")]
        answers = self.write(
            "answers", "\n".join(line + ("@sample" if line == "GITHUB_OWNER=" else "filled") for line in fields)
        )
        cli(init, *opts, "--require-complete", "--values-file", answers)
        workflow = (self.target / ".github/workflows/docs-checks.yml").read_text(encoding="utf8")
        command = textwrap.dedent(workflow.split("run: |\n", 1)[1])
        self.assertIn("check-placeholders.ps1", command)
        check_links = next(line.split("run: ", 1)[1] for line in workflow.splitlines() if "check-doc-links.ps1" in line)
        self.gate(check_links, 0)
        self.write(self.target / "broken.md", "[local](missing.md)")
        self.gate(check_links, 1)
        marker = self.write(self.target / ".docs-template/strict-ci", "")
        self.gate(command, 0)
        self.write(self.target / "unfinished.md", "{{PENDING}}")
        self.gate(command, 1)
        marker.unlink()
        self.assertIn("::notice::", self.gate(command, 0))
        self.write(self.target / STATE, "invalid header\n")
        self.gate(command, 2)
