# Sonar Client Patterns

Copy-paste request/response patterns for talking to Sonar's GraphQL API from any language. Every pattern here exists because Sonar returns **HTTP 200 even when a request failed** (RBAC denial, validation error) — the `errors` array in the response body is the only signal, and skipping that check is the single most common integration bug against this API.

---

## Minimal curl example

```bash
curl -s https://infowest.sonar.software/api/graphql \
  -H "Authorization: Bearer $SONAR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "query($id: Int64Bit!){ accounts(id: $id){ entities { id name account_status { id name } } } }",
    "variables": { "id": 1234 }
  }'
```

Always inspect the response body for an `errors` key, not just the HTTP status code.

---

## Python client (stdlib-only)

```python
import json
import os
import time
import urllib.error
import urllib.request


class SonarError(Exception):
    """Raised when Sonar returns a GraphQL errors[] array (Sonar returns HTTP 200 even on RBAC/validation failures)."""


def sonar_query(query: str, variables: dict) -> dict:
    """Run a Sonar GraphQL query/mutation and return the 'data' payload.

    Reads SONAR_URL (defaults to the InfoWest production endpoint) and
    SONAR_TOKEN from the environment. Retries transient failures (429,
    5xx, network errors) up to 3 times with exponential backoff; raises
    immediately on other 4xx responses. Always raises SonarError if the
    response body carries a non-empty errors[] array, since Sonar's
    silent-200 pattern means a 200 status alone does not mean success.
    """
    url = os.environ.get("SONAR_URL", "https://infowest.sonar.software/api/graphql")
    token = os.environ["SONAR_TOKEN"]
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )

    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or exc.code >= 500:
                last_exc = exc
                time.sleep(2 ** attempt)
                continue
            raise  # other 4xx: don't retry, fail fast
        except urllib.error.URLError as exc:
            last_exc = exc
            time.sleep(2 ** attempt)
    else:
        raise SonarError(f"request failed after retries: {last_exc}")

    errors = payload.get("errors") or []
    if errors:
        raise SonarError("; ".join(e.get("message", str(e)) for e in errors))
    return payload["data"]
```

### Log-and-continue variant

For best-effort writes (e.g. a bulk sync that shouldn't abort on one bad record), don't let `SonarError` propagate — catch it, log the message, and set a flag the caller checks:

```python
had_failure = False
try:
    sonar_query(mutation, variables)
except SonarError as exc:
    had_failure = True
    logging.warning("Sonar write failed for %s: %s", record_id, exc)
```

Raise-by-default (let `SonarError` bubble up) is the right choice for anything where a silent partial failure would corrupt downstream state (billing, provisioning). Reach for log-and-continue only when a caller is explicitly prepared to reconcile skipped records afterward.

---

## Phone normalization: raw 10-digit vs E.164

Sonar stores phone numbers as raw 10-digit strings (`country` is always `'US'` in the InfoWest tenant). Convert to E.164 only when handing a number to a system that expects it (SMS providers, other CRMs).

JS (`toE164`, US-default):

```javascript
function toE164(raw) {
  const digits = String(raw || '').replace(/\D/g, '');
  if (digits.length === 10) return '+1' + digits;
  if (digits.length === 11 && digits[0] === '1') return '+' + digits;
  if (digits.length >= 7 && digits.length <= 15) return '+' + digits;
  return '';
}
```

Python equivalent:

```python
import re


def to_e164(raw: str) -> str:
    """Best-effort US-default E.164 formatter. Returns '' if unparseable."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits[0] == "1":
        return "+" + digits
    if 7 <= len(digits) <= 15:
        return "+" + digits
    return ""
```

To go the other direction (E.164 or formatted input → Sonar's raw 10-digit form for search), strip non-digits, then take the last 10: `re.sub(r"\D", "", phone)[-10:]` — see `search-patterns.md` for the accompanying gotcha on short inputs.

---

## Response normalizer

Sonar wraps every list connection as `{<resource>: {entities: [...]}}`, and polymorphic results (e.g. `general_search`) mix `__typename`s in one `entities` array. A normalizer that finds the entities array regardless of which resource key wraps it, and surfaces GraphQL errors as structured items instead of raising, is useful when a caller wants to keep processing partial results:

```python
def normalize_response(payload: dict) -> list[dict]:
    """Given a raw Sonar GraphQL response dict, return a flat list of entities
    from whichever resource key is present, or one error item per entry in
    errors[] if the request failed outright.
    """
    errors = payload.get("errors") or []
    if errors:
        return [{"error": e.get("message", str(e))} for e in errors]

    data = payload.get("data") or {}
    for value in data.values():
        entities = (value or {}).get("entities")
        if entities is not None:
            return entities
    return []
```

Downstream code can then branch on `__typename` for polymorphic results (e.g. `Account` vs `Address` vs `Contact` from `general_search`), and should treat a null nested relation (e.g. `Address.addressable`) as expected rather than an error — an address isn't required to link back to an account.

---

## Paginated fetch loop

```python
def fetch_all_accounts(status_id: int) -> list[dict]:
    """Page through accounts filtered by account_status_id, 50 per page."""
    query = """
    query($status: Int64Bit, $page: Int!) {
      accounts(account_status_id: $status, paginator: { page: $page, records_per_page: 50 }) {
        entities { id name }
        page_info { total_pages }
      }
    }
    """
    accounts: list[dict] = []
    page = 1
    while True:
        data = sonar_query(query, {"status": status_id, "page": page})
        result = data["accounts"]
        accounts.extend(result["entities"])
        if page >= result["page_info"]["total_pages"]:
            break
        page += 1
    return accounts
```
