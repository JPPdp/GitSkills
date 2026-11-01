#!/usr/bin/env python3
"""Minimal NetBox REST CLI for InfoWest's and Fiber Fast Homes' instances. Stdlib only.

Instances: --instance iw (default, https://netbox.infowest.com) or --instance ffh
      (https://netbox.ffh.infowest.com). They are separate NetBoxes with separate
      data and tokens.
Auth: in ~/.config/infowest/.env (auto-loaded; exported vars win). iw reads
      NETBOX_TOKEN, ffh reads NETBOX_FFH_TOKEN. Required: LOGIN_REQUIRED means
      even /api/status/ 403s without one.
URL:  NETBOX_URL (iw) or NETBOX_<SLUG>_URL overrides a built-in URL or adds an instance.

Examples:
  python3 nb.py get /api/tenancy/tenants/ --params q=example
  python3 nb.py get /api/ipam/prefixes/ --params tag=synced-from-ipadmin --all
  python3 nb.py count /api/dcim/sites/
  python3 nb.py post /api/ipam/prefixes/ --data '{"prefix":"10.9.8.0/24","status":"reserved"}'
  python3 nb.py patch /api/dcim/devices/123/ --data '{"status":"inventory"}'
  python3 nb.py delete /api/dcim/devices/123/ --data '{"changelog_message":"why"}'   # prints null on 204
  python3 nb.py upload-image 42 r630.front.png --field front_image   # device-type elevation image
  python3 nb.py status
  python3 nb.py --instance ffh get /api/circuits/circuits/ --params q=123456

Output is always JSON (a 204 No Content prints `null`), so wrappers can
json.loads() every result.
"""
from __future__ import annotations  # dict | None annotations on Python 3.9 (macOS system python3)

import argparse
import json
import mimetypes
import os
import ssl
import sys
import uuid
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

INSTANCES = {
    "iw": "https://netbox.infowest.com",
    "ffh": "https://netbox.ffh.infowest.com",
}


def use_instance(slug: str = "iw") -> str:
    """Point this process at one instance and return its base URL.

    iw keeps the original NETBOX_URL / NETBOX_TOKEN names; any other slug reads
    NETBOX_<SLUG>_URL (else the built-in URL) and NETBOX_<SLUG>_TOKEN.
    """
    slug = slug.lower()
    if slug == "iw":
        return (os.environ.get("NETBOX_URL") or INSTANCES["iw"]).rstrip("/")
    key = f"NETBOX_{slug.upper()}"
    base = os.environ.get(f"{key}_URL") or INSTANCES.get(slug)
    if not base:
        sys.exit(f"unknown NetBox instance {slug!r}. Known: {', '.join(INSTANCES)} (add one with {key}_URL)")
    token = os.environ.get(f"{key}_TOKEN")
    if not token:
        sys.exit(f"{key}_TOKEN is not set. Add it to ~/.config/infowest/.env "
                 f"(a token from {base}, user menu > API Tokens).")
    os.environ["NETBOX_TOKEN"] = token  # build_request reads NETBOX_TOKEN
    return base.rstrip("/")


def build_request(url: str, method: str = "GET", data: dict | None = None) -> urllib.request.Request:
    token = os.environ.get("NETBOX_TOKEN")
    if not token:
        sys.exit("NETBOX_TOKEN is not set. Generate one in the NetBox UI (user menu > API Tokens).")
    # v2 tokens (created on NetBox 4.5+) start with nbt_ and use Bearer;
    # legacy v1 tokens use the Token scheme. Wrong scheme = silent 403.
    scheme = "Bearer" if token.startswith("nbt_") else "Token"
    headers = {
        "Authorization": f"{scheme} {token}",
        "Accept": "application/json",
    }
    body = None
    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode()
    return urllib.request.Request(url, data=body, headers=headers, method=method)


def call(url: str, method: str = "GET", data: dict | None = None) -> dict | None:
    req = build_request(url, method, data)
    try:
        with urllib.request.urlopen(req, context=ssl.create_default_context()) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        sys.exit(f"HTTP {e.code} {e.reason} on {method} {url}\n{detail}{_token_hint(e.code, method, detail)}")


def _token_hint(code: int, method: str, detail: str) -> str:
    """Name the token setting behind a 403 whose message doesn't say which one."""
    if code != 403:
        return ""
    if "not permitted to authenticate using this token" in detail:
        return ("\nhint: the token's Allowed IPs list leaves out this machine's address. "
                "Add it (or clear the list) under user menu > API Tokens.")
    if method != "GET" and "do not have permission" in detail:
        return ("\nhint: on a write this usually means the token has Write enabled unchecked "
                "(user menu > API Tokens), else your user lacks permission on this object type.")
    return ""


