"""Plumbing shared by traps.py and netlogs.py: env loading, quoting, and running ES|QL
through the `elastic` CLI. Not a command; import it from a script in this directory."""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import shutil
import subprocess
import sys
from typing import Callable

SEVERITIES = ["emergency", "alert", "critical", "error", "warning", "notice", "info", "debug"]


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


def esql_str(value: str) -> str:
    """Quote a value as an ES|QL string literal."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def ip_type(field: str) -> Callable[[str], str]:
    """argparse type: a normalized IP address; `field` names where the stream keys senders."""
    def parse(value: str) -> str:
        try:
            return str(ipaddress.ip_address(value))
        except ValueError:
            raise argparse.ArgumentTypeError(f"not an IP address: {value!r} (the stream keys "
                                             f"on the sender's IP in {field})")
    return parse


def positive_int(value: str) -> int:
    """argparse type: an integer of 1 or more."""
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more: {value}")
    return n


def non_negative_int(value: str) -> int:
    """argparse type: an integer of 0 or more."""
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError(f"must be 0 or more: {value}")
    return n


def limit(args: argparse.Namespace, default: int = 50) -> int:
    """The row cap: --limit, else the default."""
    return args.limit if args.limit is not None else default


def run(query: str, args: argparse.Namespace) -> int:
    """Print the query (--dry-run) or run it and pass the CLI's output through."""
    if args.dry_run:
        print(query)
        return 0
    rc, out, err = invoke(query, args, args.format)
    sys.stdout.write(out)
    if err:
        sys.stderr.write(err + "\n")
    return rc


def query_rows(query: str, args: argparse.Namespace) -> list[dict] | None:
    """Run a query and return rows as dicts, for subcommands that post-process in Python.

    Returns None after printing the error (or the query, with --dry-run)."""
    if args.dry_run:
        print(query)
        return None
    rc, out, err = invoke(query, args, "json")
    if err:
        sys.stderr.write(err + "\n")
    if rc != 0:
        return None
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        sys.stderr.write(f"error: the elastic CLI did not return JSON: {out[:200]!r}\n")
        return None
    names = [c["name"] for c in data.get("columns", [])]
    return [dict(zip(names, row)) for row in data.get("values", [])]


def invoke(query: str, args: argparse.Namespace, fmt: str) -> tuple[int, str, str]:
    """Run one ES|QL query through the elastic CLI; returns (rc, stdout, stderr with hints)."""
    exe = shutil.which("elastic")
    if not exe:
        sys.exit("error: the `elastic` CLI is not on PATH. Install it with "
                 "`npm install -g @elastic/cli` and add a context (see SKILL.md, Setup).")
    env = dict(os.environ)
    ca = os.environ.get("ELASTIC_CA_BUNDLE")
    if ca and not env.get("NODE_EXTRA_CA_CERTS"):
        # The env loader doesn't expand ~, and Node only warns about an unreadable CA file,
        # which then surfaces as a misleading `fetch failed`.
        ca = os.path.expanduser(ca)
        if not os.path.isfile(ca):
            sys.exit(f"error: ELASTIC_CA_BUNDLE is not a readable file: {ca}")
        env["NODE_EXTRA_CA_CERTS"] = ca
    cmd = [exe]
    context = args.context or os.environ.get("ELASTIC_CONTEXT")
    if context:
        cmd += ["--use-context", context]
    cmd += ["es", "esql", "query", "--format", fmt, "--query", query]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8",
                          # The CLI reads a request body from a non-TTY stdin, which would
                          # swallow the rest of a heredoc or piped script.
                          stdin=subprocess.DEVNULL)
    err = proc.stderr.strip()
    if proc.returncode != 0 or err.startswith("Error"):
        if "fetch failed" in err:
            err += ("\nhint: `fetch failed` is network or TLS, not auth. Check that port 9200 is "
                    "reachable, then that NODE_EXTRA_CA_CERTS (or ELASTIC_CA_BUNDLE in the "
                    "InfoWest env file) points at the cluster's HTTP CA.")
        elif "security_exception" in err:
            err += ("\nhint: the API key lacks a privilege. Querying needs `read` on "
                    "logs-infowest.*; index listing and mappings also need `view_index_metadata`, "
                    "and `elastic es info` needs cluster `monitor`.")
        return proc.returncode or 1, proc.stdout, err
    return 0, proc.stdout, err
