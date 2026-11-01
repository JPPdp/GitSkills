# SMx NBI path index

Generated from the live prod spec (`references/openapi.json`, Swagger 2.0, 1103 paths, 1808 operations). One line per operation, grouped by tag.
Grep this file to find endpoints; then open openapi.json for parameters/schemas.

## Config (42)
```
GET    /config/AXOS4X/syslog  — Get all syslogs
GET    /config/AXOS4X/syslog/{ip}  — Get specific syslogs
GET    /config/baseboard  — Get baseboard info
GET    /config/device  — Get all devices
POST   /config/device  — Create a new device
GET    /config/device/gui/{regionName}  — Get all devices
PUT    /config/device/refresh-onts-count  — Refresh ONTs count
GET    /config/device/{device-name}/bng-state-persist  — Get BNG state persist
GET    /config/device/{device-name}/dhcp-error-statistics  — Get Dhcp Error Statistics
GET    /config/device/{device-name}/features  — Verify the feature Supported by device
GET    /config/device/{device-name}/info  — Get Info
GET    /config/device/{device-name}/interface/tsp  — Get all INNI Interface for TSP Of Device
GET    /config/device/{device-name}/ip-route-all  — Get Ip Route all
GET    /config/device/{device-name}/ip-route-config  — Get Ip static configuration route
DELETE /config/device/{name}  — Delete device by name
GET    /config/device/{name}  — Get device by name
PUT    /config/device/{name}  — update/operate device
GET    /config/device/{name}/profileSynFailRecords  — Get profile sync failed records by name
GET    /config/environment-alarm  — Get all environment alarms
GET    /config/globalont  — Get all ONT's
GET    /config/globalont/global-vlanid  — Get all Global VlanID
GET    /config/globalont/unassigned-ont  — Get all Unassigned ONT's
GET    /config/globalont/unassigned-ont/{regionName}  — Get all Unassigned ONT's
GET    /config/globalont/{regionName}  — Get all ONT's
GET    /config/hostname  — Get Hostname
GET    /config/inband-management-interface  — Get ip-host status on interface
GET    /config/ip-static-route  — Get all IP static route
GET    /config/mgt-interface  — Get all management interfaces
GET    /config/ntp  — Get all ntp profiles
GET    /config/reserve-vlan-setting  — Get reserve vlan setting
GET    /config/route-config  — Get all IP static configuration route
GET    /config/sync-config  — Get Sync Config
POST   /config/sync-config  — Update Sync Config
GET    /config/syslog  — Get all syslogs
GET    /config/syslog/{ip}  — Get specific syslogs
GET    /config/tacacs  — Get all tacacs
GET    /config/tod-setting/time  — Get Tod setting time
GET    /config/tod-setting/timezone  — Get Tod setting timezone
GET    /config/version  — Get version info
GET    /ems/profile/cosq-profile  — Get All CosQ Profiles
GET    /erps/inventory/device/{device-name}/interface/ringmembers  — Get All Interfaces For ERPS And G8032 Of Device
GET    /route-config  — Get all IP static configuration route
```

