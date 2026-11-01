# LibreNMS API endpoint catalog

Every route in LibreNMS `routes/api.php` at the vendored upstream commit (see
`upstream/UPSTREAM.md`), 141 in total: 100 GET, 40 write, and the `ANY` catch-all. **The bundled CLI and this
skill issue GET, with one explicit, operator-confirmed exception: `add-device` (POST
`/devices`).** The other write routes are listed so you can recognise them and say no, not
so you can call them.

Columns: the CLI subcommand that already covers the route (or `raw <path>` when none does),
the upstream page + anchor to read for parameters and a sample response body, and what the
route did on librenms.infowest.com (26.9.0-dev) when probed on 2026-09-08. "untested" means
nobody has hit it here yet — try `raw`, expect surprises. Path placeholders: `{hostname}`
accepts the device_id or the exact hostname (management IP), never sysName.

Working-route field notes and the routes that fail on this version: `librenms-api.md`.


## system

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `` | show_endpoints | raw '' | — | works |
| GET | `/ping` | ping | raw | System.md#ping | works |
| GET | `/system` | server_info | system | System.md#system | works |
| ANY | `/{anything else}` | (catch-all 404) | — | — | 404 "This API route doesn't exist." |

## devices

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/devices` | list_devices | devices | Devices.md#list_devices | works |
| GET | `/devices/{hostname}` | get_device | device | Devices.md#get_device | works |
| GET | `/devices/{hostname}/availability` | device_availability | availability | Devices.md#availability | works |
| GET | `/devices/{hostname}/components` | get_components | raw | Devices.md#get_components | works |
| GET | `/devices/{hostname}/discover` | trigger_device_discovery | raw | Devices.md#discover_device | do not call — GET, but it queues a rediscovery: a write in effect (the CLI refuses it) |
| GET | `/devices/{hostname}/fdb` | get_fdb | fdb | Devices.md#get_device_fdb | works |
| GET | `/devices/{hostname}/graphs` | get_graphs | raw | Devices.md#get_graphs | works — lists graph types only |
| GET | `/devices/{hostname}/graphs/health/{type}/{sensor_id?}` | get_health_graph | raw | Devices.md#get_health_graph | PNG — returns an image, not JSON |
| GET | `/devices/{hostname}/graphs/wireless/{type}/{sensor_id?}` | get_wireless_graph | raw | Devices.md#get_wireless_graph | PNG — returns an image, not JSON |
| GET | `/devices/{hostname}/groups` | get_device_groups_device | raw | — | works |
| GET | `/devices/{hostname}/health/{type?}/{sensor_id?}` | list_available_health_graphs | sensors <device> | Devices.md#list_available_health_graphs | works |
| GET | `/devices/{hostname}/ip` | get_ip_addresses | ips | Devices.md#get_device_ip_addresses | works |
| GET | `/devices/{hostname}/links` | list_links_device | links <device> | Switching.md#get_links | works |
| GET | `/devices/{hostname}/maintenance` | device_under_maintenance | raw | Devices.md#device_under_maintenance | works — {"is_under_maintenance": bool} |
| GET | `/devices/{hostname}/nac` | get_nac | raw | Devices.md#get_device_nac | works — empty here (no NAC) |
| GET | `/devices/{hostname}/outages` | device_outages | outages | Devices.md#outages | works |
| GET | `/devices/{hostname}/port_stack` | get_port_stack | raw | Devices.md#get_port_stack | works |
| GET | `/devices/{hostname}/ports` | get_device_ports | ports <device> | Devices.md#get_device_ports | works |
| GET | `/devices/{hostname}/ports/{ifname}` | get_port_stats_by_port_hostname | raw | Devices.md#get_port_stats_by_port_hostname | untested |
| GET | `/devices/{hostname}/ports/{ifname}/{type}` | get_graph_by_port_hostname | raw | Devices.md#get_graph_by_port_hostname | PNG — returns an image, not JSON |
| GET | `/devices/{hostname}/services/{id}/graphs/{datasource}` | get_graph_by_service | raw | Devices.md#get_graph_by_service | PNG — returns an image, not JSON |
| GET | `/devices/{hostname}/transceivers` | get_transceivers | raw | Devices.md#get_device_transceivers | works |
| GET | `/devices/{hostname}/vlans` | get_vlans | vlans | Switching.md#get_vlans | works |
| GET | `/devices/{hostname}/wireless-sensors` | get_device_wireless_sensors | wireless | Devices.md#get_device_wireless_sensors | works — numeric RF values; 404 when the device has none. New in 26.9 |
| GET | `/devices/{hostname}/wireless/{type?}/{sensor_id?}` | list_available_wireless_graphs | raw | Devices.md#list_available_wireless_graphs | works — graph types only; use wireless-sensors for numbers |
| GET | `/devices/{hostname}/{type}` | get_graph_generic_by_hostname | raw | Devices.md#get_graph_generic_by_hostname | PNG — returns an image, not JSON |
| POST | `/devices` | add_device | add-device | Devices.md#add_device | write — the CLI's one write; confirm with the operator first. Works; 500 "Could not connect" when the device refuses SNMP |
| DELETE | `/devices/{hostname}` | del_device | — | Devices.md#del_device | write — blocked by convention |
| PATCH | `/devices/{hostname}` | update_device_field | — | Devices.md#update_device_field | write — blocked by convention |
| PUT | `/devices/{hostname}/components` | edit_components | — | Devices.md#edit_components | write — blocked by convention |
| DELETE | `/devices/{hostname}/components/{component}` | delete_components | — | Devices.md#delete_components | write — blocked by convention |
| POST | `/devices/{hostname}/components/{type}` | add_components | — | Devices.md#add_components | write — blocked by convention |
| POST | `/devices/{hostname}/eventlog` | add_eventlog | — | Logs.md#add_eventlog | write — blocked by convention |
| POST | `/devices/{hostname}/maintenance` | maintenance_device | — | Devices.md#maintenance_device | write — blocked by convention |
| PATCH | `/devices/{hostname}/rename/{new_hostname}` | rename_device | — | Devices.md#rename_device | write — blocked by convention |
| POST | `/devices/{id}/parents` | add_parents_to_host | — | Devices.md#add_parents_to_host | write — blocked by convention |
| DELETE | `/devices/{id}/parents` | del_parents_from_host | — | Devices.md#delete_parents_from_host | write — blocked by convention |

## device groups

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/devicegroups` | get_device_groups | groups | Devices.md#get_device_groups | works |
| GET | `/devicegroups/{name}` | get_devices_by_group | groups <name> | DeviceGroups.md#get_devices_by_group | works |
| POST | `/devicegroups` | add_device_group | — | DeviceGroups.md#add_devicegroup | write — blocked by convention |
| PATCH | `/devicegroups/{name}` | update_device_group | — | DeviceGroups.md#update_devicegroup | write — blocked by convention |
| DELETE | `/devicegroups/{name}` | delete_device_group | — | DeviceGroups.md#delete_devicegroup | write — blocked by convention |
| POST | `/devicegroups/{name}/devices` | update_device_group_add_devices | — | — | write — blocked by convention |
| DELETE | `/devicegroups/{name}/devices` | update_device_group_remove_devices | — | — | write — blocked by convention |
| POST | `/devicegroups/{name}/maintenance` | maintenance_devicegroup | — | DeviceGroups.md#maintenance_devicegroup | write — blocked by convention |

