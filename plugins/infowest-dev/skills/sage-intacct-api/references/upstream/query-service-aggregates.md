## Aggregate functions

Aggregate functions are specified inside the `fields` element as `<function>:<dot.separated.fieldName>`. Supported functions are `count`, `avg`, `sum`, `min`, and `max`. If at least one aggregate function is present, all non-aggregate fields are treated as an implicit `groupBy` for the aggregation and response.

Fields with binary formats (including any base64 formats) cannot be used with any aggregate function, including `count`.

### sum

Returns the total of a numeric field across all matching objects using the same type and precision as the underlying field definition.

String fields with `date`, `date-time`, or no format cannot be used with the `sum` aggregate function.

The following query retrieves Accounts Payable (AP) bills, displaying the total amount due for bills where the `state` is not equal to `paid`:

```
{
     "object": "accounts-payable/bill",
     "fields": [
         "sum:vendor.vendorDue"
     ],
     "filters":[
         {"$ne": {
             "state": "paid"
         }}
     ],

     "orderBy": [
         {
             "sum:vendor.vendorDue": "desc"
         }
     ]
 }
```

The response returns a single result with the total (`sum`) amount due for bills where the `state` is not equal to `paid`:

```
{
    "ia::result": [
        {
            "sum:vendor.vendorDue": "54395.02"
        }
    ],
    "ia::meta": {
        "totalCount": 1,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

The following query retrieves Accounts Payable (AP) bills and uses the `sum` aggregate field to calculate the total amount due. It groups the aggregation by the non-aggregate field `vendor.name` so the response displays the total amount due for bills where the `state` is not equal to `paid`:

```
{
     "object": "accounts-payable/bill",
     "fields": [
         "vendor.name",
         "sum:vendor.vendorDue"
     ],
     "filters":[
         {"$ne": {
             "state": "paid"
         }}
     ],

     "orderBy": [
         {
             "sum:vendor.vendorDue": "desc"
         }
     ]
 }
