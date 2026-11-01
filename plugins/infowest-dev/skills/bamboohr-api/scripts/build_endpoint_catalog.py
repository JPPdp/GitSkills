#!/usr/bin/env python3
"""Regenerate references/endpoint-catalog.md from the vendored OpenAPI spec.

Maintenance tool, not part of the CLI: needs PyYAML (pip install pyyaml).
Run from the skill directory after re-downloading references/openapi/public-openapi.yaml.
The "InfoWest key" column is hand-maintained in PROBED below; re-probe with
scripts/bamboohr.py get <path> when access levels change.
"""

from __future__ import annotations

import collections
import re
from pathlib import Path

import yaml

SKILL = Path(__file__).resolve().parent.parent
SPEC = SKILL / "references" / "openapi" / "public-openapi.yaml"
OUT = SKILL / "references" / "endpoint-catalog.md"

# What a manager-level InfoWest key got on 2026-09-10 (status or short note); later re-probes
# carry their date in the value. Probed with GET, except the READ_POSTS paths.
PROBED = {
    "/api/v1/employees/directory": "200", "/api/v1/employees": "200",
    "/api/v1/employees/{id}": "200 (restricted fields silently omitted)",
    "/api/v1/employees/{id}/tables/{table}": "200 (compensation rows stripped to ids)",
    "/api/v1/employees/changed": "200", "/api/v1/employees/changed/tables/{table}": "200",
    "/api/v1/meta/fields": "200", "/api/v1/meta/tables": "200", "/api/v1/meta/lists": "403",
    "/api/v1/meta/users": "403", "/api/v1/time_off/whos_out": '403 "disabled for this account"',
    "/api/v1/whos-out": "200", "/api/v1/time_off/requests": "200", "/api/v1/time-off/requests": "200",
    "/api/v1/meta/time_off/types": "200", "/api/v1/meta/time_off/policies": "403",
    "/api/v1/employees/{employeeId}/time_off/calculator": "200",
    "/api/v1/employees/{employeeId}/time_off/policies": "200",
    "/api/v1/custom-reports": "200", "/api/v1/custom-reports/{reportId}": "200",
    "/api/v1/custom-reports/legacy-field-map": "200", "/api/v1/datasets": "200",
    "/api/v1_2/datasets": "200", "/api/v1/datasets/{datasetName}": "200 (deprecated)",
    "/api/v2/datasets/{datasetName}/data": "200", "/api/v1/datasets/{datasetName}/fields": "200",
    "/api/v1_2/datasets/{datasetName}/fields": "200",
    "/api/v1/datasets/{datasetName}/field-options": "200",
    "/api/v1_2/datasets/{datasetName}/field-options": "200",
    "/api/v1/reports/custom": "200 (deprecated)",
    "/api/v1/reports/{id}": "404 for report ids from /custom-reports",
    "/api/v1/time_tracking/timesheet_entries": "200", "/api/v1/time_tracking/projects": "404",
    "/api/v1/time-tracking/timesheets": "500/timeout", "/api/v1/time-tracking/clock-entries": "200 (needs `page`; 422 without, 2026-11-16)",
    "/api/v1/time-tracking/hour-entries": "200, empty (needs `page`, 2026-11-16)", "/api/v1/time-tracking/projects": "403",
    "/api/v1/time-tracking/time-clocks": "403", "/api/v1/time-tracking/kiosks": "403",
    "/api/v1/time-tracking/configurations": "403", "/api/v1/time-tracking/employees": "403",
    "/api/v1/time-tracking/employees/{employeeId}": "403",
    "/api/v1/timetracking/record/{id}": "200 (empty record)", "/api/v1/webhooks": "403",
    "/api/v1/holidays": "403", "/api/v1/calendar-events": "403",
    "/api/v1/applicant_tracking/jobs": "403", "/api/v1/meta/company": "200",
    "/api/v1/company_information": "200", "/api/v1/benefit/company_benefit": "500",
    "/api/v1/alerts": "403", "/api/v1/scheduling/shifts": "422",
    "/api/v1/employees/{id}/files/view": "404 (no files)",
    "/api/v1/employees/{employeeId}/photo/{size}": "200",
}


# POST endpoints that are queries, not writes: their probe result belongs on the POST row.
READ_POSTS = {
    "/api/v1/datasets/{datasetName}", "/api/v2/datasets/{datasetName}/data",
    "/api/v1/datasets/{datasetName}/field-options", "/api/v1_2/datasets/{datasetName}/field-options",
    "/api/v1/reports/custom",
}


def main() -> None:
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    by_tag: dict[str, list] = collections.OrderedDict()
    n = 0
    for path, ops in spec["paths"].items():
        for m, op in ops.items():
            if m not in ("get", "post", "put", "patch", "delete"):
                continue
            n += 1
            tags = [t for t in op.get("tags", []) if t != "Public API"] or ["(untagged)"]
            by_tag.setdefault(tags[0], []).append((
                m.upper(), path, op.get("summary", ""), op.get("deprecated", False),
                [p["name"] for p in op.get("parameters", []) if isinstance(p, dict) and p.get("in") == "query"]))
    out = ["# BambooHR API endpoint catalog\n",
           f"Generated from the official OpenAPI spec (`references/openapi/public-openapi.yaml`, "
           f"downloaded 2026-09-10): {len(spec['paths'])} paths, {n} operations, grouped by spec tag. "
           "The **InfoWest key** column is what a typical InfoWest manager-level API key got on "
           "2026-09-10 (later re-probes dated inline; blank = not probed). The CLI in `scripts/bamboohr.py` only implements "
           "GET-style reads; everything else is listed so you know it exists and can call it with "
           "`get` or by hand.\n",
           "Read operations = GET, plus the two dataset POSTs (`/datasets/{name}` v1, "
           "`/api/v2/datasets/{name}/data`), the two `field-options` POSTs (`/api/v1/datasets/{name}/field-options`, "
           "`/api/v1_2/datasets/{name}/field-options`) and `POST /reports/custom`, which are queries not writes.\n",
           "## Contents\n"]
    for t in by_tag:
        out.append(f"- [{t}](#{re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')}) ({len(by_tag[t])})")
    out.append("")
    for t, rows in by_tag.items():
        out += [f"\n## {t}\n", "| Method | Path | Summary | Query params | InfoWest key |", "|---|---|---|---|---|"]
        for m, p, s, dep, q in sorted(rows, key=lambda r: (r[1], r[0])):
            s = s.replace("|", "/") + (" **(deprecated)**" if dep else "")
            # Probes were reads, so writes to a probed path stay blank.
            probe = PROBED.get(p, "") if m == "GET" or (m == "POST" and p in READ_POSTS) else ""
            out.append(f"| {m} | `{p}` | {s} | {', '.join(q)} | {probe} |")
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({n} operations)")


if __name__ == "__main__":
    main()
