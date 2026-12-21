# Shuangjin Hillside Markets & Sea-Cliff Walks (`v0.2.15`) · UE5 Integrated & Captured · Ready for Cold Art Reviewer Sign-Off

- **PR:** `#41` (`persistence/20261220T210849Z-977f61e40 -> main`) — D2 hillside markets (`P01`, `P04`–`P08`) & D6 sea-cliff walks (`P02`, `P03`) (`ART-020`, `ART-033`, `DEC-125`, `PROC-004`, `AC-026`)
- **Captured `HEAD` SHA:** `ac23c002fbc392b04a3b66c81e78c6a54181b39b` (UE 5.8.4 Win64 `Development` packaged build)
- **Staged Street FBXs (byte-identical Blender 5.2.5 LTS repeat exports):**
  - `Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx` — `253,210` tris, `3,724` UBX, `13,581,964` bytes, SHA-256 `e3e9f97dbe424d3be5c58b6f953d6252977a8ff1b7530cf2afbd7a495ef38357`
  - `Staging/Meshes/Shuangjin/Streets/SM_Street_D6_Connections.fbx` — `95,986` tris, `1,582` UBX, `5,760,700` bytes, SHA-256 `344b08d351be705b5ef2b52fc51a956745f834ac6c1455f66105ae45419982a7`
- **UE5 Assembly Readback:** `16,263` placements (`15,575` saved HISM instances across NE/NW/SE/SW), `5,527` PCG planting/rock points (`0.000000 cm` max displacement), `140` point lights (`12/28` conservative peak), `419` doors, `84` berths, `44` local Niagara batches / `865` saved source pairs, semantic SHA-256 `20a1f87bafe9461227fce5616a6e8a85523a1a8090bb4cfca285046659bc8384`.
- **Evidence Corpus (non-LFS native `Epic 2560×1440` JPEG plates readable directly in read-only clones without Git LFS hydration):**
  - [SHA-256 Capture Manifest & Camera Metadata](capture-manifest.json) (`65` native `2560×1440` plates + `10` telemetry JSONs)
  - [All 8 `PT-30` Look-Lock Parity Plates (`1B`, `2A`, `3A`, `4B`, `5B`, `6A`, `7A`, `8A`)](look-lock/)
  - [All 8 Repaired D2/D6 Routes (`P01`–`P08`, Day/Dusk/Night/Rain, `CONN_D2_098` Reframe, Door Swings)](routes/)
  - [Packaged `PT-03`, `PT-08`, `PT-09`, `PT-19` District, Time-of-Day, Weather & Dry-Shelter Plates](playtests/)
  - [Packaged Telemetry JSONs (`PT-23`, `PT-27`, `PT-30`, `PT-19`, `PT-04`, `PT-06`, `PT-29`, `PR41-PERF`, Walk Traces)](telemetry/)
  - [Full UE5 Integration & Playtest Verification Report](monitor.md)

## Remediation Pass #1 Resolution Summary (Cold Art Reviewer Findings)

