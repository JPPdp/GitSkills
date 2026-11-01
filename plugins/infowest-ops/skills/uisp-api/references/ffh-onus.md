# FFH ONUs on UISP

Fiber Fast Homes runs two kinds of OLT:

| OLT | Managed in | Skill |
|---|---|---|
| Ubiquiti (UISP Fiber OLT) | FFH UISP (`--instance ffh`) | this one |
| Calix | FFH's Calix SMx | calix-smx-api (`--instance ffh`) |

A question about "all of FFH's ONTs" needs both halves. LibreNMS's `ffh` instance (librenms-api)
polls both kinds of OLT over SNMP and is the quickest whole-network view of light levels; UISP and
SMx have the per-ONU detail.

## What's there (live, 2026-10-28)

- 2,287 devices: 15 OLTs (all `UISP Fiber OLT`, all active) and 2,272 ONUs (2,245 `UISP Fiber
  Loco`, 26 `Wave Fiber ONU`, 1 `UISP Fiber Instant`).
- ONU status: 2,068 active, 179 disconnected, 24 disabled, 1 unauthorized.
- Every ONU has `olt_id`, PON `port` (1 to 8), `rx_dbm`, `tx_dbm`, `last_seen`, serial and MAC.
  Active ONUs ranged -35.2 to -9.7 dBm RX; 16 were below -27 and 39 below -25. A disconnected or
  disabled ONU keeps its last reading, and a few read exactly 0 (no reading).
- 18 sites, all type `site`: one per community, and an OLT serves 1 to 5 of them.
- `onus` takes about 35 seconds for all 2,272 (one call per OLT); `--olt <id>` is quicker.

## Reaching it

The server is `https://172.31.1.244`, a private address on FFH's network: connect the FFH VPN
first. A timeout means the VPN is down, not that UISP is. Through a local tunnel, set
`UISP_FFH_URL=https://localhost:<port>`; the server's self-signed certificate won't match, so that
also needs `UISP_FFH_INSECURE=1` (or `UISP_FFH_CA_FILE` with a certificate that names the address).
The iw-mcp Gateway can't reach it without a network path into FFH, which doesn't exist yet.

## ONU names

2,168 of 2,272 ONU names are `(<n>) <service address>`, with spaces or underscores, e.g.
`(17) 101 Example Ln`. `<n>` runs 0 to 464 and repeats across OLTs: it is a per-OLT or per-lot
number, **not** a Sonar account ID (FFH's Sonar IDs are small, so a lookup on it finds an unrelated
account; checked 2026-10-28, 0 of 29 addresses matched). The other 104 are free text.

## Joining an ONU to an FFH Sonar account (verified 2026-10-28)

1. **MAC, where Sonar has it.** FFH Sonar's `Ubiquiti ONU` inventory model (id 2) stores one field,
   `MAC Address` (field id 1), on 128 items, all assigned to service addresses. 122 of the 124 with
   a MAC matched a UISP ONU's `identification.mac`. The serial never appears in Sonar. Only about
   5% of UISP's ONUs are in Sonar inventory, so this covers few.
2. **Service address from the ONU name, for the rest.** Strip the `(<n>)` prefix, search Sonar
   `addresses(addressable_type: Account, type: PHYSICAL)` on `line1` with the house number and the
   first street word (`"101 Example"`), then keep only results whose first two `line1` tokens equal
   those two words. On a 30-ONU sample that left exactly one account for 26 and none for 4. Two
   traps:
   - Sonar's partial `line1` search is loose (a median of 58 hits for a number plus street word, up
     to 230), so the client-side filter is required.
   - A partial search on the house number alone returns nothing.
   On the MAC-matched ONUs, the name's house number agreed with the Sonar address for 35 of 40.

### `scripts/ffh_onu_accounts.py` (run 2026-11-11, re-run after review the same day)

It reads all of FFH Sonar's PHYSICAL account addresses (14 pages of 500) and the `Ubiquiti ONU`
inventory once, then joins locally, so it never uses Sonar's loose search. Name matching runs in
order, and at each step a Bulk Tenant Master account sharing the address gives way to the home's
own account. A leading or trailing direction, or a unit (`Unit 5`, `#5`), that contradicts the Sonar
address rules out `street`, `address` and `fuzzy`; one side leaving it out doesn't. Only the
trailing street suffix is dropped, and `fuzzy` skips numbered streets. On all 2,275 ONUs:

| Match | ONUs | Meaning |
|---|---|---|
| `mac` | 124 | Sonar inventory MAC, on an account's service address |
| `street` | 1,777 | House number + whole street name (Dr = Drive) matched one account |
| `address` | 235 | No street match; house number + first street word matched one account |
| `fuzzy` | 40 | One account at that house number has a street name at least 80% similar |
| `ambiguous` | 5 | More than one account still fits |
| `none` | 94 | No MAC record; 47 names aren't street addresses (free text or a bare house number), 47 match no Sonar account address |

2,176 of 2,275 resolve to one account. `name_conflict` is set on 4 MAC matches whose name points
at a different account (`name_account`): one of the two records is wrong.

The table and accuracy are from the merged version, with the direction, unit and suffix checks
added in review. Against the pre-review run, the net change was `street` -4, `address` +3 and
`none` +1; `mac`, `fuzzy`, `ambiguous` and the 4 name conflicts held.

Accuracy, using the 124 MAC matches as ground truth: name matching picked the same account for 117,
a different one for 4, and gave no answer for 3, the same as before the review checks. The first
version (house number + first street word only, 2026-10-28) got 104 right, 4 wrong and 16
unanswered, and left 56 ONUs ambiguous: most were two homes sharing a house number and first street
word on different streets.

Of the 56 ambiguous ONUs that first version left, 50 were resolved by the whole street name. Of the
unmatched, 40 were spelling or abbreviation differences that `fuzzy` now catches. 88 accounts got
more than one ONU in the first run; 86 of those were within one UISP site (likely a replaced ONU
still listed), only 2 spanned sites.

UISP sites are communities, not homes, and carry no address or CRM link, so they don't identify an
account. Calix ONTs are joined through FFH Sonar custom field 39 (Calix SMx subscriber ID) on the
SMx side.
