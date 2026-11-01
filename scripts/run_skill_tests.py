#!/usr/bin/env python3
"""Run every skill's bundled offline tests, as CI does.

Discovers tracked files named ``test_*.py`` or ``test_*.js`` under
``plugins/*/skills/*/`` through ``git ls-files``, so a skill that adds tests is
picked up without editing this script or the pipeline:

- Python: ``python -m unittest discover -s <dir> -p 'test_*.py'`` once per
  containing directory, so each skill's tests import its scripts from their
  own folder.
- Node: ``node --test <file>...`` per skill, with file paths (Node 24 treats a
  directory argument as a single test file and fails).

Tests must run offline with no credentials. The child environment points
INFOWEST_ENV at the null device so the shared env loader doesn't read your env
file (credentials already exported in your shell still pass through, so a
local pass doesn't prove a test is credential-free). A test that genuinely
needs network or a credential goes in SKIP with its reason instead of failing.

Exits non-zero if any group fails; the summary names the failing skills.
Usage: python3 scripts/run_skill_tests.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import PurePosixPath

# Repo-relative test file -> reason it can't run offline.
SKIP: dict[str, str] = {}


def tracked_tests(root: str) -> list[str]:
    """Return repo-relative paths of tracked test_*.py / test_*.js under plugins/*/skills/*/."""
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", "plugins/*/skills/*"],
        cwd=root, check=True, capture_output=True,
    ).stdout.decode("utf-8")  # git emits UTF-8 paths; don't rely on the locale (cp1252 on Windows)
    found = []
    for path in filter(None, out.split("\0")):
        name = PurePosixPath(path).name
        if name.startswith("test_") and name.endswith((".py", ".js")):
            found.append(path)
    return sorted(found)


def skill_of(path: str) -> str:
    """plugins/<pack>/skills/<skill>/... -> <pack>/<skill>."""
    parts = PurePosixPath(path).parts
    return f"{parts[1]}/{parts[3]}"


def python_cmd(directory: str, files: list[str], skipped: bool) -> list[str]:
    """unittest command for one directory's tests.

    discover is the default, but it would re-import a SKIPped sibling, so a
    directory with a skip runs its remaining test modules by name instead.
    """
    if not skipped:
        return [sys.executable, "-m", "unittest", "discover", "-s", directory, "-p", "test_*.py"]
    modules = [PurePosixPath(f).stem for f in files]
    return [sys.executable, "-m", "unittest", *modules]


def main() -> int:
    """Run every test group, print a summary, and return the exit status."""
    root = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], check=True, capture_output=True,
    ).stdout.decode("utf-8").strip()
    env = dict(os.environ, INFOWEST_ENV=os.devnull, PYTHONDONTWRITEBYTECODE="1")

    py_dirs: dict[str, list[str]] = defaultdict(list)
    py_skipped: set[str] = set()
    js_files: dict[str, list[str]] = defaultdict(list)
    for path in tracked_tests(root):
        directory = str(PurePosixPath(path).parent)
        if path in SKIP:
            print(f"SKIP {path}: {SKIP[path]}")
            if path.endswith(".py"):
                py_skipped.add(directory)
            continue
        if path.endswith(".py"):
            py_dirs[directory].append(path)
        else:
            js_files[skill_of(path)].append(path)

    if not py_dirs and not js_files:
        print("No bundled tests found.")
        return 0

    groups: list[tuple[str, list[str], str]] = []
    for d in sorted(py_dirs):
        cwd = os.path.join(root, d) if d in py_skipped else root
        groups.append((f"{skill_of(d)} (python, {d})", python_cmd(d, py_dirs[d], d in py_skipped), cwd))
    if js_files:
        node = shutil.which("node")
        if not node:
            print("FAIL: Node tests are present but `node` is not on PATH.")
            return 1
        for skill in sorted(js_files):
            groups.append((f"{skill} (node)", [node, "--test", *js_files[skill]], root))

    failed = []
    for label, cmd, cwd in groups:
        print(f"\n=== {label} ===", flush=True)
        if subprocess.run(cmd, cwd=cwd, env=env).returncode != 0:
            failed.append(label)

    print(f"\n{len(groups) - len(failed)}/{len(groups)} test groups passed.")
    for label in failed:
        print(f"FAILED: {label}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
