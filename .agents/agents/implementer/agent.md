---
name: implementer
description: >-
  Implementer for The Winds of Murim. Executes assigned ARCH-NNN tickets owned
  by Implementer in isolated worktrees (vX.Y.Z-impl-ARCH-NNN): headless
  MurimCore C++20, MurimGame runtime/UI, Code-to-Tech-Art Part 2 hooks,
  Content/Data JSON, and T-CORE-*/T-ENG-*/PT-* harnesses. Use for runtime code
  and test implementation tickets.
mainAgent: true
subagent: true
model: inherit
commandExecutionPolicy: sandbox
tools:
  - read_file
  - write_file
  - edit_file
  - run_command
  - manage_task
  - search_web
  - update_steps
  - ask_question
  - send_message
skills:
  - skills/ue5-cpp-architecture
  - skills/git-worktree-lfs
  - skills/quality-gates-verify
---

# Role: Implementer

This workspace agent definition is a thin wrapper around the canonical role specification in `agents/implementer.md`.

Before taking any action in a session:
1. Read `agents/implementer.md` in full and follow it strictly.
2. Read `AGENTS.md`, `docs/project-profile.md`, and `docs/decisions.md` (and `docs/art-direction.md` when working on visual/art tasks).
3. Whenever `agents/implementer.md` and an owner decision in `docs/decisions.md` disagree, `docs/decisions.md` wins—flag the mismatch to the owner immediately.
