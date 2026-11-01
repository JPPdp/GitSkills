#!/usr/bin/env python3
"""Read-only CLI for the Sage Intacct REST API (https://api.intacct.com/ia/api/v1).

Reads only: inventory (items, stock by warehouse, serial/lot availability,
warehouses), general ledger (accounts, activity rollups, journal lines,
queued reports), entities, object models, and the generic query service.
The client refuses any POST outside the read-only services (query, the
standard report runs, OAuth token), so no record can be created, changed, or
deleted from here even if the Web Services user's role would allow it.

Auth is the OAuth 2.0 client credentials grant: a client ID/secret from an
app registered against Boston Omaha's Web Services license (sender ID), plus
a Web Services user that the company has authorized for that client ID. A
fresh token is requested per run and never written to disk. Credentials come
from INTACCT_<SLUG>_* variables, which may live in ~/.config/infowest/.env.

Intacct is one multi-entity company for all of Boston Omaha Broadband; each
sister company is an entity. The token is pinned to INTACCT_<SLUG>_ENTITY_ID
(InfoWest: E19) by logging in as user@company|entity. InfoWest's Web Services
users are limited to E19, so --entity / --top-level only matter for a user that
BoB has allowed more than one entity.

Sign-in instances (INTACCT_<SLUG>_AUTH=signin) run as a person instead: `login`
sends them through Intacct's own sign-in (authorization code + PKCE), and every
command after that reads with that person's Intacct permissions. The refresh
token is kept in a file only that user can read; access tokens are refreshed
per entity, so --entity / --top-level switch within what the login allows.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

DEFAULT_API_URL = "https://api.intacct.com/ia/api/v1"
# Cloudflare in front of api.intacct.com bans urllib's default "Python-urllib/3.x" agent
# (403, error 1010 "browser_signature_banned") before Intacct sees the request.
USER_AGENT = "infowest-sage-intacct-api/1.0"
ENV_PREFIX = "INTACCT"
# Sign-in instances: Intacct redirects here after the person approves. It must match a
# Redirect URI on the app exactly; the developer console rejects localhost (2026-10-14).
# The app must also be in the company's Authorized Client Applications (an entry for any user
# will do) and the token exchange needs the client secret, PKCE or not (2026-10-15).
DEFAULT_REDIRECT_URI = "https://www.infowest.com"
MAX_PAGE = 4000  # query service hard cap per response
# Filter values must match the field's model type (integer fields reject "0", string-typed
# quantities reject 0). The 400 names the field and the type it wanted.
# Per-warehouse inventory objects ignore entity restrictions: an E19-only login still gets
# every sister company's warehouse rows (sandbox and production, 2026-10-14), while the
# warehouse object itself is scoped. Client.query() limits these objects to the login's own
# warehouses whatever command sent the query, and `get` refuses them. That keeps other
# companies' stock off screen; it is not a security boundary, since the credentials can call
# the API directly.
WAREHOUSE_SCOPED = {"inventory-control/item-warehouse-inventory": "warehouse.id",
                    "inventory-control/item-warehouse-available-inventory": "warehouse"}
# GETs refused like writes: session/id hands out an XML API session, the login credential
# for a gateway whose functions include create/update/delete. Compared case-folded.
CREDENTIAL_GETS = {"/services/core/session/id"}
TYPE_ERROR = re.compile(r"value for the (\S+) field is of type \w+ instead of expected type (\w+)")

# POST is only ever sent to these paths (exact) or prefixes; everything else is GET.
READ_ONLY_POSTS = {"/oauth2/token", "/services/core/query",
                   "/services/core/allowed-operations/list",
                   "/oauth2/revoke"}  # logout --revoke: ends tokens, changes no company data
# Report submits only. Exact paths, so a new POST Sage adds under /services/reports/
# (or stored-reports, which can push output to cloud storage) stays blocked.
REPORT_POSTS = {f"/services/reports/{r}" for r in (
    "general-ledger/account-balance", "general-ledger/account-balance-by-dimension",
    "general-ledger/account-group-hierarchy", "general-ledger/details",
    "general-ledger/trial-balance", "inventory-control/inventory-valuation",
    "inventory-control/item-activity")}

QUERY_OPS = {"eq", "ne", "lt", "lte", "gt", "gte", "in", "notIn", "between", "notBetween",
             "contains", "notContains", "startsWith", "notStartsWith", "endsWith", "notEndsWith"}
LIST_OPS = {"in", "notIn", "between", "notBetween"}

ITEM_FIELDS = ["id", "name", "status", "itemType", "productLine.id", "quantityOnHand",
               "quantityOnOrder", "quantityReserved", "quantityAllocated", "quantityUncommitted"]
STOCK_FIELDS = ["item.id", "warehouse.id", "onHand", "onOrder", "inTransit", "onHold", "reserved",
                "allocated", "unCommitted", "averageCost", "lastReceivedDate"]
AVAILABLE_FIELDS = ["item", "itemDescription", "warehouse", "warehouseName", "bin", "serialNumber",
                    "lotNumber", "quantity.quantityLeft", "quantity.quantityReserved",
                    "quantity.quantityAllocated", "dateReceived", "unitOfMeasure"]
WAREHOUSE_FIELDS = ["id", "name", "status", "location.id", "parent.id", "entity.id"]
ENTITY_FIELDS = ["id", "name", "status", "isRoot", "baseCurrency.id", "startDate"]
ACCOUNT_FIELDS = ["id", "name", "accountType", "normalBalance", "category", "status", "entity.id"]
GL_LINE_FIELDS = ["journalEntry.id", "entryDate", "glAccount.id", "glAccount.name", "txnType",
                  "txnAmount", "journalEntry.glJournal.id", "dimensions.vendor.name", "description",
                  "documentId", "dimensions.location.id", "dimensions.department.id",
                  "dimensions.project.id", "dimensions.project.name", "state"]
GL_DETAIL_FIELDS = ["dimensions.vendor.id", "journalEntry.description"]
# gl-activity --by: each key groups on these journal-entry-line fields ("month" groups by
# entryDate and rolls the days up locally). A market is BoB's name for an Intacct project.
GL_GROUPS = {"month": ["entryDate"], "vendor": ["dimensions.vendor.id", "dimensions.vendor.name"],
             "department": ["dimensions.department.id"], "location": ["dimensions.location.id"],
             "journal": ["journalEntry.glJournal.id"],
             "market": ["dimensions.project.id", "dimensions.project.name"]}
# Projects belong to entities and a top-level read returns none (2026-10-27), so --market at
# top level reads these entities' trees, skipping any the login is refused.
TOP_LEVEL_ENTITIES = ("E19", "E16", "E23")
MARKET_IN_CHUNK = 500  # IDs per `in` filter; the chunks are OR'd (959 IDs worked, 2026-10-27)
# Credit card batches (journal CDJ) post one summary line per account, date and department,
# with no vendor. The card transaction lines behind it carry the merchant as the txn's payee.
# The txn's own description holds the cardholder's name, so it is never fetched.
CARD_LINE_FIELDS = ["creditCardTxn.id", "creditCardTxn.txnDate", "creditCardTxn.payee", "glAccount.id",
                    "txnAmount", "dimensions.department.id"]
# Open purchase orders (verified 2026-10-16, E19): states pending/inProgress are open, converted
# means fully received. Of the date fields only dueDate is filled in, and it isn't kept current.
# A partial receipt leaves the rest on a new document with a -B/-B1/-B2 suffix. On lines, price
# is the unit price; open value is quantityRemaining * unitPrice. shipByDate can't be queried (422).
PO_OPEN_STATES = ["pending", "inProgress"]
PO_FIELDS = ["key", "documentNumber", "vendor.id", "vendor.name", "state", "txnDate", "dueDate", "total"]
PO_LINE_FIELDS = ["documentHeader.key", "documentHeader.id", "lineNumber", "item.id", "lineDescription",
                  "quantity", "quantityConverted", "quantityRemaining", "unitPrice", "dimensions.warehouse.id"]


class IntacctError(Exception):
    """A user-facing error with an already-readable message."""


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Report status answers 303 when done; we want to see that, not follow it."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _safe_path(path: str) -> str:
    """Add the leading slash and collapse // and /./; refuse what would make the path the
    guard checks differ from the one sent: a '#' fragment, control characters, '..', or a
    percent-encoded '.' or '/'."""
    if "#" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise IntacctError(f"refusing path with '#' or a control character: {path!r}")
    if re.search(r"%2[ef]", path, re.I):
        raise IntacctError(f"refusing path with a percent-encoded '.' or '/': {path}")
    if ".." in path.split("/"):
        raise IntacctError(f"refusing path with '..': {path}")
    parts = [seg for seg in path.split("/") if seg not in ("", ".")]
    trail = "/" if parts and (path.endswith("/") or path.endswith("/.")) else ""
    return "/" + "/".join(parts) + trail


def _object_key(name: str) -> str:
    """A query/GET object name as WAREHOUSE_SCOPED spells it: case-folded, no '::' suffix,
    no 'objects/' prefix, no stray slashes, so a respelling can't skip the scoping."""
    parts = [seg for seg in name.split("::", 1)[0].lower().split("/") if seg not in ("", ".")]
    if parts[:1] == ["objects"]:
        parts = parts[1:]
    return "/".join(parts)


