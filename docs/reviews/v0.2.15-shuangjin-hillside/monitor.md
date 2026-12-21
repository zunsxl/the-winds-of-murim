# UE5 Integration & Packaged Playtest Report — Shuangjin Hillside Markets & Sea-Cliff Walks (`v0.2.15`)

> **Status:** `UE5 INTEGRATED & CAPTURED (UE 5.8.4 Win64 Development)` · Reimport, full `L_Shuangjin` assembly (`ac23c002fbc392b04a3b66c81e78c6a54181b39b`), hydrated `LINT-ART-01..12 --require-imported`, `art-quality --require-imported`, and packaged Win64 `Epic 2560×1440` captures (`PT-03`, `PT-06`, `PT-08`, `PT-09`, `PT-19`, `PT-23`, `PT-27`, `PT-29`, `PT-30`, `PR41-PERF`, and `P01`–`P08` route/door/weather studies) completed.

## 1. UE5 Import, Assembly & Readback Verification (`HEAD` `ac23c002f`)
- **Imported Street Assets:**
  - `/Game/Environment/Shuangjin/Ground/SM_Street_D2_Connections` (`Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx`, `253,210` tris, `3,724` UBX, SHA-256 `e3e9f97dbe424d3be5c58b6f953d6252977a8ff1b7530cf2afbd7a495ef38357`)
  - `/Game/Environment/Shuangjin/Ground/SM_Street_D6_Connections` (`Staging/Meshes/Shuangjin/Streets/SM_Street_D6_Connections.fbx`, `95,986` tris, `1,582` UBX, SHA-256 `344b08d351be705b5ef2b52fc51a956745f834ac6c1455f66105ae45419982a7`)
- **Level Readback (`Saved/Logs/TheWindsOfMurim.log`):**
  - `[SJ10] Reopened 16263 placements; 5527 PCG points; semantic SHA-256: 20a1f87bafe9461227fce5616a6e8a85523a1a8090bb4cfca285046659bc8384`
  - `[SJ10] 15575 saved HISM instances verified: {'NE': 494, 'NW': 814, 'SE': 179, 'SW': 367}`
  - `[SJ10] 425 kits + 16 landmark shells: window CPD[1] and dry CPD[3] verified`
  - `[SJ10] 419 doors, 84 hulls with paired lines and collars, 44 local Niagara batches / 865 saved source pairs`
  - `SJ022: 140 point lights; conservative peak 12/28` (`{'Fire': 5, 'Entry': 58, 'Shop': 24, 'Bounce': 24, 'Room': 29}; 19 Medium+ shadow pools`)
  - `[SJ10] Max PCG displacement 0.000000 cm` · `[SJ10] Retired 0 unreferenced meshes; 0 city redirects`
- **D6 Incense Emitter (`SCN_D6_16_Item_0`):**
  - `SM_Trade_Ritual_01` seated at `(-15489.640787, 24164.923987, 1860)` (`spanZ = 126 cm`); `assemble_shuangjin.py` (`top + 48`) places the local Niagara incense source at **`(-15489.640787, 24164.923987, 2034)`** within the 44 verified local Niagara batches / 865 saved source pairs.

## 2. Hydrated Offline & Imported Quality Gates
- **`tools/art/test_shuangjin_hillside.py`:** **PASS** (`16/16` route tests OK on hydrated FBXs and `Staging/City`).
- **`tools/art/lint_art.py --spec docs/specs/v0.2.14-technical-spec.md --require-imported --paths Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx Staging/Meshes/Shuangjin/Streets/SM_Street_D6_Connections.fbx`:** **PASS** (`LINT-ART-01, 05, 06, 07, 08, 10, 11, 12` PASS; `0` errors).
- **`quality-gates/run_gates.py art-quality --spec docs/specs/v0.2.14-technical-spec.md --require-imported`:** **PASS** (`AQ-1..AQ-8` PASS: `1,048` deliverables, `211` PNGs, `836` FBXs, `2` fonts, `1,047` imported `.uasset`s, `Critical=0, High=0, Medium=0, Low=0`).

