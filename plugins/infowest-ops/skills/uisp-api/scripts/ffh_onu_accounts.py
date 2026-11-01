#!/usr/bin/env python3
"""Join every FFH UISP ONU to its FFH Sonar account (read-only).

One row per ONU with its OLT, PON port, status and RX power, plus the Sonar
account it serves and how that was decided:

  mac        FFH Sonar has the ONU in inventory (the "Ubiquiti ONU" model's
             MAC Address field), assigned to an account's service address.
             name_conflict is set when the ONU's name points at another
             account (name_account).
  street     The ONU name is "(<n>) <service address>"; its house number and
             whole street name (suffixes normalized, the trailing one dropped)
             match one Sonar PHYSICAL account address. Directions and units
             must agree where both sides give one.
  address    No street match; house number + first street word match one account
             (directions and units must still agree).
  fuzzy      Neither; one account at that house number has a street name at
             least 80% similar (catches spelling differences; not used for
             numbered streets).
  ambiguous  More than one account fits.
  none       No MAC record and no address match (free-text names included).

At every step a Bulk Tenant Master account sharing the address is dropped in
favor of the home's own account. Checked against the MAC matches (2026-11-11):
117 of 124 right, 4 wrong, 3 unanswered (re-measured with the direction, unit
and suffix checks); treat street/address/fuzzy matches as
likely, not certain.

Needs UISP_FFH_TOKEN (plus the FFH VPN, or a tunnel via UISP_FFH_URL) and
SONAR_FFH_TOKEN (SONAR_FFH_URL optional), all loadable from
~/.config/infowest/.env. Sonar is read in bulk (about 14 pages of service
addresses), never searched per ONU: Sonar's partial line1 search is too loose.

Examples:
  ffh_onu_accounts.py                         # table of every ONU
  ffh_onu_accounts.py --below -27 --csv <scratch-dir>/weak.csv   # customer data: not a repo
  ffh_onu_accounts.py --unmatched             # ONUs with no account
"""

from __future__ import annotations

import argparse
import collections
import csv
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uisp  # noqa: E402  (sibling module: instance table, env loader, ONU listing)

SONAR_FFH_DEFAULT = "https://ffh.sonar.software/api/graphql"
UBNT_ONU_MODEL = "Ubiquiti ONU"
PAGE = 500
COLUMNS = ["onu_id", "onu_name", "olt_id", "port", "status", "rx_dbm", "match",
           "account_id", "account_status", "candidates", "name_account", "name_conflict"]
MATCHES = ("mac", "street", "address", "fuzzy", "ambiguous", "none")
FUZZY_MIN = 0.8

# Street-name normalization for comparing ONU names with Sonar line1.
SUFFIXES = {"st": "street", "dr": "drive", "ln": "lane", "ct": "court", "ave": "avenue", "av": "avenue",
            "rd": "road", "blvd": "boulevard", "ter": "terrace", "terr": "terrace", "cir": "circle",
            "pl": "place", "trl": "trail", "pkwy": "parkway", "cv": "cove", "pt": "point", "sq": "square",
            "xing": "crossing", "hwy": "highway"}
SUFFIX_WORDS = set(SUFFIXES.values()) | {"way", "loop", "run", "pass", "path"}
DIRECTIONS = {"n": "n", "s": "s", "e": "e", "w": "w", "ne": "ne", "nw": "nw", "se": "se", "sw": "sw",
              "north": "n", "south": "s", "east": "e", "west": "w"}
UNIT_WORDS = {"unit", "apt", "ste", "lot"}

ADDRESSES = """query($page: Int!) {
  addresses(addressable_type: Account, type: PHYSICAL, paginator: {page: $page, records_per_page: %d}) {
    page_info { total_pages }
    entities { line1 addressable_id addressable { ... on Account { account_status { name } account_type { name } } } }
  }
}""" % PAGE

ONU_INVENTORY = """query($name: String!) {
  inventory_models(search: [{string_fields: [{attribute: "name", search_value: $name, partial_matching: false, match: true}]}]) {
    entities {
      inventory_items(paginator: {page: 1, records_per_page: 1000}) {
        page_info { total_count }
        entities {
          inventoryitemable { ... on Address { addressable_type addressable_id } }
          inventory_model_field_data { entities { value inventory_model_field { name } } }
        }
      }
    }
  }
}"""


def sonar(url: str, token: str, query: str, variables: dict[str, Any]) -> dict[str, Any]:
    """POST one GraphQL document; Sonar reports errors as HTTP 200 + errors[]."""
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            sys.exit(f"Sonar HTTP {exc.code}: {exc.read()[:300].decode('utf-8', 'replace')}")
        except urllib.error.URLError as exc:
            sys.exit(f"cannot reach Sonar at {url}: {exc.reason}")
    if payload.get("errors"):
        sys.exit("Sonar errors: " + json.dumps(payload["errors"])[:500])
    return payload["data"]


