# BEAD projects in busybusy (InfoWest)

Built and verified 2026-09-10 against a busybusy export: 153 projects, zero field
drift. The generator that produced the CSV is one engineer's script, not bundled here
(it embeds a hand-maintained area-to-city table and a side JSON of Vetro geometry);
ask the OSP engineering team for it before regenerating.

## Structure as built

Flat. Every cost bucket is its own top-level project. No parent/child nesting, and no
bare area projects.

```
BEAD.ADMIN               Admin General BEAD 2026          programme overhead, no geometry
BEAD.<area>.ADMIN        <area> <label> - Admin
BEAD.<area>.DROP         <area> <label> - Drop
BEAD.<area>.MIDMILE      <area> <label> - Mid-Mile
BEAD.<area>.PASSING      <area> <label> - Passing
```

153 = 1 + (38 x 4). `<area>` is the Vetro plan's leading code (`A9-005`, `B8-013`,
`C6-039`), so a busybusy project traces back to a Vetro plan without a lookup table.

**No hub prefix.** Everything leads with `BEAD.` rather than `SGU.`/`CDC.`/`RCH.`, so
all BEAD cost filters on one prefix — which is what grant reporting needs, and it
retires the question of which hub owns border areas like Leeds and New Harmony.

**Check the numbers against Sage.** A busybusy Project # is the job's Sage project ID
(see SKILL.md "InfoWest specifics"), and these numbers were chosen as a filtering
convention. `BEAD.` is a recognised programme prefix, but confirm the area/bucket codes
appear in Accounting's newest Markets Hierarchy export. Keep the area/bucket split either
way; if Accounting uses other IDs, re-import can renumber in place.

**Accepted tradeoff of flat:** no per-area roll-up. A total for `A8-006` means
selecting its four projects. The 153-entry project list stays navigable by filtering
on `BEAD.`.

## Row content

| Column | Value |
|---|---|
| `Project Name` | `<sanitised Vetro plan label> - <bucket>` |
| `City` / `State` / `Postal Code` | locality of the area, `UT`, area zip |
| `Latitude` / `Longitude` | centre of the plant extent, repeated on all four rows of an area so the row a crew clocks into carries the map pin |
| `Radius` | extent from that centre in feet, clamped to 100-4000 |
| `Additional Information` | `Vetro plan <id> (project 84 BEAD)` |
| `Reminders` / `Onsite Verification` | `No` |

Slashes are stripped from labels (`Summit / Parowan` -> `Summit-Parowan`) because
busybusy uses ` / ` as its path separator.

## Regenerating

The generator (`make_bead_csv.py`, stdlib Python) writes the flat file plus two nested
variants from two inputs:

- `bead_geo.json`: per-plan centroid, extent radius and dominant zip, derived from
  Vetro layers 26 (service locations), 40 (duct), 14 and 17 (cable). Rebuild it by
  querying those layers (vetro-api skill) for the plan ids in `bead_plans.json` — Vetro
  project 84 minus plans 1787, 1823 and 2230, which are data layers rather than builds.
- `LOC`, a hand-maintained area-code to city/zip table inside the script.

Whatever produces the CSV, run `scripts/preflight.py` on it against a fresh export
before uploading, and `scripts/verify_import.py` after.

If a new BEAD area appears in Vetro project 84, confirm its Project #s against
the Markets Hierarchy export (see above), add it to `LOC`, refresh `bead_geo.json`,
regenerate, and import only the new rows — the existing 153 will be
rejected as duplicate roots, which is harmless but noisy. `C6-031` came up once as an
example area and does not exist in project 84; it has no plan and therefore no
coordinates.

## Why not nested

The nested shape — 38 area roots with four Lvl 2 children each — was built first and
abandoned after busybusy rejected the subproject rows for **exactly 19 of the 38
areas** with "Duplicate project path". The same 19 every time, in a 152-row file and
again alone in a 76-row file, while the other 19 imported cleanly.

The message was false: a same-minute export proved none of those paths existed. Ruled
out as causes, so nobody re-derives them:

- duplicate paths inside the file, both exact and after aggressive normalisation
- parent strings not matching the stored root name (they matched byte for byte)
- duplicate BEAD root names in the account
- every per-field value on the root rows — none partitions the two groups
- every name-truncation and normalisation key function tried; closest was off by 14 of 19
- file position and ordering — the pattern is an artifact of which roots have children

Cause never established. Flat has no paths, so the bug has nothing to bite. Don't
rebuild the nested version expecting it to work; if the roll-up becomes worth another
attempt, raise the "Duplicate project path" behaviour with busybusy support first and
point them at this list.

Note also that un-nesting is impossible by import — `Path` edits are ignored — so the
switch cost a delete and recreate of everything already loaded.