## Config Device (640)
```
GET    /config/AXOS4X/device/{device-name}/syslog-profile  — Get all syslog host information used by a specific device
GET    /config/AXOS4X/device/{device-name}/syslog-profile/{ip}  — Get a syslog host info used by a specific device
DELETE /config/device/{device-name}/G8032Ring/{profile-name}  — Delete G8032 Profile For Specific Device
POST   /config/device/{device-name}/G8032Ring/{profile-name}  — Create G8032 Profile For Specific Device
GET    /config/device/{device-name}/access-list  — Get all Access List Ethernet Profiles used by a specific device
GET    /config/device/{device-name}/access-list-ipv4  — Get all Access List Ipv4 Profiles used by a specific device
DELETE /config/device/{device-name}/access-list-ipv4/{profile-name}  — Delete Access List Ipv4 Profile For Specific Device
GET    /config/device/{device-name}/access-list-ipv4/{profile-name}  — Get Access List Ipv4 Profile For Specific Device by Profile
POST   /config/device/{device-name}/access-list-ipv4/{profile-name}  — Create Access List Ipv4 Profile For Specific Device
GET    /config/device/{device-name}/access-list-ipv6  — Get all Access List Ipv6 Profiles used by a specific device
DELETE /config/device/{device-name}/access-list-ipv6/{profile-name}  — Delete Access List Ipv6 Profile For Specific Device
GET    /config/device/{device-name}/access-list-ipv6/{profile-name}  — Get Access List Ipv6 Profile For Specific Device by Profile
POST   /config/device/{device-name}/access-list-ipv6/{profile-name}  — Create Access List Ipv6 Profile For Specific Device
DELETE /config/device/{device-name}/access-list/{profile-name}  — Delete Access List Ethernet For Specific Device
GET    /config/device/{device-name}/access-list/{profile-name}  — Get Access List Ethernet Profile For Specific Device by Profile
POST   /config/device/{device-name}/access-list/{profile-name}  — Create Access List Ethernet For Specific Device
GET    /config/device/{device-name}/ae-management  — Get AEManagement on the specific device
POST   /config/device/{device-name}/ae-management  — Post AE Management enable
GET    /config/device/{device-name}/aeont-slot-details  — Get all device slot details
GET    /config/device/{device-name}/aggregate-shaper-profile  — Get all Aggregate Shaper Profiles used by a specific device
DELETE /config/device/{device-name}/aggregate-shaper-profile/{profile-name}  — Delete Aggregate Shaper Profile For Specific Device
GET    /config/device/{device-name}/aggregate-shaper-profile/{profile-name}  — Get Aggregate Shaper Profile For Specific Device by Profile
POST   /config/device/{device-name}/aggregate-shaper-profile/{profile-name}  — Create Aggregate Shaper Profile For Specific Device
GET    /config/device/{device-name}/aggregated-service  — Get all Aggregated Services used by a specific device
GET    /config/device/{device-name}/aggregated-service/{aggregated-service-name}  — Get Aggregated Service used by a specific device and specific aggregatedserviceName
DELETE /config/device/{device-name}/aggregated-service/{profile-name}  — Delete Aggregated Service For Specific Device
POST   /config/device/{device-name}/aggregated-service/{profile-name}  — Create Aggregated Service For Specific Device
GET    /config/device/{device-name}/apply/node-template  — Get node template by deviceName
GET    /config/device/{device-name}/apply/node-template/{node-template-name}  — Get node template by deviceName and templateName
PUT    /config/device/{device-name}/apply/node-template/{node-template-name}  — Apply node template by name
GET    /config/device/{device-name}/authentication-profile  — Get all Authentication profiles used by a specific device
DELETE /config/device/{device-name}/authentication-profile/{profile-name}  — Delete Authentication Profile For Specific Device
GET    /config/device/{device-name}/authentication-profile/{profile-name}  — Get Authentication profile used by a specific device and specific profileName
POST   /config/device/{device-name}/authentication-profile/{profile-name}  — Create Authentication Profile For Specific Device
GET    /config/device/{device-name}/bandwidth-profile  — Get all bandwidth profiles used by a specific device
DELETE /config/device/{device-name}/bandwidth-profile/{profile-name}  — Delete bandwidth Profile For Specific Device
GET    /config/device/{device-name}/bandwidth-profile/{profile-name}  — Get bandwidth profile used by a specific device
POST   /config/device/{device-name}/bandwidth-profile/{profile-name}  — Create bandwidth Profile For Specific Device
GET    /config/device/{device-name}/baseboard  — Get all device baseboard
GET    /config/device/{device-name}/bridgeTable  — Get device by name
GET    /config/device/{device-name}/bridgeTableEntry  — Get device by name
DELETE /config/device/{device-name}/channel-group  — Delete Channel Group By Pon System Id
GET    /config/device/{device-name}/channel-group  — Get all Channel Groups
POST   /config/device/{device-name}/channel-group  — Create New Channel Group
PUT    /config/device/{device-name}/channel-group  — Update Channel Group
DELETE /config/device/{device-name}/channel-group/{channel-group-id}  — Delete Channel Group
GET    /config/device/{device-name}/channel-group/{channel-group-id}  — Get Channel Group
GET    /config/device/{device-name}/channel-group/{channel-group-id}/channel-partition  — Get all
POST   /config/device/{device-name}/channel-group/{channel-group-id}/channel-partition  — Create New Channel Partition
PUT    /config/device/{device-name}/channel-group/{channel-group-id}/channel-partition  — Update Channel Partitions
DELETE /config/device/{device-name}/channel-group/{channel-group-id}/channel-partition/{channel-partition-id}  — Delete Channel Partition
GET    /config/device/{device-name}/channel-group/{channel-group-id}/channel-partition/{channel-partition-id}  — Get Channel Partition
GET    /config/device/{device-name}/channel-group/{channel-group-id}/service-partition  — Get All Service Partition
GET    /config/device/{device-name}/channel-group/{channel-group-id}/service-partition/{service-partition-id}  — Get Service Partition
GET    /config/device/{device-name}/channel-group/{channel-group-id}/status  — Get Channel Group Id
DELETE /config/device/{device-name}/channel-group/{channel-group}/channel-termination/{channel-termination}  — Delete Channel Termination From Channel Group
GET    /config/device/{device-name}/channel-termination/{channel-termination}  — Get Channel Termination
GET    /config/device/{device-name}/channel-termination/{channel-termination}/pon-summary  — Get Channel Termination PON Summary
DELETE /config/device/{device-name}/class-map/{profile-name}  — Delete ClassMap Ethernet Profile For Specific Device
POST   /config/device/{device-name}/class-map/{profile-name}  — Create ClassMap Ethernet Profile For Specific Device
DELETE /config/device/{device-name}/classMap-ip/{profile-name}  — Delete ClassMap Ethernet Profile For Specific Device
POST   /config/device/{device-name}/classMap-ip/{profile-name}  — Create ClassMap Ethernet Profile For Specific Device
GET    /config/device/{device-name}/control-policy  — Get all control policy profiles used by a specific device
DELETE /config/device/{device-name}/control-policy/{profile-name}  — Delete Control Policy Profile For Specific Device
POST   /config/device/{device-name}/control-policy/{profile-name}  — Create Control Policy Profile For Specific Device
GET    /config/device/{device-name}/cosq-profile  — Get All Device CosQ Profiles
DELETE /config/device/{device-name}/cosq-profile/{profile-name}  — Delete CosQProfile For Specific Device
GET    /config/device/{device-name}/cosq-profile/{profile-name}  — Get Particular CosQ Profile Of Device
POST   /config/device/{device-name}/cosq-profile/{profile-name}  — Create CosQProfile For Specific Device
DELETE /config/device/{device-name}/counters/lagname/{lag-name}  — Clear Lag Counters for Device
DELETE /config/device/{device-name}/counters/lagname/{lag-name}/lacp  — Clear Lag Lacp Counters for Device
DELETE /config/device/{device-name}/counters/lagname/{lag-name}/lagigmpstatistics  — Clear Lag Igmp Statistics Counters for Device
DELETE /config/device/{device-name}/counters/ont/{ont-id}/ontcounters  — Clear Ont Counters for Device
DELETE /config/device/{device-name}/counters/ont/{ont-id}/port/{ont-port-id}  — Clear Ont interface Counters for Device
DELETE /config/device/{device-name}/counters/ont/{ont-id}/port/{ont-port-id}/igmpstatistics  — Clear Ont Interface IGMP Statistics for Device
POST   /config/device/{device-name}/counters/ringid/{ring-instance-id}/ringport/{ring-instance-port}/{action}  — Clear Perform G8032 Action for Device
DELETE /config/device/{device-name}/counters/shelf/{shelf-id}/slot/{slot-id}/port/{ont-port-id}  — Clear Interface Counters for Device
DELETE /config/device/{device-name}/counters/snoopStatistics  — Clear Snoop Statistics for Device
DELETE /config/device/{device-name}/counters/vlan/{vlan-id}/clearigmp  — Clear Igmp Vlan Counters for Device
DELETE /config/device/{device-name}/counters/vlan/{vlan-id}/cvlan/{cvlan-id}/mac/{client-mac}/PPPoESession  — Clear PPPoE Session for Device
DELETE /config/device/{device-name}/counters/vlan/{vlan-id}/mac/{client-mac}/PPPoESession  — Clear PPPoE Session by Vlan for Device
GET    /config/device/{device-name}/delay-measurement-profile  — Get All Device delay measurement Profiles
DELETE /config/device/{device-name}/delay-measurement-profile/{profile-name}  — Delete delay measurement Profile For Specific Device
GET    /config/device/{device-name}/delay-measurement-profile/{profile-name}  — Get Particular delay measurement Profile Of Device
POST   /config/device/{device-name}/delay-measurement-profile/{profile-name}  — Create delay measurement Profile For Specific Device
GET    /config/device/{device-name}/device-with-slot-details  — Get all slots
GET    /config/device/{device-name}/dhcp-profile  — Get all device dhcp-profiles
DELETE /config/device/{device-name}/dhcp-profile/{profile-name}  — Delete DHCP Profile For Specific Device
GET    /config/device/{device-name}/dhcp-profile/{profile-name}  — Get  device dhcp-profile
POST   /config/device/{device-name}/dhcp-profile/{profile-name}  — Create DHCP Profile For Specific Device
GET    /config/device/{device-name}/dhcp-snoop-statistics  — Get all Dhcp used by a specific device
GET    /config/device/{device-name}/dhcp-v4-relay-profile  — Get all DHCP V4 Relay Server Profiles used by a specific device
DELETE /config/device/{device-name}/dhcp-v4-relay-profile/{profile-name}  — Delete DHCP V4 Relay Server Profile For Specific Device
GET    /config/device/{device-name}/dhcp-v4-relay-profile/{profile-name}  — Get DHCP V4 Relay Server Profile used by a specific device and specific profileName
POST   /config/device/{device-name}/dhcp-v4-relay-profile/{profile-name}  — Create DHCP V4 Relay Server Profile For Specific Device
GET    /config/device/{device-name}/dhcp-v4-server-pool  — Get all DHCP V4 Server Pools used by a specific device
DELETE /config/device/{device-name}/dhcp-v4-server-pool/{profile-name}  — Delete DHCP V4 Server Pool For Specific Device
GET    /config/device/{device-name}/dhcp-v4-server-pool/{profile-name}  — Get DHCP V4 Server Pool used by a specific device
POST   /config/device/{device-name}/dhcp-v4-server-pool/{profile-name}  — Create DHCP V4 Server Pool For Specific Device
GET    /config/device/{device-name}/dhcp-v4-server-profile  — Get all DHCP V4 Server Profiles used by a specific device
GET    /config/device/{device-name}/dhcp-v4-server-profile-pool-status  — Get all DHCP V4 Server Profile Pool Status used by a specific device
DELETE /config/device/{device-name}/dhcp-v4-server-profile/{profile-name}  — Delete DHCP V4 Server Profile For Specific Device
GET    /config/device/{device-name}/dhcp-v4-server-profile/{profile-name}  — Get DHCP V4 Server Profile used by a specific device and specific profileName
POST   /config/device/{device-name}/dhcp-v4-server-profile/{profile-name}  — Create DHCP V4 Server Profile For Specific Device
GET    /config/device/{device-name}/dhcp-v6-relay-profile  — Get all DHCP v6 Relay Server Profiles used by a specific device
DELETE /config/device/{device-name}/dhcp-v6-relay-profile/{profile-name}  — Delete DHCP v6 Relay Server Profile For Specific Device
GET    /config/device/{device-name}/dhcp-v6-relay-profile/{profile-name}  — Get DHCP v6 Relay Server Profile used by a specific device and specific profileName
POST   /config/device/{device-name}/dhcp-v6-relay-profile/{profile-name}  — Create DHCP v6 Relay Server Profile For Specific Device
GET    /config/device/{device-name}/dhcp-v6-server-pool  — Get all DHCP V6 Server Pools
DELETE /config/device/{device-name}/dhcp-v6-server-pool/{profile-name}  — Delete DHCP V6 Server Pool For Specific Device
GET    /config/device/{device-name}/dhcp-v6-server-pool/{profile-name}  — Get DHCP V6 Server Pool
POST   /config/device/{device-name}/dhcp-v6-server-pool/{profile-name}  — Create DHCP V6 Server Pool For Specific Device
GET    /config/device/{device-name}/dhcp-v6-server-profile  — Get all DHCP V6 Server Profiles used by a specific device
GET    /config/device/{device-name}/dhcp-v6-server-profile-pool-status  — Get all DHCP V6 Server Profiles Pool Status used by a specific device
DELETE /config/device/{device-name}/dhcp-v6-server-profile/{profile-name}  — Delete DHCP V6 Server Profile For Specific Device
GET    /config/device/{device-name}/dhcp-v6-server-profile/{profile-name}  — Get DHCP V6 Server Profile used by a specific device and specific profileName
POST   /config/device/{device-name}/dhcp-v6-server-profile/{profile-name}  — Create DHCP V6 Server Profile For Specific Device
GET    /config/device/{device-name}/dialplan-profile  — Get All Device DialPlan Profiles
DELETE /config/device/{device-name}/dialplan-profile/{profile-name}  — Delete DialPlan Profile For Specific Device
GET    /config/device/{device-name}/dialplan-profile/{profile-name}  — Get Particular DialPlan Profile Of Device
POST   /config/device/{device-name}/dialplan-profile/{profile-name}  — Create DialPlan Profile For Specific Device
GET    /config/device/{device-name}/diameter-client-instance  — Get all Diameter Client Instances used by a specific device
DELETE /config/device/{device-name}/diameter-client-instance/{profile-name}  — Delete Diameter Client Instance For Specific Device
GET    /config/device/{device-name}/diameter-client-instance/{profile-name}  — Get Diameter Client Instance For Specific Device by Profile
POST   /config/device/{device-name}/diameter-client-instance/{profile-name}  — Create Diameter Client Instance For Specific Device
GET    /config/device/{device-name}/diameter-peer-profile  — Get all Diameter Peer Profiles used by a specific device
DELETE /config/device/{device-name}/diameter-peer-profile/{profile-name}  — Delete Diameter Peer Profile For Specific Device
GET    /config/device/{device-name}/diameter-peer-profile/{profile-name}  — Get Diameter Peer Profile For Specific Device by Profile
POST   /config/device/{device-name}/diameter-peer-profile/{profile-name}  — Create Diameter Peer Profile For Specific Device
GET    /config/device/{device-name}/discovered-ae-ont  — Get all ont profiles
POST   /config/device/{device-name}/discovered-ae-ont/summary  — Update Discovered Ont by DeviceName
PUT    /config/device/{device-name}/discovered-ae-ont/summary  — Update Discovered Ont by DeviceName
GET    /config/device/{device-name}/discovered-ae-ont/{ont-serial-number}  — Get Discovered Ont By Ont Serial Number
GET    /config/device/{device-name}/discovered-ont  — Get all ont profiles
POST   /config/device/{device-name}/discovered-ont/summary  — Update Discovered Ont by DeviceName
PUT    /config/device/{device-name}/discovered-ont/summary  — Update Discovered Ont by DeviceName
GET    /config/device/{device-name}/discovered-ont/{ont-serial-number}  — Get Discovered Ont By Ont Serial Number
GET    /config/device/{device-name}/downstream-data-rate-profile  — Get all device Downstream DataRate Profiles
DELETE /config/device/{device-name}/downstream-data-rate-profile/{profile-name}  — Delete Downstream DataRate Profile For Specific Device
GET    /config/device/{device-name}/downstream-data-rate-profile/{profile-name}  — Get all device Downstream DataRate Profiles
POST   /config/device/{device-name}/downstream-data-rate-profile/{profile-name}  — Create Downstream DataRate-Profile For Specific Device
GET    /config/device/{device-name}/dscpmap-profile  — Get all device DSCP Map Profiles
DELETE /config/device/{device-name}/dscpmap-profile/{profile-name}  — Delete DSCP Map Profile For Specific Device
GET    /config/device/{device-name}/dscpmap-profile/{profile-name}  — Get DSCP Map Profile For Specific Device
POST   /config/device/{device-name}/dscpmap-profile/{profile-name}  — Create DSCP Map Profile For Specific Device
GET    /config/device/{device-name}/dta-profile  — Get all dta profiles used by a specific device
DELETE /config/device/{device-name}/dta-profile/{profile-name}  — Delete Dta Profile For Specific Device
GET    /config/device/{device-name}/dta-profile/{profile-name}  — Get a dta profile used by a specific device
POST   /config/device/{device-name}/dta-profile/{profile-name}  — Create Dta-Profile For Specific Device
GET    /config/device/{device-name}/environment-alarm  — Get all device environment alarms
POST   /config/device/{device-name}/environment-alarm  — Create environment-alarm
GET    /config/device/{device-name}/erps  — Get All Device ERPS Profiles
GET    /config/device/{device-name}/erps-ring  — Get Particular ERPS Ring Profile Of Device
DELETE /config/device/{device-name}/erps-ring/{profile-name}  — Delete ERPS Profile For Specific Device
POST   /config/device/{device-name}/erps-ring/{profile-name}  — Create ERPS Profile For Specific Device
GET    /config/device/{device-name}/fast-rate-adaptation-profile  — Get all Rate Adaptation Profiles
DELETE /config/device/{device-name}/fast-rate-adaptation-profile/{profile-name}  — Delete FastRateAdaptation Profile For Specific Device
GET    /config/device/{device-name}/fast-rate-adaptation-profile/{profile-name}  — Get all Rate Adaptation Profiles
POST   /config/device/{device-name}/fast-rate-adaptation-profile/{profile-name}  — Create FastRateAdaptation-Profile For Specific Device
GET    /config/device/{device-name}/g8032-ring  — Get All Device G8032 Ring Profiles
DELETE /config/device/{device-name}/gbond/{bond-group-name}  — Delete bonded group
POST   /config/device/{device-name}/gbond/{bond-group-name}  — Create Bonded Group
DELETE /config/device/{device-name}/gbond/{bond-group-name}/port/{port-name}  — Delete port from bonded group
PUT    /config/device/{device-name}/gbond/{bond-group-name}/port/{port-name}  — Add port into bonded group
GET    /config/device/{device-name}/getPPOESession/vlan/{vlan-id}  — Get all PPPOESessions by Vlan and Cvlan
GET    /config/device/{device-name}/getPPOESessions  — Get all PPPOESessions used by a specific device
GET    /config/device/{device-name}/gfast-service  — Get all device Gfast Services
GET    /config/device/{device-name}/gfast-service/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}  — Get all device Gfast Services
DELETE /config/device/{device-name}/global-alarm-suppression  — delete Global alarm suppression by specific device
GET    /config/device/{device-name}/global-alarm-suppression  — Get all global alarm suppression used by a specific device
POST   /config/device/{device-name}/global-alarm-suppression  — Create Global alarm suppression by specific device
GET    /config/device/{device-name}/gpon-channel-group  — Get All Channel Groups
POST   /config/device/{device-name}/gpon-channel-group  — Create New Gpon Channel Group
GET    /config/device/{device-name}/gpon-channel-group/pon-system-id/{pon-system-id}  — Get Gpon Channel Group
DELETE /config/device/{device-name}/gpon-channel-group/{pon-system-id}  — Delete Gpon Channel Group
GET    /config/device/{device-name}/gui/ont  — Get All Onts
POST   /config/device/{device-name}/gui/service-oam  — Create a new service-oam
GET    /config/device/{device-name}/h248-profile  — Get All Device H248 Profiles
DELETE /config/device/{device-name}/h248-profile/{profile-name}  — Delete H248Profile For Specific Device
GET    /config/device/{device-name}/h248-profile/{profile-name}  — Get Particular H248 Profile Of Device
POST   /config/device/{device-name}/h248-profile/{profile-name}  — Create H248Profile For Specific Device
GET    /config/device/{device-name}/hostname  — Get all hostnames
POST   /config/device/{device-name}/hostname  — Create hostname
GET    /config/device/{device-name}/ibont  — Get All Discovered ONTs
PUT    /config/device/{device-name}/ibont/connect  — Resynchronize Business ONT
GET    /config/device/{device-name}/ibont/connectivity/{ont-id}  — Connectivity check Business ONT
PUT    /config/device/{device-name}/ibont/disconnect/{ont-id}  — Disconnect Business ONT
POST   /config/device/{device-name}/ibont/syncip  — Sync IP Business ONT
PUT    /config/device/{device-name}/ibont/syncip  — Sync IP Business ONT
GET    /config/device/{device-name}/icmpv6  — Get all Icmpv6Statistics used by a specific device
GET    /config/device/{device-name}/id-profile  — Get all id profiles
DELETE /config/device/{device-name}/id-profile/{profile-name}  — Delete Id Profile For Specific Device
GET    /config/device/{device-name}/id-profile/{profile-name}  — Get all id profiles by name
POST   /config/device/{device-name}/id-profile/{profile-name}  — Create Id Profile For Specific Device
GET    /config/device/{device-name}/ifmodule  — Get all IfModules
PUT    /config/device/{device-name}/ifmodule  — Update IfModule
GET    /config/device/{device-name}/ifmodule/status  — Get all IfModuleStatus
GET    /config/device/{device-name}/igmp-hosts  — Multicast IGMP Hosts
GET    /config/device/{device-name}/igmp-hosts-summary  — Get IGMP Hosts
GET    /config/device/{device-name}/igmp-joined-channel  — Get  igmp  joined  channel
GET    /config/device/{device-name}/igmp-multicast-group  — Get  igmp  joined  channel
GET    /config/device/{device-name}/igmp-multicast-summary  — Multicast IGMP  Multicast Summary Up
GET    /config/device/{device-name}/igmp-multicast-summary/{vlan-id}  — Multicast IGMP  Multicast Summary Up
GET    /config/device/{device-name}/igmp-ports  — Multicast IGMP Ports
GET    /config/device/{device-name}/igmp-ports-mvr  — Multicast IGMP  Multicast Summary Up
GET    /config/device/{device-name}/igmp-ports-mvr-under  — Multicast IGMP  Multicast Summary  Under
GET    /config/device/{device-name}/igmp-ports-summary  — Multicast IGMP Ports
GET    /config/device/{device-name}/igmp-profile  — Get all device igmp profiles
DELETE /config/device/{device-name}/igmp-profile/{profile-name}  — Delete IGMP Profile For Specific Device
GET    /config/device/{device-name}/igmp-profile/{profile-name}  — Get all device igmp profiles
POST   /config/device/{device-name}/igmp-profile/{profile-name}  — Create IGMP Profile For Specific Device
GET    /config/device/{device-name}/igmp-router-summary  — Multicast IGMP Router By Port
GET    /config/device/{device-name}/igmp-routers  — Multicast IGMP Routers
GET    /config/device/{device-name}/igmp-statistics-vlan/{vlan-id}  — Get  igmp  statistics vlan
GET    /config/device/{device-name}/igmp-status  — Multicast IGMP Status
GET    /config/device/{device-name}/inband-management-interface/status  — Get all ip-host status on interface used by a specific device
PUT    /config/device/{device-name}/inband-management-interface/status  — Update all ip-host status on interface used by a specific device
PUT    /config/device/{device-name}/interface/bondedgroup/{bondedgroup-name}/qos  — Get bondedgroup qos status by device and port
GET    /config/device/{device-name}/interface/bondedgroup/{bondedgroup-name}/status  — Get all device bondedgroup status
PUT    /config/device/{device-name}/interface/bondedgroup/{bondedgroup-name}/status  — Update  device bondedgroup Status
POST   /config/device/{device-name}/interface/g  — Update G Port Config
PUT    /config/device/{device-name}/interface/g/{g-name}/qos  — Retrieve  G Port Qos Status
GET    /config/device/{device-name}/interface/g/{g-name}/status  — Get  device G Port Status
PUT    /config/device/{device-name}/interface/g/{g-name}/status  — Update  device G Port Status
PUT    /config/device/{device-name}/interface/gbond  — Update Gbond Config
POST   /config/device/{device-name}/interface/gfast  — Update Gfast Interface
PUT    /config/device/{device-name}/interface/gfast/{gfast-name}/qos  — Get Gfast qos status by device and port
GET    /config/device/{device-name}/interface/gfast/{gfast-name}/status  — Get all device Gfast status
PUT    /config/device/{device-name}/interface/gfast/{gfast-name}/status  — Get all device Gfast status
POST   /config/device/{device-name}/interface/global-line  — Update Global-Line Profile Config
POST   /config/device/{device-name}/interface/line  — Update Line Config
GET    /config/device/{device-name}/interface/line/status  — Get line status
PUT    /config/device/{device-name}/interface/line/summary  — Update line Interface summary
POST   /config/device/{device-name}/interface/line/{line-name}  — Update Line Config
GET    /config/device/{device-name}/interface/line/{line-name}/loop-diagnostics  — Get Interface State Loop Diagnostics
PUT    /config/device/{device-name}/interface/line/{line-name}/loop-diagnostics  — Update line Interface Loop Diagnostics
PUT    /config/device/{device-name}/interface/line/{line-name}/performance  — Update line Interface performance
GET    /config/device/{device-name}/interface/line/{line-name}/status  — Get Interface State
PUT    /config/device/{device-name}/interface/line/{line-name}/status  — Get line Interface
PUT    /config/device/{device-name}/interface/line/{line-name}/summary  — Update line Interface Summary By Id
POST   /config/device/{device-name}/interface/{interface-name}/rmon-session  — Create Or Update Rmon-session
GET    /config/device/{device-name}/ip-domain  — Get DNS Default Domain and IpNameServers used by a device
POST   /config/device/{device-name}/ip-domain  — Update Default Domain and IpNameServer
DELETE /config/device/{device-name}/ip-name-server  — Delete IpNameServer profiles
GET    /config/device/{device-name}/ip-name-server  — Get all IpNameServer profiles used by a specific device
POST   /config/device/{device-name}/ip-name-server/{server-address}  — Create IpNameServer
PUT    /config/device/{device-name}/ip-static-route  — Update Ip Static Route
GET    /config/device/{device-name}/ip-subscriber-route-config  — Get all Subscriber Route
POST   /config/device/{device-name}/ip-subscriber-route-config  — Create New Subscriber Route
DELETE /config/device/{device-name}/ip-subscriber-route-config/destination-prefix/{destination-prefix}/next-hop/{next-hop}  — Delete Subscriber Route
POST   /config/device/{device-name}/ip/default-domain  — Create New Default Domain
DELETE /config/device/{device-name}/ip/default-domain/{default-domain}  — Delete  Host Ip
POST   /config/device/{device-name}/ip/ip-host  — Create New Host Ip
DELETE /config/device/{device-name}/ip/iphost/iphost-name/{iphost-name}/iphost-address/{iphost-address}  — Delete  Host Ip
POST   /config/device/{device-name}/ip/name-server  — Create New Name Server
DELETE /config/device/{device-name}/ip/name-server/server-address/{server-address}  — Delete  Host Ip
POST   /config/device/{device-name}/ip/search-domain  — Create New Search Domain
DELETE /config/device/{device-name}/ip/search-domain/{search-domain}  — Delete  Search Domain
GET    /config/device/{device-name}/ipv6-l3-hosts  — Get all of the  L3hostStatus used by a specific device
GET    /config/device/{device-name}/isStickyIPv4Linked/{pool-name}  — Linked Sticky IPv4 for a pool
GET    /config/device/{device-name}/isStickyIPv6Linked/{pool-name}  — Linked Sticky IPv6 for a pool
GET    /config/device/{device-name}/l2-dhcp-proxy-profile  — Get all L2 Dhcp Proxy profiles used by a specific device
DELETE /config/device/{device-name}/l2-dhcp-proxy-profile/{profile-name}  — Delete L2 DHCP Proxy Profile For Specific Device
GET    /config/device/{device-name}/l2-dhcp-proxy-profile/{profile-name}  — Get L2 Dhcp Proxy profile used by a specific device and specific profileName
POST   /config/device/{device-name}/l2-dhcp-proxy-profile/{profile-name}  — Create L2 DHCP Proxy Profile For Specific Device
GET    /config/device/{device-name}/l2cp-profile  — Get l2cp profile
DELETE /config/device/{device-name}/l2cp-profile/{profile-name}  — Delete L2CP Profile For Specific Device
GET    /config/device/{device-name}/l2cp-profile/{profile-name}  — Get l2cp profile
POST   /config/device/{device-name}/l2cp-profile/{profile-name}  — Create L2CP Profile For Specific Device
DELETE /config/device/{device-name}/l3-dhcp-profile/{profile-name}  — Delete L3 DHCP Profile For Specific Device
POST   /config/device/{device-name}/l3-dhcp-profile/{profile-name}  — Create L3 DHCP Profile For Specific Device
GET    /config/device/{device-name}/l3-dhcp-v6-profile  — Get all L3 DHCP V6 Profiles used by a specific device
DELETE /config/device/{device-name}/l3-dhcp-v6-profile/{profile-name}  — Delete L3 DHCP V6 Profile For Specific Device
GET    /config/device/{device-name}/l3-dhcp-v6-profile/{profile-name}  — Get L3 DHCP V6 Profile used by a specific device and specific profileName
POST   /config/device/{device-name}/l3-dhcp-v6-profile/{profile-name}  — Create L3 DHCP V6 Profile For Specific Device
GET    /config/device/{device-name}/l3IpVlan  — Get All  L3IP Vlan
POST   /config/device/{device-name}/l3IpVlan  — Create L3IpVlan
PUT    /config/device/{device-name}/l3IpVlan  — Update L3IpVlan
DELETE /config/device/{device-name}/l3IpVlan/{vlan-id}  — Delete L3IpVlan
GET    /config/device/{device-name}/l3IpVlan/{vlan-id}  — Get L3IpVlan
GET    /config/device/{device-name}/l3dhcp-profile  — Get all L3 DHCP profiles used by a specific device
GET    /config/device/{device-name}/l3dhcp-profile/{profile-name}  — Get L3 DHCP profile used by a specific device and specific profileName
GET    /config/device/{device-name}/l3host  — Get all DHCP Leases used by a specific device
PUT    /config/device/{device-name}/l3host  — Update DHCP leases from Device Name
GET    /config/device/{device-name}/l3host/ont/{ont-id}/port/{port-id}  — Get DHCP leases from Device Name by Ont-Id and Port-Id
GET    /config/device/{device-name}/l3host/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}  — Get DHCP leases from Device Name by Shelf-Id,Slot-Id and Port-Id
GET    /config/device/{device-name}/lag  — Get All Lag's Of Device
POST   /config/device/{device-name}/lag  — Create Lag
PUT    /config/device/{device-name}/lag/tsp/{lag-name}/{tsp-name}  — Add TSP in Interface
POST   /config/device/{device-name}/lag/{lag-name}/enni  — Create Vlan from E-NNI Lag Interface
PUT    /config/device/{device-name}/lag/{lag-name}/enni  — Update Vlan from E-NNI Interface
DELETE /config/device/{device-name}/lag/{lag-name}/tsp  — Delete TSP from Interface
DELETE /config/device/{device-name}/lag/{lag-name}/vlan/{vlan-id}/enni  — Delete Vlan from E-NNI Lag Interface
DELETE /config/device/{device-name}/lag/{lag-name}/vlan/{vlan-id}/matchVlan/{match-vlan-id}/enni  — Delete MatchVlan from E-NNI Lag Interface
PUT    /config/device/{device-name}/lag/{lag-name}/vlan/{vlan-id}/shutdown/{shutdown}/enni  — Update Vlan from E-NNI Lag Interface
DELETE /config/device/{device-name}/lag/{name}  — Delete Lag
GET    /config/device/{device-name}/lag/{name}  — Get Lag By Name
PUT    /config/device/{device-name}/lag/{name}  — Update Lag
GET    /config/device/{device-name}/lag/{name}/{type}  — Get Lag Status
GET    /config/device/{device-name}/line-config-vector  — Get Line Configuration Vector Profiles
GET    /config/device/{device-name}/line-config-vector/{profile-name}  — Get Line Configuration Vector Profiles
GET    /config/device/{device-name}/line-spectrum-profile  — Get  All Line Spectrum Profiles
DELETE /config/device/{device-name}/line-spectrum-profile/{profile-name}  — Delete Line Spectrum Profile For Specific Device
GET    /config/device/{device-name}/line-spectrum-profile/{profile-name}  — Get  All Line Spectrum Profiles
POST   /config/device/{device-name}/line-spectrum-profile/{profile-name}  — Create Line Spectrum-Profile For Specific Device
GET    /config/device/{device-name}/live-upgrades  — Get all live upgrades used by a specific device
GET    /config/device/{device-name}/lldp-profile  — Get Lldp Profiles
GET    /config/device/{device-name}/lldp-profile/{profile-name}  — Get Lldp Profiles
GET    /config/device/{device-name}/logical-access-termination-node  — Retrieves all of the  LogicalAccessTerminationNodes used by a specific device
GET    /config/device/{device-name}/logical-access-termination-node/{profile-name}  — Retrieves LogicalAccessTerminationNode used by a specific device and specific LogicalAccessTerminationNodeName
GET    /config/device/{device-name}/loss-measurement-profile  — Get All Device loss measurement profiles
DELETE /config/device/{device-name}/loss-measurement-profile/{profile-name}  — Delete loss measurement profile For Specific Device
GET    /config/device/{device-name}/loss-measurement-profile/{profile-name}  — Get Particular loss measurement profile Of Device
POST   /config/device/{device-name}/loss-measurement-profile/{profile-name}  — Create loss measurement profile For Specific Device
GET    /config/device/{device-name}/matchlist-profile  — Get all matchlist profiles used by a specific device
GET    /config/device/{device-name}/matchlist-profile/{profile-name}  — Get a matchlist profile used by a specific device
GET    /config/device/{device-name}/meg  — Get all Meg
POST   /config/device/{device-name}/meg  — Create Meg
PUT    /config/device/{device-name}/meg  — Update Meg
PUT    /config/device/{device-name}/meg-name/{meg}/mep/{mep}/clear-mep-statistics-frame-delay  — Clear mep statistics frame delay
PUT    /config/device/{device-name}/meg-name/{meg}/mep/{mep}/clear-mep-statistics-frame-loss  — Clear mep statistics frame loss
GET    /config/device/{device-name}/meg-name/{meg}/mep/{mep}/mep-statistics-frame-delay  — Retrieve mep statistics frame delay
GET    /config/device/{device-name}/meg-name/{meg}/mep/{mep}/mep-statistics-frame-loss  — Retrieve mep statistics frame loss
GET    /config/device/{device-name}/meg-name/{meg}/mep/{mep}/{type}  — Retrieve mep status
GET    /config/device/{device-name}/meg-name/{meg}/mip/{mip}/{type}  — Retrieve mip status
GET    /config/device/{device-name}/meg-name/{meg}/{type}  — Retrieve meg status
GET    /config/device/{device-name}/meg/linktrace/result/meg/{meg}/mep/{mep}  — Retrieve meg linktrace result
POST   /config/device/{device-name}/meg/linktrace/start-linktrace  — Start meg linktrace test
POST   /config/device/{device-name}/meg/loopback/meg/{meg}/mep/{mep}/stop-loopback  — Stop meg loopback test
GET    /config/device/{device-name}/meg/loopback/result/meg/{meg}/mep/{mep}  — Retrieve meg loopback result
POST   /config/device/{device-name}/meg/loopback/start-loopback  — Start meg loopback test
DELETE /config/device/{device-name}/meg/{name}  — Delete Meg
GET    /config/device/{device-name}/meg/{name}  — Get Meg by name
DELETE /config/device/{device-name}/meg/{profile-name}  — Delete MEG Profile For Specific Device
GET    /config/device/{device-name}/meg/{profile-name}  — Get a meg profile used by a specific device
POST   /config/device/{device-name}/meg/{profile-name}  — Create MEG Profile For Specific Device
PUT    /config/device/{device-name}/megstate/status  — Update meg status by device name
PUT    /config/device/{device-name}/megstate/status/summary  — Get meg summary status by device name
GET    /config/device/{device-name}/mgcp-profile  — Get All Device MGCP Profiles
DELETE /config/device/{device-name}/mgcp-profile/{profile-name}  — Delete MGCPProfile For Specific Device
GET    /config/device/{device-name}/mgcp-profile/{profile-name}  — Get Particular MGCP Profile Of Device
POST   /config/device/{device-name}/mgcp-profile/{profile-name}  — Create MGCPProfile For Specific Device
GET    /config/device/{device-name}/mgt-interface  — Get management interface setting used by a specific device
GET    /config/device/{device-name}/multibind  — Get All MultiBinds
POST   /config/device/{device-name}/multibind  — Create New Multibind
PUT    /config/device/{device-name}/multibind  — Update Multibind
DELETE /config/device/{device-name}/multibind/{multibind-name}  — Delete MultiBind
GET    /config/device/{device-name}/multibind/{multibind-name}  — Get MultiBind
GET    /config/device/{device-name}/multicast-profile  — Get all multicast profiles used by a specific device
DELETE /config/device/{device-name}/multicast-profile/{profile-name}  — Delete Multicast Profile For Specific Device
GET    /config/device/{device-name}/multicast-profile/{profile-name}  — Get a multicast profile used by a specific device
POST   /config/device/{device-name}/multicast-profile/{profile-name}  — Create Multicast Profile For Specific Device
GET    /config/device/{device-name}/multicast-whitelist-profile  — Get all Multicast Whitelist Profiles used by a specific device
DELETE /config/device/{device-name}/multicast-whitelist-profile/{profile-name}  — Delete MulticastWhiteList Profile For Specific Device
GET    /config/device/{device-name}/multicast-whitelist-profile/{profile-name}  — Get a Multicast Whitelist Profile used by a specific device
POST   /config/device/{device-name}/multicast-whitelist-profile/{profile-name}  — Create MulticastWhiteList Profile For Specific Device
GET    /config/device/{device-name}/mvr-profile  — Get all mvr profiles used by a specific device
DELETE /config/device/{device-name}/mvr-profile/{profile-name}  — Delete MVR Profile For Specific Device
GET    /config/device/{device-name}/mvr-profile/{profile-name}  — Get a mvr profile used by a specific device
POST   /config/device/{device-name}/mvr-profile/{profile-name}  — Create MVR Profile For Specific Device
GET    /config/device/{device-name}/nid-configuration/ont-id/{ont-id}/getAll  — Get All Nid Configurations by DeviceName
GET    /config/device/{device-name}/nid-configuration/ont-id/{ont-id}/ont-ua-id/{ont-ua-id}  — Get New Nid Configuration
POST   /config/device/{device-name}/nid-configuration/ont-id/{ont-id}/ont-ua-id/{ont-ua-id}  — Create New Nid Configuration
DELETE /config/device/{device-name}/nid-mgmt-profile/{profile-name}  — Creating MGCPProfile For Specific Device
POST   /config/device/{device-name}/nid-mgmt-profile/{profile-name}  — Creating Nid Mgmt Profile For Specific Device
GET    /config/device/{device-name}/noise-margin-profile  — Get all noise margin profiles used by a specific device
DELETE /config/device/{device-name}/noise-margin-profile/{profile-name}  — Delete Noise Margin Profile For Specific Device
GET    /config/device/{device-name}/noise-margin-profile/{profile-name}  — Get a noise margin profile used by a specific device
POST   /config/device/{device-name}/noise-margin-profile/{profile-name}  — Create Noise Margin-Profile For Specific Device
GET    /config/device/{device-name}/ntp  — Get all ntp profiles used by a specific device
POST   /config/device/{device-name}/ntp  — Create NTP Configuration by specific device
GET    /config/device/{device-name}/oam-pm-profile  — Get All Device OAM PM Profiles
DELETE /config/device/{device-name}/oam-pm-profile/{profile-name}  — Delete Oam Pm Profile For Specific Device
GET    /config/device/{device-name}/oam-pm-profile/{profile-name}  — Get Particular OAM PM Profile Of Device
POST   /config/device/{device-name}/oam-pm-profile/{profile-name}  — Create Oam Pm Profile For Specific Device
DELETE /config/device/{device-name}/ont  — Delete Ont
GET    /config/device/{device-name}/ont  — Get all device Onts
POST   /config/device/{device-name}/ont  — Create New Ont
PUT    /config/device/{device-name}/ont  — Update New Ont
GET    /config/device/{device-name}/ont-ethernet/linktrace/result/ont/{ont-id}/port/{ont-port-id}/vlan/{vlan-id}/c-vlan/{c-vlan-id}/meg/{meg}/mep/{mep}  — Retrieve service linktrace result
POST   /config/device/{device-name}/ont-ethernet/linktrace/start-linktrace  — Start service linktrace test
GET    /config/device/{device-name}/ont-ethernet/loopback/result/ont/{ont-id}/port/{ont-port-id}/vlan/{vlan-id}/c-vlan/{c-vlan-id}/meg/{meg}/mep/{mep}  — Retrieve service loopback result
POST   /config/device/{device-name}/ont-ethernet/loopback/start-loopback  — Start service loopback test
DELETE /config/device/{device-name}/ont-profile/{profile-name}  — Deleting ONT Profile For Specific Device
POST   /config/device/{device-name}/ont-profile/{profile-name}  — Creating ONT Profile For Specific Device
GET    /config/device/{device-name}/ont-sip-config  — Retrieves all of the  FileContentsOntSipConfig used by a specific device
GET    /config/device/{device-name}/ont-timing-profile  — Get All Device OntTiming Profiles
DELETE /config/device/{device-name}/ont-timing-profile/{profile-name}  — Delete OntTimingProfile For Specific Device
GET    /config/device/{device-name}/ont-timing-profile/{profile-name}  — Get Particular OntTiming Profile Of Device
POST   /config/device/{device-name}/ont-timing-profile/{profile-name}  — Create OntTimingProfile For Specific Device
GET    /config/device/{device-name}/ont/missingONTs  — Get All MissingONTs by Device
GET    /config/device/{device-name}/ont/ports  — Get All Ont Ports
PUT    /config/device/{device-name}/ont/reset  — Reset Ont
GET    /config/device/{device-name}/ont/service  — Get All Services by Device
PUT    /config/device/{device-name}/ont/unlink  — Unlink Ont
GET    /config/device/{device-name}/ont/{ont-id}/evc-loopback/page  — Get all
GET    /config/device/{device-name}/ont/{ont-id}/evcloopback-port  — Get EVC Loopback Port
GET    /config/device/{device-name}/ont/{ont-id}/loopback-status  — Get Loopback Status
GET    /config/device/{device-name}/ont/{ont-id}/nid  — Get all
PUT    /config/device/{device-name}/ont/{ont-id}/nid  — Update Sat test action
GET    /config/device/{device-name}/ont/{ont-id}/nid/linktrace-results  — Get all linktrace results
GET    /config/device/{device-name}/ont/{ont-id}/nid/linktrace-results/association/{association}/level/{level}/mep/{mep}/transaction-id/{transaction-id}  — Get Linktrace Results
GET    /config/device/{device-name}/ont/{ont-id}/nid/linktrace-results/association/{association}/level/{level}/mep/{mep}/transaction-id/{transaction-id}/json  — Get Linktrace Results
GET    /config/device/{device-name}/ont/{ont-id}/nid/oam-loopback-results  — Get all
GET    /config/device/{device-name}/ont/{ont-id}/nid/oam-loopback-results/association/{association}/level/{level}/mep/{mep}  — Get Loopback Results
GET    /config/device/{device-name}/ont/{ont-id}/nid/oam-loopback-results/association/{association}/level/{level}/mep/{mep}/json  — Get Loopback Results
GET    /config/device/{device-name}/ont/{ont-id}/nid/sat-test-list/{ont-port-id}  — Show SAT Test List
GET    /config/device/{device-name}/ont/{ont-id}/nid/sat-test-list/{ont-port-id}/{sat-config-name}  — get lastest run sat test result by sat-config-name
GET    /config/device/{device-name}/ont/{ont-id}/nid/sat-test-results/{ont-port-id}/{transaction-id}  — get sat test result
GET    /config/device/{device-name}/ont/{ont-id}/nid/sat-test-results/{ont-port-id}/{transaction-id}/json  — get sat test result
GET    /config/device/{device-name}/ont/{ont-id}/nid/status  — Get Nid Status
POST   /config/device/{device-name}/ont/{ont-id}/ont-port-id/{ont-port-id}/nid/clear-loopback  — Clear Loopback
POST   /config/device/{device-name}/ont/{ont-id}/ont-port-id/{ont-port-id}/nid/enable-loopback  — Enable Loopback
PUT    /config/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/status/{admin-status}  — Update ont port status
POST   /config/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/subscriber-deactivate  — Create Deactivated Subscriber
GET    /config/device/{device-name}/ont/{ont-id}/sat-config  — Get all
DELETE /config/device/{device-name}/ont/{ont-id}/sat-config/{sat-config-name}/nid  — Delete SAT Configuration
GET    /config/device/{device-name}/ont/{ont-id}/sat-config/{sat-config-name}/nid  — Get SAT Configuration By Name
POST   /config/device/{device-name}/ont/{ont-id}/sat-config/{sat-config-name}/nid  — Create New SAT Configuration
PUT    /config/device/{device-name}/ont/{ont-id}/sat-config/{sat-config-name}/nid  — Update SAT Configuration
GET    /config/device/{device-name}/ontport  — Get DeviceName for particular Ont-Id and Port-Type
PUT    /config/device/{device-name}/ontport/ont-id/{ont-id}/ont-port-id/{ont-port-id}  — Update Ont Port
POST   /config/device/{device-name}/ontport/ont-id/{ont-id}/ont-port-id/{ont-port-id}/rmon-session  — Create Rmon Session
DELETE /config/device/{device-name}/ontport/ont-id/{ont-id}/ont-port-id/{ont-port-id}/vlan/{vlan-id}  — Delete Ont Id by Ont Port Id and VlanId
GET    /config/device/{device-name}/ontport/{ont-id}  — Get Ont Port
GET    /config/device/{device-name}/oui-match-list  — Get All Device OuiMatchList Profiles
DELETE /config/device/{device-name}/oui-match-list/{profile-name}  — Delete OuiMatchListProfile For Specific Device
GET    /config/device/{device-name}/oui-match-list/{profile-name}  — Get Particular OuiMatchList Profile Of Device
POST   /config/device/{device-name}/oui-match-list/{profile-name}  — Create OuiMatchListProfile For Specific Device
GET    /config/device/{device-name}/patches  — Get all patches used by a specific device
GET    /config/device/{device-name}/pcp-map  — Get all PcpMap profiles used by a specific device
DELETE /config/device/{device-name}/pcp-map/{profile-name}  — Delete PcpMap Profile For Specific Device
POST   /config/device/{device-name}/pcp-map/{profile-name}  — Create PcpMap Profile For Specific Device
POST   /config/device/{device-name}/ping/destination/{destination}  — Create New Destination To Ping
DELETE /config/device/{device-name}/policy-actions/{profile-name}  — Delete PolicyAction Profile For Specific Device
POST   /config/device/{device-name}/policy-actions/{profile-name}  — Create PolicyAction Profile For Specific Device
DELETE /config/device/{device-name}/policy-map/{profile-name}  — Delete PolicyMap Profile For Specific Device
POST   /config/device/{device-name}/policy-map/{profile-name}  — Create PolicyMap Profile For Specific Device
GET    /config/device/{device-name}/pon-jitter-delay-profile  — Get All Device Pon Jitter Delay Profiles
DELETE /config/device/{device-name}/pon-jitter-delay-profile/{profile-name}  — Delete PonJitterDelayProfile For Specific Device
GET    /config/device/{device-name}/pon-jitter-delay-profile/{profile-name}  — Get Particular Pon Jitter Delay Profile Of Device
POST   /config/device/{device-name}/pon-jitter-delay-profile/{profile-name}  — Create PonJitterDelayProfile For Specific Device
GET    /config/device/{device-name}/ponupstreampolicy  — Get All Device PON Upstream Policy Profiles
DELETE /config/device/{device-name}/ponupstreampolicy/{profile-name}  — Delete PON Upstream Policy Profile For Specific Device
GET    /config/device/{device-name}/ponupstreampolicy/{profile-name}  — Get Particular PON Upstream Policy Profile Of Device
POST   /config/device/{device-name}/ponupstreampolicy/{profile-name}  — Create PON Upstream Policy Profile For Specific Device
DELETE /config/device/{device-name}/ponuscos/{profile-name}  — Delete PonUSCos Profile For Specific Device
POST   /config/device/{device-name}/ponuscos/{profile-name}  — Create PonUSCos Profile For Specific Device
GET    /config/device/{device-name}/port/{port-name}/igmp-host  — Multicast IGMP Host By host
GET    /config/device/{device-name}/port/{port-name}/igmp-port  — Multicast IGMP Port
GET    /config/device/{device-name}/port/{port-name}/igmp-port-mvr  — Multicast IGMP Multicast Summary By Port
GET    /config/device/{device-name}/port/{port-name}/igmp-router  — Multicast IGMP Router By Port
GET    /config/device/{device-name}/pppoe-ia-profile  — Get all PPPOE-IA profiles used by a specific device
DELETE /config/device/{device-name}/pppoe-ia-profile/{profile-name}  — Delete PPPOE-IA Profile For Specific Device
GET    /config/device/{device-name}/pppoe-ia-profile/{profile-name}  — Get PPPOE-IA profile used by a specific device and specific profileName
POST   /config/device/{device-name}/pppoe-ia-profile/{profile-name}  — Create PPPOE-IA Profile For Specific Device
GET    /config/device/{device-name}/pppoe-profile  — Get all PPPOE profiles used by a specific device
DELETE /config/device/{device-name}/pppoe-profile/{profile-name}  — Delete PPPOE Profile For Specific Device
GET    /config/device/{device-name}/pppoe-profile/{profile-name}  — Get PPPOE profile used by a specific device and specific profileName
POST   /config/device/{device-name}/pppoe-profile/{profile-name}  — Create PPPOE-Profile For Specific Device
PUT    /config/device/{device-name}/pppoe-session  — Update pppoe leases by device name
GET    /config/device/{device-name}/priorityMap-profile  — Get all PriorityMap profiles used by a specific device
DELETE /config/device/{device-name}/priorityMap-profile/{profile-name}  — Delete Priority Map Profile For Specific Device
GET    /config/device/{device-name}/priorityMap-profile/{profile-name}  — Get a PriorityMap profile used by a specific device
POST   /config/device/{device-name}/priorityMap-profile/{profile-name}  — Create Priority Map Profile For Specific Device
GET    /config/device/{device-name}/pwe3-gos-profile  — Get All Device pwe3-gos Profiles
DELETE /config/device/{device-name}/pwe3-gos-profile/{profile-name}  — Delete pwe3-gos Profile For Specific Device
GET    /config/device/{device-name}/pwe3-gos-profile/{profile-name}  — Get Particular pwe3-gos Profile Of Device
POST   /config/device/{device-name}/pwe3-gos-profile/{profile-name}  — Create pwe3-gos Profile For Specific Device
GET    /config/device/{device-name}/pwe3-profile  — Get All Device pwe3 Profiles
DELETE /config/device/{device-name}/pwe3-profile/{profile-name}  — Delete pwe3 Profile For Specific Device
GET    /config/device/{device-name}/pwe3-profile/{profile-name}  — Get Particular pwe3 Profile Of Device
POST   /config/device/{device-name}/pwe3-profile/{profile-name}  — Create Pwe3 Profile For Specific Device
DELETE /config/device/{device-name}/quarantined-ont  — Delete QuarantineOnt profiles
GET    /config/device/{device-name}/quarantined-ont  — Get all QuarantinedOnts used by a specific device
POST   /config/device/{device-name}/quarantined-ont  — Create Upgrade
GET    /config/device/{device-name}/radius-client-instance  — Get all Radius Client Instances used by a specific device
DELETE /config/device/{device-name}/radius-client-instance/{profile-name}  — Delete Radius Client Instance For Specific Device
GET    /config/device/{device-name}/radius-client-instance/{profile-name}  — Get Radius Client Instance For Specific Device by Profile
POST   /config/device/{device-name}/radius-client-instance/{profile-name}  — Create Radius Client Instance For Specific Device
GET    /config/device/{device-name}/radius-server-profile  — Get all Radius Server Profiles used by a specific device
DELETE /config/device/{device-name}/radius-server-profile/{profile-name}  — Delete Radius Server Profile For Specific Device
GET    /config/device/{device-name}/radius-server-profile/{profile-name}  — Get Radius Server Profile For Specific Device by Profile
POST   /config/device/{device-name}/radius-server-profile/{profile-name}  — Create Radius Server Profile For Specific Device
POST   /config/device/{device-name}/redundancy-switchover  — Create New RedundancySwitchover
GET    /config/device/{device-name}/reinitialization-policy-profile  — Get all reinitialization policy profiles used by a specific device
DELETE /config/device/{device-name}/reinitialization-policy-profile/{profile-name}  — Delete Reinitialization Policy Profile For Specific Device
GET    /config/device/{device-name}/reinitialization-policy-profile/{profile-name}  — Get a reinitialization policy profile used by a specific device
POST   /config/device/{device-name}/reinitialization-policy-profile/{profile-name}  — Create Reinitialization Policy-Profile For Specific Device
GET    /config/device/{device-name}/reserve-vlan-setting  — Get all of the reserve vlan setting used by a specific device
GET    /config/device/{device-name}/restrictediphost  — Get All RestrictedIPHost Profiles
POST   /config/device/{device-name}/restrictediphost  — Create a new restricted ip host
DELETE /config/device/{device-name}/restrictediphost/{restrictediphost-name}  — Delete Restricted Ip Host Name
GET    /config/device/{device-name}/restrictediphost/{restrictediphost-name}  — Get Particular RestrictedIPHost Name
GET    /config/device/{device-name}/retransmission-profile  — Get all retransmission profiles used by a specific device
DELETE /config/device/{device-name}/retransmission-profile/{profile-name}  — Delete Retransmission Profile For Specific Device
GET    /config/device/{device-name}/retransmission-profile/{profile-name}  — Get a retransmission profile used by a specific device
POST   /config/device/{device-name}/retransmission-profile/{profile-name}  — Create Retransmission-Profile For Specific Device
GET    /config/device/{device-name}/rfi-profile  — Get all rfi profiles used by a specific device
DELETE /config/device/{device-name}/rfi-profile/{profile-name}  — Delete Rfi Profile For Specific Device
GET    /config/device/{device-name}/rfi-profile/{profile-name}  — Get a rfi profile used by a specific device
POST   /config/device/{device-name}/rfi-profile/{profile-name}  — Create Rfi-Profile For Specific Device
GET    /config/device/{device-name}/rg-mgmt-profile  — Get All Device RG Management Profiles
DELETE /config/device/{device-name}/rg-mgmt-profile/{profile-name}  — Delete RG Management Profile For Specific Device
GET    /config/device/{device-name}/rg-mgmt-profile/{profile-name}  — Get Particular RG Management Profile Of Device
POST   /config/device/{device-name}/rg-mgmt-profile/{profile-name}  — Create RG Management Profile For Specific Device
GET    /config/device/{device-name}/rmongos-profile  — Get all RMON GOS profiles used by a specific device
DELETE /config/device/{device-name}/rmongos-profile/{profile-name}  — Delete RMON GOS Profile For Specific Device
GET    /config/device/{device-name}/rmongos-profile/{profile-name}  — Get a rmon gos profile used by a specific device
POST   /config/device/{device-name}/rmongos-profile/{profile-name}  — Create RMON GOS Profile For Specific Device
GET    /config/device/{device-name}/route-config  — Get DPU IP static route configuration information
POST   /config/device/{device-name}/route-config  — Create DPU IP static configuration route
DELETE /config/device/{device-name}/route-config/destination-prefix/{destination-prefix}/next-hop/{next-hop}  — Delete DPU IP static route configuration information
GET    /config/device/{device-name}/searchIP  — Get all DHCP Leases used by a specific device ip
GET    /config/device/{device-name}/sensor-details  — Get all Sensors
GET    /config/device/{device-name}/service-inventory  — Get Service Inventory on the specific device
GET    /config/device/{device-name}/service-oam  — Get all service oam
POST   /config/device/{device-name}/service-oam  — Create a new service-oam
PUT    /config/device/{device-name}/session/{session-id}/logout  — forward CLI logout command
GET    /config/device/{device-name}/shelf  — Get all
GET    /config/device/{device-name}/shelf/{shelf-id}  — Get shelf by shelf-id
GET    /config/device/{device-name}/shelf/{shelf-id}/slot  — Get all
GET    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}  — Get card by slot-id
GET    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/images  — Get card by slot-id
GET    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port  — Get all
GET    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}  — Get port by port-id
PUT    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}  — Update port by port-id
POST   /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/enni  — Create Vlan from E-NNI Interface
PUT    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/enni  — Create Vlan from E-NNI Interface
POST   /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/rmon-session  — Setup Rmon Session
DELETE /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/rmon-session/{bin-duration}  — Delete RmonSession from Interface
DELETE /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/tsp  — Delete TSP from Interface
PUT    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/tsp/{tsp-name}  — Add TSP in Interface
DELETE /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/vlan/{vlan-id}/enni  — Delete Vlan from E-NNI Interface
DELETE /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/vlan/{vlan-id}/matchVlan/{match-vlan-id}/enni  — Delete MatchVlan from E-NNI Interface
PUT    /config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/vlan/{vlan-id}/shutdown/{shutdown}/enni  — Update Vlan from E-NNI Interface
GET    /config/device/{device-name}/sip-profile  — Get All Device Sip Profiles
DELETE /config/device/{device-name}/sip-profile/{profile-name}  — Delete SipProfile For Specific Device
GET    /config/device/{device-name}/sip-profile/{profile-name}  — Get Particular Sip Profile Of Device
POST   /config/device/{device-name}/sip-profile/{profile-name}  — Create SipProfile For Specific Device
DELETE /config/device/{device-name}/slot  — Remove Slot profiles
POST   /config/device/{device-name}/slot  — Create Slot
GET    /config/device/{device-name}/stickyIPv4  — Get Sticky IPv4 Address from the specific device
POST   /config/device/{device-name}/stickyIPv4  — Create Sticky IPv4 for a pool
GET    /config/device/{device-name}/stickyIPv4/{pool-name}  — Get Sticky IPv4 Address for a DHCP v4 Server Pool from the specific device
GET    /config/device/{device-name}/stickyIPv6  — Get Sticky IPv6 Address from the specific device
POST   /config/device/{device-name}/stickyIPv6  — Create Sticky IPv6 for a pool
GET    /config/device/{device-name}/stickyIPv6/{pool-name}  — Get Sticky IPv6 Address for a DHCP v6 Server Pool from the specific device
GET    /config/device/{device-name}/subscriber-service-template  — Get all SubscriberServiceTemplate used by a specific device
DELETE /config/device/{device-name}/subscriber-service-template/{profile-name}  — Delete SubscriberService Template For Specific Device
GET    /config/device/{device-name}/subscriber-service-template/{profile-name}  — Get SubscriberService Template used by a specific device and specific subscriberServiceTemplateName
POST   /config/device/{device-name}/subscriber-service-template/{profile-name}  — Create SubscriberService Template For Specific Device
GET    /config/device/{device-name}/sync-ae-management  — Sync the AEManagement on the specific device
GET    /config/device/{device-name}/syslog-profile  — Get all syslog host information used by a specific device
GET    /config/device/{device-name}/syslog-profile/{ip}  — Get a syslog host info used by a specific device
DELETE /config/device/{device-name}/sysloghost  — Delete SyslogHostInfo profiles
GET    /config/device/{device-name}/sysloghost  — Get all SyslogHost profiles used by a specific device
POST   /config/device/{device-name}/sysloghost  — Create SyslogHostInfo
PUT    /config/device/{device-name}/sysloghost  — Update SyslogHostInfo
GET    /config/device/{device-name}/sysloghost/{profile-name}  — Get SyslogHost profile used by a specific device
GET    /config/device/{device-name}/system-craft  — Get all
PUT    /config/device/{device-name}/system-craft  — Update SystemCraft
GET    /config/device/{device-name}/system-craft/{name}  — Get SystemCraft By Name
GET    /config/device/{device-name}/system-craft/{name}/status  — Get SystemCraft Status
GET    /config/device/{device-name}/tacacs  — Get Tacacs By Device
POST   /config/device/{device-name}/tacacs  — Push Tacacs by specific device
DELETE /config/device/{device-name}/tacacs/host/{host}  — Delete Tacacs
GET    /config/device/{device-name}/tdd-profile  — Get all tdd profiles used by a specific device
DELETE /config/device/{device-name}/tdd-profile/{profile-name}  — Delete TDD Profile For Specific Device
GET    /config/device/{device-name}/tdd-profile/{profile-name}  — Get a tdd profile used by a specific device
POST   /config/device/{device-name}/tdd-profile/{profile-name}  — Create TDD-Profile For Specific Device
GET    /config/device/{device-name}/tdm-profile  — Get All Device TDM Profiles
DELETE /config/device/{device-name}/tdm-profile/{profile-name}  — Delete TDMProfile For Specific Device
GET    /config/device/{device-name}/tdm-profile/{profile-name}  — Get Particular TDM Profile Of Devicee
POST   /config/device/{device-name}/tdm-profile/{profile-name}  — Create TDMProfile For Specific Device
GET    /config/device/{device-name}/tod-setting/time  — Get all tod setting time used by a specific device
POST   /config/device/{device-name}/tod-setting/time  — Post tod setting time
GET    /config/device/{device-name}/tod-setting/timezone  — Get all tod setting timezone used by a specific device
POST   /config/device/{device-name}/tod-setting/timezone  — Post tod setting timezone
POST   /config/device/{device-name}/traceroute/destination/{destination}  — Create New Trace Route Destination
GET    /config/device/{device-name}/transport-service-profile  — Get all transport service profiles used by a specific device
GET    /config/device/{device-name}/transport-service-profile/{profile-name}  — Get a transport service profile used by a specific device
POST   /config/device/{device-name}/transport-service-profile/{profile-name}  — Create TransportServiceProfile For Specific Device
DELETE /config/device/{device-name}/transport-service-profile/{profile-name}/remove-vlan/{vlan}  — Delete vlan from Transport service profiles
GET    /config/device/{device-name}/unassigned-ont/all  — Get All Unassigned Ont by DeviceName
POST   /config/device/{device-name}/unassigned-ont/unassigned  — Update Unassigned Ont by DeviceName
PUT    /config/device/{device-name}/unassigned-ont/unassigned  — Update Unassigned Ont by DeviceName
GET    /config/device/{device-name}/unassigned-ont/{ont-serial-number}  — Get Unassigned Ont By Ont Serial Number
GET    /config/device/{device-name}/unassigned-ont/{ont-serial-number}/pon-system-id/{pon-system-id}  — Get Unassigned Ont By Channel Group Pon System Id
GET    /config/device/{device-name}/upgrade  — Get all Auto Upgrade used by a specific device
POST   /config/device/{device-name}/upgrade  — Post Upgrade
GET    /config/device/{device-name}/upstream-data-rate-profile  — Get all upstream data rate profiles used by a specific device
DELETE /config/device/{device-name}/upstream-data-rate-profile/{profile-name}  — Delete Upstream Data Rate Profile For Specific Device
GET    /config/device/{device-name}/upstream-data-rate-profile/{profile-name}  — Get an upstream data rate profile used by a specific device
POST   /config/device/{device-name}/upstream-data-rate-profile/{profile-name}  — Create Upstream Data Rate-Profile For Specific Device
GET    /config/device/{device-name}/upstream-power-back-off-profile  — Get all upstream power back off profiles used by a specific device
DELETE /config/device/{device-name}/upstream-power-back-off-profile/{profile-name}  — Delete TDD Profile For Specific Device
GET    /config/device/{device-name}/upstream-power-back-off-profile/{profile-name}  — Get an upstream power back off profile used by a specific device
POST   /config/device/{device-name}/upstream-power-back-off-profile/{profile-name}  — Create UpstreamPowerBackOffProfile For Specific Device
GET    /config/device/{device-name}/vectoring  — Get all vectoring profiles used by a specific device
DELETE /config/device/{device-name}/vectoring-profile/{profile-name}  — Delete Vectoring Profile For Specific Device
POST   /config/device/{device-name}/vectoring-profile/{profile-name}  — Create Vectoring-Profile For Specific Device
GET    /config/device/{device-name}/vectoring/{profile-name}  — Get a vectoring profile used by a specific device
GET    /config/device/{device-name}/version  — Get DPU version
GET    /config/device/{device-name}/vlan  — Get All Vlan-Id's Of Device
POST   /config/device/{device-name}/vlan  — Create Vlan
PUT    /config/device/{device-name}/vlan  — Update Vlan
DELETE /config/device/{device-name}/vlan/{vlan-id}  — Delete Vlan
GET    /config/device/{device-name}/vlan/{vlan-id}  — Get Vlan
DELETE /config/device/{device-name}/vlan/{vlan-id}/access-group  — Delete Vlan's Access-Group
DELETE /config/device/{device-name}/vlan/{vlan-id}/access-group/{direction}  — Delete Vlan's Access-Group
GET    /config/device/{device-name}/voip-profile-server  — Get all VoipProfileServer profiles used by a specific device
GET    /config/device/{device-name}/vrf  — Get all Vrf profiles used by a specific device
GET    /config/device/{device-name}/wanmodule  — Get all WanModules
PUT    /config/device/{device-name}/wanmodule  — Update WanModule
GET    /config/device/{device-name}/wanmodule/status  — Get all WanModules status
GET    /config/e9/device/{device-name}/service-oam  — Get all service oam
POST   /config/e9/device/{device-name}/service-oam  — Create a new service-oam
GET    /config/profile/dhcp-v6-server-pool  — Get all DHCP V6 Server Pools Profile
GET    /config/profile/dhcp-v6-server-pool/{profile-name}  — Get DHCP V6 Server Pools by name
POST   /device/{device-name}/ffp  — Create New FFP Port
PUT    /device/{device-name}/ffp  — Updating FFP Port
GET    /device/{device-name}/ffp/available-ffp-geo-pon-port  — Get FFP-Geo Available Pon Ports
GET    /device/{device-name}/ffp/check/allFFPGeoNonActive  — Check All FFP-Geo non-active
GET    /device/{device-name}/ffp/getAll/{refresh}  — Get All  FFP Ports
POST   /device/{device-name}/ffp/multiswitchover  — Switch Multiple Net FFP-Geo Working and Standby on one node by specifying ffp-geo names with comma splitted
POST   /device/{device-name}/ffp/switchoverAll  — Switch All Net FFP-Geo Working and Stand-by State
DELETE /device/{device-name}/ffp/{ffp-port-name}  — Delete FFP Port
GET    /device/{device-name}/ffp/{ffp-port-name}  — Get FFP Port
GET    /device/{device-name}/ffp/{ffp-port-name}/status  — Get FFP Port status
GET    /device/{device-name}/route-config  — Get DPU IP static route configuration information
GET    /ont/searchall  — Get ONT Search
GET    /settings/asm-status  — Retrieve ASM Service Status setting
PUT    /settings/asm-status  — Update ASM Service Status setting
GET    /settings/vlan-cvlan-reuse  — Retrieve Reuse Vlan/Cvlan Tag Setting
PUT    /settings/vlan-cvlan-reuse  — Update Reuse Vlan/Cvlan Tag Setting
GET    /sync/profile/transport-service-profile/device/{device-name}  — Get all merged transportservice profiles
DELETE /sync/profile/transport-service-profile/device/{device-name}/transport-service-profile  — Delete TransportServiceProfile For Specific Device
POST   /sync/profile/transport-service-profile/device/{device-name}/transport-service-profile  — Create TransportServiceProfile For Specific Device
PUT    /sync/profile/transport-service-profile/device/{device-name}/transport-service-profile  — Update TransportServiceProfile For Specific Device
```

