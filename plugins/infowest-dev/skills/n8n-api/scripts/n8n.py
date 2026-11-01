#!/usr/bin/env python3
"""CLI for the n8n public REST API (https://n8n.infowest.com/api/v1).

Reads: workflows, one workflow (node summary or full JSON to disk), version
history, executions (metadata first; per-node data only on request),
credentials (never secrets), tags, variables, projects, folders, users,
data tables and rows, security audit, the live OpenAPI spec, and a raw
passthrough for any /api/v1 path.
Writes: create / update a workflow from a JSON file (read-only fields
stripped, settings whitelisted), publish / unpublish, archive / unarchive,
delete, retry / stop / delete executions, tag a workflow.
Packages (.n8np, beta): export with safe defaults, inspect offline, import /
import-selection (preview unless --yes).

Auth is an n8n API key in N8N_API_KEY, instance in N8N_API_URL (or the official
CLI's N8N_URL; a trailing /api/v1 is tolerated). Both may live in ~/.config/infowest/.env
(shared InfoWest env file). The key is never printed or logged.
"""

from __future__ import annotations

import argparse
import collections
import copy
import csv
import datetime as dt
import json
import os
import re
import secrets
import shutil
import statistics
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Iterable

ENV_URL = "N8N_API_URL"
ENV_KEY = "N8N_API_KEY"
DEFAULT_URL = "https://n8n.infowest.com"
PAGE = 100  # the API caps limit at 250; 100 keeps responses readable

# Only these keys belong in a POST/PUT body. Everything else the server returns
# (id, active, tags, versionId, shared, meta, sourceWorkflowId, ...) is read-only
# and a 400 if sent; activation state changes only via publish/unpublish.
WORKFLOW_WRITABLE = {"name", "description", "nodes", "connections", "settings", "staticData",
                     "pinData", "parentFolderId", "projectId", "nodeGroups"}
# workflowSettings has additionalProperties:false, so unknown keys 400 the whole
# request. availableInMCP is server-managed and rejected on write even though the
# schema lists it.
SETTINGS_ALLOWED = {"saveExecutionProgress", "saveManualExecutions", "saveDataErrorExecution",
                    "saveDataSuccessExecution", "executionTimeout", "errorWorkflow", "timezone",
                    "executionOrder", "binaryMode", "callerPolicy", "callerIds", "timeSavedMode",
                    "timeSavedPerExecution", "redactionPolicy", "customTelemetryTags",
                    "credentialResolverId"}


class N8nError(Exception):
    pass


class N8nPackageError(N8nError):
    """HTTP error with the untruncated body: a blocked import lists every issue in it."""

    def __init__(self, code: int, method: str, path: str, body: str) -> None:
        self.code = code
        self.body = body
        try:
            d = json.loads(body)
        except json.JSONDecodeError:
            d = None
        d = d if isinstance(d, dict) else {}
        details = d.get("details") if isinstance(d.get("details"), dict) else {}
        # The spec puts issues at the top level; the official CLI also reads details.issues.
        issues = d.get("issues") or details.get("issues") or []
        issues = issues if isinstance(issues, list) else [issues]
        # Keep the key/license hints; the 409/415 ones are about workflow PUTs, not packages.
        head = (_explain(code, method, path, body) if code in (401, 403)
                else f"HTTP {code} on {method} {path}: {d.get('message', body[:600])}")
        if code == 413:
            head += ("\n  the package exceeds the upload limit (N8N_ENDPOINTS_PAYLOAD_SIZE_MAX, default 16 MB, "
                     "or the reverse proxy's body limit)")
        lines = [head] + [f"  - {_issue_line(i)}" for i in issues]
        super().__init__("\n".join(lines))


def _issue_line(issue: Any) -> str:
    if not isinstance(issue, dict):
        return json.dumps(issue)
    rest = {k: v for k, v in issue.items() if k != "type"}
    return f"{issue.get('type', '?')}: {json.dumps(rest, separators=(',', ':'))}"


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


def normalize_base(url: str) -> str:
    url = url.strip().rstrip("/")
    if not url.startswith("http"):
        url = "https://" + url
    if url.endswith("/api/v1"):
        url = url[: -len("/api/v1")]
    return url


class Client:
    def __init__(self, base: str, key: str, timeout: int = 60) -> None:
        self.base = normalize_base(base)
        self.key = key
        self.timeout = timeout

    def send(self, method: str, path: str, params: dict[str, Any] | None = None,
             data: bytes | None = None, content_type: str | None = None,
             full_error: bool = False) -> tuple[bytes, Any]:
        """One HTTP round trip: (raw body, response headers).

        full_error raises N8nPackageError with the whole body, whose issue lists
        would not survive request()'s truncation.
        """
        if not path.startswith("/api/"):
            path = "/api/v1" + (path if path.startswith("/") else "/" + path)
        query = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
        url = self.base + path + ("?" + urllib.parse.urlencode(query, doseq=True) if query else "")
        headers = {"X-N8N-API-KEY": self.key, "Accept": "application/json"}
        if content_type:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read(), resp.headers
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            if full_error:
                raise N8nPackageError(exc.code, method, path, detail) from None
            raise N8nError(_explain(exc.code, method, path, detail[:600])) from None
        except urllib.error.URLError as exc:
            raise N8nError(f"cannot reach {self.base}: {exc.reason}") from None
        except (TimeoutError, OSError) as exc:
            # A read timeout escapes URLError; a non-GET may still have completed server-side.
            hint = "" if method == "GET" else "; it may have completed on the server, so check before re-running"
            raise N8nError(f"{method} {path} failed after sending ({exc}){hint}") from None

    def request(self, method: str, path: str, params: dict[str, Any] | None = None,
                body: Any = None) -> Any:
        data = None
        content_type = None
        # /activate returned 415 on a header-less empty POST (live 2026-08-22), so every
        # non-GET carries a JSON content type and at least an empty object.
        if method != "GET":
            data = json.dumps(body if body is not None else {}).encode()
            content_type = "application/json"
        raw, _ = self.send(method, path, params, data, content_type)
        if not raw.strip():
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw.decode(errors="replace")

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self.request("GET", path, params)

    def paged(self, path: str, params: dict[str, Any] | None = None,
              max_items: int | None = None,
              keep: Callable[[dict[str, Any]], bool] | None = None) -> list[dict[str, Any]]:
        """Follow nextCursor until exhausted or max_items collected.

        A short or empty page also ends the walk: /data-tables/{id}/rows returns a
        nextCursor even on its last page, so looping on the cursor alone never terminates.
        `keep` filters each page before it counts toward max_items, so a client-side
        filter can't come up empty just because its matches sit past the first max_items.
        """
        params = dict(params or {})
        params.setdefault("limit", min(PAGE, max_items) if max_items and not keep else PAGE)
        out: list[dict[str, Any]] = []
        cursor = None
        while True:
            if cursor:
                params["cursor"] = cursor
            page = self.get(path, params)
            if isinstance(page, dict) and "data" in page:
                out.extend(filter(keep, page["data"]) if keep else page["data"])
                short = len(page["data"]) < int(params["limit"])
                cursor = None if short or page.get("nextCursor") == cursor else page.get("nextCursor")
            elif isinstance(page, list):
                out.extend(page)
                cursor = None
            else:
                out.append(page)
                cursor = None
            if not cursor or (max_items and len(out) >= max_items):
                break
        return out[:max_items] if max_items else out


def _explain(code: int, method: str, path: str, detail: str) -> str:
    msg = detail
    try:
        msg = json.loads(detail).get("message", detail)
    except (json.JSONDecodeError, AttributeError):
        pass
    hint = {
        401: f"unauthorized - check {ENV_KEY} (n8n > Settings > n8n API); keys expire if created with an expiry",
        403: "forbidden - the API key lacks the scope for this endpoint (scopes are chosen at key creation), "
             "or the feature needs an enterprise license",
        404: "not found - wrong id, archived/deleted object, or the endpoint does not exist on this n8n version",
        409: "conflict - the workflow changed since you read it (versionId) or a trigger conflicts",
        415: "unsupported media type - send Content-Type: application/json (the CLI always does)",
    }.get(code, "")
    return f"HTTP {code} on {method} {path}: {msg}" + (f" [{hint}]" if hint else "")


# ---------------------------------------------------------------- formatting

def ts(value: Any) -> str:
    if not value:
        return ""
    try:
        d = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return d.astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(value)


def secs(a: Any, b: Any) -> float | None:
    try:
        s = dt.datetime.fromisoformat(str(a).replace("Z", "+00:00"))
        e = dt.datetime.fromisoformat(str(b).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    return (e - s).total_seconds()


def dur(a: Any, b: Any) -> str:
    n = secs(a, b)
    if n is None:
        return ""
    return f"{n:.1f}s" if n < 90 else f"{n / 60:.1f}m"


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (dict, list)):
        return json.dumps(v, separators=(",", ":"))
    return str(v)


