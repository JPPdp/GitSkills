# Upstream LibreNMS API docs (vendored)

The `.md` files in this directory are verbatim copies of `doc/API/*.md` from
https://github.com/librenms/librenms — the source of https://docs.librenms.org/API/.
They describe every endpoint (GET and write) with routes, parameters, and example
responses. They are kept here so the skill works offline and so a reference exists for
the exact API version InfoWest runs.

| | |
|---|---|
| Upstream commit (last change to `doc/API/`) | `0367517c065f11cc0d0e4cdcb66cc3264fc5d54e` |
| Upstream commit date | 2026-08-14 |
| Synced | 2026-09-08 |
| InfoWest LibreNMS version at sync | 26.9.0-dev.83 (`/api/v0/system`) |

## Reading order

Start with `../endpoint-catalog.md` — a one-table index of all 141 routes with the HTTP
method, the upstream page to read, and whether the route was verified against
librenms.infowest.com. Open a page here only when you need parameter details or an
example response body for a route the bundled CLI has no subcommand for (use `raw`).

`v1.md` describes a planned future API and does not apply to `/api/v0`.

## Sync procedure

```bash
for f in ARP Alerts Bills DeviceGroups Devices Inventory Locations Logs PollerGroups Pollers \
         PortGroups PortSecurity Port_Groups Ports Routing Services Switching System index v1; do
  curl -sL "https://raw.githubusercontent.com/librenms/librenms/master/doc/API/$f.md" -o "$f.md"
done
curl -sL "https://api.github.com/repos/librenms/librenms/commits?path=doc/API&per_page=1" \
  | python3 -c "import json,sys; c=json.load(sys.stdin)[0]; print(c['sha'], c['commit']['committer']['date'])"
```

Then update the table above, and re-check `../endpoint-catalog.md` against
`routes/api.php` upstream (the authoritative method + route list; the docs lag it) and
against the live route map (`librenms.py raw ''`). Routes that 500 or 404 on the InfoWest
instance are recorded in `../librenms-api.md` — re-probe those after a LibreNMS upgrade.