## Config Profile (128)
```
GET    /config/device/{device-name}/classMap-ethernet  — Get all classMap ethernet profiles used by a specific device
GET    /config/device/{device-name}/classMap-ip  — Get all classmap Ip profiles used by a specific device
GET    /config/device/{device-name}/classMap-ip/{profile-name}  — Get a ClassMap profile used by a specific device
GET    /config/profile/G8032Ring  — Get All G8032 Profiles
GET    /config/profile/access-list  — Get All Access List Ethernet Profiles
GET    /config/profile/access-list-ipv4  — Get All Access List Ipv4 Profiles
GET    /config/profile/access-list-ipv4/{profile-name}  — Get All Access List Ipv4 Profile
GET    /config/profile/access-list-ipv6  — Get All Access List Ipv6 Profiles
GET    /config/profile/access-list-ipv6/{profile-name}  — Get All Access List Ipv6 Profile
GET    /config/profile/access-list/{profile-name}  — Get All Access List Ethernet Profile
GET    /config/profile/aggregate-shaper-profile  — Get All Aggregate Shaper Profiles
GET    /config/profile/aggregated-service  — Get all Aggregated Services
GET    /config/profile/aggregated-service/{profile-name}  — Get all Aggregated Services
GET    /config/profile/authentication-profile  — Get all Authentication Profiles
GET    /config/profile/authentication-profile/{profile-name}  — Get all Authentication Profiles
GET    /config/profile/bandwidth-profile  — Get all bandwidth profiles
GET    /config/profile/bandwidth-profile/{profile-name}  — Get bandwidth profiles by name
GET    /config/profile/classMap-ip  — Get All ClassMap profiles
GET    /config/profile/cosq-profile  — Get All CosQ Profiles
GET    /config/profile/cosq-profile/{profile-name}  — Get Particualr CosQ Profile
GET    /config/profile/delay-measurement-profile  — Get All delay measurement Profiles
GET    /config/profile/dhcp-profile  — Get all DHCP profiles
GET    /config/profile/dhcp-profile/{profile-name}  — Get DHCP profiles by name
GET    /config/profile/dhcp-v4-relay-profile  — Get all DHCP v4 Relay Server profiles
GET    /config/profile/dhcp-v4-relay-profile/{profile-name}  — Get DHCP V4 Relay Server Profiles by name
GET    /config/profile/dhcp-v4-server-pool  — Get all DHCP V4 Server Pools
GET    /config/profile/dhcp-v4-server-pool/{profile-name}  — Get DHCP V4 Server Pools by name
GET    /config/profile/dhcp-v4-server-profile  — Get all DHCP V4 Server Profiles
GET    /config/profile/dhcp-v4-server-profile/{profile-name}  — Get DHCP V4 Server Profiles by name
GET    /config/profile/dhcp-v6-relay-profile  — Get all DHCP v6 Relay Server profiles
GET    /config/profile/dhcp-v6-relay-profile/{profile-name}  — Get DHCP v6 Relay Server Profiles by name
GET    /config/profile/dhcp-v6-server-profile  — Get all DHCP V6 Server Profiles
GET    /config/profile/dhcp-v6-server-profile/{profile-name}  — Get DHCP V6 Server Profiles by name
GET    /config/profile/dialplan-profile  — Get All DialPlan Profiles
GET    /config/profile/diameter-client-instance  — Get All Diameter Client Instances
GET    /config/profile/diameter-peer-profile  — Get All Diameter Peer Profiles
GET    /config/profile/downstream-data-rate-profile  — Get All  Downstream DataRate profiles
GET    /config/profile/downstream-data-rate-profile/{profile-name}  — Get downstream datarate profile by name
GET    /config/profile/dscpmap-profile  — Get All DSCP Map Profiles
GET    /config/profile/dscpmap-profile/{profile-name}  — Get DSCP Map Profile by name
GET    /config/profile/dta-profile  — Get All Dta Profiles
GET    /config/profile/dta-profile/{profile-name}  — Get dta profile by name
GET    /config/profile/erps  — Get All ERPS profiles
GET    /config/profile/fast-rate-adaptation-profile  — Get All Fast Rate Adaptation Profiles
GET    /config/profile/fast-rate-adaptation-profile/{profile-name}  — Get Fast Rate Adaptation Profile By Name
GET    /config/profile/h248-profile  — Get All H248 Profiles
GET    /config/profile/h248-profile/{profile-name}  — Get Particular  H248 Profile
GET    /config/profile/id-profile  — Get All ID Profiles
GET    /config/profile/id-profile/{profile-name}  — Get ID Profile By Name
GET    /config/profile/igmp-profile  — Get All Igmp Profiles
GET    /config/profile/igmp-profile/{profile-name}  — Get igmp profile by name
GET    /config/profile/l2-dhcp-proxy-profile  — Get all L2 DHCP Proxy Profiles
GET    /config/profile/l2cp-profile  — Get all l2cp profiles
GET    /config/profile/l2cp-profile/{profile-name}  — Get l2cp profile by name
GET    /config/profile/l3-dhcp-profile  — Get all L3 DHCP Profiles
GET    /config/profile/l3-dhcp-profile/{profile-name}  — Get all L3 DHCP Profiles
GET    /config/profile/l3-dhcp-v6-profile  — Get all L3 DHCP V6 Profiles
GET    /config/profile/l3-dhcp-v6-profile/{profile-name}  — Get all L3 DHCP V6 Profiles
GET    /config/profile/line-config-vector  — Get All Line Configuration Vector Profiles
GET    /config/profile/line-config-vector/{profile-name}  — Get line configuration vector profile by name
GET    /config/profile/line-spectrum-profile  — Get All Line Spectrum Profiles
GET    /config/profile/line-spectrum-profile/{profile-name}  — Get line spectrum profile by name
GET    /config/profile/lldp-profile  — Get all lldp profiles
GET    /config/profile/lldp-profile/{profile-name}  — Get lldp profile by name
GET    /config/profile/loss-measurement-profile  — Get All loss measurement profiles
GET    /config/profile/matchlist-profile  — Get all matchlist profiles
GET    /config/profile/matchlist-profile/{profile-name}  — Get matchlist profile by name
GET    /config/profile/meg  — Get All MEG Profiles
GET    /config/profile/meg/{profile-name}  — Get Particular MEG Profile
GET    /config/profile/mgcp-profile  — Get All MGCP Profiles
GET    /config/profile/mgcp-profile/{profile-name}  — Get Particular MGCP Profile
GET    /config/profile/multicast-profile  — Get all multicast profiles
GET    /config/profile/multicast-profile/{profile-name}  — Get multicast profile by name
GET    /config/profile/multicast-whitelist-profile  — Get all multicast whitelist profiles
GET    /config/profile/multicast-whitelist-profile/{profile-name}  — Get multicast whitelist profile by name
GET    /config/profile/mvr-profile  — Get all mvr profiles
GET    /config/profile/mvr-profile/{profile-name}  — Get mvr profile by name
GET    /config/profile/noise-margin-profile  — Get All Noise Margin Profiles
GET    /config/profile/noise-margin-profile/{profile-name}  — Get Particular Noise Margin Profile
GET    /config/profile/oam-pm-profile  — Get All OAM PM Profiles
GET    /config/profile/oam-pm-profile/{profile-name}  — Get Particular OAM Profile
GET    /config/profile/ont-timing-profile  — Get All OntTiming Profiles
GET    /config/profile/ont-timing-profile/{profile-name}  — Get Particular OntTiming Profile
GET    /config/profile/oui-match-list  — Get All OuiMatchList Profiles
GET    /config/profile/oui-match-list/{profile-name}  — Get Particualr OuiMatchList Profile
GET    /config/profile/pcp-map  — Get All PcpMap Profiles
GET    /config/profile/policy-actions  — Get All PolicyAction Profiles
GET    /config/profile/policy-map  — Get All PolicyMap Profiles
GET    /config/profile/pon-jitter-delay-profile  — Get All Pon Jitter Delay Profiles
GET    /config/profile/pon-jitter-delay-profile/{profile-name}  — Get Particular Pon Jitter Delay Profile
GET    /config/profile/ponupstreampolicy  — Get All PON Upstream Policy Profiles
GET    /config/profile/pppoe-ia-profile  — Get all PPPOE-IA Profiles
GET    /config/profile/pppoe-ia-profile/{profile-name}  — Get all PPPOE-IA Profiles
GET    /config/profile/pppoe-profile  — Get all PPPOE Profiles
GET    /config/profile/pppoe-profile/{profile-name}  — Get all PPPOE Profiles
GET    /config/profile/priorityMap-profile  — Get all prioritymap profiles
GET    /config/profile/priorityMap-profile/{profile-name}  — Get prioritymap profile by name
GET    /config/profile/provisioned-devices/{profileType}  — Get all device profiles by type
GET    /config/profile/pwe3-gos-profile  — Get All pwe3-gos Profiles
GET    /config/profile/pwe3-profile  — Get All pwe3 Profiles
GET    /config/profile/radius-client-instance  — Get All Radius Client Instances
GET    /config/profile/radius-server-profile  — Get All Radius Server Profiles
GET    /config/profile/reinitialization-policy-profile  — Get all reinitialization policy profiles
GET    /config/profile/reinitialization-policy-profile/{profile-name}  — Get reinitialization profile by name
GET    /config/profile/retransmission-profile  — Get all retransmission profiles
GET    /config/profile/retransmission-profile/{profile-name}  — Get retransmission profile by name
GET    /config/profile/rfi-profile  — Get all rfi profiles
GET    /config/profile/rfi-profile/{profile-name}  — Get rfi profile by name
GET    /config/profile/rg-mgmt-profile  — Get All RG Management Profile
GET    /config/profile/rg-mgmt-profile/{profile-name}  — Get Particualr RG Management Profile
GET    /config/profile/rmongos-profile  — Get all RMON GOS profiles
GET    /config/profile/rmongos-profile/{profile-name}  — Get RMON GOS Profile by name
GET    /config/profile/sip-profile  — Get All Sip Profiles
GET    /config/profile/sip-profile/{profile-name}  — Get Particular Sip Profile
GET    /config/profile/subscriber-service-template  — Get all SubscriberService Templates
GET    /config/profile/subscriber-service-template/{profile-name}  — Get all SubscriberService Templates
GET    /config/profile/tdd-profile  — Get all tdd profiles
GET    /config/profile/tdd-profile/{profile-name}  — Get tdd profile by name
GET    /config/profile/tdm-profile  — Get All TDM Profiles
GET    /config/profile/tdm-profile/{profile-name}  — Get Particular TDM Profile
GET    /config/profile/transport-service-profile  — Get all transport service profiles
GET    /config/profile/transport-service-profile/{profile-name}  — Get transport service profile by name
GET    /config/profile/upstream-data-rate-profile  — Get all upstream data rate profiles
GET    /config/profile/upstream-data-rate-profile/{profile-name}  — Get upstream data rate profile by name
GET    /config/profile/upstream-power-back-off-profile  — Get all upstream power back off profiles
GET    /config/profile/upstream-power-back-off-profile/{profile-name}  — Get upstream power back off profile by name
GET    /config/profile/vectoring  — Get all vectoring profiles
GET    /config/profile/vectoring/{profile-name}  — Get vectoring profile by name
```

