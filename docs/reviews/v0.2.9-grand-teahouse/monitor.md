# UE5 Integration & Verification Monitor Guide — `LM_GrandTeahouse` (`20261217T181226Z-8124b801`)

> **Status:** `UE5 INTEGRATED & CAPTURED (UE 5.8.4 Win64)` · Serialized `sj-import` → `sj-rebind` → `sj-readback` → `--prepare` → `sj-assemble` → `PCGWorldPartitionBuilder` → `sj-lock` completed on `Content/`, `LINT-ART-08` passed, and fresh packaged Win64 `Development` `Epic 2560×1440` captures (`PT-17`, `PT-19`, `PT-30`) plus `PT-15` telemetry are archived under [`ue5-captures/`](ue5-captures/).

## 0. Completed UE5 Integration & Packaged Playtest Results (`2026-12-18`)
- **`sj-import` (`-SJDeltaImport`):** Reimported `SM_Landmark_GrandTeahouse_Ext` (`hulls=957`, `sockets=6`, `Nanite=True`) and `SM_Landmark_GrandTeahouse_Int` (`hulls=259`, `sockets=6`, `Nanite=True`); `2` meshes imported, `797` retained, `64` protected package hashes intact.
- **`sj-rebind` & `sj-readback`:** Verified all 11 material slots, 84 berths, 252 sockets, 5,376 swept corners, and `[SJ] Serialized readback complete`.
- **`--prepare` → `sj-assemble` → `PCGWorldPartitionBuilder` → `sj-lock`:** Reopened `12,083` placements (`11,528` HISM instances across `NE/NW/SE/SW`), `5,621` PCG points (`0.000000 cm` max displacement), `339` doors, `140` point lights (`12/28` peak), `0` unreferenced meshes, `0` redirects, exact semantic SHA-256 `6c6e72e69abc174ac4fc15b34ce6b9a9f8dfb64dc3fc696c0419794b075c57cc`.
- **Post-Import Gates:** `lint_art.py --require-imported` **PASS** (`LINT-ART-08` 0 errors on updated `Content/` `.uasset`s); `run_gates.py art-quality --require-imported` **PASS** (`AQ-1..AQ-8`, 0 findings); `unittest` **PASS** (`19/19` OK).
- **Packaged Win64 Development Playtests (`RunUAT BuildCookRun` 1m49s, 1,727 packages; RTX 3080 10 GB workstation):**
  - **`PT-17`:** **PASS** (`10/10` 2560×1440 Epic captures; `ue5-captures/PT-17-lm-teahouse.png` confirms double-height coffered ceiling, 220.5 cm stair, indigo key-fret stage valance, warm amber `MI_SJ_WindowGlow_LatticeClamp` fanlight glow, and zero z-fighting).
  - **`PT-19`:** **PASS** (`ue5-captures/PT-19-rain-threshold-dry.png`, `PT-19-snow-threshold-dry.png`, `PT-19-interior-dry-telemetry.json` `cameraSheltered: true` at `(10800, -2800, 965)`).
  - **`PT-30`:** **PASS** (`8/8` matched 2560×1440 Look-Lock boards `1B`..`8A` archived under `ue5-captures/PT-30-parity-*.png`).
  - **`PT-15`:** Overall `p95FrameMs=16.120 ms` (<= 16.6), `meanGpuMs=7.606 ms` (<= 15.1), `meanRenderThreadMs=4.016 ms`, `peakDrawCalls=1,280` (<= 1,400), `assetVramMiB=3,500.164 MiB` (<= 3,584); all Low 1080p60 windows passed; on this RTX 3080 10 GB workstation (below RTX 4080/5080 16 GB reference class), 4 Epic windows slightly exceeded render-thread (`5.628–6.018 ms` vs `5.5 ms`) and `epic_moving_harbor_under_bridge_rain` recorded `p95FrameMs=16.661 ms` vs `16.6 ms` (archived in `ue5-captures/PT-15-summary.json` and `PT-15-perf.csv`).

## 1. Ordered Single-Pass Serialized UE5 Integration Sequence
Execute on one exclusive GPU/editor worktree (syncing to `TWOM_WIN_MIRROR_DIR` first if running via WSL2):

1. **`sj-import` (Delta or Full Import):** Reimport the 2 rebuilt `ART-025` landmark FBXs:
   - `Staging/Meshes/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Ext.fbx` (`210,440 tris`, `957 UBX`)
   - `Staging/Meshes/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Int.fbx` (`59,476 tris`, `259 UBX`)
2. **`sj-rebind`:** Rebind all 11 preserved material slots (exact catalog order, zero new material instances):
   - **`SM_Landmark_GrandTeahouse_Ext` (6 slots):**
     1. `TimberWrap` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_Architecture_TimberWrap`
     2. `PlasterWrap` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_Architecture_PlasterWrap`
     3. `RoofTileWrap` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_RoofTile_RoofTileWrap_Exposed`
     4. `StoneWrap` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_Architecture_StoneWrap`
     5. `LatticeClamp` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_WindowGlow_LatticeClamp`
     6. `TimberWrapDry` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_InteriorProp_TimberWrap_Dry`
   - **`SM_Landmark_GrandTeahouse_Int` (5 slots):**
     1. `TimberWrapDry` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_InteriorProp_TimberWrap_Dry`
     2. `PlasterWrapDry` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_InteriorProp_PlasterWrap_Dry`
     3. `StoneWrapDry` → `/Game/Environment/Shuangjin/Architecture/MI_SJ_InteriorProp_StoneWrap_Dry`
     4. `HouseholdClampDry` → `/Game/Environment/Shuangjin/Detail/MI_SJ_InteriorProp_HouseholdClamp_Dry`
     5. `JoineryClampDry` → `/Game/Environment/Shuangjin/Detail/MI_SJ_InteriorProp_JoineryClamp_Dry`
