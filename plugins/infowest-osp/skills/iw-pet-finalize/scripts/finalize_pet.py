"""finalize_pet.py: turn a Vetro Plan Estimate into a finished InfoWest PET with labor hours.

What it does to the Plan Estimate sheet
  1. Finishes the cost summary the way the posting rules require: inserts "Admin & PM Costs" (15% of the
     subtotal) above the contingency row and raises the contingency from 10% to 20% (the BEAD design-package PET layout). Skipped if the PET is
     already finished.
  2. Adds a "Labor Hours" sheet: one row per Vetro labor template with crew, crew-hours per unit, crew size
     and the basis note, stamped with the Labor Estimator version it came from (labor_hours_rates.json).
  3. Adds Crew / Crew-hrs / Person-hrs / $ per person-hr / Rate key / Hours basis columns (J:O) to every
     labor line, as INDEX/MATCH formulas against the Labor Hours sheet, so a hand-edited quantity or a
     copied row keeps correct hours. A priced line with no hours shows "$ with no hours" in M. Subtotal
     and Total Labor rows get hour sums.
  4. Adds a "Labor Hours by Crew" block (J2:O11) beside the cost summary: Construction, Drill, Splicers,
     Installers, Contractor, "Labor $ with no hours" (in-house lines priced but not hoursed, with the NO
     RATE count); crew-hrs, person-hrs, crew-days (8 h), labor $ (crew rows: lines with hours only) and
     the implied $ per person-hr; raw total and total with 20% contingency. J1 carries the rates version.
  5. Recalculates through LibreOffice when it is installed, so the saved file carries values (finance
     reads PETs without opening Excel). --no-recalc skips that; then open in Excel and save once.
     LibreOffice runs through scripts/office/soffice.py (a copy of the iw-docx helper: private profile, so it
     works while LibreOffice is already open).

Usage
  python finalize_pet.py <plan_id | raw_export.xlsx> [--out FILE] [--no-recalc]
  python finalize_pet.py --check <pet.xlsx>        # verify finished + hours block; exit 1 on a miss

A plan id needs VETRO_API_TOKEN (environment or ~/.config/infowest/.env). Read-only against Vetro.
Rates: labor_hours_rates.json next to this script, generated from the Labor Estimator by the engineering
manager outside this repo; don't hand-edit it.
"""
import argparse
import copy
import datetime
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)   # python -I leaves the script dir off sys.path
from office.soffice import run_soffice  # noqa: E402

RATES = os.path.join(HERE, "labor_hours_rates.json")
PE, LH = "Plan Estimate", "Labor Hours"
CREWS = ["Construction", "Drill", "Splicers", "Installers"]   # summary rows; "Construction*" also catches 1-man
# Per-each drop-run lines. Since 2026-12-14 each drop alongside Install Standard carries its own drop-run hours
# (rates file); --drop-exception-hours adds extra hours on top for abnormally long or odd drops.
DROP_RUN_KEYS = ("Underground Drop Run CPC", "Aerial Fiber Drop Run CPC", "Optitap Drop Run CPC")
COL = {"crew": "J", "chrs": "K", "phrs": "L", "rate": "M", "key": "N", "basis": "O"}
REF = re.compile(r"(?<![A-Za-z0-9_!'.])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![0-9A-Za-z_(])")
HDR_FILL = PatternFill("solid", fgColor="3C78D8")
SUM_FILL = PatternFill("solid", fgColor="E8EEF9")
GREY = Font(color="808080", size=9)


def norm(s):
    return " ".join(str(s).split())


def trim(s):
    """Excel TRIM(): strip and collapse runs of ASCII spaces only, so Python keys match the sheet's MATCH."""
    return " ".join(p for p in str(s).split(" ") if p)


# ---------------------------------------------------------------- fetch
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


