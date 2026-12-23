# City & Region Expansion Playbook — Street-First & Seven-Wave Craft (`DEC-133`, `DEC-148`, `DEC-149`, `DEC-150`)

Follow [district review](district-review.md) for scope, exception carry-forward, tiered building briefs, approvals, and evidence. For Shuangjin (`D1`–`D6`), pair every spec with `docs/specs/vX.Y.Z-district.json` (`scopeMode: "street"` or `"district"`). For future Yunchuan regions, apply the same street-composition, building-brief, and 7-wave discipline in Markdown until the region's survey adapter is registered.

**Status:** Standing Governance ([DEC-133](decisions.md), [DEC-148](decisions.md), [DEC-149](decisions.md), [DEC-150](decisions.md))  
**Applies to:** Shuangjin Proper (`D1`–`D6`) and all future Yunchuan cities, towns, sect seats, and celestial regions ([docs/scope.md](scope.md))  
**Pipeline:** Unified `vX.Y.Z-spec` PR (`/develop`) → Autonomous `Planner` (Technical Spec + 7-Wave DAG) → `Orchestrator` Seven-Wave Execution → Packaged Acceptance → Independent Cold Review (`Art Reviewer` + `Code Reviewer`)  
**Workspace Entry Point:** `.agents/skills/develop/SKILL.md` (`/develop <region>`) and `tools/city/survey_region.py` / `tools/city/district_review.py`

---

## 1. Core Principles (Lessons from `v0.2.0–v0.2.14` & the D3 Pilot)