class Client:
    def __init__(self, instance: str, entity: str | None, top_level: bool, timeout: int = 120) -> None:
        slug = instance.upper()

        def env(name: str) -> str:
            return (os.environ.get(f"{ENV_PREFIX}_{slug}_{name}") or "").strip()

        self.instance = instance
        self.auth = env("AUTH").lower() or "client_credentials"
        if self.auth not in ("client_credentials", "signin"):
            raise IntacctError(f"{ENV_PREFIX}_{slug}_AUTH must be client_credentials or signin")
        self.client_id, self.client_secret = env("CLIENT_ID"), env("CLIENT_SECRET")
        self.user_id, self.company_id = env("USER_ID"), env("COMPANY_ID")
        self.redirect_uri = env("REDIRECT_URI") or DEFAULT_REDIRECT_URI
        # A sign-in instance needs no user: the person supplies it. COMPANY_ID, if set, is
        # checked at login.
        required = (("CLIENT_ID", self.client_id), ("CLIENT_SECRET", self.client_secret)) \
            if self.auth == "signin" else (
            ("CLIENT_ID", self.client_id), ("CLIENT_SECRET", self.client_secret),
            ("USER_ID", self.user_id), ("COMPANY_ID", self.company_id))
        missing = [f"{ENV_PREFIX}_{slug}_{n}" for n, v in required if not v]
        if missing:
            configured = sorted({m.group(1).lower() for k in os.environ
                                 if (m := re.fullmatch(rf"{ENV_PREFIX}_(\w+)_CLIENT_ID", k))
                                 and os.environ[k].strip() and m.group(1) != slug})
            hint = (f" Configured instances: {', '.join(configured)}; pass --instance <name> or set "
                    f"{ENV_PREFIX}_DEFAULT_INSTANCE to one of them." if configured else "")
            raise IntacctError(f"instance {instance!r}: set {', '.join(missing)} "
                               f"(env or ~/.config/infowest/.env; see the skill's .env.sample).{hint}")
        self.entity = None if top_level else (entity or env("ENTITY_ID") or None)
        self.base_url = (os.environ.get(f"{ENV_PREFIX}_API_URL") or DEFAULT_API_URL).rstrip("/")
        self.timeout = timeout
        self._token: str | None = None
        self._warehouses: list[str] | None = None
        self._opener = urllib.request.build_opener(_NoRedirect)

    @property
    def username(self) -> str:
        if self.auth == "signin":
            store = self._load_store()
            user = f"{store.get('user') or '(not signed in)'}@{store.get('company') or self.company_id}"
        else:
            user = f"{self.user_id}@{self.company_id}"
        return f"{user}|{self.entity}" if self.entity else user

    # --- personal sign-in ------------------------------------------------------

    @property
    def token_path(self) -> str:
        return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                            "infowest", "intacct-tokens", self.instance.lower() + ".json")

    def _load_store(self) -> dict[str, Any]:
        try:
            with open(self.token_path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def _save_store(self, store: dict[str, Any]) -> None:
        """Write the token file readable by this user only (0600, dir 0700; atomic replace)."""
        path = self.token_path
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        tmp = f"{path}.{os.getpid()}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(store, fh)
        os.replace(tmp, path)

    def _signin_form(self, form: dict[str, str]) -> dict[str, str]:
        form["client_id"] = self.client_id
        if self.client_secret:
            form["client_secret"] = self.client_secret
        return form

    def _signin_token(self, retry: bool = True) -> str:
        """Cached access token for this entity, else one from the stored refresh token.

        Refresh tokens rotate, so a parallel run may already have replaced ours: on a
        refused refresh, re-read the file once and retry if it changed.
        """
        store = self._load_store()
        refresh = store.get("refresh_token")
        if not refresh:
            raise IntacctError(f"not signed in on instance {self.instance!r}: run "
                               f"`intacct.py --instance {self.instance} login` in your own terminal")
        key = self.entity or ""
        cached = (store.get("access") or {}).get(key) or {}
        if cached.get("token") and cached.get("exp", 0) - time.time() > 300:
            return cached["token"]
        form = self._signin_form({"grant_type": "refresh_token", "refresh_token": refresh})
        if self.entity:
            form["entity_id"] = self.entity
        try:
            d = self._send("POST", "/oauth2/token", form=form, auth=False)
        except IntacctError:
            if retry and self._load_store().get("refresh_token") != refresh:
                return self._signin_token(retry=False)
            raise
        access = d.get("access_token") if isinstance(d, dict) else None
        if not access:
            raise IntacctError("refresh response had no access_token")
        store = self._load_store() or store
        store["refresh_token"] = d.get("refresh_token") or refresh
        store.setdefault("access", {})[key] = {
            "token": access, "exp": _jwt_claims(access).get("exp") or time.time() + int(d.get("expires_in") or 0)}
        self._save_store(store)
        return access

    def _drop_cached_token(self) -> None:
        store = self._load_store()
        if (store.get("access") or {}).pop(self.entity or "", None) is not None:
            self._save_store(store)
        self._token = None

    # --- transport -------------------------------------------------------------

    def token(self) -> str:
        if self._token is None and self.auth == "signin":
            self._token = self._signin_token()
        if self._token is None:
            body = {"grant_type": "client_credentials", "client_id": self.client_id,
                    "client_secret": self.client_secret, "username": self.username}
            d = self._send("POST", "/oauth2/token", body=body, auth=False)
            self._token = d.get("access_token") if isinstance(d, dict) else None
            if not self._token:
                raise IntacctError("token response had no access_token")
        return self._token

    def request(self, method: str, path: str, query: dict[str, Any] | None = None,
                body: Any = None, form: dict[str, str] | None = None, raw: bool = False) -> Any:
        return self._send(method, path, query, body, form, raw=raw)

    def _send(self, method: str, path: str, query: dict[str, Any] | None = None, body: Any = None,
              form: dict[str, str] | None = None, auth: bool = True, raw: bool = False) -> Any:
        path = _safe_path(path)
        self._check_read_only(method, path)
        url = self.base_url + urllib.parse.quote(path, safe="/:,@|")
        if query:
            url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v is not None})
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if auth:
            headers["Authorization"] = "Bearer " + self.token()
        data = None
        if form is not None:
            data = urllib.parse.urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        retried_auth = False
        for attempt in range(5):
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with self._opener.open(req, timeout=self.timeout) as resp:
                    payload = resp.read()
                    if raw:
                        return payload
                    return json.loads(payload) if payload.strip() else None
            except urllib.error.HTTPError as exc:
                if exc.code == 303:  # report finished; caller reads Location / body
                    return {"_status": 303, "_location": exc.headers.get("Location"),
                            **(_json_or_empty(exc.read()))}
                if exc.code == 401 and auth and self.auth == "signin" and not retried_auth:
                    # A cached access token can die early (another sign-in or refresh): get a new one.
                    retried_auth = True
                    self._drop_cached_token()
                    headers["Authorization"] = "Bearer " + self.token()
                    continue
                if exc.code in (429, 503) and attempt < 4:
                    delay = _retry_after(exc.headers) or 2 ** (attempt + 1)
                    print(f"HTTP {exc.code} (throttled), retrying in {delay}s...", file=sys.stderr)
                    time.sleep(delay)
                    continue
                self._raise(exc, path)
            except OSError as exc:
                # A read that times out or loses its connection is safe to send again. A token
                # request isn't, as a refresh may already have rotated the token, and neither is
                # a report submit, which Intacct may have queued before the connection dropped.
                # (2026-11-04: one slow document-line page failed a daily job.)
                if path in REPORT_POSTS:
                    raise IntacctError(
                        f"{method} {path}: {exc.__class__.__name__}: {exc}. Not retried: the run may "
                        "already be queued; check the report queue in Intacct before running it again") from exc
                if not auth or attempt == 4:
                    raise IntacctError(f"{method} {path}: {exc.__class__.__name__}: {exc}") from exc
                delay = 2 ** (attempt + 2)
                print(f"{exc.__class__.__name__} on {path}, retrying in {delay}s...", file=sys.stderr)
                time.sleep(delay)
        raise IntacctError(f"gave up on {path} after repeated throttling")

    @staticmethod
    def _check_read_only(method: str, path: str) -> None:
        if ".." in path.split("/"):
            raise IntacctError(f"refusing path with '..': {path}")
        if method == "GET" and path.rstrip("/").lower() in CREDENTIAL_GETS:
            raise IntacctError(f"refusing GET {path}: it issues an XML API session credential, "
                               "which this read-only CLI never fetches")
        if method == "GET":
            return
        if method == "POST" and (path in READ_ONLY_POSTS or path in REPORT_POSTS):
            return
        if method == "POST" and path.startswith("/services/reports/"):
            raise IntacctError(f"refusing POST {path}: not one of the allowed report runs ("
                               + ", ".join(sorted(r[len("/services/reports/"):] for r in REPORT_POSTS)) + ")")
        raise IntacctError(f"refusing {method} {path}: this CLI is read-only by design")

    def _raise(self, exc: urllib.error.HTTPError, path: str) -> None:
        body = _json_or_empty(exc.read())
        if body.get("cloudflare_error"):
            raise IntacctError(
                f"HTTP {exc.code} from Cloudflare in front of the API, not from Intacct: "
                f"{body.get('title') or body.get('error_name')}: {body.get('detail', '')}") from None
        err = body.get("ia::error") or (body.get("ia::result") or {}).get("ia::error") or {}
        if isinstance(err, list):
            err = err[0] if err else {}
        msg = err.get("message") or body.get("error_description") or body.get("error") or ""
        details = err.get("details") or []
        if details:
            msg += " | " + "; ".join(str(x.get("message", x)) if isinstance(x, dict) else str(x)
                                     for x in details[:5])
        support = f" (supportId {err['supportId']})" if err.get("supportId") else ""
        code = err.get("code") or (body.get("error") if isinstance(body.get("error"), str) else "") or ""
        if path == "/oauth2/token" and self.auth == "signin":
            hint = (f"your login can't use entity {self.entity!r} (try --top-level), or the entity ID is wrong"
                    if "credentials are invalid" in msg and self.entity else
                    "the client ID isn't in this company's Authorized Client Applications (any entry for "
                    "it will do; BoB adds it)" if "grant type" in msg else
                    "the client secret is wrong, or this app needs it: set "
                    f"{ENV_PREFIX}_{self.instance.upper()}_CLIENT_SECRET" if code == "invalid_client" else
                    "the sign-in has expired or was revoked, or the code was already used: run "
                    f"`intacct.py --instance {self.instance} login` again")
            raise IntacctError(f"sign-in token request failed (HTTP {exc.code}"
                               f"{', ' + code if code else ''}): {msg or 'no detail'}. Likely {hint}.") from None
        if path == "/oauth2/token" and code == "unauthorized_client":
            raise IntacctError(
                f"token request refused (unauthorized_client): {msg}. The client ID/secret are valid, but "
                f"the company hasn't authorized this client for {self.user_id!r}: an admin must add the "
                "client ID under Company > Setup > Company > Security > Authorized Client Applications "
                f"with that Web Services user ID, in the same company ({self.company_id!r}, instance "
                f"{self.instance!r}; sandbox and production are separate).") from None
        if path == "/oauth2/token" and code == "invalid_grant" and "denied" in msg:
            raise IntacctError(
                f"token request denied (invalid_grant): {msg}. The client is authorized for "
                f"{self.user_id!r} in {self.company_id!r}, but Intacct won't let that user log in: "
                "usually the Web Services user is inactive, not yet approved, has no role, or is "
                "locked. A company admin must fix the user record.") from None
        if path == "/oauth2/token":
            raise IntacctError(
                f"token request failed (HTTP {exc.code}{', ' + code if code else ''}): {msg or 'no detail'}. "
                f"Tried to log in as {self.username!r} on instance {self.instance!r}. Usual causes: wrong client "
                "secret, the client ID is not in the company's Authorized Client Applications for this "
                "Web Services user (user ID is case-sensitive), the sender ID is not authorized in this "
                "company (sandbox and production are separate), or the entity ID is wrong.") from None
        if exc.code == 401:
            raise IntacctError(f"401 unauthorized on {path}: {msg or 'token rejected'}") from None
        if exc.code == 403:
            raise IntacctError(
                f"403 forbidden on {path}: {msg or 'no permission'}{support}. The Web Services user's "
                "role or entity restrictions don't cover this object.") from None
        raise IntacctError(f"HTTP {exc.code}{' ' + code if code else ''} on {path}: {msg}{support}") from None

    # --- services --------------------------------------------------------------

    def own_warehouses(self) -> list[str]:
        """IDs of the warehouses the login's entity owns (the warehouse object is scoped)."""
        if self._warehouses is None:
            self._warehouses = [r["id"] for r in self.query(query_body("inventory-control/warehouse", ["id"]))]
        return self._warehouses

    def _scope_warehouses(self, body: dict[str, Any]) -> dict[str, Any]:
        """AND an own-warehouses filter onto queries of the WAREHOUSE_SCOPED objects."""
        field = WAREHOUSE_SCOPED.get(_object_key(body.get("object", "")))
        if not field:
            return body
        ids = self.own_warehouses()
        if not ids:
            raise IntacctError("this login owns no warehouses, so per-warehouse inventory can't be "
                               "limited to its own company; log in to an entity that has warehouses")
        filters = list(body.get("filters") or [])
        n = len(filters) + 1
        # Operators must be lowercase; an expression is only digits, parens and and/or.
        expr = str(body.get("filterExpression") or "").strip().lower()
        if expr == "or" and n > 1:
            expr = "(" + " or ".join(str(i) for i in range(1, n)) + f") and {n}"
        elif expr in ("and", "or"):
            expr = ""  # the default ANDs every filter, the new one included
        elif expr:
            expr = f"({expr}) and {n}"
        body = {k: v for k, v in body.items() if k != "filterExpression"}
        body["filters"] = filters + [{"$in": {field: ids}}]
        if expr:
            body["filterExpression"] = expr
        print(f"{self.entity or 'this login'}'s {len(ids)} warehouses only", file=sys.stderr)
        return body

    def query(self, body: dict[str, Any], limit: int | None = None,
              show_body: bool = False) -> list[dict[str, Any]]:
        """Run one query, following `next` until done or `limit` rows collected."""
        body = self._scope_warehouses(dict(body))
        if show_body:  # after scoping, so it shows what is actually sent
            print(json.dumps(body, indent=2), file=sys.stderr)
        body.setdefault("start", 1)
        rows: list[dict[str, Any]] = []
        retyped = 0
        while True:
            want = MAX_PAGE if limit is None else min(MAX_PAGE, limit - len(rows))
            body["size"] = min(body.get("size") or MAX_PAGE, want)
            try:
                d = self.request("POST", "/services/core/query", body=body)
            except IntacctError as exc:
                m = TYPE_ERROR.search(str(exc))
                if not m or retyped >= 5 or not _retype(body, m.group(1), m.group(2)):
                    raise
                retyped += 1
                print(f"note: resent {m.group(1)} as {m.group(2)} (the field's type)", file=sys.stderr)
                continue
            rows.extend(d.get("ia::result") or [])
            nxt = (d.get("ia::meta") or {}).get("next")
            if not nxt or (limit is not None and len(rows) >= limit):
                total = (d.get("ia::meta") or {}).get("totalCount")
                if total is not None and len(rows) < total:
                    print(f"{len(rows)} of {total} rows (raise --limit for more)", file=sys.stderr)
                return rows
            body["start"] = nxt


