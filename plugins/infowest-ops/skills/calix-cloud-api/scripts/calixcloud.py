#!/usr/bin/env python3
"""calixcloud.py — minimal Calix Cloud (api.calix.ai) CLI for ad-hoc queries.

Multi-org: InfoWest's and Fiber Fast Homes' Calix Cloud orgs are built in (INSTANCES below).
Each org needs its own API user (APIUser role) and developer-portal app. Credentials come
from env vars CALIX_<SLUG>_CLIENT_ID, _CLIENT_SECRET, _USER and _PASSWORD (slug uppercased).
Pass --instance <slug>, or set CALIX_DEFAULT_INSTANCE=<slug>.

Auth is OAuth password grant; the 30-minute access token and 2-year refresh token are cached
per instance in the user cache dir (owner-only on Linux/macOS), refreshed automatically.

GET is the default. POST/PUT/DELETE act on live customer routers and records, so they need
--yes. Secret-looking fields (passwords, passphrases, keys, tokens) are masked in output
unless --show-secrets is given.

Examples:
    calixcloud.py instances
    calixcloud.py token                                  # check auth, nothing else
    calixcloud.py get /billing/subscribers --params account=1234567
    calixcloud.py get /billing/subscribers/<subscriberId>/devices
    calixcloud.py get /csc/health/system --params serialNumber=CXNK0012ABCD
    calixcloud.py get /csc/health/system/device-list --params serialNumber=CXNK0012ABCD
    calixcloud.py get /csc/insights/system/data --params serialNumber=CXNK0012ABCD timeZoneOffset=-7
"""

from __future__ import annotations

import argparse
import email.utils
import gzip
import json
import os
import re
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

BASE_URL = "https://api.calix.ai/v1"

# Not secrets, so they ship with the skill; credentials stay in the env file.
INSTANCES: dict[str, dict] = {
    "iw": {"description": "InfoWest's Calix Cloud org (Service Cloud, ProtectIQ, ExperienceIQ)"},
    "ffh": {"description": "Fiber Fast Homes' Calix Cloud org — separate org, its own API user and app"},
}

CRED_FIELDS = ("CLIENT_ID", "CLIENT_SECRET", "USER", "PASSWORD")

# Calix allows 4 requests/second per app by default; stay under it.
MIN_INTERVAL = 0.3

SECRET_KEY = re.compile(r"pass(word|phrase)?|psk|secret|token|(^|_)key$|presharedkey|credential", re.I)


class CalixError(RuntimeError):
    pass


def env_slug(slug: str) -> str:
    return slug.upper().replace("-", "_")


def resolve_instance(args: argparse.Namespace) -> tuple[str, dict[str, str]]:
    names = ", ".join(sorted(INSTANCES))
    slug = args.instance or os.environ.get("CALIX_DEFAULT_INSTANCE")
    if not slug:
        raise CalixError(f"--instance required (or set CALIX_DEFAULT_INSTANCE). Known: {names}")
    if slug not in INSTANCES:
        raise CalixError(f"unknown instance {slug!r}. Known: {names}")
    creds = {f: os.environ.get(f"CALIX_{env_slug(slug)}_{f}", "") for f in CRED_FIELDS}
    missing = [f"CALIX_{env_slug(slug)}_{f}" for f, v in creds.items() if not v]
    if missing:
        raise CalixError(f"missing credentials for instance {slug!r}: {', '.join(missing)}")
    return slug, creds


def cache_dir() -> str:
    if os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
    else:
        root = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(root, "infowest", "calixcloud")