## Config Template (41)
```
GET    /config  — Get all
GET    /config/device/{device-name}/cpe-auto-upgrade  — Get all MES Port config
POST   /config/device/{device-name}/cpe-auto-upgrade/{flag}  — Enable/Disable CPE Auto Upgrade
GET    /config/service-template  — Get All Service Templates
POST   /config/service-template  — Create New Service Template
PUT    /config/service-template  — Update Service Template
DELETE /config/service-template/{service-template-name}  — Delete Service Template
GET    /config/service-template/{service-template-name}  — Get Service Template By Name
GET    /config/template/cpe-upgrades-template  — Get All Cpe Upgrades Template
POST   /config/template/cpe-upgrades-template  — Create a CPE Upgrade template
PUT    /config/template/cpe-upgrades-template  — Update a CPE Upgrade template
POST   /config/template/cpe-upgrades-template/device-name/{device-name}/auto-upgrade/{flag}  — Apply CPE Upgrade template on port
DELETE /config/template/cpe-upgrades-template/{cpe-upgrades-template-name}  — Delete CPE Upgrade template by name
GET    /config/template/cpe-upgrades-template/{cpe-upgrades-template-name}  — Get CPE upgrades template by name
POST   /config/template/cpe-upgrades-template/{cpe-upgrades-template-name}/apply-on/device-name/{device-name}/port/{port}  — Apply CPE Upgrade template on port
GET    /config/template/meg-template  — Get All Meg Template
POST   /config/template/meg-template  — Create Meg Template
PUT    /config/template/meg-template  — Upadate Meg Template
DELETE /config/template/meg-template/{meg-template-name}  — Delete Meg template
GET    /config/template/meg-template/{meg-template-name}  — Get Meg Template by name
GET    /config/template/node-template  — Get all node template
POST   /config/template/node-template  — Create a new node template
PUT    /config/template/node-template  — update/operate node template
DELETE /config/template/node-template/{node-template-name}  — Delete node template by name
GET    /config/template/node-template/{node-template-name}  — Get node template by name
GET    /config/template/ont-template  — Get all Ont Templates
POST   /config/template/ont-template  — Create Ont Templates
PUT    /config/template/ont-template  — Upadate Ont Templates
DELETE /config/template/ont-template/{ont-template-name}  — Delete ont template by name
GET    /config/template/ont-template/{ont-template-name}  — Get Ont Templates by name
GET    /config/template/port-template  — Get all Gfast or PON/Ethernet Port Template
POST   /config/template/port-template  — Create a new port template
PUT    /config/template/port-template  — update/operate port template
GET    /config/template/port-template/port-type/{port-type}  — Get port template by port type
DELETE /config/template/port-template/{template-name}  — Delete port template by name
GET    /config/template/port-template/{template-name}  — Get port template by name
GET    /config/template/service-template  — Get all Service Templates
POST   /config/template/service-template  — Create a new service template
PUT    /config/template/service-template  — update/operate service template
DELETE /config/template/service-template/{service-template-name}  — Delete service template by name
GET    /config/template/service-template/{service-template-name}  — Get service template by name
```

## EMS (82)
```
GET    /activate  — Get all MES Port config
GET    /activate/deviceGroup  — Get All Device Groups
POST   /activate/deviceGroup  — Create Device Group
DELETE /activate/deviceGroup/{name}  — Delete Device Group By Name
GET    /activate/deviceGroup/{name}  — Get Device Group By Name
PUT    /activate/deviceGroup/{name}  — Update Device Group By Name
GET    /activate/deviceGroup/{name}/getUnmanagedDevices  — Get Device Group Devices In Unmanagement Status By Device Group Name
GET    /alarms/stats  — Retrieve Alarm Statistics
GET    /config/task  — Get all device tasks
GET    /config/task/device/{device-name}  — Get device task
PUT    /config/task/{task-id}  — Abort device task
GET    /ems/active-subscriber  — Get Active Subcriber Count
GET    /ems/active-subscriber/browser  — Get Active Subscriber Count CSV
POST   /ems/import/subscriber/csv  — Import EMS Subscriber
GET    /ems/server-utilization/api-rate  — search all
GET    /ems/server-utilization/nbi/api/metrics  — search all
GET    /ems/serverProcess/geo/cluster/status  — search all
GET    /ems/serverProcess/status  — search all
GET    /ems/tag  — Get All Tags
POST   /ems/tag  — Create EMS Tag
PUT    /ems/tag  — Update object
DELETE /ems/tag/{name}  — Delete EMS Tag By Name
GET    /ems/tag/{name}  — Get Tag By Name
PUT    /ems/tag/{name}  — Update EMS Tag By Name
GET    /es/reindex  — ReIndex Elastic Search
GET    /es/search  — search all
GET    /es/{type}/search  — search by type
GET    /export/{type}/{target}  — Get all Export Files
DELETE /ftpserver  — Delete FTP Server By Name
GET    /ftpserver  — Get All FTP Servers
POST   /ftpserver  — Create FTP Server
PUT    /ftpserver  — Update FTP Server
GET    /ftpserver/{name}  — Get FTP Server By Name
GET    /health/apiRequest  — Get API request historical data (24Hrs / Hour / Week / Month)
GET    /health/historicalData  — Get historical monitor data (24Hrs/Hour / Weekly / Monthly)
DELETE /scheduledexport  — Delete All ScheduledExport Files
GET    /scheduledexport  — Get All ScheduledExport Files
POST   /scheduledexport  — Create ScheduledExport File
GET    /scheduledexport/{name}  — Get ScheduledExport File List By Name
DELETE /software-image  — Delete Software Image By Name
GET    /software-image  — Get All Software Images
POST   /software-image  — Create Software Image
PUT    /software-image  — Update Software Image
GET    /software-image/{name}  — Get Software Image By Name
DELETE /systemwhitelist  — Delete White List By Name and Type
GET    /systemwhitelist  — Get All White List
POST   /systemwhitelist  — Create White List
PUT    /systemwhitelist  — Update White List
GET    /systemwhitelist/whitelist  — Get White List By Name And Type
GET    /throttle/config  — Get API Rate Limit Configuration
POST   /throttle/config  — Create API Rate Limit Configuration
GET    /throttle/default  — Get Default API Rate Limit Configuration
GET    /userPref/{userName}  — Get User Preferences
PUT    /userPref/{userName}  — Update User Preference
GET    /workflow  — Get All WorkFlows
POST   /workflow  — Create WorkFlow
PUT    /workflow  — Update WorkFlow
GET    /workflow-service  — Get All Workflow Services
POST   /workflow-service  — Create Workflow Service
PUT    /workflow-service  — Update Workflow Service
DELETE /workflow-service/{name}  — Delete Workflow Service By Name
GET    /workflow-service/{name}  — Get Workflow Service By Name
POST   /workflow/pause/{workflow-name}  — Pause Report Workflow
PUT    /workflow/pause/{workflow-name}  — Pause Report WorkFlow
POST   /workflow/report-workflow  — Create Report WorkFlow
GET    /workflow/report-workflow-histories  — Get Report Workflow History
GET    /workflow/report-workflow/start/{workflow-name}  — Start Report Workflow By Name
PUT    /workflow/report-workflow/update  — Update Report WorkFlow
GET    /workflow/report-workflow/workflow-name/{workflow-name}  — Get All Report WorkFlows By Name
GET    /workflow/report-workflow/{type}  — Get All Report WorkFlows
DELETE /workflow/report/{workflow-name}  — Delete Report WorkFlow
POST   /workflow/resume/{workflow-name}  — Resume Report Workflow
PUT    /workflow/resume/{workflow-name}  — Resume Report WorkFlow
GET    /workflow/workflow-histories  — Get Workflow History
GET    /workflow/workflow-history/{history-id}  — Get Workflow History by id
GET    /workflow/workflow-history/{history-id}/device/{device-id}  — Get Device Workflow History
GET    /workflow/workflow-history/{history-id}/devices  — Get Device workflow History by id
DELETE /workflow/{workflow-id}  — Delete WorkFlow by id
GET    /workflow/{workflow-id}  — Get WorkFlow by id
PUT    /workflow/{workflow-id}/abort  — Abort WorkFlow
GET    /workflow/{workflow-id}/running-tasks  — Get workFlow running status
PUT    /workflow/{workflow-id}/suspend  — Suspend WorkFlow
```

