"""Construction / Splice Order of Operations sheet for a Vetro plan (the splicing lead's layout).

Usage:
  python -I build_oo.py <plan_id> <out_dir>                     build mode
  python -I build_oo.py <plan_id> <out_dir> --diff <sheet.json>  redline check against a live sheet

Needs VETRO_API_TOKEN (read through the sibling vetro-api skill's vetro_query.py, which loads
the shared InfoWest env file itself). Read-only against Vetro.

Build mode writes <out_dir>/oo_<plan>.json:
  gate           {ok, applicable, reasons[], warnings[]}  -- do not create a sheet unless ok
  title, tab     spreadsheet title and tab name
  format_requests  Sheets batchUpdate requests (sheetId 0) for layout, borders, dropdowns
  value_blocks   [{range, values}] for spreadsheets.values.update
Diff mode reads the sheet's 'TAB'!A5:S values (a get_values result, or its "values" list)
and writes <out_dir>/oo_<plan>_diff.json listing what Vetro has that the sheet lacks and
vice versa, per column. It never proposes a rewrite: the engineer edits the sheet by hand.

Ordering: feed to end points. Feed closures are splice closures / cross connects that the
plan's cables land on but that live in another plan (existing plant); P/ closures go first.
Depth-first walk from each feed, one enclosure per step with the cable that feeds it.
Vaults, handholes and ducts are grouped under their nearest enclosure in walk order.
"""
import argparse, json, math, os, re, subprocess, sys

TOL_FT = 1.0
CABLE_LAYERS = {14: 'BACKBONE', 15: 'DISTRIBUTION', 101: 'DISTRIBUTION', 16: 'PIGTAIL'}
NODE_LAYERS = (9, 19, 122, 43)      # cross connect, splice closure, vault w/ splice closure, cabinet
VAULT_LAYERS = (41, 28)             # vault, flower pot
DUCT_LAYER = 40
AUTO_ID = re.compile(r'^(DIS|BB|LAT|BAK)-\d{5,}$')


def vetro_query_path():
    # vetro-api ships in the same pack, so it sits beside this skill wherever the pack is installed
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vetro-api', 'scripts', 'vetro_query.py')
    if not os.path.isfile(p):
        sys.exit(f'vetro_query.py not found at {os.path.normpath(p)} (install the infowest-osp plugin)')
    return p


def query(*args):
    out = subprocess.run([sys.executable, '-I', vetro_query_path(), *args, '--all'],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)['features']


def ft(a, b):
    lat = math.radians((a[1] + b[1]) / 2)
    return 20902231 * math.hypot(math.radians(b[0] - a[0]) * math.cos(lat), math.radians(b[1] - a[1]))


def line_coords(geom):
    """Vertices of a LineString, or of a MultiLineString's non-empty parts in order."""
    if geom['type'] == 'MultiLineString':
        return [p for part in geom['coordinates'] if part for p in part]
    return geom['coordinates']


def ident(f):
    return f['properties'].get('ID') or f['properties'].get('Name') or f['x-vetro']['vetro_id'][:8]


def enclosure_type(props):
    t = (props.get('Closure Type') or props.get('Closure_Type') or '').upper()
    for key, val in (('C12', 'OFDC C12'), ('A4', 'OFDC A4'), ('A-4', 'OFDC A4'), ('450 B', 'FOSC 450 B'),
                     ('450 C', 'FOSC 450 C'), ('450 D', 'FOSC 450 D'), ('8 PORT', '8 PORT WALL')):
        if key in t:
            return val
    return ''


def vault_size(f):
    if f['x-vetro']['layer_id'] == 28:
        return 'FLOWER POT'
    t = f['properties'].get('Vault_Type') or ''
    return '30" FLARED' if '30' in t else '36"' if '36' in t else 'OTHER'


