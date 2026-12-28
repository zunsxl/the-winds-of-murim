# Coarse geometry and grey hall floor · diagnosis for the debt record

28 December 2026, DESKTOP-17M6601, RTX 3080 10 GB, driver 617.14. Nothing here was fixed. Builds: control `ad3ab72d2`, main without the art `7e725363b`, revised art `5eb1a654f`. Test switches lived in throwaway worktrees, now removed.

## 1. Coarse geometry · cause proven

**Cause.** Commit `6dea0b557` cut the Nanite streaming pool in `Source/MurimGame/Private/Settings/MurimUserSettings.cpp:108`. Low, Medium, High, Epic, Cine went from {240, 384, 480, 512, 768} to {192, 224, 256, 256, 384} MiB. The pool is too small for the city, so detailed pages are dropped and simplified ones are drawn.

**Not the cause.**
- Our art: main alone shows the same frames, and `SM_House_D4_08`, `SM_WestWalkGallery`, `SM_SlipScreen` and `SM_GrandTeahouse_Roof` are byte-identical on main and in `5eb1a654f`.
- Config: the art with the Config of `ad3ab72d2` still shows it.
- Main's mesh re-import: putting the original packages of five of the affected meshes back changed nothing.

| Build | Pool MiB | Preset | Clean runs | 842-843 gallery eave | 917-919 kiosk eave | SJ-03-centre roof (SM_House_D4_10) |
|---|---|---|---|---|---|---|
| main, no art | 192 | Low | 1 | coarse | coarse | smooth |
| main, no art | 240 | Low | 1 | as original | as original | tiled |
| main, no art | 256 | Epic | 1 | coarse | fine | not tested |
| main, no art | 512 | Epic | 1 | fine | fine | not tested |
| art | 192 | Low | 5 | coarse | coarse | smooth |
| art, old Config | 192 | Low | 1 | coarse | coarse | smooth |
| art, old Config | 256 | Epic | 1 | coarse | fine | not tested |
| art | 208 | Low | 1 | coarse | coarse | partly smooth |
| art | 224 | Low | 1 | coarse | coarse | tiled |
| art | 240 | Low | 3 | as original | as original | tiled |
| art | 320, 512 | Low | 1 each | fine | fine | tiled |
| art | 256 | Epic | 4 | coarse | fine | not tested |
| art | 320, 384 | Epic | 1 each | partly coarse | fine | not tested |
| art | 448 | Epic | 2 | fine | fine | not tested |
| art | 512 | Epic | 2 | fine | fine | not tested |

- Smallest values that worked: Low 240 (+48 MiB), Epic 448 (+192 MiB). Medium, High and Cine were not tested.
- The tiled rear roof at 774-777 on Low also came back at 208 and above.
- The near eave at 775-776 stays coarse in rain at Low 240 and Epic 448 and 512, as in the original. Low 320 cured 776.
- The hall front was present at every frame 570-620 in the 3 runs at Low 240 and 2 at Epic 448.
- The original missing hall front at 575-590 occurred at 240 MiB in one archived run. It was not reproduced, and its cause is unproven.
- Far mountain at 865-867 (`SM_Vista_Ridge3_01` and `_08`): coarse at every pool size on both builds. The pool is not the cause. A larger minimum residency for those meshes is untested.
- Correction: the white panel at 894-896 is real geometry on house D4-08 or D4-07. It was dropped in `final` and returns at 208 and above. Phase 2 wrongly listed it as a fault of the original.

## 2. Grey Martial Hall floor, Epic, by day · cause proven

**Cause.** The same commit set `r.DistanceFields.BrickAtlasMaxSizeZ=16` (default 32) in `Config/DefaultEngine.ini`. Reading the engine source, a full atlas drops distance-field detail, which would let sky light into the hall. That mechanism was not measured.

Median floor RGB, `SJ-04-south__noon`:

| Atlas depth | main, no art | art |
|---|---|---|
| original build (32) | 66 59 49 | |
| 16 | 75 71 62 (3 runs) | 82 78 70 (3 runs) |
| 20 | 75 71 62 | 81 77 70 |
| 24 | 65 59 49 | 68 61 51 |
| 28 | 65 58 48 | 69 61 51 |
| 32 | 65 58 48 | 69 61 51 |

- Smallest value that worked: 24, a target of 192 MB against 128 MB (+64 MB). 20 failed.
- Our art adds a further shift at 16, and about 3 levels remain once the cap is lifted.
- No effect: Lumen atlas 4096, Lumen compression off, shadow pages 12288, texture pool 2400, Nanite pool 512.

## 3. Grey hall floor at night · not proven

`final` was grey in hall, exit and open-exit. It did not repeat reliably on the same build: amber in 1 short session, in 5 short sessions with single settings changed, in one 26-view session and in the full light session. It was grey once more, in the hall view only, in a 26-view session with the original Lumen atlas size. So that setting is not the cure. The distance-field cap is a plausible cause, untested: the light session at depth 32 was stopped before it finished.

## 4. Low `lane-D4-back` between launches · observed only

The bushes are lighter in the first session of a fresh checkout and match afterwards (seen in two checkouts). This looks like ambient shadow data still being built. Not tested.
