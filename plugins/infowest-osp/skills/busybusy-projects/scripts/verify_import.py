"""Compare what you uploaded against what busybusy actually stored.

    python verify_import.py my_import.csv busybusy-project-export-....csv

Always run this after an upload, especially a failed one: busybusy commits the rows
that did not error while reporting a wholesale failure, so a fresh download is the
only reliable way to know the state. Matches on the project name path, since that is
busybusy's identity for a project. Also lists projects under the roots you sent that
your file did not contain.
"""
import argparse
import sys

from common import load, norm, path_of

FIELDS = ["Project Number", "Customer", "Address 1", "Address 2", "City", "State",
          "Postal Code", "Phone", "Group Name", "Latitude", "Longitude", "Reminders",
          "Radius", "Additional Information", "Onsite Verification",
          "Onsite Verification Include Subprojects"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("import_csv")
    ap.add_argument("export_csv",
                    help="project export or re-import download taken AFTER the upload")
    a = ap.parse_args()

    sent_rows, got_rows = load(a.import_csv), load(a.export_csv)
    sent = {path_of(r): r for r in sent_rows}
    got = {path_of(r): r for r in got_rows}
    # a download with other column names would otherwise compare nothing and read as clean
    sent_cols = set(sent_rows[0]) if sent_rows else set()
    got_cols = set(got_rows[0]) if got_rows else set()
    compared = [f for f in FIELDS if f in sent_cols and f in got_cols]
    uncompared = [f for f in FIELDS if f in sent_cols and f not in got_cols]

    missing = sorted(set(sent) - set(got))
    landed = sorted(set(sent) & set(got))
    # e.g. parents created implicitly, or a stray earlier upload under the same root
    roots = {p.split(" / ")[0] for p in sent}
    extra = sorted(p for p in set(got) - set(sent) if p.split(" / ")[0] in roots)

    drift = []
    for p in landed:
        for f in compared:
            s, g = norm(f, sent[p][f]), norm(f, got[p][f])
            if s != g:
                drift.append((p, f, s, g))

    print(f"sent {len(sent)} rows | present in busybusy {len(landed)} | missing {len(missing)} "
          f"| unexpected {len(extra)}")
    print(f"fields compared ({len(compared)}): {', '.join(compared) or 'none'}")
    if uncompared:
        print(f"warning: {len(uncompared)} field(s) in your file are not in the download, so not "
              f"compared: {', '.join(uncompared)}", file=sys.stderr)

    if missing:
        print(f"\nnot in busybusy ({len(missing)}):")
        for p in missing[:20]:
            print(f"  {p}")
        if len(missing) > 20:
            print(f"  ... and {len(missing) - 20} more")

    if extra:
        print(f"\nin busybusy under the roots you sent, but not in your file ({len(extra)}):")
        for p in extra[:20]:
            print(f"  {p}")
        if len(extra) > 20:
            print(f"  ... and {len(extra) - 20} more")
        print("\n  Projects that already existed under those roots also show here; "
              "check before deleting anything.")

    if drift:
        print(f"\nfields busybusy stored differently ({len(drift)}):")
        for p, f, s, g in drift[:30]:
            print(f"  {p}")
            print(f"      {f}: sent {s!r} -> stored {g!r}")
        if len(drift) > 30:
            print(f"  ... and {len(drift) - 30} more")
        print("\n  Radius differences are usually the 100-4000 ft clamp, not a real problem.")

    blind = bool(uncompared) and not compared
    if blind:
        print("\nno fields compared: is the second file a project export taken after the upload?")
    if not missing and not drift and not blind:
        print(f"\nevery row landed with no field drift across {len(compared)} field(s)")
    elif missing:
        print(f"\nre-upload only the {len(missing)} missing row(s); the rest are already in.")

    # extra doesn't fail the run: it can't tell pre-existing projects from new strays
    return 1 if (missing or drift or blind) else 0


if __name__ == "__main__":
    sys.exit(main())
