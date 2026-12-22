# Visual Proposal Documentation — v0.2.17 · Shuangjin D6 — Harbor Shrine & Signal Tower Full-District Composition, Strip-Fix & Coastal Overlook Plan

- **Generated UTC:** `2026-12-22T01:27:07Z`
- **Interactive Viewer:** [`index.html`](index.html) *(100% offline, zero-CDN, open directly via `file://`)*
- **Product Spec:** `docs/specs/v0.2.17.md`
- **District Survey & Craft Dossier:** `docs/specs/v0.2.17-shuangjin-d6-dossier.md`

Full-district architectural enclosure, PROBE2-04 wall-striping repair, 26-building interior overhaul, and coastal overlook composition across Shuangjin D6 (4 disjoint zones under named Integration Lead d6-integration-lead, with East Ridge Village + Shrine East Cross as the 4-stage matched-comparison hero street showcase). Resolves 100% of D6 items in EXC-v0.2.14-SHUANGJIN (East Ridge & South Headland bare transitions plus BLD_D6_021 wall striping), expands D6 from 34 to 48 standing buildings (+14 infill lots BLD_D6_034-047; 66 -> 91 rooms; 34 -> 46 doors; 12 -> 22 open storefronts), adds 8 connectives (CONN_D6_128-135), 8 stalls (STL_D6_021-028), and 10 outdoor scenes (SCN_D6_25-34), eliminates all village gaps >= 15 m (East Ridge 16.6 m -> 11.63 m, Shrine East Cross 36.7 m -> 5.65 m, East Headland 22.5 m -> 12.42 m), reshapes the barren 100.7 m South Crest and 41.9 m West Cliff runs into rhythmic waystations alternating with parapet-framed 19-28 m ocean & Signal-Tower scenic overlooks, re-grades 4 steep slope banks, and preserves protected LM_HarborShrine, HUB_D6_01, HUB_D6_02, P02, and P03 with zero byte drift.

## 1. Before vs. Proposed Spatial Comparison

| Metric | Baseline | Proposed | Delta |
|---|---:|---:|---:|
| Standing Building Lots | 34 | 48 | `+14` |
| Ground Street / Alley Links | 10 | 10 | `+0` |
| Connectives | 16 | 24 | `+8` |
| Market Stalls & Dining | 20 | 28 | `+8` |
| Outdoor Scenes | 24 | 34 | `+10` |
| Localized Terrain / H16 Patches | 0 | 4 | `+4` |
| Spatial Relocations / Removals / Terrain Repairs | 0 | 4 | `0 move / 0 remove / 4 terrain` |

### Baseline Survey Map
![Baseline Survey Map](images/baseline-map.jpg)

### Proposed Full-District Fill-Out Map
![Proposed Fill-Out Map](images/proposed-map.jpg)

## 2. Baseline Camera Views

### `C1_OverviewNW`
![C1_OverviewNW](images/baseline/C1_OverviewNW.jpg)
_Elevated NW D6 overview showing East Ridge Village infill (BLD_D6_034-038), Shrine East Cross closure, and protected HUB_D6_01/02_

### `C2_OverviewSE`
![C2_OverviewSE](images/baseline/C2_OverviewSE.jpg)
_Elevated SE D6 overview showing rhythmic South Crest waystations (BLD_D6_044-047), rain arcade CONN_D6_133, and framed ocean overlooks_

### `C3_SubZone_A`
![C3_SubZone_A](images/baseline/C3_SubZone_A.jpg)
_Protected HUB_D6_01 Pilgrim Stairway & northern bluff cheek retaining repair (CONN_D6_130)_

### `C4_SubZone_B`
![C4_SubZone_B](images/baseline/C4_SubZone_B.jpg)
_Protected HUB_D6_02 Shrine Procession (6A) looking east toward new BLD_D6_044 gatehouse closing the barren eastern vista_

### `C5_SubZone_C`
![C5_SubZone_C](images/baseline/C5_SubZone_C.jpg)
_Central East Ridge Village & Shrine East Cross stepped terrace enclosure_