## EMS Profile (749)
```
GET    /config/device/{device-name}/class-map  — Get All ClassMap Profiles used by a specific device
GET    /config/device/{device-name}/class-map/{profile-name}  — Get a ClassMap profile used by a specific device
GET    /config/device/{device-name}/policy-actions  — Get all PolicyAction profiles used by a specific device
GET    /config/device/{device-name}/policy-actions/{profile-name}  — Get PolicyAction Profile For Specific Device by Profile
GET    /config/device/{device-name}/policy-map  — Get all policyMap profiles used by a specific device
GET    /config/device/{device-name}/policy-map/{profile-name}  — Get PolicyMap Profile For Specific Device by Profile
GET    /config/device/{device-name}/ponuscos  — Get all ponuscos profiles used by a specific device
GET    /config/profile/class-map  — Get All ClassMap Profiles
GET    /config/profile/class-map/{profile-name}  — Get ClassMap Profile By Name
POST   /config/profile/sync/access-list-ipv4/{profile-name}  — Create Particular Sync Access List Ipv4 Profile
PUT    /config/profile/sync/access-list-ipv4/{profile-name}  — Update Particular Sync Access List Ipv4 Profile
POST   /config/profile/sync/access-list-ipv6/{profile-name}  — Create Particular Sync Access List Ipv6 Profile
PUT    /config/profile/sync/access-list-ipv6/{profile-name}  — Update Particular Sync Access List Ipv6 Profile
POST   /config/profile/sync/access-list/{profile-name}  — Create Particular Sync Access List Ethernet Profile
PUT    /config/profile/sync/access-list/{profile-name}  — Update Particular Sync Access List Ethernet Profile
POST   /config/profile/sync/aggregate-shaper-profile/{profile-name}  — Create Particular Sync Aggregate Shaper Profile
PUT    /config/profile/sync/aggregate-shaper-profile/{profile-name}  — Update Particular Sync Aggregate Shaper Profile
POST   /config/profile/sync/aggregated-service/{profile-name}  — Create Particular Sync Aggregated Service
PUT    /config/profile/sync/aggregated-service/{profile-name}  — Update Particular Sync Aggregated Service
POST   /config/profile/sync/authentication-profile/{profile-name}  — Create Particular Sync Authentication Profile
PUT    /config/profile/sync/authentication-profile/{profile-name}  — Update Particular Sync Authentication Profile
POST   /config/profile/sync/class-map/{profile-name}  — Create Particular Sync ClassMap Ethernet Profile
PUT    /config/profile/sync/class-map/{profile-name}  — Update Particular Sync ClassMap Ethernet Profile
POST   /config/profile/sync/classMap-ip/{profile-name}  — Create Particular Sync ClassMap IP Profile
PUT    /config/profile/sync/classMap-ip/{profile-name}  — Update Particular Sync ClassMap IP Profile
POST   /config/profile/sync/control-policy/{profile-name}  — Create Particular Sync ControlPolicy
PUT    /config/profile/sync/control-policy/{profile-name}  — Update Particular Sync ControlPolicy
POST   /config/profile/sync/cosq-profile/{profile-name}  — Create Particular Sync CosQ Profile
PUT    /config/profile/sync/cosq-profile/{profile-name}  — Update Particular Sync CosQ Profile
POST   /config/profile/sync/delay-measurement-profile/{profile-name}  — Create Particular Sync delay measurement Profile
PUT    /config/profile/sync/delay-measurement-profile/{profile-name}  — Update Particular Sync delay measurement Profile
POST   /config/profile/sync/dhcp-profile/{profile-name}  — Create Particular Sync DhcpProfile
PUT    /config/profile/sync/dhcp-profile/{profile-name}  — Update Particular Sync DhcpProfile
POST   /config/profile/sync/dhcp-v4-relay-profile/{profile-name}  — Create Particular Sync DHCP V4 Relay Server Profile
PUT    /config/profile/sync/dhcp-v4-relay-profile/{profile-name}  — Update Particular Sync DHCP V4 Relay Server Profile
POST   /config/profile/sync/dhcp-v4-server-pool/{profile-name}  — Create Particular Sync DHCP V4 Server Pool Profile
PUT    /config/profile/sync/dhcp-v4-server-pool/{profile-name}  — Update Particular Sync DHCP V4 Server Pool Profile
POST   /config/profile/sync/dhcp-v4-server-profile/{profile-name}  — Create Particular Sync DHCP V4 Server Profile
PUT    /config/profile/sync/dhcp-v4-server-profile/{profile-name}  — Update Particular Sync DHCP V4 Server Profile
POST   /config/profile/sync/dhcp-v6-relay-profile/{profile-name}  — Create Particular Sync DHCP v6 Relay Server Profile
PUT    /config/profile/sync/dhcp-v6-relay-profile/{profile-name}  — Update Particular Sync DHCP V6 Relay Server Profile
POST   /config/profile/sync/dhcp-v6-server-pool/{profile-name}  — Create Particular Sync DHCP V6 Server Pool Profile
PUT    /config/profile/sync/dhcp-v6-server-pool/{profile-name}  — Update Particular Sync DHCP V6 Server Pool Profile
POST   /config/profile/sync/dhcp-v6-server-profile/{profile-name}  — Create Particular Sync DHCP V6 Server Profile
PUT    /config/profile/sync/dhcp-v6-server-profile/{profile-name}  — Update Particular Sync ClassMap IP Profile
POST   /config/profile/sync/dialplan-profile/{profile-name}  — Create Particular Sync DialPlan Profile
PUT    /config/profile/sync/dialplan-profile/{profile-name}  — Update Particular Sync DialPlan Profile
POST   /config/profile/sync/diameter-client-instance/{profile-name}  — Create Particular Sync Diameter Client Instance
PUT    /config/profile/sync/diameter-client-instance/{profile-name}  — Update Particular Sync Diameter Client Instance
POST   /config/profile/sync/diameter-peer-profile/{profile-name}  — Create Particular Sync Diameter Peer Profile
PUT    /config/profile/sync/diameter-peer-profile/{profile-name}  — Update Particular Sync Diameter Peer Profile
POST   /config/profile/sync/dscpmap-profile/{profile-name}  — Create Particular Sync DSCP Map Profile
PUT    /config/profile/sync/dscpmap-profile/{profile-name}  — Update Particular Sync DSCP Map Profile
POST   /config/profile/sync/h248-profile/{profile-name}  — Create Particular Sync H248Profile
PUT    /config/profile/sync/h248-profile/{profile-name}  — Update Particular Sync H248Profile
POST   /config/profile/sync/id-profile/{profile-name}  — Create Particular Sync Id Profile
PUT    /config/profile/sync/id-profile/{profile-name}  — Update Particular Sync Id Profile
POST   /config/profile/sync/igmp-profile/{profile-name}  — Create Particular Sync Igmp
PUT    /config/profile/sync/igmp-profile/{profile-name}  — Update Particular Sync Igmp
POST   /config/profile/sync/ipv4-prefix/{profile-name}  — Create Particular Sync IPv4 Prefix Profile
PUT    /config/profile/sync/ipv4-prefix/{profile-name}  — Update Particular Sync IPv4 Prefix Profile
POST   /config/profile/sync/ipv6-prefix/{profile-name}  — Create Particular Sync IPv6 Prefix Profile
PUT    /config/profile/sync/ipv6-prefix/{profile-name}  — Update Particular Sync IPv6 Prefix Profile
POST   /config/profile/sync/l2-dhcp-proxy-profile/{profile-name}  — Create Particular Sync L2 DHCP Proxy Profile
PUT    /config/profile/sync/l2-dhcp-proxy-profile/{profile-name}  — Update Particular Sync L2 DHCP Proxy Profile
POST   /config/profile/sync/l2cp-profile/{profile-name}  — Create Particular Sync L2CP Profile
PUT    /config/profile/sync/l2cp-profile/{profile-name}  — Update Particular Sync L2CP Profile
POST   /config/profile/sync/l3-dhcp-profile/{profile-name}  — Create Particular Sync L3 DHCP Profile
PUT    /config/profile/sync/l3-dhcp-profile/{profile-name}  — Update Particular Sync L3 DHCP Profile
POST   /config/profile/sync/l3-dhcp-v6-profile/{profile-name}  — Create Particular Sync L3 DHCP V6 Profile
PUT    /config/profile/sync/l3-dhcp-v6-profile/{profile-name}  — Update Particular Sync L3 DHCP V6 Profile
POST   /config/profile/sync/loss-measurement-profile/{profile-name}  — Create Particular Sync loss measurement profile
PUT    /config/profile/sync/loss-measurement-profile/{profile-name}  — Update Particular Sync loss measurement profile
POST   /config/profile/sync/mgcp-profile/{profile-name}  — Create Particular Sync MGCPProfile
PUT    /config/profile/sync/mgcp-profile/{profile-name}  — Update Particular Sync MGCPProfile
POST   /config/profile/sync/mgt-interface/{profile-name}  — Create Particular Sync ManagementInterfaceDevice
PUT    /config/profile/sync/mgt-interface/{profile-name}  — Update Particular Sync ManagementInterfaceDevice
POST   /config/profile/sync/multicast-profile/{profile-name}  — Create Particular Sync Multicast Profile
PUT    /config/profile/sync/multicast-profile/{profile-name}  — Update Particular Sync Multicast Profile
POST   /config/profile/sync/multicast-whitelist-profile/{profile-name}  — Create Particular Sync MulticastWhiteList Profile
PUT    /config/profile/sync/multicast-whitelist-profile/{profile-name}  — Update Particular Sync MulticastWhitelist Profile
POST   /config/profile/sync/mvr-profile/{profile-name}  — Create Particular Sync MVR Profile
PUT    /config/profile/sync/mvr-profile/{profile-name}  — Update Particular Sync MVR Profile
POST   /config/profile/sync/nid-mgmt-profile/{profile-name}  — Create Particular Sync Nid Mgmt Profile
PUT    /config/profile/sync/nid-mgmt-profile/{profile-name}  — Update Particular Sync Nid Mgmt Profile
POST   /config/profile/sync/ntp/{profile-name}  — Create Particular Sync Ntp Profile
PUT    /config/profile/sync/ntp/{profile-name}  — Update Particular Sync Ntp Profile
POST   /config/profile/sync/oam-pm-profile/{profile-name}  — Create Particular Sync Oam Pm Profile
PUT    /config/profile/sync/oam-pm-profile/{profile-name}  — Update Particular Sync Oam Pm Profile
POST   /config/profile/sync/ont-profile/{profile-name}  — Create Particular Sync OntProfile
PUT    /config/profile/sync/ont-profile/{profile-name}  — Update Particular Sync Ont Profile
POST   /config/profile/sync/ont-timing-profile/{profile-name}  — Create Particular Sync OntTimingProfile
PUT    /config/profile/sync/ont-timing-profile/{profile-name}  — Update Particular Sync OntTimingProfile
POST   /config/profile/sync/oui-match-list/{profile-name}  — Create Particular Sync OuiMatchListProfile
PUT    /config/profile/sync/oui-match-list/{profile-name}  — Update Particular Sync OuiMatchListProfile
POST   /config/profile/sync/pcp-map/{profile-name}  — Create Particular Sync PcpMap
PUT    /config/profile/sync/pcp-map/{profile-name}  — Update Particular Sync PcpMap
POST   /config/profile/sync/policy-actions/{profile-name}  — Create Particular Sync PolicyAction
PUT    /config/profile/sync/policy-actions/{profile-name}  — Update Particular Sync PolicyAction
POST   /config/profile/sync/policy-map/{profile-name}  — Create Particular Sync PolicyMap
PUT    /config/profile/sync/policy-map/{profile-name}  — Update Particular Sync PolicyMap
POST   /config/profile/sync/pon-jitter-delay-profile/{profile-name}  — Create Particular Sync PonJitterDelayProfile
PUT    /config/profile/sync/pon-jitter-delay-profile/{profile-name}  — Update Particular Sync PonJitterDelayProfile
POST   /config/profile/sync/ponupstreampolicy/{profile-name}  — Create Particular Sync PON Upstream Policy Profile
PUT    /config/profile/sync/ponupstreampolicy/{profile-name}  — Update Particular Sync PON Upstream Policy Profile
POST   /config/profile/sync/ponuscos/{profile-name}  — Create Particular Sync PonUSCos Profile
PUT    /config/profile/sync/ponuscos/{profile-name}  — Update Particular Sync ClassMap IP Profile
POST   /config/profile/sync/pppoe-ia-profile/{profile-name}  — Create Particular Sync PPPOE-IA Profile
PUT    /config/profile/sync/pppoe-ia-profile/{profile-name}  — Update Particular Sync PPPOE-IA Profile
POST   /config/profile/sync/pppoe-profile/{profile-name}  — Create Particular Sync PPPOE Profile
PUT    /config/profile/sync/pppoe-profile/{profile-name}  — Update Particular Sync PPPOE Profile
POST   /config/profile/sync/priorityMap-profile/{profile-name}  — Create Particular Sync Priority Map Profile
PUT    /config/profile/sync/priorityMap-profile/{profile-name}  — Update Particular Sync Priority Map Profile
POST   /config/profile/sync/pwe3-gos-profile/{profile-name}  — Create Particular Sync pwe3-gos Profile
PUT    /config/profile/sync/pwe3-gos-profile/{profile-name}  — Update Particular Sync pwe3-gos Profile
POST   /config/profile/sync/pwe3-profile/{profile-name}  — Create Particular Sync Pwe3 Profile
PUT    /config/profile/sync/pwe3-profile/{profile-name}  — Update Particular Sync pwe3 Profile
POST   /config/profile/sync/radius-client-instance/{profile-name}  — Create Particular Sync Radius Client Instance
PUT    /config/profile/sync/radius-client-instance/{profile-name}  — Update Particular Sync Radius Client Instance
POST   /config/profile/sync/radius-server-profile/{profile-name}  — Create Particular Sync Radius Server Profile
PUT    /config/profile/sync/radius-server-profile/{profile-name}  — Update Particular Sync Radius Server Profile
POST   /config/profile/sync/rg-mgmt-profile/{profile-name}  — Create Particular Sync RG Management Profile
PUT    /config/profile/sync/rg-mgmt-profile/{profile-name}  — Update Particular Sync RG Management Profile
POST   /config/profile/sync/rmongos-profile/{profile-name}  — Create Particular Sync RmonGos Profile
PUT    /config/profile/sync/rmongos-profile/{profile-name}  — Update Particular Sync RmonGos Profile
POST   /config/profile/sync/sip-profile/{profile-name}  — Create Particular Sync SipProfile
PUT    /config/profile/sync/sip-profile/{profile-name}  — Update Particular Sync SipProfile
POST   /config/profile/sync/subscriber-service-template/{profile-name}  — Create Particular Sync SubscriberService Template
PUT    /config/profile/sync/subscriber-service-template/{profile-name}  — Update Particular Sync SubscriberService Template
DELETE /config/profile/sync/summary/access-list-ipv4/{profile-name}  — Delete Access List Ipv4 Profile Sync Summary
GET    /config/profile/sync/summary/access-list-ipv4/{profile-name}  — Get Access List Ipv4 Profile Sync Summary
DELETE /config/profile/sync/summary/access-list-ipv6/{profile-name}  — Delete Access List Ipv6 Profile Sync Summary
GET    /config/profile/sync/summary/access-list-ipv6/{profile-name}  — Get Access List Ipv6 Profile Sync Summary
DELETE /config/profile/sync/summary/access-list/{profile-name}  — Delete Access List Ethernet Profile Sync Summary
GET    /config/profile/sync/summary/access-list/{profile-name}  — Get Access List Ethernet Profile Sync Summary
DELETE /config/profile/sync/summary/aggregate-shaper-profile/{profile-name}  — Delete Aggregate Shaper Profile Sync Summary
GET    /config/profile/sync/summary/aggregate-shaper-profile/{profile-name}  — Get Aggregate Shaper Profile Sync Summary
DELETE /config/profile/sync/summary/aggregated-service/{profile-name}  — Delete Aggregated Service Sync Summary
GET    /config/profile/sync/summary/aggregated-service/{profile-name}  — Get Aggregated Services Sync Summary
DELETE /config/profile/sync/summary/authentication-profile/{profile-name}  — Delete Authentication Profile Sync Summary
GET    /config/profile/sync/summary/authentication-profile/{profile-name}  — Get Authentication Profile Sync Summary
DELETE /config/profile/sync/summary/class-map/{profile-name}  — Delete ClassMap Ethernet Profile Sync Summary
GET    /config/profile/sync/summary/class-map/{profile-name}  — Get ClassMap Ethernet Profile Sync Summary
DELETE /config/profile/sync/summary/classMap-ip/{profile-name}  — Delete ClassMap IP Profile Sync Summary
GET    /config/profile/sync/summary/classMap-ip/{profile-name}  — Get ClassMap IP Profile Sync Summary
DELETE /config/profile/sync/summary/control-policy/{profile-name}  — Delete ControlPolicy Sync Summary
GET    /config/profile/sync/summary/control-policy/{profile-name}  — Get ControlPolicy Sync Summary
DELETE /config/profile/sync/summary/cosq-profile/{profile-name}  — Delete CosQ Profile Sync Summary
GET    /config/profile/sync/summary/cosq-profile/{profile-name}  — Get CosQ Profile Sync Summary
DELETE /config/profile/sync/summary/delay-measurement-profile/{profile-name}  — Delete delay measurement Profile Sync Summary
GET    /config/profile/sync/summary/delay-measurement-profile/{profile-name}  — Get delay measurement Profile Sync Summary
DELETE /config/profile/sync/summary/dhcp-profile/{profile-name}  — Delete DhcpProfile Sync Summary
GET    /config/profile/sync/summary/dhcp-profile/{profile-name}  — Get DhcpProfile Sync Summary
DELETE /config/profile/sync/summary/dhcp-v4-relay-profile/{profile-name}  — Delete DHCP V4 Relay Server Profile Sync Summary
GET    /config/profile/sync/summary/dhcp-v4-relay-profile/{profile-name}  — Get DHCP V4 Relay Server Profile Sync Summary
DELETE /config/profile/sync/summary/dhcp-v4-server-pool/{profile-name}  — Delete DHCP V4 Server Pool Profile Sync Summary
GET    /config/profile/sync/summary/dhcp-v4-server-pool/{profile-name}  — Get DHCP V4 Server Pool Profile Sync Summary
DELETE /config/profile/sync/summary/dhcp-v4-server-profile/{profile-name}  — Delete DHCP V4 Server Profile Sync Summary
GET    /config/profile/sync/summary/dhcp-v4-server-profile/{profile-name}  — Get DHCP V4 Server Profile Sync Summary
DELETE /config/profile/sync/summary/dhcp-v6-relay-profile/{profile-name}  — Delete DHCP v6 Relay Server Profile Sync Summary
GET    /config/profile/sync/summary/dhcp-v6-relay-profile/{profile-name}  — Get DHCP v6 Relay Server Profile Sync Summary
DELETE /config/profile/sync/summary/dhcp-v6-server-pool/{profile-name}  — Delete DHCP V6 Server Pool Profile Sync Summary
GET    /config/profile/sync/summary/dhcp-v6-server-pool/{profile-name}  — Get DHCP V6 Server Pool Profile Sync Summary
DELETE /config/profile/sync/summary/dhcp-v6-server-profile/{profile-name}  — Delete DHCP V6 Server Profile Sync Summary
GET    /config/profile/sync/summary/dhcp-v6-server-profile/{profile-name}  — Get DHCP V6 Server Profile Sync Summary
DELETE /config/profile/sync/summary/dialplan-profile/{profile-name}  — Delete DialPlan Profile Sync Summary
GET    /config/profile/sync/summary/dialplan-profile/{profile-name}  — Get DialPlan Profile Sync Summary
DELETE /config/profile/sync/summary/diameter-client-instance/{profile-name}  — Delete Diameter Client Instance Sync Summary
GET    /config/profile/sync/summary/diameter-client-instance/{profile-name}  — Get Diameter Client Instance Sync Summary
DELETE /config/profile/sync/summary/diameter-peer-profile/{profile-name}  — Delete Diameter Peer Profile Sync Summary
GET    /config/profile/sync/summary/diameter-peer-profile/{profile-name}  — Get Diameter Peer Profile Sync Summary
DELETE /config/profile/sync/summary/dscpmap-profile/{profile-name}  — Delete DSCP Map Profile Sync Summary
GET    /config/profile/sync/summary/dscpmap-profile/{profile-name}  — Get DSCP Map Profile Sync Summary
DELETE /config/profile/sync/summary/h248-profile/{profile-name}  — Delete H248Profile Sync Summary
GET    /config/profile/sync/summary/h248-profile/{profile-name}  — Get H248Profile Sync Summary
DELETE /config/profile/sync/summary/id-profile/{profile-name}  — Delete Id Profile Sync Summary
GET    /config/profile/sync/summary/id-profile/{profile-name}  — Get Id Profile Sync Summary
DELETE /config/profile/sync/summary/igmp-profile/{profile-name}  — Delete Igmp Profile Sync Summary
GET    /config/profile/sync/summary/igmp-profile/{profile-name}  — Get Igmp sync Summary
DELETE /config/profile/sync/summary/ipv4-prefix/{profile-name}  — Delete IPv4 Prefix Profile Sync Summary
GET    /config/profile/sync/summary/ipv4-prefix/{profile-name}  — Get IPv4 Prefix Profile Sync Summary
DELETE /config/profile/sync/summary/ipv6-prefix/{profile-name}  — Delete IPv6 Prefix Profile Sync Summary
GET    /config/profile/sync/summary/ipv6-prefix/{profile-name}  — Get IPv6 Prefix Profile Sync Summary
DELETE /config/profile/sync/summary/l2-dhcp-proxy-profile/{profile-name}  — Delete L2 DHCP Proxy Profile Sync Summary
GET    /config/profile/sync/summary/l2-dhcp-proxy-profile/{profile-name}  — Get L2 DHCP Proxy Profile Sync Summary
DELETE /config/profile/sync/summary/l2cp-profile/{profile-name}  — Delete L2CP Profile Sync Summary
GET    /config/profile/sync/summary/l2cp-profile/{profile-name}  — Get IGMP Profile Sync Summary
DELETE /config/profile/sync/summary/l3-dhcp-profile/{profile-name}  — Delete L3 DHCP Profile Sync Summary
GET    /config/profile/sync/summary/l3-dhcp-profile/{profile-name}  — Get L3 DHCP Profile Sync Summary
DELETE /config/profile/sync/summary/l3-dhcp-v6-profile/{profile-name}  — Delete L3 DHCP V6 Profile Sync Summary
GET    /config/profile/sync/summary/l3-dhcp-v6-profile/{profile-name}  — Get L3 DHCP V6 Profile Sync Summary
DELETE /config/profile/sync/summary/loss-measurement-profile/{profile-name}  — Delete loss measurement profile Sync Summary
GET    /config/profile/sync/summary/loss-measurement-profile/{profile-name}  — Get loss measurement profile Sync Summary
DELETE /config/profile/sync/summary/mgcp-profile/{profile-name}  — Delete MGCPProfile Sync Summary
GET    /config/profile/sync/summary/mgcp-profile/{profile-name}  — Get MGCPProfile Sync Summary
DELETE /config/profile/sync/summary/mgt-interface/{profile-name}  — Delete ManagementInterfaceDevice Sync Summary
GET    /config/profile/sync/summary/mgt-interface/{profile-name}  — Get ManagementInterfaceDevice Sync Summary
DELETE /config/profile/sync/summary/multicast-profile/{profile-name}  — Delete Multicast Profile Sync Summary
GET    /config/profile/sync/summary/multicast-profile/{profile-name}  — Get Multicast Profile Sync Summary
DELETE /config/profile/sync/summary/multicast-whitelist-profile/{profile-name}  — Delete MulticastWhitelist Profile Sync Summary
GET    /config/profile/sync/summary/multicast-whitelist-profile/{profile-name}  — Get MulticastWhitelist Profile Sync Summary
DELETE /config/profile/sync/summary/mvr-profile/{profile-name}  — Delete MVR Profile Sync Summary
GET    /config/profile/sync/summary/mvr-profile/{profile-name}  — Get MVR Profile Sync Summary
DELETE /config/profile/sync/summary/nid-mgmt-profile/{profile-name}  — Delete Nid Mgmt Profile Sync Summary
GET    /config/profile/sync/summary/nid-mgmt-profile/{profile-name}  — Get Nid Mgmt Profile Sync Summary
DELETE /config/profile/sync/summary/ntp/{profile-name}  — Delete Ntp Profile Sync Summary
GET    /config/profile/sync/summary/ntp/{profile-name}  — Get Ntp Profile Sync Summary
DELETE /config/profile/sync/summary/oam-pm-profile/{profile-name}  — Delete OamPmProfile Sync Summary
GET    /config/profile/sync/summary/oam-pm-profile/{profile-name}  — Get Oam Pm Profile Sync Summary
DELETE /config/profile/sync/summary/ont-profile/{profile-name}  — Delete OntProfile Sync Summary
GET    /config/profile/sync/summary/ont-profile/{profile-name}  — Get OntProfiles Sync Summary
DELETE /config/profile/sync/summary/ont-timing-profile/{profile-name}  — Delete OntTimingProfile Sync Summary
GET    /config/profile/sync/summary/ont-timing-profile/{profile-name}  — Retrieve OntTimingProfile Sync Summary
DELETE /config/profile/sync/summary/oui-match-list/{profile-name}  — Delete OuiMatchListProfile Sync Summary
GET    /config/profile/sync/summary/oui-match-list/{profile-name}  — Get OuiMatchListProfile Sync Summary
DELETE /config/profile/sync/summary/pcp-map/{profile-name}  — Delete PcpMap Profile Sync Summary
GET    /config/profile/sync/summary/pcp-map/{profile-name}  — Get PcpMap sync Summary
DELETE /config/profile/sync/summary/policy-actions/{profile-name}  — Delete PolicyAction Profile Sync Summary
GET    /config/profile/sync/summary/policy-actions/{profile-name}  — Get PolicyAction sync Summary
DELETE /config/profile/sync/summary/policy-map/{profile-name}  — Delete PolicyMap Profile Sync Summary
GET    /config/profile/sync/summary/policy-map/{profile-name}  — Get PolicyMap sync Summary
DELETE /config/profile/sync/summary/pon-jitter-delay-profile/{profile-name}  — Delete PonJitterDelayProfile Sync Summary
GET    /config/profile/sync/summary/pon-jitter-delay-profile/{profile-name}  — Get PonJitterDelayProfile Sync Summary
DELETE /config/profile/sync/summary/ponupstreampolicy/{profile-name}  — Delete PON Upstream Policy Profile Sync Summary
GET    /config/profile/sync/summary/ponupstreampolicy/{profile-name}  — Get PON Upstream Policy Profile Sync Summary
DELETE /config/profile/sync/summary/ponuscos/{profile-name}  — Delete PonUSCos Profile Sync Summary
GET    /config/profile/sync/summary/ponuscos/{profile-name}  — Get PonUSCos Profile Sync Summary
DELETE /config/profile/sync/summary/pppoe-ia-profile/{profile-name}  — Delete PPPOE-IA Profile Sync Summary
GET    /config/profile/sync/summary/pppoe-ia-profile/{profile-name}  — Get PPPOE-IA Profile Sync Summary
DELETE /config/profile/sync/summary/pppoe-profile/{profile-name}  — Delete PPPOE Profile Sync Summary
GET    /config/profile/sync/summary/pppoe-profile/{profile-name}  — Get PPPOE Profile Sync Summary
DELETE /config/profile/sync/summary/priorityMap-profile/{profile-name}  — Delete Priority Map Profile Sync Summary
GET    /config/profile/sync/summary/priorityMap-profile/{profile-name}  — Get Priority Map Profile Sync Summary
DELETE /config/profile/sync/summary/pwe3-gos-profile/{profile-name}  — Delete pwe3-gos Profile Sync Summary
GET    /config/profile/sync/summary/pwe3-gos-profile/{profile-name}  — Get pwe3-gos Profile Sync Summary
DELETE /config/profile/sync/summary/pwe3-profile/{profile-name}  — Delete Pwe3 Profile Sync Summary
GET    /config/profile/sync/summary/pwe3-profile/{profile-name}  — Get Pwe3 Profile Sync Summary
DELETE /config/profile/sync/summary/radius-client-instance/{profile-name}  — Delete Radius Client Instance Sync Summary
GET    /config/profile/sync/summary/radius-client-instance/{profile-name}  — Get Radius Client Instance Sync Summary
DELETE /config/profile/sync/summary/radius-server-profile/{profile-name}  — Delete Radius Server Profile Sync Summary
GET    /config/profile/sync/summary/radius-server-profile/{profile-name}  — Get Radius Server Profile Sync Summary
DELETE /config/profile/sync/summary/rg-mgmt-profile/{profile-name}  — Delete RG Management Profile Sync Summary
GET    /config/profile/sync/summary/rg-mgmt-profile/{profile-name}  — Get RG Management Profile Sync Summary
DELETE /config/profile/sync/summary/rmongos-profile/{profile-name}  — Delete RmonGos Profile Sync Summary
GET    /config/profile/sync/summary/rmongos-profile/{profile-name}  — Get RmonGos Profile Sync Summary
DELETE /config/profile/sync/summary/sip-profile/{profile-name}  — Delete SipProfile Sync Summary
GET    /config/profile/sync/summary/sip-profile/{profile-name}  — Get SipProfile Sync Summary
DELETE /config/profile/sync/summary/subscriber-service-template/{profile-name}  — Delete SubscriberService Template Sync Summary
GET    /config/profile/sync/summary/subscriber-service-template/{profile-name}  — Get SubscriberService Templates Sync Summary
DELETE /config/profile/sync/summary/syslog-profile/{profile-name}  — Delete SyslogProfile Sync Summary
GET    /config/profile/sync/summary/syslog-profile/{profile-name}  — Get SyslogProfile Sync Summary
DELETE /config/profile/sync/summary/tdm-profile/{profile-name}  — Delete TDM Profile Sync Summary
GET    /config/profile/sync/summary/tdm-profile/{profile-name}  — Get TDM Profile Sync Summary
DELETE /config/profile/sync/summary/transport-service-profile/{profile-name}  — Delete TransportServiceProfile Sync Summary
GET    /config/profile/sync/summary/transport-service-profile/{profile-name}  — Get TransportServiceProfile Sync Summary
POST   /config/profile/sync/syslog-profile/{profile-name}  — Create Particular Sync SyslogProfile
PUT    /config/profile/sync/syslog-profile/{profile-name}  — Update Particular Sync SyslogProfile
POST   /config/profile/sync/tdm-profile/{profile-name}  — Create Particular Sync TDM Profile
PUT    /config/profile/sync/tdm-profile/{profile-name}  — Update Particular Sync TDM Profile
POST   /config/profile/sync/transport-service-profile/{profile-name}  — Create Particular Sync TransportServiceProfile
PUT    /config/profile/sync/transport-service-profile/{profile-name}  — Update Particular Sync TransportServiceProfile
DELETE /config/template/sync/summary/port-template/{template-name}  — Delete Port Template Sync Summary
GET    /config/template/sync/summary/port-template/{template-name}  — Get Port Template Sync Summary
GET    /ems/net-geo-ffp  — Get All Net Geo FFP
PUT    /ems/net-geo-ffp  — Update Net Geo FFP
DELETE /ems/net-geo-ffp/{peer-node-group-name}/{net-geo-ffp-name}  — Delete Net Geo FFP
GET    /ems/net-geo-ffp/{peer-node-group-name}/{net-geo-ffp-name}  — Get Net Geo FFP
POST   /ems/net-geo-ffp/{peer-node-group-name}/{net-geo-ffp-name}  — Create Net Geo FFP
GET    /ems/net-geo-ffp/{peer-node-group-name}/{net-geo-ffp-name}/check-log  — Get Net Geo FFP Consistency Check Log
POST   /ems/net-geo-ffp/{peer-node-group-name}/{net-geo-ffp-name}/consistency-check  — Net Geo FFP Consistency Check
POST   /ems/net-geo-ffp/{peer-node-group-name}/{net-geo-ffp-name}/switch  — Switch Net Geo FFP Working and Stand-by State
GET    /ems/peer-node-group  — Get All Peer Node Group
POST   /ems/peer-node-group  — Create Peer Node Group
PUT    /ems/peer-node-group  — Update Peer Node Group
DELETE /ems/peer-node-group/{name}  — Delete Peer Node Group
GET    /ems/peer-node-group/{name}  — Get Peer Node Group
GET    /ems/profile/access-list  — Get All Access List Profiles
POST   /ems/profile/access-list  — Create New Access List Profile
PUT    /ems/profile/access-list  — Update Access List Profile
DELETE /ems/profile/access-list/{profile-name}  — Delete Access List Profile by name
GET    /ems/profile/access-list/{profile-name}  — Get Access List Profile by name
PUT    /ems/profile/access-list/{profile-name}  — Update Access List Profile by profile-name
GET    /ems/profile/aggregate-shaper-profile  — Get all Aggregate Shapers
POST   /ems/profile/aggregate-shaper-profile  — Create New AggregateShaper Profile
PUT    /ems/profile/aggregate-shaper-profile  — Update AggregateShaper Profile
DELETE /ems/profile/aggregate-shaper-profile/{profile-name}  — Delete AggregateShaper Profile
GET    /ems/profile/aggregate-shaper-profile/{profile-name}  — Get AggregateShaper Profile
PUT    /ems/profile/aggregate-shaper-profile/{profile-name}  — Update AggregateShaper Profile by name
GET    /ems/profile/aggregated-service  — Get All AsmAggregated Services
POST   /ems/profile/aggregated-service  — Create AsmAggregated Service
PUT    /ems/profile/aggregated-service  — Update AsmAggregated Service
DELETE /ems/profile/aggregated-service/{profile-name}  — Delete AsmAggregated Service by name
GET    /ems/profile/aggregated-service/{profile-name}  — Get AsmAggregatedService by name
GET    /ems/profile/authentication-profile  — Get All Authentication Profiles
POST   /ems/profile/authentication-profile  — Create Authentication Profile
PUT    /ems/profile/authentication-profile  — Update Authentication Profile
DELETE /ems/profile/authentication-profile/{profile-name}  — Delete Authentication Profile by name
GET    /ems/profile/authentication-profile/{profile-name}  — Get Authentication Profile by name
GET    /ems/profile/bandwidth-profile  — Get All Bandwidth Profiles
POST   /ems/profile/bandwidth-profile  — Create Bandwidth-profile
PUT    /ems/profile/bandwidth-profile  — Update Bandwidth Profile
DELETE /ems/profile/bandwidth-profile/{profile-name}  — Delete bandwidth-profile by name
GET    /ems/profile/bandwidth-profile/{profile-name}  — Load bandwidth profile by name
GET    /ems/profile/call-home-device-credential-profile  — Get All CallHomeDC Profiles
POST   /ems/profile/call-home-device-credential-profile  — Create New CallHomeDCP
PUT    /ems/profile/call-home-device-credential-profile  — Update Callhome Credential Profile
DELETE /ems/profile/call-home-device-credential-profile/{profile-name}  — Delete callhomedc profile by name
GET    /ems/profile/call-home-device-credential-profile/{profile-name}  — Load callhomedc profile by name
GET    /ems/profile/class-map  — Get All ClassMap Profiles
POST   /ems/profile/class-map  — Create ClassMap Profile
PUT    /ems/profile/class-map  — Update ClassMap Profile
GET    /ems/profile/class-map/names  — Get ClassMap Profile Names
DELETE /ems/profile/class-map/{profile-name}  — Delete ClassMap Profile By Name
GET    /ems/profile/class-map/{profile-name}  — Get ClassMap Profile By Name
PUT    /ems/profile/class-map/{profile-name}  — Operate classmap profile by profile-name
GET    /ems/profile/control-policy  — Get Control Policy Profile
POST   /ems/profile/control-policy  — Create New Control Policy Profile
PUT    /ems/profile/control-policy  — Update Control Policy
DELETE /ems/profile/control-policy/{profile-name}  — Delete Control Policy by name
GET    /ems/profile/control-policy/{profile-name}  — Get Control Policy by name
PUT    /ems/profile/control-policy/{profile-name}  — Update Control Policy Profile by profile-name
GET    /ems/profile/delay-measurement-profile  — Get All Delay Measurement Profiles
POST   /ems/profile/delay-measurement-profile  — Create New Delay Measurement Profile
PUT    /ems/profile/delay-measurement-profile  — Update Particular Delay Measurement Profile
DELETE /ems/profile/delay-measurement-profile/{profile-name}  — Delete Particular Delay Measurement Profile
GET    /ems/profile/delay-measurement-profile/{profile-name}  — Get Particular Delay Measurement Profile
GET    /ems/profile/dhcp-profile  — Get All DHCP Profiles
POST   /ems/profile/dhcp-profile  — Create New DHCP Profile
PUT    /ems/profile/dhcp-profile  — Update DHCP Profile
DELETE /ems/profile/dhcp-profile/{profile-name}  — Delete DHCP Profile
GET    /ems/profile/dhcp-profile/{profile-name}  — Get DHCP Profile
GET    /ems/profile/dhcp-v4-relay-profile  — Get All DHCP V4 Relay Server Profiles
POST   /ems/profile/dhcp-v4-relay-profile  — Create DHCP V4 Relay Server Profile
PUT    /ems/profile/dhcp-v4-relay-profile  — Update DHCP V4 Relay Server Profile
DELETE /ems/profile/dhcp-v4-relay-profile/{dhcp-v4-relay-profile-name}  — Delete DHCP V4 Relay Server Profile
GET    /ems/profile/dhcp-v4-relay-profile/{dhcp-v4-relay-profile-name}  — Get DHCP V4 Relay Server Profile
PUT    /ems/profile/dhcp-v4-relay-profile/{dhcp-v4-relay-profile-name}  — Update DHCP V4 Relay Server Profile
GET    /ems/profile/dhcp-v4-server-pool  — Get All DHCP V4 Server Pool
POST   /ems/profile/dhcp-v4-server-pool  — Create New DHCP V4 Server Pool
PUT    /ems/profile/dhcp-v4-server-pool  — Update DHCP V4 Server Pool
DELETE /ems/profile/dhcp-v4-server-pool/{dhcp-v4-server-pool-name}  — Delete DHCP V4 Server Pool
GET    /ems/profile/dhcp-v4-server-pool/{dhcp-v4-server-pool-name}  — Get DHCP V4 Server Pool
PUT    /ems/profile/dhcp-v4-server-pool/{dhcp-v4-server-pool-name}  — Update DHCP V4 Server Pool
GET    /ems/profile/dhcp-v4-server-profile  — Get All DHCP V4 Server Profiles
POST   /ems/profile/dhcp-v4-server-profile  — Create DHCP V4 Server Profile
PUT    /ems/profile/dhcp-v4-server-profile  — Update DHCP V4 Server Profile
DELETE /ems/profile/dhcp-v4-server-profile/{dhcp-v4-server-profile-name}  — Delete DHCP V4 Server Profile by name
GET    /ems/profile/dhcp-v4-server-profile/{dhcp-v4-server-profile-name}  — Get DHCP V4 Server Profile
PUT    /ems/profile/dhcp-v4-server-profile/{dhcp-v4-server-profile-name}  — Update DHCP V4 Server Profile
GET    /ems/profile/dhcp-v6-relay-profile  — Get All DHCP V6 Relay Server Profiles
POST   /ems/profile/dhcp-v6-relay-profile  — Create DHCP V6 Relay Server Profile
PUT    /ems/profile/dhcp-v6-relay-profile  — Update DHCP V6 Relay Server Profile
DELETE /ems/profile/dhcp-v6-relay-profile/{dhcp-v6-relay-profile-name}  — Delete DHCP V6 Relay Server Profile
GET    /ems/profile/dhcp-v6-relay-profile/{dhcp-v6-relay-profile-name}  — Get DHCP V6 Relay Server Profile
PUT    /ems/profile/dhcp-v6-relay-profile/{dhcp-v6-relay-profile-name}  — Update DHCP V6 Relay Server Profile
GET    /ems/profile/dhcp-v6-server-pool  — Get All DHCP V6 Server Pool
POST   /ems/profile/dhcp-v6-server-pool  — Create New DHCP V6 Server Pool
PUT    /ems/profile/dhcp-v6-server-pool  — Update DHCP V6 Server Pool
DELETE /ems/profile/dhcp-v6-server-pool/{dhcp-v6-server-pool-name}  — Delete DHCP V6 Server Pool by name
GET    /ems/profile/dhcp-v6-server-pool/{dhcp-v6-server-pool-name}  — Get DHCP V6 Server Pool by name
PUT    /ems/profile/dhcp-v6-server-pool/{dhcp-v6-server-pool-name}  — Update DHCP V6 Server Pool by name
GET    /ems/profile/dhcp-v6-server-profile  — Get All DHCP V6 Server Profiles
POST   /ems/profile/dhcp-v6-server-profile  — Create New DHCP V6 Server Profile
PUT    /ems/profile/dhcp-v6-server-profile  — Update DHCP V6 Server Profile
DELETE /ems/profile/dhcp-v6-server-profile/{dhcp-v6-server-profile-name}  — Delete DHCP V6 Server profile by name
GET    /ems/profile/dhcp-v6-server-profile/{dhcp-v6-server-profile-name}  — Get DHCP V6 Server profile by name
PUT    /ems/profile/dhcp-v6-server-profile/{dhcp-v6-server-profile-name}  — Update DHCP V6 Server profile by name
GET    /ems/profile/dial-plan  — Get All DialPlan Profiles
POST   /ems/profile/dial-plan  — Create New DialPlan Profile
PUT    /ems/profile/dial-plan  — Update Particular DialPlan Profile
DELETE /ems/profile/dial-plan/{profile-name}  — Delete Particular DialPlan Profile
GET    /ems/profile/dial-plan/{profile-name}  — Get Particular DialPlan Profile
GET    /ems/profile/diameter-client-instance  — Get All Diameter Client Instances
POST   /ems/profile/diameter-client-instance  — Create New Diameter Client Instance
PUT    /ems/profile/diameter-client-instance  — Update Diameter Client Instance
DELETE /ems/profile/diameter-client-instance/{diameter-client-instance-name}  — Delete Diameter Client Instance by name
GET    /ems/profile/diameter-client-instance/{diameter-client-instance-name}  — Get Diameter Client Instance By Name
PUT    /ems/profile/diameter-client-instance/{diameter-client-instance-name}  — Update Diameter Client Instance by profile-name
GET    /ems/profile/diameter-peer-profile  — Get All Diameter Peer Profiles
POST   /ems/profile/diameter-peer-profile  — Create New Diameter Peer Profile
PUT    /ems/profile/diameter-peer-profile  — Update Diameter Peer Profile
DELETE /ems/profile/diameter-peer-profile/{diameter-peer-profile-name}  — Delete Diameter Peer Profile by name
GET    /ems/profile/diameter-peer-profile/{diameter-peer-profile-name}  — Get Diameter Peer Profile By Name
PUT    /ems/profile/diameter-peer-profile/{diameter-peer-profile-name}  — Update Diameter Peer Profile by profile-name
GET    /ems/profile/downstream-data-rate-profile  — Get All Downstream Data Rate Profiles
POST   /ems/profile/downstream-data-rate-profile  — Create Downstream Data Rate Profile
PUT    /ems/profile/downstream-data-rate-profile  — Update Downstream Data Rate Profile
DELETE /ems/profile/downstream-data-rate-profile/{profile-name}  — Delete Downstream Data Rate Profile by name
GET    /ems/profile/downstream-data-rate-profile/{profile-name}  — Load Downstream Data Rate Profile by name
GET    /ems/profile/dpu/cosq-profile  — Get All CosQprofile Profiles
POST   /ems/profile/dpu/cosq-profile  — Create new CosQ profile
PUT    /ems/profile/dpu/cosq-profile  — Update CosQProfile
DELETE /ems/profile/dpu/cosq-profile/{profile-name}  — Delete CosQProfile by name
GET    /ems/profile/dpu/cosq-profile/{profile-name}  — Load cosq profile by name
GET    /ems/profile/dta-profile  — Get All DTA Profiles
POST   /ems/profile/dta-profile  — Create  DTA Profile
PUT    /ems/profile/dta-profile  — Update  DTA Profile
DELETE /ems/profile/dta-profile/{profile-name}  — Delete  DTA Profile by name
GET    /ems/profile/dta-profile/{profile-name}  — Load  DTA Profile by name
GET    /ems/profile/emix-profile  — Get All Emix Profiles
POST   /ems/profile/emix-profile  — create emix-profile
PUT    /ems/profile/emix-profile  — Update emix-profile
DELETE /ems/profile/emix-profile/{name}  — Delete emix-profile by name
GET    /ems/profile/emix-profile/{name}  — Load emix-profile by name
PUT    /ems/profile/emix-profile/{profile-name}  — Operate profile by profile-name
GET    /ems/profile/erps  — Get All ERPS Profiles
GET    /ems/profile/erps/description/{description}  — Get All ERPS Profiles
DELETE /ems/profile/erps/{profile-name}  — Delete Particular ERPS Profile
GET    /ems/profile/erps/{profile-name}  — Get Particular ERPS Profile
GET    /ems/profile/erpsprofile  — Get All ERPSProfiles
POST   /ems/profile/erpsprofile  — Create New ERPSProfile
PUT    /ems/profile/erpsprofile  — Update ERPSProfile
DELETE /ems/profile/erpsprofile/{profile-name}  — Delete Particular ERPSProfile
GET    /ems/profile/erpsprofile/{profile-name}  — Get Particular ERPSProfile
GET    /ems/profile/fast-rate-adaptation-profile  — Get all Fast Rate Adaptation Profiles
POST   /ems/profile/fast-rate-adaptation-profile  — Create Fast Rate Adaptation Profile
PUT    /ems/profile/fast-rate-adaptation-profile  — Update Fast Rate Adaptation Profile
DELETE /ems/profile/fast-rate-adaptation-profile/{profile-name}  — Delete Fast Rate Adaptation Profile by name
GET    /ems/profile/fast-rate-adaptation-profile/{profile-name}  — Load Fast Rate Adaptation Profile by name
GET    /ems/profile/g8032  — Get All G8032 Profiles
GET    /ems/profile/g8032/description/{description}  — Get All G8032 Profiles
DELETE /ems/profile/g8032/{profile-name}  — Delete Particular G8032 Profile
GET    /ems/profile/g8032/{profile-name}  — Get Particular G8032 Profile
GET    /ems/profile/g8032profile  — Get All G8032Profiles
POST   /ems/profile/g8032profile  — Create New G8032Profile
PUT    /ems/profile/g8032profile  — Update G8032Profile
DELETE /ems/profile/g8032profile/{profile-name}  — Delete Particular G8032Profile
GET    /ems/profile/g8032profile/{profile-name}  — Get Particular G8032Profile
GET    /ems/profile/h248-profile  — Get All H248Profiles
POST   /ems/profile/h248-profile  — Create New H248Profile
PUT    /ems/profile/h248-profile  — Update H248Profile
DELETE /ems/profile/h248-profile/{profile-name}  — Delete Particular H248Profile
GET    /ems/profile/h248-profile/{profile-name}  — Get Particular H248Profile
GET    /ems/profile/id-profile  — Get All ID Profiles
POST   /ems/profile/id-profile  — Create New ID Profile
PUT    /ems/profile/id-profile  — Update ID Profile
DELETE /ems/profile/id-profile/{profile-name}  — Delete ID Profile
GET    /ems/profile/id-profile/{profile-name}  — Get ID Profile by name
GET    /ems/profile/igmp-profile  — Get All IGMP Profiles
POST   /ems/profile/igmp-profile  — Create New IGMP Profile
PUT    /ems/profile/igmp-profile  — Update IGMP Profile
DELETE /ems/profile/igmp-profile/{profile-name}  — Delete IGMP Profile by name
GET    /ems/profile/igmp-profile/{profile-name}  — Get IGMP Profile By Name
GET    /ems/profile/ipv4-prefix  — Get all Ipv4 Prefixs
POST   /ems/profile/ipv4-prefix  — Create Ipv4 Prefix
PUT    /ems/profile/ipv4-prefix  — Update Ipv4 Prefix
DELETE /ems/profile/ipv4-prefix/{profile-name}  — Delete Ipv4 Prefix by name
GET    /ems/profile/ipv4-prefix/{profile-name}  — Get Ipv4 Prefix Profile By Name
PUT    /ems/profile/ipv4-prefix/{profile-name}  — Operate Ipv4 Prefix by profile-name
GET    /ems/profile/ipv6-prefix  — Get All IPv6 Prefix Profiles
POST   /ems/profile/ipv6-prefix  — create ipv6-prefix-profile
PUT    /ems/profile/ipv6-prefix  — Update ipv6-prefix-profile
DELETE /ems/profile/ipv6-prefix/{name}  — Delete ipv6-prefix-profile by name
GET    /ems/profile/ipv6-prefix/{name}  — Load ipv6-prefix-profile by name
PUT    /ems/profile/ipv6-prefix/{profile-name}/{seq-num}  — Operate profile by profile-name, seq-num
GET    /ems/profile/l2-dhcpproxy-profile  — Get All L2 DHCP Proxy Profiles
POST   /ems/profile/l2-dhcpproxy-profile  — Create L2 DHCP Proxy Profile
PUT    /ems/profile/l2-dhcpproxy-profile  — Update L2 DHCP Proxy Profile
DELETE /ems/profile/l2-dhcpproxy-profile/{l2-dhcpproxy-profile-name}  — Delete L2 DHCP Proxy Profile by name
GET    /ems/profile/l2-dhcpproxy-profile/{l2-dhcpproxy-profile-name}  — Get L2 DHCP Proxy Profile by name
GET    /ems/profile/l2cp-profile  — Get All L2CP Profiles
POST   /ems/profile/l2cp-profile  — Create New L2CP Profile
PUT    /ems/profile/l2cp-profile  — Update L2CP Profile
DELETE /ems/profile/l2cp-profile/{profile-name}  — Delete L2CP Profile by name
GET    /ems/profile/l2cp-profile/{profile-name}  — Get L2CP Profile by name
GET    /ems/profile/l3-dhcp-profile  — Get All L3 DHCP Profiles
POST   /ems/profile/l3-dhcp-profile  — Create L3 DHCP Profile
PUT    /ems/profile/l3-dhcp-profile  — Update L3 DHCP Profile
DELETE /ems/profile/l3-dhcp-profile/{profile-name}  — Delete L3 DHCP Profile by name
GET    /ems/profile/l3-dhcp-profile/{profile-name}  — Get L3 DHCP Profile by name
GET    /ems/profile/l3-dhcp-v6-profile  — Get All L3 DHCP V6 Profiles
POST   /ems/profile/l3-dhcp-v6-profile  — Create L3 DHCP V6 Profile
PUT    /ems/profile/l3-dhcp-v6-profile  — Update L3 DHCP V6 Profile
DELETE /ems/profile/l3-dhcp-v6-profile/{profile-name}  — Delete L3 DHCP V6 Profile by name
GET    /ems/profile/l3-dhcp-v6-profile/{profile-name}  — Get L3 DHCP Profile by name
GET    /ems/profile/line-config-vector  — Get all Line Config Vector
POST   /ems/profile/line-config-vector  — Create Line Config Vector
PUT    /ems/profile/line-config-vector  — Update Line Config Vector
DELETE /ems/profile/line-config-vector/{profile-name}  — Delete Line Config Vector by name
GET    /ems/profile/line-config-vector/{profile-name}  — Load Line Config Vector by name
GET    /ems/profile/line-spectrum-profile  — Get all  Line Spectrum Profiles
POST   /ems/profile/line-spectrum-profile  — Create  Line Spectrum Profile
PUT    /ems/profile/line-spectrum-profile  — Update  Line Spectrum Profile
DELETE /ems/profile/line-spectrum-profile/{profile-name}  — Delete  Line Spectrum Profile by name
GET    /ems/profile/line-spectrum-profile/{profile-name}  — Load  Line Spectrum Profile by name
GET    /ems/profile/loss-measurement-profile  — Get All Loss Measurement Profiles
POST   /ems/profile/loss-measurement-profile  — Create New Loss Measurement Profile
PUT    /ems/profile/loss-measurement-profile  — Update Particular Loss Measurement Profile
DELETE /ems/profile/loss-measurement-profile/{profile-name}  — Delete Particular Loss Measurement Profile
GET    /ems/profile/loss-measurement-profile/{profile-name}  — Get Particular Loss Measurement Profile
GET    /ems/profile/meg  — Get all MEG Profiles
POST   /ems/profile/meg  — Create MEG Profile
PUT    /ems/profile/meg  — Update MEG Profile
DELETE /ems/profile/meg/{profile-name}  — Delete MEG Profile by name
GET    /ems/profile/meg/{profile-name}  — Load MEG Profile by name
GET    /ems/profile/mgcp-profile  — Get All MGCP profiles
POST   /ems/profile/mgcp-profile  — Create New MGCP profile
PUT    /ems/profile/mgcp-profile  — Update Particular MGCP profile
DELETE /ems/profile/mgcp-profile/{profile-name}  — Delete Particular MGCP profile
GET    /ems/profile/mgcp-profile/{profile-name}  — Get Particular MGCP profile
GET    /ems/profile/mgt-interface-profile  — Get all  Management Interface Profiles
POST   /ems/profile/mgt-interface-profile  — Create  Management Interface Profile
PUT    /ems/profile/mgt-interface-profile  — Update  Management Interface Profile
DELETE /ems/profile/mgt-interface-profile/{profile-name}  — Delete  Management Interface Profile by name
GET    /ems/profile/mgt-interface-profile/{profile-name}  — Load  Management Interface Profile by name
GET    /ems/profile/multicast-profile  — Get all Multicast Profiles
POST   /ems/profile/multicast-profile  — Create Multicast Profile
PUT    /ems/profile/multicast-profile  — Update Multicast Profile
DELETE /ems/profile/multicast-profile/{profile-name}  — Delete Multicast Profile by name
GET    /ems/profile/multicast-profile/{profile-name}  — Load Multicast Profile by name
GET    /ems/profile/multicast-whitelist-profile  — Get all Multicast Whitelist Profiles
POST   /ems/profile/multicast-whitelist-profile  — Create Multicast Whitelist Profile
PUT    /ems/profile/multicast-whitelist-profile  — Update Multicast Whitelist Profile
DELETE /ems/profile/multicast-whitelist-profile/{profile-name}  — Delete Multicast Whitelist Profile by name
GET    /ems/profile/multicast-whitelist-profile/{profile-name}  — Load Multicast Whitelist Profile by name
GET    /ems/profile/mvr-profile  — Get all MVR Profiles
POST   /ems/profile/mvr-profile  — Create MVR Profile
PUT    /ems/profile/mvr-profile  — Update MVR Profile
DELETE /ems/profile/mvr-profile/{profile-name}  — Delete mvr profile by name
GET    /ems/profile/mvr-profile/{profile-name}  — Load MVR Profile by name
GET    /ems/profile/nid-mgmt-profile  — Get all Nid Mgmt Profile
POST   /ems/profile/nid-mgmt-profile  — Create Nid Mgmt Profile
PUT    /ems/profile/nid-mgmt-profile  — Update Nid Mgmt Profile
DELETE /ems/profile/nid-mgmt-profile/{nid-mgmt-profile-name}  — Delete Nid Mgmt Profile by name
GET    /ems/profile/nid-mgmt-profile/{nid-mgmt-profile-name}  — Load nid mgmt profile by name
PUT    /ems/profile/nid-mgmt-profile/{nid-mgmt-profile-name}  — Operate Nid Mgmt Profile by profile-name
GET    /ems/profile/noise-margin-profile  — Get all Noise Margin Profiles
POST   /ems/profile/noise-margin-profile  — Create Noise Margin Profile
PUT    /ems/profile/noise-margin-profile  — Update Noise Margin Profile
DELETE /ems/profile/noise-margin-profile/{profile-name}  — Delete Noise Margin Profile by name
GET    /ems/profile/noise-margin-profile/{profile-name}  — Load Noise Margin Profile by name
GET    /ems/profile/ntp  — Get all NTP Profiles
POST   /ems/profile/ntp  — Create NTP Profile
PUT    /ems/profile/ntp  — Update NTP Profile
DELETE /ems/profile/ntp/{profile-name}  — Delete NTP Profile by name
GET    /ems/profile/ntp/{profile-name}  — Load NTP Profile by name
GET    /ems/profile/oam-pm-profile  — Get All Oam Pm Profiles
POST   /ems/profile/oam-pm-profile  — Create New Oam Pm Profile
PUT    /ems/profile/oam-pm-profile  — Update Particular Oam Pm Profile
DELETE /ems/profile/oam-pm-profile/{profile-name}  — Delete Particular Oam Pm Profile
GET    /ems/profile/oam-pm-profile/{profile-name}  — Get Particular Oam Pm Profile
GET    /ems/profile/ont-profile  — Get all Ont Profiles
POST   /ems/profile/ont-profile  — Create Ont Profiles
PUT    /ems/profile/ont-profile  — Upadate Ont Profiles
GET    /ems/profile/ont-profile/device/{device-name}  — Get all merged Ont Profiles
DELETE /ems/profile/ont-profile/{ont-profile-name}  — Delete OntProfile By Name
GET    /ems/profile/ont-profile/{ont-profile-name}  — Load Ont Profiles by name
PUT    /ems/profile/ont-profile/{ont-profile-name}  — Operate Ont Profiles by profile-name
GET    /ems/profile/ont-timing-profile  — Get All OntTimingProfiles
POST   /ems/profile/ont-timing-profile  — Create New OntTimingProfile
PUT    /ems/profile/ont-timing-profile  — Update OntTimingProfile
DELETE /ems/profile/ont-timing-profile/{profile-name}  — Delete Particular OntTimingProfile
GET    /ems/profile/ont-timing-profile/{profile-name}  — Get Particular OntTimingProfile
GET    /ems/profile/oui-match-list  — Get All OuiMatchList Profiles
POST   /ems/profile/oui-match-list  — Create new Oui_Match_List_Profile
PUT    /ems/profile/oui-match-list  — Update OuiMatchListProfile
DELETE /ems/profile/oui-match-list/{profile-name}  — Delete OuiMatchListProfile by name
GET    /ems/profile/oui-match-list/{profile-name}  — Load ouimatchlist profile by name
GET    /ems/profile/pcp-map  — Get PcpMap Profile
POST   /ems/profile/pcp-map  — Create New PcpMap Profile
PUT    /ems/profile/pcp-map  — Update PcpMap
DELETE /ems/profile/pcp-map/{profile-name}  — Delete PcpMap by name
GET    /ems/profile/pcp-map/{profile-name}  — Get PcpMap by name
PUT    /ems/profile/pcp-map/{profile-name}  — Update PcpMap Profile by profile-name
GET    /ems/profile/policy-actions  — Get all Policy Actions
POST   /ems/profile/policy-actions  — Create New PolicyActions Profile
PUT    /ems/profile/policy-actions  — Update PolicyActions Profile
DELETE /ems/profile/policy-actions/{profile-name}  — Delete PolicyActions Profile
GET    /ems/profile/policy-actions/{profile-name}  — Get PolicyActions Profile
PUT    /ems/profile/policy-actions/{profile-name}  — Update PolicyActions Profile by name
GET    /ems/profile/policy-map  — Get all Policy Maps
POST   /ems/profile/policy-map  — Create New PolicyMap Profile
PUT    /ems/profile/policy-map  — Update PolicyMap Profile
DELETE /ems/profile/policy-map/{profile-name}  — Delete PolicyMap Profile
GET    /ems/profile/policy-map/{profile-name}  — Get PolicyMap Profile
PUT    /ems/profile/policy-map/{profile-name}  — Update PolicyMap Profile by name
GET    /ems/profile/pon-jitter-delay-profile  — Get All Pon Jitter Delay profiles
POST   /ems/profile/pon-jitter-delay-profile  — Create new Pon Jitter Delay profile
PUT    /ems/profile/pon-jitter-delay-profile  — Update Pon Jitter Delay profile
DELETE /ems/profile/pon-jitter-delay-profile/{profile-name}  — Delete Pon Jitter Delay profile by name
GET    /ems/profile/pon-jitter-delay-profile/{profile-name}  — Load Pon Jitter Delay profile by name
GET    /ems/profile/poncosprofile  — Get All PonUSCosProfiles
POST   /ems/profile/poncosprofile  — Create New PonUSCosProfile
PUT    /ems/profile/poncosprofile  — Update PonUSCosProfile
DELETE /ems/profile/poncosprofile/{profile-name}  — Delete Particular PonUSCosProfile
GET    /ems/profile/poncosprofile/{profile-name}  — Get Particular PonUSCosProfile
GET    /ems/profile/ponupstream  — Get All PonUpstreamPolicy Profiles
POST   /ems/profile/ponupstream  — Create New PonUpstreamPolicy Profile
PUT    /ems/profile/ponupstream  — Update PonUpstreamPolicy Profile
DELETE /ems/profile/ponupstream/{profile-name}  — Delete PonUpstreamPolicy Profile
GET    /ems/profile/ponupstream/{profile-name}  — Get PonUpstreamPolicy Profile
GET    /ems/profile/ponupstreampolicy  — Get All PonUpstreamPolicy Profiles
POST   /ems/profile/ponupstreampolicy  — Create New PonUpstreamPolicyProfile
PUT    /ems/profile/ponupstreampolicy  — Update PonUpstreamPolicyProfile
DELETE /ems/profile/ponupstreampolicy/{profile-name}  — Delete Particular PonUpstreamPolicyProfile
GET    /ems/profile/ponupstreampolicy/{profile-name}  — Get Particular PonUpstreamPolicyProfile
GET    /ems/profile/ponuscos  — Get All PonUSCos Profiles
POST   /ems/profile/ponuscos  — Create New PonUSCos Profile
PUT    /ems/profile/ponuscos  — Update PonUSCos Profile
DELETE /ems/profile/ponuscos/{profile-name}  — Delete Particular PonUSCos Profile
GET    /ems/profile/ponuscos/{profile-name}  — Get Particular PonUSCos Profile
GET    /ems/profile/pppoe-ia-profile  — Get All PPPoe IA Profiles
POST   /ems/profile/pppoe-ia-profile  — Create PPPoe IA Profile
PUT    /ems/profile/pppoe-ia-profile  — Update PPPoe IA Profile
DELETE /ems/profile/pppoe-ia-profile/{profile-name}  — Delete PPPoe IA Profile by name
GET    /ems/profile/pppoe-ia-profile/{profile-name}  — Get PPPoe IA Profile by name
GET    /ems/profile/pppoe-profile  — Get All PPPoe Profiles
POST   /ems/profile/pppoe-profile  — Create PPPoe Profile
PUT    /ems/profile/pppoe-profile  — Update PPPoe Profile
DELETE /ems/profile/pppoe-profile/{profile-name}  — Delete PPPoe Profile by name
GET    /ems/profile/pppoe-profile/{profile-name}  — Get PPPoe Profile by name
GET    /ems/profile/priority-map-profile  — Get All Priority Map Profiles
POST   /ems/profile/priority-map-profile  — Create Priority Map Profile
PUT    /ems/profile/priority-map-profile  — Update Priority Map Profile
DELETE /ems/profile/priority-map-profile/{profile-name}  — Delete Priority Map Profile by name
GET    /ems/profile/priority-map-profile/{profile-name}  — Load prioritymap profile by name
GET    /ems/profile/pwe3-gos-profile  — Get All Pwe3Gos Profiles
POST   /ems/profile/pwe3-gos-profile  — Create New Pwe3Gos Profile
PUT    /ems/profile/pwe3-gos-profile  — Update Particular Pwe3Gos Profile
DELETE /ems/profile/pwe3-gos-profile/{profile-name}  — Delete Particular Pwe3Gos Profile
GET    /ems/profile/pwe3-gos-profile/{profile-name}  — Get Particular Pwe3Gos Profile
GET    /ems/profile/pwe3-profile  — Get All pwe3 Profiles
POST   /ems/profile/pwe3-profile  — Create New pwe3 Profile
PUT    /ems/profile/pwe3-profile  — Update Particular pwe3 Profile
DELETE /ems/profile/pwe3-profile/{profile-name}  — Delete Particular pwe3 Profile
GET    /ems/profile/pwe3-profile/{profile-name}  — Get Particular pwe3 Profile
GET    /ems/profile/radius-client-instance  — Get All Radius Client Instances
POST   /ems/profile/radius-client-instance  — Create New Radius Client Instance
PUT    /ems/profile/radius-client-instance  — Update Radius Client Instance
DELETE /ems/profile/radius-client-instance/{radius-client-instance-name}  — Delete Radius Client Instance by name
GET    /ems/profile/radius-client-instance/{radius-client-instance-name}  — Get Radius Client Instance
PUT    /ems/profile/radius-client-instance/{radius-client-instance-name}  — Update Radius Client Instance by profile-name
GET    /ems/profile/radius-server-profile  — Get All Radius Server Profiles
POST   /ems/profile/radius-server-profile  — Create New Radius Server Profile
PUT    /ems/profile/radius-server-profile  — Update Radius Server Profile
DELETE /ems/profile/radius-server-profile/{radius-server-profile-name}  — Delete Radius Server Profile
GET    /ems/profile/radius-server-profile/{radius-server-profile-name}  — Get Radius Server Profile
PUT    /ems/profile/radius-server-profile/{radius-server-profile-name}  — Update Radius Server Profile
GET    /ems/profile/reinitialization-policy-profile  — Get all ReInitialization Policy Profile
POST   /ems/profile/reinitialization-policy-profile  — Create ReInitialization Policy Profile
PUT    /ems/profile/reinitialization-policy-profile  — Update ReInitialization Policy Profile
DELETE /ems/profile/reinitialization-policy-profile/{profile-name}  — Delete reinitialization policy profile by name
GET    /ems/profile/reinitialization-policy-profile/{profile-name}  — Load ReInitialization Policy Profile by name
GET    /ems/profile/reserve-vlan-setting-profile  — Get All Reserve Vlan Range Profiles
POST   /ems/profile/reserve-vlan-setting-profile  — Create Reserve Vlan Range Profile
PUT    /ems/profile/reserve-vlan-setting-profile  — Update Reserve Vlan Range Profile
DELETE /ems/profile/reserve-vlan-setting-profile/{profile-name}  — Delete Reserve Vlan Range Profile by name
GET    /ems/profile/reserve-vlan-setting-profile/{profile-name}  — Load Reserve Vlan Range Profile by name
GET    /ems/profile/retransmission-profile  — Get All Retransmission Profiles
POST   /ems/profile/retransmission-profile  — Create  Retransmission Profile
PUT    /ems/profile/retransmission-profile  — Update  Retransmission Profile
DELETE /ems/profile/retransmission-profile/{profile-name}  — Delete retransmission profile by name
GET    /ems/profile/retransmission-profile/{profile-name}  — Load  Retransmission Profile by name
GET    /ems/profile/rfi-profile  — Get All RFI Profiles
POST   /ems/profile/rfi-profile  — Create RFI Profile
PUT    /ems/profile/rfi-profile  — Update RFI Profile
DELETE /ems/profile/rfi-profile/{profile-name}  — Delete rfi prrofile by name
GET    /ems/profile/rfi-profile/{profile-name}  — Load RFI Profile by name
GET    /ems/profile/rg-mgmt-profile  — Get All  RGManagement profiles
POST   /ems/profile/rg-mgmt-profile  — Create New RGManagement profile
PUT    /ems/profile/rg-mgmt-profile  — Update Particular RGManagement profile
DELETE /ems/profile/rg-mgmt-profile/{profile-name}  — Delete Particular RGManagement profile
GET    /ems/profile/rg-mgmt-profile/{profile-name}  — Get Particular  RGManagement profile
GET    /ems/profile/rmon-session  — Get All Rmon Session Profiles
POST   /ems/profile/rmon-session  — Create Rmon Session Profile
PUT    /ems/profile/rmon-session  — Update Rmon Session Profile
DELETE /ems/profile/rmon-session/{name}  — Delete Rmon Session Profile
GET    /ems/profile/rmon-session/{name}  — Get Rmon Session Profile
GET    /ems/profile/rmongos-profile  — Get All RmonGos Profiles
POST   /ems/profile/rmongos-profile  — Create RmonGos Profile
PUT    /ems/profile/rmongos-profile  — Update RmonGos Profile
DELETE /ems/profile/rmongos-profile/{profile-name}  — Delete RmonGos Profile by name
GET    /ems/profile/rmongos-profile/{profile-name}  — Load RmonGos Profile by name
GET    /ems/profile/sat-test-profile  — Get All Sat Test Profile
POST   /ems/profile/sat-test-profile  — create sat-test-profile
PUT    /ems/profile/sat-test-profile  — Update sat-test-profile
DELETE /ems/profile/sat-test-profile/{name}  — Delete sat-test-profile by name
GET    /ems/profile/sat-test-profile/{name}  — Load sat-test-profile by name
PUT    /ems/profile/sat-test-profile/{profile-name}  — Operate profile by profile-name
GET    /ems/profile/service-bandwidth-profile  — Get All Service Bandwidth Profiles
POST   /ems/profile/service-bandwidth-profile  — Create Service Bandwidth Profile
PUT    /ems/profile/service-bandwidth-profile  — Update Service Bandwidth Profile
DELETE /ems/profile/service-bandwidth-profile/{profile-name}  — Delete Service Bandwidth Profile by name
GET    /ems/profile/service-bandwidth-profile/{profile-name}  — Load Service Bandwidth Profile by name
GET    /ems/profile/sip-profile  — Get All Sip profiles
POST   /ems/profile/sip-profile  — Create new Sip profile
PUT    /ems/profile/sip-profile  — Update Sip profile
DELETE /ems/profile/sip-profile/{profile-name}  — Delete Sip profile by name
GET    /ems/profile/sip-profile/{profile-name}  — Load Sip profile by name
GET    /ems/profile/subscriber-service-template  — Get All SubscriberService Templates
POST   /ems/profile/subscriber-service-template  — Create SubscriberService Template
PUT    /ems/profile/subscriber-service-template  — Update SubscriberService Template
DELETE /ems/profile/subscriber-service-template/{profile-name}  — Delete SubscriberService Template by name
GET    /ems/profile/subscriber-service-template/{profile-name}  — Get SubscriberService Template by name
GET    /ems/profile/syslog-profile  — Get All System Log Profiles
POST   /ems/profile/syslog-profile  — Create SyslogHostInfo-profile
PUT    /ems/profile/syslog-profile  — Update SyslogHostInfo-profile
GET    /ems/profile/syslog-profile/deviceModel/{deviceModel}  — Get All SysLog Profiles
DELETE /ems/profile/syslog-profile/{profile-name}/deviceModel/{device-model}  — Delete systemlog profile by name
GET    /ems/profile/syslog-profile/{profile-name}/deviceModel/{device-model}  — Get System Log Profile By Name
GET    /ems/profile/tdd-profile  — Get all TDD Profiles
POST   /ems/profile/tdd-profile  — Create TDD Profile
PUT    /ems/profile/tdd-profile  — Update TDD Profile
DELETE /ems/profile/tdd-profile/{profile-name}  — Delete TDD Profile by name
GET    /ems/profile/tdd-profile/{profile-name}  — Load TDD Profile by name
GET    /ems/profile/tdm-profile  — Get All TDM Profiles
POST   /ems/profile/tdm-profile  — Create New TDM Profile
PUT    /ems/profile/tdm-profile  — Update Particular TDM Profile
DELETE /ems/profile/tdm-profile/{profile-name}  — Delete Particular TDM Profile
GET    /ems/profile/tdm-profile/{profile-name}  — Get Particular TDM Profile
GET    /ems/profile/transport-service-profile  — Get All Transport Service Profiles
POST   /ems/profile/transport-service-profile  — Create Transport Service Profile
PUT    /ems/profile/transport-service-profile  — Update Transport Service Profile
DELETE /ems/profile/transport-service-profile/{profile-name}  — Delete Transport Service Profile by name
GET    /ems/profile/transport-service-profile/{profile-name}  — Load Transport Service Profile by name
GET    /ems/profile/upstream-data-rate-profile  — Get All Upstream Data Rate Profiles
POST   /ems/profile/upstream-data-rate-profile  — Create New Upstream Data Rate Profile
PUT    /ems/profile/upstream-data-rate-profile  — Update Upstream Data Rate Profile
DELETE /ems/profile/upstream-data-rate-profile/{profile-name}  — Delete upstream data rate profile by name
GET    /ems/profile/upstream-data-rate-profile/{profile-name}  — Load Upstream Data Rate Profile by name
GET    /ems/profile/upstream-power-back-off-profile  — Get all Upstream Power BackOff Profile
POST   /ems/profile/upstream-power-back-off-profile  — Create Upstream Power BackOff Profile
PUT    /ems/profile/upstream-power-back-off-profile  — Update Upstream Power BackOff Profile
DELETE /ems/profile/upstream-power-back-off-profile/{profile-name}  — Delete Upstream Power BackOff Profile by name
GET    /ems/profile/upstream-power-back-off-profile/{profile-name}  — Load Upstream Power BackOff Profile by name
GET    /ems/profile/vectoring-profile  — Get all Vectoring Profile
POST   /ems/profile/vectoring-profile  — Create Vectoring Profile
PUT    /ems/profile/vectoring-profile  — Update Vectoring Profile
DELETE /ems/profile/vectoring-profile/{profile-name}  — Delete Vectoring Profile by name
GET    /ems/profile/vectoring-profile/{profile-name}  — Load Vectoring Profile by name
GET    /sync/profile/dhcp-profile/device/{device-name}  — Get all merged DhcpProfile
GET    /sync/profile/down-stream-data-rate-profile/device/{device-name}  — Get all Downstream Data Rate Profile
GET    /sync/profile/fast-rate-adaptation-profile/device/{device-name}  — Get all Fast Rate Adaptation Profile
GET    /sync/profile/fast-retrain-policy-profile/device/{device-name}  — Get all Fast Retrain Policy Profile
GET    /sync/profile/igmp-profile/device/{device-name}  — Get all merged IgmpProfile
GET    /sync/profile/l2-dhcpproxy-profile/device/{device-name}  — Get all merged L2DhcpProxyProfile
GET    /sync/profile/multicast-profile/device/{device-name}  — Get all Multicast Profile
GET    /sync/profile/mvr-profile/device/{device-name}  — Get all Mvr Profile
GET    /sync/profile/noise-margin-profile/device/{device-name}  — Get all NoiseMargin Profile
GET    /sync/profile/ont-timing-profile/device/{device-name}  — Get all merged OntTimingProfile
GET    /sync/profile/pcp-map/device/{device-name}  — Get all PcpMap Profile
GET    /sync/profile/pon-cos-profile/device/{device-name}  — Get all merged PonCosProfiles
GET    /sync/profile/pon-jitter-delay-profile/device/{device-name}  — Get all merged Pon Jitter Delay Profile
GET    /sync/profile/pppoe-ia-profile/device/{device-name}  — Get all merged PppoeIaProfile
GET    /sync/profile/radio-frequency-interference-profile/device/{device-name}  — Get all merged Radio Frequency Interference Profile
GET    /sync/profile/retransmission-profile/device/{device-name}  — Get all merged Retransmission Profile
GET    /sync/profile/sip-profile/device/{device-name}  — Get all merged SipProfile
GET    /sync/profile/up-stream-data-rate-profile/device/{device-name}  — Get all merged Upstream Data Rate Profile
GET    /sync/profile/upstream-power-backoff-profile/device/{device-name}  — Get all merged  Upstream Power BackOff Profile
```

