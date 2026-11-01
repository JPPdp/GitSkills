# RADIUS + Sonar Data Pull

The data-pull half of the workflow: turn validated legal process into the RADIUS records that show which account held an address during each requested range, then pull the subscriber details from Sonar. Run it after Steps 1-4 of the main skill (classified, validated, defects resolved, details extracted). It needs Claude Code on a machine with SSH to the RADIUS servers, plus the infowest-dev pack (`sonar-api` for step 6; `ams-db` and `n8n-api` for the AMS fallback). The claude.ai copy of this skill can't run this half.

Everything here is CPNI under the legal process's nondisclosure terms. Case files stay in the case folder (default `~/Claude/radius-subpoena/cases/<subpoena number>/`); nothing about a request goes to Slack, ClickUp comments, email, or memory beyond the request-log fields in `infowest-specifics.md`.

Tools, relative to this skill's directory:
- `scripts/subpoena_radius.py`: stdlib Python 3.9+, runs locally. On Windows, `zoneinfo` needs `pip install tzdata` first.
- `remote/radius-subpoena-search`: the fixed, reviewed search that runs on each RADIUS server. Search terms reach it as data on stdin, never as code.

## Steps

1. **Build `targets.csv`.** One row per identifier × range: `id,value,start,end`, ISO 8601 with offset. Each row's `id` must be unique (1-32 of `A-Z a-z 0-9 . _ -`); the script refuses a repeat, since records are matched back to rows by id. `value` is an IPv4, IPv6, MAC, or RADIUS username; `end` may be blank for a point in time. Apply the timezone rules in `infowest-specifics.md` (an explicit zone next to the times beats the front page's default; `GMT-6` is written `-06:00`).
   **Done when:** the row count matches the identifier × range count you counted in the document, and the handler has confirmed the file.

2. **Flag what RADIUS can't answer**, before running anything: an IP with a source port (CGNAT: needs NAT logs), subscriber details (Sonar, step 6), and content (never in scope).

3. **Plan:** `python3 scripts/subpoena_radius.py plan targets.csv` shows each range in local time, the ±2 h search window (`--pad-hours`), and the daily log files needed on each server. Check the oldest requested date against each server's retention (`infowest-specifics.md`, "RADIUS Session Logging").

4. **Search both servers.**
   With the handler's own login and the script copied to their home directory on each server (check it matches the reviewed copy with `sha256` first): `python3 scripts/subpoena_radius.py patterns targets.csv --case N > payload.txt`, then for each server `ssh <server> '~/radius-subpoena-search' < payload.txt > results-<server>.txt`.
   (`subpoena_radius.py run` does both servers in one step, but only through a restricted `subpoena` forced-command key on the boxes, which isn't set up yet.)
   The search runs at lowest CPU priority and decompresses whole daily files: a 21-range FBI subpoena (18 files per server) took 15 min on tdcradiusbng and 39 min on d3cradiusbng.

5. **Report:** `python3 scripts/subpoena_radius.py report targets.csv results-*.txt > records.csv 2> coverage.txt`
   `records.csv` is a working view: any cell starting with `=`, `+`, `-` or `@` gets a leading `'` so a spreadsheet can't run router-supplied text as a formula. Quote values from the raw `results-*.txt` files, which are the evidence of record.
   **Done when:** every range is `COVERED` (one session and one user held the address from a record at or before the start to one at or after the end, no Stop in between) or has a written explanation, and every `MISSING FILE`, `ERROR`, `INCOMPLETE`, `UNVERIFIED MATCH (dropped)`, `UNKNOWN TARGET`, and `NO TIMESTAMP` line is resolved or explained. A `CHECK` with the same user reconnecting mid-range is still attributable; record the reconnect times.

6. **Sonar lookup.** The RADIUS username (`accountID@infowest.net`, `accountID@gofiber.iwfiber.net`) gives the account number; Sonar's account ID is the same number as AMS's `accountID`. Use the `sonar-api` skill's `scripts/sonar.py` with a read-only query for exactly what the document asks for: `accounts(id:)` with `name`, `activation_date`, `created_at`, `account_status`, `addresses` (PHYSICAL = service, MAILING = billing), `serviceable_address_account_assignment_histories` (was the address the same during the requested ranges?), `contacts` with phones and email, and `account_services`. If the account is no longer active, pull `logs` and `disconnection_logs` to date the status change; the response states "no longer a customer since <date>". Keep saved JSON to what was asked; trim log dumps to the status-change evidence.

7. **Hand off** to Step 7 of the main skill: the response uses Template 1 (`response-templates.md`) with the RADIUS username, router MAC, IPv6 prefix, and a session line. The per-range coverage table stays internal (validation report / case file) unless the document asks for session detail.

## How matching works

- Log files are `/data/radiator/logs/bng.infowest.detail.YYYY-MM-DD.xz` on both servers; the current day may be uncompressed. Record headers and file dates are Mountain local time; the `Timestamp` attribute is epoch. The search window also covers the UTC dates in case rotation ever changes.
- Accounting is split across the two servers and partly duplicated; the coverage verdict dedupes, and both servers must be searched.
- Sessions run for months (`Acct-Session-Time`). Proof of who held an address comes from the hourly `Alive` interim records on either side of a range.
- IPv4 must match `Framed-IP-Address` exactly. IPv6 matches the delegated prefix (/56 today) that contains the address. A MAC matches `client-mac-address` or `Calling-Station-Id`.
- **Router MAC** (`router_mac` = `client-mac-address`, with `router_vendor_class` = `dhcp-vendor-class`): warrants usually ask for it, and these detail logs are its only history (AMS keeps only the live session in `radius.RADONLINE`). It is the customer router when the radio/ONT bridges; in routed mode it is the radio/ONT itself. The vendor class and the account's router service in Sonar usually settle which. `Framed-Interface-Id` is derived from the same MAC (EUI-64) and corroborates it. `access_device_id` (`Calling-Station-Id`) is the radio/ONT, not the router.

## AMS (optional)

The account number is normally readable from the RADIUS username. When it isn't, the `ams-db` skill maps `users.userID` → `users.accountID` (use `accountID`, not the newer `account_id`). From a workstation with no direct DB grant that runs through the `n8n-api` skill's `probe sql`, which needs `IWBOT_EVAL_TOKEN` and `N8N_SCRATCH_FOLDER` in `~/.config/infowest/.env`; never fall back to `--no-auth` for a legal-process lookup.
