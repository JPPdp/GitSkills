#!/usr/bin/env python3
"""Regenerate references/endpoint-catalog.md from Sage's combined Intacct OpenAPI spec.

The spec (~27 MB, ~1,200 paths) is too large to vendor, so the catalog keeps
only what a session needs to find the right object: path, methods, summary,
grouped by application. Field-level detail comes from the live model service
(`intacct.py model <object>`) or the spec itself.

    python3 scripts/build_endpoint_catalog.py               # download and rebuild
    python3 scripts/build_endpoint_catalog.py --spec FILE   # rebuild from a local copy

developer.sage.com serves the spec as a Markdown page wrapping one ```json block
at the URL below, and answers 403 to clients without a browser User-Agent.
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.request
from collections import defaultdict
from datetime import date

SPEC_URL = "https://developer.sage.com/intacct/apis/intacct/1/intacct-openapi.md"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "endpoint-catalog.md")
METHODS = ("get", "post", "patch", "delete")


def load(spec: str | None) -> dict:
    if spec:
        with open(spec, encoding="utf-8") as fh:
            text = fh.read()
    else:
        req = urllib.request.Request(SPEC_URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as resp:
            text = resp.read().decode("utf-8")
    m = re.search(r"```json\s*\n(.*)\n```", text, re.S)
    return json.loads(m.group(1) if m else text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", help="local spec file (.json, or the .md page)")
    a = ap.parse_args()
    d = load(a.spec)
    groups: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for path, ops in d["paths"].items():
        parts = path.strip("/").split("/")
        kind = parts[0]
        app = parts[1] if len(parts) > 1 else ""
        methods = [m.upper() for m in METHODS if m in ops]
        summary = next((ops[m].get("summary", "") for m in METHODS if m in ops), "")
        groups[f"{kind}/{app}"].append((path, ",".join(methods), summary.strip()))

    lines = [
        "# Sage Intacct REST endpoint catalog",
        "",
        f"Generated {date.today().isoformat()} by `scripts/build_endpoint_catalog.py` from Sage's combined "
        f"OpenAPI spec (info.version {d['info'].get('version')}, {len(d['paths'])} paths). Do not hand-edit; "
        "rerun the script after a quarterly release.",
        "",
        "Paths are relative to `https://api.intacct.com/ia/api/v1`. An object name for the query and model "
        "services is the path after `/objects/` without `/{key}` (e.g. `inventory-control/item`). Methods "
        "other than GET are listed for completeness; the bundled CLI only reads.",
        "",
        "## Contents",
        "",
    ]
    order = sorted(groups, key=lambda g: ({"objects": 0, "services": 1, "workflows": 2}.get(g.split("/")[0], 3), g))
    lines += [f"- [{g}](#{g.replace('/', '').lower()}) ({len(groups[g])})" for g in order]
    for g in order:
        lines += ["", f"## {g}", "", "| Path | Methods | Summary |", "|---|---|---|"]
        for path, methods, summary in sorted(groups[g]):
            lines.append(f"| `{path}` | {methods} | {summary.replace('|', '/')} |")
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"wrote {os.path.normpath(OUT)}: {len(d['paths'])} paths in {len(groups)} groups")


if __name__ == "__main__":
    main()