## EMS Region (7)
```
GET    /ems/region  — Get All Regions
POST   /ems/region  — Create Region
POST   /ems/region/query  — Get Region By Name or ID
DELETE /ems/region/{name}  — Delete Region By Name
GET    /ems/region/{name}  — Get Region By Name
PUT    /ems/region/{name}  — Update Region By Name
GET    /ems/region/{name}/child  — Get Children Regions By Name
```

## EMS Service (42)
```
GET    /ems/eth-service  — Get all MES service
POST   /ems/eth-service  — Create a new EMS service
PUT    /ems/eth-service  — Update an EMS service
DELETE /ems/eth-service/device/{device-name}/{port-name}  — Delete eth-service by device-name and port-name
GET    /ems/eth-service/device/{device-name}/{port-name}  — Get eth service by deviceName and portName
GET    /ems/eth-service/{service-name}  — Get an EMS service by name
PUT    /ems/eth-service/{service-name}  — Activate a service on ethernet
DELETE /ems/eth-service/{service-name}/device/{device-name}/interface/{port-name}  — Delete an EMS service by name
DELETE /ems/eth-service/{service-name}/{device-name}  — Delete an EMS service by name
DELETE /ems/eth-service/{submit-id}  — Delete an EMS service by submit-id
DELETE /ems/evc  — Delete EVC Service
GET    /ems/evc  — Get All Evc Services
POST   /ems/evc  — Create New Evc Service
PUT    /ems/evc  — Update New Evc Service
DELETE /ems/evc/service  — Delete EVC service on Business ONT
GET    /ems/evc/service  — Get EVC service on Business ONT
POST   /ems/evc/service  — Create EVC service on Business ONT
PUT    /ems/evc/service  — Update EVC service on Business ONT
GET    /ems/ont-service-template/{service-template-name}  — Get Service Associated with Particular Service Template
GET    /ems/ont/eth/port-config  — Get all
POST   /ems/ont/eth/port-config  — Create New Ethernet Port
DELETE /ems/ont/eth/port-config/device/{device-name}/ont/{ont-id}/port/{ont-port-id}  — Delete ont by ont-port-id
DELETE /ems/ont/eth/port-config/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}  — Delete port by port-id
GET    /ems/port-config  — Get All Ethernet Ports
POST   /ems/port-config  — Create New Ethernet Port
DELETE /ems/service  — Delete Service
GET    /ems/service  — Get Service
POST   /ems/service  — Create New Service
PUT    /ems/service  — Update Service
DELETE /ems/service/device/{device-name}/ont/{ont-id}/port/{ont-port-id}  — Delete Service Associated with Ont Id and Ont Port Id
POST   /ems/service/device/{device-name}/ont/{ont-id}/port/{ont-port-id}  — Deactivate Service Associated with Ont Id and Ont Port Id
DELETE /ems/service/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/globalvlan/{global-vlan-id}  — Delete Service Associated with Ont Id, Ont Port Id and Global Vlan Id
DELETE /ems/service/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/name/{name}  — Delete Service Associated with Ont Id, Ont Port Id and name field
POST   /ems/service/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/vlan/{vlan-id}  — Deactiavte Service Associated with Ont Id and Ont Port Id and Vlan Id and Cvlan Id
PUT    /ems/service/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/vlan/{vlan-id}  — Update Service
DELETE /ems/service/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/vlan/{vlan-id}/cvlan/{c-vlan}  — Delete Service Associated with Ont Id,Ont Port Id and Vlan Id
DELETE /ems/service/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}  — Delete Service Associated with Shelf, Slot Id and Ont Port Id
GET    /ems/service/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/serviceconfig  — Get Port Status
DELETE /ems/service/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/vlan/{vlan-id}  — Delete Service Associated with shelf Id, Port Id and Vlan Id
DELETE /ems/service/device/{device-name}/subscriber/{subscriber-id}/ont/{ont-id}  — Delete Service Associated with Ont Id and Subscriber
POST   /ems/service/device/{device-name}/subscriber/{subscriber-id}/ont/{ont-id}  — Deactivate Service Associated with Ont Id
GET    /ems/view/subscriber  — Get all
```