def _get(url, timeout=180):
    """S3 GET; a not-yet-written object (403/404) reads as empty so the caller keeps polling."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return b""
        raise


def fetch_plan(plan_id, out_dir):
    _load_infowest_env()
    token = os.environ.get("VETRO_API_TOKEN") or sys.exit("VETRO_API_TOKEN is not set")
    url = f"https://fibermap.vetro.io/v2/reports/plan-estimate/{plan_id}"
    data = json.dumps({"report_title": f"PET plan {plan_id}", "email_notify": False}).encode()
    for attempt in range(4):
        req = urllib.request.Request(url, data=data, method="POST",
                                     headers={"token": token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                s3 = json.load(r)["result"]["url"]
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = e.headers.get("Retry-After", "")
                time.sleep(int(wait) if wait.isdigit() else 10 * (attempt + 1)); continue
            sys.exit(f"plan {plan_id}: Vetro answered HTTP {e.code} {e.reason}")
        body = b""
        for _ in range(12):  # big plans: the zip lands on S3 a little after the API answers
            body = _get(s3)
            if body[:2] == b"PK": break
            time.sleep(15)
        if body[:2] != b"PK":
            sys.exit(f"plan {plan_id}: the report zip wasn't ready after 3 minutes; run it again in a few minutes")
        z = zipfile.ZipFile(io.BytesIO(body))
        names = [n for n in z.namelist() if n.lower().endswith(".xlsx")]
        if not names:
            sys.exit(f"plan {plan_id}: the report zip has no xlsx in it")
        name = names[0]
        path = os.path.join(out_dir, os.path.basename(name))
        with open(path, "wb") as f:
            f.write(z.read(name))
        return path
    sys.exit(f"plan {plan_id}: still rate-limited after 4 tries")


# ---------------------------------------------------------------- finish (Admin & PM + 20%)
def shift_formula(f, at, by=1):
    def sub(m):
        r = int(m.group(4))
        return f"{m.group(1)}{m.group(2)}{m.group(3)}{r + by if r >= at else r}"
    return REF.sub(sub, f)


def is_finished(ws):
    return any("admin" in str(ws.cell(r, 5).value or "").lower() for r in range(4, 12))


def finish(ws):
    """Insert Admin & PM at row 7, contingency 20% at row 8, total at row 9 (BEAD design-package PET layout)."""
    at = 7
    if "contingency" not in str(ws["E7"].value or "").lower():
        sys.exit(f"Plan Estimate E7 is {ws['E7'].value!r}, not the 10% Contingency row: the Vetro layout changed, "
                 "so finish this PET by hand and tell the engineering manager")
    heights = {r: d.height for r, d in ws.row_dimensions.items() if r >= at and d.height is not None}
    merged = [str(r) for r in ws.merged_cells.ranges]
    for r in merged:
        ws.unmerge_cells(r)
    ws.insert_rows(at)
    for r in heights:   # openpyxl's insert_rows leaves row heights where they were
        ws.row_dimensions[r].height = None
    for r, ht in heights.items():
        ws.row_dimensions[r + 1].height = ht
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                c.value = shift_formula(c.value, at)
    for r in merged:
        a, b = r.split(":")
        ws.merge_cells(f"{shift_formula(a, at)}:{shift_formula(b, at)}")
    for col in range(1, ws.max_column + 1):
        ws.cell(at, col)._style = copy.copy(ws.cell(at + 1, col)._style)
    ws.row_dimensions[at].height = heights.get(at)
    ws["E7"], ws["F7"], ws["G7"], ws["H7"] = "Admin & PM Costs", "=F6*0.15", "=G6*0.15", "=H6*0.15"
    ws["E8"], ws["F8"], ws["G8"], ws["H8"] = "20% Contingency", "=F6/5", "=G6/5", "=H6/5"
    ws["E9"], ws["F9"] = "Total with Contingency", "=SUM(F6:F8)"
    ws["G9"], ws["H9"] = '=IFERROR(SUM(G6:G8), "N/A")', '=IFERROR(SUM(H6:H8), "N/A")'


# ---------------------------------------------------------------- labor section layout
def labor_layout(ws):
    """-> dict(header, lines, subtotals, total, end): row numbers of the Labor table."""
    sec, lay = None, {"header": None, "lines": [], "subtotals": [], "total": None}
    for r in range(1, ws.max_row + 1):
        b, f, g = ws.cell(r, 2).value, ws.cell(r, 6).value, ws.cell(r, 7).value
        if b == "Labor" and lay["header"] is None and sec is None:
            sec = "Labor"; continue
        if sec != "Labor":
            continue
        if b == "Materials":
            break
        if b == "Item Type":
            if lay["header"] is None:   # a repeated group header must not move the summary ranges
                lay["header"] = r
        elif str(f).strip() == "Subtotal:":
            lay["subtotals"].append(r)
        elif str(f).strip() == "Total Labor Cost:":
            lay["total"] = r
        elif b not in (None, "") and isinstance(g, (int, float)):
            lay["lines"].append(r)
    if not lay["header"] or not lay["total"]:
        sys.exit("could not find the Labor table (Item Type header / Total Labor Cost row) on the Plan Estimate sheet")
    return lay


def rate_key(rates, tid, desc, uom, price):
    """Which Labor Hours row a PET line uses: by template id for labels Vetro uses twice (the export only
    tells the twins apart with a " (1)" suffix), else the Q4 label, or its '[legacy]' twin for legacy lines."""
    by_id = rates.get("id_keys", {}).get(str(tid).strip().split(".")[0] if tid is not None else "")
    if by_id:
        return by_id
    key = trim(desc)
    suf = rates["legacy_suffix"]
    if key in rates["legacy_per_foot"] and str(uom).lower().startswith("f"):
        return key + suf
    lp = rates["legacy_same_name_prices"].get(key)
    if lp is not None and isinstance(price, (int, float)) and abs(price - lp) < 0.005:
        return key + suf
    return key


# ---------------------------------------------------------------- hours block
def write_rates_sheet(wb, rates):
    if LH in wb.sheetnames:
        del wb[LH]
    ws = wb.create_sheet(LH)
    ws["A1"] = "Labor hours per unit, by Vetro labor template"; ws["A1"].font = Font(bold=True, size=12)
    ws["A2"], ws["B2"] = "Rates version", rates["version"]
    ws["A3"], ws["B3"] = "Source", ("InfoWest Vetro Labor Estimator. On 2026 Q4 Labor lines these are the hours the template $ "
                                   "are built from. On legacy (pre-2026) lines the $ come from the old template price and the "
                                   "hours from the 2026 estimator: two models, so their $ / person-hr will not match the Q4 rates.")
    ws["A4"], ws["B4"] = "How to read", ("Crew-hrs = PET quantity x crew-hrs/unit. Person-hrs = crew-hrs x crew size. "
                                         "No contingency. Legacy rows map pre-2026 templates onto the current lines; "
                                         "lines Vetro labels twice (pull fiber, fiber blower) and the per-foot drop-duct lines are keyed on the template id.")
    hdr = ["Vetro label", "Crew", "Unit", "Crew-hrs / unit", "Crew size", "Confidence", "Basis", "Source"]
    for i, h in enumerate(hdr, 1):
        c = ws.cell(6, i, h); c.font = Font(bold=True, color="FFFFFF"); c.fill = HDR_FILL
    order = {"exception": -1, "estimator": 0, "alias": 1, "vetro-only": 2, "legacy": 3}
    r = 7
    for label, v in sorted(rates["rows"].items(), key=lambda kv: (order[kv[1]["source"]], kv[0].lower())):
        crew = v["crew"] if v["hrs"] is not None else f"NO RATE ({v['crew']})"
        for i, val in enumerate([label, crew, v["unit"], v["hrs"], v["size"], v["conf"], v["note"], v["source"]], 1):
            ws.cell(r, i, val)
        ws.cell(r, 4).number_format = "0.0000"
        r += 1
    for col, w in zip("ABCDEFGH", (52, 24, 7, 15, 9, 14, 90, 10)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A7"
    return r - 1


def add_hours(wb, rates):
    ws = wb[PE]
    lay = labor_layout(ws)
    h, total = lay["header"], lay["total"]
    rng = lambda col: f"${col}${h}:${col}${total}"   # bounded ranges: no circular reference with the summary block
    lh = lambda col: f"'{LH}'!${col}:${col}"
    m = lambda r: f"MATCH($N{r},{lh('A')},0)"

    # header cells J:O, styled like the Vetro header. Hours are 0 (never blank) on a line with no rate, so
    # the $-with-no-hours sums and the implied $/person-hr can test them.
    for col, text in zip("JKLMNO", ("Crew", "Crew-hrs", "Person-hrs", "$ / person-hr", "Rate key", "Confidence | hours basis")):
        c = ws[f"{col}{h}"]; c.value = text; c._style = copy.copy(ws[f"G{h}"]._style)
    keys = []
    for r in lay["lines"]:
        key = rate_key(rates, ws.cell(r, 3).value, ws.cell(r, 4).value, ws.cell(r, 5).value, ws.cell(r, 6).value)
        keys.append(key)
        literal = key.endswith(rates["legacy_suffix"]) or key in rates.get("id_keys", {}).values()
        ws[f"N{r}"] = key if literal else f"=TRIM($D{r})"
        ws[f"J{r}"] = f'=IFERROR(INDEX({lh("B")},{m(r)}),"NO RATE")'
        ws[f"K{r}"] = f'=IFERROR($G{r}*INDEX({lh("D")},{m(r)}),0)'
        ws[f"L{r}"] = f'=IFERROR(K{r}*INDEX({lh("E")},{m(r)}),0)'
        ws[f"M{r}"] = f'=IF(N(L{r})>0,H{r}/L{r},IF(N(H{r})>0,"$ with no hours",""))'
        ws[f"O{r}"] = f'=IFERROR(INDEX({lh("F")},{m(r)})&" | "&INDEX({lh("G")},{m(r)}),"no hours rate for this label")'
        for col in "JKLMNO":
            ws[f"{col}{r}"]._style = copy.copy(ws[f"G{r}"]._style)
        ws[f"K{r}"].number_format = ws[f"L{r}"].number_format = "#,##0.0"
        ws[f"M{r}"].number_format = "#,##0.00"
        ws[f"N{r}"].font = ws[f"O{r}"].font = GREY
        ws[f"O{r}"].alignment = Alignment(wrap_text=False)
    # block subtotals and the labor total: sums of the line rows only (no double count)
    blocks, start = [], h + 1
    for s in lay["subtotals"]:
        rows = [r for r in lay["lines"] if start <= r < s]
        blocks.append((s, rows)); start = s + 1
    for s, rows in blocks:
        for col in "KL":   # a range, so a row a designer inserts inside the block is counted too
            ws[f"{col}{s}"] = f"=SUM({col}{rows[0]}:{col}{rows[-1]})" if rows else 0
            ws[f"{col}{s}"]._style = copy.copy(ws[f"H{s}"]._style); ws[f"{col}{s}"].number_format = "#,##0.0"
        ws[f"J{s}"] = "Subtotal hrs:"; ws[f"J{s}"]._style = copy.copy(ws[f"F{s}"]._style)
    loose = [r for r in lay["lines"] if r >= start]   # lines after the last subtotal (unusual layout)
    for col in "KL":
        terms = [f"{col}{s}" for s, _ in blocks] + [f"{col}{r}" for r in loose]
        ws[f"{col}{total}"] = "=SUM(" + ",".join(terms) + ")" if terms else 0
        ws[f"{col}{total}"]._style = copy.copy(ws[f"H{total}"]._style); ws[f"{col}{total}"].number_format = "#,##0.0"
    ws[f"J{total}"] = "Total labor hrs:"; ws[f"J{total}"]._style = copy.copy(ws[f"F{total}"]._style)

    # summary block J1:O11 beside the cost summary. Labor $ on a crew row counts only lines that carry hours,
    # so the implied $/person-hr is honest; $ on lines with 0 hours is shown on its own row (row 9), and
    # contractor lines (crew "Contractor*", 0 in-house hours by definition) get their own row (row 8).
    rows_ci = {k.lower(): v for k, v in rates["rows"].items()}
    legacy_n = sum(k.endswith(rates["legacy_suffix"]) or rows_ci.get(k.lower(), {}).get("source") == "legacy" for k in keys)
    basis = (f"{legacy_n} of {len(keys)} labor lines are on legacy templates: their $ come from the old template price, "
             "their hours from the 2026 estimator, so $ / person-hr will not match the Q4 rates" if legacy_n else
             "all labor lines on 2026 Q4 Labor templates: hours and $ from the same estimator rates")
    exc = [k for k, v in rates["rows"].items() if v.get("source") == "exception"]
    if exc:
        basis += f". Drop-run exception declared on {', '.join(exc)} (see the Labor Hours sheet)"
    ws["J1"] = f"Labor hours: {rates['version']}. {basis}."; ws["J1"].font = GREY
    ws["J2"] = "Labor Hours by Crew"; ws["J2"]._style = copy.copy(ws["B2"]._style)
    for col, text in zip("JKLMNO", ("Crew", "Crew-hrs", "Person-hrs", "Crew-days (8 h)", "Labor $", "$ / person-hr")):
        ws[f"{col}3"] = text; ws[f"{col}3"]._style = copy.copy(ws["E3"]._style)
    for i, crew in enumerate(CREWS):
        r = 4 + i
        ws[f"J{r}"] = crew
        ws[f"K{r}"] = f'=SUMIF({rng("J")},"{crew}*",{rng("K")})'
        ws[f"L{r}"] = f'=SUMIF({rng("J")},"{crew}*",{rng("L")})'
        ws[f"M{r}"] = f"=K{r}/8"
        ws[f"N{r}"] = f'=SUMIFS({rng("H")},{rng("J")},"{crew}*",{rng("K")},">0")'
        ws[f"O{r}"] = f'=IFERROR(N{r}/L{r},"")'
    ws["J8"] = "Contractor (no in-house hours)"
    ws["K8"], ws["L8"], ws["M8"] = f'=SUMIF({rng("J")},"Contractor*",{rng("K")})', f'=SUMIF({rng("J")},"Contractor*",{rng("L")})', "=K8/8"
    ws["N8"], ws["O8"] = f'=SUMIF({rng("J")},"Contractor*",{rng("H")})', ""
    ws["J9"] = f'="Labor $ with no hours ("&COUNTIF({rng("J")},"NO RATE*")&" NO RATE lines)"'
    ws["K9"], ws["L9"], ws["M9"] = "=K10-SUM(K4:K8)", "=L10-SUM(L4:L8)", "=K9/8"   # any hours not in a row above
    ws["N9"] = f'=SUMIFS({rng("H")},{rng("N")},"?*",{rng("K")},0,{rng("J")},"<>Contractor*")'
    ws["O9"] = ""
    ws["J10"] = "Total (no contingency)"
    ws["K10"], ws["L10"] = f"=$K${total}", f"=$L${total}"   # the Labor table's own total row (no double count)
    ws["M10"], ws["N10"], ws["O10"] = "=K10/8", f"=$H${total}", '=IFERROR(N10/L10,"")'
    ws["J11"] = "With 20% contingency"
    ws["K11"], ws["L11"], ws["M11"], ws["N11"], ws["O11"] = "=K10*1.2", "=L10*1.2", "=K11/8", "=N10*1.2", "=O10"
    for r in range(4, 12):
        for col in "JKLMNO":
            ws[f"{col}{r}"]._style = copy.copy(ws[f"{'E' if col == 'J' else 'F'}{min(r, 9)}"]._style)
            if col in "KLM":
                ws[f"{col}{r}"].number_format = "#,##0.0"
            elif col in "NO":
                ws[f"{col}{r}"].number_format = "#,##0.00"
        if r in (10, 11):
            for col in "JKLMNO":
                ws[f"{col}{r}"].font = Font(bold=True)
    for col, w in zip("JKLMNO", (34, 12, 12, 13, 14, 48)):
        ws.column_dimensions[col].width = w
    ws.column_dimensions["I"].width = 3
    return lay, keys


def recalc(path):
    """Round-trip through LibreOffice so formulas carry cached values. False (with a hint) when it can't."""
    hint = "open the file in Excel and save once so the values calculate."
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        try:
            run_soffice(["--headless", "--calc", "--convert-to", "xlsx", "--outdir", tmp, path],
                        capture_output=True, timeout=300)
        except RuntimeError:
            print("LibreOffice not found: " + hint)
            return False
        converted = os.path.join(tmp, os.path.basename(path))
        if not os.path.isfile(converted):
            print("LibreOffice did not recalculate the file: " + hint)
            return False
        shutil.move(converted, path)
    return True