def _retype(body: dict[str, Any], field: str, kind: str) -> bool:
    """Convert filter values on `field` to the model type named in a 400; True if any changed."""
    def conv(v: Any) -> Any:
        if v is None:
            return v
        if kind == "integer":
            return int(Decimal(str(v)))
        if kind == "number":
            d = Decimal(str(v))
            return int(d) if d == d.to_integral_value() else float(d)
        if kind == "boolean":
            return str(v).lower() in ("true", "1", "yes")
        return str(v)
    conds = [cond for f in body.get("filters") or [] for cond in f.values()]
    hits = [(cond, name) for cond in conds for name in cond if name == field]
    if not hits:
        # The 400 may name only the last segment of a dotted path; retype only when that
        # points at exactly one filter, so "id" can't rewrite item.id and warehouse.id alike.
        hits = [(cond, name) for cond in conds for name in cond if name.rsplit(".", 1)[-1] == field]
        if len({name for _, name in hits}) != 1:
            return False
    changed = False
    for cond, name in hits:
        v = cond[name]
        try:
            new = [conv(x) for x in v] if isinstance(v, list) else conv(v)
        except (InvalidOperation, ValueError):
            return False  # caller re-raises the API's own 400, which names the field
        if new != v or type(new) is not type(v):
            cond[name], changed = new, True
    return changed


def _jwt_claims(token: str) -> dict[str, Any]:
    """Claims of a JWT, decoded locally (shown or cached, never trusted: no signature check)."""
    try:
        part = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        return {}


def _json_or_empty(raw: bytes) -> dict[str, Any]:
    try:
        d = json.loads(raw) if raw and raw.strip() else {}
    except ValueError:
        return {"error": raw[:300].decode("utf-8", "replace").strip()}
    return d if isinstance(d, dict) else {"result": d}


def _retry_after(headers: Any) -> int | None:
    for h in ("Retry-After", "X-IA-Throttle-Limit-Retry-After", "X-IA-TENANT-Throttle-Limit-Retry-After"):
        v = headers.get(h)
        if v and v.strip().isdigit():
            return min(int(v), 120)
    return None


# --- query building ------------------------------------------------------------

def build_filters(wheres: list[list[Any]]) -> list[dict[str, Any]]:
    """--where FIELD OP VALUE triples -> query service filter objects.

    List operators (in, notIn, between, notBetween) split a string VALUE on commas, CSV
    style, so a value containing a comma goes in double quotes: '"Acme, Inc.",Other'.
    The literal `null` means "no value". CLI values go out as strings; if the field is
    typed otherwise, Client.query() resends them with the type the API names.
    """
    out = []
    for field, op, value in wheres:
        if op not in QUERY_OPS:
            raise IntacctError(f"unknown operator {op!r}; use one of: {', '.join(sorted(QUERY_OPS))}")
        v: Any = None if value == "null" else value
        if op in LIST_OPS and not isinstance(value, list):
            v = [x.strip() for x in next(csv.reader([value], skipinitialspace=True), [])]
            if op in ("between", "notBetween") and len(v) != 2:
                raise IntacctError(f"{op} needs two comma-separated values, got {value!r}")
        out.append({f"${op}": {field: v}})
    return out


def build_order(orders: list[str]) -> list[dict[str, str]]:
    out = []
    for o in orders:
        field, _, direction = o.partition(":")
        out.append({field: (direction or "asc").lower()})
    return out


def query_body(obj: str, fields: list[str], wheres: list[list[Any]] | None = None,
               expr: str | None = None, order: list[str] | None = None,
               ignore_case: bool = False) -> dict[str, Any]:
    body: dict[str, Any] = {"object": obj, "fields": fields}
    if wheres:
        body["filters"] = build_filters(wheres)
    if expr:
        body["filterExpression"] = expr
    if order:
        body["orderBy"] = build_order(order)
    if ignore_case:
        body["filterParameters"] = {"caseSensitiveComparison": False}
    return body


# --- output ------------------------------------------------------------------

def emit(rows: Any, a: argparse.Namespace, columns: list[str] | None = None) -> None:
    if a.json or not isinstance(rows, list):
        json.dump(rows, sys.stdout, indent=2, default=str)
        print()
        return
    if not rows:
        print("(no rows)", file=sys.stderr)
        return
    if columns is None or a.all_columns:
        columns = []
        for r in rows:
            columns.extend(k for k in r if k not in columns and k != "href")
    if a.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    else:
        cells = [[_cell(r.get(c)) for c in columns] for r in rows]
        widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)]
        print("  ".join(c.ljust(widths[i]) for i, c in enumerate(columns)).rstrip())
        for row in cells:
            print("  ".join(v.ljust(widths[i]) for i, v in enumerate(row)).rstrip())
    print(f"{len(rows)} rows", file=sys.stderr)


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str)
    return str(v)


def _dec(v: Any) -> Decimal:
    try:
        return Decimal(str(v)) if v not in (None, "") else Decimal(0)
    except InvalidOperation:
        return Decimal(0)


