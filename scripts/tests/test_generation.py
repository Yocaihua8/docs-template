"""Selection, rendering and CLI correctness across supported project shapes."""

import csv
import io
import itertools
import json
import re
from unittest.mock import patch

from support import ROOT, Workspace, cli, init, links, placeholders
from lib.doclib import HEADER, STATE, Problem, digest, safe_relative
from lib.manifest import Manifest


def table(name):
    with (ROOT / "scaffold" / (name + ".tsv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def subsets(pool, low, high):
    for n in range(low, high + 1):
        for group in itertools.combinations(pool, n):
            yield set(group)


class Selection(Workspace):
    def setUp(self):
        super().setUp()
        self.manifest = Manifest(ROOT)
        self.profiles = {row["profile"]: set(row["packs"].split(";")) for row in table("profiles")}
        self.edges = {row["pack"]: set(row["requires"].split(";")) - {""} for row in table("packs")}

    def reachable(self, profiles, include, exclude):
        selected = include | {"core"}
        for name in profiles:
            selected |= self.profiles[name] - exclude
        while True:
            expanded = selected.union(*(self.edges[name] for name in selected))
            if selected == expanded:
                return expanded
            selected = expanded

    def test_all_profile_subsets_with_zero_one_or_two_extra_packs(self):
        trials = 0
        for profiles in subsets(self.profiles, 1, len(self.profiles)):
            for include in subsets(self.edges, 0, 2):
                expected = self.reachable(profiles, include, set())
                self.assertEqual(self.manifest.select(profiles, include, set()), expected)
                self.assertEqual(self.manifest.select(profiles, expected, set()), expected)
                trials += 1
        self.assertGreaterEqual(trials, 1778)

    def test_every_single_inclusion_exclusion_pair_across_profiles(self):
        for profiles in subsets(self.profiles, 1, len(self.profiles)):
            for extra, removed in itertools.product(self.edges, repeat=2):
                expected = self.reachable(profiles, {extra}, {removed})
                with self.subTest(profiles=profiles, extra=extra, removed=removed):
                    if removed in expected:
                        with self.assertRaises(Problem):
                            self.manifest.select(profiles, {extra}, {removed})
                    else:
                        self.assertEqual(self.manifest.select(profiles, {extra}, {removed}), expected)

    def test_each_profile_and_single_pack_exposes_exact_render_fields(self):
        cases = [({p}, set()) for p in self.profiles] + [({"personal"}, {p}) for p in self.edges]
        cases.append((set(self.profiles), set(self.edges)))
        for profiles, include in cases:
            with self.subTest(profiles=profiles, include=include):
                packs = self.reachable(profiles, include, set())
                sources, fields = self.manifest.read(profiles, packs)
                expected = {r["destination"] for r in table("files") if packs.intersection(r["packs"].split(";"))}
                self.assertEqual(set(sources), expected)
                visible = set()
                for data in sources.values():
                    if isinstance(data, str):
                        self.assertNotIn("## 附录：填写示例", data)
                        visible.update(re.findall(r"\{\{([A-Z][A-Z0-9_]*)\}\}", data))
                self.assertEqual(set(fields), visible)
                self.assertTrue(visible >= {"TOOL", "USER_B", "OWNER"})

    def test_each_entry_set_runs_the_consumer_checks_and_only_advertises_configured_tools(self):
        cases = [({p}, set()) for p in self.profiles] + [({"personal"}, {p}) for p in self.edges]
        for index, (profiles, extra) in enumerate(cases):
            packs = self.reachable(profiles, extra, set())
            target = self.root / str(index)
            with self.subTest(profiles=profiles, extra=extra):
                sources, fields = self.manifest.read(profiles, packs)
                values = {("", k): "已填" for k in fields}
                values.update({("", "GITHUB_OWNER"): "@owner", ("", "CURRENT_DATE"): "2024-02-29"})
                outputs, unresolved, review = init.prepare(target, self.manifest, profiles, packs, sources, values)
                self.assertEqual((unresolved, review), ({}, {}))
                init.apply(target, outputs)
                cli(links, target)
                cli(placeholders, target)
                index_text = (target / "docs/README.md").read_text(encoding="utf8")
                self.assertEqual("scripts/check-doc-links" in index_text, "tooling" in packs)
                self.assertEqual("strict-ci" in index_text, "github-ci" in packs)
                if packs == {"core"}:
                    for key in ("GitHub", "tooling", "architecture", "user-auth.md"):
                        self.assertNotIn(
                            key, index_text + (target / "docs/features/README.md").read_text(encoding="utf8")
                        )

    def test_corrupt_manifests_do_not_reach_a_write(self):
        scaffold = self.root / "source" / "scaffold"
        for name in ("VERSION", "files.tsv", "profiles.tsv", "packs.tsv", "placeholders.tsv"):
            self.write(scaffold / name, (ROOT / "scaffold" / name).read_bytes())
        files = (scaffold / "files.tsv").read_text(encoding="utf-8-sig").splitlines()
        for name, change in (
            ("VERSION", lambda text: "2.0.0-extra"),
            ("profiles.tsv", lambda text: text.replace("personal\tcore", "personal\tmissing")),
            ("packs.tsv", lambda text: text.replace("core\t\t", "core\tapi\t")),
            ("packs.tsv", lambda text: text.replace("api\tarchitecture\t", "api\tapi\t")),
            ("placeholders.tsv", lambda text: text.replace("{{OWNER}}", "{{owner}}")),
            ("files.tsv", lambda text: text.replace("source\t", "sources\t", 1)),
            ("files.tsv", lambda text: text.rstrip() + "\n" + files[1].replace("\tREADME.md\t", "\tReadme.MD\t")),
            ("files.tsv", lambda text: text.replace("\tREADME.md\t", "\tdocs\t")),
            ("files.tsv", lambda text: text.replace("\tREADME.md\t", "\t../outside.md\t")),
            ("files.tsv", lambda text: text.replace("render\tpreserve\treplace", "copy\tpreserve\tpreserve-template")),
        ):
            path = scaffold / name
            before = path.read_bytes()
            self.write(path, change(before.decode("utf-8-sig")))
            self.assertNotEqual(path.read_bytes(), before)
            with patch.object(init, "ROOT", scaffold.parent):
                cli(init, *self.args, code=4)
            self.assertFalse(self.target.exists())
            path.write_bytes(before)

    def test_paths_are_portable(self):
        for part in (
            "",
            "..",
            ".",
            ".GiT",
            ".docs-template",
            "nul.txt",
            "LPT1",
            "COM9.x",
            "a:b",
            "a\\b",
            "bad.",
            "bad ",
            " bad",
            "bad\x00",
            "bad\t",
            "bad*",
            "bad|",
            "bad?",
        ):
            self.assertFalse(safe_relative("docs/" + part + "/a.md"), part)
        self.assertTrue(safe_relative("docs/设计 [v2]/交付.md"))


class Generation(Workspace):
    def fill(self, options):
        raw = cli(init, *options, "--list-values")
        lines = [line for line in raw.splitlines() if line and not line.startswith("#")]
        self.assertGreaterEqual(len(lines), 12)
        self.assertEqual(len(lines), len(set(lines)))
        data = [line + ("@demo-org/doc.writers" if line == "GITHUB_OWNER=" else "内容") for line in lines]
        return self.write("字段 [1].txt", b"\xef\xbb\xbf" + "\r\n".join(data).encode())

    def test_dry_run_matches_write_and_second_run_does_not_touch_files(self):
        preview = json.loads(cli(init, *self.args, "--dry-run", "--json"))
        self.assertFalse(self.target.exists())
        self.assertEqual(preview["counts"], {"CREATE": 8})
        self.assertIn("TOOL", str(preview["unresolved"]))
        self.assertIn("PROJECT_TYPE", preview["needs_review"]["README.md"])
        strict = json.loads(cli(init, *self.args, "--require-complete", "--json", code=6))
        self.assertEqual(strict["exit_code"], 6)
        self.assertFalse(self.target.exists())
        result = json.loads(cli(init, *self.args, "--json"))
        self.assertEqual(preview["actions"], result["actions"])
        before = self.snapshot()
        repeat = json.loads(cli(init, *self.args, "--json"))
        self.assertEqual(repeat["counts"], {"UNCHANGED": 8})
        self.assertEqual(self.snapshot(), before)

    def test_every_asset_roundtrip_from_exported_values(self):
        options = [
            *self.args,
            "--profile",
            "open-source,commercial",
            "--include-pack",
            ",".join(row["pack"] for row in table("packs")),
        ]
        args = [*options, "--values-file", self.fill(options), "--require-complete", "--json"]
        result = json.loads(cli(init, *args))
        self.assertEqual(result["unresolved"], {})
        self.assertIn("DEV_COMMAND", result["needs_review"]["README.md"])
        self.assertEqual(set(result["actions"]), {r["destination"] for r in table("files")} | {STATE})
        files = self.snapshot()
        self.assertEqual(set(files), set(result["actions"]))
        self.assertNotIn("LICENSE", files)
        state = files[STATE][0].decode()
        self.assertEqual(state.splitlines()[0], HEADER)
        records = list(csv.DictReader(io.StringIO(state), delimiter="\t"))
        self.assertEqual(len(records), len(files) - 1)
        for row in records:
            name = row["destination"]
            data = files[name][0]
            if row["placeholder_policy"] == "preserve-template":
                self.assertEqual(data, (ROOT / row["source"]).read_bytes())
                data = data.replace(b"\r\n", b"\n")
            self.assertEqual(row["sha256"], digest(data), name)
            self.assertIn(f"[`{name}`](", files["docs/README.md"][0].decode())
        cli(links, self.target)
        cli(placeholders, self.target)
        self.assertEqual(json.loads(cli(init, *args))["counts"], {"UNCHANGED": len(files)})
        self.assertEqual(self.snapshot(), files)

    def test_keep_examples_explicit_only(self):
        cli(init, *self.args, "--keep-examples")
        self.assertIn("## 附录：填写示例", (self.target / "docs/guides/setup.md").read_text(encoding="utf8"))

    def test_field_precedence_single_pass_and_table_delimiters(self):
        file = self.write("values.txt", "# 备注\nSCOPE=all\nPROJECT_TYPE=CLI\nOWNER_BAD=\n")
        cli(init, *self.args, "--values-file", file, code=2)
        self.write(file, "SCOPE=all\nPROJECT_TYPE=CLI\ndocs/guides/setup.md::SCOPE=local\n")
        cli(
            init,
            *self.args,
            "--values-file",
            file,
            "--set",
            "docs/guides/setup.md::SCOPE=/api?a=b",
            "--set",
            "PROJECT_TYPE=甲|乙",
            "--set",
            "TOOL={{OWNER}}",
        )
        files = self.snapshot()
        self.assertIn("甲\\|乙", files["README.md"][0].decode())
        self.assertIn(b"/api?a=b", files["docs/guides/setup.md"][0])
        self.assertIn(b"{{OWNER}}", files["docs/guides/setup.md"][0])
        self.assertIn(b"Scope\xef\xbc\x9aall", files["docs/requirements/project-background-and-scope.md"][0])

    def test_markdown_table_escape_keeps_an_odd_backslash_before_a_pipe(self):
        for n in range(8):
            text = "left" + "\\" * n + "|right"
            result = init.render("| {{CELL}} |\n", "file.md", {("", "CELL"): text}, set())
            self.assertEqual(result, "| left" + "\\" * (n if n % 2 else n + 1) + "|right |\n")

    def test_required_owner_can_be_scoped_to_the_only_file_that_uses_it(self):
        cli(init, *self.args, "--include-pack", "github", "--set", ".github/CODEOWNERS::GITHUB_OWNER=@org/docs")
        self.assertIn("* @org/docs", (self.target / ".github/CODEOWNERS").read_text(encoding="utf8"))

    def test_no_invalid_input_or_strict_error_creates_target(self):
        for date in ("0000-01-01", "1900-02-29", "2024-11-31", "20240303", "2024-W01-1", "2024-1-01"):
            cli(init, *self.args, "--date", date, code=2)
        for option in (
            ("--set", "OWNER=a"),
            ("--set", "UNKNOWN=1"),
            ("--exclude-pack", "core"),
            ("--set", "README.md::USER_B=a"),
            ("--set", "SCOPE=a", "--set", "scope=b"),
            ("--project-name", "   "),
            ("--owner", "x\ny"),
            ("--profile", "no-profile"),
            ("--list-values", "--list-profiles"),
            ("--tsv",),
            ("--list-packs", "--json"),
        ):
            cli(init, *self.args, *option, code=2)
        for mode in ([], ["--list-placeholders"], ["--list-values"]):
            cli(
                init,
                *self.args,
                *mode,
                "--include-pack",
                "frontend-api-contract",
                "--exclude-pack",
                "architecture",
                code=2,
            )
        for marker in ("{{", "}}", "{{BAD}}", "{{{X}}}"):
            cli(
                init,
                *self.args,
                "--project-name",
                marker,
                "--values-file",
                self.fill(self.args),
                "--require-complete",
                code=6,
            )
        self.assertFalse(self.target.exists())

    def test_existing_user_files_never_join_managed_state(self):
        self.write(self.target / "README.md", b"my bytes\r\n")
        self.write(self.target / "LICENSE", b"existing")
        cli(init, *self.args)
        state = (self.target / STATE).read_text(encoding="utf8")
        self.assertNotIn("\tREADME.md\t", state)
        self.assertIn("保留原文件", (self.target / "docs/README.md").read_text(encoding="utf8"))
        self.write(self.target / "docs/guides/setup.md", "edited")
        before = self.snapshot()
        self.assertIn("[CONFLICT", cli(init, *self.args, "--include-pack", "tooling", code=3))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(before["README.md"][0], b"my bytes\r\n")

    def test_existing_root_markdown_spelling_survives_generation_and_repeated_runs(self):
        for i, name in enumerate(("readme.md", "ReadMe.MD", "Readme.md")):
            target = self.root / str(i)
            with self.subTest(name=name):
                self.write(target / name, b"my docs\n")
                self.write(target / "Changelog.md", b"my changes\n")
                options = [*self.args, "--target", target, "--include-pack", "team,release-support", "--json"]
                preview = json.loads(cli(init, *options, "--dry-run"))
                self.assertEqual(set(p.name for p in target.iterdir()), {name, "Changelog.md"})
                result = json.loads(cli(init, *options))
                self.assertEqual(result["actions"], preview["actions"])
                state = (target / STATE).read_text(encoding="utf8")
                index = (target / "docs/README.md").read_text(encoding="utf8")
                for spelling in (name, "Changelog.md"):
                    self.assertEqual(result["actions"][spelling], "PRESERVE")
                    self.assertNotIn(f"\t{spelling.lower()}\t", state.lower())
                    self.assertIn(f"](../{spelling})", index)
                self.assertEqual((target / name).read_bytes(), b"my docs\n")
                self.assertEqual((target / "Changelog.md").read_bytes(), b"my changes\n")
                cli(links, target)
                repeat = json.loads(cli(init, *options))
                self.assertEqual(repeat["counts"].get("CREATE", 0), 0)

    def test_case_collisions_block_the_whole_plan_before_any_write(self):
        for i, name in enumerate(("Docs/note", "docs/Guides/note", "docs/guides/Setup.md", ".Docs-Template/note")):
            self.target = self.root / str(i)
            self.write(self.target / name, "original")
            before = self.snapshot()
            with self.subTest(name=name):
                args = [*self.args, "--target", self.target]
                plan = json.loads(cli(init, *args, "--json", code=3))
                self.assertTrue(plan["counts"]["CONFLICT"])
                self.assertIn("case", str(plan["conflicts"]))
                self.assertIn("case", cli(init, *args, "--dry-run", code=3))
                self.assertEqual(self.snapshot(), before)

    def test_today_is_not_a_past_event_or_a_future_deadline(self):
        cli(
            init,
            *self.args,
            "--profile",
            "commercial,open-source",
            "--include-pack",
            "migration,api,glossary,operations",
        )
        for name, (data, _) in self.snapshot().items():
            if name.endswith(".md"):
                for line in data.decode().splitlines():
                    if "2024-02-29" in line:
                        self.assertRegex(line, r"Last Updated|最后更新", name + ": " + line)
        self.assertEqual((self.target / "CHANGELOG.md").read_text(encoding="utf8").count("## [Unreleased]"), 1)
        self.assertNotIn("Accepted | 2026-", (self.target / "docs/adr/README.md").read_text(encoding="utf8"))
