There are many types of reports offered in Sage Intacct, such as standard application reports, financial reports, and custom reports. For detailed information on reporting solutions, see [Reporting basics](https://www.intacct.com/ia/docs/en_US/help_action/Reporting/Get_started/ab-TOC-get-started-reports.htm?tocpath=Reporting%7CReport%20basics%7C_____0) in the Sage Intacct Help Center.

Using the report service to run reports for your application, you can:

* Submit a request for asynchronous processing of a report
* Retrieve the status of a report job
* Cancel a queued report
* Download report output
* Request a stored report in a different format

User-defined report definitions are represented by REST objects, see [Report objects](#report-objects) for details. You can execute report definitions by running corresponding report services described in the sections that follow. See [Reports](https://contentstg-devx.sage.com/intacct/apis/intacct/1/intacct-openapi/groups/reports) for REST API reference information.

<MessageCard type="info" isTitleDisplayed={false}>
  Standard reports do not have object representations as they do not support CRUD operations. Their schemas are represented as execution payload and are defined by the corresponding [Report service](#report-service-uri-and-examples).
</MessageCard>

## Report service URI and examples

Reports are exposed through the `/reports/` resource type. Report output can be stored in the Intacct database (`intacct`), where it can be retrieved for processing, or in the cloud (`cloud`).

* URI

  ```url
  https://{hostname}/api/<version>/services/reports/<application-name>/<report-name>
  ```

  Include the application name, such as `general-ledger`, for example `/services/reports/general-ledger/trial-balance`.

* HTTP method: POST

* Payload parameters:

  * `reportName`: name for the report (required)

  * `outputType`: format for the report output, `html`, `pdf`, `csv`, `excel`, or `text`

  * `outputLocation`: location where the report output will be stored, either `intacct` or `cloud`

  * `parameters` - optional properties specific to the report

* Sample request body:

  ```json
  {
     "name": "Trial Balance Report",
     "outputType": "csv",
     "outputLocation": "intacct",
     "parameters": {
        "includeStatisticalAccounts": "false",
        "asOfDate": "2025-09-09",
        ...
     }
  }
  ```

* Sample success response:

  * HTTP status: `202 Accepted`

  * `Location` header:
    `../status?reportId=<reportId>&outputType=<outputType>&outputLocation=<outputLocation>`

  * `Retry-After` header: 30 (seconds)

  * Body:

    ```json
    {
       "ia::result": {
          "status": "submitted",
          "outputType": "pdf",
          "name": "Q2 Report",
          "reportId": "<reportId>",
          "outputLocation": "<outputLocation>",
          "href": "/services/reports/status?reportId=<reportId>&outputType=<outputType>&outputLocation=<outputLocation>"
        }
    }
    ```

* Sample error response:

  * HTTP status: `400 Bad Request`

  * Body:

    ```json
    {
      "ia::result": {
        "ia::error": {
          ...
        }
      }
    }
    ```

### Retrieve report definition

Use the model service to retrieve a report definition via:

```url
https://{hostname}/api/<version>/services/core/model?name=services/reports/<application-name>/<report-name>
```

For example: `https://api-dev.intacct.com/api/<version>/services/core/model?name=services/reports/general-ledger/get-account-balances-by-dimensions`

See [Models](https://developer.sage.com/intacct/apis/intacct/1/intacct-openapi/groups/common-resources/tags/common_resources_models) for information about the model service.

## Report status service URI and examples

Use the `/reports/status` resource to retrieve the status of a report job.

* URI

  ```url
  https://{hostname}/api/<version>/services/reports/status
  ```

* HTTP method: GET

* Parameters:

  * `reportId`: the report ID returned in the response to run the report (required)
  * `outputType`: format for the report output, `html`, `pdf`, `csv`, `excel`, or `text` (required)
  * `outputLocation`: location where the report output is stored, either `intacct` or `cloud` (required)

* Sample request:

  ```curl
  curl --location 'https://api-dev.intacct.com/ia/api/v1/services/reports/status?reportId=<reportId>&outputType=<type>&outputLocation=<outputLocation>` \
  --header 'Authorization: Bearer {{authorization_token}}' \
  --header 'Content-Type: application/json' \
  --header 'Cookie: DFT_LOCALE=en_US.UTF-8'
  ```

The response for a completed report includes data according to the delivery option:

* Sample Intacct storage success response with `completed` status:

  * HTTP status: `303 See Other`

  * `Location` header: `status?reportId=<reportId>`

  * `Retry-After`: 30 (seconds)

  * Body:

    ```json
    {
        "ia::result": {
           "status": "completed",
           "outputType": "pdf",
           "name": "Customer Report"
           "reportId": "10",
           "outputLocation": "intacct",
           "downloadURL": "/services/reports/download?reportId=10&outputType=pdf",
           "href": "/services/reports/status?reportId=10&outputType=pdf&outputLocation=intacct"
        }
    }
    ```

* Sample cloud storage success response with `completed` status:

  * HTTP status: `200 Success`

  * Body:

    ```json
    {
        "ia::result": {
          "status": "completed",
          "outputType": "pdf",
          "name": "Customer Report",
          "outputLocation": "cloud",
          "cloudStore": {
            "target": "<storage name>",
            "path": "/"
          }
        }
    }
    ```

## Cancel a queued report

It is not possible to cancel or delete an in-progress report job. However, you can change the `status` of a report from `submitted` to `canceled`.

* URI

  ```url
  https://{hostname}/api/<version>/services/reports/cancel
  ```

* HTTP method: POST

* Body:

  ```json
  {
     "reportId" : <id>,
     "outputType": <html|pdf|csv|excel|text>,
     "outputLocation": <intacct|cloud>
  }
  ```

* Sample success response:

  * HTTP status: `200 Success`

    ```json
    {
       "ia::result": {
          "status": "canceled",
          "outputType": "pdf",
          "reportId": "10",
          "outputLocation": "intacct",
          "href": "/services/reports/status?reportId=10&outputType=pdf&outputLocation=intacct"
       }
    }
    ```

* Sample error response:

  * HTTP status: `400 Bad Request` or `422 Unprocessable Content` (if the original status was not `submitted`)

  * Body:

    ```json
    {
       "ia::result": {
          "ia::error": {
             ...
          }
       }
    }
    ```

## Download report output

Use the `/reports/download` resource to download report output stored in Intacct.

* URI

  ```url
  https://{hostname}/api/<version>/services/reports/download?reportId=<reportId>&outputType=<type>
  ```

* HTTP method: GET

* Parameters:

  * `reportID`: the report ID returned in the response to run the report (required)
  * `outputType`: format for the report output, `html`, `pdf`, `csv`, `excel`, or `text` (required)

* HTTP status:

  * `200 Success`: if the request is successful; starts the download

  * `404 Not Found`: if the report is not available; returns:

    ```json
    {
       "ia::result": {
           "ia::error": {
              ...
           }
       }
    }
    ```

## Request a stored report in different format

You can use the `services/reports/stored-reports` service to request a completed report in a specified format. Completed reports are CRUD objects in the form `/objects/reports/stored-report` of type `reportObject`. See [Stored reports](#stored-reports) for more information.

If a report is stored in the Intacct database, you can request to send it to the cloud (set `outputLocation` to `cloud`). You can request an `intacct` report in a specified format (`outputType`) only if it has not been requested in that format already.

* URI

  ```url
  https://{hostname}/api/<version>/services/reports/stored-reports
  ```

* HTTP method: POST

* Payload:

  ```json
  {
     "reportId" : <id>,
     "name": <name>,
     "outputType": <html|pdf|csv|excel|text>,
     "outputLocation": <intacct|cloud>,
     "cloudStoreDetails": { ... }
  }
  ```

* Sample success response:

  * HTTP status: `202 Accepted`

  * `Location` header: `status?reportId=<reportId>&outputType=<outputType>&outputLocation=<outputLocation>`

  * `Retry-After`: 30 (seconds)

  * Body:

    ```json
    {
        "ia::result": {
           "status": "submitted",
           "outputType": "pdf",
           "reportId": "10",
           "outputLocation": "intacct",
           "href": "/services/reports/status?reportId=10&outputType=pdf&outputLocation=intacct"
        }
    }
    ```

* Sample error response:

  * HTTP status: `404 Not Found`

  * Body:

    ```json
    {
        "ia::result": {
           "ia::error": {
            ...
           }
        }
    }
    ```

## Report objects

User-defined report definitions are represented by REST objects. You can execute report definitions by running corresponding report services as described in the prior sections in this topic. This includes out-of-the-box application reports and financial reports, plus report definitions created through the Custom Report Writer and Interactive Custom Report Writer in the Sage Intacct UI. A report group is a collection of two or more memorized reports that you can schedule to run at the same time. For additional information, see [Reporting basics](https://www.intacct.com/ia/docs/en_US/help_action/Reporting/Get_started/ab-TOC-get-started-reports.htm?tocpath=Reporting%7CReport%20basics%7C_____0) in the Sage Intacct Help Center.

<MessageCard type="info" isTitleDisplayed={false}>
  Standard reports do not have object representations as they do not support CRUD operations. Their schemas are represented as execution payload and are defined by the corresponding [Report service](#report-service-uri-and-examples).
</MessageCard>

### User-defined reports

Each instance represents one report definition of the corresponding report definition type:

* `/objects/reports/report-group`

* `/objects/reports/custom-report`

* `/objects/reports/interactive-custom-report`

### Stored reports

Stored reports do not represent report definitions, but rather logged-in user’s reports stored in Intacct or the cloud. See [Stored reports](https://contentstg-devx.sage.com/intacct/apis/intacct/1/intacct-openapi/groups/reports/tags/reports_stored-reports) for details.

### Delete a report

You can delete a completed report output stored in Intacct by issuing a delete request on `/objects/reports/stored-report/key`.
