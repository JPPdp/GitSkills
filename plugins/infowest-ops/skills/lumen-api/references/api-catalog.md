# Lumen DevCenter API catalog

Source: developer.lumen.com/devcenter/overview (a JavaScript app, so read it in a browser; WebFetch
gets only "Loading"). 27 APIs as of 2026-12-16. Each doc page is
`https://developer.lumen.com/devcenter/docs/<slug>/overview`, and `/api-reference` links the OpenAPI
YAML.

## Access and auth (same for all)

1. Register at signin.lumen.com/signup/DevCenter, or sign in with an existing Lumen Connect login and
   request API access.
2. Create an API key at connect.lumen.com/enterprise/apikeys. Pick the API product(s) and Sandbox or
   Production. Some products (Service Assurance) need Lumen's approval, which takes 1–3 business days.
   The client ID must be a dashed UUID; create a new key if it isn't.
3. Token: `POST https://api.lumen.com/oauth/v2/token` with `Authorization: Basic base64(id:secret)`,
   `Content-Type: application/x-www-form-urlencoded`, body `grant_type=client_credentials`. Tokens
   last 1799 s. The response's `status` must be `approved`, and `api_product_list_json` names the
   products the key can call.
4. Base URLs: production `https://api.lumen.com`, sandbox `https://api-test.lumen.com`.

## APIs most useful to an ISP buying from Lumen

| API (slug) | Key product | What it does |
|---|---|---|
| Service Inventory (`service-inventory`) | Business Management | `GET /customer/v1/services`, `/services/details`: active services, addresses, component PIIDs |
| Customer Bill (`customer-bill`) | Business Management | `GET /Billing/v2/CustomerBillManagement/customerBill[/{invoice}]`, `/serviceLevelChargeDetails`: invoices, PDF link (60 min), per-service MRC/NRC |
| Ticketing & Scheduled Maintenance (`ticketing-and-scheduled-maintenance`) | Service Assurance | Trouble tickets (create, update, escalate), notification polling, outbound ticket and maintenance webhooks, ticketable inventory |
| Service Diagnostics (`service-diagnostics`) | Service Assurance | Limited introduction: tests to isolate performance problems |
| Locations (`locations`) | Business Management or Quote | `POST /Network/v1/location/productCapability`: on-net status and Ethernet/Wave/NaaS availability for up to 100 addresses |
| Quoting / Ordering (`quoting`, `ordering`) | Quote / Order | Product info, pricing, quotes; turning a quote into an order (beta, restricted) |
| Order Status (`order-status`) | Business Management, plus account-rep approval | `POST /Ordering/v3/orderStatus` (list, header `x-customer-number`, pageSize max 200), `GET /Ordering/v3/orderStatus/{order}`: per-circuit order type, status, commit, complete, bill start/stop dates, Confirm > Design > Build > Activate milestones, Lumen notes. Wrapped by `orders`, `order-show`, `order-check` |
| Service Details (`service-details`) | Service Details | The reseller version of Order Status; not needed by InfoWest |
| Internet / Ethernet / IP VPN On-Demand | Business Management | NaaS: provision and resize ports and connections (only if you buy NaaS) |
| DDoS Mitigation / DDoS Protection | Business Management / DDoS | Alerts and mitigation state (only with Lumen DDoS) |

Other APIs, not relevant to InfoWest today: CenturyLink (PX) Partner order APIs (for reselling
CenturyLink), Voice Complete, Wholesale Voice LI-ELS and Toll-Free, Cloud Interconnect, Multi-Cloud
Gateway, Ethernet Fabric Connect, Edge Bare Metal, Defender Plus and Vyvx (broadcast video).
