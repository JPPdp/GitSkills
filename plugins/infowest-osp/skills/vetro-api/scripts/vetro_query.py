"""Read-only Vetro feature query: GET /v3/features/query.

Exists so sessions never have to source the shared env file (the secret-read
guard blocks it, and the file isn't valid shell). Loads the token like the
other skill CLIs and never prints it.

Usage:
  python vetro_query.py --layer 44 --filter 'Status="Coming Soon"' --all --summary
  python vetro_query.py --layer 26 --filter 'Address~="100 Main"' --limit 20
  python vetro_query.py --layer 17 --plan 123 --plan 456 --all > drops.geojson
  python vetro_query.py --token-var FFH_VETRO_API_TOKEN --layer 654 --limit 5

Paging follows the SKILL.md transport notes: order=vetro_id:ASC, limit 5000,
>=1 s between pages, one retry on a non-JSON body (nginx 502).
Output: a GeoJSON FeatureCollection, or --summary TSV
(vetro_id, name, status, centroid lat, centroid lon). The name column falls
back to the ID attribute, which is where most network and plant layers
(cabinets, closures, cables, drops, service locations) keep their identity.
"""

import argparse
import email.utils
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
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
MAX_PAGE = 5000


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


def api_get(params: dict, token: str) -> list:
    """GET /v3/features/query with backoff on 429/5xx and one retry on a non-JSON body."""
    url = f"{BASE}/v3/features/query?{urllib.parse.urlencode(params)}"
    non_json_retried = False
    attempt = 0
    while True:
        req = urllib.request.Request(url, headers={"token": token})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                body = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if (e.code == 429 or e.code >= 500) and attempt < 7:
                delay = retry_delay(e.headers.get("Retry-After"), attempt)
                attempt += 1
                time.sleep(delay + random.uniform(0, 0.5))
                continue
            detail = e.read().decode("utf-8", "replace")[:500]
            raise SystemExit(f"HTTP {e.code}: {detail}")
        except urllib.error.URLError as e:
            if attempt < 7:
                attempt += 1
                time.sleep(min(60.0, 2.0 * (2 ** attempt)) + random.uniform(0, 0.5))
                continue
            raise SystemExit(f"Giving up after retries: {e}")
        try:
            return json.loads(body)
        except ValueError:
            # A 200 can carry an nginx 502 HTML page; the immediate retry usually succeeds.
            if non_json_retried:
                raise SystemExit(f"Non-JSON response twice; first bytes: {body[:200]!r}")
            non_json_retried = True
            time.sleep(2)


def centroid(geom):
    """(lat, lon): the point itself, mean of a line's vertices, or mean of a polygon's outer ring."""
    if not geom:
        return None
    kind, coords = geom.get("type"), geom.get("coordinates")
    if not coords:
        return None
    if kind == "Point":
        pts = [coords]
    elif kind in ("LineString", "MultiPoint"):
        pts = coords
    elif kind in ("Polygon", "MultiLineString"):
        pts = coords[0]
    elif kind == "MultiPolygon":
        pts = [p for poly in coords for p in poly[0]]
    else:
        return None
    if not pts:
        return None
    return (sum(p[1] for p in pts) / len(pts), sum(p[0] for p in pts) / len(pts))


def main() -> None:
    ap = argparse.ArgumentParser(description="Read-only Vetro GET /v3/features/query.")
    ap.add_argument("--layer", type=int, action="append", default=[], help="layer id (repeatable)")
    ap.add_argument("--plan", type=int, action="append", default=[], help="plan id (repeatable)")
    ap.add_argument("--filter", help="Vetro filter syntax, e.g. 'Status=\"Coming Soon\"'; ~= is partial match")
    ap.add_argument("--limit", type=int, default=MAX_PAGE,
                    help=f"page size (max {MAX_PAGE}); without --all, the most features returned")
    ap.add_argument("--all", action="store_true", help="page through every match")
    ap.add_argument("--summary", action="store_true",
                    help="TSV of vetro_id, name, status, centroid lat/lon instead of GeoJSON")
    ap.add_argument("--token-var", default="VETRO_API_TOKEN",
                    help="env var holding the token (FFH_VETRO_API_TOKEN for FFH's instance)")
    args = ap.parse_args()

    token = os.environ.get(args.token_var)
    if not token:
        sys.exit(f"{args.token_var} is not set (export it or add it to the shared InfoWest env file)")
    limit = max(1, min(args.limit, MAX_PAGE))

    params = {"limit": limit, "order": "vetro_id:ASC"}
    if args.layer:
        params["layer_ids"] = ",".join(map(str, args.layer))
    if args.plan:
        params["plan_ids"] = ",".join(map(str, args.plan))
    if args.filter:
        params["filter"] = args.filter

    features, offset = [], 0
    while True:
        page = api_get({**params, "offset": offset}, token)
        if not isinstance(page, list):
            sys.exit(f"Unexpected response shape: {json.dumps(page)[:300]}")
        features.extend(page)
        if not args.all or len(page) < limit:
            break
        offset += limit
        time.sleep(1)
    print(f"{len(features)} features", file=sys.stderr)
    if not args.all and len(page) == limit:
        print(f"warning: stopped at {len(features)} rows; more may exist (use --all/--limit)",
              file=sys.stderr)

    if not args.summary:
        json.dump({"type": "FeatureCollection", "features": features}, sys.stdout)
        sys.stdout.write("\n")
        return
    print("vetro_id\tname\tstatus\tlat\tlon")
    for f in features:
        props = f.get("properties") or {}
        c = centroid(f.get("geometry"))
        lat, lon = (f"{c[0]:.6f}", f"{c[1]:.6f}") if c else ("", "")
        print("\t".join([str((f.get("x-vetro") or {}).get("vetro_id", "")),
                         str(props.get("Name") or props.get("ID") or ""),
                         str(props.get("Status", "")), lat, lon]))


if __name__ == "__main__":
    main()
