"""Construction checklist for a Vetro plan: one line per feature = IT#, item name, Vetro ID.

Usage: python -I build_checklist.py <plan_id> <out_dir>
Needs VETRO_API_TOKEN (from the environment or ~/.config/infowest/.env, the shared InfoWest
env file) and `pip install openpyxl`. Writes <out_dir>/Checklist_<plan>_<title>.md and .xlsx.

IT# comes from the feature's material template: the template id -> material name map is
GET /v3/features/templates/material, whose labels match the Plan Estimate export's Raw
Material names (checked on three plans 2026-10-27). Layer labels come from GET /v3/layers,
the title from GET /v3/plans/{id}/details.
"""
import argparse, json, math, os, re, sys, time, urllib.parse, urllib.request
try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    openpyxl = None  # main() exits with the install hint, after --help has had its chance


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


H = {}  # filled in by main() once the token is loaded


def _get(url, params=None):
    if params:
        url += '?' + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=300) as r:
        return json.loads(r.read())

CATEGORIES = [
    ('Conduit', {'Duct', 'Drop Duct', 'Aerial Riser', 'Trench', 'Bore'}),
    ('Vaults', {'Vault', 'Flower Pot', 'Utility box', 'Handhole', 'Manhole'}),
    ('Fiber lines', {'Backbone', 'Distribution', 'Drop', 'Pigtail'}),
]
SKIP_LAYERS = {'Cross Connect Areas'}  # design polygons, nothing to build
EXISTING = re.compile(r'existing', re.I)


def category(layer):
    for name, layers in CATEGORIES:
        if layer in layers:
            return name
    return 'Other'


def feet(geom):
    def seg(a, b):
        lat = math.radians((a[1] + b[1]) / 2)
        dx = math.radians(b[0] - a[0]) * math.cos(lat)
        dy = math.radians(b[1] - a[1])
        return 20902231 * math.hypot(dx, dy)  # earth radius in ft
    lines = {'LineString': [geom['coordinates']],
             'MultiLineString': geom['coordinates']}.get(geom['type'])
    if not lines:
        return None
    return sum(seg(p, q) for ln in lines for p, q in zip(ln, ln[1:]))


def get_features(plan_id, limit=5000):
    feats, offset = [], 0
    while True:
        j = _get('https://api.vetro.io/v3/features/query',
                 {'plan_ids': plan_id, 'limit': limit, 'offset': offset, 'order': 'vetro_id:ASC'})
        page = j if isinstance(j, list) else j.get('result', j)
        page = page.get('features', []) if isinstance(page, dict) else page
        feats.extend(page)
        if len(page) < limit:
            return feats
        offset += limit
        time.sleep(1)  # vetro-api transport notes: >=1 s between pages


def get_layers():
    j = _get('https://api.vetro.io/v3/layers')
    page = j if isinstance(j, list) else j.get('result', j)
    layers = page.get('layers', page) if isinstance(page, dict) else page
    return {l['id']: l['label'] for l in layers}


def material_names():
    out, offset = {}, 0
    while True:
        j = _get('https://api.vetro.io/v3/features/templates/material',
                 {'limit': 50, 'offset': offset})  # limit above 50 is a 400
        out.update({t['id']: t['label'] for t in j['material_templates']})
        offset += 50
        if offset >= j['total']:
            return out
        time.sleep(1)


def plan_title(plan_id):
    j = _get(f'https://api.vetro.io/v3/plans/{plan_id}/details')
    return f"{j['project']['label']} — {j['plan']['label']}"


def split_material(m):
    """'IT00963 144ct Fiber CPP' -> ('IT00963', '144ct Fiber')"""
    m = re.sub(r'\s+CP[PC]$', '', m.strip())
    code, _, rest = m.partition(' ')
    return (code, rest) if re.match(r'^(B-)?(IT|KIT)\d+$', code) else ('', m)


def build_rows(feats, mats, layers):
    rows = []
    for f in feats:
        x, p = f['x-vetro'], f['properties']
        layer = layers.get(x['layer_id'], str(x['layer_id']))
        if layer in SKIP_LAYERS:
            continue
        tid = x.get('material_template_id')
        it, item = split_material(mats[tid]) if tid in mats else ('', '')
        existing = any(EXISTING.search(str(p.get(k) or ''))
                       for k in ('Vault_Type', 'Note', 'Duct_Bid_Type'))
        if not item:  # no material template: describe the feature instead
            item = p.get('Vault_Type') or p.get('Closure_Type') or p.get('Duct_Bid_Type') or layer
        ln = feet(f['geometry']) if f.get('geometry') else None
        detail = [f'{ln:,.0f} ft' if ln else '', p.get('Placement') or '',
                  f"{p['Fiber Capacity']}ct" if p.get('Fiber Capacity') and not it else '']
        flag = ''
        if not it and not existing:
            flag = 'no material template'
        rows.append({
            'cat': category(layer), 'layer': layer, 'it': it or '—', 'item': item,
            'vid': p.get('ID') or x['vetro_id'][:8], 'detail': ' · '.join(d for d in detail if d),
            'placement': p.get('Placement') or '',
            'status': p.get('Construction_Status') or '', 'existing': existing,
            'note': (p.get('Note') or '').strip(), 'flag': flag, 'ft': ln or 0,
        })
    order = [c for c, _ in CATEGORIES] + ['Other']
    rows.sort(key=lambda r: (order.index(r['cat']), r['existing'], r['layer'], r['it'], r['vid']))
    return rows


