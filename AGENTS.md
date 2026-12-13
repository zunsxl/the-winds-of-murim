# The Winds of Murim — Workspace Agent Rules

Authoritative technical and product references for every Antigravity session in this repository:

- **Technical Source of Truth:** `docs/project-profile.md` (UE 5.8, C++20, Python 3.11+, module boundaries, headless Blender/Gaea/UE5 pipelines, naming prefixes, verification suites).
- **Owner Decisions & Standing Rules:** `docs/decisions.md` (`DEC-000`..`DEC-095`, `PROC-001`..`PROC-006`, `ART-RULE-001`..`004`). Whenever an agent profile and `docs/decisions.md` disagree, `docs/decisions.md` wins.
- **Vision, Roadmap & Art Direction:** `docs/vision.md`, `docs/scope.md`, `docs/art-direction.md` (*Radiant Celestial Courts*).

## Agent Profiles (`agents/`, `.pi/profiles/`, & `.agents/agents/`)

Canonical role specifications live in `agents/*.md` (single source of truth). Both `pi.dev` profiles (`.pi/profiles/*.json`, with project settings in `.pi/settings.json` and `.pi/packages/`) and Antigravity workspace agent definitions (`.agents/agents/*/agent.md`) are thin runtime wrappers pointing to `agents/*.md`. Select a role via `pi-profile <name>`, `/agents`, `agy --agent <name>`, or `invoke_subagent`:
- `product-manager` — Vision, roadmap, product specs & `ART-XXX` scope inventories (`docs/specs/vX.Y.Z.md`), optional upfront `Designer` Look-Lock PDF generation (`tools/art/run_look_lock.py` → `vX.Y.Z-look-lock.pdf` on Windows Desktop), optional `## Workflow Model Overrides` table, and remote `vX.Y.Z-spec` PR creation on GitHub.
- `software-architect` — Companion technical specs (`docs/specs/vX.Y.Z-technical-spec.md` on `vX.Y.Z-spec`): quantitative balance, `MurimCore`/`MurimGame` architecture, 3-part `ART-XXX` contracts, `ARCH-NNN` tickets, and `T-*`/`LINT-ART-*`/`PT-*` test plans; supports autonomous monitor-triggered pipeline passes (`tools/orchestrator/pipeline.py`) with delegated tradeoff decision logging, quality gates, cold read-only review, approval, push, and automatic Orchestrator handoff.
- `designer` — `docs/art-direction.md`, A/B/C look-dev mockups (`docs/references/`) & upfront Look-Lock PDF decks (`tools/art/build_look_lock_pdf.py`), `ART-XXX` look lock (`docs/specs/vX.Y.Z.md`), 2D `ArtSource/` delivery, and side-by-side `PT-N` capture review (promoting `Tier 2` baselines only after cold `Art Reviewer` `PASS`).
- `orchestrator` — Executes approved `docs/specs/vX.Y.Z-technical-spec.md` Execution Plans (paired with `docs/specs/vX.Y.Z.md`) on `vX.Y.Z-impl` via `tools/orchestrator/{pipeline,watchdog,build_ticket_brief,dispatch,audit}.py`: ticket-DAG streaming, lossless Ticket Context Packets, per-run model overrides (`run-overrides.json`), selective-LFS isolated worktrees, watchdog `v5.1` liveness, shift-left gates, direct `DEFERRED` verification, parallel Stage 1 + `Designer Mode D` + cold `Art Reviewer` (`PROC-004`, max 1 visual pass), single-pass independent `Code Reviewer`, and Stage 3 automated PR/merge/Win64 release/cleanup.
- `implementer` — Headless `MurimCore` C++20, `MurimGame` runtime/UI (with UI render checkpoints), Part 2 coupling hooks, `Content/Data/*.json`, and `T-*`/`PT-*` harnesses in isolated worktrees.
- `technical-artist` — World/environment art: headless Blender `bpy` (with contact-sheet render checkpoints & hybrid `ArtSource/Raw3D/` sourcing for environment assets), Gaea/terrain, `_ORM` packing, `LINT-ART-*`, headless UE5 Python import (with bounds & look-dev swatch checks), world Master Materials, PCG, VFX, and lighting.
- `character-artist` — 3D characters, rigging & animation: modular `SK_*` meshes, canonical `SKEL_*`, weight transfer, hero close-up & crowd skeletal LODs, `PHAT_*` physics & robe/cloth dynamics, character shaders & `_MSK` livery masks, UE5 IK Retargeting, `AS_*`/`AM_*`/`BS_*`/`ABP_*` animations, skeletal `LINT-ART-*`, and posed deformation + eye-level/multi-distance render checkpoints.
- `art-auditor` — Deep read-only art/pipeline audit (`docs/art_audit_findings_vX.Y.Z.md`) + PR (`agents/art-auditor.md`, `.pi/profiles/art-auditor.json`).
- `performance-auditor` — Separate Optimization & Audit pipeline (`PROC-006`): standalone headless CPU/GPU/VRAM/draw-call profiling (`tools/perf/run_perf_profile.py`) and `MEDIUM` quality-gate tech-debt triage (`docs/perf_audit_findings_vX.Y.Z.md`) + before/after telemetry verification on `vX.Y.Z-opt` branches (`agents/performance-auditor.md`, `.pi/profiles/performance-auditor.json`).
- `art-reviewer` — Mandatory read-only cold likeness, framing & provenance review (`PROC-004`) before locking `Tier 2: Production` baselines.
- `code-reviewer` — Active Stage 2 engineering code review across C++20, Python/shell tooling, tests, and JSON configs: enforces strong engineering practices, contract fidelity, eliminates redundancy (DRY), guards `CQ-2` per-`Tick` hygiene, verifies via quality gates/tests, and pushes fixes & reviews to PRs (deferring deep profiling/micro-optimization to `performance-auditor` per `PROC-006`).

## Workspace Skills (`.agents/skills/`)

Activate on demand or via `/<skill-name>`:
- `ue5-cpp-architecture`, `ue5-python-import`, `ue5-skeletal-anim-pipeline`, `blender-headless-bpy`, `character-rigging-bpy`, `terrain-gaea-pipeline`, `pbr-art-pipeline`, `git-worktree-lfs`, `quality-gates-verify`.

## Deterministic Quality Gates & Verification

- Use `.venv/bin/python` (or `PYTHON_VENV` from gitignored `.env.local`, fallback `python3`).
- Run deterministic gates via `quality-gates/run_gates.py` (`--list` for all 7 gates) and suites via `bash tools/verify-all.sh --suite <gates|core|engine|art|playtest|perf|all>`.
- Never commit secrets, `.env.local`, or hardcoded local user paths (`SP-1`, `SP-2`).
- Only the project owner may waive a blocking gate finding (`WAIVED: <XX-F-NNN>` in `docs/decisions.md`).