def emit(rows: list[dict[str, Any]], a: argparse.Namespace, columns: list[str] | None = None) -> None:
    if a.json:
        json.dump(rows, sys.stdout, indent=2)
        print()
        return
    if not rows:
        print("(no rows)", file=sys.stderr)
        return
    cols = columns if columns and not a.all_columns else list(rows[0].keys())
    if a.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: _cell(r.get(c)) for c in cols})
        return
    table = [[_cell(r.get(c))[:80] for c in cols] for r in rows]
    widths = [max(len(c), *(len(t[i]) for t in table)) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    for t in table:
        print("  ".join(v.ljust(w) for v, w in zip(t, widths)))
    print(f"{len(rows)} rows", file=sys.stderr)


def dump(obj: Any) -> None:
    json.dump(obj, sys.stdout, indent=2)
    print()


def save(obj: Any, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2)
        fh.write("\n")
    print(f"wrote {path}", file=sys.stderr)


def load_json_arg(text: str | None) -> Any:
    if text is None:
        return None
    if text.startswith("@"):
        with open(text[1:], encoding="utf-8") as fh:
            return json.load(fh)
    return json.loads(text)


def confirm(a: argparse.Namespace, what: str) -> None:
    if not a.yes:
        raise N8nError(f"refusing to {what} without --yes")


# ---------------------------------------------------------------- workflows

def wf_row(w: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": w.get("id"), "name": w.get("name"), "active": w.get("active"),
        "archived": w.get("isArchived"), "nodes": len(w.get("nodes") or []),
        "tags": ",".join(t.get("name", "") for t in w.get("tags") or []),
        "updated": ts(w.get("updatedAt")),
    }


def capped(c: Client, path: str, params: dict[str, Any] | None, a: argparse.Namespace,
           keep: Callable[[dict[str, Any]], bool] | None = None,
           hint: str = "use --all/--limit") -> list[dict[str, Any]]:
    """paged() up to --limit (or everything with --all), warning on stderr when more exist."""
    if getattr(a, "all", False):
        return c.paged(path, params, None, keep=keep)
    # One row past the limit says whether more exist.
    rows = c.paged(path, params, a.limit + 1, keep=keep)
    if len(rows) > a.limit:
        rows = rows[:a.limit]
        print(f"warning: stopped at {a.limit} rows; more may exist ({hint})", file=sys.stderr)
    return rows


def cmd_workflows(c: Client, a: argparse.Namespace) -> None:
    params: dict[str, Any] = {"excludePinnedData": "true", "projectId": a.project}
    if a.active is not None:
        params["active"] = "true" if a.active else "false"
    if a.drafts:
        # Inactive workflows have activeVersionId null, so every one would look like a draft.
        params["active"] = "true"
    if a.tag:
        params["tags"] = a.tag
    pat = re.compile(re.escape(a.name), re.I) if a.name else None

    def keep(w: dict[str, Any]) -> bool:
        # Client-side filters run per page, so --limit counts matching rows.
        return ((not a.drafts or w.get("versionId") != w.get("activeVersionId"))
                and (not pat or bool(pat.search(w.get("name") or "")))
                and (a.archived or not w.get("isArchived")))

    rows = capped(c, "/workflows", params, a, keep)
    emit([w if a.json and a.all_columns else wf_row(w) for w in rows], a,
         ["id", "name", "active", "nodes", "tags", "updated"])


def node_row(n: dict[str, Any]) -> dict[str, Any]:
    return {"name": n.get("name"), "type": n.get("type"), "v": n.get("typeVersion"),
            "disabled": n.get("disabled", False),
            "credentials": ",".join(f"{k}:{v.get('name', v.get('id'))}"
                                    for k, v in (n.get("credentials") or {}).items())}


def cmd_workflow(c: Client, a: argparse.Namespace) -> None:
    w = c.get(f"/workflows/{a.id}", {"excludePinnedData": "true" if not a.pinned else "false"})
    if a.save:
        save(w, a.save)
        return
    if a.json:
        dump(w)
        return
    head = {k: w.get(k) for k in ("id", "name", "active", "isArchived", "versionId",
                                  "activeVersionId", "triggerCount", "parentFolderId")}
    head["tags"] = [t.get("name") for t in w.get("tags") or []]
    proj = _project_of(w) or {}
    head["project"] = f"{proj.get('name', '')} ({proj.get('id', '')}, {proj.get('type', '')})".strip()
    head["settings"] = w.get("settings")
    head["updatedAt"] = ts(w.get("updatedAt"))
    for k, v in head.items():
        print(f"{k}: {_cell(v)}")
    print()
    emit([node_row(n) for n in w.get("nodes") or []], a, ["name", "type", "v", "disabled", "credentials"])
    conns = w.get("connections") or {}
    print(f"connections from {len(conns)} nodes", file=sys.stderr)


def clean_workflow(w: dict[str, Any], keep_settings: dict[str, Any] | None = None,
                   creating: bool = False) -> dict[str, Any]:
    """Strip read-only fields and unknown settings keys so the body validates.

    availableInMCP is server-managed: an update leaves the live flag alone, so dropping it is
    silent there; a create can't carry it, so a source that had it on gets a workflow its
    MCP-exposed siblings can't see until someone flips the toggle, and the note says so.
    """
    body = {k: v for k, v in w.items() if k in WORKFLOW_WRITABLE and (v is not None or k == "staticData")}
    settings = dict(keep_settings or {})
    settings.update(body.get("settings") or {})
    dropped = sorted(set(settings) - SETTINGS_ALLOWED - {"availableInMCP"})
    if creating and settings.get("availableInMCP") is True:
        print('note: not exposed to the MCP: flip "Available in MCP" in the workflow\'s settings '
              "if it should be (the REST API can't set it)", file=sys.stderr)
    if dropped:
        print(f"note: dropping settings keys the API rejects on write: {', '.join(dropped)}",
              file=sys.stderr)
    body["settings"] = {k: v for k, v in settings.items() if k in SETTINGS_ALLOWED}
    body.setdefault("connections", {})
    body.setdefault("nodes", [])
    return body


# ---------------------------------------------------------------- graph comparison

# Code / Code Tool nodes store their script in parameters.jsCode (or pythonCode); a
# change there is deployable state we render specially in a diff.
CODE_TYPES = ("n8n-nodes-base.code", "@n8n/n8n-nodes-langchain.toolCode")


def canon(v: Any) -> str:
    """Key-sorted JSON so key ORDER (which differs between a committed copy and a
    fresh generation) is invisible, while any value change stays visible."""
    return json.dumps(v, sort_keys=True, separators=(",", ":"))


def nodes_by_name(w: dict[str, Any], label: str) -> dict[str, dict[str, Any]]:
    """Index nodes by name. The editor enforces uniqueness but the public API and a
    hand-edited JSON do not, and a plain dict assignment would collapse a duplicate so
    drift in the shadowed node reports as no drift -- a duplicate is malformed input."""
    m: dict[str, dict[str, Any]] = {}
    for n in w.get("nodes") or []:
        name = n.get("name")
        if name in m:
            raise N8nError(f"{label}: duplicate node name {name!r}")
        m[name] = n
    return m


def code_key(node: dict[str, Any]) -> str | None:
    """The parameter holding a Code/toolCode script (jsCode, else pythonCode), or None."""
    if node.get("type") not in CODE_TYPES:
        return None
    return "jsCode" if "jsCode" in (node.get("parameters") or {}) else "pythonCode"


def code_of(node: dict[str, Any]) -> str | None:
    """The Code/toolCode script (jsCode, else pythonCode), or None for other node types."""
    key = code_key(node)
    return (node.get("parameters") or {}).get(key) if key else None


def compare_graphs(a: dict[str, Any], b: dict[str, Any], ignore_keys: tuple[str, ...] = (),
                   subset: bool = False) -> dict[str, Any]:
    """Compare two workflows on every field a PUT transmits -- the whole node object,
    not just parameters, so a changed credentials id, typeVersion or an added disabled
    flag counts as drift. `position` plus ignore_keys are the only allowances; settings
    are compared on the writable keys only. subset=True is the post-PUT mode: only keys
    present in a's node are checked against b's, ignoring keys the server adds on read
    (webhookId, createdAt, updatedAt, id)."""
    ignore = set(ignore_keys) | {"position"}
    na = nodes_by_name(a, "a")
    nb = nodes_by_name(b, "b")
    only_in_a = sorted(set(na) - set(nb))
    only_in_b = sorted(set(nb) - set(na))
    diff_fields: dict[str, list[str]] = {}
    code_delta: dict[str, tuple[int, int]] = {}
    code_keys: dict[str, str] = {}
    code_other: dict[str, list[str]] = {}
    for name in sorted(set(na) & set(nb)):
        sa = {k: v for k, v in na[name].items() if k not in ignore}
        sb = {k: v for k, v in nb[name].items() if k not in ignore}
        changed = []
        for k in sorted(set(sa) | set(sb)):
            if subset and k not in sa:
                continue  # server added this key on read
            if canon(sa.get(k)) != canon(sb.get(k)):
                changed.append(k)
        if changed:
            diff_fields[name] = changed
        ca, cb = code_of(na[name]), code_of(nb[name])
        if (ca is not None or cb is not None) and (ca or "") != (cb or ""):
            code_delta[name] = (len(ca or ""), len(cb or ""))
            ka, kb = code_key(na[name]), code_key(nb[name])
            code_keys[name] = ka if ka == kb else f"{ka} -> {kb}"
            # What else changed on the node, so the code line can't hide a stale typeVersion
            # or a flipped parameter next to the script.
            pa, pb = ({k: v for k, v in (n.get("parameters") or {}).items()
                       if k not in ("jsCode", "pythonCode")} for n in (na[name], nb[name]))
            code_other[name] = [k for k in changed if k != "parameters"] + (
                ["parameters"] if "parameters" in changed and canon(pa) != canon(pb) else [])
    conn_equal = canon(a.get("connections") or {}) == canon(b.get("connections") or {})
    sa_settings = {k: v for k, v in (a.get("settings") or {}).items() if k in SETTINGS_ALLOWED}
    sb_settings = {k: v for k, v in (b.get("settings") or {}).items() if k in SETTINGS_ALLOWED}
    if subset:
        # Post-PUT: the server may materialize a default we never sent (executionOrder on a
        # workflow that omitted it). Only assert the keys we actually transmitted.
        settings_equal = all(canon(v) == canon(sb_settings.get(k)) for k, v in sa_settings.items())
    else:
        settings_equal = canon(sa_settings) == canon(sb_settings)
    name_equal = a.get("name") == b.get("name")
    ok = (not only_in_a and not only_in_b and not diff_fields
          and len(na) == len(nb) and conn_equal and settings_equal and name_equal)
    return {
        "only_in_a": only_in_a, "only_in_b": only_in_b, "diff_fields": diff_fields,
        "code_delta": code_delta, "code_keys": code_keys, "code_other": code_other,
        "conn_equal": conn_equal, "settings_equal": settings_equal,
        "name_equal": name_equal, "count_a": len(na), "count_b": len(nb), "ok": ok,
        # render support for change_lines (single-arg by contract): node types for
        # added/removed lines, and the values behind the settings/name deltas.
        "types": {n: (na.get(n) or nb.get(n) or {}).get("type", "") for n in only_in_a + only_in_b},
        "settings_a": sa_settings, "settings_b": sb_settings,
        "name_a": a.get("name"), "name_b": b.get("name"),
    }


def change_lines(result: dict[str, Any]) -> list[str]:
    """One human-readable line per change in a compare_graphs result."""
    out = []
    for name in result["only_in_b"]:
        out.append(f"+ node {name} ({result['types'].get(name, '')})")
    for name in result["only_in_a"]:
        out.append(f"- node {name}")
    for name in sorted(result["diff_fields"]):
        if name in result["code_delta"]:
            la, lb = result["code_delta"][name]
            other = result["code_other"].get(name)
            out.append(f"~ node {name}: {result['code_keys'].get(name, 'code')} {la} -> {lb} chars"
                       + (f"; also changed ({', '.join(other)})" if other else ""))
        else:
            out.append(f"~ node {name}: parameters/flags changed "
                       f"({', '.join(result['diff_fields'][name])})")
    if not result["conn_equal"]:
        out.append("~ connections changed")
    if not result["settings_equal"]:
        out.append(f"~ settings {canon(result['settings_a'])} -> {canon(result['settings_b'])}")
    if not result["name_equal"]:
        out.append(f"~ name {result['name_a']} -> {result['name_b']}")
    return out


def load_workflow_ref(c: Client, ref: str) -> dict[str, Any]:
    """A workflow to diff: a local JSON file if the path exists, else GET /workflows/{ref}."""
    if os.path.isfile(ref):
        with open(ref, encoding="utf-8") as fh:
            return json.load(fh)
    return c.get(f"/workflows/{ref}", {"excludePinnedData": "true"})


def cmd_diff(c: Client, a: argparse.Namespace) -> None:
    left = load_workflow_ref(c, a.a)
    right = load_workflow_ref(c, a.b)
    for w, ref in ((left, a.a), (right, a.b)):
        if not isinstance(w.get("nodes"), list) or not w["nodes"]:
            raise N8nError(f"{ref}: not a workflow JSON (nodes must be a non-empty list)")
    result = compare_graphs(left, right, ignore_keys=tuple(a.ignore_keys or ()))
    if a.json:
        dump(result)
    else:
        for line in change_lines(result) or ["(no changes)"]:
            print(line)
        print(f"{result['count_a']} vs {result['count_b']} nodes; "
              f"{'equal' if result['ok'] else 'DRIFT'}", file=sys.stderr)
    if not result["ok"]:
        raise SystemExit(1)


# ---------------------------------------------------------------- gated PUT

def _snapshot_path(input_file: str | None, wid: str) -> str:
    """Default pre-PUT snapshot path: next to the input file (never /tmp), stamped."""
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if input_file:
        directory = os.path.dirname(os.path.abspath(input_file))
        stem = os.path.splitext(os.path.basename(input_file))[0]
    else:
        directory, stem = os.getcwd(), "workflow"
    return os.path.join(directory, f"{stem}.pre-{wid}-{stamp}.json")


def gated_put(c: Client, a: argparse.Namespace, wid: str, live: dict[str, Any],
              candidate: dict[str, Any], *, input_file: str | None, what: str) -> dict[str, Any] | None:
    """The gated PUT shared by `update` and `set-field`. `live` is the untouched
    pre-image (never mutated -- callers deep-copy before editing); `candidate` is the
    desired workflow BEFORE clean_workflow. Returns the verify GET, or None on a dry run
    (callers must treat None as "stop"). Records the snapshot path on `a.snapshot`."""
    # 1. archived -> error; validate the candidate graph BEFORE cleaning (clean_workflow
    #    manufactures nodes:[] for a {} input and would otherwise let an empty graph through).
    if live.get("isArchived"):
        raise N8nError("workflow is archived; unarchive first")
    if not isinstance(candidate.get("nodes"), list) or not candidate["nodes"]:
        raise N8nError("candidate workflow has no nodes (a non-empty nodes list is required)")
    # 2. draft drift: an unpublished UI edit is sitting on the target.
    if (live.get("active") and live.get("versionId") != live.get("activeVersionId")
            and not a.force):
        raise N8nError(f"draft drift: versionId {live.get('versionId')} != activeVersionId "
                       f"{live.get('activeVersionId')} -- publish or discard the draft first, or pass --force")
    # 3. optional node-count gate on the candidate.
    if a.expect_nodes is not None and len(candidate["nodes"]) != a.expect_nodes:
        raise N8nError(f"candidate has {len(candidate['nodes'])} nodes, --expect-nodes {a.expect_nodes}")
    # 4. clean, diff, print the change lines. A dry run stops here.
    body = clean_workflow(candidate, keep_settings=live.get("settings"))
    for line in change_lines(compare_graphs(live, body)) or ["(no changes)"]:
        print(line)
    a.snapshot = a.snapshot or _snapshot_path(input_file, wid)
    if a.dry_run:
        print(f"dry run - nothing written; snapshot would go to {a.snapshot}")
        return None
    # 5. confirm AFTER the dry-run exit, so a preview never needs --yes.
    confirm(a, what)
    # 6. pre-snapshot the live body for rollback.
    save(live, a.snapshot)
    # 7. re-GET and abort if the version moved out from under us.
    recheck = c.get(f"/workflows/{wid}", {"excludePinnedData": "true"})
    if recheck.get("versionId") != live.get("versionId"):
        raise N8nError(f"versionId moved before the PUT ({live.get('versionId')} -> "
                       f"{recheck.get('versionId')}); aborting -- re-read and retry")
    # 8. PUT (a published workflow republishes unless --draft says otherwise).
    # publishIfActive is a QUERY parameter; in the body the PUT 400s with
    # "Unrecognized key(s) in object: 'publishIfActive'" (live 2026-11-11).
    draft = getattr(a, "draft", False)
    c.request("PUT", f"/workflows/{wid}", params={"publishIfActive": "false"} if draft else None, body=body)
    # 9. post-PUT re-GET asserts.
    verify = c.get(f"/workflows/{wid}", {"excludePinnedData": "true"})
    failures = []
    if verify.get("active") != live.get("active"):
        failures.append("active flag changed across the PUT")
    if verify.get("active") and not draft and verify.get("versionId") != verify.get("activeVersionId"):
        failures.append("versionId != activeVersionId (not published)")
    if verify.get("active") and draft and verify.get("activeVersionId") != live.get("activeVersionId"):
        failures.append("activeVersionId changed across a --draft PUT (republished)")
    sub = compare_graphs(body, verify, subset=True)
    if not sub["ok"]:
        detail = []
        if sub["only_in_a"]:
            detail.append(f"nodes dropped: {', '.join(sub['only_in_a'])}")
        if sub["diff_fields"]:
            detail.append("fields changed: " + "; ".join(
                f"{n}({','.join(ks)})" for n, ks in sub["diff_fields"].items()))
        if not sub["conn_equal"]:
            detail.append("connections")
        if not sub["settings_equal"]:
            detail.append("settings")
        if not sub["name_equal"]:
            detail.append("name")
        failures.append("server state differs from what was sent -- " + "; ".join(detail))
    vnodes = nodes_by_name(verify, "verify")
    for name, node in nodes_by_name(body, "body").items():
        src = code_of(node)
        if src is None:
            continue
        vnode = vnodes.get(name, {})
        if code_of(vnode) != src:
            failures.append(f"{name}: code not byte-identical after PUT")
        lang = (node.get("parameters") or {}).get("language")
        if lang and (vnode.get("parameters") or {}).get("language") != lang:
            failures.append(f"{name}: parameters.language lost")
    if failures:
        raise N8nError("post-PUT assertions failed (the PUT already applied; roll back from "
                       f"{a.snapshot}):\n  - " + "\n  - ".join(failures))
    # 10. return the verify GET for the caller's summary line.
    return verify


def cmd_create(c: Client, a: argparse.Namespace) -> None:
    w = load_json_arg("@" + a.file)
    body = clean_workflow(w, creating=True)
    if a.name:
        body["name"] = a.name
    if a.folder:
        body["parentFolderId"] = a.folder
    if "name" not in body:
        raise N8nError("workflow JSON has no name; pass --name")
    created = c.request("POST", "/workflows", body=body)
    print(f"created {created.get('id')}  {created.get('name')}  {c.base}/workflow/{created.get('id')}")
    if a.publish:
        _publish(c, created["id"], True)


def cmd_update(c: Client, a: argparse.Namespace) -> None:
    if a.draft and a.publish:
        raise N8nError("--draft and --publish contradict each other; pick one")
    candidate = load_json_arg("@" + a.file)
    live = c.get(f"/workflows/{a.id}", {"excludePinnedData": "true"})
    # A PUT replaces the whole workflow: carry the live name over when the file omits it.
    if not candidate.get("name"):
        candidate["name"] = live.get("name")
    verify = gated_put(c, a, a.id, live, candidate, input_file=a.file, what="update a workflow")
    if verify is None:
        return  # dry run: never fall through to --publish
    print(f"updated {a.id}  versionId={live.get('versionId')}->{verify.get('versionId')}  "
          f"active={verify.get('active')}  snapshot={a.snapshot}")
    if a.publish:
        _publish(c, a.id, True)


# ---------------------------------------------------------------- set-field

# Which node types the system prompt lives on, versus chain / code nodes.
SYSTEM_MESSAGE_TYPES = ("@n8n/n8n-nodes-langchain.agent", "@n8n/n8n-nodes-langchain.agentTool")
CHAIN_TYPES = ("@n8n/n8n-nodes-langchain.chainLlm",)
TOOLCODE_TYPES = ("@n8n/n8n-nodes-langchain.toolCode",)


def _read_file(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _get_node_field(node: dict[str, Any], field: str) -> str:
    """Read the field's current value (with the leading `=` intact for expression fields)."""
    p = node.get("parameters") or {}
    if field == "code":
        return p.get("jsCode", "") or ""
    if field == "user":
        return p.get("text", "") or ""
    if node.get("type") in CHAIN_TYPES:
        vals = (p.get("messages") or {}).get("messageValues") or []
        return (vals[0].get("message", "") if vals else "") or ""
    return (p.get("options") or {}).get("systemMessage", "") or ""


def _set_node_field(node: dict[str, Any], field: str, value: str) -> None:
    p = node.setdefault("parameters", {})
    if field == "code":
        p["jsCode"] = value
        return
    if field == "user":
        p["text"] = value
        return
    if node.get("type") in CHAIN_TYPES:  # chainLlm keeps the system prompt under messages
        vals = p.setdefault("messages", {}).setdefault("messageValues", [])
        if vals:
            vals[0]["message"] = value
        else:
            vals.append({"message": value})
        return
    p.setdefault("options", {})["systemMessage"] = value


def _js_parse_check(src: str, is_tool: bool) -> None:
    """Best-effort: parse the body the way n8n wraps it, so a syntax error is caught
    before the PUT rather than silently breaking every call. Source is fed on STDIN, never
    argv (Windows caps the command line). No node on PATH -> one note, continue."""
    import subprocess  # only needed here; keeps the import out of the module's hot path
    node = shutil.which("node")
    if not node:
        print("note: node not on PATH; skipping the JS parse check", file=sys.stderr)
        return
    # A plain Code node is wrapped with $input/$/require (plus our __now); a Code TOOL node
    # binds `query` only, so `new Function('query', src)` models the unbound-query call.
    wrap = ("new Function('query', require('fs').readFileSync(0,'utf8'))" if is_tool else
            "new Function('$input','$','require','__now', require('fs').readFileSync(0,'utf8'))")
    r = subprocess.run([node, "-e", wrap], input=src, text=True, capture_output=True)
    if r.returncode != 0:
        raise N8nError(f"JS parse check failed:\n{r.stderr.strip()[-800:]}")


def cmd_set_field(c: Client, a: argparse.Namespace) -> None:
    new_text = _read_file(a.file)
    if a.expect_header:
        first = new_text.splitlines()[0] if new_text else ""
        if not re.search(a.expect_header, first):
            raise N8nError(f"first line {first[:80]!r} does not match --expect-header {a.expect_header!r}")
    description = None
    if a.description_file:
        if a.field != "code":
            raise N8nError("--description-file only valid with --field code")
        description = _read_file(a.description_file)
        if description.endswith("\n"):
            description = description[:-1]
    live = c.get(f"/workflows/{a.id}", {"excludePinnedData": "true"})
    node = nodes_by_name(live, "workflow").get(a.node)
    if node is None:
        raise N8nError(f"node {a.node!r} not found on {live.get('name')!r}")
    ntype = node.get("type", "")
    field = a.field
    # Type/field compatibility (the system-vs-user swap gotcha, and code-only fields).
    if field == "system" and ntype not in SYSTEM_MESSAGE_TYPES + CHAIN_TYPES:
        raise N8nError(f"{a.node!r} is {ntype}; --field system only targets agent/agentTool/chainLlm nodes")
    if field == "user" and ntype in CODE_TYPES:
        raise N8nError(f"{a.node!r} is {ntype}; --field user does not target Code nodes (use --field code)")
    if field == "code" and ntype not in CODE_TYPES:
        raise N8nError(f"{a.node!r} is {ntype}; --field code only targets Code/toolCode nodes")
    if field == "code" and (node.get("parameters") or {}).get("language", "javaScript") != "javaScript":
        raise N8nError(f"{a.node!r} is a non-javaScript Code node; --field code writes jsCode only")
    old = _get_node_field(node, field)
    # {{ guard: expression-mode fields evaluate `{{ }}` even inside code fences / comments,
    # so a newly-added literal `{{` is almost always a bug.
    if field in ("system", "user") and not a.allow_new_braces \
            and new_text.count("{{") > old.count("{{"):
        raise N8nError(f"{a.file} adds a literal '{{{{' not present live; pass --allow-new-braces "
                       "if the new expression syntax is intended")
    if field == "code":
        _js_parse_check(new_text, ntype in TOOLCODE_TYPES)
    # jsCode is stored RAW; expression fields carry a leading `=`.
    value = new_text if field == "code" else "=" + new_text
    old_desc = (node.get("parameters") or {}).get("description", "") or ""
    if old == value and (description is None or old_desc == description):
        print("nothing to deploy (field byte-identical to live)", file=sys.stderr)
        return
    # Mutate a deep copy so `live` stays the untouched pre-image for the diff and snapshot.
    candidate = copy.deepcopy(live)
    cnode = nodes_by_name(candidate, "candidate")[a.node]
    _set_node_field(cnode, field, value)
    if description is not None:
        cnode.setdefault("parameters", {})["description"] = description
    verify = gated_put(c, a, a.id, live, candidate, input_file=a.file, what=f"set {a.node}.{field}")
    if verify is None:
        return
    vnode = nodes_by_name(verify, "verify").get(a.node, {})
    if _get_node_field(vnode, field) != value:
        raise N8nError(f"{a.node}.{field} not byte-identical on the verify GET (snapshot: {a.snapshot})")
    if description is not None and (vnode.get("parameters") or {}).get("description", "") != description:
        raise N8nError(f"{a.node} description not byte-identical on the verify GET (snapshot: {a.snapshot})")
    print(f"set {a.node}.{field}  {len(old)}->{len(value)} chars  "
          f"versionId={live.get('versionId')}->{verify.get('versionId')}  snapshot={a.snapshot}")


def _publish(c: Client, wid: str, on: bool, quiet: bool = False) -> None:
    new, old = ("publish", "activate") if on else ("unpublish", "deactivate")
    try:
        r = c.request("POST", f"/workflows/{wid}/{new}")
    except N8nError as exc:
        if "HTTP 404" not in str(exc):
            raise
        r = c.request("POST", f"/workflows/{wid}/{old}")  # pre-2.x instance
    # quiet routes the line to stderr so callers with a JSON stdout contract (probe) stay clean.
    print(f"{new}ed {wid}  active={r.get('active')}  activeVersionId={r.get('activeVersionId', r.get('versionId'))}",
          file=sys.stderr if quiet else sys.stdout)


def cmd_publish(c: Client, a: argparse.Namespace) -> None:
    _publish(c, a.id, True)


def cmd_unpublish(c: Client, a: argparse.Namespace) -> None:
    _publish(c, a.id, False)


def cmd_archive(c: Client, a: argparse.Namespace) -> None:
    r = c.request("POST", f"/workflows/{a.id}/{'unarchive' if a.undo else 'archive'}")
    print(f"{'unarchived' if a.undo else 'archived'} {a.id}  {r.get('name')}")


def cmd_delete(c: Client, a: argparse.Namespace) -> None:
    w = c.get(f"/workflows/{a.id}", {"excludePinnedData": "true"})
    print(f"would delete {w.get('id')}  {w.get('name')}  active={w.get('active')}")
    confirm(a, "delete a workflow")
    delete_with_retry(c, a.id)
    print("deleted")


def cmd_history(c: Client, a: argparse.Namespace) -> None:
    rows = capped(c, f"/workflows/{a.id}/history", None, a, hint="raise --limit")
    emit([{"versionId": v.get("versionId", v.get("id")), "name": v.get("name"),
           "created": ts(v.get("createdAt")), "by": v.get("authors", v.get("createdBy")),
           "description": v.get("description")} for v in rows], a,
         ["versionId", "name", "created", "by", "description"])


def cmd_version(c: Client, a: argparse.Namespace) -> None:
    v = c.get(f"/workflows/{a.id}/versions/{a.version_id}")
    if a.save:
        save(v, a.save)
    else:
        dump(v)


def cmd_tag(c: Client, a: argparse.Namespace) -> None:
    if not a.set:
        dump(c.get(f"/workflows/{a.id}/tags"))
        return
    tags = {t["name"]: t["id"] for t in c.paged("/tags")}
    missing = [t for t in a.set if t not in tags]
    if missing:
        raise N8nError(f"no such tag(s): {', '.join(missing)} (create with: raw POST /tags --data '{{\"name\":...}}')")
    r = c.request("PUT", f"/workflows/{a.id}/tags", body=[{"id": tags[t]} for t in a.set])
    print("tags:", ", ".join(t.get("name", "") for t in r))


def cmd_transfer(c: Client, a: argparse.Namespace) -> None:
    confirm(a, "transfer a workflow between projects")
    c.request("PUT", f"/workflows/{a.id}/transfer", body={"destinationProjectId": a.project})
    print(f"transferred {a.id} to project {a.project}")


# ---------------------------------------------------------------- executions

def exec_row(e: dict[str, Any]) -> dict[str, Any]:
    n = secs(e.get("startedAt"), e.get("stoppedAt"))
    return {"id": e.get("id"), "workflowId": e.get("workflowId"), "status": e.get("status"),
            "mode": e.get("mode"), "started": ts(e.get("startedAt")),
            "took": dur(e.get("startedAt"), e.get("stoppedAt")),
            "retryOf": e.get("retryOf"),
            # Unformatted, for --json / --all-columns: "started" and "took" are display strings.
            "startedAt": e.get("startedAt"), "stoppedAt": e.get("stoppedAt"),
            "seconds": None if n is None else round(n, 3)}


def _exec_params(a: argparse.Namespace) -> dict[str, Any]:
    return {"workflowId": a.workflow, "status": a.status, "projectId": a.project,
            "startedAfter": a.since, "startedBefore": a.before}


def cmd_executions(c: Client, a: argparse.Namespace) -> None:
    if a.summary:
        return cmd_window_summary(c, a)
    if a.node or a.find is not None:
        raise N8nError("--node and --find need --summary")
    a.limit = a.limit or 25
    rows = capped(c, "/executions", _exec_params(a), a)
    # --json --all-columns keeps every API field (finished, waitTill, ...), like `workflows`.
    emit([{**e, **exec_row(e)} if a.json and a.all_columns else exec_row(e) for e in rows], a, ["id", "workflowId", "status", "mode", "started", "took"])


def _run_data(e: dict[str, Any]) -> dict[str, Any]:
    return (((e.get("data") or {}).get("resultData") or {}).get("runData")) or {}


def model_caps(w: dict[str, Any]) -> dict[str, int | None]:
    """Output-token cap per Anthropic chat-model node; None when it can't be known."""
    caps: dict[str, int | None] = {}
    for n in w.get("nodes") or []:
        if not str(n.get("type", "")).endswith("lmChatAnthropic"):
            continue
        o = (n.get("parameters") or {}).get("options") or {}
        cap = o.get("maxTokensToSample")
        # Thinking modes send max_tokens = maxTokensToSample ?? 4096 (node source, n8n 2.40).
        if cap is None and o.get("thinkingMode") in ("adaptive", "manual"):
            cap = 4096
        caps[n.get("name")] = cap if isinstance(cap, (int, float)) else None
    return caps


def _redaction_reasons(runs: list[dict[str, Any]] | None) -> collections.Counter:
    """Count redacted items in a node's runs by `redaction.reason` (empty if none are redacted)."""
    reasons: collections.Counter = collections.Counter()
    for run in runs or []:
        for outs in (run.get("data") or {}).values():
            for out in outs or []:
                for i in out or []:
                    r = i.get("redaction") or {}
                    if r.get("redacted"):
                        reasons[r.get("reason") or "no reason given"] += 1
    return reasons


def _redaction_note(reasons: collections.Counter) -> str:
    return ", ".join(f"{n} {why}" for why, n in reasons.most_common())


def summarize_runs(execs: Iterable[dict[str, Any]], nodes: list[str] | None = None,
                   find: str | None = None, caps: dict[str, int | None] | None = None) -> dict[str, Any]:
    """Per-node counts across executions fetched with includeData.

    Only counts, node names, execution ids and error-message first lines leave this
    function: execution data here can hold customer PII (call transcripts), so item rows,
    prompts, model text and error descriptions/causes are never copied out.
    """
    per: dict[str, dict[str, Any]] = {}
    no_data: list[Any] = []
    found: list[dict[str, Any]] = []
    redacted: list[Any] = []
    for e in execs:
        rd = _run_data(e)
        if not rd:
            no_data.append(e.get("id"))
            continue
        if any(_redaction_reasons(runs) for runs in rd.values()):
            redacted.append(e.get("id"))
        hits = []
        for name, runs in rd.items():
            if nodes and name not in nodes:
                continue
            s = per.setdefault(name, {"runs": 0, "errors": 0, "messages": collections.Counter(),
                                      "model_runs": 0, "completion": [], "no_usage": 0})
            for run in runs or []:
                s["runs"] += 1
                err = run.get("error")
                if err:
                    s["errors"] += 1
                    msg = str(err.get("message") or "(no message)") if isinstance(err, dict) else str(err)
                    line = (msg.strip().splitlines() or ["(no message)"])[0][:90]
                    s["messages"][line] += 1
                out = run.get("data") or {}
                lm = out.get("ai_languageModel") or []
                first = (lm[0] or [None])[0] if lm else None
                if first:
                    j = first.get("json") or {}
                    s["model_runs"] += 1
                    usage = j.get("tokenUsage") or {}
                    if isinstance(usage.get("completionTokens"), (int, float)):
                        s["completion"].append(usage["completionTokens"])
                    else:
                        s["no_usage"] += 1
                if find and name not in hits and find in json.dumps(out, ensure_ascii=False):
                    hits.append(name)
        if hits:
            found.append({"id": e.get("id"), "nodes": hits})
    rows = []
    for name, s in per.items():
        row: dict[str, Any] = {"node": name, "runs": s["runs"], "errors": s["errors"],
                               "top_errors": s["messages"].most_common(5)}
        if s["model_runs"]:
            comp = s["completion"]
            cap = (caps or {}).get(name)
            row.update({"model_runs": s["model_runs"],
                        "completion_max": max(comp) if comp else None,
                        "completion_median": statistics.median(comp) if comp else None,
                        "no_token_usage": s["no_usage"], "cap": cap,
                        "at_cap": sum(t >= cap for t in comp) if cap is not None else None})
        rows.append(row)
    return {"nodes": rows, "no_data": no_data, "found": found if find else None, "redacted": redacted}


def cmd_window_summary(c: Client, a: argparse.Namespace) -> None:
    if not a.workflow or not a.since:
        raise N8nError("--summary needs --workflow and --since (it fetches every execution's data)")
    if a.csv:
        raise N8nError("--summary prints several tables; use --json for machine-readable output")
    try:
        wf = c.get(f"/workflows/{a.workflow}")
    except N8nError as exc:
        print(f"warning: no token caps ({exc})", file=sys.stderr)
        wf = None
    caps = model_caps(wf) if isinstance(wf, dict) else {}  # current version's caps
    # The server applies the window (references/infowest-instance.md), so the walk ends at --since.
    meta = c.paged("/executions", _exec_params(a), None)
    limit = a.limit or 200
    eta = round(len(meta) * 1.8 / 60, 1)  # ~1.8 s per execution measured live, pacing included
    if len(meta) > limit and not a.all:
        raise N8nError(f"{len(meta)} executions in the window, over --limit {limit} (~{eta} min to "
                       "fetch); narrow the window, raise --limit, or pass --all")
    if len(meta) > 20:
        print(f"{len(meta)} executions, ~{eta} min to fetch", file=sys.stderr)
    status_counts = dict(collections.Counter(e.get("status") or "?" for e in meta))
    failed = [{"id": e.get("id"), "status": e.get("status"), "mode": e.get("mode"),
               "startedAt": e.get("startedAt")} for e in meta if e.get("status") != "success"]
    state: dict[str, Any] = {"fetched": 0, "stopped": None}

    def fetch():
        # A generator, so each execution's data (megabytes) is dropped once aggregated.
        for i, e in enumerate(meta, 1):
            try:
                full = c.get(f"/executions/{e.get('id')}", {"includeData": "true"})
            except (N8nError, OSError, KeyboardInterrupt) as exc:
                # Don't retry into a crowdsec ban; report what was fetched. OSError covers read
                # timeouts and resets, which Client.request doesn't wrap.
                state["stopped"] = (f"stopped after {i - 1} of {len(meta)} executions: "
                                    f"{str(exc) or type(exc).__name__}")
                return
            if not isinstance(full, dict):
                state["stopped"] = (f"stopped after {i - 1} of {len(meta)} executions: non-JSON reply "
                                    f"for {e.get('id')} (likely a crowdsec block page)")
                return
            state["fetched"] = i
            yield {"id": e.get("id"), "data": full.get("data")}
            if i % 20 == 0 and i < len(meta):
                print(f"fetched {i}/{len(meta)}", file=sys.stderr)
            if i < len(meta):
                try:
                    time.sleep(1.2)  # crowdsec bans request bursts on this instance
                except KeyboardInterrupt:
                    state["stopped"] = f"interrupted after {i} of {len(meta)} executions"
                    return

    summary = summarize_runs(fetch(), a.node, a.find, caps)
    stopped = state["stopped"]
    result = {"workflow": a.workflow, "since": a.since, "until": a.before, "executions": len(meta),
              "fetched": state["fetched"], "stopped": stopped, "status": status_counts,
              "non_success": failed, **summary}
    if a.json:
        dump(result)
    else:
        print(f"workflow {a.workflow}  {a.since} .. {a.before or 'now'}: {len(meta)} executions")
        print("status: " + ", ".join(f"{k}={v}" for k, v in sorted(status_counts.items())))
        for f in failed:
            print(f"  {f['id']}  {f['status']}  {f['mode']}  {f['startedAt']}")
        print(f"\nper node ({state['fetched']} executions fetched"
              + (f", {len(summary['no_data'])} without run data (oversized?): "
                 f"{', '.join(map(str, summary['no_data']))}" if summary["no_data"] else "") + ")")
        emit([{k: r.get(k) for k in ("node", "runs", "errors")} for r in summary["nodes"]], a,
             ["node", "runs", "errors"])
        models = [r for r in summary["nodes"] if "model_runs" in r]
        if models:
            print("\nmodel sub-nodes (tokenUsage.completionTokens; at_cap = runs >= the node's output-token cap)")
            emit([{k: "-" if r.get(k) is None else r.get(k)  # no known cap: null in --json, "-" here
                   for k in ("node", "model_runs", "completion_max", "completion_median",
                             "no_token_usage", "cap", "at_cap")} for r in models], a)
        errs = [(r["node"], n, line) for r in summary["nodes"] for line, n in r["top_errors"]]
        if errs:
            print("\nerror first lines (top 5 per node)")
            for node, n, line in errs:
                print(f"  {node}  {n}x  {line}")
        if a.find:
            print(f"\n--find matched {len(summary['found'])} executions")
            for f in summary["found"]:
                print(f"  {f['id']}  {', '.join(f['nodes'])}")
            if summary["redacted"]:
                print(f"  {len(summary['redacted'])} executions have redacted items, which --find can't "
                      f"search: {', '.join(map(str, summary['redacted']))}")
    if stopped:
        raise N8nError(stopped)


def cmd_execution(c: Client, a: argparse.Namespace) -> None:
    want_data = a.data or a.node or a.save
    e = c.get(f"/executions/{a.id}", {"includeData": "true" if want_data else "false",
                                       "ignoreDataSizeLimit": "true" if a.full else None})
    if a.save:
        save(e, a.save)
        return
    if a.json and not a.node:
        dump(e)
        return
    for k in ("id", "workflowId", "status", "mode", "startedAt", "stoppedAt", "finished", "retryOf"):
        if k in e:
            print(f"{k}: {_cell(e[k])}")
    rd = _run_data(e)
    err = ((e.get("data") or {}).get("resultData") or {}).get("error")
    if err:
        print(f"error: {err.get('message', err)}  node={ (err.get('node') or {}).get('name') }")
    if a.node:
        runs = rd.get(a.node)
        if runs is None:
            raise N8nError(f"no run data for node {a.node!r}; nodes: {', '.join(rd)}")
        # AI sub-node output lives on ai_languageModel / ai_outputParser / ai_tool ports,
        # not data.main, so read every port and report the per-port counts.
        # A multi-output node (IF, Switch) is labelled per output, e.g. main[0] / main[1], so the
        # branch taken stays readable even when the items themselves are redacted. Every output
        # is listed, empty ones as =0, and items are then printed grouped by output.
        by_out: dict[tuple[str, int], list[Any]] = {}
        multi = False
        for run in runs:
            for port, outs in (run.get("data") or {}).items():
                multi = multi or len(outs or []) > 1
                for n, out in enumerate(outs or []):
                    by_out.setdefault((port, n), []).extend(i.get("json", i) for i in out or [])
        label = {k: f"{k[0]}[{k[1]}]" if multi else k[0] for k in by_out}
        keys = sorted(by_out)  # (port, int index): main[2] before main[10]
        cap = (lambda xs: xs[: a.items]) if a.items else (lambda xs: xs)
        if multi:
            dump({label[k]: cap(by_out[k]) for k in keys})
        else:
            dump(cap([i for k in keys for i in by_out[k]]))
        total = sum(len(v) for v in by_out.values())
        print(f"{total} items across ports: "
              + ", ".join(f"{label[k]}={len(by_out[k])}" for k in keys), file=sys.stderr)
        reasons = _redaction_reasons(runs)
        if reasons:
            print(f"{sum(reasons.values())} of {total} items are REDACTED ({_redaction_note(reasons)}): "
                  "an empty {} is not the node's real output. Item counts and branches above are "
                  "still real.", file=sys.stderr)
        return
    if want_data:
        print()
        rows = []
        for name, runs in rd.items():
            n_items = sum(len(out or []) for run in runs
                          for outs in (run.get("data") or {}).values() for out in outs or [])
            errs = [run.get("error", {}).get("message") for run in runs if run.get("error")]
            rows.append({"node": name, "runs": len(runs), "items": n_items,
                         "ms": sum(run.get("executionTime", 0) for run in runs),
                         "error": errs[0] if errs else ""})
        emit(rows, a, ["node", "runs", "items", "ms", "error"])
        reasons = sum((_redaction_reasons(runs) for runs in rd.values()), collections.Counter())
        if reasons:
            print(f"items are REDACTED ({_redaction_note(reasons)}): counts are real, item contents "
                  "read back as {}", file=sys.stderr)
        print("use --node NAME to print a node's output items", file=sys.stderr)
    elif "data" not in e:
        print("(metadata only; --data for per-node summary, --node NAME for items)", file=sys.stderr)


def cmd_retry(c: Client, a: argparse.Namespace) -> None:
    r = c.request("POST", f"/executions/{a.id}/retry", body={"loadWorkflow": a.latest})
    print(f"retry started: execution {r.get('id', r)}")


def cmd_stop(c: Client, a: argparse.Namespace) -> None:
    r = c.request("POST", f"/executions/{a.id}/stop")
    print(f"stopped {a.id}: {_cell(r)[:200]}")


def cmd_delete_execution(c: Client, a: argparse.Namespace) -> None:
    confirm(a, "delete an execution")
    c.request("DELETE", f"/executions/{a.id}")
    print(f"deleted execution {a.id}")


# ---------------------------------------------------------------- everything else

def cmd_credentials(c: Client, a: argparse.Namespace) -> None:
    rows = capped(c, "/credentials", None, a)
    emit([{"id": r.get("id"), "name": r.get("name"), "type": r.get("type"),
           "project": (_project_of(r) or {}).get("name"), "updated": ts(r.get("updatedAt"))}
          for r in rows], a, ["id", "name", "type", "project", "updated"])


def cmd_credential_schema(c: Client, a: argparse.Namespace) -> None:
    dump(c.get(f"/credentials/schema/{a.type}"))


def cmd_simple_list(path: str, columns: list[str]):
    def fn(c: Client, a: argparse.Namespace) -> None:
        rows = c.paged(path, None, None if getattr(a, "all", True) else a.limit)
        emit([{k: r.get(k) for k in columns} if not a.all_columns else r for r in rows], a, columns)
    return fn


def cmd_folders(c: Client, a: argparse.Namespace) -> None:
    if a.project:
        projects = [{"id": a.project, "name": ""}]
    else:
        try:
            projects = c.paged("/projects")
        except N8nError:
            projects = _projects_from_workflows(c)
    rows = []
    for proj in projects:
        # This endpoint pages with take/skip, NOT the limit/cursor every other list uses
        # (limit -> 400 "Unknown query parameter"), and it defaults to 10 while reporting the
        # real total in `count`. Asking for everything in one take avoids silently losing
        # folder 11 -- which is exactly how the Scratch folder went missing from this listing.
        page = c.get(f"/projects/{proj['id']}/folders", {"take": a.take})
        items = page.get("data", page) if isinstance(page, dict) else page
        total = page.get("count") if isinstance(page, dict) else None
        if total is not None and len(items) < total:
            print(f"warning: {proj['id']} reports {total} folders but returned {len(items)}; "
                  "raise --take", file=sys.stderr)
        for f in items:
            rows.append({"id": f.get("id"), "name": f.get("name"),
                         "parent": (f.get("parentFolder") or {}).get("id"),
                         "workflows": f.get("totalWorkflows", f.get("workflowCount")),
                         "project": f"{proj.get('name') or ''} ({proj['id']})".strip()})
    emit(rows, a, ["id", "name", "parent", "workflows", "project"])


def _projects_from_workflows(c: Client) -> list[dict[str, Any]]:
    """Written when GET /projects was license-gated (403 feat:projectRole:admin) on the
    community license; it answers since the 2026-10 Business upgrade, but this still works:
    every workflow row carries shared[].projectId and every credential row carries the
    project name. Collect the distinct projects, most workflows first."""
    counts: dict[str, int] = {}
    for w in c.paged("/workflows", {"excludePinnedData": "true"}):
        pid = (_project_of(w) or {}).get("id")
        if pid:
            counts[pid] = counts.get(pid, 0) + 1
    names = {(_project_of(cr) or {}).get("id"): (_project_of(cr) or {}).get("name")
             for cr in c.paged("/credentials")}
    if not counts:
        raise N8nError("cannot infer any project id; pass --project")
    return [{"id": pid, "name": names.get(pid) or ""} for pid in sorted(counts, key=lambda i: -counts[i])]


def resolve_project(c: Client, ref: str) -> dict[str, Any]:
    """A project id as given, or an email/name fragment matched against the project
    names credentials expose ("First Last <email>")."""
    if "@" not in ref and " " not in ref and len(ref) >= 12:
        return {"id": ref, "name": ""}
    needle = ref.lower()
    hits = {}
    for cr in c.paged("/credentials"):
        proj = _project_of(cr) or {}
        if needle in (proj.get("name") or "").lower():
            hits[proj["id"]] = proj
    if len(hits) != 1:
        raise N8nError(f"{ref!r} matched {len(hits)} projects by credential ownership; pass the project id "
                       "(the user must own at least one credential to be found this way)")
    return next(iter(hits.values()))


def _project_of(w: dict[str, Any]) -> dict[str, Any] | None:
    """Owning project of a workflow or credential. Workflow lists carry only
    shared[].projectId; a single workflow GET adds shared[].project{name,type};
    credential rows carry shared[] as {id, name, role} directly."""
    for sh in w.get("shared") or []:
        if sh.get("role") in ("workflow:owner", "credential:owner"):
            if sh.get("project"):
                return sh["project"]
            if sh.get("projectId"):
                return {"id": sh["projectId"]}
            return {"id": sh.get("id"), "name": sh.get("name")}
    return w.get("homeProject")


def cmd_users(c: Client, a: argparse.Namespace) -> None:
    rows = c.paged("/users", {"includeRole": "true"}, None)
    emit([{"id": u.get("id"), "email": u.get("email"), "name": f"{u.get('firstName', '')} {u.get('lastName', '')}".strip(),
           "role": u.get("role"), "pending": u.get("isPending")} for u in rows], a,
         ["id", "email", "name", "role", "pending"])


def cmd_datatables(c: Client, a: argparse.Namespace) -> None:
    rows = c.paged("/data-tables", {"projectId": a.project})
    emit([{"id": t.get("id"), "name": t.get("name"),
           "columns": ",".join(col.get("name", "") for col in t.get("columns") or []),
           "project": (t.get("project") or {}).get("name", t.get("projectId")), "updated": ts(t.get("updatedAt"))}
          for t in rows], a, ["id", "name", "columns", "project", "updated"])


def cmd_rows(c: Client, a: argparse.Namespace) -> None:
    params = {"filter": a.filter, "sortBy": a.sort, "search": a.search}
    # Counting a partial page would look complete, so --count-by always reads every row.
    rows = (c.paged(f"/data-tables/{a.table}/rows", params) if a.count_by
            else capped(c, f"/data-tables/{a.table}/rows", params, a))
    if a.count_by:
        # "col:N" groups on the value's first N characters, e.g. submitted_at:10 for the day.
        keys = [(k.split(":")[0], int(k.split(":")[1]) if ":" in k else None) for k in a.count_by.split(",")]
        counts: dict[tuple, int] = {}
        for r in rows:
            # null (column added after the row) and "" (written empty) count apart.
            g = tuple("(null)" if r.get(col) is None else _cell(r.get(col))[:n] or "(empty)" for col, n in keys)
            counts[g] = counts.get(g, 0) + 1
        names = [col for col, _ in keys]
        emit([{**dict(zip(names, g)), "count": n} for g, n in sorted(counts.items())], a, [*names, "count"])
        return
    if a.cols:
        # Project here, not via emit's columns, so --json and --all-columns narrow too.
        cols = a.cols.split(",")
        rows = [{k: r.get(k) for k in cols} for r in rows]
    emit(rows, a)


def cmd_audit(c: Client, a: argparse.Namespace) -> None:
    body = {"additionalOptions": {"daysAbandonedWorkflow": a.days}}
    if a.categories:
        body["additionalOptions"]["categories"] = a.categories
    dump(c.request("POST", "/audit", body=body))


def cmd_scopes(c: Client, a: argparse.Namespace) -> None:
    """What this key may do: GET /discover lists its scopes and every resource/operation."""
    d = c.get("/discover")
    d = d.get("data", d)
    if a.json:
        dump(d)
        return
    by_res: dict[str, list[str]] = {}
    for sc in d.get("scopes", []):
        res, _, op = sc.partition(":")
        by_res.setdefault(res, []).append(op)
    for res, ops in sorted(by_res.items()):
        print(f"{res}: {', '.join(ops)}")
    print(f"{len(d.get('scopes', []))} scopes; spec at {c.base}{d.get('specUrl', '/api/v1/openapi.yml')}", file=sys.stderr)


def cmd_raw(c: Client, a: argparse.Namespace) -> None:
    body = load_json_arg(a.data)
    params: dict[str, Any] = {}
    for kv in a.param or []:
        k, eq, v = kv.partition("=")
        if not eq or not k:
            raise N8nError(f"--param expects K=V, got {kv!r}")
        # A repeated key is sent once per value (urlencode doseq); a single one stays a string.
        if k not in params:
            params[k] = v
        elif isinstance(params[k], list):
            params[k].append(v)
        else:
            params[k] = [params[k], v]
    if a.method == "DELETE" and not a.yes and params.get("dryRun") != "true":
        raise N8nError(f"raw DELETE {a.path} deletes for real; preview with --param dryRun=true where the "
                       "route supports it, then re-run with --yes")
    if a.all and a.method == "GET":
        dump(c.paged(a.path, params))
    else:
        dump(c.request(a.method, a.path, params, body))


def cmd_spec(c: Client, a: argparse.Namespace) -> None:
    """Print operations from the instance's own OpenAPI spec (always matches its version)."""
    js = c.request("GET", "/api/v1/docs/swagger-ui-init.js")
    m = re.search(r'"swaggerDoc":\s*(\{.*?\})\s*,\s*"customOptions"', js, re.S)
    if not m:
        raise N8nError("could not find the spec in /api/v1/docs/swagger-ui-init.js (public API disabled?)")
    doc = json.loads(m.group(1))
    if a.save:
        save(doc, a.save)
        return
    needle = (a.match or "").lower()
    hits = 0
    for path, ops in doc["paths"].items():
        for method, op in ops.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            if needle and needle not in path.lower() and needle not in (op.get("summary") or "").lower():
                continue
            hits += 1
            print(f"{method.upper()} {path}  - {op.get('summary', '')}")
            if a.verbose:
                dump({k: op.get(k) for k in ("description", "parameters", "requestBody") if op.get(k)})
    print(f"{hits} operations (spec {doc['info'].get('version')}, {len(doc['paths'])} paths)", file=sys.stderr)


# ---------------------------------------------------------------- probe

# n8n's REST/MCP cannot fire an Execute Workflow Trigger or run ad-hoc SQL, so the
# documented way to exercise a sub-workflow tool or a Postgres credential is a throwaway
# Webhook -> work node -> Respond harness in the Scratch folder, torn down in a finally.

# Read-only SQL guard, tightened from the repo's pg_probe. This is a best-effort guard
# against fat-finger writes, NOT a security boundary -- the real guarantee is a read-only
# Postgres role behind the credential (point --credential at the RO credentials).
SQL_SPACE = " \t\n\r\f\v"
SQL_DOLLAR_TAG = re.compile(r"\$([^\W\d$][\w]*)?\$")
SQL_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)")


def sql_tokens(sql: str, dialect: str, backslash: bool) -> list[tuple[str, str]]:
    """Split SQL into ("code" | "str" | "ident" | "comment", text) tokens in one
    left-to-right pass, the way a `dialect` ("mysql" or "postgres") server reads it.
    `backslash` says whether a backslash escapes inside a plain '...' (MySQL's default,
    off under NO_BACKSLASH_ESCAPES; Postgres only with standard_conforming_strings off);
    Postgres E'...' always escapes. Raises ValueError for what can't be read safely: an
    unclosed quote or comment, a MySQL /*! or /*M! comment (the server runs its body),
    or a control character (a lone CR ends a comment for Postgres but not for MySQL)."""
    if SQL_CONTROL.search(sql):
        raise ValueError("control character or lone carriage return")
    toks: list[tuple[str, str]] = []
    i, n = 0, len(sql)

    def quoted(start: int, q: str, esc: bool) -> int:
        j = start + 1
        while j < n:
            if esc and sql[j] == "\\":
                j += 2
            elif sql[j] == q and sql.startswith(q, j + 1):
                j += 2  # doubled quote
            elif sql[j] == q:
                return j + 1
            else:
                j += 1
        raise ValueError(f"unclosed {q} quote")

    while i < n:
        c = sql[i]
        if (sql.startswith("--", i) and (dialect == "postgres" or sql[i + 2:i + 3] in ("", *SQL_SPACE))
                or (c == "#" and dialect == "mysql")):
            j = sql.find("\n", i)
            j = n if j < 0 else j
        elif sql.startswith("/*", i):
            if dialect == "mysql":
                if sql.startswith(("/*!", "/*M!"), i):
                    raise ValueError("MySQL executable comment /*! or /*M! (the server runs its body)")
                j = sql.find("*/", i + 2)
                if j < 0:
                    raise ValueError("unclosed /* comment")
                j += 2
            else:  # Postgres block comments nest
                depth, j = 1, i + 2
                while depth:
                    if j >= n:
                        raise ValueError("unclosed /* comment")
                    if sql.startswith("/*", j):
                        depth, j = depth + 1, j + 2
                    elif sql.startswith("*/", j):
                        depth, j = depth - 1, j + 2
                    else:
                        j += 1
        else:
            j = None
        if j is not None:
            toks.append(("comment", sql[i:j]))
            i = j
            continue
        kind = None
        if c == "'":
            kind, j = "str", quoted(i, c, backslash)
        elif c == '"':
            kind, j = ("str", quoted(i, c, backslash)) if dialect == "mysql" else ("ident", quoted(i, c, False))
        elif c == "`" and dialect == "mysql":
            kind, j = "ident", quoted(i, c, False)
        elif c == "$" and dialect == "postgres" and SQL_DOLLAR_TAG.match(sql, i):
            tag = SQL_DOLLAR_TAG.match(sql, i).group(0)
            j = sql.find(tag, i + len(tag))
            if j < 0:
                raise ValueError(f"unclosed {tag} dollar quote")
            kind, j = "str", j + len(tag)
        elif c.isalpha() or c == "_":
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] in "_$"):
                j += 1
            if dialect == "postgres" and sql[i:j] in ("e", "E") and sql.startswith("'", j):
                kind, j = "str", quoted(j, "'", True)
            else:
                kind = "code"
        if kind is None:
            kind, j = "code", i + 1
        toks.append((kind, sql[i:j]))
        i = j
    return toks