1. **Prove one walkable street before scaling (`scopeMode: "street"` → `"district"`):** Commissioning a city-wide spec or rushing parallel sub-zones left broad paved expanses, bare ground-floor shops, and unowned gaps between tickets (`v0.2.12`, `v0.2.14`). When a district lacks a verified representative-street receipt, commission **one complete walkable street** (including a difficult transition and a mundane interior) under **one accountable owner** first.
2. **Compose streets, never chase void or floor-coverage quotas:** A player should be able to infer **what was built, what changed over time, and what someone was doing moments ago** in both walking directions. Solve blank walls, setbacks, grades, and drainage architecturally in Waves 1–2 before dressing, and preserve intentional open space (plazas, courtyards, working yards, cart lanes) with clear functions and designed boundaries.
3. **Separate visual acceptance, exception approval, and release authorization:** A waived release (`released_by_exception`) preserves its failed verdict, never promotes automatically as a visual baseline, and carries forward automatically via `docs/reviews/district-exceptions.json` into the next `/develop` session.
4. **Never lose unresolved concerns across handoffs:** Every open concern must be emitted as a structured `CITY_FINDING` with lifecycle `open → assigned → corrected_awaiting_verification → independently_verified`. Prose disclaimers ("visually sparse pending integration") with an empty blocker list fail handoff.
5. **Settle the design before the PR opens.** Shops, street edges, objects, positions and cameras are decided in `vX.Y.Z-design.json` and shown in after-previews. The pipeline builds them without designing. See [the settled design](district-review.md#the-settled-design).

---

## 2. End-to-End Lifecycle (`/develop` → Autonomous `Planner` → `Orchestrator`)

| Stage | Owner | Primary Inputs | Concrete Outputs | Hard Gate |
|---|---|---|---|---|
| **Stage 0 · Exceptions & Region Scan** | `/develop <region>` + Owner | `district_review.py exceptions`, `docs/reviews/district-exceptions.json`, `survey_region.py --scan`, `CITY_PROGRESS.md` | Open exception report, representative-street receipt status, Region Readiness Table → **Owner picks 1 area + `scopeMode` (`street` or `district`)** | Owner area & scope choice |
| **Stage 1 · Exhaustive Survey** | `/develop` | `survey_region.py --region <r> --area <a>`, locked Look-Lock boards, `district_review.py template` | `Saved/Previews/develop-<r>-<a>/` (`survey.json`, `survey.md`, `map.png`, `baseline_renders/`) + starter `vX.Y.Z-district.json` | Real on-disk geometry & H16 truth |
| **Stage 2 · Street Plan, Designer Brief & Spec PR** | `/develop` + Owner (Designer planning folded in) | Survey, locked references + unacceptable examples, tiered 14-field building briefs, proof cameras, environmental witnesses | `docs/specs/vX.Y.(Z+1).md` + `docs/specs/vX.Y.(Z+1)-<region>-<area>[-<street>]-dossier.md` + `docs/specs/vX.Y.(Z+1)-district.json` + offline Proposal Viewer (`docs/reviews/...-proposal/`) → `vX.Y.(Z+1)-spec` PR | `product-spec` + `art-inventory` + `district_review.py plan` + `VIEWER_VERIFY=PASS` + Owner approval |
| **Stage 3 · Seven-Wave Technical Spec** | Autonomous `Planner` | `vX.Y.Z.md`, companion Dossier, `vX.Y.Z-district.json`, this Playbook | `docs/specs/vX.Y.Z-technical-spec.md` + populated 7-wave `tickets` map in `vX.Y.Z-district.json` (single craft ticket in `street` mode; disjoint zone tickets in `district` mode) | `requirements-architecture` + `security-privacy` + `planner_dag.py` + `planner_coverage.py` + `district_review.py technical` + cold review |
| **Stage 4 · Seven-Wave Execution & Acceptance** | `Orchestrator`, Zone Owners, Named Integration Lead, Playtester, Cold Reviewers | Approved technical spec, `vX.Y.Z-district.json`, shared evidence dir | Ordered Wave 1–7 approvals, quarantined retries, weakest-views-first comparison viewer, blind anonymous review, verified findings | Independent per-wave PASS + `district_review.py verify` + cold `Art Reviewer` & `Code Reviewer` PASS |

---

## 3. Paired Spec Contract (Zero `product-spec` Gate Leakage)

`quality-gates/gates/product_spec_gate.py` (`PS-5`) forbids engine/C++/FBX/UBX/H16/JSON/ARCH-NNN identifiers inside `docs/specs/vX.Y.Z.md`. Never waive `PS-5`; split cleanly across three synchronized files on `vX.Y.Z-spec`:

1. **`docs/specs/vX.Y.Z.md` (Pure Player-Facing Product Spec):** Player-visible street/district goals, forward & reverse walk intent, Designer positive + unacceptable-work rules, exact numeric `ART-XXX` counts, every-changed-shop interior + weather/lighting ACs, and `0` blocking findings on `product-spec` + `art-inventory`.
2. **`docs/specs/vX.Y.Z-<region>-<area>[-<street-slug>]-dossier.md` (Technical Survey & Craft Dossier):** Carried-forward exception dispositions, real `survey_region.py` numbers, Zero-Drift Protection Manifest, Architectural & Terrain Repair + Contract Evolution Register, tiered 14-field building briefs, subject-validated proof cameras, environmental witnesses, 4-stage matched comparison plan, named single street owner / Integration Lead, and the binding Seven-Wave `ARCH-NNN` Mandate.
3. **`docs/specs/vX.Y.Z-district.json` (Machine-Checked District/Street Contract for Shuangjin / Adapted Regions):** `scopeMode`, `integrationLead` / `streetSlice`, 12-field `brief`, tiered `histories`, per-zone 4-distance `studies`, `routes`, `land`, `protection`, `original` lot hashes, `exceptions`, `exceptionDispositions`, `referenceViews` (`expectedSubjectId`, `requiredFeatures`, `maxOcclusion`), `environmentalWitnesses`, and `tickets`.

---

## 4. Safe Contract Evolution & Zero-Drift Protection

Creative additions, relocations, re-orientations, removals, and localized terrain repairs are authorized when genuine architectural enclosure, grade, drainage, or overlap problems demand them—subject to:
- **Zero drift** on every `hard`-protected or `out_of_scope` lot, verified route in `CITY_PROGRESS.md`, adjacent district, distant vista, and Home Valley.
- **Explicit Wave 1 contract sync (`ARCH-001` / `ARCH-003`):** Update layout compilers, validators, `shuangjin_common.py` hashes, `MurimCore` (`T-CORE-19`), `T-ENG-*`, `art_quality_gate.py`, `lint_art.py`, and re-bake `H16`, `Mask_InteriorDry`, `Mask_PavingExclude`, `ContactMap`, and `FMurimShelterGrid` cover boxes whenever geometry/cover changes.

---

## 5. Binding Seven-Wave Vertical `ARCH-NNN` Architecture (For Autonomous `Planner`)

Each district or representative street groups its `ARCH-NNN` deliverables into seven required waves. In schema 2 the Planner records mandatory dependencies and the Orchestrator assigns work against the current integration commit. Every `WORK-NNN` assignment inherits the linked deliverables’ obligations and remaining budgets.

- **Wave 1 — Foundation (`foundation`):** Layout/schema evolution, modular per-zone hook scaffolding (disjoint `Owns`), localized terrain/`H16`/shelter-mask repairs, street walkways, setbacks, open-space boundaries, and zero-overlap structural shells (`0` room-floor intrusions, `0` door-sweep clashes, `<= 18 cm` step rise).
- **Wave 2 — Architecture (`architecture`):** Street enclosure, facades, entrances, rooflines, side/rear elevations, repeated-kit variation, and difficult transitions. Test both walk directions; solve blank walls architecturally before Wave 3.
- **Wave 3 — Craft (`craft`):**
  - *`street` mode:* **1 single-owner ticket** accountable for how the entire representative street reads.
  - *`district` mode:* `2–5` disjoint zone deliverables. Run independent assignments in parallel within the resource limits in [the project profile](../project-profile.md#resource-limits-for-t3).
  - Furnish complete activities from supply through work, storage, and dispatch; every changed shop readable from street entrance and inside; zero `n % k` modulo dressing; reloaded-FBX physical probes (`<= 1.0 cm` support, BVH clearance, standing/camera reachability).
- **Wave 4 — Micro-detail (`microdetail`):** Material response (cloth, paper, wicker, timber compression/weight/ties), fasteners, seams, tool marks, repairs, and interrupted task traces inspected at **0.5, 1, 2, and 3 m**, then verified back from the street.
- **Wave 5 — Weathering & History (`weathering`):** Exposure, drainage, abrasion, contact polish, sweeping vs accumulation, and repairs traced strictly to building histories and shared district patterns. Capture matched before/after ageing views under day, dusk, and night; reject blanket grime.
- **Wave 6 — Integration (`integration` — Named Integration Lead):** Merge zone modules, verify terrain/weather/shelter/night balance, eliminate cross-zone repetition, walk the weakest routes in both directions, reopen Foundation or Architecture if props cannot resolve a bare approach or blank wall, run serialized UE5 import/rebind/assembly, and execute the funded **combined repair pass**.
- **Wave 7 — Packaged Acceptance (`acceptance`):** Verify build-bound package hashes, run the full packaged route/interior/environmental/PT-29 matrix (quarantining failed attempts intact), generate the weakest-views-first 4-stage comparison viewer (`district_review.py viewer`), run blind anonymous cold review (`packet` → `blind`), verify every changed shop and `CITY_FINDING` independently (`>= 4` every category, `>= 85/100` per zone, `livedInVerdict: PASS`), update `CITY_PROGRESS.md` provisionally until final sign-off, and keep artistic acceptance strictly separate from release authorization.

**Render budget rule:** Retain **two offline render rounds total per ticket across retries**. Round 1 diagnoses; round 2 demonstrates the fix on matched views. If a defect survives round 2, emit a `CITY_FINDING` and reopen the responsible wave—never mark a defect resolved because the render budget expired.

---

For Shuangjin, follow the [living city contract](city-life-contract.md) for cross-district relationships, upper rooms, evidence of maintenance, access and timed effects. Complete both the district plan and its design file before production.

## 6. Scaling Beyond Shuangjin (Future Yunchuan Regions)

- **Existing-City Mode vs. Greenfield Mode:** Regions with compiled `Content/Data/` and a registered `RegionAdapter` in `tools/city/survey_region.py` (currently Shuangjin `D1`–`D6`) run full automated `district_review.py` JSON enforcement. Greenfield Yunchuan regions (`LanternWard`, `Danyang`, `SnowmeltAbbey`, `RadiantCelestialCourts`, etc.) use the exact same `/develop` workflow—dual street-first/district scoping, carried-forward exceptions, Designer positive/unacceptable anchors, tiered 14-field building briefs, and seven-wave vertical DAG—while adapting density and craft to each region's climate and architecture (`DEC-115`, `ART-RULE-004`).

---

## 7. Pre-Handoff Audit Checklist

1. **Carried-forward exceptions disposed:** All open items in `docs/reviews/district-exceptions.json` for the target area have explicit dispositions.
2. **Deterministic gates clean (`0` findings):** `product-spec`, `art-inventory`, `district_review.py plan` (adapted regions), and `VIEWER_VERIFY=PASS`.
3. **Scope & accountability locked:** Explicit `street` (named `singleOwner`, transition + mundane interior, rest frozen `out_of_scope`) or `district` (named `integrationLead`, `2–5` disjoint zones).
4. **Designer brief & tiered building briefs complete:** Positive + unacceptable references, clean/empty-space rules, blind-test keys kept out of `anonymous/`, full 10-field briefs on all active street / changed district buildings.
5. **Evidence & camera contract locked:** Subject-validated proof cameras (`expectedSubjectId`, `requiredFeatures`, `maxOcclusion`), environmental witnesses (`clear`/`rain`/`snow`/`night`, `sheltered`), 4-distance close-up studies, and 4-stage matched comparison states.
6. **Seven-wave DAG & render budget clean:** No `>= 3` cycle contradictions, strict wave ordering, funded repair pass, and independent acceptance kept separate from release waivers.
