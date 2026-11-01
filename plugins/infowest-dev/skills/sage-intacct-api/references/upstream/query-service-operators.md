## Query filters

The `filters` array defines filter conditions that can be applied to a query request. Using the `filters` array, you can apply a single filter condition to a query request by specifying the target field, an operator, and a corresponding value.

You can also use `null` as a filter condition to identify records where a field has no value. This is useful when you need to locate incomplete data or fields that have not been populated.

### Supported operators

The following operators can be used in query filters:

| Operator         | Reference                                             | Description                                                                                |
| ---------------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| `$eq`            | [equal to](#equal-to)                                 | Returns records where the values exactly match the specified value.                        |
| `$ne`            | [not equal to](#not-equal-to)                         | Returns records where the values differ from the specified value.                          |
| `$lt`            | [less than](#less-than)                               | Returns records where the values are smaller than the specified value.                     |
| `$lte`           | [less than or equal to](#less-than-or-equal-to)       | Returns records where the values are smaller than or exactly equal to the specified value. |
| `$gt`            | [greater than](#greater-than)                         | Returns records where the values are greater than the specified value.                     |
| `$gte`           | [greater than or equal to](#greater-than-or-equal-to) | Returns records where the values are greater than or exactly equal to the specified value. |
| `$in`            | [in array](#in-array)                                 | Returns records where the values are contained within the specified array.                 |
| `$notIn`         | [not in array](#not-in-array)                         | Returns records where the values are not contained within the specified array.             |
| `$between`       | [between](#between)                                   | Returns records where the values fall between the two specified boundary values.           |
| `$notBetween`    | [not between](#not-between)                           | Returns records where the values fall outside the defined boundary range.                  |
| `$contains`      | [contains](#contains)                                 | Returns records where the values contain the specified string.                             |
| `$notContains`   | [not contains](#not-contains)                         | Returns records where the values do not contain the specified string.                      |
| `$startsWith`    | [starts with](#starts-with)                           | Returns records where the values start with the specified string.                          |
| `$notStartsWith` | [not starts with](#not-starts-with)                   | Returns records where the values do not start with the specified string.                   |
| `$endsWith`      | [ends with](#ends-with)                               | Returns records where the values end with the specified string.                            |
| `$notEndsWith`   | [not ends with](#not-ends-with)                       | Returns records where the values do not end with the specified string.                     |

### Equal to

Use the `$eq` operator to return results that are equal to the specified value.

In this example, the query request returns all locations whose `parent` location is equal to `CA` (California):

```
{
    "object": "company-config/location",
    "fields": [
        "id",
        "name",
        "status",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "parent.id": "CA"
            }
        }
    ]
}
```

The response returns all `location` objects where the `parent` location is `CA` (California):

```
{
    "ia::result": [
        {
            "id": "LAS",
            "name": "Los Angeles",
            "status": "active",
            "href": "/objects/company-config/location/60"
        },
        {
            "id": "SDI",
            "name": "San Diego",
            "status": "active",
            "href": "/objects/company-config/location/61"
        },
        {
            "id": "SFO",
            "name": "San Francisco",
            "status": "inactive",
            "href": "/objects/company-config/location/62"
        },
        {
            "id": "SNJ",
            "name": "San Jose",
            "status": "inactive",
            "href": "/objects/company-config/location/66"
        }
    ],
    "ia::meta": {
        "totalCount": 4,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

In the example below, the request identifies `customer-contact` records where the `customer.id` is a `null` value:

```
{
    "object": "accounts-receivable/customer-contact",
    "fields": [
        "id",
        "key",
        "customer.id"
    ],
    "filters": [
        {
            "$eq": {
                "customer.id": null
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `customer-contact` records where `customer.id` is equal to `null`:

```
{
    "ia::result": [
        {
            "id": "1",
            "key": "1",
            "customer.id": null
        },
        {
            "id": "2",
            "key": "2",
            "customer.id": null
        },
        {
            "id": "3",
            "key": "3",
            "customer.id": null
        },
        {
            "id": "4",
            "key": "4",
            "customer.id": null
        }
    ],
    "ia::meta": {
        "totalCount": 4,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Not equal to

Use the `$ne` operator to return results that are not equal to the specified value.

In this example, the query request uses the `$ne` operator in a filter condition to return only `vendor` objects that have a value in the `name` field:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "key",
        "name"
    ],
    "filters": [
        {
            "$ne": {
                "name": null
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `vendor` objects where the value in the `name` field is not equal to `null`:

```
{
    "ia::result": [
    {
        "id": "GK1047",
        "key": "1177",
        "name": "GK1047"
    },
    {
        "id": "GK1048",
        "key": "1178",
        "name": "GK1048"
    },
    {
        "id": "GK1049",
        "key": "1179",
        "name": "GK1049"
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

In the example below, the request identifies `customer-contact` records where the `customer.id` is not a `null` value:

```
{
    "object": "accounts-receivable/customer-contact",
    "fields": [
        "id",
        "key",
        "customer.id"
    ],
    "filters": [
        {
            "$ne": {
                "customer.id": null
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `customer-contact` records where `customer.id` is not equal to `null`:

```
{
    "ia::result": [
        {
            "id": "152",
            "key": "152",
            "customer.id": "Green Energy Solutions Inc"
        },
        {
            "id": "153",
            "key": "153",
            "customer.id": "HarborView Consulting Group"
        },
        {
            "id": "165",
            "key": "165",
            "customer.id": "NorthStar Manufacturing"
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

### Less than

Use the `$lt` operator to return results that are less than the specified value.

In this example, the query request returns every `bill` whose `totalTxnAmountDue` is less than `5.00`:

```
{
    "object": "accounts-payable/bill",
        "fields": [
        "id",
        "totalTxnAmountDue",
        "href"
    ],
    "filters": [
        {
            "$lt": {
                "totalTxnAmountDue": "5.00"
            }
        }
    ]
}
```

The response returns all `bill` records where `totalTxnAmountDue` is less than `5.00`:

```
{
   "ia::result": [
      {
         "id": "1037",
         "totalTxnAmountDue": "1.23",
         "href": "/objects/accounts-payable/bill/1037"
      },
      {
         "id": "1221",
         "totalTxnAmountDue": "1.23",
         "href": "/objects/accounts-payable/bill/1221"
      },
      {
         "id": "1298",
         "totalTxnAmountDue": "1.23",
         "href": "/objects/accounts-payable/bill/1298"
      },
      {
         "id": "1124",
         "totalTxnAmountDue": "1.23",
         "href": "/objects/accounts-payable/bill/1124"
      }
   ],
   "ia::meta": {
      "totalCount": 4,
      "start": 1,
      "pageSize": 100,
      "next": null,
      "previous": null
   }
}
```

### Less than or equal to

Use the `$lte` operator to return results that are less than or equal to the specified value.

In this example, the query request returns every `bill` whose `dueDate` is on or before `2026-04-06`:

```
{
    "object": "accounts-payable/bill",
    "fields": [
        "id",
        "totalTxnAmountDue",
        "dueDate",
        "href"
    ],
    "filters": [
        {
            "$lte": {
                "dueDate": "2026-04-06"
            }
        }
    ]
}
```

The response returns all `bill` records where `dueDate` is on or before `2026-04-06`:

```
{
    "ia::result": [
        {
            "id": "815",
            "totalTxnAmountDue": "6600.00",
            "dueDate": "2026-01-31",
            "href": "/objects/accounts-payable/bill/815"
        },
        {
            "id": "817",
            "totalTxnAmountDue": "21100.00",
            "dueDate": "2026-03-08",
            "href": "/objects/accounts-payable/bill/817"
        },
        {
            "id": "1123",
            "totalTxnAmountDue": "5.00",
            "dueDate": "2026-01-31",
            "href": "/objects/accounts-payable/bill/1123"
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

### Greater than

Use the `$gt` operator to return results that are greater than the specified value.

In this example, the query request returns every `vendor` whose `totalDue` is greater than `500.00`:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "name",
        "totalDue",
        "href"
    ],
    "filters": [
        {
            "$gt": {
                "totalDue": "500.00"
            }
        }
    ]
}
```

The response returns all `vendor` records where `totalDue` is greater than `500.00`:

```
{
    "ia::result": [
        {
            "id": "1099 Int",
            "name": "1099 Int",
            "totalDue": "6841.15",
            "href": "/objects/accounts-payable/vendor/43"
        },
        {
            "id": "201",
            "name": "PG & E",
            "totalDue": "21200.00",
            "href": "/objects/accounts-payable/vendor/47"
        },
        {
            "id": "202",
            "name": "Pac Bell",
            "totalDue": "31320.00",
            "href": "/objects/accounts-payable/vendor/48"
        },
        {
            "id": "UTC testing",
            "name": "UTC testing",
            "totalDue": "1353.00",
            "href": "/objects/accounts-payable/vendor/99"
        }
    ],
    "ia::meta": {
        "totalCount": 4,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Greater than or equal to

Use the `$gte` operator to return results that are greater than or equal to the specified value.

In this example, the query request returns every `revenue-schedule-line` whose `approvedHours` are greater than or equal to `15`:

```
{
    "object": "contracts/revenue-schedule-line",
    "fields": [
        "id",
        "contractRevenueSchedule.id",
        "approvedHours",
        "href"
    ],
    "filters": [
        {
            "$gte": {
                "approvedHours": "15"
            }
        }
    ]
}
```

The response returns all `revenue-schedule-line` records where `approvedHours` are greater than or equal to `15`:

```
{
    "ia::result": [
        {
            "id": "101914",
            "contractRevenueSchedule.id": "9914",
            "approvedHours": "40",
            "href": "/objects/contracts/revenue-schedule-line/101914"
        },
        {
            "id": "3550",
            "contractRevenueSchedule.id": "511",
            "approvedHours": "15",
            "href": "/objects/contracts/revenue-schedule-line/3550"
        },
        {
            "id": "3553",
            "contractRevenueSchedule.id": "512",
            "approvedHours": "15",
            "href": "/objects/contracts/revenue-schedule-line/3553"
        },
        {
            "id": "3559",
            "contractRevenueSchedule.id": "511",
            "approvedHours": "15",
            "href": "/objects/contracts/revenue-schedule-line/3559"
        },
        {
            "id": "3561",
            "contractRevenueSchedule.id": "512",
            "approvedHours": "15",
            "href": "/objects/contracts/revenue-schedule-line/3561"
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

### In array

Use the `$in` operator to return results that are contained within the specified array.

In this example, the query request returns every `journal-entry` from the `GJ` and the `GAAP` general ledger journals:

```
{
    "object": "general-ledger/journal-entry",
    "fields": [
        "id",
        "key",
        "glJournal.id"
    ],
    "filters": [
        {
            "$in": {
                "glJournal.id": [
                    "GJ",
                    "GAAP"
                ]
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `journal-entry` records from the `GJ` and the `GAAP` general ledger journals:

```
{
    "ia::result": [
        {
            "id": "1",
            "key": "1",
            "glJournal.id": "GJ"
        },
        {
            "id": "2",
            "key": "2",
            "glJournal.id": "GJ"
        },
        {
            "id": "3",
            "key": "3",
            "glJournal.id": "GJ"
        },
        {
            "id": "487",
            "key": "487",
            "glJournal.id": "GAAP"
        },
        {
            "id": "488",
            "key": "488",
            "glJournal.id": "GAAP"
        },
        {
            "id": "489",
            "key": "489",
            "glJournal.id": "GAAP"
        }
    ],
    "ia::meta": {
        "totalCount": 6,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Not in array

Use the `$notIn` operator to return results that are not contained within the specified array.

In this example, the query request returns every `journal-entry` not in the `GJ` and the `GAAP` general ledger journals:

```
{
    "object": "general-ledger/journal-entry",
    "fields": [
        "id",
        "key",
        "glJournal.id"
    ],
    "filters": [
        {
            "$notIn": {
                "glJournal.id": [
                    "GJ",
                    "GAAP"
                ]
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `journal-entry` records not in the `GJ` and `GAAP` general ledger journals:

```
{
    "ia::result": [
        {
            "id": "533",
            "key": "533",
            "glJournal.id": "GJ1"
        },
        {
            "id": "534",
            "key": "534",
            "glJournal.id": "GJ1"
        },
        {
            "id": "535",
            "key": "535",
            "glJournal.id": "GJ1"
        },
        {
            "id": "630",
            "key": "630",
            "glJournal.id": "Others"
        },
        {
            "id": "631",
            "key": "631",
            "glJournal.id": "Others"
        },
        {
            "id": "632",
            "key": "632",
            "glJournal.id": "Others"
        }
    ],
    "ia::meta": {
        "totalCount": 6,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Between

Use the `$between` operator to return results that are between the specified values.

In this example, the query request returns every `bill` whose `dueDate` is between `2026-01-01` and `2026-01-20`:

```
{
    "object": "accounts-payable/bill",
    "fields": [
        "id",
        "totalTxnAmountDue",
        "dueDate",
        "href"
    ],
    "filters": [
        {
            "$between": {
                "dueDate": [
                    "2026-01-01",
                    "2026-01-20"
                ]
            }
        }
    ]
}
```

The response returns all `bill` records where `dueDate` is between `2026-01-01` and `2026-01-20`:

```
{
    "ia::result": [
        {
            "id": "935",
            "totalTxnAmountDue": "5.00",
            "dueDate": "2026-01-05",
            "href": "/objects/accounts-payable/bill/935"
        },
        {
            "id": "942",
            "totalTxnAmountDue": "10.00",
            "dueDate": "2026-01-15",
            "href": "/objects/accounts-payable/bill/942"
        },
        {
            "id": "944",
            "totalTxnAmountDue": "10.00",
            "dueDate": "2026-01-15",
            "href": "/objects/accounts-payable/bill/944"
        },
        {
            "id": "943",
            "totalTxnAmountDue": "10.00",
            "dueDate": "2026-01-05",
            "href": "/objects/accounts-payable/bill/943"
        }
    ],
    "ia::meta": {
        "totalCount": 4,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Not between

Use the `$notBetween` operator to return results that are not between the specified values.

In this example, the query request returns every `bill` whose `dueDate` is not between `2026-01-10` and `2026-01-20`:

```
{
    "object": "accounts-payable/bill",
    "fields": [
        "id",
        "totalTxnAmountDue",
        "dueDate",
        "href"
    ],
    "filters": [
        {
            "$notBetween": {
                "dueDate": [
                    "2026-01-10",
                    "2026-01-20"
                ]
            }
        }
    ]
}
```

The response returns all `bill` records where `dueDate` is not between `2026-01-10` and `2026-01-20`:

```
{
    "ia::result": [
        {
            "id": "815",
            "totalTxnAmountDue": "6600.00",
            "dueDate": "2026-01-01",
            "href": "/objects/accounts-payable/bill/815"
        },
        {
            "id": "817",
            "totalTxnAmountDue": "21100.00",
            "dueDate": "2026-01-09",
            "href": "/objects/accounts-payable/bill/817"
        },
        {
            "id": "85",
            "totalTxnAmountDue": "120.00",
            "dueDate": "2026-01-26",
            "href": "/objects/accounts-payable/bill/85"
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

### Contains

Use the `$contains` operator to return results that contain the specified value.

In this example, the query request returns every `vendor` whose `name` contains `CALOIL`:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "key",
        "name"
    ],
    "filters": [
        {
            "$contains": {
                "name": "CALOIL"
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `vendor` records containing `CALOIL` in their `name`:

```
{
    "ia::result": [
        {
            "id": "CA",
            "key": "10",
            "name": "CALOIL Corporation"
        },
        {
            "id": "CAL",
            "key": "13",
            "name": "CALOIL Cor Corporation"
        },
        {
            "id": "CALO",
            "key": "15",
            "name": "CALOIL Rise Corporation"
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

### Not contains

Use the `$notContains` operator to return results that do not contain the specified value.

In this example, the query request returns every `vendor` whose `name` does not contain `CALOIL`:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "key",
        "name"
    ],
    "filters": [
        {
            "$notContains": {
                "name": "CALOIL"
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `vendor` records that do not contain `CALOIL` in their `name`:

```
{
    "ia::result": [
        {
            "id": "California Local Plc",
            "key": "40",
            "name": "California Local Plc"
        },
        {
            "id": "CHSE",
            "key": "74",
            "name": "Chase"
        },
        {
            "id": "CITI",
            "key": "72",
            "name": "CitiBank"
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

### Starts with

Use the `$startsWith` operator to return results that start with the specified value.

In this example, the query request returns every `vendor` whose `name` starts with `CA`:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "key",
        "name"
    ],
    "filters": [
        {
            "$startsWith": {
                "name": "CA"
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `vendor` records where `name` starts with `CA`:

```
{
    "ia::result": [
        {
            "id": "6",
            "key": "6",
            "name": "CA L Misc Type"
        },
        {
            "id": "CA",
            "key": "10",
            "name": "CALOIL Corporation"
        },
        {
            "id": "CAL",
            "key": "13",
            "name": "CALOIL Cor Corporation"
        },
        {
            "id": "CALO",
            "key": "15",
            "name": "CALOIL RCorporation"
        }
    ],
    "ia::meta": {
        "totalCount": 4,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Not starts with

Use the `$notStartsWith` operator to return results that do not start with the specified value.

In this example, the query request returns every `vendor` whose `name` does not start with `CA`:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "key",
        "name"
    ],
    "filters": [
        {
            "$notStartsWith": {
                "name": "CA"
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `vendor` records where `name` does not start with `CA`:

```
{
    "ia::result": [
        {
            "id": "1099 Int",
            "key": "43",
            "name": "1099 Int"
        },
        {
            "id": "1099 INTCA",
            "key": "38",
            "name": "1099 IntCA"
        },
        {
            "id": "201",
            "key": "47",
            "name": "PG & E"
        },
        {
            "id": "202",
            "key": "48",
            "name": "Pac Bell"
        }
    ],
    "ia::meta": {
        "totalCount": 4,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### Ends with

Use the `$endsWith` operator to return results that end with the specified value.

In this example, the query request returns every `vendor` whose `name` ends with `Corporation`:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "key",
        "name"
    ],
    "filters": [
        {
            "$endsWith": {
                "name": "Corporation"
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `vendor` records where `name` ends with `Corporation`:

```
{
    "ia::result": [
        {
            "id": "CA",
            "key": "10",
            "name": "CALOIL Corporation"
        },
        {
            "id": "CAL",
            "key": "13",
            "name": "CALOIL Cor Corporation"
        },
        {
            "id": "CALO",
            "key": "15",
            "name": "CALOIL RCorporation"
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

### Not ends with

Use the `$notEndsWith` operator to return results that do not end with the specified value.

In this example, the query request returns every `vendor` whose `name` does not end with `Corporation`:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "id",
        "key",
        "name"
    ],
    "filters": [
        {
            "$notEndsWith": {
                "name": "Corporation"
            }
        }
    ],
    "orderBy": [
        {
            "id": "asc"
        }
    ]
}
```

The response returns all `vendor` records where `name` does not end with `Corporation`:

```
{
    "ia::result": [
        {
            "id": "1099 Int",
            "key": "43",
            "name": "1099 Int"
        },
        {
            "id": "1099 INTCA",
            "key": "38",
            "name": "1099 IntCA"
        },
        {
            "id": "201",
            "key": "47",
            "name": "PG & E"
        },
        {
            "id": "202",
            "key": "48",
            "name": "Pac Bell"
        }
    ],
    "ia::meta": {
        "totalCount": 4,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

