## Date filters

Date filters help you query records using either relative time periods, such as the current month or prior year, or explicit calendar date ranges.

### Relative date filters

Relative date filters let you filter by dynamic date periods without hard-coding calendar dates. These values are resolved at runtime by the query service and are useful for periods, such as the current month, prior quarter, or prior year. Relative date filters are evaluated against the current date unless you set the [asOfDate](#asofdate) filter parameter.

Supported relative date values are:

* `today`
* `yesterday`
* `currentWeek`
* `lastWeek`
* `currentMonth`
* `priorMonth`
* `currentQuarter`
* `priorQuarter`
* `currentYear`
* `priorYear`

This example retrieves `journal-entry` objects, where the `postingDate` is in the `currentQuarter`:

```
{
    "object": "general-ledger/journal-entry",
    "fields": [
        "id",
        "key",
        "postingDate",
        "description",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "postingDate": "currentQuarter"
            }
        }
    ]
}
```

The response returns `journal-entry` objects, where the `postingDate` is in the `currentQuarter`, evaluated relative to the current date at runtime. Therefore the returned `postingDate` values will vary depending on the current date:

```
{
    "ia::result": [
        {
            "id": "30368",
            "key": "30368",
            "postingDate": "2026-01-31",
            "description": "Monthly close entry (first month of quarter)",
            "href": "/objects/general-ledger/journal-entry/30368"
        },
        {
            "id": "30371",
            "key": "30371",
            "postingDate": "2026-02-28",
            "description": "Monthly close entry (second month of quarter)",
            "href": "/objects/general-ledger/journal-entry/30371"
        },
        {
            "id": "30373",
            "key": "30373",
            "postingDate": "2026-03-31",
            "description": "Monthly close entry (third month of quarter)",
            "href": "/objects/general-ledger/journal-entry/30373"
        }
    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Date range filters

The `filters` array can be applied to a query request to list results between two dates using the `$between` operator in a filter condition.

This query retrieves order entry document lines and applies a filter based on the due date field from the related document header, returning only lines within the specified date range:

```
{
    "object": "order-entry/document-line",
    "fields": [
        "key",
        "id",
        "documentHeader.documentType",
        "documentHeader.customer.id",
        "documentHeader.documentNumber",
        "href"
    ],
    "filters": [
    {
        "$between": {
            "documentHeader.dueDate": ["2026-01-01", "2026-01-30"]
        }
    }
    ]
}
```

The response returns the order entry `document-line` objects, with associated `documentType`, `customer.id`, and `documentNumber` for the associated contract invoices.

```
{
    "ia::result": [
        {
            "key": "527",
            "id": "527",
            "documentHeader.documentType": "Contract Invoice",
            "documentHeader.customer.id": "001",
            "documentHeader.documentNumber": "CONIN#234",
            "href": "/objects/order-entry/document-line::Contract%20Invoice/527"
        },
        {
            "key": "528",
            "id": "528",
            "documentHeader.documentType": "Contract Invoice",
            "documentHeader.customer.id": "001",
            "documentHeader.documentNumber": "CONIN#235",
            "href": "/objects/order-entry/document-line::Contract%20Invoice/528"
        },
        {
            "key": "598",
            "id": "598",
            "documentHeader.documentType": "Contract Invoice",
            "documentHeader.customer.id": "001",
            "documentHeader.documentNumber": "CONIN#250",
            "href": "/objects/order-entry/document-line::Contract%20Invoice/598"
        }
    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

## Multiple filter conditions

The `filters` array can also be used to define multiple filter conditions in a query request. Each condition in the array represents a discrete logical statement. You can reference these conditions in a filter expression using **1-based** array indexing to construct complex logic using the `and` and `or` operators.

The example below returns only active locations whose `parent` location is `CA` (California):

```
{
    "object": "company-config/location",
    "fields": [
        "id",
        "name",
        "status",
        "parent.id",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "status": "active"
            }
        },
        {
            "$eq": {
                "parent.id": "CA"
            }
        }
    ]
}
```

The response returns all `location` objects where the `status` is `active`, and the `parent` location is `CA` (California):

```
{
    "ia::result": [
        {
            "id": "LAS",
            "name": "Los Angeles",
            "status": "active",
            "parent.id": "CA",
            "href": "/objects/company-config/location/60"
        },
        {
            "id": "SDI",
            "name": "San Diego",
            "status": "active",
            "parent.id": "CA",
            "href": "/objects/company-config/location/61"
        }
    ],
    "ia::meta": {
        "totalCount": 2,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

## Filter expressions

Use the `filterExpression` element to define how filter conditions are combined. This allows you to apply logical operators (`and`, `or`) to the filters array.

The query request below returns locations either in `AZ` (Arizona) `or` in `CA` (California):

```
{
    "object": "company-config/location",
    "fields": [
        "id",
        "name",
        "parent.id",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "parent.id": "AZ"
            }
        },
        {
            "$eq": {
                "parent.id": "CA"
            }
        }
    ],
    "filterExpression": "or"
}
```

The response returns `location` objects based in either `AZ` (Arizona) or `CA` (California):

```
{
    "ia::result": [
        {
            "id": "MES",
            "name": "Mesa",
            "parent.id": "AZ",
            "href": "/objects/company-config/location/73"
        },
        {
            "id": "PHO",
            "name": "Phoenix",
            "parent.id": "AZ",
            "href": "/objects/company-config/location/74"
        },
        {
            "id": "LAS",
            "name": "Los Angeles",
            "parent.id": "CA",
            "href": "/objects/company-config/location/60"
        },
        {
            "id": "SDI",
            "name": "San Diego",
            "parent.id": "CA",
            "href": "/objects/company-config/location/61"
        },
        {
            "id": "SFO",
            "name": "San Francisco",
            "parent.id": "CA",
            "href": "/objects/company-config/location/62"
        }
    ],
    "ia::meta": {
        "totalCount": 5,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

The `filterExpression` element also uses **1-based** indexing of the `filters` array, parentheses, and logical operators to group conditions, for example, `(1 and 2) or 3`. By default, conditions are combined using `and`, so this does not need to be specified explicitly. All logical operators must be written in lowercase.

The example below returns locations in Arizona whose start date is the current year or any locations in California:

```
{
    "object": "company-config/location",
    "fields": [
        "key",
        "id",
        "name",
        "parent.id",
        "startDate",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "startDate": "currentYear"
            }
        },
        {
            "$eq": {
                "parent.id": "AZ"
            }
        },
        {
            "$eq": {
                "parent.id": "CA"
            }
        }
    ],
    "filterExpression": "(1 and 2) or 3"
}
```

The response returns `location` objects in `AZ` (Arizona) whose `startDate` is the `currentYear` or any `location` objects in `CA` (California):

```
{
    "ia::result": [
        {
            "key": "60",
            "id": "LAS",
            "name": "Los Angeles",
            "parent.id": "CA",
            "startDate": null,
            "href": "/objects/company-config/location/60"
        },
        {
            "key": "61",
            "id": "SDI",
            "name": "San Diego",
            "parent.id": "CA",
            "startDate": null,
            "href": "/objects/company-config/location/61"
        },
        {
            "key": "74",
            "id": "PHO",
            "name": "Phoenix",
            "parent.id": "AZ",
            "startDate": "2026-01-25",
            "href": "/objects/company-config/location/74"
        }
    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

## Filter parameters

Filter parameters do not have to be included in a query. They modify the behavior of the query, rather than specifying data-matching conditions like standard filters.

The `caseSensitiveComparison`, `includePrivate`, and `asOfDate` filter parameters may be specified in the `filterParameters` section. When filter parameters are used with a view execution, the query service overrides the corresponding `filterParameters` section in an existing view or adds a `filterParameters` section, if not already present.

### asOfDate

The `asOfDate` filter parameter sets the anchor date used to evaluate [relative date filters](#relative-date-filters). Use it when you want a query that contains relative date values to run as if it were executed on a specific date.

If the `asOfDate` is not provided, relative date filters are evaluated against the current date.

This example retrieves primary contact details for employees whose start date is in the `currentMonth`:

```
{
    "object": "company-config/employee",
    "fields": [
        "primaryContact.lastName",
        "primaryContact.firstName",
        "primaryContact.id",
        "startDate",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "startDate": "currentMonth"
            }
        }
    ]
}
```

The response returns the primary contact details in the `employee` objects, where the `currentMonth` is evaluated relative to the current date at runtime. Therefore the returned `startDate` values will vary depending on the current date:

```
{
    "ia::result": [
        {
            "primaryContact.lastName": "Reyes",
            "primaryContact.firstName": "Anthony C.",
            "primaryContact.id": "Reyes",
            "startDate": "2026-04-08",
            "href": "/objects/company-config/employee/29"
        },
        {
            "primaryContact.lastName": "Reser",
            "primaryContact.firstName": "Wanda E.",
            "primaryContact.id": "Reser",
            "startDate": "2026-04-15",
            "href": "/objects/company-config/employee/1"
        },
        {
            "primaryContact.lastName": "Smith",
            "primaryContact.firstName": "John",
            "primaryContact.id": "Smith, John",
            "startDate": "2026-04-16",
            "href": "/objects/company-config/employee/43"
        }
    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

If the `asOfDate` is provided, relative date filters are evaluated against the date provided.

This example retrieves primary contact details for employees whose start date is in the `currentMonth`, where the `asOfDate` is set to `2026-01-31`:

```
{
    "object": "company-config/employee",
    "fields": [
        "primaryContact.lastName",
        "primaryContact.firstName",
        "primaryContact.id",
        "startDate",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "startDate": "currentMonth"
            }
        }
    ],
    "filterParameters": {
        "asOfDate": "2026-01-31"
  }
}
```

The response returns the primary contact details in the `employee` objects, where the `currentMonth` is evaluated as January 2026, based on the `asOfDate` of `2026-01-31`:

```
{
    "ia::result": [
        {
            "primaryContact.lastName": "Scott",
            "primaryContact.firstName": "Jason",
            "primaryContact.id": "Scott, Jason",
            "startDate": "2026-01-06",
            "href": "/objects/company-config/employee/679"
        },
        {
            "primaryContact.lastName": "Wells",
            "primaryContact.firstName": "Michael",
            "primaryContact.id": "Wells, Michael",
            "startDate": "2026-01-25",
            "href": "/objects/company-config/employee/178"
        },
        {
            "primaryContact.lastName": "Jones",
            "primaryContact.firstName": "Arun",
            "primaryContact.id": "Jones, Arun",
            "startDate": "2026-01-31",
            "href": "/objects/company-config/employee/431"
        }
    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### caseSensitiveComparison

The `caseSensitiveComparison` filter parameter ensures that letter casing is evaluated in a query request. This filter parameter is `true` by default, meaning that only exact matches in letter casing will be returned. To extend a query to include matches regardless of case, set this parameter to `false`.

The following example retrieves employees with Salaries as their earning type, and includes matches regardless of case, for example Salaries, salaries, and SALARIES:

```
{
    "object": "company-config/employee",
    "fields": [
        "key",
        "id",
        "earningType.id",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "earningType.id": "Salaries"
            }
        }
    ],
  "filterParameters": {
      "caseSensitiveComparison": false
  }
}
```

The response returns `employee` objects where the `earningType.id` matches regardless of case, Salaries, salaries, and SALARIES:

```
{
    "ia::result": [
        {
            "key": "13",
            "id": "EM M",
            "name": "Aaron",
            "earningType.id": "Salaries",
            "href": "/objects/company-config/employee/13"
        },
        {
            "key": "31",
            "id": "23",
            "name": "Jurasek",
            "earningType.id": "salaries",
            "href": "/objects/company-config/employee/31"
        },
        {
            "key": "42",
            "id": "001",
            "name": "Kim, Gabriel",
            "earningType.id": "SALARIES",
            "href": "/objects/company-config/employee/42"
        }
    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### includePrivate

The `includePrivate` filter parameter lets you access private objects from other entities in the query (`false` by default). It is only available at the top company level and respects user permissions. See [Include private records from other entities in a list](https://www.intacct.com/ia/docs/en_US/help_action/Intacct_basics/Lists/include-private-records-from-other-entities.htm) for more information.

This example includes all journal entries where there is a value in the entity identifier, across all entities:

```
{
    "object": "general-ledger/journal-entry",
    "fields": [
        "key",
        "id",
        "entity.id",
        "entity.name",
        "glJournal.id",
        "href"
    ],
    "filters": [
        {
            "$ne": {
                "entity.id": null
            }
        }
        ],
    "filterParameters": {
        "includePrivate": true
    }
}
```

The response returns `journal-entry` objects in different entities, where the `entity.id` is not equal to `null`.

```
{
    "ia::result": [
        {
            "key": "12300",
            "id": "12300",
            "entity.id": "1",
            "entity.name": "United States of America",
            "glJournal.id": "APJ",
            "href": "/objects/general-ledger/journal-entry/12300"
        },
        {
            "key": "5735",
            "id": "5735",
            "entity.id": "2",
            "entity.name": "India",
            "glJournal.id": "ASC606REVREC",
            "href": "/objects/general-ledger/journal-entry/5735"
        },
        {
            "key": "5736",
            "id": "5736",
            "entity.id": "3",
            "entity.name": "United Kingdom",
            "glJournal.id": "OpDBB",
            "href": "/objects/general-ledger/journal-entry/5736"
        }
    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