## EMS Subscriber (9)
```
GET    /ems/subscriber  — Get All Subscribers
POST   /ems/subscriber  — Create EMS Subscriber
GET    /ems/subscriber/device/{device-name}/alarms-severity/{alarms-severity}  — Get Alarms on this ONT By alarm-severity
GET    /ems/subscriber/device/{device-name}/ont-alarms  — Get ONT Alarms Severity under this Subscriber
GET    /ems/subscriber/device/{device-name}/port/{port-name}  — Get An EMS Subscriber By Device Name And Port Name
DELETE /ems/subscriber/org/{org-id}/account/{account-name}  — Delete EMS Subscriber
GET    /ems/subscriber/org/{org-id}/account/{account-name}  — Get An EMS Subscriber By Account And Orgnization ID
PUT    /ems/subscriber/org/{org-id}/account/{account-name}  — Update EMS Subscriber
GET    /ems/subscriber/{subscriber-name}/device/{device-name}  — Get Alarms affected to this EMS Subscriber By Device Name and Subscriber name
```

## Fault (16)
```
GET    /fault/alarm  — Get all standing alarms
GET    /fault/alarm-count  — Get all standing alarms count
DELETE /fault/alarm-log  — Delete history Logs
GET    /fault/alarm-log  — Get all alarm logs
GET    /fault/alarm/alarm-color  — Get Alarm Color Configuration by Name
POST   /fault/alarm/deviceAlarmStatus  — Get Device Alarm Status By Name / DeviceId / Path
GET    /fault/alarm/deviceAlarmStatus/count  — Get Device Alarm Status By Name / DeviceId / Path
GET    /fault/alarm/deviceAlarmStatus/device/{deviceId}/count  — Get Device Alarm Status By Name / DeviceId / Path
GET    /fault/alarm/deviceAlarmStatus/device/{deviceId}/shelf/{shelfId}/count  — Get Device Alarm Status By Name / DeviceId / Path
GET    /fault/alarm/deviceAlarmStatus/device/{deviceId}/shelf/{shelfId}/slot/{slotId}/count  — Get Device Alarm Status By Name / DeviceId / Path
POST   /fault/alarm/external  — Create Acknowledging Alarm
GET    /fault/event-log  — Get all event logs
GET    /fault/export/csv/subscriber/device-name/{device-name}/instance-id/{instance-id}  — Download  SubscriberAffected By Alarm
DELETE /fault/purge/alarm  — Delete Alarm history Logs
DELETE /fault/purge/event  — Delete event history Logs
PUT    /fault/{device-name}/alarm  — Get standing alram from device
```