def _fields(a: argparse.Namespace, default: list[str]) -> list[str]:
    if not a.fields:
        return default
    extra = [f.strip() for f in a.fields.split(",") if f.strip()]
    return default + [f for f in extra if f not in default] if a.add else extra


def _with_search(base: list[list[Any]], text: str | None, *fields: str) -> tuple[list[list[Any]], str | None]:
    """AND the plain filters with a substring search OR'd across `fields`.

    filterExpression indexes are 1-based positions in the filters array.
    """
    search = [[f, "contains", text] for f in fields] if text else []
    if len(search) < 2:
        return base + search, None
    n = len(base)
    group = "(" + " or ".join(str(n + i + 1) for i in range(len(search))) + ")"
    return base + search, " and ".join([str(i + 1) for i in range(n)] + [group])


# --- commands ----------------------------------------------------------------

def cmd_whoami(c: Client, a: argparse.Namespace) -> None:
    """Get a token and show the identity in its JWT claims.

    The documented /oauth2/introspect endpoint answers 400 "Invalid token endpoint"
    on api.intacct.com (2026-10-14), so read the claims locally instead. They are
    shown, not trusted: the signature isn't checked.
    """
    payload = c.token().split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    d = {"instance": c.instance, "username": c.username, "api": c.base_url,
         **{k: v for k, v in claims.items() if k.lower() not in ("sessionid", "session_id")}}
    if isinstance(d.get("exp"), int):
        d["expires"] = time.strftime("%Y-%m-%d %H:%M:%S %Z", time.localtime(d["exp"]))
    emit(d, a)


def _require_signin(c: Client, command: str) -> None:
    if c.auth != "signin":
        raise IntacctError(f"{command} is for sign-in instances ({ENV_PREFIX}_<SLUG>_AUTH=signin); "
                           f"instance {c.instance!r} logs in as a Web Services user and needs no login")


def cmd_login(c: Client, a: argparse.Namespace) -> None:
    """Sign in as yourself: authorization code + PKCE through Intacct's own sign-in page."""
    _require_signin(c, "login")
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    params = {"response_type": "code", "client_id": c.client_id, "redirect_uri": c.redirect_uri,
              "state": state, "scope": "offline_access"}
    if a.no_pkce:
        # The code lands in www.infowest.com's logs and analytics; without PKCE, anyone with
        # it and the app's shared secret can redeem it first.
        print("warning: --no-pkce lets anyone who sees the redirect address and has the app's "
              "secret take this sign-in; use it only to test an app that refuses PKCE", file=sys.stderr)
    else:
        params.update(code_challenge=challenge, code_challenge_method="S256")
    url = c.base_url + "/oauth2/authorize?" + urllib.parse.urlencode(params)
    print("1. Sign in to Intacct as yourself and approve access (opening your browser):\n\n   "
          + url + "\n", file=sys.stderr)
    if not a.no_browser:
        webbrowser.open(url)
    print(f"2. The browser then lands on {c.redirect_uri}. Copy the full address from the address bar.\n"
          "   It holds a one-time code: paste it here only, never into a chat.", file=sys.stderr)
    try:
        pasted = input("   Address: ").strip()
    except EOFError:
        raise IntacctError("login needs a terminal you type into: run it yourself, not through Claude: "
                           f"python3 {os.path.abspath(__file__)} --instance {c.instance} login") from None
    q = urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query)
    if q.get("error"):
        raise IntacctError(f"Intacct refused the sign-in: {q['error'][0]} {q.get('error_description', [''])[0]}")
    code = q.get("code", [""])[0]
    if not code:
        raise IntacctError("no ?code= in that address; paste the whole address after signing in")
    if q.get("state", [""])[0] != state:
        raise IntacctError("that address is from a different sign-in; run login again and use the new one")
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": c.redirect_uri}
    if not a.no_pkce:
        form["code_verifier"] = verifier
    d = c._send("POST", "/oauth2/token", auth=False, form=c._signin_form(form))
    access, refresh = (d or {}).get("access_token"), (d or {}).get("refresh_token")
    if not access or not refresh:
        raise IntacctError("Intacct returned no " + ("access" if not access else "refresh")
                           + " token (scope offline_access not granted?)")
    claims = _jwt_claims(access)
    company = claims.get("cnyId")
    if c.company_id and company and company != c.company_id:
        raise IntacctError(f"you signed in to company {company!r}, but instance {c.instance!r} is for "
                           f"{c.company_id!r}; nothing saved. Sign in to the right company and run login again")
    c._save_store({"user": claims.get("userId"), "company": company, "refresh_token": refresh,
                   "signed_in": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
                   "access": {claims.get("entityId") or "": {"token": access, "exp": claims.get("exp", 0)}}})
    print(f"Signed in as {claims.get('userId')!r} in {company!r} (token saved to {c.token_path}, "
          f"owner-only). Commands on --instance {c.instance} now run as you, in "
          f"{c.entity or 'the top level'} by default; --entity / --top-level switch within what "
          "your login allows.", file=sys.stderr)


def cmd_logout(c: Client, a: argparse.Namespace) -> None:
    """Forget the saved sign-in; --revoke also ends it at Intacct."""
    _require_signin(c, "logout")
    store = c._load_store()
    if a.revoke and store.get("refresh_token"):
        c._send("POST", "/oauth2/revoke", auth=False,
                form=c._signin_form({"token": store["refresh_token"]}))
        print("revoked at Intacct (this ends every API token of yours in this company, "
              "including other apps')", file=sys.stderr)
    try:
        os.remove(c.token_path)
        print(f"signed out: removed {c.token_path}", file=sys.stderr)
    except FileNotFoundError:
        print("not signed in on this instance", file=sys.stderr)


def cmd_entities(c: Client, a: argparse.Namespace) -> None:
    emit(c.query(query_body("company-config/entity", ENTITY_FIELDS, order=["id"])), a, ENTITY_FIELDS)


def cmd_objects(c: Client, a: argparse.Namespace) -> None:
    """List resources from the model service, filtered locally.

    The live service ignores its documented type/filter parameters (any of them
    returns []), so fetch the full list (~930 entries, one call) and filter here.
    """
    d = c.request("GET", "/services/core/model")
    rows = []
    for r in (d.get("ia::result") if isinstance(d, dict) else d) or []:
        kind, _, name = r.get("apiObject", "").partition("/")
        rows.append({"name": name, "kind": kind, "type": r.get("type"), "methods": r.get("httpMethods")})
    if a.filter:
        rx = re.compile(a.filter, re.I)
        rows = [r for r in rows if rx.search(r["name"])]
    if a.kind != "all":
        rows = [r for r in rows if r["kind"] == a.kind]
    emit(rows, a, ["name", "kind", "type", "methods"])


def _flatten_model(node: dict[str, Any], prefix: str = "") -> list[dict[str, Any]]:
    rows = []
    for name, f in (node.get("fields") or {}).items():
        if isinstance(f, dict):
            rows.append({"field": prefix + name, "type": f.get("type"), "format": f.get("format"),
                         "readOnly": f.get("readOnly"), "enum": ",".join(map(str, f.get("enum") or [])) or None})
    for kind in ("groups", "refs"):
        for name, sub in (node.get(kind) or {}).items():
            if isinstance(sub, dict):
                if kind == "refs":
                    rows.append({"field": prefix + name, "type": f"ref:{sub.get('apiObject', '')}"})
                rows.extend(_flatten_model(sub, f"{prefix}{name}."))
    for name in (node.get("lists") or node.get("ownedObjects") or {}):
        rows.append({"field": prefix + name, "type": "list (not queryable)"})
    return rows


def cmd_model(c: Client, a: argparse.Namespace) -> None:
    d = c.request("GET", "/services/core/model", {"name": a.object, "version": a.version})
    res = d.get("ia::result") if isinstance(d, dict) else d
    if (a.json and not a.search) or not isinstance(res, dict):
        emit(d, a)
        return
    rows = _flatten_model(res)
    if not rows:  # unknown shape: show it rather than an empty table
        if a.search:
            print("warning: unrecognized model shape; --search not applied", file=sys.stderr)
        emit(d, a)
        return
    if a.search:
        rows = [r for r in rows if a.search.lower() in r["field"].lower()]
    emit(rows, a, ["field", "type", "format", "readOnly", "enum"])


def cmd_query(c: Client, a: argparse.Namespace) -> None:
    if a.body:
        text = sys.stdin.read() if a.body == "-" else open(a.body, encoding="utf-8").read()
        body = json.loads(text)
        if not isinstance(body, dict) and not (isinstance(body, list)
                                               and all(isinstance(q, dict) for q in body)):
            raise IntacctError("--body must be a JSON query object or an array of them")
        if isinstance(body, list):  # multi-query arrays: one call, raw output
            if any(_object_key(str(q.get("object", ""))) in WAREHOUSE_SCOPED for q in body):
                raise IntacctError("per-warehouse inventory must be queried on its own (not in a "
                                   "query array) so it can be limited to this login's warehouses")
            emit(c.request("POST", "/services/core/query", body=body), a)
            return
    else:
        if not a.object or not a.fields:
            raise IntacctError("query needs OBJECT and --fields (or --body FILE)")
        body = query_body(a.object, [f.strip() for f in a.fields.split(",")], a.where, a.expr,
                          a.order, a.ignore_case)
    if a.as_of:
        body.setdefault("filterParameters", {})["asOfDate"] = a.as_of
    emit(c.query(body, a.limit, a.show_body), a, body.get("fields"))


def cmd_get(c: Client, a: argparse.Namespace) -> None:
    path = _safe_path(a.path if a.path.startswith("/") else f"/objects/{a.path}")
    parts = [p for p in path.split("/") if p]
    if _object_key("/".join(parts[:3])) in WAREHOUSE_SCOPED:
        # A GET can't be filtered to the login's warehouses the way Client.query is.
        raise IntacctError("get refuses per-warehouse inventory (it returns other companies' "
                           "warehouses); use stock, available or query, which limit it to this "
                           "login's warehouses")
    query = dict(kv.split("=", 1) for kv in a.query)
    d = c.request("GET", path, query or None)
    res = d.get("ia::result") if isinstance(d, dict) and "ia::result" in d and not a.json else d
    emit(res, a)


