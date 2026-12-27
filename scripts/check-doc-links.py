"""Validate local Markdown links without network requests or a persistent cache."""

import argparse
import html
import os
import re
import stat
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

from lib.doclib import Problem, documents, inspect_path, linked, project_root, run

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)")
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)\s*$")
ATTRIBUTE = re.compile(r"""<[a-z][^>]*?\s(?:id|name)\s*=\s*(['"])([^'"]+)\1""", re.I)
REFERENCE = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*(<[^>]+>|\S+)")
IMAGE_REF = re.compile(r"(?<!\\)!\[([^\]]*)\](?:\[([^\]]*)\])?(?!\()")
INLINE = re.compile(r"<!--|(?<![\\`])(`+)(?!`)(.+?)(?<!`)\1(?!`)")
EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)
TRAILER = re.compile(r"""\s*(?:(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\([^()]*\))\s*)?\)""")


def destination(line, start):
    """Read angle-bracket or balanced inline destinations, including a title."""
    pos = start
    while pos < len(line) and line[pos].isspace():
        pos += 1
    start = pos
    if line.startswith("<", pos):
        pos = line.find(">", pos + 1)
        if pos < 0:
            return None
        pos += 1
    else:
        depth = 0
        while pos < len(line) and not line[pos].isspace():
            ch = line[pos]
            if ch == "\\":
                pos += 1
            elif ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            pos += 1
        if depth:
            return None
    end = TRAILER.match(line, pos)
    if end and pos > start:
        return line[start:pos], end.end()
    return None


def inline_links(text):
    stack = []
    i = 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == "[":
            stack.append(i)
        if text[i] == "]" and stack:
            start = stack.pop()
            if text.startswith("(", i + 1):
                value = destination(text, i + 2)
                if value:
                    raw, stop = value
                    yield raw, start > 0 and text[start - 1] == "!", i + 1, stop
                    i = stop
                    continue
        i += 1


def slug_character(char):
    # Keep connector punctuation and cased alphabetic symbols (e.g. circled
    # letters). Fractions and superscript numbers are not heading characters.
    # Python 3.8 predates CJK Extension G, assigned in Unicode 13.
    if 0x30000 <= ord(char) <= 0x3134A:
        return True
    category = unicodedata.category(char)
    return (
        char in " -"
        or category[0] in "LM"
        or category in ("Nd", "Nl", "Pc")
        or (category == "So" and (char.isupper() or char.islower()))
    )


def heading_slug(heading, counts):
    # Explicitly numbered headings reserve suffixes too: A, A-1, A => a, a-1, a-2.
    for _, _, first, end in reversed(list(inline_links(heading))):
        heading = heading[:first] + heading[end:]
    text = html.unescape(re.sub(r"<[^>]+>", "", heading)).lower()
    base = "".join("-" if c == " " else c for c in text if slug_character(c))
    slug = base
    while slug in counts:
        counts[base] += 1
        slug = f"{base}-{counts[base]}"
    counts[slug] = 0
    return slug


def visible_text(line, comment):
    """A comment delimiter inside a code span must not swallow the following lines."""
    raw, visible = [], []
    pos = 0
    while pos < len(line):
        if comment:
            end = line.find("-->", pos)
            if end < 0:
                break
            comment, pos = False, end + 3
        match = INLINE.search(line, pos)
        stop = match.start() if match else len(line)
        raw.append(line[pos:stop])
        visible.append(line[pos:stop])
        if not match:
            break
        pos = match.end()
        if match[0] == "<!--":
            comment = True
        else:
            raw.append(match[0])
            visible.append(" " * len(match[0]))
    return "".join(raw), "".join(visible), comment


def ref_name(text):
    return " ".join(text.casefold().split())


def parse(text):
    anchors, counts, links = set(), {}, []
    definitions, images = {}, set()
    fence = None
    comment = False
    previous = None
    for number, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"^(?: {0,3}>[ \t]?)+", "", line)
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
            continue
        if marker and not comment and (marker[1][0] != "`" or "`" not in marker[2]):
            fence, previous = marker[1], None
            continue
        if not comment and not previous and line.startswith(("    ", "\t")):
            continue
        line, visible, comment = visible_text(line, comment)
        if not line.strip():
            previous = None
            continue
        heading = HEADING.match(line)
        if heading:
            anchors.add(heading_slug(re.sub(r"\s+#+$", "", heading[1]), counts))
        elif previous and re.fullmatch(r" {0,3}(?:=+|-+)\s*", line):
            anchors.add(heading_slug(previous, counts))
        previous = None if heading or line.startswith("    ") else line.strip()
        anchors.update(m[2] for m in ATTRIBUTE.finditer(visible))
        ref = REFERENCE.match(visible)
        if ref:
            definitions[len(links)] = ref_name(ref[1])
            links.append((number, ref[2], False))
        for image in IMAGE_REF.finditer(visible):
            images.add(ref_name(image[2] or image[1]))
        if "](" in visible:
            for raw, image, _, _ in inline_links(visible):
                links.append((number, raw, image))
    for index, key in definitions.items():
        number, raw, _ = links[index]
        links[index] = (number, raw, key in images)
    return anchors, links


