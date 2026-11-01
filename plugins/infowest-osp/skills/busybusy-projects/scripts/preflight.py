"""Validate a busybusy create-import CSV before uploading it.

Checks the things busybusy either reports badly or does not report at all. Blocking
problems exit 1; advisories exit 0.

    python preflight.py my_import.csv [--export busybusy-project-export-....csv]

Passing a fresh export is what makes the root-name collision check possible, and that
is the single most common rejection.
"""
import argparse
import collections
import sys

from common import (EXPORT_ONLY, LVL, RADIUS_CAP, RADIUS_FLOOR, is_root, load,
                    path_of, shape)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("import_csv")
    # project export only: root detection in a re-import download assumes Path is blank on
    # roots (unverified, see common.path_of), so the collision check could find nothing
    ap.add_argument("--export", help="fresh busybusy project export")
    a = ap.parse_args()

    rows = load(a.import_csv)
    errors, warnings = [], []
    if not rows:
        print("FAIL  file has no data rows")
        return 1

    cols = list(rows[0].keys())

    present = [c for c in EXPORT_ONLY if c in cols]
    if present:
        errors.append(
            f"remove export-only column(s) {present}: busybusy returns 'Invalid Column'")

    exp = load(a.export) if a.export else None
    if exp:
        if shape(exp) == "export":
            want = [c for c in exp[0].keys() if c not in EXPORT_ONLY]
            # export-only columns already have their own, clearer error above
            extra = set(cols) - set(want) - set(EXPORT_ONLY)
            missing = set(want) - set(cols)
            if extra:
                errors.append(f"columns not in the export header: {sorted(extra)}")
            if missing:
                errors.append(f"columns missing vs the export header: {sorted(missing)}")
            if not extra and not missing and cols != want:
                warnings.append("column order differs from the export header")
    else:
        warnings.append(
            "no --export given: cannot check root-name collisions, the most common rejection")

    dup_paths = [p for p, c in collections.Counter(path_of(r) for r in rows).items() if c > 1]
    if dup_paths:
        errors.append(
            f"{len(dup_paths)} duplicate path(s) inside the file, e.g. {dup_paths[:3]}")

    nums = [(r.get("Project Number") or "").strip() for r in rows
            if (r.get("Project Number") or "").strip()]
    dup_nums = [n for n, c in collections.Counter(nums).items() if c > 1]
    if dup_nums:
        warnings.append(f"{len(dup_nums)} repeated Project Number(s), e.g. {dup_nums[:3]} "
                        "- allowed by busybusy but usually a mistake")

    if exp:
        taken = {path_of(r) for r in exp if is_root(r)}
        clash_lines = [i + 2 for i, r in enumerate(rows) if is_root(r) and path_of(r) in taken]
        clash = sorted({path_of(r) for r in rows if is_root(r) and path_of(r) in taken})
        if clash:
            shown = clash_lines[:10]
            more = "..." if len(clash_lines) > 10 else ""
            errors.append(
                f"{len(clash)} root name(s) already exist, so 'Root project already exists' "
                f"on line(s) {shown}{more}: {clash[:3]}")

        # any existing project or any row in the file can be a parent, not just roots
        known = {path_of(r) for r in exp} | {path_of(r) for r in rows}
        orphans = sorted({path_of(r).rsplit(" / ", 1)[0] for r in rows
                          if not is_root(r) and path_of(r).rsplit(" / ", 1)[0] not in known})
        if orphans:
            warnings.append(
                f"{len(orphans)} subproject parent(s) exist neither in the file nor in busybusy, "
                f"so they will be created implicitly: {orphans[:3]}")

    for i, r in enumerate(rows):
        v = (r.get("Radius") or "").strip()
        if not v:
            continue
        try:
            n = int(float(v))
        except ValueError:
            errors.append(f"line {i + 2}: Radius {v!r} is not a number")
            continue
        if n == 0:
            # whether the importer clamps 0 or treats it as no geofence is unverified
            warnings.append(f"line {i + 2}: Radius 0 is below the {RADIUS_FLOOR} ft floor; it may be "
                            "stored adjusted (unverified for 0) and read as drift on verification")
        elif not (RADIUS_FLOOR <= n <= RADIUS_CAP):
            clamped = min(max(n, RADIUS_FLOOR), RADIUS_CAP)
            warnings.append(f"line {i + 2}: Radius {n} will be stored as {clamped} "
                            "and read as drift on verification")

    slashed = sorted({path_of(r) for r in rows
                      if any("/" in (r.get(c) or "") for c in ["Project Name"] + LVL)})
    if slashed:
        warnings.append(f"{len(slashed)} name(s) contain '/', which is the path separator: "
                        f"{slashed[:3]}")

    nested = sum(1 for r in rows if not is_root(r))
    print(f"{a.import_csv}: {len(rows)} rows, {len(cols)} columns, "
          f"{len(rows) - nested} root / {nested} subproject")
    for e in errors:
        print(f"  FAIL  {e}")
    for w in warnings:
        print(f"  warn  {w}")
    if not errors:
        print("  ready to upload (advisories above)" if warnings else "  ready to upload")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