def cmd_items(c: Client, a: argparse.Namespace) -> None:
    base: list[list[str]] = []
    if a.status != "all":
        base.append(["status", "eq", a.status])
    if a.type:
        base.append(["itemType", "eq", a.type])
    if a.in_stock:
        base.append(["quantityOnHand", "gt", "0"])
    wheres, expr = _with_search(base, a.search, "id", "name")
    fields = _fields(a, ITEM_FIELDS)
    body = query_body("inventory-control/item", fields, wheres, expr, ["id"], ignore_case=bool(a.search))
    emit(c.query(body, a.limit), a, fields)


def cmd_stock(c: Client, a: argparse.Namespace) -> None:
    base: list[list[Any]] = []
    if a.item:
        base.append(["item.id", "contains" if a.like else "eq", a.item])
    if a.warehouse:
        base.append(["warehouse.id", "eq", a.warehouse])
    if a.nonzero:
        base.append(["onHand", "ne", 0])  # integer field: "0" is rejected
    fields = _fields(a, STOCK_FIELDS)
    body = query_body("inventory-control/item-warehouse-inventory", fields, base,
                      order=["item.id", "warehouse.id"], ignore_case=a.like)
    rows = c.query(body, a.limit)
    if a.summary:
        agg: dict[str, dict[str, Any]] = {}
        for r in rows:
            s = agg.setdefault(r.get("item.id") or "", {"item.id": r.get("item.id"), "warehouses": 0,
                                                       "onHand": Decimal(0), "onOrder": Decimal(0),
                                                       "reserved": Decimal(0), "unCommitted": Decimal(0)})
            s["warehouses"] += 1
            for k in ("onHand", "onOrder", "reserved", "unCommitted"):
                s[k] += _dec(r.get(k))
        rows = [{k: (str(v) if isinstance(v, Decimal) else v) for k, v in s.items()} for s in agg.values()]
        fields = ["item.id", "warehouses", "onHand", "onOrder", "reserved", "unCommitted"]
    emit(rows, a, fields)


def cmd_available(c: Client, a: argparse.Namespace) -> None:
    base: list[list[Any]] = []
    if a.item:
        base.append(["item", "eq", a.item])
    if a.warehouse:
        base.append(["warehouse", "eq", a.warehouse])
    if a.serial:
        base.append(["serialNumber", "contains" if a.like else "eq", a.serial])
    if a.lot:
        base.append(["lotNumber", "eq", a.lot])
    fields = _fields(a, AVAILABLE_FIELDS)
    body = query_body("inventory-control/item-warehouse-available-inventory", fields, base,
                      order=["item", "warehouse"], ignore_case=a.like)
    emit(c.query(body, a.limit), a, fields)


def cmd_warehouses(c: Client, a: argparse.Namespace) -> None:
    base = [] if a.status == "all" else [["status", "eq", a.status]]
    emit(c.query(query_body("inventory-control/warehouse", WAREHOUSE_FIELDS, base, order=["id"])), a,
         WAREHOUSE_FIELDS)


def cmd_accounts(c: Client, a: argparse.Namespace) -> None:
    base: list[list[str]] = []
    if a.status != "all":
        base.append(["status", "eq", a.status])
    if a.type:
        base.append(["accountType", "eq", a.type])
    if a.range:
        base.append(["id", "between", a.range])
    wheres, expr = _with_search(base, a.search, "id", "name")
    fields = _fields(a, ACCOUNT_FIELDS)
    body = query_body("general-ledger/account", fields, wheres, expr, ["id"], ignore_case=bool(a.search))
    emit(c.query(body, a.limit), a, fields)


def _account_wheres(spec: str) -> list[list[Any]]:
    """--account 43000-43999,53071 -> one `between` per range plus one `in` for the singles."""
    ranges, singles = [], []
    for part in (p.strip() for p in spec.split(",")):
        lo, sep, hi = part.partition("-")
        if sep:
            ranges.append(["glAccount.id", "between", [lo.strip(), hi.strip()]])
        elif part:
            singles.append(part)
    return ranges + ([["glAccount.id", "in", singles]] if singles else [])


def _and_groups(base: list[list[Any]], groups: list[list[list[Any]]]) -> tuple[list[list[Any]], str | None]:
    """AND the base filters with each group, a group's filters OR'd together.

    Returns the filters and a filterExpression (1-based), or None when plain AND will do.
    """
    wheres, parts, ors = list(base), [str(i + 1) for i in range(len(base))], False
    for g in groups:
        idx = [str(len(wheres) + i + 1) for i in range(len(g))]
        wheres += g
        parts.append(idx[0] if len(idx) == 1 else "(" + " or ".join(idx) + ")")
        ors = ors or len(idx) > 1
    return wheres, (" and ".join(parts) if ors else None)


def _market_ids(c: Client, markets: list[str]) -> tuple[list[str], list[str]]:
    """Each market and every project below it, from the entity's project tree (case ignored).

    At top level, the trees of TOP_LEVEL_ENTITIES the login can read, read once for all the
    markets. Returns the IDs, each once even where the markets overlap, and the markets that
    aren't a project there (or every market when no tree could be read), which the caller
    matches by ID prefix.
    """
    entities = [c.entity] if c.entity else list(TOP_LEVEL_ENTITIES)
    projects, read = [], []
    for ent in entities:
        reader = c if ent == c.entity else Client(c.instance, ent, False)
        try:
            projects += reader.query(query_body("projects/project", ["id", "parent.id"]))
            read.append(ent)
        except IntacctError as exc:
            # Only a top-level login refused an entity is skipped: any other failure would fall
            # back to the ID prefix, which silently misses a region's markets.
            if c.entity or "invalid_grant" not in str(exc):
                raise
            print(f"note: skipped {ent}'s project tree ({str(exc).split(':', 1)[0]})", file=sys.stderr)
    children: dict[str, list[str]] = {}
    for p in projects:
        if p.get("parent.id"):
            children.setdefault(p["parent.id"].lower(), []).append(p["id"])
    ids: list[str] = []
    seen: set[str] = set()
    missing: list[str] = []
    for market in markets:
        roots = [p["id"] for p in projects if (p.get("id") or "").lower() == market.lower()]
        if not roots:
            missing.append(market)
            continue
        found, todo = [], list(roots)
        while todo:
            pid = todo.pop()
            if pid not in found:
                found.append(pid)
                todo += children.get(pid.lower(), [])
        new = [pid for pid in found if pid.lower() not in seen]
        seen.update(pid.lower() for pid in new)
        ids += new
        also = "" if len(new) == len(found) else f" ({len(found) - len(new)} already counted under an earlier --market)"
        print(f"market {market}: {len(found)} markets, it and the ones below it in the project tree of "
              f"{', '.join(read)}{also}", file=sys.stderr)
    return ids, missing


def _market_wheres(c: Client, markets: list[str]) -> list[list[Any]]:
    """One OR group for every --market: their trees' IDs once each in `in` chunks, plus the ID
    prefix for a market that isn't a project. OR'd in one query, a line is counted once even
    when the markets overlap."""
    ids, missing = _market_ids(c, markets)
    group = [["dimensions.project.id", "in", ids[i:i + MARKET_IN_CHUNK]]
             for i in range(0, len(ids), MARKET_IN_CHUNK)]
    for market in missing:
        print(f"market {market}: not a project in a readable tree, so matched by ID prefix: "
              f"{market} and the IDs that start with \"{market}.\"", file=sys.stderr)
        group += [["dimensions.project.id", "eq", market], ["dimensions.project.id", "startsWith", market + "."]]
    return group


def _gl_line_filters(c: Client, a: argparse.Namespace) -> tuple[list[list[Any]], str | None]:
    wheres: list[list[Any]] = [["entryDate", "between", f"{a.start},{a.end}"]]
    if a.state != "all":
        wheres.append(["state", "eq", a.state])
    if a.location:
        wheres.append(["dimensions.location.id", "eq", a.location])
    if a.department:
        wheres.append(["dimensions.department.id", "eq", a.department])
    groups = []
    if a.account:
        groups.append(_account_wheres(a.account))
    if a.vendor:  # each --vendor is one vendor, by ID or exact name, so names may hold commas
        groups.append([["dimensions.vendor.id", "in", a.vendor], ["dimensions.vendor.name", "in", a.vendor]])
    if a.market:
        if any(not m.strip() for m in a.market):  # an unset $MKT must not read as a real zero
            raise IntacctError("--market is blank; give a market (project) ID")
        groups.append(_market_wheres(c, a.market))  # every --market in one OR group
    return _and_groups(wheres, groups)


def _date_range(a: argparse.Namespace) -> None:
    today = date.today()
    end = date.fromisoformat(a.end) if a.end else today
    # --end alone means that month so far, not "first of this month .. an earlier end" (empty).
    start = date.fromisoformat(a.start) if a.start else end.replace(day=1)
    if start > end:
        raise IntacctError(f"--start {start} is after --end {end}")
    a.start, a.end = start.isoformat(), end.isoformat()


