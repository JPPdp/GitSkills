# Southern Utah GIS data sources

Reference data for georeferencing, address lookups, soils/trenching tiers, and QC overlays. All verified in use 2026-07 unless noted.

## Washington County ArcGIS REST (public, no token)

Base: `https://agisprodvm.washco.utah.gov/arcgis/rest/services/`

| Service | What | Key fields |
|---|---|---|
| `Subdivisions/MapServer/1` | Subdivision polygons | SUB_CODE, name — confirm a plat exists before fitting to it |
| `Parcels/MapServer/0` | Parcel polygons | SUB_CODE, LOT, PHASE — the georeferencing reference. LOT numbering is spatially scrambled (numeric = plat lot + 3000); use boundaries, never LOT-grouped centroids |
| `Streets/MapServer/1` | Street centerlines | name — main-road matching; new subdivisions often absent |
| `Hazards/MapServer` | Geologic hazard overlays | layer 19 Expansive Rock/Soil, 18 Collapsible Soils, 20 Gypsiferous |

Query pattern: standard ArcGIS REST `query?where=...&outFields=...&f=geojson`. County **aerial imagery needs a token** — don't fight it; use ESRI World Imagery below.

## Iron County ArcGIS Server (public, no token; verified 2026-10-21)

Base: `https://gis.ironcounty.net/server/rest/services/` (MapServer query only, no FeatureServer; native SR is EPSG:3567 UT South ft, `outSR=26912` works)

| Service | What | Key fields |
|---|---|---|
| `SubdivisionBoundary/MapServer/38` | Recorded plat boundaries, edited daily | `Name` (e.g. `DAIRY GLEN PHASE III`), `RetiredByRecord` (non-null = superseded). The selector for `georef_fit.py --county iron` |
| `Plat_Map/SubLot/MapServer/40` | Plat lot polygons | `Name` = plat lot number. No subdivision attribute: select spatially inside a boundary. The georeferencing reference |
| `Plat_Map/Gradient_Parcels/MapServer/42` | Tax parcels joined to the Tyler assessor DB | Qualified names (`FABRIC.TaxParcels.Parcel_ID`, `.LOT`); `SUBDIVISION` is sparse. **Returns owner names, mailing addresses and tax balances unless `outFields` is restricted** — never store the join |

Gotchas: send polygon geometry by POST (a ring in a GET URL 404s); `esriSpatialRelWithin` returns nothing for lots sharing an edge with the boundary, so use Intersects and test the centroid client-side. Plats are recorded before the assessor splits parcels, so SubLot leads the tax layer (and UGRC) by months: Dairy Glen Phase III and IV were in SubLot while UGRC's Iron LIR (data as-of 2024-07) still lacked them.

## UGRC SGID statewide parcels (public, no token, 2000 rows per page)

Base: `https://services1.arcgis.com/99lidPhWCzftIe9K/arcgis/rest/services/` — `Parcels_<County>/FeatureServer/0` (basic parcels, `PARCEL_ID` + `PARCEL_ADD`, no subdivision field, current-year vintage) and `Parcels_<County>_LIR` (adds `SUBDIV_NAME`, `BUILT_YR`, `PROP_CLASS`; assessor data behind LIR lags, Iron's by over a year). The only public Sevier source (Sevier County publishes no server of its own): `Parcels_Sevier_LIR` is what `georef_fit.py --county sevier` queries by `SUBDIV_NAME`. Parcel copies also live **in Vetro** as polygon layers (see vetro-api skill, infowest-instance.md): 697 Parcels Iron County (PARCEL_ID, PARCEL_ADD/CIT/ZIP — Iron parcels carry addresses, useful for point-in-parcel address assignment), 695 Sevier parcels, 277 Washington County Parcels. Query via `features/query` or layer export.

## Imagery

ESRI World Imagery export (no token):
`https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export`
Fine for overlay previews; may predate current grading in new developments.

## Soils / rock trenching tiers

Built 2026-07 for trench pricing; the layers and their full docs live in the `Soil_Rock_Layers` folder of the originating engineer's Vetro working folder (`H:\My Drive\Vetro\Soil_Rock_Layers`, README.md inside) -- ask OSP engineering for a copy if you lack Drive access.

- **Deliverables**: `soils_UT641_Washington_StGeorge_tiered.geojson`, `soils_UT634_IronWashington_CedarCity_tiered.geojson`, `soils_UT628_Sevier_Richfield_tiered.geojson` (WGS84, in that folder). Field `trench_tier`: BASE (plow viable) / ROCK_PARTIAL (rock on 20–50%) / ROCK (rock adder, no plow) / WET (dewatering, not rock) / REVIEW (unrated — usually hardest, never auto-price BASE). Screening layer (SSURGO map units ≥ ~1–4 ac), not foot-by-foot truth.
- **Live source**: SGID Utah Soils `https://services1.arcgis.com/99lidPhWCzftIe9K/ArcGIS/rest/services/Soils/FeatureServer/0` (carries `mukey`, not the excavation rating itself).
- **NRCS Soil Data Access** (programmatic interpretations): `https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest`; survey areas UT641 (St. George), UT634 (Cedar City), UT628 (Richfield). Refresh scripts: `pull_soils.py`, `enrich_tiers.py` in the folder.
- Area character: St. George rockiest; Cedar City mostly plowable; Richfield's hazard is the Sevier River water table, not rock.

## SDI (InfoWest location database)

- `nearest_point` KNN lookup by lat/lon: clean addresses and InfoWest-internal (policy-safe for customer-adjacent coordinates), but **no bulk mode** — one call per point.
- **Quality caveat (independently audited 2026-07): only ~60% trustworthy for drop-endpoint geocoding.** New-construction plats have no SDI location yet, so lookups snap to the nearest existing house 35–150 m away and many points collapse onto one address; some records are city/zip-mislabeled vs their coordinates. Accept rule that held for Cedar/Hurricane: `dist<=15m AND address shared by <=2 points AND no cross-region city swap` (~63% pass — re-measure per region). For new plats use point-in-parcel against county parcels instead.

## CRS conventions

- **Fitting/metric work**: UTM 12N, EPSG:26912.
- **Vetro deliverables**: WGS84, EPSG:4326, with `.prj`, zipped per shapefile.
- Feet↔meters: drawings are 1:1 feet; scale 0.3048 to meters.