3. **`sj-readback` & `sj-swatches`:** Confirm exact slot binding, preserved sockets (`Door_01`, `Door_02`, `LM_Atrium`, `LM_ClothStage`, `LM_DiningGalleries`, `LM_Guestrooms`, `LM_Kitchen`), and Nanite fallback mesh retention on the carved `ClothStage` key-fret valance, geometric waist-railings, and Floor 3 west balcony. Run `lint_art.py --require-imported` to clear `LINT-ART-08`.
4. **`--prepare` + `sj-assemble`:** Reassemble `L_Shuangjin` from updated `Staging/City/Placement_D4{,_007,_008,_009}.json` and `Staging/City/Rooms/Rooms{,_003,_009}.json` (`D4 = 2,275`, city total `12,083` placements; `140` point lights unchanged, conservative peak `12/28`; all `264` garland ties unchanged; `5,621` PCG sites, `375` covers, `339` doors, `84` berths). Verify `assemble_shuangjin.py --plan Saved` produces exact semantic SHA-256 `6c6e72e69abc174ac4fc15b34ce6b9a9f8dfb64dc3fc696c0419794b075c57cc`.
5. **`PCGWorldPartitionBuilder` + `sj-lock`:** Rebuild WorldPartition HLOD/PCG streaming cells for D4 and lock the level state.
6. **`sj-handoff` + `sj-preview` & Playtest Captures:** Capture fresh unobstructed `Epic 2560×1440` plates on the locked UE5 camera table below, run `PT-17`, `PT-19` (rain & winter snow threshold dry check at `LM_GrandTeahouse_Door_01`), `PT-22`/`PT-23` door traversal, and `PT-15` dual-tier (`Epic 1440p60` + `Low 1080p60`) telemetry.

## 2. UE5 Verification Camera Table (`LM_GrandTeahouse`, Roll `0°`)

| Camera / Playtest ID | World XYZ (cm) | Yaw / Pitch / HFOV | Time / Weather | What to Verify in UE5 |
|---|---|---|---|---|
| `ExtWest` (`1B`/`5B`) | `(8920, -2360, 1020)` | `-20.0° / +14.0° / 78°` | Spring Day 11:00 Clear & 23:00 | Floor 3 overhanging balcony, intermediate upturned Song eave canopy, glazed fanlights, `Door_01` plaque & lantern cages |
| `ThresholdOut` (`PT-19`) | `(10070, -2800, 968)` | `180.0° / -8.8164° / 75°` | Spring Rain & Winter Snow (`Door_01` Open) | Dry interior stone flags vs wet/snowy exterior street, flush ashlar baseboard plinths, zero undercut light leaks |
| `AtriumReveal` (`PT-17-lm-teahouse`) | `(10660, -2492, 968)` | `-27.5797° / +8.2325° / 75°` | Spring Day 11:00 Clear | Double-height coffered ceiling, indigo key-fret valance, parted brocade curtains, interrupted stage dressing, `220.5 cm` grand stair |
| `AtriumReverse` | `(11220, -2760, 1005)` | `175.0° / +4.0° / 75°` | Spring Day 11:00 Clear | `Door_02` framed lattice transom, paired wall lanterns, corbelled gallery rim joists, clean sightline to west plaza |
| `UpperGallery` | `(10670, -2450, 1345)` | `-30.0° / -15.0° / 75°` | Spring Day 11:00 Clear | Coffered stage canopy crown (zero z-fighting), glazed east fanlight screens, dark-timber gallery balustrades |
| `CraftDetail` (`4C`) | `(10695, -2420, 940)` | `-46.0° / -16.0° / 62°` | Spring Day 11:00 Clear | Foreground celadon tea service, beveled stage steps, geometric waist-railings, performer stool & lectern |
| `NightAtrium` (`7A`) | `(10660, -2492, 968)` | `-27.5797° / +8.2325° / 75°` | Spring Night 23:00 Clear | Warm lantern amber pools vs cool moonlit indigo contrast under Lumen GI + `DEC-128` night exposure |

## 3. Release Hold Note (`PT-15` & `AC-026`)
- **`PT-15` Hold:** Confirm `Epic 2560×1440` (`p95 <= 16.6 ms`, `meanGpu <= 15.1 ms`, `peakDrawCalls <= 1,400`, `VRAM <= 3,584 MiB`) and `Low 1920×1080` (`p95 <= 16.6 ms`, `peakDrawCalls <= 900`, `VRAM <= 1,536 MiB`) after importing the `+32,020` combined landmark triangles (`+16,752 Ext`, `+15,268 Int`).
- **`AC-026` Hold:** Remains `PENDING` until all eight unobstructed `Epic 2560×1440` `PT-30` Look-Lock captures are reviewed by Designer `Mode D` and independent cold `Art Reviewer` (`PROC-004`).
