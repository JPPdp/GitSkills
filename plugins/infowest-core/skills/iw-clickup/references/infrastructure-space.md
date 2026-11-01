# Infrastructure Space Reference

**Space ID:** `901310787982`

Covers fiber builds, wireless installs, tower sites, permitting, construction, and fiber splicing. Closely related to NetOps but focused on physical plant and construction rather than network operations.

## Folders and Lists

### Fiber Builds (folder `901313676264`)
| List | ID |
|---|---|
| Business Drops | `901320408757` |
| Residential Drops | `901320408503` |
| Backbone Builds | `901320408678` |
| City/Government Contracts | `901320408695` |
| UDOT | `901320549948` |
| Fiber Install Checks | `901321178162` |
| Fiber Build Bill Backs | `901322781143` |
| Fiber Projects | `210242731` |

### H-InfraOps-Customer (folder `90130513416`)
*Customer-facing fiber work.*
| List | ID |
|---|---|
| Fiber Bids | `381092534` |
| Fiber Re-contract / Rebuilds | `900900640603` |
| Fiber Customer Builds | `900900466190` |
| GoFiber Business Upgrades ("Calix Swaps") | `900100943645` |

### Wireless Builds (folder `901313676273`)
| List | ID |
|---|---|
| Residential Installs | `901320408522` |
| Business Installs | `901320408781` |

### Permitting (folder `901313676291`)
| List | ID |
|---|---|
| City Permits | `901320408551` |
| UDOT/ADOT Permits | `901320409078` |
| Permitting Documentation | `901320409090` |
| Franchise Agreements | `901322775937` |
| Randon Tasks | `901325036589` |

### Construction & Drills (folder `901313676308`)
| List | ID |
|---|---|
| Trenching Builds | `901320409129` |
| HDD Bore Builds | `901320409140` |
| ProCom/Dixie Power | `901320409152` |
| Build Conduit Projects | `901322779644` |
| MDUs/Subdivision | `901320409185` |
| Town/City Buildouts | `901322849646` |
| UETN | `901320814802` |
| Network Maintenance | `901320814890` |
| BEAD | `901320814820` |
| BEAD Submission Tracker | `901325794272` |

### Towers/Tower Sites (folder `901313676316`)
Tower sites are organized by region (STG=St. George, CDC=Cedar City, RCH=Richfield, OVR=Overton) and work type (Issues, Maint., Builds, Decom).

| List | ID |
|---|---|
| Tower Agreement Active Sites | `901307484429` |
| Tower Maintenance | `901320409017` |
| Tower Contracts | `901320409057` |
| Tower Sites-STG Issues | `901320814848` |
| Tower Sites-STG Maint. | `901322775108` |
| Tower Sites-STG Builds | `901322775165` |
| Tower Sites-STG Decom | `901324623365` |
| Tower Sites-CDC Issues | `901320814855` |
| Tower Sites-CDC Maint. | `901322775198` |
| Tower Sites-CDC Builds | `901322775227` |
| Tower Sites-CDC Decom | `901324623399` |
| Tower Sites-RCH Issues | `901320814864` |
| Tower Sites-RCH Maint. | `901322775255` |
| Tower Sites-RCH Builds | `901322775265` |
| Tower Sites-RCH Decom | `901324623416` |
| Tower Sites-OVR Issues | `901324623460` |
| Tower Sites-OVR Maint. | `901324623469` |
| Tower Sites-OVR Builds | `901324623477` |
| Tower Sites-OVR Decom | `901324623480` |

### Tower Site Analysis (folder `110236507`)
| List | ID |
|---|---|
| New Site Analysis | `164231703` |
| Rejected | `240027708` |
| Rejected Good Sites | `900900504899` |
| On Hold | `240027706` |
| Approved to Build | `182158155` |

### Engineering (folder `901313676331`)
| List | ID |
|---|---|
| JUC Logs | `901324385592` |
| Engineering | `901322788609` |

### Bidding (folder `90131228001`)
| List | ID |
|---|---|
| Bid Requests | `901302351993` |
| Rejected Requests | `901305383012` |
| Bids Ready | `901311625091` |
| Signed Projects | `901305383018` |

### Fiber Splicing (folder `901313677976`)
| List | ID |
|---|---|
| Active Splicing Builds | `901320411076` |
| QA & Verification | `901320411097` |
| Quality Control Checklist | `901306178916` |
| Splice Records Library | `901320411179` |
| Maintenance/Re-Splice Builds | `901320411199` |
| Training & Standards | `901320411223` |

