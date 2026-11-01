#!/usr/bin/env python3
"""Apply a JSON plan of NetBox DCIM changes (rack / data-center imports). Stdlib only.

Dry run by default: prints one CREATE / PATCH / DELETE / SKIP line per item and
writes nothing. Add --apply to execute. Re-runnable: everything is ensured, not
blindly created, so a second run after a partial failure skips what landed.

  python3 nb_plan_apply.py plan.json            # dry run
  python3 nb_plan_apply.py plan.json --apply    # write
  python3 nb_plan_apply.py plan.json --instance ffh   # Fiber Fast Homes' NetBox (default iw)

Plan file (every section optional; ids or slugs where noted):

{
  "instance": "iw",                               # optional: iw or ffh; refuses if --instance disagrees
  "changelog_message": "D3C audit 2026-10-08: R6 built from verified audit sheet",
  "site": 355,                                    # default site for devices
  "manufacturers": [{"name": "Netonix", "slug": "netonix"}],
  "device_types": [                               # manufacturer: slug or id
    {"manufacturer": "netonix", "model": "WS-26-400-AC", "slug": "ws-26-400-ac",
     "u_height": 1, "is_full_depth": false}
  ],
  "devices": [                                    # device_type/role: slug or id; rack: name or id
    {"name": "d3c-netonix-4", "device_type": "ws-26-400-ac", "role": "core-network-active",
     "rack": "D3C-R4", "top_u": 33, "face": "front", "status": "active",
     "serial": "", "description": "Rack 4 PoE switch"}
  ],
  "patches": [{"path": "/api/dcim/devices/13/", "data": {"name": "d3c-ncs-border-1"}}],
  "deletes": [{"path": "/api/dcim/devices/29/", "name": "old-placeholder-r3-u34"}]
}

Instance: the plan's "instance" key, else --instance, else iw. Give the key in
every plan: patches and deletes address objects by numeric id, and the same id
on the other NetBox is an unrelated object.

Run order: manufacturers, device types, deletes, patches, devices, so a placeholder
can be deleted (or moved by a patch) before its replacement claims the same U.

Devices are matched by (site, name). Give either "position" (NetBox's lowest U) or
"top_u" (what rack sheets record); top_u is converted with the type's u_height
(the existing type's real height when it already exists; 1 if the plan omits it).
Omit both for 0U gear (PDUs). Patches GET first and print current -> new, skipping
fields that already match. FK fields in patch data must be numeric ids (a slug
string 400s). custom_fields and tags are not compared, so they print as PATCH on
every run (tags replaces the whole list). Every delete needs "name" (the object's
name, or model for device types); a mismatch refuses. Deletes skip objects that
are already gone.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nb  # noqa: E402  (loads ~/.config/infowest/.env, token scheme, trailing slashes)

BASE = ""  # set in main() from --instance
APPLY = False
MSG = ""


def get(path, **params):
    url = nb.with_params(BASE, path, [f"{k}={v}" for k, v in params.items()])
    return nb.call(url)


def get_or_none(path):
    """GET a single object; None on 404 (nb.call exits on any HTTP error)."""
    req = nb.build_request(nb.with_params(BASE, path, []))
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        sys.exit(f"HTTP {e.code} {e.reason} on GET {path}\n{e.read().decode(errors='replace')}")


def write(method, path, data):
    return nb.call(nb.with_params(BASE, path, []), method, {**data, "changelog_message": MSG})


def flat(v, like=None):
    """Reduce a nested API value to the shape of the plan's value for comparison."""
    if isinstance(v, dict):
        if isinstance(like, int):
            return v.get("id")
        for k in ("value", "slug", "name", "id"):
            if k in v:
                return v[k]
    return v


PLANNED = {}  # (path, slug) -> id of objects this plan ensures; None while dry-running a create


def ensure(path, match, body, label):
    """Create body at path unless an object matching `match` exists.

    Returns the existing or created object, or None for a dry-run create.
    """
    hits = get(path, **match)["results"]
    if hits:
        print(f"SKIP   {label}: exists id {hits[0]['id']}")
        obj = hits[0]
    else:
        print(f"CREATE {label}: {json.dumps(body)}")
        obj = write("POST", path, body) if APPLY else None
    PLANNED[(path, body.get("slug"))] = obj["id"] if obj else None
    return obj


def resolve(path, ref, cache, label, **extra):
    """Turn a slug/name reference into an id via the API (ints pass through)."""
    if ref is None or isinstance(ref, int):
        return ref
    if (path, ref) in PLANNED:
        return PLANNED[(path, ref)]
    key = (path, ref, tuple(sorted(extra.items())))
    if key not in cache:
        hits = get(path, **{"slug" if path != "/api/dcim/racks/" else "name": ref}, **extra)["results"]
        if not hits:
            sys.exit(f"{label} {ref!r} not found at {path} (create it in the plan first, or use an id)")
        cache[key] = hits[0]
    return cache[key]["id"]


