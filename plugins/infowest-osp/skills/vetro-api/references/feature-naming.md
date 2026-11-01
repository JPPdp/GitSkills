# InfoWest feature naming scheme and circuit IDs

InfoWest names network features through the `ID` property, by a convention that was never written down: it was inferred 2026-10-15 from already-named plans after two sessions rebuilt it from scratch. Treat this file as the standard; apply it with the bundled scripts rather than re-deriving the pattern from a sample plan.

Layer IDs below are InfoWest's (see `infowest-instance.md`). Vetro auto-fills `ID` with a layer prefix plus digits (`DR-12345`, `SC-678`); an auto ID is the signal that a feature hasn't been named yet.

## Area code

Every cabinet area has a 2-4 letter code (`BS`, `SCM`, `RCH`, ...). About 85 are in use. Before choosing a new one, query layer 43 across the market projects and check the code in the cabinet names, because a duplicate code makes two areas' closures (`BS001` twice) indistinguishable in splice searches.

## Per-layer pattern

| Layer | Pattern | Notes |
|---|---|---|
| Cabinet (43) | `<PLACE> CABINET (<CODE>)` | e.g. `RICHFIELD CABINET (RCH)` |
| Splice Closure (19) | `<CODE>001`, `<CODE>002`, ... | numbered outward from the cabinet by a breadth-first walk along backbone cables; `P/` prefix when it holds the primary splitter |
| Cross Connect / FAT (9) | `<CODE>050`, `<CODE>051`, ... | numbered after the closures, breadth-first from each closure along distribution; `2/` prefix when it holds a 2/ secondary splitter |
| Backbone (14) | `BB-<CODE><up>-<down>` | `BB-BS001-003`; the cable leaving the cabinet is `BB-<CODE>CAB-001`; parallel repeats get ` (1OF2)`, ` (2OF2)` |
| Distribution (101) | `<CODE><up>-<down>` | parallel repeats get ` (1OF2)`, ` (2OF2)`; a cable ending on nothing gets `-STUB` |
| Drop (17) | `DR-<street address>` (businesses: `DR-<BUSINESS>(...)`) | split at a NAP: `(1OF2)` on the NAP side, `(2OF2)` on the house side; a NID on the house point doesn't make a drop split |
| Service Location (26) | `SL-<street address>` | businesses: `SL-<BUSINESS> ...`, often with no `Address`; search them by `ID~=` |
| Splitter (36) | parent's name plus ratio | `2/BS053 1:8` |
| Vault, Duct, Pole, Strand, NID/NAP (96), handhole | keep Vetro's auto IDs | nobody searches for them |

Numbering is by breadth-first distance from the cabinet, not by geography, because the number is what a splicer reads off the splice sheet: `BS003` sits one hop past `BS001`/`BS002`, so a tech can orient without the map. Ties at the same depth are broken by the existing `ID`, which keeps a rename stable on rerun.

### Gaps that need a human

FATs that no closure feeds (distribution islands, drop-only FATs) still get numbers in sequence so the plan has no unnamed features, but the designer should see the list: an island usually means a missing or unsnapped cable, and the auto-assigned number will be wrong once it is connected. `name_plan_features.py` prints these as orphans, together with drops it could not tie to a service location and any duplicate names.

When one NAP feeds several houses, the NAP-side drop segment is shared and has no single street address, so the `(1OF2)` rule doesn't fit it. The script leaves that segment unnamed and lists it; the house-side segments still get `DR-<address> (2OF2)`. Name the shared segment with the designer.

Closures and FATs share one three-digit range, so an area with 50 or more closures would run closure numbers into the FAT range at `050`. The script stops with an error instead of producing colliding names; settle the numbering with the designer.

## Bundled scripts

Two stdlib-only scripts under `scripts/` generate and apply the cabinet, closure, FAT, cable, drop and service-location names. Both load the token like the other skill CLIs and never print it. What they leave for the designer:

- The `P/` and `2/` splitter prefixes: the scripts don't derive them from the splitter features, so add them by hand. A rerun keeps any prefix already on the existing `ID`.
- Splitters (layer 36): not named by the scripts.
- Shared NAP-side drop segments and the other gaps above.

```bash
# 1. build the name map (read-only; fetches the plan's features itself)
python scripts/name_plan_features.py --plan-id 1520 --code RCH --out rch_names.csv
#    or from a GeoJSON already pulled with vetro_query.py --plan 1520 --all:
python scripts/name_plan_features.py --features p1520.geojson --code RCH --out rch_names.csv

# 2. review the CSV (vetro_id,layer_id,old_ID,new_ID), then apply it
python scripts/apply_feature_names.py rch_names.csv --layer 19          # dry run (the default; there is no --dry-run flag)
python scripts/apply_feature_names.py rch_names.csv --apply             # PATCH everything
```

Cabinet name defaults to `<CODE> CABINET (<CODE>)`; pass `--cabinet-name` for the real place name. The apply script PATCHes `/v3/features` in batches of 100 with only `properties.ID` in each feature, so every other attribute stays as it is, and with `--live <fresh pull of the plan>` it skips rows whose live `ID` already matches, so a rerun after a failure is safe. It checks each PATCH response for every feature with its new `ID` and exits non-zero listing any it can't confirm. Writing names is a bulk production write: show the user the dry-run summary and get a go-ahead before `--apply`.

## Circuit IDs

Standard drafted 2026-10-13 as the one-page `Circuit_ID_Standard` doc in the Engineering Pipeline Docs folder on the shared Drive; still under review with the CTO, NOC and splicing, so check the doc before telling someone the rule is final.

- All circuit IDs start `GO-`.
- Residential: `GO-<address>`. Commercial: `GO-<customer> <address>`; the address is there so the circuit still identifies the site after the customer leaves.
- Site to site, current draft: `GO-<A>-<Z> (1OF4)`. Proposed replacement under review: `GO-<AAA>-<ZZZ>-<nnn>`, fixed 3-letter site codes in alphabetical order plus a 3-digit per-route sequence that is never reused; duplex strands `005A`/`005B`, a BiDi single strand `006`.
- Large developments: one circuit per 2/ splitter, run to one customer, so the whole path gets spliced and the strands stay reserved.
- Vetro cannot search circuit notes, so anything a splicer will search for has to be in the ID field itself.
- Never encode strand count, speed or product in the ID; those change without the circuit changing.
