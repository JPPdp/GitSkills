#!/usr/bin/env python3
"""FFH monthly revenue report from Sage Intacct (entity E16), as an Excel workbook. Read-only.

Rebuilds FFH accounting's monthly "Revenue to Date" report: GL 43000 (Broadband
income) by market (Intacct's project dimension = FFH project) and Class, for the
month, the same month a year earlier, the year to date and every year since
2021. Revenue types follow accounting's report:

  Class Fiber Bulk Residential / Fiber Residential -> HOA Agreement,
      Marketing Agreement or Joint Venture, by the project's category
  IP and DNS Services, Fees -> IP & Other Services
  Equipment Rental      -> Rented Equip -HOA / -MA
  Network Equipment     -> Purchased Equip -HOA / -MA
  BOB Costs for JVs     -> Joint Venture

Customers and passings aren't in Sage. They come from the BOB passing report
(Google Drive: "FFH Developments, Pipeline, Financial Statements.xlsx", tab
"FFH Passing Report"; download the .xlsx and pass it with --bob): passings =
Unit Count (contracted units), customers = Total Closings as of the month's end.
Each month is final on the 1st of the next. Map new projects in BOB_MARKET.
Or pass --counts (CSV: market, customers, passings; market is the Intacct
market ID such as "FFH WaxPool"). Without either, those columns stay empty.

Reads through intacct.py in this directory, so it needs a login that can read
E16: a personal sign-in instance (INTACCT_<SLUG>_AUTH=signin, `intacct.py
--instance <slug> login`); the InfoWest Web Services user only sees E19.

Examples:
  ffh_revenue_report.py 2026-10 --instance me -o "FFH Revenue 2026-10.xlsx"
  ffh_revenue_report.py 2026-10 --instance me --bob passing-report.xlsx -o out.xlsx
"""
from __future__ import annotations

import argparse
import calendar
import csv
import datetime as dt
import io
import os
import re
import subprocess
import sys
import zipfile
from collections import defaultdict
from xml.sax.saxutils import escape as _xml_escape

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST_YEAR = 2021
ACCOUNT = "43000"
ENTITY = "E16"

# Project category by Intacct market ID. Taken from FFH accounting's October 2026
# report; anything not listed is an HOA project. Add new Marketing or JV markets here.
MARKETING = {
    "FFH Arizona City", "FFH Canebrake P1", "FFH CordovaB2R", "FFH Gateway", "FFH Harveston",
    "FFH Hazelwood", "FFH HillsdeVillage1A", "FFH McLaughlinVlg", "FFH MountainBridgeN",
    "FFH MountainBridgeS", "FFH TrinityRanch",
}
JV = {"FFH CL LLC", "FFH CR LLC"}
# Markets reported on another market's line. Dunn4 and North Pointe are one phase billed
# separately; FFH accounting combines them (agreed with BoB, 2026-11-23). Second phases
# get their own lines.
ROLLUP = {"FFH Dunn Nrthpointe": "FFH Dunn4"}
LINE_NAME = {"FFH Dunn4": "Dunn 4 + North Pointe"}
# Accounting's year-to-date summary counts a JV's rented and purchased equipment under
# Marketing (CL) or HOA (CR), and a JV's IP services under IP & Other Services.
JV_RENTAL_SIDE = {"FFH CL LLC": "MA", "FFH CR LLC": "HOA"}

TYPES = ["HOA Agreement", "Marketing Agreement", "Purchased Equip -HOA", "Purchased Equip -MA",
         "Rented Equip -HOA", "Rented Equip -MA", "IP & Other Services", "Joint Venture"]
# Per-project table column groups: (heading, classes)
GROUPS = [("Fiber", ("Fiber Bulk Residential", "Fiber Residential")),
          ("IP & Other Services", ("IP and DNS Services", "Fees")),
          ("Equipment Rented", ("Equipment Rental",)),
          ("Equipment Purchased", ("Network Equipment",)),
          ("JV Costs", ("BOB Costs for JVs",))]
KNOWN_CLASSES = {c for _, cs in GROUPS for c in cs}


def category(market: str) -> str:
    if market in JV:
        return "JV"
    if market in MARKETING or market.startswith("FFH TrinityRanch"):
        return "Marketing"
    return "HOA"


