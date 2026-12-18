# Shuangjin D3 Customs House & `HUB_D3_01` Weighing Yard (`v0.2.11`) · UE5 Integrated & Captured · Ready for Cold Art Reviewer Sign-Off

- **PR:** `#35` (`v0.2.11 -> main`) — Shuangjin D3 Guild & Maritime Customs Quarter (`LM_CustomsHouse` Exterior + all 4 interior halls, `CONN_D3_003` Customs Paifang, `CONN_D3_041` causeway, `SM_Street_D3_Connections`, `HUB_D3_01` weighing yard choreography; `ART-025` Lock B *Stepped brocade*, `ART-022-024` Lock C *Slender rails*, `DEC-125`).
- **Final FBXs (all verified closed oriented solids, exact catalog bounds & slot order):**
  - `Staging/Meshes/Shuangjin/Landmarks/SM_Landmark_CustomsHouse_Ext.fbx` (`173,656` tris, `680` UBX, SHA-256 `4e99e112a4835fcf4e0a1cb2da8814cbdbcfbe3be6be50af4ce285b03b1a52f8`)
  - `Staging/Meshes/Shuangjin/Landmarks/SM_Landmark_CustomsHouse_Int.fbx` (`35,320` tris, `177` UBX, SHA-256 `0576848959241fea7d4b0459ab400697341d10b9d14057d3536ede0eb139cab2`)
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_Paifang_03.fbx` (`76,008` tris, `60` UBX, SHA-256 `ce5d12e83d4d06fea026d02f78cd5428807f7814086797c4c9d98cb8fc2cd1e4`)
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_MasonryRetain_03.fbx` (`4,096` tris, `26` UBX, SHA-256 `e1c134464d2acdd675654d55940af390b0394c386cd5b273b811cb851752d898`)
  - `Staging/Meshes/Shuangjin/Streets/SM_Street_D3_Connections.fbx` (`38,328` tris, `750` UBX, SHA-256 `54dbb6496e11489623517e4b50cf4edd8be58beb2c32b65dada10da04953d1f3`)
- **Evidence:** [Packaged Win64 `Epic 2560×1440` UE5 captures](ue5-captures/) · [UE5 integration & playtest report](monitor.md)

## Remediation Pass #1 Summary (Art Reviewer Findings)

1. **Zero Floating Components Across All 3 Rebuilt D3 Meshes (`266 -> 0` in `CustomsHouse_Int`, `18 -> 0` in `CustomsHouse_Ext`, `5 -> 0` in `Paifang_03`):**
   - `SM_Landmark_CustomsHouse_Int`: seated all 48 `RecordsArchive` bamboo scroll tubes & end caps inside `y=[507, 539]` on `z=505` with row 1 resting on row 0; added solid pier pilasters at `gx=236, 478` (`z=380..628`) anchoring both gallery sconces; seated all 6 archive drawers flush on `z=401` with embedded brass pulls; seated West Tariff tablet flush into `x=-1086` (`wy=138`) and relocated East Tariff tablet onto the solid east plaster bay (`wy=605`, `x=+1086`, zero window overlap); connected all ground-floor girders/joists and upper-floor tie-beams/purlins into the exterior walls, deck underside, and tie-beams; shifted the upper-floor open-well columns from `ux=-void-19` (inside the open well) to `ux=-void+6` on the `z=380` deck; seated all 12 DeclarationCounter `'key'` frieze strips into the carcass; added vertical frieze muntins anchoring all 34 balustrade diamond medallions.
   - `SM_Landmark_CustomsHouse_Ext`: extended both upper-eave corner lantern hanger rods (`lx=±920, y=-250`) to `z=722..766` seating solidly into the `z=759` roof soffit.
   - `SM_Conn_Paifang_03`: extended the central Customs inscription plaque housing to `z=489..613` seating solidly into both architrave beams, and inset the side-bay `dougong` brackets (`u=±30`) clear of the inner pier faces (`0` mixed-material coplanar overlaps).
2. **Eliminated Crafted Mixed-Material Coplanar Z-Fighting & Solid Interpenetration (`SM_Landmark_CustomsHouse_Int`):**
   - Separated DeclarationCounters open `PAPER` folios (`y=[-77, -47]`) cleanly from the timber lectern riser (`y=[-45, -35]`) and separated the inkwell from the paper stack.
   - Offset `Door_02` transom `PAPER` panels (`y = side * 20.5`, depth `1.6`, `z = 263..343`) strictly between `portal()` timber faces (`±19`) and `lattice()` (`±21.5`).
   - Offset InspectionYard cargo skid straps (`z=15.6..68.5 / 62.5`) and WeighingScales `freight()` straps (`z=0.4..57.6`) cleanly clear of bale top/bottom faces, and enabled `inset_core=True` on all `framed_lantern()` calls.
3. **Eliminated `HUB_D3_01` `CustomsYard_*` Exterior Prop Interpenetration (`3 -> 0` overlaps):**
   - Repositioned `CustomsYard_Hamper` to `(-100, 560, -12.91)` on `Street_D3` (`0.59 cm` contact error, zero overlap with `Chest`), centered `CustomsYard_Canvas` on `CustomsYard_Chest`'s `Top` socket, and placed `CustomsYard_Docket` cleanly on `CustomsYard_Bench` (`(56, -2, 50)`).
4. **Permanent Regression Guards (`tools/art/test_shuangjin_sites.py`):**
   - Added `test_customs_house_remediation_guards` enforcing zero floating components across combined Ext+Int, `CustomsHouse_Ext`, and `Paifang_03`, zero mixed-material coplanar Z-fighting on `Paifang_03` and all crafted `CustomsHouse_Int` zones, and zero `CustomsYard_*` prop-vs-prop AABB interpenetration (`27/27` unittest OK).
5. **Full UE 5.8.4 Integration, World Partition Assembly & Packaged Win64 Captures:**
   - Reimported all 5 D3 FBXs into `Content/` via serialized `sj-import` → `sj-rebind` → `sj-readback` (`LINT-ART-08 --require-imported` PASS, `AQ-1..AQ-8` PASS with `0` findings).
   - Reassembled `Content/Maps/L_Shuangjin.umap` via `--plan` → `--prepare` → `sj-assemble` → `PCGWorldPartitionBuilder` → `sj-lock` (`12,106` placements, `5,621` PCG points, `0.000000 cm` max PCG displacement, semantic SHA-256 `07124c2fd440ba1b…`).
   - Packaged Win64 `Development` and captured fresh `Epic 2560×1440` `PT-03`, `PT-17`, `PT-19`, and `PT-30` (`8/8` matched boards) under [`ue5-captures/`](ue5-captures/).
