#!/usr/bin/env python3
"""InfoWest conduit map renderer (Dairy Glenn Phase 3 sheet style).

usage: python3 render_conduit_map.py layout.json out.pdf logo.png

layout.json (all geometry in SOURCE-PLAN points, origin top-left, y grows down):
{
  "project": "Dairy Glenn Phase 4", "city": "ENOCH", "coords": "37.770089, -113.057383",
  "date": "10/12/26", "contact": "---",
  "sheets": [ {"x0":60,"y0":222,"x1":420,"y1":952,"match_bottom":"MATCH LINE 1 - SEE SHEET 2"},
              {"x0":60,"y0":952,"x1":420,"y1":1490,"match_top":"MATCH LINE 1 - SEE SHEET 1"} ],
             # optional per sheet: "match_left"/"match_right" for side-by-side splits, and
             # "basemap": {"path":"base_s1.jpg","x0":..,"y0":..,"x1":..,"y1":..} - a north-up image
             # (faded aerial, see basemap.py) drawn under the linework at that plan-coordinate extent;
             # its "credit" (default: the Esri World Imagery credit) prints in the frame's corner
  "lines":   [ {"pts":[[x,y],...], "style":"lot|curb|trench"} ],     # background linework
  "labels":  [ {"x":..,"y":..,"text":"LOT #85","size":7,"angle":0,"align":"c"} ],
  "conduits":[ {"pts":[[x,y],...], "ft":70, "label":[x,y,angle], "kind":"new|exst"} ],
  "symbols": [ {"x":..,"y":..,"text":"5","kind":"hub|stub"} ]          # circled conduit counts
}
The APPROX. CONDUIT TOTAL (sum of "ft" over kind=new) prints on every sheet.
"""
import json, math, sys
from reportlab.pdfgen import canvas
from reportlab.lib.colors import Color, black, white

lay = json.load(open(sys.argv[1], encoding="utf-8"))
OUT, LOGO = sys.argv[2], sys.argv[3]
W, H = 1224, 792                      # 11x17 landscape
RED = Color(1, 0, 0)
GOLD = Color(0.85, 0.62, 0.05)
GREY = Color(0.45, 0.45, 0.45)
ESRI_CREDIT = "Imagery: Esri, Maxar, Earthstar Geographics, and the GIS User Community"
STYLE = {"lot": (0.6, black), "curb": (0.4, GREY), "trench": (0.9, GOLD)}

c = canvas.Canvas(OUT, pagesize=(W, H))
c.setTitle(f'{lay["project"]} Conduit Map'); c.setAuthor("InfoWest")

def Y(yt): return H - yt

def text(x, yt, s, size=7, font="Helvetica", angle=0, align="c", color=black):
    c.saveState(); c.setFillColor(color); c.setFont(font, size)
    c.translate(x, Y(yt)); c.rotate(angle)
    {"c": c.drawCentredString, "l": c.drawString, "r": c.drawRightString}[align](0, -size * 0.35, s)
    c.restoreState()

def line(pts, w=0.6, color=black):
    c.saveState(); c.setStrokeColor(color); c.setLineWidth(w)
    p = c.beginPath(); p.moveTo(pts[0][0], Y(pts[0][1]))
    for x, yt in pts[1:]: p.lineTo(x, Y(yt))
    c.drawPath(p, stroke=1, fill=0); c.restoreState()

def rect(x, yt, w, h, lw=0.8):
    c.setLineWidth(lw); c.setStrokeColor(black); c.rect(x, Y(yt + h), w, h, stroke=1, fill=0)

def con_line(pts, color=RED, lw=1.6, dash=12, gap=8, tag="CON", tsize=2.6):
    """Dashed conduit with the tag printed in each gap (AutoCAD CON linetype look)."""
    c.saveState(); c.setStrokeColor(color); c.setLineWidth(lw)
    phase, period = 0.0, dash + gap
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        L = math.hypot(xb - xa, yb - ya)
        if L == 0: continue
        ux, uy = (xb - xa) / L, (yb - ya) / L
        ang = math.degrees(math.atan2(-(yb - ya), xb - xa))
        tang = ang + 180 if (ang > 90 or ang <= -90) else ang
        s = 0.0
        while s < L:
            pos = phase % period
            if pos < dash:
                e = min(L, s + dash - pos)
                c.line(xa + ux * s, Y(ya + uy * s), xa + ux * e, Y(ya + uy * e))
            else:
                e = min(L, s + period - pos)
                if pos <= dash + 1e-6 and (e - s) > gap * 0.8:
                    m = s + (e - s) / 2
                    c.saveState(); c.setFillColor(color); c.setFont("Helvetica", tsize)
                    c.translate(xa + ux * m, Y(ya + uy * m)); c.rotate(tang)
                    c.drawCentredString(0, -tsize * 0.35, tag); c.restoreState()
            phase += e - s; s = e
    c.restoreState()

