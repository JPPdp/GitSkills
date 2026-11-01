#!/usr/bin/env python3
"""CLI for InfoWest's Pipedrive CRM (v2 API, v1 where v2 has no endpoint).

Reads: pipelines/stages, field metadata, deals/persons/orgs/activities/products/leads lists and
records with custom fields shown by name, search, sales summary, recent changes, any GET.

Writes are dry-run by default and need --yes: create/update a record, add a custom field or
options, convert a lead to a deal, and bulk import from CSV/JSON with upsert matching. There
is no delete command on purpose; delete and merge in the Pipedrive UI, where deleted items
stay recoverable for 30 days.

Auth is a personal API token (x-api-token header) from PIPEDRIVE_API_TOKEN; the base URL
from PIPEDRIVE_API_BASE (default https://api.pipedrive.com/v1; the v2 root is derived from
it). Both may live in ~/.config/infowest/.env (shared InfoWest env file). The token carries
every permission of its user and is never printed.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ENV_TOKEN = "PIPEDRIVE_API_TOKEN"
ENV_BASE = "PIPEDRIVE_API_BASE"
DEFAULT_BASE = "https://api.pipedrive.com/v1"

# entity -> (v2 collection path, v2 fields path or None). Leads and notes are v1-only.
ENTITIES: dict[str, tuple[str, str | None]] = {
    "deal": ("/api/v2/deals", "/api/v2/dealFields"),
    "person": ("/api/v2/persons", "/api/v2/personFields"),
    "org": ("/api/v2/organizations", "/api/v2/organizationFields"),
    "product": ("/api/v2/products", "/api/v2/productFields"),
    "activity": ("/api/v2/activities", "/api/v2/activityFields"),
    "pipeline": ("/api/v2/pipelines", None),
    "stage": ("/api/v2/stages", None),
    "lead": ("/v1/leads", "/api/v2/dealFields"),  # leads share deal custom fields
    "note": ("/v1/notes", None),
}
ALIASES = {"deals": "deal", "persons": "person", "people": "person", "contact": "person",
           "contacts": "person", "orgs": "org", "organization": "org", "organizations": "org",
           "products": "product", "activities": "activity", "pipelines": "pipeline",
           "stages": "stage", "leads": "lead", "notes": "note"}
FIELDS_WRITABLE = ("deal", "person", "org", "product")  # entities with custom-field admin

COLUMNS = {
    "deal": ["id", "title", "status", "pipeline", "stage", "owner", "value", "org", "person",
             "add_time", "update_time"],
    "person": ["id", "name", "org", "email", "phone", "owner", "update_time"],
    "org": ["id", "name", "address", "owner", "update_time"],
    "activity": ["id", "type", "subject", "done", "due_date", "owner", "deal_id", "org_id",
                 "person_id"],
    "product": ["id", "name", "code", "unit", "prices", "billing_frequency", "is_deleted"],
    "lead": ["id", "title", "owner", "labels", "person", "org", "value", "source_name",
             "add_time", "is_archived"],
    "note": ["id", "add_time", "deal_id", "person_id", "org_id", "lead_id", "content"],
}
# Friendly names for core fields, accepted by --set, import headers and --where.
KEY_ALIASES = {"stage": "stage_id", "pipeline": "pipeline_id", "owner": "owner_id",
               "org": "org_id", "organization": "org_id", "person": "person_id",
               "label": "label_ids", "labels": "label_ids", "email": "emails", "phone": "phones"}


class PDError(Exception):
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


class Client:
    def __init__(self, base: str, token: str, timeout: int = 120) -> None:
        # PIPEDRIVE_API_BASE names the v1 base; v1 lives at <root>/v1, v2 at <root>/api/v2.
        self.root = re.sub(r"(/api)?/v1/?$", "", base.rstrip("/"))
        self.token = token
        self.timeout = timeout
        self.daily_remaining: str | None = None
        self._cache: dict[str, Any] = {}

    def request(self, method: str, path: str, query: dict[str, Any] | None = None,
                body: Any = None) -> Any:
        """Call one path. Paths must start with /v1/ or /api/v2/ (the version is explicit)."""
        # an inline ?query would otherwise be percent-encoded into the path
        path, _, inline = path.partition("?")
        if not (path.startswith("/v1/") or path.startswith("/api/v2/")):
            raise PDError(f"path must start with /v1/ or /api/v2/: {path}")
        url = self.root + urllib.parse.quote(path, safe="/{}")
        pairs: list[tuple[str, Any]] = urllib.parse.parse_qsl(inline, keep_blank_values=True)
        pairs += [(k, v) for k, v in (query or {}).items() if v is not None]
        if pairs:
            url += "?" + urllib.parse.urlencode(pairs, doseq=True)
        headers = {"x-api-token": self.token, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        for attempt in range(5):
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    self.daily_remaining = resp.headers.get("x-daily-ratelimit-token-remaining")
                    remaining = resp.headers.get("x-ratelimit-remaining")
                    if remaining is not None and remaining.isdigit() and int(remaining) < 3:
                        time.sleep(2)  # burst window is 2 s; pause before it 429s
                    raw = resp.read()
                    return json.loads(raw) if raw.strip() else None
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 4:
                    wait = exc.headers.get("Retry-After") or exc.headers.get("x-ratelimit-reset")
                    delay = int(wait) if wait and wait.isdigit() else 2 ** (attempt + 1)
                    print(f"HTTP 429 (rate limited), retrying in {delay}s...", file=sys.stderr)
                    time.sleep(max(delay, 1))
                    continue
                self._raise(exc, method, path)
        raise PDError(f"gave up on {path} after repeated 429s (daily token budget spent?)")

    @staticmethod
    def _raise(exc: urllib.error.HTTPError, method: str, path: str) -> None:
        raw = exc.read()[:600].decode("utf-8", "replace")
        try:
            j = json.loads(raw)
            msg = j.get("error") or raw
            if j.get("error_info"):
                msg += f" ({j['error_info']})"
        except ValueError:
            # Non-JSON 404s (HTML) mean the path does not exist for this API version.
            msg = "no such endpoint for this API version" if raw.lstrip().startswith("<") else raw
        if exc.code == 401:
            raise PDError(f"401 unauthorized: check {ENV_TOKEN} (missing, revoked, or user deactivated)") from None
        if exc.code == 402:
            raise PDError(f"402 on {path}: feature not on InfoWest's Pipedrive plan ({msg})") from None
        if exc.code == 403:
            raise PDError(f"403 on {method} {path}: {msg}. The token inherits its user's permission set.") from None
        raise PDError(f"HTTP {exc.code} on {method} {path}: {msg}") from None

    def get(self, path: str, query: dict[str, Any] | None = None) -> Any:
        return self.request("GET", path, query)

    def get_all(self, path: str, query: dict[str, Any] | None = None,
                limit: int | None = None) -> list[dict[str, Any]]:
        """Page through a v2 (cursor) or v1 (start/limit) collection."""
        q = dict(query or {})
        q["limit"] = 500
        rows: list[dict[str, Any]] = []
        while True:
            page = self.get(path, q)
            data = page.get("data") or []
            rows.extend(data if isinstance(data, list) else [data])
            extra = page.get("additional_data") or {}
            pg = extra.get("pagination") or {}
            more = bool(extra.get("next_cursor") if path.startswith("/api/v2/")
                        else pg.get("more_items_in_collection"))
            if limit and len(rows) >= limit:
                if len(rows) > limit or more:
                    print(f"warning: stopped at {limit} rows; more may exist (raise --limit)", file=sys.stderr)
                return rows[:limit]
            if not more:
                return rows
            if path.startswith("/api/v2/"):
                q["cursor"] = extra["next_cursor"]
            else:
                q["start"] = pg.get("next_start", len(rows))

    # --- metadata (cached per run) -------------------------------------------

    def _cached(self, key: str, fn: Any) -> Any:
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    def users(self) -> list[dict[str, Any]]:
        return self._cached("users", lambda: self.get("/v1/users")["data"] or [])

    def pipelines(self) -> list[dict[str, Any]]:
        return self._cached("pipelines", lambda: self.get_all("/api/v2/pipelines"))

    def stages(self) -> list[dict[str, Any]]:
        return self._cached("stages", lambda: self.get_all("/api/v2/stages"))

    def fields(self, entity: str) -> list[dict[str, Any]]:
        fpath = ENTITIES[entity][1]
        return self._cached(f"fields:{entity}", lambda: self.get_all(fpath) if fpath else [])

    def lead_labels(self) -> list[dict[str, Any]]:
        return self._cached("lead_labels", lambda: self.get("/v1/leadLabels")["data"] or [])

    def records(self, entity: str) -> list[dict[str, Any]]:
        """Every record of an entity (used for name lookups and import matching)."""
        return self._cached(f"all:{entity}", lambda: self.get_all(ENTITIES[entity][0]))

    def by_ids(self, entity: str, ids: set[int]) -> dict[int, dict[str, Any]]:
        """Fetch specific records by id, 100 per call (v2 `ids` filter)."""
        out: dict[int, dict[str, Any]] = {}
        ids = {i for i in ids if i}
        known = self._cache.get(f"all:{entity}")
        if known is not None:
            return {r["id"]: r for r in known if r["id"] in ids}
        id_list = sorted(ids)
        for i in range(0, len(id_list), 100):
            chunk = id_list[i:i + 100]
            for r in self.get_all(ENTITIES[entity][0], {"ids": ",".join(map(str, chunk))}):
                out[r["id"]] = r
        return out


# --- name <-> id resolution ----------------------------------------------------

def _norm(s: Any) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def find_field(c: Client, entity: str, key: str) -> dict[str, Any] | None:
    """Field metadata by field_code, alias, or case-insensitive field name."""
    key = KEY_ALIASES.get(key.lower(), key)
    fields = c.fields(entity)
    for f in fields:
        if f["field_code"] == key:
            return f
    hits = [f for f in fields if _norm(f["field_name"]) == _norm(key)]
    if len(hits) > 1:
        raise PDError(f"{len(hits)} {entity} fields are named {key!r}; use the field_code: "
                      + ", ".join(h["field_code"] for h in hits))
    return hits[0] if hits else None


def resolve_user(c: Client, v: str) -> int:
    if str(v).isdigit():
        return int(v)
    n = _norm(v)
    hits = [u for u in c.users() if n in (_norm(u.get("email")), _norm(u.get("name")))]
    if not hits:
        hits = [u for u in c.users() if n in _norm(u.get("name"))]
    if len(hits) != 1:
        raise PDError(f"user {v!r}: {'no match' if not hits else 'ambiguous: ' + ', '.join(u['name'] for u in hits)}")
    return hits[0]["id"]


def resolve_pipeline(c: Client, v: str) -> int:
    if str(v).isdigit():
        return int(v)
    hits = [p for p in c.pipelines() if _norm(p["name"]) == _norm(v)]
    if len(hits) != 1:
        raise PDError(f"pipeline {v!r}: no unique match (have: {', '.join(p['name'] for p in c.pipelines())})")
    return hits[0]["id"]


def resolve_stage(c: Client, v: str, pipeline_id: int | None) -> int:
    if str(v).isdigit():
        return int(v)
    hits = [s for s in c.stages() if _norm(s["name"]) == _norm(v)
            and (pipeline_id is None or s["pipeline_id"] == pipeline_id)]
    if len(hits) != 1:
        where = f" in pipeline {pipeline_id}" if pipeline_id else ""
        raise PDError(f"stage {v!r}{where}: {'no match' if not hits else 'ambiguous across pipelines; also set pipeline='}")
    return hits[0]["id"]


def resolve_org(c: Client, v: str) -> int:
    if str(v).isdigit():
        return int(v)
    hits = [o for o in c.records("org") if _norm(o["name"]) == _norm(v)]
    if len(hits) != 1:
        raise PDError(f"organization {v!r}: {'no exact-name match' if not hits else f'{len(hits)} orgs share this name; use the id'}")
    return hits[0]["id"]


def resolve_person(c: Client, v: str) -> int:
    if str(v).isdigit():
        return int(v)
    n = _norm(v)
    if "@" in n:
        hits = [p for p in c.records("person") if n in {_norm(e.get("value")) for e in p.get("emails") or []}]
    else:
        hits = [p for p in c.records("person") if _norm(p["name"]) == n]
    if len(hits) != 1:
        raise PDError(f"person {v!r}: {'no match' if not hits else f'{len(hits)} people match; use the id'}")
    return hits[0]["id"]


def _option_id(field: dict[str, Any], label: str) -> Any:
    opts = field.get("options") or []
    for o in opts:
        if str(o["id"]) == label.strip() or _norm(o["label"]) == _norm(label):
            return o["id"]
    raise PDError(f"{field['field_name']}: no option {label!r} (options: {', '.join(o['label'] for o in opts)})")


def coerce(c: Client, entity: str, key: str, raw: str,
           context: dict[str, Any]) -> tuple[str, Any, bool]:
    """Turn `key=raw` into (api_key, value, is_custom). Unknown keys pass through as JSON-ish."""
    if entity == "lead" and key.lower() in ("label", "labels", "label_ids"):
        ids = [next((lab["id"] for lab in c.lead_labels() if _norm(lab["name"]) == _norm(x) or lab["id"] == x.strip()), None)
               for x in raw.split(",")]
        if None in ids:
            raise PDError(f"lead label not found in {raw!r} (have: {', '.join(lab['name'] for lab in c.lead_labels())})")
        return "label_ids", ids, False
    field = find_field(c, entity, key) if ENTITIES[entity][1] else None
    if field is None:
        k = KEY_ALIASES.get(key.lower(), key)
        if k == "pipeline_id":
            return k, resolve_pipeline(c, raw), False
        if k == "stage_id":
            return k, resolve_stage(c, raw, context.get("pipeline_id")), False
        if k in ("deal_id", "person_id", "org_id", "organization_id") and not raw.isdigit():
            fn = {"person_id": resolve_person, "org_id": resolve_org, "organization_id": resolve_org}.get(k)
            if fn is None:
                raise PDError(f"{k} needs a numeric id")
            return k, fn(c, raw), False
        if k == "owner_id":
            return k, resolve_user(c, raw), False
        try:
            return k, json.loads(raw), False
        except ValueError:
            return k, raw, False
    code, ftype, custom = field["field_code"], field["field_type"], field.get("is_custom_field", False)
    if not field.get("is_writable", True):
        raise PDError(f"{entity} field {field['field_name']!r} is read-only")
    if raw.strip() == "":
        return code, None, custom
    if code in ("emails", "phones"):
        vals = [x.strip() for x in raw.split(",") if x.strip()]
        return code, [{"value": x, "primary": i == 0, "label": "work"} for i, x in enumerate(vals)], False
    if ftype in ("user",) or code == "owner_id":
        return code, resolve_user(c, raw), custom
    if code == "pipeline_id":
        return code, resolve_pipeline(c, raw), False
    if ftype == "stage" or code == "stage_id":
        return code, resolve_stage(c, raw, context.get("pipeline_id")), False
    if ftype == "org" or code == "org_id":
        return code, resolve_org(c, raw), custom
    if ftype == "people" or code == "person_id":
        return code, resolve_person(c, raw), custom
    if ftype == "enum":
        return code, _option_id(field, raw), custom
    if ftype == "set":
        return code, [_option_id(field, x) for x in raw.split(",") if x.strip()], custom
    if ftype == "monetary":
        m = re.match(r"^\s*([-\d.,]+)\s*([A-Za-z]{3})?\s*$", raw)
        if not m:
            raise PDError(f"{field['field_name']}: expected a number, optionally with a currency (45 or 45 USD)")
        num = float(m.group(1).replace(",", ""))
        if custom:
            return code, {"value": num, "currency": (m.group(2) or "USD").upper()}, True
        return code, num, False
    if ftype == "boolean":
        return code, raw.strip().lower() in ("1", "true", "yes", "y"), custom
    if ftype == "int" or (code.endswith("_id") and raw.strip().isdigit()):
        return code, int(raw.replace(",", "")), custom
    if ftype == "double":
        return code, float(raw.replace(",", "")), custom
    if ftype == "address":  # v2 takes {"value": "<full address>"} and geocodes the parts
        return code, {"value": raw}, custom
    if ftype == "daterange" and "/" in raw:
        start, end = raw.split("/", 1)
        return code, {"value": start.strip(), "until": end.strip()}, custom
    return code, raw, custom


def build_body(c: Client, entity: str, pairs: list[tuple[str, str]]) -> dict[str, Any]:
    body: dict[str, Any] = {}
    context: dict[str, Any] = {}
    # pipeline first so a stage name can be resolved inside it
    pairs = sorted(pairs, key=lambda kv: KEY_ALIASES.get(kv[0].lower(), kv[0]) != "pipeline_id")
    for key, raw in pairs:
        code, value, custom = coerce(c, entity, key, raw, context)
        if code == "pipeline_id":
            context["pipeline_id"] = value
        if custom:
            body.setdefault("custom_fields", {})[code] = value
        else:
            body[code] = value
    if entity == "lead":  # v1 shape: custom hashes top-level, organization_id, value object
        for code, v in body.pop("custom_fields", {}).items():
            if isinstance(v, dict) and "currency" in v:  # v1 monetary: number + <hash>_currency
                body[code], body[f"{code}_currency"] = v["value"], v["currency"]
            else:
                body[code] = v
        if "org_id" in body:
            body["organization_id"] = body.pop("org_id")
        if "value" in body and not isinstance(body["value"], dict):
            body["value"] = {"amount": body["value"], "currency": "USD"}
    return body


def parse_sets(items: list[str]) -> list[tuple[str, str]]:
    out = []
    for kv in items:
        if "=" not in kv:
            raise PDError(f"--set expects field=value, got {kv!r}")
        k, _, v = kv.partition("=")
        out.append((k.strip(), v))
    return out


# --- display -------------------------------------------------------------------

def display(c: Client, entity: str, rec: dict[str, Any], names: dict[str, dict[int, str]]) -> dict[str, Any]:
    """Flatten one record: custom fields by name, ids resolved to names where known."""
    users = {u["id"]: u["name"] for u in c.users()}
    out: dict[str, Any] = {}
    for k, v in rec.items():
        if k == "custom_fields":
            continue
        out[k] = v
    if entity in ("deal", "lead"):
        stages = {s["id"]: s["name"] for s in c.stages()}
        pipes = {p["id"]: p["name"] for p in c.pipelines()}
        out["stage"] = stages.get(rec.get("stage_id"), rec.get("stage_id"))
        out["pipeline"] = pipes.get(rec.get("pipeline_id"), rec.get("pipeline_id"))
    if "owner_id" in rec:
        out["owner"] = users.get(rec["owner_id"], rec["owner_id"])
    org_id = rec.get("org_id") or rec.get("organization_id")
    if org_id and "org" in names:
        out["org"] = names["org"].get(org_id, org_id)
    if rec.get("person_id") and "person" in names:
        out["person"] = names["person"].get(rec["person_id"], rec["person_id"])
    if entity == "person":
        out["email"] = ", ".join(e["value"] for e in rec.get("emails") or [] if e.get("value"))
        out["phone"] = ", ".join(p["value"] for p in rec.get("phones") or [] if p.get("value"))
    if entity == "org" and isinstance(rec.get("address"), dict):
        out["address"] = rec["address"].get("value")
    if entity == "lead":
        labels = {lab["id"]: lab["name"] for lab in c.lead_labels()}
        out["labels"] = ", ".join(labels.get(i, i) for i in rec.get("label_ids") or [])
        if isinstance(rec.get("value"), dict):
            out["value"] = rec["value"].get("amount")
    meta = {f["field_code"]: f for f in c.fields(entity)} if ENTITIES[entity][1] else {}
    if "label_ids" in rec and "label_ids" in meta and entity != "lead":
        opts = {o["id"]: o["label"] for o in meta["label_ids"].get("options") or []}
        out["labels"] = ", ".join(str(opts.get(i, i)) for i in rec["label_ids"] or [])
    customs = dict(rec.get("custom_fields") or {})
    if entity == "lead":  # v1 leads carry custom fields as top-level hash keys
        customs.update({k: v for k, v in rec.items() if re.fullmatch(r"[0-9a-f]{40}", k)})
        for k in list(customs) + [k for k in rec if re.fullmatch(r"[0-9a-f]{40}_currency", k)]:
            out.pop(k, None)
    for code, v in customs.items():
        f = meta.get(code)
        name = f["field_name"] if f else code
        out[name] = _custom_display(f, v, users)
    return out


def _custom_display(f: dict[str, Any] | None, v: Any, users: dict[int, str]) -> Any:
    if v is None or f is None:
        return v
    opts = {o["id"]: o["label"] for o in f.get("options") or []}
    if f["field_type"] == "enum":
        return opts.get(v, v)
    if f["field_type"] == "set":
        ids = v if isinstance(v, list) else [int(x) for x in str(v).split(",") if x.strip().isdigit()]
        return ", ".join(str(opts.get(i, i)) for i in ids)
    if f["field_type"] == "monetary" and isinstance(v, dict):
        return f"{v.get('value')} {v.get('currency') or ''}".strip()
    if f["field_type"] == "user":
        return users.get(v, v)
    if isinstance(v, dict) and "value" in v and len(v) <= 3:
        return v.get("value") if "until" not in v else f"{v['value']}/{v['until']}"
    return v


def related_names(c: Client, rows: list[dict[str, Any]]) -> dict[str, dict[int, str]]:
    org_ids = {int(i) for r in rows if (i := r.get("org_id") or r.get("organization_id"))}
    person_ids = {int(r["person_id"]) for r in rows if r.get("person_id")}
    names: dict[str, dict[int, str]] = {}
    if org_ids:
        names["org"] = {i: r["name"] for i, r in c.by_ids("org", org_ids).items()}
    if person_ids:
        names["person"] = {i: r["name"] for i, r in c.by_ids("person", person_ids).items()}
    return names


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
            columns.extend(k for k in r if k not in columns)
    if a.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows({k: _cell(r.get(k)) for k in columns} for r in rows)
    else:
        cells = [[_cell(r.get(col))[:60] for col in columns] for r in rows]
        widths = [max(len(col), *(len(row[i]) for row in cells)) for i, col in enumerate(columns)]
        print("  ".join(col.ljust(widths[i]) for i, col in enumerate(columns)))
        for row in cells:
            print("  ".join(v.ljust(widths[i]) for i, v in enumerate(row)).rstrip())
    print(f"{len(rows)} rows", file=sys.stderr)


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str)
    return str(v)


def _entity(name: str) -> str:
    e = ALIASES.get(name.lower(), name.lower())
    if e not in ENTITIES:
        raise PDError(f"unknown entity {name!r} (use: {', '.join(ENTITIES)})")
    return e


def _rfc3339(ts: str) -> str:
    """Accept YYYY-MM-DD or a full timestamp; v2 wants RFC 3339 in UTC."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", ts):
        return ts + "T00:00:00Z"
    ts = ts.replace(" ", "T")
    has_offset = ts.endswith("Z") or re.search(r"[+-]\d{2}:?\d{2}$", ts) is not None
    return ts if has_offset else ts + "Z"


