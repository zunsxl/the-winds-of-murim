---
name: workflow
description: >-
  Inspects and configures The Winds of Murim's multi-model workflow settings in
  .agents/orchestrator.json. Supports `$workflow models` (or `/workflow models`)
  to view and update provider, model, and effort assignments for development,
  the Issues Pipeline and the Release Pipeline.
---

# Workflow Configuration (`$workflow`)

Manage `.agents/orchestrator.json` for **The Winds of Murim** without hand-editing JSON or risking invalid provider/model/option combinations.

## Supported Flags & Subcommands

| Invocation | Behavior |
| --- | --- |
| `$workflow` or `$workflow status` | Show worker and coordinator models, quality gates, remediation and escalation limits, and the tech debt file. Look up each pipeline's own `trigger.webhookTaskId` with `list_scheduled_tasks` and report their statuses separately. |
| `$workflow models` | Interactive model-routing configurator: inspects current assignments and the live T3 Code provider catalog (`orchestrator_capabilities`), then lets the user change any role's provider, model, or options. |
| `$workflow models <inline changes>` | Direct update mode (e.g., `$workflow models releasePipeline.remediation.implementer=claude-opus-5-6 medium`, `$workflow models releasePipeline.remediation.technical-artist.fallback=claude-opus-5-6 high`, `$workflow models releasePipeline.escalation=gpt-6.3-astra high`). Validates against `orchestrator_capabilities`, writes `.agents/orchestrator.json`, and prints the updated table. |

## Configurable Model Slots

Every role slot maps directly into `.agents/orchestrator.json`:

- **Dev Session Workers (`$orchestrator`):**
  - `technical-artist` (`workers.technical-artist`)
  - `researcher` (`workers.researcher`)
- **Issues Pipeline (`issues-pipeline`)**
  - `issuesPipeline.coordinator` examines the issue, verifies the fix and opens the PR.
  - `issuesPipeline.remediation.implementer` handles code and tests.
  - `issuesPipeline.remediation.technical-artist` handles art and asset tooling.
  - Each slot supports an explicit `.fallback`. For example, `$workflow models issuesPipeline.remediation.implementer=claude-opus-5-6 medium` updates only the issue worker. Issue settings leave the release council, dispatcher and review policy unchanged.
- **Release Pipeline (`release-pipeline`):**
  - `releasePipeline.coordinator` (`releasePipeline.coordinator`) — automatically stays in sync with `releasePipeline.council` (`countsAsCouncilSeatMode: "auto"`) unless explicitly overridden (`--counts-as-seat true|false`)
  - `releasePipeline.council.<id>` (`releasePipeline.council[]`, e.g., `releasePipeline.council.codex`, `releasePipeline.council.antigravity`, `releasePipeline.council.claude`) — editing a council seat automatically re-syncs `releasePipeline.coordinator.countsAsCouncilSeat` when in `auto` mode
  - `releasePipeline.remediation.implementer` (`releasePipeline.remediation.implementer`) — release pipeline code remediation worker
  - `releasePipeline.remediation.technical-artist` (`releasePipeline.remediation.technical-artist`) — release pipeline art remediation worker (supports optional `.fallback` slot)
  - `releasePipeline.escalation` (`releasePipeline.escalation`) — full-authority escalation worker for remaining blockers and merge conflicts
  - `releasePipeline.documentation` (`releasePipeline.documentation`) — post-`PASS` behavior verification & living documentation updater (supports optional `.fallback` slot)
- **Optional fallback slots:** Append `.fallback` to any worker, remediation, documentation, or escalation slot (e.g., `releasePipeline.remediation.technical-artist.fallback`, `releasePipeline.documentation.fallback`) to configure an explicit fallback provider/model/options entry.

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
   (Alternatively, pass `--options-file <utf8-json-path>` or pipe UTF-8 JSON to `--options-json -`. Pass `--counts-as-seat true|false` only when explicitly overriding `releasePipeline.coordinator` council participation; default `auto` keeps it synced.)

4. **Validate and report:**
   - Run:
     ```powershell
     python .agents/skills/workflow/scripts/workflow_config.py validate --config .agents/orchestrator.json
     if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
     python .agents/skills/workflow/scripts/workflow_config.py show --config .agents/orchestrator.json --format table
     ```
   - Never commit or push `.agents/orchestrator.json` automatically unless the user asks.