1. **`[CRITICAL]` `PT-30/PT-19/PT-09/ART-020` (`PROC-004`, `AC-026`) — Resolved:**
   - Executed packaged Win64 `Development` (`Saved/StagedBuilds/Windows/TheWindsOfMurim.exe`) at `HEAD` `ac23c002fbc392b04a3b66c81e78c6a54181b39b` across `PT-03`, `PT-08`, `PT-09`, `PT-19`, `PT-23`, `PT-27`, `PT-30`, plus scoped `PR41-PERF`, 16 bidirectional route walks (`P01`–`P08`), door-swing verification (`BLD_D2_046`, `BLD_D2_101`, `BLD_D6_021`), and micro-detail zone studies.
   - Archived `65` native `Epic 2560×1440` non-LFS `.jpg` plates directly encoded from the packaged PNGs (every raw PNG SHA-256 and archive JPG SHA-256 logged in [`capture-manifest.json`](capture-manifest.json)) so cold independent Art Reviewers can inspect every pixel even in read-only clones without Git LFS hydration:
     - **Look-Lock 8-board parity (`look-lock/`):** `1B`, `2A`, `3A`, `4B`, `5B`, `6A`, `7A`, `8A` (`8/8` unobstructed, `lensBlocked=false`, `2560×1440`, paired in [`telemetry/PT-30-parity-index.json`](telemetry/PT-30-parity-index.json)).
     - **All 8 repaired routes (`routes/`):** Day, Dusk, Night, and Rain coverage for `P01`–`P08`, including:
       - `Workshop099_Lamp` warm dusk & night emissive response on `P06` ([`routes/pr41-dusk-P06_potter_turn_fwd.jpg`](routes/pr41-dusk-P06_potter_turn_fwd.jpg), [`routes/pr41-night-P06_potter_turn_fwd.jpg`](routes/pr41-night-P06_potter_turn_fwd.jpg)).
       - D6 `SCN_D6_16` sandalwood drying station & ritual incense burner seated on `Z=1860` stone bed with Niagara incense source verified at `(-15489.640787, 24164.923987, 2034)` (`1860 + spanZ 126 + 48 = 2034 cm`, [`routes/pr41-clear-P02_sandalwood_fwd.jpg`](routes/pr41-clear-P02_sandalwood_fwd.jpg), [`routes/pr41-dusk-P02_sandalwood_fwd.jpg`](routes/pr41-dusk-P02_sandalwood_fwd.jpg), [`routes/pr41-rain-P02_sandalwood_fwd.jpg`](routes/pr41-rain-P02_sandalwood_fwd.jpg), [`routes/pr41-zone-D6_P02_Sandalwood-day-2m.jpg`](routes/pr41-zone-D6_P02_Sandalwood-day-2m.jpg)).
       - Rain & dry-shelter transitions (`PT-09`, `PT-19`, [`routes/pr41-rain-P01_pavilion_covered_floor.jpg`](routes/pr41-rain-P01_pavilion_covered_floor.jpg), [`playtests/PT-19-d2-pavilion-rain.jpg`](playtests/PT-19-d2-pavilion-rain.jpg), [`playtests/PT-19-rain-threshold-dry.jpg`](playtests/PT-19-rain-threshold-dry.jpg), [`playtests/PT-09-d6-seacliff-rain.jpg`](playtests/PT-09-d6-seacliff-rain.jpg)).
2. **`[HIGH]` `PT-23/PT-27/ART-033` (`CONN_D2_098` Reframe) — Resolved:**
   - Re-ran packaged `PT-23` and `PT-27` against `HEAD` `ac23c002fbc392b04a3b66c81e78c6a54181b39b`: both **PASS** (`43/43` records in [`telemetry/PT-23-object-register.json`](telemetry/PT-23-object-register.json) and `23/23` records in [`telemetry/PT-27-weather-coverage.json`](telemetry/PT-27-weather-coverage.json) with `visibleAnchorFraction >= 0.75` and `obstructed: false`).
   - Specifically, `CONN_D2_098` moved from `0.50` (inside `CONN_D2_069`) to **`visibleAnchorFraction: 0.75`**, `distanceCm: 506.95`, `obstructed: false` in both `PT-23` and `PT-27`, backed by unobstructed `2560×1440` captures from `(2950, 14650, 800)` (`lensBlocked: false`, `nearPlaneHitDistanceCm: 379.84 cm`) in [`routes/pr41-clear-P01_conn098_outside.jpg`](routes/pr41-clear-P01_conn098_outside.jpg) and [`routes/pr41-dusk-P01_conn098_outside.jpg`](routes/pr41-dusk-P01_conn098_outside.jpg).
3. **Hydrated Asset Lint, Art-Quality Gate, Hillside Route Tests & Ledger Update — Resolved:**
   - Executed hydrated `tools/art/lint_art.py --spec docs/specs/v0.2.14-technical-spec.md --require-imported` on both modified street FBXs: **PASS** (`LINT-ART-01, 05, 06, 07, 08, 10, 11, 12` all PASS, `0` errors).
   - Executed full `quality-gates/run_gates.py art-quality --spec docs/specs/v0.2.14-technical-spec.md --require-imported`: **PASS** (`AQ-1..AQ-8` all PASS across `1,048` deliverables, `211` PNGs, `836` FBXs, `1,047` imported `.uasset`s, `0` findings).
   - Executed hydrated `tools/art/test_shuangjin_hillside.py`: **16/16 PASS**.
   - Updated [`ArtSource/Shuangjin/CITY_PROGRESS.md`](../../../ArtSource/Shuangjin/CITY_PROGRESS.md) to reflect `UE5 CAPTURED (COLD REVIEW READY)` for `P01`–`P08`, recording the `ac23c002f` semantic SHA-256, incense emitter `Z=2034`, `PT-23`/`PT-27` reframe verification, and links to this review archive.
