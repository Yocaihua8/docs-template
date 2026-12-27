"""End-to-end CLI timings, including process startup. No dependencies or persistent fixtures."""

import argparse
import csv
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def prefix(engine):
    if engine == "python":
        return [sys.executable, "-BEsS", "-X", "utf8"], ".py"
    if engine == "powershell":
        return ["pwsh", "-NoProfile", "-File"], ".ps1"
    git_bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe"
    exe = str(git_bash) if os.name == "nt" and git_bash.is_file() else "bash"
    return [exe, "--noprofile", "--norc"], ".sh"


def sample(engine, task, directory, iteration):
    launcher, suffix = prefix(engine)
    if task == "index":
        entry, args = "check-docs-consistency", []
    elif task.startswith("links-"):
        entry, args = "check-doc-links", [(directory / task).as_posix()]
    else:
        entry = "init-docs"
        target = directory / f"{engine}-{task}-{iteration}"
        profile = "personal" if task == "personal" else "commercial,open-source"
        keys = ("Target", "Profile", "Owner", "Date", "ProjectName")
        flags = (
            ["-" + k for k in keys]
            if engine == "powershell"
            else ["--target", "--profile", "--owner", "--date", "--project-name"]
        )
        args = []
        for key, value in zip(flags, (target.as_posix(), profile, "维护者", "2026-07-10", "跨平台示例")):
            args.extend((key, value))
    command = [*launcher, f"scripts/{entry}{suffix}", *args]
    start = time.perf_counter()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=400)
    elapsed = time.perf_counter() - start
    if result.returncode:
        raise RuntimeError((result.stdout + result.stderr).decode("utf8", "replace")[-500:])
    if entry == "init-docs":
        with (target / ".docs-template/state.tsv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream, delimiter="\t"))
        actual = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
        expected = {row["destination"] for row in rows} | {".docs-template/state.tsv"}
        if not rows or actual != expected or len(rows) + 1 != len(actual):
            raise RuntimeError("Incomplete or duplicate benchmark output")
    elif task.startswith("links-"):
        count = task.split("-")[1]
        if f" {count} references)".encode() not in result.stdout:
            raise RuntimeError("Incomplete reference scan")
    return round(elapsed, 4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--runner", action="append", choices=("bash", "powershell", "python"))
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    runners = args.runner or ["bash", "powershell", "python"]
    for engine in runners:
        if not shutil.which(prefix(engine)[0][0]):
            parser.error(f"{engine} is unavailable, select an installed --runner")
    with tempfile.TemporaryDirectory(prefix="docs-bench-") as temporary:
        directory = Path(temporary).resolve()
        for n in (1, 64):
            dest = directory / f"links-{n}"
            dest.mkdir()
            guide = "# Start\n" + "".join(f"## Section {i}\n" for i in range(1, 17))
            links = "# Link test\n" + "".join(f"[see](Guide.md#section-{i % 16 + 1})\n" for i in range(n))
            (dest / "Guide.md").write_text(guide, encoding="utf8")
            (dest / "README.md").write_text(links, encoding="utf8")
        for task in ("index", "links-1", "links-64", "personal", "composed"):
            for engine in runners:
                samples = [sample(engine, task, directory, i) for i in range(args.runs)]
                print(
                    json.dumps(dict(task=task, runner=engine, seconds=samples, median=statistics.median(samples))),
                    flush=True,
                )


if __name__ == "__main__":
    main()