## ports

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/ports` | get_all_ports | ports (fleet) | Ports.md#get_all_ports | works |
| GET | `/ports/mac/{search}` | search_mac | raw | Ports.md#ports_with_associated_mac | works |
| GET | `/ports/search/{field}/{search?}` | search_ports | port-search | Ports.md#search_ports | works |
| GET | `/ports/{portid}` | get_port_info | raw | Ports.md#get_port_info | works |
| GET | `/ports/{portid}/description` | get_port_description | raw | Ports.md#get_port_description | works |
| GET | `/ports/{portid}/fdb` | get_port_fdb | raw | — | works — 404 when the port has none |
| GET | `/ports/{portid}/ip` | get_port_ip_info | raw | Ports.md#get_port_ip_info | works — 404 when the port has none |
| GET | `/ports/{portid}/transceiver` | get_port_transceiver | raw | Ports.md#get_port_transceiver | works |
| PATCH | `/ports/transceiver/metric/{metric}` | update_transceiver_metric_thresholds | — | — | write — blocked by convention |
| PATCH | `/ports/{portid}/description` | update_port_description | — | Ports.md#update_port_description | write — blocked by convention |

## port groups

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/port_groups` | get_port_groups | raw | Port_Groups.md#get_port_groups | 404 — no port groups defined |
| GET | `/port_groups/{name}` | get_ports_by_group | raw | Port_Groups.md#get_ports_by_group | 404 — no port groups defined |
| GET | `/portgroups/multiport/bits/{id}` | get_graph_by_portgroup_multiport_bits | raw | PortGroups.md#get_graph_by_portgroup_multiport_bits | 404 — route doesn't exist on 26.9 |
| GET | `/portgroups/{group}` | get_graph_by_portgroup | raw | PortGroups.md#get_graph_by_portgroup | 404 — route doesn't exist on 26.9 |
| POST | `/port_groups` | add_port_group | — | Port_Groups.md#add_port_group | write — blocked by convention |
| POST | `/port_groups/{port_group_id}/assign` | assign_port_group | — | Port_Groups.md#assign_port_group | write — blocked by convention |
| POST | `/port_groups/{port_group_id}/remove` | remove_port_group | — | Port_Groups.md#remove_port_group | write — blocked by convention |

