"""Apply a feature-name CSV to Vetro via PATCH /v3/features.

Reads the CSV name_plan_features.py writes (vetro_id,layer_id,old_ID,new_ID),
drops rows where old_ID already equals new_ID, and PATCHes the rest in batches
of 100. Dry run is the default (there is no --dry-run flag): nothing is
written until --apply. Each batch's PATCH response must return every feature
with its new ID; rows it doesn't confirm are listed and the exit status is
non-zero.

Usage:
  python apply_feature_names.py rch_names.csv                      # dry run: count + first rows
  python apply_feature_names.py rch_names.csv --layer 19           # only one layer
  python apply_feature_names.py rch_names.csv --apply              # write
  python apply_feature_names.py rch_names.csv --live live.geojson --apply
      # --live: a fresh pull of the plan (vetro_query.py --plan N --all); rows whose
      # live ID already equals new_ID are skipped, so a rerun after a failure is safe.

Each PATCHed feature carries only x-vetro.vetro_id and properties.ID. Vetro's
PATCH is partial: attributes left out of the body keep their current values, so
sending just ID is what keeps Build, Fiber Capacity, status etc. untouched.
Sending the full properties object back would re-write every attribute and
clobber anything edited since the CSV was built.

Loads the token like the other skill CLIs and never prints it.
"""

import argparse
import csv
import email.utils
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request


def _load_infowest_env() -> None:
    """Load KEY=VALUE lines from the shared InfoWest env file into os.environ.

    Already-set environment variables win. Path: $INFOWEST_ENV, else
    $XDG_CONFIG_HOME/infowest/.env, else ~/.config/infowest/.env.
    """
    path = os.environ.get("INFOWEST_ENV") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
        "infowest", ".env")
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, _, value = line.partition("=")
                os.environ.setdefault(name.strip(), value.strip().strip("'\""))
    except OSError:
        pass


_load_infowest_env()

BASE = "https://api.vetro.io"
BATCH = 100
RETRY_CODES = (429, 502, 503, 504)


def retry_delay(retry_after, attempt: int) -> float:
    """Seconds to wait: Retry-After as delta-seconds or HTTP-date, else exponential backoff."""
    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except ValueError:
            try:
                return max(0.0, email.utils.parsedate_to_datetime(retry_after).timestamp() - time.time())
            except (TypeError, ValueError):
                pass
    return min(60.0, 2.0 * (2 ** attempt))


def api_patch(body: dict, token: str) -> list:
    """PATCH /v3/features with exponential backoff (7 retries, 2s base, 60s cap, jitter)."""
    data = json.dumps(body).encode("utf-8")
    for attempt in range(7):
        req = urllib.request.Request(
            f"{BASE}/v3/features", data=data, method="PATCH",
            headers={"token": token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in RETRY_CODES:
                time.sleep(retry_delay(e.headers.get("Retry-After"), attempt) + random.uniform(0, 0.5))
                continue
            detail = e.read().decode("utf-8", "replace")[:500]
            raise SystemExit(f"HTTP {e.code}: {detail}")
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            time.sleep(min(60.0, 2.0 * (2 ** attempt)) + random.uniform(0, 0.5))
    raise SystemExit("Giving up after retries")


def load_rows(path, layer, live_path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    need = {"vetro_id", "layer_id", "old_ID", "new_ID"}
    if rows and not need <= set(rows[0]):
        sys.exit(f"CSV needs columns {sorted(need)}, got {list(rows[0])}")
    if layer:
        rows = [r for r in rows if r["layer_id"] == layer]
    rows = [r for r in rows if r["new_ID"] and r["old_ID"] != r["new_ID"]]
    if live_path:
        with open(live_path, encoding="utf-8") as fh:
            data = json.load(fh)
        feats = data["features"] if isinstance(data, dict) else data
        live = {f["x-vetro"]["vetro_id"]: (f.get("properties") or {}).get("ID") for f in feats}
        rows = [r for r in rows if live.get(r["vetro_id"]) != r["new_ID"]]
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(
        description="PATCH feature IDs from a name CSV. Without --apply it only prints what would change.")
    ap.add_argument("csv", help="vetro_id,layer_id,old_ID,new_ID")
    ap.add_argument("--layer", help="only rows with this layer_id")
    ap.add_argument("--live", help="GeoJSON snapshot of the plan; rows already matching are skipped")
    ap.add_argument("--apply", action="store_true", help="PATCH the rows to Vetro")
    ap.add_argument("--token-var", default="VETRO_API_TOKEN",
                    help="env var holding the token (FFH_VETRO_API_TOKEN for FFH's instance)")
    args = ap.parse_args()

    rows = load_rows(args.csv, args.layer, args.live)
    print(f"{len(rows)} rows to patch" + (f" (layer {args.layer})" if args.layer else ""))
    for r in rows[:10]:
        print(f"  {r['vetro_id']}  layer {r['layer_id']}  {r['old_ID']!r} -> {r['new_ID']!r}")
    if len(rows) > 10:
        print(f"  ... {len(rows) - 10} more")
    if not args.apply:
        print("dry run; pass --apply to write")
        return
    if not rows:
        return

    token = os.environ.get(args.token_var)
    if not token:
        sys.exit(f"{args.token_var} is not set (export it or add it to the shared InfoWest env file)")

    done, unconfirmed = 0, []
    for i in range(0, len(rows), BATCH):
        batch = rows[i:i + BATCH]
        # Only properties.ID: a partial PATCH leaves every other attribute as it is.
        resp = api_patch({"features": [
            {"type": "Feature",
             "x-vetro": {"vetro_id": r["vetro_id"]},
             "properties": {"ID": r["new_ID"]}}
            for r in batch]}, token)
        # A 200 alone isn't proof: the body is the updated features, so check each came back renamed.
        got = {}
        for f in resp if isinstance(resp, list) else []:
            if isinstance(f, dict):
                got[(f.get("x-vetro") or {}).get("vetro_id")] = (f.get("properties") or {}).get("ID")
        bad = [r for r in batch if got.get(r["vetro_id"]) != r["new_ID"]]
        unconfirmed.extend(bad)
        done += len(batch)
        print(f"patched {done}/{len(rows)}, {len(batch) - len(bad)}/{len(batch)} confirmed in response",
              flush=True)
        if done < len(rows):
            time.sleep(1)
    if unconfirmed:
        for r in unconfirmed[:10]:
            print(f"  unconfirmed: {r['vetro_id']}  {r['new_ID']!r}", file=sys.stderr)
        sys.exit(f"{len(unconfirmed)} rows not confirmed by the PATCH response; pull the plan fresh "
                 "and rerun with --live to retry only those")


if __name__ == "__main__":
    main()