def tokens(text: str | None) -> list[str]:
    return [t for t in re.split(r"[\s_.,#]+", (text or "").lower()) if t]


def address_key(text: str | None) -> tuple[str, str] | None:
    """(house number, first street word), or None if the text doesn't start with a number."""
    t = tokens(text)
    return (t[0], t[1]) if len(t) > 1 and t[0][:1].isdigit() else None


StreetKey = tuple[str, str, tuple[str, str], str]


def street_key(text: str | None) -> StreetKey | None:
    """(house number, street name, (leading, trailing direction), unit), or None.

    Suffixes are normalized (Dr = Drive) and only the trailing one is dropped,
    so "Pine Point Dr" stays apart from "Pine Dr". Directions and the unit are
    kept separately: "1234 E 100 S" and "1234 S 100 E" are different homes.
    """
    text = text or ""
    text, _, hash_unit = text.partition("#")
    t = tokens(text)
    if len(t) < 2 or not t[0][:1].isdigit():
        return None
    rest, unit = t[1:], (tokens(hash_unit) or [""])[0]
    for i, w in enumerate(rest):
        if w in UNIT_WORDS:
            unit = unit or (rest[i + 1] if i + 1 < len(rest) else "")
            rest = rest[:i]
            break
    named = [i for i, w in enumerate(rest) if w not in DIRECTIONS]
    dirs = ((DIRECTIONS[rest[0]] if named and named[0] > 0 else ""),
            (DIRECTIONS[rest[-1]] if named and named[-1] < len(rest) - 1 else ""))
    words = [SUFFIXES.get(w, w) for w in rest if w not in DIRECTIONS]
    if len(words) > 1 and words[-1] in SUFFIX_WORDS:
        words = words[:-1]
    # A street named only by direction and suffix ("West Way") keeps its words.
    return t[0], " ".join(words or [SUFFIXES.get(w, w) for w in rest]), dirs, unit


def _fits(a: str, b: str) -> bool:
    """A direction or unit agrees, or one side doesn't give one."""
    return not a or not b or a == b


class AddressIndex:
    """Sonar PHYSICAL account addresses, matched against ONU names in a fixed order."""

    def __init__(self) -> None:
        self.by_street: dict[str, list[tuple[StreetKey, str]]] = collections.defaultdict(list)
        self.by_key: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
        self.masters: set[str] = set()

    def add(self, line1: str | None, acct: str, is_master: bool) -> None:
        sk, k = street_key(line1), address_key(line1)
        if sk:
            self.by_street[sk[0]].append((sk, acct))
        if k:
            self.by_key[k].add(acct)
        if is_master:
            self.masters.add(acct)

    def _pick(self, ids: set[str]) -> set[str]:
        homes = ids - self.masters
        return homes or ids

    def resolve(self, onu_name: str | None) -> tuple[str, str | None, int]:
        """Return (match, account_id, candidates) for an ONU name."""
        text = re.sub(r"^\s*\(\d+\)\s*", "", onu_name or "")
        sk = street_key(text)
        if not sk:
            return "none", None, 0
        _, street, dirs, unit = sk
        # Same house number, and no direction or unit that contradicts the ONU name.
        fits = [(k, a) for k, a in self.by_street.get(sk[0], []) if _fits(k[2][0], dirs[0]) and _fits(k[2][1], dirs[1]) and _fits(k[3], unit)]
        # In a complex, "#5" means that unit, not also the records that give none.
        if unit and any(k[3] == unit for k, _ in fits):
            fits = [(k, a) for k, a in fits if k[3] == unit]
        fits = [(k[1], a) for k, a in fits]
        close: set[str] = set()
        if not any(c.isdigit() for c in street):  # "10050" vs "10060" scores 0.8
            close = {a for st, a in fits if difflib.SequenceMatcher(None, street, st).ratio() >= FUZZY_MIN}
        for match, ids in (("street", {a for st, a in fits if st == street}),
                           ("address", self.by_key.get(address_key(text) or ("", ""), set()) & {a for _, a in fits}),
                           ("fuzzy", close)):
            # candidates counts the accounts still in play after a Master gives way.
            picked = self._pick(ids)
            if len(picked) == 1:
                return match, next(iter(picked)), 1
            if picked:
                return "ambiguous", None, len(picked)
        return "none", None, 0


def mac_key(text: str | None) -> str:
    return re.sub(r"[^0-9a-f]", "", (text or "").lower())