## Notes
- Tower site naming convention: `Tower Sites-[REGION] [TYPE]` where region = STG/CDC/RCH/OVR and type = Issues/Maint./Builds/Decom.
- Randon Anderson (`38528118`) manages much of the Infrastructure/permitting work.
- BEAD compliance work sits in Construction & Drills — also check InfoWest Operations space for BEAD BSL/OP/AOP lists.
- Fiber splicing operations are their own folder with QA and records tracking separate from build tracking.
- **Network Maintenance** (`901320814890`) is where occasional fiber outages and maintenance land (e.g. `Fiber Outage - <device> (SGU.FIBER.MANT)`). Most of its recent activity is year-long `General`/`Admin` time-tracking buckets that update constantly, so drop those titles before treating it as a work queue. Titles and descriptions can name businesses and addresses. `Maintenance/Re-Splice Builds` has been dormant since mid-2026 (2026-09-25).

---

## List-Level Workflow Details

### Tower Sites-[REGION] Issues — Statuses & Fields

**Task type:** Task

**Statuses:** `new`, `planned`, `scheduled`, `post check`, `complete`, plus `ON HOLD` for waiting-on-parts or deferred work (verified on STG/CDC/RCH, 2026-09-25)

The Issues lists can hold a lot of tasks (92 in STG alone). ON HOLD is common for waiting-on-parts or deferred work.

**Custom Fields:**

| Field | Type | Values / Notes |
|---|---|---|
| Dispatch Team | Dropdown | `NOC`, `InfraOps-SGU-CDC`, etc. |
| Severity | Dropdown (REQUIRED) | `Critical - Multi-Area`, `High - Dispatch Now`, `Medium - Next Day`, `Low - No Impact`, `Informational` |
| projectID | Text | e.g., `SGU.TOWERS`. A region project code, **not** a site |
| Region | Dropdown | `SGU`, `CDC`, `RCH`, `OVR`, `AZ` |
| Site | **Labels** (multi-select) | Value is an array of option UUIDs. Option names are under `type_config.options[].label` and carry the AMS alias, e.g. `SGU Webb Hill (SGU.WBH)`. **Usually empty**: read the site from the task title instead |
| Network Scope | Dropdown | Same values as NOC incidents; usually unset |

**Finding the site of a tower task:** the title is the reliable source. It names the site in quotes (`Check/Replace SFP for "Webb Hill" cn28 AP4`), town-prefixed (`SGU Main Street Tank`), by AMS code (`(CDC.WQF)`, `CDC.BPW-AP4`), or bare, and sometimes names two sites (`"X" to "Y"` for a backhaul link). Codes like `SGU.TOWERS`, `CDC.TOWER.MANT` and `SGU.FIBER.MANT` are project codes; never treat them as sites. Through the API, drop-down values come back as the option's `orderindex` integer, so decode them from the list's `/field` response. Cause of Outage and Customer Downtime exist only on the NOC Incidents list, not here.

### Tower Sites-[REGION] Maint. — Statuses & Fields

Planned field work, not outages. STG is the busiest; the OVR Maint. list has never had a task (2026-09-25). The lists have **no Severity or Dispatch Team** fields. They use `Location` (required drop-down: STG/CDC/RCH/AZ/ID/NV/OTHER) and `Region` as the region, plus the same mostly-empty `Site` labels field, which the RCH Maint. list lacks entirely. Maintenance windows aren't structured: `due_date` is date-only, `start_date` is normally null, and overnight work shows only in titles and descriptions. Many open tasks carry long-past due dates, so filter "current work" by open status, not by due date.

Tasks frequently include photo attachments from field techs (uploaded via ClickUp mobile). Activity comments reference battery replacements, UPS checks, fan failures, and similar tower maintenance.

### Fiber Builds > Residential Drops — Statuses & Fields

**Task type:** Task

**Statuses:** `CONSTRUCTION`, `INTAKE`

**Custom Fields:**

| Field | Type | Values / Notes |
|---|---|---|
| Location | Dropdown (REQUIRED) | `STG`, `CDC`, etc. |
| projectID | Text | e.g., `SGU.RES.DROP` |
| Region | Dropdown | `SGU`, `CDC`, etc. |
| Project Manager | Dropdown | e.g., `Gabby Tremblay` |
| AUTOMATED JOBCODE | Text | — |
| MIDDLE | Text | — |

