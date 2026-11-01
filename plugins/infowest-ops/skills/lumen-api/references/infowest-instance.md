# InfoWest, FFH and Lumen: accounts, records, known gaps

Verified 2026-12-16 from Intacct (E19), invoice PDFs and NetBox; the NetBox and FFH sections on
2026-12-18. Re-check before relying on it. Dollar figures are left out on purpose: query Intacct for them.

## How Lumen bills InfoWest (Intacct entity E19)

| Intacct vendor | GL account | Bill number | What it is |
|---|---|---|---|
| Level 3 Communications, LLC (`FFSGV000422`) | 53021 Network operations | 9-digit Lumen invoice number; account `1-KHE91` | IP, Ethernet and transport (the 100G waves). Should come through the Customer Bill API. |
| CenturyLink QCC (`FFSGV000205`) | 53001 Cellsite, circuits | 9-digit Lumen invoice number | Small fixed monthly service. Should come through the Customer Bill API. |
| CenturyLink - UT (`FFSGV000838`) | 53001 Cellsite, circuits | `3207IZW1-S-<julian>` | "Qwest dba CenturyLink-UT (Lumen Access Billing)": CABS Interstate Special Access, ACNA `IZW`, BAN `5107IZW1S3`, about 15 circuits with CLS IDs like `69.KJFS.nnnnnn..MS`. Not reachable with our API key (404/403, 2026-12-17). |

Inactive or unused: `Lumen` (`FFSGV000435`, inactive) and `CenturyLink` (`FFSGV000204`). `CenturyLink/Damage
Claims` (`FFSGV001504`) is for cable-damage claims, not circuits.

Each AP bill carries the invoice PDF: `ap_attachments` (vendor, date range) and then `read_bill_file`.
The Level 3 PDF's service-level detail is on pages 5–7. The CenturyLink - UT circuit list is on page 7.

## Fiber Fast Homes (Intacct entity E16)

FFH's Lumen invoices are billed in InfoWest's name but paid by FFH, under Intacct vendor `Lumen`
(`FFV000171`). Two billing accounts, under two customer numbers that the same API key reaches:

| BAN | Customer number | What it covers |
|---|---|---|
| `5-1SZHJWPR` | `1-23N-2913` (shared with InfoWest's `1-KHE91`) | FFH's Florida, Texas, Georgia and North Carolina waves and 100G DIA |
| `5-VYVTZ38Q` | `3-3L0FCNJF2B` (Lumen enterprise ID 12219161) | FFH's California DIAs and the Atlanta to Monroe, NC wave |

`Lumen Acct 51SZHJWPR` (`FFV000621`) is an inactive vendor. Run `pull` per BAN with the matching
`--customer`, then `recon --data` on each pull's folder.

## NetBox

- **InfoWest** (netbox.infowest.com): providers `Lumen` (id 1) and `Century Link` (id 5) are kept apart on
  purpose. CABS circuits sit under Century Link on provider account `5107IZW1S3`, since that bill and its
  circuits are outside the Lumen API. Lumen circuits sit under Lumen on `1-KHE91`. Lumen waves are stored by
  9-digit Lumen service ID (`4458xxxxx`, `4494xxxxx`), CenturyLink circuits by CLS ID.
- **FFH** (netbox.ffh.infowest.com): provider `Lumen` (id 1), with provider accounts `5-1SZHJWPR` and
  `5-VYVTZ38Q`.
- Both were reconciled to Lumen's inventory, orders and bills on 2026-12-18 (changelog message "Lumen API
  reconcile 2026-12-18"). Circuits being cancelled are status `deprovisioning`.

## Known gaps (2026-12-18)

- Three 100G CLS circuits seen only in router configs (`69.KJFS.931907`, `948150`, `948155`) are on no bill
  we can read, so they have no provider account.
- The December 2026 Level 3 invoice showed a past-due balance carried forward (seen 2026-12-16; `recon`'s
  `PAST_DUE` shows whether it is still there).
