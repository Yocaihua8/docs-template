"""Parse the distribution allowlist once, then resolve all CLI modes from it."""

import re
import stat
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

from .doclib import KEY, NAME, TOKEN, VERSION, Problem, inspect_path, markers, reusable, safe_relative


class Asset(NamedTuple):
    source: str
    destination: str
    packs: str
    mode: str
    conflict: str
    placeholder_policy: str
    index_group: str
    description: str


class Field(NamedTuple):
    token: str
    required: str
    packs: str
    profiles: str
    default: str
    tbd: str
    description: str


def require(condition, message):
    if not condition:
        raise Problem(message, 4)


def source_bytes(root, name):
    path = root / name
    info = inspect_path(path, root, 4)
    require(info and stat.S_ISREG(info.st_mode), f"Missing or non-file source: {name}")
    return path.read_bytes()


def rows(root, name, columns):
    path = f"scaffold/{name}.tsv"
    lines = source_bytes(root, path).decode("utf-8-sig").splitlines()
    require(lines and lines[0].split("\t") == list(columns), f"Invalid header in {path}")
    require(len(lines) > 1, f"No entries in {path}")
    seen = set()
    for number, line in enumerate(lines[1:], 2):
        fields = line.split("\t")
        loc = f"{path}:{number}"
        require(len(fields) == len(columns), f"Expected {len(columns)} columns at {loc}")
        identifier = fields[1 if name == "files" else 0]
        require(identifier.casefold() not in seen, f"Duplicate {identifier!r} at {loc}")
        seen.add(identifier.casefold())
        yield fields, loc


def members(value, allowed, loc, wildcard=False):
    if wildcard and value in ("", "*"):
        return set(allowed)
    names = value.split(";")
    require(len(set(names)) == len(names), f"Duplicate member in {value!r} at {loc}")
    for name in names:
        require(name in allowed, f"Unknown member {name!r} at {loc}")
    return set(names)


def named_rows(root, name, columns):
    table = {}
    for (key, values, description), loc in rows(root, name, columns):
        require(NAME.fullmatch(key), f"Invalid name {key!r} at {loc}")
        table[key] = (values, description)
    return table


def names(entries):
    return {s.strip().lower() for entry in entries for s in re.split("[,;]", entry) if s.strip()}


class Manifest:
    def __init__(self, root):
        self.root = Path(root)
        try:
            self._load()
        except (UnicodeError, OSError) as error:
            raise Problem(f"Invalid scaffold: {error}", 4) from error

    def _load(self):
        self.version = source_bytes(self.root, "scaffold/VERSION").decode("utf-8-sig").rstrip("\r\n")
        require(VERSION.fullmatch(self.version), "Invalid scaffold/VERSION")
        self.profiles = named_rows(self.root, "profiles", ("profile", "packs", "description"))
        self.packs = named_rows(self.root, "packs", ("pack", "requires", "description"))
        require("core" in self.packs, "Missing core pack")
        self.dependencies = {
            k: members(v, self.packs, "packs.tsv " + k) if v else set() for k, (v, _) in self.packs.items()
        }
        self.defaults = {k: members(v, self.packs, "profiles.tsv " + k) for k, (v, _) in self.profiles.items()}
        self.closure = {}
        for name in self.packs:
            self._expand(name, ())
        self.fields = {}
        for values, loc in rows(self.root, "placeholders", Field._fields):
            field = Field(*values)
            match = TOKEN.fullmatch(field.token)
            require(match and KEY.fullmatch(match[1]), f"Invalid token {field.token} at {loc}")
            require(field.required in ("true", "false"), f"Invalid required flag at {loc}")
            members(field.packs, self.packs, loc, True)
            members(field.profiles, self.profiles, loc, True)
            self.fields[match[1]] = field
        self.assets = {}
        for values, loc in rows(self.root, "files", Asset._fields):
            row = Asset(*values)
            require(safe_relative(row.source) and safe_relative(row.destination), f"Unsafe path at {loc}")
            members(row.packs, self.packs, loc)
            require(row.conflict in ("fail", "preserve"), f"Invalid conflict policy at {loc}")
            require(
                (row.mode, row.placeholder_policy)
                in {("copy", "none"), ("copy", "preserve-template"), ("render", "replace")},
                f"Inconsistent mode and placeholder policy at {loc}",
            )
            if row.placeholder_policy == "preserve-template":
                require(reusable(row.destination), f"Unauthorized template destination at {loc}")
            self.assets[row.destination] = row
        destinations = {path.casefold() for path in self.assets}
        for path in self.assets:
            for parent in Path(path).parents:
                require(parent.as_posix().casefold() not in destinations, f"File used as directory: {path}")

    def _expand(self, name, trail):
        if name in self.closure:
            return self.closure[name]
        require(name not in trail, "Pack dependency cycle: " + " -> ".join((*trail, name)))
        result = {name}
        for required in sorted(self.dependencies[name]):
            result.update(self._expand(required, (*trail, name)))
        self.closure[name] = result
        return result

    def select(self, profiles, include, exclude):
        unknown = (profiles - self.profiles.keys()) | ((include | exclude) - self.packs.keys())
        if unknown:
            raise Problem("Unknown profile or pack: " + ", ".join(sorted(unknown)))
        if "core" in exclude or include & exclude:
            raise Problem("Cannot exclude core or an explicitly included pack.")
        roots = {"core"} | include
        for name in profiles:
            roots.update(self.defaults[name] - exclude)
        selected = set()
        for name in sorted(roots):
            conflict = self.closure[name] & exclude
            if conflict:
                raise Problem(f"Pack '{name}' requires excluded pack '{min(conflict)}'.")
            selected.update(self.closure[name])
        return selected

    def read(self, profiles, packs, examples=False):
        """Freeze selected inputs. Field discovery and rendering use exactly this text."""
        sources = {}
        uses = defaultdict(set)
        for path, row in sorted(self.assets.items()):
            if packs.isdisjoint(row.packs.split(";")):
                continue
            try:
                data = source_bytes(self.root, row.source)
                if row.mode == "render":
                    data = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
                    if not examples:
                        data, appendix, _ = data.partition("\n## 附录：填写示例\n")
                        if appendix and data.rstrip().endswith("\n---"):
                            data = data.rstrip()
                            data = data[:-4].rstrip()
                    for line, error, token in markers(data, path, allow=True):
                        raise Problem(f"{row.source}:{line}: {error} {token}", 4)
                    for match in TOKEN.finditer(data):
                        uses[match[1]].add(path)
                sources[path] = data
            except (OSError, UnicodeError) as error:
                raise Problem(f"Invalid template {row.source}: {error}", 4) from error
        require(sources, "No files for the selected profiles and packs.")
        fields = {}
        for key, paths in sorted(uses.items()):
            if key in self.fields:
                field = self.fields[key]
                enabled = members(field.packs, self.packs, key, True)
                active = members(field.profiles, self.profiles, key, True)
                if enabled.isdisjoint(packs) or (profiles and active.isdisjoint(profiles)):
                    raise Problem(f"Inactive field {key} referenced by {min(paths)}", 4)
            else:
                groups = {group for p in paths for group in self.assets[p].packs.split(";") if group in packs}
                field = Field(
                    "{{" + key + "}}",
                    "false",
                    ";".join(sorted(groups)),
                    "*",
                    "",
                    "",
                    "正文 · " + ", ".join(sorted(paths)),
                )
            fields[key] = field
        return sources, fields
