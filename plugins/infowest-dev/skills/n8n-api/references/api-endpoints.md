# n8n Public API v1 — endpoint reference

Generated from the live spec of n8n.infowest.com (`/api/v1/docs/`, spec version 1.1.1); 117 paths. Regenerate with the same script when the instance upgrades. `*` marks required fields; `(read-only)` fields are rejected in request bodies.

## Contents

Everyday resources first; instance settings and enterprise-only features (SSO, LDAP, promotions, roles, log streaming) at the end.

- [Workflow](#workflow)
- [Executions](#executions)
- [Credential](#credential)
- [Tags](#tags)
- [Variables](#variables)
- [Projects](#projects)
- [Folders](#folders)
- [User](#user)
- [DataTable](#datatable)
- [Audit](#audit)
- [Insights](#insights)
- [SourceControl](#sourcecontrol)
- [Evaluation](#evaluation)
- [CommunityPackage](#communitypackage)
- [N8nPackage](#n8npackage)
- [Discover](#discover)
- [NodeTypePolicy](#nodetypepolicy)
- [Promotions](#promotions)
- [Role](#role)
- [RoleMappingRule](#rolemappingrule)
- [SecurityPolicy](#securitypolicy)
- [SettingsLdap](#settingsldap)
- [SettingsOtel](#settingsotel)
- [SettingsSsoOidc](#settingsssooidc)
- [SettingsSsoSaml](#settingsssosaml)
- [LogStreaming](#logstreaming)
- [Agent](#agent)
- [AiPreference](#aipreference)
- [CredentialTypePolicy](#credentialtypepolicy)
- [SettingsRateLimits](#settingsratelimits)

## Workflow

### `GET /workflows`
Retrieve all workflows. Retrieve all workflows from your instance.

Requires the `workflow:list` API key scope.
Query: `offset` (number, default 0): The number of items to skip before starting to collect the result set.; `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `active` (string enum ['true', 'false']); `tags` (string); `name` (string); `projectId` (string); `excludePinnedData` (string enum ['true', 'false'], default false); `includeParentFolder` (string enum ['true', 'false'], default false): Set to `true` to add `parentFolder` to each workflow. `parentFolder` holds the folder `id`, or is `null` at the project root.
Returns 200: {data*: [{id, name, active, activeVersionId, createdAt, updatedAt, isArchived, versionId, triggerCount, nodes, connections, nodeGroups, settings, staticData, pinData, meta, tags, shared, activeVersion, parentFolder}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /workflows`
Create a workflow. Create a workflow in your instance.

Requires the `workflow:create` API key scope.
Body: {id: string (read-only), name*: string, active: boolean (read-only), activeVersionId: string (read-only), createdAt: string (read-only), updatedAt: string (read-only), isArchived: boolean (read-only), versionId: string (read-only), triggerCount: integer (read-only), nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags, extendsCredential, createdAt, updatedAt}], connections*: object, settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, nodeGroups: [{id, name, description, nodeIds}], staticData: string | object | any, pinData: object, projectId: string, parentFolderId: string, meta: {onboardingId, templateId, instanceId, templateCredsSetupCompleted} (read-only), tags: [{id, name, createdAt, updatedAt}] (read-only), shared: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt} (read-only), description: string}
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], shared*: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}, parentFolder*: {id, name, parentFolderId, createdAt, updatedAt}}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `GET /workflows/{workflowId}`
Retrieve a workflow. Retrieve a workflow.

Requires the `workflow:read` API key scope.
Query: `excludePinnedData` (string enum ['true', 'false'], default false)
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], shared*: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}, parentFolder*: {id, name, parentFolderId, createdAt, updatedAt}}
Errors: 400, 401, 403, 404, 429

### `PUT /workflows/{workflowId}`
Update a workflow. Update a workflow. If the workflow is published, the updated version will be automatically re-published unless `publishIfActive` is set to `false`. Because that re-publication puts a new version live, it additionally requires the `workflow:activate` API key scope and the `workflow:publish` project permission. A caller without either can still save: the new version is stored as a draft and the response is a `403` naming the missing permission, leaving the published version live. Saving an unpublished workflow, or saving with `publishIfActive=false`, only needs `workflow:update`.

Requires the `workflow:update` API key scope.
Query: `publishIfActive` (string enum ['true', 'false'], default true): Whether to publish the update if the workflow is currently published. Set to `false` to save the change as a draft on the existing published version instead of releasing it. Has no effect on a workflow that isn't currently published.
Body: {id: string (read-only), name*: string, active: boolean (read-only), activeVersionId: string (read-only), createdAt: string (read-only), updatedAt: string (read-only), isArchived: boolean (read-only), versionId: string (read-only), triggerCount: integer (read-only), nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags, extendsCredential, createdAt, updatedAt}], connections*: object, settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, nodeGroups: [{id, name, description, nodeIds}], staticData: string | object | any, pinData: object, parentFolderId: string, meta: {onboardingId, templateId, instanceId, templateCredsSetupCompleted} (read-only), tags: [{id, name, createdAt, updatedAt}] (read-only), shared: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt} (read-only), description: string}
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `DELETE /workflows/{workflowId}`
Delete a workflow. Delete a workflow.

Requires the `workflow:delete` API key scope.
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], shared*: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 401, 403, 404, 409, 429

### `POST /workflows/{workflowId}/archive`
Archive a workflow. Soft-deletes a workflow by archiving it. Idempotent: archiving an already archived workflow returns 200 with the current workflow.

Requires the `workflow:delete` API key scope.
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], shared*: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 401, 403, 404, 429

### `POST /workflows/{workflowId}/unarchive`
Unarchive a workflow. Restores an archived workflow.

Requires the `workflow:delete` API key scope.
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], shared*: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 400, 401, 403, 404, 429

### `PUT /workflows/{workflowId}/transfer`
Transfer a workflow to another project. Transfer a workflow to another project.

Requires the `workflow:move` API key scope.
Body: {destinationProjectId*: string}
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 415, 429

### `POST /workflows/{workflowId}/publish`
Publish a workflow. Publish a workflow. In n8n v1, this action was termed activating a workflow.

Requires the `workflow:activate` API key scope.
Body: {versionId: string, name: string, description: string}
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 400, 401, 403, 404, 409, 415, 429

### `POST /workflows/{workflowId}/unpublish`
Unpublish a workflow. Unpublish a workflow. In n8n v1, this action was termed deactivating a workflow.

Requires the `workflow:deactivate` API key scope.
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], shared*: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 401, 403, 404, 429

### `POST /workflows/{workflowId}/activate`
Publish a workflow. Deprecated: use POST /workflows/{id}/publish instead. Publish a workflow. In n8n v1, this action was termed activating a workflow.

Requires the `workflow:activate` API key scope.
Body: {versionId: string, name: string, description: string}
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 400, 401, 403, 404, 409, 415, 429

### `POST /workflows/{workflowId}/deactivate`
Deactivate a workflow. Deprecated: use POST /workflows/{id}/unpublish instead. Deactivate a workflow.

Requires the `workflow:deactivate` API key scope.
Returns 200: {id*: string, name*: string, description*: string, active*: boolean, activeVersionId*: string, createdAt*: string, updatedAt*: string, isArchived*: boolean, versionId*: string, versionCounter*: number, sourceWorkflowId*: string, triggerCount*: number, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], settings*: {saveExecutionProgress, saveManualExecutions, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, errorWorkflow, timezone, executionOrder, binaryMode, engineType, callerPolicy, callerIds, timeSavedMode, timeSavedPerExecution, redactionPolicy, redactCallerExecutions, availableInMCP, customTelemetryTags, credentialResolverId}, staticData*: object, pinData: object, meta*: {onboardingId, templateId, instanceId, templateCredsSetupCompleted}, tags: [{id, name, createdAt, updatedAt}], shared*: [{role, workflowId, projectId, project, createdAt, updatedAt}], activeVersion*: {versionId, workflowId, nodes, connections, nodeGroups, authors, name, description, autosaved, createdAt, updatedAt, workflowPublishHistory}}
Errors: 401, 403, 404, 429

### `GET /workflows/{workflowId}/history`
Retrieve workflow version history. Returns a paginated list of workflow versions (version IDs and metadata) for a workflow.

Requires the `workflow:read` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{versionId, workflowId, authors, name, description, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `GET /workflows/{workflowId}/versions/{workflowVersionId}`
Retrieve a workflow version. Retrieve a single version of a workflow from its version history.

Requires the `workflow:read` API key scope.
Returns 200: {versionId*: string, workflowId*: string, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups*: [{id, name, description, nodeIds}], authors*: string, name*: string, description*: string, createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429

### `GET /workflows/{workflowId}/tags`
Get workflow tags. Get workflow tags.

Requires the `workflowTags:list` API key scope.
Returns 200: [{id*: string (read-only), name*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}]
Errors: 400, 401, 403, 404, 429

### `PUT /workflows/{workflowId}/tags`
Update tags of a workflow. Update tags of a workflow.

Requires the `workflowTags:update` API key scope.
Body: [{id*: string}]
Returns 200: [{id*: string (read-only), name*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}]
Errors: 400, 401, 403, 404, 415, 429

### `GET /workflows/{workflowId}/dependencies`
List workflow dependencies. List the credentials, data tables, sub-workflows and error workflow that the workflow uses, and the workflows and agents that use the workflow.

Requires the `workflow:read` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{type, id, name, projectId}], nextCursor*: string, inaccessibleCount*: integer}
Errors: 400, 401, 403, 404, 429

### `POST /workflows/{workflowId}/run`
Run a workflow with existing run data. Start a manual execution of the latest saved version of a workflow. n8n reuses the given run data and runs the nodes up to the destination node. The call returns when the execution starts. It does not wait for the execution to finish. The user must also have the `workflow:execute` project scope.

Requires the `workflow:execute` API key scope.
Body: {runData*: object, destinationNode*: {nodeName, mode}, dirtyNodeNames: [string]}
Returns 200: {executionId*: string}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `GET /workflows/{workflowId}/{workflowVersionId}`
Retrieves a specific version of a workflow. Deprecated: use GET /workflows/{workflowId}/versions/{workflowVersionId} instead. Retrieves a specific version of a workflow from workflow history.

Requires the `workflow:read` API key scope.
Returns 200: {versionId*: string, workflowId*: string, nodes*: [{id, name, webhookId, disabled, notesInFlow, notes, type, typeVersion, executeOnce, alwaysOutputData, retryOnFail, maxTries, waitBetweenTries, continueOnFail, onError, position, parameters, credentials, customTelemetryTags}], connections*: object, nodeGroups: [{id, name, description, nodeIds}], authors*: string, name: string, description: string, createdAt: string, updatedAt: string}
Errors: 401, 403, 404, 429

## Executions

### `GET /executions`
Retrieve all executions. Retrieve all executions from your instance.

Requires the `execution:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `includeData` (string enum ['true', 'false'], default false): Whether or not to include the execution's detailed data.; `ignoreDataSizeLimit` (string enum ['true', 'false'], default false): Whether to return the full execution data even if it exceeds the configured size limit (EXECUTIONS_DATA_MAX_DISPLAY_SIZE). Oversized executions are otherwise returned without their data.; `redactExecutionData` (string enum ['true', 'false']): Controls execution data redaction. When `true`, execution output data is always redacted. When `false`, requests unredacted (revealed) data — requires the `execution:reveal` scope. When omitted, follows the workflow redaction policy.; `status` (string enum ['canceled', 'crashed', 'error', 'new', 'running', 'success', 'unknown', 'waiting']): Status to filter the executions by.; `workflowId` (string): Workflow to filter the executions by.; `projectId` (string); `startedAfter` (string): Only return executions that started after this time.; `startedBefore` (string): Only return executions that started before this time.
Returns 200: {data*: [{id, finished, mode, retryOf, retrySuccessId, status, startedAt, stoppedAt, workflowId, waitTill, storedAt, jsonSizeBytes, workflowVersionId, data, workflowData, customData, dataTooLargeToDisplay}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `GET /executions/{executionId}`
Retrieve an execution. Retrieve an execution from your instance.

Requires the `execution:read` API key scope.
Query: `includeData` (string enum ['true', 'false'], default false): Whether or not to include the execution's detailed data.; `ignoreDataSizeLimit` (string enum ['true', 'false'], default false): Whether to return the full execution data even if it exceeds the configured size limit (EXECUTIONS_DATA_MAX_DISPLAY_SIZE). Oversized executions are otherwise returned without their data.; `redactExecutionData` (string enum ['true', 'false']): Controls execution data redaction. When `true`, execution output data is always redacted. When `false`, requests unredacted (revealed) data — requires the `execution:reveal` scope. When omitted, follows the workflow redaction policy.
Returns 200: {id*: string, finished*: boolean, mode*: cli|error|integrated|internal|manual|retry|trigger|webhook|evaluation|chat|agent enum ['cli', 'error', 'integrated', 'internal', 'manual', 'retry', 'trigger', 'webhook', 'evaluation', 'chat', 'agent'], retryOf*: string, retrySuccessId*: string, status*: canceled|crashed|error|new|running|success|unknown|waiting enum ['canceled', 'crashed', 'error', 'new', 'running', 'success', 'unknown', 'waiting'], createdAt*: string, startedAt*: string, stoppedAt*: string, deletedAt*: string, workflowId*: string, waitTill*: string, storedAt*: db|fs|s3|az enum ['db', 'fs', 's3', 'az'], tracingContext*: {traceparent, tracestate}, deduplicationKey*: string, jsonSizeBytes*: number, binaryDataSizeBytes*: number, workflowVersionId*: string, usedPrivateCredentials*: boolean, data: {redactionInfo}, customData: object, workflowData: object, dataTooLargeToDisplay: boolean}
Errors: 400, 401, 403, 404, 429

### `DELETE /executions/{executionId}`
Delete an execution. Deletes an execution from your instance.

Requires the `execution:delete` API key scope.
Returns 200: {id*: number, finished*: boolean, mode*: cli|error|integrated|internal|manual|retry|trigger|webhook|evaluation|chat|agent enum ['cli', 'error', 'integrated', 'internal', 'manual', 'retry', 'trigger', 'webhook', 'evaluation', 'chat', 'agent'], retryOf*: string, retrySuccessId*: string, status*: canceled|crashed|error|new|running|success|unknown|waiting enum ['canceled', 'crashed', 'error', 'new', 'running', 'success', 'unknown', 'waiting'], createdAt*: string, startedAt*: string, stoppedAt*: string, deletedAt*: string, workflowId*: string, waitTill*: string, storedAt*: db|fs|s3|az enum ['db', 'fs', 's3', 'az'], tracingContext*: {traceparent, tracestate}, deduplicationKey*: string, jsonSizeBytes*: number, binaryDataSizeBytes*: number, workflowVersionId*: string, usedPrivateCredentials*: boolean}
Errors: 400, 401, 403, 404, 429

### `GET /executions/{executionId}/tags`
Get execution tags. Get annotation tags for an execution.

Requires the `executionTags:list` API key scope.
Returns 200: [{id*: string (read-only), name*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}]
Errors: 400, 401, 403, 404, 429

### `PUT /executions/{executionId}/tags`
Update tags of an execution. Update annotation tags of an execution.

Requires the `executionTags:update` API key scope.
Body: [{id*: string}]
Returns 200: [{id*: string (read-only), name*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}]
Errors: 400, 401, 403, 404, 415, 429

### `POST /executions/stop`
Stop multiple executions. Stop multiple executions from your instance based on filter criteria.

Requires the `execution:stop` API key scope.
Body: {status*: [queued|running|waiting], workflowId: string, startedAfter: string, startedBefore: string}
Returns 200: {stopped*: integer}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `POST /executions/{executionId}/stop`
Stop an execution. Stop an execution by id.

Requires the `execution:stop` API key scope.
Returns 200: {mode*: cli|error|integrated|internal|manual|retry|trigger|webhook|evaluation|chat|agent enum ['cli', 'error', 'integrated', 'internal', 'manual', 'retry', 'trigger', 'webhook', 'evaluation', 'chat', 'agent'], startedAt*: string, stoppedAt: string, finished*: boolean, status*: canceled|crashed|error|new|running|success|unknown|waiting enum ['canceled', 'crashed', 'error', 'new', 'running', 'success', 'unknown', 'waiting']}
Errors: 400, 401, 403, 404, 409, 422, 429

### `POST /executions/{executionId}/retry`
Retry an execution. Retry an execution from your instance.

Requires the `execution:retry` API key scope.
Body: {loadWorkflow: boolean}
Returns 200: {id*: string, mode*: cli|error|integrated|internal|manual|retry|trigger|webhook|evaluation|chat|agent enum ['cli', 'error', 'integrated', 'internal', 'manual', 'retry', 'trigger', 'webhook', 'evaluation', 'chat', 'agent'], startedAt*: string, workflowId*: string, finished*: boolean, retryOf*: string, status*: canceled|crashed|error|new|running|success|unknown|waiting enum ['canceled', 'crashed', 'error', 'new', 'running', 'success', 'unknown', 'waiting'], waitTill: string, data: {redactionInfo}, workflowData: object, customData: object, annotation: {id, vote, tags}, storedAt*: db|fs|s3|az enum ['db', 'fs', 's3', 'az']}
Errors: 400, 401, 403, 404, 409, 415, 422, 429


## Credential

### `GET /credentials`
List credentials. Retrieve all credentials from your instance. Only available for the instance owner and admin. Credential data (secrets) is not included.

Requires the `credential:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, name, type, createdAt, updatedAt, shared}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /credentials`
Create a credential. Creates a credential that can be used by nodes of the specified type.

Requires the `credential:create` API key scope.
Body: {id: string, name*: string, description: string, type*: string, data*: object, isResolvable: boolean, createdAt: string (read-only), updatedAt: string (read-only), projectId: string}
Returns 200: {id*: string, name*: string, type*: string, isManaged*: boolean, isGlobal*: boolean, isResolvable*: boolean, resolvableAllowFallback*: boolean, resolverId*: string, createdAt*: string, updatedAt*: string, description: string}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `GET /credentials/{credentialId}`
Get credential by ID. Retrieves a credential by ID. Credential data (secrets) is not included.

Requires the `credential:read` API key scope.
Returns 200: {id*: string, name*: string, type*: string, isManaged*: boolean, isGlobal*: boolean, isResolvable*: boolean, resolvableAllowFallback*: boolean, resolverId*: string, createdAt*: string, updatedAt*: string, description: string}
Errors: 401, 403, 404, 429

### `PATCH /credentials/{credentialId}`
Update credential by ID. Updates an existing credential. You must be the owner of the credential.

Requires the `credential:update` API key scope.
Body: {name: string, description: string, type: string, data: object, isGlobal: boolean, isResolvable: boolean, isPartialData: boolean}
Returns 200: {id*: string, name*: string, type*: string, isManaged*: boolean, isGlobal*: boolean, isResolvable*: boolean, resolvableAllowFallback*: boolean, resolverId*: string, createdAt*: string, updatedAt*: string, description: string}
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /credentials/{credentialId}`
Delete credential by ID. Deletes a credential from your instance. You must be the owner of the credential.

Requires the `credential:delete` API key scope.
Returns 200: {id*: string, name*: string, type*: string, isManaged*: boolean, isGlobal*: boolean, isResolvable*: boolean, resolvableAllowFallback*: boolean, resolverId*: string, createdAt*: string, updatedAt*: string, description: string, usageScope*: project|instance enum ['project', 'instance']}
Errors: 401, 403, 404, 429

### `PUT /credentials/{credentialId}/transfer`
Transfer a credential to another project. Transfer a credential to another project.

Requires the `credential:move` API key scope.
Body: {destinationProjectId*: string}
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 415, 429

### `POST /credentials/{credentialId}/test`
Test credential by ID. Tests a credential by ID using the stored credential data.

Requires the `credential:read` API key scope.
Returns 200: {status*: OK|Error enum ['OK', 'Error'], message*: string}
Errors: 401, 403, 404, 429

### `GET /credentials/schema/{credentialTypeName}`
Show credential data schema.
Returns 200: {additionalProperties*: False enum [False], type*: object enum ['object'], properties*: object, required*: [string], allOf: [any]}
Errors: 401, 404, 429

### `GET /credentials/{credentialId}/dependencies`
List credential dependencies. List the workflows and agents that use the credential.

Requires the `credential:read` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{type, id, name, projectId}], nextCursor*: string, inaccessibleCount*: integer}
Errors: 400, 401, 403, 404, 429


## Tags

### `GET /tags`
Retrieve all tags. Retrieve all tags from your instance.

Requires the `tag:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, name, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /tags`
Create a tag. Create a tag in your instance.

Requires the `tag:create` API key scope.
Body: {id: string (read-only), name*: string, createdAt: string (read-only), updatedAt: string (read-only)}
Returns 201: {id*: string (read-only), name*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}
Errors: 400, 401, 403, 409, 415, 422, 429

### `GET /tags/{tagId}`
Retrieves a tag. Retrieves a tag.

Requires the `tag:read` API key scope.
Returns 200: {id*: string (read-only), name*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}
Errors: 401, 403, 404, 429

### `PUT /tags/{tagId}`
Update a tag. Update a tag.

Requires the `tag:update` API key scope.
Body: {id: string (read-only), name*: string, createdAt: string (read-only), updatedAt: string (read-only)}
Returns 200: {id*: string (read-only), name*: string, createdAt: string (read-only), updatedAt: string (read-only)}
Errors: 400, 401, 403, 404, 409, 415, 429

### `DELETE /tags/{tagId}`
Delete a tag. Deletes a tag.

Requires the `tag:delete` API key scope.
Returns 200: {id*: string (read-only), name*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}
Errors: 401, 403, 404, 429


## Variables

### `GET /variables`
Retrieve variables. Retrieve variables from your instance.

Requires the `variable:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `projectId` (string); `state` (string enum ['empty'])
Returns 200: {data*: [{id, key, value, type, project}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /variables`
Create a variable. Create a variable in your instance.

Requires the `variable:create` API key scope.
Body: {id: string (read-only), key*: string, value*: string, type: string (read-only), projectId: string}
Returns 201: Operation successful.
Errors: 400, 401, 403, 409, 415, 422, 429

### `PUT /variables/{id}`
Update a variable. Update a variable from your instance.

Requires the `variable:update` API key scope.
Body: {id: string (read-only), key*: string, value*: string, type: string (read-only), projectId: string}
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /variables/{id}`
Delete a variable. Delete a variable from your instance.

Requires the `variable:delete` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 429


## Projects

### `GET /projects`
Retrieve projects. Retrieve projects from your instance.

Requires the `project:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, name, type, icon, description, customTelemetryTags, creatorId, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /projects`
Create a project. Create a team project on your instance.

Requires the `project:create` API key scope.
Body: {name*: string, id: string, icon: {type, value, color}, description: string, customTelemetryTags: [{key, value}], type: string (read-only)}
Returns 201: {id*: string (read-only), name*: string, type*: personal|team enum ['personal', 'team'] (read-only), icon*: {type, value, color}, description*: string, customTelemetryTags*: [{key, value}], creatorId*: string, createdAt*: string (read-only), updatedAt*: string (read-only), role*: string, scopes*: [string]}
Errors: 400, 401, 403, 409, 415, 422, 429

### `PUT /projects/{projectId}`
Update a project. Update a project on your instance.

Requires the `project:update` API key scope.
Body: {name*: string, id: string (read-only), type: string (read-only)}
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /projects/{projectId}`
Delete a project. Delete a project from your instance.

Requires the `project:delete` API key scope.
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 429

### `GET /projects/{projectId}/users`
List project members. Returns a list of all members of a project including their role.

Requires the `user:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, email, firstName, lastName, createdAt, updatedAt, role}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `POST /projects/{projectId}/users`
Add one or more users to a project. Add one or more users to a project on your instance.

Requires the `project:manageMembers` API key scope.
Body: {relations*: [{userId, role}]}
Returns 201: Operation successful.
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `PATCH /projects/{projectId}/users/{userId}`
Change a user's role in a project. Change a user's role in a project.

Requires the `project:manageMembers` API key scope.
Body: {role*: string}
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /projects/{projectId}/users/{userId}`
Delete a user from a project. Delete a user from a project on your instance.

Requires the `project:manageMembers` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 429


## Folders

### `GET /projects/{projectId}/folders`
Retrieve folders. Retrieve folders within a project. Supports filtering, sorting, field selection, and pagination.

Requires the `folder:list` API key scope.
Query: `filter` (string): JSON-encoded filter object. Supported fields — parentFolderId, name, tags (array of tag names), excludeFolderIdAndDescendants.; `select` (string): JSON-encoded array of fields to include. Valid fields — id, name, createdAt, updatedAt, project, tags, parentFolder, workflowCount, subFolderCount, path.; `sortBy` (string enum ['name:asc', 'name:desc', 'createdAt:asc', 'createdAt:desc', 'updatedAt:asc', 'updatedAt:desc']): Sort order for results.; `skip` (string): Number of items to skip for pagination. Defaults to 0.; `take` (string): Number of items to return. Defaults to 10.
Returns 200: {count*: integer, data*: [{id, name, parentFolderId, createdAt, updatedAt, homeProject, parentFolder, tags, workflowCount, subFolderCount, path}]}
Errors: 400, 401, 403, 404, 429

### `POST /projects/{projectId}/folders`
Create a folder. Create a folder within a project.

Requires the `folder:create` API key scope.
Body: {name*: string, parentFolderId: string}
Returns 201: {id*: string (read-only), name*: string, parentFolderId*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `GET /projects/{projectId}/folders/{folderId}`
Get folder details. Get folder details including sub-folder and workflow counts.

Requires the `folder:read` API key scope.
Returns 200: {id*: string (read-only), name*: string, parentFolderId*: string, createdAt*: string (read-only), updatedAt*: string (read-only), totalSubFolders*: integer, totalWorkflows*: integer}
Errors: 401, 403, 404, 429

### `PATCH /projects/{projectId}/folders/{folderId}`
Update a folder. Update folder name or parent folder.

Requires the `folder:update` API key scope.
Body: {name: string, parentFolderId: string}
Returns 200: {id*: string (read-only), name*: string, parentFolderId*: string, createdAt*: string (read-only), updatedAt*: string (read-only)}
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /projects/{projectId}/folders/{folderId}`
Delete a folder. Delete a folder within a project. When `transferToFolderId` is provided, workflows and sub-folders are moved to the target folder before deletion. When omitted, workflows are moved to the project root and archived, and child folders are deleted.

Requires the `folder:delete` API key scope.
Query: `transferToFolderId` (string): Optional target folder ID to move workflows and sub-folders into before deleting.
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 429


## User

### `GET /users`
Retrieve all users. Retrieve all users from your instance. Only available for the instance owner.

Requires the `user:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `includeRole` (string enum ['true', 'false'], default false); `projectId` (string)
Returns 200: {data*: [{id, email, firstName, lastName, isPending, createdAt, updatedAt, mfaEnabled, role}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `POST /users`
Create multiple users. Create one or more users.

Requires the `user:create` API key scope.
Body: [{email*: string, role: global:admin|global:member|global:chatUser | string}]
Returns 201: [{user*: {id, email, inviteAcceptUrl, emailSent, role}, error: string (read-only)}]
Errors: 400, 401, 403, 409, 415, 422, 429

### `GET /users/{userId}`
Get user by ID/Email. Retrieve a user from your instance. Only available for the instance owner.

Requires the `user:read` API key scope.
Query: `includeRole` (string enum ['true', 'false'], default false)
Returns 200: {id*: string (read-only), email*: string, firstName*: string (read-only), lastName*: string (read-only), isPending*: boolean (read-only), createdAt*: string (read-only), updatedAt*: string (read-only), mfaEnabled*: boolean (read-only), role: string (read-only)}
Errors: 400, 401, 403, 404, 429

### `DELETE /users/{userId}`
Delete user. Delete a user from your instance.

Requires the `user:delete` API key scope.
Query: `transferId` (string): ID of the project to transfer the deleted user's workflows and credentials to. Omit to delete those resources instead of transferring them.
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 429

### `PATCH /users/{userId}/role`
Change a user's global role. Change a user's global role

Requires the `user:changeRole` API key scope.
Body: {newRoleName*: global:admin|global:member|global:chatUser | string}
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 415, 429


## DataTable

### `GET /data-tables`
List all data tables. Retrieve a list of all data tables with optional filtering, sorting, and pagination. Each table includes `sizeBytes`, the value the `size` sort option orders by.

Requires the `dataTable:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `filter` (string): JSON string of filter conditions; `sortBy` (string enum ['name:asc', 'name:desc', 'createdAt:asc', 'createdAt:desc', 'updatedAt:asc', 'updatedAt:desc', 'size:asc', 'size:desc']): Sort format: field:asc or field:desc
Returns 200: {data*: [{id, name, columns, projectId, createdAt, updatedAt, sizeBytes}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /data-tables`
Create a new data table. Create a new data table in your personal project or a team project you have access to.

Requires the `dataTable:create` API key scope.
Body: {name*: string, columns*: [{name, type, csvColumnName}], projectId: string, fileId: string, hasHeaders: boolean}
Returns 201: {id*: string, name*: string, columns*: [{id, name, type, index, createdAt, updatedAt}], projectId*: string, createdAt*: string, updatedAt*: string, sizeBytes*: integer}
Errors: 400, 401, 403, 409, 415, 422, 429

### `GET /data-tables/{dataTableId}`
Get a data table. Retrieve a specific data table by ID.

Requires the `dataTable:read` API key scope.
Returns 200: {id*: string, name*: string, columns*: [{id, name, type, index, createdAt, updatedAt}], projectId*: string, createdAt*: string, updatedAt*: string, sizeBytes*: integer}
Errors: 401, 403, 404, 429

### `PATCH /data-tables/{dataTableId}`
Update a data table. Update a data table's name.

Requires the `dataTable:update` API key scope.
Body: {name*: string}
Returns 200: {id*: string, name*: string, columns*: [{id, name, type, index, createdAt, updatedAt}], projectId*: string, createdAt*: string, updatedAt*: string, sizeBytes*: integer}
Errors: 400, 401, 403, 404, 409, 415, 429

### `DELETE /data-tables/{dataTableId}`
Delete a data table. Delete a data table. This will also delete all rows in the table.

Requires the `dataTable:delete` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 429

### `GET /data-tables/{dataTableId}/dependencies`
List data table dependencies. List the workflows that use the data table.

Requires the `dataTable:read` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{type, id, name, projectId}], nextCursor*: string, inaccessibleCount*: integer}
Errors: 400, 401, 403, 404, 429

### `GET /data-tables/{dataTableId}/columns`
List columns of a data table. Retrieve all columns for a specific data table.

Requires the `dataTableColumn:read` API key scope.
Returns 200: [{id*: string, name*: string, type*: string|number|boolean|date enum ['string', 'number', 'boolean', 'date'], index*: integer, createdAt*: string, updatedAt*: string, dataTableId*: string}]
Errors: 401, 403, 404, 429

### `POST /data-tables/{dataTableId}/columns`
Add a column to a data table. Add a new column to an existing data table.

Requires the `dataTableColumn:create` API key scope.
Body: {name*: string, type*: string|number|boolean|date enum ['string', 'number', 'boolean', 'date'], index: integer}
Returns 201: {id*: string, name*: string, type*: string|number|boolean|date enum ['string', 'number', 'boolean', 'date'], index*: integer, createdAt*: string, updatedAt*: string, dataTableId*: string}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `PATCH /data-tables/{dataTableId}/columns/{columnId}`
Update a column. Rename and/or reorder a column in a data table.

Requires the `dataTableColumn:update` API key scope.
Body: {name: string, index: integer}
Returns 200: {id*: string, name*: string, type*: string|number|boolean|date enum ['string', 'number', 'boolean', 'date'], index*: integer, createdAt*: string, updatedAt*: string, dataTableId*: string}
Errors: 400, 401, 403, 404, 409, 415, 429

### `DELETE /data-tables/{dataTableId}/columns/{columnId}`
Delete a column. Remove a column from a data table. This will also delete all data in the column.

Requires the `dataTableColumn:delete` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 429

### `GET /data-tables/{dataTableId}/rows`
List rows of a data table. Retrieve rows from a data table with optional filtering, sorting, and pagination.

Requires the `dataTableRow:read` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `filter` (string): JSON string of filter conditions; `sortBy` (string): Sort format: columnName:asc or columnName:desc; `search` (string): Search text across all string columns
Returns 200: {data*: [{id, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `POST /data-tables/{dataTableId}/rows`
Insert rows into a data table. Insert one or more rows into a data table.

Requires the `dataTableRow:create` API key scope.
Body: {data*: [object], returnType: all | count | id}
Returns 200: {success*: True enum [True], insertedRows*: integer} | [{id*: integer}] | [{id*: integer, createdAt*: string, updatedAt*: string}]
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `POST /data-tables/{dataTableId}/rows/upsert`
Upsert a row in a data table. Update an existing row, or insert a new one if no row matches the filter conditions.

Requires the `dataTableRow:upsert` API key scope.
Body: {filter*: {type, filters}, data*: object, returnData: boolean, dryRun: boolean}
Returns 200: boolean | [{id*: integer, createdAt*: string, updatedAt*: string, dryRunState*: before|after enum ['before', 'after']}] | [{id*: integer, createdAt*: string, updatedAt*: string}]
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `PATCH /data-tables/{dataTableId}/rows/update`
Update rows in a data table. Update rows matching filter conditions in a data table.

Requires the `dataTableRow:update` API key scope.
Body: {filter*: {type, filters}, data*: object, returnData: boolean, dryRun: boolean}
Returns 200: boolean | [{id*: integer, createdAt*: string, updatedAt*: string, dryRunState*: before|after enum ['before', 'after']}] | [{id*: integer, createdAt*: string, updatedAt*: string}]
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /data-tables/{dataTableId}/rows/clear`
Clear all rows from a data table. Permanently delete all rows from a data table. The table structure is retained. This action cannot be undone.

Requires the `dataTableRow:delete` API key scope.
Returns 200: {deletedCount*: integer}
Errors: 401, 403, 404, 429

### `DELETE /data-tables/{dataTableId}/rows/delete`
Delete rows from a data table. Delete rows matching filter conditions from a data table. Filter is required to prevent accidental deletion of all data.

Requires the `dataTableRow:delete` API key scope.
Query: `filter`* (string): JSON string of filter conditions. Required to prevent accidental deletion of all data.; `returnData` (string enum ['true', 'false'], default false): If true, return the deleted rows. If false, return true on success.; `dryRun` (string enum ['true', 'false'], default false): If true, preview which rows would be deleted without actually deleting them.
Returns 200: boolean | [{id*: integer, createdAt*: string, updatedAt*: string, dryRunState*: before|after enum ['before', 'after']}] | [{id*: integer, createdAt*: string, updatedAt*: string}]
Errors: 400, 401, 403, 404, 429


## Audit

### `POST /audit`
Generate an audit. Generate a security audit for your n8n instance.

Requires the `securityAudit:generate` API key scope.
Body: {additionalOptions: {daysAbandonedWorkflow, categories}}
Returns 200: {Credentials Risk Report: {risk, sections}, Database Risk Report: {risk, sections}, Filesystem Risk Report: {risk, sections}, Nodes Risk Report: {risk, sections}, Instance Risk Report: {risk, sections}} | [any]
Errors: 400, 401, 403, 409, 415, 422, 429, 500


## Insights

### `GET /insights/summary`
Retrieve insights summary. Retrieve the insights summary for the selected date range.

Requires the `insights:read` API key scope.
Query: `startDate` (string): ISO 8601 start date. Defaults to 7 days ago.; `endDate` (string): ISO 8601 end date. Defaults to now.; `projectId` (string): Project identifier to filter insights by project.
Returns 200: {total*: {value, deviation, unit}, failed*: {value, deviation, unit}, failureRate*: {value, deviation, unit}, timeSaved*: {value, deviation, unit}, averageRunTime*: {value, deviation, unit}}
Errors: 400, 401, 403, 429


## SourceControl

### `GET /source-control/status`
Preview pending source control changes. Previews the pending changes between the instance and the connected Git branch in either the `push` or `pull` direction.

Requires the `sourceControl:read` API key scope.
Query: `direction`* (string enum ['push', 'pull'])
Returns 200: {data*: [{file, id, name, type, status, location, conflict, updatedAt, pushed, isLocalPublished, isRemoteArchived, parentFolderId, folderPath, remoteFolderPath, owner, publishingError, publishingErrorDetails, contentImportPolicy}]}
Errors: 400, 401, 403, 429

### `POST /source-control/push`
Push local source control changes. Commits and pushes the selected files to the connected Git branch. Each entry in `fileNames` is resolved against a fresh preview of the pending changes.

Requires the `sourceControl:push` API key scope.
Body: {commitMessage*: string, fileNames*: [{id, type}], force: boolean}
Returns 200: {data*: [{file, id, name, type, status, location, conflict, updatedAt, pushed, isLocalPublished, isRemoteArchived, parentFolderId, folderPath, remoteFolderPath, owner, publishingError, publishingErrorDetails, contentImportPolicy}]}
Errors: 400, 401, 403, 409, 415, 422, 429

### `POST /source-control/pull`
Pull changes from the remote repository. Fetches changes from the connected Git branch into the instance.

Requires the `sourceControl:pull` API key scope.
Body: {force: boolean, autoPublish: none|all|published enum ['none', 'all', 'published']}
Returns 200: [{file*: string, id*: string, name*: string, type*: credential|workflow|tags|variables|file|folders|project|datatable enum ['credential', 'workflow', 'tags', 'variables', 'file', 'folders', 'project', 'datatable'], status*: new|modified|deleted|created|renamed|conflicted|ignored|staged|unknown enum ['new', 'modified', 'deleted', 'created', 'renamed', 'conflicted', 'ignored', 'staged', 'unknown'], location*: local|remote enum ['local', 'remote'], conflict*: boolean, updatedAt*: string, pushed: boolean, isLocalPublished: boolean, isRemoteArchived: boolean, parentFolderId: string, folderPath: [string], remoteFolderPath: [string], owner: {type, projectId, projectName}, publishingError: string, publishingErrorDetails: {reason, workflowReviewRequestId, versionId}, contentImportPolicy: {violations, checkErrors}}]
Errors: 400, 401, 403, 409, 415, 422, 429


## Evaluation

### `GET /workflows/{workflowId}/test-runs`
Retrieve test runs. Retrieve the evaluation test runs of a workflow.

Requires the `testRun:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `status` (string enum ['new', 'running', 'completed', 'error', 'cancelled']): Status to filter the test runs by.
Returns 200: {data*: [{id, status, runAt, completedAt, metrics, errorCode, errorDetails, finalResult, testCaseCount, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `POST /workflows/{workflowId}/test-runs`
Trigger a test run. Start a new evaluation test run for a workflow. The workflow must contain a configured evaluation trigger. The user must also have the `workflow:execute` project scope.

Requires the `testRun:create` API key scope.
Returns 201: {id*: string, status*: new|running|completed|error|cancelled enum ['new', 'running', 'completed', 'error', 'cancelled'], createdAt*: string}
Errors: 400, 401, 402, 403, 404, 409, 422, 429

### `GET /workflows/{workflowId}/test-runs/{runId}`
Retrieve a test run. Retrieve a single evaluation test run of a workflow, including its aggregated metrics and final result.

Requires the `testRun:read` API key scope.
Returns 200: {id*: string, status*: new|running|completed|error|cancelled enum ['new', 'running', 'completed', 'error', 'cancelled'], runAt*: string, completedAt*: string, metrics*: object, errorCode*: string, errorDetails*: object, finalResult*: success|error|warning enum ['success', 'error', 'warning'], testCaseCount*: integer, createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429

### `GET /workflows/{workflowId}/test-runs/{runId}/test-cases`
Retrieve test run cases. Retrieve the per-case results of an evaluation test run.

Requires the `testRun:read` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, status, runAt, completedAt, metrics, errorCode, errorDetails, inputs, outputs, executionId}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `POST /workflows/{workflowId}/test-runs/{runId}/cancel`
Cancel a test run. Cancel a running evaluation test run of a workflow. The user must also have the `workflow:execute` project scope.

Requires the `testRun:cancel` API key scope.
Returns 202: {id*: string, status*: cancelled enum ['cancelled']}
Errors: 400, 401, 403, 404, 409, 422, 429


## CommunityPackage

### `GET /community-packages`
List installed community packages. Retrieve all installed community packages with pending update info.

Requires the `communityPackage:list` API key scope.
Returns 200: [{packageName*: string, installedVersion*: string, authorName: string, authorEmail: string, installedNodes*: [{name, type, latestVersion}], createdAt*: string, updatedAt*: string, updateAvailable: string, failedLoading: boolean}]
Errors: 400, 401, 403, 429

### `POST /community-packages`
Install a community package. Install a community package by npm name and optional version.

Requires the `communityPackage:install` API key scope.
Body: {name*: string, version: string}
Returns 200: {packageName*: string, installedVersion*: string, authorName: string, authorEmail: string, installedNodes*: [{name, type, latestVersion}], createdAt*: string, updatedAt*: string, updateAvailable: string, failedLoading: boolean, policyRestrictions: {nodeTypes}}
Errors: 400, 401, 403, 409, 415, 422, 429

### `PATCH /community-packages/{name}`
Update a community package. Update an installed community package to a new version.

Requires the `communityPackage:update` API key scope.
Body: {version: string}
Returns 200: {packageName*: string, installedVersion*: string, authorName: string, authorEmail: string, installedNodes*: [{name, type, latestVersion}], createdAt*: string, updatedAt*: string, updateAvailable: string, failedLoading: boolean}
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /community-packages/{name}`
Uninstall a community package. Uninstall a community package by name.

Requires the `communityPackage:uninstall` API key scope.
Returns 204: Operation successful.
Errors: 400, 401, 403, 404, 429


## N8nPackage

### `POST /n8n-packages/import`
Beta: Import an n8n package into a project. **Beta** — breaking changes may still occur without major version bump.

Imports Agent-only, workflow-only, mixed, and whole-project packages. The Agents module must be active for packages that contain Agents. Send the gzip-compressed tar archive (`.n8np`) as the multipart field `package`. Optional routing uses form fields `projectId` and `folderId` (omit or send empty for defaults). Every optional mode/policy field (credential, Agent, workflow, project, folder, data table, variable, and tag) takes its default when omitted; the one non-fixed default is `folderConflictPolicy`, which follows `projectConflictPolicy` on a project package. The required `conflictPolicy` field controls matches for both Agents and workflows. It replaces `workflowConflictPolicy`; the old field is rejected. `idPolicy` and `publishingPolicy` also apply to both kinds. They replace the workflow-specific and Agent-specific fields, which are rejected. Maximum upload size is `N8N_ENDPOINTS_PAYLOAD_SIZE_MAX` MB (default 16).

The package must declare its manifest at `manifest.json` and include every file the manifest references.

Credential and dependency references are resolved before writes. Request bindings support credential overrides only. Agent and workflow identities are matched automatically.

Agent packages require `agent:import` and `agent:read`. Workflow packages require `workflow:import`. Mixed packages require both import grants. A project package requires `project:create` when it creates a project, and `project:update` when `projectConflictPolicy=overwrite` changes the details of an existing project. An import requires `folder:create` only when it creates a folder, and a license that supports folders only when it creates, changes or removes a folder. It requires `dataTable:create` only when it creates a data table. Planned Agent actions also require `agent:create`, `agent:update`, `agent:publish`, or `agent:unpublish`. Skipped Agents do not require write grants. Creating a project or instance skill requires `skill:create`, and saving a new version of one requires `skill:update`. When the import publishes a workflow, including a republish under `preserve-published-state`, the API key needs `workflow:activate`. When it unpublishes one, the key needs `workflow:deactivate`. Skipped workflows and workflows marked as archived in the package need neither publication scope. Archiving or restoring a matched workflow needs `workflow:delete`. Restoring and publishing a workflow requires both `workflow:delete` and `workflow:activate`. Archiving or restoring a matched Agent needs `agent:delete`. Creating a missing credential requires `credential:create`. Destination-project permissions and dependency scopes still apply.

The response contains Agent summaries in `agents`, source IDs in `bindings.agents`, and totals in `counts.agents`. Definition import and publication have separate outcomes. Check `agents[].publishing.state` and `workflows[].publishing.state` for publication results, including `failed`. A publication failure retains the imported definition and returns HTTP 200.

Selected-Agent exports use this endpoint. Agent content is rejected by `/import-selection`, directory imports, and Promotions before writes.

Example multipart fields: `conflictPolicy=new-version`, `idPolicy=source`, `publishingPolicy=match-source`, and `bindings={"credentials":{"source-credential":"target-credential"}}`.

Requires one of these API key scopes: `workflow:import`, `agent:import`.
Body: {package*: string, projectId: string, folderId: string, credentialMatchingMode: id-only|name-and-type|type-only enum ['id-only', 'name-and-type', 'type-only'], credentialMissingMode: must-preexist|create-stub|create-with-values enum ['must-preexist', 'create-stub', 'create-with-values'], credentialConflictPolicy: keep-existing|overwrite|fail enum ['keep-existing', 'overwrite', 'fail'], bindings: string, conflictPolicy*: new-version|fail|skip enum ['new-version', 'fail', 'skip'], publishingPolicy: preserve-published-state|match-source|publish-all|unpublish-all enum ['preserve-published-state', 'match-source', 'publish-all', 'unpublish-all'], idPolicy: source enum ['source'], missingNodeTypeMode: fail|import-anyway enum ['fail', 'import-anyway'], projectConflictPolicy: merge|fail|overwrite enum ['merge', 'fail', 'overwrite'], folderConflictPolicy: merge|fail|overwrite enum ['merge', 'fail', 'overwrite'], overwriteDeletionPolicy: archive|hard-delete enum ['archive', 'hard-delete'], dataTableMatchingMode: by-id enum ['by-id'], dataTableMissingMode: create|must-preexist|do-nothing enum ['create', 'must-preexist', 'do-nothing'], dataTableSchemaConflictPolicy: keep-existing|fail|overwrite|overwrite-non-destructive enum ['keep-existing', 'fail', 'overwrite', 'overwrite-non-destructive'], variableMissingMode: do-nothing|must-preexist|create-stub|create-with-value enum ['do-nothing', 'must-preexist', 'create-stub', 'create-with-value'], variableConflictPolicy: keep-existing|overwrite|fail enum ['keep-existing', 'overwrite', 'fail'], variableParentPolicy: project|global enum ['project', 'global'], tagMissingMode: create|do-nothing enum ['create', 'do-nothing'], tagConflictPolicy: skip|fail|rename enum ['skip', 'fail', 'rename']}
Returns 200: {package*: {sourceN8nVersion, sourceId}, agents*: [{sourceAgentId, localId, name, projectId, activeVersionId, status, publishing, channels}], counts*: {agents}, workflows*: [{sourceWorkflowId, localId, name, projectId, parentFolderId, activeVersionId, isArchived, publishing, status}], removedWorkflows*: [{workflowId, name, projectId, parentFolderId, deletion}], removedFolders*: [{folderId, name, projectId, parentFolderId}], folders*: [{sourceFolderId, localId, name, parentFolderId, status}], projects*: [{sourceProjectId, localId, name, status}], bindings*: {agents, workflows, credentials}, credentials*: {matched, stubbed, seeded, incomplete, updated}, dataTables*: {matched, created, updated}, variables*: {matched, missing, created, stubbed, updated}, tags*: {matched, created, renamed, reconciled, skipped}}
Errors: 400, 401, 403, 404, 409, 413, 415, 422, 429, 500

### `POST /n8n-packages/import-selection`
Beta: Import a selected subset of workflows from an n8n package. **Beta** — breaking changes may still occur without major version bump.

Imports a chosen subset of workflows from one source project of a gzip-compressed tar package (`.n8np`), instead of the whole package. Send the archive as the multipart field `package`. The import is **additive** (cherry-pick): it never removes a workflow the selection omits. It creates or updates only the workflows named in `selectedWorkflowIds`, and deletes only the destination workflows named in `deletedWorkflowIds`.

`selectedProjectId` names the single source project the selection is scoped to (its id as it appears in the package). The selected workflows are written into the instance project whose id matches that source project, which is created if it does not yet exist; there is no separate target-project field. `selectedWorkflowIds` are source ids within that project; ids that belong to another project are dropped. `deletedWorkflowIds` are destination ids in the same project; an absent id is a tolerated no-op, and a delete needs the `workflow:delete` scope. A delete id must not match the destination id of a selected workflow, including when `conflictPolicy=skip`. This overlap returns a 409 before any writes.

The package must be a project package (a workflow package is rejected with a 400). The cherry-pick conflict policies (folder, tag, and project) are fixed and are not accepted here; only `conflictPolicy`, `idPolicy`, and `overwriteDeletionPolicy` are configurable. Maximum upload size is `N8N_ENDPOINTS_PAYLOAD_SIZE_MAX` MB (default 16). The API key also needs `project:create` when the selected project does not exist. The import never changes an existing project, so it never needs `project:update`. It needs `folder:create` and a license that supports folders only when it creates a folder for a selected workflow, or a folder above it. Packages that contain Agents are rejected before writes. Use the ordinary import endpoint for selected-Agent exports. `conflictPolicy` replaces `workflowConflictPolicy`, and `idPolicy` replaces `workflowIdPolicy`. The old fields are rejected. Publication remains fixed to `match-source`. When `match-source` publishes a selected workflow, the API key also needs `workflow:activate`. When it unpublishes one, the key needs `workflow:deactivate`. Archiving or restoring a matched workflow also needs `workflow:delete`. Restoring and publishing a workflow requires both `workflow:delete` and `workflow:activate`.

Requires the `workflow:import` API key scope.
Body: {package*: string, selectedProjectId*: string, selectedWorkflowIds*: string, deletedWorkflowIds: string, conflictPolicy: new-version|fail|skip enum ['new-version', 'fail', 'skip'], idPolicy: source enum ['source'], overwriteDeletionPolicy: archive|hard-delete enum ['archive', 'hard-delete']}
Returns 200: {package*: {sourceN8nVersion, sourceId}, agents*: [{sourceAgentId, localId, name, projectId, activeVersionId, status, publishing, channels}], counts*: {agents}, workflows*: [{sourceWorkflowId, localId, name, projectId, parentFolderId, activeVersionId, isArchived, publishing, status}], removedWorkflows*: [{workflowId, name, projectId, parentFolderId, deletion}], removedFolders*: [{folderId, name, projectId, parentFolderId}], folders*: [{sourceFolderId, localId, name, parentFolderId, status}], projects*: [{sourceProjectId, localId, name, status}], bindings*: {agents, workflows, credentials}, credentials*: {matched, stubbed, seeded, incomplete, updated}, dataTables*: {matched, created, updated}, variables*: {matched, missing, created, stubbed, updated}, tags*: {matched, created, renamed, reconciled, skipped}}
Errors: 400, 401, 403, 404, 409, 413, 415, 422, 429, 500

### `POST /n8n-packages/export`
Beta: Export agents, workflows, folders, or projects as an n8n package. **Beta** — breaking changes may still occur without major version bump.

Export agents, workflows, and folders, or whole projects, as a gzipped tar
archive (.n8np). Provide `agentIds`/`workflowIds`/`folderIds`, or `projectIds`.
Do not combine these two groups. Each exported folder includes its nested
folders. Whole projects include their agents when the agents module is enabled.
Explicit agent selections require the agents module. Empty projects export
project metadata only. `versionPolicy` selects the version for both agents and
workflows and defaults to `latest`. `dependencyPolicy` applies to both entity
types and defaults to `fail` when a required definition is absent from the
package. The response is streamed as `application/gzip` with a `Content-Disposition`
attachment header. Requires the n8n Packages feature to be licensed.

API key scopes: `agent:export` is required for explicitly selected agents.
`workflow:export` is required for explicitly selected workflows or folders.
`project:export` is sufficient for whole-project exports, including their
agents and workflows. Included dependencies need no additional API key scope.
The caller's project permissions apply to all included entities. When
`includeVariableValues` is true (the default) and exported entities reference
variables, `variable:list` is also required. Exports that reference no variables
do not need it.

Agent definitions include referenced skills, custom tools, and schedules.
Knowledge base files and runtime data are excluded.

Requires one of these API key scopes: `project:export`, `workflow:export`, `agent:export`.
Body: {agentIds: [string], workflowIds: [string], folderIds: [string], projectIds: [string], includeVariableValues: boolean, includeTags: boolean, dependencyPolicy: fail|reference-only|include-in-package enum ['fail', 'reference-only', 'include-in-package'], versionPolicy: published-strict|prefer-published|ignore-unpublished|latest enum ['published-strict', 'prefer-published', 'ignore-unpublished', 'latest'], credentialExportPolicy: expression-values-only|no-values enum ['expression-values-only', 'no-values'], includeArchived: boolean}
Returns 200: A gzipped tar archive containing the exported package contents.
Errors: 400, 401, 403, 404, 409, 415, 422, 429


## Discover

### `GET /discover`
Discover available API capabilities. Returns a filtered capability map based on the caller's API key scopes. Each resource includes the operations and endpoints accessible to the authenticated API key. Use query parameters to narrow the response.
Query: `include` (string enum ['schemas']): Include additional data. Use "schemas" to inline request body schemas per endpoint, eliminating the need to fetch the full OpenAPI spec.; `resource` (string): Filter to a specific resource (e.g. "workflow", "tags", "credential").; `operation` (string): Filter to endpoints with a specific operation (e.g. "read", "create", "list").
Returns 200: {data*: {scopes, resources, filters, specUrl}}
Errors: 400, 401, 429


## NodeTypePolicy

### `GET /node-type-policies/instance`
Preview: Retrieve the instance node type policy. **Preview** — breaking changes may still occur without major version bump.

Returns the composed instance-scope policy: its default action and the rules of every attached policy document in evaluation order. An instance that was never configured reports `scopeId: null`, no rules, `defaultAction: allow`, and `version: 0`.

Requires the `nodeTypePolicy:manage` API key scope.
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer}
Errors: 401, 403, 429, 503

### `PUT /node-type-policies/instance`
Preview: Replace the instance node type policy. **Preview** — breaking changes may still occur without major version bump.

Sets the instance default action and replaces the rules of its single policy document, creating both on first write. `version` must equal the version last read; a stale value is rejected with 409. Rule ids must be unique within the list.

Requires the `nodeTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer}
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 409, 415, 429, 503

### `GET /node-type-policies/projects/{projectId}`
Preview: Retrieve a project's node type policy. **Preview** — breaking changes may still occur without major version bump.

Returns the project's own composed policy, not the result of combining it with the instance policy. A project that was never configured reports `scopeId: null`, no rules, `defaultAction: allow`, and `version: 0`.

Requires the `nodeTypePolicy:manage` API key scope.
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer}
Errors: 401, 403, 429, 503

### `PUT /node-type-policies/projects/{projectId}`
Preview: Replace a project's node type policy. **Preview** — breaking changes may still occur without major version bump.

Sets the project's default action and replaces the rules of its single policy document, creating both on first write. The `delegate` action is not accepted at project scope. `version` must equal the version last read; a stale value is rejected with 409, as is a project document that is shared with another scope.

Requires the `nodeTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}], defaultAction*: allow|deny enum ['allow', 'deny'], version*: integer}
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 409, 415, 429, 503

### `GET /node-type-policies/policies`
Preview: List node type policy documents. **Preview** — breaking changes may still occur without major version bump.

Returns a cursor-paginated list of reusable policy documents.

Requires the `nodeTypePolicy:manage` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, kind, rules, version, updatedBy, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 429, 503

### `POST /node-type-policies/policies`
Preview: Create a node type policy document. **Preview** — breaking changes may still occur without major version bump.

Creates a reusable policy document that is not yet attached to any scope. Rule ids must be unique within the list. `warnings` lists rules that an earlier rule already shadows.

Requires the `nodeTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}]}
Returns 201: {policy*: {id, kind, rules, version, updatedBy, createdAt, updatedAt}, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 409, 415, 422, 429, 503

### `GET /node-type-policies/policies/{policyId}`
Preview: Retrieve a node type policy document. **Preview** — breaking changes may still occur without major version bump.

Requires the `nodeTypePolicy:manage` API key scope.
Returns 200: {id*: string, kind*: string, rules*: [{id, action, selector}], version*: integer, updatedBy*: string, createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429, 503

### `PUT /node-type-policies/policies/{policyId}`
Preview: Replace the rules of a node type policy document. **Preview** — breaking changes may still occur without major version bump.

Replaces the document's whole rule list. `version` must equal the version last read; a stale value is rejected with 409. Every scope the document is attached to has its version bumped. A `delegate` rule is rejected when the document is attached to a project scope.

Requires the `nodeTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}], version*: integer}
Returns 200: {policy*: {id, kind, rules, version, updatedBy, createdAt, updatedAt}, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 404, 409, 415, 429, 503

### `DELETE /node-type-policies/policies/{policyId}`
Preview: Delete a node type policy document. **Preview** — breaking changes may still occur without major version bump.

Deletes a policy document. A document that is still attached to a scope is rejected with 409; detach it first.

Requires the `nodeTypePolicy:manage` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 409, 429, 503

### `GET /node-type-policies/scopes/{scopeId}/attachments`
Preview: Retrieve a scope's attached policy documents. **Preview** — breaking changes may still occur without major version bump.

Returns every attached policy document and the scope version. Attachments use evaluation order: floor first, then priority ascending within each group. Use this version when replacing the attachments. `scopeId` comes from `GET /instance` or `GET /projects/{projectId}`, and is null until the scope is first written. This route needs instance-level access, also for a project scope.

Requires the `nodeTypePolicy:manage` API key scope.
Returns 200: {attachments*: [{policyId, rules, priority, isFloor}], version*: integer}
Errors: 401, 403, 404, 429, 503

### `PUT /node-type-policies/scopes/{scopeId}/attachments`
Preview: Replace a scope's attached policy documents. **Preview** — breaking changes may still occur without major version bump.

Replaces every attachment on a scope. `scopeId` comes from the scope's `GET` response once it has been written. Each `policyId` and each `(isFloor, priority)` pair must be unique within the list. `version` must match the current scope version. A stale version returns 409 without changes. A successful write bumps the scope's version.

Requires the `nodeTypePolicy:manage` API key scope.
Body: {attachments*: [{policyId, priority, isFloor}], version*: integer}
Returns 200: {attachments*: [{policyId, rules, priority, isFloor}], version*: integer}
Errors: 400, 401, 403, 404, 409, 415, 429, 503


## Promotions

### `POST /promotions/providers`
Beta: Create a promotion provider. **Beta** — breaking changes may still occur without major version bump.

Creates a provider and its authentication material. A Git host provider validates authenticated API access before it saves. For GitLab, the service uses n8n as the Git transport username. Its auth.username is optional. The service ignores any supplied username. Plain Git token authentication requires auth.username. An SSH provider returns the generated public key; add it to the remote as a deploy key.

Requires the `promotions:create` API key scope.
Body: {name*: string, type*: git|gitlab enum ['git', 'gitlab'], auth*: {authType, keyType} | {authType, username, password}, config: {schemaVersion, baseUrl}}
Returns 201: {provider*: {id, name, type, authType, config, createdAt, updatedAt}, publicKey*: string}
Errors: 400, 401, 403, 409, 415, 422, 429, 503

### `GET /promotions/providers`
Beta: List promotion providers. **Beta** — breaking changes may still occur without major version bump.

Returns a cursor-paginated list of providers, without their public configuration.

Requires the `promotions:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, name, type, authType, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 429, 503

### `GET /promotions/providers/{promotionProviderId}`
Beta: Retrieve a promotion provider. **Beta** — breaking changes may still occur without major version bump.

Returns the provider with its public configuration. Secrets are never returned.

Requires the `promotions:read` API key scope.
Returns 200: {id*: string, name*: string, type*: git|gitlab enum ['git', 'gitlab'], authType*: ssh-key|token enum ['ssh-key', 'token'], config*: {schemaVersion, publicKey, keyType} | {schemaVersion} | {schemaVersion, baseUrl}, createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429, 503

### `PUT /promotions/providers/{promotionProviderId}`
Beta: Update a promotion provider. **Beta** — breaking changes may still occur without major version bump.

Renames the provider, and replaces its credentials when `auth` is sent. A Git host provider can also update its base URL. A different API destination requires `auth` in the same request. Changed credentials and host settings are validated before they save. If another request changes the credentials or configuration before this update saves, the update returns 409. Reload the provider and try again. For GitLab, the service uses n8n as the Git transport username. Its auth.username is optional. The service ignores any supplied username. Plain Git token authentication requires auth.username. New credentials apply to every environment that uses this provider. The authentication method cannot change. A change of the base URL returns 423 while another operation runs on an environment that uses this provider.

Requires the `promotions:update` API key scope.
Body: {name: string, auth: {authType, keyType} | {authType, username, password}, config: {schemaVersion, baseUrl}}
Returns 200: {id*: string, name*: string, type*: git|gitlab enum ['git', 'gitlab'], authType*: ssh-key|token enum ['ssh-key', 'token'], config*: {schemaVersion, publicKey, keyType} | {schemaVersion} | {schemaVersion, baseUrl}, createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 409, 415, 423, 429, 503

### `DELETE /promotions/providers/{promotionProviderId}`
Beta: Delete a promotion provider. **Beta** — breaking changes may still occur without major version bump.

A provider used by an environment cannot be deleted.

Requires the `promotions:delete` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 409, 429, 503

### `GET /promotions/providers/{promotionProviderId}/repositories`
Beta: List repositories of a promotion provider. **Beta** — breaking changes may still occur without major version bump.

Lists repositories where the GitLab token identity has at least the Developer role. The token also needs Git write scope for promotions. Protected branches can restrict pushes. Use remoteUrl as an environment remote. Search matches names and namespaces in similarity order. Unfiltered results use ascending repository ID order. The limit is an upper bound. GitLab returns at most 100 items per page. Follow nextCursor even when a page has fewer items than the requested limit. A saved environment is not required. Invalid credentials return an error, not an empty list. If a response is too large, restart the list with a smaller limit and no cursor.

Requires the `promotions:discover` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `search` (string)
Returns 200: {data*: [{id, name, fullPath, remoteUrl, defaultBranch}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429, 503

### `GET /promotions/providers/{promotionProviderId}/repositories/{repositoryId}/branches`
Beta: List branches of a promotion repository. **Beta** — breaking changes may still occur without major version bump.

Lists branches of the selected GitLab repository and identifies its default branch. Pass the URL-encoded fullPath from repository discovery, or the repositoryPath of a saved GitLab environment, as repositoryId. GitLab project IDs are also accepted, but environments do not store them. Supports branch search and cursor pagination. The limit is an upper bound. GitLab returns at most 100 items per page. Follow nextCursor even when a page has fewer items than the requested limit. A saved environment is not required. Invalid credentials and inaccessible repositories return errors, not empty lists. If a response is too large, restart the list with a smaller limit and no cursor.

Requires the `promotions:discover` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `search` (string)
Returns 200: {data*: [{name, isDefault}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429, 503

### `POST /promotions/environments`
Beta: Create a promotion environment. **Beta** — breaking changes may still occur without major version bump.

Creates an environment for one direction on an existing provider. The settings must match the direction. A GitLab remote URL must belong to the saved provider. The environment stores only the repository path and derives remoteUrl from the current provider base URL. Plain Git environments keep the full remote URL. The instance can have one environment for each direction.

Requires the `promotions:create` API key scope.
Body: {name*: string, scope*: instance|projects enum ['instance', 'projects'], providerId*: string, remote*: {schemaVersion, remoteUrl}, direction*: apply enum ['apply'], settings*: {schemaVersion, branchName}} | {name*: string, scope*: instance|projects enum ['instance', 'projects'], providerId*: string, remote*: {schemaVersion, remoteUrl}, direction*: promote enum ['promote'], settings*: {schemaVersion, baseBranchName, createBranchOnPromotion}}
Returns 201: {id*: string, name*: string, scope*: instance|projects enum ['instance', 'projects'], remote*: {schemaVersion, remoteUrl, repositoryPath}, provider*: {id, name, type, authType, createdAt, updatedAt}, createdAt*: string, updatedAt*: string, direction*: apply enum ['apply'], settings*: {schemaVersion, branchName}, checkout*: {hasCheckout, matchesEnvironment}} | {id*: string, name*: string, scope*: instance|projects enum ['instance', 'projects'], remote*: {schemaVersion, remoteUrl, repositoryPath}, provider*: {id, name, type, authType, createdAt, updatedAt}, createdAt*: string, updatedAt*: string, direction*: promote enum ['promote'], settings*: {schemaVersion, baseBranchName, createBranchOnPromotion}, checkout*: {hasCheckout, matchesEnvironment}}
Errors: 400, 401, 403, 404, 409, 415, 422, 429, 503

### `GET /promotions/environments`
Beta: List promotion environments. **Beta** — breaking changes may still occur without major version bump.

Returns a cursor-paginated list of environments. Filter by `scope` and `direction` for the instance environments, or by `providerId` to see which environments a provider edit affects.

Requires the `promotions:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `scope` (string enum ['instance', 'projects']); `direction` (string enum ['apply', 'promote']); `providerId` (string)
Returns 200: {data*: [{id, name, scope, remote, provider, createdAt, updatedAt, direction, settings} | {id, name, scope, remote, provider, createdAt, updatedAt, direction, settings}], nextCursor*: string}
Errors: 400, 401, 403, 429, 503

### `GET /promotions/environments/{promotionEnvironmentId}`
Beta: Retrieve a promotion environment. **Beta** — breaking changes may still occur without major version bump.

Returns the environment with its provider summary and the state of its local checkout.

Requires the `promotions:read` API key scope.
Returns 200: {id*: string, name*: string, scope*: instance|projects enum ['instance', 'projects'], remote*: {schemaVersion, remoteUrl, repositoryPath}, provider*: {id, name, type, authType, createdAt, updatedAt}, createdAt*: string, updatedAt*: string, direction*: apply enum ['apply'], settings*: {schemaVersion, branchName}, checkout*: {hasCheckout, matchesEnvironment}} | {id*: string, name*: string, scope*: instance|projects enum ['instance', 'projects'], remote*: {schemaVersion, remoteUrl, repositoryPath}, provider*: {id, name, type, authType, createdAt, updatedAt}, createdAt*: string, updatedAt*: string, direction*: promote enum ['promote'], settings*: {schemaVersion, baseBranchName, createBranchOnPromotion}, checkout*: {hasCheckout, matchesEnvironment}}
Errors: 401, 403, 404, 429, 503

### `PUT /promotions/environments/{promotionEnvironmentId}`
Beta: Update a promotion environment. **Beta** — breaking changes may still occur without major version bump.

Updates the name, provider, remote, or settings. A remote replaces the whole saved remote, and settings replace the whole saved settings. The settings must match the direction of the environment, so `createBranchOnPromotion` is always required for Promote. GitLab environments store a repository path and derive remoteUrl from the provider. Plain Git environments keep the full remote URL. A new provider type or repository closes the open promotion reviews of the environment in n8n. Their merge requests stay open on the Git host. If the provider changes during the update, the update returns 409. Reload the environment and try again. Direction and scope cannot change. A change of the remote, provider, or branch returns 423 while another operation runs on the environment.

Requires the `promotions:update` API key scope.
Body: {name: string, providerId: string, remote: {schemaVersion, remoteUrl}, settings: {schemaVersion, branchName} | {schemaVersion, baseBranchName, createBranchOnPromotion}}
Returns 200: {id*: string, name*: string, scope*: instance|projects enum ['instance', 'projects'], remote*: {schemaVersion, remoteUrl, repositoryPath}, provider*: {id, name, type, authType, createdAt, updatedAt}, createdAt*: string, updatedAt*: string, direction*: apply enum ['apply'], settings*: {schemaVersion, branchName}, checkout*: {hasCheckout, matchesEnvironment}} | {id*: string, name*: string, scope*: instance|projects enum ['instance', 'projects'], remote*: {schemaVersion, remoteUrl, repositoryPath}, provider*: {id, name, type, authType, createdAt, updatedAt}, createdAt*: string, updatedAt*: string, direction*: promote enum ['promote'], settings*: {schemaVersion, baseBranchName, createBranchOnPromotion}, checkout*: {hasCheckout, matchesEnvironment}}
Errors: 400, 401, 403, 404, 409, 415, 423, 429, 503

### `DELETE /promotions/environments/{promotionEnvironmentId}`
Beta: Delete a promotion environment. **Beta** — breaking changes may still occur without major version bump.

Deletes the environment with its project links and local checkout. Its provider is kept. Nothing in the Git repository changes. The open promotion reviews of the environment close in n8n. Their merge requests stay open on the Git host. Another operation on the same environment returns 423.

Requires the `promotions:delete` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 423, 429, 503

### `POST /promotions/environments/{promotionEnvironmentId}/connect`
Beta: Connect an environment. **Beta** — breaking changes may still occur without major version bump.

Prepares the environment on the instance that handles the request. For a Git provider, this clones the configured branch into local storage. Safe to call repeatedly. This call is optional: other operations prepare the environment when they need it. Another operation on the same environment returns 423.

Requires the `promotions:connect` API key scope.
Returns 200: {environmentId*: string, direction*: apply|promote enum ['apply', 'promote'], branchName*: string, hasCheckout*: boolean}
Errors: 400, 401, 403, 404, 409, 422, 423, 429, 503

### `POST /promotions/environments/{promotionEnvironmentId}/disconnect`
Beta: Remove an environment's local checkout. **Beta** — breaking changes may still occur without major version bump.

Removes the local checkout on this instance, asks the other main instances to remove theirs, and keeps the environment, its credentials, and the trusted SSH host keys. Another operation on the same environment returns 423.

Requires the `promotions:connect` API key scope.
Returns 200: {environmentId*: string, direction*: apply|promote enum ['apply', 'promote'], branchName*: string, hasCheckout*: boolean}
Errors: 401, 403, 404, 423, 429, 503

### `GET /promotions/environments/{promotionEnvironmentId}/projects`
Beta: List projects linked to a promotion environment. **Beta** — breaking changes may still occur without major version bump.

Requires the `promotions:read` API key scope.
Returns 200: {projectIds*: [string]}
Errors: 401, 403, 404, 429, 503

### `GET /promotions/environments/{promotionEnvironmentId}/missing-projects`
Beta: List package projects that are missing on this instance. **Beta** — breaking changes may still occur without major version bump.

Reads the package at the Apply branch tip and returns its team projects whose IDs do not exist on this instance. Projects are matched by ID, not by name. An ID that a personal project uses counts as existing. Create each project with `POST /projects`, using the returned id, name, icon, description, and customTelemetryTags. The new project is empty, and the caller becomes its project admin. Then use the project Apply flow to apply its resources. An empty `data` means that no setup is needed. `git` is null when the branch has no package yet. Requires an Apply environment with instance scope.

Requires the `promotions:read` API key scope.
Returns 200: {environmentId*: string, git*: {commitSha, branchName}, data*: [{id, name, icon, description, customTelemetryTags}]}
Errors: 400, 401, 403, 404, 423, 429, 503

### `POST /promotions/environments/{promotionEnvironmentId}/projects/{projectId}`
Beta: Link a project to a promotion environment. **Beta** — breaking changes may still occur without major version bump.

Links a team project to a project-scoped environment. A project can have one environment for each direction. A direction without a project environment uses the instance environment.

Requires the `promotions:manageProjects` API key scope.
Returns 200: {projectId*: string, environmentId*: string}
Errors: 400, 401, 403, 404, 409, 422, 429, 503

### `DELETE /promotions/environments/{promotionEnvironmentId}/projects/{projectId}`
Beta: Unlink a project from a promotion environment. **Beta** — breaking changes may still occur without major version bump.

Requires the `promotions:manageProjects` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 409, 429, 503

### `POST /promotions/environments/{promotionEnvironmentId}/promote`
Beta: Promote all team projects. **Beta** — breaking changes may still occur without major version bump.

Exports every team project, commits it, and pushes to the configured base branch or a new timestamped branch. The response reports the target branch in `git.branchName`. Personal projects are ignored. A workflow on the branch that moved to a personal project is refused with 400, because the destination would delete it. A workflow or folder on the branch that moved to another team project is refused with 400 while its old project still exists, because Apply can't move it between projects. Requires a Promote environment with instance scope. The API key also needs variable:list when the workflows reference variables. Another operation on the same environment returns 423.

Requires the `promotions:promote` API key scope.
Body: {commitMessage: string, force: boolean}
Returns 200: {environmentId*: string, counts*: {workflows, folders, credentials, dataTables, variables, tags}, git*: {commitSha, branchName}, review: {reviewId, number, webUrl}, warnings: [{message, linkUrl}]}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503

### `POST /promotions/environments/{promotionEnvironmentId}/apply`
Beta: Apply a package to the instance. **Beta** — breaking changes may still occur without major version bump.

Checks the full package at the configured branch tip. Optionally send expectedSource with the environmentId, branchName, and full commitSha from the reviewed change preview; status `source-changed` means the branch moved since that review and nothing was imported. Optionally send expectedPreviewRevision with the `revision` of the reviewed preview; status `preview-changed` means this instance changed since that review and nothing was imported. Returns status `blocked` before import writes if bindings need setup, if the import conflicts with this instance, or if the apply would delete team projects that the package does not hold. Retain environmentId and git for Continue. Status `applied` includes counts and warnings. Inspect status before reading counts. Existing target variable values, including empty strings, are preserved. Workflows and folders move within their project to match the branch, and folders take the name on the branch. Apply cannot move a workflow or folder between projects. It returns a `moved` conflict in `blocked` with both projects. For a personal project, the conflict gives only the ID. Requires an Apply environment with instance scope. The importer checks user write permissions; granular API-key write scopes are not passed to it. Another operation on the same environment returns 423.

Requires the `promotions:apply` API key scope.
Body: {expectedSource: {environmentId, branchName, commitSha}, expectedPreviewRevision: string}
Returns 200: {environmentId*: string, git*: {commitSha, branchName}, status*: applied enum ['applied'], counts*: {projects, folders, workflows, credentials, dataTables, variables, tags}, warnings*: [{kind, code, name, scope, consumers}]} | {environmentId*: string, git*: {commitSha, branchName}, status*: blocked enum ['blocked'], check*: {missingProjects, missingBindings, accessRequirements, conflicts, warnings}} | {environmentId*: string, git*: {commitSha, branchName}, status*: source-changed enum ['source-changed']} | {environmentId*: string, git*: {commitSha, branchName}, status*: preview-changed enum ['preview-changed']}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503

### `POST /promotions/environments/{promotionEnvironmentId}/apply/continue`
Beta: Continue Apply after binding setup. **Beta** — breaking changes may still occur without major version bump.

Rechecks the configured source and current target bindings. Send expectedSource with the environmentId, branchName, and full commitSha from the reviewed Apply result. Send `confirmDestructiveChanges: true` to also apply destructive data table changes and delete the reported team projects. Send expectedPreviewRevision to confirm only what the reviewed preview showed. Status `source-changed` or `preview-changed` requires a new Apply review. Status `blocked` returns every blocker again, without import writes. Status `applied` includes counts and warnings. Inspect status before reading counts. Existing target variable values are preserved. Requires the same instance environment and permissions as Apply. The importer checks user write permissions; granular API-key write scopes are not passed to it. No server session or exactly-once guarantee is provided. Another operation on the same environment returns 423.

Requires the `promotions:apply` API key scope.
Body: {expectedSource*: {environmentId, branchName, commitSha}, expectedPreviewRevision: string, confirmDestructiveChanges: boolean}
Returns 200: {environmentId*: string, git*: {commitSha, branchName}, status*: applied enum ['applied'], counts*: {projects, folders, workflows, credentials, dataTables, variables, tags}, warnings*: [{kind, code, name, scope, consumers}]} | {environmentId*: string, git*: {commitSha, branchName}, status*: blocked enum ['blocked'], check*: {missingProjects, missingBindings, accessRequirements, conflicts, warnings}} | {environmentId*: string, git*: {commitSha, branchName}, status*: source-changed enum ['source-changed']} | {environmentId*: string, git*: {commitSha, branchName}, status*: preview-changed enum ['preview-changed']}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503

### `GET /promotions/environments/{promotionEnvironmentId}/changes`
Beta: Preview the Apply of the whole instance. **Beta** — breaking changes may still occur without major version bump.

Shows what applying the branch tip of an instance Apply environment changes on this instance, for every project of the package. `resources` and `dependencies` have the same shape as the project change preview. Resources are not selectable: Apply applies the whole package. A team project that the package does not hold is listed as `deleted`, with the folders, workflows, credentials, data tables and variables that it owns. Workflows and folders that a kept project no longer holds are listed as `deleted` too. `check` lists what blocks the Apply. A `project-deletion` conflict needs `confirmDestructiveChanges` on Continue. Send `revision` as expectedPreviewRevision and `commitSha` in expectedSource to apply only what this preview shows. Requires an Apply environment with instance scope.

Requires the `promotions:apply` API key scope.
Returns 200: {commitSha*: string, source*: {environmentId, branchName}, environment*: {name, providerType, createBranchOnPromotion}, resources*: [{key, type, id, name, previousName, previousId, parentKey, previousParentKey, change, selectable, movedToProject, movedFromProject, revision}], dependencies*: [{workflowKey, resourceKey, included}], check*: {missingProjects, missingBindings, accessRequirements, conflicts, warnings, movedWorkflows, movedFolders}, revision*: string}
Errors: 400, 401, 403, 404, 423, 429, 503

### `POST /promotions/environments/{promotionEnvironmentId}/changes/details`
Beta: Read the content of resources in the whole-instance Apply preview. **Beta** — breaking changes may still occur without major version bump.

Returns the content before and after the change for up to 50 resources of the whole-instance Apply preview. Send the `commitSha` and the resource `key` values from the preview. The branch side is read at that commit. The instance side is read now, so a `revision` that differs from the preview means the resource changed after the preview. A data table that a deleted project owns but no workflow uses has its current content as `before`. `missingKeys` lists requested resources that neither side holds anymore, and such credentials and variables, which have no content to show. Credential content holds expressions only. Variable values are left out, and `valueHidden` is true, unless the API key and the user have the variable:list scope.

Requires the `promotions:apply` API key scope.
Body: {commitSha*: string, keys*: [string]}
Returns 200: {details*: [{key, type, before, after, revision} | {key, type, before, after, revision} | {key, type, before, after, revision} | {key, type, before, after, revision} | {key, type, before, after, revision, dataTableChanges} | {key, type, before, after, revision, valueHidden} | {key, type, before, after, revision}], missingKeys*: [string]}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503

### `GET /promotions/projects/{projectId}/changes/{direction}`
Beta: Preview the changes of a project in one direction. **Beta** — breaking changes may still occur without major version bump.

Compares a team project on this instance with the branch of its promotion environment for that direction. For `promote` the preview is what a promotion sends to the branch, and the key needs the promotions:promote scope. For `apply` the preview is what applying the branch changes on this instance, and the key needs the promotions:apply scope. `resources` lists the changed projects, folders, workflows, credentials, data tables, variables and tags, each with its `key`, `type`, `id`, `change` and the `parentKey` of the project or folder that holds it. It also lists unchanged resources that give context, such as parent folders. Select the workflows and folders where `selectable` is true by `workflowIds` and `folderIds`; the project itself is always included. `dependencies` links each workflow to the resources it uses; selecting the workflow sends a dependency when `included` is true. A deleted promote workflow with `movedToProject`, or an added one with `movedFromProject`, moved between projects; promoting it is refused until it moves back. `blocker` is set when an open review holds the changes of a Promote. For `apply`, `check` lists what blocks the Apply. `revision` identifies this preview: send it as expectedPreviewRevision with Promote or Apply. `commitSha` is the commit the preview was read from.

Requires one of these API key scopes: `promotions:promote`, `promotions:apply`.
Returns 200: {commitSha*: string, source*: {environmentId, branchName}, environment*: {name, providerType, createBranchOnPromotion}, resources*: [{key, type, id, name, previousName, previousId, parentKey, previousParentKey, change, selectable, movedToProject, movedFromProject, revision}], dependencies*: [{workflowKey, resourceKey, included}], blocker: {code, reviewId}, check: {missingProjects, missingBindings, accessRequirements, conflicts, warnings, movedWorkflows, movedFolders}, revision*: string}
Errors: 400, 401, 403, 404, 409, 423, 429, 503

### `POST /promotions/projects/{projectId}/changes/{direction}/details`
Beta: Read the content of changed resources. **Beta** — breaking changes may still occur without major version bump.

Returns the content before and after the change for up to 50 resources of a change preview. Send the `commitSha` and the resource `key` values from the preview. The branch side is read at that commit. The instance side is read now, so a `revision` that differs from the preview means the resource changed after the preview. `missingKeys` lists requested resources that neither side holds anymore. Credential content holds expressions only. Variable values are left out, and `valueHidden` is true, unless the API key and the user have the variable:list scope. The key needs the same scope as the preview for that direction.

Requires one of these API key scopes: `promotions:promote`, `promotions:apply`.
Body: {commitSha*: string, keys*: [string]}
Returns 200: {details*: [{key, type, before, after, revision} | {key, type, before, after, revision} | {key, type, before, after, revision} | {key, type, before, after, revision} | {key, type, before, after, revision, dataTableChanges} | {key, type, before, after, revision, valueHidden} | {key, type, before, after, revision}], missingKeys*: [string]}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503

### `POST /promotions/projects/{projectId}/promote`
Beta: Promote a selection of a project's workflows and folders. **Beta** — breaking changes may still occur without major version bump.

Promotes a chosen set of a team project's workflows and folders to the branch of the project's Promote environment. The project's own details (name, icon, description and telemetry tags) are always written, so a request without workflowIds and folderIds promotes only the project. A selected folder is written with the folders above it; a renamed or moved folder moves the workflows inside it on the branch, without changing their content. Status 400 with 'Nothing to promote' means the branch already matches the selection. Send ids only; the server reads each one now, so the push carries the current state. Live and archived workflows the project owns are exported, so an archived id stays on the branch as archived; an id whose workflow is gone from the instance leaves the branch, matching the project's change list. A workflow that moved into or out of the project since the branch was written is refused with 400; move it back first. A deletion the branch does not hold under this project rejects the whole request before any write. Requires a Promote environment to resolve for the project (its own Promote environment, otherwise the instance Promote environment). The API key also needs variable:list when the workflows reference variables. Optionally send expectedPreviewRevision with the revision of the reviewed Promote preview. Status `preview-changed` means the project on this instance or its branch changed since that review, and nothing was pushed. Status `promoted` includes counts and git. Inspect status before reading counts. Another operation on the same environment returns 423.

Requires the `promotions:promote` API key scope.
Body: {workflowIds: [string], folderIds: [string], commitMessage: string, expectedPreviewRevision: string}
Returns 200: {environmentId*: string, counts*: {workflows, folders, credentials, dataTables, variables, tags}, git*: {commitSha, branchName}, review: {reviewId, number, webUrl}, warnings: [{message, linkUrl}], status*: promoted enum ['promoted']} | {status*: preview-changed enum ['preview-changed'], environmentId*: string}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503

### `POST /promotions/projects/{projectId}/apply`
Beta: Apply a selection of a project's workflows and folders. **Beta** — breaking changes may still occur without major version bump.

Applies selected changes from the project's Apply branch. The project's name, icon, description and telemetry tags always come from the branch, so a request without workflowIds and folderIds applies only the project. The server imports the selected workflow IDs present on the branch for this project. It removes a selected workflow owned by this project when the branch does not hold it. Duplicate or invalid IDs reject the whole request. Unselected content stays unchanged. A selected workflow or folder is created, or moved within the project to match the branch, together with the folders above it, and those folders take the name on the branch; other folders stay as they are. Optionally send expectedSource with the environmentId, branchName, and full commitSha from the reviewed change preview. Status `source-changed` means the source changed since that review and nothing was imported. Optionally send expectedPreviewRevision with the revision of the reviewed Apply preview. Status `preview-changed` means this instance changed since that review and nothing was imported. Status `blocked` returns the blockers before import writes: bindings that need setup and conflicts with this instance. Apply cannot move a selected workflow or a folder of this project between projects. It returns a `moved` conflict in `blocked` with both projects. For a personal project, the conflict gives only the ID. Retain environmentId and git for Continue. Status `applied` includes counts and warnings. Inspect status before reading counts. Requires an Apply environment for the project: its own Apply environment, otherwise the instance Apply environment. The importer checks user write permissions. Another operation on the same environment returns 423.

Requires the `promotions:apply` API key scope.
Body: {workflowIds: [string], folderIds: [string], expectedSource: {environmentId, branchName, commitSha}, expectedPreviewRevision: string}
Returns 200: {environmentId*: string, git*: {commitSha, branchName}, status*: applied enum ['applied'], counts*: {projects, folders, workflows, credentials, dataTables, variables, tags}, warnings*: [{kind, code, name, scope, consumers}]} | {environmentId*: string, git*: {commitSha, branchName}, status*: blocked enum ['blocked'], check*: {missingProjects, missingBindings, accessRequirements, conflicts, warnings}} | {environmentId*: string, git*: {commitSha, branchName}, status*: source-changed enum ['source-changed']} | {environmentId*: string, git*: {commitSha, branchName}, status*: preview-changed enum ['preview-changed']}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503

### `POST /promotions/projects/{projectId}/apply/continue`
Beta: Continue applying a selection after binding setup. **Beta** — breaking changes may still occur without major version bump.

Rechecks the project's Apply source and the current bindings for the selection. Resend the full selection: workflowIds and folderIds. Send the required expectedSource with the environmentId, branchName, and full commitSha from the reviewed Apply result. Optionally send expectedPreviewRevision with the revision of the reviewed Apply preview. Send `confirmDestructiveChanges: true` to also apply destructive data table changes. The server does not keep a session. Status `source-changed` or `preview-changed` requires a new Apply review. Status `blocked` returns every blocker again, before import writes. Status `applied` includes counts and warnings. Inspect status before reading counts. Unselected content stays unchanged. Requires the same Apply environment and permissions as the initial selection apply. The importer checks user write permissions. Another operation on the same environment returns 423.

Requires the `promotions:apply` API key scope.
Body: {workflowIds: [string], folderIds: [string], expectedSource*: {environmentId, branchName, commitSha}, expectedPreviewRevision: string, confirmDestructiveChanges: boolean}
Returns 200: {environmentId*: string, git*: {commitSha, branchName}, status*: applied enum ['applied'], counts*: {projects, folders, workflows, credentials, dataTables, variables, tags}, warnings*: [{kind, code, name, scope, consumers}]} | {environmentId*: string, git*: {commitSha, branchName}, status*: blocked enum ['blocked'], check*: {missingProjects, missingBindings, accessRequirements, conflicts, warnings}} | {environmentId*: string, git*: {commitSha, branchName}, status*: source-changed enum ['source-changed']} | {environmentId*: string, git*: {commitSha, branchName}, status*: preview-changed enum ['preview-changed']}
Errors: 400, 401, 403, 404, 409, 415, 422, 423, 429, 503


## Role

### `GET /roles`
Retrieve all roles. Returns all roles grouped by type (global and project). Set `withUsageCount` to include how many users and projects use each role.

Requires the `role:list` API key scope.
Query: `withUsageCount` (string enum ['true', 'false'], default false)
Returns 200: {global*: [{slug, displayName, description, systemRole, roleType, scopes, createdAt, updatedAt, licensed, usedByUsers, usedByProjects}], project*: [{slug, displayName, description, systemRole, roleType, scopes, createdAt, updatedAt, licensed, usedByUsers, usedByProjects}]}
Errors: 400, 401, 403, 429

### `POST /roles`
Create a custom role. Creates a custom role. Set `roleType` to `global` for an instance-wide role or `project` for a project role.

Requires one of these API key scopes: `role:manage`, `role:manageProject`.
Body: {displayName*: string, description: string, roleType*: project|global enum ['project', 'global'], scopes*: [string]}
Returns 201: {slug*: string, displayName*: string, description*: string, systemRole*: boolean, roleType*: project|global enum ['project', 'global'], scopes*: [string], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 409, 415, 422, 429

### `GET /roles/{roleSlug}`
Retrieve a role. Returns a single role with its scopes. Set `withUsageCount` to include how many users and projects use the role.

Requires the `role:read` API key scope.
Query: `withUsageCount` (string enum ['true', 'false'], default false)
Returns 200: {slug*: string, displayName*: string, description*: string, systemRole*: boolean, roleType*: project|global enum ['project', 'global'], scopes*: [string], createdAt*: string, updatedAt*: string, licensed*: boolean, usedByUsers: number, usedByProjects: number}
Errors: 400, 401, 403, 404, 429

### `PUT /roles/{roleSlug}`
Update a custom role. Replaces a custom role's display name, description, and scopes. System roles cannot be updated.

Requires one of these API key scopes: `role:manage`, `role:manageProject`.
Body: {displayName*: string, description*: string, scopes*: [string]}
Returns 200: {slug*: string, displayName*: string, description*: string, systemRole*: boolean, roleType*: project|global enum ['project', 'global'], scopes*: [string], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /roles/{roleSlug}`
Delete a custom role. Deletes a custom role. System roles cannot be deleted. A role with users assigned cannot be deleted unless `reassignRoleSlug` is set to move those users to another role first.

Requires one of these API key scopes: `role:manage`, `role:manageProject`.
Query: `reassignRoleSlug` ()
Returns 200: {slug*: string, displayName*: string, description*: string, systemRole*: boolean, roleType*: project|global enum ['project', 'global'], scopes*: [string], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 429


## RoleMappingRule

### `GET /role-mapping-rules`
Retrieve role-mapping rules. Returns the configured role-mapping rules. `order` is the rule's evaluation position within its own `type`, so instance and project rules each have their own sequence starting at 0 — filter by `type` to retrieve a single evaluation order.

Requires the `roleMappingRule:list` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `type` (string enum ['instance', 'project'])
Returns 200: {data*: [{id, expression, role, type, order, projectIds, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /role-mapping-rules`
Create a role-mapping rule. Creates a rule that maps an identity-provider claim expression to a role. Set `type` to `instance` for a rule granting a global role, or `project` for a rule granting a project role on the projects named in `projectIds`. Omitting `order` appends the rule to the end of the evaluation order for its type.

Requires the `roleMappingRule:create` API key scope.
Body: {expression*: string, role*: string, type*: instance|project enum ['instance', 'project'], order: integer, projectIds: [string]}
Returns 201: {id*: string, expression*: string, role*: string, type*: instance|project enum ['instance', 'project'], order*: integer, projectIds*: [string], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `POST /role-mapping-rules/{roleMappingRuleId}/move`
Move a role-mapping rule. Changes a rule's position in the evaluation order for its type. `targetIndex` is the desired 0-based position within the rule's own `type` sequence; a value beyond the last position moves the rule to the end.

Requires the `roleMappingRule:update` API key scope.
Body: {targetIndex*: integer}
Returns 200: {id*: string, expression*: string, role*: string, type*: instance|project enum ['instance', 'project'], order*: integer, projectIds*: [string], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `PATCH /role-mapping-rules/{roleMappingRuleId}`
Update a role-mapping rule. Updates a rule's claim expression, role, and/or project assignments. A rule's type cannot be changed once created, so `type` isn't accepted here, and reordering is handled by the move endpoint.

Requires the `roleMappingRule:update` API key scope.
Body: {expression: string, role: string, projectIds: [string]}
Returns 200: {id*: string, expression*: string, role*: string, type*: instance|project enum ['instance', 'project'], order*: integer, projectIds*: [string], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 415, 429

### `DELETE /role-mapping-rules/{roleMappingRuleId}`
Delete a role-mapping rule. Deletes a role-mapping rule. The remaining rules of the same type close the gap, so their `order` values stay a contiguous sequence starting at 0.

Requires the `roleMappingRule:delete` API key scope.
Returns 200: {id*: string, expression*: string, role*: string, type*: instance|project enum ['instance', 'project'], order*: integer, projectIds*: [string], createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429


## SecurityPolicy

### `GET /settings/security-policy`
Retrieve the security policy. Retrieve the instance security policy: personal-space publishing and sharing, the execution-data redaction enforcement floor, and the read-only usage counts shown in the UI. Requires the Personal Space Policy feature to be licensed.

Requires the `securitySettings:manage` API key scope.
Returns 200: {personalSpacePublishing*: boolean, personalSpaceSharing*: boolean, publishedPersonalWorkflowsCount*: integer (read-only), sharedPersonalWorkflowsCount*: integer (read-only), sharedPersonalCredentialsCount*: integer (read-only), redactionEnforcement*: {floor}}
Errors: 401, 403, 429

### `PUT /settings/security-policy`
Set the security policy. Replace the instance security policy with the provided full object. Every writable field must be sent. Read-only usage counts from GET are ignored if included, so a GET response can be sent back as a PUT body. The update takes effect exactly as it would from the UI, using the same validation. Requires the Personal Space Policy feature to be licensed. When the group is managed via environment variables, the write is rejected with 409 and no changes are made; a read still returns the current values.

Requires the `securitySettings:manage` API key scope.
Body: {personalSpacePublishing*: boolean, personalSpaceSharing*: boolean, redactionEnforcement*: {floor}, publishedPersonalWorkflowsCount: integer, sharedPersonalWorkflowsCount: integer, sharedPersonalCredentialsCount: integer}
Returns 200: {personalSpacePublishing*: boolean, personalSpaceSharing*: boolean, publishedPersonalWorkflowsCount*: integer (read-only), sharedPersonalWorkflowsCount*: integer (read-only), sharedPersonalCredentialsCount*: integer (read-only), redactionEnforcement*: {floor}}
Errors: 400, 401, 403, 409, 415, 429


## SettingsLdap

### `GET /settings/ldap`
Retrieve the LDAP configuration. Retrieve the current LDAP configuration, including every field exposed in the UI. The binding admin password is redacted on read. Requires the LDAP feature to be licensed.

Requires the `ldap:manage` API key scope.
Returns 200: {loginEnabled*: boolean, loginLabel*: string, connectionUrl*: string, allowUnauthorizedCerts*: boolean, connectionSecurity*: none|tls|startTls enum ['none', 'tls', 'startTls'], connectionPort*: number, baseDn*: string, bindingAdminDn*: string, bindingAdminPassword*: string, firstNameAttribute*: string, lastNameAttribute*: string, emailAttribute*: string, loginIdAttribute*: string, ldapIdAttribute*: string, userFilter*: string, synchronizationEnabled*: boolean, synchronizationInterval*: number, searchPageSize*: number, searchTimeout*: number, enforceEmailUniqueness*: boolean, linkExistingAccountsByEmail*: boolean}
Errors: 401, 403, 429

### `PUT /settings/ldap`
Set the LDAP configuration. Replace the LDAP configuration with the provided full object (partial updates are not supported). For bindingAdminPassword, submit the blanking placeholder from a prior GET to keep the stored password unchanged. Requires the LDAP feature to be licensed. Setting loginEnabled to false is destructive and it deletes all stored LDAP user identities and disables synchronization.

Requires the `ldap:manage` API key scope.
Body: {loginEnabled*: boolean, loginLabel*: string, connectionUrl*: string, allowUnauthorizedCerts*: boolean, connectionSecurity*: none|tls|startTls enum ['none', 'tls', 'startTls'], connectionPort*: integer, baseDn*: string, bindingAdminDn*: string, bindingAdminPassword*: string, firstNameAttribute*: string, lastNameAttribute*: string, emailAttribute*: string, loginIdAttribute*: string, ldapIdAttribute*: string, userFilter*: string, synchronizationEnabled*: boolean, synchronizationInterval*: integer, searchPageSize*: integer, searchTimeout*: integer, enforceEmailUniqueness*: boolean, linkExistingAccountsByEmail: boolean}
Returns 200: {loginEnabled*: boolean, loginLabel*: string, connectionUrl*: string, allowUnauthorizedCerts*: boolean, connectionSecurity*: none|tls|startTls enum ['none', 'tls', 'startTls'], connectionPort*: number, baseDn*: string, bindingAdminDn*: string, bindingAdminPassword*: string, firstNameAttribute*: string, lastNameAttribute*: string, emailAttribute*: string, loginIdAttribute*: string, ldapIdAttribute*: string, userFilter*: string, synchronizationEnabled*: boolean, synchronizationInterval*: number, searchPageSize*: number, searchTimeout*: number, enforceEmailUniqueness*: boolean, linkExistingAccountsByEmail*: boolean}
Errors: 400, 401, 403, 415, 429

### `GET /settings/ldap/sync`
Retrieve LDAP synchronization history. Retrieve the history of LDAP synchronizations, most recent first. Requires the LDAP feature to be licensed.

Requires the `ldap:sync` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, runMode, status, startedAt, endedAt, scanned, created, updated, disabled, error}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `POST /settings/ldap/sync`
Trigger an LDAP synchronization. Manually trigger an LDAP synchronization. The response returns the new sync history record. Requires the LDAP feature to be licensed.

Requires the `ldap:sync` API key scope.
Body: {type*: live|dry enum ['live', 'dry']}
Returns 200: {id*: integer, runMode*: dry|live enum ['dry', 'live'], status*: string, startedAt*: string, endedAt*: string, scanned*: integer, created*: integer, updated*: integer, disabled*: integer, error*: string}
Errors: 400, 401, 403, 409, 415, 422, 429


## SettingsOtel

### `GET /settings/otel`
Retrieve the OpenTelemetry configuration. Retrieve the current OpenTelemetry configuration, including every field exposed in the UI.

Requires the `otel:manage` API key scope.
Returns 200: {enabled*: boolean, exporterProtocol*: http/protobuf|grpc enum ['http/protobuf', 'grpc'], exporterEndpoint*: string, exporterTracingPath*: string, exporterServiceName*: string, exporterHeaders*: string, tracesSampleRate*: number, startupConnectivityTimeoutMs*: integer, includeNodeSpans*: boolean, emitWorkflowStartSpan*: boolean, emitNodeStartSpan*: boolean, injectOutbound*: boolean, productionExecutionsOnly*: boolean}
Errors: 400, 401, 403, 429

### `PUT /settings/otel`
Set the OpenTelemetry configuration. Set the OpenTelemetry configuration. This is a full replacement: every field must be provided, and a partial body is rejected. The exceptions are `exporterProtocol`, which defaults to `http/protobuf` when omitted, and `emitWorkflowStartSpan` and `emitNodeStartSpan`, which default to `false` when omitted. The update takes effect exactly as it would from the UI, using the same validation, and is applied to the running instance immediately. Fields managed declaratively via environment variables are read-only: attempting to change one is rejected with 409, while re-submitting its current value (as returned by GET) is accepted.

Requires the `otel:manage` API key scope.
Body: {enabled*: boolean, exporterProtocol: http/protobuf|grpc enum ['http/protobuf', 'grpc'], exporterEndpoint*: string, exporterTracingPath*: string, exporterServiceName*: string, exporterHeaders*: string, tracesSampleRate*: number, startupConnectivityTimeoutMs*: integer, includeNodeSpans*: boolean, emitWorkflowStartSpan: boolean, emitNodeStartSpan: boolean, injectOutbound*: boolean, productionExecutionsOnly*: boolean}
Returns 200: {enabled*: boolean, exporterProtocol*: http/protobuf|grpc enum ['http/protobuf', 'grpc'], exporterEndpoint*: string, exporterTracingPath*: string, exporterServiceName*: string, exporterHeaders*: string, tracesSampleRate*: number, startupConnectivityTimeoutMs*: integer, includeNodeSpans*: boolean, emitWorkflowStartSpan*: boolean, emitNodeStartSpan*: boolean, injectOutbound*: boolean, productionExecutionsOnly*: boolean}
Errors: 400, 401, 403, 409, 415, 429

### `POST /settings/otel/test-trace`
Test the connection to an OTLP collector. Send a single test span to the given OTLP collector and report whether it was accepted. This tests the supplied connection details without changing the stored configuration. Fields managed declaratively via environment variables are overridden with their effective value before the test is sent.

Requires the `otel:manage` API key scope.
Body: {exporterProtocol: http/protobuf|grpc enum ['http/protobuf', 'grpc'], exporterEndpoint*: string, exporterTracingPath*: string, exporterServiceName*: string, exporterHeaders*: string, startupConnectivityTimeoutMs*: integer}
Returns 200: {success*: boolean, error: string}
Errors: 400, 401, 403, 415, 429


## SettingsSsoOidc

### `GET /settings/sso/oidc`
Retrieve the OIDC SSO configuration. Retrieve the current OIDC SSO configuration, including every field exposed in the UI. The client secret is redacted on read and is never echoed back in plaintext. Requires the OIDC feature to be licensed.

Requires the `oidc:manage` API key scope.
Returns 200: {clientId*: string, clientSecret*: string, discoveryEndpoint*: string, loginEnabled*: boolean, prompt*: none|login|consent|select_account|create enum ['none', 'login', 'consent', 'select_account', 'create'], authenticationContextClassReference*: [string], additionalScopes*: string, emailVerifiedRequired*: boolean, rpInitiatedLogoutEnabled*: boolean}
Errors: 401, 403, 429

### `PUT /settings/sso/oidc`
Set the OIDC SSO configuration. Set the OIDC SSO configuration. The update takes effect exactly as it would from the UI, using the same validation. `clientId`, `clientSecret` and `discoveryEndpoint` are required; submit the redacted client secret sentinel to keep the stored secret unchanged. Requires the OIDC feature to be licensed. The client secret is redacted in the response. When the configuration is managed declaratively (via environment variables), the write is rejected with 409 and no changes are made.

Requires the `oidc:manage` API key scope.
Body: {clientId*: string, clientSecret*: string, discoveryEndpoint*: string, loginEnabled*: boolean, prompt*: none|login|consent|select_account|create enum ['none', 'login', 'consent', 'select_account', 'create'], authenticationContextClassReference*: [string], additionalScopes*: string, emailVerifiedRequired*: boolean, rpInitiatedLogoutEnabled*: boolean}
Returns 200: {clientId*: string, clientSecret*: string, discoveryEndpoint*: string, loginEnabled*: boolean, prompt*: none|login|consent|select_account|create enum ['none', 'login', 'consent', 'select_account', 'create'], authenticationContextClassReference*: [string], additionalScopes*: string, emailVerifiedRequired*: boolean, rpInitiatedLogoutEnabled*: boolean}
Errors: 400, 401, 403, 409, 415, 429


## SettingsSsoSaml

### `GET /settings/sso/saml`
Retrieve the SAML SSO configuration. Retrieve the current SAML SSO configuration, including every field exposed in the UI plus the service provider entity ID and ACS return URL. Signing private keys, signing certificates, and identity provider metadata are redacted on read. Requires the SAML feature to be licensed.

Requires the `saml:manage` API key scope.
Returns 200: {entityID*: string (read-only), returnUrl*: string (read-only), mapping*: {email, firstName, lastName, userPrincipalName, emailVerified, n8nInstanceRole, n8nProjectRoles}, metadata*: string, metadataUrl*: string, ignoreSSL*: boolean, loginBinding*: redirect|post enum ['redirect', 'post'], loginEnabled*: boolean, loginLabel*: string, authnRequestsSigned*: boolean, wantAssertionsSigned*: boolean, wantMessageSigned*: boolean, emailVerifiedRequired*: boolean, signingPrivateKey*: string, signingCertificate*: string, acsBinding*: redirect|post enum ['redirect', 'post'], signatureConfig*: {prefix, location}, relayState*: string}
Errors: 401, 403, 429

### `PUT /settings/sso/saml`
Set the SAML SSO configuration. Replace the SAML SSO configuration with the provided full object. Every writable field must be sent; use empty strings or empty arrays when a value is unset. Read-only `entityID` / `returnUrl` from GET are ignored if included, so a GET response can be sent back as a PUT body. Redacted secret placeholders keep the stored values unchanged. The update takes effect exactly as it would from the UI, using the same validation. Requires the SAML feature to be licensed. When the configuration is managed via environment variables, the write is rejected with 409 and no changes are made.

Requires the `saml:manage` API key scope.
Body: {mapping*: {email, firstName, lastName, userPrincipalName, emailVerified, n8nInstanceRole, n8nProjectRoles}, metadata*: string, metadataUrl*: string, ignoreSSL*: boolean, loginBinding*: redirect|post enum ['redirect', 'post'], loginEnabled*: boolean, loginLabel*: string, authnRequestsSigned*: boolean, wantAssertionsSigned*: boolean, wantMessageSigned*: boolean, emailVerifiedRequired*: boolean, signingPrivateKey*: string, signingCertificate*: string, acsBinding*: redirect|post enum ['redirect', 'post'], signatureConfig*: {prefix, location}, relayState*: string, entityID: string, returnUrl: string}
Returns 200: {entityID*: string (read-only), returnUrl*: string (read-only), mapping*: {email, firstName, lastName, userPrincipalName, emailVerified, n8nInstanceRole, n8nProjectRoles}, metadata*: string, metadataUrl*: string, ignoreSSL*: boolean, loginBinding*: redirect|post enum ['redirect', 'post'], loginEnabled*: boolean, loginLabel*: string, authnRequestsSigned*: boolean, wantAssertionsSigned*: boolean, wantMessageSigned*: boolean, emailVerifiedRequired*: boolean, signingPrivateKey*: string, signingCertificate*: string, acsBinding*: redirect|post enum ['redirect', 'post'], signatureConfig*: {prefix, location}, relayState*: string}
Errors: 400, 401, 403, 409, 415, 429


## LogStreaming

### `GET /settings/log-streaming/event-types`
List streamable event types. List the event types that can be streamed to a log streaming destination. Requires the Log Streaming feature to be licensed.

Requires the `eventBusDestination:list` API key scope.
Returns 200: {data*: [string]}
Errors: 401, 403, 429

### `GET /settings/log-streaming/destinations`
List log streaming destinations. List the configured log streaming destinations. Requires the Log Streaming feature to be licensed.

Requires the `eventBusDestination:list` API key scope.
Returns 200: {data*: [{label, enabled, subscribedEvents, anonymizeAuditMessages, circuitBreaker, type, url, method, sendHeaders, specifyHeaders, headerParameters, jsonHeaders, sendQuery, specifyQuery, queryParameters, jsonQuery, options, id} | {label, enabled, subscribedEvents, anonymizeAuditMessages, circuitBreaker, type, host, port, protocol, facility, app_name, tlsCa, id} | {label, enabled, subscribedEvents, anonymizeAuditMessages, circuitBreaker, type, dsn, id}]}
Errors: 401, 403, 429

### `POST /settings/log-streaming/destinations`
Create a log streaming destination. Create a log streaming destination. The destination takes effect exactly as it would from the UI, using the same validation. Requires the Log Streaming feature to be licensed. When destinations are managed via environment variables, the write is rejected with 409 and nothing is created; reads still return the current values.

Requires the `eventBusDestination:create` API key scope.
Body: {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: webhook enum ['webhook'], url*: string, method: string, sendHeaders: boolean, specifyHeaders: string, headerParameters: {parameters}, jsonHeaders: string, sendQuery: boolean, specifyQuery: string, queryParameters: {parameters}, jsonQuery: string, options: {timeout, allowUnauthorizedCerts, queryParameterArrays, redirect, proxy, socket}, id: string (read-only)} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: syslog enum ['syslog'], host*: string, port: integer, protocol: udp|tcp|tls enum ['udp', 'tcp', 'tls'], facility: integer, app_name: string, tlsCa: string, id: string (read-only)} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: sentry enum ['sentry'], dsn*: string, id: string (read-only)}
Returns 200: {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: webhook enum ['webhook'], url*: string, method: string, sendHeaders: boolean, specifyHeaders: string, headerParameters: {parameters}, jsonHeaders: string, sendQuery: boolean, specifyQuery: string, queryParameters: {parameters}, jsonQuery: string, options: {timeout, allowUnauthorizedCerts, queryParameterArrays, redirect, proxy, socket}, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: syslog enum ['syslog'], host*: string, port: integer, protocol: udp|tcp|tls enum ['udp', 'tcp', 'tls'], facility: integer, app_name: string, tlsCa: string, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: sentry enum ['sentry'], dsn*: string, id*: string}
Errors: 400, 401, 403, 409, 415, 422, 429

### `GET /settings/log-streaming/destinations/{destinationId}`
Retrieve a log streaming destination. Retrieve a single log streaming destination by id. Requires the Log Streaming feature to be licensed.

Requires the `eventBusDestination:read` API key scope.
Returns 200: {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: webhook enum ['webhook'], url*: string, method: string, sendHeaders: boolean, specifyHeaders: string, headerParameters: {parameters}, jsonHeaders: string, sendQuery: boolean, specifyQuery: string, queryParameters: {parameters}, jsonQuery: string, options: {timeout, allowUnauthorizedCerts, queryParameterArrays, redirect, proxy, socket}, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: syslog enum ['syslog'], host*: string, port: integer, protocol: udp|tcp|tls enum ['udp', 'tcp', 'tls'], facility: integer, app_name: string, tlsCa: string, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: sentry enum ['sentry'], dsn*: string, id*: string}
Errors: 401, 403, 404, 429

### `PUT /settings/log-streaming/destinations/{destinationId}`
Update a log streaming destination. Replace an existing log streaming destination. The update takes effect exactly as it would from the UI, using the same validation. Requires the Log Streaming feature to be licensed. When destinations are managed via environment variables, the write is rejected with 409 and nothing is changed; reads still return the current values.

Requires the `eventBusDestination:update` API key scope.
Body: {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: webhook enum ['webhook'], url*: string, method: string, sendHeaders: boolean, specifyHeaders: string, headerParameters: {parameters}, jsonHeaders: string, sendQuery: boolean, specifyQuery: string, queryParameters: {parameters}, jsonQuery: string, options: {timeout, allowUnauthorizedCerts, queryParameterArrays, redirect, proxy, socket}} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: syslog enum ['syslog'], host*: string, port: integer, protocol: udp|tcp|tls enum ['udp', 'tcp', 'tls'], facility: integer, app_name: string, tlsCa: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: sentry enum ['sentry'], dsn*: string}
Returns 200: {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: webhook enum ['webhook'], url*: string, method: string, sendHeaders: boolean, specifyHeaders: string, headerParameters: {parameters}, jsonHeaders: string, sendQuery: boolean, specifyQuery: string, queryParameters: {parameters}, jsonQuery: string, options: {timeout, allowUnauthorizedCerts, queryParameterArrays, redirect, proxy, socket}, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: syslog enum ['syslog'], host*: string, port: integer, protocol: udp|tcp|tls enum ['udp', 'tcp', 'tls'], facility: integer, app_name: string, tlsCa: string, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: sentry enum ['sentry'], dsn*: string, id*: string}
Errors: 400, 401, 403, 404, 409, 415, 429

### `DELETE /settings/log-streaming/destinations/{destinationId}`
Delete a log streaming destination. Remove a log streaming destination. Requires the Log Streaming feature to be licensed. When destinations are managed via environment variables, the delete is rejected with 409 and nothing is removed; reads still return the current values.

Requires the `eventBusDestination:delete` API key scope.
Returns 200: {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: webhook enum ['webhook'], url*: string, method: string, sendHeaders: boolean, specifyHeaders: string, headerParameters: {parameters}, jsonHeaders: string, sendQuery: boolean, specifyQuery: string, queryParameters: {parameters}, jsonQuery: string, options: {timeout, allowUnauthorizedCerts, queryParameterArrays, redirect, proxy, socket}, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: syslog enum ['syslog'], host*: string, port: integer, protocol: udp|tcp|tls enum ['udp', 'tcp', 'tls'], facility: integer, app_name: string, tlsCa: string, id*: string} | {label: string, enabled: boolean, subscribedEvents: [string], anonymizeAuditMessages: boolean, circuitBreaker: {maxFailures, failureWindow}, type*: sentry enum ['sentry'], dsn*: string, id*: string}
Errors: 401, 403, 404, 409, 429

### `POST /settings/log-streaming/destinations/{destinationId}/test`
Send a test message to a log streaming destination. Send a test message to the destination to verify it is reachable and configured correctly. Requires the Log Streaming feature to be licensed.

Requires the `eventBusDestination:test` API key scope.
Returns 200: {success*: boolean}
Errors: 401, 403, 404, 429


## Agent

### `POST /agents`
Create an agent. Create an agent in your personal project or a team project you have access to.

Requires the `agent:create` API key scope.
Body: {name*: string, projectId: string, config: object, tools: object, availableInMCP: boolean}
Returns 201: {id*: string, name*: string, projectId*: string, project*: {id, name, type}, availableInMCP*: boolean, isArchived*: boolean, versionId*: string, activeVersionId*: string, createdAt*: string, updatedAt*: string, config*: object, configHash*: string, tools*: object, activeVersion*: {versionId, integrations}, parentFolder*: {id, name, parentFolderId, createdAt, updatedAt}}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `GET /agents`
List agents. List the agents in the projects where you hold the agent:list permission. The response is one cursor page: read the next page with the cursor query parameter. Narrow the list to one project with projectId.

Requires the `agent:list` API key scope.
Query: `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `limit` (number, default 100): The maximum number of items to return.; `projectId` (string)
Returns 200: {data*: [{id, name, projectId, availableInMCP, isArchived, versionId, activeVersionId, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 429

### `GET /agents/{agentId}`
Retrieve an agent. Retrieve one agent by ID. The response carries the agent configuration that the update endpoint writes back.

Requires the `agent:read` API key scope.
Returns 200: {id*: string, name*: string, projectId*: string, project*: {id, name, type}, availableInMCP*: boolean, isArchived*: boolean, versionId*: string, activeVersionId*: string, createdAt*: string, updatedAt*: string, config*: object, configHash*: string, tools*: object, activeVersion*: {versionId, integrations}, parentFolder*: {id, name, parentFolderId, createdAt, updatedAt}}
Errors: 401, 403, 404, 429

### `PUT /agents/{agentId}`
Update an agent. Replace the configuration of an agent. Send the configuration and the concurrency token you read from the retrieve endpoint: a stale token returns a conflict. Fields the server manages are ignored, not rejected. The retrieved body of an agent without a configuration carries a null configuration: sending it back changes nothing.

Requires the `agent:update` API key scope.
Body: {config*: object, baseConfigHash: string, configHash: string, id: any, name: any, projectId: any, project: any, availableInMCP: any, isArchived: any, versionId: any, activeVersionId: any, createdAt: any, updatedAt: any, tools: any, activeVersion: any, parentFolder: any, parentFolderId: any, isRunnable: any, hasPublishHistory: any, hasVersionHistory: any, skills: any, skillHashes: any, outdatedSkillIds: any, skillVersions: any, adopted: any}
Returns 200: {id*: string, name*: string, projectId*: string, project*: {id, name, type}, availableInMCP*: boolean, isArchived*: boolean, versionId*: string, activeVersionId*: string, createdAt*: string, updatedAt*: string, config*: object, configHash*: string, tools*: object, activeVersion*: {versionId, integrations}, parentFolder*: {id, name, parentFolderId, createdAt, updatedAt}}
Errors: 400, 401, 403, 404, 409, 415, 429

### `DELETE /agents/{agentId}`
Delete an agent. Delete an agent and its associated resources. The agent is deleted right away: it does not need to be archived first, and a published agent with live channels is deleted too. This matches the workflow delete endpoint.

Requires the `agent:delete` API key scope.
Returns 200: {id*: string, name*: string, projectId*: string, availableInMCP*: boolean, versionId*: string, activeVersionId*: string, createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429


## AiPreference

### `GET /ai-preferences`
List AI preferences. List the AI preferences you can read: the instance preferences, your own preferences, and the preferences of the projects where you hold the projectAiPreference:list permission. With the aiPreference:list permission, the list also has the preferences of other users. Filter with scope and projectId. The response is one cursor page: read the next page with the cursor query parameter.

Requires the `aiPreference:list` API key scope.
Query: `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.; `limit` (number, default 100): The maximum number of items to return.; `scope` (string enum ['user', 'project', 'instance']); `projectId` (string)
Returns 200: {data*: [{id, content, scope, userId, projectId, source, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 404, 429

### `POST /ai-preferences`
Create an AI preference. Create an AI preference for yourself (scope user), for a project (scope project, with projectId), or for the whole instance (scope instance). A preference for the instance or for another user needs the aiPreference:create permission. A preference for a project needs the projectAiPreference:create permission in that project. Each scope holds at most 50 preferences, and two preferences in one scope cannot have the same text.

Requires the `aiPreference:create` API key scope.
Body: {content*: string, scope*: user|project|instance enum ['user', 'project', 'instance'], projectId: string, userId: string}
Returns 201: {id*: string, content*: string, scope*: user|project|instance enum ['user', 'project', 'instance'], userId*: string, projectId*: string, source*: ui|aia|mcp|api enum ['ui', 'aia', 'mcp', 'api'], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 409, 415, 422, 429

### `GET /ai-preferences/{aiPreferenceId}`
Retrieve an AI preference. Retrieve one AI preference by ID. The content, scope, userId and projectId fields form the body that the update endpoint takes.

Requires the `aiPreference:read` API key scope.
Returns 200: {id*: string, content*: string, scope*: user|project|instance enum ['user', 'project', 'instance'], userId*: string, projectId*: string, source*: ui|aia|mcp|api enum ['ui', 'aia', 'mcp', 'api'], createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429

### `PUT /ai-preferences/{aiPreferenceId}`
Update an AI preference. Replace an AI preference with the full body: content, scope, and the userId or projectId of the scope. A user preference names its user in userId, and a project preference names its project in projectId. A new scope moves the preference: a move needs the delete permission on the old scope and the create permission on the new one. A move also needs the aiPreference:create and aiPreference:delete API key scopes.

Requires the `aiPreference:update` API key scope.
Body: {content*: string, scope*: user|project|instance enum ['user', 'project', 'instance'], projectId: string, userId: string}
Returns 200: {id*: string, content*: string, scope*: user|project|instance enum ['user', 'project', 'instance'], userId*: string, projectId*: string, source*: ui|aia|mcp|api enum ['ui', 'aia', 'mcp', 'api'], createdAt*: string, updatedAt*: string}
Errors: 400, 401, 403, 404, 409, 415, 429

### `DELETE /ai-preferences/{aiPreferenceId}`
Delete an AI preference. Delete an AI preference.

Requires the `aiPreference:delete` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 429


## CredentialTypePolicy

### `GET /credential-type-policies/instance`
Preview: Retrieve the instance credential type policy. **Preview** — breaking changes may still occur without major version bump.

Returns the composed instance-scope policy: its default action and the rules of every attached policy document in evaluation order. An instance that was never configured reports `scopeId: null`, no rules, `defaultAction: allow`, and `version: 0`.

Requires the `credentialTypePolicy:manage` API key scope.
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer}
Errors: 401, 403, 429, 503

### `PUT /credential-type-policies/instance`
Preview: Replace the instance credential type policy. **Preview** — breaking changes may still occur without major version bump.

Sets the instance default action and replaces the rules of its single policy document, creating both on first write. `version` must equal the version last read; a stale value is rejected with 409. Rule ids must be unique within the list.

Requires the `credentialTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer}
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 409, 415, 429, 503

### `GET /credential-type-policies/projects/{projectId}`
Preview: Retrieve a project's credential type policy. **Preview** — breaking changes may still occur without major version bump.

Returns the project's own composed policy, not the result of combining it with the instance policy. A project that was never configured reports `scopeId: null`, no rules, `defaultAction: allow`, and `version: 0`.

Requires the `credentialTypePolicy:manage` API key scope.
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer}
Errors: 401, 403, 429, 503

### `PUT /credential-type-policies/projects/{projectId}`
Preview: Replace a project's credential type policy. **Preview** — breaking changes may still occur without major version bump.

Sets the project's default action and replaces the rules of its single policy document, creating both on first write. The `delegate` action is not accepted at project scope. `version` must equal the version last read; a stale value is rejected with 409, as is a project document that is shared with another scope.

Requires the `credentialTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}], defaultAction*: allow|deny enum ['allow', 'deny'], version*: integer}
Returns 200: {scopeId*: string, rules*: [{id, action, selector}], defaultAction*: allow|deny|delegate enum ['allow', 'deny', 'delegate'], version*: integer, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 409, 415, 429, 503

### `GET /credential-type-policies/policies`
Preview: List credential type policy documents. **Preview** — breaking changes may still occur without major version bump.

Returns a cursor-paginated list of reusable policy documents.

Requires the `credentialTypePolicy:manage` API key scope.
Query: `limit` (number, default 100): The maximum number of items to return.; `cursor` (string): Paginate by setting the cursor parameter to the nextCursor attribute returned by the previous request's response. Default value fetches the first "page" of the collection. See pagination for more detail.
Returns 200: {data*: [{id, kind, rules, version, updatedBy, createdAt, updatedAt}], nextCursor*: string}
Errors: 400, 401, 403, 429, 503

### `POST /credential-type-policies/policies`
Preview: Create a credential type policy document. **Preview** — breaking changes may still occur without major version bump.

Creates a reusable policy document that is not yet attached to any scope. Rule ids must be unique within the list. `warnings` lists rules that an earlier rule already shadows.

Requires the `credentialTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}]}
Returns 201: {policy*: {id, kind, rules, version, updatedBy, createdAt, updatedAt}, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 409, 415, 422, 429, 503

### `GET /credential-type-policies/policies/{policyId}`
Preview: Retrieve a credential type policy document. **Preview** — breaking changes may still occur without major version bump.

Requires the `credentialTypePolicy:manage` API key scope.
Returns 200: {id*: string, kind*: string, rules*: [{id, action, selector}], version*: integer, updatedBy*: string, createdAt*: string, updatedAt*: string}
Errors: 401, 403, 404, 429, 503

### `PUT /credential-type-policies/policies/{policyId}`
Preview: Replace the rules of a credential type policy document. **Preview** — breaking changes may still occur without major version bump.

Replaces the document's whole rule list. `version` must equal the version last read; a stale value is rejected with 409. Every scope the document is attached to has its version bumped. A `delegate` rule is rejected when the document is attached to a project scope.

Requires the `credentialTypePolicy:manage` API key scope.
Body: {rules*: [{id, action, selector}], version*: integer}
Returns 200: {policy*: {id, kind, rules, version, updatedBy, createdAt, updatedAt}, warnings*: [{kind, ruleId, shadowedByRuleId} | {kind, ruleId}]}
Errors: 400, 401, 403, 404, 409, 415, 429, 503

### `DELETE /credential-type-policies/policies/{policyId}`
Preview: Delete a credential type policy document. **Preview** — breaking changes may still occur without major version bump.

Deletes a policy document. A document that is still attached to a scope is rejected with 409; detach it first.

Requires the `credentialTypePolicy:manage` API key scope.
Returns 204: Operation successful.
Errors: 401, 403, 404, 409, 429, 503

### `GET /credential-type-policies/scopes/{scopeId}/attachments`
Preview: Retrieve a scope's attached policy documents. **Preview** — breaking changes may still occur without major version bump.

Returns every attached policy document and the scope version. Attachments use evaluation order: floor first, then priority ascending within each group. Use this version when replacing the attachments. `scopeId` comes from `GET /instance` or `GET /projects/{projectId}`, and is null until the scope is first written. This route needs instance-level access, also for a project scope.

Requires the `credentialTypePolicy:manage` API key scope.
Returns 200: {attachments*: [{policyId, rules, priority, isFloor}], version*: integer}
Errors: 401, 403, 404, 429, 503

### `PUT /credential-type-policies/scopes/{scopeId}/attachments`
Preview: Replace a scope's attached policy documents. **Preview** — breaking changes may still occur without major version bump.

Replaces every attachment on a scope. `scopeId` comes from the scope's `GET` response once it has been written. Each `policyId` and each `(isFloor, priority)` pair must be unique within the list. `version` must match the current scope version. A stale version returns 409 without changes. A successful write bumps the scope's version.

Requires the `credentialTypePolicy:manage` API key scope.
Body: {attachments*: [{policyId, priority, isFloor}], version*: integer}
Returns 200: {attachments*: [{policyId, rules, priority, isFloor}], version*: integer}
Errors: 400, 401, 403, 404, 409, 415, 429, 503


## SettingsRateLimits

### `GET /settings/rate-limits`
Retrieve the Public API rate-limit settings. Retrieve the Public API rate-limit settings. `envManagedFields` lists the fields that are set by environment variables and can't be changed through the API. Requests to this route count against the rate limits.

Requires the `securitySettings:manage` API key scope.
Returns 200: {enabled*: boolean, globalReadLimit*: integer, globalReadWindowSeconds*: integer, globalWriteLimit*: integer, globalWriteWindowSeconds*: integer, endpointReadLimit*: integer, endpointReadWindowSeconds*: integer, endpointWriteLimit*: integer, endpointWriteWindowSeconds*: integer, envManagedFields*: [enabled|globalReadLimit|globalReadWindowSeconds|globalWriteLimit|globalWriteWindowSeconds|endpointReadLimit|endpointReadWindowSeconds|endpointWriteLimit|endpointWriteWindowSeconds] (read-only)}
Errors: 400, 401, 403, 429

### `PUT /settings/rate-limits`
Set the Public API rate-limit settings. Set the Public API rate-limit settings. You can send a GET response back as the body, and `envManagedFields` is ignored. When rate limiting is enabled, at least one limit must be greater than `0`. Fields set by environment variables can't be changed: a different value is rejected with 409, but sending the current value is accepted. Requests to this route count against the rate limits.

Requires the `securitySettings:manage` API key scope.
Body: {enabled*: boolean, globalReadLimit*: integer, globalReadWindowSeconds*: integer, globalWriteLimit*: integer, globalWriteWindowSeconds*: integer, endpointReadLimit*: integer, endpointReadWindowSeconds*: integer, endpointWriteLimit*: integer, endpointWriteWindowSeconds*: integer, envManagedFields: [enabled|globalReadLimit|globalReadWindowSeconds|globalWriteLimit|globalWriteWindowSeconds|endpointReadLimit|endpointReadWindowSeconds|endpointWriteLimit|endpointWriteWindowSeconds] (read-only)}
Returns 200: {enabled*: boolean, globalReadLimit*: integer, globalReadWindowSeconds*: integer, globalWriteLimit*: integer, globalWriteWindowSeconds*: integer, endpointReadLimit*: integer, endpointReadWindowSeconds*: integer, endpointWriteLimit*: integer, endpointWriteWindowSeconds*: integer, envManagedFields*: [enabled|globalReadLimit|globalReadWindowSeconds|globalWriteLimit|globalWriteWindowSeconds|endpointReadLimit|endpointReadWindowSeconds|endpointWriteLimit|endpointWriteWindowSeconds] (read-only)}
Errors: 400, 401, 403, 409, 415, 429

