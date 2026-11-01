#!/usr/bin/env python3
"""Netsapiens API CLI — v1 object/action and v2 REST, stdlib only.

Usage:
  ns.py v1 <object> <action> [key=value ...] [--yes] [--show-secrets]
  ns.py v2 <path> [key=value ...] [--paginate [--max-pages N]] [--method GET|POST|PUT|PATCH|DELETE] [--yes] [--show-secrets]
  ns.py devices <domain> [--unregistered] [--json]   # SIP registration state per device
  ns.py subs [<domain>] [--json]                     # event subscription (webhook) health
  ns.py inventory [<domain>] [--json]                # user/device/DID/active-call counts
  ns.py token            # show/refresh the cached OAuth token (prints expiry, never the token)

Writes are dry runs until --yes: a v1 action other than read/count/report, or a
v2 --method other than GET, prints what it would send and exits 2. v1
credentials are full-power, so confirm the change with the user first.
A v1 read that comes back exactly full (100 rows with no limit=, or exactly
limit= rows) prints a truncation warning on stderr. Both APIs return passwords and
PINs in clear (v1 mac *_pass, v2 device-sip-registration-password,
voicemail-login-pin, ...), and a recording's file-access-url carries an auth= token:
those values print as "***" unless --show-secrets is given.
--paginate (GET only) stops after --max-pages pages (default 200, 100 rows each)
and warns if more may exist.

Env (see .env.sample):
  NS_API_HOST     e.g. https://nms-tdc.infowest.com
  NS_TOKEN        static v2 API key (if set, used for both v1 and v2; no OAuth needed)
  NS_CLIENT_ID / NS_CLIENT_SECRET / NS_USERNAME / NS_PASSWORD   OAuth password grant
  NS_CA_BUNDLE    CA chain file for the NMS host (preferred fix for TLS errors)
  NS_INSECURE=1   skip TLS verification, last resort (NMS cert chain has had issues historically)
  Vars may also live in ~/.config/infowest/.env (shared InfoWest env file).

devices, subs and inventory are read-only views that work with a read-only API
key. They fetch whole lists and exit 1 rather than report a partial one.

Examples:
  ns.py v2 domains/iwoffice/callqueues limit=200
  ns.py devices iwoffice --unregistered
  ns.py v2 domains/iwoffice/cdrs "start_date=2026-07-10 00:00:00" "end_date=2026-07-11 00:00:00" --paginate
  ns.py v1 callqueue read domain=iwoffice
  ns.py v1 phonenumber read "dialplan=DID Table" "matchrule_LIKE=%5551212%"
"""
import datetime
import hashlib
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

CACHE_DIR = os.path.join(
    os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "netsapiens")
PAGE_SIZE = 100  # /cdrs silently degrades its schema above ~100 — never raise this
MAX_PAGES = 200  # runaway guard for --paginate (a server that ignores start never ends)
# Non-CDR lists return their full schema at any limit (only /cdrs degrades above 100),
# so the task views ask for everything at once and check the row count afterwards.
LIST_LIMIT = 5000
V1_READ_ACTIONS = {"read", "count", "report"}
V1_DEFAULT_LIMIT = 100  # rows `mac read` returns when no limit= is passed
# Positional arguments set these; as key=value they would override the action the
# write gate just checked.
V1_RESERVED_KEYS = {"object", "action", "format"}
# Fields whose values are credentials. Suffixes rather than substrings so that
# language-token and directory-name-number-dtmf-mapping stay readable.
SECRET_SUFFIXES = ("_pass", "-pass", "_pin", "-pin", "_token")
# Exact names are lowercase (is_secret_key lowercases the key). `key` (POST /apikeys) and
# `token` (POST /jwt) are deliberately absent: those responses show a new credential
# once, and masking them would throw it away.
SECRET_NAMES = {"smtp_pwd", "pwd_hash", "authentication_key", "client_secret",
                "client-secret", "sipsipauthkey", "pin", "passcode", "meeting-passcode"}
# Query parameters that make a URL a bearer credential (a recording's file-access-url
# carries auth=, and anyone holding the URL can download the audio).
SECRET_URL_PARAMS = {"auth", "token", "access_token"}
SECRET_URL_RE = re.compile(
    r"([?&](?:%s)=)[^&#\s\"'<>]+" % "|".join(sorted(SECRET_URL_PARAMS)), re.IGNORECASE)


