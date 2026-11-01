# Sonar Scheduling - Technician Availability, Jobs, Geofences

Scheduling-domain queries and the `createJob` mutation. These entities power "when can a tech come out?" flows: availabilities, time-offs, blockers, geofences, and Sonar's own availability calculator.

---

## Entity model (how Sonar scheduling fits together)

| Entity | What it is |
|---|---|
| `users` | Technicians (filter by `role_id` whitelist + `enabled: true`) |
| `schedule_availabilities` | Recurring weekly availability windows, each optionally bound to a `geofence` |
| `schedule_availability_day_times` | Per-day windows within an availability (`day`, `all_day`, `start_time`, `end_time`) |
| `schedule_addresses` | A tech's start/end locations (name, lat/lon) for drive-time math |
| `schedule_time_offs` | One-off PTO ranges (`start_datetime`/`end_datetime`, linked `users`) |
| `schedule_blockers` | Recurring unavailability (`start_date`, `repetitions`, `weeks_between_repetitions`, day-times) |
| `geofences` | Service-area polygons: `polygons.entities.vertexes.entities.{latitude,longitude}` |
| `job_available_times` | Sonar-computed open slots for a job + user set — use this instead of reimplementing the calendar math when possible |

---

## Get Technicians (role filter + exclusions + geofences)

```graphql
{
  users(search: {
    string_fields: [
      { attribute: "name", partial_matching: true, match: false, search_value: "NOSCHED" }
      { attribute: "name", partial_matching: true, match: false, search_value: "NEWHIRE" }
    ]
    integer_fields: [{ attribute: "role_id", operator: EQ, search_value: 24 }]
    boolean_fields: [{ attribute: "enabled", search_value: true }]
  }) {
    entities {
      id name role_id
      role { name }
      schedule_availabilities {
        entities {
          geofence {
            name
            polygons { entities { vertexes { entities { latitude longitude } } } }
          }
        }
      }
      schedule_addresses { entities { name latitude longitude } }
    }
  }
}
```

### Notes

- **Variable-wrapped filters must always be supplied.** This file's queries use `search: [$search]` / `reverse_relation_filters: [$rrf]` / `sorter: [$sort]` with a single-object variable. Leaving that variable unset or null fails the whole query with "An unexpected error occurred, and has been reported to Sonar support." To make a filter optional, declare the list type instead (`$search: [Search]`, `search: $search`), which accepts null. Don't pass an empty `reverse_relation_filters: []` either: on `jobs` and `users` it silently returns zero rows (verified 2026-10-01).
- `match: false` + `partial_matching: true` EXCLUDES the substring (drops sidelined techs).
- Repeat the `role_id` integer_fields entry per whitelisted role (entries within one array are ORed for the same attribute).
- Convention for self-schedulable techs: mark eligibility with a token in the Sonar user name (e.g. `|selfschedule|`, `|selfschedule|fiber`, `|selfschedule|wireless`) and filter client-side after fetch.

---

## Get Sonar-Computed Available Slots (`job_available_times`)

Let Sonar do the availability math for an EXISTING job:

```graphql
query($job_id: Int64Bit!, $user_ids: [Int64Bit], $start_datetime: Datetime!, $end_datetime: Datetime!) {
  job_available_times(job_id: $job_id, user_ids: $user_ids, start_datetime: $start_datetime, end_datetime: $end_datetime) {
    available_times { start_datetime }
  }
}
```

### Response Path

```
data.job_available_times[].available_times[].{start_datetime,end_datetime}
```

It returns a list of `JobAvailableTimes` (`user_ids` + `available_times`, each a `DateTimeRange`); select `user_ids` to see which techs a window belongs to, and pass `require_all_users: true` for multi-tech jobs. Times come back as `2026-10-05T06:00:00.000000Z` (microseconds + `Z`), not the `+00:00` form job fields use, so parse both. An empty `available_times` usually means no availability lists the job's type (below).

### Notes

- Requires a job to already exist (create first, then offer reschedule slots). For pre-sale slot pickers where no job exists yet, you'll need to compute availability yourself from `schedule_availabilities` minus `schedule_time_offs`, `schedule_blockers`, and existing jobs (see below).
- `Datetime!` variables, ISO format.

---

## Get Jobs for Specific Technicians (reverse relation filter + sorter)

```graphql
query getuserjobs($search: Search, $rrf: ReverseRelationFilter, $sort: Sorter) {
  jobs(search: [$search], reverse_relation_filters: [$rrf], paginator: { page: 1, records_per_page: 1000 }, sorter: [$sort]) {
    entities {
      id complete scheduled_datetime length_in_minutes
      jobbable {
        ... on Account {
          name
          addresses { entities { type latitude longitude subdivision } }
        }
      }
      users {
        entities {
          id name
          schedule_addresses { entities { name latitude longitude } }
        }
      }
    }
  }
}
```