def load_sonar(url: str, token: str) -> tuple[AddressIndex, dict[str, str], dict[str, str]]:
    """Return (address index, MAC -> account_id, account_id -> status)."""
    index = AddressIndex()
    status: dict[str, str] = {}
    page, pages = 1, 1
    while page <= pages:
        data = sonar(url, token, ADDRESSES, {"page": page})["addresses"]
        pages = data["page_info"]["total_pages"] or 1
        for a in data["entities"]:
            acct = str(a["addressable_id"])
            # An archived account comes back as addressable: null (Sonar hides it).
            owner = a.get("addressable") or {}
            status[acct] = (owner.get("account_status") or {}).get("name") or "archived?"
            index.add(a.get("line1"), acct, "Master" in ((owner.get("account_type") or {}).get("name") or ""))
        page += 1
    by_mac: dict[str, str] = {}
    models = sonar(url, token, ONU_INVENTORY, {"name": UBNT_ONU_MODEL})["inventory_models"]["entities"]
    for model in models:
        items = model["inventory_items"]
        if items["page_info"]["total_count"] > len(items["entities"]):
            print(f"warning: only the first {len(items['entities'])} of {items['page_info']['total_count']} "
                  f"{UBNT_ONU_MODEL} inventory items were read; MAC matches are incomplete", file=sys.stderr)
        for item in items["entities"]:
            owner = item.get("inventoryitemable") or {}
            if owner.get("addressable_type") != "Account":
                continue
            for f in item["inventory_model_field_data"]["entities"]:
                if (f.get("inventory_model_field") or {}).get("name") == "MAC Address" and mac_key(f.get("value")):
                    by_mac[mac_key(f["value"])] = str(owner["addressable_id"])
    return index, by_mac, status


def join(onus: list[dict[str, Any]], index: AddressIndex,
         by_mac: dict[str, str], status: dict[str, str]) -> list[dict[str, Any]]:
    rows = []
    for d in onus:
        o = uisp.onu_row(d)
        match, acct, candidates = index.resolve(o["name"])
        name_acct = acct
        mac_acct = by_mac.get(mac_key(o["mac"]))
        conflict = bool(mac_acct and acct and acct != mac_acct)
        if mac_acct:
            match, acct, candidates = "mac", mac_acct, 1
        rows.append({"onu_id": o["id"], "onu_name": o["name"], "olt_id": o["olt_id"], "port": o["port"],
                     "status": o["status"], "rx_dbm": o["rx_dbm"], "match": match, "account_id": acct,
                     "account_status": status.get(acct) if acct else None, "candidates": candidates,
                     "name_account": name_acct, "name_conflict": conflict})
    return rows


def main() -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    p.add_argument("--olt", help="only this OLT's ONUs (UISP device id)")
    p.add_argument("--status", help="only ONUs with this UISP status (active, disconnected, ...)")
    p.add_argument("--below", type=float, help="only ONUs with RX power below this dBm")
    p.add_argument("--unmatched", action="store_true", help="only ONUs without a single account")
    p.add_argument("--json", action="store_true", help="JSON instead of a table")
    p.add_argument("--csv", metavar="FILE", help="write CSV to FILE")
    args = p.parse_args()

    uisp._load_infowest_env()
    sonar_token = os.environ.get("SONAR_FFH_TOKEN")
    if not sonar_token:
        print("error: SONAR_FFH_TOKEN is not set (see the sonar-api skill)", file=sys.stderr)
        return 2
    sonar_url = os.environ.get("SONAR_FFH_URL") or SONAR_FFH_DEFAULT
    try:
        slug, base, token, ctx = uisp.resolve_instance("ffh")
        onus = uisp.list_onus(uisp.Client(slug, base, token, ctx), args.olt)
    except uisp.UispError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    index, by_mac, status = load_sonar(sonar_url, sonar_token)
    rows = join(onus, index, by_mac, status)

    counts = collections.Counter(r["match"] for r in rows)
    print(f"ffh: {len(rows)} ONUs; " + ", ".join(f"{k} {counts[k]}" for k in MATCHES)
          + f"; name conflicts {sum(r['name_conflict'] for r in rows)}", file=sys.stderr)
    if args.status:
        rows = [r for r in rows if r["status"] == args.status]
    if args.below is not None:
        rows = [r for r in rows if r["rx_dbm"] is not None and r["rx_dbm"] < args.below]
    if args.unmatched:
        rows = [r for r in rows if r["match"] in ("ambiguous", "none")]
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {len(rows)} rows to {args.csv}", file=sys.stderr)
        return 0
    uisp.emit(rows, COLUMNS, args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
