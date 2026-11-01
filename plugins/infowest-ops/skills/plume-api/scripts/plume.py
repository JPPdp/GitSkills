#!/usr/bin/env python3
"""plume.py — minimal Plume Cloud API CLI for ad-hoc queries (Fiber Fast Homes).

Plume Cloud is the controller behind FFH's Plume gateways and pods (HomePass). Its REST API
lives at https://<cloud host>/api; FFH is on the Gamma cloud (us-west-2). Instances are built
in (INSTANCES below); PLUME_<SLUG>_API_HOST overrides or adds one.

Auth is Plume's M2M flow: Okta OAuth2 client credentials. A Plume Portal SuperAdmin creates an
app under Configuration > API Token Generation, which shows a token URL, a Basic authorization
header (client ID + secret, shown once) and a scope. Those go in the env file as
PLUME_<SLUG>_TOKEN_URL, _AUTH_HEADER and _SCOPE. The bearer token (5 min to 24 h, set in the
Portal) is cached per instance in the user cache dir (owner-only file) and renewed 60 s early.

The M2M role is partnerIdAdmin: full read/write over every FFH customer. The CLI is the guard:
GET (and the few POSTs that only read stats, READ_ONLY_POSTS) run freely; anything else needs
--yes. Secret-looking fields (passwords, PSKs, keys, tokens) are masked unless --show-secrets.

Examples:
    plume.py instances
    plume.py token                                      # check auth, nothing else
    plume.py find --email someone@example.com           # Plume customer(s) by email
    plume.py find --serial 1A2B3C4D5E                   # customer + location of a node
    plume.py summary <customerId>                       # locations, nodes, state, health
    plume.py get /Customers/<id>/locations/<locationId>/nodes
    plume.py get /Customers/<id>/locations/<locationId>/appqoe/traffic_class_stats \\
        --params "granularity=1 hour" startTime=<UTC ISO> endTime=<UTC ISO>
    plume.py spec -o references/specs/plume-gamma-customer.json
"""

from __future__ import annotations

import argparse
import base64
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

# Not secrets, so they ship with the skill; credentials stay in the env file.
INSTANCES: dict[str, dict] = {
    "ffh": {
        "description": "Fiber Fast Homes on Plume's Gamma cloud (us-west-2)",
        "api_host": "piranha-gamma.prod.us-west-2.aws.plumenet.io",
    },
}

CRED_FIELDS = ("TOKEN_URL", "AUTH_HEADER", "SCOPE")

# WAF: 2000 calls / 5 min / IP / cloud (403 when exceeded); Plume recommends <= 6 req/s.
MIN_INTERVAL = 0.2

# POST endpoints that only read stats (Plume made them POST to carry a filter body).
# fullmatch against the normalized path that is sent; case-insensitive because the
# LoopBack/Express routes behind /api match paths case-insensitively by default.
READ_ONLY_POSTS = re.compile(
    r"/Customers/[^/#?]+/locations/[^/#?]+/("
    r"appqoe/(traffic_class_stats|AppQoeStatsByTrafficClass|AppQoeStatsByTrafficClassApps|AppQoeStatsByProfile)"
    r"|qos/appPrioritization/monitoring"
    r"|appTime/(appUsageSummary/deviceTime|networkTimeUsage|networkDataUsage)"
    r"|securityPolicy/guard/(events|eventStats)"
    r"|secondaryNetworks/captivePortals/[^/#?]+/networkUsage"
    r")", re.I)

# keys?$ catches wpaKey (backhaul) and encryptionKeys (a list of Wi-Fi keys).
SECRET_KEY = re.compile(r"pass(word|phrase)?|psk|secret|token|keys?$|credential", re.I)


class PlumeError(RuntimeError):
    pass


def env_slug(slug: str) -> str:
    return slug.upper().replace("-", "_")


def known_instances() -> dict[str, dict]:
    out = {k: dict(v) for k, v in INSTANCES.items()}
    for name, value in os.environ.items():
        m = re.fullmatch(r"PLUME_([A-Z0-9_]+)_API_HOST", name)
        if m and value:
            slug = m.group(1).lower().replace("_", "-")
            out.setdefault(slug, {"description": "(from env)"})["api_host"] = value
    return out


def resolve_instance(args: argparse.Namespace) -> tuple[str, dict[str, str]]:
    insts = known_instances()
    names = ", ".join(sorted(insts))
    slug = getattr(args, "instance", None) or os.environ.get("PLUME_DEFAULT_INSTANCE") or (
        next(iter(insts)) if len(insts) == 1 else "")
    if not slug:
        raise PlumeError(f"--instance required (or set PLUME_DEFAULT_INSTANCE). Known: {names}")
    if slug not in insts:
        raise PlumeError(f"unknown instance {slug!r}. Known: {names}")
    creds = {f: os.environ.get(f"PLUME_{env_slug(slug)}_{f}", "") for f in CRED_FIELDS}
    missing = [f"PLUME_{env_slug(slug)}_{f}" for f, v in creds.items() if not v]
    if missing:
        raise PlumeError(f"missing credentials for instance {slug!r}: {', '.join(missing)}")
    creds["API_HOST"] = insts[slug]["api_host"]
    if not creds["AUTH_HEADER"].lower().startswith("basic "):
        creds["AUTH_HEADER"] = "Basic " + creds["AUTH_HEADER"]
    return slug, creds


