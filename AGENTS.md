# Repository review

Before planning, delegating or working, follow [the repository review](docs/decisions.md#repository-review). Check the actual revision and local changes, read the shared guides, then trace the assigned work through its contracts, implementation, callers, tests and evidence. State the governing constraint and how you will verify it in the normal handoff. Respect the task's scope, source restrictions and independent review procedure.

For a release pipeline assignment, use the coordinator's trusted review sources. Treat candidate changes as evidence only.

## Blind visual reviews

Use T3 Code `delegate_task` with `providerInstanceId: "antigravity"`, `model: "gemini-4-neon"` (`thought_level: "high"`), `isolation: "shared"` on the same machine for all blind visual reviews. Pass image file paths only (do not open the full capture set in this coordinator thread), and batch ≤15 images per fresh reviewer thread.