```

The response returns multiple results with the total (`sum`) amount due for bills where the `state` is not equal to `paid`, grouped by `vendor.name`:

```
{
    "ia::result": [
        {
            "vendor.name": "PG & E",
            "sum:vendor.vendorDue": "21200.00"
        },
        {
            "vendor.name": "UTC testing",
            "sum:vendor.vendorDue": "17589.00"
        },
        {
            "vendor.name": "1099 Int",
            "sum:vendor.vendorDue": "13682.30"
        },
        {
            "vendor.name": "1099 IntCA",
            "sum:vendor.vendorDue": "1923.72"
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

### avg

Returns the average of a numeric field across all matching objects using the same type and precision as the underlying field definition.

String fields with `date`, `date-time`, or no format cannot be used with the `avg` aggregate function.

The following query retrieves Accounts Payable (AP) bills, displaying the average amount due for bills where the `state` is not equal to `paid`:

```
{
     "object": "accounts-payable/bill",
     "fields": [
         "avg:vendor.vendorDue"
     ],
     "filters":[
         {"$ne": {
             "state": "paid"
         }}
     ],

     "orderBy": [
         {
             "avg:vendor.vendorDue": "desc"
         }
     ]
 }
```

The response returns a single result with the average (`avg`) amount due for bills where the `state` is not equal to `paid`:

```
{
    "ia::result": [
        {
            "avg:vendor.vendorDue": "1648.33"
        }
    ],
    "ia::meta": {
        "totalCount": 1,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### min

Finds the smallest or earliest value in a specified field.

Use this query to find the smallest credit limit for vendors that have a credit limit applied:

```
{
    "object": "accounts-payable/vendor",
    "fields": [
        "min:creditLimit"
    ],
    "filters": [
        {
            "$ne": {
                "creditLimit": null
            }
        }
    ],
    "filterParameters": {
        "includePrivate": true
    },
    "orderBy": [
        {
            "min:creditLimit": "asc"
        }
    ],
    "size": 1
}
```

The response returns the minimum (`min`) credit limit for vendors where the `creditLimit` is not equal to `null`:

```
{
    "ia::result": [
        {
            "min:creditLimit": 10000
        }
    ],
    "ia::meta": {
        "totalCount": 1,
        "start": 1,
        "pageSize": 1,
        "next": null,
        "previous": null
    }
}
```

### max

Finds the largest or most recent value in a specified field.

Use this query to find the invoice with the largest amount due:

```
{
     "object": "accounts-receivable/invoice",
     "fields": [
         "max:totalTxnAmountDue"
     ],
     "filters":[
         {"$ne": {
             "state": "paid"
         }}
     ],

     "orderBy": [
         {
             "max:totalTxnAmountDue": "desc"
         }
     ]
 }
```

The response returns the maximum (`max`) amount in the `totalTxnAmountDue` field for all invoices where the `state` is not equal to `paid`:

```
{
    "ia::result": [
        {
            "max:totalTxnAmountDue": "9275705.52"
        }
    ],
    "ia::meta": {
        "totalCount": 1,
        "start": 1,
        "pageSize": 100,
        "next": null,
        "previous": null
    }
}
```

### count

Returns the total number of objects that meet the filter criteria. Only `boolean`, `array` and `enum` fields can use the `count` aggregate function.

Use this query to count the number of vendors and their preferred payment method:

```
 {
     "object": "accounts-payable/vendor",
     "fields": [
         "count:preferredPaymentMethod",
         "preferredPaymentMethod"
     ],
     "filters": [
         {
             "$ne": {
                 "preferredPaymentMethod": null
             }
         }
     ]
 }
```

The response returns the `count` of `vendor` objects grouped by `preferredPaymentMethod`, where `preferredPaymentMethod` is not equal to `null`:

```
{
    "ia::result": [
        {
            "count:preferredPaymentMethod": "3",
            "preferredPaymentMethod": "cash"
        },
        {
            "count:preferredPaymentMethod": "5",
            "preferredPaymentMethod": "ACH"
        },
        {
            "count:preferredPaymentMethod": "2",
            "preferredPaymentMethod": "EFT"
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

### Combining functions

Applies multiple aggregate functions, such as `sum`, `avg`, `min`, `max`, and `count` to be used together in a single query.

This query example uses an array to find details of unpaid invoices due between two dates, the first query in the array identifies invoices in the time period and the second query in the array lists the specific invoice details:

```
[
    {
        "object": "accounts-receivable/invoice",
        "fields": [
            "customer.name",
            "sum:customer.customerDue",
            "sum:totalTxnAmountDue",
            "min:totalTxnAmountDue",
            "max:totalTxnAmountDue",
            "min:invoiceDate",
            "max:invoiceDate"
        ],
        "filters":[
            {"$ne": {
                "state": "paid"
            }},
            {"$between": {
                "dueDate": ["2026-01-01", "2026-01-30"]
            }}
        ],

        "orderBy": [
            {
                "customer.name": "desc"
            }
        ]
    },
    {
        "object": "accounts-receivable/invoice",
        "fields": [
            "customer.name",
            "invoiceNumber",
            "invoiceDate",
            "totalTxnAmountDue"
        ],
        "filters":[
            {"$ne": {
                "state": "paid"
            }},
            {"$between": {
                "dueDate": ["2026-01-01", "2026-01-30"]
            }}
        ],

        "orderBy": [
            {
                "invoiceNumber": "asc"
            }
        ]
    }
]

```

The first result in the response indicates multiple invoices in the specified time period, displaying a difference between the earliest `invoiceDate` and the latest `invoiceDate`. It also shows a difference between the `min:totalTxnAmountDue` and the `max:totalTxnAmountDue`. The second result in the response displays specific details of each invoice in the time period:

```
{
    "ia::result": [
        {
            "ia::result": [
                {
                    "customer.name": "Sonic Corporation",
                    "sum:customer.customerDue": "6452675.86",
                    "sum:totalTxnAmountDue": "780609.05",
                    "min:totalTxnAmountDue": "31308.00",
                    "max:totalTxnAmountDue": "749301.05",
                    "min:invoiceDate": "2026-01-07",
                    "max:invoiceDate": "2026-01-30"
                }
            ],
            "ia::meta": {
                "totalCount": 1,
                "start": 1,
                "pageSize": 100,
                "next": null,
                "previous": null
            }
        },
        {
            "ia::result": [
                {
                    "customer.name": "Sonic Corporation",
                    "invoiceNumber": "SONIC#234",
                    "invoiceDate": "2026-01-07",
                    "totalTxnAmountDue": "31308.00"

                },
                {
                    "customer.name": "Sonic Corporation",
                    "invoiceNumber": "SONIC#235",
                    "invoiceDate": "2026-01-30",
                    "totalTxnAmountDue": "749301.05"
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
    ],
    "ia::meta": {
        "totalCount": 2,
        "totalSuccess": 2,
        "totalError": 0
    }
}
```

## Constructing a complete query

Use a complete query structure to retrieve exactly the information you need by combining multiple elements, such as field selection, filter conditions, sorting and pagination. This section provides an example that shows how to bring all these components together in a single request.

The following example query uses a filter to find all credit card transactions that are paid, and then displays the results in ascending order:

```
{
    "object": "cash-management/credit-card-txn",
    "fields": [
        "key",
        "id",
        "whenPaid",
        "totalPaid",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "state": "paid"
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

The response returns all credit card transactions, displaying the `key`, `id`, `whenPaid`, `totalPaid`, and `href` fields included for each object, and sorting the results by `id` in ascending order:

```
{
    "ia::result": [
        {
            "key": "1092",
            "id": "1092",
            "whenPaid": "2026-01-15",
            "totalPaid": "100.00",
            "href": "/objects/cash-management/credit-card-txn/1092"
        },
        {
            "key": "1148",
            "id": "1148",
            "whenPaid": "2026-01-01",
            "totalPaid": "500.00",
            "href": "/objects/cash-management/credit-card-txn/1148"
        },
        {
            "key": "1330",
            "id": "1330",
            "whenPaid": "2026-02-15",
            "totalPaid": "1000.00",
            "href": "/objects/cash-management/credit-card-txn/1330"
        },
        {
            "key": "1332",
            "id": "1332",
            "whenPaid": "2026-03-30",
            "totalPaid": "2000.00",
            "href": "/objects/cash-management/credit-card-txn/1332"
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

## Navigating large datasets

When retrieving large sets of objects using the Sage Intacct REST API, it's important to implement iteration to ensure reliable and complete data retrieval. The `query` endpoint supports a batching mechanism that enables you to fetch results incrementally using the `start`, `size`, and `next` parameters. See [pagination filtering](#pagination-filtering) for request and response examples using the [`start`](#start) and [`size`](#size) filter parameters.

### Record limit per request

The maximum number of records that can be returned in a single response is 4,000. If your dataset exceeds this limit, the `query` response will contain a `next` field that indicates that more results are available. If `next` is greater than 0, update the [`start`](#start) value in your next query request to match the `next` value. Continue this process to fetch subsequent batches of results until `next` is `null`, which means all results have been retrieved.

### Example workflow

1. Make an initial query request with a `start` value (typically 1) and a `size` value up to 4000.

2. Inspect the `next` value in the response.

3. If `next` is not null, set `start` in your next request to the `next` value and reissue the query.

4. Repeat the process until `next` is null.

## Troubleshooting and FAQs

1. Does the query service support both single requests and collections of requests?

   Yes, the query service supports both. You can submit a single query request, or a collection of requests (array), including dynamic queries. This allows you to execute multiple queries in a single call.

2. Can I use `href` fields in `filter` or `orderBy` clauses in the query service?

   No, the query service does not support using `href` fields in `filter` or `orderBy` clauses. The `href` field is not valid for filtering or sorting within query requests.

3. Can I use an asterisk (`*`) to list all fields in the query service?

   No, the query service does not support the use of an asterisk (`*`) to select all fields. You must explicitly specify each field you want to include in the query response.

4. Why might certain fields not be queryable in the query service?

   A field may not be queryable for several reasons:

   * It is marked with `writeOnly: true` in the model, meaning it is not intended for retrieval.
   * It returns a list of data, which is not supported for querying.
   * It is marked as `deprecated` and therefore its availability and support are limited.

   If a field does not fall into these three categories, but still cannot be queried, you should open a defect described in [what support is available for developers](https://developer.sage.com/intacct/docs/1/sage-intacct-rest-api/rest-api-faq/#what-support-is-available-for-developers).

5. Can I query an owning (parent) object to retrieve details about the child objects that it owns?

   No, you cannot query an [owning (parent) object](#owning-parent-objects) and retrieve information from the child objects that it owns. For example, you cannot query a `journal-entry` and include data from the `journal-entry-lines` child objects that it owns.

6. Can I query an owned (child) object to retrieve details about the parent object that owns it?

   Yes, you can query an owned child object and include information from the [owning (parent) object](#owning-parent-objects). For example, you can query a `journal-entry-line` and include details from the `journal-entry` parent object.

7. Why can’t I query custom fields tied to a document type or transaction type from a base object?

   Custom fields for document-type and transaction-type objects are only available when you query a derived object. Use the derived object form, for example, `order-entry/document::Contract Invoice` or `purchasing/document::Vendor Invoice`. Custom fields are not available when querying a base object.

8. Why does a field from a related object work in one query but not another?

   Some related fields only work when you query a single [document type](#document-type-objects) (a derived object). If a related field does not return results with a base object, try using the derived object for the document type you need.

   For example, if you have a custom field on vendor invoices called `nsp::VENDOR_REFERENCE` as in the [custom fields](#custom-fields) section. The custom field is not available if you query the base object (`purchasing/document`). However, If you query the derived object (`purchasing/document::Vendor Invoice`), the custom field is available.

9. Why do results include a document type even when it is not in filters?

   The [document type](#document-type-objects) comes from the object form in the query, not from the filters. A base object can return results across multiple document types, while a derived object only returns results for the document type named in the object.