# ---------------------------------------------------------------- check
def sl_hint(wb):
    """Service Location material lines on the Plan Estimate, by description: a hint for the passings
    (residential ONTs are U4XG, commercial 1100G), not the answer. Midmile PETs count only new homes."""
    ws, sec, counts = wb[PE], None, {}
    for r in range(1, ws.max_row + 1):
        b = ws.cell(r, 2).value
        if b == "Materials": sec = "M"
        if sec == "M" and b == "Service Location" and isinstance(ws.cell(r, 7).value, (int, float)):
            counts[norm(ws.cell(r, 4).value)] = counts.get(norm(ws.cell(r, 4).value), 0) + ws.cell(r, 7).value
    if not counts:
        return "service-location materials: none on this PET"
    return "service-location materials (passings hint): " + "; ".join(f"{v:g} x {k}" for k, v in counts.items())


def check(path, rates):
    """Print PASS/FAIL lines for the posting rules this tool covers. Returns the number of failures."""
    fails = 0
    def res(ok, what, warn=False):
        nonlocal fails
        tag = "PASS" if ok else ("WARN" if warn else "FAIL")
        if not ok and not warn: fails += 1
        print(f"  {tag}  {what}")
    wf = openpyxl.load_workbook(path)
    wv = openpyxl.load_workbook(path, data_only=True)
    print(f"check: {path}")
    if PE not in wf.sheetnames:
        res(False, "has a Plan Estimate sheet"); return fails
    ws, wsv = wf[PE], wv[PE]
    res(str(ws["E7"].value).strip() == "Admin & PM Costs" and "0.15" in str(ws["F7"].value), "Admin & PM Costs row (15%) at E7")
    res("20%" in str(ws["E8"].value) and re.search(r"/5|\*0\.2", str(ws["F8"].value)) is not None, "20% Contingency row at E8")
    res(isinstance(wsv["F9"].value, (int, float)), "values calculated (F9 total has a cached value)")
    res_, bus = wsv["C4"].value or 0, wsv["C5"].value or 0
    res(bool(res_ or bus), f"passings filled (C4 residential {res_}, C5 business {bus}); 0/0 is right only for a midmile that passes nothing", warn=True)
    print("  " + sl_hint(wf))
    if LH not in wf.sheetnames:
        res(False, "Labor Hours sheet present"); return fails
    res(True, "Labor Hours sheet present")
    ver = wf[LH]["B2"].value
    res(ver == rates["version"], f"rates version current ({ver})", warn=True)
    res(ws["J2"].value == "Labor Hours by Crew", "Labor Hours by Crew block at J2")
    lhs = wf[LH]
    exc = [lhs.cell(r, 1).value for r in range(7, lhs.max_row + 1) if lhs.cell(r, 8).value == "exception"]
    if exc:
        print(f"  note  drop-run exception declared on: {', '.join(exc)}")
    lay = labor_layout(ws)
    # An exception line's $ must be the template price plus the exception price; neither the script nor this
    # check can tell whether the exception part was added.
    exc_rows = [r for r in lay["lines"] if trim(ws.cell(r, 4).value) in exc]
    priced = [r for r in exc_rows if isinstance(wsv.cell(r, 6).value, (int, float)) and wsv.cell(r, 6).value > 0]
    unpriced = [r for r in exc_rows if r not in priced]
    if priced:
        res(False, f"drop-run exception $ confirmed: rows {priced} carry $; make sure it includes the hand-added "
                   "exception price (extra crew-hrs x the installer rate) on top of the template price", warn=True)
    if unpriced:
        res(False, f"drop-run exception priced: rows {unpriced} carry exception hours but $0; price them by hand "
                   "(template price plus the exception) before posting", warn=True)
    norate = [norm(ws.cell(r, 4).value) for r in lay["lines"] if str(wsv.cell(r, 10).value).startswith("NO RATE")]
    uncalc = [r for r in lay["lines"] if wsv.cell(r, 10).value is None]
    res(not uncalc, f"hours formulas calculated on all {len(lay['lines'])} labor lines" + (f" (uncalculated rows: {uncalc})" if uncalc else ""))
    res(not norate, "every labor line has an hours rate" + (f": NO RATE on {norate} (hours short by these; "
                                                            "the engineering manager sets the rate)" if norate else ""), warn=True)
    current = "Labor $ with no hours" in str(ws["J9"].value)
    if not current:
        res(False, "Labor Hours by Crew block is the current J2:O11 layout (this PET was finalized by an older "
                   "version: re-run finalize_pet.py on it, then check again)")
    if not uncalc and current:
        line_k = sum(v for r in lay["lines"] if isinstance(v := wsv.cell(r, 11).value, (int, float)))
        line_h = sum(v for r in lay["lines"] if isinstance(v := wsv.cell(r, 8).value, (int, float)))
        k10, k9, l9, n10 = (wsv[c].value for c in ("K10", "K9", "L9", "N10"))
        rows_n = [wsv[f"N{r}"].value for r in range(4, 10)]
        nums = all(isinstance(v, (int, float)) for v in (k10, k9, l9, n10, *rows_n))
        res(nums and abs(k10 - line_k) < 0.01 and abs(k9) < 0.01 and abs(l9) < 0.01,
            f"hours add up (total {k10} crew-hrs vs {line_k:.3f} on the labor lines; unassigned {k9})")
        res(nums and abs(n10 - line_h) < 0.01 and abs(sum(rows_n) - n10) < 0.01,
            f"labor $ add up (crews + contractor + no-hours = {sum(rows_n) if nums else '?'} vs total {n10})")
        print("  by crew (crew-hrs / person-hrs / labor $ / $ per person-hr):")
        for r in range(4, 12):
            o = wsv[f"O{r}"].value
            print(f"      {str(wsv[f'J{r}'].value):40} {wsv[f'K{r}'].value or 0:9.1f} {wsv[f'L{r}'].value or 0:9.1f} "
                  f"{wsv[f'N{r}'].value or 0:12,.2f} {o if isinstance(o, (int, float)) else 0:9.2f}")
    print("  OK: post-ready" if not fails else f"  {fails} failure(s)")
    return fails


