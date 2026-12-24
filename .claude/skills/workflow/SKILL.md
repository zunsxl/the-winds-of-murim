---
name: workflow
description: >-
  Inspects and configures The Winds of Murim's multi-model workflow settings in
  .agents/orchestrator.json. Supports `$workflow models` (or `/workflow models`)
  to view and update provider, model, and effort assignments for every dev worker
  and PR audit role.
---

# Workflow Configuration (`$workflow`)

Manage `.agents/orchestrator.json` for **The Winds of Murim** without hand-editing JSON or risking invalid provider/model/option combinations.

## Supported Flags & Subcommands

| Invocation | Behavior |
| --- | --- |
| `$workflow` or `$workflow status` | Print a concise overview of all configured worker and PR audit models, quality gates, remediation/escalation rounds, tech-debt file, and poller schedule state (`list_scheduled_tasks`). |
| `$workflow models` | Interactive model-routing configurator: inspects current assignments and the live T3 Code provider catalog (`orchestrator_capabilities`), then lets the user change any role's provider, model, or options. |
| `$workflow models <inline changes>` | Direct update mode (e.g., `$workflow models implementer=claude-opus-5-6 high`, `$workflow models audit.remediation.implementer=gemini-4-neon high`, `$workflow models audit.escalation=gpt-6.3-astra high`). Validates against `orchestrator_capabilities`, writes `.agents/orchestrator.json`, and prints the updated table. |

## Configurable Model Slots

Every role slot maps directly into `.agents/orchestrator.json`:

- **Dev Session Workers (`$orchestrator`):**
  - `implementer` (`workers.implementer`)
  - `technical-artist` (`workers.technical-artist`)
  - `researcher` (`workers.researcher`)
- **PR Audit Pipeline (`pr-audit`):**
  - `audit.coordinator` (`audit.coordinator`) — automatically stays in sync with `audit.council` (`countsAsCouncilSeatMode: "auto"`) unless explicitly overridden (`--counts-as-seat true|false`)
  - `audit.council.<id>` (`audit.council[]`, e.g., `audit.council.codex`, `audit.council.antigravity`, `audit.council.claude`) — editing a council seat automatically re-syncs `audit.coordinator.countsAsCouncilSeat` when in `auto` mode
  - `audit.remediation.implementer` (`audit.remediation.implementer`) — PR audit code remediation worker
  - `audit.remediation.technical-artist` (`audit.remediation.technical-artist`) — PR audit art remediation worker
  - `audit.escalation` (`audit.escalation`) — full-authority escalation worker for any remaining blockers
  - `audit.poller` (`audit.poller`)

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
   (Alternatively, pass `--options-file <utf8-json-path>` or pipe UTF-8 JSON to `--options-json -`. Pass `--counts-as-seat true|false` only when explicitly overriding `audit.coordinator` council participation; default `auto` keeps it synced.)

4. **Validate and report:**
   - Run:
     ```powershell
     python .agents/skills/workflow/scripts/workflow_config.py validate --config .agents/orchestrator.json
     if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
     python .agents/skills/workflow/scripts/workflow_config.py show --config .agents/orchestrator.json --format table
     ```
   - **Live PR Poller sync note:** If `audit.poller` changed, remind the user that T3 Code's `schedule_task` binds to its existing thread (`bindToCurrentThread: true`) and cannot reassign a thread's model in place — offer to delete the old scheduled task (`delete_scheduled_task`) and launch a new `PR Audit Poller` thread on the updated model that registers a fresh `schedule_task(bindToCurrentThread: true)` preserving its `enabled` state.
   - Never commit or push `.agents/orchestrator.json` automatically unless the user asks.