# --- read commands -------------------------------------------------------------

def cmd_whoami(c: Client, a: argparse.Namespace) -> None:
    me = c.get("/v1/users/me")["data"]
    emit({"name": me.get("name"), "email": me.get("email"), "company": me.get("company_name"),
          "company_domain": me.get("company_domain"), "is_admin": me.get("is_admin"),
          "timezone": me.get("timezone_name"), "api_root": c.root,
          "daily_token_budget_remaining": c.daily_remaining}, a)


def cmd_pipelines(c: Client, a: argparse.Namespace) -> None:
    open_deals = c.get_all("/api/v2/deals", {"status": "open"})
    counts = Counter(d["stage_id"] for d in open_deals)
    values = defaultdict(float)
    for d in open_deals:
        values[d["stage_id"]] += d.get("value") or 0
    pipes = {p["id"]: p["name"] for p in c.pipelines()}
    rows = [{"pipeline": pipes.get(s["pipeline_id"], s["pipeline_id"]), "pipeline_id": s["pipeline_id"],
             "order": s["order_nr"], "stage_id": s["id"], "stage": s["name"],
             "rot_days": s.get("days_to_rotten") if s.get("is_deal_rot_enabled") else "",
             "probability": s.get("deal_probability"), "open_deals": counts.get(s["id"], 0),
             "open_value": round(values.get(s["id"], 0))}
            for s in sorted(c.stages(), key=lambda s: (s["pipeline_id"], s["order_nr"]))]
    emit(rows, a, ["pipeline", "stage_id", "stage", "rot_days", "probability", "open_deals", "open_value"])


