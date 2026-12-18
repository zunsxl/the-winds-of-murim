# UE5 Integration & Verification Report — `LM_GrandTeahouse` Kitchen & Guestrooms (`v0.2.10`)

> **Status:** `UE5 INTEGRATED & CAPTURED (UE 5.8.4 Win64)` · Serialized `sj-import` → `sj-rebind` → `sj-readback` completed on `Content/Environment/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Int.uasset`, `LINT-ART-08` passed, and fresh packaged Win64 `Development` `Epic 2560×1440` captures (`PT-17`, `PT-19`, `PT-30`) plus dual-tier `PT-15` telemetry are archived under [`ue5-captures/`](ue5-captures/).

## 1. Completed UE5 Integration & Packaged Playtest Results (`2026-12-18`)
- **`sj-import` (`-SJDeltaImport`):** Reimported `SM_Landmark_GrandTeahouse_Int.fbx` (`64,820` tris, `282` UBX, SHA-256 `4a334e0a9330904a…`) into `/Game/Environment/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Int`; `0` changed textures, `64` protected package hashes intact.
- **`sj-rebind` & `sj-readback`:** Verified all 5 interior material slots (`TimberWrapDry`, `PlasterWrapDry`, `StoneWrapDry`, `HouseholdClampDry`, `JoineryClampDry`), `84` berths, `252` sockets, `5,376` swept corners, `64` protected package hashes, and `[SJ] Serialized readback complete`.
- **Level State:** `Content/Maps/L_Shuangjin.umap` retains the `v0.2.10` assembled `12,087` placements (`D4 = 2,279`), `5,621` PCG points, `140` point lights (`12/28` peak), semantic SHA-256 `d030e6a2a1bf8324…` (zero placement changes in remediation pass #2).
- **Packaged Win64 Development Playtests (`RunUAT BuildCookRun` 1m05s, `1,727` packages):**
  - **`PT-17`:** **PASS** (`10/10` `2560×1440` Epic captures; `ue5-captures/PT-17-lm-teahouse.png`).
  - **`PT-19`:** **PASS** (`ue5-captures/PT-19-rain-threshold-dry.png`, `PT-19-snow-threshold-dry.png`, `PT-19-interior-dry-telemetry.json` `cameraSheltered: true` at `(10800, -2800, 965)`).
  - **`PT-30`:** **PASS** (`8/8` matched `2560×1440` Look-Lock boards `1B`..`8A` archived under `ue5-captures/PT-30-parity-*.png`).
  - **`PT-15`:** Overall `p95FrameMs=16.150 ms` (`<= 16.6`), `meanGpuMs=7.601 ms` (`<= 15.1`), `meanRenderThreadMs=4.132 ms`, `peakDrawCalls=1,315` (`<= 1,400`), `assetVramMiB=3,505.531 MiB` (`<= 3,584`); all `Low 1080p60` windows passed; matching the `v0.2.9` workstation baseline (below RTX 4080/5080 16 GB reference class), 4 Epic windows exceeded render-thread (`5.535–5.967 ms` vs `5.5 ms`) and `epic_moving_harbor_under_bridge_rain` recorded `p95FrameMs=16.697 ms` vs `16.6 ms` (archived in `ue5-captures/PT-15-summary.json` and `PT-15-perf.csv`).

## 2. Offline Post-Remediation Cycles Review Plates (`images/`, `1600×900` OIDN)
- `images/kitchen_veranda_hearth.jpg` — Kitchen 2-post timber veranda, girder-seated frieze, hanging work lantern, wall-seated double-wok hearth, tapered smoke hood, soffit-seated flue, and low 2-tier crockery dresser.
- `images/kitchen_spice_dresser_detail.jpg` — Close-up of floor/wall-anchored crockery dresser (`z = 0..98`) clearing the `z = 99..109` west-court window sill and `z = 116..285` glazed fanlight with zero Z-fighting.
- `images/guestrooms_arrival_canopy.jpg` — Floor 2 Guestrooms four-poster canopy bed (`ART-026` Lock B *Ink & celadon*), rail-seated pleated drapes, seated friezes/finials/dust-cloth, and rafter-seated bedside lantern.
- `images/guestrooms_divider_archway.jpg` — Suite divider archway (`180 cm` clear opening), plaster-seated key-fret strips, solid jamb-mounted paired wall lanterns, and exposed timber ceiling coffers.
- `images/guestrooms_study_alcove.jpg` — Desk-facing study backdrop screen (`sx = 388`, non-coplanar offset rails), hanging landscape scroll with cinnabar rollers, celadon display ledge, and paired sconces.
- `images/guestrooms_canopy_close.jpg` — Tight joinery inspection of canopy top rails, corner finials, key-fret friezes, pleated drape tops, dust-cloth, and rafter-seated bedside lantern rod.
