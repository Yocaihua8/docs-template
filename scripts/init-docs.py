"""Generate a project once, without taking ownership of existing user files."""

import argparse
import datetime
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from lib.doclib import HEADER, KEY, STATE, TOKEN, Problem, digest, markers, run, template_digest
from lib.manifest import Manifest, names
from lib.transaction import apply, plan_file, target_path

ROOT = Path(__file__).resolve().parents[1]
DEDICATED = {"OWNER", "CURRENT_DATE", "PROJECT_NAME"}


def arguments():
    parser = argparse.ArgumentParser(
        description="按项目起点和能力包生成文档，保留已有入口，遇到冲突时停止。",
        allow_abbrev=False,
        epilog="退出码 0 成功，2 参数或路径，3 冲突，4 模板清单，5 读写，6 未填字段。",
    )
    parser.add_argument("--target", help="目标目录，父目录必须已存在")
    parser.add_argument("--project-name", help="项目名称")
    parser.add_argument("--owner", help="项目负责人")
    parser.add_argument("--date", help="YYYY-MM-DD，默认本地日期")
    for flag, hint in (
        ("profile", "personal / commercial / open-source"),
        ("include-pack", "启用能力包"),
        ("exclude-pack", "排除可选包"),
    ):
        parser.add_argument("--" + flag, action="append", default=[], help=hint + "，可重复或用逗号分隔")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="设置字段，可重复")
    parser.add_argument("--values-file", type=Path, help="UTF-8 字段文件，命令行同名设置优先")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不创建目标文件")
    parser.add_argument("--require-complete", action="store_true", help="活动文档含残留字段时停止")
    parser.add_argument("--keep-examples", action="store_true", help="保留活动文档末尾的填写示例")
    mode = parser.add_mutually_exclusive_group()
    for name, label in (
        ("profiles", "起点"),
        ("packs", "能力包"),
        ("placeholders", "元数据和正文字段"),
        ("values", "可直接填写的字段文件"),
    ):
        mode.add_argument("--list-" + name, action="store_const", const=name, dest="listing", help="列出" + label)
    form = parser.add_mutually_exclusive_group()
    form.add_argument("--tsv", action="store_true", help="清单输出为无表头 TSV")
    form.add_argument("--json", action="store_true", help="输出机器可读的生成计划和执行结果")
    args = parser.parse_args()
    if args.tsv and args.listing not in ("profiles", "packs", "placeholders"):
        parser.error("--tsv requires --list-profiles, --list-packs or --list-placeholders")
    if args.json and args.listing:
        parser.error("--json is for initialization and dry runs. Use --tsv for lists.")
    return args


def show_table(headers, records, tsv):
    if tsv:
        for record in records:
            print("\t".join(record))
        return
    rows = [headers, *records]
    widths = [max(map(len, col)) for col in zip(*rows)]
    for row in (headers, ["-" * min(n, 24) for n in widths], *records):
        print(
            "  ".join(
                (value or "-").ljust(n) if i < len(widths) - 1 else value
                for i, (value, n) in enumerate(zip(row, widths))
            )
        )


def show_fields(fields, tsv):
    rows = []
    for f in fields.values():
        fallback = (f.default, f.tbd) if tsv else (f.default or f.tbd,)
        rows.append((f.token, f.required, f.packs, *fallback, f.description))
    show_table(("TOKEN", "REQUIRED", "PACKS", "FALLBACK", "DESCRIPTION"), rows, tsv)


def show_values(fields, sources):
    print("# UTF-8 · KEY=VALUE · 每行一项，空值留待补充。命令行 --set 可覆盖同名项。")
    print("# 项目名称、负责人和日期使用独立参数。不要填入密钥。")
    for key, f in fields.items():
        if key in DEDICATED:
            continue
        print(f"\n# {f.description}")
        if f.default or f.tbd:
            print(f"# {key}={f.default or f.tbd}")
            continue
        paths = [p for p, data in sources.items() if isinstance(data, str) and f.token in data]
        if len(paths) > 1:
            for path in paths:
                print(f"{path}::{key}=")
        else:
            print(key + "=")