def drop_exception(rates, ws, extra_hrs, note):
    """Spread EXTRA installer crew-hours over this PET's per-each drop-run lines (abnormally long or odd
    drops), on top of each line's standard hours. Returns a copy of the rates with those rows overridden for
    this PET only; the Labor Hours sheet then shows the override with its basis, so the exception is on the record."""
    lay = labor_layout(ws)
    qty = {}
    for r in lay["lines"]:
        key = rate_key(rates, ws.cell(r, 3).value, ws.cell(r, 4).value, ws.cell(r, 5).value, ws.cell(r, 6).value)
        if key in DROP_RUN_KEYS and isinstance(ws.cell(r, 7).value, (int, float)):
            qty[key] = qty.get(key, 0) + ws.cell(r, 7).value
    total = sum(qty.values())
    if not total:
        sys.exit("--drop-exception-hours given, but this PET has no per-each drop-run line "
                 f"({', '.join(DROP_RUN_KEYS)}) to carry it; legacy drop-run lines cannot carry an exception")
    per = extra_hrs / total
    rates = json.loads(json.dumps(rates))
    for key in qty:
        row = rates["rows"][key]
        base = row["hrs"] or 0
        row.update(hrs=round(base + per, 6), conf="Designer exception", source="exception",
                   note=(f"EXCEPTION {datetime.date.today().isoformat()}: {extra_hrs:g} extra installer crew-hrs over "
                         f"{total:g} drops ({per:.3f}/drop){(': ' + note) if note else ''}, on top of the standard "
                         f"{base:g} crew-hrs per drop; this PET's drops were declared abnormal."))
    print(f"drop-run exception: {extra_hrs:g} crew-hrs over {total:g} drops on {', '.join(sorted(qty))}")
    unpriced = [r for r in lay["lines"]
                if rate_key(rates, ws.cell(r, 3).value, ws.cell(r, 4).value, ws.cell(r, 5).value, ws.cell(r, 6).value) in qty
                and not (isinstance(ws.cell(r, 6).value, (int, float)) and ws.cell(r, 6).value > 0)]
    if unpriced:
        print(f"  the drop-run line(s) carry no $ (rows {unpriced}): price them by hand before posting, the template "
              "price plus the exception (extra crew-hrs x the installer rate)")
    if len(unpriced) < sum(1 for r in lay["lines"] if rate_key(rates, ws.cell(r, 3).value, ws.cell(r, 4).value,
                                                               ws.cell(r, 5).value, ws.cell(r, 6).value) in qty):
        print("  add the exception price (extra crew-hrs x the installer rate) to the drop-run line's template $ "
              "before posting, or the exception hours carry no $")
    return rates


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="Vetro plan id, or a Plan Estimate xlsx (raw export or already finished)")
    ap.add_argument("--out", help="output xlsx (default: <source>_final.xlsx next to the source)")
    ap.add_argument("--residences", type=int, help="residential passings for C4 (the raw export has 0)")
    ap.add_argument("--businesses", type=int, help="business passings for C5 (the raw export has 0)")
    ap.add_argument("--drop-exception-hours", type=float, metavar="CREW_HRS",
                    help="abnormally long or odd drops: EXTRA installer crew-hours, in total, spread over the PET's "
                         "per-each drop-run lines on top of their standard hours (default: none; "
                         "0 removes an exception declared on an earlier run)")
    ap.add_argument("--drop-exception-note", default="", help="why the drops are an exception (goes in the basis column)")
    ap.add_argument("--no-recalc", action="store_true", help="skip the LibreOffice recalculation")
    ap.add_argument("--check", action="store_true", help="only verify the file; change nothing")
    a = ap.parse_args()
    with open(RATES, encoding="utf-8") as f:
        rates = json.load(f)

    if a.check:
        sys.exit(1 if check(a.source, rates) else 0)
    if a.drop_exception_hours is not None and a.drop_exception_hours < 0:
        ap.error("--drop-exception-hours must be 0 or more (0 removes a declared exception)")
    if a.drop_exception_note and not a.drop_exception_hours:
        ap.error("--drop-exception-note needs --drop-exception-hours N")

    src = a.source
    if src.isdigit():
        src = fetch_plan(int(src), os.getcwd())
        print("fetched", src)
    out = a.out or re.sub(r"\.xlsx$", "", src, flags=re.I) + "_final.xlsx"
    wb = openpyxl.load_workbook(src)
    if PE not in wb.sheetnames:
        sys.exit("no Plan Estimate sheet: is this a Vetro plan estimate export?")
    ws = wb[PE]
    if LH in wb.sheetnames and a.drop_exception_hours is None:
        prior = [str(wb[LH].cell(r, 7).value) for r in range(7, wb[LH].max_row + 1) if wb[LH].cell(r, 8).value == "exception"]
        if prior:
            sys.exit("this PET carries a declared drop-run exception, and a re-run would drop it:\n  " + "\n  ".join(prior)
                     + "\nrepeat --drop-exception-hours N --drop-exception-note \"why\", or pass --drop-exception-hours 0 to remove it")
    if a.residences is not None:
        ws["C4"] = a.residences
    if a.businesses is not None:
        ws["C5"] = a.businesses
    if is_finished(ws):
        print("already finished (Admin & PM row present): keeping the cost summary as is")
    else:
        finish(ws); print("finished: Admin & PM 15% + 20% contingency")
    if a.drop_exception_hours:
        rates = drop_exception(rates, ws, a.drop_exception_hours, a.drop_exception_note)
    write_rates_sheet(wb, rates)
    lay, keys = add_hours(wb, rates)
    rows_ci = {k.lower(): v for k, v in rates["rows"].items()}   # the sheet's MATCH ignores case
    missing = sorted({k for k in keys if k.lower() not in rows_ci})
    norate = sorted({k for k in keys if k.lower() in rows_ci and rows_ci[k.lower()]["hrs"] is None})
    legacy = sum(k.endswith(rates["legacy_suffix"]) or rows_ci.get(k.lower(), {}).get("source") == "legacy" for k in keys)
    wb.save(out)
    recalced = recalc(out) if not a.no_recalc else False
    print(f"wrote {out}: {len(lay['lines'])} labor lines, {legacy} on legacy templates, rates '{rates['version']}'")
    if missing:
        print("NO RATE (label not in labor_hours_rates.json; tell the engineering manager):", missing)
    if norate:
        print("NO RATE (known line, hours not set yet; tell the engineering manager):", norate)
    if recalced:
        sys.exit(2 if check(out, rates) else 0)


if __name__ == "__main__":
    main()
