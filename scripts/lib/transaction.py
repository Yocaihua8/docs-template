"""Prepare a read-only plan. Only CREATE operations may publish a file."""

import os
import stat
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

from .doclib import STATE, Problem, inspect_path

EXCLUSIVE_RENAME = os.name == "nt"


class Output(NamedTuple):
    path: Path
    data: bytes
    action: str
    reason: str = ""


def target_path(value, repository):
    if not value.strip() or any(ord(c) < 32 for c in value):
        raise Problem("Invalid target directory.")
    try:
        path = Path(value).expanduser()
    except RuntimeError as error:
        raise Problem(f"Cannot resolve target: {value}") from error
    if path.drive and not path.is_absolute():
        raise Problem(f"Use an absolute drive path: {path}")
    # Normalizing link/../x first would hide an existing linked ancestor.
    try:
        if ".." in path.parts:
            inspect_path(Path.cwd() / path)
        path = Path(os.path.abspath(path))
        inspect_path(path)
    except NotADirectoryError as error:
        raise Problem(f"Target parent is not a directory: {error}") from error
    if any(part.lower() in (".git", ".docs-template") for part in path.parts):
        raise Problem("Target cannot be inside Git or template metadata.")
    if path == path.parent or path == repository or repository in path.parents or path in repository.parents:
        raise Problem("Target cannot be a filesystem root, the template repository, its ancestor or its child.")
    if not path.parent.is_dir() or (path.exists() and not path.is_dir()):
        raise Problem(f"Target must be a directory with an existing parent: {path}")
    return path


def case_collision(root, relative, directories):
    """Keep plans portable across case-sensitive and case-insensitive checkouts."""
    folder = root
    for part in relative.split("/"):
        if folder not in directories:
            entries = {}
            if folder.is_dir():
                for name in os.listdir(folder):
                    entries.setdefault(name.casefold(), []).append(name)
            directories[folder] = entries
        actual = directories[folder].get(part.casefold())
        if not actual:
            break
        if actual != [part]:
            return sorted(actual)
        folder /= part
    return []


def plan_file(root, relative, data, policy="fail", directories=None):
    path = root / relative
    try:
        info = inspect_path(path, root.parent)
    except NotADirectoryError:
        return Output(path, data, "CONFLICT", "parent is not a directory")
    variants = case_collision(root, relative, {} if directories is None else directories)
    if variants:
        if len(variants) == 1 and policy == "preserve" and path.parent == root and path.suffix == ".md":
            actual = root / variants[0]
            info = inspect_path(actual, root.parent)
            if info and stat.S_ISREG(info.st_mode):
                return Output(actual, data, "PRESERVE")
        return Output(path, data, "CONFLICT", "case mismatch: " + ", ".join(variants))
    if info is None:
        return Output(path, data, "CREATE")
    if stat.S_ISREG(info.st_mode):
        if info.st_size == len(data) and path.read_bytes() == data:
            return Output(path, data, "UNCHANGED")
        if policy == "preserve":
            return Output(path, data, "PRESERVE")
        return Output(path, data, "CONFLICT", "different content")
    return Output(path, data, "CONFLICT", "not a regular file")


def ensure_parents(folder, boundary, directories):
    missing = []
    while folder != boundary and not folder.exists():
        missing.append(folder)
        folder = folder.parent
    inspect_path(folder)
    for path in reversed(missing):
        path.mkdir()
        directories.append((path, path.lstat()))


def publish(output, created):
    """Stage beside the destination. A racing writer must never be replaced."""
    path, data = output.path, output.data
    inspect_path(path)
    staged = path.with_name(".docs-init-" + uuid.uuid4().hex)
    identity = None
    try:
        with staged.open("xb") as stream:
            identity = os.fstat(stream.fileno())
            stream.write(data)
        info = inspect_path(staged)
        if not info or not os.path.samestat(identity, info) or info.st_size != len(data):
            raise Problem(f"Staged file changed before publication: {path}", 3)
        if EXCLUSIVE_RENAME:
            # On Windows os.rename fails if the destination already exists.
            os.rename(staged, path)
        else:
            os.link(staged, path)
        created.append((output, identity))
    finally:
        if identity is not None:
            info = inspect_path(staged)
            if info and os.path.samestat(info, identity):
                staged.unlink()


def rollback(created, directories):
    # Never remove a different writer's replacement, modified file or nonempty tree.
    for item, identity in reversed(directories + created):
        path = item.path if isinstance(item, Output) else item
        try:
            info = inspect_path(path)
            if not info:
                continue
            if not os.path.samestat(identity, info):
                raise Problem("replaced after creation")
            if isinstance(item, Output):
                if not stat.S_ISREG(info.st_mode) or info.st_size != len(item.data) or path.read_bytes() != item.data:
                    raise Problem("modified after creation")
                path.unlink()
            else:
                path.rmdir()
        except (OSError, Problem) as error:
            print(f"RETAINED {path}: {error}", file=sys.stderr)


@contextmanager
def writer(root):
    """Exclude a second publisher until rollback finishes, even after a stale preview."""
    new_root = []
    ensure_parents(root, root.parent, new_root)
    busy = f"Target busy: {root}. Retry after the other writer finishes."
    if os.name == "nt":
        # Windows deletes this exclusive file when the process closes or dies.
        try:
            try:
                fd = os.open(root / ".docs-init.lock", os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_TEMPORARY)
            except FileExistsError:
                raise Problem(busy, 3) from None
            try:
                yield
            finally:
                os.close(fd)
        except BaseException:
            rollback([], new_root)
            raise
    else:
        import fcntl

        # Lock the directory inode itself. A named lock unlinked on exit could
        # split waiting processes between an old inode and a newly created one.
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Problem(busy, 3) from None
            if not root.exists() or not os.path.samestat(os.fstat(fd), root.lstat()):
                raise Problem(busy, 3)
            try:
                yield
            except BaseException:
                rollback([], new_root)
                raise
        finally:
            os.close(fd)


def publish_plan(root, outputs, marker):
    directories, created = [], []
    try:
        for name, out in outputs.items():
            if name == marker:
                continue
            if out.action == "CREATE":
                ensure_parents(out.path.parent, root, directories)
                publish(out, created)
        spelling = {}
        for name, out in outputs.items():
            if name == marker and out.action == "CREATE":
                continue
            current = plan_file(root, name, out.data, "preserve", spelling)
            expected = "PRESERVE" if out.action == "PRESERVE" else "UNCHANGED"
            if current.action != expected or current.path.name != out.path.name:
                raise Problem(f"Target changed after preflight: {name}", 3)
        state = outputs[marker]
        if state.action == "CREATE":
            ensure_parents(state.path.parent, root, directories)
            publish(state, created)
    except BaseException:
        rollback(created, directories)
        raise


def apply(root, outputs, marker=STATE):
    """Publish the entry point last, after verifying the full managed set on disk."""
    if any(out.action == "CONFLICT" for out in outputs.values()):
        raise Problem("Unresolved conflicts in write plan.", 3)
    if not any(out.action == "CREATE" for out in outputs.values()):
        return
    try:
        with writer(root):
            publish_plan(root, outputs, marker)
    except FileExistsError as error:
        raise Problem(f"Target changed after preflight: {error.filename}", 3) from error