### `C6_LargestVoid`
![C6_LargestVoid](images/baseline/C6_LargestVoid.jpg)
_Preserved coastal bluff margin & northern headland pine framing above the estuary_

## 3. Craft Zones & Building-History Stories

### `Z1_EastRidgeVillage` — East Ridge Village & Shrine East Cross (4-Stage Hero Street)
Closes East Ridge Village (16.6 m -> 11.63 m) and Shrine East Cross (36.7 m -> 5.65 m) with 5 infill buildings (BLD_D6_034-038), adds moon-gate screen CONN_D6_128 and north retaining terrace CONN_D6_129 (curing PT-03/PT-08 bare paving and slope), overhauls audited mundane interior BLD_D6_009 Pilgrim Rest + 5 village ground floors, and differentiates nearbySameKit pair BLD_D6_003/006.
- Enclosed cedar-incense & votive-carving village row (BLD_D6_034, BLD_D6_035, SCN_D6_25) eliminating PT-03 detached-box isolation
- Audited mundane interior BLD_D6_009 Pilgrim Rest converted from Bedroom to warm tea parlor & sandal-mending threshold (SCN_D6_26)
- Dressed north retaining terrace CONN_D6_129 & H16_Repair_D6_EastRidgeNorthBank replacing the bare 37.2 deg PT-08 bank
- Stepped Shrine East Cross ascent (BLD_D6_036 camellia pavilion, BLD_D6_037 hostel, BLD_D6_038 sutra studio) leading up to the sea crest

### `Z2_ShrineCoreAndStair` — Harbor Shrine Core, Pilgrim Stairway & West Headland Terrace
Preserves hard-locked LM_HarborShrine, HUB_D6_02 Shrine Procession, and HUB_D6_01 Pilgrim Stairway stands with zero drift while overhauling 7 mis-assigned ground floors (BLD_D6_012-018), completing the isolated CONN_D6_012 moon-gate court with BLD_D6_039 + SCN_D6_28 (resolving PT-09), and stabilizing the northern Pilgrim bluff (CONN_D6_130).
- Unaltered 6A direct reveal through CONN_D6_006 Paifang to LM_HarborShrine sanctuary & Signal Tower beacon (zero drift)
- Completed 3A circular moon-gate courtyard behind CONN_D6_012 framing stone lantern SCN_D6_28 & sandalwood shop BLD_D6_039
- Four open-front West Headland Terrace pilgrimage shops (BLD_D6_015-018) converted from FamilyLiving to floral, votive & incense counters
- Pilgrim Stairway Bell-Keeper & Flower shops (BLD_D6_012-014) enriched above stabilized northern bluff CONN_D6_130

### `Z3_WestSeaCliffAndLanding` — West Sea-Cliff Lookout & Estuary Pilgrim Landings
Resolves PROBE2-04 coplanar wall striping & blind gables on BLD_D6_021 (SM_Kit_D6_03/04 fix), overhauls audited mundane interior BLD_D6_021 Scripture Room (from 75%-bare Dining to woodblock sutra workshop), preserves P02 (SCN_D6_16 & CONN_D6_123), breaks the 41.9 m cliff ascent with BLD_D6_040/041 + parapet CONN_D6_131, re-grades the 55.8 deg cliff shoulder, and anchors Port Landing 04.
- Cured BLD_D6_021 side wall (zero PROBE2-04 horizontal striping, recessed plaster & articulated relief) framing protected P02 sandalwood bench
- Audited mundane interior BLD_D6_021 Scripture Room transformed into an inhabited woodblock sutra-copying & scroll-mounting studio
- Dry sheltered pavilion CONN_D6_123 (ENV_WestCliff_LookoutPavilion) & parapet-framed coastal ascent (CONN_D6_131, BLD_D6_041)
- Sea-level pilgrim ferry landing cleats, coiled mooring hemp & lantern post on LNK_Port_Landing_04 (SCN_D6_31)

