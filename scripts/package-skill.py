"""Package or install a standalone docs-template skill from the distribution manifest."""

import argparse
import io
import os
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from lib.doclib import Problem, inspect_path, run
from lib.manifest import Manifest, source_bytes
from lib.transaction import apply, plan_file, target_path

ROOT = Path(__file__).resolve().parents[1]
NAME = "docs-template"


def bundle(root=ROOT):
    manifest = Manifest(root)
    manifest.read(set(manifest.profiles), set(manifest.packs))
    paths = {
        "SKILL.md",
        "agents/openai.yaml",
        "LICENSE",
        "scaffold/VERSION",
        "scaffold/files.tsv",
        "scaffold/profiles.tsv",
        "scaffold/packs.tsv",
        "scaffold/placeholders.tsv",
        "scripts/init-docs.py",
        "scripts/init-docs.sh",
        "scripts/init-docs.ps1",
        "scripts/lib/manifest.py",
        "scripts/lib/transaction.py",
    }
    paths.update(row.source for row in manifest.assets.values())
    return {path: source_bytes(root, path) for path in sorted(paths)}


def archive(files):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as output:
        for path, data in files.items():
            entry = ZipInfo(f"{NAME}/{path}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            output.writestr(entry, data, compress_type=ZIP_DEFLATED)
    return buffer.getvalue()


def main():
    parser = argparse.ArgumentParser(description="仅打包运行脚本与白名单模板。不会覆盖已有安装。")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--zip", type=Path, help="写入指定 ZIP 文件")
    mode.add_argument("--install", action="store_true", help="安装到技能目录")
    mode.add_argument("--check", action="store_true", help="只读核对已安装文件")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    parser.add_argument("--skills-dir", type=Path, default=home / "skills", help="技能父目录，默认 CODEX_HOME/skills")
    args = parser.parse_args()
    files = bundle()
    if args.zip:
        target = args.zip.absolute()
        if not target.parent.is_dir() or target.suffix.lower() != ".zip":
            raise Problem("Specify a .zip path inside an existing directory.")
        inspect_path(target.parent)
        data = {target.name: plan_file(target.parent, target.name, archive(files))}
        apply(target.parent, data, target.name)
    else:
        target = target_path(str(args.skills_dir / NAME), ROOT)
        spelling = {}
        outputs = {name: plan_file(target, name, data, directories=spelling) for name, data in files.items()}
        changed = [name for name, out in outputs.items() if out.action != "UNCHANGED"]
        if changed and (target.exists() or args.check):
            raise Problem(
                f"Installation missing or different: {target} ({len(changed)} files, e.g. {changed[0]}). "
                "Use a fresh --skills-dir and compare locally.",
                3,
            )
        if not args.check:
            apply(target, outputs, "SKILL.md")
    print(f"OK {target} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(run(main, io_code=5))