Variables:

```json
{
  "search": { "boolean_fields": [{ "attribute": "complete", "search_value": false }] },
  "rrf": { "relation": "users", "search": [{ "integer_fields": [{ "attribute": "id", "operator": "EQ", "search_value": 42 }] }] },
  "sort": { "attribute": "scheduled_datetime", "direction": "ASC" }
}
```

For ALL upcoming jobs (dispatch board), remove `$rrf: ReverseRelationFilter` and `reverse_relation_filters: [$rrf],` from the query, and pass:

```json
{
  "search": { "datetime_fields": [{ "attribute": "scheduled_datetime", "operator": "GT", "search_value": "<now, ISO 8601>" }] },
  "sort": { "attribute": "scheduled_datetime", "direction": "ASC" }
}
```

Omitting only the `rrf` variable while the query still has `reverse_relation_filters: [$rrf]` fails with Sonar's generic "An unexpected error occurred" (2026-12-09). In variables the operator is a quoted string (`"GT"`); written inline in the query it must be the bare enum (`operator: GT`), since a quoted `"GT"` there is rejected with `requires type RangeOperator!`.

---

## Get Time-Offs + Blockers (multi-root query)

One request, two root connections:

```graphql
query($usersearch: Search, $rrf: ReverseRelationFilter) {
  schedule_time_offs(reverse_relation_filters: [$rrf]) {
    entities {
      name start_datetime end_datetime
      users { entities { id name } }
    }
  }
  users(search: [$usersearch], paginator: { page: 1, records_per_page: 1000 }) {
    entities {
      id name
      schedule_blockers {
        entities {
          id name start_date repetitions weeks_between_repetitions
          schedule_blocker_day_times { entities { day start_time end_time } }
        }
      }
    }
  }
}
```

`rrf` filters time-offs by user; `usersearch` is `integer_fields` on the same user IDs.

---

## Get Availabilities

```graphql
query($usersearch: Search, $rrf: ReverseRelationFilter) {
  schedule_availabilities(reverse_relation_filters: [$rrf]) {
    entities {
      name available
      users(search: [$usersearch]) { entities { id name } }
      schedule_availability_day_times { entities { day all_day start_time end_time } }
    }
  }
}
```

Note `available` can be false (an availability record that marks UNavailability). Combine availabilities − time-offs − blockers − existing jobs to compute open slots.

**Availabilities are bound to job types** (`schedule_availabilities { job_types { entities { id } } }`). A tech with an all-day availability still has zero slots, and `createJob` returns "There is no availability for this job.", for any job type that availability doesn't list. Check this first when no-availability errors look wrong.

---

## Jobs Board (dispatcher / week view / jobs table)

All jobs in a window with type, techs, outcome, and check-in state: the data behind the Dispatcher View, Week View, and the Jobs Table's per-type weekly counts.

```graphql
query($from: Datetime!, $to: Datetime!, $page: Int!) {
  jobs(
    search: [{ datetime_fields: [
      { attribute: "scheduled_datetime", search_value: $from, operator: GTE }
      { attribute: "scheduled_datetime", search_value: $to, operator: LT }
    ] }]
    sorter: [{ attribute: "scheduled_datetime", direction: ASC }]
    paginator: { page: $page, records_per_page: 500 }
  ) {
    page_info { page total_pages total_count }
    entities {
      id scheduled_datetime length_in_minutes complete completed_successfully completion_datetime
      job_type { id name }
      users { entities { id name } }
      jobbable_type jobbable_id
      jobbable { ... on Account { name } ... on NetworkSite { name } }
      address { line1 city latitude longitude }
      job_check_ins { entities { user_id check_in_datetime check_out_datetime } }
    }
  }
}
```

### Variables

```json
{
  "from": "2026-09-28T00:00:00-06:00",
  "to": "2026-10-05T00:00:00-06:00",
  "page": 1
}
```

### Reading the result

- **Times come back in UTC** (`2026-10-29T15:00:00+00:00`), and the GUI shows them in the tenant zone (that job displays as 9:00 AM MDT). Convert before display, and send explicit offsets in filters and mutations rather than bare `YYYY-MM-DD HH:MM:SS` strings.
- **Outcome**: `complete: false` = not done yet; `complete: true` + `completed_successfully: true` = succeeded; `complete: true` + `completed_successfully: false` = failed. The Jobs Table's grey / green / red counts per job type and weekday are exactly these three buckets, so group client-side by `job_type.id` and the local weekday of `scheduled_datetime`.
- **"Checked In"** on the dispatcher board = a `job_check_ins` row with `check_in_datetime` set and `check_out_datetime` null.
- `address` is the job's service location (lat/lon for the map); `jobbable` is the owning Account or NetworkSite.
- A busy week is ~150 to 200 jobs; 500/page keeps it to one request.