def main():
    global APPLY, MSG, BASE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", help="JSON plan file")
    ap.add_argument("--apply", action="store_true", help="execute (default is dry run)")
    ap.add_argument("--instance", help="iw (InfoWest) or ffh (Fiber Fast Homes); default: the plan's "
                                       "\"instance\" key, else iw")
    args = ap.parse_args()
    APPLY = args.apply
    with open(args.plan, encoding="utf-8") as fh:
        plan = json.load(fh)
    # Ids in patches/deletes are per-instance, so a plan aimed at the wrong NetBox
    # would edit unrelated objects: a plan that names its instance pins it.
    planned = (plan.get("instance") or "").lower() or None
    if planned and args.instance and args.instance.lower() != planned:
        sys.exit(f"plan is for instance {planned!r} but --instance {args.instance!r} was given; not running")
    BASE = nb.use_instance(args.instance or planned or "iw")
    print(f"target: {BASE}")
    MSG = plan.get("changelog_message") or ""
    if not MSG:
        sys.exit("plan needs a changelog_message (every write is annotated with it)")
    for d in plan.get("deletes", []):
        if not d.get("name"):
            sys.exit(f"delete {d.get('path')}: needs \"name\" (name, or model for device types) to guard against a wrong id")
    default_site = plan.get("site")
    cache = {}
    new_types = {}  # slug -> existing/created object (plan body on a dry-run create) for the plan's types

    for m in plan.get("manufacturers", []):
        ensure("/api/dcim/manufacturers/", {"slug": m["slug"]}, m, f"manufacturer {m['name']}")

    for t in plan.get("device_types", []):
        body = dict(t)
        body["manufacturer"] = resolve("/api/dcim/manufacturers/", t["manufacturer"], cache, "manufacturer")
        obj = ensure("/api/dcim/device-types/", {"slug": t["slug"]}, body, f"device type {t['model']}")
        new_types[t["slug"]] = obj or {**body, "id": None}

    for d in plan.get("deletes", []):
        cur = get_or_none(d["path"])
        if cur is None:
            print(f"SKIP   {d['path']} {d.get('name', '')}: already deleted")
            continue
        if (cur.get("name") or cur.get("model")) != d["name"]:
            sys.exit(f"{d['path']} is {cur.get('name') or cur.get('model')!r}, plan expected {d['name']!r} — not deleting")
        print(f"DELETE {d['path']} {cur.get('name') or cur.get('model') or ''}")
        if APPLY:
            write("DELETE", d["path"], {})

    for p in plan.get("patches", []):
        cur = get_or_none(p["path"])
        label = f"{p['path']} {cur.get('name') or cur.get('model') or ''}".strip() if cur else p["path"]
        if cur is None:
            print(f"SKIP   {label}: not found")
            continue
        diff = {k: v for k, v in p["data"].items() if flat(cur.get(k), v) != v}
        if not diff:
            print(f"SKIP   {label}: already matches")
            continue
        print(f"PATCH  {label}: " + ", ".join(f"{k}: {flat(cur.get(k), v)!r} -> {v!r}" for k, v in diff.items()))
        if APPLY:
            write("PATCH", p["path"], diff)

    for d in plan.get("devices", []):
        body = dict(d)
        site = body.setdefault("site", default_site)
        if site is None:
            sys.exit(f"device {d['name']}: no site (set plan-level \"site\" or per device)")
        label = f"device {d['name']}"
        if get("/api/dcim/devices/", site_id=site, name=d["name"], fields="id")["results"]:
            print(f"SKIP   {label}: exists")
            continue
        tref = body["device_type"]
        if isinstance(tref, str) and tref in new_types:
            dtype = new_types[tref]
        elif isinstance(tref, str):
            resolve("/api/dcim/device-types/", tref, cache, "device type")
            dtype = cache[("/api/dcim/device-types/", tref, ())]
        else:
            dtype = get_or_none(f"/api/dcim/device-types/{tref}/") or sys.exit(f"{label}: device type id {tref} not found")
        body["device_type"] = dtype["id"]
        body["role"] = resolve("/api/dcim/device-roles/", body.get("role"), cache, "role")
        if isinstance(body.get("rack"), str):
            body["rack"] = resolve("/api/dcim/racks/", body["rack"], cache, "rack", site_id=site)
        top_u = body.pop("top_u", None)
        if top_u is not None and body.get("position") is None:
            body["position"] = top_u - (float(dtype.get("u_height", 1)) - 1)
        where = f"U{body['position']:g} {body.get('face', '')}".strip() if body.get("position") is not None else "0U"
        print(f"CREATE {label}: {where} type={tref} role={d.get('role')} status={body.get('status', 'active')}")
        if APPLY:
            if body["device_type"] is None:
                sys.exit(f"{label}: device type {tref!r} was not created")
            write("POST", "/api/dcim/devices/", body)

    print("\nAPPLIED" if APPLY else "\nDRY RUN — nothing written (add --apply)")


if __name__ == "__main__":
    main()
