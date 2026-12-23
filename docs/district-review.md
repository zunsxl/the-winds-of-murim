# Shuangjin district review

A district—or representative street slice—is complete when a player can read **what was built, what changed over time, and what someone was doing moments ago** along ordinary routes in both directions, including the weakest approaches, transitions, and mundane shop interiors. Layout counts, editor screenshots, and passing collision tests alone cannot establish that. Keep visual acceptance, exception approval, and release authorization strictly separate. Use the [v0.2.14 audit](reviews/v0.2.14-workflow-audit/README.md) and [Shuangjin workflow recommendations](reviews/Shuangjin-workflow-recommendations.md) as standing regression baselines.

## Offline feasibility

Before submitting a settled design, run the plan check. It checks every grounded item against the terrain and upward-facing street triangles using the same one-centimetre tolerance as assembly. Existing models use the render sole and collision feet. New models use declared dimensions provisionally. At integration the real model is mandatory.

For a separate geometry report run `python tools/city/district_feasibility.py <district-plan.json> --out Saved/Feasibility/report.json`. Pass multiple plans to check a city bundle. Add `--staged` after compiling placements to replay the assembled positions, inventory, aisles and shelter mask. Check the exit code. A missing source, unhydrated LFS file or malformed plan blocks handoff.

When regenerating previews after construction, pass `--baseline-root <pre-build-checkout>` to `render_design.py`. Use the released terrain and street meshes from the revision the design was measured against. The renderer measures original cuts and fills there and checks furniture against the staged terrain and streets without grading the terrain twice.

The contact report gives the minimum and maximum signed distances in centimetres. A numeric `shiftCm` is the vertical correction that centres that interval. A null value means a rigid vertical adjustment cannot work. Check support geometry before moving any object. Rebuild the street and recompile placements after changing a support. Bake the shelter texture from the resulting placements and regenerate the assembly plan.

The monitor repeats the check at technical handoff and on wave review. An approval expires if its plan, design, city data, terrain or meshes change. Keep the previous evidence with the reason for reopening. Runtime collision, lighting and the packaged walk still need engine verification.

## Planning one release (`street` vs `district` dual mode)

Keep discovery city-wide if needed, and always inspect carried-forward release exceptions first (`docs/reviews/district-exceptions.json`). Select **exactly one** built district (`D1`–`D6`) for production—never a city-wide `all` spec. The project profile enables the monitor check for a versioned Shuangjin dossier or district JSON. Other Yunchuan regions keep the same composition, brief, and 7-wave principles in Markdown until their survey adapter is registered. Keep experiments and pilots strictly under ignored `Saved/` paths and out of production specs, assets, and evidence directories.

Run from the game root in PowerShell with Python 3.12 and the existing city tool dependencies including Pillow:

```powershell
$v = 'vX.Y.Z'
$plan = "docs/specs/$v-district.json"
$evidence = "$PWD/Saved/Logs/orchestrator/$v/district"
function Invoke-DistrictReview($action) {
    python -B tools/city/district_review.py $action --plan $plan --evidence $evidence @args
    if ($LASTEXITCODE) { throw "District $action blocked" }
}
# 0. Surface open release exceptions & carried-forward CITY_FINDINGs before proposing new work
python -B tools/city/district_review.py exceptions --area D3

# 1. Seed the plan in representative-street mode (recommended first) OR full-district mode
Invoke-DistrictReview template --area D3 --scope street --streets LNK_D3_GuildWestCross
# OR: Invoke-DistrictReview template --area D3 --scope district

# 2. Complete both files, render, inspect the images and check the final plan
python -B tools/city/render_design.py --plan $plan --out docs/reviews/<proposal>/images/after
Invoke-DistrictReview plan

# 3. After the unified Planner assigns the seven-wave technical tickets
Invoke-DistrictReview technical
```

- **Dual `scopeMode`:**
  - `street` (**recommended first** whenever a district has no verified representative-street receipt in `docs/reviews/district-exceptions.json`): scopes briefs, studies, and captures to one complete, walkable street corridor (explicitly including a difficult transition and a mundane interior) under **one named `singleOwner`** (`craft` wave is single-owner/non-parallel). All out-of-slice lots, streets, and cells are frozen as `out_of_scope` with zero-drift hash enforcement.
  - `district`: covers the full district across `2–5` disjoint zones with a **named `integrationLead`** who owns cross-zone seams and weakest views. `district_review.py plan` emits an advisory if no verified representative-street receipt exists yet for that district.
