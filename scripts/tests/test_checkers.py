"""Reproduce failures in both historical command families at the shared boundary."""

import itertools
import shutil
import subprocess
import unittest

from support import Workspace, cli, consistency, links, placeholders
from lib.doclib import HEADER, STATE, Problem, digest, markers


class Markdown(Workspace):
    def test_old_false_positives_and_negatives(self):
        for case in (
            "`see [here](missing.md)`\n<!-- [example](not-a-file) -->\n",
            "## 入门：开发！\n[正常](#入门开发)\n",
            "## A\n## A-1\n## A\n[a](#a-2)\n",
            "[spec](release(v1).md)\n",
            "## [Hello](release%28v1%29.md) Intro\n[text](#hello-intro)\n",
            "Hello\n=====\n[text](#hello)\n",
            r"\[escaped](missing.md) [link](release\(v1\).md 'title')",
            "````markdown\n```\n[hidden](no.md)\n````\n",
            "> ~~~\n> ![demo](missing.md)\n> ~~~\n",
            '<!--\n[hidden](x.md)\n-->\n<a id="custom"></a> [link](#custom)\n',
            "[ref]: <release(v1).md> 'title'\n[the link][ref]\n",
            "    [indented example](absent.md)\n",
        ):
            with self.subTest(case=case):
                self.write("README.md", case)
                self.write("release(v1).md", "# New\n")
                cli(links, self.root)
        for prefix in ("`<!--`", "``q ` <!-- ``", "<!-- ` -->"):
            self.write("README.md", prefix + "\n[real](missing.md)\n")
            with self.subTest(prefix=prefix):
                self.assertIn("README.md:2:", cli(links, self.root, code=1))

    def test_path_and_fragment_validation(self):
        source = self.write("docs/README.md", "")
        self.write("docs/中 文(v1).md", "# 入门\n")
        self.write("root.md", "# A\n")
        checker = links.Checker(self.root)
        for good in (
            "<中 文(v1).md#入门>",
            "中%20文(v1).md?view=1#%E5%85%A5%E9%97%A8",
            "/root.md#a",
            "../root.md",
            "https://example.test/x",
            "mailto:x@y",
            "//example.test",
        ):
            self.assertIsNone(checker.validate(source, good, False), good)
        for value, error in (
            ("../Root.md", "case-mismatch"),
            ("%2e%2e/%2e%2e/foo.md", "invalid-destination"),
            ("%ff", "invalid-destination"),
            ("%00.md", "invalid-destination"),
            ("/C:/local.md", "invalid-destination"),
            (r"C:\local.md", "invalid-destination"),
            ("/root.md#A", "missing-anchor"),
            ("/docs/#a", "anchor-target-not-markdown"),
        ):
            with self.subTest(value=value):
                self.assertEqual(checker.validate(source, value, False), error)
        self.assertEqual(checker.validate(source, "../docs/", True), "image-target-not-file")
        self.write(source, "![Preview][screenshot]\n\n[ScreenShot]: ../docs/\n")
        self.assertIn("image-target-not-file", cli(links, source, code=1))

    def test_one_parse_per_target_for_many_anchors_and_duplicate_headings(self):
        source = self.write("README.md", "")
        self.write("guide.md", "## A\n## A-1\n" + "## A\n" * 998)
        checker = links.Checker(self.root)
        for i in range(10000):
            number = i % 1000
            name = "a" if not number else f"a-{number}"
            self.assertIsNone(checker.validate(source, "guide.md#" + name, False))
        self.assertEqual(len(checker.parsed), 1)
        self.assertEqual(len(checker.dirs), 1)
        self.assertEqual(len(checker.paths), 1)
        self.assertEqual(checker.validate(source, "guide.md#a-1000", False), "missing-anchor")

    def test_unicode_categories_do_not_change_later_duplicate_suffixes(self):
        counts = {}
        for heading, expected in (
            ("项目‿Ⓐ Ⅱ", "项目‿ⓐ-ⅱ"),
            ("方案²", "方案"),
            ("方案¼", "方案-1"),
            ("方案", "方案-2"),
            ("时间_表", "时间_表"),
            ("\U00030000\U0003134a", "\U00030000\U0003134a"),
            ("结果 🥔 A", "结果--a"),
            ("状态́", "状态́"),
        ):
            self.assertEqual(links.heading_slug(heading, counts), expected)

    def test_duplicate_slug_sequences_by_exhaustive_enumeration(self):
        for sequence in itertools.product(("A", "a-1", "A-2", "a-1-1"), repeat=5):
            reserved = set()
            counts = {}
            for heading in sequence:
                base = heading.lower()
                candidate = base
                for index in itertools.count(1):
                    if candidate not in reserved:
                        break
                    candidate = f"{base}-{index}"
                self.assertEqual(links.heading_slug(heading, counts), candidate)
                reserved.add(candidate)