def die(msg, code=1):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def env(name, required=False):
    val = os.environ.get(name, "")
    if required and not val:
        die(f"{name} not set (see .env.sample)")
    return val


def ssl_context():
    # Prefer a custom CA bundle (NS_CA_BUNDLE) over disabling verification.
    ca = os.environ.get("NS_CA_BUNDLE")
    ctx = ssl.create_default_context(cafile=ca or None)
    if os.environ.get("NS_INSECURE") == "1":
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def http(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, context=ssl_context(), timeout=60) as res:
            return res.status, res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def cache_path(host):
    """Token cache file for this host + OAuth identity, so switching accounts can't
    reuse another account's token."""
    ident = "\n".join([host, env("NS_CLIENT_ID"), env("NS_USERNAME")])
    return os.path.join(CACHE_DIR, f"token-{hashlib.sha256(ident.encode()).hexdigest()[:16]}.json")


def oauth_token(host):
    """Password-grant login with file-based caching (expires_in - 60s), mirroring Hermes."""
    cache = cache_path(host)
    if os.path.exists(cache):
        try:
            cached = json.load(open(cache, encoding="utf-8"))
            if cached.get("expires_at", 0) > time.time():
                return cached["access_token"]
        except (ValueError, KeyError):
            pass
    body = urllib.parse.urlencode({
        "grant_type": "password",
        "client_id": env("NS_CLIENT_ID", True),
        "client_secret": env("NS_CLIENT_SECRET", True),
        "username": env("NS_USERNAME", True),
        "password": env("NS_PASSWORD", True),
    }).encode()
    status, text = http(f"{host}/ns-api/oauth2/token/", data=body,
                        headers={"Content-Type": "application/x-www-form-urlencoded"})
    if status != 200:
        die(f"oauth login failed: HTTP {status}: {text[:300]}")
    data = json.loads(text)
    data["expires_at"] = time.time() + int(data.get("expires_in", 3600)) - 60
    os.makedirs(CACHE_DIR, exist_ok=True)
    # Created 0600 so the token is never briefly world-readable on POSIX. Windows
    # ignores the mode; there the user-profile directory's ACL is the protection.
    fd = os.open(cache, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.chmod(cache, 0o600)
    return data["access_token"]


def bearer(host):
    return env("NS_TOKEN") or oauth_token(host)


def take_opt(args, name):
    """Remove `name VALUE` from args; returns (value or None, remaining args)."""
    if name not in args:
        return None, args
    i = args.index(name)
    if i + 1 >= len(args) or args[i + 1].startswith("--"):
        die(f"{name} needs a value")
    return args[i + 1], args[:i] + args[i + 2:]


def dry_run(what):
    print(f"dry run: would send {what}", file=sys.stderr)
    die("this is a write; confirm it with the user, then re-run with --yes", 2)


def parse_kv(args):
    params, flags = {}, []
    for a in args:
        if a.startswith("--"):
            flags.append(a)
        elif "=" in a:
            k, v = a.split("=", 1)
            params[k] = v
        else:
            die(f"expected key=value or --flag, got: {a}")
    return params, flags


def is_secret_key(key):
    k = key.lower()
    return "password" in k or k.endswith(SECRET_SUFFIXES) or k in SECRET_NAMES


def redact_url(val):
    """Return the text with credential query values in its URLs replaced by ***, or None
    if it has none. Works on a bare URL and on one embedded in other text."""
    redacted = SECRET_URL_RE.sub(r"\1***", val)
    return redacted if redacted != val else None


def mask_secrets(body):
    """Replace non-empty credential values with "***", at any depth; returns how many."""
    masked = 0
    if isinstance(body, dict):
        for key, val in body.items():
            if isinstance(val, (dict, list)):
                masked += mask_secrets(val)
            elif val and is_secret_key(key):
                body[key] = "***"
                masked += 1
            elif isinstance(val, str) and ("http://" in val or "https://" in val):
                redacted = redact_url(val)
                if redacted:
                    body[key] = redacted
                    masked += 1
    elif isinstance(body, list):
        for item in body:
            masked += mask_secrets(item)
    return masked


def mask_and_note(body):
    masked = mask_secrets(body)
    if masked:
        print(f"note: masked {masked} password/PIN/token values; pass --show-secrets "
              "only if the values themselves are needed", file=sys.stderr)


def emit(text, status, path="", mask=True):
    if not text.strip():
        print(f"HTTP {status} (empty body)", file=sys.stderr)
        return None
    try:
        body = json.loads(text)
    except ValueError:
        print(f"HTTP {status} — non-JSON body (v1 without format=json returns XML; "
              f"some errors are HTML with status 200):", file=sys.stderr)
        print(text[:2000])
        # Exit non-zero: the documented HTML-with-200 error must not look like success.
        sys.exit(1)
    # Silent scope-denial tripwire: statistics endpoints return 200+empty when the
    # key's role lacks permission — never trust a bare 200 there.
    if "statistics" in path and status == 200:
        empty = body == [] or (isinstance(body, dict) and body and
                               all(v == [] for v in body.values()))
        if empty:
            print("WARNING: 200 + empty on a /statistics/* endpoint — this key may "
                  "lack statistics scope (denial is silent and per key), or the "
                  "window had no calls. Verify against a known-busy 7-day window.",
                  file=sys.stderr)
    if mask:
        mask_and_note(body)
    print(json.dumps(body, indent=2))
    return body


def die_http(status, text, where=""):
    """Exit on an HTTP error; a 404 "No Route Found" gets the spelling-before-build hint."""
    where = f" {where}" if where else ""
    if status == 404 and "No Route Found" in text:
        die(f"HTTP 404{where}: {text[:200]}\nNot routed on this server: check the path's "
            "spelling against references/openapi.json; if it isn't in the spec, it may need "
            "a newer platform release (ns.py v2 version).")
    die(f"HTTP {status}{where}: {text[:500]}")


def cmd_v1(args):
    if len(args) < 2:
        die("usage: ns.py v1 <object> <action> [key=value ...] [--yes] [--show-secrets]")
    obj, action, rest = args[0], args[1], args[2:]
    params, flags = parse_kv(rest)
    reserved = sorted(k for k in params if k.lower() in V1_RESERVED_KEYS)
    if reserved:
        die(f"{', '.join(reserved)} can't be passed as key=value: object and action are "
            "the two positional arguments, and format is always json")
    host = env("NS_API_HOST", True)
    form = {"object": obj, "action": action, "format": "json", **params}
    if action.lower() not in V1_READ_ACTIONS and "--yes" not in flags:
        dry_run(f"POST {host}/ns-api/ {urllib.parse.urlencode(form)}")
    status, text = http(f"{host}/ns-api/", data=urllib.parse.urlencode(form).encode(),
                        headers={"Content-Type": "application/x-www-form-urlencoded",
                                 "Authorization": f"Bearer {bearer(host)}"})
    write_actions = {"update", "delete", "deleteall", "upload", "create"}
    if action in write_actions and status == 202:
        print(f"HTTP 202 Accepted — v1 write succeeded ({obj} {action})")
        return
    if status not in (200, 202):
        die(f"HTTP {status}: {text[:500]}")
    is_read = action.lower() == "read"
    body = emit(text, status, mask="--show-secrets" not in flags)
    # Some v1 reads (mac, at least) silently stop at 100 rows when no limit is
    # passed, and any read stops at an explicit limit; either way a full-looking
    # 200 may be a truncated inventory.
    try:
        full = int(params.get("limit") or V1_DEFAULT_LIMIT)
    except ValueError:
        full = V1_DEFAULT_LIMIT
    if is_read and isinstance(body, list) and len(body) == full:
        print(f"WARNING: exactly {full} rows, the "
              f"{'limit' if params.get('limit') else 'default cap with no limit='}, so "
              f"this {obj} read may be truncated. Re-run with a larger limit=; if "
              f"{obj} supports count, compare with '{obj} count' using the same filters.",
              file=sys.stderr)


def cmd_v2(args):
    if not args:
        die("usage: ns.py v2 <path> [key=value ...] [--paginate [--max-pages N]] [--method M] "
            "[--yes] [--show-secrets]")
    path, rest = args[0].lstrip("/"), args[1:]
    method, rest = take_opt(rest, "--method")
    method = (method or "GET").upper()
    max_pages, rest = take_opt(rest, "--max-pages")
    try:
        max_pages = int(max_pages) if max_pages is not None else MAX_PAGES
    except ValueError:
        max_pages = 0
    if max_pages < 1:
        die("--max-pages needs a whole number of 1 or more")
    params, flags = parse_kv(rest)
    paginate = "--paginate" in flags
    if paginate and method != "GET":
        die("--paginate only works with GET (it would repeat the request once per page)")
    host = env("NS_API_HOST", True)
    if method != "GET" and "--yes" not in flags:
        dry_run(f"{method} {host}/ns-api/v2/{path} with body {json.dumps(params)}")
    headers = {"Authorization": f"Bearer {bearer(host)}", "Accept": "application/json"}

    def call(extra):
        qs = urllib.parse.urlencode({**params, **extra})
        url = f"{host}/ns-api/v2/{path}" + (f"?{qs}" if qs and method == "GET" else "")
        data = None
        if method != "GET":
            data = json.dumps(params).encode()
            headers["Content-Type"] = "application/json"
        return http(url, data=data, headers=headers, method=method)

    if not paginate:
        if "cdrs" in path and int(params.get("limit", 0) or 0) > 100:
            print("WARNING: limit>100 on /cdrs silently switches to a reduced ~28-field "
                  "schema (callid fields vanish, transcription URLs blank). Use "
                  "limit<=100 with --paginate.", file=sys.stderr)
        status, text = call({})
        if status >= 400:
            die_http(status, text)
        body = emit(text, status, path, mask="--show-secrets" not in flags)
        # Netsapiens returns 100 rows when no limit is passed, and stops at an explicit
        # limit, with NO truncation signal — an exactly-full response is probably
        # incomplete. (/cdrs is the exception: its limit must stay at 100 or below.)
        if isinstance(body, list):
            try:
                cap = int(params.get("limit") or PAGE_SIZE)
            except ValueError:
                cap = PAGE_SIZE
            if "cdrs" in path:
                cap = min(cap, PAGE_SIZE)
            if len(body) == cap:
                print(f"WARNING: response has exactly {cap} rows, the "
                      f"{'limit' if params.get('limit') else 'default page size'} — "
                      "Netsapiens truncates without any marker. Re-run with --paginate "
                      "for the full set.", file=sys.stderr)
        return

    # limit=100 + start offset pagination (the only safe /cdrs pattern — see v2-rest-api.md)
    rows, start, prev = [], 0, None
    for _ in range(max_pages):
        status, text = call({"limit": PAGE_SIZE, "start": start})
        if status >= 400:
            die_http(status, text, f"at start={start}")
        try:
            page = json.loads(text)
        except ValueError:
            die(f"non-JSON page at start={start}: {text[:300]}")
        if not isinstance(page, list):
            die(f"--paginate expects an array response, got {type(page).__name__}")
        if page and page == prev:
            die(f"page start={start} repeats the previous page: this endpoint ignores "
                "start, so --paginate can't page it")
        prev = page
        rows.extend(page)
        print(f"page start={start}: {len(page)} rows (total {len(rows)})", file=sys.stderr)
        if len(page) < PAGE_SIZE:
            break
        start += PAGE_SIZE
    else:
        print(f"warning: stopped at {len(rows)} rows; more may exist (use --max-pages)",
              file=sys.stderr)
    if "cdrs" in path and rows:
        missing = sum(1 for r in rows if isinstance(r, dict)
                      and not r.get("call-orig-call-id") and not r.get("call-term-call-id"))
        if missing > len(rows) / 2:
            print(f"WARNING: {missing}/{len(rows)} CDRs lack both callid fields — "
                  "reduced-schema signature (limit>100 flip). Results untrustworthy.",
                  file=sys.stderr)
    if "--show-secrets" not in flags:
        mask_and_note(rows)
    print(json.dumps(rows, indent=2))


def v2_get(path, params=None):
    """GET a v2 path and return the parsed JSON; any failure exits."""
    host = env("NS_API_HOST", True)
    qs = urllib.parse.urlencode(params or {})
    status, text = http(f"{host}/ns-api/v2/{path}" + (f"?{qs}" if qs else ""),
                        headers={"Authorization": f"Bearer {bearer(host)}",
                                 "Accept": "application/json"})
    if status >= 400:
        die_http(status, text, f"on {path}")
    try:
        return json.loads(text)
    except ValueError:
        die(f"non-JSON body from {path}: {text[:300]}")


def v2_count(path):
    """GET a /count path and return its total; a body without a usable total exits, since
    a missing count must not pass as zero or silently skip a completeness check."""
    body = v2_get(path)
    total = body.get("total") if isinstance(body, dict) else None
    try:
        return int(total)
    except (TypeError, ValueError):
        die(f"{path}: no usable 'total' in the count response; refusing to guess")


def v2_list(path, count_path=None):
    """Fetch a whole non-CDR list. A short list reported as complete is the failure
    these views exist to prevent, so a mismatch with the count endpoint exits 1."""
    rows = v2_get(path, {"limit": LIST_LIMIT})
    if not isinstance(rows, list):
        die(f"{path}: expected an array, got {type(rows).__name__}")
    if count_path:
        expected = v2_count(count_path)
        if len(rows) != expected:
            die(f"{path}: got {len(rows)} rows but the count endpoint says {expected}; "
                "refusing to report a partial list")
    # No count to check against (e.g. /subscriptions): a list that is exactly the
    # request limit, or exactly the 100-row default a server that ignored limit= would
    # return, can't be told from a truncated one.
    elif len(rows) in (LIST_LIMIT, PAGE_SIZE):
        die(f"{path}: got exactly {len(rows)} rows and there is no count endpoint to check "
            f"against; refusing to report a possibly partial list (try: ns.py v2 {path} "
            "--paginate)")
    return rows


def view_args(args, usage, allowed, max_pos):
    """Split positionals from flags for the task views; an unknown flag exits, because a
    mistyped filter would otherwise list everything and look like an answer."""
    pos = [a for a in args if not a.startswith("--")]
    flags = [a for a in args if a.startswith("--")]
    bad = [f for f in flags if f not in allowed]
    # A domain never starts with "-" or holds "=": that is -h or a stray key=value.
    bad += [a for a in pos if a.startswith("-") or "=" in a]
    if bad or len(pos) > max_pos:
        die(f"usage: {usage}")
    return pos, flags


def print_table(rows, cols):
    """rows: list of dicts; cols: list of (header, key)."""
    # Only a missing value prints as "-": a real 0 (error count, latency) must show.
    table = [[h for h, _ in cols]] + [
        ["-" if r.get(k) in (None, "") else str(r.get(k)) for _, k in cols] for r in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(cols))]
    for line in table:
        print("  ".join(cell.ljust(w) for cell, w in zip(line, widths)).rstrip())