### `Z4_SouthCrestAndEastHeadland` — South Headland Crest Overlooks & East Headland Extension
Transforms the desolate 100.7 m South Crest runway into rhythmic beacon-keeper waystations (BLD_D6_044-047) & dry rain pavilion CONN_D6_133 alternating with 3 parapet-framed ocean & Signal-Tower scenic overlooks, closes East Headland's 22.5 m gap (BLD_D6_042-043) framing protected P03, and overhauls 6 mis-assigned Warehouse/Dining/StorageLoft interiors.
- Shrine East Gatehouse BLD_D6_044 & parapet CONN_D6_134 framing the West Shrine Pine-Meadow Overlook and Signal Tower skyline
- Central Sea-Horizon Overlook bench & sundial (SCN_D6_32) framed by CONN_D6_125 parapet between BLD_D6_031 and BLD_D6_046
- Dry crest rain-shelter arcade CONN_D6_133 (ENV_Crest_RainShelterArcade) & 3-story Signal-Watcher's Relay Pavilion BLD_D6_047
- Enclosed East Headland bend (BLD_D6_042, BLD_D6_043, CONN_D6_135) leading cleanly into protected P03 plum tea & cart (SCN_D6_20, STL_D6_018)

## 4. Spatial & Terrain Repairs

| Action | Target | Sub-Zone | Coordinates / Box (cm) | Rationale |
|---|---|---|---|---|
| Terrain Repair | `H16_Repair_D6_WestCliffAscent` | Z3_WestSeaCliffAndLanding | `[-16200, 23600, -8400, 26400]` | Up to 55.8 deg cliff shoulder along WestSeaCliffLookout and stretched beige slope visible behind P02 SCN_D6_16 risk snow-ramp artifacts.: Localized Stage-3 H16 grading backed by CONN_D6_131 stone parapet + level BLD_D6_041 terrace + dry/shelter mask rebake. |
| Terrain Repair | `H16_Repair_D6_EastRidgeNorthBank` | Z1_EastRidgeVillage | `[600, 17400, 14000, 20400]` | 37.2 deg exposed slope climbing off East Ridge paving in PT-08-d6-night-eastridge.: Localized Stage-3 H16 bank terrace backed by CONN_D6_129 dressed ashlar retaining masonry. |
| Terrain Repair | `H16_Repair_D6_PilgrimApproachBluff` | Z2_ShrineCoreAndStair | `[-5000, 16200, -1800, 17800]` | 58.4 deg steep bluff cheek immediately north of Pilgrim Stairway mouth.: Localized H16 cheek grading behind CONN_D6_130 retaining masonry preserving HUB_D6_01 zero drift. |
| Terrain Repair | `H16_Repair_D6_SouthCrestRim` | Z4_SouthCrestAndEastHeadland | `[-3000, 25000, 19000, 27000]` | 29.2 deg rim drops beside South Headland Crest Walk risking stretched winter snow ramps.: Localized H16 rim grading backed by parapets CONN_D6_125/126/134 + shelter cover box registration for CONN_D6_133. |

## 5. Baseline Defects & Remediations