def revenue_type(market: str, cls: str) -> str:
    cat = category(market)
    side = "MA" if cat == "Marketing" else "HOA"
    if cat == "JV":
        if cls == "Equipment Rental":
            return f"Rented Equip -{JV_RENTAL_SIDE.get(market, 'HOA')}"
        if cls == "Network Equipment":
            return f"Purchased Equip -{JV_RENTAL_SIDE.get(market, 'HOA')}"
        if cls in ("IP and DNS Services", "Fees"):
            return "IP & Other Services"
        return "Joint Venture"
    if cls in ("Fiber Bulk Residential", "Fiber Residential"):
        return "Marketing Agreement" if cat == "Marketing" else "HOA Agreement"
    if cls in ("IP and DNS Services", "Fees"):
        return "IP & Other Services"
    if cls == "Equipment Rental":
        return f"Rented Equip -{side}"
    if cls == "Network Equipment":
        return f"Purchased Equip -{side}"
    return "Other"


def fetch_lines(instance: str, start: str, end: str) -> list[dict]:
    cmd = [sys.executable, os.path.join(HERE, "intacct.py"), "--instance", instance, "--entity", ENTITY,
           "--csv", "gl-lines", "--start", start, "--end", end, "--account", ACCOUNT,
           "--fields", "dimensions.class.name,journalEntry.description", "--add", "--limit", "200000"]
    # Windows pipes default to the locale code page; force UTF-8 to match the decode below.
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env)
    if p.returncode != 0:
        sys.exit(f"intacct.py failed ({start}..{end}):\n{p.stderr.strip()}")
    if "raise --limit" in p.stderr:
        # gl-lines orders by date, so a cut-off pull drops the report month first.
        sys.exit(f"intacct.py stopped at the row limit ({start}..{end}); the report would be short:\n"
                 f"{p.stderr.strip()}")
    rows = list(csv.DictReader(io.StringIO(p.stdout)))
    for r in rows:
        amt = float(r["txnAmount"] or 0)
        r["net"] = amt if r["txnType"] == "credit" else -amt   # revenue: credits are positive
        mk = r.get("dimensions.project.id") or "(no market)"
        r["sage_market"] = mk
        r["market"] = ROLLUP.get(mk, mk)
        r["cls"] = r.get("dimensions.class.name") or "(no class)"
        r["date"] = r["entryDate"]
    return rows


def month_end(y: int, m: int) -> dt.date:
    return dt.date(y, m, calendar.monthrange(y, m)[1])


# ---------------------------------------------------------------- minimal xlsx writer (stdlib)
# Style ids: 0 plain, 1 bold, 2 money, 3 percent, 4 bold money, 5 title, 6 header (bold, wrap, fill)
STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0.00;[Red]-#,##0.00"/><numFmt numFmtId="165" formatCode="0.0%"/></numFmts>
<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="14"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFDDEBF7"/></patternFill></fill></fills>
<borders count="1"><border/></borders>
<cellStyleXfs count="1"><xf/></cellStyleXfs>
<cellXfs count="7">
<xf/>
<xf fontId="1" applyFont="1"/>
<xf numFmtId="164" applyNumberFormat="1"/>
<xf numFmtId="165" applyNumberFormat="1"/>
<xf numFmtId="164" fontId="1" applyNumberFormat="1" applyFont="1"/>
<xf fontId="2" applyFont="1"/>
<xf fontId="1" fillId="2" applyFont="1" applyFill="1" applyAlignment="1"><alignment wrapText="1" vertical="center"/></xf>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


_XML_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def escape(v: str) -> str:
    """XML-escape, dropping the control characters XML 1.0 forbids (Excel rejects them)."""
    return _xml_escape(_XML_BAD.sub("", v))