---

## Get Job Types

150 job types exist; about half are disabled legacy types (AWI, DOCSIS, "OLD"). Filter `enabled: true` for pickers.

```graphql
query {
  job_types(enabled: true, paginator: { page: 1, records_per_page: 200 }) {
    entities {
      id name default_length_in_minutes color
      action_on_completion action_on_failure
      account_status_completion { id name }
      account_status_failure { id name }
      ticket_status_on_completion ticket_status_on_failure
    }
  }
}
```

`action_on_completion` / `account_status_completion` and the `_failure` twins are what completing a job does to the account (e.g. an install that activates the account): check them before automating `completeJob`.

---

## Get Geofences

```graphql
query {
  geofences {
    entities {
      id name applications
      polygons { entities { vertexes { entities { latitude longitude } } } }
      schedule_availabilities { entities { id name users { entities { id name } } } }
    }
  }
}
```

Requires `READ_GEOFENCE` on the token's role. Without it this root query fails with the standard permissions error, while a nested `schedule_availabilities { geofence }` selection quietly returns nothing, so a technician query can look fine and still have no geofence data.

---

## Create Job (mutation, with error → HTTP mapping)

```graphql
mutation makejob($job: CreateJobMutationInput) {
  createJob(input: $job) {
    id
    users { entities { id } }
  }
}
```

Variables:

```json
{
  "job": {
    "job_type_id": 12,
    "scheduled_datetime": "2026-07-10T15:00:00-06:00",
    "user_ids": [42],
    "jobbable_type": "Account",
    "jobbable_id": 1234,
    "note": { "message": "Customer prefers afternoon", "priority": "STICKY" }
  }
}
```

### Key points

- `note` attaches a note at creation; priority is `NORMAL`, `STICKY` (pinned), or `STICKY_WITH_CONFIRMATION`.
- `jobbable_type`/`jobbable_id` is polymorphic (Account, NetworkSite, ...).
- **The job type decides what completion does to the account.** Job types can set `disconnects_account`, `account_status_id_completion` or `account_status_id_failure`; on 2026-10-28, 19 of IW's 72 enabled job types did (the installs and transfers) and 7 of FFH's 14. Read those fields on `job_types` before letting an automation create jobs, and allowlist the types it may use.

### Error mapping (Sonar's messages are worth branching on)

Sonar returns these as 200 + `errors[]` — inspect `errors[].message` and `errors[].validation`:

| Sonar error | Meaning | Suggested HTTP mapping |
|---|---|---|
| `This overlaps another job with ID "142."` (prefix match; the ID and a period sit inside the quotes) | Timeslot conflict for that user | 409 |
| `There is no availability for this job.` | Outside the user's availability windows | 422 |
| `validation.jobbable_type` "entity ... does not exist" | Bad account ID | 404 |
| `validation['user_ids.0']` invalid | Bad user ID | 404 |
| `validation.job_type_id` invalid | Bad job type | 404 |
| `validation.scheduled_datetime` "cannot schedule this job without providing user IDs" | Time given without techs | 422 |

All rows verified on dev 2026-10-02. A job with neither `scheduled_datetime` nor `user_ids` is accepted (an unscheduled job for dispatch to place later).

Always check for `errors[]` in the response body even on HTTP 200 — regex-match `errors?.[0]?.message` against known patterns and translate to a structured error rather than treating any 200 as success (see SKILL.md → Silent 200 with errors[]).

---

## Related job mutations (see mutations-operations.md)

`updateJob` (reschedule), `completeJob` (completion status/notes). The Sonar webhook events `job.created` / `job.updated` fire on all of these — a job-status webhook consumer should key on `body.object_id` (equal to `body.current.id`; job payloads have no `job_id` field) and gate on a whitelist of `body.current.job_type_id`. Diff `current` vs `original` to tell the two common updates apart (500-event sample, 2026-10): a reschedule changes only `scheduled_datetime` (~60%); a completion flips `complete`, `completed_successfully`, `completed_by_user_id`, `completion_datetime` (plus `completion_notes` when entered) in one event (~38%). To react to technician check-ins, subscribe to `JobCheckIn` `CREATED` rather than filtering `job.updated`.

**Webhook tester quirk**: Sonar's webhook "test" button issues a GET against your endpoint even when events arrive as POST — don't 405 the GET or the test fails.

---

## See Also

- [SKILL.md](../SKILL.md) - Core patterns, silent-200 error handling
- [search-patterns.md](search-patterns.md) - reverse_relation_filters, boolean_fields, sorters
- [queries-operations.md](queries-operations.md) - Get Job Info, Search Jobs by Date, job types
- [mutations-operations.md](mutations-operations.md) - Update Job, Complete Job
