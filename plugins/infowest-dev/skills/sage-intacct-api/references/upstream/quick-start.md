## Web services license

To register a new application and configure your API integration as described in this quick start, you must have a Sage Intacct Web Services license. This license consists of a sender ID and sender password and is available exclusively to Sage Intacct customers and partners. If you do not have a web services license, contact your Sage Intacct account manager or partner representative to obtain one.

## Create a new organisation (formerly "Workspace")

A Sage Intacct [developer organisation](/intacct/docs/1/sage-intacct-rest-api/get-started/organizations-faq) allows you to manage your client applications, generate API keys, and monitor usage across teams and environments. You can invite other developers to join your organisation and monitor API usage by customer and application.

## Register a new application

Each product or integration connected to Sage Intacct must be registered as a separate application.

1. Go to [https://developer.sage.com/intacct/](https://developer.sage.com/intacct/).
2. Select **View Console** and enter your Sage account email address and password to log in.
3. From the navigation menu, select **Applications <GreaterThan /> New Application**.
4. For **Select an API**, select **Sage Intacct** and select **Continue**.
5. Under **Sage Intacct Developer Programme**, select **Enrol**.
6. For the **Intacct Web Services License Key**, use your **Sage Intacct Sender ID**.
7. Now that you have enrolled, once again select **Applications <GreaterThan /> New Application**.
8. For **Select an API**, select **Sage Intacct** and select **Continue**.
9. Complete the application form and configure your API integration settings as described in the following sections.

## Complete the application form

1. Provide an **Application name**.
   Choose a clear, descriptive name that reflects the API use case. This name will appear in dashboards and reporting. The application name can only include alphanumeric characters and any of the following special characters: `.()@!?&_-`
2. Optionally, add a **Terms and conditions** URL.
   You can use `https://www.sage.com` if needed. The remainder of fields are optional.
3. Select **Continue**.

## Configure your API integration settings

1. Provide **Redirect URIs**, entering full URLs to redirect users after authorization via OAuth 2.0. Add webhook allowable Async URIs for any endpoints that will receive the webhook notifications as well. You can add multiple values as a comma-separated list.

         **Note**:  Only secure website URLs such as `https://` or mobile URI schemes are supported.

2. Add your allowed **Origin Domains** and list any full `https://` URLs where your application will make browser-based API requests from.

3. The **Intacct Web Services License Key** (Sender ID) field is prepopulated.

4. Add your **Intacct Web Services License Password** (Related Sender Password).

5. From the **Client Scope** dropdown list, choose the environment type that the application will be used with.
   * **Production**: Use for live, production companies. A web services ID might be associated with up to five production API keys.
   * **Non-production**: Use for sandbox or other test environments. When you select **Non-production**, you have the option to select **Enable Try it**. **Try it** allows you to send test API requests directly from the API reference pages.\
     **Important**: You cannot change the client scope after it's created.

6. Select **Create Application**.
   After completing the steps, await confirmation and retrieve your API keys. Sage Intacct will send you a notification to the email that you provided during registration.

After you have approval, you can access your client ID and client secret, which are required for authenticating with the Sage Intacct REST API.

**Tip**: In non-production environments, use the new client ID and secret with **Try it** from the API reference pages to test endpoints.

You can also use the new client ID and secret in the [PHP tutorial](/intacct/docs/1/sage-intacct-rest-api/tutorials/your-first-api-requests/php-oauth2-example) or [Node.js tutorial](/intacct/docs/1/sage-intacct-rest-api/tutorials/your-first-api-requests/js-oauth2-example), to send test requests from the [API reference pages](/intacct/apis/intacct/1/intacct-openapi), or from your own application. To send requests using the Postman application, see the [Working with Postman collections](/intacct/docs/1/sage-intacct-rest-api/tutorials/your-first-api-requests/working-with-postman-collections) tutorial.