# Every way a server might read the text: the guard runs before the credential (and so the
# engine) is known, and a statement must be read-only under each reading to pass.
SQL_READINGS = (("mysql", True), ("mysql", False), ("postgres", False), ("postgres", True))
SQL_READ_ONLY = re.compile(r"^\s*(select|with)\b", re.I)
# SHOW / DESCRIBE / DESC introspect and cannot carry a write. EXPLAIN is handled separately
# because Postgres EXPLAIN ANALYZE actually runs the statement it is given.
SQL_INTROSPECT = re.compile(r"^\s*(show|describe|desc)\b", re.I)
SQL_EXPLAIN = re.compile(r"^\s*explain\s*(analyze\b|verbose\b|format\s*=\s*\w+\b|\([^)]*\)|)\s*", re.I)
SQL_TABLE_REF = re.compile(r'[\w.`"]+')
SQL_WRITES = re.compile(r"\b(insert|update|delete|drop|alter|truncate|grant|revoke|create|"
                        r"vacuum|into|copy|call|do|lock|refresh)\b", re.I)


def sql_code_only(sql: str, dialect: str, backslash: bool) -> str:
    """The statement's CODE as `dialect` reads it: comments become a space, string literals
    '' and quoted identifiers a placeholder, so a site name like 'Grant House' can't read as
    GRANT and a literal can't hide a keyword."""
    try:
        toks = sql_tokens(sql, dialect, backslash)
    except ValueError as exc:
        raise N8nError(f"refusing SQL the guard can't read safely ({exc}):\n{sql[:200]}") from None
    ident = '"x"' if dialect == "postgres" else "`x`"
    return "".join(" " if k == "comment" else "''" if k == "str" else ident if k == "ident" else t
                   for k, t in toks)


