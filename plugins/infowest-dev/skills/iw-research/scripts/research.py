#!/usr/bin/env python3
"""Read-only CLI for InfoWest's private `research` group on git.infowest.dev.

Lists the research repos, searches their files, prints a file, lists generic
packages (large files) and group issues, or clones a repo over SSH. Nothing is
written to GitLab.

Auth is a GitLab token with read_api scope, sent as a Bearer token (works for
personal access tokens and glab's OAuth login alike). It comes from
IW_GITLAB_TOKEN (may live in ~/.config/infowest/.env, the shared InfoWest env
file), else from glab's own login for the host (`glab config get token`). The
token is never printed. A 404 means the user lacks access to the group or repo.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_HOST = "git.infowest.dev"
DEFAULT_GROUP = "research"
ENV_TOKEN = "IW_GITLAB_TOKEN"


class ResearchError(Exception):
    pass


def _load_infowest_env() -> None:
    """Load KEY=VALUE lines from the shared InfoWest env file into os.environ.

    Already-set environment variables win. Path: $INFOWEST_ENV, else
    $XDG_CONFIG_HOME/infowest/.env, else ~/.config/infowest/.env.
    """
    path = os.environ.get("INFOWEST_ENV") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
        "infowest", ".env")
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, _, value = line.partition("=")
                os.environ.setdefault(name.strip(), value.strip().strip("'\""))
    except OSError:
        pass


def _token(host: str) -> str:
    token = os.environ.get(ENV_TOKEN, "").strip()
    if token:
        return token
    glab = shutil.which("glab")
    if glab:
        try:
            out = subprocess.run([glab, "config", "get", "token", "--host", host],
                                 capture_output=True, text=True, encoding="utf-8",
                                 timeout=15, check=False)
            token = out.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            token = ""
    if not token:
        raise ResearchError(
            f"no GitLab token: set {ENV_TOKEN} (read_api scope) in ~/.config/infowest/.env, "
            f"or run `glab auth login --hostname {host}`")
    return token


# --- client ------------------------------------------------------------------

class Client:
    def __init__(self, host: str, token: str, timeout: int = 60) -> None:
        self.base = f"https://{host}/api/v4/"
        self.host = host
        self._token = token
        self.timeout = timeout

    def _get(self, path: str, params: dict[str, Any] | None = None) -> tuple[bytes, Any]:
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        # Bearer, not PRIVATE-TOKEN: glab's browser login stores an OAuth token,
        # which GitLab rejects in PRIVATE-TOKEN.
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self._token}"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read(), resp.headers
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                raise ResearchError(f"HTTP 401: token rejected (check {ENV_TOKEN} or glab login)") from None
            if exc.code == 403:
                raise ResearchError(
                    f"HTTP 403 for {path}: token lacks read_api scope, or no access") from None
            if exc.code == 404:
                raise ResearchError(
                    f"HTTP 404 for {path}: no access, or it does not exist") from None
            raise ResearchError(f"HTTP {exc.code} for {path}") from None
        except urllib.error.URLError as exc:
            raise ResearchError(f"cannot reach {self.host}: {exc.reason}") from None
        except OSError as exc:  # read timeout mid-body, connection reset
            raise ResearchError(f"{self.host}: {exc}") from None

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return _json(self._get(path, params)[0], path)

    def raw(self, path: str, params: dict[str, Any] | None = None) -> bytes:
        return self._get(path, params)[0]

    def paged(self, path: str, params: dict[str, Any] | None = None) -> list[Any]:
        params = dict(params or {}, per_page=100)
        out: list[Any] = []
        page = 1
        while True:
            params["page"] = page
            body, headers = self._get(path, params)
            out.extend(_json(body, path))
            nxt = headers.get("X-Next-Page", "")
            if not nxt:
                return out
            page = int(nxt)


def _json(body: bytes, path: str) -> Any:
    try:
        return json.loads(body)
    except ValueError:
        raise ResearchError(f"non-JSON reply for {path} (sign-in page or proxy?)") from None


def q(value: str) -> str:
    return urllib.parse.quote(value, safe="")


# --- commands ----------------------------------------------------------------

def projects(c: Client, group: str) -> list[dict[str, Any]]:
    # Direct children only: every other command addresses a repo as <group>/<path>.
    rows = c.paged(f"groups/{q(group)}/projects", {"archived": "false"})
    return sorted(rows, key=lambda p: p["path"])


def cmd_list(c: Client, a: argparse.Namespace) -> None:
    for p in projects(c, a.group):
        print(f"{p['path']}\t{(p.get('last_activity_at') or '')[:10]}\t{p.get('description') or ''}")


def cmd_search(c: Client, a: argparse.Namespace) -> None:
    repos = [a.repo] if a.repo else [p["path"] for p in projects(c, a.group)]
    needle = a.terms.split()[0].lower() if a.terms.split() else ""
    seen: set[tuple[str, str, int]] = set()
    failed = 0
    # Group-level blob search needs GitLab advanced search, which this instance
    # lacks, so search each project's default branch in turn.
    for repo in repos:
        try:
            rows = c.paged(f"projects/{q(a.group + '/' + repo)}/search",
                           {"scope": "blobs", "search": a.terms})
        except ResearchError as exc:
            if a.repo:
                raise
            print(f"warning: {repo}: {exc}", file=sys.stderr)
            failed += 1
            continue
        for r in rows:
            lines = (r.get("data") or "").split("\n")
            start = r.get("startline", 1)
            # A chunk can hold several matches; print each line once.
            for i, ln in enumerate(lines):
                key = (repo, r["path"], start + i)
                if needle in ln.lower() and key not in seen:
                    seen.add(key)
                    print(f"{repo}:{r['path']}:{start + i}: {ln[:160]}")
    if failed == len(repos):
        raise ResearchError("every repo search failed (see warnings)")
    if not seen:
        print("no matches (search matches exact words; try one distinctive term)", file=sys.stderr)


def cmd_tree(c: Client, a: argparse.Namespace) -> None:
    params = {"recursive": "true"}
    if a.path:
        params["path"] = a.path
    for item in c.paged(f"projects/{q(a.group + '/' + a.repo)}/repository/tree", params):
        if item.get("type") == "blob":
            print(item["path"])


def cmd_read(c: Client, a: argparse.Namespace) -> None:
    pid = q(a.group + "/" + a.repo)
    ref = c.get(f"projects/{pid}").get("default_branch") or "main"
    data = c.raw(f"projects/{pid}/repository/files/{q(a.path)}/raw", {"ref": ref})
    sys.stdout.buffer.write(data)
    sys.stdout.flush()


def cmd_packages(c: Client, a: argparse.Namespace) -> None:
    pid = q(a.group + "/" + a.repo)
    base = f"{c.base}projects/{pid}/packages/generic"
    for p in c.paged(f"projects/{pid}/packages", {"package_type": "generic"}):
        for f in c.paged(f"projects/{pid}/packages/{p['id']}/package_files"):
            print(f"{p['name']}\t{p['version']}\t{f['size']}\t"
                  f"{base}/{q(p['name'])}/{q(p['version'])}/{q(f['file_name'])}")


def cmd_issues(c: Client, a: argparse.Namespace) -> None:
    for i in c.paged(f"groups/{q(a.group)}/issues", {"state": a.state}):
        print(f"{i['references']['full']}\t{','.join(i.get('labels') or [])}\t{i['title']}")


def cmd_clone(c: Client, a: argparse.Namespace) -> None:
    url = f"git@{c.host}:{a.group}/{a.repo}.git"
    try:
        rc = subprocess.run(["git", "clone", "--", url, a.dir], check=False).returncode
    except OSError as exc:
        raise ResearchError(f"cannot run git: {exc}") from None
    if rc:
        raise ResearchError(f"git clone exited {rc} (SSH key on {c.host}? access to {a.repo}?)")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="research.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", default=os.environ.get("RESEARCH_HOST", DEFAULT_HOST))
    ap.add_argument("--group", default=os.environ.get("RESEARCH_GROUP", DEFAULT_GROUP))
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="repos, last activity, one-line description").set_defaults(fn=cmd_list)

    s = sub.add_parser("search", help="search file contents in all repos, or one")
    s.add_argument("terms")
    s.add_argument("repo", nargs="?")
    s.set_defaults(fn=cmd_search)

    s = sub.add_parser("tree", help="files in a repo")
    s.add_argument("repo")
    s.add_argument("path", nargs="?")
    s.set_defaults(fn=cmd_tree)

    s = sub.add_parser("read", help="print one file from the default branch")
    s.add_argument("repo")
    s.add_argument("path")
    s.set_defaults(fn=cmd_read)

    s = sub.add_parser("packages", help="generic packages (large files) and their URLs")
    s.add_argument("repo")
    s.set_defaults(fn=cmd_packages)

    s = sub.add_parser("issues", help="research questions across the group")
    s.add_argument("state", nargs="?", default="opened", choices=["opened", "closed", "all"])
    s.set_defaults(fn=cmd_issues)

    s = sub.add_parser("clone", help="git clone a repo over SSH")
    s.add_argument("repo")
    s.add_argument("dir")
    s.set_defaults(fn=cmd_clone)
    return ap


def main(argv: list[str] | None = None) -> int:
    # Windows pipes default to cp1252, which can't encode every note character.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_infowest_env()
    a = build_parser().parse_args(argv)
    try:
        c = Client(a.host, "" if a.cmd == "clone" else _token(a.host))
        a.fn(c, a)
        sys.stdout.flush()  # surface a closed pipe here, not at interpreter exit
    except ResearchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        # Reader (e.g. `| head`) closed early; keep the exit-time flush quiet.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
