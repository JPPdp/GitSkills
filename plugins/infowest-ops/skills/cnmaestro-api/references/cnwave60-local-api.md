# cnWave 60 GHz local device API (direct-to-radio)

Every cnWave 60 GHz radio (DN and CN) runs an HTTPS API on the device itself — the backend of its local web GUI. It is **separate from cnMaestro**: different host, different auth, different envelope. Reach it at `https://[<ipv6>]/local/...` using the radio's mesh IPv6 address (brackets required in the URL).

**When to use it:** cnMaestro doesn't expose the field you need, or a monitoring host needs to poll radios directly (Nagios-style checks over the mesh). Known example: RF temperature (`rfT0`) is available here but not via the cnMaestro v2 API.

**Caveats up front:** this API is undocumented — the details below were reverse-engineered from the web GUI's network traffic and are production-verified (a live Nagios check polls the fleet this way). Field names and behavior may shift across firmware versions; verify against a live radio before building on it.

## Auth

POST the radio's **admin GUI credentials** (username/password — not cnMaestro OAuth) to `userLogin`:

```
POST https://[<ipv6>]/local/userLogin
Content-Type: application/json

{"username": "...", "password": "..."}
```

Response envelope (used by every endpoint):

```json
{"success": true, "message": "<payload>"}
```

For `userLogin`, `message` **is the bearer token**. Send it as `Authorization: Bearer <token>` on subsequent calls.

Radios ship with self-signed certs. If the polling host can maintain a trust store, add the radios' certs (or a common CA if the fleet uses one) and verify normally. In practice each radio presents its own cert and fleet-wide pinning is unmanageable, so monitoring code typically disables verification (`verify=False`, `curl -k`) — accept that consciously: it trades MITM protection for operability on an internal mesh, so scope it to these calls only and note it in the code.

## Endpoints (all POST)

| Endpoint | Body | Returns (in `message`) |
|----------|------|------------------------|
| `/local/userLogin` | `{"username","password"}` | Bearer token |
| `/local/getDeviceInfo` | `{}` | Device info object incl. `mac` (needed for getRadioStats) |
| `/local/getRadioStats` | `{"macs": ["<mac>", ...]}` | **JSON-encoded string** — an array of per-radio stat objects incl. `rfT0` (RF temperature, °C) |

Two envelope quirks that will bite you:

- **`message` double-duties.** It's a token on login, an object on getDeviceInfo, and a *stringified* JSON array on getRadioStats — `json.loads(response["message"])` a second time to get the data.
- **Check `success` before touching `message`.** A failed login still returns 200 with `success: false` and an error string in `message`.

## Session teardown

There's no documented logout endpoint. Posting to `/local/userLogin` again with an empty body (`{}`) while bearer-authenticated terminates the session — the production plugin does this deliberately so monitoring polls don't accumulate sessions on the radio.

## Minimal working flow (Python)

```python
import json, requests
requests.packages.urllib3.disable_warnings()

base = f"https://[{ipv6}]"
s = requests.Session()

r = s.post(f"{base}/local/userLogin", json={"username": user, "password": pw}, verify=False).json()
assert r["success"]
headers = {"Authorization": f"Bearer {r['message']}", "Content-Type": "application/json"}

mac = s.post(f"{base}/local/getDeviceInfo", headers=headers, data="{}", verify=False).json()["mac"]
r = s.post(f"{base}/local/getRadioStats", headers=headers, json={"macs": [mac]}, verify=False).json()
stats = json.loads(r["message"])[0]   # message is double-encoded
temp = stats["rfT0"]                  # °C

s.post(f"{base}/local/userLogin", headers=headers, data="{}", verify=False)  # tear down session
```

Note: the captured production script sends `getRadioStats` with a raw body of `{"macs":[...]}&{}` (copied from browser devtools); the radio tolerates the trailing junk, but plain JSON as above is the sane form to write.

## Gotchas

- **IPv6-first.** cnWave 60 GHz mesh nodes are addressed by IPv6; always bracket the address in URLs (`https://[fd00:...]/local/...`). The monitoring host must have a route into the mesh.
- **Credentials handling.** These are device admin creds. Keep them out of git (the production plugin reads a gitignored `creds.json`); for new code prefer env vars or a mode-600 file.
- **Timeouts matter.** A radio that's down or unreachable over the mesh will hang a default `requests` call — set an explicit timeout so monitoring checks fail fast to UNKNOWN instead of stacking up.
- **Load lightly.** These are small embedded devices serving customer traffic — poll at monitoring cadence (minutes), not in tight loops, and don't leave sessions open.
