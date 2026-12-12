---
name: git-worktree-lfs
description: >-
  Guides Antigravity CLI (agy) isolated Git worktree workflows, branch naming
  (vX.Y.Z-spec, vX.Y.Z-impl, vX.Y.Z-impl-ARCH-NNN), Git LFS binary asset
  tracking, strict ticket path ownership auditing, and Exclusive Hardware
  Verification serialization. Use when creating worktrees, integrating ticket
  branches, auditing Owns/Shared edits, or adding binary assets. Don't use for
  running quality gates themselves (use quality-gates-verify).
---

# Git Worktrees, Branching & LFS Workflow (`PROC-001`)

Follow `docs/project-profile.md` (Section 1 & 4) and `docs/decisions.md` (`PROC-001`) for conflict-free parallel execution with Antigravity CLI (`agy`).

## 1. Branch & Worktree Naming Conventions

| Stage | Branch Pattern | Owner / Purpose |
| :--- | :--- | :--- |
| **Version Spec** | `vX.Y.Z-spec` (never `vX.Y.Z`) | Product Manager (`docs/specs/vX.Y.Z.md`) → Software Architect (`docs/specs/vX.Y.Z-technical-spec.md`) → Designer (Look Lock) |
| **Integration** | `vX.Y.Z-impl` | Orchestrator merges verified ticket branches in Execution Plan group order |
| **Parallel Ticket** | `vX.Y.Z-impl-ARCH-NNN` | Isolated Git worktree per ticket (`Implementer`, `Technical Artist`, `Character Artist`, or `Designer`) |
| **Standalone Art Direction** | `art-direction-<topic>` | Designer pre-spec/standalone `docs/art-direction.md` amendments |

### Creating and Cleaning Up a Ticket Worktree

```bash
# Create isolated worktree from the spec/integration base commit
git worktree add -b vX.Y.Z-impl-ARCH-001 ../twom-ARCH-001 <base-sha>

# Launch Antigravity CLI in that worktree with the assigned agent profile
agy --agent implementer

# After verification and integration into vX.Y.Z-impl, remove the worktree
git worktree remove ../twom-ARCH-001
```

## 2. File Ownership & Binary/LFS Lock Rules

- **Strict `Owns` / `Shared edits` Audit & Contract Fidelity:** Before committing on a ticket branch, run `git diff --name-only <base-sha>...HEAD` and verify every changed path is in your ticket's `Owns` or `Shared edits` list. Revert any accidental extra edits. **Never silently downgrade a contracted engine architecture** (e.g., replacing a contracted `ALandscape` with a coarse `StaticMesh`) just to stay inside an incomplete `Owns` list—block and escalate to the Orchestrator / Software Architect.
- **WorldPartition OFPA Ownership:** Any ticket owning a WorldPartition `.umap` (`Content/Maps/<Level>.umap`) must also include `Content/__ExternalActors__/Maps/<Level>/` and `Content/__ExternalObjects__/Maps/<Level>/` in `Owns`.
- **Review & Baseline Branch Hygiene:** Visual/art review records (`tests/playtest/vX.Y.Z-visual-review.md`, `tests/playtest/vX.Y.Z-art-review-vN.md`) and locked `tests/playtest/baselines/` belong strictly on `vX.Y.Z-impl`, never on `vX.Y.Z-spec`.
- **Zero Parallel Binary Collisions:** Never let two concurrent worktrees edit the same binary/LFS asset (`.umap`, `.uasset`, `.blend`, `.terrain`, source `.png`). Isolate parallel level work into separate WorldPartition Data Layers or Sublevels, or serialize them across Execution Plan groups.
- **Git LFS Tracking (`.gitattributes`):** Ensure Git LFS is initialized (`git lfs install --local`) and tracks:
  `*.uasset`, `*.umap`, `*.fbx`, `*.glb`, `*.blend`, `*.terrain`, `*.png`, `*.exr`, `*.tga`, `*.wav`.
- **Never Commit Untracked Local State:** `.env.local`, `.venv/`, `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`, `.vs/`, `.idea/` must stay gitignored.

## 3. Exclusive Hardware Verification Serialization

Per `docs/project-profile.md` Section 4:
- **Run Concurrently Across Worktrees:** Headless `core` (`T-CORE-*`), `art` (`LINT-ART-*`), and `quality-gates/run_gates.py` checks.
- **Serialize One Worktree at a Time:** GPU-bound `engine` (`T-ENG-*`) and packaged `Test`-build `playtest` (`Measure` / `Capture`) suites. Never run parallel GPU verification or concurrent Unreal Editor locks against the same hardware.