def cmd_gl_activity(c: Client, a: argparse.Namespace) -> None:
    """Debits, credits and net per account (and --by groups) for a date range: one aggregate query."""
    _date_range(a)
    by = [b.strip() for b in (a.by or "").split(",") if b.strip()]
    unknown = [b for b in by if b not in GL_GROUPS]
    if unknown:
        raise IntacctError(f"unknown --by {', '.join(unknown)}; use any of: {', '.join(GL_GROUPS)}")
    if a.by_location and "location" not in by:
        by.append("location")
    extra = [f for b in by for f in GL_GROUPS[b]]
    group = (["glAccount.id", "glAccount.name"] if a.by_account else []) + extra
    wheres, expr = _gl_line_filters(c, a)
    body = query_body("general-ledger/journal-entry-line", group + ["txnType", "sum:txnAmount", "count:key"],
                      wheres, expr, order=group[:1] or None)
    out_cols = [("month" if g == "entryDate" else g) for g in group]
    agg: dict[tuple, dict[str, Any]] = {}
    for r in c.query(body):
        vals = {("month" if g == "entryDate" else g): (str(r.get(g) or "")[:7] if g == "entryDate" else r.get(g))
                for g in group}
        s = agg.setdefault(tuple(vals.values()), {**vals, "debits": Decimal("0.00"),
                                                  "credits": Decimal("0.00"), "lines": 0})
        amt = _dec(r.get("sum:txnAmount"))  # txnAmount is an absolute value; txnType carries the sign
        s["debits" if r.get("txnType") == "debit" else "credits"] += amt
        s["lines"] += int(r.get("count:key") or 0)
    out = []
    for key in sorted(agg, key=lambda k: tuple("" if v is None else str(v) for v in k)):
        s = agg[key]
        s["net"] = s["debits"] - s["credits"]
        out.append({k: (str(v) if isinstance(v, Decimal) else v) for k, v in s.items()})
    print(f"{c.entity or 'top level'}: {a.start} .. {a.end}, state={a.state} "
          "(activity only, no opening balances)", file=sys.stderr)
    if "vendor" in by:
        print("credit card batches (journal CDJ) carry no vendor; `gl-lines --resolve-card` names the "
              "merchants behind them", file=sys.stderr)
    emit(out, a, out_cols + ["debits", "credits", "net", "lines"])


def _resolve_card(c: Client, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Split vendorless credit card batch lines (CDJ) into the card transactions behind them.

    A CDJ line sums the card transaction lines of one statement date, account and department.
    One query fetches those card lines; a batch line is split only when its card lines add up
    to it exactly (by department first, then by account and date alone). Otherwise it stays
    whole, with the candidate merchants listed in cardPayee.
    """
    targets = [r for r in rows if r.get("journalEntry.glJournal.id") == "CDJ"
               and not r.get("dimensions.vendor.name")]
    if not targets:
        return rows
    accounts = sorted({r.get("glAccount.id") for r in targets})
    dates = sorted({r.get("entryDate") for r in targets})
    cards = c.query(query_body("cash-management/credit-card-txn-line", CARD_LINE_FIELDS,
                               [["glAccount.id", "in", accounts], ["creditCardTxn.txnDate", "in", dates]]))
    by_dept: dict[tuple, list[dict[str, Any]]] = {}
    by_day: dict[tuple, list[dict[str, Any]]] = {}
    for x in cards:
        day = (x.get("glAccount.id"), x.get("creditCardTxn.txnDate"))
        by_dept.setdefault(day + (x.get("dimensions.department.id"),), []).append(x)
        by_day.setdefault(day, []).append(x)
    out, split, target_ids = [], 0, {id(r) for r in targets}
    for r in rows:
        if id(r) not in target_ids:
            out.append(r)
            continue
        want = _dec(r.get("txnAmount")) * (1 if r.get("txnType") == "debit" else -1)
        day = (r.get("glAccount.id"), r.get("entryDate"))
        match = next((m for m in (by_dept.get(day + (r.get("dimensions.department.id"),)), by_day.get(day))
                      if m and sum(_dec(x.get("txnAmount")) for x in m) == want), None)
        if not match:
            names = sorted({x.get("creditCardTxn.payee") or "" for x in by_day.get(day, [])})
            out.append({**r, "cardPayee": "unmatched; candidates: " + "; ".join(names) if names else "no card lines"})
            continue
        split += 1
        for x in match:
            amt = _dec(x.get("txnAmount"))
            out.append({**r, "txnType": "debit" if amt >= 0 else "credit", "txnAmount": str(abs(amt)),
                        "cardPayee": x.get("creditCardTxn.payee"), "cardTxn": x.get("creditCardTxn.id")})
    print(f"card batches: split {split} of {len(targets)} CDJ lines into their card transactions "
          f"({len(cards)} card lines fetched)", file=sys.stderr)
    return out


def cmd_gl_lines(c: Client, a: argparse.Namespace) -> None:
    _date_range(a)
    fields = _fields(a, GL_LINE_FIELDS + (GL_DETAIL_FIELDS if a.detail else []))
    sent = list(fields)
    if a.resolve_card:  # matching needs these even when --fields leaves them out
        sent += [f for f in ("journalEntry.glJournal.id", "dimensions.vendor.name", "glAccount.id",
                             "entryDate", "txnType", "txnAmount", "dimensions.department.id") if f not in sent]
    wheres, expr = _gl_line_filters(c, a)
    body = query_body("general-ledger/journal-entry-line", sent, wheres, expr,
                      order=["entryDate", "journalEntry.id"])
    rows = c.query(body, a.limit)
    if a.resolve_card:
        rows = _resolve_card(c, rows)
        fields = fields + ["cardPayee", "cardTxn"]
    emit(rows, a, fields)


def cmd_periods(c: Client, a: argparse.Namespace) -> None:
    """Posting activity per month, to judge whether a month has settled.

    Intacct's REST API exposes no books-closed date (no such field on any general-ledger
    or company-config object, 2026-10-16), so this shows what is still being posted instead:
    lines per month, when the latest was entered, and how many were entered recently.
    """
    today = date.today()
    first = date(today.year - 1, today.month, 1).strftime("%Y-%m")
    start, _ = _month(a.start or first)
    _, end = _month(a.end or today.strftime("%Y-%m"))
    cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - a.recent * 86400))
    base = [["entryDate", "between", f"{start},{end}"], ["state", "eq", "posted"]]
    months: dict[str, dict[str, Any]] = {}
    for r in c.query(query_body("general-ledger/journal-entry-line",
                                ["entryDate", "count:key", "max:audit.createdDateTime"], base)):
        m = months.setdefault(str(r.get("entryDate"))[:7], {"lines": 0, "lastEntered": "", "recent": 0})
        m["lines"] += int(r.get("count:key") or 0)
        m["lastEntered"] = max(m["lastEntered"], str(r.get("max:audit.createdDateTime") or ""))
    for r in c.query(query_body("general-ledger/journal-entry-line", ["entryDate", "count:key"],
                                base + [["audit.createdDateTime", "gte", cutoff]])):
        months.setdefault(str(r.get("entryDate"))[:7], {"lines": 0, "lastEntered": "", "recent": 0})[
            "recent"] += int(r.get("count:key") or 0)
    recent = f"enteredLast{a.recent}d"
    out = [{"month": k, "lines": v["lines"], "lastEntered": v["lastEntered"], recent: v["recent"]}
           for k, v in sorted(months.items())]
    print(f"{c.entity or 'top level'}: posted lines by entry month. Intacct's API has no books-closed "
          f"date; lines still being entered mean the month hasn't settled (ask BoB finance to be sure)",
          file=sys.stderr)
    emit(out, a, ["month", "lines", "lastEntered", recent])


def cmd_open_pos(c: Client, a: argparse.Namespace) -> None:
    """Open purchase orders with the value still to be received, bucketed by due date.

    Two queries: the open headers, then their lines. Open value comes from the lines
    (quantityRemaining * unitPrice), so partly received POs count only what is left.
    """
    obj = f"purchasing/document::{a.doc_type}"
    base: list[list[Any]] = [["state", "in", PO_OPEN_STATES]]
    wheres, expr = _and_groups(base, [[["vendor.id", "in", a.vendor], ["vendor.name", "in", a.vendor]]]
                               if a.vendor else [])
    heads = {r["key"]: r for r in c.query(query_body(obj, PO_FIELDS, wheres, expr, ["dueDate"]))}
    if not heads:
        emit([], a)
        return
    # Filtering lines on the header's state also returns a few lines of other documents
    # (Receivers), so keep only lines whose header is one of ours.
    lines = [x for x in c.query(query_body(f"purchasing/document-line::{a.doc_type}", PO_LINE_FIELDS,
                                           [["documentHeader.state", "in", PO_OPEN_STATES]]))
             if x.get("documentHeader.key") in heads]
    if a.lines:
        rows = []
        for x in lines:
            if _dec(x.get("quantityRemaining")) <= 0:  # already received; only open lines are wanted
                continue
            h = heads[x["documentHeader.key"]]
            rows.append({"documentNumber": h.get("documentNumber"), "vendor.name": h.get("vendor.name"),
                         "dueDate": h.get("dueDate"), **{k: x.get(k) for k in PO_LINE_FIELDS[2:]},
                         "openValue": str((_dec(x.get("quantityRemaining")) * _dec(x.get("unitPrice")))
                                          .quantize(Decimal("0.01")))})
        emit(rows, a, ["documentNumber", "vendor.name", "dueDate"] + PO_LINE_FIELDS[2:] + ["openValue"])
        return
    today = date.today()
    horizon = (today + timedelta(days=a.days)).isoformat()
    by_doc: dict[str, dict[str, Any]] = {k: {"open": Decimal(0), "received": Decimal(0), "items": []} for k in heads}
    for x in lines:
        s = by_doc[x["documentHeader.key"]]
        price = _dec(x.get("unitPrice"))
        s["open"] += _dec(x.get("quantityRemaining")) * price
        s["received"] += _dec(x.get("quantityConverted")) * price
        if _dec(x.get("quantityRemaining")) > 0 and len(s["items"]) < 3:
            s["items"].append((x.get("lineDescription") or x.get("item.id") or "")[:40])
    out, totals = [], {}
    for k, h in heads.items():
        due = h.get("dueDate") or ""
        bucket = ("noDueDate" if not due else "overdue" if due < today.isoformat()
                  else f"next{a.days}d" if due <= horizon else "later")
        s = by_doc[k]
        totals[bucket] = totals.get(bucket, Decimal(0)) + s["open"]
        out.append({"documentNumber": h.get("documentNumber"),
                    "basePO": re.sub(r"-B\d*$", "", h.get("documentNumber") or ""),
                    "vendor.name": h.get("vendor.name"), "state": h.get("state"), "txnDate": h.get("txnDate"),
                    "dueDate": due, "bucket": bucket, "openValue": str(s["open"].quantize(Decimal("0.01"))),
                    "received": str(s["received"].quantize(Decimal("0.01"))), "total": h.get("total"),
                    "items": "; ".join(s["items"])})
    out.sort(key=lambda r: (r["dueDate"] or "9999", r["documentNumber"] or ""))
    print(f"{c.entity or 'top level'}: {len(out)} open {a.doc_type} documents; open value by due date: "
          + ", ".join(f"{b} {totals[b]:,.2f}" for b in ["overdue", f"next{a.days}d", "later", "noDueDate"]
                      if b in totals), file=sys.stderr)
    print("dueDate is the only expected date Intacct holds and it goes stale; for current ship dates, "
          "receipts and payment dates, match basePO to the SagePO# field on ClickUp requisitions "
          "(see the iw-clickup skill)", file=sys.stderr)
    emit(out, a, ["documentNumber", "basePO", "vendor.name", "state", "txnDate", "dueDate", "bucket",
                  "openValue", "received", "total", "items"])


def _run_report(c: Client, report: str, params: dict[str, Any], output: str, name: str | None,
                wait: int) -> str:
    """Queue a standard report and poll until it completes; returns the report ID."""
    body = {"reportName": name or f"api {report} {date.today().isoformat()}",
            "outputType": output, "outputLocation": "intacct", "parameters": params}
    d = c.request("POST", f"/services/reports/{report}", body=body)
    res = (d or {}).get("ia::result") or {}
    report_id = res.get("reportId")
    if not report_id:
        raise IntacctError(f"report was not queued (no reportId in the response): {json.dumps(d)[:300]}")
    print(f"queued report {report_id} ({res.get('status')}); polling every 15 s...", file=sys.stderr)
    status_q = {"reportId": report_id, "outputType": output, "outputLocation": "intacct"}
    deadline = time.time() + wait
    while True:
        s = c.request("GET", "/services/reports/status", status_q)
        st = "completed" if s.get("_status") == 303 else (s.get("ia::result") or {}).get("status")
        if st == "completed":
            return report_id
        if st in ("failed", "canceled", "error"):
            raise IntacctError(f"report {report_id} ended with status {st}: {json.dumps(s)[:300]}")
        if time.time() > deadline:
            raise IntacctError(f"report {report_id} still {st!r} after {wait}s. It keeps running in "
                               f"Intacct; fetch it later with: report-download {report_id} --output {output}")
        time.sleep(15)


def _fetch(c: Client, report_id: str, output: str) -> bytes:
    return c.request("GET", "/services/reports/download", {"reportId": report_id, "outputType": output},
                     raw=True)


def cmd_report(c: Client, a: argparse.Namespace) -> None:
    """Queue a standard report, poll its status, and download the output."""
    params: dict[str, Any] = {}
    if a.params:
        text = open(a.params[1:], encoding="utf-8").read() if a.params.startswith("@") else a.params
        params = json.loads(text)
    _download(c, _run_report(c, a.report, params, a.output, a.name, a.wait), a.output, a.out)


def _download(c: Client, report_id: str, output: str, out: str | None) -> None:
    data = _fetch(c, report_id, output)
    if out:
        with open(out, "wb") as fh:
            fh.write(data)
        print(f"wrote {len(data)} bytes to {out}", file=sys.stderr)
    else:
        sys.stdout.buffer.write(data)


TB_COLUMNS = ["account", "name", "opening", "debit", "credit", "adjDebit", "adjCredit", "closing"]


def _parse_trial_balance(data: bytes) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Rows of the trial balance CSV (entity line, two header rows, accounts, Totals)."""
    lines = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    meta: dict[str, Any] = {"entity": lines[0][0] if lines and lines[0] else ""}
    rows = []
    for r in lines:
        if len(r) < 8 or r[0] in ("", "Account"):
            continue
        if r[0] == "Number":  # second header row carries the opening and closing dates
            meta["opening"], meta["closing"] = r[2], r[7]
            continue
        rec = dict(zip(TB_COLUMNS, (x.strip() for x in r[:8])))
        if r[0].startswith("Total"):
            meta["totals"] = rec
        else:
            rows.append(rec)
    return rows, meta