class Client:
    def __init__(self, slug: str, creds: dict[str, str], *, timeout: float = 60.0):
        self.slug = slug
        self.creds = creds
        self.timeout = timeout
        self.cache_path = os.path.join(cache_dir(), f"{slug}-token.json")
        self._last = 0.0

    # --- auth -----------------------------------------------------------------

    def _token_request(self, form: dict[str, str]) -> dict:
        body = urllib.parse.urlencode(form).encode()
        req = urllib.request.Request(f"{BASE_URL}/authentication/token", data=body, method="POST", headers={
            "X-Calix-ClientID": self.creds["CLIENT_ID"],
            "Content-Type": "application/x-www-form-urlencoded",
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                tok = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise CalixError(f"token request ({form['grant_type']}) failed: {e.code} {e.read().decode(errors='replace')[:300]}") from None
        except urllib.error.URLError as e:
            raise CalixError(f"token request failed: {e.reason}") from None
        if "access_token" not in tok:
            raise CalixError("token response had no access_token")
        tok["expires_at"] = time.time() + int(tok.get("expires_in", 1799)) - 60
        return tok

    def _save(self, tok: dict) -> None:
        os.makedirs(cache_dir(), exist_ok=True)
        fd = os.open(self.cache_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.chmod(self.cache_path, 0o600)  # O_CREAT's mode doesn't apply to an existing file
        with os.fdopen(fd, "w") as fh:
            json.dump({k: tok[k] for k in ("access_token", "refresh_token", "expires_at") if k in tok}, fh)

    def _load(self) -> dict:
        try:
            with open(self.cache_path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def token(self, *, force: bool = False) -> str:
        cached = {} if force else self._load()
        if cached.get("access_token") and cached.get("expires_at", 0) > time.time():
            return cached["access_token"]
        tok = None
        if cached.get("refresh_token"):
            try:
                tok = self._token_request({"grant_type": "refresh_token", "client_secret": self.creds["CLIENT_SECRET"],
                                           "refresh_token": cached["refresh_token"]})
            except CalixError:
                tok = None  # expired or revoked: fall back to the password grant
        if tok is None:
            tok = self._token_request({"grant_type": "password", "client_secret": self.creds["CLIENT_SECRET"],
                                       "username": self.creds["USER"], "password": self.creds["PASSWORD"]})
        tok.setdefault("refresh_token", cached.get("refresh_token"))
        self._save(tok)
        return tok["access_token"]

    # --- requests ---------------------------------------------------------------

    def request(self, method: str, path: str, *, params: dict | None = None, body: object | None = None,
                _retried: bool = False):
        if not path.startswith("/"):
            path = "/" + path
        url = f"{BASE_URL}{path}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params, doseq=True)}"
        headers = {
            "X-Calix-ClientID": self.creds["CLIENT_ID"],
            "X-Calix-AccessToken": self.token(),
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        wait = MIN_INTERVAL - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            text = _decode(e.read())
            if e.code == 401 and "token" in text.lower() and not _retried:
                self.token(force=True)
                return self.request(method, path, params=params, body=body, _retried=True)
            if e.code == 429 and not _retried:
                time.sleep(_retry_after(e.headers.get("Retry-After")))
                return self.request(method, path, params=params, body=body, _retried=True)
            raise CalixError(f"{method.upper()} {path} failed: {e.code} {text[:800]}") from None
        except urllib.error.URLError as e:
            raise CalixError(f"{method.upper()} {path} failed: {e.reason}") from None
        text = _decode(raw)
        if not text.strip():
            return {}
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            raise CalixError(f"non-JSON response from {method.upper()} {path}:\n{text[:500]}") from None

    def paginate(self, path: str, *, params: dict | None = None, page_size: int = 100):
        """List endpoints that take offset/limit and return {records: [...]} or a bare array.

        Pages until a short page comes back, or the same page twice (an endpoint ignoring offset).
        """
        out: list = []
        prev = None
        params = dict(params or {})
        limit = int(params.pop("limit", page_size))
        offset = int(params.pop("offset", 0))
        while True:
            page = self.request("GET", path, params={**params, "offset": offset, "limit": limit})
            rows = page.get("records") if isinstance(page, dict) else page
            if not isinstance(rows, list):
                return page if not out else out
            if rows == prev:
                break
            prev = rows
            out.extend(rows)
            if len(rows) < limit:
                break
            offset += limit
        return out


def _decode(raw: bytes) -> str:
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", errors="replace")


def _retry_after(value: str | None, default: float = 2.0) -> float:
    """Seconds to wait per a Retry-After header, which is delta-seconds or an HTTP-date."""
    if not value:
        return default
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        return max(0.0, email.utils.parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError, IndexError, OverflowError):
        return default


def mask(obj, secret: bool = False):
    """Mask values under secret-looking keys (SSID passphrases, PPPoE passwords, keys, tokens),
    including each item of a list under such a key. Booleans are flags, never secrets."""
    if isinstance(obj, dict):
        return {k: mask(v, bool(SECRET_KEY.search(str(k)))) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask(v, secret) for v in obj]
    if secret and isinstance(obj, (str, int)) and not isinstance(obj, bool) and obj != "":
        return "***"
    return obj


def safe_path(path: str) -> str:
    """Add the leading slash and collapse // and /./; refuse what would make the path the
    CLI checks differ from the one sent: a '#' fragment (urllib drops it), control
    characters, '..', or a percent-encoded '.' or '/'."""
    if "#" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise CalixError(f"refusing path with '#' or a control character: {path!r}")
    if re.search(r"%2[ef]", path, re.I):
        raise CalixError(f"refusing path with a percent-encoded '.' or '/': {path}")
    p, sep, query = path.partition("?")
    if ".." in p.split("/"):
        raise CalixError(f"refusing path with '..': {path}")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    trail = "/" if parts and (p.endswith("/") or p.endswith("/.")) else ""
    return "/" + "/".join(parts) + trail + sep + query


def parse_kv_list(items: list[str]) -> dict:
    out: dict = {}
    for raw in items or []:
        if "=" not in raw:
            raise CalixError(f"--params expects key=value, got: {raw!r}")
        k, v = raw.split("=", 1)
        out[k] = v
    return out


def cmd_instances(_args: argparse.Namespace) -> int:
    default = os.environ.get("CALIX_DEFAULT_INSTANCE", "")
    if default:
        print(f"Default instance: {default}")
    print(f"Base URL: {BASE_URL}\n")
    for slug in sorted(INSTANCES):
        names = [f"CALIX_{env_slug(slug)}_{f}" for f in CRED_FIELDS]
        missing = [n for n in names if not os.environ.get(n)]
        print(f"  {slug}")
        print(f"    description: {INSTANCES[slug]['description']}")
        print(f"    env vars:    {', '.join(names)} ({'credentials set' if not missing else 'MISSING ' + ', '.join(missing)})")
        print()
    return 0


def cmd_token(args: argparse.Namespace) -> int:
    slug, creds = resolve_instance(args)
    Client(slug, creds, timeout=args.timeout).token(force=args.force)
    print(f"token OK for {slug} (cached in {cache_dir()})")
    return 0


def cmd_api(args: argparse.Namespace) -> int:
    if args.method != "get" and not args.yes:
        raise CalixError(f"{args.method.upper()} changes live Calix Cloud data or customer routers: "
                         "confirm the instance and target with the user, then rerun with --yes")
    path = safe_path(args.path)
    slug, creds = resolve_instance(args)
    params = parse_kv_list(args.params)
    body = None
    if args.data:
        if args.data.startswith("@"):
            with open(args.data[1:], encoding="utf-8") as f:
                body = json.load(f)
        else:
            body = json.loads(args.data)
    client = Client(slug, creds, timeout=args.timeout)
    if args.all:
        if args.method != "get":
            raise CalixError("--all only applies to GET")
        # Calix's terms prohibit mass extraction; unfiltered, this would page the whole org.
        # Compared decoded and case-folded, so /billing/%73ubscribers can't slip past.
        target = urllib.parse.unquote(path.split("?")[0]).strip("/").lower()
        if target == "billing/subscribers" and not any(params.get(k, "").strip() for k in ("account", "phone", "email")):
            raise CalixError("--all on /billing/subscribers needs account=, phone= or email=: "
                             "an unfiltered run exports every subscriber, which Calix's API terms prohibit")
        result = client.paginate(path, params=params, page_size=args.page_size)
    else:
        result = client.request(args.method, path, params=params, body=body)
    if not args.show_secrets:
        result = mask(result)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="calixcloud", description="Calix Cloud (api.calix.ai) multi-org CLI")
    sub = p.add_subparsers(dest="command")

    sub.add_parser("instances", help="list Calix Cloud orgs and credential status").set_defaults(func=cmd_instances)

    sp = sub.add_parser("token", help="get or refresh a token (auth check)")
    sp.add_argument("--instance", help="org slug: iw or ffh (or set CALIX_DEFAULT_INSTANCE)")
    sp.add_argument("--force", action="store_true", help="ignore the cache and use the password grant")
    sp.add_argument("--timeout", type=float, default=60.0)
    sp.set_defaults(func=cmd_token)

    for method in ("get", "post", "put", "delete"):
        sp = sub.add_parser(method, help=f"HTTP {method.upper()}" + ("" if method == "get" else " (needs --yes)"))
        sp.add_argument("path", help="API path relative to /v1, e.g. /csc/health/system")
        sp.add_argument("--instance", help="org slug: iw or ffh (or set CALIX_DEFAULT_INSTANCE)")
        sp.add_argument("--params", nargs="*", default=[], help="query params as key=value")
        sp.add_argument("--data", help="JSON request body (string or @file.json)")
        sp.add_argument("--all", action="store_true", help="auto-paginate GET list responses (offset/limit)")
        sp.add_argument("--page-size", type=int, default=100, help="page size for --all (default 100)")
        sp.add_argument("--show-secrets", action="store_true", help="don't mask password/passphrase/key/token fields")
        sp.add_argument("--yes", action="store_true", help="required for POST/PUT/DELETE")
        sp.add_argument("--timeout", type=float, default=60.0)
        sp.add_argument("--output", "-o", help="write JSON to this file instead of stdout")
        sp.set_defaults(func=cmd_api, method=method)

    args = p.parse_args(argv)
    if not args.command:
        p.print_help()
        return 2
    try:
        return args.func(args)
    except CalixError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
