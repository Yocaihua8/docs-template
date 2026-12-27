"""Validate active documents, reusable-template integrity and Actions expressions."""

import argparse
import os
import re
import stat
import sys
from pathlib import Path

from lib.doclib import (
    HEADER,
    NAME,
    STATE,
    VERSION,
    Problem,
    digest,
    documents,
    inspect_path,
    markers,
    project_root,
    reusable,
    run,
    safe_relative,
    template_digest,
)

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_FILES = {
    "AGENTS.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "README.md",
    "SECURITY.md",
    "TEMPLATE_REPOSITORY_MAINTENANCE.md",
    "template-mapping.md",
    ".github/pull_request_template.md",
    ".github/CODEOWNERS",
}
TEMPLATE_PATH = re.compile(r"docs/.*\.md|scaffold/.*\.tsv|scaffold/templates/.*|\.github/ISSUE_TEMPLATE/.*\.ya?ml")


def invalid(reason):
    raise Problem(f"invalid {STATE}: {reason}")


def matches(data, expected):
    # Schema 1 initially recorded checkout bytes. BOM and final newline still matter.
    return template_digest(data) == expected or digest(data) == expected or template_digest(data, crlf=True) == expected


def state_templates(root):
    path = root / STATE
    info = inspect_path(path, root)
    if info is None:
        if os.path.lexists(path.parent):
            invalid("state file missing from existing metadata directory")
        return None
    if not stat.S_ISREG(info.st_mode):
        invalid("state.tsv is not a regular file")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines or lines[0] != HEADER or len(lines) == 1:
        invalid("unexpected header or missing records")
    version, seen, allowed = None, set(), set()
    for number, line in enumerate(lines[1:], 2):

        def check(condition, reason):
            if not condition:
                invalid(f"{reason} at line {number}")

        fields = line.split("\t")
        check(len(fields) == 7, "expected 7 columns")
        schema, template, dest, source, groups, policy, sha = fields
        check(schema == "1", "unsupported schema_version")
        check(VERSION.fullmatch(template), "invalid template_version")
        check(version in (None, template), "inconsistent template_version")
        version = template
        check(STATE not in (dest.casefold(), source.casefold()), "state.tsv cannot reference itself")
        check(safe_relative(dest), f"unsafe destination '{dest}'")
        check(safe_relative(source), f"unsafe source '{source}'")
        check(dest.casefold() not in seen, f"duplicate destination '{dest}'")
        seen.add(dest.casefold())
        packs = groups.split(";")
        check(len(set(packs)) == len(packs) and all(NAME.fullmatch(p) for p in packs), "invalid packs")
        check(policy in ("replace", "preserve-template", "none"), "unknown placeholder_policy")
        check(re.fullmatch("[a-f0-9]{64}", sha), "invalid sha256")
        if policy == "preserve-template":
            check(reusable(dest), f"unauthorized preserve-template destination '{dest}'")
            file = root / dest
            info = inspect_path(file, root)
            check(info and stat.S_ISREG(info.st_mode), f"'{dest}' does not exist as a file")
            check(matches(file.read_bytes(), sha), f"sha256 mismatch for '{dest}'")
            allowed.add(dest)
    return allowed


def main():
    parser = argparse.ArgumentParser(description="检查占位符、模板摘要和 GitHub CODEOWNERS。", allow_abbrev=False)
    parser.add_argument("target", nargs="?", default=".", help="相对于脚本所在项目，或指定其他项目的绝对路径")
    parser.add_argument(
        "--mode", type=str.lower, default="consumer", choices=("consumer", "template", "templaterepository")
    )
    args = parser.parse_args()
    target = Path(os.path.abspath(ROOT / args.target))
    template = args.mode != "consumer"
    inspect_path(target)
    folder = target if target.is_dir() else target.parent
    root = project_root(folder)
    if not root:
        root = (
            ROOT
            if ROOT in target.parents
            else next((p.parent for p in (folder, *folder.parents) if p.name in ("docs", ".github")), folder)
        )
    allowed = None if template else state_templates(root)
    files = documents(target, ("*.md", "*.yml", "*.yaml", "*.tsv", "CODEOWNERS"))
    print(f"==> 扫描 {target} · {'TemplateRepository' if template else 'Consumer'}")
    count = 0
    for file in files:
        relative = file.relative_to(root).as_posix()
        if template:
            allow = relative in TEMPLATE_FILES or TEMPLATE_PATH.fullmatch(relative)
        else:
            allow = relative in allowed if allowed is not None else reusable(relative)
        for line, reason, token in markers(file.read_text(encoding="utf-8-sig"), relative, allow):
            print(f"  {relative}:{line}: {reason} {token}".rstrip())
            count += 1
    if count:
        print(f"FAIL found {count} placeholder issue(s).")
        return 1
    print(f"OK placeholder checks passed. ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(run(main))
