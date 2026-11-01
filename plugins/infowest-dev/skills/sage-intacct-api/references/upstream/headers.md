HTTP headers are key-value pairs sent between the client and server in an HTTP request or response. They provide essential information about the request or response, such as content type, authentication details, caching policies, and more.

## Request headers

Request headers are sent by the REST API client to provide information about the request being made. Along with the standard HTTP headers, the following headers are accepted by the REST API. All non-standard HTTP headers are prefixed with `X-`.

|                            |          |                         |                                                                                                                                                                                                                         |
| -------------------------- | -------- | ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Name                       | Required | Default or sample value | Description                                                                                                                                                                                                             |
| Authorization              | Yes      | Null                    | Specifies the access token. See the [Oauth 2.0 authorization](../authorization-and-security/oauth2) topic for details.                                                                                                  |
| Content-Type               | No       | `application/json`      | Specifies the format of the request body.                                                                                                                                                                               |
| Accept                     | No       | `application/json`      | Specifies the desired output format.                                                                                                                                                                                    |
| X-Policy                   | No       | Null                    | Specifies a policy for asynchronous API calls.                                                                                                                                                                          |
| X-IA-API-Param-Entity      | No       | CentralUS-35            | Specifies the entity for the request. If not provided, the default entity for the access token is used. see the [OAuth 2.0 authorization](../authorization-and-security/oauth2/#entity-level-access) topic for details. |
| X-IA-Sage-Signature        | No       |                         | Provides trusted context information for enhanced security. See the [Outbound webhooks](../webhooks-and-triggers/webhooks) topic for details.                                                                           |
| X-IA-API-Param-Transaction | No       | False                   | Indicates whether all records in a batch request should be handled atomically. See the [Atomic requests](bulk-requests#atomic-requests) topic for details.                                                              |

## Response headers

Response headers are sent by the server to provide information about the response being returned.

The HTTP status codes that indicate limits reached for CPU or throttling are 429 and 503. The 429 status code is used when a client has sent too many requests in a given amount of time, indicating a rate limit violation. The 503 status code is used when the server is temporarily unable to handle the request due to overload or other service-related issues.

When a soft limit is reached, the request is permitted, and `-Limit` and `-Remaining` headers are included in the response. When a hard limit is reached, the request is rejected on the first failed validation. The following headers may be included in the response to provide information about the limits:

|                                        |              |                                                                                        |   |
| -------------------------------------- | ------------ | -------------------------------------------------------------------------------------- | - |
| Name                                   | Sample value | Description                                                                            |   |
| X-IA-CPU-Request-Cost                  | 46800000     | The soft limit of the total hours per calendar month.                                  |   |
| X-IA-CPU-Limit                         | 46800000     | Upper limit for process CPU usage.                                                     |   |
| X-IA-CPU-Limit-Remaining               | 46799020     | CPU usage remaining for the time window.                                               |   |
| X-IA-CPU-Limit-Reset                   | 1656633600   | The remaining window before the CPU limit resets, in seconds.                          |   |
| X-IA-Throttle-Limit                    | 13           | Throttle hard limit for the number of concurrent requests.                             |   |
| X-IA-Throttle-Limit-Remaining          | -1           | The number of available concurrent requests remaining for the time window.             |   |
| X-IA-Throttle-Limit-Retry-After        | 60           | The number of seconds before the throttle limit resets, in seconds.                    |   |
| X-Kong-Response-Latency                | 1539         | Provides the time for Kong to execute plugins and process the request, in seconds.     |   |
| X-IA-Minute-Rate-Limit                 | 13           | The soft limit for total number of requests per 60 seconds.                            |   |
| X-IA-Minute-Rate-Limit-Remaining       | -1           | The number of requests remaining for the 60 second window.                             |   |
| X-IA-Hour-Rate-Limit                   | 13           | The hard limit for the total number of requests per 60 minutes.                        |   |
| X-IA-Hour-Rate-Limit-Remaining         | -1           | The number of requests remaining for the 60 minute window.                             |   |
| X-IA-Hour-Rate-Limit-Retry-After       | 60           | The number of minutes before the rate limit resets, in seconds.                        |   |
| X-IA-TENANT-Throttle-Limit             | LIMIT001-10  | Maximum number of requests per tenant or resource.                                     |   |
| X-IA-TENANT-Throttle-Limit-Remaining   | -1           | The number of available concurrent requests remaining for the time window, per tenant. |   |
| X-IA-TENANT-Throttle-Limit-Retry-After | 60           | The number of seconds before the tenant throttle limit resets, in seconds.             |   |
