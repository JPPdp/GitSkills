# InfoWest SOP / Work Instructions Template

## Overview

Standard Operating Procedures (SOPs) and Work Instructions (WIs) at InfoWest follow an AS9100-inspired format. All SOPs use the same numbered section structure regardless of team or topic. The format is designed to be scannable by field techs, NOC analysts, and office staff alike.

## Document Header

Every SOP starts with:

1. **InfoWest logo** (top of page)
2. **"SOP/WI"** label in bold
3. **Metadata table** (centered, 3 columns):
   - Specification: `IW-XXXX` (or `XXXX-xx` if not yet assigned)
   - Revision: Letter (A, B, C...) or `X` for initial draft
   - AS9100 Section: Reference to applicable quality section, or `X-X-X` placeholder
4. **Title** in italics, centered, inside a bordered cell

Example metadata table:

```
| Specification: IW-0060 | Revision: A | AS9100 Section: X-X-X |
```

## Required Sections

### 1.0 Objective

One to three sentences stating the purpose of the procedure. Start with "To..." followed by an action verb.

**Good examples:**
- "To provide a step-by-step process for configuring a Calix GigaSpire router, including setup in both the Calix interface and Calix Cloud."
- "To submit an Installation Failure Review request before failing an Installation Job."
- "To receive prompt remote assistance with all NOC and NetOps related issues."