def parse_values(entries, fields, sources, from_file=False):
    values = {}
    for number, entry in enumerate(entries, 1):
        if from_file and (not entry.strip() or entry.lstrip().startswith("#")):
            continue
        raw, equal, value = entry.partition("=")
        scope, sep, key = raw.strip().rpartition("::")
        key = key.upper()
        if not equal or (sep and not scope) or not KEY.fullmatch(key):
            raise Problem(f"Expected KEY=VALUE at entry {number}.")
        if key in DEDICATED:
            raise Problem(f"Use the dedicated option for {key}.")
        if key not in fields or (
            scope and (not isinstance(sources.get(scope), str) or fields[key].token not in sources[scope])
        ):
            raise Problem(f"Unknown or inactive field: {raw}")
        if from_file and not value:
            continue
        validate_text(value, key)
        if key == "GITHUB_OWNER" and (
            len(value.split("/")[0]) > 40
            or not re.fullmatch(
                r"@[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*(?:/[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?)?", value
            )
            or value.startswith("@your-org/")
        ):
            raise Problem("GITHUB_OWNER must be @user or @organization/team (account length 1–39).")
        if (scope, key) in values and values[scope, key] != value:
            raise Problem(f"Conflicting values for {raw}.")
        values[scope, key] = value
    return values


def validate_text(value, key):
    if not value or not value.strip() or re.search(r"[\x00-\x1f\x7f]", value):
        raise Problem(f"{key} is required and must be a single nonblank line.")


def replacements(args, fields, sources):
    validate_text(args.project_name, "--project-name")
    validate_text(args.owner, "--owner")
    date = args.date if args.date is not None else datetime.date.today().isoformat()
    try:
        if datetime.date.fromisoformat(date).isoformat() != date:
            raise ValueError
    except ValueError:
        raise Problem("Date must be a real calendar date in YYYY-MM-DD format.") from None
    values = {("", "PROJECT_NAME"): args.project_name, ("", "OWNER"): args.owner, ("", "CURRENT_DATE"): date}
    if args.values_file:
        lines = args.values_file.read_text(encoding="utf-8-sig").splitlines()
        values.update(parse_values(lines, fields, sources, True))
    values.update(parse_values(args.set, fields, sources))
    for key, field in fields.items():
        if ("", key) not in values:
            if field.default or field.tbd:
                values["", key] = field.default or field.tbd
            elif field.required == "true" and any(
                isinstance(src, str) and field.token in src and (path, key) not in values
                for path, src in sources.items()
            ):
                raise Problem(f"Required field: --set {key}=VALUE")
    return values


def render(text, path, values, pending):
    def replace(match):
        key = match[1]
        value = values.get((path, key), values.get(("", key), match[0]))
        if value.strip().upper() == "TBD":
            pending.add(key)
        return re.sub(r"(?<!\\)((?:\\\\)*)\|", r"\1\\|", value) if table else value

    lines = []
    for line in text.split("\n"):
        table = line.lstrip().startswith("|")
        lines.append(TOKEN.sub(replace, line))
    return "\n".join(lines).rstrip("\n") + "\n"


def catalog(manifest, profiles, packs, paths, outputs, root=False):
    result = (
        ["", "## 已启用项目入口", ""]
        if root
        else ["", "- Profile：`" + ", ".join(sorted(profiles)) + "`", "- Packs：`" + ", ".join(sorted(packs)) + "`", ""]
    )
    table = []
    for name in paths:
        if root and (name == "README.md" or ("/" in name and not name.startswith(".github/"))):
            continue
        row = manifest.assets[name]
        label = {"replace": "活动文档", "none": "工具或配置", "preserve-template": "可复用模板"}[row.placeholder_policy]
        description = row.description.replace("|", "\\|")
        if name in outputs and outputs[name].action == "PRESERVE":
            label, description = "保留原文件", "请人工核对原有内容"
            if "/" not in name:
                name = outputs[name].path.name
        href = name if root else os.path.relpath(name, "docs").replace("\\", "/")
        prefix = "" if root else f" `{row.index_group}` |"
        table.append(f"|{prefix} [`{name}`]({quote(href)}) | {label} | {description} |")
    if not table:
        return ""
    header = (
        ["| 入口 | 类型 | 说明 |", "| --- | --- | --- |"]
        if root
        else ["| 分组 | 路径 | 类型 | 说明 |", "| --- | --- | --- | --- |"]
    )
    return "\n".join(result + header + table) + "\n"


def prepare(root, manifest, profiles, packs, sources, values):
    outputs, unresolved, review, state = {}, {}, {}, [HEADER]
    spelling = {}
    # Render indexes last so they can label preserved files without claiming ownership.
    order = sorted(sources, key=lambda p: (p in ("README.md", "docs/README.md"), p))
    for path in order:
        row, data = manifest.assets[path], sources[path]
        if row.mode == "render":
            pending = set()
            text = render(data, path, values, pending)
            if path in ("README.md", "docs/README.md"):
                text += catalog(manifest, profiles, packs, sources, outputs, path == "README.md")
            data = text.encode()
        out = outputs[path] = plan_file(root, path, data, row.conflict, spelling)
        if out.action == "PRESERVE":
            continue
        if row.placeholder_policy == "replace":
            if pending:
                review[path] = sorted(pending)
            issues = Counter(token or error for _, error, token in markers(text, path))
            if issues:
                unresolved[path] = dict(sorted(issues.items()))
    for path in sources:
        out, row = outputs[path], manifest.assets[path]
        if out.action != "PRESERVE":
            sha = template_digest(out.data) if row.placeholder_policy == "preserve-template" else digest(out.data)
            state.append("\t".join(("1", manifest.version, path, row.source, row.packs, row.placeholder_policy, sha)))
    outputs[STATE] = plan_file(root, STATE, ("\n".join(state) + "\n").encode(), directories=spelling)
    return dict(sorted(outputs.items())), unresolved, review