class Checker:
    def __init__(self, root, assets=None):
        self.root = root
        self.assets = assets
        self.parsed = {}
        self.dirs = {}
        self.paths = {}

    def read(self, file):
        key = str(file)
        if key not in self.parsed:
            if self.assets is not None:
                file = self.assets[file.relative_to(self.root).as_posix()]
            self.parsed[key] = parse(file.read_text(encoding="utf-8-sig"))
        return self.parsed[key]

    def locate(self, path):
        if self.assets is not None:
            name = path.relative_to(self.root).as_posix()
            if name in self.assets:
                info = inspect_path(self.assets[name], self.root)
                if info and stat.S_ISREG(info.st_mode):
                    return None, False
            if name == "." or any(key.startswith(name + "/") for key in self.assets):
                return None, True
            return "missing-target", False
        current = self.root
        for name in path.relative_to(self.root).parts:
            if current not in self.dirs:
                self.dirs[current] = set(os.listdir(current))
            entries = self.dirs[current]
            if name not in entries:
                if any(item.casefold() == name.casefold() for item in entries):
                    return "case-mismatch", False
                return "missing-target", False
            current = current / name
            info = current.lstat()
            if linked(info):
                return "linked-target", False
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                return "target-not-regular", False
            if current != path and not stat.S_ISDIR(info.st_mode):
                return "missing-target", False
        return None, path.is_dir()

    def validate(self, source, raw, image):
        value = raw[1:-1] if raw.startswith("<") and raw.endswith(">") else raw
        value = html.unescape(re.sub(r"\\([\\()[\]<>#])", r"\1", value))
        if re.match(r"[a-zA-Z]:[/\\]", value):
            return "invalid-destination"
        if EXTERNAL.match(value):
            return None
        relative, _, fragment = value.partition("#")
        try:
            relative = unquote(relative.partition("?")[0], errors="strict").replace("\\", "/")
            fragment = unquote(fragment, errors="strict")
            if "\x00" in relative + fragment or relative.startswith("//") or ":" in relative:
                return "invalid-destination"
            parent = self.root if relative.startswith("/") else source.parent
            path = Path(os.path.abspath(parent / relative.lstrip("/"))) if relative else source
            path.relative_to(self.root)
        except (ValueError, UnicodeError):
            return "invalid-destination"
        # pathlib equality on Windows folds case. Link spelling is significant.
        key = str(path)
        if key not in self.paths:
            self.paths[key] = self.locate(path)
        error, directory = self.paths[key]
        if error:
            return error
        if image and directory:
            return "image-target-not-file"
        if fragment:
            if directory or path.suffix.lower() != ".md":
                return "anchor-target-not-markdown"
            if fragment not in self.read(path)[0]:
                return "missing-anchor"
        return None


def template_view(root):
    # Only the maintainer distribution has an initializer. Resolve links from
    # scaffold/templates at the destinations users will actually navigate from.
    scripts = Path(__file__).resolve().parent
    if (
        root != scripts.parent
        or not (scripts / "init-docs.py").is_file()
        or not (scripts / "lib/manifest.py").is_file()
        or not (root / "scaffold/files.tsv").is_file()
    ):
        return {}, None
    from lib.manifest import Manifest

    rows = Manifest(root).assets.values()
    destinations = {
        root / row.source: root / row.destination for row in rows if row.source.startswith("scaffold/templates/")
    }
    return destinations, Checker(root, {row.destination: root / row.source for row in rows})


def main():
    parser = argparse.ArgumentParser(description="离线检查 Markdown 链接、图片、大小写和标题锚点。", allow_abbrev=False)
    parser.add_argument("path", nargs="?")
    parser.add_argument("--target")
    args = parser.parse_args()
    if args.target is not None and args.path is not None:
        raise Problem("Only one target may be provided.")
    target = Path(os.path.abspath(args.target or args.path or "."))
    inspect_path(target)
    files = documents(target, ("*.md",))
    folder = target if target.is_dir() else target.parent
    root = project_root(folder)
    if not root:
        root = next(
            (p.parent for p in (folder, *folder.parents) if p.name == "docs" and (p.parent / "README.md").is_file()),
            folder,
        )
    ordinary = Checker(root)
    destinations, templates = template_view(root)
    count = total = 0
    for file in files:
        checker = templates if file in destinations else ordinary
        page = destinations.get(file, file)
        for number, raw, image in checker.read(page)[1]:
            error = checker.validate(page, raw, image)
            total += 1
            if error:
                print(f"  {file.relative_to(folder).as_posix()}:{number}: [{error}] {raw}")
                count += 1
    if count:
        print(f"FAIL found {count} invalid local Markdown link(s).")
        return 1
    print(f"OK no invalid local Markdown links. ({len(files)} files, {total} references)")
    return 0


if __name__ == "__main__":
    sys.exit(run(main))