Task names follow the pattern: `[Address] [Type]` (e.g., "123 S 400 E Aerial drop", "White Fence 123 North 400 West Trench"). Type indicates aerial vs. trench construction method.

Field techs track time on tasks and post completion photos with splice/NID details.

### Fiber Builds > Fiber Projects — Statuses & Fields

**List ID:** `210242731` (task counts drift — pull live with `clickup_filter_tasks` if needed)
**Task type:** Task

**Statuses:** `in progress` (17), `new` (10), `planned` (8), `complete` (varies)

Fiber Projects is the heaviest list in Infrastructure. Projects are long-running (months to years), often with multiple sub-tasks. Range from major infrastructure builds (Sand Hollow Water Treatment, Amber Industrial Park) to smaller single-address projects.

**Notable active projects:**
- Sand Hollow Water Treatment (IIW-1994, high priority, SGU region)
- Amber Industrial Park CDC.AMBIPK (IIW-326)
- Washington, Finley Farms (IIW-2280, high priority)
- Copper Valley (IIW-1996)
- Cedar City builds: Bulloch Drug, 210 N 300 W, IW Cedar City Office
- Virgin Fiber Build, Rockville Fiber Build (future builds)
- Richfield to Glen Anna, Salina (planned expansions)

**Custom Fields:**

| Field | Type | Values / Notes |
|---|---|---|
| Progress | Progress bar | 0-100% (auto-calculated from subtask completion) |
| Region | Dropdown | `SGU`, `CDC`, `RCH`, `OVR`, `AZ` |
| AUTOMATED JOBCODE | Text | — |
| MIDDLE | Dropdown | `BIZ`, `MDU`, `MIDMILE`, `TOWERS`, `OTHER`, `DROP`, `TOWN`, `ADMIN` |
| Location | Dropdown (REQUIRED) | `STG`, `CDC`, `RCH`, `AZ`, `ID`, `NV`, `OTHER` |
| projectID | Text | — |
| Customer Name | Text | e.g., "WCWCD" |
| Contact Phone - Cell | Phone | — |
| Contact Name | Text | — |
| Fiber Drop Stage | Dropdown | Same legacy 6-stage as Fiber Install Checks |
| Fiber Drill Stage | Dropdown | `Permitting`, `Scheduled`, `Drill in Progress`, `Post-Engineering`, `Invoicing`, `Invoice Sent`, `Invoicing Paid` |
| Customer Type | Dropdown | `Residential`, `Commercial` |
| Service | Dropdown | `Standard Wireless`, `FiberWave`, `GoFiber`, `Dedicated Microwave`, `VoIP`, `Security` |
| Phase | Dropdown | `Active`, `Under construction`, `Planning`, `Brown field` |
| Fiber Status | Dropdown | `N/A`, `CONDUIT`, `CONDUIT WITH FIBER`, `FIBER NEARBY`, `AWAITING DATE`, `MADE CONTACT` |
| Project Manager | Dropdown | `Gabby Tremblay`, `Chandler Neil`, `Joey Santos` |
| Sonar Account | Text | Links to Sonar billing system |
| Physical Address | Text/Location | — |
| Units | Number | Rarely populated |
| Plans / Plats | Attachment | Engineering docs |
| GPS Coordinates | Text | — |
| Actual Completion Date | Date | — |

**⚠️ No passings fields exist on this list.** For passings data, check Sonar or Vetro.

Sub-tasks inherit some fields but may have independent statuses (e.g., permitting sub-task at "Permit" status while parent is "IN PROGRESS"). Sub-tasks frequently include: trenching permits, cabinet installations, splice plans, E7 installations, site visits.

**Key people in Fiber Projects:**
- Shalaine Coleman (watcher/admin on nearly all, ID `57088147`)
- Crosby Brough (splicing plans, infrastructure, ID `32236656`)
- Chandler Neil (cabinet installs, NOC-adjacent work, ID `32216892`)
- Gabby Tremblay (project manager, ID `32233080`)
- Dallin Pead (engineering/estimates, ID `81919788`)
- Randon Anderson (permitting/infrastructure, ID `38528118`)
- Rick Twitchell (permitting/construction/drilling, ID `38528117`) — departed Jul 2026; ID appears on historical tasks only