def col_name(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


class Sheet:
    def __init__(self, name: str):
        self.name = name[:31]
        self.rows: list[list] = []          # each cell: None | (value, style)
        self.widths: dict[int, float] = {}
        self.freeze: str | None = None

    def add(self, *cells, style: int = 0, money: bool = False):
        row = []
        for c in cells:
            if c is None or c == "":
                row.append(None)
            elif isinstance(c, tuple):
                row.append(c)
            elif isinstance(c, (int, float)):
                row.append((c, (4 if style == 1 else 2) if money else style))
            else:
                row.append((str(c), style))
        self.rows.append(row)

    def xml(self) -> str:
        out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
        if self.freeze:
            out.append(f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{int(self.freeze)}" '
                       f'topLeftCell="A{int(self.freeze) + 1}" activePane="bottomLeft" state="frozen"/>'
                       '</sheetView></sheetViews>')
        if self.widths:
            out.append("<cols>" + "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>'
                                          for i, w in sorted(self.widths.items())) + "</cols>")
        out.append("<sheetData>")
        for r, row in enumerate(self.rows, start=1):
            cells = []
            for c, cell in enumerate(row):
                if cell is None:
                    continue
                v, s = cell
                ref = f"{col_name(c)}{r}"
                st = f' s="{s}"' if s else ""
                if isinstance(v, (int, float)):
                    cells.append(f'<c r="{ref}"{st}><v>{round(v, 6)}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"{st}><is><t xml:space="preserve">{escape(v)}</t></is></c>')
            out.append(f'<row r="{r}">{"".join(cells)}</row>')
        out.append("</sheetData></worksheet>")
        return "".join(out)


def write_xlsx(path: str, sheets: list[Sheet]) -> None:
    ct = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>']
    ct += [f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
           for i in range(1, len(sheets) + 1)]
    ct.append("</Types>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="{escape(s.name)}" sheetId="{i}" r:id="rId{i}"/>' for i, s in enumerate(sheets, 1))
          + "</sheets></workbook>")
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
                        for i in range(1, len(sheets) + 1))
              + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
              '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "".join(ct))
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", STYLES)
        for i, s in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", s.xml())


