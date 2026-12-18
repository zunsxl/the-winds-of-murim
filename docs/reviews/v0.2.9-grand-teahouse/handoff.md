# Grand Teahouse · UE5 integrated & captured · Ready for cold Art Reviewer sign-off

**Proposed PR title:** `[PERSISTENT] Rebuild the Shuangjin Grand Teahouse double-height atrium, stage and entrance`

- **Run ID:** `20261217T181226Z-8124b801` (Base `8124b801`, Project `0.2.8`)
- [Open the interactive viewer offline](index.html) · [Production hashes](hashes.tsv) · [UE5 integration report](monitor.md) · [UE5 2560×1440 captures](ue5-captures/)
- **Clock Summary:** `START_UTC = 2026-12-17T18:12:26Z` · `FREEZE_UTC = 2026-12-17T19:42:26Z` · `HARD_STOP_UTC = 2026-12-17T20:12:26Z` · 4 full visual critique-and-refinement cycles completed prior to Scope Freeze; finalized cleanly inside the 2-hour budget.

## Remediation pass 2 (Art Reviewer findings)

Resolved all four offline mesh/visual defects and the `Door_02` advisory note on `SM_Landmark_GrandTeahouse_Ext.fbx` (`210,440 tris`, `957 UBX`, `3762cfc5…`) and `SM_Landmark_GrandTeahouse_Int.fbx` (`59,476 tris`, `259 UBX`, `d72aaddb…`):
- **Stage canopy coffer beams (`ClothStage`):** Staggered Z between primary longitudinal girders (`z = 465..481`) and segmented transverse joists (`z = 468..482`) plus stepped crown offsets, eliminating all 36 coplanar Z-fighting triangle pairs (`0` overlaps).
- **Floor 3 intermediate Song clay-tile eave:** Mounted a continuous timber eave ledger above the Floor 2 veranda brackets (`z = 728..740`) and projected the upturned barrel-tile eave outward from `y = -336.5` to `-428.0`, eliminating all intersections against the Floor 3 balcony fascia, joists, and Floor 2 veranda brackets (`0` AABB overlaps).
- **North/South walls & West court partition enclosure:** Replaced `air=True` sky-holes on all three floors of the North/South exterior walls and both West court partition wings with framed Song fanlight lattice (`> 60` tris per center bay).
- **Exterior & interior lantern craft:** Replaced solid `TimberWrap` blocks at `Door_01` and Floor 3 eave corners with open timber-framed lantern cages enclosing translucent `LatticeClamp` paper glow panels (`8` `LatticeClamp` tris per lantern), and added slender corner timber stiles to the `Door_02` interior wall lanterns.
- Added permanent regression test `test_grand_teahouse_remediation_geometry` in `tools/art/test_shuangjin_sites.py` (`19/19` OK) and re-rendered all 7 final `1600×900` plates, 12 `960×540` atrium orbit frames, and 7 diff heatmaps. Subsequent UE5 Win64 editor/packaging integration (`LINT-ART-08`, `PT-17`, `PT-19`, `PT-30`, `PT-15`) completed and is archived in [`monitor.md`](monitor.md) and [`ue5-captures/`](ue5-captures/).

## Remediation pass 1

The exported meshes now have 44 outward-facing eave panels, full-height collision on all three stage steps and a flush joint between the top step and the deck. Six lanterns meet the beam trim at 703 cm. Four pairs of gallery knee braces now meet the decks without crossing in the short bays. The final plates and orbit were rendered again from these exports. The baseline and four intermediate cycles retain the original captures. The Cycles rig omits both moving door leaves for sightline checks. UE5 traversal, lighting and performance acceptance remain open.

The pipeline's Art Reviewer and Code Review stages stopped at authentication before issuing verdicts. The checks below were run independently. The camera badges describe the original local art review.

## Discipline Summary

| Discipline | Scope | Outcome |
|---|---|---|
| Phase 2/3 Foundation | Double-height `Atrium` ceiling coffers, `Flight 1`/`Flight 2` grand stairs (`220.5 cm` clear width, `17.27/17.14 cm` max rise, `344.0/326.9 cm` headroom), continuous `>= 24 cm` ashlar baseboard skirts (`0` perimeter gaps), exact catalog bounds fit | **OFFLINE VERIFIED** |
| Phase 2 Architectural Craft | West Floor 3 overhanging carved balcony, intermediate upturned Song barrel-tile eave canopy, glazed fanlights with shutters, `Door_01` signboard plaque & lantern cages, indigo-backed Song key-fret stage valance, coffered stage canopy crown, continuous geometric waist-railings, `Door_02` framed lattice transom & wall lanterns | **OFFLINE VERIFIED** |
| Phase 5 Interrupted Hospitality | Reposed `Atrium` (half-poured celadon tea service, pastries, generous seating, relocated ink screen, stair lamp), `ClothStage` (lectern, lamp, performer stool, hospitality console), and overlooking `DiningGalleries` (3 added, 41 moved, 0 removed; max support error `0.25 cm`) | **OFFLINE VERIFIED** |
| Protection & Determinism | Byte-identical repeat FBX exports (`Ext` `3762cfc5…`, `Int` `d72aaddb…`); 0 byte drift across all Astra `v0.2.8` D4 assets (`SM_Kit_D4_*`, `Street_D4`, `MarketArcade_06/08`, `LanternFork_*`, `STL_D4_002..026`) and all other landmarks/districts | **PASS** |
| Engine / Visual Acceptance | UE5 import, rebind, assembly, Nanite fallback check, `PT-17`, `PT-19` rain/snow dry cut, `PT-15` Epic/Low timing, and `AC-026` Epic 2560×1440 `PT-30` review | **UE5 CAPTURED — READY FOR COLD REVIEW** |

