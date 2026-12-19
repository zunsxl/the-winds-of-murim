# City & Region Expansion Playbook — Full-District In-One-Go Craft (`DEC-133`)

**Status:** Standing Governance ([DEC-133](decisions.md#city--region-expansion-governance-standing))  
**Applies to:** Shuangjin Proper (`D1`–`D6`) and all future Yunchuan cities, towns, sect seats, and celestial regions ([docs/scope.md](scope.md))  
**Pipeline:** Classic `PROC-001` (`vX.Y.Z-spec` Product Spec + Dossier → Autonomous `Software Architect` Technical Spec → `Orchestrator` Worktree `ARCH-NNN` DAG → UE5 Integration → `Designer Mode D` + Cold `Art Reviewer` `PROC-004`)  
**Workspace Entry Point:** `.agents/skills/develop/SKILL.md` (`/skill:planner` → `/develop <region>`) and `tools/city/survey_region.py`

---

## 1. Why This Playbook Exists (Lessons from `v0.2.0–v0.2.11`)

Historical production runs on Shuangjin Proper proved two complementary truths:

1. **Why `v0.2.0–v0.2.2` produced a skeleton:** Running a single classic DAG across an entire 450 × 550 m city with **horizontal layer tickets** (e.g., one ticket owning all 60 building kits + 7 landmarks, another owning all 60 connectives + 6 streets, another owning all 204 stalls + 130 scenes) forced compact `n % k` modulo loops, left cross-layer spatial clashes unresolved (631 floating/buried props, 20/22 overlapping D4 building pairs, blocked stairs, doors hitting stone), and relied on void-only previews and declarative schema checks (`0/8` Look-Lock boards passed).
2. **Why `v0.2.6–v0.2.11` achieved eye-level *Where Winds Meet* craft:** Grounded, lived-in detail emerged from five repeatable disciplines—**physical-truth reloaded-FBX surveying**, **foundation-first ordering (Phases 1–3 before Phase 5)**, **bespoke joinery + 30-seconds-ago interrupted human activity at `2–6 m`**, **multi-cycle full-neighborhood CPU Cycles critique with explicit draft rejection**, and **zero-drift protection of prior verified work**—but doing those one 15–50 m street walk at a time in persistence mode was too slow to finish whole cities and regions.

**The Solution (`DEC-133`):** Bring `v0.2.6–v0.2.11` physical craft directly back into the classic `PROC-001` pipeline, scoped to **one full district/area per release** and structured as a **Two-Wave Vertical `ARCH-NNN` DAG** seeded by an exhaustive pre-spec physical & visual survey.

---

## 2. End-to-End Lifecycle (`Planner / /develop` → `Software Architect` → `Orchestrator`)

| Stage | Owner | Primary Inputs | Concrete Outputs | Hard Gate |
|---|---|---|---|---|
| **Stage 0 · Region Scan** | Planner + `/develop <region>` | `tools/city/survey_region.py --region <region> --scan`, `ArtSource/<Region>/CITY_PROGRESS.md`, `docs/scope.md` | Region Readiness Table (every district/area, asset counts, % crafted/protected, top defects or greenfield status) → **Owner picks target area** | Owner area choice |
| **Stage 1 · Exhaustive Area Survey** | Planner + `/develop` | `tools/city/survey_region.py --region <region> --area <id>` | `Saved/Previews/develop-<region>-<area>/` (`survey.json`, `survey.md`, annotated 2D top-down `map.png`, optional baseline Cycles renders) | Real on-disk geometry & H16 truth |
| **Stage 2 · Creative Fill-Out, Visual Proposal & PR** | Planner + `/develop` (+ `Designer` Look-Lock if new pillar) | Survey outputs, `docs/art-direction.md`, locked `docs/references/` boards, `survey_region.py --next-version` (`vX.Y.(Z+1)` from latest GitHub release) | **`docs/specs/vX.Y.(Z+1).md`** (pure player-facing Product Spec) + **`docs/specs/vX.Y.(Z+1)-<region>-<area>-dossier.md`** + offline Interactive Proposal Viewer & Visual Doc (**`docs/reviews/vX.Y.(Z+1)-<region>-<area>-proposal/{index.html,visual-doc.md,images/*.jpg}`** via `tools/city/build_proposal_viewer.py`) → pushed & opened as `vX.Y.(Z+1)-spec` GitHub PR | `product-spec` + `art-inventory` (`0` findings) + `VIEWER_VERIFY=PASS` + Owner approval & PR created |
| **Stage 3 · Two-Wave Technical Spec** | Autonomous `Software Architect` (`PROC-001(b)`) | `vX.Y.Z.md`, companion Dossier, this Playbook, `DEC-133` | **`docs/specs/vX.Y.Z-technical-spec.md`** with strict Two-Wave Vertical `ARCH-NNN` tickets, zero `Owns` overlaps, reloaded-FBX regression tests & Cycles mandates | `requirements-architecture` + `security-privacy` + cold Architect review |
| **Stage 4 · Parallel Vertical Execution** | `Orchestrator` → `Implementer`, `Technical Artist`, `Designer` | `vX.Y.Z-technical-spec.md` | Wave 1 Foundation → Wave 2 Parallel Sub-Zone Craft (`>= 4` Cycles rejection loops each) → Wave 3 District Integration, Unified Interactive Viewer, UE5 import/assembly, `PT-*`, one district row in `CITY_PROGRESS.md` | `build_layout`, `unittest`, `art-quality`, `lint_art`, `core`, `engine`, `PT-*`, Designer `Mode D`, Cold `Art Reviewer` (`PROC-004`) |

---

## 3. Paired Spec Contract (Zero `product-spec` Gate Leakage)

`quality-gates/gates/product_spec_gate.py` (`PS-5`) strictly forbids engine/C++/schema/FBX identifiers (`Source/`, `.uasset`, `.umap`, `Nanite`, `Lumen`, `Niagara`, `schemaVersion`, etc.) inside `docs/specs/vX.Y.Z.md`. Never bypass or waive `PS-5`. Instead, always split outputs cleanly across two companion files on the `vX.Y.Z-spec` branch:

### 3.1 `docs/specs/vX.Y.Z.md` — Pure Player-Facing Product Spec
Must pass `python quality-gates/run_gates.py product-spec art-inventory --spec docs/specs/vX.Y.Z.md` with **zero findings**:
- Required sections: H1 title, `**Status:** Draft N` / `Approved`, `**Release Tier:** Tier 2: Production`, `**Release goal.**`, `## Intent and feel`, `## Features` (with `F-NN` table), `## District & sub-zone fill-out plan` (player-visible map additions, new streets/alleys/courts/buildings, landmark transformations, and concrete **30-seconds-ago interrupted-activity story beats** for every sub-zone), `## Controls` (if preserved, state exact reference), `## Edge cases` (`EC-NN`), `## Art requirements` (exact numeric `ART-XXX` table with zero vague quantifiers like `several`, `various`, `as needed`, `etc.`), `## Acceptance criteria` (`AC-NN`, measurable player-visible outcomes), `## Out of scope`, `## Open questions`.
- Explicitly links to its companion Dossier in the header authority block.
- Never uses vague filler words (`intuitive`, `feels good`, `appropriate`, `reasonable`, `properly`, `fast`, `quick`, `smoothly`, `various`, `etc.`, `as needed`).

### 3.2 `docs/specs/vX.Y.Z-<region>-<area>-dossier.md` — Technical Survey & Craft Dossier
Non-product-spec engineering & art blueprint consumed directly by `Software Architect` (`PROC-001(b)`):
1. **Baseline Physical Survey Summary:** Exact counts, bounding box, terrain elevation band (`H16` min/max/steep slopes `> 18°`), corridor gap measurements, close building pairs, grounded/floating stock count, room-floor intrusions, and baseline camera coordinates (`XYZ`, `yaw`, `pitch`, `HFOV`).
2. **Zero-Drift Protection Manifest:** Exact list of already-verified routes, FBX stems, placements, and `CITY_PROGRESS.md` entries inside and outside the target district that MUST remain byte-identical (or explicitly declared if a seam connection is authorized).
3. **Full Creative Freedom Change Register:** Explicit table of every **new** building lot, **new** street/alley/stair link, **new** stall/scene/connective, **new** registered mesh/texture (if any), and **localized terrain/`H16`/shelter-mask edit** — plus the exact list of validators/tests (`build_layout.py`, `shuangjin_v3_specs.py`, `shuangjin_v3_validate.py`, `generate_shuangjin_terrain.py`, `MurimCore`/`T-CORE-19`, `T-ENG-23`, `art_quality_gate.py`) that `ARCH-001` must evolve so all gates stay green.
4. **Sub-Zone Partition & Vertical Ownership Map:** Divides the entire district into `2–5` cohesive sub-zones (e.g., `SubZone_A: Pilgrim Stairway & Votive Market`, `SubZone_B: East Ridge Village`, `SubZone_C: West Headland Terrace`), assigning every lot, landmark, connective, hub, stall, scene, and interior space to exactly one sub-zone with **disjoint Wave 2 file ownership**.
5. **Per-Subzone 30-Seconds-Ago Scene Briefs & Look-Lock Anchors:** Exact trade/household/ritual stories legible at `2–6 m` without NPCs, paired with specific locked `docs/references/` board files (or new Designer Look-Lock requests).
6. **Binding Two-Wave Vertical `ARCH-NNN` Mandate:** Exact Wave 1 / Wave 2 / Wave 3 ticket templates, numeric reloaded-FBX probe thresholds, multi-cycle Cycles rejection rules, and Interactive Change Viewer requirements.

---

## 4. Full Creative Freedom & Safe Contract Evolution

Under `DEC-133`, a district expansion is **not** locked to legacy `v0.2.2` counts (`340` buildings, `204` stalls, `130` scenes, `60` connectives) or immutable terrain when genuine urban gaps, barren voids, or steep unclad slopes demand new geometry:

- **Allowed creative additions:**
  - New enterable building lots, infill shophouses, pocket courtyards, shrines, pavilions, or landmarks (`SJ_Lots_*`, `SJ_Spaces_*`, `SJ_Doors_*`, `SJ_Cover_*`).
  - New streets, curving alleys, stepped stair-streets, waterfront landings, or hub polygons (`SJ_Links_*`).
  - New market stalls, dining clusters, outdoor scenes, and named placement clusters (`SJ_Stalls_*`, `SJ_Scenes_*`, `Staging/City/Placement_D*.json`).
  - New registered FBX meshes (`Connectives/`, `Props/`, `Landmarks/`, `Kits/`, `Waterfront/`) and new `ArtSource/Concepts_2D/` texture pairs (logged in `ArtSource/ART_README.md` per `ART-RULE-003`).
  - Localized terrain / `H16` / `Mask_PavingExclude` / `Mask_InteriorDry` / `ContactMap` updates via `tools/terrain/generate_*_terrain.py` (preserving protected outer collars and already-verified districts).
- **Mandatory evolution discipline (owned by Wave 1 `ARCH-001`):**
  1. Never leave hardcoded stale counts broken in validators. Update `shuangjin_v3_specs.py` / `shuangjin_v3_validate.py` (or the target region's layout compiler), `shuangjin_common.py` revision/hash pins, `Source/MurimCore/` (`T-CORE-19`), `T-ENG-23`/`T-ENG-31`, `quality-gates/gates/art_quality_gate.py` closed inventory recipe, and `tools/art/lint_art.py` deterministically in `ARCH-001` (and `ARCH-003` for C++).
  2. Never touch protected neighboring districts or verified routes listed in the Protection Manifest; verify zero unintended diffs outside owned district files.
  3. Always re-bake `Mask_InteriorDry`, `Mask_PavingExclude`, and `FMurimShelterGrid` cover boxes whenever new buildings, covered arcades, or verandas are added so rain/snow dry masking and foliage exclusion stay 100% accurate.

---

## 5. Mandatory Two-Wave Vertical `ARCH-NNN` Architecture (For `Software Architect`)

To guarantee `Orchestrator` parallelism (`zero spec_dag_incomparable_overlaps` in `tools/orchestrator/dispatch.py`) **without** recreating `v0.2.2` horizontal silos, every district Technical Spec MUST use this 3-wave DAG:

### Wave 1 — District Foundation, Layout/Terrain & Shared Architectural Shells (Phases 1–3)
1. **`ARCH-001` (`Implementer`, `HEADLESS_FAST`) — District Layout, Schema & Modular Sub-Zone Scaffolding:**
   - Evolves layout compiler & region data (`Content/Data/`), validators, `VERSION` / `Config/DefaultGame.ini`, closed art-inventory recipe in `art_quality_gate.py`, and **creates empty/wired per-subzone DCC hook modules** (e.g., `tools/dcc/regions/<region>/<district>/subzone_<slug>.py` imported cleanly by the shared scene/interior/connective/placement builders) so Wave 2 worktrees have **100% disjoint Python `Owns` paths**.
2. **`ARCH-002` (`Designer`, parallel with `ARCH-001`, ONLY if Smart Hybrid Look-Lock added new textures/2D art):**
   - Authors new `ArtSource/Concepts_2D/` pairs + `ArtSource/ART_README.md` provenance.
3. **`ARCH-003` (`Implementer`, after `ARCH-001`, `DEFERRED` hardware) — C++ Core/Runtime/Test Contract Sync (ONLY if counts/doors/cover/playtests changed):**
   - Updates `MurimCore` / `T-CORE-19`, `T-ENG-*`, and district `PT-*` route/camera scripts.
4. **`ARCH-004` (`Technical Artist`, after `ARCH-001`) — Terrain/H16, Masks, Shared District Street Mesh & District Building Kits (Phases 1–3):**
   - Re-bakes localized terrain/H16/shelter/paving-exclude masks (if authorized), rebuilds the district's **shared street mesh** (`SM_Street_D{N}_Connections.fbx`) and **district modular building kits** (`SM_Kit_D{N}_*.fbx`), repairing every Phase 1–3 structural defect across the whole district:
     - Party-wall eave & close-pair separation (`0` visual/UBX overlaps),
     - Door-leaf full-arc sweeps (`211` poses, `0` visible/UBX clashes),
     - Room-floor paving cutouts (`0` street/UBX triangles inside ground-floor rooms),
     - Usable interior stair flights (`<= 18 cm` rise, `>= 200 cm` clear width, `>= 320 cm` headroom),
     - Solid `>= 24 cm` baseboard plinths (`0` light-leak gaps),
     - Continuous street/step surfaces (`<= 18 cm` max step rise, `H16` below paving on both quad diagonals).
   - Freezes the physically verified street & kit shells so Wave 2 sub-zone tickets build on rock-solid geometry.

### Wave 2 — Parallel Vertical Sub-Zone Craft Tickets (Phases 2/4/5)
- **`ARCH-005..ARCH-00N` (`Technical Artist`, parallel `<= 3` concurrent Blender Cycles workers with native `-t 2`):**
  - Each ticket owns **ONE vertical sub-zone** with 100% disjoint `Owns`:
    - Its dedicated `tools/dcc/regions/<region>/<district>/subzone_<slug>.py` module,
    - Its disjoint Landmark FBXs (`SM_Landmark_*_{Ext,Int}.fbx`), disjoint Connective FBXs (`SM_Conn_*.fbx`), disjoint Waterfront/Prop FBXs, and disjoint per-subzone unit test file (`tools/art/test_<region>_<district>_<slug>.py`).
  - **Mandatory Craft & Proof Contract on EVERY Wave 2 Ticket (Non-Negotiable):**
    1. **Zero modulo dressing:** Ban `n % k` formulas and `yawDeg=0` straight rows on hero pitches; author explicit `(x, y, z, yaw)` dicts and measured lower-shelf `Z` read from exported FBXs.
    2. **Architectural & joinery honesty at `2–6 m`:** Beveled coursed stone & crosswise sills (`LD1`), chamfered post shoes, housed knee braces with **UV-rotated wood grain** following each member's structural axis, through-tenons/pegs, rope cleats, closed oriented cloth shells (`LD2`, pinned `R=0` wind anchors, `0` rigid wind weights).
    3. **30-seconds-ago interrupted human activity:** Every hub, courtyard, stall, storefront, and interior bay tells an unmistakable craft/trade/daily-life beat legible at `2–6 m` without NPCs, while keeping public lanes (`>= 200 cm` / `>= 400 cm` main avenues), service aisles (`>= 220 cm`), and focal sightlines clear.
    4. **Reloaded-FBX physical truth probes:** Verify `<= 1.0 cm` support error against actual exported visible triangles, `UBX_` hulls, and both `H16` quad diagonals; lifted-`0.1 mm` BVH zero unintended interpenetrations; `42 × 192 cm` body + `28 cm` camera reachability; byte-identical repeat FBX exports.
    5. **Mandatory `>= 4` Full-Neighborhood CPU Cycles Critique/Rejection Cycles (`Saved/Previews/<ticket>/`):** Render locked approach, reverse, 2–3 m craft detail, ground/threshold, plan, and dusk/night cameras with real D/N/ORM textures (`DirectX -Y`, `AgX`) against locked Look-Lock boards. **Cycle 1 promotion is explicitly forbidden.** Each cycle logs per-camera `PASS / NEEDS WORK / REJECTED` verdicts and fixes `>= 2` concrete defects before advancing.

### Wave 3 — Serialized District Integration, Interactive Viewer, UE5 & Cold Art Review
- **`ARCH-0(N+1)` (`Technical Artist`, serialized):** Merges all Wave 2 sub-zone modules into `Staging/City/` (`Placement_D*`, `Rooms/`, `Scenes/`), runs unified district-wide BVH + `test_shuangjin_floors.py` + `test_shuangjin_sites.py` + `art-quality` + `lint_art.py`, generates one unified **zero-CDN offline Interactive Change Viewer** (`docs/reviews/vX.Y.Z-<region>-<area>/index.html` or `Saved/Previews/` with before/after curtain slider, cycle scrubber, hero 360° turntable, interactive 2D spatial map, and audit dashboard), and runs serialized UE5 import + material/VFX rebind + WorldPartition level assembly (`L_Shuangjin` or target region `.umap`).
- **`ARCH-0(N+2)` (`Implementer`, serialized):** Post-level framing audit (`--framing-audit`), `T-ENG-*` integration tests, packaged dual-tier `PT-*` verification (`Epic` 1440p60 + `Low` 1080p60), and **one concise district-level completion update** in `ArtSource/<Region>/CITY_PROGRESS.md` + `ArtSource/ART_README.md`, handing off to parallel `Designer Mode D` + cold `Art Reviewer` (`PROC-004`).

---

## 6. Scaling Beyond Shuangjin (Future Yunchuan Regions)

When `/develop <region>` targets a future Yunchuan location (`Lantern Ward`, `Goldrice`, `Reedmere`, `Danyang`, `Snowmelt Abbey`, `Redleaf Hall`, `Cloudstep Hall`, `Sunken Court`, `Radiant Celestial Courts`, etc.):

1. **Greenfield Mode vs. Existing-City Mode:**
   - If the region already has compiled `Content/Data/` and staged FBXs (like Shuangjin), `tools/city/survey_region.py` runs its **Existing-City Adapter** (reading layout pages, FBXs, H16 heightmap, and `CITY_PROGRESS.md`).
   - If the region does not yet exist on disk, `survey_region.py` automatically runs **Greenfield Mode**, extracting its roadmap scope, biome/climate bias, landmark hooks, and Look-Lock gaps from `docs/scope.md`, `docs/vision.md`, `docs/art-direction.md`, and `docs/references/` so `/develop` can propose districts/areas, trigger Smart Hybrid Designer Look-Lock (`PROC-001(a)`), and bootstrap the region's first district adapter!
2. **Adapter Contract (`tools/city/survey_region.py`):** Adding a new built region requires registering one lightweight `RegionAdapter` subclass (declaring its data pages, terrain heightmap, staged mesh root, and optional `CITY_PROGRESS.md` path)—the survey engine, void/overlap/H16 analyzer, 2D top-down map renderer, and Cycles camera generator work identically across every region.
3. **Art Direction Adaptation (`DEC-115`):** Carry over the **craftsmanship floor** (reloaded-FBX grounding, joinery honesty, interrupted daily life, multi-cycle visual rejection, clean traversal clearances), never blindly copy Shuangjin's urban density into quiet rural towns, alpine sect seats, or suspended *Radiant Celestial Courts* (`ART-RULE-004`).

---

## 7. Pre-Handoff Audit Checklist (For `vX.Y.Z-spec` & `vX.Y.Z-technical-spec.md`)

Before merging a district spec or signing off a Technical Spec, verify all 8 checks:
1. **`product-spec` + `art-inventory` green (`0` findings):** Zero implementation leakage in `docs/specs/vX.Y.Z.md`, exact numeric `ART-XXX` counts, measurable player-visible ACs.
2. **Real survey backing:** Companion Dossier cites actual `survey_region.py` measurements, coordinates, H16 ranges, and baseline imagery—never invented assumptions.
3. **Zero-drift protection explicit:** Every previously verified route/asset from `CITY_PROGRESS.md` is explicitly listed as protected.
4. **Two-wave vertical split:** Wave 1 proves shared streets/kits/terrain/layout first; Wave 2 fans out parallel sub-zones with 100% disjoint `Owns` (modular per-subzone Python hooks + disjoint FBXs).
5. **No modulo / skeleton escapes:** Every sub-zone has explicit 30-seconds-ago interrupted-activity story briefs and bans `n % k` dressing on hero pitches.
6. **Reloaded-FBX proof locked in:** Every Wave 1/2 ticket adds deterministic `unittest` invariants verifying exported FBX triangles, `UBX_`, and dual-diagonal `H16`.
7. **Multi-cycle visual rejection mandated:** Every Wave 2 ticket enforces `>= 4` full-neighborhood Cycles cycles with Cycle 1 promotion forbidden, converging into a single District Interactive Viewer.
8. **Honest status & district-level ledger:** Offline Cycles checks stay distinct from UE5 `PT-*` / `PROC-004` acceptance; `CITY_PROGRESS.md` receives one clean district-level summary per release.