def assert_read_only(sql: str) -> None:
    for dialect, backslash in SQL_READINGS:
        _assert_code_read_only(sql_code_only(sql, dialect, backslash), sql)


def _assert_code_read_only(code: str, sql: str) -> None:
    if ";" in code.strip().rstrip(";"):
        raise N8nError(f"refusing multiple statements (a ';' in the code); one read-only query only:\n{sql[:200]}")
    if SQL_INTROSPECT.match(code):
        # SHOW / DESCRIBE / DESC only describe the schema, and the single-statement check
        # above stops anything being chained onto them. They skip the writing-keyword scan
        # because `SHOW CREATE TABLE x` -- the reason to want them -- would trip on CREATE.
        return
    explain = SQL_EXPLAIN.match(code)
    if explain:
        inner = code[explain.end():].strip()
        if SQL_TABLE_REF.fullmatch(inner):
            return  # MySQL's `EXPLAIN tbl`, a DESCRIBE synonym with no statement to run
        if not SQL_READ_ONLY.match(inner):
            raise N8nError("refusing to EXPLAIN anything but a SELECT/WITH: Postgres EXPLAIN "
                           f"ANALYZE runs the statement it explains:\n{sql[:200]}")
        code = inner
    elif not SQL_READ_ONLY.match(code):
        raise N8nError("refusing a statement that does not start with SELECT, WITH, SHOW, "
                       "DESCRIBE/DESC or EXPLAIN (pass --allow-write deliberately for an intended write; "
                       f"use a read-only role for the real guarantee):\n{sql[:200]}")
    if SQL_WRITES.search(code):
        raise N8nError("refusing a statement with a writing keyword (best-effort guard; use a "
                       f"read-only role for the real guarantee, or --allow-write deliberately):\n{sql[:200]}")