## Offline Verification Summary

- `build_layout.py --check`: **PASS** (`54` files, `340` standing, `114` openStorefronts, `60` connectives, `204` stalls, `130` scenes, `84` berths)
- `build_layout.py --check-sources`: **PASS** (`SOURCES_OK`)
- `build_shuangjin_interiors.py --verify --shells`: **PASS** (`67` shell designs, `15,488` floor corners, `0` hull intersections, `340` buildings, `660` rooms, `8,198` items, `339` sweep envelopes)
- `unittest tools/art/test_shuangjin_floors.py tools/art/test_shuangjin_sites.py`: **PASS** (`19/19` OK, including seven Grand Teahouse tests)
- `quality-gates/run_gates.py art-quality --spec docs/specs/v0.2.2-technical-spec.md`: **PASS** (`AQ-1..AQ-8`, `0` findings across `1,040` deliverables)
- `tools/art/lint_art.py --spec docs/specs/v0.2.2-technical-spec.md`: **PASS** (`11/11` offline checks PASS; `LINT-ART-08` expected SKIP until UE5 import)
- The full art gate and lint runs preceded the last brace adjustment. Both gates passed again on the two final FBXs with zero errors. The focused runs passed five applicable art checks and seven applicable lint checks.
- Reloaded FBXs passed contact checks for 28 floor items, 36 tabletop props and 6 hanging fixtures (maximum error 0.25 cm). Both leaves at `Door_01` cleared 211 angular positions through 105°. The sliding panel at `Door_02` cleared 211 positions over 165 cm. No gaps appeared in the perimeter skirt samples. Eight neighboring kit bounds were clear. The 15 waypoints had floor support and standing headroom.
- Both stair flights passed the rise and headroom checks at the center and both edges of a 204 cm path on visible and collision surfaces. Repeating the new geometry tests against the submitted FBXs reproduced the reversed eave panels, the stage landing and collision failures, and the missing lantern supports. The brace test failed on all four crossed pairs before correction and passed after re-export.
- `assemble_shuangjin.py --plan` produced 12,083 placements with unchanged SJ022 semantic SHA-256 `6c6e72e69abc174ac4fc15b34ce6b9a9f8dfb64dc3fc696c0419794b075c57cc`.
- The security, code quality and correctness gates passed on the changed paths with zero findings. The repository-wide code quality run also passed with 71 medium findings outside the changed files.
- `node --check` passed. A simulated DOM exercised the five viewer tabs, including pan, zoom, baseline peek, all 42 camera and stage combinations, 12 orbit frames, 72 marker handlers and hash filtering. All 61 JPEGs decoded and all 14 production records matched the base and retained hashes and byte counts. Live browser rendering remains unverified.

The heatmaps compare the bundled JPEGs at 1600 × 900 after bicubic resizing of the baseline. The changed-pixel count uses a mean absolute RGB channel difference above 6 on a 0–255 scale. The heatmap amplifies that difference by 4.5×. Resampling, JPEG compression and render noise can contribute to a change.

## Continuation note

**LEDGER UPDATED** · ArtSource/Shuangjin/CITY_PROGRESS.md · 20261217T181226Z-8124b801

UE5 integration (`sj-import` → `sj-rebind` → `sj-readback` → `--prepare` → `sj-assemble` → `PCGWorldPartitionBuilder` → `sj-lock` → `PT-17`/`PT-19`/`PT-30`/`PT-15`) is complete and archived in `monitor.md` and `ue5-captures/`. Remaining open acceptance items are independent cold Art Reviewer sign-off on `AC-026` (`ue5-captures/PT-30-parity-*.png`) and `PT-15` Epic render-thread sign-off per `monitor.md`, followed by the Phase 2 follow-up pass on `LM_GrandTeahouse` `Kitchen` & `Guestrooms`, west forecourt (`CONN_D4_058` / `STL_D4_029..041`), and east ridge connectives (`CONN_D4_016` / `023`).
