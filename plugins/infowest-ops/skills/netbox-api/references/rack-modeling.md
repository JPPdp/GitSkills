# Rack elevation modeling — gotchas verified on NetBox 4.6.0

Read this before building or reconciling a rack from an operator's spreadsheet or a
bezel walk. Everything here was hit during the D3C R1–R6 build (2026-10) and confirmed
against the production API or the rendered elevation SVG
(`/api/dcim/racks/<id>/elevation/?face=front&render=svg`).

## Positions

- `position` is the **lowest** U a device occupies; sheets record the **top** U.
  `position = top_u - (u_height - 1)`. `scripts/nb_plan_apply.py` accepts `top_u` and
  does this using the device type's height.
- A device needs `face` (`front` / `rear`) whenever it has a position. 0U gear takes
  neither.

## Front and rear devices in the same U

A front device and a rear device cannot share a U unless at least one of their device
types has `is_full_depth: false` — NetBox treats two full-depth devices as a physical
collision and rejects the second. The stock `Generic *U-Generic-Server` types
here are full-depth, so a short box (a 1U appliance, a passive mux, a patch panel) that
sits in front of a rear-mounted switch needs a short-depth type. `1U-Generic-Server
(short depth)` exists for exactly that; create a `<model> (short depth)` variant rather
than flipping the depth on a type other devices already use.

## Chassis mounted between U's

A 3U chassis racked across the boundary of four U's blocks all four. Model it with the
taller type (Generic 4U at the lowest blocked U) and say why in the device's
`description` — that field shows in device lists and in the rack view's hover text,
while `comments` sits far down the device page and is not surfaced in the elevation at all.
Putting the real height in the description keeps the model honest
("Actual chassis is 3U; mounted between U's so it blocks U28–U31").

## Rack reservations are not placeholders

A rack reservation (`/api/dcim/rack-reservations/`) renders as a ~12-pixel hatched strip
along the right edge of the unit; the slot itself still looks empty, still offers "add
device", and still counts as free in utilization. Use reservations for genuinely
*planned* space, not to represent something physically present. Creating one needs a
user id: `/api/users/users/?email=<addr>&fields=id,username` resolves it.

## PDUs and other 0U gear

Vertical PDUs belong on device types with `u_height: 0` and get no position or face;
NetBox lists them in the rack's "non-racked devices" section. A PDU type with a nonzero
height either eats rack space or, if someone sets it to 42, claims the whole rack (the
live `AP8932` type still has this defect — see instance-facts.md). Name PDU types by the
model SNMP reports (`AP7840`, `AP7932`, `AP8941`), which is what LibreNMS shows.

## Device-type images

Front/rear elevation images are a property of the **device type**, not the device, so one
upload fixes every device of that type and a "generic server" type shows the same photo
for everything on it. Upload with `scripts/nb.py upload-image <type-id> <file> --field
front_image|rear_image` (multipart PATCH on `/api/dcim/device-types/<id>/` — JSON can't
carry a file). The community `netbox-community/devicetype-library` repo's
`elevation-images/<Vendor>/<slug>.front.png` tree is the usual source; its slugs follow
`vendor-model` (`dell-poweredge-r630.front.png`). Images are served from
`/media/devicetype-images/` and need the same token to fetch.

## Idempotent builds

Build from a plan file, dry-run it, then `--apply`: `scripts/nb_plan_apply.py` ensures
manufacturers and device types by slug, devices by (site, name), prints
current → new for every PATCH, skips already-deleted objects, and stamps every write
with the plan's `changelog_message`. It runs deletes and patches before device creates,
so replacing a placeholder in the same U works in one plan; every delete must carry the
object's `name` (or `model` for a device type) as a guard against a wrong id. Keep the plan in the project repo so the next
session can re-run it after a partial failure instead of hand-reconciling.
