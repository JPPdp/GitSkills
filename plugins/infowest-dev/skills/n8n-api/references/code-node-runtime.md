# Code node runtime on n8n.infowest.com (task runners)

What a Code node body can and cannot do on this instance, probed in throwaway workflows
2026-08-26 to 2026-09-03 (n8n 2.x, exact build not recorded; re-check after upgrades; native task runners). Read this before writing or
pushing a Python Code body, and before blaming your own code when a node fails with no
Python traceback. The JavaScript notes are at the end.

## Python: the native runner does a static scan before it runs anything

`pythonNative` runs on n8n's `PythonTaskRunnerSandbox`, an out-of-process runner, not
Pyodide. Before executing, it scans the whole script's AST for imports, and a disallowed
stdlib import fails the node outright — wrapping it in `try/except` does not help, because
the scan fires on the `import` statement whether or not it would ever run. The allowlist is
this instance's config (`N8N_RUNNERS_STDLIB_ALLOW` for stdlib, `N8N_RUNNERS_EXTERNAL_ALLOW`
for packages, set in the runners container's env), not a fixed n8n list. The error names it in
full:

```
Line 1: Import of standard library module 'sys' is disallowed. Allowed stdlib modules:
abc, array, base64, binascii, bisect, calendar, collections, contextlib, copy, csv,
dataclasses, datetime, decimal, difflib, enum, fnmatch, fractions, functools, gzip,
hashlib, heapq, hmac, html, html.parser, io, itertools, json, math, operator, pathlib,
pprint, random, re, secrets, shlex, statistics, string, struct, textwrap, time,
traceback, types, typing, unicodedata, urllib.parse, uuid, warnings,
xml.etree.ElementTree, zlib
```

Notably absent: `sys`, `platform`, `os`, `zoneinfo`. Either add the module to
`N8N_RUNNERS_STDLIB_ALLOW` on the runners container (an admin change, then restart the
runners) or, for IANA timezone work, use a JavaScript Code node via Luxon
(`$now.setZone(tz).hour`).

Third-party packages are gated separately, at runtime: `import pandas` raises
`SecurityViolationError('Security violation detected')` (a runtime block, not a
`ModuleNotFoundError`), so plan aggregation in plain lists/dicts or `statistics`.
`jinja2` (3.1.6) imports fine for templating. Packages follow `N8N_RUNNERS_EXTERNAL_ALLOW`
and what the runners image installs, so a package that imports locally proves nothing about
the server; probe it in a Scratch workflow first.

## Python: `_items` is the only helper, and there is no cross-node access

These probes ran in "Run Once for All Items" mode. The helper names n8n's Python docs
describe are mostly missing here; `_item` presumably exists in "Run Once for Each Item" mode
(unverified on this instance):

| name | result |
|---|---|
| `_items` | available: a list of `{"json": {...}, "pairedItem": ...}` dicts; return `[{"json": {...}}, ...]` |
| `_input`, `_json` | `NameError` |
| `_('Node Name')` | `NameError: name '_' is not defined` — Python has no cross-node access at all |
| `type()`, `globals()` | `NameError` — builtins are restricted, not just modules |

Confirmed working: `str int float len sorted set dict min max sum round isinstance repr any
all enumerate zip range list abs`, f-strings, `%` formatting, `try/except`, `raise`, and the
allowlisted modules (`json`, `re`, `datetime` including `fromisoformat` on offset-bearing
strings, `statistics`, `collections`).

So a Python node sees only its own input items. Anything it needs from another node has to
be assembled into that input by an upstream JavaScript Code node, which keeps
`$('Node Name').all()` / `.first()`. A node written around `_input` or `_("Node")` dies on
its first run.

## Python: datetime arithmetic segfaults the runner at data volume

Once a large structure built by the node is live (observed with ~16k `(datetime, value)`
tuples from a two-day pull), the first evaluation of certain `datetime` constructors kills
the runner:

```
Task subprocess exited with code -11
  at PythonTaskRunnerSandbox.runUsingIncomingItems (.../Code/PythonTaskRunnerSandbox.ts:69:30)
```

That is SIGSEGV: no traceback, no partial output, the node simply fails, the same as an
import-scan violation. It is not memory pressure (an 8 MB ballast list passes) and not payload
size (the runner deserializes tens of thousands of input rows fine); it is the combination of
a big live structure and one of these primitives:

| primitive | with a big structure live |
|---|---|
| `date`/`datetime` `+`/`-` `timedelta` | crashes |
| `date.fromordinal` | crashes |
| `datetime.fromtimestamp` | crashes |
| `datetime.combine` | crashes |
| `date(y, m, d)` / `datetime(...)` direct constructors | fine |
| `datetime.fromisoformat` (incl. a thousand fresh objects) | fine |
| `.date()`, `.hour`, `.weekday()`, `.isoformat()`, comparisons | fine |
| `statistics.median`, `max(key=...)`, `sorted`, `defaultdict` | fine |

Small inputs never trip it, which is why an empty-state test run passes and the first real
run fails. Do calendar arithmetic with integer math and direct constructors: a
`_days_in_month` plus `_shift_day` helper covers "N days ago" and month boundaries without
`timedelta`. If the window bounds are computed before the big structure exists, `timedelta`
is fine there; keep it out of anything that runs after.

## JavaScript: no `process`

`typeof process === "undefined"` in a `javaScript` Code node: no `process.env`, no
`process.versions`, so there is no way to read `N8N_VERSION` or any environment variable
from inside a node (`$env` is blocked too, see `platform-gotchas.md`). Pass values in through
a Set node or a credential. `require('crypto')` does load (`infowest-instance.md`, "Code node
built-ins"); other Node built-ins are unverified here.

The n8n version itself is not readable from either sandbox or from the unauthenticated
`/rest/settings`; use the UI (Settings > About) when a task needs it.