def build(plan):
    feats = query('--plan', str(plan))
    by_layer = {}
    for f in feats:
        by_layer.setdefault(f['x-vetro']['layer_id'], []).append(f)
    reasons, warnings = [], []

    cables = [f for L in CABLE_LAYERS for f in by_layer.get(L, []) if f['geometry']]
    if not cables:
        return {'ok': False, 'applicable': False, 'warnings': [],
                'reasons': ['no backbone or distribution cables in the plan']}, None

    # every enclosure a cable could land on: this plan's, plus other plans' (feeds)
    nodes = {}
    for L in NODE_LAYERS:
        for f in query('--layer', str(L)):
            if f['geometry'] and f['geometry']['type'] == 'Point':
                nodes[f['x-vetro']['vetro_id']] = f

    def snap(c):
        # stacked duplicates across plans: prefer this plan's copy when within tolerance
        best = min(nodes.values(), key=lambda n: (ft(n['geometry']['coordinates'], c) > TOL_FT,
                                                  n['x-vetro']['plan_id'] != plan,
                                                  ft(n['geometry']['coordinates'], c)))
        return best if ft(best['geometry']['coordinates'], c) <= TOL_FT else None

    graph, edges = {}, []
    for c in cables:
        cs = line_coords(c['geometry'])
        ends = [snap(cs[0]), snap(cs[-1])]
        if None in ends:
            which = ' and '.join(w for w, e in zip(('start', 'end'), ends) if e is None)
            reasons.append(f'cable {ident(c)}: {which} not on a cross connect / splice closure / cabinet (within {TOL_FT} ft)')
            continue
        a, b = (e['x-vetro']['vetro_id'] for e in ends)
        edges.append((a, b, c))
        graph.setdefault(a, []).append((b, c))
        graph.setdefault(b, []).append((a, c))
        if AUTO_ID.match(ident(c)):
            reasons.append(f'cable {ident(c)} still has its auto-generated ID; name it before the sheet is built')
        else:
            want = [m.group(1) for e in ends if (m := re.search(r'(\d{3})[A-Z]?$', ident(e)))]
            if len(want) == 2 and not all(w in ident(c) for w in want):
                warnings.append(f'cable {ident(c)} runs {ident(ends[0])} to {ident(ends[1])}; name does not match its endpoints')

    in_plan = lambda v: nodes[v]['x-vetro']['plan_id'] == plan
    for v, n in nodes.items():
        if in_plan(v) and n['x-vetro']['layer_id'] == 9 and v not in graph:
            reasons.append(f'cross connect {ident(n)} has no cable')
        if in_plan(v) and ident(n).endswith('/'):
            reasons.append(f'cross connect {ident(n)} has no number')

    roots = [v for v in graph if not in_plan(v)]
    if not roots:  # an in-plan cabinet is the head end
        roots = [v for v in graph if nodes[v]['x-vetro']['layer_id'] == 43]
    if not roots:
        roots = [v for v in graph if ident(nodes[v]).startswith('P/')]
    if not roots:
        reasons.append('no feed: no cable reaches a closure outside this plan or a P/ closure')
    roots.sort(key=lambda v: (not ident(nodes[v]).startswith('P/'), ident(nodes[v])))

    order, feed_cable, seen = [], {}, set()
    def walk(v, via):
        seen.add(v)
        order.append(v)
        feed_cable[v] = via
        for w, c in sorted(graph[v], key=lambda x: ident(nodes[x[0]])):
            if w not in seen:
                walk(w, c)
    sys.setrecursionlimit(10000)
    for r in roots:
        if r not in seen:
            walk(r, None)
    orphans = [ident(nodes[v]) for v in graph if v not in seen]
    if orphans:
        reasons.append('not fed from any feed closure: ' + ', '.join(sorted(orphans)))
    if len(edges) > len(graph) - len([r for r in roots if r in seen]):
        warnings.append('cable graph has a loop; each enclosure is listed once, under the first path that reaches it')

    gate = {'ok': not reasons, 'applicable': True, 'reasons': reasons, 'warnings': warnings}

    rank = {v: i for i, v in enumerate(order)}
    pts = [(rank[v], nodes[v]['geometry']['coordinates']) for v in order]
    def near(c):
        best = min(pts, key=lambda p: ft(p[1], c)) if pts else (0, c)
        return (best[0], ft(best[1], c))

    enc_rows, cab_rows = [], []
    for v in order:
        n = nodes[v]
        etype = enclosure_type(n['properties'])
        is_cab = n['x-vetro']['layer_id'] == 43
        if not etype and not is_cab:
            warnings.append(f'{ident(n)}: closure type not recognised, ENCLOSURE left blank')
        enc_rows.append([ident(n), etype, 'NEW ENCSURE' if in_plan(v) and not is_cab else 'SPLICE ONLY', 'PENDING CABLE'])
        c = feed_cable[v]
        if c is not None:
            cab_rows.append([CABLE_LAYERS[c['x-vetro']['layer_id']], ident(c), '', '', 'PENDING'])
    # cables not used as a feed cable (loops) still get listed
    listed = {r[1] for r in cab_rows}
    for a, b, c in edges:
        if ident(c) not in listed:
            cab_rows.append([CABLE_LAYERS[c['x-vetro']['layer_id']], ident(c), '', '', 'PENDING'])

    vaults = sorted((near(f['geometry']['coordinates']), ident(f), vault_size(f))
                    for L in VAULT_LAYERS for f in by_layer.get(L, []) if f['geometry'])
    vault_rows = [[i, s, 'PENDING'] for _, i, s in vaults]
    def mid(g):
        cs = line_coords(g)
        return cs[len(cs) // 2]
    ducts, seen_d = [], set()
    for k, i in sorted((near(mid(f['geometry'])), ident(f))
                       for f in by_layer.get(DUCT_LAYER, []) if f['geometry']):
        if i not in seen_d:   # Build splits a duct into same-ID segments
            seen_d.add(i)
            ducts.append([i, '', 'PENDING'])

    lists = {'ducts': ducts, 'vaults': vault_rows, 'cables': cab_rows, 'enclosures': enc_rows}
    return gate, lists


def plan_name(plan):
    import importlib.util, urllib.request
    spec = importlib.util.spec_from_file_location('vq', vetro_query_path())
    spec.loader.exec_module(importlib.util.module_from_spec(spec))  # loads the shared env file
    req = urllib.request.Request('https://api.vetro.io/v3/plans', headers={'token': os.environ['VETRO_API_TOKEN']})
    data = json.load(urllib.request.urlopen(req, timeout=120))
    found = []
    def walk(o):
        if isinstance(o, dict):
            if o.get('id') == plan and (o.get('label') or o.get('name')):
                found.append(o.get('label') or o.get('name'))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(data.get('plans', data))
    return found[0].strip() if found else f'PLAN {plan}'


# ---- sheet layout (mirrors the splicing lead's TEMPLATE tab) ---------------------------
COLS = {'ducts': 'B', 'vaults': 'F', 'cables': 'J', 'enclosures': 'P'}
WIDTHS = [12, 86, 80, 107, 12, 83, 122, 110, 8, 120, 84, 74, 70, 101, 11, 137, 137, 123, 143]
HEADER = ['', 'DUCT ID', 'FT USED', 'STATUS', '', 'VT-HH ID', 'VAULT SIZE', 'STATUS', '', 'DISCRIPTION', 'CABLE ID',
          'FT USED', 'DRUM #', 'STATUS', '', 'ENCLOSURE ID', 'ENCLOSURE', 'EXSISTING / NEW', 'STATUS']
RED = {'red': 0.69411767, 'green': 0.007843138, 'blue': 0.007843138}; PINK = {'red': 1, 'green': 0.8117647, 'blue': 0.7882353}
GRN = {'red': 0.06666667, 'green': 0.4509804, 'blue': 0.29411766}; LGRN = {'red': 0.83137256, 'green': 0.92941177, 'blue': 0.7372549}
TAN = {'red': 1, 'green': 0.8980392, 'blue': 0.627451}; BRN = {'red': 0.2784314, 'green': 0.21960784, 'blue': 0.12941177}
BLU = {'red': 0.039215688, 'green': 0.3254902, 'blue': 0.65882355}; LBLU = {'red': 0.7490196, 'green': 0.8784314, 'blue': 0.9647059}
GRY = {'red': 0.9019608, 'green': 0.9019608, 'blue': 0.9019608}; DGRY = {'red': 0.23921569, 'green': 0.23921569, 'blue': 0.23921569}
BLK = {'style': 'SOLID', 'width': 1, 'colorStyle': {'rgbColor': {}}}


def format_requests(tab, n_rows):
    R0, R1 = 4, 4 + max(n_rows, 1)
    rng = lambda r0, r1, c0, c1: {'sheetId': 0, 'startRowIndex': r0, 'endRowIndex': r1, 'startColumnIndex': c0, 'endColumnIndex': c1}
    fmt = lambda r, f, fields='userEnteredFormat': {'repeatCell': {'range': r, 'cell': {'userEnteredFormat': f}, 'fields': fields}}
    def opt(v, bg=None, fg=None):
        o = {'userEnteredValue': v}
        if bg:
            o['dropdownStyle'] = {'backgroundColorStyle': {'rgbColor': bg}, 'foregroundColorStyle': {'rgbColor': fg}}
        return o
    dv = lambda c, opts: {'setDataValidation': {'range': rng(R0, R1, c, c + 1), 'rule': {
        'condition': {'type': 'ONE_OF_LIST', 'values': opts}, 'strict': True, 'showCustomUi': True, 'customUiMode': 'CHIP'}}}
    box = lambda r: {'updateBorders': {'range': r, 'top': BLK, 'bottom': BLK, 'left': BLK, 'right': BLK, 'innerHorizontal': BLK, 'innerVertical': BLK}}
    PI = [opt('PENDING', RED, PINK), opt('INSTALLED', GRN, LGRN)]
    req = [{'updateSheetProperties': {'properties': {'sheetId': 0, 'title': tab, 'tabColorStyle': {'rgbColor': {'green': 1}},
            'gridProperties': {'rowCount': max(1001, R1 + 20), 'columnCount': 30, 'frozenRowCount': 4}},
            'fields': 'title,tabColorStyle,gridProperties.rowCount,gridProperties.columnCount,gridProperties.frozenRowCount'}}]
    for i, w in enumerate(WIDTHS):
        req.append({'updateDimensionProperties': {'range': {'sheetId': 0, 'dimension': 'COLUMNS', 'startIndex': i, 'endIndex': i + 1},
                                                  'properties': {'pixelSize': w}, 'fields': 'pixelSize'}})
    for i, h in enumerate([21, 12, 21, 21]):
        req.append({'updateDimensionProperties': {'range': {'sheetId': 0, 'dimension': 'ROWS', 'startIndex': i, 'endIndex': i + 1},
                                                  'properties': {'pixelSize': h}, 'fields': 'pixelSize'}})
    for m in (rng(0, 1, 2, 13), rng(0, 1, 16, 19), rng(2, 3, 1, 14), rng(2, 3, 16, 19)):
        req.append({'mergeCells': {'range': m, 'mergeType': 'MERGE_ALL'}})
    req += [
        fmt(rng(0, 1, 0, 19), {'horizontalAlignment': 'CENTER', 'verticalAlignment': 'BOTTOM',
                               'textFormat': {'bold': True, 'italic': True, 'fontFamily': 'Arial', 'fontSize': 20}}),
        fmt(rng(0, 1, 16, 19), {'horizontalAlignment': 'CENTER', 'verticalAlignment': 'BOTTOM',
                                'textFormat': {'bold': True, 'italic': True, 'fontFamily': 'Arial', 'fontSize': 10}}),
        fmt(rng(2, 3, 1, 19), {'horizontalAlignment': 'CENTER', 'verticalAlignment': 'BOTTOM', 'textFormat': {
            'bold': True, 'italic': True, 'fontFamily': 'Arial', 'fontSize': 10, 'foregroundColorStyle': {'rgbColor': {'red': 1}}}}),
        {'updateBorders': {'range': rng(2, 3, 1, 14), 'top': BLK, 'bottom': BLK, 'left': BLK, 'right': BLK}},
        {'updateBorders': {'range': rng(2, 3, 16, 19), 'top': BLK, 'bottom': BLK, 'left': BLK, 'right': BLK}},
        fmt(rng(3, 4, 0, 19), {'verticalAlignment': 'BOTTOM', 'textFormat': {'bold': True, 'italic': True, 'fontFamily': 'Arial', 'fontSize': 12}}),
        fmt(rng(3, 4, 17, 18), {'horizontalAlignment': 'CENTER', 'verticalAlignment': 'BOTTOM', 'textFormat': {'bold': True, 'fontFamily': 'Arial', 'fontSize': 10}}),
        fmt(rng(R0, R1, 0, 19), {'verticalAlignment': 'BOTTOM', 'textFormat': {'fontFamily': 'Arial', 'fontSize': 8}}),
        box(rng(3, R1, 1, 4)), box(rng(3, R1, 5, 8)), box(rng(3, R1, 9, 14)), box(rng(3, R1, 15, 19)),
        fmt(rng(3, R1, 4, 5), {'backgroundColorStyle': {'rgbColor': {'red': 0.7176471, 'green': 0.7176471, 'blue': 0.7176471}}}, 'userEnteredFormat.backgroundColorStyle'),
        fmt(rng(3, R1, 8, 9), {'backgroundColorStyle': {'rgbColor': {'red': 0.6, 'green': 0.6, 'blue': 0.6}}}, 'userEnteredFormat.backgroundColorStyle'),
        dv(3, PI), dv(7, PI), dv(13, PI),
        dv(6, [opt('36"'), opt('30" FLARED'), opt('OTHER'), opt('FLOWER POT')]),
        dv(9, [opt('DISTRIBUTION', PINK, RED), opt('BACKBONE', BLU, LBLU), opt('PIGTAIL', GRY, DGRY)]),
        dv(16, [opt('OFDC C12', GRY, DGRY), opt('FOSC 450 B'), opt('8 PORT WALL'), opt('FOSC 450 C'), opt('FOSC 450 D'), opt('OFDC A4')]),
        dv(17, [opt('NEW ENCSURE', TAN, BRN), opt('SPLICE ONLY', TAN, BRN), opt('UPGRADE ENCLOSURE', TAN, BRN)]),
        dv(18, [opt('COMPLETE', GRN, LGRN), opt('PENDING CABLE', RED, PINK), opt('PENDING SPLICING', TAN, BRN)]),
    ]
    return req


def value_blocks(tab, name, plan, lists):
    q = f"'{tab}'!"
    blocks = [{'range': q + 'A1:S4', 'values': [
        ['', '', name.upper()] + [''] * 13 + [f'VETRO PLAN {plan}', '', ''], [''] * 19,
        ['', 'CONSTRUCTION STATUS'] + [''] * 14 + ['SPLICING STATUS', '', ''], HEADER]}]
    widths = {'ducts': 3, 'vaults': 3, 'cables': 5, 'enclosures': 4}
    for key, col in COLS.items():
        rows = lists[key]
        if rows:
            end = chr(ord(col) + widths[key] - 1)
            blocks.append({'range': f'{q}{col}5:{end}{4 + len(rows)}', 'values': rows})
    return blocks


def diff(lists, sheet_rows):
    idx = {'ducts': 1, 'vaults': 5, 'cables': 10, 'enclosures': 15}
    out = {}
    for key, col in idx.items():
        have = [r[col] for r in sheet_rows if len(r) > col and r[col]]
        want = [r[1] if key == 'cables' else r[0] for r in lists[key]]
        add = [w for w in want if w not in have]
        drop = [h for h in have if h not in want]
        if add or drop:
            out[key] = {'add': add, 'remove': drop}
    # where each new enclosure / cable belongs in feed order
    order = [r[0] for r in lists['enclosures']]
    for e in out.get('enclosures', {}).get('add', []):
        i = order.index(e)
        out.setdefault('placement', []).append(f'{e} goes after {order[i - 1]}' if i else f'{e} goes first')
    return out


def main():
    ap = argparse.ArgumentParser(description='Construction / Splice Order of Operations sheet for a Vetro plan.')
    ap.add_argument('plan', type=int, help='Vetro plan ID')
    ap.add_argument('out_dir', help='directory for oo_<plan>.json / oo_<plan>_diff.json')
    ap.add_argument('--diff', metavar='SHEET_JSON', help="redline check against the live sheet's 'TAB'!A5:S values")
    args = ap.parse_args()
    plan, out_dir = args.plan, args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    gate, lists = build(plan)
    if args.diff:
        sheet = json.load(open(args.diff, encoding="utf-8"))
        rows = sheet['values'] if isinstance(sheet, dict) else sheet
        result = {'gate': gate, 'diff': diff(lists, rows) if lists else {}}
        path = os.path.join(out_dir, f'oo_{plan}_diff.json')
    else:
        name = plan_name(plan)
        tab = re.sub(r'[\[\]\*\?/\\:]', ' ', name.upper())[:90].strip()
        n_rows = max((len(v) for v in lists.values()), default=0) if lists else 0
        result = {'gate': gate, 'title': f'{name.upper()} (VETRO {plan}) - CONSTRUCTION / SPLICE ORDER OF OPERATIONS',
                  'tab': tab, 'counts': {k: len(v) for k, v in (lists or {}).items()}}
        if lists:
            result['format_requests'] = format_requests(tab, n_rows)
            result['value_blocks'] = value_blocks(tab, name, plan, lists)
        path = os.path.join(out_dir, f'oo_{plan}.json')
    json.dump(result, open(path, 'w', encoding="utf-8"), indent=1)
    print(json.dumps({k: v for k, v in result.items() if k not in ('format_requests', 'value_blocks')}, indent=1))
    print('wrote', path)


if __name__ == '__main__':
    main()