DEVICE_COLS = [("device", "device"), ("user", "user"), ("state", "device-sip-registration-state"),
               ("model", "device-models-model"),
               ("user-agent", "device-sip-registration-user-agent"),
               ("ip", "device-sip-registration-ip-address"),
               ("expires", "device-sip-registration-expires-datetime"),
               ("latency_s", "device-sip-latency-seconds-current")]


def cmd_devices(args):
    pos, flags = view_args(args, "ns.py devices <domain> [--unregistered] [--json]",
                           {"--unregistered", "--json"}, 1)
    if not pos:
        die("usage: ns.py devices <domain> [--unregistered] [--json]")
    domain = urllib.parse.quote(pos[0], safe="")
    rows = v2_list(f"domains/{domain}/devices", f"domains/{domain}/devices/count")
    states = {}
    for r in rows:
        state = r.get("device-sip-registration-state") or "unknown"
        states[state] = states.get(state, 0) + 1
    print(f"{len(rows)} devices: " + ", ".join(f"{n} {s}" for s, n in sorted(states.items())),
          file=sys.stderr)
    if "--unregistered" in flags:
        rows = [r for r in rows if r.get("device-sip-registration-state") != "registered"]
    # Only the registration columns leave this function: device rows also carry the SIP
    # registration password.
    slim = [{k: r.get(k) for _, k in DEVICE_COLS} for r in rows]
    if "--json" in flags:
        print(json.dumps(slim, indent=2))
    else:
        print_table(slim, DEVICE_COLS)


