# BambooHR API endpoint catalog

Generated from the official OpenAPI spec (`references/openapi/public-openapi.yaml`, downloaded 2026-09-10): 268 paths, 373 operations, grouped by spec tag. The **InfoWest key** column is what a typical InfoWest manager-level API key got on 2026-09-10 (later re-probes dated inline; blank = not probed). The CLI in `scripts/bamboohr.py` only implements GET-style reads; everything else is listed so you know it exists and can call it with `get` or by hand.

Read operations = GET, plus the two dataset POSTs (`/datasets/{name}` v1, `/api/v2/datasets/{name}/data`), the two `field-options` POSTs (`/api/v1/datasets/{name}/field-options`, `/api/v1_2/datasets/{name}/field-options`) and `POST /reports/custom`, which are queries not writes.

## Contents

- [Alerts](#alerts) (5)
- [Calendar Events](#calendar-events) (1)
- [Compensation](#compensation) (3)
- [Compensation Planning](#compensation-planning) (28)
- [Employee Verification](#employee-verification) (5)
- [Holidays](#holidays) (8)
- [Onboarding](#onboarding) (12)
- [Time Tracking](#time-tracking) (63)
- [Scheduling](#scheduling) (14)
- [Time Off](#time-off) (23)
- [Meal & Rest Breaks](#meal-rest-breaks) (20)
- [Webhooks](#webhooks) (8)
- [Datasets](#datasets) (8)
- [Custom Reports](#custom-reports) (4)
- [Applicant Tracking](#applicant-tracking) (10)
- [Benefits](#benefits) (10)
- [Company](#company) (1)
- [Employees](#employees) (7)
- [Company Profile](#company-profile) (3)
- [Compensation Benchmarking](#compensation-benchmarking) (11)
- [Custom Fields](#custom-fields) (12)
- [Custom Tables](#custom-tables) (7)
- [Employee Tables](#employee-tables) (6)
- [Company Files](#company-files) (6)
- [Employee Files](#employee-files) (6)
- [Pay Grades & Bands](#pay-grades-bands) (14)
- [Goals](#goals) (24)
- [Hours](#hours) (5)
- [Total Rewards](#total-rewards) (8)
- [Account Information](#account-information) (13)
- [Locations](#locations) (5)
- [Field Metadata](#field-metadata) (4)
- [Change Tracking](#change-tracking) (2)
- [Photos](#photos) (2)
- [Reports](#reports) (2)
- [Login](#login) (1)
- [Training](#training) (12)


## Alerts

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/alert-configurations` | List Alert Configurations |  |  |
| POST | `/api/v1/alert-configurations` | Create Alert Configuration |  |  |
| GET | `/api/v1/alert-configurations/{id}` | Get Alert Configuration |  |  |
| PUT | `/api/v1/alert-configurations/{id}` | Replace Alert Configuration |  |  |
| GET | `/api/v1/alerts` | List Alert Templates |  | 403 |

## Calendar Events

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/calendar-events` | List Calendar Events | start, end, filter, directReportsOnly, includePersons, page, pageSize | 403 |

## Compensation

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/compensation/equity/settings` | Get company equity settings |  |  |
| PUT | `/api/v1/compensation/equity/settings` | Update company equity settings |  |  |
| GET | `/api/v1/compensation/tools` | List available compensation tools |  |  |

## Compensation Planning

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/compensation/planning_cycles` | List compensation planning cycles |  |  |
| POST | `/api/v1/compensation/planning_cycles` | Create compensation planning cycle |  |  |
| DELETE | `/api/v1/compensation/planning_cycles/{id}` | Delete compensation planning cycle |  |  |
| GET | `/api/v1/compensation/planning_cycles/{id}` | Get compensation planning cycle details |  |  |
| PUT | `/api/v1/compensation/planning_cycles/{id}` | Update compensation planning cycle |  |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/admins` | List compensation planning cycle admins |  |  |
| POST | `/api/v1/compensation/planning_cycles/{id}/admins` | Add cycle admins |  |  |
| DELETE | `/api/v1/compensation/planning_cycles/{id}/admins/{employeeId}` | Remove cycle admin |  |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/approvals` | Get compensation planning approval flows | groupBy |  |
| DELETE | `/api/v1/compensation/planning_cycles/{id}/approvals/employee/{employeeId}` | Remove from approval flow | groupBy |  |
| POST | `/api/v1/compensation/planning_cycles/{id}/approvals/final_approver/{employeeId}` | Set final approver | groupBy |  |
| PUT | `/api/v1/compensation/planning_cycles/{id}/approvals/{templateId}` | Update approval flow | groupBy |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/budgets` | Get compensation planning cycle budgets |  |  |
| PUT | `/api/v1/compensation/planning_cycles/{id}/budgets/breakdown` | Save budget breakdown |  |  |
| PUT | `/api/v1/compensation/planning_cycles/{id}/budgets/guidelines` | Save budget guidelines |  |  |
| POST | `/api/v1/compensation/planning_cycles/{id}/budgets/import` | Import budget breakdown |  |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/change_comm` | Get change communication letter details |  |  |
| PUT | `/api/v1/compensation/planning_cycles/{id}/change_comm/template` | Save change comm template |  |  |
| PUT | `/api/v1/compensation/planning_cycles/{id}/complete` | Complete compensation planning cycle |  |  |
| DELETE | `/api/v1/compensation/planning_cycles/{id}/employees` | Remove employees from cycle |  |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/employees` | List employees in compensation planning cycle |  |  |
| POST | `/api/v1/compensation/planning_cycles/{id}/employees` | Add employees to cycle |  |  |
| PUT | `/api/v1/compensation/planning_cycles/{id}/launch` | Launch compensation planning cycle |  |  |
| POST | `/api/v1/compensation/planning_cycles/{id}/recommendations` | Save recommendations |  |  |
| POST | `/api/v1/compensation/planning_cycles/{id}/recommendations/send` | Send recommendations to next stage |  |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/summary` | Get compensation planning cycle summary |  |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/worksheet` | Get compensation planning cycle worksheet | type |  |
| GET | `/api/v1/compensation/planning_cycles/{id}/worksheet/export` | Export compensation planning cycle worksheet to CSV | type |  |

## Employee Verification

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/employee-verifications/employees/{employeeId}` | List employee verification records for an employee |  |  |
| PUT | `/api/v1/employee-verifications/employees/{employeeId}/{verificationId}` | Update an employee verification record |  |  |
| GET | `/api/v1/employee-verifications/integration` | Get employee verification integration status |  |  |
| PUT | `/api/v1/employee-verifications/integration` | Enable or disable the employee verification integration |  |  |
| POST | `/api/v1/employee-verifications/users/{userId}/send-email` | Send employee verification lifecycle email by user and email type |  |  |

## Holidays

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/holidays` | List Company Holidays | filter, orderBy, select, page, pageSize | 403 |
| POST | `/api/v1/holidays` | Create Company Holiday |  |  |
| POST | `/api/v1/holidays/bulk-insert` | Bulk Create Company Holidays | atomic, returnRecords |  |
| GET | `/api/v1/holidays/catalog` | List Catalog Holidays | countryCode, year, filter, orderBy, page, pageSize |  |
| GET | `/api/v1/holidays/catalog/{uuid}` | Get Catalog Holiday |  |  |
| DELETE | `/api/v1/holidays/{id}` | Delete Company Holiday |  |  |
| GET | `/api/v1/holidays/{id}` | Get Company Holiday |  |  |
| PATCH | `/api/v1/holidays/{id}` | Update Company Holiday |  |  |

## Onboarding

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/employees/{employeeId}/onboarding-experiences` | List employee onboarding experiences |  |  |
| POST | `/api/v1/employees/{employeeId}/onboarding-experiences` | Create employee onboarding experience |  |  |
| GET | `/api/v1/employees/{employeeId}/onboarding-experiences/{onboardingExperienceId}` | Get employee onboarding experience by id |  |  |
| GET | `/api/v1/new-hire-packets` | List new hire packets | page, pageSize |  |
| POST | `/api/v1/new-hire-packets` | Create new hire packet |  |  |
| DELETE | `/api/v1/new-hire-packets/{id}` | Delete new hire packet |  |  |
| GET | `/api/v1/new-hire-packets/{id}` | Get new hire packet by id |  |  |
| PUT | `/api/v1/new-hire-packets/{id}` | Update new hire packet |  |  |
| POST | `/api/v1/new-hire-packets/{id}/cancel` | Cancel new hire packet |  |  |
| PUT | `/api/v1/new-hire-packets/{id}/question-visibility` | Update GTKY answer visibility for a new hire packet |  |  |
| POST | `/api/v1/new-hire-packets/{id}/send` | Send new hire packet |  |  |
| GET | `/api/v1/onboarding/new-hire-widget` | Get welcome new hires widget |  |  |

## Time Tracking

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/time-tracking/clock-entries` | List Clock Entries | filter, sort, page, pageSize | 200 (needs `page`; 422 without, 2026-11-16) |
| POST | `/api/v1/time-tracking/clock-entries` | Create Clock Entry |  |  |
| DELETE | `/api/v1/time-tracking/clock-entries/{id}` | Delete Clock Entry |  |  |
| GET | `/api/v1/time-tracking/clock-entries/{id}` | Get Clock Entry |  |  |
| PATCH | `/api/v1/time-tracking/clock-entries/{id}` | Update Clock Entry |  |  |
| POST | `/api/v1/time-tracking/clock-ins` | Clock In |  |  |
| POST | `/api/v1/time-tracking/clock-outs` | Clock Out |  |  |
| GET | `/api/v1/time-tracking/configurations` | List Configurations | filter, orderBy, select, page, pageSize | 403 |
| POST | `/api/v1/time-tracking/configurations` | Create Configuration |  |  |
| DELETE | `/api/v1/time-tracking/configurations/{id}` | Delete Configuration |  |  |
| GET | `/api/v1/time-tracking/configurations/{id}` | Get Configuration |  |  |
| PATCH | `/api/v1/time-tracking/configurations/{id}` | Update Configuration |  |  |
| GET | `/api/v1/time-tracking/employees` | List Enrolled Employees | filter, orderBy, select, page, pageSize | 403 |
| POST | `/api/v1/time-tracking/employees/bulk-upsert` | Bulk Upsert Employee Enrollments | atomic |  |
| GET | `/api/v1/time-tracking/employees/{employeeId}` | Get Employee Enrollment |  | 403 |
| PATCH | `/api/v1/time-tracking/employees/{employeeId}` | Update Employee Enrollment |  |  |
| GET | `/api/v1/time-tracking/hour-entries` | List Hour Entries | filter, sort, page, pageSize | 200, empty (needs `page`, 2026-11-16) |
| POST | `/api/v1/time-tracking/hour-entries` | Create Hour Entry |  |  |
| DELETE | `/api/v1/time-tracking/hour-entries/{id}` | Delete Hour Entry |  |  |
| GET | `/api/v1/time-tracking/hour-entries/{id}` | Get Hour Entry |  |  |
| PATCH | `/api/v1/time-tracking/hour-entries/{id}` | Update Hour Entry |  |  |
| GET | `/api/v1/time-tracking/imports` | List Time Tracking Imports | status, page, pageSize |  |
| POST | `/api/v1/time-tracking/imports` | Create Time Tracking Import |  |  |
| DELETE | `/api/v1/time-tracking/imports/{id}` | Delete Time Tracking Import |  |  |
| GET | `/api/v1/time-tracking/imports/{id}` | Get Time Tracking Import |  |  |
| POST | `/api/v1/time-tracking/imports/{id}/execute` | Execute Time Tracking Import |  |  |
| GET | `/api/v1/time-tracking/imports/{id}/rows` | List Time Tracking Import Rows | errorsOnly, page, pageSize |  |
| GET | `/api/v1/time-tracking/imports/{id}/rows/{rowId}` | Get Time Tracking Import Row |  |  |
| PATCH | `/api/v1/time-tracking/imports/{id}/rows/{rowId}` | Update Time Tracking Import Row |  |  |
| GET | `/api/v1/time-tracking/kiosks` | List Time Tracking Kiosks | filter, orderBy, select, page, pageSize | 403 |
| DELETE | `/api/v1/time-tracking/kiosks/{id}` | Delete Time Tracking Kiosk |  |  |
| GET | `/api/v1/time-tracking/kiosks/{id}` | Get Time Tracking Kiosk |  |  |
| PATCH | `/api/v1/time-tracking/kiosks/{id}` | Update Time Tracking Kiosk |  |  |
| GET | `/api/v1/time-tracking/projects` | List Time Tracking Projects | filter, sort, page, pageSize | 403 |
| POST | `/api/v1/time-tracking/projects` | Create Time Tracking Project |  |  |
| DELETE | `/api/v1/time-tracking/projects/{id}` | Delete Time Tracking Project |  |  |
| GET | `/api/v1/time-tracking/projects/{id}` | Get Time Tracking Project |  |  |
| PATCH | `/api/v1/time-tracking/projects/{id}` | Update Time Tracking Project |  |  |
| GET | `/api/v1/time-tracking/projects/{projectId}/tasks` | List Time Tracking Project Tasks | statuses[], page, pageSize |  |
| POST | `/api/v1/time-tracking/projects/{projectId}/tasks` | Create Time Tracking Project Task |  |  |
| GET | `/api/v1/time-tracking/shift-differentials` | List Time Tracking Shift Differentials | filter, sort, page, pageSize |  |
| POST | `/api/v1/time-tracking/shift-differentials` | Create Time Tracking Shift Differential |  |  |
| DELETE | `/api/v1/time-tracking/shift-differentials/{id}` | Delete Time Tracking Shift Differential |  |  |
| GET | `/api/v1/time-tracking/shift-differentials/{id}` | Get Time Tracking Shift Differential |  |  |
| PATCH | `/api/v1/time-tracking/shift-differentials/{id}` | Update Time Tracking Shift Differential |  |  |
| DELETE | `/api/v1/time-tracking/tasks/{id}` | Delete Time Tracking Task |  |  |
| GET | `/api/v1/time-tracking/tasks/{id}` | Get Time Tracking Task |  |  |
| PATCH | `/api/v1/time-tracking/tasks/{id}` | Update Time Tracking Task |  |  |
| GET | `/api/v1/time-tracking/time-clocks` | List Time Tracking Time Clocks | filter, orderBy, select, page, pageSize | 403 |
| GET | `/api/v1/time-tracking/time-clocks/{id}` | Get Time Tracking Time Clock |  |  |
| PATCH | `/api/v1/time-tracking/time-clocks/{id}` | Update Time Tracking Time Clock |  |  |
| POST | `/api/v1/time-tracking/timesheet-approvals` | Approve Timesheet |  |  |
| GET | `/api/v1/time-tracking/timesheets` | List Timesheets | filter, sort, page, pageSize | 500/timeout |
| GET | `/api/v1/time-tracking/timesheets/{id}` | Get Timesheet |  |  |
| GET | `/api/v1/time-tracking/timesheets/{id}/summary` | Get Timesheet Summary |  |  |
| POST | `/api/v1/time_tracking/clock_entries/delete` | Delete Timesheet Clock Entries |  |  |
| POST | `/api/v1/time_tracking/clock_entries/store` | Create or Update Timesheet Clock Entries |  |  |
| POST | `/api/v1/time_tracking/employees/{employeeId}/clock_in` | Create Timesheet Clock-In Entry |  |  |
| POST | `/api/v1/time_tracking/employees/{employeeId}/clock_out` | Create Timesheet Clock-Out Entry |  |  |
| POST | `/api/v1/time_tracking/hour_entries/delete` | Delete Timesheet Hour Entries |  |  |
| POST | `/api/v1/time_tracking/hour_entries/store` | Create or Update Timesheet Hour Entries |  |  |
| POST | `/api/v1/time_tracking/projects` | Create Time Tracking Project (Legacy) **(deprecated)** |  |  |
| GET | `/api/v1/time_tracking/timesheet_entries` | List Timesheet Entries | start, end, employeeIds | 200 |

## Scheduling

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/scheduling/schedules` | List Schedules | filter, sort, page, pageSize |  |
| POST | `/api/v1/scheduling/schedules` | Create Schedule |  |  |
| DELETE | `/api/v1/scheduling/schedules/{id}` | Delete Schedule |  |  |
| GET | `/api/v1/scheduling/schedules/{id}` | Get Schedule |  |  |
| PATCH | `/api/v1/scheduling/schedules/{id}` | Update Schedule |  |  |
| GET | `/api/v1/scheduling/schedules/{id}/pdf` | Get Schedule PDF | startYmd, endYmd, groupBy, employeeIds[], includeEmployeesWithoutShifts, includeHolidays, includeTimeOff |  |
| GET | `/api/v1/scheduling/shift-assessments` | List Shift Assessments | filter, sort, page, pageSize |  |
| GET | `/api/v1/scheduling/shifts` | List Shifts | ids, start, end, employeeIds, scheduleIds, statuses, page, pageSize | 422 |
| POST | `/api/v1/scheduling/shifts` | Create Shift |  |  |
| POST | `/api/v1/scheduling/shifts/publish` | Publish Shifts |  |  |
| DELETE | `/api/v1/scheduling/shifts/{id}` | Delete Shift | recurrenceEditOption |  |
| GET | `/api/v1/scheduling/shifts/{id}` | Get Shift |  |  |
| PATCH | `/api/v1/scheduling/shifts/{id}` | Update Shift |  |  |
| GET | `/api/v1/scheduling/timezones` | List Timezones | filter, sort, page, pageSize |  |

## Time Off

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| PUT | `/api/v1/employees/{employeeId}/time_off/balance_adjustment` | Adjust Time Off Balance |  |  |
| GET | `/api/v1/employees/{employeeId}/time_off/calculator` | Get Time Off Balance | end, precision | 200 |
| PUT | `/api/v1/employees/{employeeId}/time_off/history` | Create Time Off History Item |  |  |
| GET | `/api/v1/employees/{employeeId}/time_off/policies` | List Employee Time Off Policies (v1) **(deprecated)** |  | 200 |
| PUT | `/api/v1/employees/{employeeId}/time_off/policies` | Assign Time Off Policies (v1) **(deprecated)** |  |  |
| PUT | `/api/v1/employees/{employeeId}/time_off/request` | Create Time Off Request |  |  |
| GET | `/api/v1/meta/time_off/policies` | List Time Off Policies |  | 403 |
| GET | `/api/v1/meta/time_off/types` | List Time Off Types | mode | 200 |
| GET | `/api/v1/time-off/requests` | List Time Off Requests | filter, orderBy, page, pageSize, returnActions | 200 |
| POST | `/api/v1/time-off/requests` | Create Time Off Request | returnActions |  |
| GET | `/api/v1/time-off/requests/{id}` | Get Time Off Request | returnActions |  |
| PATCH | `/api/v1/time-off/requests/{id}` | Update Time Off Request | returnActions |  |
| POST | `/api/v1/time-off/requests/{id}/approvals` | Approve Time Off Request | returnActions |  |
| POST | `/api/v1/time-off/requests/{id}/cancellations` | Cancel Time Off Request | returnActions |  |
| GET | `/api/v1/time-off/requests/{id}/comments` | List Time Off Request Comments |  |  |
| POST | `/api/v1/time-off/requests/{id}/comments` | Create Time Off Request Comment |  |  |
| POST | `/api/v1/time-off/requests/{id}/denials` | Deny Time Off Request | returnActions |  |
| GET | `/api/v1/time_off/requests` | List Time Off Requests | id, action, employeeId, start, end, type, status, excludeNote | 200 |
| PUT | `/api/v1/time_off/requests/{requestId}/status` | Update Time Off Request Status **(deprecated)** |  |  |
| GET | `/api/v1/time_off/whos_out` | List Who’s Out | start, end, filter | 403 "disabled for this account" |
| GET | `/api/v1/whos-out` | List Who's Out | start, end, filter, directReportsOnly, includePersons, page, pageSize | 200 |
| GET | `/api/v1_1/employees/{employeeId}/time_off/policies` | List Employee Time Off Policies (v1.1) |  |  |
| PUT | `/api/v1_1/employees/{employeeId}/time_off/policies` | Assign Time Off Policies (v1.1) |  |  |

## Meal & Rest Breaks

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/time-tracking/break-assessments` | List Break Assessments | offset, limit, filter |  |
| GET | `/api/v1/time-tracking/break-policies` | List Break Policies | offset, limit, filter, includeCounts |  |
| POST | `/api/v1/time-tracking/break-policies` | Create Break Policy |  |  |
| POST | `/api/v1/time-tracking/break-policies/suggestions` | Get Break Policy Suggestions |  |  |
| DELETE | `/api/v1/time-tracking/break-policies/{id}` | Delete Break Policy |  |  |
| GET | `/api/v1/time-tracking/break-policies/{id}` | Get Break Policy | includeCounts |  |
| PATCH | `/api/v1/time-tracking/break-policies/{id}` | Update Break Policy |  |  |
| POST | `/api/v1/time-tracking/break-policies/{id}/assign` | Assign Employees to Break Policy |  |  |
| PUT | `/api/v1/time-tracking/break-policies/{id}/assign` | Set Employees for Break Policy |  |  |
| GET | `/api/v1/time-tracking/break-policies/{id}/breaks` | List Breaks for Break Policy | offset, limit, filter |  |
| POST | `/api/v1/time-tracking/break-policies/{id}/breaks` | Create Break |  |  |
| PUT | `/api/v1/time-tracking/break-policies/{id}/breaks` | Replace Breaks for Break Policy |  |  |
| GET | `/api/v1/time-tracking/break-policies/{id}/employees` | List Break Policy Employees | offset, limit |  |
| PUT | `/api/v1/time-tracking/break-policies/{id}/sync` | Sync Break Policy |  |  |
| POST | `/api/v1/time-tracking/break-policies/{id}/unassign` | Unassign Employees from Break Policy |  |  |
| DELETE | `/api/v1/time-tracking/breaks/{id}` | Delete Break |  |  |
| GET | `/api/v1/time-tracking/breaks/{id}` | Get Break |  |  |
| PATCH | `/api/v1/time-tracking/breaks/{id}` | Update Break |  |  |
| GET | `/api/v1/time-tracking/employees/{id}/break-availabilities` | List Employee Break Availabilities | effective |  |
| GET | `/api/v1/time-tracking/employees/{id}/break-policies` | List Employee Break Policies | offset, limit |  |

## Webhooks

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/webhooks` | List Webhooks |  | 403 |
| POST | `/api/v1/webhooks` | Create Webhook |  |  |
| GET | `/api/v1/webhooks/monitor_fields` | List Monitor Fields |  |  |
| GET | `/api/v1/webhooks/post-fields` | Get Webhook Post Fields |  |  |
| DELETE | `/api/v1/webhooks/{id}` | Delete Webhook |  |  |
| GET | `/api/v1/webhooks/{id}` | Get Webhook |  |  |
| PUT | `/api/v1/webhooks/{id}` | Update Webhook |  |  |
| GET | `/api/v1/webhooks/{id}/log` | List Webhook Logs |  |  |

## Datasets

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/datasets` | List Datasets (v1) **(deprecated)** |  | 200 |
| POST | `/api/v1/datasets/{datasetName}` | Get Data from Dataset (v1) **(deprecated)** | page, page_size | 200 (deprecated) |
| POST | `/api/v1/datasets/{datasetName}/field-options` | Get Field Options (v1) **(deprecated)** |  | 200 |
| GET | `/api/v1/datasets/{datasetName}/fields` | Get Fields from Dataset (v1) **(deprecated)** | page, page_size | 200 |
| GET | `/api/v1_2/datasets` | List Datasets (v1.2) |  | 200 |
| POST | `/api/v1_2/datasets/{datasetName}/field-options` | Get Field Options (v1.2) |  | 200 |
| GET | `/api/v1_2/datasets/{datasetName}/fields` | Get Fields from Dataset (v1.2) | page, page_size | 200 |
| POST | `/api/v2/datasets/{datasetName}/data` | Get Data from Dataset (v2) |  | 200 |

## Custom Reports

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/custom-reports` | List Reports | page, page_size | 200 |
| GET | `/api/v1/custom-reports/legacy-field-map` | Get Legacy Report Field Map |  | 200 |
| GET | `/api/v1/custom-reports/legacy-id-map` | Get Legacy Report ID Map |  |  |
| GET | `/api/v1/custom-reports/{reportId}` | Get Report by ID | page, page_size | 200 |

## Applicant Tracking

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| POST | `/api/v1/applicant_tracking/application` | Create Candidate |  |  |
| GET | `/api/v1/applicant_tracking/applications` | Get Job Applications | page, jobId, applicationStatusId, applicationStatus, jobStatusGroups, searchString, sortBy, sortOrder, newSince |  |
| GET | `/api/v1/applicant_tracking/applications/{applicationId}` | Get Job Application Details |  |  |
| POST | `/api/v1/applicant_tracking/applications/{applicationId}/comments` | Create Job Application Comment |  |  |
| POST | `/api/v1/applicant_tracking/applications/{applicationId}/status` | Update Applicant Status |  |  |
| GET | `/api/v1/applicant_tracking/hiring_leads` | Get Hiring Leads |  |  |
| POST | `/api/v1/applicant_tracking/job_opening` | Create Job Opening |  |  |
| GET | `/api/v1/applicant_tracking/jobs` | Get Job Summaries | statusGroups, status_ids, sortBy, sortOrder | 403 |
| GET | `/api/v1/applicant_tracking/locations` | Get Company Locations |  |  |
| GET | `/api/v1/applicant_tracking/statuses` | Get Applicant Statuses |  |  |

## Benefits

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/benefit/company_benefit` | List Company Benefits |  | 500 |
| GET | `/api/v1/benefit/employee_benefit` | List Employee Benefits |  |  |
| GET | `/api/v1/benefit/member_benefit` | List Member Benefit Events |  |  |
| GET | `/api/v1/benefitcoverages` | List Benefit Coverages |  |  |
| GET | `/api/v1/benefits/member-benefits` | List Member Benefits | calendarYear, page, pageSize |  |
| GET | `/api/v1/benefits/settings/deduction_types/all` | List Benefit Deduction Types |  |  |
| GET | `/api/v1/employeedependents` | List Employee Dependents | employeeid |  |
| POST | `/api/v1/employeedependents` | Create Employee Dependent |  |  |
| GET | `/api/v1/employeedependents/{id}` | Get Employee Dependent |  |  |
| PUT | `/api/v1/employeedependents/{id}` | Update Employee Dependent |  |  |

## Company

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| PUT | `/api/v1/company-profile-data/industry-codes` | Update Company Industry Codes |  |  |

## Employees

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/company_information` | Get Company Information |  | 200 |
| GET | `/api/v1/employees` | List Employees | filter, sort, fields, page | 200 |
| POST | `/api/v1/employees` | Create Employee |  |  |
| GET | `/api/v1/employees/directory` | Get Employees Directory | onlyCurrent | 200 |
| DELETE | `/api/v1/employees/{id}` | Delete employee |  |  |
| GET | `/api/v1/employees/{id}` | Get Employee | fields, onlyCurrent | 200 (restricted fields silently omitted) |
| POST | `/api/v1/employees/{id}` | Update Employee |  |  |

## Company Profile

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| PATCH | `/api/v1/company-profile-data/company-information` | Update company information (phone, address, legal name) |  |  |
| PUT | `/api/v1/company-profile-data/display-name` | Update company display name |  |  |
| GET | `/api/v1/company-profile-integrations` | Get Company Profile Integrations |  |  |

## Compensation Benchmarking

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/compensation/benchmarks` | List Compensation Benchmarks |  |  |
| POST | `/api/v1/compensation/benchmarks` | Create Compensation Benchmark |  |  |
| PUT | `/api/v1/compensation/benchmarks` | Update Compensation Benchmark |  |  |
| GET | `/api/v1/compensation/benchmarks/details` | Get Compensation Benchmark Details | jobId, locationId |  |
| GET | `/api/v1/compensation/benchmarks/details/export` | Export Compensation Benchmark Details | jobId, locationId |  |
| POST | `/api/v1/compensation/benchmarks/import` | Import Compensation Benchmarks From CSV |  |  |
| DELETE | `/api/v1/compensation/benchmarks/sources` | Delete Compensation Benchmark Source |  |  |
| GET | `/api/v1/compensation/benchmarks/sources` | List Compensation Benchmark Sources |  |  |
| POST | `/api/v1/compensation/benchmarks/sources` | Create Compensation Benchmark Source |  |  |
| PUT | `/api/v1/compensation/benchmarks/sources` | Update Compensation Benchmark Sources |  |  |
| DELETE | `/api/v1/compensation/benchmarks/{id}` | Delete Compensation Benchmark |  |  |

## Custom Fields

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/hris/custom-fields` | List Custom Fields | page, pageSize |  |
| POST | `/api/v1/hris/custom-fields` | Create Custom Field |  |  |
| GET | `/api/v1/hris/custom-fields/archived` | List Archived Custom Fields | page, pageSize |  |
| GET | `/api/v1/hris/custom-fields/types` | List Custom Field Types |  |  |
| POST | `/api/v1/hris/custom-fields/unarchive` | Unarchive Custom Fields |  |  |
| DELETE | `/api/v1/hris/custom-fields/{customFieldId}` | Archive Custom Field |  |  |
| GET | `/api/v1/hris/custom-fields/{customFieldId}` | Get Custom Field |  |  |
| PUT | `/api/v1/hris/custom-fields/{customFieldId}` | Edit Custom Field |  |  |
| GET | `/api/v1/hris/custom-fields/{customFieldId}/list-values` | List Custom Field List Values |  |  |
| POST | `/api/v1/hris/custom-fields/{customFieldId}/list-values` | Add Custom Field List Value |  |  |
| DELETE | `/api/v1/hris/custom-fields/{customFieldId}/list-values/{listValueId}` | Delete Custom Field List Value |  |  |
| PATCH | `/api/v1/hris/custom-fields/{customFieldId}/list-values/{listValueId}` | Edit Custom Field List Value |  |  |

## Custom Tables

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/hris/custom-tables` | List Custom Tables | page, pageSize |  |
| POST | `/api/v1/hris/custom-tables` | Create Custom Table |  |  |
| GET | `/api/v1/hris/custom-tables/{customTableId}` | Get Custom Table |  |  |
| PUT | `/api/v1/hris/custom-tables/{customTableId}` | Update Custom Table |  |  |
| POST | `/api/v1/hris/custom-tables/{customTableId}/fields` | Create Custom Table Field |  |  |
| PATCH | `/api/v1/hris/custom-tables/{customTableId}/fields/reorder` | Reorder Custom Table Fields |  |  |
| DELETE | `/api/v1/hris/custom-tables/{customTableId}/fields/{fieldId}` | Delete Custom Table Field |  |  |

## Employee Tables

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/employees/{id}/tables/{table}` | Get Employee Table Data |  | 200 (compensation rows stripped to ids) |
| POST | `/api/v1/employees/{id}/tables/{table}` | Create Table Row (v1) **(deprecated)** |  |  |
| DELETE | `/api/v1/employees/{id}/tables/{table}/{rowId}` | Delete Employee Table Row |  |  |
| POST | `/api/v1/employees/{id}/tables/{table}/{rowId}` | Update Table Row (v1) **(deprecated)** |  |  |
| POST | `/api/v1_1/employees/{id}/tables/{table}` | Create Table Row (v1.1) |  |  |
| POST | `/api/v1_1/employees/{id}/tables/{table}/{rowId}` | Update Table Row (v1.1) |  |  |

## Company Files

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| POST | `/api/v1/files` | Upload Company File |  |  |
| POST | `/api/v1/files/categories` | Create Company File Category |  |  |
| GET | `/api/v1/files/view` | Get Company Files and Categories |  |  |
| DELETE | `/api/v1/files/{fileId}` | Delete Company File |  |  |
| GET | `/api/v1/files/{fileId}` | Get Company File |  |  |
| POST | `/api/v1/files/{fileId}` | Update Company File |  |  |

## Employee Files

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| POST | `/api/v1/employees/files/categories` | Create Employee File Category |  |  |
| POST | `/api/v1/employees/{id}/files` | Upload Employee File |  |  |
| GET | `/api/v1/employees/{id}/files/view` | List Employee Files |  | 404 (no files) |
| DELETE | `/api/v1/employees/{id}/files/{fileId}` | Delete Employee File |  |  |
| GET | `/api/v1/employees/{id}/files/{fileId}` | Get Employee File |  |  |
| POST | `/api/v1/employees/{id}/files/{fileId}` | Update Employee File |  |  |

## Pay Grades & Bands

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/pay-grades-and-bands` | Get Published Levels and Bands |  |  |
| POST | `/api/v1/pay-grades-and-bands/import` | Upload Levels and Bands CSV |  |  |
| GET | `/api/v1/pay-grades-and-bands/job-titles` | Get Job Titles and Level Assignments |  |  |
| PUT | `/api/v1/pay-grades-and-bands/job-titles` | Replace Job Title Level Assignments |  |  |
| GET | `/api/v1/pay-grades-and-bands/job-titles-with-employees` | List Job Titles with Employees |  |  |
| GET | `/api/v1/pay-grades-and-bands/levels` | List Compensation Level Groups and Levels |  |  |
| PUT | `/api/v1/pay-grades-and-bands/levels` | Update Compensation Level Groups and Levels |  |  |
| DELETE | `/api/v1/pay-grades-and-bands/levels/{segment}` | Delete Compensation Level Groups or Level |  |  |
| GET | `/api/v1/pay-grades-and-bands/pay-bands` | Get Pay Bands |  |  |
| PUT | `/api/v1/pay-grades-and-bands/pay-bands` | Update Pay Bands |  |  |
| POST | `/api/v1/pay-grades-and-bands/publish` | Publish Draft Compensation Level Groups |  |  |
| GET | `/api/v1/pay-grades-and-bands/review` | Get Levels and Bands Review |  |  |
| GET | `/api/v1/pay-grades-and-bands/status` | Get Levels and Bands Status |  |  |
| GET | `/api/v1/pay-grades-and-bands/status-counts` | Get Compensation Level Group Status Counts |  |  |

## Goals

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/performance/employees/{employeeId}/goals` | List Goals | filter |  |
| POST | `/api/v1/performance/employees/{employeeId}/goals` | Create Goal |  |  |
| GET | `/api/v1/performance/employees/{employeeId}/goals/aggregate` | Get Goals Aggregate (v1) **(deprecated)** | filter |  |
| GET | `/api/v1/performance/employees/{employeeId}/goals/alignmentOptions` | Get Alignable Goal Options | goalId |  |
| GET | `/api/v1/performance/employees/{employeeId}/goals/canCreateGoals` | Get Goal Creation Permission |  |  |
| GET | `/api/v1/performance/employees/{employeeId}/goals/filters` | Get Goal Filters (v1) **(deprecated)** |  |  |
| GET | `/api/v1/performance/employees/{employeeId}/goals/shareOptions` | List Goal Sharing Options | search, limit |  |
| DELETE | `/api/v1/performance/employees/{employeeId}/goals/{goalId}` | Delete Goal |  |  |
| PUT | `/api/v1/performance/employees/{employeeId}/goals/{goalId}` | Update Goal (v1) **(deprecated)** |  |  |
| GET | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/aggregate` | Get Goal Aggregate |  |  |
| POST | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/close` | Close Goal |  |  |
| GET | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/comments` | List Goal Comments |  |  |
| POST | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/comments` | Create Goal Comment |  |  |
| DELETE | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/comments/{commentId}` | Delete Goal Comment |  |  |
| PUT | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/comments/{commentId}` | Update Goal Comment |  |  |
| PUT | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/milestones/{milestoneId}/progress` | Update Milestone Progress |  |  |
| PUT | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/progress` | Update Goal Progress |  |  |
| POST | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/reopen` | Reopen Goal |  |  |
| PUT | `/api/v1/performance/employees/{employeeId}/goals/{goalId}/sharedWith` | Update Goal Sharing |  |  |
| GET | `/api/v1_1/performance/employees/{employeeId}/goals/aggregate` | Get Goals Aggregate (v1.1) **(deprecated)** | filter |  |
| GET | `/api/v1_1/performance/employees/{employeeId}/goals/filters` | Get Goal Filters (v1.1) **(deprecated)** |  |  |
| PUT | `/api/v1_1/performance/employees/{employeeId}/goals/{goalId}` | Update Goal (v1.1) |  |  |
| GET | `/api/v1_2/performance/employees/{employeeId}/goals/aggregate` | Get Goals Aggregate (v1.2) | filter |  |
| GET | `/api/v1_2/performance/employees/{employeeId}/goals/filters` | Get Goal Filters (v1.2) |  |  |

## Hours

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| POST | `/api/v1/timetracking/add` | Create Hour Record |  |  |
| PUT | `/api/v1/timetracking/adjust` | Update Hour Record |  |  |
| DELETE | `/api/v1/timetracking/delete/{id}` | Delete Hour Record |  |  |
| POST | `/api/v1/timetracking/record` | Create or Update Hour Records |  |  |
| GET | `/api/v1/timetracking/record/{id}` | Get Time Tracking Record |  | 200 (empty record) |

## Total Rewards

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| DELETE | `/api/v1/compensation/total_rewards/custom_disclaimer` | Remove Total Rewards Custom Disclaimer |  |  |
| PUT | `/api/v1/compensation/total_rewards/custom_disclaimer` | Set Total Rewards Custom Disclaimer |  |  |
| DELETE | `/api/v1/compensation/total_rewards/employees` | Remove Employees from Total Rewards |  |  |
| POST | `/api/v1/compensation/total_rewards/employees` | Add Employees to Total Rewards |  |  |
| PUT | `/api/v1/compensation/total_rewards/onboarding/{stepName}` | Set Total Rewards Onboarding Step Status |  |  |
| GET | `/api/v1/compensation/total_rewards/{employeeId}` | Check Total Rewards Profile Availability |  |  |
| GET | `/api/v1/compensation/total_rewards/{employeeId}/printable` | Get Printable Total Rewards Statement | multiplier, year |  |
| GET | `/api/v1/compensation/total_rewards/{employeeId}/statement` | Get Total Rewards Statement |  |  |

## Account Information

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/meta/bank-holidays` | List Bank Holidays | year |  |
| GET | `/api/v1/meta/company` | Get company properties |  | 200 |
| GET | `/api/v1/meta/countries/options` | Get Countries | isoCode |  |
| GET | `/api/v1/meta/countries/{id}` | Get Country by ID |  |  |
| GET | `/api/v1/meta/currency-conversions` | Get Currency Conversion Rates | baseCurrency |  |
| GET | `/api/v1/meta/currency/types` | Get all currency types |  |  |
| GET | `/api/v1/meta/industries` | List Industries |  |  |
| GET | `/api/v1/meta/provinces` | Get All Provinces |  |  |
| GET | `/api/v1/meta/provinces/{countryId}` | List states and provinces for a country by Country ID |  |  |
| GET | `/api/v1/meta/timezones` | List timezones | pageSize, page, sort, select, filter |  |
| GET | `/api/v1/meta/timezones/by-zip/{zip}` | Get timezone by ZIP code |  |  |
| GET | `/api/v1/meta/timezones/{id}` | Get timezone by ID |  |  |
| GET | `/api/v1/meta/users` | List Users | status | 403 |

## Locations

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/hris/org/locations` | List job locations | pageSize, page, sort, select, filter, expand |  |
| POST | `/api/v1/hris/org/locations` | Create a job location |  |  |
| DELETE | `/api/v1/hris/org/locations/{id}` | Delete a job location |  |  |
| GET | `/api/v1/hris/org/locations/{id}` | Get a job location | expand |  |
| PUT | `/api/v1/hris/org/locations/{id}` | Update a job location |  |  |

## Field Metadata

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/meta/fields` | List Fields |  | 200 |
| GET | `/api/v1/meta/lists` | List List Fields | format | 403 |
| PUT | `/api/v1/meta/lists/{listFieldId}` | Update List Field Values | format |  |
| GET | `/api/v1/meta/tables` | List Tabular Fields |  | 200 |

## Change Tracking

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/employees/changed` | Get Changed Employee IDs | since, type | 200 |
| GET | `/api/v1/employees/changed/tables/{table}` | Get Changed Employee Table Data | since | 200 |

## Photos

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| POST | `/api/v1/employees/{employeeId}/photo` | Upload Employee Photo |  |  |
| GET | `/api/v1/employees/{employeeId}/photo/{size}` | Get Employee Photo | width, height | 200 |

## Reports

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| POST | `/api/v1/reports/custom` | Request Custom Report **(deprecated)** | format, onlyCurrent | 200 (deprecated) |
| GET | `/api/v1/reports/{id}` | Get Company Report **(deprecated)** | format, fd, onlyCurrent | 404 for report ids from /custom-reports |

## Login

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| POST | `/api/v1/login` | Login **(deprecated)** | format |  |

## Training

| Method | Path | Summary | Query params | InfoWest key |
|---|---|---|---|---|
| GET | `/api/v1/training/category` | List Training Categories |  |  |
| POST | `/api/v1/training/category` | Create Training Category |  |  |
| DELETE | `/api/v1/training/category/{trainingCategoryId}` | Delete Training Category |  |  |
| PUT | `/api/v1/training/category/{trainingCategoryId}` | Update Training Category |  |  |
| GET | `/api/v1/training/record/employee/{employeeId}` | List Employee Training Records | type |  |
| POST | `/api/v1/training/record/employee/{employeeId}` | Create Employee Training Record |  |  |
| DELETE | `/api/v1/training/record/{employeeTrainingRecordId}` | Delete Employee Training Record |  |  |
| PUT | `/api/v1/training/record/{employeeTrainingRecordId}` | Update Employee Training Record |  |  |
| GET | `/api/v1/training/type` | List Training Types |  |  |
| POST | `/api/v1/training/type` | Create Training Type |  |  |
| DELETE | `/api/v1/training/type/{trainingTypeId}` | Delete Training Type |  |  |
| PUT | `/api/v1/training/type/{trainingTypeId}` | Update Training Type |  |  |
