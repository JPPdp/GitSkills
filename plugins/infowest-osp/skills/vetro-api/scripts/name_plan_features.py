"""Build the InfoWest feature-name map for one Vetro plan (read-only).

Applies the naming scheme in references/feature-naming.md: closures are
numbered <CODE>001.. by a breadth-first walk along backbone cables from the
cabinet, FATs <CODE>050.. by a breadth-first walk along distribution from the
closures, cables take <up>-<down> names, drops and service locations take the
street address. Nothing is written to Vetro; review the CSV, then apply it
with apply_feature_names.py.

Usage:
  python name_plan_features.py --plan-id 1520 --code RCH --out rch_names.csv
  python name_plan_features.py --features p1520.geojson --code RCH --out rch_names.csv
  python name_plan_features.py --plan-id 1520 --code RCH --cabinet-name "RICHFIELD CABINET (RCH)" --out rch_names.csv

Output CSV columns: vetro_id,layer_id,old_ID,new_ID (every named feature, even
when old and new agree; apply_feature_names.py skips the unchanged rows).
Existing P/ and 2/ splitter prefixes on closures and FATs are kept. Orphan FATs,
drops that could not be tied to a service location, NAP-side drops shared by
several houses, and duplicate names are printed to stderr for the designer.

Loads the token like the other skill CLIs and never prints it. Feature fetch
pages like vetro_query.py: order=vetro_id:ASC, limit 5000, >=1 s between pages.
"""

import argparse
import collections
import csv
import email.utils
import json
import os
import random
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

BASE = "https://api.vetro.io"
MAX_PAGE = 5000

# InfoWest layer ids (references/infowest-instance.md)
L_CABINET, L_CLOSURE, L_FAT, L_NID, L_SL = 43, 19, 9, 96, 26
L_BACKBONE, L_DISTRIBUTION, L_DROP = 14, 101, 17
NODE_LAYERS = (L_CABINET, L_CLOSURE, L_FAT, L_NID, L_SL)
CLOSURE_START, FAT_START = 1, 50
# Splitter markers the designer puts on closures/FATs; kept on rename.
SPLITTER_PREFIXES = ("P/", "2/")


def retry_delay(retry_after, attempt: int) -> float:
    """Seconds to wait: Retry-After as delta-seconds or HTTP-date, else exponential backoff."""
    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except ValueError:
            try:
                return max(0.0, email.utils.parsedate_to_datetime(retry_after).timestamp() - time.time())
            except (TypeError, ValueError):
                pass
    return min(60.0, 2.0 * (2 ** attempt))


def api_get(params: dict, token: str) -> list:
    """GET /v3/features/query with backoff on 429/5xx and one retry on a non-JSON body."""
    url = f"{BASE}/v3/features/query?{urllib.parse.urlencode(params)}"
    non_json_retried = False
    attempt = 0
    while True:
        req = urllib.request.Request(url, headers={"token": token})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                body = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if (e.code == 429 or e.code >= 500) and attempt < 7:
                delay = retry_delay(e.headers.get("Retry-After"), attempt)
                attempt += 1
                time.sleep(delay + random.uniform(0, 0.5))
                continue
            detail = e.read().decode("utf-8", "replace")[:500]
            raise SystemExit(f"HTTP {e.code}: {detail}")
        except urllib.error.URLError as e:
            if attempt < 7:
                attempt += 1
                time.sleep(min(60.0, 2.0 * (2 ** attempt)) + random.uniform(0, 0.5))
                continue
            raise SystemExit(f"Giving up after retries: {e}")
        try:
            return json.loads(body)
        except ValueError:
            # A 200 can carry an nginx 502 HTML page; the immediate retry usually succeeds.
            if non_json_retried:
                raise SystemExit(f"Non-JSON response twice; first bytes: {body[:200]!r}")
            non_json_retried = True
            time.sleep(2)


def fetch_plan(plan_id: int, token: str) -> list:
    """Every feature in the plan, all layers, paged."""
    params = {"plan_ids": plan_id, "limit": MAX_PAGE, "order": "vetro_id:ASC"}
    features, offset = [], 0
    while True:
        page = api_get({**params, "offset": offset}, token)
        if not isinstance(page, list):
            sys.exit(f"Unexpected response shape: {json.dumps(page)[:300]}")
        features.extend(page)
        if len(page) < MAX_PAGE:
            return features
        offset += MAX_PAGE
        time.sleep(1)