### Fiber Builds > Business Drops

Similar structure to Residential Drops but for commercial fiber installations. Same field set, different projectID patterns.

### Fiber Builds > Fiber Install Checks — Statuses & Fields

**List ID:** `901321178162` (the largest list in Infrastructure; counts drift — pull live if needed)
**Task type:** `Fiber Build` (not Task or Ticket)
**Custom ID prefix:** `IIW-` (e.g., IIW-1722). The earliest are IIW-135 and IIW-136; numbers keep growing.

This is the heaviest, most field-rich list in Infrastructure. Tasks are auto-created by the InfoWest API (`32289444`) when a fiber install job is opened in Sonar. Field techs then update fields, track time, and post materials/footage comments as work progresses.

**Active task breakdown (Mar 2026):** ~42 intake, ~38 installation, ~5 construction, ~2 other active states.
**Statuses:** `intake`, `installation`, `construction`, `complete`, `Drop Scheduled`, `Drop Complete`, `Installation Complete`

**Throughput:** ~60-70 completions/month during peak periods (Dec 2025, Jan 2026). Residential new installs (month-to-month) are ~63% of all jobs, fiber optic upgrades ~17%, business installs ~11%.

Note: The list view is typically grouped by `Build Drop Stage` (a custom field), not by ClickUp task status, which can cause confusion.

**Build Drop Stage** (dropdown, the primary workflow tracker):
1. `Check for Availability`
2. `Drop Scheduled`
3. `Drop Complete`
4. `Bluestakes Submitted`
5. `Splice Complete`
6. `Installation Complete`

**Fiber Drop Stage** (legacy dropdown, similar but different values):
1. `Check for Fiber Availability`
2. `FIBER DROP SCHEDULED`
3. `FIBER DROP COMPLETE (Ready for Splicing)`
4. `BLUE STAKES SUBMITTED`
5. `FIBER SPLICE COMPLETE (Ready for Install Scheduling)`
6. `INSTALLATION COMPLETE`

**Build Region/Area** (dropdown): `SGU`, `CDC`, `RCH`, `ANA`, `ELS`, `ENO`, `MON`, `HUR`, `TOQ`, `WAS`, `OTHER`

**Infrastructure Job Type** (dropdown): `Project`, `Pre-Engineering/Bids`, `Permit`, `Fiber Engineering`, `Drill`, `Fiber Construction`, `Conduit Drops`, `Splicing`, `Projections`, `Fiber Drop`, `Installation`, `QA`

**Build Category** (dropdown): `Commercial`, `Residential`

**Full Custom Field Inventory** (🛠️ prefix = Fiber Build type fields):