**Guidance:**
- Be specific about *what* and *why*, not *how* (that's the Process section)
- Keep it to one paragraph

### 2.0 Responsibilities

List the role(s) responsible for executing and maintaining the procedure. Format as bullet points with the role in bold, followed by a colon and description.

**Simple format** (single owner):
```
Director of Field Operations or delegate is responsible for maintenance of this procedure.
```

**Multi-role format:**
```
* **IT Field Technician:**
   Conducts on-premise discovery, documents all required data, and submits findings.

* **IT Manager:**
   Reviews collected data, ensures completeness, and initiates quoting or onboarding workflow.

* **Account Manager:**
   Acts as the main point of contact for the customer; coordinates scheduling and follow-up.
```

**Guidance:**
- Always identify who *owns* the document (responsible for updates/maintenance)
- List roles, not individual names (people change, roles persist)
- If multiple roles, list in order of involvement (primary executor first)

### 3.0 Definitions

Define key terms, tools, systems, or acronyms referenced in the procedure. Use bold or bold-italic for the term, followed by the definition.

**Format:**
```
***Term***
Definition text explaining what it is and why it matters in this context.

**Another Term**
Definition text.
```

**Guidance:**
- Include InfoWest-specific tools: Sonar, AMS, cnHeat, Vetro, cnMaestro, ClickUp, Slack, etc.
- Include industry terms that a new hire might not know
- Don't define obvious terms; focus on things specific to InfoWest or the procedure
- Keep definitions concise (1-3 sentences)

### 4.0 Process

The core of the SOP. Numbered steps using the format `4.X` for major steps and `4.X.X` for sub-steps.

**Step formatting:**

```
**4.1** Step Title (optional, bold)
Step description or instruction.

**4.2** Another Step
4.2.1 Sub-step detail
4.2.2 Another sub-step

**4.3** Step with bullet details
* Detail A
* Detail B
```

**Guidance:**
- Each major step (4.1, 4.2...) should represent a distinct phase or action
- Use sub-steps (4.1.1, 4.1.2) when a major step has multiple sequential parts
- Use bullet points within a step for non-sequential details (options, settings, items to check)
- Write in imperative mood: "Navigate to...", "Select the...", "Enter the..."
- Include specific system paths, URLs, field names, and menu locations where applicable
- For decision points, use "If/Then" or "Option A / Option B" formatting
- Call out Slack channels with `#channel-name` and user groups with `@group-name`
- Include screenshots or image references where a visual would significantly aid comprehension

**Process complexity guidelines:**
- Simple SOPs (3-6 steps): Flat numbering (4.1, 4.2, 4.3...)
- Medium SOPs (7-15 steps): Group into phases with sub-steps
- Complex SOPs (15+ steps): Use sub-headings within Process (e.g., "4.2 On-Site Discovery") and consider appending a checklist

### Notes (Optional)

Additional context, tips, or important callouts that don't fit neatly into the Process steps. Place between Process and Governing Documents.

```
**Notes:**
The NOC backdoor number is listed in #netops-help
No additional button press is needed when calling the backdoor line.
```

## Footer Sections

These appear after the Process (and optional Notes) section, in this exact order:

### Governing Documents

Reference any parent policies, related SOPs, or external standards this procedure supports. Use "N/A" if none.

```
**Governing Documents:** N/A
```

### Records

Where records of this procedure's execution are stored or retained.

```
**Records:** Records will be retained with AMS, cnHeat, Slack and Sonar.
```

### Metrics

What measurements or KPIs track this procedure's effectiveness. Can note "no metrics currently tracked" if applicable, but mention if data *could* be provided on request.

```
**Metrics:** There are no metrics being kept however, if requested, data can and will be provided.
```

Or with actual metrics:
```
**Metrics:**
* Percentage of complete discovery forms submitted within 24 hours
* Number of missing/incomplete items found in post-audit review
```

### Training

How personnel are trained on this procedure.

```
**Training:** Training will be assigned by Controlling Manager, this procedure and on the job training.
```

### Revision History Table

Always include at the bottom. 12-row table with 4 columns. First row filled for initial creation, remaining rows blank for future revisions.

```
| Revision | Date | Description of Revision | Approval Authority |
| -------- | ---- | ----------------------- | ------------------ |
| A        | MM/DD/YY | Creation. | Controlling Manager |
|          |      |                         |                    |
|          |      |                         |                    |
... (12 rows total)
```

**Revision conventions:**
- Letters for revisions: A (initial), B (first revision), C, etc.
- Date format: M/DD/YY (e.g., 9/24/24)
- First revision always says "Creation." with approval by "Controlling Manager"

## Appendices (Optional)

For complex SOPs, a checklist or reference table can follow the Revision History table. Separate it with a heading like:

```
## Checklist – [Procedure Name]
```

Use this for:
- Discovery forms or field checklists
- Equipment/tool inventories
- Decision matrices
- Quick-reference cards for field use

## Writing Style

- **Tone**: Clear, direct, no fluff. Write for the person doing the work.
- **Voice**: Imperative ("Navigate to...", "Select the..."). Third person for Responsibilities ("The technician will...").
- **Specificity**: Include exact URLs, menu paths, field names, credentials references, Slack channels. Vague instructions create support tickets.
- **InfoWest tools**: Always define them in 3.0 Definitions if referenced in the Process, even common ones like Sonar or Slack, since SOPs may be read by new hires.
- **Screenshots**: Reference with `[Screenshot: description]` placeholder. The author should add actual images when finalizing in Google Docs.

## Common InfoWest Tools & Systems (for Definitions section)

Use these standard definitions when referencing InfoWest tools. Adjust as needed for context:

- **Sonar**: An all-in-one software platform for ISPs, offering tools for customer management, billing, scheduling, and network monitoring.
- **AMS**: An InfoWest internal web application and database used for network authentication, monitoring, configuration, and troubleshooting.
- **cnHeat**: Cambium Networks' software solution providing data-driven heatmaps for optimizing wireless network coverage and performance.
- **cnMaestro**: Cambium Networks' cloud-based network management platform for configuring, monitoring, and managing wireless infrastructure.
- **Vetro**: A GIS-based fiber network planning and management platform used for mapping fiber routes, splice points, and service availability.
- **Slack**: A collaboration platform integrating messaging, file sharing, and productivity tools for team communication and project management.
- **ClickUp**: InfoWest's project management platform used for task tracking, workflows, and team coordination across all departments.
- **Calix Cloud**: A cloud-based platform for managing and monitoring Calix-powered subscriber devices and services.

## Output Format

When creating an SOP as a Word document (.docx), use the `iw-docx` skill for InfoWest branding (colors, fonts, page layout). The SOP content structure defined here provides the *what*; the docx skill provides the *how* for rendering.

When creating an SOP as plain text (Slack, Google Docs draft, etc.), follow the section structure above using Markdown formatting.