- **Carried-forward exception dispositions:** Every open `released_by_exception` decision or carried-forward `CITY_FINDING` in `docs/reviews/district-exceptions.json` matching the target area MUST have an explicit entry in `exceptionDispositions` (`resolve_in_release`, `defer_with_owner_approval`, or `not_applicable` with `owner` and `rationale`) before `plan` passes.
- **Protection levels & open spaces:** Keep the generated `original` lot hashes. Classify each active building as `hard` (unchanged), `conditional` (approved rationale in `exceptions`), or `open` (and out-of-slice lots as `out_of_scope` in `street` mode). Classify every active dry 12 m cell using `developed`, `underdeveloped`, `empty`, `open`, `transition`, `natural`, `defective`, or `protected`. Preserve deliberate open spaces (plazas, courtyards, working yards, cart lanes, views) with explicit functions and designed boundaries—never enforce a universal floor-coverage quota.
- **Designer brief & negative examples:** Complete all 12 `brief` fields—including `positiveReferences`, `unacceptableExamples`, `cleanAndEmptyRules`, and `visibilityCriteria` (what must read from the street, doorway, and arm's length). Keep blind-test activity answers out of the cold reviewer's `anonymous/` packet.
- **Subject-validated proof cameras & environmental witnesses:** Add repeatable `referenceViews` with `id`, `eyeCm`, `yawDeg`, plus `expectedSubjectId`, `requiredFeatures`, and `maxOcclusion` so a door or wrong angle cannot pass as an exterior proof. Add `environmentalWitnesses` (`conditions` in `clear`/`rain`/`snow`/`night`, plus `sheltered: true|false`) for high-risk slopes, covered arcades/verandas, and lit hero props.

## The settled design

From plan schema 3, every PR carries `vX.Y.Z-design.json`. It records each shop layout, both sides of every street, the fix for every problem cell, the contents of every stall and scene, all new objects, the signs of life in each zone, and an after-preview from every review camera. `plan` fails while any of it is missing or cannot work.

- **Bare floor** for modular ground-floor retail is measured from the doorway at eye height. Half or more bare fails. Evaluate other rooms by their function, furnishings and access. Keep courts, lanes and yards open with a stated purpose and edge.
- **Room rule.** The original builder rule keeps a 200 cm strip empty to the back wall, the front 180 cm of closed shops empty, and the space under stairs empty. That allowed only 28–56% of a D6 shop floor to be furnished. Settled rooms keep the 200 cm walk but stop it 135 cm before the back wall, allow thin floor coverings, and use the space under the stairs where pieces fit.
- **Positions** are checked with eaves and porches, the 200 cm street lane, nearby structures and measured ground height.
- **Builders make no creative choices.** The Planner orders and splits the work. A missing decision or an unbuildable one returns to the spec PR.

Schema 3 is required for production. Preserve older releases as history. Re-survey pending drafts and fill both files using the [living city contract](city-life-contract.md). Changing the version number alone cannot migrate a draft.

## Tiered building briefs, occupation and age

- **Full 14-field building brief** (`age`, `means`, `occupant`, `occupation`, `maintenance`, `repair`, `originalUse`, `interruptedTask`, `materialExposure`, `cleanVsDirt`, `asymmetry`, `recognition`, `constraints`, `rejectionCriteria`) is mandatory for **every active building** in `street` mode and **every `open`, `conditional`, or modified building** in `district` mode.
- **Compact 6-field history** (`age`, `means`, `occupant`, `occupation`, `maintenance`, `repair`) is sufficient for untouched `hard`-protected background lots in `district` mode.
- **One `studies` entry per zone:** Aim at a real contact surface with four clear sightlines at **50, 100, 200, and 300 cm** across day, dusk, and night. Ground wear in physical cause and shared district patterns (salt/tide at wharves, handling/sweeping in markets, freight/ink at customs, household adaptation in lanes, polished upkeep on affluent properties). Reject blanket grime, identical rigid boxes, and copied damage masks.

## Seven waves, render budget and finding lifecycle

Assign every technical ticket to exactly one array in `tickets`. Each wave depends on all earlier waves and requires an independent `<evidence>/<wave>.json` PASS before dispatching the next wave. Use **two offline render rounds total per ticket across retries** (round 1 diagnoses; round 2 demonstrates the consequential edit on matched views). Never resolve a defect merely because the render budget expired—record a `CITY_FINDING` and reopen the responsible wave.

1. **Foundation (`foundation`):** Grade, drainage, terrain/`H16` repairs, shelter/dry masks, routes, setbacks, open-space boundaries, and zero-overlap structural shells.
2. **Architecture (`architecture`):** Street enclosure, silhouettes, rooflines, entrances, side/rear elevations, repeated-kit variation, and transitions. Resolve blank walls architecturally before dressing.
3. **Craft (`craft`):** Complete activities from supply through work, storage, and dispatch; every changed shop readable from both entrance and inside; reloaded-FBX physical probes. *(Single owner / 1 craft ticket in `street` mode; disjoint parallel zones in `district` mode.)*
4. **Micro-detail (`microdetail`):** Cloth/paper/wicker/timber weight and compression, seams, fasteners, tool marks, repairs, and interrupted work traces inspected at **0.5, 1, 2, and 3 m**.
5. **Weathering (`weathering`):** Building-history wear, moisture paths, tread abrasion, contact polish, and repairs captured before and after ageing across day, dusk, and night.
6. **Integration (`integration`):** Named Integration Lead owns the gaps *between* tickets—seams, cross-zone repetition, terrain/weather/shelter/night checks, weakest routes in both directions, UE5 assembly, and a funded combined repair pass. Reopen Foundation or Architecture when props cannot solve a bare edge or blank wall.
7. **Acceptance (`acceptance`):** Build-bound packaged capture sweep, changed-set reconciliation, environmental/PT-29 preset verification, weakest-views-first comparison viewer, blind anonymous cold review, and independent verification of every finding.

Use `Invoke-DistrictReview reopen --wave architecture --reason "Blank approach wall"` to archive that wave and all dependent approvals intact. Report every unresolved concern on its own line before the completion report—prose mentions like "visually sparse" or "pending integration" with an empty blocker list are rejected by the monitor:

```text
CITY_FINDING {"id":"D2-C-001","location":"Zone C market approach, reverse view","severity":"high","owner":"foundation","status":"open","summary":"The stall stands alone against a bare slope. Recheck enclosure and grade after integration."}
```

**Lifecycle:** `open` → `assigned` → `corrected_awaiting_verification` → `independently_verified`. Only an independent reviewer (`verifiedBy != finding.owner`) citing a matching capture may close a finding.

## Packaged evidence, comparison viewer and release decisions

Use a clean Development package bound to the exact candidate commit (`build-manifest.json` verified when present). Any failed or crashed capture attempt is automatically quarantined under `<evidence>/<HEAD>/quarantine/` with its partial captures and crash logs preserved intact—never overwritten.

```powershell
Invoke-DistrictReview prepare
Invoke-DistrictReview run --package "$PWD/Saved/StagedBuilds/Windows"
Invoke-DistrictReview viewer
Invoke-DistrictReview packet
# After independent first reading from anonymous/ only:
Invoke-DistrictReview blind
# Complete review.json, including every pending image observation in observations-template.json.
# Validate independent 5-preset PT-29 evidence:
python -B tools/city/district_review.py pt29 --pt29-file <pt29-results.json>
# Final verification (and local benchmark receipt ONLY for artistically accepted candidates):
Invoke-DistrictReview verify
```

- **Changed-set & subject checks:** Every changed shop must have both entrance (`approach`) and interior (`inside`) views; every active street must have forward and reverse views unless an explicit exclusion records `reason`, `owner`, and `evidence`. Proof cameras with `expectedSubjectId` / `requiredFeatures` / `maxOcclusion` reject wrong subjects, missing features, excessive occlusion, wet covered surfaces, stretched snow slopes, and blown-out highlights, and require semantic confirmation in `review.json` (`cameraConfirmations`).
- **Four-stage comparison viewer (`viewer`):** Generates zero-CDN `<evidence>/<HEAD>/comparison-review.html` landing on **Weakest Views First**, with 4-stage pairs (`released`, `functional_microdetail`, `aged_surfaces`, `final_occupied`), lighting controls, 0.5–3 m close inspection, findings, and links to original captures.
- **Scoring & weakest-location audit:** Score each zone 1–5 (`composition` 15%, `story` 15%, `microdetail` 15%, `weathering` 15%, `density` 10%, `architecture` 10%, `materials` 5%, `light` 5%, `terrain` 5%, `physical` 5%). Require **`>= 4` in every category, `>= 85/100` per zone, and `livedInVerdict: PASS`**. Cite and critique the 5 weakest street views, 5 weakest architectural views, and at least 1 weak interior, repeated pattern, transition, and open space.
- **Three distinct release decisions:**
  - **Visual direction approved:** Owner endorses an example or isolated pilot. No other location inherits a pass.
  - **Artistically accepted:** Every zone passes the rubric, blind review passes, and every finding is independently verified. Eligible for local `benchmark` receipt.
  - **Released by exception:** Owner explicitly authorizes shipping despite recorded failures. Preserves failed verdict, affected locations, owner, reason, and next review milestone in `docs/reviews/district-exceptions.json` with `benchmarkEligible: false`—strictly blocked from automatic benchmark promotion and automatically surfaced in the next `$develop` session.
