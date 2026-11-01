# netbox_wisp_plugin (InfoWest in-house, **beta**)

An in-house NetBox plugin modeling InfoWest's WISP tower operations: PtMP sectors,
subscriber attachments, tower structures, and remote-site power inventory. Source: the `netbox-wisp-plugin` repo (docs at
https://arakasi1.github.io/netbox-wisp-plugin/). Installed in production since
2026-07-29 as image `netbox:v4.6.0-wisp-1.0.1` (custom netbox-docker build,
Dockerfile-Plugins pattern, pinned to a git tag — not on PyPI).

## Status: read it as beta, not as a source of truth

- The plugin is **in beta testing**. Its data was loaded by the `import_siteadmin`
  management command from the legacy siteadmin / `authenticate` MySQL DB (plus a
  Sonar GraphQL snapshot). That import is **run manually, not scheduled** — there
  is no ongoing sync.
- **Site Admin and AMS still manage the underlying data.** Anything that changed
  in `authenticate` after the last import run is not in NetBox. For "what is true
  right now" about a sector, SM, or service level, the `ams-db` skill (the
  `authenticate` DB) is the current source; the plugin is a snapshot.
- Don't point automation, monitoring, or provisioning at plugin objects yet, and
  don't hand-edit them to "fix" data — the next import re-run may overwrite the
  edit (idempotent upsert keyed on `siteadmin_*` identity) and the real fix belongs
  in Site Admin/AMS. Treat the plugin as read-mostly until the maintainer approves writes.
- IMS (the planned consolidation of Site Admin/AMS) is not live; the plan's IMS
  boundary note is direction only.

## API surface

Standard NetBox plugin plumbing — same tokens, same permissions, same envelope
(`id`, `url`, `display`, `tags`, `custom_fields`, `created`, `last_updated`), bulk
PATCH/DELETE on list endpoints, GraphQL types merged into `/graphql/`. Root index:
`GET /api/plugins/wisp/`.

| Endpoint (`/api/plugins/wisp/…/`) | Model | Prod count (2026-09-08) | Notes |
|---|---|---|---|
| `sectors` | Sector | 1355 | PtMP sector: `technology` (`canopy-pmp450`, `ubiquiti`, `epmp`, `cnwave-60` Terragraph, `cnwave-28` 5G-NR, `tachyon`), `site`, optional `device`/`interface`/`antenna`/`e2e_controller`, `azimuth`, `tilt`, `sector_width`, `service_radius`, `height`+`height_type`, `state`, `user_capacity_limit`, `color_code`, `band`, `pop_node`, M2M `offered_service_levels` |
| `subscriber-attachments` | SubscriberAttachment | 718 | Which subscriber radio hangs off which sector: `sector`, `kind` (business/residential), optional `device`, `mac_address`, `sonar_account_id`, `sonar_inventory_id`, `service_level`, `radio_board`, `state`. Subscriber-identifying fields need `view_subscriberattachment` permission (also via GraphQL) |
| `sector-notes` | SectorNote | 0 | Time-boxed operational notes on a sector (with expiry) |
| `service-levels` | ServiceLevel | 90 | Named service tiers, per technology family |
| `antennas` | Antenna | 45 | Sector antenna hardware catalog |
| `subscriber-radio-boards` | SubscriberRadioBoard | 68 | CPE radio board / SM model catalog |
| `e2e-controllers` | E2EController | 30 | cnMaestro / Terragraph E2E controller refs |
| `tower-structures` | TowerStructure | 0 | Physical tower records (not yet populated) |
| `ups-manufacturers`, `ups-models`, `ups-devices` | UPS catalog + deployed units | 3 / 9 / 79 | Remote-site power |
| `power-meters` | PowerMeter | 364 | Utility meters per site (REPLACE semantics on re-import, keyed by site) |
| `battery-banks`, `solar-arrays`, `generators` | power inventory | 0 / 0 / 0 | Models exist, unpopulated |

FK convention: reads return brief nested objects, writes take bare PKs.
Filtersets follow NetBox norms (`?site_id=`, `?state=`, `?technology=`, `?q=`);
check `/api/schema/swagger-ui/` for the exact filter names on this build.

Also adds a **"WISP" tab on core Site pages** (`/dcim/sites/<pk>/wisp/`) aggregating
a site's sectors, tower structures, power gear, and backhaul.

## Legacy identity: the `siteadmin_*` custom fields

The import stamps legacy row identity via 28 integer custom fields named
`siteadmin_<legacy-table>_id`, attached to plugin models and a few core ones —
instead of a mapping table. They are the join key back to `authenticate`:

| Attached to | Fields |
|---|---|
| `dcim.site` | `siteadmin_site_id` |
| `dcim.device` **and** `netbox_wisp_plugin.sector` | `siteadmin_canopy_ap_id`, `siteadmin_ubnt_ap_id`, `siteadmin_cnwave_dn_id`, `siteadmin_cnwave28_ap_id`, `siteadmin_tachyon_ap_id` |
| `subscriberattachment` | `siteadmin_canopy_sm_id`, `siteadmin_ubnt_su_id`, `siteadmin_cnwave_cn_id`, `siteadmin_cnwave28_sm_id`, `siteadmin_tachyon_su_id` |
| `subscriberradioboard` | `siteadmin_{canopy_sm,ubnt_su,cnwave_cn,cnwave28_sm,tachyon_su}_model_id` |
| `servicelevel` | `siteadmin_{canopy,ubnt,cnwave,cnwave28,tachyon}_service_level_id` |
| `antenna`, `e2econtroller`, `powermeter` | `siteadmin_antenna_id`, `siteadmin_e2e_controller_id`, `siteadmin_powermeter_site_id` |
| `upsdevice`, `upsmanufacturer`, `upsmodel` | `siteadmin_ups_device_id`, `siteadmin_ups_manufacturer_id`, `siteadmin_ups_model_id` |
| `extras.journalentry` | `siteadmin_details_site_id` (imported site notes) |

Filter with `?cf_siteadmin_canopy_ap_id=<legacy id>` etc. Never set these by hand —
they are the import's ownership marker, the way `synced-from-ipadmin` is for n8n.

Side effect worth knowing: the import created **~130 tower Sites** (sites went from
242 to 373) and the `Tower Site` site group. Those sites are import-owned too
(`siteadmin_site_id` set) and **129 of them have no region**, so region filters
miss them — filter on the site-name prefix (`SGU `, `CDC `, …) too. Imported sectors
have no linked `device`, so there is no path from a sector row to live radio status
(use cnmaestro-api for that).

## Writer contract implications

The plan's Phase 1 writer contract (one tag per writer) doesn't yet name the
import; in practice it is a distinct writer identified by custom fields rather
than a tag, running inside NetBox's process (ORM upserts via `guarded_upsert()`,
not the REST API — so `changelog_message` / `X-Request-ID` audit tricks don't
apply; look at object changelogs by user instead). When the writer contract is
formalized, this writer needs a tag and an entry like the others.

`sonar_account_id` on subscriber attachments is frequently **null** — the import
resolves it from a Sonar snapshot and the last run accepted nulls as a source-side
gap. Don't treat null as "no account".