def delete_with_retry(c: Client, wid: str, tries: int = 5, raise_on_fail: bool = True) -> bool:
    """n8n unpublishes asynchronously, so a DELETE right after an unpublish can lose the
    race and 409 'still being unpublished'. Retry with backoff before giving up.
    Teardown paths pass raise_on_fail=False so a leaked scratch workflow is reported loudly
    without masking whatever error sent us into the `finally` in the first place."""
    for attempt in range(tries):
        try:
            c.request("DELETE", f"/workflows/{wid}")
            return True
        except N8nError as exc:
            if "HTTP 409" in str(exc) and attempt < tries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            msg = f"could not delete {wid} -- remove by hand: {c.base}/workflow/{wid} ({exc})"
            if raise_on_fail:
                raise N8nError(msg) from None
            print(msg, file=sys.stderr)
            return False
    return False


# Credential type -> the SQL node that speaks it. The engine is never asked for on the
# command line: the credential already knows which database it points at.
SQL_ENGINES = {
    "postgres": {"node": "n8n-nodes-base.postgres", "typeVersion": 2.6},
    "mySql": {"node": "n8n-nodes-base.mySql", "typeVersion": 2.5},
}


def resolve_credential(c: Client, ref: str) -> dict[str, Any]:
    """Resolve --credential: exact id, else case-insensitive exact name of a SQL credential.
    Pages every credential (an earlier single-page lookup missed later pages)."""
    creds = c.paged("/credentials", None, None)
    known = ", ".join(sorted(SQL_ENGINES))
    for cr in creds:
        if cr.get("id") == ref:
            if cr.get("type") not in SQL_ENGINES:
                raise N8nError(f"credential {ref} is type {cr.get('type')!r}; probe sql needs one of: {known}")
            return {"id": cr["id"], "name": cr.get("name"), "type": cr["type"]}
    hits = [cr for cr in creds
            if (cr.get("name") or "").lower() == ref.lower() and cr.get("type") in SQL_ENGINES]
    if len(hits) != 1:
        raise N8nError(f"{ref!r} matched {len(hits)} SQL credentials ({known}) by name; pass the credential id")
    return {"id": hits[0]["id"], "name": hits[0].get("name"), "type": hits[0]["type"]}


def resolve_header_auth(c: Client, ref: str) -> dict[str, Any]:
    """Resolve --auth-credential: exact id, else case-insensitive exact name of an
    httpHeaderAuth credential the caller's project can use."""
    creds = [cr for cr in c.paged("/credentials", None, None) if cr.get("type") == "httpHeaderAuth"]
    hits = [cr for cr in creds if cr.get("id") == ref] or \
           [cr for cr in creds if (cr.get("name") or "").lower() == ref.lower()]
    if len(hits) != 1:
        raise N8nError(f"{ref!r} matched {len(hits)} httpHeaderAuth credentials; create one (or have it "
                       "shared) in your n8n project and pass --auth-credential, or --no-auth deliberately")
    return {"id": hits[0]["id"], "name": hits[0].get("name")}