| Category | Target | Baseline | Planned Fix |
|---|---|---|---|
| Carried-Forward (PROBE2-04) | `BLD_D6_021 & SM_Kit_D6_03/04 Side Walls` | Coplanar y=-depth STONE/WOOD/LIME boxes and floor-0/floor-1 plinth overlap in build_shuangjin_kits.py lines 933-938 cause horizontal wall striping (PROBE2-04) and blind plaster gables. | Recess LIME 2 cm behind STONE/WOOD courses, suppress upper-floor STONE plinth above floor 0, and add articulated timber belt-course/clerestory relief (<= 8 cm on tight close-pair sides like BLD_D6_015). |
| Carried-Forward (EXC-v0.2.14) | `East Ridge Village & Shrine East Cross` | 16.6 m East Ridge gap, 36.7 m Shrine East Cross gap, and detached corner boxes on bare stone (PT-03/PT-08). | 5 infill buildings (BLD_D6_034-038), moon gate CONN_D6_128, and retaining terrace CONN_D6_129 drop max gaps to 11.63 m and 5.65 m. |
| Carried-Forward (EXC-v0.2.14) | `South Headland Crest & East Headland` | Barren 100.7 m & 48.9 m South Crest runway (C4_SubZone_B background) and 22.5 m East Headland gap. | 6 infill buildings (BLD_D6_042-047) + rain arcade CONN_D6_133 + parapets/moon gate (CONN_D6_134/135) close East Headland to 12.42 m and turn South Crest into rhythmic waystations + 20-28 m framed ocean overlooks. |
| Visual Audit (v0.2.14 PT-09) | `CONN_D6_012 Moon Gate (West Headland)` | Isolated circular moon gate opens onto broad empty wet stone (PT-09-d6-seacliff-rain). | BLD_D6_039 courtyard sandalwood shop + SCN_D6_28 stone lantern garden create an authentic 3A framed destination beyond the opening. |
| Interior Content Defect | `22 Mis-Assigned D6 Ground Floors (incl. BLD_D6_021 & BLD_D6_009)` | BLD_D6_021 ScriptureRoom reads ~75% empty floorboards (Dining); 21 other modular shops carry mismatched Bedroom/Kitchen/FamilyLiving/InnGuestroom/Dining/Warehouse/StorageLoft ground floors. | Re-purpose all 22 mismatched ground floors to authentic shrine trades (Scripture, Pilgrim Tea Rest, Votive Carving, Incense, Floral, Bell-Keeper, Shrine Refectory) verified from entrance and inside. |
| Kit Repetition | `nearbySameKit Pair BLD_D6_003 / BLD_D6_006` | Adjacent SM_Kit_D6_10 lots flagged by district_review for near-identical kit silhouette. | Differentiate via DEC-153 treatments (003 Maintained Lime-and-Stone votive carver vs 006 Weathered Timber-Arcade floral basket house). |
| Environmental / Slope | `4 Steep Walk-Adjacent Slopes & Covered Pavilions` | Up to 58.4 deg banks beside Pilgrim Stairway, West Cliff, East Ridge (PT-08), and South Crest risk snow ramps; covered pavilions need dry-floor verification. | 4 localized Stage-3 H16 bank repairs + dressed retaining walls + Mask_InteriorDry/ShelterGrid rebake + 5 matched environmental witnesses. |

## 6. Seven-Wave Vertical `ARCH-NNN` Plan

| Wave | Ticket | Owner | Depends On | Scope |
|---|---|---|---|---|
| Wave 1 | `W1-Foundation` | Implementer + Technical Artist | None | Layout evolution (+14 lots, +8 conns, +8 stalls, +10 scenes, 22 F0 room-purpose fixes), 4 Stage-3 H16 bank repairs, shelter/dry masks, SM_Street_D6_Connections & zero-overlap shells |
| Wave 2 | `W2-Architecture` | Technical Artist | W1-Foundation | SM_Kit_D6_03/04 PROBE2-04 coplanar striping fix & articulated side returns, village enclosure, 3A moon-gate courts, coastal parapets, BLD_D6_003/006 differentiation & transitions |
| Wave 3 | `W3-Craft` | 4 Zone Owners | W2-Architecture | 4 disjoint zone craft passes (Z1 East Ridge, Z2 Shrine Core, Z3 West Sea-Cliff, Z4 South Crest & East Headland; <= 3 concurrent Cycles workers) |
| Wave 4 | `W4-Microdetail` | 4 Zone Owners | W3-Craft | Hand-scale material response, woodblock/incense/floral/oil-cask craft, seams, ties & interrupted work traces at 0.5, 1, 2, and 3 m |
| Wave 5 | `W5-Weathering` | 4 Zone Owners | W4-Microdetail | Building-history coastal salt, hill runoff, tread abrasion, contact polish & matched before/after ageing captures |
| Wave 6 | `W6-Integration` | d6-integration-lead | W5-Weathering | Cross-zone merge, weakest-route audit, UE5 import/rebind/assembly, weather/shelter/night check & funded combined repair pass |
| Wave 7 | `W7-Acceptance` | Playtester + Independent Cold Reviewers | W6-Integration | Build-bound packaged sweep, changed-set & PT-29 5-preset checks, weakest-views-first 4-stage viewer, blind cold review & independent finding verification |

## After-previews (Draft 2)

See the [preview gallery](after.html). The [design file](../../specs/v0.2.17-design.json) replaces older positions and descriptions on this page.
