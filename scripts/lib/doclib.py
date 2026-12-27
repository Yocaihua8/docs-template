"""Path, discovery and placeholder rules shared by the offline documentation tools."""

import hashlib
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

STATE = ".docs-template/state.tsv"
HEADER = "schema_version\ttemplate_version\tdestination\tsource\tpacks\tplaceholder_policy\tsha256"
VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
KEY = re.compile(r"[A-Z][A-Z0-9_]*")
TOKEN = re.compile(r"\{\{([^{}\r\n]*)\}\}")
SKIP = {".git", ".venv", "venv", "node_modules", "vendor", ".next", "dist", "build", "coverage", "__pycache__"}


class Problem(Exception):
    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code


def run(main, io_code=2):
    if sys.version_info < (3, 8):
        print("Python 3.8+ is required.", file=sys.stderr)
        return 2
    try:
        return main()
    except Problem as error:
        print(f"ERROR[{error.code}] {error}", file=sys.stderr)
        return error.code
    except (OSError, UnicodeError) as error:
        print(f"ERROR[{io_code}] {error}", file=sys.stderr)
        return io_code
    except KeyboardInterrupt:
        return 130


def digest(data):
    return hashlib.sha256(data).hexdigest()


def template_digest(data, crlf=False):
    """Normalize only CRLF. Keep the BOM and presence of a final newline significant."""
    lf = data.replace(b"\r\n", b"\n")
    return digest(lf.replace(b"\n", b"\r\n") if crlf else lf)


def safe_relative(value):
    """State and manifest paths have the same portable grammar, even on Unix."""
    if not value or re.search(r'[\\:*?"<>|\x00-\x1f]', value):
        return False
    for segment in value.split("/"):
        if not segment or segment.endswith((" ", ".")) or segment.strip() != segment:
            return False
        if segment.lower() in (".git", ".docs-template"):
            return False
        if re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", segment.split(".")[0], re.I):
            return False
    return True


def reusable(path):
    return path == "docs/style-guide.md" or bool(re.search(r"(?:^|/)[^/]+-template\.md$", path))


def linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def inspect_path(path, base=None, code=2):
    """Inspect lexical components before resolving or reading through any link."""
    current = base or Path(path.anchor)
    info = None
    for name in path.relative_to(current).parts:
        current /= name
        try:
            info = current.lstat()
        except FileNotFoundError:
            return None
        if linked(info):
            raise Problem(f"Symlink or reparse point: {current}", code)
        if current != path and not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError(str(current))
    return info if info is not None else current.lstat()


def markers(text, relative, allow=False):
    """Yield line, issue and marker. Only Actions workflow expressions are exempt."""
    if re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", relative) or (
        allow and relative == "scaffold/templates/docs-checks.yml"
    ):
        text = mask_expressions(text)
    for number, line in enumerate(text.split("\n"), 1):
        if not allow and ("/" + relative).endswith("/.github/CODEOWNERS") and "@your-org/" in line:
            yield number, "unresolved CODEOWNERS marker", "@your-org/"
        if "{{" not in line and "}}" not in line:
            continue
        if "{{{" in line or "}}}" in line:
            yield number, "malformed triple-brace marker", ""
        for match in TOKEN.finditer(line):
            key = match[1]
            if not allow:
                yield number, "unresolved placeholder", match[0]
            elif not KEY.fullmatch(key) and (relative, key) != ("docs/style-guide.md", "xxx"):
                yield number, "invalid placeholder token", match[0]
        rest = TOKEN.sub("", line)
        if "{{" in rest or "}}" in rest:
            yield number, "incomplete double-brace marker", ""


def mask_expressions(text):
    # GitHub uses doubled single quotes inside strings. Preserve line numbers, and
    # leave an unclosed expression visible to the same checks as other markers.
    i = 0
    result = []
    while True:
        start = text.find("${{", i)
        if start < 0:
            return "".join(result) + text[i:]
        result.append(text[i:start])
        body = start + 3
        pos = body
        quoted = False
        while pos < len(text):
            if text[pos] == "'":
                quoted = not quoted
            elif not quoted and text[pos] in "{}":
                break
            pos += 1
        if text.startswith("}}", pos) and text[body:pos].strip():
            result.append("\n" * text.count("\n", start, pos))
            i = pos + 2
        else:
            result.append(text[start:pos])
            i = pos


def project_root(folder):
    for parent in (folder, *folder.parents):
        if os.path.lexists(parent / ".docs-template") or os.path.lexists(parent / ".git"):
            return parent
    return None


def git_files(folder, patterns):
    cmd = [
        "git",
        "-C",
        str(folder),
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
        "--",
        *(":(icase,glob)**/" + p for p in patterns),
    ]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        return None
    if proc.returncode:
        raise Problem(f"git ls-files failed under {folder}: {proc.stderr.decode('utf8', 'replace').strip()}")
    return {name.decode("utf8") for name in proc.stdout.split(b"\0") if name}


def documents(target, patterns):
    """Git ignores affect source selection only. Explicit files are always checked."""

    def supported(name):
        return any(name.lower().endswith(p[1:]) if p.startswith("*") else name == p for p in patterns)

    if not target.exists():
        raise Problem(f"target does not exist: {target}")
    if linked(target.lstat()):
        raise Problem(f"Target is a symlink or reparse point: {target}")
    if target.is_file() and supported(target.name):
        return [target]
    if not target.is_dir():
        raise Problem(f"target must be a directory or a supported documentation file: {target}")
    if any(os.path.lexists(p / ".git") for p in (target, *target.parents)):
        names = git_files(target, patterns)
        if names is not None:
            files = []
            for name in sorted(names):
                file = target / name
                if file.is_file() and supported(file.name):
                    inspect_path(file, target)
                    files.append(file)
            return files

    def fail(error):
        raise error

    files = []
    for base, dirs, names in os.walk(target, onerror=fail):
        base = Path(base)
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not linked((base / d).lstat()))
        for name in sorted(names):
            if supported(name):
                path = base / name
                info = path.lstat()
                if not linked(info) and stat.S_ISREG(info.st_mode):
                    files.append(path)
    return files


def hash_file():
    if len(sys.argv) != 3 or sys.argv[2] not in ("lf", "crlf"):
        raise Problem("Expected path and lf or crlf.")
    print(template_digest(Path(sys.argv[1]).read_bytes(), sys.argv[2] == "crlf"))
    return 0


if __name__ == "__main__":
    sys.exit(run(hash_file))
