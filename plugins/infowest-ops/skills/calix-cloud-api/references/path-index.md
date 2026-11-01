# Calix Cloud API path index

Generated 2026-11-04 from the published specs in `references/specs/` (developers.calix.com,
`/sites/default/files/apidoc_specs/<file>.yaml`). One line per operation:
`METHOD path — summary [params]`, `*` = required. Every call also needs the
`X-Calix-ClientID` and `X-Calix-AccessToken` headers (left out below).
Paths are relative to the product's base URL; `calixcloud.py` wants base path + path,
e.g. `/csc/health` + `/system` = `/csc/health/system`.

## Calix Cloud Service Insights API — base `/csc/insights` (csc-insights_133.yaml, 7 ops)
```
GET    /system — Retrieve system data [*serialNumber]
GET    /system/radio — Retrieve system radio [serialNumber, subscriberId, *radio]
PUT    /system/radio — Set the Wifi radio summary for 24G,5G or 6G from a device by serialNumber or subscriberId [serialNumber, subscriberId, *radio]
GET    /system/device-list — Retrieve system device list [*serialNumber]
GET    /device/detail — get current data(phyrate rssi efficiencyScore wifiScore and the judgment of legacy) for a  [*serialNumber, *deviceMac]
GET    /system/wifi/currentRadioAirTime — Get wifi-currentRadioAirTime result [*serialNumber]
GET    /system/data — Retrieve Issues, QoE, Wan Data and Device details [subscriberId, serialNumber, *timeZoneOffset]
```

## ACS APIs — base `/calix/acs` (legacy-acs_133.yaml, 22 ops)
```
GET    /device — Retrieve all devices or retrieve device by serialNumber, macAddress, registrationId, ipAdd [serialNumber, macAddress, registrationId, ipAddress]
GET    /device/{deviceid} — Retrieve Device By ID [*deviceid]
DELETE /device/{deviceid} — Delete Device [*deviceid]
POST   /subscriber — Create Subscriber
GET    /subscriber — Retrieve a list of subscribers or retrieve subscriber by customId, name, phone, email [customId, name, phone, email]
GET    /subscriber/{_id} — Retrieve Subscriber by Internal ID [*_id]
PUT    /subscriber/{_id} — Update Subscriber or replace associated system [*_id]
DELETE /subscriber/{_id} — Delete Subscriber [*_id]
POST   /provisioning-record — Create Provisioning Record
GET    /provisioning-record — Retrieve all provisioning records or retrieve provisioning record by deviceId, subscriberI [deviceId, subscriberId]
GET    /provisioning-record/{provisioning-record-id} — Retrieve Provisioning Record by Internal ID [*provisioning-record-id]
PUT    /provisioning-record/{provisioning-record-id} — Modify Provisioning Record [*provisioning-record-id]
DELETE /provisioning-record/{provisioning-record-id} — Delete Provisioning Record [*provisioning-record-id]
POST   /device-op — Perform various TR-069 operations, including GetParameterValues, SetParameterValues, AddOb
GET    /group — Retrieve All Device Groups
GET    /group/{group-id} — Retrieve Device Group by ID [*group-id]
GET    /static-group-member — Retrieve all static group memberships or retrieve static group memberships by device [bDiscovered, bUndiscovered, groupId, memberInfo]
POST   /static-group-member — Add a Device or Provisioning Record to a Static Group
DELETE /static-group-member — Remove a device from a static group or all static groups [groupId, memberInfo]
GET    /static-group-member/{group-membership-id} — Retrieve Single Static Group Membership Record [*group-membership-id]
DELETE /static-group-member/{group-membership-id} — Remove a device from a Static Group by membership ID [*group-membership-id]
GET    /dial-plan — When no query parameter or only skip and limit parameter passed, or description parameter  [skip, limit, name, _id, description]
```

## Calix Partner - Subscriber Self Service API — base `/calix/partner/self-service` (partner-self-service-api_133.yaml, 3 ops)
```
POST   /system/run-speed-test — Run speed test
GET    /system/speed-test-results — Query speed test results [serialNumber, subscriberId, testServer, trigger, *limit]
POST   /device/reboot — Execute device reboot by subscriberId or RG serialNumber [serialNumber, subscriberId]
```

