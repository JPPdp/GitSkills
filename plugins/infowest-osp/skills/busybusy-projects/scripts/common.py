"""Shared CSV handling for busybusy project files.

busybusy has three CSV shapes and they are easy to confuse:
  * project export     - Project Name + Project Name Lvl 2..7, plus Created On/Last Edited
  * create-import      - the same minus those two columns
  * re-import download - DATA KEY + a read-only Path + a single Project Name

A project's identity in busybusy is its name path, not its Project Number (numbers
are duplicated freely across the account), so everything here keys on the path.
"""
import csv

LVL = [f"Project Name Lvl {i}" for i in range(2, 8)]
EXPORT_ONLY = ["Created On", "Last Edited"]
RADIUS_FLOOR, RADIUS_CAP = 100, 4000


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def shape(rows):
    """Which of the three shapes this file is."""
    if not rows:
        return "empty"
    cols = rows[0].keys()
    if "DATA KEY" in cols:
        return "reimport"
    if any(c in cols for c in EXPORT_ONLY):
        return "export"
    return "import"


def path_of(row):
    """The project's full name path, e.g. 'A9-002 Kayenta West / Admin'."""
    # Re-import: Path shows 'Parent / Child' per SKILL.md; that it is blank on roots
    # (hence the Project Name fallback) is unverified against a real download.
    if "Path" in row:                       # re-import download
        p = (row.get("Path") or "").strip()
        return p if p else (row.get("Project Name") or "").strip()
    parts = [(row.get("Project Name") or "").strip()]
    parts += [(row.get(c) or "").strip() for c in LVL if (row.get(c) or "").strip()]
    return " / ".join(p for p in parts if p)


def is_root(row):
    if "Path" in row:
        return not (row.get("Path") or "").strip()
    return not any((row.get(c) or "").strip() for c in LVL)


def norm(field, value):
    """Compare-safe value. Coordinates are re-formatted because busybusy trims
    trailing zeros, which would otherwise read as drift."""
    v = (value or "").strip()
    if field in ("Latitude", "Longitude") and v:
        try:
            return f"{float(v):.6f}"
        except ValueError:
            return v
    return v
