#!/usr/bin/env python3
"""Apply a JSON plan of NetBox circuit changes (carrier reconciles). Stdlib only.

Dry run by default: prints one CREATE / PATCH / SKIP / NOTE line per item and
writes nothing. Add --apply to execute. Re-runnable: everything is ensured, so a
second run after a partial failure skips what landed, and a clean re-run (all
SKIP) is the check that an apply took.

  python3 nb_circuit_plan_apply.py plan.json            # dry run
  python3 nb_circuit_plan_apply.py plan.json --apply    # write

Plan file (every section optional):

{
  "instance": "iw",                         # iw or ffh; refuses if --instance disagrees
  "changelog_message": "Carrier reconcile 2026-12-18",
  "provider_accounts": [                    # matched by (provider, account)
    {"provider": 1, "account": "1-XXXXX", "name": "Carrier enterprise"}
  ],
  "circuit_patches": [                      # id plus the cid NetBox must have
    {"id": 7, "cid": "445550001", "why": "carrier inventory",
     "data": {"provider_account": "@1-XXXXX", "install_date": "2024-01-15"}}
  ],
  "circuit_defaults": {"provider": 1, "type": 1, "status": "active"},
  "circuits": [                             # merged over circuit_defaults
    {"cid": "445550002", "commit_rate": 100000000, "install_date": "2026-08-03",
     "provider_account": "@1-XXXXX", "description": "100G wave A to B"}
  ],
  "terminations": [                         # by cid (+ "id" to pin the circuit)
    {"cid": "445550002", "term_side": "A", "site": 355, "mark_connected": true,
     "port_speed": 100000000, "description": "patched to router-1 HundredGigE0/0/0/7"}
  ],
  "skipped": [{"cid": "445550003", "why": "far end has no site"}]
}

"changelog_message" is required: every write is annotated with it. Give
"instance" too; without it (and without --instance) the run targets iw.

"@<account>" in a patch or circuit value means that provider account's id. An
account listed in provider_accounts is created first (a dry run shows
"<new 1-XXXXX>"); an unlisted one must already exist in NetBox, else the run
refuses before writing anything. commit_rate and port_speed are Kbps:
100G = 100000000, 10G = 10000000, 1G = 1000000.

Patch data: plain fields, FK ids (provider, type, tenant, provider_account),
status, and custom_fields (compared per key). List fields such as tags always
show as a PATCH.

Terminations find their circuit by cid within a provider (the entry's
"provider", else circuit_defaults.provider): NetBox only keeps cid unique per
provider, so more than one match refuses. "id" pins the circuit and must agree
with "cid". "mark_connected" defaults to the instance's convention: true on
iw, false on ffh.

Guards: a patch refuses when the circuit's cid isn't the plan's (ids differ per
instance and drift); a new circuit refuses when NetBox already has another
circuit with the same digit run, under any provider (carriers punctuate IDs
differently); a termination refuses when its circuit is neither in NetBox nor
created by this plan. Malformed entries and unknown accounts refuse before the
first write. An existing termination on a side is kept, never replaced.

Run order: provider accounts, patches, new circuits, terminations.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nb  # noqa: E402  (loads ~/.config/infowest/.env, token scheme, trailing slashes)

FK = {"provider", "type", "tenant", "provider_account"}
REQUIRED = {
    "provider_accounts": ("provider", "account"),
    "circuit_patches": ("id", "cid", "data"),
    "circuits": ("cid",),
    "terminations": ("cid", "term_side", "site"),
}


def _fk_id(v):
    return v.get("id") if isinstance(v, dict) else v


def _account_refs(plan) -> set[str]:
    values = [*plan.get("circuit_defaults", {}).values()]
    for p in plan.get("circuit_patches", []):
        values += p["data"].values()
    for c in plan.get("circuits", []):
        values += c.values()
    return {v[1:] for v in values if isinstance(v, str) and v.startswith("@")}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--apply", action="store_true", help="write (default: dry run)")
    ap.add_argument("--instance", help="iw or ffh; default: the plan's \"instance\" key, else iw")
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    planned = (plan.get("instance") or "").lower() or None
    if planned and a.instance and a.instance.lower() != planned:
        sys.exit(f"plan is for instance {planned!r} but --instance {a.instance!r} was given; not running")
    msg = plan.get("changelog_message") or ""
    if not msg:
        sys.exit("plan needs a changelog_message (every write is annotated with it)")
    # Validate every entry before anything is written, so a typo can't stop an apply halfway.
    for section, keys in REQUIRED.items():
        for i, item in enumerate(plan.get(section, [])):
            missing = [k for k in keys if k not in item]
            if missing:
                sys.exit(f"{section}[{i}] is missing {', '.join(missing)}; not running")
    instance = (a.instance or planned or "iw").lower()
    if not planned and not a.instance:
        print("warning: the plan has no \"instance\" key; targeting iw", file=sys.stderr)
    base = nb.use_instance(instance)
    mode = "APPLY" if a.apply else "DRY RUN (nothing written)"
    print(f"{mode} against {base}\n")

    def get(path, **params):
        q = urllib.parse.urlencode(params, doseq=True)
        return nb.call(f"{base}{path}" + (f"?{q}" if q else ""))

    def write(method, path, data):
        return nb.call(f"{base}{path}", method, {**data, "changelog_message": msg})

    accounts, to_create = {}, []
    for acc in plan.get("provider_accounts", []):
        found = get("/api/circuits/provider-accounts/", provider_id=acc["provider"], account=acc["account"])["results"]
        if found:
            accounts[acc["account"]] = found[0]["id"]
            print(f"SKIP   provider account {acc['account']} exists (id {found[0]['id']})")
        else:
            to_create.append(acc)
    listed = {acc["account"] for acc in plan.get("provider_accounts", [])}
    for ref in sorted(_account_refs(plan) - listed):
        found = get("/api/circuits/provider-accounts/", account=ref)["results"]
        if len(found) != 1:
            sys.exit(f"REFUSE @{ref}: {len(found)} provider accounts match in NetBox; "
                     "list it under provider_accounts (with its provider) or fix the spelling")
        accounts[ref] = found[0]["id"]
        print(f"SKIP   provider account {ref} exists (id {found[0]['id']}, not listed in the plan)")
    for acc in to_create:
        print(f"CREATE provider account {acc['account']} \"{acc.get('name', '')}\" on provider {acc['provider']}")
        if a.apply:
            accounts[acc["account"]] = write("POST", "/api/circuits/provider-accounts/", acc)["id"]

    def resolve(v):
        if isinstance(v, str) and v.startswith("@"):
            return accounts.get(v[1:], f"<new {v[1:]}>")
        return v

    def cur(obj, k):
        v = obj.get(k)
        if k in FK:
            return _fk_id(v)
        if k == "status":
            return (v or {}).get("value")
        return v

    def matches(obj, k, v):
        have = cur(obj, k)
        if isinstance(v, dict) and isinstance(have, dict):
            return all(have.get(kk) == vv for kk, vv in v.items())
        return have == v

    print()
    for p in plan.get("circuit_patches", []):
        obj = get(f"/api/circuits/circuits/{p['id']}/")
        if obj.get("cid") != p["cid"]:
            sys.exit(f"REFUSE circuit {p['id']}: NetBox cid is {obj.get('cid')!r}, plan says {p['cid']!r}")
        data = {k: resolve(v) for k, v in p["data"].items()}
        diff = {k: v for k, v in data.items() if not matches(obj, k, v)}
        if not diff:
            print(f"SKIP   circuit {p['id']} {p['cid']}: already matches")
            continue
        changes = ", ".join(f"{k}: {cur(obj, k)!r} -> {v!r}" for k, v in diff.items())
        print(f"PATCH  circuit {p['id']} {p['cid']}: {changes}" + (f"\n         ({p['why']})" if p.get("why") else ""))
        if a.apply:
            write("PATCH", f"/api/circuits/circuits/{p['id']}/", diff)

    print()
    d = plan.get("circuit_defaults", {})
    created = set()  # (provider, cid) this run creates, so a dry run can vouch for their terminations
    for c in plan.get("circuits", []):
        body = {k: resolve(v) for k, v in {**d, **c}.items()}
        prov = body.get("provider")
        if prov is None:
            sys.exit(f"REFUSE {c['cid']}: no provider (set it on the circuit or in circuit_defaults)")
        same = get("/api/circuits/circuits/", cid=c["cid"], provider_id=prov)["results"]
        if same:
            print(f"SKIP   circuit {c['cid']} exists (id {same[0]['id']})")
            continue
        runs = re.findall(r"\d{5,}", c["cid"])
        digits = max(runs, key=len) if runs else c["cid"]
        # q= is free text (it also hits descriptions and comments), so only a circuit whose own ID
        # has the serial clashes; the high limit keeps a busy serial from pushing it off the page
        clash = [x for x in get("/api/circuits/circuits/", q=digits, brief="true", limit=1000)["results"]
                 if digits in (x.get("cid") or "")]
        if clash:
            sys.exit(f"REFUSE {c['cid']}: NetBox already has {[x.get('cid') for x in clash]} with the same serial")
        extra = ", ".join(f"{k}={body[k]}" for k in ("status", "commit_rate", "install_date") if body.get(k))
        print(f"CREATE circuit {c['cid']} provider={prov} provider_account={body.get('provider_account')}"
              + (f", {extra}" if extra else "") + f"\n         \"{body.get('description', '')}\"")
        created.add((prov, c["cid"]))
        if a.apply:
            write("POST", "/api/circuits/circuits/", body)

    print()
    for t in plan.get("terminations", []):
        cid = t["cid"]
        prov = t.get("provider", d.get("provider"))
        if "id" in t:
            cobj = get(f"/api/circuits/circuits/{t['id']}/")
            if cobj.get("cid") != cid:
                sys.exit(f"REFUSE termination: circuit {t['id']} is {cobj.get('cid')!r}, plan says {cid!r}")
            cid_id = t["id"]
        else:
            found = get("/api/circuits/circuits/", cid=cid, **({"provider_id": prov} if prov is not None else {}))["results"]
            if len(found) > 1:
                sys.exit(f"REFUSE termination {cid}: {len(found)} circuits have that cid "
                         "(give the entry a \"provider\", or \"id\" to pin it)")
            cid_id = found[0]["id"] if found else None
            if cid_id is None and not any(c == cid and (prov is None or p == prov) for p, c in created):
                sys.exit(f"REFUSE termination {cid}: no such circuit in NetBox or in this plan's circuits")
        if cid_id:
            have = get("/api/circuits/circuit-terminations/", circuit_id=cid_id, term_side=t["term_side"])["results"]
            if have:
                print(f"SKIP   termination {cid} {t['term_side']} exists (id {have[0]['id']})")
                continue
        body = {"circuit": cid_id, "term_side": t["term_side"], "termination_type": "dcim.site",
                "termination_id": t["site"], "mark_connected": t.get("mark_connected", instance != "ffh"),
                "description": t.get("description", "")}
        if t.get("port_speed"):
            body["port_speed"] = t["port_speed"]
        print(f"CREATE termination {cid} {t['term_side']} at site {t['site']}: {body['description']}")
        if a.apply:
            if not cid_id:
                sys.exit(f"REFUSE termination {cid}: circuit not found (was its create skipped?)")
            write("POST", "/api/circuits/circuit-terminations/", body)

    for s in plan.get("skipped", []):
        print(f"NOTE   {s['cid']}: {s['why']}")

    print(f"\n{mode} done.")


if __name__ == "__main__":
    main()
