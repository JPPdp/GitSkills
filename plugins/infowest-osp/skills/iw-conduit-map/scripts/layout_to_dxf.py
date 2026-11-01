#!/usr/bin/env python3
"""Export a conduit-map layout.json to DXF on the InfoWest start file.

usage: python3 layout_to_dxf.py layout.json out.dxf [template.dxf]

Uses the same layout.json as render_conduit_map.py plus one extra key,
"ft_per_pt" (plan feet per PDF point, e.g. 100/72 for 1" = 100'), so the
model is drawn in real feet. Template defaults to ../assets/infowest-start.dxf
(a DXF save of "INFOWEST START FILE.dwt"); its layers, CON/DP/BB/DIS
linetypes, text styles and SHEET 1 title block are reused, not redefined.
Needs ezdxf.
"""
import json, math, os, sys
import ezdxf
from ezdxf.enums import MTextEntityAlignment

lay = json.load(open(sys.argv[1], encoding="utf-8"))
OUT = sys.argv[2]
TPL = sys.argv[3] if len(sys.argv) > 3 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "infowest-start.dxf")
if "ft_per_pt" not in lay:
    sys.exit('layout.json needs "ft_per_pt" (plan feet per PDF point) for DXF export')
F = float(lay["ft_per_pt"])

doc = ezdxf.readfile(TPL)
msp = doc.modelspace()
if "RMP TRENCH" not in doc.layers:
    doc.layers.add("RMP TRENCH", color=40)
# ADDRESS: the drafters' lot-box layer (styled like 0), where georef_fit.py looks for closed lots
LINE_LAYER = {"lot": "ADDRESS", "curb": "STREET", "trench": "RMP TRENCH"}

def P(x, y): return (x * F, -y * F)          # plan points (y down) -> feet (y up)

def mtext(s, x, y, layer, style, h, angle=0):
    m = msp.add_mtext(s, dxfattribs={"layer": layer, "style": style, "char_height": h, "rotation": angle})
    m.set_location(P(x, y), attachment_point=MTextEntityAlignment.MIDDLE_CENTER)

for ln in lay["lines"]:
    msp.add_lwpolyline([P(*q) for q in ln["pts"]], dxfattribs={"layer": LINE_LAYER[ln.get("style", "lot")]})
for lb in lay["labels"]:
    # template lot label is 4.9' tall in L80-80; the PDF renderer's default label size is 7
    mtext(lb["text"], lb["x"], lb["y"], "ADDRESS", "L80-80", 4.9 * lb.get("size", 7) / 7, lb.get("angle", 0))
for k in lay["conduits"]:
    new = k.get("kind", "new") == "new"
    msp.add_lwpolyline([P(*q) for q in k["pts"]], dxfattribs={"layer": "NEW CONDUIT" if new else "EXT CONDUIT"})
    if k.get("label") and k.get("ft") is not None:
        lx, ly, la = k["label"]
        mtext(f'{math.ceil(k["ft"])}\'', lx, ly, "0", "120-TEMP", 4.36, la)
for sy in lay["symbols"]:
    msp.add_circle(P(sy["x"], sy["y"]), 3.45, dxfattribs={"layer": "-PDF"})
    mtext(str(sy["text"]), sy["x"], sy["y"], "0", "Standard", 3.47)

TOTAL = sum(math.ceil(k["ft"]) for k in lay["conduits"] if k.get("kind", "new") == "new")
sheet = doc.layouts.get("SHEET 1")
vals = {"FORMALPROJECTNAME": lay["project"], "CITYNAME": lay["city"], "COORDS": lay["coords"],
        "DATE": lay["date"], "CONTACTNAME/NUMBER": lay.get("contact", "---"), "SCALE": "NTS",
        "SSN": "1", "FSN": str(len(lay["sheets"]))}
for e in sheet:
    if e.dxftype() == "INSERT" and e.dxf.name == "InfoWest Title Block":
        for a in e.attribs:
            if a.dxf.tag in vals: a.dxf.text = vals[a.dxf.tag]
    elif e.dxftype() == "TEXT" and e.dxf.text.startswith("APPROX. CONDUIT TOTAL"):
        e.dxf.text = f"APPROX. CONDUIT TOTAL : {TOTAL:,}'"
    elif e.dxftype() == "VIEWPORT" and e.dxf.layer == "-VIEWPORT":
        # frame sheet 1's extent; further sheets are copies of SHEET 1 made in AutoCAD
        s = lay["sheets"][0]
        (x0, y0), (x1, y1) = P(s["x0"], s["y0"]), P(s["x1"], s["y1"])
        e.dxf.view_center_point = ((x0 + x1) / 2, (y0 + y1) / 2)
        e.dxf.view_height = max(abs(y1 - y0), abs(x1 - x0) * e.dxf.height / e.dxf.width) * 1.05

doc.saveas(OUT)
print(f"{OUT}: {len(lay['conduits'])} conduits, APPROX. CONDUIT TOTAL {TOTAL:,}'")
