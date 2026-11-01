# Upstream specs

Five OpenAPI 3.0.1 specs published for Calix Cloud, under `references/specs/`. All were added and last changed
2026-11-04. Source: the Calix developer portal, developers.calix.com (named in `references/overview.md` for app
setup); per-spec download URLs are not recorded: source unverified.

| File | `info.title` | `info.version` | Server base |
|---|---|---|---|
| `csc-insights_133.yaml` | Calix Cloud Service Insights API | 1.0 | `https://api.calix.ai/v1/csc/insights` |
| `legacy-acs_133.yaml` | ACS APIs (legacy, migration only) | none | `https://api.calix.ai/v1/calix/acs` |
| `partner-self-service-api_133.yaml` | Calix Partner - Subscriber Self Service API | 1.0 | `https://api.calix.ai/v1/calix/partner/self-service` |
| `subscriber-service_136.yaml` | Subscriber Service | 1.0.0 | `https://api.calix.ai/v1/billing` |
| `system-health_133.yaml` | Calix Cloud System Health API | 1.0 | `https://api.calix.ai/v1/csc/health` |

- The `_133` / `_136` suffixes come from the downloaded file names; their meaning is not documented here.
- Refresh: no documented procedure. Re-download from the source, diff, then update `references/path-index.md`
  (one line per operation across all five specs).
