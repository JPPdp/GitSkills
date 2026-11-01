# Vetro API Overview

**Version:** 3.1.0
**Base URL:** `https://api.vetro.io`
**Regional endpoints:** US (`fibermap.vetro.io`), EU (`fibermap.uk.vetro.io`), ZA (`fibermap.za.vetro.io`)

---

## Authentication

All requests require an API key passed in the `token` header.

| Parameter | Value |
|-----------|-------|
| Type | `apiKey` |
| Location | `header` |
| Header name | `token` |

Example:

```
GET /v3/layers HTTP/1.1
Host: api.vetro.io
token: YOUR_API_TOKEN
```

---

## API Tags

Tags categorize endpoints by function. In v3.1.0, only Read and Write have assigned endpoints.

| Tag | Endpoints |
|-----|-----------|
| **Read** | 20 in the original v3.1.0 count; the Read table below lists 28, including the 8 later `features/templates` endpoints (their tag not re-checked) |
| **Write** | 10 |
| **BSS** | 0 (defined, no endpoints in this spec version) |
| **Construction** | 0 (defined, no endpoints in this spec version) |
| **Integration Management** | 0 (defined, no endpoints in this spec version) |
| **All** | 0 (defined, no endpoints in this spec version) |

---

## Rate Limit Tiers

Endpoints declare a rate limit tier via `x-rate-limit`. Two tiers are observed in this spec:

| Tier | Description |
|------|-------------|
| `low` | Export endpoints (layer, plan, address genius) |
| `medium` | Most read endpoints, changeset, circuit details |
| Not specified | All Write endpoints except changeset |

---

## Quick Endpoint Reference

### Read Endpoints (28)

| Method | Path | Summary | Rate Limit |
|--------|------|---------|------------|
| `POST` | `/v3/address_genius/published_addresses` | Get published addresses by genius_id | medium |
| `POST` | `/v3/address_genius/published_addresses_by_polygon` | Get published addresses by polygons | medium |
| `POST` | `/v3/address_genius/search/published` | Search published addresses by partial address string | medium |
| `GET` | `/v3/address_genius/address_set/all` | Get Address Sets metadata | medium |
| `GET` | `/v3/plans` | Get Projects and Plans | -- |
| `GET` | `/v3/plans/{plan_id}/details` | Get Plan Details | medium |
| `GET` | `/v3/plans/phases` | Get All Plan Phases | medium |
| `GET` | `/v3/plans/phases/{phase_id}` | Get Plan Phase by ID | medium |
| `GET` | `/v3/plans/tags` | Get All Plan Tags | medium |
| `GET` | `/v3/plans/tags/{tag_id}` | Get Plan Tag by ID | medium |
| `GET` | `/v3/features/query` | Query Features | medium |
| `GET` | `/v3/lifecycle` | Get all Lifecycle Data | medium |
| `GET` | `/v3/settings` | Get organization unit settings | medium |
| `GET` | `/v3/layers` | Retrieve Layers and their Metadata | medium |
| `GET` | `/v3/export/layer/{layer_id}` | Export Layer | low |
| `GET` | `/v3/export/plan/{plan_id}` | Export Plan | low |
| `GET` | `/v3/export/address_genius/{layer_id}` | Export published parsed addresses for network point features | low |
| `GET` | `/v3/export/address_genius/address_set/{address_set_id}` | Export published parsed addresses within an Address Set | low |
| `GET` | `/v3/export/{export_id}` | Get Export Details | medium |
| `GET` | `/v3/features/templates/labor` | List labor templates (paged `limit`/`offset`) | -- |
| `GET` | `/v3/features/templates/labor/{ids}` | Get labor templates by ID | -- |
| `GET` | `/v3/features/templates/material` | List material templates (paged `limit`/`offset`) | -- |
| `GET` | `/v3/features/templates/material/{ids}` | Get material templates by ID | -- |
| `GET` | `/v3/features/templates/equipment` | List equipment Design Library templates | -- |
| `GET` | `/v3/features/templates/equipment/build` | Equipment Design Library build templates | -- |
| `GET` | `/v3/features/templates/duct` | List duct Design Library templates | -- |
| `GET` | `/v3/features/templates/duct/build` | Duct Design Library build templates | -- |
| `POST` | `/v3/network/circuit_details` | Retrieve Circuit Details | medium |

### Write Endpoints (10)

| Method | Path | Summary | Rate Limit |
|--------|------|---------|------------|
| `POST` | `/v3/plans` | Create Plan | -- |
| `PATCH` | `/v3/plans/{plan_id}` | Update Plan | -- |
| `DELETE` | `/v3/plans/{plan_id}` | Delete Plan | -- |
| `POST` | `/v3/projects` | Create Project | -- |
| `PATCH` | `/v3/projects/{project_id}` | Rename Project | -- |
| `DELETE` | `/v3/projects/{project_id}` | Delete Project | -- |
| `POST` | `/v3/features` | Create Features | -- |
| `PATCH` | `/v3/features` | Update Features | -- |
| `POST` | `/v3/features/delete` | Delete Features | -- |
| `POST` | `/v3/changeset` | Create Change Set | medium |