class Content(Workspace):
    def test_marker_grammar_by_scope(self):
        workflow = ".github/workflows/test.yml"
        for expr in (
            "${{ matrix.python }}",
            "${{ format('{0}', v) }}",
            "${{ contains('a''b', '}}') }}",
            "${{ one &&\n two }}",
        ):
            self.assertEqual(list(markers(expr, workflow)), [], expr)
            self.assertTrue(list(markers(expr, "not-a-workflow.yml")), expr)
            self.assertTrue(list(markers(expr, "example.md")), expr)
        for token in (
            "{{abc}}",
            "{{A-b}}",
            "{{1}}",
            "{{nested{{A}}}}",
            "{{A",
            "A}}",
            "{{}}",
            "{{{A}}}",
            "{{A\n}}",
            "${{ unclosed",
            "${{ }}",
        ):
            with self.subTest(token=token):
                self.assertTrue(list(markers(token, "docs/file-template.md", allow=True)))
                self.assertTrue(list(markers(token, workflow)))
        self.assertTrue(list(markers("@your-org/x", "nested/.github/CODEOWNERS")))
        self.assertFalse(list(markers("@your-org/x", "docs/guide.md")))
        self.assertEqual(next(markers("${{ one &&\n two }}\n{{BAD}}", workflow))[0], 3)

    def test_no_git_fallback_ignores_dependencies_and_honors_explicit_file(self):
        self.write("docs/clean.md", "ok")
        for directory in ("node_modules", ".venv", "vendor", "dist", "build", "coverage"):
            path = self.write(f"{directory}/lib/README.md", "[broken](missing.md) {{BAD}}")
            cli(links, path, code=1)
            cli(placeholders, path, code=1)
        cli(links, self.root)
        cli(placeholders, self.root)

    def test_checkout_equivalence_does_not_extend_to_non_eol_changes(self):
        path = "docs/name-template.md"
        for final, bom in itertools.product((b"", b"\n"), (b"", b"\xef\xbb\xbf")):
            lf = bom + b"# Demo\n{{OWNER}}" + final
            for original, checkout in itertools.product((lf, lf.replace(b"\n", b"\r\n")), repeat=2):
                state = f"{HEADER}\n1\t1.0.0\t{path}\t{path}\tcore\tpreserve-template\t{digest(original)}\n"
                self.write(STATE, state)
                self.write(path, checkout)
                cli(placeholders, self.root / path)
                for change in (checkout + b"\n", b"\xef\xbb\xbf" + checkout, checkout.replace(b"Demo", b"DEMO")):
                    self.write(path, change)
                    self.assertIn("sha256 mismatch", cli(placeholders, self.root, code=2))

    def test_missing_state_does_not_silently_fall_back_to_filename_exemptions(self):
        self.write("docs/foo-template.md", "{{OWNER}}")
        cli(placeholders, self.root)
        self.write(".docs-template/strict-ci", "")
        self.assertIn("missing", cli(placeholders, self.root, code=2))

    def test_standalone_workflow_and_style_guide_have_the_same_scope(self):
        workflow = self.write(".github/workflows/check.yml", "name: ${{ github.ref }}\n")
        style = self.write("docs/style-guide.md", "`{{xxx}}`\n")
        for target in (self.root, workflow, workflow.parent, style, style.parent):
            with self.subTest(target=target):
                cli(placeholders, target)

    def test_bogus_state_cannot_authorize_current_documents(self):
        data = b"{{OWNER}}\n"
        record = "1\t1.0.0\t{dest}\tsource.md\tcore\tpreserve-template\t" + digest(data) + "\n"
        for name in ("README.md", "docs/BACKLOG.md", "../a-template.md", ".git/a-template.md", "docs/a-template.md."):
            self.write(STATE, HEADER + "\n" + record.format(dest=name))
            with self.assertRaises(Problem):
                placeholders.state_templates(self.root)
        file = "docs/foo-template.md"
        self.write(file, data)
        self.write(STATE, HEADER + "\n" + record.format(dest=file) + record.format(dest=file.upper()))
        self.assertIn("duplicate destination", cli(placeholders, self.root, code=2))

    @unittest.skipUnless(shutil.which("git"), "git unavailable")
    def test_tracked_ignored_and_explicit_files_in_real_git(self):
        def git(*args):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, timeout=15)

        git("init", "--quiet")
        self.write(".gitignore", "dist/\n")
        self.write("dist/forced.md", "{{FORCED}}")
        git("add", "-f", "--", "dist/forced.md")
        hidden = self.write("dist/untracked.md", "{{HIDDEN}}")
        self.write("docs/新 文档.MD", "{{FOUND}}")
        output = cli(placeholders, self.root, code=1)
        self.assertIn("{{FORCED}}", output)
        self.assertIn("{{FOUND}}", output)
        self.assertNotIn("{{HIDDEN}}", output)
        self.assertIn("{{HIDDEN}}", cli(placeholders, hidden, code=1))

    def test_index_rejects_substrings_wrong_sections_and_missing_templates(self):
        cli(consistency, "missing-directory", code=2)
        self.write("README.md", "[使用指南](USAGE.md) docs/one/README.md")
        self.write("docs/one/a-template.md", "")
        self.write("docs/one/README.md", "")
        self.write("docs/README.md", "## 2. Directory\nstone/ \n## 3. Later\none/\n")
        for index in ("USAGE.md", "template-mapping.md"):
            self.write(index, "docs/README.md docs/one/README.md.bak not-a-template.md")
        issues = consistency.check(self.root)
        self.assertEqual(len(issues), 5, issues)
        self.assertTrue(any("docs/one/README.md" in issue and "USAGE.md" in issue for issue in issues))
        self.write("docs/README.md", "## 2. Directory\none/\n")
        self.write("docs/one/安装 说明.md", "")
        for index in ("USAGE.md", "template-mapping.md"):
            self.write(
                index, "docs/README.md docs/one/README.md docs/one/a-template.md [安装](docs/one/安装%20说明.md)"
            )
        self.assertEqual(consistency.check(self.root), [])
