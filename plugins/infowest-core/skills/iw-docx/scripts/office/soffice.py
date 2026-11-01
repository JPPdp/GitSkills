"""
Helper for running LibreOffice (soffice) on a normal desktop machine.

Usage:
    from office.soffice import run_soffice

    result = run_soffice(["--headless", "--convert-to", "pdf", "input.docx"])

run_soffice resolves the soffice binary via PATH, falling back to the known
install locations on macOS and Windows, and runs the conversion under a private
temporary user profile so it works even when LibreOffice is already open.
get_soffice_env() stays public for callers that build their own argv; it is a
plain copy of the environment (no sandbox shims).
"""

import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

# Platform-known install paths, tried in order when soffice is not on PATH.
_FALLBACK_PATHS = {
    "darwin": ["/Applications/LibreOffice.app/Contents/MacOS/soffice"],
    "win32": [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ],
}


def find_soffice() -> str:
    binary = shutil.which("soffice") or shutil.which("soffice.exe")
    if binary:
        return binary
    for candidate in _FALLBACK_PATHS.get(sys.platform, []):
        if Path(candidate).is_file():
            return candidate
    raise RuntimeError(
        "LibreOffice (soffice) not found — install it or add it to PATH"
    )


def get_soffice_env() -> dict:
    return os.environ.copy()


def run_soffice(args: Iterable[str], **kwargs) -> subprocess.CompletedProcess:
    args = list(args)
    binary = find_soffice()
    with contextlib.ExitStack() as stack:
        if not any(str(a).startswith("-env:UserInstallation") for a in args):
            profile = stack.enter_context(
                tempfile.TemporaryDirectory(prefix="lo_profile_", ignore_cleanup_errors=True)
            )
            args = [f"-env:UserInstallation={Path(profile).as_uri()}"] + args
        return subprocess.run([binary] + args, env=get_soffice_env(), **kwargs)


if __name__ == "__main__":
    result = run_soffice(sys.argv[1:])
    sys.exit(result.returncode)
