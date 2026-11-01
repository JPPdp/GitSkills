This guide describes how to configure and use Claude Desktop to issue queries to the Sage Intacct MCP Server. Claude is an AI assistant that you can try for free. To learn more, go to [Claude.ai](https://claude.ai/).

You can connect to the Sage Intacct MCP Server using any MCP-compliant client. While the following instructions are geared towards Claude Desktop, setup should be comparable on other clients.

## Prerequisites

Before you can connect to the Sage Intacct MCP Server, you must meet the following requirements.

### Sage Intacct account requirements

You must have an active Web Services Developer license as well as the AI Gateway Add-on subscription to connect to the Sage Intacct MCP Server. This is required to enable AI access to your Sage Intacct data.

Contact your account manager if you need more information.

### REST API authentication setup

For authentication with the Sage Intacct REST API, you need:

* REST API client ID and client secret as outlined in [REST API Quick Start](/intacct/docs/1/sage-intacct-rest-api/get-started/quick-start).
* Your REST API client ID/secret must be tied to an AI-Enabled Web Services Developer License (sender ID).
* Ability to complete the Sage Intacct OAuth flow as described in [OAuth 2.0 authorization](/intacct/docs/1/sage-intacct-rest-api/authorization-and-security/oauth2).
* Your client ID must have these redirect URIs registered:
  * `https://claude.ai/api/mcp/auth_callback`
  * `https://claude.com/api/mcp/auth_callback`

<MessageCard type="info" isTitleDisplayed={false}>
  ### Security notes

  Connections are read-only for safe data exploration.
  Keep your client ID, client secret, and tokens private.
  OAuth tokens expire periodically and may need to be refreshed.
</MessageCard>

***

# Connect to the Sage Intacct MCP Server

The following sections provide details about how to connect. Follow the instructions appropriate for your client type. To issue queries to the Sage Intacct MCP Server, use the base URL as described in the following instructions.

**Base URL**: `https://mcp.intacct.com/mcp`

## Connect using OAuth (Claude Desktop and other OAuth-capable clients)

Use this method if your MCP client supports OAuth-based authentication. This includes Claude Desktop on all plans (Free, Pro, Max, Team, and Enterprise).

Note: Free plan users are limited to one custom connector.

1. Open Claude Desktop.
2. Navigate to **Customize <GreaterThan /> Connectors**.
3. Click the **+** option next to Connectors.
4. Enter the connector details:
   * Name: `Sage Intacct MCP Server`
   * Remote MCP Server URL: `https://mcp.intacct.com/mcp`
5. Expand **Advanced Settings** and provide your:
   * REST API client ID
   * REST API client secret (credentials must be tied to your AI-Enabled Sender ID)
6. Save the connector.
7. Click **Connect**. This launches the Sage Intacct OAuth flow.
   * If the Connect button does not display, click the three dots (⋮) next to the connector, and select **Disconnect**. The Connect button should then display.
8. Enter your Sage Intacct credentials. You’ll be redirected back to Claude Desktop when successful.
9. Verify your connection by prompting Claude with a query such as:
   `Give me the top 10 bills from my Intacct company.`
   <br />If the setup is correct, Claude securely retrieves data from Sage Intacct through the MCP server.

## Connect using a bearer token (non-Claude MCP clients without native OAuth support)

Use this method if you are using a third-party MCP client that does not support OAuth natively. This approach uses a manually generated bearer token passed via a configuration file.

Note: This method does not work with Claude Desktop. Claude Desktop does not support remote MCP servers configured via the `claude_desktop_config.json` file. Claude Desktop users should use the OAuth method described in the previous section.

Before you begin the following steps, you need:

* Node.js installed (download available at [nodejs.org/en/download](https://nodejs.org/en/download)).
* Ability to generate a Bearer token using the REST API as described in [Access token request](/intacct/docs/1/sage-intacct-rest-api/authorization-and-security/oauth2#access-token-request).

1. Generate an access token using your preferred authentication method.
   * Supported authentication methods and the steps to implement them are documented in [OAuth 2.0 authorization](/intacct/docs/1/sage-intacct-rest-api/authorization-and-security/oauth2).
   * For example, you may need client credentials, which you can obtain as described in [Client credentials grant type](/intacct/docs/1/sage-intacct-rest-api/authorization-and-security/oauth2#client-credentials-grant-type).
2. Copy the `access_token` value from the preceding step.
3. Edit your MCP client's configuration to include the access token in the request headers for the Sage Intacct MCP Server URL (`https://mcp.intacct.com/mcp`). The exact steps to access and edit the configuration file will depend on your specific MCP client. Refer to your client's documentation for details on how to add custom MCP server configurations and include authorization headers.
   * Windows users should use the json snippet provided in step 4.
   * macOS users should use the json snippet provided in step 5.
4. On Windows, edit the configuration file by inserting the following settings:

   ```json
     {
       "preferences": {
       "menuBarEnabled": false
     },
     "globalShortcut": "",
     "mcpServers": {
       "Intacct MCP": {
         "command": "cmd",
         "args": [
           "/C",
           "npx",
           "-y",
           "mcp-remote@latest",
           "https://mcp.intacct.com/mcp",
           "--header",
           "Authorization: Bearer <YOUR_BEARER_TOKEN>"
         ]
       }
     }
   }
   ```
5. On macOS, edit the configuration file by inserting the following settings:
   ```json
     {
       "preferences": {
       "menuBarEnabled": false
     },
     "globalShortcut": "",
     "mcpServers": {
       "Intacct MCP": {
         "command": "npx",
         "args": [
           "-y",
           "mcp-remote@latest",
           "https://mcp.intacct.com/mcp",
           "--header",
           "Authorization: Bearer <YOUR_BEARER_TOKEN>"
         ]
       }
     }
   }
   ```
6. On both macOS and Windows, replace `<YOUR_BEARER_TOKEN>` with a valid OAuth 2.0 access token (from Step 2).
7. Save the configuration and restart your MCP client.
8. Test the integration by entering a query like this one in your MCP client:
   `Give me the top 10 bills from my Intacct company.`
   <br />If the setup is correct, your MCP client securely retrieves data from Sage Intacct through the MCP server.