# ---------------------------------------------------------------- report
def build(month: str, lines: list[dict], counts: dict[str, dict]) -> tuple[list[Sheet], list[str]]:
    y, m = map(int, month.split("-"))
    cur = (f"{y}-{m:02d}-01", month_end(y, m).isoformat())
    py = (f"{y - 1}-{m:02d}-01", month_end(y - 1, m).isoformat())
    pm_y, pm_m = (y, m - 1) if m > 1 else (y - 1, 12)
    prev = (f"{pm_y}-{pm_m:02d}-01", month_end(pm_y, pm_m).isoformat())
    ytd = (f"{y}-01-01", cur[1])
    label = dt.date(y, m, 1).strftime("%b %Y")
    label_py = dt.date(y - 1, m, 1).strftime("%b %Y")
    warnings = []

    def within(r, rng):
        return rng[0] <= r["date"] <= rng[1]

    names: dict[str, str] = {}
    by_proj = defaultdict(float)        # (market, group, period) -> net
    by_type = defaultdict(float)        # (type, period) -> net
    by_year = defaultdict(float)        # (type, year) -> net
    lifetime_proj = defaultdict(float)
    odd = defaultdict(float)
    for r in lines:
        mk, cls, net = r["market"], r["cls"], r["net"]
        if r["sage_market"] == mk:
            names[mk] = r.get("dimensions.project.name") or mk
        names.setdefault(mk, mk)
        if cls not in KNOWN_CLASSES:
            odd[(mk, cls)] += net
        group = next((g for g, cs in GROUPS if cls in cs), "Other")
        t = revenue_type(mk, cls)
        if t == "Other" and cls in KNOWN_CLASSES:
            odd[(mk, cls)] += net
        by_year[(t, r["date"][:4])] += net
        lifetime_proj[mk] += net
        for key, rng in (("cur", cur), ("py", py), ("prev", prev), ("ytd", ytd)):
            if within(r, rng):
                by_proj[(mk, group, key)] += net
                by_type[(t, key)] += net
    for mk in counts:
        names.setdefault(mk, mk[4:] if mk.startswith("FFH ") else mk)
    names.update({mk: n for mk, n in LINE_NAME.items() if mk in names})
    for (mk, cls), v in sorted(odd.items()):
        if abs(v) > 0.005:
            warnings.append(f"{mk}: class '{cls}' isn't mapped for this market "
                            f"({v:,.2f} all years; shown as Other)")

    rep = Sheet(f"Revenue {label}")
    rep.widths = {0: 26, 1: 30}
    for i in range(2, 22):
        rep.widths[i] = 13
    rep.add(f"FFH Revenue Overview: {label}", style=5)
    rep.add(f"Sage Intacct {ENTITY}, GL {ACCOUNT} Broadband income, posted entries as of "
            f"{dt.date.today().isoformat()}. Revenue = credits - debits.")
    rep.add()

    # Revenue type summary
    rep.add("Revenue Type", label, "% MoM", f"{y} YTD", f"Total {FIRST_YEAR}-{y}", style=6)
    tot = defaultdict(float)
    for t in TYPES + (["Other"] if any(k[0] == "Other" for k in by_year) else []):
        c, p, yt = by_type[(t, "cur")], by_type[(t, "prev")], by_type[(t, "ytd")]
        life = sum(v for (tt, _), v in by_year.items() if tt == t)
        pct = (c - p) / p if p else None
        rep.add(t, c, (pct, 3) if pct is not None else None, yt, life, money=True)
        for k, v in (("c", c), ("p", p), ("y", yt), ("l", life)):
            tot[k] += v
    rep.add("Total", tot["c"], ((tot["c"] - tot["p"]) / tot["p"], 3) if tot["p"] else None, tot["y"], tot["l"],
            style=1, money=True)
    rep.add()

    # Top 5 projects by fiber revenue YTD
    fiber_ytd = {mk: by_proj[(mk, "Fiber", "ytd")] for mk in names
                 if category(mk) != "JV" and mk != "(no market)" and abs(by_proj[(mk, "Fiber", "ytd")]) > 0.005}
    rep.add(f"Top 5 Projects, Fiber Revenue {y} YTD", style=1)
    rep.add("Rank", "Project", "Amount", style=6)
    for i, (mk, v) in enumerate(sorted(fiber_ytd.items(), key=lambda kv: -kv[1])[:5], 1):
        rep.add(i, names[mk], v, money=True)
        rep.rows[-1][0] = (i, 0)
    rep.add()

    # Per-project tables
    head = ["Market ID", "Project"]
    for g, _ in GROUPS:
        head += [f"{g} {label}", f"{g} {y} YTD", f"{g} {label_py}"]
    head += ["Customers", "Passings", "% Sold"]
    group_cols = len(GROUPS) * 3
    for cat, title in (("HOA", "HOA Agreements"), ("Marketing", "Marketing Agreements"), ("JV", "Joint Ventures")):
        mks = sorted((mk for mk in names if category(mk) == cat),
                     key=lambda mk: names[mk].lower())
        active = [mk for mk in mks if mk in counts or any(abs(by_proj[(mk, g, k)]) > 0.005
                                                          for g, _ in GROUPS for k in ("cur", "ytd", "py"))]
        rep.add(title, style=1)
        rep.add(*head, style=6)
        sums = [0.0] * group_cols
        cust_sum = pass_sum = 0
        for mk in active:
            vals = []
            for g, _ in GROUPS:
                vals += [by_proj[(mk, g, "cur")], by_proj[(mk, g, "ytd")], by_proj[(mk, g, "py")]]
            sums = [a + b for a, b in zip(sums, vals)]
            cnt = counts.get(mk, {})
            cu, pa = cnt.get("customers"), cnt.get("passings")
            cust_sum += cu or 0
            pass_sum += pa or 0
            sold = (cu / pa, 3) if cu is not None and pa else None
            rep.add(mk, names[mk], *[v if abs(v) > 0.005 else None for v in vals], cu, pa, sold, money=True)
            if cu is not None:
                rep.rows[-1][-3] = (cu, 0)
            if pa is not None:
                rep.rows[-1][-2] = (pa, 0)
        rep.add("Total", "", *sums, cust_sum or None, pass_sum or None,
                ((cust_sum / pass_sum), 3) if pass_sum else None, style=1, money=True)
        if cust_sum:
            rep.rows[-1][-3] = (cust_sum, 1)
        if pass_sum:
            rep.rows[-1][-2] = (pass_sum, 1)
        rep.add()

    # By year
    years = [str(yy) for yy in range(FIRST_YEAR, y + 1)]
    rep.add("Revenue Type by Year" + (f" ({y} through {label})" if m < 12 else ""), style=1)
    rep.add("Revenue Type", *years, "Total", style=6)
    col_tot = [0.0] * (len(years) + 1)
    for t in TYPES + (["Other"] if any(k[0] == "Other" for k in by_year) else []):
        vals = [by_year[(t, yy)] for yy in years]
        vals.append(sum(vals))
        col_tot = [a + b for a, b in zip(col_tot, vals)]
        rep.add(t, *vals, money=True)
    rep.add("Total", *col_tot, style=1, money=True)

    # GL detail sheets
    def detail(title: str, rng) -> Sheet:
        s = Sheet(title)
        s.widths = {0: 11, 1: 8, 2: 22, 3: 30, 4: 24, 5: 12, 6: 60}
        s.freeze = "1"
        s.add("Date", "Journal", "Market", "Project", "Class", "Net", "Description", style=6)
        for r in sorted((r for r in lines if within(r, rng)), key=lambda r: (r["date"], r["market"])):
            s.add(r["date"], r.get("journalEntry.glJournal.id", ""), r["sage_market"], names[r["market"]], r["cls"],
                  r["net"], r.get("description") or r.get("journalEntry.description", ""), money=True)
        return s

    return [rep, detail(f"GL {label}", cur), detail(f"GL {y} YTD", ytd)], warnings