def circ(x, yt, label="1", r=4.3):
    c.saveState(); c.setStrokeColor(black); c.setFillColor(white); c.setLineWidth(0.7)
    c.circle(x, Y(yt), r, stroke=1, fill=1); c.restoreState()
    text(x, yt, label, size=4.6)

new = [k for k in lay["conduits"] if k.get("kind", "new") == "new"]
TOTAL = sum(math.ceil(k["ft"]) for k in new)
TOTAL_TXT = f"APPROX. CONDUIT TOTAL : {TOTAL:,}'"
TOTAL_X0 = 1062 - c.stringWidth(TOTAL_TXT, "Helvetica", 13)    # left edge of the right-aligned total

# one scale for every sheet so the field crew sees consistent proportions
MAP_X0, MAP_X1, MAP_Y0, MAP_Y1 = 20, 1060, 48, 748
if any(sh.get("match_left") or sh.get("match_right") for sh in lay["sheets"]):
    MAP_X0, MAP_X1 = 36, 1044     # room for the rotated side labels, clear of the border and legend
S = min(min((MAP_X1 - MAP_X0) / (sh["x1"] - sh["x0"]), (MAP_Y1 - MAP_Y0) / (sh["y1"] - sh["y0"]))
        for sh in lay["sheets"])
S = min(S, 1.6)

def draw_sheet(sh):
    fw, fh = (sh["x1"] - sh["x0"]) * S, (sh["y1"] - sh["y0"]) * S
    left = (MAP_X0 + MAP_X1) / 2 - fw / 2
    top = MAP_Y0 if (sh.get("match_top") or left + fw > TOTAL_X0 - 6) else 15     # clear the total text
    T = lambda x, y: (left + (x - sh["x0"]) * S, top + (y - sh["y0"]) * S)
    c.saveState()
    p = c.beginPath(); p.rect(left, Y(top + fh), fw, fh); c.clipPath(p, stroke=0, fill=0)
    bm = sh.get("basemap")
    if bm:
        bx, by = T(bm["x0"], bm["y1"])
        c.drawImage(bm["path"], bx, Y(by), (bm["x1"] - bm["x0"]) * S, (bm["y1"] - bm["y0"]) * S)
    for ln in lay["lines"]:
        w, col = STYLE[ln.get("style", "lot")]
        line([T(*q) for q in ln["pts"]], w=w, color=col)
    for lb in lay["labels"]:
        x, y = T(lb["x"], lb["y"])
        text(x, y, lb["text"], size=lb.get("size", 7), angle=lb.get("angle", 0), align=lb.get("align", "c"))
    for k in lay["conduits"]:
        con_line([T(*q) for q in k["pts"]], lw=1.6 if k.get("kind", "new") == "new" else 0.8)
    for k in lay["conduits"]:
        if k.get("label") and k.get("ft") is not None:
            lx, ly, la = k["label"]; x, y = T(lx, ly)
            text(x, y, f'{math.ceil(k["ft"])}\'', size=6.5, angle=la)
    for sy in lay["symbols"]:
        circ(*T(sy["x"], sy["y"]), label=str(sy["text"]))
    c.restoreState()
    rect(left, top, fw, fh, lw=0.9)
    if bm:   # Esri's terms require the imagery credit on printed maps
        text(left + fw - 3, top + fh - 4, bm.get("credit", ESRI_CREDIT), size=5, align="r", color=GREY)
    if sh.get("match_top"): text(left + fw / 2, top - 14, sh["match_top"], size=12)
    if sh.get("match_bottom"): text(left + fw / 2, top + fh + 18, sh["match_bottom"], size=12)
    if sh.get("match_left"): text(left - 9, top + fh / 2, sh["match_left"], size=10, angle=90)
    if sh.get("match_right"): text(left + fw + 9, top + fh / 2, sh["match_right"], size=10, angle=-90)