## port security

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/port_security` | get_port_security | raw | PortSecurity.md#get_all_port_security | works — empty; no port-security data |
| GET | `/port_security/device/{hostname}` | get_port_security_by_hostname | raw | PortSecurity.md#get_port_security_by_hostname | works — empty; no port-security data |
| GET | `/port_security/port/{portid}` | get_port_security_by_port | raw | PortSecurity.md#get_port_security_by_port | untested |

## alerts

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/alert_templates` | list_alert_templates | raw | Alerts.md#list_alert_templates | works |
| GET | `/alert_templates/{id}` | get_alert_template | raw | Alerts.md#get_alert_template | untested |
| GET | `/alerts` | list_alerts | alerts | Alerts.md#list_alerts | works |
| GET | `/alerts/{id}` | get_alert | alert | Alerts.md#get_alert | works |
| GET | `/rules` | list_alert_rules | rules | Alerts.md#list_alert_rules | works |
| GET | `/rules/{id}` | get_alert_rule | rules <id> | Alerts.md#get_alert_rule | works |
| POST | `/alert_templates` | add_alert_template | — | Alerts.md#add_alert_template | write — blocked by convention |
| PUT | `/alert_templates` | edit_alert_template | — | — | write — blocked by convention |
| PUT | `/alerts/unmute/{id}` | unmute_alert | — | Alerts.md#unmute_alert | write — blocked by convention |
| PUT | `/alerts/{id}` | ack_alert | — | Alerts.md#ack_alert | write — blocked by convention |
| POST | `/rules` | add_rule | — | Alerts.md#add_rule | write — blocked by convention |
| PUT | `/rules` | edit_rule | — | Alerts.md#edit_rule | write — blocked by convention |
| DELETE | `/rules/{id}` | delete_rule | — | Alerts.md#delete_rule | write — blocked by convention |

## routing

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/bgp` | list_bgp | bgp | Routing.md#list_bgp | works |
| GET | `/bgp/{id}` | get_bgp | raw | Routing.md#get_bgp | works |
| GET | `/ospf` | list_ospf | ospf | Routing.md#list_ospf | works |
| GET | `/ospf_ports` | list_ospf_ports | raw | Routing.md#list_ospf_ports | works |
| GET | `/ospfv3` | list_ospfv3 | raw | Routing.md#list_ospfv3 | works |
| GET | `/ospfv3_ports` | list_ospfv3_ports | raw | Routing.md#list_ospfv3_ports | untested |
| GET | `/routing/bgp/cbgp` | list_cbgp | raw | Routing.md#list_cbgp | works |
| GET | `/routing/ipsec/data/{hostname}` | list_ipsec | raw | Routing.md#list_ipsec | works — empty here |
| GET | `/routing/mpls/saps` | list_mpls_saps | raw | Routing.md#list_mpls_saps | 404 — no MPLS data here |
| GET | `/routing/mpls/services` | list_mpls_services | raw | Routing.md#list_mpls_services | 404 — no MPLS data here |
| GET | `/routing/vrf` | list_vrf | raw | Routing.md#list_vrf | works |
| GET | `/routing/vrf/{id}` | get_vrf | raw | Routing.md#get_vrf | untested |
| POST | `/bgp/{id}` | edit_bgp_descr | — | Routing.md#edit_bgp_descr | write — blocked by convention |

## resources

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/resources/fdb` | list_fdb | raw | Switching.md#list_fdb | works |
| GET | `/resources/fdb/{mac}` | list_fdb_mac | raw | — | works |
| GET | `/resources/fdb/{mac}/detail` | list_fdb_detail | mac | Switching.md#list_fdb_detail | works |
| GET | `/resources/ip/addresses/{address_family?}` | list_ip_addresses | raw | Routing.md#list_ip_addresses | works |
| GET | `/resources/ip/arp/{query}/{cidr?}` | list_arp | arp | ARP.md#list_arp | works |
| GET | `/resources/ip/networks/{address_family?}` | list_ip_networks | raw | Routing.md#list_ip_networks | works |
| GET | `/resources/ip/networks/{id}/ip` | get_network_ip_addresses | raw | Routing.md#get_network_ip_addresses | untested |
| GET | `/resources/links` | list_links | links | Switching.md#list_links | works |
| GET | `/resources/links/{id}` | get_link | raw | Switching.md#get_link | untested |
| GET | `/resources/locations` | list_locations | locations | Locations.md#list_locations | works |
| GET | `/resources/nac` | list_nac | raw | Switching.md#list_nac | 404 — no NAC data here |
| GET | `/resources/nac/{mac}` | list_nac_mac | raw | — | 404 — no NAC data here |
| GET | `/resources/sensors` | list_sensors | sensors (fleet) | Devices.md#list_sensors | works |
| GET | `/resources/vlans` | list_vlans | raw | Switching.md#list_vlans | works |