def load_counts(path: str | None) -> dict[str, dict]:
    if not path:
        return {}
    out = {}
    # utf-8-sig: Excel's "CSV UTF-8" starts with a BOM that would otherwise hide the "market" header.
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        if "market" not in (rd.fieldnames or []):
            sys.exit(f"{path}: no 'market' column (expected market,customers,passings)")
        for n, r in enumerate(rd, 2):
            mk = (r.get("market") or "").strip()
            if mk:
                mk = ROLLUP.get(mk, mk)
                d = out.setdefault(mk, {})
                for k in ("customers", "passings"):
                    v = (r.get(k) or "").strip().replace(",", "")
                    if v:
                        try:
                            d[k] = d.get(k, 0) + int(float(v))
                        except ValueError:
                            sys.exit(f"{path} line {n}: {k} {r[k]!r} isn't a number")
    return out


# BOB passing report project (column "Project") -> Intacct market ID. None marks a known
# phase that has no Sage market yet; any other unlisted project is reported as a warning.
BOB_MARKET = {
    "Accolades at Ovation - 1": None, "Accolades at Ovation - 2": None,
    "Arborwood": "FFH Arborwood", "Arizona City": "FFH Arizona City",
    "Atlantis Pointe (Challenger)": "FFH Atlantis Pointe", "Avalon Woods": "FFH Avalon Woods",
    "Beacon Lake Phase 4B": "FFH Beacon Lake 4B", "Beacon Lake Phase 4C": "FFH Beacon Lake 4C",
    "Benton Grove - 1": "FFH BentonGrove", "Benton Grove - 2": "FFH BentonPonite B2R",
    "Boulevard Park Ashburn Station (Waxpool)": "FFH WaxPool",
    "Cedar Creek at Owens Road - 1": "FFH CedarCreek-Owens", "Cedar Creek at Owens Road - 2": "FFH CedarCreek-Owen2",
    "Cheswick South - 1": "FFH CheswickSouth", "Cheswick South - 2": "FFH CheswickSouth2",
    "Clearlake - Phase 1A": "FFH CL LLC", "Clearlake - Phase 1B": "FFH CL LLC",
    "Clearlake - Phase 2": "FFH CL LLC", "Clearlake - Phase 3": "FFH CL LLC",
    "Cordova - BTR": "FFH CordovaB2R", "Cordova - Phase 1": "FFH Cordova", "Cordova - Phase 2": "FFH Cordova2",
    "Cordova - Phase 3": "FFH Cordova3", "Cordova - Phase 4": "FFH Cordova4",
    "Cottages at Indian Trail": "FFH Cottage IndnTrl", "Country Club Reserve": "FFH CCReserve",
    "Country Walk": "FFH CountryWalk", "Creekside Manor": "FFH CreeksideManor", "Crossroads": "FFH CR LLC",
    "Dunn's Crossing 2": "FFH Dunn2", "Dunn's Crossing 3": "FFH Dunn3", "Dunn's Crossing 4": "FFH Dunn4",
    "East Quarter": "FFH EastQuarter", "Eden Town Square": "FFH EdenTown",
    "Everlake - Phase 1": "FFH Everlake", "Everlake - Phase 2": "FFH Everlake2", "Fairfax Landing": "FFH Fairfax",
    "Gateway": "FFH Gateway",
    "Groves at Olde Georgetown - 1A": "FFH OldGeoregetown1A", "Groves at Olde Georgetown - 1B": "FFH OldGeoregetown1B",
    "Hamlin Meadows - Phase 1": "FFH Hamlin Mdws", "Hamlin Meadows - Phase 2": None,
    "Hamlin Pointe (South Parcel)": "FFH HamlinPointeN", "Hamlin Ridge (North Parcel)": "FFH HamlinRidgeN",
    "Hartwood Landing - Phase 1": "FFH HartwoodLanding", "Hartwood Landing - Phase 2": "FFH HartwoodLanding2",
    "Harveston": "FFH Harveston", "Hazelwood": "FFH Hazelwood",
    "Hillside Village 1A": "FFH HillsdeVillage1A", "Hillside Village 1B": None,
    "Lakeside at Hamlin": "FFH LakesideHamlin", "McLaughlin Village": "FFH McLaughlinVlg",
    "Moore Farms": "FFH Moore Farms", "Mountain Bridge (North)": "FFH MountainBridgeN",
    "Mountain Bridge (South)": "FFH MountainBridgeS", "Mountain Brook Townhomes": "FFH MountainBrookTH",
    "Palms at Windermere": "FFH PalmsWindermere", "Parkview at Hamlin": "FFH ParkviewHamlin",
    "Potomac Station": "FFH PotomacStation", "Prairie Oaks": "FFH Prairie Oaks",
    "Reverie at Palm Coast - Phase 1": "FFH ReveriePalmCoast", "Reverie at Palm Coast - Phase 2": "FFH ReveriePalmCst2",
    "Saratoga Springs": None, "Saratoga Springs - Phase 1A": None, "Saratoga Springs - Phase 1B": None,
    "Saratoga Springs - Phase 4A": None, "Saratoga Springs - Phase 4B": None,
    "Sauls Ranch - Phase 1": "FFH Sauls Ranch 1", "Sauls Ranch - Phase 2": "FFH Sauls Ranch 2",
    "Sauls Ranch - Phase 3": "FFH Sauls Ranch 3",
    "Serenade at Ovation 1": "FFH Serenade", "Serenade at Ovation 2": "FFH Serenade2",
    "Trinity Ranch - Phase 1.1": "FFH TrinityRanch", "Trinity Ranch - Phase 1.2": "FFH TrinityRanch",
    "Trinity Ranch - Phase 1.3": "FFH TrinityRanch", "Whitson Woods": "FFH WhitsonWoods",
    "Wilford Preserve 2A": "FFH Wilford2A", "Wilford Preserve 2B": "FFH Wilford2B",
    "Wilford Preserve 3A": "FFH Wilford3A", "Wilford Preserve 3B": "FFH Wilford3B", "Wilford Preserve 4": None,
}
BOB_TAB = "FFH Passing Report"
BOB_CATEGORY = {"HOA": "HOA", "MRKT": "Marketing", "JV": "JV"}
_XNS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _xlsx_rows(path: str, tab: str) -> list[dict[int, str]]:
    """Cell values of one tab (matched with surrounding spaces ignored), as {column index: text} per row."""
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(path)
    strings = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{_XNS}si"):
            strings.append("".join(t.text or "" for t in si.iter(f"{_XNS}t")))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    target = None
    for sh in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{_XNS}sheet"):
        if sh.get("name", "").strip() == tab:
            target = rels[sh.get(f"{_RNS}id")].lstrip("/")
            target = target if target.startswith("xl/") else "xl/" + target
    if not target:
        sys.exit(f"{path}: no tab named {tab!r}")
    rows = []
    for row in ET.fromstring(z.read(target)).iter(f"{_XNS}row"):
        cells = {}
        n = 0
        for c in row.iter(f"{_XNS}c"):
            if c.get("r"):  # optional in OOXML; without it a cell is the one after the previous
                n = 0
                for ch in re.match(r"[A-Z]+", c.get("r")).group():
                    n = n * 26 + ord(ch) - 64
            else:
                n += 1
            v = c.find(f"{_XNS}v")
            if c.get("t") == "inlineStr":
                cells[n - 1] = "".join(t.text or "" for t in c.iter(f"{_XNS}t"))
            elif v is not None:
                cells[n - 1] = strings[int(v.text)] if c.get("t") == "s" else (v.text or "")
        rows.append(cells)
    return rows