def draw_title(n, of):
    rect(11, 13, 1206, 768, lw=1.0)
    text(1062, 24, TOTAL_TXT, size=13, align="r")
    X0, X1 = 1069, 1209; TW = X1 - X0
    rect(X0, 16, TW, 15); text(X0 + TW / 2, 23.5, "LEGEND", size=10)
    rect(X0, 34, TW, 97)
    rows = [("NEW CONDUIT", RED, 1.6, "CON"), ("EXST. CONDUIT", RED, 0.8, "CON"),
            ("NEW DROP CONDUIT", Color(.9, 0, .9), 1.6, "DP"), ("EXST. DROP CONDUIT", Color(.9, 0, .9), .5, "DP"),
            ("NEW BACKBONE", Color(0, .85, .9), 1.6, "BB"), ("EXST. BACKBONE", Color(0, .85, .9), .5, "BB"),
            ("NEW DISTRIBUTION", Color(0, .75, 0), 1.6, "DIS"), ("EXST. DISTRIBUTION", Color(0, .75, 0), .5, "DIS")]
    for i, (lab, col, lw, tag) in enumerate(rows):
        yy = 44 + i * 5.9
        text(X0 + 4, yy, lab, size=4.6, align="l")
        con_line([(X0 + 62, yy), (X0 + 136, yy)], color=col, lw=lw, dash=7, gap=6, tag=tag, tsize=1.9)
    sy = 97
    text(X0 + 4, sy, "CONDUIT STUB UP", size=4.6, align="l"); circ(X0 + 54, sy, "1", r=2.6)
    text(X0 + 4, sy + 9, "FLOWER POT", size=4.6, align="l")
    c.setLineWidth(0.6); c.circle(X0 + 54, Y(sy + 9), 2.6); c.circle(X0 + 54, Y(sy + 9), 1.3)
    text(X0 + 4, sy + 18, "VAULT", size=4.6, align="l"); circ(X0 + 54, sy + 18, "V", r=2.6)
    bx = X0 + 128
    text(X0 + 74, sy, "SPLICE CLOSURE", size=4.6, align="l")
    line([(bx, sy - 2.2), (bx + 6, sy + 2.2), (bx + 6, sy - 2.2), (bx, sy + 2.2), (bx, sy - 2.2)])
    text(X0 + 74, sy + 9, "CABINET", size=4.6, align="l"); rect(bx + .5, sy + 6.5, 5, 5, lw=.6)
    text(X0 + 74, sy + 18, "SERVICE LOCATION", size=4.6, align="l")
    line([(bx + .5, sy + 21), (bx + .5, sy + 17), (bx + 3, sy + 14.5), (bx + 5.5, sy + 17), (bx + 5.5, sy + 21), (bx + .5, sy + 21)])
    line([(bx + .5, sy + 17), (bx + 5.5, sy + 17)])
    rect(X0, 136, TW, 14); text(X0 + TW / 2, 143, "NOTES:", size=10)
    rect(X0, 154, TW, 122)
    notes = [["Directional bore / trench shall be a minimum of 5 feet",
              "from center of buried power blue stake marks, and 5 feet",
              "from outside edge of power pole, or energy services",
              "equipment / vaults. All crossings shall be potholed. Also,",
              "refer to the Joint Utility Trench.",
              "Detail (shown above) that identifies typical bury depths",
              "for power and communications. Please note, existing",
              "power depths may vary. Contractor shall coordinate with",
              "all respective utility representatives."],
             ["All trenching and conduit placement shall be minimum 3'",
              "depth and within the 10' PUE. All boring shall be",
              "minimum 5' depth under asphalt."],
             ["Existing utilities are shown on plans for the convenience",
              "of the contractor only. The contractor is responsible for",
              "the location and protection of all utilities. InfoWest /",
              "GoFiber bears no responsibility for utilities not shown",
              "correctly."]]
    yy = 164
    for para in notes:
        for ln in para:
            text(X0 + 4, yy, ln, size=4.4, align="l"); yy += 5.6
        yy += 2.5
    # typical joint trench detail
    rect(X0, 280, TW, 94)
    dx, dy = X0 + 55, 285
    line([(dx, dy), (dx + 33, dy), (dx + 33, dy + 77), (dx, dy + 77), (dx, dy)])
    line([(dx + 10, dy + 22), (dx + 32, dy + 22)])
    for yr in (dy + 39, dy + 56, dy + 74):
        for k in range(3): c.circle(dx + 9 + k * 9, Y(yr - 2), 2.6)
    for s, yl in [("WARNING TAPE", dy + 4), ('6" WIDE MIN.', dy + 8), ("COMMUNICATIONS", dy + 20),
                  ("SECONDARY POWER", dy + 39), ("(AS NEEDED)", dy + 43), ("PRIMARY POWER", dy + 55), ("(AS NEEDED)", dy + 59)]:
        text(dx - 3, yl, s, size=3.4, align="r")
    line([(dx - 2, dy + 5), (dx + 18, dy + 21)], w=.4)
    for ya, tg in ((dy + 20, dy + 22), (dy + 40, dy + 37), (dy + 56, dy + 54)):
        for k in range(3): line([(dx - 2, ya), (dx + 7 + k * 9, tg)], w=.4)
    ax = dx + 46
    for yl in (dy + 2, dy + 22, dy + 39, dy + 56, dy + 76): line([(ax - 6, yl), (ax + 12, yl)], w=.5)
    line([(ax, dy + 2), (ax, dy + 76)], w=.4)
    for s, yl in (('12"', dy + 12), ('12"', dy + 30), ('8"', dy + 47), ('10"', dy + 66)):
        text(ax + 1, yl, s, size=4.4, align="l")
    for s, yl in (('MIN 24" DEEP', dy + 37), ('MIN 32" DEEP', dy + 54), ('MIN 42" DEEP', dy + 74)):
        text(ax + 26, yl, s, size=2.6, align="r")
    text(X0 + TW / 2, 370, "TYPICAL JOINT TRENCH DETAIL", size=4.4)
    line([(X0 + 34, 372), (X0 + TW - 34, 372)], w=.4)
    # address / logo / project
    LW = 68
    rect(X0, 379, LW, 128)
    for i, s in enumerate(["435 E. Tabernacle St.,", "St. George, UT 84770", "435.216.7578", "juc@infowest.com"]):
        text(X0 + 18 + i * 12.5, 443, s, size=7.6, angle=90)
    rect(X0, 510, LW, 129)
    c.saveState(); c.translate(X0 + LW / 2, Y(574.5)); c.rotate(90)
    c.drawImage(LOGO, -61, -30.5, 122, 61, preserveAspectRatio=True, mask="auto"); c.restoreState()
    RX = X0 + 72; RW = X1 - RX
    rect(RX, 379, RW, 260); text(RX + RW / 2, 509, lay["project"], size=12, angle=90)
    rect(X0, 642, LW, 22); text(X0 + 3, 649, "SCALE:", size=4.2, align="l"); text(X0 + 18, 655, "NTS", size=9.5, align="l")
    rect(X0, 667, LW, 22); text(X0 + 3, 673, "DATE:", size=4.2, align="l"); text(X0 + 22, 680, lay["date"], size=9.5, align="l")
    rect(RX, 642, RW, 47)
    nx, ny = RX + RW / 2, 667
    c.saveState(); c.setLineWidth(.5); c.ellipse(nx - 6, Y(ny + 8), nx + 6, Y(ny - 8))
    for ang, ln in ((90, 15), (270, 15), (0, 9), (180, 9)):
        a = math.radians(ang); tip = (nx + ln * math.cos(a), Y(ny) + ln * math.sin(a))
        for sgn, fill in ((1, black), (-1, white)):
            b = (nx + 2.2 * math.cos(a + sgn * math.pi / 2), Y(ny) + 2.2 * math.sin(a + sgn * math.pi / 2))
            p = c.beginPath(); p.moveTo(*tip); p.lineTo(*b); p.lineTo(nx, Y(ny)); p.close()
            c.setFillColor(fill); c.drawPath(p, stroke=1, fill=1)
    c.restoreState(); text(nx, ny - 19, "N", size=5, font="Helvetica-Bold")
    for yb, lab, val, vx in ((692, "CITY:", lay["city"], 15), (710, "COORDS:", lay["coords"], 22)):
        rect(X0, yb, TW, 15); text(X0 + 3, yb + 7.5, lab, size=4.2, align="l"); text(X0 + vx, yb + 7.5, val, size=8.5, align="l")
    rect(X0, 728, TW, 15); text(X0 + 3, 735.5, f'CONTACT:  {lay.get("contact", "---")}', size=4.2, align="l")
    rect(X0, 746, TW, 15); text(X0 + 3, 755, "PROJECT NAME:", size=4.2, align="l"); text(X0 + 98, 751, lay["project"], size=4.6)
    rect(X0, 764, TW, 15); text(X0 + 3, 771.5, "SHEET:", size=4.2, align="l"); text(X0 + 34, 771.5, str(n), size=8.5)
    text(X0 + 60, 771.5, "OF:", size=4.2, align="l"); text(X0 + 82, 771.5, str(of), size=8.5)

for i, sh in enumerate(lay["sheets"], 1):
    draw_sheet(sh); draw_title(i, len(lay["sheets"])); c.showPage()
c.save()
print(f"{OUT}: {len(lay['sheets'])} sheet(s), APPROX. CONDUIT TOTAL {TOTAL:,}'")