def cmd_subs(args):
    pos, flags = view_args(args, "ns.py subs [<domain>] [--json]", {"--json"}, 1)
    path = (f"domains/{urllib.parse.quote(pos[0], safe='')}/subscriptions" if pos
            else "subscriptions")
    out = []
    for r in v2_list(path):
        try:
            post_host = urllib.parse.urlsplit(r.get("post-url") or "").hostname
        except ValueError:
            post_host = "(unparseable post-url)"
        out.append({"id": r.get("id"), "model": r.get("model"), "domain": r.get("domain"),
                    "status": r.get("status"), "posts": r.get("posts-count"),
                    "errors": r.get("error-count"),
                    "expires": r.get("subscription-expires-datetime"),
                    "post_host": post_host})
    if "--json" in flags:
        print(json.dumps(out, indent=2))
    else:
        print_table(out, [(k, k) for k in ("id", "model", "domain", "status", "posts",
                                           "errors", "expires", "post_host")])
    soon = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)
    for r in out:
        # The ID stays out of these lines: it is the only thing a receiver can check a
        # post against (X-Correlation-ID), and stderr ends up in logs and tickets.
        tag = f"{r['model']} subscription on {r['domain']} -> {r['post_host']}"
        if r["status"] != "active":
            print(f"WARNING: {tag} status is {r['status']!r}, not active", file=sys.stderr)
        if r["expires"]:
            try:
                expires = datetime.datetime.fromisoformat(
                    str(r["expires"]).strip().replace("Z", "+00:00"))
                if expires.tzinfo is None:  # the docs give naive datetimes as UTC
                    expires = expires.replace(tzinfo=datetime.timezone.utc)
                if expires < soon:
                    print(f"WARNING: {tag} expires {r['expires']}: within 30 days or "
                          "already past", file=sys.stderr)
            except ValueError:
                print(f"WARNING: {tag} has an expiry this script can't parse "
                      f"({r['expires']!r}); check it by hand", file=sys.stderr)
        if int(r["errors"] or 0):
            print(f"note: {tag} has {r['errors']} failed posts of {r['posts']}; the counter "
                  "is cumulative, so compare two reads to see if it is still rising",
                  file=sys.stderr)


