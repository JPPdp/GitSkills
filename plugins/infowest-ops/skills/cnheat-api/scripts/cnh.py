#!/usr/bin/env python3
"""cnh.py — minimal cnHeat API CLI for ad-hoc queries.

Auth: custom client-credentials POST (NOT standard OAuth 2.0 grant). Base URL
defaults to https://api.cnheat.airspan.com; override via
CNHEAT_BASE_URL.

Multi-product: a cnHeat credential pair is scoped to ONE project, and
operators commonly run one project per frequency product (e.g. standard /
cn60 / cn28). Pass --product <slug> to use CNHEAT_<SLUG>_CLIENT_ID and
CNHEAT_<SLUG>_CLIENT_SECRET (slug uppercased). Without --product, the CLI
uses CNHEAT_DEFAULT_PRODUCT if set, else the bare CNHEAT_CLIENT_ID /
CNHEAT_CLIENT_SECRET pair. `cnh.py products` lists configured slugs.

Tokens: access ~15 min, refresh ~24 h. The CLI mints on first call, refreshes
proactively, and re-authenticates if the refresh window has passed. Tokens
live in process memory only.

Writes: every method but GET needs --yes, except the free rooftop lookup
(POST prequal/building_analysis). The credit-spending calls (POST
patch_analysis, POST sites, PATCH subscription/{id}/renew) also print a
warning. At a terminal, a missing --yes asks first; without a terminal
(an agent's shell, a pipe) the CLI refuses instead.

Examples:
    cnh.py products
    cnh.py get /api/v1/sites --product cn60
    cnh.py get /api/v1/prequal/point_analysis/ --params lat=37.0965 lon=-113.5684
    cnh.py post /api/v1/prequal/building_analysis --data '{"lat":37.0965,"lon":-113.5684}'
    cnh.py get /api/v1/credits
    cnh.py post /api/v1/predictions --data @prediction.json --yes
    cnh.py post /api/v1/prequal/patch_analysis \\
        --data '{"lat":37.1,"lon":-113.6,"max_distance(m)":15000}' --yes

Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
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

DEFAULT_BASE_URL = "https://api.cnheat.airspan.com"

# (method, path pattern) -> (level, warning) for the calls that spend credits. Patterns are
# matched case-insensitively with fullmatch against the normalized path (trailing slash
# optional). point_analysis and building_analysis are FREE, despite a POST on the latter.
METERED_PATHS: dict[tuple[str, str], tuple[str, str]] = {
    ("POST", r"/api/v1/prequal/patch_analysis"): (
        "build",
        "RUNS FRESH PROPAGATION COMPUTE — generates virtual heatmaps for "
        "every radio in range and samples the patch. Slow, non-idempotent, "
        "consumes 1 credit per call. Only run when the user explicitly asked "
        "for a patch / area / prequalification compute.",
    ),
    ("POST", r"/api/v1/sites"): (
        "metered",
        "creates a new cnHeat site and consumes 1 credit. "
        "Confirm this is a new site you mean to create.",
    ),
    # The spec's body is a required `credits` type "to be used", the same shape as POST /sites.
    ("PATCH", r"/api/v1/subscription/[^/#?]+/renew"): (
        "metered",
        "renews the site's subscription and spends a credit of the type in the body. "
        "Confirm the site and the credit type with the user.",
    ),
}
# Non-GET calls that only read, so they skip --yes.
READ_POSTS = (r"/api/v1/prequal/building_analysis",)

# Refresh access token this many seconds before its declared expiry, to leave
# room for clock skew and the round-trip itself.
ACCESS_REFRESH_MARGIN_SEC = 90
# Re-mint (don't refresh) this many seconds before refresh expiry.
REFRESH_REMINT_MARGIN_SEC = 600


class CnhError(RuntimeError):
    pass


def parse_expires_at(s: str) -> float:
    """cnHeat returns ISO timestamps like '2026-05-12T15:00:00.000000' (UTC, no tz)."""
    if s.endswith("Z"):
        s = s[:-1]
    from datetime import datetime, timezone

    fmts = ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S")
    for fmt in fmts:
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    raise CnhError(f"could not parse expires_at: {s!r}")


class Client:
    def __init__(self, base_url: str, client_id: str, client_secret: str, *, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout = timeout
        self.ctx = ssl.create_default_context()
        self._access_token: str | None = None
        self._access_expires_at: float = 0.0
        self._refresh_token: str | None = None
        self._refresh_expires_at: float = 0.0

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"

    def _post_json(self, path: str, payload: dict, *, auth_header: str | None = None) -> dict:
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if auth_header:
            headers["Authorization"] = auth_header
        req = urllib.request.Request(self._url(path), data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=self.timeout) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise CnhError(f"POST {path} failed: {e.code} {e.reason}\n{e.read().decode(errors='replace')}") from None
        except urllib.error.URLError as e:
            raise CnhError(f"POST {path} failed: {e.reason}") from None

    def _mint_tokens(self) -> None:
        payload = self._post_json("/api/v1/oauth/token", {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        })
        self._access_token = payload["access_token"]
        self._access_expires_at = parse_expires_at(payload["access_expires_at"])
        self._refresh_token = payload["refresh_token"]
        self._refresh_expires_at = parse_expires_at(payload["refresh_expires_at"])

    def _refresh_tokens(self) -> None:
        if not self._refresh_token:
            self._mint_tokens()
            return
        payload = self._post_json(
            "/api/v1/oauth/token/refresh",
            {"refresh_token": self._refresh_token},
        )
        self._access_token = payload["access_token"]
        self._access_expires_at = parse_expires_at(payload["access_expires_at"])
        self._refresh_token = payload["refresh_token"]
        self._refresh_expires_at = parse_expires_at(payload["refresh_expires_at"])

    def access_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._access_expires_at - ACCESS_REFRESH_MARGIN_SEC:
            return self._access_token
        if not self._refresh_token or now > self._refresh_expires_at - REFRESH_REMINT_MARGIN_SEC:
            self._mint_tokens()
        else:
            self._refresh_tokens()
        assert self._access_token
        return self._access_token

    def request(self, method: str, path: str, *, params: dict | None = None, body: dict | None = None) -> dict:
        url = self._url(path)
        if params:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{urllib.parse.urlencode(params, doseq=True)}"
        headers = {
            "Authorization": f"Bearer {self.access_token()}",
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
            raise CnhError(f"{method.upper()} {path} failed: {e.code} {e.reason}\n{body_text}") from None
        except urllib.error.URLError as e:
            raise CnhError(f"{method.upper()} {path} failed: {e.reason}") from None
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise CnhError(f"Non-JSON response from {method.upper()} {path}:\n{raw[:500].decode(errors='replace')}")


def parse_kv_list(items: list[str]) -> dict:
    out: dict = {}
    for raw in items or []:
        if "=" not in raw:
            raise CnhError(f"--params expects key=value, got: {raw!r}")
        k, v = raw.split("=", 1)
        out[k] = v
    return out


def normalize_path(path: str) -> str:
    """Collapse // and /./ and add the leading slash; keep a trailing slash and ?query.
    Refuse what would make the checked path differ from the sent one: a '#' fragment
    (urllib drops it), control characters, '..', or a percent-encoded '.' or '/'."""
    if "#" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise CnhError(f"refusing path with '#' or a control character: {path!r}")
    if re.search(r"%2[ef]", path, re.I):
        raise CnhError(f"refusing path with a percent-encoded '.' or '/': {path}")
    p, sep, query = path.partition("?")
    if ".." in p.split("/"):
        raise CnhError(f"refusing path with '..': {path}")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    trail = "/" if parts and (p.endswith("/") or p.endswith("/.")) else ""
    return "/" + "/".join(parts) + trail + sep + query


def _matches(pattern: str, path: str) -> bool:
    return re.fullmatch(pattern + "/?", path, re.I) is not None


def configured_products() -> dict[str, bool]:
    """Scan the environment for CNHEAT_<SLUG>_CLIENT_ID pairs.

    Returns {slug_lowercase: secret_also_set}.
    """
    out: dict[str, bool] = {}
    for key in os.environ:
        if key.startswith("CNHEAT_") and key.endswith("_CLIENT_ID"):
            slug = key[len("CNHEAT_"):-len("_CLIENT_ID")]
            if not slug:  # bare CNHEAT_CLIENT_ID
                continue
            out[slug.lower()] = bool(os.environ.get(f"CNHEAT_{slug}_CLIENT_SECRET"))
    return out


def resolve_credentials(product: str | None) -> tuple[str, str]:
    """Return (client_id, client_secret) for the chosen product set.

    --product beats CNHEAT_DEFAULT_PRODUCT beats bare CNHEAT_CLIENT_ID vars.
    """
    slug = product or os.environ.get("CNHEAT_DEFAULT_PRODUCT")
    if slug:
        env_slug = slug.upper().replace("-", "_")
        cid = os.environ.get(f"CNHEAT_{env_slug}_CLIENT_ID")
        sec = os.environ.get(f"CNHEAT_{env_slug}_CLIENT_SECRET")
        missing = [
            n for n, v in (
                (f"CNHEAT_{env_slug}_CLIENT_ID", cid),
                (f"CNHEAT_{env_slug}_CLIENT_SECRET", sec),
            ) if not v
        ]
        if missing:
            known = ", ".join(sorted(configured_products())) or "none"
            raise CnhError(
                f"missing credentials for product {slug!r}: {', '.join(missing)}. "
                f"Configured products: {known}"
            )
        return cid, sec  # type: ignore[return-value]

    cid = os.environ.get("CNHEAT_CLIENT_ID")
    sec = os.environ.get("CNHEAT_CLIENT_SECRET")
    missing = [
        n for n, v in (("CNHEAT_CLIENT_ID", cid), ("CNHEAT_CLIENT_SECRET", sec)) if not v
    ]
    if missing:
        known = ", ".join(sorted(configured_products()))
        hint = f" (or pass --product; configured: {known})" if known else ""
        raise CnhError(f"missing env vars: {', '.join(missing)}{hint}")
    return cid, sec  # type: ignore[return-value]


def cmd_products() -> int:
    products = configured_products()
    default = os.environ.get("CNHEAT_DEFAULT_PRODUCT", "")
    bare = bool(os.environ.get("CNHEAT_CLIENT_ID")) and bool(os.environ.get("CNHEAT_CLIENT_SECRET"))
    if not products and not bare:
        print("No cnHeat credentials found in the environment.")
        print("Set CNHEAT_CLIENT_ID/CNHEAT_CLIENT_SECRET, or per-product")
        print("CNHEAT_<SLUG>_CLIENT_ID/CNHEAT_<SLUG>_CLIENT_SECRET pairs.")
        return 1
    if bare:
        print("  (default)  CNHEAT_CLIENT_ID / CNHEAT_CLIENT_SECRET  credentials set")
    for slug in sorted(products):
        status = "credentials set" if products[slug] else "secret MISSING"
        marker = " *default*" if slug == default else ""
        print(f"  {slug}{marker}  CNHEAT_{slug.upper()}_CLIENT_ID / _CLIENT_SECRET  {status}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="cnh", description="cnHeat API CLI")
    p.add_argument("method", choices=["get", "post", "put", "patch", "delete", "products"],
                   help="HTTP method, or 'products' to list configured product credentials")
    p.add_argument("path", nargs="?", help="API path, e.g. /api/v1/sites")
    p.add_argument("--product", help="product-set slug (uses CNHEAT_<SLUG>_CLIENT_ID/_SECRET)")
    p.add_argument("--params", nargs="*", default=[], help="query params as key=value")
    p.add_argument("--data", help="JSON request body (string or @file.json)")
    p.add_argument("--yes", action="store_true",
                   help="confirm a non-GET call (required without a terminal; metered calls spend credits)")
    p.add_argument("--timeout", type=float, default=30.0)
    p.add_argument("--output", "-o", help="write JSON to this file instead of stdout")
    args = p.parse_args(argv)

    if args.method == "products":
        return cmd_products()
    if not args.path:
        p.error("path is required")

    base = os.environ.get("CNHEAT_BASE_URL", DEFAULT_BASE_URL)

    try:
        cid, secret = resolve_credentials(args.product)
        path = normalize_path(args.path)
        canonical = path.split("?", 1)[0]
        method = args.method.upper()
        is_read = method == "GET" or (method == "POST" and any(_matches(rx, canonical) for rx in READ_POSTS))
        if not is_read:
            metered = [v for (m, rx), v in METERED_PATHS.items() if m == method and _matches(rx, canonical)]
            for level, msg in metered:
                prefix = "WARNING" if level == "build" else "warning"
                print(f"{prefix}: {method} {canonical} {msg}", file=sys.stderr)
            if not args.yes:
                if not sys.stdin.isatty():
                    what = "spends cnHeat credits" if metered else "changes the cnHeat project"
                    print(f"refusing {method} {canonical} without --yes: it {what}. Confirm with "
                          "the user, then re-run with --yes", file=sys.stderr)
                    return 2
                resp = input("continue? [y/N] ").strip().lower()
                if resp not in ("y", "yes"):
                    print("aborted", file=sys.stderr)
                    return 130

        params = parse_kv_list(args.params)
        body = None
        if args.data:
            if args.data.startswith("@"):
                with open(args.data[1:], encoding="utf-8") as f:
                    body = json.load(f)
            else:
                body = json.loads(args.data)

        client = Client(base, cid, secret, timeout=args.timeout)
        result = client.request(args.method, path, params=params, body=body)

        text = json.dumps(result, indent=2, ensure_ascii=False)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(text)
        else:
            print(text)
        return 0
    except CnhError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
