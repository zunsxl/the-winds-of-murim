---
name: workflow
description: >-
  Inspects and configures The Winds of Murim's multi-model workflow settings in
  .agents/orchestrator.json. Supports `$workflow models` (or `/workflow models`)
  to view and update provider, model, and effort assignments for development,
  the Issues Pipeline, the Release Pipeline and the Verification Pipeline.
---

# Workflow Configuration (`$workflow`)

Manage `.agents/orchestrator.json` for **The Winds of Murim** without hand-editing JSON or risking invalid provider/model/option combinations.

## Supported Flags & Subcommands

| Invocation | Behavior |
| --- | --- |
| `$workflow` or `$workflow status` | Show worker and coordinator models, quality gates, the worker limit and the tech debt file. Look up each pipeline's own `trigger.webhookTaskId` with `list_scheduled_tasks` and the Verification Pipeline's `schedule.taskId`, and report their statuses separately. An empty `schedule.taskId` means the nightly task does not exist yet. |
| `$workflow models` | Interactive model-routing configurator: inspects current assignments and the live T3 Code provider catalog (`orchestrator_capabilities`), then lets the user change any role's provider, model, or options. |
| `$workflow models <inline changes>` | Direct update mode (e.g., `$workflow models releasePipeline.remediation.implementer=claude-opus-5-6 high`, `$workflow models releasePipeline.remediation.technical-artist.fallback=claude-opus-5-6 high`). Validates against `orchestrator_capabilities`, writes `.agents/orchestrator.json`, and prints the updated table. |

## Configurable Model Slots

Every role slot maps directly into `.agents/orchestrator.json`:

- **Dev Session Workers (`$orchestrator`):**
  - `technical-artist` (`workers.technical-artist`)
  - `researcher` (`workers.researcher`)
- **Issues Pipeline (`issues-pipeline`)**
  - `issuesPipeline.coordinator` examines the issue, verifies the fix and opens the PR.
  - `issuesPipeline.remediation.implementer` handles code and tests.
  - `issuesPipeline.remediation.technical-artist` handles art and asset tooling.
  - Each slot supports an explicit `.fallback`. For example, `$workflow models issuesPipeline.remediation.implementer=claude-opus-5-6 medium` updates only the issue worker. Issue settings leave the Release Pipeline unchanged.
- **Release Pipeline (`release-pipeline`):**
  - `releasePipeline.coordinator` runs the remediation thread and merges its PR.
  - `releasePipeline.remediation.technical-artist` fixes findings in 3D models, art, materials, effects and lighting.
  - `releasePipeline.remediation.implementer` fixes everything else: systems, mechanics, controls, tools, data and tests.
  - `releasePipeline.escalation` resolves conflicts with `main` so that the PR can merge. Its `maxRounds` limits the tries in one thread.
- **Verification Pipeline (`verification-pipeline`):**
  - `verificationPipeline.coordinator` runs the nightly audit, opens its PR and merges it.
  - `verificationPipeline.council.codex`, `.council.antigravity` and `.council.claude` review the day's code and vote on each other's findings. The three seats must stay on three different providers and have no fallback.
  - `verificationPipeline.artAudit.auditor` looks at pictures of the running game and reports art defects.
  - `verificationPipeline.remediation.technical-artist` and `verificationPipeline.remediation.implementer` fix the findings, split as in the Release Pipeline.
  - `verificationPipeline.escalation` resolves conflicts between the nightly PR and `main`.
  - These settings leave the Release Pipeline and the Issues Pipeline unchanged.
- **Optional fallback slots:** Append `.fallback` to any slot except a council seat (e.g., `releasePipeline.remediation.technical-artist.fallback`) to configure an explicit fallback provider/model/options entry.

## Execution Steps for `$workflow models`

1. **Read current settings & live provider catalog in parallel:**
   - Run:
     ```powershell
     python .agents/skills/workflow/scripts/workflow_config.py show --config .agents/orchestrator.json --format table
     ```
   - Call `orchestrator_capabilities` to get the authoritative list of currently enabled `providerInstanceId` values, model IDs, and valid `options` keys/values (`reasoningEffort`, `thought_level`, `effort`, etc.).
   - Never allow or write a disabled provider, unknown model ID, or invalid option key/value.

2. **Collect requested changes:**
   - **If the user supplied inline changes:** Parse target slot(s), resolve the matching `providerInstanceId`, `model`, and exact option key/value from `orchestrator_capabilities` (ask a single concise question only if ambiguous).
   - **If no inline changes were supplied:** Show the current model table and let the user pick which role slot(s) to reconfigure using `ask_question` (when available in your toolset) or a concise numbered plain-text list, then present the live enabled provider/model/effort options from `orchestrator_capabilities` for those chosen slots.

3. **Apply changes atomically via the PowerShell 5.1-safe helper CLI:**
   For each updated slot, use repeatable `--option KEY=VALUE` flags (never pass raw quoted JSON strings on Windows PowerShell 5.1, which strips inner double quotes; use `--clear-options` to clear to `{}`, or omit `--option` to preserve existing options):
   ```powershell
   python .agents/skills/workflow/scripts/workflow_config.py set --config .agents/orchestrator.json --slot <slot> --provider <providerInstanceId> --model <model> --option <key>=<value>
   ```
   (Alternatively, pass `--options-file <utf8-json-path>` or pipe UTF-8 JSON to `--options-json -`.)

4. **Validate and report:**
   - Run:
     ```powershell
     python .agents/skills/workflow/scripts/workflow_config.py validate --config .agents/orchestrator.json
     if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
     python .agents/skills/workflow/scripts/workflow_config.py show --config .agents/orchestrator.json --format table
     ```
   - Never commit or push `.agents/orchestrator.json` automatically unless the user asks.