def cmd_inventory(args):
    pos, flags = view_args(args, "ns.py inventory [<domain>] [--json]", {"--json"}, 1)
    out = {}
    if pos:
        base = f"domains/{urllib.parse.quote(pos[0], safe='')}"
        for label, path in (("users", "users/count"), ("devices", "devices/count"),
                            ("phone_numbers", "phonenumbers/count"),
                            ("active_calls", "calls/count")):
            out[label] = v2_count(f"{base}/{path}")
    else:
        domains = v2_list("domains", "domains/count")
        out["domains"] = len(domains)
        for label, path in (("phone_numbers", "phonenumbers/count"),
                            ("provisioned_phones", "phones/count"),
                            ("connections", "connections/count")):
            out[label] = v2_count(path)
        print("note: users_configured and active_calls* are sums of per-domain figures; a "
              "call between two tenants may be counted in both", file=sys.stderr)
        for label, key in (("users_configured", "count-users-configured"),
                           ("active_calls", "active-calls-total-current"),
                           ("active_calls_offnet", "active-calls-offnet-current")):
            out[label] = sum(int(d.get(key) or 0) for d in domains)
    if "--json" in flags:
        print(json.dumps(out, indent=2))
    else:
        for label, value in out.items():
            print(f"{label.ljust(20)} {value}")


def cmd_token(_args):
    host = env("NS_API_HOST", True)
    if env("NS_TOKEN"):
        print("using static NS_TOKEN (no OAuth)")
        return
    oauth_token(host)
    cache = cache_path(host)
    left = int(json.load(open(cache, encoding="utf-8"))["expires_at"] - time.time())
    print(f"token ok: expires in {left // 60} min (cached at {cache})")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    cmd, args = sys.argv[1], sys.argv[2:]
    {"v1": cmd_v1, "v2": cmd_v2, "token": cmd_token, "devices": cmd_devices,
     "subs": cmd_subs, "inventory": cmd_inventory}.get(
        cmd, lambda a: die(f"unknown command: {cmd}"))(args)


if __name__ == "__main__":
    main()
