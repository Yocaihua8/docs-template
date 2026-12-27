"""Check all documentation source paths and the directory map in section 2."""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

from lib.doclib import run

ROOT = Path(__file__).resolve().parents[1]


def references(text):
    # Whole path tokens prevent notes.md, sub/notes.md and release-notes.md
    # (or a link like notes.md.bak) from standing in for each other.
    found = set(re.findall(r"(?<![\w./-])(?:\./)?((?:[\w.-]+/)*[\w.-]+\.md)(?![\w./-])", text))
    for match in re.finditer(r"`([^`\n]+\.md)`|\]\((<?[^)\n#?]+>?)", text):
        token = unquote((match[1] or match[2]).strip("<>"))
        found.add(token[2:] if token.startswith("./") else token)
    return found


def check(root):
    docs = root / "docs"
    indexes = {
        name: references((root / name).read_text(encoding="utf-8-sig")) for name in ("README.md", "template-mapping.md")
    }
    files = sorted(p.relative_to(docs) for p in docs.rglob("*") if p.is_file() and p.suffix.lower() == ".md")
    counts = Counter(p.name for p in files)
    missing = []
    for file in files:
        path = file.as_posix()
        aliases = {"docs/" + path}
        if file.parent != Path(".") or counts[file.name] == 1:
            aliases.add(path)
        if counts[file.name] == 1:
            aliases.add(file.name)
        for index, refs in indexes.items():
            if aliases.isdisjoint(refs):
                missing.append(f"docs/{path}  未在 {index} 中出现")
    content = (docs / "README.md").read_text(encoding="utf-8-sig")
    section = re.search(r"^##\s+2\.[^\n]*\n(.*?)(?=^##\s|\Z)", content, re.M | re.S)
    if not section:
        missing.append("docs/README.md 缺少 § 2 目录说明")
    else:
        names = set(re.findall(r"(?<![\w./-])([\w.-]+)/", section[1]))
        for folder in sorted(docs.iterdir()):
            if folder.is_dir() and folder.name not in names:
                missing.append(f"{folder.name}/  未在 docs/README.md § 2 目录说明中出现")
    return missing


def main():
    parser = argparse.ArgumentParser(description="检查脚本所属模板仓库的三个文档索引，不接受其他路径。")
    parser.parse_args()
    missing = check(ROOT)
    for item in missing:
        print("  [miss] " + item)
    if missing:
        print(f"FAIL 共发现 {len(missing)} 处缺失。请同步更新对应索引。")
        return 1
    print("OK 三索引一致，无缺失引用。")
    return 0


if __name__ == "__main__":
    sys.exit(run(main))
