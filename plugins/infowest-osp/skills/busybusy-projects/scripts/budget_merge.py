"""Merge labor-hour budgets into a busybusy budget download, and verify the upload.

Merge:
    python budget_merge.py merge <budget-download.csv> <hours.csv> -o <upload.csv>

    hours.csv needs columns  Project, Labor Hours  (Project = the name exactly as
    busybusy stores it, usually "<name> <Project #>"). Every other row and column of the
    download is copied through unchanged, so the upload is the download plus your cells.

Verify:
    python budget_merge.py verify <upload.csv> <budget-redownload.csv>

    Diffs what you sent against a download taken AFTER the upload. Only a clean diff
    proves the budgets landed; busybusy's own confirmation does not.

Only `Labor Hours` is written. `Progress Value` is accepted by the importer and dropped,
so it is never touched here. Hours go on the project row (blank Cost Code); pass
--cost-code to target a cost-code row instead (only rows already in the download, i.e.
codes that already carry a budget, so it usually needs --overwrite).

Hours are rounded half-up to whole hours. A name repeated in hours.csv, or a name that
matches more than one project in the download, stops the merge rather than guessing.
"""
import argparse
import csv
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from common import load as load_csv

KEY = ("PROJECT_KEY", "COST_CODE_KEY", "Project", "Cost Code")


def load(path):
    rows = load_csv(path)
    need = {"PROJECT_KEY", "Project", "Cost Code", "Labor Hours"}
    if not rows or not need <= set(rows[0]):
        sys.exit(f"{path}: not a busybusy budget download (needs {', '.join(sorted(need))})")
    return rows


def has_bom(path):
    with open(path, "rb") as fh:
        return fh.read(3) == b"\xef\xbb\xbf"


def num(v):
    """Parse a cell as a number; blank is 0, unparseable returns None."""
    v = (v or "").strip()
    if not v:
        return Decimal(0)
    try:
        d = Decimal(v)
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def same(a, b):
    na, nb = num(a), num(b)
    if na is None or nb is None:
        return (a or "").strip() == (b or "").strip()
    return na == nb


def merge(a):
    rows = load(a.download)
    hdr = list(rows[0].keys())
    hrows = load_csv(a.hours)
    if not hrows or not {"Project", "Labor Hours"} <= set(hrows[0]):
        sys.exit(f"{a.hours}: needs columns Project, Labor Hours")
    hours, errors = {}, []
    for r in hrows:
        name, raw = (r["Project"] or "").strip(), (r["Labor Hours"] or "").strip()
        if not raw:
            continue
        val = num(raw)
        if val is None or val < 0:
            errors.append(f"bad Labor Hours {raw!r} for {name!r}")
        elif name in hours:
            errors.append(f"{name!r} appears more than once; add the hours up yourself")
        else:
            hours[name] = str(val.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if errors:
        sys.exit(f"{a.hours}:\n  " + "\n  ".join(errors))
    if not hours:
        sys.exit(f"{a.hours}: no rows with Labor Hours")

    cost_code = a.cost_code.strip()
    targets = {}
    for r in rows:
        name = (r["Project"] or "").strip()
        if name in hours and (r["Cost Code"] or "").strip() == cost_code:
            targets.setdefault(name, []).append(r)
    dupes = {n: rs for n, rs in targets.items() if len(rs) > 1}
    if dupes:
        lines = [f"{n!r}: " + ", ".join(r["PROJECT_KEY"][:8] for r in rs) for n, rs in dupes.items()]
        sys.exit("names matching more than one row in the download (rename one, or edit by hand):\n  "
                 + "\n  ".join(lines))

    hit, changed, kept, zero = set(), [], [], []
    for name, (r,) in targets.items():
        hit.add(name)
        new = hours[name]
        if new == "0":
            zero.append(name)
        old = num(r["Labor Hours"])
        if (old is None or old != 0) and not a.overwrite:
            kept.append((name, r["Labor Hours"], new))
            continue
        changed.append((name, r["PROJECT_KEY"][:8], r["Labor Hours"], new))
        r["Labor Hours"] = new

    enc = "utf-8-sig" if has_bom(a.download) else "utf-8"
    with open(a.output, "w", newline="", encoding=enc) as fh:
        w = csv.DictWriter(fh, fieldnames=hdr)
        w.writeheader()
        w.writerows(rows)

    missing = sorted(set(hours) - hit)
    print(f"{len(rows)} rows copied -> {a.output}; {len(changed)} budget(s) set")
    for name, key, old, new in changed:
        print(f"  {name[:60]:60} {key}  {old or '0'} -> {new}")
    if kept:
        print("\nleft alone, already budgeted (use --overwrite to replace):")
        for name, old, new in kept:
            print(f"  {name[:60]:60} stored {old}, yours {new}")
    if zero:
        print(f"\nrounded to 0 hours ({len(zero)}), so no budget: " + ", ".join(zero))
    if missing:
        where = f"no '{cost_code}' cost-code row" if cost_code else "name mismatch"
        print(f"\nnot found in the download ({len(missing)}) - {where}, or the project "
              f"was created after this download:")
        for name in missing:
            print(f"  {name}")
    return 1 if missing else 0


def verify(a):
    sent = {tuple((r.get(k) or "").strip() for k in KEY): r for r in load(a.upload)}
    got = {tuple((r.get(k) or "").strip() for k in KEY): r for r in load(a.redownload)}
    missing = sorted(k for k in sent if k not in got)
    drift = []
    for k, s in sent.items():
        g = got.get(k)
        if not g:
            continue
        for f in ("Labor Hours", "Progress Value", "Quantity"):
            sv, gv = (s.get(f) or "").strip() or "0", (g.get(f) or "").strip() or "0"
            if not same(sv, gv):
                drift.append((k[2], k[3], f, sv, gv))
    print(f"sent {len(sent)} rows | present {len(sent) - len(missing)} | missing {len(missing)} "
          f"| cells stored differently {len(drift)}")
    for name in missing[:20]:
        print(f"  missing: {name[2]} / {name[3] or 'project row'}")
    for name, cc, f, sv, gv in drift[:40]:
        print(f"  {name[:60]} {('[' + cc + ']') if cc else ''} {f}: sent {sv} -> stored {gv}")
    real = [d for d in drift if d[2] != "Progress Value"]
    if drift and not real:
        print("\n  only Progress Value differs: busybusy ignores that column on import; "
              "the hours landed.")
    if not missing and not real:
        print("\nevery Labor Hours budget landed as sent")
    return 1 if (missing or real) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("merge")
    m.add_argument("download", help="budget download taken after the projects exist")
    m.add_argument("hours", help="CSV with Project, Labor Hours")
    m.add_argument("-o", "--output", required=True)
    m.add_argument("--cost-code", default="", help="put hours on this cost-code row instead of the project row")
    m.add_argument("--overwrite", action="store_true", help="replace non-zero budgets")
    m.set_defaults(fn=merge)
    v = sub.add_parser("verify")
    v.add_argument("upload", help="the file you uploaded")
    v.add_argument("redownload", help="budget download taken after the upload")
    v.set_defaults(fn=verify)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
