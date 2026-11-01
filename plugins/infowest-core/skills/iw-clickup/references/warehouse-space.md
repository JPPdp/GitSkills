# IW-Warehouse Space Reference

**Space ID:** `90090043122`

Purchasing works here. Every purchase request becomes a task in the Requisition list, and
once ordered it carries the Intacct PO number. For anything about open POs, shipments or
what's about to be invoiced, this list is more current than Intacct, whose PO dates are set
at ordering and never updated. Conventions below were read from the live list on 2026-10-16.

## Requisition list

| Item | ID |
|---|---|
| Folder: Requisition | `90100971356` |
| List: 📋 Requisition | `900900444243` |
| Vendors list (target of the `Vendor` relationship field) | `901300619815` |

### Custom fields

| Field | ID | Type | Notes |
|---|---|---|---|
| `SagePO#` | `9f83237f-98e4-4fd1-8446-c5635a8612c6` | short text | Intacct PO number without the backorder suffix (`IW26-00089`, while Intacct's open remainder is `IW26-00089-B1`). `Various` when one requisition spans several POs; empty before ordering. |
| `Date Needed` | `b4fd6552-81f5-4e3d-8c5c-45835d43a60a` | date | When the requester needs it, not when it ships. |
| `PO Vendor` | `d383a73d-86ce-46b4-a610-726d3bb8edd8` | dropdown | Vendor names differ from Intacct's (`WAVONLINE` / `ISP Supplies` vs `WAV LLC DBA ISP Supplies`); join on `SagePO#`, not vendor. |
| `Vendor` | `e99f8cc6-4ad2-48e2-b041-763617db9d71` | list relationship | Links to the Vendors list. |
| `Tracking number(s)` | `f5375fcc-9021-47fa-8b21-8317db8f9ae2` | text | Mostly empty. |
| `Shipping Carrier ` | `54431704-3295-4c62-8e0e-84713770cc14` | dropdown | Note the trailing space in the name. |
| `Ship To Location` | `0f3e06be-d312-42eb-9c1f-a618ab8aa468` | dropdown | |
| `PO Order Purpose` | `b493c43b-ba98-400a-83b1-bbd33cff8b94` | dropdown | Stock / Project / Both. |
| `Department` | `2feb0767-ff73-44c6-befd-3c70d62103be` | dropdown | Requesting department. |
| `Project Name?` | `ffe6bb57-a4b0-4428-a5a1-a9185bfc73c9` | short text | |

### Dates in the task itself

- **Task due date = expected ship / arrival date**, kept current by purchasing. Names like
  "due to ship 10/19" match it.
- **"30/60/90 = M/D" in the task name = when the vendor invoice is due** (e.g.
  `Restock 10/9 4 (30/60/90= 11/16)`; a year is added when it crosses into the next one,
  `1/22/27`). Variants such as `7/7/0 = 12/4/26` and `3/6/9 = 10/23` also appear; ask
  purchasing before treating those as payment dates. Most requisitions, including the large
  BEAD fiber orders, carry no payment date.
- Names also carry schedule notes: `Ship 11/25 & 12/30`, `ESD: 11/30/26`, `(3 sched lines)`.

### Statuses and what they mean for cash

| Status | Meaning |
|---|---|
| `planned`, `rfq sent` | Not ordered yet; no `SagePO#`. |
| `po confirmed by vendor` | Ordered, not shipped. |
| `in transit` | Shipped; invoice usually follows. |
| `on-hold - partial shipment` | Part received; the rest is open (Intacct's `-B` document). |
| `on hold - future line` | Scheduled release (blanket or scheduled lines); dates can slip. |
| `on hold` | Paused. Names like `(Old PO - IW26-00104)` mean the PO was replaced; the Intacct PO may still be open and shouldn't be counted. |
| `pending cert ppw` | Waiting on BEAD/BABA compliance paperwork before release. |
| `received at warehouse` | Here. Intacct often still shows the PO open until the receipt is entered, so an invoice is imminent. |
| `rejected` | Won't be paid; if Intacct still shows it open, purchasing should close it. |
| `complete` | Closed out. |

BEAD fiber orders sit under one parent task (`BEAD FIBER Orders`) with a subtask per PO.

## Matching to Intacct

`sage-intacct-api`'s `open-pos` lists open POs with a `basePO` column; join it to `SagePO#`.
On 2026-10-16 every one of the 83 open InfoWest POs had a requisition here. Read the open
tasks with `clickup_filter_tasks` (`list_ids: ["900900444243"]`, `include_closed: false`,
about 106 tasks over two pages), then fetch fields in bulk with `clickup_execute_operator`
`task.get_many`:

- Batches of about 35 IDs work; 106 IDs in one call failed with a 400.
- Fields come back under `data.fields` keyed by `field_id` (no names), and the due date under
  `data.time_mgmt.due_date`. A JMESPath `query` keeps the response small, e.g.
  `tasks[*].data.[id, name, status.status, time_mgmt.due_date, fields[?field_id=='9f83237f-98e4-4fd1-8446-c5635a8612c6'].value | [0]]`.