| Field | ID | Type | Notes |
|---|---|---|---|
| 🛠️ Build Project Name | `590bf89b-...` | text | — |
| 🛠️ Build Location | `20ecf48d-...` | location | Full address with lat/lng |
| 🛠️ Build Project Manager | `f74fb3be-...` | users (single) | — |
| 🛠️ Build Region/Area | `0d7fb995-...` | dropdown | 11 regions |
| 🛠️ Build Job Code | `c57c9ca6-...` | text | e.g., `MON.RES.DROP` |
| 🛠️ Build Drop Stage | `943b2578-...` | dropdown | 6-stage workflow |
| 🛠️ Build Sonar Account Name | `4ad562be-...` | text | Customer name |
| 🛠️ Build Sonar URL | `96025765-...` | url | Link to Sonar account |
| 🛠️ Build Sonar JobID | `6c5f7fff-...` | number | Sonar job reference |
| 🛠️ Build Sonar Account Number | `57390139-...` | number | Sonar acct number |
| 🛠️ Build Contact Name | `fe875937-...` | text | — |
| 🛠️ Build Contact Phone | `ea39c3b4-...` | phone | — |
| 🛠️ Build Due Date | `c70ca19c-...` | date | — |
| 🛠️ Build Deadline | `80324a53-...` | date | — |
| 🛠️ Build Budget | `c98947d9-...` | currency (USD) | — |
| 🛠️ Build Actual Cost | `afe37711-...` | currency (USD) | — |
| 🛠️ Build Percent Complete | `a1bf2a68-...` | number | 0-100 |
| 🛠️ Build Fiber Footage | `bd55f112-...` | text | Has AI auto-sum prompt |
| 🛠️ Build Conduit Total | `539eb774-...` | text | Has AI auto-sum prompt |
| 🛠️ Conduit/Strand Passings | `7cc87128-...` | text | Has AI auto-sum prompt |
| 🛠️ Fiber Passings | `f028a763-...` | text | Has AI auto-sum prompt |
| 🛠️ Planned Passings | `bdbcbd45-...` | number | — |
| 🛠️ Current Passings | `ef37e88c-...` | number | — |
| 🛠️ Current Customers | `e5e7d16b-...` | number | — |
| 🛠️ Estimated Take Rate % | `2b103ac3-...` | number | — |
| 🛠️ Cost Tracking Last Updated | `8179d61d-...` | date | — |
| 🛠️ Cost Form Link | `2bd2c014-...` | url | — |
| 🛠️ Vetro Link | `4465ff20-...` | url | GIS/mapping tool |
| 🛠️ Build Category | `1f2412e7-...` | dropdown | Commercial/Residential |
| 🛠️ Build Engineer | `4113daf4-...` | users | — |
| 🛠️ Build Bid Prepared By | `07b2a015-...` | users | — |
| 🛠️ Conduit Total | `53a21c11-...` | number | — |
| Infrastructure Job Type | `63c0c681-...` | dropdown | 12 job types |
| Fiber Drop Stage | `bc75e154-...` | dropdown | Legacy 6-stage |
| Region | `00f1ae6f-...` | dropdown | SGU/CDC/RCH/OVR/AZ |
| projectID | `c716b047-...` | text | — |
| Sonar Account | `843e299f-...` | text | — |
| Physical Address | `7e1bd165-...` | location | — |
| Account Name | `ee857e34-...` | text | — |
| Contact Name | `43d003af-...` | text | — |
| Sonar URL | `e3700d47-...` | url | — |