# --- graph helpers -----------------------------------------------------------

def vid(f):
    return f["x-vetro"]["vetro_id"]


def old_id(f):
    return (f.get("properties") or {}).get("ID")


def splitter_prefix(f):
    """The P/ or 2/ splitter marker on the existing ID, or ''."""
    o = str(old_id(f) or "")
    return next((p for p in SPLITTER_PREFIXES if o.startswith(p)), "")


def sort_key(f):
    """Existing ID as the tie-breaker so a rerun numbers the same way.

    The splitter prefix is ignored, or "P/SCM005" would sort ahead of "SCM001".
    """
    return str(old_id(f) or "")[len(splitter_prefix(f)):]


def coord_key(c):
    return (round(c[0], 7), round(c[1], 7))


def ends(f):
    g = f["geometry"]
    c = g["coordinates"]
    if g["type"] == "MultiLineString":
        c = [p for part in c for p in part]
    return c[0], c[-1]


def build_names(features: list, code: str, cabinet_name: str) -> tuple[dict, dict]:
    """Return ({vetro_id: new_ID}, report) following the scheme in feature-naming.md."""
    by = collections.defaultdict(list)
    for f in features:
        by[f["x-vetro"]["layer_id"]].append(f)

    # Point features indexed by snapped coordinate, so a cable end resolves to its node.
    pt = {}
    for layer in NODE_LAYERS:
        for f in by[layer]:
            pt.setdefault(coord_key(f["geometry"]["coordinates"]), []).append((layer, f))

    def node(c, layers):
        for layer, f in pt.get(coord_key(c), []):
            if layer in layers:
                return f
        return None

    report = {"orphans": [], "unreached_closures": [], "unnamed_drops": [],
              "shared_nap_drops": [], "unnamed_sls": [], "duplicates": []}
    new = {}

    if not by[L_CABINET]:
        sys.exit("No Cabinet (layer 43) feature in the plan; the walk has nowhere to start.")
    if len(by[L_CABINET]) > 1:
        print(f"warning: {len(by[L_CABINET])} cabinets in plan, walking from the first by ID",
              file=sys.stderr)
    cab = sorted(by[L_CABINET], key=sort_key)[0]
    new[vid(cab)] = cabinet_name

    # Backbone: breadth-first from the cabinet, neighbours visited in existing-ID order.
    adj = collections.defaultdict(list)
    bb_unanchored = []
    for f in by[L_BACKBONE]:
        a, b = [node(p, (L_CABINET, L_CLOSURE)) for p in ends(f)]
        if a is None or b is None:
            bb_unanchored.append(f)
            continue
        adj[vid(a)].append((f, b))
        adj[vid(b)].append((f, a))
    order, seen, q, bbpar = [], {vid(cab)}, [cab], {}
    while q:
        n = q.pop(0)
        for cbl, o in sorted(adj[vid(n)], key=lambda t: sort_key(t[0])):
            if vid(o) in seen:
                continue
            seen.add(vid(o))
            order.append(o)
            q.append(o)
            bbpar[vid(cbl)] = (n, o)
    # Closures no backbone reaches still get numbers, in ID order, after the walked ones.
    for f in sorted(by[L_CLOSURE], key=sort_key):
        if vid(f) not in seen:
            seen.add(vid(f))
            order.append(f)
            report["unreached_closures"].append(f)
    if CLOSURE_START + len(order) - 1 >= FAT_START:
        sys.exit(f"{len(order)} closures: numbers past {code}{FAT_START - 1:03d} would collide with "
                 f"the FAT range starting at {code}{FAT_START:03d}, and the scheme has no rule for that. "
                 "Name this plan by hand or ask the designer how to split the area.")

    # code_of stays bare (no splitter prefix): cable names are built from it.
    code_of = {vid(cab): f"{code}CAB"}
    for i, o in enumerate(order, CLOSURE_START):
        code_of[vid(o)] = f"{code}{i:03d}"
        new[vid(o)] = splitter_prefix(o) + code_of[vid(o)]

    def num(v):
        return code_of[v][len(code):]

    def number_repeats(fs):
        """Suffix cables sharing a name with (1OFn)..(nOFn), in existing-ID order."""
        cnt = collections.Counter(new[vid(f)] for f in fs if vid(f) in new)
        dup = collections.Counter()
        for f in sorted(fs, key=sort_key):
            if vid(f) not in new:
                continue
            nm = new[vid(f)]
            if cnt[nm] > 1:
                dup[nm] += 1
                new[vid(f)] = f"{nm} ({dup[nm]}OF{cnt[nm]})"

    # Walk order ranks the ends of the cables the walk didn't use (parallel runs,
    # ring closures), so they still read <up>-<down>.
    rank = {vid(cab): 0}
    rank.update((vid(o), i) for i, o in enumerate(order, 1))
    for f in by[L_BACKBONE]:
        if f in bb_unanchored:
            continue
        if vid(f) in bbpar:
            a, b = bbpar[vid(f)]
        else:
            ab = [node(p, (L_CABINET, L_CLOSURE)) for p in ends(f)]
            # A second cabinet, or a cable looping back into the same closure.
            if not all(vid(x) in rank for x in ab) or vid(ab[0]) == vid(ab[1]):
                bb_unanchored.append(f)
                continue
            a, b = sorted(ab, key=lambda x: rank[vid(x)])
        new[vid(f)] = f"BB-{code_of[vid(a)]}-{num(vid(b))}"
    number_repeats(by[L_BACKBONE])
    # A backbone cable whose ends aren't both on the cabinet/closure graph is reported, not named.
    report["unanchored_backbone"] = bb_unanchored

    # Distribution: breadth-first from the closures in their numbered order.
    dadj = collections.defaultdict(list)
    for f in by[L_DISTRIBUTION]:
        a, b = [node(p, (L_CLOSURE, L_FAT)) for p in ends(f)]
        for x, y in ((a, b), (b, a)):
            if x:
                dadj[vid(x)].append((f, y))
    seen = set(code_of)
    fats, dpar = [], {}

    def walk(start):
        q = [start]
        while q:
            n = q.pop(0)
            for cbl, o in sorted(dadj[vid(n)], key=lambda t: sort_key(t[0])):
                if vid(cbl) in dpar:
                    continue
                if o is None:
                    dpar[vid(cbl)] = (n, None)
                    continue
                if vid(o) in seen:
                    dpar[vid(cbl)] = (n, o)
                    continue
                seen.add(vid(o))
                fats.append(o)
                q.append(o)
                dpar[vid(cbl)] = (n, o)
                yield o

    for o in list(order):
        for _ in walk(o):
            pass
    # FATs no closure feeds (distribution islands, drop-only FATs): numbered in sequence,
    # listed for the designer because the number will be wrong once they're connected.
    for f0 in sorted(by[L_FAT], key=sort_key):
        if vid(f0) in seen:
            continue
        seen.add(vid(f0))
        fats.append(f0)
        report["orphans"].append(f0)
        report["orphans"].extend(walk(f0))

    for i, o in enumerate(fats, FAT_START):
        code_of[vid(o)] = f"{code}{i:03d}"
        new[vid(o)] = splitter_prefix(o) + code_of[vid(o)]

    unanchored_dist = []
    for f in by[L_DISTRIBUTION]:
        if vid(f) not in dpar:
            unanchored_dist.append(f)
            continue
        a, b = dpar[vid(f)]
        new[vid(f)] = f"{code_of[vid(a)]}-" + (num(vid(b)) if b else "STUB")
    report["unanchored_distribution"] = unanchored_dist
    number_repeats(by[L_DISTRIBUTION])

    # Service locations and drops.
    for f in by[L_SL]:
        addr = str((f.get("properties") or {}).get("Street Address") or "").strip()
        if addr:
            new[vid(f)] = f"SL-{addr}"
        else:
            report["unnamed_sls"].append(f)
    nap_sls, seg = collections.defaultdict(set), {}
    for f in by[L_DROP]:
        a, b = ends(f)
        sa, sb = [node(p, (L_SL,)) for p in (a, b)]
        s = sa or sb
        if s is not None:
            # The NAP is the NID at the far end; a NID on the house point is the house's own.
            n = node(b if sa else a, (L_NID,))
            if n is not None:
                nap_sls[vid(n)].add(vid(s))
        else:
            n = node(a, (L_NID,)) or node(b, (L_NID,))
        seg[vid(f)] = (n, s)
    for f in by[L_DROP]:
        n, s = seg[vid(f)]
        sls = nap_sls.get(vid(n), set()) if n else set()
        if s is not None:
            if vid(s) not in new:
                report["unnamed_drops"].append(f)  # SL without an address can't name its drop
            elif n:
                new[vid(f)] = f"DR-{new[vid(s)][3:]} (2OF2)"
            else:
                new[vid(f)] = f"DR-{new[vid(s)][3:]}"
        elif len(sls) == 1 and min(sls) in new:
            new[vid(f)] = f"DR-{new[min(sls)][3:]} (1OF2)"
        elif len(sls) > 1:
            # One NAP-side cable shared by several houses: the scheme has no single address for it.
            report["shared_nap_drops"].append(f)
        else:
            report["unnamed_drops"].append(f)

    names = collections.Counter(new.values())
    report["duplicates"] = sorted((k, c) for k, c in names.items() if c > 1)
    report["counts"] = {"closures": len(order), "fats": len(fats),
                        "closure_features": len(by[L_CLOSURE]), "fat_features": len(by[L_FAT])}
    return new, report


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the feature-name map for one Vetro plan.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--plan-id", type=int, help="plan to fetch via GET /v3/features/query")
    src.add_argument("--features", help="GeoJSON FeatureCollection (or list) already pulled for the plan")
    ap.add_argument("--code", required=True, help="area code, 2-4 letters, e.g. RCH")
    ap.add_argument("--cabinet-name", help="cabinet ID; default '<CODE> CABINET (<CODE>)'")
    ap.add_argument("--out", required=True, help="CSV path: vetro_id,layer_id,old_ID,new_ID")
    ap.add_argument("--token-var", default="VETRO_API_TOKEN",
                    help="env var holding the token (only used with --plan-id)")
    args = ap.parse_args()

    code = args.code.strip().upper()
    if not (2 <= len(code) <= 4 and code.isalpha()):
        sys.exit(f"--code must be 2-4 letters, got {args.code!r}")
    cabinet_name = args.cabinet_name or f"{code} CABINET ({code})"

    if args.features:
        with open(args.features, encoding="utf-8") as fh:
            data = json.load(fh)
        features = data["features"] if isinstance(data, dict) else data
    else:
        token = os.environ.get(args.token_var)
        if not token:
            sys.exit(f"{args.token_var} is not set (export it or add it to the shared InfoWest env file)")
        features = fetch_plan(args.plan_id, token)
        print(f"{len(features)} features in plan {args.plan_id}", file=sys.stderr)

    new, report = build_names(features, code, cabinet_name)

    layer = {vid(f): f["x-vetro"]["layer_id"] for f in features}
    old = {vid(f): old_id(f) for f in features}
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["vetro_id", "layer_id", "old_ID", "new_ID"])
        for k, v in sorted(new.items(), key=lambda t: (layer[t[0]], t[1])):
            w.writerow([k, layer[k], old[k] if old[k] is not None else "", v])

    def ids(fs):
        return [old_id(f) for f in fs]

    c = report["counts"]
    err = sys.stderr
    print(f"named {len(new)} features -> {args.out}", file=err)
    print(f"closures {c['closures']}/{c['closure_features']}  fats {c['fats']}/{c['fat_features']}", file=err)
    print(f"unreached closures (numbered after the walk): {ids(report['unreached_closures'])}", file=err)
    print(f"orphan FATs (no closure feeds them): {[(old_id(f), new[vid(f)]) for f in report['orphans']]}", file=err)
    print(f"unanchored backbone (not named): {ids(report['unanchored_backbone'])}", file=err)
    print(f"unanchored distribution (not named): {ids(report['unanchored_distribution'])}", file=err)
    print(f"SLs without Street Address: {ids(report['unnamed_sls'])}", file=err)
    print(f"unnamed drops: {len(report['unnamed_drops'])} {ids(report['unnamed_drops'])[:10]}", file=err)
    print(f"NAP-side drops feeding several houses (name by hand): {ids(report['shared_nap_drops'])}", file=err)
    print(f"duplicate names: {report['duplicates'][:10]}", file=err)
    for lid in (L_CABINET, L_CLOSURE, L_BACKBONE, L_FAT, L_DISTRIBUTION, L_SL, L_DROP):
        sample = [v for k, v in new.items() if layer[k] == lid][:6]
        print(f"  layer {lid}: {sample}", file=err)


if __name__ == "__main__":
    main()