## Subscriber Service — base `/billing` (subscriber-service_136.yaml, 116 ops)
```
POST   /subscribers/activate/internet — Manual activation of internet service for a tenant in case activation fails [*fsan]
POST   /subscribers/reservation — Create Tenant Reservation
PUT    /subscribers/reservation — Update Tenant Reservation
DELETE /subscribers/reservation — Delete Tenant Reservation
GET    /subscribers/reservation — Get Tenant Reservation By LocId [*locId]
GET    /subscribers/smdu-locations/orgs — Get all SmartMDU locations for a given organization
GET    /subscribers/smdu-locations/orgs/{locOrgId}/locations/{locId}/tree — Get all SmartMDU sub-locations for a given location id [*locOrgId, *locId, page, size]
POST   /subscribers/tenant/orgs/{rootLocationId}/locations/{locationId} — Create a tenant and associate it with a location [*locationId, *rootLocationId]
PUT    /subscribers/tenant/orgs/{rootLocationId}/locations/{locationId}/tenants/{tenantId} — Update information for a specific tenant [*locationId, *rootLocationId, *tenantId]
GET    /subscribers/tenant/orgs/{rootLocationId}/locations/{locationId}/tenants/{tenantId} — Retrieve information for a specific tenant [*locationId, *rootLocationId, *tenantId]
DELETE /subscribers/tenant/orgs/{rootLocationId}/locations/{locationId}/tenants/{tenantId} — Delete a Tenant record [*locationId, *rootLocationId, *tenantId]
GET    /subscribers — Retrieve all subscriber(s) that match all the given query criteria [devices, account, phone, email, region, billingStatus, withDevices, includeDeviceData, withServices, managedServices, offset, limit]
POST   /subscribers — Create a new subscriber.
POST   /subscribers/_bulk — Create subscribers in bulk
PUT    /subscribers/_bulk — Update subscribers in bulk
PATCH  /subscribers/_bulk — Patch subscribers in bulk
GET    /subscribers/{subscriberId} — Retrieve an existing subscriber by subscriberId [*subscriberId, includeDeviceData, includeDecommissionedDevices]
PUT    /subscribers/{subscriberId} — Update an existing subscriber by subscriberId. [*subscriberId]
DELETE /subscribers/{subscriberId} — Delete an existing subscriber by subscriberId [*subscriberId]
GET    /subscribers/{subscriberId}/devices — Retrieve associated device list for a subscriber location [*subscriberId]
PUT    /subscribers/{subscriberId}/devices — Update associated device list [*subscriberId, *deviceList]
POST   /subscribers/{subscriberId}/devices — Add a device id to an existing subscriber's associated device list [*subscriberId, *deviceId]
PUT    /subscribers/{subscriberId}/devices/{deviceId} — Replace a device ID in an existing subscriber’s associated device list with another device [*subscriberId, *deviceId, *newDeviceId]
DELETE /subscribers/{subscriberId}/devices/{deviceId} — Disassociate a device from an existing subscriber's associated device list [*subscriberId, *deviceId]
POST   /subscriber-systems/rg/devices/{deviceId}/_swap — Swap a Calix RG system, migrating prior configuration from the old RG [*deviceId, *newDeviceId, backupProvision]
POST   /subscriber-systems/rg/devices/{deviceId}/_backup — Backup configuration of Calix RGs associated with Reg-ID prior to a swap [*deviceId]
GET    /subscriber-systems/rg/devices/{deviceId} — Useful information about the RG, including the FSAN of the new system if a swap has been i [*deviceId]
DELETE /subscriber-systems/rg/devices/{deviceId} — Disassociate, delete system, and delete CommandIQ/CommandWorx account associated with the  [*deviceId, deleteMobileAppUser]
POST   /subscriber-systems/rg/_associate_and_swap — This API simplifies RG provisioning and swap.
GET    /subscribers/{subscriberId}/fccIdentifiers — Retrieve an existing FCC identifier by subscriberId. [*subscriberId]
PUT    /subscribers/{subscriberId}/fccIdentifiers — Update an existing FCC identifier by subscriberId. [*subscriberId]
POST   /subscribers/{subscriberId}/fccIdentifiers — Create a new FCC identifier for the subscriber. [*subscriberId]
DELETE /subscribers/{subscriberId}/fccIdentifiers — Delete an existing FCC identifier by subscriberId. [*subscriberId]
GET    /subscribers/{subscriberId}/services — Retrieve service list for a subscriber location [*subscriberId, summaryOnly]
PUT    /subscribers/{subscriberId}/services — Update the entire service list for a subscriber location [*subscriberId, ignoreDuplicates]
POST   /subscribers/{subscriberId}/services — Add a new service to a subscriber location [*subscriberId]
GET    /subscribers/{subscriberId}/services/{serviceId} — Retrieve an existing service instance for a subscriber location by service instance id [*subscriberId, *serviceId]
DELETE /subscribers/{subscriberId}/services/{serviceId} — Delete an existing service instance from a subscriber location by service instance id [*subscriberId, *serviceId]
PUT    /subscribers/{subscriberId}/services/{serviceId} — Update an existing service instance for a subscriber location by service instance id. [*subscriberId, *serviceId]
GET    /subscribers/{subscriberId}/services/status — Status of all existing service(s) for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/appServices — Retrieve all existing application services for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/appServices/{appServiceName} — Retrieve an existing application service setting by subscriberId and service name [*subscriberId, *appServiceName]
PUT    /subscribers/{subscriberId}/appServices/{appServiceName} — Create a new application service setting or update an existing application service setting [*subscriberId, *appServiceName]
GET    /subscribers/{subscriberId}/arlo-service — Retrieve the Arlo Service Info for a subscriber. [*subscriberId]
PUT    /subscribers/{subscriberId}/arlo-service — Update the Arlo Service for a subscriber [*subscriberId]
POST   /subscribers/{subscriberId}/arlo-service — Create the Arlo Service for a subscriber [*subscriberId]
DELETE /subscribers/{subscriberId}/arlo-service — Delete the Arlo Service for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/servify-contract — Retrieve the Servify Contract for a subscriber. [*subscriberId]
POST   /subscribers/{subscriberId}/servify-contract — Create Servify Contract for one subscriber [*subscriberId]
DELETE /subscribers/{subscriberId}/servify-contract — Delete the Servify Contract for a subscriber [*subscriberId, *reasonCode]
GET    /subscribers/{subscriberId}/managed-service/all — Retrieve all the configured managed services for a subscriber. [*subscriberId]
GET    /subscribers/{subscriberId}/managed-service/arlo/equipment — Retrieve the Arlo devices for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/managed-service/bark — Retrieve the Bark Service Info for a subscriber. [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/bark — Update the Bark service for a subscriber [*subscriberId]
POST   /subscribers/{subscriberId}/managed-service/bark — Create the Bark Service for a subscriber [*subscriberId]
DELETE /subscribers/{subscriberId}/managed-service/bark — Delete the Bark Service for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/managed-service/arlo — Retrieve the Arlo Service Info for a subscriber. [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/arlo — Update the Arlo Service for a subscriber [*subscriberId]
POST   /subscribers/{subscriberId}/managed-service/arlo — Create the Arlo Service for a subscriber [*subscriberId]
DELETE /subscribers/{subscriberId}/managed-service/arlo — Delete the Arlo Service for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/managed-service/servify — Retrieve the Servify Contract for a subscriber. [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/servify — Update Servify Contract Plan for a subscriber [*subscriberId, *planCode]
POST   /subscribers/{subscriberId}/managed-service/servify — Create Servify Contract for a subscriber [*subscriberId]
DELETE /subscribers/{subscriberId}/managed-service/servify — Delete the Servify Contract for a subscriber [*subscriberId, *reasonCode]
GET    /subscribers/{subscriberId}/managed-service/smarttown/system — Retrieve subscriber config for SmartTown. [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/smarttown/system — Create/Update subscriber config for SmartTown. [*subscriberId]
DELETE /subscribers/{subscriberId}/managed-service/smarttown/system — Delete subscriber config for SmartTown.. [*subscriberId]
GET    /subscribers/{subscriberId}/managed-service/smarttown/subscriber — Retrieve the subscriber membership of SmartTown for a subscriber. [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/smarttown/subscriber — Create/Update subscriber membership of SmartTown for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/managed-service/smartbiz — Retrieve the SmartBiz Service subscription status for a subscriber. [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/smartbiz — Create or update the SmartBiz service for a subscriber [*subscriberId]
DELETE /subscribers/{subscriberId}/managed-service/smartbiz — Delete the SmartBiz Service for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/smarttown-wifi/subscriber — Retrieve the subscriber membership of SmartTown Wi-Fi for a subscriber. [*subscriberId]
PUT    /subscribers/{subscriberId}/smarttown-wifi/subscriber — Create/Update subscriber membership of SmartTown Wi-Fi for a subscriber [*subscriberId]
GET    /subscribers/{subscriberId}/profile — Get a profile. [*subscriberId]
PUT    /subscribers/{subscriberId}/profile — Create or update a profile. [*subscriberId]
DELETE /subscribers/{subscriberId}/profile — Delete a profile. [*subscriberId]
GET    /subscribers/flowendpoint — Lookup on the specific Fields for multiple search strings in priority order [subscriberLocationId, subscriberId]
GET    /subscribers/billingmetrics/download — Retrieve specific set of billing metrics [*date, *dataSet]
GET    /serviceDefinitions — Retrieve all service definition(s)
PUT    /serviceDefinitions — Update all service definition(s) via a single request
POST   /serviceDefinitions — Create a new service definition.
GET    /serviceDefinitions/{serviceDefinitionId} — Retrieve an existing service definition by usoc. [*serviceDefinitionId]
PUT    /serviceDefinitions/{serviceDefinitionId} — Update an existing service definition by id. [*serviceDefinitionId]
DELETE /serviceDefinitions/{serviceDefinitionId} — Delete an existing service definition by usoc. [*serviceDefinitionId]
GET    /support/operator/ssid — Retrieve ssid by subscriberId or RG serialNumber [serialNumber, subscriberId, forceRefresh]
PUT    /support/operator/ssid — Update ssid by subscriberId or RG serialNumber [serialNumber, subscriberId]
GET    /support/operator/secondarynetwork/availability — Retrieve secondarynetwork availability by subscriberId or RG serialNumber [serialNumber, subscriberId, forceRefresh]
GET    /support/operator/secondarynetwork — Retrieve secondarynetwork by subscriberId or RG serialNumber [serialNumber, subscriberId, forceRefresh]
PUT    /support/operator/secondarynetwork — Update secondarynetwork by subscriberId or RG serialNumber [serialNumber, subscriberId]
POST   /support/operator/secondarynetwork — Create secondarynetwork by subscriberId or RG serialNumber [serialNumber, subscriberId]
DELETE /support/operator/secondarynetwork — Delete secondarynetwork by subscriberId or RG serialNumber [serialNumber, subscriberId]
GET    /support/operator/pppoe — Get PPPoE Credential [*deviceId, *subscriberLocationId]
PUT    /support/operator/pppoe — Update PPPoE Credential [*deviceId, *subscriberLocationId]
GET    /e2e/serviceDefinitions — GET method for retrieving details of all service definitions [name, serviceType]
GET    /subscribers/{subscriberId}/managed-service/smarttown/subscriber/certificate — Download the Passpoint certificate file for the Subscriber [*subscriberId, *deviceType, *micrositeId]
GET    /subscribers/{subscriberId}/managed-service/homeofficeiq —  [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/homeofficeiq —  [*subscriberId]
DELETE /subscribers/{subscriberId}/managed-service/homeofficeiq —  [*subscriberId]
GET    /subscribers/locations/orgs/{organizationId} — Get SmartMDU organization [*organizationId]
PUT    /subscribers/locations/orgs/{organizationId} — update SmartMDU organization [*organizationId]
DELETE /subscribers/locations/orgs/{organizationId} — delete SmartMDU organization [*organizationId]
POST   /subscribers/locations/orgs — create SmartMDU organization
GET    /subscribers/locations/properties/{propertyId} — Get SmartMDU property [*propertyId]
PUT    /subscribers/locations/properties/{propertyId} — update SmartMDU property [*propertyId]
DELETE /subscribers/locations/properties/{propertyId} — delete SmartMDU Property [*propertyId]
POST   /subscribers/locations/properties — create SmartMDU property
GET    /subscribers/locations/units/{unitId} — Get SmartMDU unit [*unitId]
PUT    /subscribers/locations/units/{unitId} — update SmartMDU unit [*unitId]
DELETE /subscribers/locations/units/{unitId} — delete SmartMDU unit [*unitId]
POST   /subscribers/locations/units — create SmartMDU unit
PUT    /subscribers/locations/units/devices — associate SmartMDU unit with device
DELETE /subscribers/locations/units/{unitId}/devices/{deviceId} — disassociate SmartMDU unit with device [*unitId, *deviceId]
GET    /subscribers/{subscriberId}/managed-service/scamwatchiq —  [*subscriberId]
PUT    /subscribers/{subscriberId}/managed-service/scamwatchiq —  [*subscriberId]
DELETE /subscribers/{subscriberId}/managed-service/scamwatchiq —  [*subscriberId]
```

## Calix Cloud System Health API — base `/csc/health` (system-health_133.yaml, 7 ops)
```
GET    /system — Retrieve system data [*serialNumber, forceRefresh]
GET    /system/radio — Retrieve system radio [serialNumber, subscriberId, *radio, forceRefresh]
PUT    /system/radio — Set the Wifi radio summary for 24G,5G or 6G from a device by serialNumber or subscriberId [serialNumber, subscriberId, *radio]
GET    /system/device-list — Retrieve system device list [*serialNumber, forceRefresh]
GET    /device/detail — get current data(phyrate rssi efficiencyScore wifiScore and the judgment of legacy) for a  [*serialNumber, *deviceMac, forceRefresh]
GET    /system/wifi/currentRadioAirTime — Get wifi-currentRadioAirTime result [*serialNumber]
GET    /system/data — Retrieve Issues, QoE, Wan Data and Device details [subscriberId, serialNumber, *timeZoneOffset, forceRefresh]
```
