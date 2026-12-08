# The Winds of Murim — Workspace Agent Rules

Authoritative technical and product references for every Antigravity session in this repository:

- **Technical Source of Truth:** `docs/project-profile.md` (UE 5.8, C++20, Python 3.11+, module boundaries, headless Blender/Gaea/UE5 pipelines, naming prefixes, verification suites).
- **Owner Decisions & Standing Rules:** `docs/decisions.md` (`DEC-000`..`DEC-029`, `PROC-001`..`PROC-005`, `ART-RULE-001`..`004`). Whenever an agent profile and `docs/decisions.md` disagree, `docs/decisions.md` wins.
- **Vision, Roadmap & Art Direction:** `docs/vision.md`, `docs/scope.md`, `docs/art-direction.md` (*Radiant Celestial Courts*).

## Agent Profiles (`.agents/agents/`)

Select a role via `/agents`, `agy --agent <name>`, or `invoke_subagent`:
- `product-manager` — Vision, roadmap, product specs & `ART-XXX` scope inventories (`docs/specs/vX.Y.Z.md`).
- `software-architect` — Companion technical specs (`docs/specs/vX.Y.Z-technical-spec.md` on `vX.Y.Z-spec`): quantitative balance, `MurimCore`/`MurimGame` architecture, 3-part `ART-XXX` contracts, `ARCH-NNN` tickets, and `T-*`/`LINT-ART-*`/`PT-*` test plans.
- `designer` — `docs/art-direction.md`, A/B/C look-dev mockups (`docs/references/`), `ART-XXX` look lock (`docs/specs/vX.Y.Z.md`), 2D `ArtSource/` delivery, and `PT-N` capture sign-off.
- `orchestrator` — Executes approved `docs/specs/vX.Y.Z-technical-spec.md` Execution Plans (paired with `docs/specs/vX.Y.Z.md`) on `vX.Y.Z-impl`: audits `Owns`/`Shared edits`, cuts isolated per-ticket worktrees, dispatches headless `agy` child agents with role models, enforces Exclusive Hardware Verification, audits diffs/reports, and merges verified branches in group order.
- `implementer` — Headless `MurimCore` C++20, `MurimGame` runtime/UI, Part 2 coupling hooks, `Content/Data/*.json`, and `T-*`/`PT-*` harnesses in isolated worktrees.
- `technical-artist` — Headless Blender `bpy`, Gaea/terrain, `_ORM` packing, `LINT-ART-*`, headless UE5 Python import, Master Materials, PCG, VFX, and lighting.
- `art-reviewer` — Read-only independent likeness & provenance review (`PROC-004`, owner-assigned only).

## Workspace Skills (`.agents/skills/`)

Activate on demand or via `/<skill-name>`:
- `ue5-cpp-architecture`, `ue5-python-import`, `blender-headless-bpy`, `terrain-gaea-pipeline`, `pbr-art-pipeline`, `git-worktree-lfs`, `quality-gates-verify`.

## Deterministic Quality Gates & Verification

- Use `.venv/bin/python` (or `PYTHON_VENV` from gitignored `.env.local`, fallback `python3`).
- Run deterministic gates via `quality-gates/run_gates.py` (`--list` for all 7 gates) and suites via `bash tools/verify-all.sh --suite <gates|core|engine|art|playtest|all>`.
- Never commit secrets, `.env.local`, or hardcoded local user paths (`SP-1`, `SP-2`).
- Only the project owner may waive a blocking gate finding (`WAIVED: <XX-F-NNN>` in `docs/decisions.md`).