def load_bob(path: str, month: str) -> tuple[dict[str, dict], list[str]]:
    """Customers and passings from the BOB passing report (.xlsx), as of the end of `month`.

    Passings = Unit Count; customers = Total Closings less closings entered for months
    after `month` (each year adds dated month columns; older years are hidden, not removed).
    """
    def num(s):
        try:
            return float(s)
        except (TypeError, ValueError):
            return None

    rows = _xlsx_rows(path, BOB_TAB)
    hdr_i = next((i for i, r in enumerate(rows) if (r.get(0) or "").strip() == "Project"), None)
    if hdr_i is None:
        sys.exit(f"{path}: no 'Project' header row on {BOB_TAB!r}")
    hdr = {v.strip(): k for k, v in rows[hdr_i].items() if isinstance(v, str)}
    try:
        c_type, c_units, c_total = hdr["Agreement Type"], hdr["Unit Count"], hdr["Total Closings"]
    except KeyError as e:
        sys.exit(f"{path}: column {e} not found on {BOB_TAB!r}")
    y, m = map(int, month.split("-"))
    cutoff = month_end(y, m)
    epoch = dt.date(1899, 12, 30)
    date_row = rows[hdr_i - 1] if hdr_i > 0 else {}
    dates = sorted((k, epoch + dt.timedelta(days=int(num(v))))
                   for k, v in date_row.items() if num(v) and 30000 < num(v) < 80000)
    last_col = max(rows[hdr_i]) + 1
    later = []  # closings columns of months after the report month
    seen_month = False
    for j, (k, d) in enumerate(dates):
        end = dates[j + 1][0] if j + 1 < len(dates) else last_col
        col = next((c for c in range(k, end) if (rows[hdr_i].get(c) or "").strip() == "Closings"), None)
        if (d.year, d.month) == (y, m):
            seen_month = True
        elif d > cutoff and col is not None:
            later.append(col)
    warnings = [] if seen_month else [f"BOB passing report has no column for {month}; customers are its current totals"]
    out: dict[str, dict] = {}
    for r in rows[hdr_i + 1:]:
        name = (r.get(0) or "").strip()
        if not name or name.upper() == "TOTALS":
            continue
        if name not in BOB_MARKET:
            warnings.append(f"BOB passing report project {name!r} isn't mapped to a Sage market (BOB_MARKET)")
            continue
        mk = BOB_MARKET[name]
        if not mk:
            continue
        mk = ROLLUP.get(mk, mk)
        bob_cat = BOB_CATEGORY.get((r.get(c_type) or "").strip())
        if bob_cat and bob_cat != category(mk):
            warnings.append(f"{name}: BOB report says {bob_cat}, this script treats {mk} as {category(mk)}")
        d = out.setdefault(mk, {"customers": 0, "passings": 0})
        d["passings"] += int(num(r.get(c_units)) or 0)
        d["customers"] += int((num(r.get(c_total)) or 0) - sum(num(r.get(c)) or 0 for c in later))
    return out, warnings


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("month", help="YYYY-MM")
    ap.add_argument("--instance", required=True, help="intacct.py instance that can read E16 (a personal sign-in)")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--bob", help="BOB passing report .xlsx (FFH Developments, Pipeline, Financial Statements)")
    src.add_argument("--counts", help="CSV: market,customers,passings")
    ap.add_argument("-o", "--output", help="output .xlsx (default: FFH Revenue YYYY-MM.xlsx)")
    a = ap.parse_args()
    try:
        y, m = map(int, a.month.split("-"))
        dt.date(y, m, 1)
    except ValueError:
        sys.exit("month must be YYYY-MM")
    out = a.output or f"FFH Revenue {a.month}.xlsx"
    print(f"reading GL {ACCOUNT} lines {FIRST_YEAR}-01-01..{month_end(y, m)} from {ENTITY}...", file=sys.stderr)
    lines = fetch_lines(a.instance, f"{FIRST_YEAR}-01-01", month_end(y, m).isoformat())
    count_warnings: list[str] = []
    if a.bob:
        counts, count_warnings = load_bob(a.bob, a.month)
    else:
        counts = load_counts(a.counts)
    sheets, warnings = build(a.month, lines, counts)
    write_xlsx(out, sheets)
    for w in count_warnings + warnings:
        print("warning:", w, file=sys.stderr)
    print(f"{len(lines)} lines -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