def report(args, root, profiles, packs, outputs, unresolved, review):
    actions = {out.path.relative_to(root).as_posix(): out.action for out in outputs.values()}
    conflicts = {name: out.reason for name, out in outputs.items() if out.reason}
    counts = Counter(actions.values())
    blocked = 3 if counts["CONFLICT"] else 6 if args.require_complete and unresolved else 0
    if not args.json:
        print("Profile " + ", ".join(sorted(profiles)) + " | Packs " + ", ".join(sorted(packs)))
        for path, action in actions.items():
            detail = f" ({conflicts[path]})" if path in conflicts else ""
            print(f"[{action:<9}] {path}{detail}")
        if unresolved:
            total = sum(sum(issues.values()) for issues in unresolved.values())
            print(f"UNRESOLVED {total} placeholder occurrence(s) in {len(unresolved)} active documents:")
            for path, issues in unresolved.items():
                print(f"  {path}: {sum(issues.values())} ({', '.join(issues)})")
            print("  用 -ListValues / --list-values 导出字段，再通过 -ValuesFile / --values-file 传入。")
        if review:
            keys = sorted(set().union(*review.values()))
            print(f"TBD 待确认 {len(keys)} 个字段，涉及 {len(review)} 份文档。严格检查仅校验占位符。")
            print("  " + ", ".join(keys))
        print(" | ".join(f"{key} {counts[key]}" for key in sorted(counts)))
    if not blocked and not args.dry_run:
        apply(root, outputs)
    if args.json:
        print(
            json.dumps(
                {
                    "target": str(root),
                    "profiles": sorted(profiles),
                    "packs": sorted(packs),
                    "dry_run": args.dry_run,
                    "exit_code": blocked,
                    "actions": actions,
                    "counts": counts,
                    "conflicts": conflicts,
                    "unresolved": unresolved,
                    "needs_review": review,
                },
                ensure_ascii=False,
            )
        )
        return blocked
    if blocked == 3:
        raise Problem("Conflict. No target files were written. Generate in a new directory and merge manually.", 3)
    if blocked == 6:
        raise Problem("RequireComplete rejected unresolved placeholders. No target files were written.", 6)
    if args.dry_run:
        print("DRY-RUN OK: no target files were written.")
        return 0
    print(f"OK: {root / 'docs' / 'README.md'}")
    if counts["PRESERVE"]:
        print("  请手动合并 PRESERVE 项，原文件未改动。")
    if "tooling" in packs:
        print("  在项目根运行 scripts/check-placeholders 和 scripts/check-doc-links，选择 .ps1 或 .sh。")
    if "github-ci" in packs:
        print("  本地占位符检查通过后，创建 .docs-template/strict-ci 启用严格检查。")
    return 0


def main():
    args = arguments()
    manifest = Manifest(ROOT)
    if args.listing in ("profiles", "packs"):
        profiles = args.listing == "profiles"
        table = manifest.profiles if profiles else manifest.packs
        headers = ("PROFILE", "DEFAULT PACKS", "DESCRIPTION") if profiles else ("PACK", "REQUIRES", "DESCRIPTION")
        show_table(headers, [(k, *v) for k, v in sorted(table.items())], args.tsv)
        return 0
    profiles, include, exclude = map(names, (args.profile, args.include_pack, args.exclude_pack))
    if not profiles and args.listing != "placeholders":
        raise Problem("At least one --profile is required.")
    packs = manifest.select(profiles, include, exclude)
    if not (profiles or include or exclude):
        packs = set(manifest.packs)
    sources, fields = manifest.read(profiles, packs, args.keep_examples)
    if args.listing == "placeholders":
        show_fields(fields, args.tsv)
        return 0
    if args.listing == "values":
        show_values(fields, sources)
        return 0
    if not args.target:
        raise Problem("--target is required.")
    root = target_path(args.target, ROOT)
    values = replacements(args, fields, sources)
    outputs, unresolved, review = prepare(root, manifest, profiles, packs, sources, values)
    return report(args, root, profiles, packs, outputs, unresolved, review)


if __name__ == "__main__":
    sys.exit(run(main, io_code=5))
