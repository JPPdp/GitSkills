#!/usr/bin/env python3
"""Regenerate references/api-endpoints.md from the instance's live OpenAPI spec.

    python3 scripts/gen_api_reference.py                 # fetch from N8N_API_URL (default n8n.infowest.com)
    python3 scripts/gen_api_reference.py spec.json       # or from a saved spec (n8n.py spec --save spec.json)

Run after an n8n upgrade; commit the diff. Everyday resources are ordered first,
enterprise/settings features last. Stdlib only; no auth needed for the spec.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request

ORDER = ['Workflow', 'Executions', 'Credential', 'Tags', 'Variables', 'Projects', 'Folders', 'User',
         'DataTable', 'Audit', 'Insights', 'SourceControl', 'Evaluation', 'CommunityPackage',
         'N8nPackage', 'Discover', 'NodeTypePolicy', 'Promotions', 'Role', 'RoleMappingRule',
         'SecurityPolicy', 'SettingsLdap', 'SettingsOtel', 'SettingsSsoOidc', 'SettingsSsoSaml',
         'LogStreaming']


def load_spec(arg: str | None) -> dict:
    if arg:
        with open(arg, encoding='utf-8') as fh:
            return json.load(fh)
    base = (os.environ.get('N8N_API_URL') or os.environ.get('N8N_URL') or 'https://n8n.infowest.com').rstrip('/')
    if base.endswith('/api/v1'):
        base = base[:-7]
    js = urllib.request.urlopen(base + '/api/v1/docs/swagger-ui-init.js', timeout=60).read().decode()
    m = re.search(r'"swaggerDoc":\s*(\{.*?\})\s*,\s*"customOptions"', js, re.S)
    if not m:
        sys.exit('spec not found in swagger-ui-init.js (public API disabled?)')
    return json.loads(m.group(1))


def main() -> None:
    d = load_spec(sys.argv[1] if len(sys.argv) > 1 else None)
    S = d['components']['schemas']; P = d['components']['parameters']

    def deref(o):
        while isinstance(o, dict) and '$ref' in o:
            ref = o['$ref'].split('/')[-1]
            o = S.get(ref) or P.get(ref) or {}
        return o

    def shape(sch, depth=0):
        sch = deref(sch)
        t = sch.get('type')
        if 'allOf' in sch:
            merged = {'type': 'object', 'properties': {}, 'required': []}
            for part in sch['allOf']:
                part = deref(part); merged['properties'].update(part.get('properties', {})); merged['required'] += part.get('required', [])
            sch = merged; t = 'object'
        if 'oneOf' in sch or 'anyOf' in sch:
            return ' | '.join(shape(x, depth) for x in sch.get('oneOf') or sch.get('anyOf'))
        if t == 'array':
            return f"[{shape(sch.get('items', {}), depth)}]"
        if t == 'object' and sch.get('properties'):
            if depth >= 1:
                return '{' + ', '.join(sch['properties']) + '}'
            req = set(sch.get('required', []))
            parts = []
            for k, v in sch['properties'].items():
                v2 = deref(v)
                flag = '*' if k in req else ''
                ro = ' (read-only)' if v2.get('readOnly') else ''
                en = f" enum {v2['enum']}" if v2.get('enum') else ''
                parts.append(f"{k}{flag}: {shape(v, depth+1)}{en}{ro}")
            return '{' + ', '.join(parts) + '}'
        if 'enum' in sch:
            return '|'.join(map(str, sch['enum']))
        return t or 'any'

    out = []
    out.append("# n8n Public API v1 — endpoint reference\n")
    out.append(f"Generated from the live spec of n8n.infowest.com (`/api/v1/docs/`, spec version {d['info']['version']}); {len(d['paths'])} paths. Regenerate with the same script when the instance upgrades. `*` marks required fields; `(read-only)` fields are rejected in request bodies.\n")
    tags = {}
    for path, ops in d['paths'].items():
        for m, op in ops.items():
            if m not in ('get','post','put','patch','delete'): continue
            tags.setdefault((op.get('tags') or ['Other'])[0], []).append((path, m, op))
    out.append("## Contents\n")
    for t in tags: out.append(f"- [{t}](#{t.lower()})")
    out.append("")
    for t, items in tags.items():
        out.append(f"## {t}\n")
        for path, m, op in items:
            out.append(f"### `{m.upper()} {path}`")
            summ = op.get('summary','').strip(); desc = (op.get('description') or '').strip()
            if summ: out.append(summ + ('' if summ.endswith('.') else '.') + (' ' + desc if desc and desc != summ else ''))
            elif desc: out.append(desc)
            ps = [deref(p) for p in op.get('parameters', [])]
            q = [p for p in ps if p.get('in') == 'query']
            if q:
                out.append("Query: " + '; '.join(f"`{p['name']}`" + ('*' if p.get('required') else '') + (f" ({deref(p.get('schema',{})).get('type','')}{' enum '+str(deref(p['schema'])['enum']) if 'enum' in deref(p.get('schema',{})) else ''}{', default '+str(deref(p['schema'])['default']) if 'default' in deref(p.get('schema',{})) else ''})") + (': ' + re.sub(r'\s+',' ',p.get('description') or deref(p.get('schema',{})).get('description','')) if (p.get('description') or deref(p.get('schema',{})).get('description')) else '') for p in q))
            rb = op.get('requestBody')
            if rb:
                c = rb.get('content', {}); js = c.get('application/json') or next(iter(c.values()), {})
                out.append("Body: " + shape(js.get('schema', {})))
            for code, r in op.get('responses', {}).items():
                if code.startswith('2'):
                    c = r.get('content', {}); js = c.get('application/json')
                    if js: out.append(f"Returns {code}: " + shape(js.get('schema', {})))
                    else: out.append(f"Returns {code}: {r.get('description','')}")
            errs = [c for c in op.get('responses', {}) if not c.startswith('2')]
            if errs: out.append("Errors: " + ', '.join(errs))
            out.append("")
    text = '\n'.join(out)
    head, rest = text.split('## Contents\n', 1)
    _, sections = rest.split('\n## ', 1)
    secs = [x for x in re.split(r'(?m)^(?=## )', '## ' + sections) if x.strip()]
    secs.sort(key=lambda sec: ORDER.index(sec.split('\n', 1)[0][3:].strip()) if sec.split('\n', 1)[0][3:].strip() in ORDER else 99)
    toc = '\n'.join(f"- [{s.split(chr(10),1)[0][3:].strip()}](#{s.split(chr(10),1)[0][3:].strip().lower()})" for s in secs)
    text = head + "## Contents\n\nEveryday resources first; instance settings and enterprise-only features (SSO, LDAP, promotions, roles, log streaming) at the end.\n\n" + toc + "\n\n" + '\n'.join(secs)
    dest = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'references', 'api-endpoints.md')
    with open(dest, 'w', encoding='utf-8') as fh:
        fh.write(text)
    print(f"wrote {os.path.normpath(dest)}: {len(d['paths'])} paths, spec {d['info'].get('version')}")


if __name__ == '__main__':
    main()