## Performance Monitoring (51)
```
GET    /config/device/{device-name}/monitoring-point-type/{monitoring-point-type}/monitoring-point/{monitoring-point}/counter-set/{counter-set}  — Get Current Statistics
GET    /config/device/{device-name}/monitoring-point-type/{monitoring-point-type}/monitoring-point/{monitoring-point}/counter-set/{counter-set}/bin-duration/{bin-duration}/num-back/{num-back}/num-show/{num-show}/historical-statistics  — Get Historical Statistics
GET    /config/device/{device-name}/monitoring-point-type/{monitoring-point-type}/monitoring-point/{monitoring-point}/counter-set/{counter-set}/bin/{bin}/historical-statistics  — Get Historical Statistics
GET    /config/device/{device-name}/monitoring-point-type/{monitoring-point-type}/monitoring-point/{monitoring-point}/counter-set/{counter-set}/pwe3-profile/{pwe3-profile}/bin-duration/{bin-duration}/num-back/{num-back}/num-show/{num-show}/historical-statistics  — Get Historical Statistics
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ip/{ip}/session-state  — Get Subscriber State
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/multicast/status  — Get Multicast Status
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/counters  — Get Ont Port Counters
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/detail  — Get Ont Port Detail
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/detail/remote-access-time  — Get RG Interface Remote Access Time
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/dhcp  — Get Ont Port Dhcp Statistics
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/dhcpserverstatistics  — Get Ont Port Dhcp Server Statistics
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/dtag-vlan  — Get Ont Port DtagVlan
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/flowcounters  — Get Ont Port Flow Counters
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/igmp  — Get Ont Port Igmp Statistics
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/l3intfcounters  — Get Ont Port L3 Intf Counters
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/mff  — Get Ont Port Mff Statistics
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/module  — Get Ont Port module
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/status  — Get Ont Port Status
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/subscriber  — Get Ont Port Subscriber
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/urlredirect  — Get Ont Port Url Redirect
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/ontstatus/vlan  — Get Ont Port Vlan
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/potsstatus/{type}  — Get Ont Port Status
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/status  — Get Ont Port Status
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/subscriber-state  — Get Subscriber State
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/test/{test}  — Get Pots Test
GET    /performance/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/vlan/{vlan-id}/c-vlan/{c-vlan-id}/ontstatus/meg  — Get Ont Port Meg Statistics
GET    /performance/device/{device-name}/ont/{ont-id}/status  — Get Ont Status
GET    /performance/device/{device-name}/ontupgradesummary  — Get Ont Upgrade Summary
GET    /performance/device/{device-name}/ponstatus/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status  — Get Pon Port Status
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/accessgroup  — Get Port Status Access Group
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/configuration  — Get Port Status Configuration
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/counters  — Get Port Status Counters
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/dwdm-map  — Get Port Status Dwdm
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/history  — Get Port Status History
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/module  — Get Port Status Module
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/qos  — Get Port Status Qos
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/services  — Get Port Status Services
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/ethstatus/status  — Get Port Status Counters
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status  — Get Port Status
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status/bandwidth  — Get Port Status Bandwidth
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status/counters  — Get Port Status Counters
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status/discoveredonts  — Get Port Status Discovered Onts
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status/module  — Get Port Status Module
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status/rangedonts/{type}  — Get Port Status Ranged Onts
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status/transport-type-info  — Get Port Status transport-type-info
GET    /performance/device/{device-name}/shelf/{shelf-id}/slot/{slot-id}/port/{port-id}/status/usage  — Get Port Status Usage
PUT    /performance/sync/device/asm-subscriber-status/bulkOperations  — Bulk Sync ASM Subscriber Status
GET    /performance/sync/device/{device-name}/asm-subscriber-status  — Retrieve ASM Subscriber Status
GET    /performance/sync/device/{device-name}/ont/{ont-id}/port/{ont-port-id}/vlan/{vlan-id}  — Retrieve Service ASM Subscriber Status
PUT    /pm/device/{device-name}/interface/g/{g-name}/performance-monitoring/bin-or-interval/{bin-or-interval}/bin-duration/{bin-duration}/num-back/{num-back}/num-show/{num-show}  — readPMfromGPort
PUT    /pm/device/{device-name}/interface/gfast/{gfast-name}/performance-monitoring/bin-or-interval/{bin-or-interval}/bin-duration/{bin-duration}/num-back/{num-back}/num-show/{num-show}  — readPMfromGfastPort
```

## Port  (1)
```
POST   /config/template/sync/port-template/{template-name}  — Update Particular Port Template Change Sync to Port
```
