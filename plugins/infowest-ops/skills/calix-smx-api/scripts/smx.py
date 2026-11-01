#!/usr/bin/env python3
"""smx.py — minimal Calix SMx NBI CLI for ad-hoc queries.

Multi-instance: InfoWest's and Fiber Fast Homes' instances are built in (INSTANCES below).
Credentials come from env vars named SMX_<SLUG>_USER and SMX_<SLUG>_PASS
(slug uppercased) — a normal SMx user account, sent as HTTP Basic auth.
SMX_<SLUG>_URL overrides a built-in base URL or adds a new instance.
Pass --instance <slug>, or set SMX_DEFAULT_INSTANCE=<slug>.

Examples:
    smx.py instances                                    # list configured instances
    smx.py get /ont/searchall --params filter=object.serialNumber=ABCD1234
    smx.py get /ems/service --params device-name=OLT-NAME ont-id=123 --all
    smx.py get /fault/alarm --params filter=ont-id=123
    smx.py put /config/device/OLT-NAME/ont/reset --params ont-id=123 forced=true
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request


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


_load_infowest_env()

# Not secrets, so they ship with the skill; credentials stay in the env file.
INSTANCES: dict[str, dict] = {
    "main": {
        "base_url": "https://smx.infowest.com:18443/rest/v1",
        "env": "prod",
        "description": "InfoWest production SMx — all live AXOS OLTs and customer ONTs",
    },
    "ffh": {
        "base_url": "https://172.20.20.6:18443/rest/v1",
        "env": "prod",
        "description": "Fiber Fast Homes production SMx — separate tenant with its own users; FFH's Calix OLTs and ONTs only",
    },
    "dev": {
        "base_url": "https://smx.infowest.dev:18443/rest/v1",
        "env": "dev",
        "description": "Dev/staging SMx — safe for API experiments; not reachable from every network segment",
    },
}


class SmxError(RuntimeError):
    pass


def load_instances() -> dict[str, dict]:
    """Built-in instances, with SMX_<SLUG>_URL overriding or adding base URLs."""
    instances = {slug: dict(cfg) for slug, cfg in INSTANCES.items()}
    for key, val in os.environ.items():
        if key.startswith("SMX_") and key.endswith("_URL") and len(key) > 8 and val:
            slug = key[4:-4].lower().replace("_", "-")
            instances.setdefault(slug, {})["base_url"] = val
    return instances


def resolve_instance(args: argparse.Namespace) -> tuple[str, str, str]:
    """Return (base_url, user, password) for the chosen instance."""
    instances = load_instances()
    names = ", ".join(sorted(instances))
    slug = args.instance or os.environ.get("SMX_DEFAULT_INSTANCE")
    if not slug:
        raise SmxError(f"--instance required (or set SMX_DEFAULT_INSTANCE). Known: {names}")
    if slug not in instances:
        raise SmxError(f"unknown instance {slug!r}. Known: {names} (add one with SMX_<SLUG>_URL)")

    base = instances[slug]["base_url"]
    env_slug = slug.upper().replace("-", "_")
    user = os.environ.get(f"SMX_{env_slug}_USER")
    pw = os.environ.get(f"SMX_{env_slug}_PASS")
    missing = [
        n for n, v in ((f"SMX_{env_slug}_USER", user), (f"SMX_{env_slug}_PASS", pw)) if not v
    ]
    if missing:
        raise SmxError(f"missing credentials for instance {slug!r}: {', '.join(missing)}")
    return base, user, pw  # type: ignore[return-value]


class Client:
    def __init__(self, base_url: str, user: str, password: str, *, insecure: bool = False, timeout: float = 60.0):
        # base_url should end at /rest/v1 (with or without trailing slash)
        self.base_url = base_url.rstrip("/")
        creds = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.auth = f"Basic {creds}"
        self.timeout = timeout
        self.ctx = ssl.create_default_context()
        if insecure:
            self.ctx.check_hostname = False
            self.ctx.verify_mode = ssl.CERT_NONE

    def _api_url(self, path: str) -> str:
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"

    def request(self, method: str, path: str, *, params: dict | None = None, body: dict | None = None):
        url = self._api_url(path)
        if params:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{urllib.parse.urlencode(params, doseq=True)}"
        headers = {"Authorization": self.auth, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            body_text = e.read().decode(errors="replace")
            raise SmxError(f"{method.upper()} {path} failed: {e.code} {e.reason}\n{body_text}") from None
        except urllib.error.URLError as e:
            raise SmxError(f"{method.upper()} {path} failed: {e.reason}") from None
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise SmxError(f"Non-JSON response from {method.upper()} {path}:\n{raw[:500].decode(errors='replace')}")

    def paginate(self, path: str, *, params: dict | None = None, page_size: int = 100):
        """SMx list endpoints take offset/limit and return a bare JSON array.

        Pages until a short page comes back. Endpoints that return an object
        instead of an array are returned as-is (pagination doesn't apply).
        """
        out: list = []
        params = dict(params or {})
        limit = int(params.pop("limit", page_size))
        offset = int(params.pop("offset", 0))
        while True:
            page = self.request("GET", path, params={**params, "offset": offset, "limit": limit})
            if not isinstance(page, list):
                if not out:
                    return page
                print(f"warning: page at offset {offset} was not a list; stopped at {len(out)} rows, "
                      f"more may exist", file=sys.stderr)
                break
            out.extend(page)
            if len(page) < limit:
                break
            offset += limit
        # Unsorted ont/searchall reorders between requests, so pages overlap and
        # rows go missing (FFH and main, 2026-11-11). Warn rather than return a silently short list.
        # Whole-row equality is exact for searchall (config-only rows); an endpoint that
        # legitimately returns identical rows would warn falsely.
        unique = {json.dumps(r, sort_keys=True) for r in out}
        if len(unique) < len(out):
            print(f"warning: {len(out) - len(unique)} of {len(out)} rows repeat across pages; "
                  f"results are incomplete. Narrow with a filter (e.g. one OLT) and raise --page-size "
                  f"so it fits one page.",
                  file=sys.stderr)
        return out


def parse_kv_list(items: list[str]) -> dict:
    out: dict = {}
    for raw in items or []:
        if "=" not in raw:
            raise SmxError(f"--params expects key=value, got: {raw!r}")
        k, v = raw.split("=", 1)
        out[k] = v
    return out


def cmd_instances(_args: argparse.Namespace) -> int:
    instances = load_instances()
    default = os.environ.get("SMX_DEFAULT_INSTANCE", "")
    if default:
        print(f"Default instance: {default}")
    print()
    for slug in sorted(instances):
        cfg = instances[slug]
        env_slug = slug.upper().replace("-", "_")
        has_user = bool(os.environ.get(f"SMX_{env_slug}_USER"))
        has_pass = bool(os.environ.get(f"SMX_{env_slug}_PASS"))
        creds = "credentials set" if has_user and has_pass else "credentials MISSING"
        env_marker = f" [{cfg.get('env')}]" if cfg.get("env") else ""
        print(f"  {slug}{env_marker}")
        print(f"    url:         {cfg.get('base_url', '?')}")
        if cfg.get("description"):
            print(f"    description: {cfg['description']}")
        print(f"    env vars:    SMX_{env_slug}_USER, SMX_{env_slug}_PASS ({creds})")
        print()
    return 0


def cmd_api(args: argparse.Namespace) -> int:
    base, user, pw = resolve_instance(args)
    params = parse_kv_list(args.params)
    body = None
    if args.data:
        if args.data.startswith("@"):
            with open(args.data[1:], encoding="utf-8") as f:
                body = json.load(f)
        else:
            body = json.loads(args.data)

    client = Client(base, user, pw, insecure=args.insecure, timeout=args.timeout)

    if args.all:
        if args.method != "get":
            raise SmxError("--all only applies to GET")
        if body is not None:
            raise SmxError("--data can't be combined with --all")
        result = client.paginate(args.path, params=params, page_size=args.page_size)
    else:
        result = client.request(args.method, args.path, params=params, body=body)

    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="smx", description="Calix SMx multi-instance NBI CLI")
    sub = p.add_subparsers(dest="command")

    p_inst = sub.add_parser("instances", help="list configured SMx instances")
    p_inst.set_defaults(func=cmd_instances)

    for method in ("get", "post", "put", "delete"):
        sp = sub.add_parser(method, help=f"HTTP {method.upper()}")
        sp.add_argument("path", help="API path relative to /rest/v1, e.g. /ont/searchall")
        sp.add_argument("--instance", help="instance slug, see `smx.py instances` (or set SMX_DEFAULT_INSTANCE)")
        sp.add_argument("--params", nargs="*", default=[], help="query params as key=value")
        sp.add_argument("--data", help="JSON request body (string or @file.json)")
        sp.add_argument("--all", action="store_true", help="auto-paginate GET list responses (offset/limit)")
        sp.add_argument("--page-size", type=int, default=100, help="page size for --all (default 100)")
        sp.add_argument("--insecure", action="store_true", help="disable TLS verification (SMx ships a self-signed cert)")
        sp.add_argument("--timeout", type=float, default=60.0)
        sp.add_argument("--output", "-o", help="write JSON to this file instead of stdout")
        sp.set_defaults(func=cmd_api, method=method)

    args = p.parse_args(argv)
    if not args.command:
        p.print_help()
        return 2
    try:
        return args.func(args)
    except SmxError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