def cmd_fields(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    rows = []
    for f in c.fields(entity):
        if a.custom and not f.get("is_custom_field"):
            continue
        if a.search and _norm(a.search) not in _norm(f["field_name"]) + " " + f["field_code"]:
            continue
        rows.append({"field_code": f["field_code"], "name": f["field_name"], "type": f["field_type"],
                     "custom": f.get("is_custom_field"), "writable": f.get("is_writable"),
                     "options": ", ".join(f"{o['id']}={o['label']}" for o in f.get("options") or [])})
    emit(rows, a, ["field_code", "name", "type", "custom", "writable", "options"])


def cmd_users(c: Client, a: argparse.Namespace) -> None:
    emit([{"id": u["id"], "name": u["name"], "email": u["email"], "active": u.get("active_flag"),
           "admin": u.get("is_admin"), "last_login": u.get("last_login")} for u in c.users()], a)


def _where(rows: list[dict[str, Any]], wheres: list[str]) -> list[dict[str, Any]]:
    for w in wheres:
        k, _, v = w.partition("=")
        rows = [r for r in rows if _norm(v) in _norm(_cell(r.get(k.strip())))]
    return rows


def cmd_list(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    path = ENTITIES[entity][0]
    q: dict[str, Any] = {}
    if entity == "deal" and (a.status or not a.archived):
        # archived deals are mostly won or lost, and the archived list returns every status
        # when status is omitted, so --archived alone must not default to open
        q["status"] = a.status or "open"
        if a.status == "all":
            q["status"] = "open,won,lost"
    if a.pipeline:
        q["pipeline_id"] = resolve_pipeline(c, a.pipeline)
    if a.stage:
        q["stage_id"] = resolve_stage(c, a.stage, q.get("pipeline_id"))
    if a.owner:
        q["owner_id"] = resolve_user(c, a.owner)
    if a.since:
        if not path.startswith("/api/v2/"):
            raise PDError(f"--since is not supported for {entity} (v1 list, no updated-since filter)"
                          + ("; try: changes --since ... --items note" if entity == "note" else ""))
        q["updated_since"] = _rfc3339(a.since)
    if entity == "activity" and a.done is not None:
        q["done"] = str(a.done).lower()
    if a.archived and entity == "lead":
        path = "/v1/leads/archived"
    elif a.archived and entity == "deal":
        path = "/api/v2/deals/archived"
    rows = c.get_all(path, q, None if a.where else a.limit)
    names = related_names(c, rows) if entity in ("deal", "person", "lead") else {}
    out = [display(c, entity, r, names) for r in rows]
    if a.where:
        out = _where(out, a.where)
        if a.limit and len(out) > a.limit:
            print(f"warning: stopped at {a.limit} rows; more may exist (raise --limit)", file=sys.stderr)
        out = out[: a.limit]
    cols = a.columns.split(",") if a.columns else COLUMNS.get(entity)
    emit(out, a, cols)


def cmd_show(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    rec = c.get(f"{ENTITIES[entity][0]}/{a.id}")["data"]
    out = display(c, entity, rec, related_names(c, [rec]))
    if entity == "deal" and not a.json:
        prods = c.get(f"/api/v2/deals/{a.id}/products").get("data") or []
        out["products"] = [f"{p.get('name')} x{p.get('quantity')} @ {p.get('item_price')} "
                           f"({p.get('billing_frequency') or 'one-time'})" for p in prods]
    emit(out, a)


def cmd_search(c: Client, a: argparse.Namespace) -> None:
    q: dict[str, Any] = {"term": a.term, "limit": a.limit}
    if a.type:
        q["item_types"] = ",".join({"org": "organization"}.get(_entity(t), _entity(t)) for t in a.type.split(","))
    if a.exact:
        q["exact_match"] = "true"
    page = c.get("/api/v2/itemSearch", q)
    items = page["data"].get("items") or []
    if (page.get("additional_data") or {}).get("next_cursor"):
        print(f"warning: stopped at {len(items)} rows; more may exist (use --limit, max 100, "
              "or a narrower term)", file=sys.stderr)
    rows = []
    for it in items:
        i = it["item"]
        rows.append({"type": i.get("type"), "id": i.get("id"), "name": i.get("title") or i.get("name"),
                     "org": (i.get("organization") or {}).get("name"),
                     "person": (i.get("person") or {}).get("name"),
                     "status": i.get("status"), "score": round(it.get("result_score") or 0, 2)})
    emit(rows, a, ["type", "id", "name", "org", "person", "status", "score"])


def _report_tz() -> tuple[Any, str]:
    """America/Denver for InfoWest sales reports; UTC, labelled as such, when tzdata is missing."""
    try:
        return ZoneInfo("America/Denver"), "America/Denver"
    except ZoneInfoNotFoundError:
        print("warning: no tzdata for America/Denver (pip install tzdata); months are UTC", file=sys.stderr)
        return timezone.utc, "UTC"


def _first_month(now: datetime, months: int) -> str:
    """YYYY-MM of the first of `months` calendar months ending with now's month."""
    idx = now.year * 12 + now.month - 1 - (months - 1)
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def _month(ts: str | None, tz: Any) -> str:
    """Calendar month (YYYY-MM) of a UTC API timestamp in the report timezone."""
    if not ts:
        return ""
    return datetime.fromisoformat(ts.replace(" ", "T").replace("Z", "+00:00")).astimezone(tz).strftime("%Y-%m")


def cmd_summary(c: Client, a: argparse.Namespace) -> None:
    if a.months < 1:
        raise PDError("--months must be at least 1")
    q: dict[str, Any] = {"status": "open,won,lost"}
    if a.pipeline:
        q["pipeline_id"] = resolve_pipeline(c, a.pipeline)
    deals = c.get_all("/api/v2/deals", q)
    # v2 lists leave archived deals out; archived wins and losses still belong in the history
    closed = [d for d in deals if d["status"] in ("won", "lost")]
    closed += c.get_all("/api/v2/deals/archived", {**q, "status": "won,lost"})
    tz, tz_name = _report_tz()
    since = _first_month(datetime.now(tz), a.months)
    stages = {s["id"]: s for s in c.stages()}
    pipes = {p["id"]: p["name"] for p in c.pipelines()}
    users = {u["id"]: u["name"] for u in c.users()}
    open_by = defaultdict(lambda: [0, 0.0])
    for d in deals:
        if d["status"] == "open":
            s = stages.get(d["stage_id"], {})
            key = (pipes.get(d["pipeline_id"], d["pipeline_id"]), s.get("order_nr", 0), s.get("name", d["stage_id"]))
            open_by[key][0] += 1
            open_by[key][1] += d.get("value") or 0
    won = defaultdict(lambda: [0, 0.0])
    cycle = []
    for d in closed:
        month = _month(d.get("won_time"), tz)
        if d["status"] == "won" and month >= since:
            won[month][0] += 1
            won[month][1] += d.get("value") or 0
            cycle.append((datetime.fromisoformat(d["won_time"].replace("Z", "+00:00"))
                          - datetime.fromisoformat(d["add_time"].replace("Z", "+00:00"))).days)
    lost = Counter(_norm(d.get("lost_reason")) or "(none)" for d in closed
                   if d["status"] == "lost" and _month(d.get("lost_time"), tz) >= since)
    owners = Counter(users.get(d["owner_id"], d["owner_id"]) for d in deals if d["status"] == "open")
    report = {
        "open_by_stage": [{"pipeline": k[0], "stage": k[2], "deals": v[0], "value": round(v[1])}
                          for k, v in sorted(open_by.items())],
        "open_by_owner": dict(owners.most_common()),
        f"won_by_month_since_{since}": [{"month": m, "deals": v[0], "value": round(v[1])} for m, v in sorted(won.items())],
        "median_days_add_to_won": statistics.median(cycle) if cycle else None,
        f"lost_reasons_since_{since}": dict(lost.most_common(15)),
        "months_in": tz_name,
        "note": "deal value is whatever reps typed; check fields/products before treating it as MRC or NRC. "
                "Won/lost include archived deals; open_by_stage leaves them out.",
    }
    emit(report, a)


def cmd_changes(c: Client, a: argparse.Namespace) -> None:
    q = {"since_timestamp": a.since.replace("T", " ").rstrip("Z") if "T" in a.since or ":" in a.since else a.since + " 00:00:00"}
    if a.items:
        q["items"] = a.items
    rows = c.get_all("/v1/recents", q, a.limit)
    out = []
    for r in rows:
        d = r.get("data") or {}
        if isinstance(d, list):  # some item types return a list of changes
            d = d[0] if d else {}
        out.append({"item": r.get("item"), "id": r.get("id"),
                    "name": d.get("title") or d.get("name") or d.get("subject"),
                    "update_time": d.get("update_time"), "status": d.get("status")})
    emit(out, a, ["item", "id", "name", "status", "update_time"])


def cmd_get(c: Client, a: argparse.Namespace) -> None:
    query: dict[str, list[str]] = defaultdict(list)  # repeated keys are kept (ids=1 -q ids=2)
    for kv in a.query:
        if "=" not in kv:
            raise PDError(f"-q expects key=value, got {kv!r}")
        k, _, v = kv.partition("=")
        query[k].append(v)
    emit(c.get(a.path, dict(query) or None), a)


# --- write commands (dry-run unless --yes) --------------------------------------

def _plan(a: argparse.Namespace, method: str, path: str, body: Any) -> bool:
    """Print what would be sent; return True when it should actually be sent."""
    print(f"{'APPLY' if a.yes else 'DRY RUN'}: {method} {path}", file=sys.stderr)
    # the plan is the output of a dry run; when applying, stdout carries only the result
    print(json.dumps(body, indent=2, default=str), file=sys.stderr if a.yes else sys.stdout)
    if not a.yes:
        print("dry run only: nothing was sent. Re-run with --yes to apply.", file=sys.stderr)
    return a.yes


def cmd_create(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    body = build_body(c, entity, parse_sets(a.set))
    path = ENTITIES[entity][0]
    if _plan(a, "POST", path, body):
        rec = c.request("POST", path, body=body)["data"]
        print(f"created {entity} {rec.get('id')}", file=sys.stderr)
        emit(rec, a)


def cmd_update(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    path = f"{ENTITIES[entity][0]}/{a.id}"
    current = c.get(path)["data"]
    body = build_body(c, entity, parse_sets(a.set))
    body = _merge_contacts(current, body)
    names = {f["field_code"]: f["field_name"] for f in c.fields(entity)}
    for k, v in _flat(body).items():
        old = _flat({"custom_fields": current.get("custom_fields") or {}, **current}).get(k)
        print(f"  {names.get(k, k)}: {json.dumps(old, default=str)} -> {json.dumps(v, default=str)}", file=sys.stderr)
    method = "PATCH" if path.startswith("/api/v2/") else ("PATCH" if entity == "lead" else "PUT")
    if _plan(a, method, path, body):
        rec = c.request(method, path, body=body)["data"]
        print(f"updated {entity} {a.id}", file=sys.stderr)
        emit(rec, a) if a.json else None


def _flat(body: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in body.items() if k != "custom_fields"}
    out.update(body.get("custom_fields") or {})
    return out


def _merge_contacts(current: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """v2 PATCH replaces the whole emails/phones list; append new values instead of dropping old ones."""
    for k in ("emails", "phones"):
        if k in body and isinstance(body[k], list):
            existing = current.get(k) or []
            have = {_norm(e.get("value")) for e in existing}
            added = [dict(e, primary=False) for e in body[k] if _norm(e["value"]) not in have]
            if not existing and added:  # nothing to keep primary, so the first new one is
                added[0]["primary"] = True
            body[k] = existing + added
    return body


def cmd_add_field(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    if entity not in FIELDS_WRITABLE:
        raise PDError(f"custom fields can be added to: {', '.join(FIELDS_WRITABLE)} (leads use deal fields)")
    if find_field(c, entity, a.name):
        raise PDError(f"{entity} already has a field named {a.name!r}")
    body: dict[str, Any] = {"field_name": a.name, "field_type": a.type}
    if a.type in ("enum", "set"):
        if not a.options:
            raise PDError("enum/set fields need --options 'A,B,C'")
        body["options"] = [{"label": x.strip()} for x in a.options.split(",") if x.strip()]
    if a.description:
        body["description"] = a.description
    path = ENTITIES[entity][1] or ""
    if _plan(a, "POST", path, body):
        f = c.request("POST", path, body=body)["data"]
        print(f"created field {f.get('field_name')!r} code={f.get('field_code')}", file=sys.stderr)


def cmd_add_options(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    f = find_field(c, entity, a.field)
    if not f or f["field_type"] not in ("enum", "set"):
        raise PDError(f"{a.field!r} is not an enum/set field on {entity}")
    have = {_norm(o["label"]) for o in f.get("options") or []}
    new = [{"label": x.strip()} for x in a.options.split(",") if x.strip() and _norm(x) not in have]
    if not new:
        print("all options already exist; nothing to do", file=sys.stderr)
        return
    path = f"{ENTITIES[entity][1]}/{f['field_code']}/options"
    if _plan(a, "POST", path, new):
        c.request("POST", path, body=new)
        print(f"added {len(new)} options to {f['field_name']!r}", file=sys.stderr)


def cmd_convert_lead(c: Client, a: argparse.Namespace) -> None:
    body: dict[str, Any] = {}
    if a.stage or a.pipeline:
        pid = resolve_pipeline(c, a.pipeline) if a.pipeline else None
        if pid:
            body["pipeline_id"] = pid
        if a.stage:
            body["stage_id"] = resolve_stage(c, a.stage, pid)
    path = f"/api/v2/leads/{a.id}/convert/deal"
    if _plan(a, "POST", path, body):
        job = c.request("POST", path, body=body)["data"]
        conv = job.get("conversion_id")
        for _ in range(15):  # conversion is asynchronous
            st = c.get(f"/api/v2/leads/{a.id}/convert/status/{conv}")["data"]
            if st.get("status") in ("completed", "failed", "rejected"):
                emit(st, a)
                return
            time.sleep(2)
        print(f"conversion {conv} still running; check later with: get /api/v2/leads/{a.id}/convert/status/{conv}",
              file=sys.stderr)


def _read_rows(path: str) -> list[dict[str, str]]:
    if path.lower().endswith(".json"):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return [{k: "" if v is None else str(v) for k, v in r.items()} for r in data]
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _match_values(rec: dict[str, Any], code: str) -> set[str]:
    if code in ("emails", "phones"):
        return {_norm(e.get("value")) for e in rec.get(code) or [] if e.get("value")}
    v = rec.get(code, (rec.get("custom_fields") or {}).get(code))
    if isinstance(v, dict):
        v = v.get("value")
    return {_norm(v)} if v not in (None, "") else set()


def _canon(v: Any) -> Any:
    """Comparable form of a value: coerce() sends 149.0 where the API stores 149."""
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, dict):
        return {k: _canon(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_canon(x) for x in v]
    return v


def _same(old: Any, new: Any) -> bool:
    """True when writing `new` over the stored `old` would change nothing."""
    # address writes send {"value": text}; the stored object adds geocoded parts, so compare the text
    if isinstance(new, dict) and list(new) == ["value"] and isinstance(old, dict):
        old = {"value": old.get("value")}
    return json.dumps(_canon(old), sort_keys=True, default=str) == json.dumps(_canon(new), sort_keys=True, default=str)


def cmd_import(c: Client, a: argparse.Namespace) -> None:
    entity = _entity(a.entity)
    if entity not in ("deal", "person", "org", "product", "activity", "lead", "note"):
        raise PDError(f"import does not support {entity}")
    rows = _read_rows(a.file)
    mapping = dict(m.split("=", 1) for m in a.map)
    columns = list(rows[0].keys()) if rows else []
    targets = {col: mapping.get(col, col) for col in columns}
    targets = {col: t for col, t in targets.items() if t}  # `--map "Col="` skips a column
    if ENTITIES[entity][1]:
        unknown = [col for col, t in targets.items()
                   if not find_field(c, entity, t) and KEY_ALIASES.get(t.lower(), t) not in
                   ("pipeline_id", "stage_id", "org_id", "person_id", "owner_id", "deal_id", "lead_id")]
        if unknown:
            raise PDError(f"columns with no matching {entity} field: {unknown}. Map them with "
                          f"--map 'Column=Field Name', skip with --map 'Column=', or add the field first.")
    match_code: str | None = None
    match_col: str | None = None
    index: dict[str, list[int]] = defaultdict(list)
    existing: dict[int, dict[str, Any]] = {}
    if a.match:
        f = find_field(c, entity, a.match)
        match_code = str(f["field_code"] if f else KEY_ALIASES.get(a.match.lower(), a.match))
        for rec in c.records(entity):
            existing[rec["id"]] = rec
            for v in _match_values(rec, match_code):
                index[v].append(rec["id"])
        match_col = next((col for col, t in targets.items()
                          if t == a.match or KEY_ALIASES.get(t.lower(), t) == match_code
                          or (f and _norm(t) == _norm(f["field_name"]))), None)
        if not match_col:
            raise PDError(f"--match {a.match!r} needs a column that maps to it")
    plan: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    field_names = {f["field_code"]: f["field_name"] for f in c.fields(entity)}
    for n, row in enumerate(rows, start=2):  # row 1 is the header
        item: dict[str, Any] = {"row": n}
        try:
            pairs = [(t, row[col]) for col, t in targets.items() if (row.get(col) or "").strip()]
            body = build_body(c, entity, pairs)
        except PDError as exc:
            plan.append({**item, "action": "error", "detail": str(exc)})
            continue
        if not match_code:
            plan.append({**item, "action": "create", "body": body})
            continue
        key = _norm(row.get(match_col or ""))
        if not key:
            plan.append({**item, "action": "create", "body": body, "detail": "empty match value"})
            continue
        if key in seen:
            plan.append({**item, "action": "error", "detail": f"same {a.match} as row {seen[key]}"})
            continue
        seen[key] = n
        hits = index.get(key, [])
        if len(hits) > 1:
            plan.append({**item, "action": "ambiguous", "detail": f"matches ids {hits}"})
        elif hits:
            cur = existing[hits[0]]
            body.pop(match_code, None) if match_code in ("emails", "phones") else None
            body = _merge_contacts(cur, body)
            cur_flat = _flat({"custom_fields": cur.get("custom_fields") or {}, **cur})
            changes = {k: v for k, v in _flat(body).items() if not _same(cur_flat.get(k), v)}
            if not changes:
                plan.append({**item, "action": "unchanged", "id": hits[0]})
            else:
                patch = {k: v for k, v in body.items() if k != "custom_fields" and k in changes}
                cf = {k: v for k, v in (body.get("custom_fields") or {}).items() if k in changes}
                if cf:
                    patch["custom_fields"] = cf
                plan.append({**item, "action": "update", "id": hits[0], "body": patch,
                             "detail": ", ".join(sorted(field_names.get(k, k) for k in changes))})
        else:
            plan.append({**item, "action": "create", "body": body})
    counts = Counter(p["action"] for p in plan)
    print(f"{'APPLY' if a.yes else 'DRY RUN'} import {entity} from {a.file}: "
          + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())), file=sys.stderr)
    if a.plan_out:
        with open(a.plan_out, "w", encoding="utf-8") as fh:
            json.dump(plan, fh, indent=2, default=str)
        print(f"full plan written to {a.plan_out}", file=sys.stderr)
    shown = [p for p in plan if p["action"] != "unchanged"][: a.show]
    emit([{"row": p["row"], "action": p["action"], "id": p.get("id"),
           "detail": p.get("detail") or json.dumps(p.get("body"), default=str)[:120]} for p in shown],
         argparse.Namespace(json=False, csv=False, all_columns=False), ["row", "action", "id", "detail"])
    if not a.yes:
        print("dry run only: nothing was sent. Re-run with --yes to apply creates and updates; "
              "error and ambiguous rows are always skipped.", file=sys.stderr)
        return
    path = ENTITIES[entity][0]
    done = failed = 0
    for p in plan:
        try:
            if p["action"] == "create":
                p["id"] = c.request("POST", path, body=p["body"])["data"]["id"]
            elif p["action"] == "update":
                method = "PATCH" if path.startswith("/api/v2/") or entity == "lead" else "PUT"
                c.request(method, f"{path}/{p['id']}", body=p["body"])
            else:
                continue
            done += 1
        except PDError as exc:
            failed += 1
            p["action"], p["detail"] = "failed", str(exc)
            print(f"row {p['row']}: {exc}", file=sys.stderr)
    print(f"applied {done}, failed {failed}", file=sys.stderr)
    if a.plan_out:
        with open(a.plan_out, "w", encoding="utf-8") as fh:
            json.dump(plan, fh, indent=2, default=str)


# --- CLI -------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    out = argparse.ArgumentParser(add_help=False)  # output flags work before or after the command
    out.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="raw JSON instead of a table")
    out.add_argument("--csv", action="store_true", default=argparse.SUPPRESS, help="CSV instead of a table")
    out.add_argument("--all-columns", action="store_true", default=argparse.SUPPRESS,
                     help="every field incl. custom fields by name")
    p.add_argument("--json", action="store_true")
    p.add_argument("--csv", action="store_true")
    p.add_argument("--all-columns", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name: str, **kw: Any) -> argparse.ArgumentParser:
        return sub.add_parser(name, parents=[out], **kw)

    add("whoami", help="token owner, company domain, remaining daily token budget").set_defaults(func=cmd_whoami)
    add("pipelines", help="pipelines and stages with open deal counts/values").set_defaults(func=cmd_pipelines)
    add("users", help="Pipedrive users (owners)").set_defaults(func=cmd_users)

    s = add("fields", help="field metadata: codes, types, option ids")
    s.add_argument("entity", help="deal | person | org | product | activity")
    s.add_argument("--search")
    s.add_argument("--custom", action="store_true", help="custom fields only")
    s.set_defaults(func=cmd_fields)

    s = add("list", help="list records with names resolved (all pages)")
    s.add_argument("entity", help="deal | person | org | activity | product | lead | note | pipeline | stage")
    s.add_argument("--status", choices=["open", "won", "lost", "deleted", "all"],
                   help="deals only; default open (every status with --archived)")
    s.add_argument("--pipeline")
    s.add_argument("--stage")
    s.add_argument("--owner", help="user id, email, or name")
    s.add_argument("--since", help="updated since, v2 entities only: YYYY-MM-DD (midnight UTC, i.e. the "
                   "previous evening in Mountain time) or a timestamp (UTC unless it has an offset)")
    s.add_argument("--done", type=lambda v: v.lower() in ("1", "true", "yes"), help="activities: true/false")
    s.add_argument("--archived", action="store_true", help="archived deals/leads (hidden from normal lists)")
    s.add_argument("--where", action="append", default=[], help="column=substring filter on shown values (repeatable)")
    s.add_argument("--columns", help="comma-separated display columns (custom fields by name)")
    s.add_argument("--limit", type=int)
    s.set_defaults(func=cmd_list)

    s = add("show", help="one record, custom fields by name (deals include products)")
    s.add_argument("entity")
    s.add_argument("id")
    s.set_defaults(func=cmd_show)

    s = add("search", help="search deals/persons/orgs/products/leads by term")
    s.add_argument("term")
    s.add_argument("--type", help="comma list: deal,person,org,product,lead")
    s.add_argument("--exact", action="store_true")
    s.add_argument("--limit", type=int, default=50)
    s.set_defaults(func=cmd_search)

    s = add("summary", help="open pipeline by stage/owner, won by month, lost reasons")
    s.add_argument("--pipeline")
    s.add_argument("--months", type=int, default=6, help="calendar months incl. this one, Mountain time (default 6)")
    s.set_defaults(func=cmd_summary)

    s = add("changes", help="items changed since a time (v1 /recents) for sync jobs")
    s.add_argument("--since", required=True, help="YYYY-MM-DD or 'YYYY-MM-DD HH:MM:SS' (UTC)")
    s.add_argument("--items", help="comma list: deal,person,organization,activity,note,product,...")
    s.add_argument("--limit", type=int)
    s.set_defaults(func=cmd_changes)

    s = add("get", help="any GET: path starting /v1/ or /api/v2/")
    s.add_argument("path")
    s.add_argument("-q", "--query", action="append", default=[], help="key=value (repeatable)")
    s.set_defaults(func=cmd_get)

    def writer(name: str, help_: str) -> argparse.ArgumentParser:
        w = add(name, help=help_ + " (dry run unless --yes)")
        w.add_argument("--yes", action="store_true", help="actually send the write")
        return w

    s = writer("create", "create a record")
    s.add_argument("entity")
    s.add_argument("--set", action="append", default=[], required=True, help="field=value; field by name or code")
    s.set_defaults(func=cmd_create)

    s = writer("update", "update a record (shows old -> new)")
    s.add_argument("entity")
    s.add_argument("id")
    s.add_argument("--set", action="append", default=[], required=True, help="field=value; empty value clears")
    s.set_defaults(func=cmd_update)

    s = writer("add-field", "add a custom field")
    s.add_argument("entity", help="deal | person | org | product")
    s.add_argument("name")
    s.add_argument("type", choices=["varchar", "text", "double", "monetary", "date", "daterange", "enum",
                                    "set", "user", "org", "people", "phone", "time", "timerange",
                                    "varchar_auto", "address"])
    s.add_argument("--options", help="enum/set options, comma-separated")
    s.add_argument("--description")
    s.set_defaults(func=cmd_add_field)

    s = writer("add-options", "add options to an enum/set custom field")
    s.add_argument("entity")
    s.add_argument("field", help="field name or code")
    s.add_argument("options", help="comma-separated labels; existing ones are skipped")
    s.set_defaults(func=cmd_add_options)

    s = writer("convert-lead", "convert a lead to a deal")
    s.add_argument("id", help="lead UUID")
    s.add_argument("--pipeline")
    s.add_argument("--stage")
    s.set_defaults(func=cmd_convert_lead)

    s = writer("import", "bulk create/update from CSV or JSON")
    s.add_argument("entity", help="org | person | deal | product | activity | lead | note")
    s.add_argument("file", help=".csv (header row = field names) or .json (list of objects)")
    s.add_argument("--match", help="upsert key: field name/code (e.g. email, name, 'Sonar Account ID')")
    s.add_argument("--map", action="append", default=[], help="'CSV Column=Pipedrive field' (empty target skips)")
    s.add_argument("--plan-out", help="write the full per-row plan (and results) as JSON")
    s.add_argument("--show", type=int, default=40, help="plan rows to print (default 40)")
    s.set_defaults(func=cmd_import)
    return p


def main() -> int:
    a = build_parser().parse_args()
    _load_infowest_env()
    token = os.environ.get(ENV_TOKEN)
    if not token:
        print(f"set {ENV_TOKEN} (env or ~/.config/infowest/.env)", file=sys.stderr)
        return 2
    c = Client(os.environ.get(ENV_BASE) or DEFAULT_BASE, token)
    try:
        a.func(c, a)
    except PDError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"error: could not reach {c.root}: {exc}", file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