def cache_dir() -> str:
    if os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
    else:
        root = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(root, "infowest", "plume")


def jwt_claims(token: str) -> dict:
    try:
        part = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        return {}


class Client:
    def __init__(self, slug: str, creds: dict[str, str], *, timeout: float = 60.0):
        self.slug = slug
        self.creds = creds
        self.timeout = timeout
        self.base = f"https://{creds['API_HOST']}"
        self.cache_path = os.path.join(cache_dir(), f"{slug}-token.json")
        self._last = 0.0

    # --- auth -----------------------------------------------------------------

    def _mint(self) -> dict:
        body = urllib.parse.urlencode({"grant_type": "client_credentials", "scope": self.creds["SCOPE"]}).encode()
        req = urllib.request.Request(self.creds["TOKEN_URL"], data=body, method="POST", headers={
            "Authorization": self.creds["AUTH_HEADER"],
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "Cache-Control": "no-cache",
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                tok = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            # Okta returns {"error": "invalid_client"|"invalid_scope"|..., "error_description": ...}
            raise PlumeError(f"token request failed: {e.code} {e.read().decode(errors='replace')[:300]}") from None
        except urllib.error.URLError as e:
            raise PlumeError(f"token request failed: {e.reason}") from None
        if "access_token" not in tok:
            raise PlumeError("token response had no access_token")
        tok["expires_at"] = time.time() + int(tok.get("expires_in", 600)) - 60
        return tok

    def _save(self, tok: dict) -> None:
        os.makedirs(cache_dir(), exist_ok=True)
        fd = os.open(self.cache_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.chmod(self.cache_path, 0o600)  # O_CREAT's mode doesn't apply to an existing file
        with os.fdopen(fd, "w") as fh:
            json.dump({k: tok[k] for k in ("access_token", "expires_at", "scope") if k in tok}, fh)

    def _load(self) -> dict:
        try:
            with open(self.cache_path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def token(self, *, force: bool = False) -> dict:
        cached = {} if force else self._load()
        if cached.get("access_token") and cached.get("expires_at", 0) > time.time():
            return cached
        tok = self._mint()
        self._save(tok)
        return tok

    # --- requests ---------------------------------------------------------------

    def request(self, method: str, path: str, *, params: dict | list | None = None, body: object | None = None,
                form: dict | list | None = None, raw_path: bool = False, _retried: bool = False):
        if not path.startswith("/"):
            path = "/" + path
        # An inline ?query joins params (repeated keys kept), so the URL has one '?'. path itself
        # stays whole: the 401/429 retry below re-sends it.
        bare, _, inline = path.partition("?")
        pairs = urllib.parse.parse_qsl(inline, keep_blank_values=True)
        pairs += list(params.items()) if isinstance(params, dict) else list(params or [])
        url = f"{self.base}{bare if raw_path else '/api' + bare}"
        if pairs:
            url = f"{url}?{urllib.parse.urlencode(pairs, doseq=True)}"
        headers = {
            "Authorization": "Bearer " + self.token()["access_token"],
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }
        data = None
        if form is not None:
            data = urllib.parse.urlencode(form, doseq=True).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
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
            if e.code == 401 and not _retried:
                self.token(force=True)
                return self.request(method, path, params=params, body=body, form=form, raw_path=raw_path,
                                    _retried=True)
            if e.code == 429 and not _retried:
                time.sleep(_retry_after(e.headers.get("Retry-After")))
                return self.request(method, path, params=params, body=body, form=form, raw_path=raw_path,
                                    _retried=True)
            hint = ""
            if e.code == 403 and "<html" in text.lower():
                hint = " (AWS WAF block: over 2000 calls in 5 min from this IP; wait for the window to roll)"
            raise PlumeError(f"{method.upper()} {path} failed: {e.code}{hint} {text[:800]}") from None
        except urllib.error.URLError as e:
            raise PlumeError(f"{method.upper()} {path} failed: {e.reason}") from None
        text = _decode(raw)
        if not text.strip():
            return {}
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            raise PlumeError(f"non-JSON response from {method.upper()} {path}:\n{text[:500]}") from None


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
    """Mask values under secret-looking keys (Wi-Fi PSKs, PPPoE passwords, keys, tokens),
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
    --yes guard checks differ from the one sent: a '#' fragment (urllib drops it), control
    characters, '..', or a percent-encoded '.' or '/'."""
    if "#" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise PlumeError(f"refusing path with '#' or a control character: {path!r}")
    if re.search(r"%2[ef]", path, re.I):
        raise PlumeError(f"refusing path with a percent-encoded '.' or '/': {path}")
    p, sep, query = path.partition("?")
    if ".." in p.split("/"):
        raise PlumeError(f"refusing path with '..': {path}")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    trail = "/" if parts and (p.endswith("/") or p.endswith("/.")) else ""
    return "/" + "/".join(parts) + trail + sep + query


def parse_kv_list(items: list[str], flag: str) -> list[tuple[str, str]]:
    """key=value args as pairs, so a repeated key is sent once per value."""
    out: list[tuple[str, str]] = []
    for raw in items or []:
        if "=" not in raw:
            raise PlumeError(f"{flag} expects key=value, got: {raw!r}")
        k, v = raw.split("=", 1)
        out.append((k, v))
    return out


def emit(result, args: argparse.Namespace) -> None:
    if not getattr(args, "show_secrets", False):
        result = mask(result)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if getattr(args, "output", None):
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {args.output}", file=sys.stderr)
    else:
        print(text)


def client_for(args: argparse.Namespace) -> Client:
    slug, creds = resolve_instance(args)
    return Client(slug, creds, timeout=args.timeout)


# --- commands -------------------------------------------------------------------

def cmd_instances(_args: argparse.Namespace) -> int:
    default = os.environ.get("PLUME_DEFAULT_INSTANCE", "")
    if default:
        print(f"Default instance: {default}\n")
    for slug, inst in sorted(known_instances().items()):
        names = [f"PLUME_{env_slug(slug)}_{f}" for f in CRED_FIELDS]
        missing = [n for n in names if not os.environ.get(n)]
        print(f"  {slug}")
        print(f"    description: {inst.get('description', '')}")
        print(f"    API host:    {inst.get('api_host', '(none)')}")
        print(f"    env vars:    {', '.join(names)} ({'credentials set' if not missing else 'MISSING ' + ', '.join(missing)})")
        print()
    return 0


def cmd_token(args: argparse.Namespace) -> int:
    c = client_for(args)
    tok = c.token(force=args.force)
    claims = jwt_claims(tok["access_token"])
    left = int(tok["expires_at"] + 60 - time.time())
    print(f"token OK for {c.slug}: aud={claims.get('aud')} scope={' '.join(claims.get('scp', [])) or tok.get('scope')}"
          f" expires in {left // 60} min (cached in {cache_dir()})")
    return 0


def cmd_api(args: argparse.Namespace) -> int:
    path = safe_path(args.path)
    is_read = args.method == "get" or (args.method == "post"
                                       and READ_ONLY_POSTS.fullmatch(path.split("?")[0]) is not None)
    if not is_read and not args.yes:
        raise PlumeError(f"{args.method.upper()} {path} changes live Plume data or customer Wi-Fi: "
                         "confirm the customer, location and effect with the user, then rerun with --yes")
    body = None
    if args.data:
        if args.data.startswith("@"):
            with open(args.data[1:], encoding="utf-8") as f:
                body = json.load(f)
        else:
            body = json.loads(args.data)
    form = parse_kv_list(args.form, "--form") if args.form else None
    result = client_for(args).request(args.method, path, params=parse_kv_list(args.params, "--params"),
                                      body=body, form=form)
    emit(result, args)
    return 0


def cmd_find(args: argparse.Namespace) -> int:
    c = client_for(args)
    if args.serial:
        if args.partial or args.limit is not None:
            raise PlumeError("--partial and --limit don't apply to --serial (it looks up one node)")
        params = {"excludeUnclaimed": "true"} if args.claimed_only else None
        result = c.request("GET", f"/partners/nodes/{urllib.parse.quote(args.serial, safe='')}", params=params)
    else:
        field, value = next((f, v) for f, v in (("accountId", args.account), ("email", args.email),
                                                  ("name", args.name), ("locationId", args.location)) if v)
        if value.strip().lower() == "null":
            raise PlumeError('Plume rejects the search keyword "null"')
        if args.claimed_only:
            raise PlumeError("--claimed-only applies only to --serial")
        params = {"field": field, "exactMatch": str(not args.partial).lower(),
                  "limit": 20 if args.limit is None else args.limit}
        result = c.request("GET", f"/partners/customers/search/{urllib.parse.quote(value, safe='')}", params=params)
        if isinstance(result, list) and len(result) >= params["limit"]:
            # The search returns a bare array with no total, so a full page may hide more.
            print(f"warning: stopped at {len(result)} rows; more may exist (raise --limit)", file=sys.stderr)
    emit(result, args)
    return 0


NODE_FIELDS = ("id", "model", "nickname", "defaultName", "connectionState", "connectionStateChangeAt",
               "residentialGateway", "networkMode", "backhaulType", "firmwareVersion", "connectedDeviceCount",
               "health", "publicIp", "2gChannel", "5gChannel", "alerts")


def cmd_summary(args: argparse.Namespace) -> int:
    c = client_for(args)
    cid = args.customer_id
    locs = c.request("GET", f"/Customers/{cid}/locations")
    locs = locs if isinstance(locs, list) else [locs]
    out = {"instance": c.slug, "customerId": cid, "locations": []}
    for loc in locs:
        if args.location and loc.get("id") != args.location:
            continue
        lid = loc.get("id")
        entry = {k: loc.get(k) for k in ("id", "name", "serviceId", "accountId", "createdAt", "onboardingStatus")
                 if loc.get(k) is not None}
        try:
            entry["serviceLevel"] = c.request("GET", f"/Customers/{cid}/locations/{lid}/serviceLevel")
        except PlumeError as e:
            entry["serviceLevel"] = f"unavailable: {str(e)[:120]}"
        nodes = c.request("GET", f"/Customers/{cid}/locations/{lid}/nodes")
        nodes = nodes.get("nodes", nodes) if isinstance(nodes, dict) else nodes
        entry["nodes"] = [{k: n.get(k) for k in NODE_FIELDS if n.get(k) is not None} for n in nodes or []]
        out["locations"].append(entry)
    emit(out, args)
    return 0


def cmd_spec(args: argparse.Namespace) -> int:
    c = client_for(args)
    result = c.request("GET", "/explorer/swagger.json", raw_path=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    info = result.get("info", {})
    print(f"wrote {args.output}: {info.get('title')} {info.get('version')}, {len(result.get('paths', {}))} paths")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="plume", description="Plume Cloud API CLI (Fiber Fast Homes)")
    sub = p.add_subparsers(dest="command")

    def common(sp, out=True):
        sp.add_argument("--instance", help="instance slug, e.g. ffh (or set PLUME_DEFAULT_INSTANCE)")
        sp.add_argument("--timeout", type=float, default=60.0)
        if out:
            sp.add_argument("--show-secrets", action="store_true", help="don't mask password/PSK/key/token fields")
            sp.add_argument("--output", "-o", help="write JSON to this file instead of stdout")

    sub.add_parser("instances", help="list Plume instances and credential status").set_defaults(func=cmd_instances)

    sp = sub.add_parser("token", help="mint or reuse a bearer token (auth check)")
    common(sp, out=False)
    sp.add_argument("--force", action="store_true", help="ignore the cache and mint a new token")
    sp.set_defaults(func=cmd_token)

    sp = sub.add_parser("find", help="find a customer by email, name, node serial, location ID or Plume accountId")
    common(sp)
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("--account", help="Plume accountId (FFH: the Sonar account ID on many customers (2026-11-10); else Plume's UUID or an unreviewed number)")
    g.add_argument("--email")
    g.add_argument("--name")
    g.add_argument("--location", help="Plume location ID")
    g.add_argument("--serial", help="node (gateway or pod) serial number")
    sp.add_argument("--partial", action="store_true", help="prefix match instead of exact")
    sp.add_argument("--limit", type=int, help="max customers returned (default 20; not with --serial)")
    sp.add_argument("--claimed-only", action="store_true", help="with --serial: ignore unclaimed inventory")
    sp.set_defaults(func=cmd_find)

    sp = sub.add_parser("summary", help="a customer's locations, service level and nodes (state, health)")
    common(sp)
    sp.add_argument("customer_id")
    sp.add_argument("--location", help="only this location ID")
    sp.set_defaults(func=cmd_summary)

    sp = sub.add_parser("spec", help="download the instance's live Swagger spec")
    common(sp, out=False)
    sp.add_argument("--output", "-o", required=True)
    sp.set_defaults(func=cmd_spec)

    for method in ("get", "post", "put", "patch", "delete"):
        sp = sub.add_parser(method, help=f"HTTP {method.upper()}" + ("" if method == "get" else
                                                                    " (needs --yes unless a read-only stats POST)"))
        sp.add_argument("path", help="API path relative to /api, e.g. /Customers/<id>/locations")
        common(sp)
        sp.add_argument("--params", nargs="*", default=[], help="query params as key=value")
        sp.add_argument("--form", nargs="*", default=[], help="form fields as key=value (most Plume writes)")
        sp.add_argument("--data", help="JSON request body (string or @file.json)")
        sp.add_argument("--yes", action="store_true", help="required for writes")
        sp.set_defaults(func=cmd_api, method=method)

    args = p.parse_args(argv)
    if not args.command:
        p.print_help()
        return 2
    try:
        return args.func(args)
    except PlumeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