def write_md(rows, title, plan_id, path):
    out = [f'# Construction checklist — {title}', '',
           f'Vetro plan {plan_id} · generated {time.strftime("%Y-%m-%d")} · '
           'checked = Construction_Status "Installed" in Vetro', '']
    for cat in dict.fromkeys(r['cat'] for r in rows):
        rs = [r for r in rows if r['cat'] == cat]
        out += [f'## {cat} ({len(rs)})', '']
        for existing, label in ((False, None), (True, 'Existing — verify / use only')):
            sub = [r for r in rs if r['existing'] == existing]
            if not sub:
                continue
            if label:
                out += ['', f'**{label}** ({len(sub)})', '']
            for r in sub:
                box = 'x' if r['status'] == 'Installed' else ' '
                extra = ' — '.join(s for s in (r['detail'], r['note'],
                                               f"⚠ {r['flag']}" if r['flag'] else '') if s)
                out.append(f"- [{box}] **{r['it']}** · {r['item']} · `{r['vid']}`"
                           + (f' — {extra}' if extra else ''))
        out.append('')
    open(path, 'w', encoding='utf-8').write('\n'.join(out))


def _cell(v):
    """Quote a string a spreadsheet would read as a formula (Vetro values are user-entered)."""
    return "'" + v if isinstance(v, str) and v[:1] in ('=', '+', '-', '@', '\t', '\r') else v


def write_xlsx(rows, title, plan_id, path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Checklist'
    ws.append([f'Construction checklist — {title} (Vetro plan {plan_id})'])
    ws['A1'].font = Font(bold=True, size=13)
    head = ['Done', 'Category', 'IT#', 'Item', 'Vetro ID', 'Layer', 'Length (ft)',
            'Placement', 'Vetro status', 'Existing', 'Note', 'Flag', 'Crew / date']
    ws.append(head)
    for c in ws[2]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='005187')
    for r in rows:
        ws.append([_cell(v) for v in (
            '☑' if r['status'] == 'Installed' else '☐', r['cat'], r['it'], r['item'],
            r['vid'], r['layer'], round(r['ft']) if r['ft'] else None, r['placement'],
            r['status'], 'Yes' if r['existing'] else '', r['note'], r['flag'], '')])
    for col, w in zip('ABCDEFGHIJKLM', (6, 12, 11, 34, 15, 15, 11, 12, 12, 9, 40, 22, 16)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = 'A3'
    ws.auto_filter.ref = f'A2:M{ws.max_row}'
    for row in ws.iter_rows(min_row=3, max_col=1):
        row[0].alignment = Alignment(horizontal='center')
    wb.save(path)


def main():
    ap = argparse.ArgumentParser(description='Construction checklist (Markdown + xlsx) for a Vetro plan.')
    ap.add_argument('plan_id', type=int, help='Vetro plan ID')
    # required, like build_oo.py: the file is named after the plan (often a customer) and must not
    # land in whatever directory the command happens to run from, such as a repo checkout
    ap.add_argument('out_dir', help='output directory for Checklist_<plan>_<title>.md / .xlsx')
    args = ap.parse_args()
    plan_id, out_dir = args.plan_id, args.out_dir
    if openpyxl is None:
        sys.exit('build_checklist.py needs openpyxl: pip install openpyxl')
    _load_infowest_env()
    if not os.environ.get('VETRO_API_TOKEN'):
        sys.exit('set VETRO_API_TOKEN (env or ~/.config/infowest/.env)')
    H['token'] = os.environ['VETRO_API_TOKEN']
    os.makedirs(out_dir, exist_ok=True)
    layers = get_layers()
    title = plan_title(plan_id)
    rows = build_rows(get_features(plan_id), material_names(), layers)
    base = os.path.join(out_dir, f'Checklist_{plan_id}_{re.sub(r"[^A-Za-z0-9]+", "_", title)}')
    write_md(rows, title, plan_id, base + '.md')
    write_xlsx(rows, title, plan_id, base + '.xlsx')
    print(base + '.md')
    for cat in dict.fromkeys(r['cat'] for r in rows):
        rs = [r for r in rows if r['cat'] == cat]
        print(f"{cat}: {len(rs)} items, {sum(r['existing'] for r in rs)} existing, "
              f"{sum(r['status'] == 'Installed' for r in rs)} installed, "
              f"{sum(bool(r['flag']) for r in rs)} flagged")


if __name__ == '__main__':
    main()