## 3. Packaged Win64 Development Playtest Results (`Saved/StagedBuilds/Windows/TheWindsOfMurim.exe`)
- **`PT-03` (Districts & Subzones — Epic `2560×1440` + Low `1920×1080`):** **PASS** (`27/27` valid non-blank captures across D1–D6, D2 subzones A–E, D5 subzones A–D, D6 East Ridge; key frames in `playtests/PT-03-*.jpg`).
- **`PT-08` (Time of Day — Dawn/Day/Dusk/Night):** **PASS** (`20/20` valid `2560×1440` captures including `PT-08-d2-night-pavilion.jpg` and `PT-08-d6-night-eastridge.jpg`).
- **`PT-09` (Weather — Mist/Rain/Snow):** **PASS** (`9/9` valid `2560×1440` captures including `PT-09-d6-seacliff-rain.jpg` and `PT-09-d2-water-stairs-rain.jpg`).
- **`PT-19` (Rain/Snow Shelter & Dry Thresholds):** **PASS** (`14/14` valid `2560×1440` captures including `PT-19-rain-threshold-dry.jpg`, `PT-19-snow-threshold-dry.jpg`, `PT-19-d2-pavilion-rain.jpg`, `PT-19-d2-pavilion-snow.jpg`; telemetry in `telemetry/PT-19-interior-dry-telemetry.json`).
- **`PT-23` (Object Register Coverage):** **PASS** (`43/43` subjects `visibleAnchorFraction >= 0.75`, `obstructed: false`; **`CONN_D2_098 = 0.75`**, `distanceCm = 506.95`, `obstructed = false`; `CONN_D6_123 = 1.0`, `obstructed = false`; full JSON in `telemetry/PT-23-object-register.json`).
- **`PT-27` (Weather & Connective Coverage):** **PASS** (`23/23` subjects `visibleAnchorFraction >= 0.75`, `obstructed: false`; **`CONN_D2_098 = 0.75`**, `distanceCm = 506.95`, `obstructed = false`; full JSON in `telemetry/PT-27-weather-coverage.json`).
- **`PT-30` (Look-Lock 8-Board Parity + District Views):** **PASS** (`8/8` Look-Lock boards `1B, 2A, 3A, 4B, 5B, 6A, 7A, 8A` + `34` extra district/subzone views at `2560×1440`, `lensBlocked: false`; archived in `look-lock/` and `telemetry/PT-30-parity-index.json`).
- **`PR41-PERF` (Scoped Dual-Tier Perf on D2 Subzone E Night & D6 East Ridge Day):** Overall `p95FrameMs = 15.714 ms` (`<= 16.6`), `meanGpuMs = 7.369 ms`, `meanRenderThreadMs = 3.939 ms`, `peakDrawCalls = 1,038` (`<= 1,400`), `assetVramMiB = 3,506.20 MiB` (`<= 3,584`); both `Low 1080p60` windows `p95 = 7.72–7.81 ms` (`assetVramMiB = 1,222–1,256 MiB`); `epic_d6_east_ridge_headland_day` `p95 = 15.40 ms`; `epic_d2_subzone_e_shrine_foot_night` `p95 = 16.87 ms` on local workstation GPU (`telemetry/PR41-PERF-summary.json`).
- **Bidirectional Route Walk Traces (`telemetry/pr41-walk-traces-summary.json`):** `P01`, `P02`, `P03`, `P04`, `P05`, `P07`, `P08` completed forward and reverse (`14/14` `completed: true`); `P06` completed forward (`1531.82 cm`) and reverse via `P06_D2_PotterTurn_Rev_Nav` (`1540.10 cm`, `completed: true`; straight-line reverse script `P06_D2_PotterTurn_Rev` stopped at the stair turn before nav waypoints were added).
- **Door Swings (`routes/pr41-door-unpaused-*.jpg`):** Verified unpaused open/close traversal into furnished interiors at `BLD_D2_046` (Apothecary), `BLD_D2_101` (Tailor), and `BLD_D6_021` (Scripture Room).

## 4. Open Out-of-Scope Follow-Ups (Unchanged)
- `BLD_D2_054` / `BLD_D2_100` protected side entrance (`128–130 cm` vs `160 cm` required; plots remain protected pending owner review).
- `T-ENG-25` (`AuditD5ConnectiveSheltersT25`) legacy D5 well XY `(19620, 1080)` expectation vs released outdoor well `(18525, 1710, 1948)` (separate C++ test update outside TA scope).