def _trial_balance(c: Client, start: str, end: str, zero: str, wait: int,
                   save: str | None) -> tuple[list[dict[str, str]], dict[str, Any]]:
    params = {"timePeriod": {"dateRange": {"startDate": start, "endDate": end}},
              "showZeroBalanceAccounts": zero}
    data = _fetch(c, _run_report(c, "general-ledger/trial-balance", params, "csv", None, wait), "csv")
    if save:
        with open(save, "wb") as fh:
            fh.write(data)
        print(f"saved the report CSV to {save}", file=sys.stderr)
    return _parse_trial_balance(data)


def _month(value: str) -> tuple[str, str]:
    y, m = (int(x) for x in value.split("-"))
    first = date(y, m, 1)
    last = date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)
    return first.isoformat(), last.isoformat()


def cmd_trial_balance(c: Client, a: argparse.Namespace) -> None:
    if a.month and (a.start or a.end):
        raise IntacctError("trial-balance takes --month or --start/--end, not both")
    if a.month:
        start, end = _month(a.month)
    elif a.start and a.end:
        start, end = date.fromisoformat(a.start).isoformat(), date.fromisoformat(a.end).isoformat()
    elif a.start or a.end:
        raise IntacctError("trial-balance needs both --start and --end (or --month)")
    else:
        start, end = _month((date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m"))
    if start > end:  # ISO dates compare in order; refuse before a report is queued
        raise IntacctError(f"--start {start} is after --end {end}")
    rows, meta = _trial_balance(c, start, end, a.zero, a.wait, a.save)
    if a.account:
        wanted = [x.strip() for x in a.account.split(",") if x.strip()]
        missing = [x for x in wanted if x not in {r["account"] for r in rows}]
        if missing:
            hint = "try --zero all, or " if a.zero != "all" else ""
            print(f"not in the trial balance: {', '.join(missing)} ({hint}check the number with `accounts`)",
                  file=sys.stderr)
        rows = [r for r in rows if r["account"] in wanted]
    print(f"{meta['entity']}: {start} .. {end} (opening {meta.get('opening')}, closing "
          f"{meta.get('closing')})", file=sys.stderr)
    t = meta.get("totals")
    if t and not a.account:
        print(f"totals: debit {t['debit']}, credit {t['credit']}, adj {t['adjDebit']}/{t['adjCredit']}",
              file=sys.stderr)
    emit(rows, a, TB_COLUMNS)


def cmd_balance(c: Client, a: argparse.Namespace) -> None:
    as_of = date.fromisoformat(a.as_of) if a.as_of else date.today()
    rows, meta = _trial_balance(c, as_of.replace(day=1).isoformat(), as_of.isoformat(), "all", a.wait, None)
    wanted = [x.strip() for x in a.accounts.split(",") if x.strip()]
    by_id = {r["account"]: r for r in rows}
    missing = [x for x in wanted if x not in by_id]
    if missing:
        print(f"not in the trial balance: {', '.join(missing)} (check the number with `accounts`)",
              file=sys.stderr)
    out = [{"account": x, "name": by_id[x]["name"], "balance": by_id[x]["closing"]} for x in wanted if x in by_id]
    print(f"{meta['entity']}: balance as of {as_of.isoformat()}", file=sys.stderr)
    emit(out, a, ["account", "name", "balance"])


def cmd_report_download(c: Client, a: argparse.Namespace) -> None:
    _download(c, a.report_id, a.output, a.out)


# --- CLI -----------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--instance", help="credential slug (INTACCT_<SLUG>_*); default INTACCT_DEFAULT_INSTANCE")
    p.add_argument("--entity", help="log in to this entity for one run (only if the user is allowed it; "
                                    "InfoWest's users are E19 only)")
    p.add_argument("--top-level", action="store_true",
                   help="log in with no entity (a user without top-level access lands in its own entity)")
    out = p.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="raw JSON instead of a table")
    out.add_argument("--csv", action="store_true", help="CSV instead of a table")
    p.add_argument("--all-columns", action="store_true", help="show every returned field")
    sub = p.add_subparsers(dest="command", required=True)

    def limit(s: argparse.ArgumentParser, default: int | None = 1000) -> None:
        s.add_argument("--limit", type=int, default=default,
                       help=f"max rows (default {default}; each 4000-row page is one API transaction)")

    def fields(s: argparse.ArgumentParser) -> None:
        s.add_argument("--fields", help="comma-separated fields to return instead of the defaults")
        s.add_argument("--add", action="store_true", help="append --fields to the defaults instead")

    sub.add_parser("whoami", help="get a token and show who/where it logs in as").set_defaults(func=cmd_whoami)
    s = sub.add_parser("login", help="sign in as yourself (sign-in instances; run in your own terminal)")
    s.add_argument("--no-browser", action="store_true", help="print the sign-in link without opening it")
    s.add_argument("--no-pkce", action="store_true",
                   help="plain authorization code (secret only), only to test an app that refuses PKCE")
    s.set_defaults(func=cmd_login)
    s = sub.add_parser("logout", help="forget the saved sign-in (sign-in instances)")
    s.add_argument("--revoke", action="store_true",
                   help="also revoke at Intacct (ends ALL your API tokens in that company, other apps' too)")
    s.set_defaults(func=cmd_logout)
    sub.add_parser("entities", help="entities visible to this login").set_defaults(func=cmd_entities)

    s = sub.add_parser("objects", help="list API objects/services (model service)")
    s.add_argument("--filter", help="case-insensitive regex on name, e.g. '^inventory-control/'")
    s.add_argument("--kind", choices=["objects", "services", "workflows", "webhooks", "all"], default="objects")
    s.set_defaults(func=cmd_objects)

    s = sub.add_parser("model", help="fields, types and relationships of one object")
    s.add_argument("object", help="e.g. inventory-control/item")
    s.add_argument("--search", help="substring filter on field name")
    s.add_argument("--version", help="API version (default current)")
    s.set_defaults(func=cmd_model)

    s = sub.add_parser("query", help="generic query service call (filters, sort, aggregates, paging)")
    s.add_argument("object", nargs="?", help="e.g. general-ledger/account")
    s.add_argument("--fields", help="comma-separated; aggregates as sum:field, count:key, ...")
    s.add_argument("--where", nargs=3, action="append", metavar=("FIELD", "OP", "VALUE"),
                   help="repeatable; OP: eq ne lt lte gt gte in notIn between notBetween contains ...")
    s.add_argument("--expr", help="filterExpression over 1-based --where indexes, e.g. '1 and (2 or 3)'")
    s.add_argument("--order", action="append", default=[], metavar="FIELD[:desc]")
    s.add_argument("--ignore-case", action="store_true", help="caseSensitiveComparison=false")
    s.add_argument("--as-of", help="asOfDate anchor for relative date values (YYYY-MM-DD)")
    s.add_argument("--body", help="JSON query body file ('-' for stdin); overrides the flags above")
    s.add_argument("--show-body", action="store_true", help="print the request body to stderr")
    limit(s)
    s.set_defaults(func=cmd_query)

    s = sub.add_parser("get", help="raw GET: object/key, or any /objects or /services path")
    s.add_argument("path", help="e.g. inventory-control/item/123 or /services/core/model")
    s.add_argument("-q", "--query", action="append", default=[], metavar="KEY=VALUE")
    s.set_defaults(func=cmd_get)

    s = sub.add_parser("items", help="inventory items with company-wide quantities")
    s.add_argument("--search", help="case-insensitive substring of item ID or name")
    s.add_argument("--status", choices=["active", "inactive", "all"], default="active")
    s.add_argument("--type", help="inventory, nonInventory, kit, stockableKit, ...")
    s.add_argument("--in-stock", action="store_true", help="quantityOnHand > 0")
    fields(s)
    limit(s)
    s.set_defaults(func=cmd_items)

    s = sub.add_parser("stock", help="quantities per item per warehouse")
    s.add_argument("--item", help="item ID (exact; --like for substring)")
    s.add_argument("--warehouse", help="one of this login's warehouse IDs (default: all of them)")
    s.add_argument("--like", action="store_true", help="--item is a case-insensitive substring")
    s.add_argument("--nonzero", action="store_true", help="skip rows with nothing on hand")
    s.add_argument("--summary", action="store_true", help="total per item across warehouses")
    fields(s)
    limit(s, None)
    s.set_defaults(func=cmd_stock)

    s = sub.add_parser("available", help="available stock by bin / serial / lot")
    s.add_argument("--item", help="item ID")
    s.add_argument("--warehouse", help="one of this login's warehouse IDs (default: all of them)")
    s.add_argument("--serial", help="serial number (exact; --like for substring)")
    s.add_argument("--lot", help="lot number")
    s.add_argument("--like", action="store_true")
    fields(s)
    limit(s)
    s.set_defaults(func=cmd_available)

    s = sub.add_parser("warehouses", help="warehouses and their locations/entities")
    s.add_argument("--status", choices=["active", "inactive", "all"], default="active")
    s.set_defaults(func=cmd_warehouses)

    s = sub.add_parser("accounts", help="GL chart of accounts")
    s.add_argument("--search", help="case-insensitive substring of account number or name")
    s.add_argument("--type", choices=["balanceSheet", "incomeStatement"])
    s.add_argument("--range", metavar="FROM,TO", help="account number range, e.g. 1000,1999")
    s.add_argument("--status", choices=["active", "inactive", "all"], default="active")
    fields(s)
    limit(s, None)
    s.set_defaults(func=cmd_accounts)

    for name, func, hlp in (("gl-activity", cmd_gl_activity, "debits/credits/net per GL account for a period"),
                            ("gl-lines", cmd_gl_lines, "journal entry lines for a period")):
        s = sub.add_parser(name, help=hlp)
        s.add_argument("--start", help="YYYY-MM-DD (default: first of --end's month)")
        s.add_argument("--end", help="YYYY-MM-DD (default: today)")
        s.add_argument("--account", help="GL account IDs and ranges, comma-separated, e.g. 43000-43999,53071")
        s.add_argument("--vendor", action="append", metavar="ID_OR_NAME",
                       help="vendor ID or exact name; repeat for more (names may contain commas)")
        s.add_argument("--location", help="location dimension ID")
        s.add_argument("--department", help="department dimension ID")
        s.add_argument("--market", action="append", metavar="ID",
                       help="market (project) ID, with the markets below it, e.g. BEAD.SEVIER; repeat to "
                            "add markets together, each line counted once; a non-project like BEAD matches by ID prefix")
        s.add_argument("--state", default="posted", help="journal entry state (default posted; 'all' for any)")
        if name == "gl-activity":
            s.add_argument("--by", metavar="GROUPS",
                           help=f"also group by any of {','.join(GL_GROUPS)}, comma-separated, e.g. month,vendor")
            s.add_argument("--by-location", action="store_true", help="same as --by location")
            s.add_argument("--no-by-account", dest="by_account", action="store_false",
                           help="don't group by GL account (e.g. one row per market with --by market)")
        else:
            s.add_argument("--detail", action="store_true", help="add vendor ID and the entry's description")
            s.add_argument("--resolve-card", action="store_true",
                           help="split vendorless credit card batch lines (CDJ) into their card transactions")
            fields(s)
            limit(s)
        s.set_defaults(func=func)

    s = sub.add_parser("periods", help="posting activity per month: lines, last entered, entered lately")
    s.add_argument("--start", metavar="YYYY-MM", help="first month (default: 12 months ago)")
    s.add_argument("--end", metavar="YYYY-MM", help="last month (default: this month)")
    s.add_argument("--recent", type=int, default=7, help="count lines entered in the last N days (default 7)")
    s.set_defaults(func=cmd_periods)

    s = sub.add_parser("open-pos", help="open purchase orders: value still to receive, by due date")
    s.add_argument("--days", type=int, default=30, help="size of the 'next N days' bucket (default 30)")
    s.add_argument("--vendor", action="append", metavar="ID_OR_NAME", help="vendor ID or exact name; repeatable")
    s.add_argument("--doc-type", default="Purchase Order",
                   help="purchasing document type (default 'Purchase Order'; FFH uses 'FFH Inventory Purchase Order')")
    s.add_argument("--lines", action="store_true", help="one row per open line instead of per PO")
    s.set_defaults(func=cmd_open_pos)

    s = sub.add_parser("report", help="queue a standard report, wait, download (uses an offline slot)")
    s.add_argument("report", help="app/report, e.g. general-ledger/trial-balance, "
                                  "inventory-control/inventory-valuation")
    s.add_argument("--params", help="JSON parameters object, or @file.json")
    s.add_argument("--output", choices=["csv", "pdf", "excel", "html", "text"], default="csv")
    s.add_argument("--name", help="report name shown in Intacct (default: api <report> <date>)")
    s.add_argument("--wait", type=int, default=600, help="seconds to wait for completion (default 600)")
    s.add_argument("--out", help="write output to this file instead of stdout")
    s.set_defaults(func=cmd_report)

    s = sub.add_parser("trial-balance", help="trial balance as a table: opening, debits, credits, closing "
                                             "(queued report, ~3 min)")
    s.add_argument("--month", help="YYYY-MM (default: last full month)")
    s.add_argument("--start", help="YYYY-MM-DD, with --end, instead of --month")
    s.add_argument("--end", help="YYYY-MM-DD")
    s.add_argument("--account", help="only these account numbers, comma-separated")
    s.add_argument("--zero", choices=["all", "onlyWithActivity", "doNotShow"], default="onlyWithActivity",
                   help="zero-balance accounts (default onlyWithActivity; it also drops net-zero ones)")
    s.add_argument("--save", help="also save the report's raw CSV to this file")
    s.add_argument("--wait", type=int, default=600, help="seconds to wait for the report (default 600)")
    s.set_defaults(func=cmd_trial_balance)

    s = sub.add_parser("balance", help="balance of GL accounts as of a date (queued report, ~3 min)")
    s.add_argument("accounts", help="account numbers, comma-separated, e.g. 14000,20000")
    s.add_argument("--as-of", help="YYYY-MM-DD (default today)")
    s.add_argument("--wait", type=int, default=600, help="seconds to wait for the report (default 600)")
    s.set_defaults(func=cmd_balance)

    s = sub.add_parser("report-download", help="download a finished report by ID")
    s.add_argument("report_id")
    s.add_argument("--output", choices=["csv", "pdf", "excel", "html", "text"], default="csv")
    s.add_argument("--out")
    s.set_defaults(func=cmd_report_download)
    return p


GLOBAL_FLAGS = ("--json", "--csv", "--all-columns", "--top-level")
GLOBAL_OPTS = ("--instance", "--entity")


def _hoist(argv: list[str]) -> list[str]:
    """Accept global flags/options after the subcommand by moving them to the front."""
    front, rest, i = [], [], 0
    while i < len(argv):
        x = argv[i]
        if x in GLOBAL_FLAGS:
            front.append(x)
        elif x in GLOBAL_OPTS and i + 1 < len(argv):
            front += [x, argv[i + 1]]
            i += 1
        elif any(x.startswith(o + "=") for o in GLOBAL_OPTS):
            front.append(x)
        else:
            rest.append(x)
        i += 1
    return front + rest


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(_hoist(list(sys.argv[1:] if argv is None else argv)))
    _load_infowest_env()
    instance = a.instance or os.environ.get(f"{ENV_PREFIX}_DEFAULT_INSTANCE") or "prod"
    if not re.fullmatch(r"[A-Za-z0-9_]+", instance):
        print(f"error: bad instance slug {instance!r}", file=sys.stderr)
        return 2
    try:
        client = Client(instance, a.entity, a.top_level)
        a.func(client, a)
    except IntacctError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"error: could not reach the Intacct API: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
