Use the query service to quickly retrieve precise, relevant data from your Sage Intacct company, based on conditions you specify.

**Note**: For details about the query service, including the request URI and supported filters, see [Query an object](/intacct/apis/intacct/1/intacct-openapi/groups/common-resources/tags/common_resources_query/paths/post-services-query) in the REST API Reference. For examples of specific types of queries and to learn how to sort and filter results, read the following sections of this guide.

The query service lets you build custom, flexible queries to filter, sort, and return data tailored to your business needs.

* Flexible, condition-based filtering - Retrieve exactly the data you need using operators and logic across standard and custom fields.
* Cross-object access - Query fields from related objects enabling richer and more connected data retrieval in a single request.
* Built for precise control - Tailor each query to your exact needs by controlling field selection, sort order and filtering.

## Querying objects

This section explains how to structure queries for a single object and how to retrieve data from referenced objects. It covers both data in the object itself and data in related objects.

The types of object queries you can perform are:

* [Single objects](#single-objects) - Query one main object and return selected fields, with optional filters, sorting, and pagination.
* [Document type objects](#document-type-objects) - Query transaction objects in base or derived form, depending on whether you need all document types or a specific document type.
* [Multiple (batch) objects](#multiple-batch-objects) - Submit an array of distinct query objects to retrieve multiple datasets in one request.
* [Referenced objects](#referenced-objects) - Use dot notation to return fields from related objects that resolve to a single record.
* [Owning (parent) objects](#owning-parent-objects) - Query from the owned (child) object to return fields from its owning (parent) object.

### Single objects

When querying a single object, the focus is on one main object, using fields and related data to filter and return results in a simple, direct way. Each single query request can only have one object.

The minimum required elements for inclusion in a query request are `object` and `fields`, all other elements are optional, for example `filterParameters`.

The following basic query request returns account groups in the Chart of Accounts:

```
{
    "object": "general-ledger/account-group",
    "fields": [
        "key",
        "id",
        "href"
    ]
}
```

The response returns the `key`, `id`, and `href` for all the `account-group` objects:

```
{
    "ia::result": [
        {
            "key": "381",
            "id": "Customer Count End of Period",
            "href": "/objects/general-ledger/account-group/381"
        },
        {
            "key": "382",
            "id": "Customer Churn Rate Net",
            "href": "/objects/general-ledger/account-group/382"
        },
        {
            "key": "383",
            "id": "Existing Customers Kept",
            "href": "/objects/general-ledger/account-group/383"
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

### Document type objects

Use document type objects to query either all document types or a single document type:

* Base object - returns records across all document types; document-type custom fields are not available.
* Derived object - returns records for the document type named in the object.

This example request queries the base object, `order-entry/document` for all document types:

```
{
    "object": "order-entry/document",
    "fields": [
        "id",
        "documentType",
        "href"
    ]
}
```

The response returns the document type in the `href` for all `order-entry/document` objects:

```
{
   "ia::result": [
      {
         "id": "9",
         "documentType": "Contract Invoice",
         "href": "/objects/order-entry/document::Contract%20Invoice/9"
      },
      {
         "id": "139",
         "documentType": "Drop ship sales order",
         "href": "/objects/order-entry/document::Drop%20ship%20sales%20order/139"
      },
      {
         "id": "121",
         "documentType": "Contract Invoice",
         "href": "/objects/order-entry/document::Contract%20Invoice/121"
      },
      {
         "id": "8",
         "documentType": "Sales Invoice",
         "href": "/objects/order-entry/document::Sales%20Invoice/8"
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

When you query a derived object, the document type comes from the object name in the request, not from an explicit filter.

This example request queries the derived object, `order-entry/document::Contract Invoice` for contract invoices:

```
{
    "object": "order-entry/document::Contract Invoice",
    "fields": [
        "id",
        "documentType",
        "href"
    ]
}
```

The response returns `order-entry/document` objects with the `Contract%20Invoice` document type in the `href`:

```
{
   "ia::result": [
      {
         "id": "91",
         "documentType": "Contract Invoice",
         "href": "/objects/order-entry/document::Contract%20Invoice/91"
      },
      {
         "id": "77",
         "documentType": "Contract Invoice",
         "href": "/objects/order-entry/document::Contract%20Invoice/77"
      },
      {
         "id": "106",
         "documentType": "Contract Invoice",
         "href": "/objects/order-entry/document::Contract%20Invoice/106"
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

You can query an owned (child) object and include fields from its [owning (parent) object](#owning-parent-objects), whether you use a base object or a derived object. You cannot query an owning (parent) object and include fields from its owned (child) objects.

This example queries `order-entry/document-history` and includes `documentType` and `href` from the owning (parent) object:

```
{
    "object": "order-entry/document-history",
    "fields": [
        "id",
        "orderEntryDocument.documentType",
        "orderEntryDocument.href",
        "href"
    ]
}
```

The response returns `document-history` records with the parent `documentType` and `href`:

```
{
   "ia::result": [
      {
         "id": "1",
         "orderEntryDocument.documentType": "Contract Invoice",
         "orderEntryDocument.href": "/objects/order-entry/document::Contract%20Invoice/1",
         "href": "/objects/order-entry/document-history/1"
      },
      {
         "id": "3",
         "orderEntryDocument.documentType": "Contract Invoice",
         "orderEntryDocument.href": "/objects/order-entry/document::Contract%20Invoice/3",
         "href": "/objects/order-entry/document-history/3"
      },
      {
         "id": "4",
         "orderEntryDocument.documentType": "Contract Invoice",
         "orderEntryDocument.href": "/objects/order-entry/document::Contract%20Invoice/4",
         "href": "/objects/order-entry/document-history/4"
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

#### Custom fields

To query custom fields on a transaction, add the transaction definition to the object name. Custom fields are not available if you use only the base object. Query a derived object to use custom fields.

Note: The object path and custom field name in this example are samples. Use the transaction definition and custom field name configured for your company.

This example queries a custom field on the `purchasing/document::Vendor Invoice` derived object:

```
{
   "object": "purchasing/document::Vendor Invoice",
   "fields": [
      "id",
      "documentNumber",
      "documentType",
      "nsp::VENDOR_REFERENCE",
      "href"
   ]
}
```

The response returns all vendor invoices with the custom field `VENDOR_REFERENCE` for each result:

```
{
   "ia::result": [
      {
         "id": "191",
         "documentNumber": "VI#0009",
         "documentType": "Vendor Invoice",
         "nsp::VENDOR_REFERENCE": null,
         "href": "/objects/purchasing/document::Vendor%20Invoice/191"
      },
      {
         "id": "181",
         "documentNumber": "VI#0008",
         "documentType": "Vendor Invoice",
         "nsp::VENDOR_REFERENCE": null,
         "href": "/objects/purchasing/document::Vendor%20Invoice/181"
      },
      {
         "id": "198",
         "documentNumber": "VI#0011",
         "documentType": "Vendor Invoice",
         "nsp::VENDOR_REFERENCE": "VREF-PO-2026-00382",
         "href": "/objects/purchasing/document::Vendor%20Invoice/198"
      },
      {
         "id": "197",
         "documentNumber": "VI#0010",
         "documentType": "Vendor Invoice",
         "nsp::VENDOR_REFERENCE": "VREF-PO-2026-00482",
         "href": "/objects/purchasing/document::Vendor%20Invoice/197"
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

### Multiple (batch) objects

You can construct an array of distinct objects within a single query request to retrieve multiple datasets simultaneously, each with its own parameters and structure.

For more information, read about [batch, bulk and composite requests](https://developer.sage.com/intacct/docs/1/sage-intacct-rest-api/api-essentials/bulk-requests/).

This example query request filters both active vendors and active vendor payment providers:

```
[
    {
        "object": "accounts-payable/vendor",
        "fields": [
            "key",
            "id",
            "name",
            "href"
        ],
        "filters": [
            {"$eq": {"status": "active"}}
        ]
    },
    {
        "object": "accounts-payable/vendor-payment-provider",
        "fields": [
            "key",
            "id",
            "href"
        ],
        "filters": [
            {"$eq": {"status": "active"}}
        ]
    }
]
```

The response returns the `key`, `id`, `name`, and `href` for all the `vendor` and `vendor-payment-provider` objects:

```
{
    "ia::result": [
        {
            "ia::result": [
                {
                    "key": "274",
                    "id": "GK144",
                    "name": "GK144",
                    "href": "/objects/accounts-payable/vendor/274"
                },
                {
                    "key": "275",
                    "id": "GK145",
                    "name": "GK145",
                    "href": "/objects/accounts-payable/vendor/275"
                },
                {
                    "key": "276",
                    "id": "GK146",
                    "name": "GK146",
                    "href": "/objects/accounts-payable/vendor/276"
                }
            ],
            "ia::meta": {
                "totalCount": 3,
                "start": 1,
                "pageSize": 100,
                "next": null,
                "previous": null
            }
        },
        {
            "ia::result": [
                {
                    "key": "11242",
                    "id": "vendor_624B435F",
                    "name": "vendor_624B435F",
                    "href": "/objects/accounts-payable/vendor-payment-provider/11242"
                },
                {
                    "key": "11243",
                    "id": "vendor_299B1615",
                    "name": "vendor_299B1615",
                    "href": "/objects/accounts-payable/vendor-payment-provider/11243"
                },
                {
                    "key": "11244",
                    "id": "vendor_5F7C36D6",
                    "name": "vendor_5F7C36D6",
                    "href": "/objects/accounts-payable/vendor-payment-provider/11244"
                },
                {
                    "key": "11245",
                    "id": "vendor_79363876",
                    "name": "vendor_79363876",
                    "href": "/objects/accounts-payable/vendor-payment-provider/11245"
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
    ],
    "ia::meta": {
        "totalCount": 2,
        "totalSuccess": 2,
        "totalError": 0
    }
}
```

### Referenced objects

Many objects in Sage Intacct have relationships with other objects. Understanding those relationships is essential for building effective queries.

When querying an object with references to other objects, you can use dot notation to access fields from the referenced record, provided it refers to a single related object.

The following example returns the `journal-entry` objects for a referenced `glJournal`:

```
{
     "object": "general-ledger/journal-entry",
     "fields": [
         "id",
         "txnNumber",
         "description",
         "glJournal.id"
     ],
      "filters": [
        {
            "$eq": {
                "glJournal.id": "ASC606REVREC"
            }
        }
    ]
 }
```

The response returns the `id` for the `journal-entry` objects and the `glJournal.id` for the referenced general ledger journal:

```
{
    "ia::result": [
        {
            "id": "30231",
            "txnNumber": 5243,
            "description": "Contract test biA and GL post date-7 line no. 1: 01/03/2026 batch",
            "glJournal.id": "ASC606REVREC"
        },
        {
            "id": "14192",
            "txnNumber": 3988,
            "description": "STRAIGHTLINE_AUTO For Power Aerospace Materials: 01/31/2026 Batch",
            "glJournal.id": "ASC606REVREC"
        },
        {
            "id": "18991",
            "txnNumber": 4899,
            "description": "Contract MEAConfig Line No. 4 : 01/09/2026 Batch",
            "glJournal.id": "ASC606REVREC"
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

This example returns bank transaction rule maps and their associated rules for a specified bank transaction rule set:

```
{
    "object": "cash-management/bank-txn-rule-map",
    "fields": [
        "key",
        "id",
        "bankTxnRule.id",
        "bankTxnRule.name",
        "href"
    ],
    "filters": [
        {
            "$eq": {
                "bankTxnRuleSet.id": "2"
            }
        }
    ]
}
```

The response returns the `key`, `id`, `bankTxnRule.id`, `bankTxnRule.name`, and `href` for all the `bank-txn-rule-map` objects:

```
{
    "ia::result": [
        {
            "key": "1",
            "id": "1",
            "bankTxnRule.id": "21",
            "bankTxnRule.name": "Match by amount and doc number",
            "href": "/objects/cash-management/bank-txn-rule-map/1"
        },
        {
            "key": "2",
            "id": "2",
            "bankTxnRule.id": "28",
            "bankTxnRule.name": "Match amount plus day range",
            "href": "/objects/cash-management/bank-txn-rule-map/2"
        },
        {
            "key": "3",
            "id": "3",
            "bankTxnRule.id": "27",
            "bankTxnRule.name": "BOA Create CC txn from bank txn",
            "href": "/objects/cash-management/bank-txn-rule-map/3"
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

### Owning (parent) objects

References to the owning (parent) objects describe a hierarchical relationship where an owning (parent) object contains one or more owned (child) objects. For example, the `journal-entry` may own multiple `journal-entry-line` objects.

Querying upwards from the owned (child) object to the owning (parent) object is the correct approach. You cannot query downward from an owning (parent) object to the owned (child) objects.

The following example returns the `journalEntry.postingDate` in the `currentYear` for all `journal-entry-line` objects:

```
{
     "object": "general-ledger/journal-entry-line",
     "fields": [
         "id",
         "journalEntry.postingDate"
     ],
      "filters": [
        {
            "$eq": {
                "journalEntry.postingDate": "currentYear"
            }
        }
    ]
 }
```

The response returns the `journal-entry-lines` where the `journal-entry` objects have the `postingDate` in the `currentYear`:

```
{
    "ia::result": [
        {
            "id": "465589",
            "journalEntry.postingDate": "2026-02-28"
        },
        {
            "id": "465591",
            "journalEntry.postingDate": "2026-02-28"
        },
        {
            "id": "465593",
            "journalEntry.postingDate": "2026-02-28"
        },
        {
            "id": "465595",
            "journalEntry.postingDate": "2026-02-28"
        },
        {
            "id": "465597",
            "journalEntry.postingDate": "2026-02-28"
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

## Sorting query results

Sorting controls the order of query results by specifying fields and sort direction (ascending or descending). You can also sort fields from related objects.

### Order by a single field

Use `orderBy` to sort query results by a single field, specifying the field name and the desired sort direction (ascending or descending).

This query returns journal entries sorted in ascending order by posting date:

```
{
    "object": "general-ledger/journal-entry",
    "fields": [
        "key",
        "id",
        "postingDate",
        "href"
    ],
    "orderBy": [
        {
            "postingDate": "asc"
        }
    ]
}
```

The response returns the `key`, `id`, `postingDate`, and `href` for all the `journal-entry` objects, sorted by `postingDate` in ascending order:

```
{
    "ia::result": [
        {
            "key": "433",
            "id": "433",
            "postingDate": "2026-01-14",
            "href": "/objects/general-ledger/journal-entry/433"
        },
        {
            "key": "434",
            "id": "434",
            "postingDate": "2026-02-02",
            "href": "/objects/general-ledger/journal-entry/434"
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

### Order by multiple fields

You can use `orderBy` to sort by multiple fields, for example sorting in ascending order by date, then in descending order by amount.

In this query example, the `invoice` object is ordered ascending by the date posted to the general ledger and descending by the total transaction amount for each date posted:

```
{
    "object": "accounts-receivable/invoice",
    "fields": [
        "key",
        "id",
        "invoiceSummary.glPostingDate",
        "totalTxnAmount",
        "href"
    ],
    "orderBy": [
        {
            "invoiceSummary.glPostingDate": "asc"
        },
        {
            "totalTxnAmount": "desc"
        }
    ]
}
```

The response shows the `invoice` objects, with the `invoiceSummary.glPostingDate` in ascending order and the `totalTxnAmount` in descending order for each posting date:

```
{
    "ia::result": [
        {
            "key": "230",
            "id": "230",
            "invoiceSummary.glPostingDate": "2016-01-01",
            "totalTxnAmount": "131493.57",
            "href": "/objects/accounts-receivable/invoice/230"
        },
        {
            "key": "170",
            "id": "170",
            "invoiceSummary.glPostingDate": "2016-01-01",
            "totalTxnAmount": "48890.06",
            "href": "/objects/accounts-receivable/invoice/170"
        },
        {
            "key": "20",
            "id": "20",
            "invoiceSummary.glPostingDate": "2016-11-11",
            "totalTxnAmount": "127319.19",
            "href": "/objects/accounts-receivable/invoice/20"
        },
        {
            "key": "38",
            "id": "38",
            "invoiceSummary.glPostingDate": "2016-11-11",
            "totalTxnAmount": "58441.60",
            "href": "/objects/accounts-receivable/invoice/38"
        },
        {
            "key": "29",
            "id": "29",
            "invoiceSummary.glPostingDate": "2016-11-11",
            "totalTxnAmount": "10436.00",
            "href": "/objects/accounts-receivable/invoice/29"
        },
        {
            "key": "172",
            "id": "172",
            "invoiceSummary.glPostingDate": "2017-01-01",
            "totalTxnAmount": "32215.93",
            "href": "/objects/accounts-receivable/invoice/172"
        },
        {
            "key": "178",
            "id": "178",
            "invoiceSummary.glPostingDate": "2017-01-01",
            "totalTxnAmount": "32116.79",
            "href": "/objects/accounts-receivable/invoice/178"
        },
        {
            "key": "163",
            "id": "163",
            "invoiceSummary.glPostingDate": "2017-01-01",
            "totalTxnAmount": "3756.96",
            "href": "/objects/accounts-receivable/invoice/163"
        }
    ],
    "ia::meta": {
        "totalCount": 8,
        "start": 1,
        "pageSize": 10,
        "next": null,
        "previous": null
    }
}
```

## Pagination filter parameters

Pagination filtering lets you retrieve large datasets in manageable chunks by specifying `start` and `size`.

Each paged request is evaluated independently against the data available at request time. If records are added, updated, or deleted between requests, page boundaries can shift and some records may be skipped or returned more than once.

For example, if a query returns 4000 records and new records are added before the next request is made using a `start` of 4000, some records may be skipped or duplicated because the result set has changed.

### start

Specify the first result to return, useful for skipping objects in queries.

This query request returns a list of `account-group` objects, in ascending order, starting at row `10` from the returned list:

```
{
    "object": "general-ledger/account-group",
    "fields": [
        "key",
        "id",
        "href"
    ],
    "orderBy": [
        {
            "key": "asc"
        }
    ],
    "start": 10
}
```

The response shows the `account-group` objects, with the `key` field in ascending order, starting at row `10` from the returned list:

```
{
    "ia::result": [
        {
            "key": "10",
            "id": "Accounts Receivable",
            "href": "/objects/general-ledger/account-group/10"
        },
        {
            "key": "11",
            "id": "Inter Entity Receivable",
            "href": "/objects/general-ledger/account-group/11"
        },
        {
            "key": "12",
            "id": "Inter Entity Receivable - ADV",
            "href": "/objects/general-ledger/account-group/12"
        }

    ],
    "ia::meta": {
        "totalCount": 3,
        "start": 10,
        "pageSize": 100,
        "next": null,
        "previous": 1
    }
}
```

### size

Limit the maximum number of results to return per page.

This query request returns the `account-group` objects, in ascending order, starting at row `10` from the returned list, and displaying `5` results per page:

```
{
    "object": "general-ledger/account-group",
    "fields": [
        "key",
        "id",
        "href"
    ],
    "orderBy": [
        {
            "key": "asc"
        }
    ],
    "start": 10,
    "size": 5
}
```

The response returns the `account-group` objects, in ascending order, displaying `"start": 10` indicating the result set begins at row `10` from the returned list, and `"pageSize": 5` indicating the page size has `5` records:

```
{
    "ia::result": [
        {
            "key": "10",
            "id": "Accounts Receivable",
            "href": "/objects/general-ledger/account-group/10"
        },
        {
            "key": "11",
            "id": "Inter Entity Receivable",
            "href": "/objects/general-ledger/account-group/11"
        },
        {
            "key": "12",
            "id": "Inter Entity Receivable - ADV",
            "href": "/objects/general-ledger/account-group/12"
        },
        {
            "key": "13",
            "id": "Other Receivable",
            "href": "/objects/general-ledger/account-group/13"
        },
        {
            "key": "14",
            "id": "Other Current Assets",
            "href": "/objects/general-ledger/account-group/14"
        }
    ],
    "ia::meta": {
        "totalCount": 164,
        "start": 10,
        "pageSize": 5,
        "next": 15,
        "previous": 5
    }
}
```

