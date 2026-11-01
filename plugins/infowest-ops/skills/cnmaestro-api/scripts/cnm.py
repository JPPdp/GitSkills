#!/usr/bin/env python3
"""cnm.py — minimal cnMaestro X CLI for ad-hoc queries.

Multi-instance: InfoWest's instances are built in (INSTANCES below).
Credentials come from env vars named CNMAESTRO_<SLUG>_CLIENT_ID and
CNMAESTRO_<SLUG>_CLIENT_SECRET (slug uppercased). CNMAESTRO_<SLUG>_URL
overrides a built-in base URL or adds a new instance. Pass --instance <slug>,
or set CNMAESTRO_DEFAULT_INSTANCE=<slug>.

Examples:
    cnm.py instances                                # list configured instances
    cnm.py get /devices --instance main --params type=pmp
    cnm.py get /networks --instance cnwave60 --all
    cnm.py get "/devices?network=E2E-WCO-Example&fields=name,mode" --instance cnwave60 --all
    cnm.py post /devices/AA:BB:CC:DD:EE:FF/reboot --instance main
    cnm.py get /devices --instance dev --insecure
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import ssl
import sys
import time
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
# `families` only feeds `cnm.py instances`, to route a device-family question.
INSTANCES: dict[str, dict] = {
    "main": {
        "base_url": "https://cnmaestro.infowest.com",
        "env": "prod",
        "description": "PMP 450 3/5 GHz, ePMP 4500/4600, cnWave 28 GHz 5G-NR, some cnMatrix",
        "families": ["pmp450", "epmp", "cnwave28", "cnmatrix"],
    },
    "cnwave60": {
        "base_url": "https://cnwave.infowest.com",
        "env": "prod",
        "description": "cnWave 60 GHz Terragraph mesh (DN + CN)",
        "families": ["cnwave60"],
    },
    "wifi": {
        "base_url": "https://cnwifi.infowest.com",
        "env": "prod",
        "description": "Enterprise managed Wi-Fi (cnPilot), some cnMatrix",
        "families": ["cnpilot", "cnmatrix"],
    },
    "dev": {
        "base_url": "https://cnwave28.infowest.com",
        "env": "dev",
        "description": "Dev sandbox - safe to break (formerly hosted cnWave 28 GHz, since moved to main)",
        "families": [],
    },
}


class CnmError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str = ""):
        super().__init__(message)
        # HTTP status and raw body, so callers can match a known error body exactly
        self.status = status
        self.body = body


def split_query(path: str) -> tuple[str, list]:
    """Split an inline ?query off a path into (path, [(key, value), ...]), keeping repeats."""
    path, _, query = path.partition("?")
    try:
        return path, urllib.parse.parse_qsl(query, keep_blank_values=True, strict_parsing=bool(query))
    except ValueError:
        raise CnmError(f"query in path must be key=value pairs joined by '&', got: {query!r}") from None


def load_instances() -> dict[str, dict]:
    """Built-in instances, with CNMAESTRO_<SLUG>_URL overriding or adding base URLs."""
    instances = {slug: dict(cfg) for slug, cfg in INSTANCES.items()}
    for key, val in os.environ.items():
        if key.startswith("CNMAESTRO_") and key.endswith("_URL") and len(key) > 14 and val:
            slug = key[10:-4].lower().replace("_", "-")
            instances.setdefault(slug, {})["base_url"] = val
    return instances


def resolve_instance(args: argparse.Namespace) -> tuple[str, str, str]:
    """Return (base_url, client_id, client_secret) for the chosen instance."""
    instances = load_instances()
    names = ", ".join(sorted(instances))
    slug = args.instance or os.environ.get("CNMAESTRO_DEFAULT_INSTANCE")
    if not slug:
        raise CnmError(
            f"--instance required (or set CNMAESTRO_DEFAULT_INSTANCE). Known: {names}"
        )
    if slug not in instances:
        raise CnmError(
            f"unknown instance {slug!r}. Known: {names} (add one with CNMAESTRO_<SLUG>_URL)"
        )

    base = instances[slug]["base_url"]
    env_slug = slug.upper().replace("-", "_")
    cid = os.environ.get(f"CNMAESTRO_{env_slug}_CLIENT_ID")
    sec = os.environ.get(f"CNMAESTRO_{env_slug}_CLIENT_SECRET")
    missing = [
        n for n, v in (
            (f"CNMAESTRO_{env_slug}_CLIENT_ID", cid),
            (f"CNMAESTRO_{env_slug}_CLIENT_SECRET", sec),
        ) if not v
    ]
    if missing:
        raise CnmError(
            f"missing credentials for instance {slug!r}: {', '.join(missing)}"
        )
    return base, cid, sec  # type: ignore[return-value]


class Client:
    def __init__(self, base_url: str, client_id: str, client_secret: str, *, insecure: bool = False, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout = timeout
        self.ctx = ssl.create_default_context()
        if insecure:
            self.ctx.check_hostname = False
            self.ctx.verify_mode = ssl.CERT_NONE
        self._token: str | None = None
        self._token_expires_at: float = 0.0

    def _token_url(self) -> str:
        return f"{self.base_url}/api/v2/access/token"

    def _api_url(self, path: str, params: dict | list | None = None) -> str:
        # An inline ?query (as the cheatsheet writes paths) must not be quoted into the path;
        # its pairs go first, then params, and repeated keys survive.
        path, pairs = split_query(path)
        if not path.startswith("/"):
            path = "/" + path
        if not path.startswith("/api/"):
            path = "/api/v2" + path
        pairs += list(params.items()) if isinstance(params, dict) else list(params or [])
        # Network/tower names can carry spaces ("PTP Links"); MACs need their colons kept.
        url = f"{self.base_url}{urllib.parse.quote(path, safe='/:')}"
        return f"{url}?{urllib.parse.urlencode(pairs, doseq=True)}" if pairs else url

    def token(self) -> str:
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token

        body = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
        creds = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        req = urllib.request.Request(
            self._token_url(),
            data=body,
            headers={
                "Authorization": f"Basic {creds}",
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=self.timeout) as resp:
                payload = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise CnmError(f"Token request failed: {e.code} {e.reason}\n{e.read().decode(errors='replace')}") from None
        except urllib.error.URLError as e:
            raise CnmError(f"Token request failed: {e.reason}") from None

        token = payload.get("access_token")
        if not token:
            raise CnmError(f"Token response missing access_token: {payload}")
        self._token = token
        self._token_expires_at = time.time() + int(payload.get("expires_in", 3600))
        return token

    def request(self, method: str, path: str, *, params: dict | list | None = None, body: dict | None = None) -> dict:
        url = self._api_url(path, params)
        headers = {
            "Authorization": f"Bearer {self.token()}",
            "Accept": "application/json",
        }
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
            raise CnmError(f"{method.upper()} {path} failed: {e.code} {e.reason}\n{body_text}", e.code, body_text) from None
        except urllib.error.URLError as e:
            raise CnmError(f"{method.upper()} {path} failed: {e.reason}") from None
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise CnmError(f"Non-JSON response from {method.upper()} {path}:\n{raw[:500].decode(errors='replace')}")

    def paginate(self, path: str, *, params: dict | None = None, page_size: int = 100) -> list:
        out: list = []
        params = dict(params or {})
        # Paging keys in an inline ?query are steered by this loop; everything else rides along.
        path, inline = split_query(path)
        extra = []
        for k, v in inline:
            if k in ("limit", "offset", "continuation_token"):
                params.setdefault(k, v)
            else:
                extra.append((k, v))
        params.setdefault("limit", page_size)
        offset = int(params.get("offset", 0))
        cont_token: str | None = None

        while True:
            if cont_token is not None:
                params["continuation_token"] = cont_token
                params.pop("offset", None)
            else:
                params["offset"] = offset

            page = self.request("GET", path, params=extra + list(params.items()))
            data = page.get("data", [])
            if isinstance(data, list):
                out.extend(data)
            else:
                return page

            paging = page.get("paging") or {}
            next_token = paging.get("next_continuation_token")
            total = paging.get("total")

            if next_token:
                cont_token = next_token
                continue
            if total is None or not isinstance(data, list):
                # No total and no token: a full page is the only sign more rows exist.
                if total is None and data and len(data) >= int(params["limit"]):
                    print(f"warning: stopped at {len(out)} rows; more may exist (the API gave no "
                          "total or continuation token)", file=sys.stderr)
                break
            offset += len(data)
            if offset >= total or not data:
                break

        return out


def parse_kv_list(items: list[str]) -> dict:
    out: dict = {}
    for raw in items or []:
        if "=" not in raw:
            raise CnmError(f"--params expects key=value, got: {raw!r}")
        k, v = raw.split("=", 1)
        out[k] = v
    return out


def cmd_instances(_args: argparse.Namespace) -> int:
    instances = load_instances()
    default = os.environ.get("CNMAESTRO_DEFAULT_INSTANCE", "")
    if default:
        print(f"Default instance: {default}")
    print()
    for slug in sorted(instances):
        cfg = instances[slug]
        env_slug = slug.upper().replace("-", "_")
        has_id = bool(os.environ.get(f"CNMAESTRO_{env_slug}_CLIENT_ID"))
        has_sec = bool(os.environ.get(f"CNMAESTRO_{env_slug}_CLIENT_SECRET"))
        creds = "credentials set" if has_id and has_sec else "credentials MISSING"
        env_marker = f" [{cfg.get('env')}]" if cfg.get("env") else ""
        print(f"  {slug}{env_marker}")
        print(f"    url:         {cfg.get('base_url', '?')}")
        if cfg.get("description"):
            print(f"    description: {cfg['description']}")
        if cfg.get("families"):
            print(f"    families:    {', '.join(cfg['families'])}")
        print(f"    env vars:    CNMAESTRO_{env_slug}_CLIENT_ID, CNMAESTRO_{env_slug}_CLIENT_SECRET ({creds})")
        print()
    return 0


def cmd_api(args: argparse.Namespace) -> int:
    base, cid, secret = resolve_instance(args)
    params = parse_kv_list(args.params)
    body = None
    if args.data:
        if args.data.startswith("@"):
            with open(args.data[1:], encoding="utf-8") as f:
                body = json.load(f)
        else:
            body = json.loads(args.data)

    client = Client(base, cid, secret, insecure=args.insecure, timeout=args.timeout)

    if args.all:
        if args.method != "get":
            raise CnmError("--all only applies to GET")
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
    p = argparse.ArgumentParser(prog="cnm", description="cnMaestro multi-instance API CLI")
    sub = p.add_subparsers(dest="command")

    p_inst = sub.add_parser("instances", help="list configured cnMaestro instances")
    p_inst.set_defaults(func=cmd_instances)

    for method in ("get", "post", "put", "delete"):
        sp = sub.add_parser(method, help=f"HTTP {method.upper()}")
        sp.add_argument("path", help="API path, e.g. /devices or /devices/{mac}/statistics")
        sp.add_argument("--instance", help="instance slug, see `cnm.py instances` (or set CNMAESTRO_DEFAULT_INSTANCE)")
        sp.add_argument("--params", nargs="*", default=[], help="query params as key=value")
        sp.add_argument("--data", help="JSON request body (string or @file.json)")
        sp.add_argument("--all", action="store_true", help="auto-paginate GET responses")
        sp.add_argument("--page-size", type=int, default=100, help="page size for --all (default 100)")
        sp.add_argument("--insecure", action="store_true", help="disable TLS verification (self-signed certs)")
        sp.add_argument("--timeout", type=float, default=30.0)
        sp.add_argument("--output", "-o", help="write JSON to this file instead of stdout")
        sp.set_defaults(func=cmd_api, method=method)

    args = p.parse_args(argv)
    if not args.command:
        p.print_help()
        return 2
    try:
        return args.func(args)
    except CnmError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