def upload_image(base: str, type_id: str, path: str, field: str, message: str | None) -> dict | None:
    """Multipart PATCH of a device-type elevation image (front_image / rear_image).

    JSON cannot carry a file, so this is the one call that bypasses build_request's
    JSON body. The community netbox-community/devicetype-library repo's
    elevation-images/<Vendor>/ tree is the usual source of these PNG/JPG files.
    """
    boundary = uuid.uuid4().hex
    fname = os.path.basename(path)
    ctype = mimetypes.guess_type(fname)[0] or "application/octet-stream"
    with open(path, "rb") as fh:
        blob = fh.read()
    parts = []
    if message:
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"changelog_message\"\r\n\r\n{message}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{fname}\"\r\n"
                 f"Content-Type: {ctype}\r\n\r\n".encode() + blob + b"\r\n")
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    req = build_request(with_params(base, f"/api/dcim/device-types/{type_id}/", []), "PATCH")
    req.data = body
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        with urllib.request.urlopen(req, context=ssl.create_default_context()) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} {e.reason} on PATCH device-type {type_id}\n{e.read().decode(errors='replace')}")


def with_params(base: str, path: str, params: list[str]) -> str:
    url = base.rstrip("/") + "/" + path.lstrip("/")
    if not urllib.parse.urlparse(url).path.endswith("/"):
        url += "/"  # NetBox requires trailing slashes
    if params:
        pairs = [tuple(p.split("=", 1)) for p in params]
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(pairs)
    return url


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instance", default="iw",
                    help="iw (InfoWest, default) or ffh (Fiber Fast Homes): separate NetBoxes, separate data")
    ap.add_argument("verb", choices=["get", "post", "patch", "put", "delete", "count", "status", "upload-image"])
    ap.add_argument("path", nargs="?", help="API path, e.g. /api/dcim/sites/ (upload-image: the device-type id)")
    ap.add_argument("file", nargs="?", help="upload-image only: image file to upload")
    ap.add_argument("--params", nargs="*", action="extend", default=[],
                    help="query params as key=value; may be given once with several values or repeated")
    ap.add_argument("--data", help="JSON body (string) for post/patch/put")
    ap.add_argument("--all", action="store_true", help="follow pagination and return every result")
    ap.add_argument("--brief", action="store_true", help="add brief=true (minimal representation)")
    ap.add_argument("--field", choices=["front_image", "rear_image"], default="front_image",
                    help="upload-image only: which elevation image to set")
    ap.add_argument("--message", help="upload-image only: changelog_message for the write")
    args, extra = ap.parse_known_args()
    # Bare key=value pairs land either in the upload-image `file` slot (silently ignored, so
    # an unfiltered result looked like an answer) or, past another flag such as --all, in
    # argparse's leftovers. On reads they can only be filters, so fold them in; on writes
    # they may have meant body data, so refuse rather than guess.
    if args.file and args.verb != "upload-image":
        extra.insert(0, args.file)
        args.file = None
    stray = [t for t in extra if t.startswith("-") or "=" not in t]
    if stray:
        ap.error(f"unrecognized arguments: {' '.join(stray)}")
    if extra and args.verb not in ("get", "count"):
        ap.error(f"{args.verb}: pass query params with --params and a body with --data, not bare: {' '.join(extra)}")
    args.params.extend(extra)
    bad = [p for p in args.params if "=" not in p]
    if bad:
        ap.error(f"--params expects key=value, got: {' '.join(bad)}")

    base = use_instance(args.instance)

    if args.verb == "status":
        print(json.dumps(call(base + "/api/status/"), indent=2))
        return

    if not args.path:
        ap.error("path is required for this verb")

    if args.verb == "upload-image":
        if not args.file:
            ap.error("upload-image needs <type-id> <file>")
        print(json.dumps(upload_image(base, args.path, args.file, args.field, args.message), indent=2))
        return

    params = list(args.params)
    if args.brief:
        params.append("brief=true")

    if args.verb == "count":
        url = with_params(base, args.path, params + ["limit=1"])
        result = call(url)
        # Stdout stays JSON-only: a response without a count (detail endpoint, 204)
        # is an error on stderr rather than a prose sentinel a wrapper would parse.
        if not isinstance(result, dict) or "count" not in result:
            sys.exit(f"no count in response from {url} (is this a list endpoint?)")
        print(json.dumps(result["count"]))
        return

    if args.verb == "get":
        url = with_params(base, args.path, params)
        result = call(url)
        if args.all and isinstance(result, dict) and "results" in result:
            rows = result["results"]
            while result.get("next"):
                result = call(result["next"])
                rows.extend(result["results"])
            result = {"count": len(rows), "results": rows}
        print(json.dumps(result, indent=2))
        return

    # write verbs
    data = json.loads(args.data) if args.data else None
    if args.verb in ("post", "patch", "put") and data is None:
        ap.error(f"{args.verb} requires --data")
    url = with_params(base, args.path, params)
    result = call(url, args.verb.upper(), data)
    # A 204 (delete) prints JSON null rather than a prose sentinel so callers can
    # json.loads() every nb.py result (the old "OK (no content)" crashed wrappers).
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