## inventory

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/inventory/{hostname}` | get_inventory | raw | Inventory.md#get_inventory | works |
| GET | `/inventory/{hostname}/all` | get_inventory_for_device | inventory | Inventory.md#get_inventory_for_device | works |

## logs

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/logs/alertlog/{hostname?}` | list_alertlog | alertlog | Logs.md#list_alertlog | works |
| GET | `/logs/authlog` | list_authlog | raw | Logs.md#list_authlog | works |
| GET | `/logs/eventlog/{hostname?}` | list_eventlog | eventlog | Logs.md#list_eventlog | works |
| GET | `/logs/syslog/{hostname?}` | list_syslog | raw | Logs.md#list_syslog | works — empty; syslog not ingested |
| POST | `/syslogsink` | post_syslogsink | — | Logs.md#syslogsink | write — blocked by convention |

## pollers

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/poller_group/{poller_group_id_or_name?}` | get_poller_group | raw | — | works |
| GET | `/pollers` | list_pollers | raw | Pollers.md#list_pollers | works |
| GET | `/pollers/log` | list_poller_log | raw | Pollers.md#list_poller_log | works |

## oxidized

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/oxidized/config/search/{searchstring}` | search_oxidized | config-search | Devices.md#search_oxidized | works — returns `{status, count, nodes: [{node, full_name}]}`, node names only; no match is a 404 "Received no data from Oxidized" (2026-12-02). `raw` still refuses it |
| GET | `/oxidized/config/{device_name}` | get_oxidized_config | config | Devices.md#get_oxidized_config | works — returns device configs (credentials inside); only `config` reads it, masked |
| GET | `/oxidized/{hostname?}` | list_oxidized | raw | Devices.md#list_oxidized | works |

## services

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/services` | list_services | raw | Services.md#list_services | works — effectively empty |
| GET | `/services/{hostname}` | list_services_device | raw | Services.md#get_service_for_host | 500 |
| POST | `/services/{hostname}` | add_service_for_host | — | Services.md#add_service_for_host | write — blocked by convention |
| DELETE | `/services/{id}` | del_service_from_host | — | Services.md#delete_service_from_host | write — blocked by convention |
| PATCH | `/services/{id}` | edit_service_for_host | — | Services.md#edit_service_from_host | write — blocked by convention |

## locations

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/location/{location_id_or_name}` | get_location | raw | — | untested |
| POST | `/locations` | add_location | — | Locations.md#add_location | write — blocked by convention |
| PATCH | `/locations/{location_id_or_name}` | edit_location | — | Locations.md#edit_location | write — blocked by convention |
| DELETE | `/locations/{location}` | del_location | — | Locations.md#delete_location | write — blocked by convention |
| POST | `/locations/{location}/maintenance` | maintenance_location | — | Locations.md#maintenance_location | write — blocked by convention |

## bills

| Method | Route | Name | CLI | Upstream doc | On InfoWest's instance |
|---|---|---|---|---|---|
| GET | `/bills` | list_bills | raw | Bills.md#list_bills | works — empty; no bills defined |
| GET | `/bills/{bill_id}` | get_bill | raw | Bills.md#get_bill | untested |
| GET | `/bills/{bill_id}/graphdata/{graph_type}` | get_bill_graphdata | raw | Bills.md#get_bill_graphdata | untested |
| GET | `/bills/{bill_id}/graphs/{graph_type}` | get_bill_graph | raw | Bills.md#get_bill_graph | PNG — returns an image, not JSON |
| GET | `/bills/{bill_id}/history` | get_bill_history | raw | Bills.md#get_bill_history | untested |
| GET | `/bills/{bill_id}/history/{bill_hist_id}/graphdata/{graph_type}` | get_bill_history_graphdata | raw | Bills.md#get_bill_history_graphdata | untested |
| GET | `/bills/{bill_id}/history/{bill_hist_id}/graphs/{graph_type}` | get_bill_history_graph | raw | Bills.md#get_bill_history_graph | PNG — returns an image, not JSON |
| POST | `/bills` | create_bill | — | — | write — blocked by convention |
| DELETE | `/bills/{bill_id}` | delete_bill | — | Bills.md#delete_bill | write — blocked by convention |