def probe_harness(name: str, work_node: dict[str, Any], path: str,
                  auth: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build (in memory) a Webhook -> work node -> Respond to Webhook workflow. Node shapes
    are verbatim from the repo's tool_probe.py / pg_probe.py harnesses; header auth is the
    same shape as the iwbot eval trigger's."""
    webhook = {"id": "w", "name": "Webhook", "type": "n8n-nodes-base.webhook", "typeVersion": 2.1,
               "position": [0, 0], "webhookId": path,
               "parameters": {"httpMethod": "POST", "path": path, "responseMode": "responseNode", "options": {}}}
    if auth:
        webhook["parameters"]["authentication"] = "headerAuth"
        webhook["credentials"] = {"httpHeaderAuth": auth}
    return {
        "name": name,
        "nodes": [
            webhook,
            work_node,
            {"id": "r", "name": "Respond", "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1.1,
             "position": [448, 0], "parameters": {"respondWith": "allIncomingItems", "options": {}}},
        ],
        "connections": {"Webhook": {"main": [[{"node": work_node["name"], "type": "main", "index": 0}]]},
                        work_node["name"]: {"main": [[{"node": "Respond", "type": "main", "index": 0}]]}},
        "settings": {"executionOrder": "v1", "callerPolicy": "workflowsFromSameOwner",
                     "saveDataSuccessExecution": "none", "saveDataErrorExecution": "none",
                     "saveManualExecutions": False, "saveExecutionProgress": False},
    }


def run_probe(c: Client, a: argparse.Namespace, name: str, work_node: dict[str, Any],
              payloads: list[Any]) -> list[dict[str, Any]]:
    """Create the harness in the Scratch folder, POST each payload to its webhook, and
    always tear it down. Every lifecycle message goes to stderr so stdout stays pure JSON."""
    folder = a.folder or os.environ.get("N8N_SCRATCH_FOLDER")
    if not folder:
        raise N8nError("no scratch folder: pass --folder ID or set N8N_SCRATCH_FOLDER "
                       "(the id is in references/infowest-instance.md)")
    # A leaked harness is an open endpoint running SQL through a live credential, so the
    # webhook is header-authenticated unless the caller opts out. Resolved before anything
    # is created, so a missing token or credential leaves nothing behind.
    headers = {"Content-Type": "application/json"}
    auth = None
    if a.no_auth:
        print("warning: --no-auth: the probe webhook is an open endpoint while it is live", file=sys.stderr)
    else:
        token = os.environ.get("IWBOT_EVAL_TOKEN")
        if not token:
            raise N8nError("IWBOT_EVAL_TOKEN is not set: the probe webhook is header-authenticated "
                           "(set it in the shared env file, or pass --no-auth deliberately)")
        auth = resolve_header_auth(c, a.auth_credential)
        headers[a.auth_header] = token
    path = secrets.token_hex(16)
    wf = probe_harness(f"{name}-{secrets.token_hex(4)}", work_node, path, auth)
    body = {k: wf[k] for k in ("name", "nodes", "connections", "settings")}
    body["parentFolderId"] = folder
    created = c.request("POST", "/workflows", body=body)
    wid = created["id"]
    print(f"probe workflow {wid} ({wf['name']}) created in folder {folder}", file=sys.stderr)
    out: list[dict[str, Any]] = []
    try:
        _publish(c, wid, True, quiet=True)
        time.sleep(2)  # activation takes ~2 s before the webhook answers
        url = f"{c.base}/webhook/{path}"
        for payload in payloads:
            req = urllib.request.Request(url, method="POST", data=json.dumps(payload).encode(),
                                         headers=headers)
            t0 = time.time()
            try:
                with urllib.request.urlopen(req, timeout=c.timeout) as resp:
                    raw = resp.read()
            except urllib.error.HTTPError as exc:
                raw = exc.read()
            try:
                d = json.loads(raw) if raw.strip() else None
            except json.JSONDecodeError:
                # Not JSON: usually the reverse proxy answering instead of n8n (a crowdsec
                # block page). Keep it as text rather than dying mid-probe with the workflow
                # still published -- the finally block still tears down either way.
                d = {"non_json_response": raw.decode(errors="replace")[:2000]}
            out.append({"payload": payload, "seconds": round(time.time() - t0, 2), "out": d})
            time.sleep(1)  # crowdsec pacing between calls
        return out
    finally:
        try:
            _publish(c, wid, False, quiet=True)
        except N8nError as exc:
            print(f"warning: unpublish failed for {wid}: {exc}", file=sys.stderr)
        if delete_with_retry(c, wid, raise_on_fail=False):
            print(f"torn down probe {wid}", file=sys.stderr)


def _emit_probe(results: list[dict[str, Any]], a: argparse.Namespace) -> None:
    """Pure-JSON stdout: --json shows payload+seconds+out, default shows the response bodies."""
    if a.json:
        dump(results)
        return
    bodies = [r.get("out") for r in results]
    dump(bodies[0] if len(bodies) == 1 else bodies)


def cmd_probe_call(c: Client, a: argparse.Namespace) -> None:
    payloads = [load_json_arg(p) for p in a.payload]
    target = c.get(f"/workflows/{a.target}", {"excludePinnedData": "true"})
    if not target.get("active"):
        raise N8nError(f"target {a.target} is not active/published; a call would run the draft or fail")
    if a.fields:
        fields = [f.strip() for f in a.fields.split(",") if f.strip()]
    else:
        fields = []
        for n in target.get("nodes") or []:
            if n.get("type", "").endswith("executeWorkflowTrigger"):
                vals = ((n.get("parameters") or {}).get("workflowInputs") or {}).get("values") or []
                fields = [v["name"] for v in vals if v.get("name")]
        if not fields and payloads and isinstance(payloads[0], dict):
            fields = list(payloads[0].keys())
    # Always defineBelow; never passthrough, which would forward the whole webhook envelope
    # (headers, query, body). The value is looked up by comparing entry keys, not read as a
    # property: the expression sandbox rejects `.caller` / `["caller"]` (any reserved object
    # key), so a sub-workflow with an input named `caller` made Exec fail and echo its input.
    # Comparing keys also keeps a hyphenated / dotted key working. Numbers and booleans are
    # stringified: every input is mapped as a string, and a raw number (a JSON lat/lon) made Exec
    # fail just as silently -- the probe echoed its webhook envelope in ~0.1 s.
    wi = {"mappingMode": "defineBelow",
          "value": {f: (f"={{{{ (v => typeof v === 'number' || typeof v === 'boolean' ? String(v) : v ?? '')"
                        f"(Object.entries($('Webhook').first().json.body || {{}})"
                        f".find(e => e[0] === {json.dumps(f)})?.[1]) }}}}") for f in fields},
          "matchingColumns": [],
          "schema": [{"id": f, "displayName": f, "required": False, "defaultMatch": False,
                      "display": True, "canBeUsedToMatch": True, "type": "string", "removed": False}
                     for f in fields],
          "attemptToConvertTypes": False, "convertFieldsToString": True}
    work = {"id": "e", "name": "Exec", "type": "n8n-nodes-base.executeWorkflow", "typeVersion": 1.2,
            "position": [224, 0], "alwaysOutputData": True, "onError": "continueRegularOutput",
            "parameters": {"source": "database",
                           "workflowId": {"__rl": True, "value": a.target, "mode": "id"},
                           "workflowInputs": wi, "mode": "once",
                           "options": {"waitForSubWorkflow": True}}}
    print(f"fields: {', '.join(fields) or '(none)'}", file=sys.stderr)
    _emit_probe(run_probe(c, a, "TEMP-probe", work, payloads), a)


def cmd_probe_sql(c: Client, a: argparse.Namespace) -> None:
    for s in a.sql:
        # n8n drops the statement into the node's query with JavaScript replacement-pattern rules,
        # so the database runs something other than what was typed (and what the guard checked):
        # $$ becomes $, a $ before ' or ` vanishes, $& becomes the placeholder text.
        hit = re.search(r"\$[$&'`]", s)
        if hit:
            raise N8nError(f"n8n rewrites {hit.group(0)} inside a probe statement before the database sees "
                           "it. Use a tagged dollar quote ($q$...$q$) for $$...$$ on Postgres (a body starting with a "
                           "quote needs a space or chr(39) after the tag), and CHAR(36) / chr(36) for "
                           "any other literal dollar sign, e.g. a regex anchor: '^foo' || chr(36):\n"
                           f"{s[:200]}")
    if not a.allow_write:
        for s in a.sql:
            assert_read_only(s)
    cred = resolve_credential(c, a.credential)
    engine = SQL_ENGINES[cred["type"]]
    if cred["type"] == "mySql":
        # The mySql node goes green and returns ZERO rows when its query carries a -- or #
        # comment, so a commented query reads as an empty result set rather than an error.
        for stmt in a.sql:
            try:
                toks = sql_tokens(stmt, "mysql", True)
            except ValueError:  # only reachable with --allow-write; let the database answer
                continue
            code = "".join(t for k, t in toks if k == "code")
            if "--" in code or any(k == "comment" and t[:1] in "-#" for k, t in toks):
                raise N8nError("the mySql node silently returns zero rows for a query containing a "
                               f"-- or # comment; strip the comment:\n{stmt[:200]}")
    print(f"credential: {cred.get('name')} ({cred['id']}, {cred['type']})", file=sys.stderr)
    work = {"id": "db", "name": "SQL", "type": engine["node"], "typeVersion": engine["typeVersion"],
            "position": [224, 0], "alwaysOutputData": True, "onError": "continueRegularOutput",
            "parameters": {"operation": "executeQuery", "query": "{{ $json.body.sql }}", "options": {}},
            "credentials": {cred["type"]: {"id": cred["id"], "name": cred.get("name")}}}
    payloads = [{"sql": s} for s in a.sql]
    _emit_probe(run_probe(c, a, "TEMP-probe", work, payloads), a)


# ---------------------------------------------------------------- migrate

SUBWORKFLOW_NODE_TYPES = ("n8n-nodes-base.executeWorkflow", "@n8n/n8n-nodes-langchain.toolWorkflow")


def _sub_workflow_ids(w: dict[str, Any]) -> tuple[set[str], list[str]]:
    """IDs of workflows this one calls (Execute Workflow / Call n8n Workflow Tool nodes).
    workflowId is a bare string or a resource-locator {__rl, mode, value}; an expression
    can't be resolved statically and is reported instead."""
    ids: set[str] = set()
    unresolved: list[str] = []
    for n in w.get("nodes") or []:
        if not n.get("type", "").startswith(SUBWORKFLOW_NODE_TYPES):
            continue
        ref = (n.get("parameters") or {}).get("workflowId")
        val = ref.get("value") if isinstance(ref, dict) else ref
        if isinstance(val, str) and val and not val.startswith("="):
            ids.add(val)
        elif val:
            unresolved.append(f"{w.get('name')} / {n.get('name')}: {str(val)[:60]}")
    return ids, unresolved


def _credential_refs(w: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for n in w.get("nodes") or []:
        for ctype, cref in (n.get("credentials") or {}).items():
            if isinstance(cref, dict) and cref.get("id"):
                out[cref["id"]] = {"id": cref["id"], "name": cref.get("name"), "type": ctype}
    return out


def _placeholder_data(schema: dict[str, Any]) -> dict[str, Any]:
    """Data that gets a stub past n8n's credential validation: every string field
    the owner is expected to fill gets an obvious placeholder (URL-shaped where the
    name says url, since those are validated as URLs); notices, JSON blobs, enums,
    booleans and numbers are left to their server defaults unless required."""
    data: dict[str, Any] = {}
    props = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    for key, prop in props.items():
        typ = prop.get("type")
        if typ in ("notice", "hidden"):
            continue
        if typ == "string" and "enum" not in prop:
            data[key] = "https://change.me/" if "url" in key.lower() else "CHANGE_ME"
        elif key in required:
            data[key] = (prop["enum"][0] if "enum" in prop else
                         0 if typ in ("number", "integer") else
                         False if typ == "boolean" else {} if typ in ("object", "json") else "CHANGE_ME")
    return data


def _has_draft(w: dict[str, Any]) -> bool:
    """Published, with an unpublished editor version on top (a PUT would publish it)."""
    return bool(w.get("active")) and w.get("versionId") != w.get("activeVersionId")


def cmd_migrate(c: Client, a: argparse.Namespace) -> None:
    dest = resolve_project(c, a.to)
    dest_id = dest["id"]
    print(f"destination project: {dest.get('name') or ''} ({dest_id})", file=sys.stderr)

    # every workflow row, for the credential-usage map and to find the whole closure
    all_wf = {w["id"]: w for w in c.paged("/workflows", {"excludePinnedData": "true"})}
    roots = list(a.ids)
    if a.all_from:
        src = resolve_project(c, a.all_from)
        roots += [wid for wid, w in all_wf.items()
                  if (_project_of(w) or {}).get("id") == src["id"] and not w.get("isArchived")]
        print(f"source project {src.get('name') or ''} ({src['id']}): {len(roots) - len(a.ids)} workflows", file=sys.stderr)
    if not roots:
        raise N8nError("nothing to migrate: give workflow ids or --all-from")

    # closure over sub-workflows
    batch: dict[str, str] = {}  # id -> why
    unresolved: list[str] = []
    queue = [(wid, "requested") for wid in roots]
    while queue:
        wid, why = queue.pop(0)
        if wid in batch:
            continue
        w = all_wf.get(wid)
        if w is None:
            print(f"warning: workflow {wid} ({why}) not found or not visible; skipped", file=sys.stderr)
            continue
        batch[wid] = why
        if not a.no_subworkflows:
            subs, unres = _sub_workflow_ids(w)
            unresolved += unres
            queue += [(sid, f"called by {w.get('name')}") for sid in subs]

    # A published workflow holding an unpublished editor draft (versionId != activeVersionId)
    # would go live through the re-point PUT. Read each one fresh and drop drafts from the
    # batch before planning credentials around it; keep the versionId the plan was made on.
    planned_version: dict[str, Any] = {}
    skipped_drafts: list[dict[str, Any]] = []
    for wid in list(batch):
        live = c.get(f"/workflows/{wid}", {"excludePinnedData": "true"})
        if _has_draft(live):
            skipped_drafts.append({"id": wid, "name": live.get("name"), "versionId": live.get("versionId"),
                                   "activeVersionId": live.get("activeVersionId"), "why": batch.pop(wid)})
        else:
            planned_version[wid] = live.get("versionId")

    # credentials: who uses what, across the whole instance
    usage: dict[str, set[str]] = {}
    for wid, w in all_wf.items():
        for cid in _credential_refs(w):
            usage.setdefault(cid, set()).add(wid)
    cred_meta = {cr["id"]: cr for cr in c.paged("/credentials")}
    needed: dict[str, dict[str, Any]] = {}
    for wid in batch:
        for cid, ref in _credential_refs(all_wf[wid]).items():
            needed.setdefault(cid, ref)

    plan_wf = []
    for wid, why in batch.items():
        w = all_wf[wid]
        owner = (_project_of(w) or {}).get("id")
        plan_wf.append({"id": wid, "name": w.get("name"), "active": w.get("active"),
                        "action": "re-point" if owner == dest_id else "transfer",
                        "credentials": len(_credential_refs(w)), "why": why})
    in_dest = {(cr.get("name"), cr.get("type")): cr for cr in cred_meta.values()
               if (_project_of(cr) or {}).get("id") == dest_id}
    remap: dict[str, dict[str, Any]] = {}
    plan_cred = []
    for cid, ref in needed.items():
        meta = cred_meta.get(cid) or {}
        owner = (_project_of(meta) or {}).get("id") if meta else None
        outside = sorted(usage.get(cid, set()) - set(batch))
        existing = in_dest.get((meta.get("name") or ref.get("name"), meta.get("type") or ref.get("type")))
        if owner == dest_id:
            action = "already there"
        elif existing:  # a stub from an earlier run, or a real one the destination already has
            action = f"reuse {existing['id']}"
            remap[cid] = {"id": existing["id"], "name": existing.get("name")}
        elif not meta:
            action = "stub (source not visible)"
        elif a.move_credentials and not outside:
            action = "move"
        else:
            action = "stub"
        plan_cred.append({"id": cid, "name": meta.get("name") or ref.get("name"), "type": meta.get("type") or ref.get("type"),
                          "action": action, "also used by": len(outside), "used in batch": len(usage.get(cid, set()) & set(batch))})

    for pw in plan_wf:
        if pw["action"] == "re-point":
            refs = _credential_refs(all_wf[pw["id"]])
            pending = [cid for cid in refs if (_project_of(cred_meta.get(cid) or {}) or {}).get("id") not in (dest_id, None)]
            pw["action"] = "re-point" if pending else "already there"
    print("\nWorkflows:")
    emit(plan_wf, argparse.Namespace(json=False, csv=False, all_columns=False), ["id", "name", "active", "action", "credentials", "why"])
    print("\nCredentials:")
    emit(plan_cred, argparse.Namespace(json=False, csv=False, all_columns=False), ["id", "name", "type", "action", "used in batch", "also used by"])
    if skipped_drafts:
        print("\nSkipped, unpublished draft (publish or discard it in the editor, then re-run):")
        emit(skipped_drafts, argparse.Namespace(json=False, csv=False, all_columns=False),
             ["id", "name", "versionId", "activeVersionId", "why"])
    for u in unresolved:
        print(f"warning: sub-workflow reference is an expression, add it by id if it should move: {u}", file=sys.stderr)
    if not a.yes:
        print("\ndry run - add --yes to execute (stubs are created first, then credentials moved, "
              "then each workflow transferred and re-pointed at the new credentials)", file=sys.stderr)
        return

    pace = 0.2
    for pc in plan_cred:
        if pc["action"].startswith("stub"):
            schema = c.get(f"/credentials/schema/{pc['type']}")
            body = {"name": pc["name"], "type": pc["type"], "data": _placeholder_data(schema), "projectId": dest_id}
            created = c.request("POST", "/credentials", body=body)
            remap[pc["id"]] = {"id": created["id"], "name": created.get("name", pc["name"])}
            print(f"stub credential {created['id']}  {pc['name']} ({pc['type']})  <- {pc['id']}")
            time.sleep(pace)
        elif pc["action"] == "move":
            c.request("PUT", f"/credentials/{pc['id']}/transfer", body={"destinationProjectId": dest_id})
            print(f"moved credential {pc['id']}  {pc['name']}")
            time.sleep(pace)
    for pw in plan_wf:
        if pw["action"] not in ("transfer", "re-point"):
            continue
        wid = pw["id"]
        status = "re-pointed"
        if pw["action"] == "transfer":
            c.request("PUT", f"/workflows/{wid}/transfer", body={"destinationProjectId": dest_id})
            time.sleep(pace)
            status = "transferred"
        w = c.get(f"/workflows/{wid}", {"excludePinnedData": "true"})
        changed = 0
        for n in w.get("nodes") or []:
            for ctype, cref in (n.get("credentials") or {}).items():
                if isinstance(cref, dict) and cref.get("id") in remap:
                    n["credentials"][ctype] = dict(remap[cref["id"]])
                    changed += 1
        if changed and (_has_draft(w) or w.get("versionId") != planned_version.get(wid)):
            # Edited since the plan: the PUT would publish (or overwrite) a version nobody reviewed.
            status += (f", NOT re-pointed (versionId {planned_version.get(wid)} -> {w.get('versionId')}"
                       f"{', unpublished draft' if _has_draft(w) else ''}; re-run migrate once it is settled)")
        elif changed:
            try:
                c.request("PUT", f"/workflows/{wid}", body=clean_workflow(w, keep_settings=w.get("settings")))
                status += f", {changed} credential refs re-pointed"
            except N8nError as exc:
                status += f", RE-POINT FAILED ({exc}) - fix in the editor"
        print(f"{status}: {wid}  {w.get('name')}")
        time.sleep(pace)
    if remap:
        print("\nstub credentials to fill in (n8n > Credentials, as the destination user):", file=sys.stderr)
        for old, new in remap.items():
            print(f"  {new['id']}  {new['name']}", file=sys.stderr)


# ---------------------------------------------------------------- packages

# Known values per field, from the live spec (beta, 2026-11). An unknown value only warns,
# so an option a newer n8n adds still goes through.
EXPORT_POLICIES: dict[str, tuple[str, ...]] = {
    "versionPolicy": ("published-strict", "prefer-published", "ignore-unpublished", "latest"),
    "credentialExportPolicy": ("expression-values-only", "no-values"),
    "dependencyPolicy": ("fail", "reference-only", "include-in-package"),
}
IMPORT_POLICIES: dict[str, tuple[str, ...]] = {
    "conflictPolicy": ("new-version", "fail", "skip"),
    "publishingPolicy": ("preserve-published-state", "match-source", "publish-all", "unpublish-all"),
    "idPolicy": ("source",),
    "missingNodeTypeMode": ("fail", "import-anyway"),
    "projectConflictPolicy": ("merge", "fail", "overwrite"),
    "folderConflictPolicy": ("merge", "fail", "overwrite"),
    "overwriteDeletionPolicy": ("archive", "hard-delete"),
    "credentialMatchingMode": ("id-only", "name-and-type", "type-only"),
    "credentialMissingMode": ("must-preexist", "create-stub", "create-with-values"),
    "credentialConflictPolicy": ("keep-existing", "overwrite", "fail"),
    "dataTableMatchingMode": ("by-id",),
    "dataTableMissingMode": ("create", "must-preexist", "do-nothing"),
    "dataTableSchemaConflictPolicy": ("keep-existing", "fail", "overwrite", "overwrite-non-destructive"),
    "variableMissingMode": ("do-nothing", "must-preexist", "create-stub", "create-with-value"),
    "variableConflictPolicy": ("keep-existing", "overwrite", "fail"),
    "variableParentPolicy": ("project", "global"),
    "tagMissingMode": ("create", "do-nothing"),
    "tagConflictPolicy": ("skip", "fail", "rename"),
}
SELECTION_POLICIES = ("conflictPolicy", "idPolicy", "overwriteDeletionPolicy")
# Server defaults that write new objects on the target when the field is left unset.
CREATING_DEFAULTS = {
    "credentialMissingMode": ("create-stub", "creates empty credential stubs for unresolved credentials"),
    "variableMissingMode": ("create-with-value", "creates missing variables with the package value, or as "
                            "empty stubs when the package carries none (n8n.py export's default)"),
    "tagMissingMode": ("create", "creates missing tags globally"),
    "dataTableMissingMode": ("create", "creates missing data tables (schema only, no rows)"),
}
CONFLICT_EFFECT = {
    "new-version": "a matched workflow gets a new version (and follows the package archive state)",
    "skip": "a matched workflow is left unchanged",
    "fail": "any matched workflow blocks the whole import (409)",
}


def _kebab(name: str) -> str:
    return re.sub(r"[A-Z]", lambda m: "-" + m.group().lower(), name)


def _true_false(v: str) -> bool:
    if v.lower() not in ("true", "false"):
        raise argparse.ArgumentTypeError("expected true or false")
    return v.lower() == "true"


def _check_known(field: str, value: str, known: tuple[str, ...]) -> None:
    if value not in known:
        print(f"warning: --{_kebab(field)} {value!r} is not one of {', '.join(known)} "
              "(beta API; sending it anyway)", file=sys.stderr)


def _policy_fields(a: argparse.Namespace, names: Iterable[str]) -> dict[str, str]:
    """The policy flags the user set, as camelCase form fields; unset ones take the server default."""
    out = {}
    for field in names:
        value = getattr(a, field)
        if value is not None:
            _check_known(field, value, IMPORT_POLICIES[field])
            out[field] = value
    return out


def _extra_fields(fields: dict[str, str], extra: list[str] | None) -> None:
    for kv in extra or []:
        k, eq, v = kv.partition("=")
        if not eq or not k:
            raise N8nError(f"--field expects K=V, got {kv!r}")
        if re.search(r'[\r\n"]', k):
            raise N8nError(f"--field name {k!r} can't contain quotes or line breaks")
        fields[k] = v


def _multipart(fields: dict[str, str], file_field: str, filename: str,
               file_bytes: bytes) -> tuple[bytes, str]:
    """multipart/form-data body and its Content-Type. The file goes first, as the official CLI sends it."""
    boundary = "n8npy-" + secrets.token_hex(16)
    safe_name = re.sub(r'[\r\n"]', "_", filename)
    out = [f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{safe_name}"\r\n'
           "Content-Type: application/octet-stream\r\n\r\n".encode(), file_bytes, b"\r\n"]
    for k, v in fields.items():
        out += [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n'.encode(),
                v.encode(), b"\r\n"]
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def _read_package(path: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """manifest.json and every workflow.json of a .n8np (gzipped tar), read in memory, never extracted."""
    manifest: Any = None
    workflows: list[dict[str, Any]] = []
    try:
        with tarfile.open(path, "r:gz") as tar:
            for m in tar:
                if not m.isfile():
                    continue
                name = m.name[2:] if m.name.startswith("./") else m.name
                if name == "manifest.json":
                    manifest = json.load(tar.extractfile(m))
                elif name.rsplit("/", 1)[-1] == "workflow.json":
                    w = json.load(tar.extractfile(m))
                    workflows.append({"id": w.get("id"), "name": w.get("name"),
                                      "archived": w.get("isArchived"), "path": name})
    except (OSError, EOFError, ValueError, tarfile.TarError, AttributeError) as exc:
        raise N8nError(f"cannot read package {path}: {exc}") from None
    if not isinstance(manifest, dict):
        raise N8nError(f"{path} has no manifest.json object; not an n8n package")
    return manifest, workflows


def _package_item(it: Any) -> str:
    if isinstance(it, dict):
        bits = [str(it[k]) for k in ("type", "id", "sourceId", "name") if it.get(k) not in (None, "")]
        return "  ".join(bits) if bits else _cell(it)
    return _cell(it)


def _print_package(path: str, manifest: dict[str, Any], workflows: list[dict[str, Any]]) -> None:
    # Manifest shape is undocumented beyond these three keys, so anything else prints generically.
    print(f"package {path}: source n8n {manifest.get('sourceN8nVersion', '?')}")
    counts = manifest.get("counts")
    if isinstance(counts, dict):
        print("counts: " + ", ".join(f"{k} {_cell(v)}" for k, v in counts.items()))
    elif counts is not None:
        print(f"counts: {_cell(counts)}")
    req = manifest.get("requirements")
    if isinstance(req, dict):
        print("requirements (must resolve on the target):")
        for k, v in req.items():
            if isinstance(v, list):
                print(f"  {k}: {len(v)}")
                for it in v:
                    print(f"    {_package_item(it)}")
            elif isinstance(v, dict):
                print(f"  {k}: {len(v)}")
                for ik, it in v.items():
                    print(f"    {ik}: {_package_item(it)}")
            else:
                print(f"  {k}: {_cell(v)}")
    elif req is not None:
        print(f"requirements: {_cell(req)}")
    other = [k for k in manifest if k not in ("sourceN8nVersion", "counts", "requirements")]
    if other:
        print(f"other manifest keys (--json shows them): {', '.join(other)}")
    print("workflows:")
    emit(workflows, argparse.Namespace(json=False, csv=False, all_columns=False),
         ["id", "name", "archived", "path"])
    # Where a real package keeps the id is unverified; say so rather than skip a workflow silently.
    for w in workflows:
        if not w.get("id"):
            print(f"warning: {w['path']} has no id; its existence on a target can't be checked", file=sys.stderr)


def _print_fields(path: str, file: str, fields: dict[str, str]) -> None:
    print(f"\nform fields for POST {path}:")
    print(f"  package=@{os.path.basename(file)} ({os.path.getsize(file)} bytes)")
    for k, v in fields.items():
        print(f"  {k}={v}")


def _lookup_workflows(c: Client, ids: list[str]) -> list[dict[str, Any]]:
    """GET each workflow id on the target. A 404 means this key can't see it: new, or owned elsewhere."""
    rows = []
    for wid in ids:
        try:
            raw, _ = c.send("GET", f"/workflows/{urllib.parse.quote(str(wid), safe='')}",
                            {"excludePinnedData": "true"}, full_error=True)
        except N8nPackageError as exc:
            if exc.code in (401, 403):
                raise  # a bad or under-scoped key makes the whole preview meaningless
            rows.append({"id": wid, "on target": "not visible (new, or owned elsewhere)" if exc.code == 404
                         else f"unknown (HTTP {exc.code})"})
            continue
        try:
            w = json.loads(raw)
        except json.JSONDecodeError:
            rows.append({"id": wid, "on target": "unknown (non-JSON reply)"})
            continue
        proj = _project_of(w) or {}
        rows.append({"id": wid, "on target": "exists", "name": w.get("name"),
                     "project": proj.get("name") or proj.get("id"),
                     "active": w.get("active"), "archived": w.get("isArchived")})
    return rows


def _existing_workflows(c: Client, ids: list[str], policy: str) -> list[dict[str, Any]]:
    """Which package workflow ids already exist on the target, and what the conflict policy does to them."""
    rows = _lookup_workflows(c, ids)
    print("\nworkflow ids already on the target:")
    emit(rows, argparse.Namespace(json=False, csv=False, all_columns=False),
         ["id", "on target", "name", "project", "active", "archived"])
    if any(r["on target"] == "exists" for r in rows):
        # A GET by id can't tell whether n8n will match it: matching is by source id in the target project.
        print(f"conflict policy {policy}: {CONFLICT_EFFECT.get(policy, 'not a known policy')}; "
              "an id held by a workflow in another project blocks the import (id policy source)")
    return rows


def _package_send(c: Client, a: argparse.Namespace, path: str, fields: dict[str, str]) -> None:
    try:
        with open(a.file, "rb") as fh:
            pkg = fh.read()
    except OSError as exc:
        raise N8nError(f"cannot read {a.file}: {exc}") from None
    data, ctype = _multipart(fields, "package", os.path.basename(a.file), pkg)
    raw, _ = c.send("POST", path, None, data, ctype, full_error=True)
    try:
        res = json.loads(raw)
    except json.JSONDecodeError:
        res = raw.decode(errors="replace")
    if a.json or not isinstance(res, dict):
        dump(res)
        return
    # Shape: importResultDto in the live spec (agents[] / workflows[] with status and publishing).
    rows, failed = [], []
    for kind, key, src in (("agent", "agents", "sourceAgentId"), ("workflow", "workflows", "sourceWorkflowId")):
        for e in res.get(key) or []:
            pub = e.get("publishing") or {}
            rows.append({"kind": kind, "id": e.get("localId"), "source id": e.get(src), "name": e.get("name"),
                         "status": e.get("status"), "publishing": pub.get("state"),
                         "reason": pub.get("blockedReason") or pub.get("skippedPublishReason") or pub.get("error")})
            if pub.get("state") == "failed":
                failed.append(f"warning: {kind} {e.get('localId')} {e.get('name')}: publishing failed, "
                              f"definition imported anyway (HTTP 200): {pub.get('error', '')}")
    emit(rows, a, ["kind", "id", "source id", "name", "status", "publishing", "reason"])
    for w in res.get("removedWorkflows") or []:
        print(f"removed workflow {w.get('workflowId')}  {w.get('name')} ({w.get('deletion')})", file=sys.stderr)
    for section in ("projects", "folders"):
        tally = collections.Counter(x.get("status") for x in res.get(section) or [])
        if tally:
            print(f"{section}: " + ", ".join(f"{n} {s}" for s, n in tally.items()), file=sys.stderr)
    if res.get("removedFolders"):
        print(f"removed folders: {len(res['removedFolders'])}", file=sys.stderr)
    for section in ("credentials", "variables", "tags", "dataTables"):
        d = res.get(section)
        if isinstance(d, dict):
            bits = [f"{k} {', '.join(map(str, v)) if isinstance(v, list) else v}" for k, v in d.items() if v]
            if bits:
                print(f"{section}: " + "; ".join(bits), file=sys.stderr)
    for line in failed:
        print(line, file=sys.stderr)


def _text_preview_only(a: argparse.Namespace) -> None:
    if getattr(a, "json", False) or getattr(a, "csv", False):
        raise N8nError("--json/--csv format the import result; the preview is text only (add --yes to import)")


def cmd_package_export(c: Client, a: argparse.Namespace) -> None:
    sel = {"workflowIds": a.workflow, "folderIds": a.folder, "agentIds": a.agent, "projectIds": a.project}
    body: dict[str, Any] = {k: v for k, v in sel.items() if v}
    if not body:
        raise N8nError("nothing selected: give -w/--workflow, --folder, --agent or --project")
    if "projectIds" in body and len(body) > 1:
        raise N8nError("--project exports whole projects and can't be combined with --workflow/--folder/--agent")
    if os.path.isdir(a.output):
        raise N8nError(f"{a.output} is a directory; give a file path")
    if os.path.exists(a.output) and not a.force:
        raise N8nError(f"{a.output} exists; pass --force to overwrite it")
    parent = os.path.dirname(os.path.abspath(a.output))
    if not os.path.isdir(parent):
        raise N8nError(f"directory {parent} does not exist")
    # Every policy is sent: these defaults are safer than the server's (latest, expression
    # values, fail on dependencies, variable values included).
    for field, known in EXPORT_POLICIES.items():
        _check_known(field, getattr(a, field), known)
        body[field] = getattr(a, field)
    for field in ("includeVariableValues", "includeTags", "includeArchived"):
        body[field] = getattr(a, field)
    raw, headers = c.send("POST", "/n8n-packages/export", None, json.dumps(body).encode(),
                          "application/json", full_error=True)
    try:
        with open(a.output, "wb") as fh:
            fh.write(raw)
    except OSError as exc:
        raise N8nError(f"exported, but cannot write {a.output}: {exc}") from None
    print("policies: " + ", ".join(f"{k}={v if isinstance(v, str) else json.dumps(v)}"
                                   for k, v in body.items() if not k.endswith("Ids")), file=sys.stderr)
    counts = headers.get("X-N8n-Export-Counts")
    try:
        parsed = json.loads(counts) if counts else None
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, dict):
        print("exported: " + ", ".join(f"{k} {v}" for k, v in parsed.items()), file=sys.stderr)
    else:
        print(f"exported: {counts or '(no X-N8n-Export-Counts header)'}", file=sys.stderr)
    print(f"wrote {a.output} ({len(raw)} bytes)", file=sys.stderr)
    if body["versionPolicy"] == "prefer-published":
        print("note: a workflow with a published version is exported as that version; its unpublished "
              "draft edits are not in the package", file=sys.stderr)
    if body["dependencyPolicy"] == "reference-only":
        print("note: sub-workflows outside the selection are referenced, not bundled; use "
              "--dependency-policy include-in-package for a self-contained restore", file=sys.stderr)


def cmd_package_inspect(c: Client, a: argparse.Namespace) -> None:
    manifest, workflows = _read_package(a.file)
    if a.json:
        dump(manifest)
        return
    _print_package(a.file, manifest, workflows)


def cmd_package_import(c: Client, a: argparse.Namespace) -> None:
    path = "/n8n-packages/import"
    fields = {k: v for k, v in (("projectId", a.project), ("folderId", a.folder)) if v}
    fields.update(_policy_fields(a, IMPORT_POLICIES))
    if a.bindings is not None:
        fields["bindings"] = json.dumps(load_json_arg(a.bindings), separators=(",", ":"))
    _extra_fields(fields, a.field)
    if a.yes:
        _package_send(c, a, path, fields)
        return
    _text_preview_only(a)
    manifest, workflows = _read_package(a.file)
    _print_package(a.file, manifest, workflows)
    _print_fields(path, a.file, fields)
    unset = [k for k in CREATING_DEFAULTS if k not in fields]
    if unset:
        print("\nunset, so the server default applies and writes to the target:")
        for k in unset:
            value, effect = CREATING_DEFAULTS[k]
            print(f"  --{_kebab(k)} {value}: {effect}")
    _existing_workflows(c, [w["id"] for w in workflows if w.get("id")], fields.get("conflictPolicy", a.conflictPolicy))
    print("\npreview only - nothing imported; re-run with --yes to import", file=sys.stderr)


def cmd_package_import_selection(c: Client, a: argparse.Namespace) -> None:
    path = "/n8n-packages/import-selection"
    # selectedWorkflowIds is required even when empty (a delete-only request).
    fields = {"selectedProjectId": a.selected_project,
              "selectedWorkflowIds": json.dumps(a.workflow or [], separators=(",", ":"))}
    if a.delete_workflow:
        fields["deletedWorkflowIds"] = json.dumps(a.delete_workflow, separators=(",", ":"))
    fields.update(_policy_fields(a, SELECTION_POLICIES))
    _extra_fields(fields, a.field)
    if a.yes:
        _package_send(c, a, path, fields)
        return
    _text_preview_only(a)
    manifest, workflows = _read_package(a.file)
    _print_package(a.file, manifest, workflows)
    _print_fields(path, a.file, fields)
    print("publication is fixed to match-source on this endpoint")
    _existing_workflows(c, a.workflow or [], fields.get("conflictPolicy", a.conflictPolicy))
    if a.delete_workflow:
        deletion = fields.get("overwriteDeletionPolicy", "archive")
        print(f"\nworkflows --delete-workflow removes from the target ({deletion}):")
        emit(_lookup_workflows(c, a.delete_workflow), argparse.Namespace(json=False, csv=False, all_columns=False),
             ["id", "on target", "name", "project", "active", "archived"])
        if deletion == "hard-delete":
            print("warning: hard-delete removes these workflows and their execution history permanently",
                  file=sys.stderr)
        else:
            print(f"{deletion}: each is archived, so it stays recoverable")
    print("\npreview only - nothing imported; re-run with --yes to import", file=sys.stderr)


# ---------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    def shared(**default: Any) -> argparse.ArgumentParser:
        c = argparse.ArgumentParser(add_help=False)
        c.add_argument("--json", action="store_true", help="raw JSON output", **default)
        c.add_argument("--csv", action="store_true", help="CSV output", **default)
        c.add_argument("--all-columns", action="store_true", help="every field, not the curated set", **default)
        c.add_argument("--base-url", help=f"override {ENV_URL}", **(default or {"default": None}))
        c.add_argument("--timeout", type=int, help="HTTP timeout seconds (default 60)", **(default or {"default": 60}))
        return c

    # A subparser copies its own defaults over what the top-level parser already parsed, so
    # `n8n.py --json executions` printed a table. Subcommands get the same flags with no default.
    top = shared()
    common = shared(default=argparse.SUPPRESS)
    # No abbreviations: the top level has no --all, so `--all executions` would become --all-columns.
    p = argparse.ArgumentParser(description=__doc__, parents=[top], allow_abbrev=False,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    _add = sub.add_parser

    def add_parser(name, parents=(), **kw):
        return _add(name, parents=[common, *parents], conflict_handler="resolve", **kw)
    sub.add_parser = add_parser

    def paging(s, default=50):
        s.add_argument("--limit", type=int, default=default, help=f"max rows (default {default})")
        s.add_argument("--all", action="store_true", help="follow nextCursor to the end")

    # Shared flags for the gated PUT (update, set-field): preview, override, snapshot, count guard.
    gated = argparse.ArgumentParser(add_help=False)
    gated.add_argument("--dry-run", action="store_true", help="preview the change; write nothing (never needs --yes)")
    gated.add_argument("--force", action="store_true", help="override the draft-drift guard")
    gated.add_argument("--snapshot", metavar="FILE", help="pre-PUT snapshot path (default: next to the input file)")
    gated.add_argument("--expect-nodes", type=int, help="assert the candidate has exactly N nodes")

    s = sub.add_parser("workflows", help="list workflows")
    s.add_argument("--name", help="case-insensitive substring of the name (client-side)")
    s.add_argument("--active", dest="active", action="store_true", default=None)
    s.add_argument("--inactive", dest="active", action="store_false")
    s.add_argument("--drafts", action="store_true",
                   help="active workflows with an unpublished draft (versionId != activeVersionId); implies --active")
    s.add_argument("--tag", help="tag name filter (server-side)")
    s.add_argument("--project", help="project id")
    s.add_argument("--archived", action="store_true", help="include archived workflows")
    paging(s, 250)
    s.set_defaults(fn=cmd_workflows)

    s = sub.add_parser("workflow", help="one workflow: header + node table, or --save the full JSON")
    s.add_argument("id")
    s.add_argument("--save", metavar="FILE", help="write the full workflow JSON to FILE")
    s.add_argument("--pinned", action="store_true", help="include pinData (large)")
    s.set_defaults(fn=cmd_workflow)

    s = sub.add_parser("create", help="create a workflow from a JSON file (inactive unless --publish)")
    s.add_argument("file")
    s.add_argument("--name", help="override the name in the file")
    s.add_argument("--folder", help="parentFolderId to create into")
    s.add_argument("--publish", action="store_true")
    s.set_defaults(fn=cmd_create)

    s = sub.add_parser("update", parents=[gated],
                       help="gated replace of a workflow from a JSON file (PUT): diff, snapshot, post-assert")
    s.add_argument("id")
    s.add_argument("file")
    s.add_argument("--publish", action="store_true", help="publish the new version afterwards")
    s.add_argument("--draft", action="store_true", help="save without republishing a published workflow (publishIfActive=false)")
    s.add_argument("--yes", action="store_true", help="confirm the PUT (a dry run never needs it)")
    s.set_defaults(fn=cmd_update)

    s = sub.add_parser("set-field", parents=[gated],
                       help="deploy one node field (system/user prompt or code) with the gated PUT")
    s.add_argument("id")
    s.add_argument("--node", required=True, help="exact node name")
    s.add_argument("--file", required=True, help="local file with the field content")
    s.add_argument("--field", choices=["system", "user", "code"], default="system",
                   help="system (agent/agentTool/chainLlm systemMessage), user (text), or code (jsCode)")
    s.add_argument("--description-file", help="local description file (--field code only)")
    s.add_argument("--expect-header", metavar="REGEX", help="require the file's first line to match this regex")
    s.add_argument("--allow-new-braces", action="store_true",
                   help="permit a newly-added literal {{ in an expression field")
    s.add_argument("--yes", action="store_true", help="confirm the PUT")
    s.set_defaults(fn=cmd_set_field)

    s = sub.add_parser("diff", help="canonical graph diff of two workflows (file paths or ids); exit 1 on drift")
    s.add_argument("a", help="workflow id or JSON file")
    s.add_argument("b", help="workflow id or JSON file")
    s.add_argument("--ignore-keys", nargs="+", metavar="KEY", help="node keys to ignore beyond position")
    s.set_defaults(fn=cmd_diff)

    s = sub.add_parser("publish", help="publish (activate) the latest version")
    s.add_argument("id")
    s.set_defaults(fn=cmd_publish)
    s = sub.add_parser("unpublish", help="unpublish (deactivate)")
    s.add_argument("id")
    s.set_defaults(fn=cmd_unpublish)

    s = sub.add_parser("archive", help="archive (soft-delete) a workflow; --undo to unarchive")
    s.add_argument("id")
    s.add_argument("--undo", action="store_true")
    s.set_defaults(fn=cmd_archive)

    s = sub.add_parser("delete", help="permanently delete a workflow (needs --yes)")
    s.add_argument("id")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_delete)

    s = sub.add_parser("history", help="version history of a workflow")
    s.add_argument("id")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(fn=cmd_history)

    s = sub.add_parser("version", help="one historical version (full JSON; --save FILE)")
    s.add_argument("id")
    s.add_argument("version_id")
    s.add_argument("--save", metavar="FILE")
    s.set_defaults(fn=cmd_version)

    s = sub.add_parser("tag", help="show a workflow's tags, or --set NAME... to replace them")
    s.add_argument("id")
    s.add_argument("--set", nargs="+", metavar="NAME")
    s.set_defaults(fn=cmd_tag)

    s = sub.add_parser("transfer", help="move a workflow to another project (needs --yes)")
    s.add_argument("id")
    s.add_argument("project")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_transfer)

    s = sub.add_parser("executions", help="list executions (metadata only)")
    s.add_argument("--workflow", help="workflow id")
    s.add_argument("--status", choices=["canceled", "crashed", "error", "new", "running", "success", "unknown", "waiting"])
    s.add_argument("--project")
    s.add_argument("--since", help="startedAfter, ISO 8601 (e.g. 2026-09-20T00:00:00Z)")
    s.add_argument("--before", "--until", dest="before", help="startedBefore, ISO 8601")
    s.add_argument("--summary", action="store_true",
                   help="window summary: status counts, then every execution's data (paced 1.2 s) "
                        "aggregated per node; counts and error first lines only. Needs --workflow, --since. "
                        "Refuses more than --limit executions (default 200 here) unless --all")
    s.add_argument("--node", action="append", help="with --summary: only this node (repeatable)")
    s.add_argument("--find", metavar="VALUE",
                   help="with --summary: ids of executions whose node output contains VALUE (no data "
                        "printed). Matched against the JSON text, so quotes, backslashes and newlines "
                        "never match")
    paging(s, 25)
    s.set_defaults(limit=None)  # 25 for a listing, 200 for --summary (see cmd_executions)
    s.set_defaults(fn=cmd_executions)

    s = sub.add_parser("execution", help="one execution: metadata, --data per-node summary, --node NAME items")
    s.add_argument("id")
    s.add_argument("--data", action="store_true", help="fetch run data and summarize per node")
    s.add_argument("--node", help="print this node's output items (implies --data)")
    s.add_argument("--items", type=int, help="cap items printed with --node")
    s.add_argument("--full", action="store_true", help="ignoreDataSizeLimit (oversized executions)")
    s.add_argument("--save", metavar="FILE", help="write the full execution JSON (with data) to FILE")
    s.set_defaults(fn=cmd_execution)

    s = sub.add_parser("retry", help="retry an execution")
    s.add_argument("id")
    s.add_argument("--latest", action="store_true", help="retry with the latest workflow version, not the one that ran")
    s.set_defaults(fn=cmd_retry)
    s = sub.add_parser("stop", help="stop a running execution")
    s.add_argument("id")
    s.set_defaults(fn=cmd_stop)
    s = sub.add_parser("delete-execution", help="delete an execution (needs --yes)")
    s.add_argument("id")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_delete_execution)

    s = sub.add_parser("credentials", help="list credentials (names/types only; secrets are never readable)")
    paging(s, 250)
    s.set_defaults(fn=cmd_credentials)
    s = sub.add_parser("credential-schema", help="JSON schema for a credential type (what POST /credentials needs)")
    s.add_argument("type", help="e.g. httpHeaderAuth, postgres, slackApi")
    s.set_defaults(fn=cmd_credential_schema)

    s = sub.add_parser("tags", help="list tags")
    s.set_defaults(fn=cmd_simple_list("/tags", ["id", "name"]), all=True)
    s = sub.add_parser("variables", help="list variables (values are readable)")
    s.set_defaults(fn=cmd_simple_list("/variables", ["id", "key", "value", "type"]), all=True)
    s = sub.add_parser("projects", help="list projects")
    s.set_defaults(fn=cmd_simple_list("/projects", ["id", "name", "type"]), all=True)

    s = sub.add_parser("folders", help="list folders per project (default: every project from GET /projects, "
                                       "else every project seen on workflows)")
    s.add_argument("--project")
    s.add_argument("--take", type=int, default=200, help="folders per project (default 200)")
    s.set_defaults(fn=cmd_folders)

    s = sub.add_parser("users", help="list users")
    s.set_defaults(fn=cmd_users)

    s = sub.add_parser("datatables", help="list data tables")
    s.add_argument("--project")
    s.set_defaults(fn=cmd_datatables)
    s = sub.add_parser("rows", help="rows of a data table")
    s.add_argument("table", help="data table id")
    s.add_argument("--filter", help='JSON filter, e.g. \'{"type":"and","filters":[{"columnName":"site","condition":"eq","value":"WBH"}]}\'')
    s.add_argument("--sort", help="sortBy, e.g. 'updatedAt:desc'")
    s.add_argument("--search", help="free-text search across columns")
    s.add_argument("--cols", help="only these columns, e.g. 'submission_id,tags_allowed' (a wide table floods the output)")
    s.add_argument("--count-by", metavar="COLS", help="count rows per value instead of listing them (reads every row); 'col:N' keeps N chars, e.g. 'tags_allowed,submitted_at:10'")
    paging(s, 100)
    s.set_defaults(fn=cmd_rows)

    s = sub.add_parser("audit", help="run the security audit (POST /audit)")
    s.add_argument("--days", type=int, default=90, help="daysAbandonedWorkflow")
    s.add_argument("--categories", nargs="+", choices=["credentials", "database", "nodes", "filesystem", "instance"])
    s.set_defaults(fn=cmd_audit)

    s = sub.add_parser("probe", help="throwaway-webhook harness: call a sub-workflow, or run read-only SQL")
    psub = s.add_subparsers(dest="probe_cmd", required=True)
    pc = psub.add_parser("call", parents=[common],
                         help="call a sub-workflow (Execute Workflow Trigger) with payloads")
    pc.add_argument("target", help="target sub-workflow id (must be active)")
    pc.add_argument("--payload", action="append", required=True, metavar="JSON",
                    help="JSON body, or @file.json (repeatable)")
    pc.add_argument("--fields", help="comma list of trigger input names (default: from the trigger, else payload keys)")
    pc.add_argument("--folder", help="scratch folder id (default: $N8N_SCRATCH_FOLDER)")
    pc.set_defaults(fn=cmd_probe_call)
    ps = psub.add_parser("sql", parents=[common],
                         help="run read-only SQL through a Postgres or MySQL credential")
    ps.add_argument("--credential", required=True, metavar="NAME|ID",
                    help="postgres or mySql credential name or id (the engine follows the credential)")
    ps.add_argument("--sql", action="append", required=True, metavar="S", help="SQL statement (repeatable)")
    ps.add_argument("--allow-write", action="store_true", help="skip the read-only guard (writes to a real DB)")
    ps.add_argument("--folder", help="scratch folder id (default: $N8N_SCRATCH_FOLDER)")
    ps.set_defaults(fn=cmd_probe_sql)
    for probe_p in (pc, ps):
        probe_p.add_argument("--auth-credential", default="IWbot Eval Token", metavar="NAME|ID",
                             help="httpHeaderAuth credential guarding the webhook (token: $IWBOT_EVAL_TOKEN)")
        probe_p.add_argument("--auth-header", default="X-IWbot-Eval-Token",
                             help="header name that credential checks")
        probe_p.add_argument("--no-auth", action="store_true", help="publish the probe webhook unauthenticated")

    s = sub.add_parser("migrate", help="move workflows (+ their sub-workflows) to another user's project; dry run unless --yes")
    s.add_argument("ids", nargs="*", help="workflow ids to move (their sub-workflows are added automatically)")
    s.add_argument("--to", required=True, metavar="PROJECT", help="destination project id, or the user's email")
    s.add_argument("--all-from", metavar="PROJECT", help="also move every non-archived workflow owned by this project id / email")
    s.add_argument("--no-subworkflows", action="store_true", help="move only the ids given")
    s.add_argument("--move-credentials", action="store_true",
                   help="transfer credentials used only by this batch instead of stubbing them (secrets travel intact)")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_migrate)

    s = sub.add_parser("package", help="n8n packages (.n8np, beta API): export, inspect, import, import-selection")
    pksub = s.add_subparsers(dest="package_cmd", required=True)
    pk = pksub.add_parser("export", parents=[common],
                          help="export workflows/folders/agents or whole projects to a .n8np (safer defaults than the server)")
    pk.add_argument("-o", "--output", required=True, metavar="FILE", help="package file to write")
    pk.add_argument("-w", "--workflow", action="append", metavar="ID", help="workflow id (repeatable)")
    pk.add_argument("--folder", action="append", metavar="ID", help="folder id, nested folders included (repeatable)")
    pk.add_argument("--agent", action="append", metavar="ID", help="agent id (repeatable)")
    pk.add_argument("--project", action="append", metavar="ID",
                    help="whole project (repeatable; not combinable with the selections above)")
    for field, default, server in (("versionPolicy", "prefer-published", "latest"),
                                   ("credentialExportPolicy", "no-values", "expression-values-only"),
                                   ("dependencyPolicy", "reference-only", "fail")):
        pk.add_argument(f"--{_kebab(field)}", dest=field, default=default, metavar="VALUE",
                        help=f"{' | '.join(EXPORT_POLICIES[field])} (default {default}; server default {server})")
    pk.add_argument("--include-variable-values", dest="includeVariableValues", type=_true_false, default=False,
                    metavar="true|false", help="bundle variable values (default false; server default true)")
    pk.add_argument("--include-tags", dest="includeTags", type=_true_false, default=True,
                    metavar="true|false", help="bundle tags (default true)")
    pk.add_argument("--include-archived", dest="includeArchived", type=_true_false, default=False,
                    metavar="true|false", help="archived workflows/agents in folder and project exports (default false)")
    pk.add_argument("--force", action="store_true", help="overwrite an existing FILE")
    pk.set_defaults(fn=cmd_package_export)
    pk = pksub.add_parser("inspect", parents=[common], help="summarize a .n8np offline (no API call, no key needed)")
    pk.add_argument("file")
    pk.set_defaults(fn=cmd_package_inspect, offline=True)
    pk = pksub.add_parser("import", parents=[common],
                          help="import a .n8np; without --yes, preview the fields and which workflow ids exist")
    pk.add_argument("file")
    pk.add_argument("--project", metavar="ID", help="target project id (default: your personal project)")
    pk.add_argument("--folder", metavar="ID", help="target folder id (default: project root)")
    pk.add_argument("--bindings", metavar="JSON|@FILE",
                    help='credential id map: {"credentials":{"<package id>":"<target id>"}}')
    for field, known in IMPORT_POLICIES.items():
        required = field in ("conflictPolicy", "publishingPolicy")
        pk.add_argument(f"--{_kebab(field)}", dest=field, required=required, metavar="VALUE",
                        help=" | ".join(known) + (" (required)" if required else ""))
    pkis = pksub.add_parser("import-selection", parents=[common],
                            help="cherry-pick workflows from a project .n8np; without --yes, preview only")
    pkis.add_argument("file")
    pkis.add_argument("--selected-project", required=True, metavar="ID",
                      help="source project id, as it appears in the package")
    pkis.add_argument("-w", "--workflow", action="append", metavar="ID",
                      help="source workflow id to import (repeatable; none sends [] for a delete-only request)")
    pkis.add_argument("--delete-workflow", action="append", metavar="ID",
                      help="destination workflow id to remove from that project (repeatable)")
    for field in SELECTION_POLICIES:
        required = field == "conflictPolicy"
        pkis.add_argument(f"--{_kebab(field)}", dest=field, required=required, metavar="VALUE",
                          help=" | ".join(IMPORT_POLICIES[field]) + (" (required)" if required else ""))
    for imp, fn in ((pk, cmd_package_import), (pkis, cmd_package_import_selection)):
        imp.add_argument("--field", action="append", metavar="K=V",
                         help="extra form field sent verbatim (repeatable; overrides a flag's field)")
        imp.add_argument("--yes", action="store_true", help="POST the import (otherwise preview only)")
        imp.set_defaults(fn=fn)

    s = sub.add_parser("scopes", help="what this API key may do (GET /discover), grouped by resource")
    s.set_defaults(fn=cmd_scopes)

    s = sub.add_parser("raw", help="any /api/v1 path: raw GET /workflows/abc, raw POST /tags --data '{...}'")
    s.add_argument("method", choices=["GET", "POST", "PUT", "PATCH", "DELETE"], type=str.upper)
    s.add_argument("path")
    s.add_argument("--data", help="JSON body, or @file.json")
    s.add_argument("--param", action="append", metavar="K=V", help="query parameter (repeatable)")
    s.add_argument("--all", action="store_true", help="GET: follow nextCursor and print every item")
    s.add_argument("--yes", action="store_true", help="DELETE: required unless --param dryRun=true")
    s.set_defaults(fn=cmd_raw)

    s = sub.add_parser("spec", help="operations from the instance's live OpenAPI spec; spec workflow -v")
    s.add_argument("match", nargs="?", help="substring of the path or summary")
    s.add_argument("-v", "--verbose", action="store_true", help="print parameters and request body schema")
    s.add_argument("--save", metavar="FILE", help="write the whole spec JSON to FILE")
    s.set_defaults(fn=cmd_spec)
    return p


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    args = build_parser().parse_args(argv)
    base = args.base_url or os.environ.get(ENV_URL) or os.environ.get("N8N_URL") or DEFAULT_URL
    key = os.environ.get(ENV_KEY)
    if not key and not getattr(args, "offline", False):
        print(f"error: set {ENV_KEY} (see .env.sample)", file=sys.stderr)
        return 2
    try:
        args.fn(Client(base, key or "", timeout=args.timeout), args)
    except N8nError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