**AI-Powered Fields:** Four fields use ClickUp Brain AI prompts to auto-sum values from activity comments:
- Build Fiber Footage: sums "Fiber" or "Fiber ran footage" from comments
- Build Conduit Total: sums "Conduit footage" from comments (excludes Dallin Pead's estimates)
- Conduit/Strand Passings: sums "Parcel Passings" from comments
- Fiber Passings: sums "Door Passings" from comments

**Full field IDs** (for use in API calls, where `...` was used above):
- Build Fiber Footage: `bd55f112-71b8-43c1-9178-8a0ac2bea44d`
- Build Conduit Total: `539eb774-1cc9-4d07-aee8-6d686cc38a11`
- Conduit/Strand Passings: `7cc87128-5613-425c-a5b6-09a950d9b775`
- Fiber Passings: `f028a763-0510-4d98-8b79-2e9cb52601fd`
- Planned Passings: `bdbcbd45-49c5-403b-9de5-9420f2129a7f`
- Current Passings: `ef37e88c-489b-45eb-b362-561eae06bc8c`
- Current Customers: `e5e7d16b-2244-45ed-a57b-b097783fbfe1`
- Estimated Take Rate %: `2b103ac3-ac2b-4026-8d4d-9e21758bb582`
- Build Budget: `c98947d9-3042-4f6d-ad02-6b825fa6a66e`
- Build Actual Cost: `afe37711-fdea-449e-8e67-26dd010fc39a`
- Build Percent Complete: `a1bf2a68-5155-4342-94c3-8d7635684789`
- Build Drop Stage: `943b2578-7515-448d-97e9-1fc1a94c3306`
- Build Region/Area: `0d7fb995-0946-447e-a3f7-6d3c60147b37`
- Build Job Code: `c57c9ca6-5911-450a-a661-d44ae9b10661`
- Build Sonar Account Name: `4ad562be-911c-4860-8fb1-b7798abc1d85`
- Build Sonar URL: `96025765-d0aa-4572-a3d2-f2a87661d4ec`
- Build Sonar JobID: `6c5f7fff-453c-4499-a91e-0a90cedd9f27`
- Build Sonar Account Number: `57390139-8473-4475-ae2a-999d4c74cd73`
- Build Location: `20ecf48d-f4a6-4498-ac98-3b98348ce757`
- Build Contact Name: `fe875937-3ba7-4e4b-9ea3-268888ea19d1`
- Build Contact Phone: `ea39c3b4-5f04-4cec-b37c-b6cb389f0db4`
- Build Category: `1f2412e7-c7ef-45b0-ba03-9dc62f5e4f3c`
- Conduit Total (number): `53a21c11-ba96-41a9-b2d0-2efc4c38463a`
- Cost Tracking Last Updated: `8179d61d-3647-4a6a-bf11-273f60dba9b5`
- Cost Form Link: `2bd2c014-ae4e-4d01-96ed-071b356a1def`
- Vetro Link: `4465ff20-3363-46ca-ac24-aca841886b28`
- Infrastructure Job Type: `63c0c681-49d6-45bd-92ff-10b20cfc79e5`
- projectID: `c716b047-df20-4018-8787-b1dce1917d4d`
- Region: `00f1ae6f-1ebc-44bf-a47a-f5759b5e945b`
- Fiber Drop Stage (legacy): `bc75e154-1f31-4df1-b1ff-5e631a6d1704`

### ⚠️ Known Data Gaps — Passings & Metrics

**Planned Passings, Current Passings, and Current Customers fields are almost never populated** on Fiber Install Checks tasks (verified Mar 2026). Individual residential drops are each 1 passing, so the field isn't typically relevant at the per-task level. The AI auto-sum fields (Conduit/Strand Passings, Fiber Passings) only trigger when techs post comments containing specific keywords ("Door Passings", "Parcel Passings"), which happens inconsistently.

**Fiber Projects list does NOT have passings fields at all.** It has a `Units` field but this is also mostly unpopulated.

**Where passings data likely lives:** Sonar (billing system) or Vetro (GIS/mapping tool). Each Fiber Install Check task links to Sonar via `Build Sonar URL` and may link to Vetro via `Vetro Link`. For aggregate passings reporting, query Sonar or Vetro directly rather than relying on ClickUp fields.

**Budget/Cost fields** exist (Build Budget, Build Actual Cost, Cost Tracking Last Updated, Cost Form Link) but population is inconsistent. The Cost Form Link appears to point to an external form for cost tracking.

### Subdivision Batch Patterns

Large subdivision builds (like SunRiver Firelight, Suniva Way, Saddleback) create clusters of tasks with address-based names. Common patterns:
- `[Street Number] [Street Name] - FIRELIGHT Fiber` (e.g., "1234 W HAMILTON AVE - FIRELIGHT Fiber")
- `[Address] - Suniva Fiber` (e.g., "1234 E Suniva Way Fiber")
- `Link: [Address], St. George Fiber` (auto-created from Sonar with "Link:" prefix)

These batches share the same crew assignment and are typically completed in sequence. When reporting on these, group by street/subdivision for cleaner output.

**Tags in use (full inventory):**
- `residential fiber install - month to month` (most common, ~63%)
- `fiber optic upgrade` (~17%)
- `business fiber install - month to month` (~11%)
- `residential fiber optic transfer - no charge`
- `business fiber optic transfer - no fee`
- `business fiber optic transfer - transfer fee`
- `fiber line drop and spilce` (note: typo is in ClickUp, "spilce" not "splice")
- `fiber line full install`

**Group assignees:** Tasks may be assigned to the **Fiber Drop Team** group (`3c3600a5-0526-470d-be0e-7f9f05cc9517`) in addition to individual users.

---

## Time Tracking

Time tracking is heavily used on fiber build tasks. Field techs start/stop timers or log manual entries from ClickUp mobile.

### Reading time data

**Total time on a task:** Use `clickup_get_task` — the `time_spent` field (in milliseconds) gives the aggregate total across all users. Convert: `time_spent / 3600000` = hours.

**Per-user time entries:** see the Time Tracking section of `SKILL.md`. `clickup_get_time_entries` with the `assignee` parameter returns other users' entries (verified Jul 2026), so there's no need to parse activity comments.

### Writing time data

- `clickup_add_time_entry`: Add manual time. Requires `task_id` and `start` time, plus either `duration` or `end_time`.
- `clickup_start_time_tracking` / `clickup_stop_time_tracking`: Start/stop a live timer.

### Time tracking on Fiber Install Checks

Typical usage: field techs track time per visit. A single task like IIW-1722 can accumulate 20+ hours across multiple techs (Joey Santos, Bryce Tong, Jesse Thomas, etc.). Time entries often correlate with materials comments (conduit footage, fiber ran, etc.).
