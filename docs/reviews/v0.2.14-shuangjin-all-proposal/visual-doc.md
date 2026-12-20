# Visual Proposal Documentation — v0.2.14 · Shuangjin Proper (All Six Districts D1-D6) — Full-City Expansion, Spatial/Terrain Repair & Extensive Micro-Detail Overhaul

- **Generated UTC:** `2026-12-20T03:00:40Z`
- **Interactive Viewer:** [`index.html`](index.html) *(100% offline, zero-CDN, open directly via `file://`)*
- **Product Spec:** `docs/specs/v0.2.14.md`
- **District Survey & Craft Dossier:** `docs/specs/v0.2.14-shuangjin-all-dossier.md`

Complete city-wide expansion, spatial/terrain repair, and extensive 3D micro-detail overhaul across all six Shuangjin districts (D1-D6): 432 standing enterable buildings (+58; 437 total lots incl. 5 bed-anchored boat sheds), 828 furnished rooms (+104), 419 working doors (+50), 167 open storefronts (+34; all upgraded to 5B commercial depth), 80 ground links (+16 cross-alleys & headland loops), 127 urban connectives (+43 incl. 5 new bespoke meshes -> 68 designs / 807 city FBXs), 284 market stalls (+54; 20 robotic hub stalls relocated organically), 242 outdoor scenes (+80; 13 inland dock/customs scenes re-themed), 479 shelter cover boxes (+65), rebuilt LM_BlackMarketDen, LM_PortGuildhall & LM_MartialHall (7/7 landmarks at bespoke joinery parity), 17 rebuilt skeleton connectives (68/68 connectives parity), full remediation of all waived v0.2.12 D2 Cold Art Review findings (5B/8A/plazas/retaining walls/framing), relocation of D5's overhanging scholar well CONN_D5_053, extended D1 boat-shed pilings, and 35+ close-pair kit roof repairs while preserving all protected CITY_PROGRESS routes zero-drift.

## 1. Before vs. Proposed Spatial Comparison

| Metric | Baseline | Proposed | Delta |
|---|---:|---:|---:|
| Standing Building Lots | 379 | 437 | `+58` |
| Ground Street / Alley Links | 64 | 80 | `+16` |
| Connectives | 84 | 127 | `+43` |
| Market Stalls & Dining | 230 | 284 | `+54` |
| Outdoor Scenes | 162 | 242 | `+80` |
| Localized Terrain / H16 Patches | 0 | 0 | `+0` |
| Spatial Relocations / Removals / Terrain Repairs | 0 | 36 | `31 move / 0 remove / 5 terrain` |

### Baseline Survey Map
![Baseline Survey Map](images/baseline-map.jpg)

### Proposed Full-District Fill-Out Map
![Proposed Fill-Out Map](images/proposed-map.jpg)

## 2. Baseline Camera Views

### `D1_C1_OverviewNW`
![D1_C1_OverviewNW](images/baseline/D1_C1_OverviewNW.jpg)

### `D1_C4_SubZone_B`
![D1_C4_SubZone_B](images/baseline/D1_C4_SubZone_B.jpg)

### `D2_C1_OverviewNW`
![D2_C1_OverviewNW](images/baseline/D2_C1_OverviewNW.jpg)

### `D2_C4_SubZone_B`
![D2_C4_SubZone_B](images/baseline/D2_C4_SubZone_B.jpg)

### `D3_C1_OverviewNW`
![D3_C1_OverviewNW](images/baseline/D3_C1_OverviewNW.jpg)

### `D3_C4_SubZone_B`
![D3_C4_SubZone_B](images/baseline/D3_C4_SubZone_B.jpg)

### `D4_C1_OverviewNW`
![D4_C1_OverviewNW](images/baseline/D4_C1_OverviewNW.jpg)

### `D4_C4_SubZone_B`
![D4_C4_SubZone_B](images/baseline/D4_C4_SubZone_B.jpg)

### `D5_C1_OverviewNW`
![D5_C1_OverviewNW](images/baseline/D5_C1_OverviewNW.jpg)

### `D5_C4_SubZone_B`
![D5_C4_SubZone_B](images/baseline/D5_C4_SubZone_B.jpg)

### `D6_C1_OverviewNW`
![D6_C1_OverviewNW](images/baseline/D6_C1_OverviewNW.jpg)

### `D6_C3_SubZone_A`
![D6_C3_SubZone_A](images/baseline/D6_C3_SubZone_A.jpg)

## 3. Wave 2 Vertical Sub-Zones & 30-Seconds-Ago Stories

### `SubZone` — D1 South Shipyard, Net-Drying Quay & Northern Freight Infill
Rebuilds SM_Conn_CivicFocal_01/MasonryRetain_01/OverheadSpan_01; adds 7 shipyard/cooperage lots, 2 cross-alleys, 4 stalls, 5 scenes; breaks HUB_D1_03 robotic stalls.
- Oakum-caulking & curved timber ship-rib workbench in North Shipyard (BLD_D1_054/SCN_D1_25)
- Barrel-stave cooperage & branding brazier with coiled hemp-hawser shop (BLD_D1_055/056)
- Draped seine-net mending frame & salted-fish drying racks across HUB_D1_03 (SCN_D1_27/28)

### `SubZone` — D1 Twin-Ford Arrival Quay Rim & Central Cross-Alley
Preserves protected HUB_D1_01 & SCN_D1_02 zero-drift; builds NEW SM_Conn_MarketArcade_11 wharf cargo canopy; closes central V8 with 2 lots, CentralFreightAlley, 3 stalls, 3 scenes.
- Covered cargo tallying pavilion (CONN_D1_088) sheltering mid-transfer tea chests & bamboo tally slates
- Steaming clam-porridge porter stall beside coiled quay hawsers & oiled-cloak shop (BLD_D1_062)
- Open silk-crate manifest desk with inkstone & brass weights (SCN_D1_31)

### `SubZone` — D1 North Pier Freight Yard & Rebuilt LM_BlackMarketDen
Rebuilds LM_BlackMarketDen Ext/Int (4 bespoke smuggler halls) + SM_Conn_CivicFocal_07/MasonryRetain_07; adds BlackMarketEastLane, 3 lots, 3 stalls, 4 scenes; breaks HUB_D1_02 robotic stalls.
- Rebuilt LM_BlackMarketDen dock unloading veranda, silk-screened contraband hall, vaulted freight alcoves & broker's study
- Curtained lantern-lit jade/curio stalls & unmarked lacquer trunks along BlackMarketEastLane (BLD_D1_064/SCN_D1_33)
- Dressed retaining balustrade (CONN_D1_091) cladding steep 60.8-deg D1->D6 south cliff toe

### `SubZone` — D2 Bazaar Rim, Cross-Canal Plaza & 5B Interior Overhaul
Builds NEW SM_Conn_OverheadSpan_13 4B canvas shade island; fixes waived v0.2.12 5B barren interiors (BLD_D2_065/088/089/091/092) & fills sparse SubZone_A/C plazas (+6 stalls, +5 scenes); preserves HUB_D2_01/SCN_D2_04.
- 5B silk & tea counters fully stocked with 4-tier celadon shelves, steaming copper kettles, rolled bamboo blinds & warm dining booths
- Layered 4B canvas shade islands (CONN_D2_093/094) casting dappled light over steaming wonton carts & silk airing frames
- Porcelain packing crates & carved roadside shrine plinth breaking up bare SubZone_C plaza walls

### `SubZone` — D2 North/South Canal Promenades, 8A Dry Mask & Curb Skirts
Fixes 8A wet-veranda bleed under CONN_D2_022, enriches BLD_D2_094/096 5B interiors, reseats BLD_D2_085/095, adds BLD_D2_098 + 4 stalls + 5 scenes filling sparse SubZone_D avenue & V4/V12.
- Crisp dry timber deck & stocked side counter under CONN_D2_022 contrasting against glossy rain-slick canal flagstones (8A)
- Curb-to-curb radish, lotus-root & sugar-haw carts transforming SubZone_D into a bustling produce strip
- Pickle-crock & vinegar shop (BLD_D2_098) with hanging chili garlands closing V4/V12

### `SubZone` — D2 Shrine-Foot Retaining Masonry & South Terrace Infill
Builds NEW SM_Conn_MasonryRetain_12 cladding the 45-58 deg hillside bank beside CONN_D2_069 & East Terrace slope (v0.2.12 Art Review HIGH fix); closes SouthHillsideTerraceWalk 23.5 m gap & V1/V3/V7 with 3 lots, 2 stalls, 2 scenes.
- Dressed ashlar retaining walls & pierced balustrades (CONN_D2_098/099/100) replacing stretched slanted terrain
- Shrine-foot pilgrim tea-rest plaza north of CONN_D2_069 framed by slipper, incense & tea-packer shops (BLD_D2_099..101)
- Incense-bundle drying trays & straw-sandal booth welcoming climbers up to D6

### `SubZone` — D3 Customs Rim Lanes & West Guild Cross-Avenue
Preserves protected HUB_D3_01 & LM_CustomsHouse zero-drift; rebuilds SM_Conn_CivicFocal_03/OverheadSpan_03; re-themes SCN_D3_08; cuts GuildWestCross with 5 lots closing V2/V4/V9/V12, 3 stalls, 3 scenes.
- Carved Guild-West cross-avenue archway (CONN_D3_101) linking Customs Avenue straight to Guildhall Promenade
- Bonded tea-sample house & shipping brokerage offices (BLD_D3_037..041) with cinnabar-seal desks & courier satchels
- Seamless stone & lantern continuity along protected HUB_D3_01 Weighing Yard rim

### `SubZone` — D3 Silver Exchange, East Guild Quarter & Rebuilt LM_PortGuildhall
Rebuilds LM_PortGuildhall Ext/Int (4 grand merchant-guild halls) + SM_Conn_MasonryRetain_09; builds NEW SM_Conn_Paifang_07; relocates 8 robotic HUB_D3_02 stalls; closes 40.3 m eastern prairie with 3 links, 9 lots, 7 stalls, 11 scenes.
- Rebuilt LM_PortGuildhall ceremonial pillared entrance, ancestral reception hall, Guild Council chamber & archive offices
- Leveled Silver Exchange Forecourt (HUB_D3_02) anchored by covered bullion-contract pavilion (CONN_D3_104) & sycee weighing scales
- Thriving eastern brokerage quarter (BLD_D3_042..050) backed by dressed D3->D5 retaining walls (CONN_D3_107/108)

### `SubZone` — D4 North Lantern Spine & Leveled Teahouse Forecourt (HUB_D4_02)
Preserves protected LM_GrandTeahouse, HUB_D4_01 & CONN_D4_048 zero-drift; rebuilds SM_Conn_MasonryRetain_04/OverheadSpan_04; levels HUB_D4_02 slabs + adds Teahouse pavilion, NorthLanternCross, 4 lots, 3 stalls, 5 scenes.
- Leveled Teahouse Courtyard (HUB_D4_02) with opera-ticket pavilion (CONN_D4_109), celadon tables & pipa cases framing LM_GrandTeahouse
- Northern stepped lantern cross-alley (LNK_D4_NorthLanternCross) with silk-fan studio, osmanthus bakery & aired opera robes
- Warm amber paper lantern garlands & roasted-tea stalls lighting the evening ridge

### `SubZone` — D4 Central Stepped Lantern Alleys & Ridge Lane Micro-Detail
Builds NEW SM_Conn_CivicFocal_13 roadside lantern shrine; rebuilds SM_Conn_CivicFocal_10/MasonryRetain_10; reseats 4 stepped ridge lots; cuts 2 cross-alleys closing V5/V6/V7/V8 with 4 lots, 4 stalls, 6 scenes; re-themes 8 inland scenes.
- Three-story wine & opera salon (BLD_D4_057) and painted-lantern craft studio (BLD_D4_058) bridging the once-empty central spine
- Bamboo lantern-rib bending bench, steaming baozi pushcart & martial bone-setter's herbal mortar alley
- Dressed D4->D5 east retaining balustrade (CONN_D4_114) & stone wayside lantern shrines at alley landings

### `SubZone` — D4 Rebuilt LM_MartialHall, Martial Forecourt & South Lantern Quarter
Rebuilds LM_MartialHall Ext/Int (4 bespoke wuxia martial halls) + SM_Conn_OverheadSpan_10; closes V2/V3/V10 with SouthLanternCross, 4 lots, 3 stalls, 5 scenes; breaks HUB_D4_03 straight stall row.
- Rebuilt LM_MartialHall stone weapon-court with wooden sparring dummy & spear racks, soaring Wude dojo hall, gallery & master's study
- Carved Martial-Quarter archway (CONN_D4_115) opening into disciple benches, whetstone stands & liniment booths
- Jian-forging scabbard shop (BLD_D4_061) & late-night noodle lantern pavilion (CONN_D4_116) closing the southern spine

### `SubZone` — D5 North/Lower/Mid Curb-Skirt Micro-Detail & V1 Corner Infill
Preserves protected HUB_D5_01 odd stalls & frozen SM_Conn_CourtyardWall_05/OverheadSpan_05; closes final V1 northeast corner with BLD_D5_111, 2 stalls, 3 scenes; enriches BLD_D5_001..052 interiors & 3A curb skirts.
- 3A potted bamboo urns, ceramic pickle crocks, wooden stoop benches & leaning blinds hugging hutong walls
- Northeast foothill bamboo-caretaker cottage (BLD_D5_111) & mountain-honey crest stall closing the final D5 void
- Wayside lantern shrine (CONN_D5_117) & basket-weaving stool framing Central Loom Steps

### `SubZone` — D5 Relocated Scholar Well, HUB_D5_02 Micro-Detail & Crest Infill
Relocates overhanging well CONN_D5_053 (+680 cm off stair head onto flat HUB_D5_02 plaza); closes 19.2 m SouthTerraceCrest gap with BLD_D5_112, 2 stalls, 3 scenes; enriches BLD_D5_053..092 interiors & cloister detail.
- Relocated lotus scholar stone well (CONN_D5_053) grounded squarely on HUB_D5_02 flagstones beside ceramic bonsai & brush table
- Loaded weaver, indigo-dyer & persimmon stalls eliminating bare flat tabletops around CONN_D5_079 cloister
- Southern crest tea-leaf shop (BLD_D5_112) & stone wayside shrine welcoming travelers from D6

### `SubZone` — D6 Pilgrim Stairway & Votive Offering Market (HUB_D6_01)
Preserves protected HUB_D6_02, LM_HarborShrine & CONN_D6_044 zero-drift; owner-authorized transformation of HUB_D6_01 odd stands & open-front pilgrim shops; rebuilds SM_Conn_CivicFocal_06 (712 tris!) & OverheadSpan_06.
- Carved Pilgrim Stairway entry archway (CONN_D6_120) framing a clear dusk sightline up to the glowing Signal Tower beacon
- Dense 6A votive market with tiered prayer-plaque racks, red blessing ribbons, calligraphy ink desks & stocked incense shops
- Rebuilt sculpted bronze-tripod incense shrine (SM_Conn_CivicFocal_06) replacing the 712-tri placeholder block

### `SubZone` — D6 West Sea-Cliff Headland Lookout & Incense Kiln Terrace
Opens WestSeaCliffLookout loop closing V6/V8/V10 with 3 hilltop buildings, sea-cliff stone balustrades, wind-shelter tea pavilion, 2 stalls, 3 scenes; re-themes SCN_D6_02/06/07.
- Cliff-edge Pilgrim Incense Kiln (BLD_D6_020) with cedar-powder sieves & sandalwood drying trays
- Sea-Watcher's fog-bell cottage (BLD_D6_021) & signal-oil wick-trimming workbench overlooking Shuangjin harbor
- Wind-sheltered tea pavilion (CONN_D6_123) behind dressed sea-cliff balustrades (CONN_D6_122)

### `SubZone` — D6 East Ridge Village Expansion & D5-Border Headland Plateau
Rebuilds SM_Conn_CivicFocal_12 (924 tris!) & OverheadSpan_12; reseats 4 stepped EastRidgeVillage lots; closes 30.1 m corridor gap + 55-87 m eastern voids (V1..V5/V7/V9/V11/V12) with 3 links, 11 lots, 4 stalls, 7 scenes; re-themes SCN_D6_10.
- East-Ridge votive woodcarving shop (BLD_D6_023) closing the 30.1 m village gap beside a carved stone-rubbing stele bench
- Terraced eastern highland village extending cleanly to D5's southern crest with Abbot's Guest Courtyard & pilgrim cloister (CONN_D6_124)
- Panoramic Southern Headland Cliff Walk framed by pierced stone balustrades (CONN_D6_125/126), noodle carts & glowing watch lanterns

## 4. Spatial & Terrain Repairs

| Action | Target | Sub-Zone | Coordinates / Box (cm) | Rationale |
|---|---|---|---|---|
| Relocate | `CONN_D5_053` | Wave 1 | `[18950, 1200, 1940]` -> `[19620, 1080, 1941]` | Relocate octagonal scholar stone well +680 cm east-northeast off LNK_D5_ScholarCourtClimb stair overhang onto flat HUB_D5_02 stone terrace (caught in D5/C4_SubZone_B.png); shift ScholarWell_* props in sync. |
| Relocate | `BLD_D2_085` | Wave 1 | `[2450, -10050, 407]` -> `[2450, -10050, 350]` | Reseat lot from +69 cm delta flush within <=25 cm of LNK_D2_WarehouseFreightLane grade. |
| Relocate | `BLD_D2_095` | Wave 1 | `[4550, 10300, 381]` -> `[4550, 10300, 438]` | Reseat lot from -62 cm delta flush within <=25 cm of LNK_D2_SouthProduceCrossLane grade. |
| Relocate | `BLD_D4_040` | Wave 1 | `[12655, -10658, 905]` -> `[12655, -10658, 952]` | Reseat west-side TeahouseRidgeLane lot from -56 cm delta flush within <=25 cm of street grade. |
| Relocate | `BLD_D4_046` | Wave 1 | `[12864, 1555, 1007]` -> `[12864, 1555, 1052]` | Reseat TeahouseRidgeLane lot from -53 cm delta flush within <=25 cm of street grade. |
| Relocate | `BLD_D4_048` | Wave 1 | `[12517, 5711, 984]` -> `[12517, 5711, 1054]` | Reseat TeahouseRidgeLane lot from -76 cm delta flush within <=25 cm of street grade. |
| Relocate | `BLD_D4_050` | Wave 1 | `[12753, 9793, 1041]` -> `[12753, 9793, 1114]` | Reseat TeahouseRidgeLane lot from -85 cm delta flush within <=25 cm of street grade. |
| Relocate | `BLD_D6_002` | Wave 1 | `[2178, 18853, 2239]` -> `[2178, 18853, 2300]` | Reseat EastRidgeVillage lot from -70 cm delta flush within <=25 cm of ridge lane. |
| Relocate | `BLD_D6_003` | Wave 1 | `[1828, 20105, 2253]` -> `[1828, 20105, 2300]` | Reseat EastRidgeVillage lot from -56 cm delta flush within <=25 cm of ridge lane. |
| Relocate | `BLD_D6_007` | Wave 1 | `[6803, 20628, 2228]` -> `[6803, 20628, 2358]` | Reseat sunken EastRidgeVillage lot from -136 cm drop flush within <=25 cm of ridge lane. |
| Relocate | `BLD_D6_008` | Wave 1 | `[8839, 19457, 2440]` -> `[8839, 19457, 2380]` | Reseat perched EastRidgeVillage lot from +76 cm delta flush within <=25 cm of ridge lane. |
| Relocate | `STL_D3_002` | Wave 1 | `[1100, -24250, 586]` -> `[1450, -23850, 594]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D3_004` | Wave 1 | `[1440, -23400, 591]` -> `[1850, -23450, 598]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D3_006` | Wave 1 | `[1440, -24250, 591]` -> `[2350, -23350, 606]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D3_008` | Wave 1 | `[1780, -23400, 596]` -> `[2950, -23450, 612]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D3_010` | Wave 1 | `[1780, -24250, 596]` -> `[3550, -23850, 622]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D3_012` | Wave 1 | `[2120, -23400, 602]` -> `[3150, -24450, 616]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D3_014` | Wave 1 | `[2120, -24250, 602]` -> `[2250, -24500, 604]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D3_016` | Wave 1 | `[2460, -23400, 606]` -> `[1550, -24450, 595]` | Break robotic straight-line double row in HUB_D3_02 (D3/C4_SubZone_B.png) into an organic Silver Exchange ring framing new pavilion CONN_D3_104 & rebuilt LM_PortGuildhall. |
| Relocate | `STL_D1_002` | Wave 1 | `[-13064, 9356, 207]` -> `[-12520, 11400, 210]` | Break straight line in HUB_D1_02 North Pier Yard around LM_BlackMarketDen apron |
| Relocate | `STL_D1_005` | Wave 1 | `[-12941, 9651, 208]` -> `[-13150, 12150, 206]` | Stagger HUB_D1_02 freight stall organically around plaza edge |
| Relocate | `STL_D1_008` | Wave 1 | `[-13252, 11167, 206]` -> `[-12600, 12850, 209]` | Cluster HUB_D1_02 spice & fish stall beside quay path |
| Relocate | `STL_D1_003` | Wave 1 | `[-15727, -19792, 191]` -> `[-14850, -17200, 196]` | Break robotic line in HUB_D1_03 South Shipyard into clustered cordage & net stalls |
| Relocate | `STL_D1_006` | Wave 1 | `[-15686, -19475, 191]` -> `[-14450, -18100, 198]` | Angle HUB_D1_03 shipwright stall beside shipyard cross-alley |
| Relocate | `STL_D1_009` | Wave 1 | `[-14742, -19275, 197]` -> `[-15100, -18900, 195]` | Cluster HUB_D1_03 dock-provisions cart near quay landing |
| Relocate | `STL_D4_002` | Wave 1 | `[8787, -6211, 693]` -> `[8950, -3250, 718]` | Seat HUB_D4_02 stall smoothly on leveled Teahouse forecourt |
| Relocate | `STL_D4_005` | Wave 1 | `[9128, -6123, 695]` -> `[9350, -3600, 720]` | Frame new Teahouse Courtyard Pavilion CONN_D4_109 cleanly |
| Relocate | `STL_D4_008` | Wave 1 | `[9577, -6803, 714]` -> `[8900, -2450, 724]` | Stagger HUB_D4_02 sweet-tea cart along west forecourt edge |
| Relocate | `STL_D4_003` | Wave 1 | `[8508, 5703, 764]` -> `[9150, 8650, 796]` | Break robotic straight line into HUB_D4_03 Martial Hall forecourt |
| Relocate | `STL_D4_006` | Wave 1 | `[8478, 6021, 766]` -> `[9350, 9650, 800]` | Cluster HUB_D4_03 weapon-care & liniment stall facing rebuilt LM_MartialHall |
| Relocate | `STL_D4_009` | Wave 1 | `[8449, 6340, 768]` -> `[8850, 10050, 794]` | Stagger HUB_D4_03 lantern & snack stall framing south forecourt |
| Terrain Repair | `H16_Repair_D1_SouthToeAndHarborBeds` | Wave 1 | `[-16000, 13800, -8200, 15800]` | Steep 46-60.8 deg raw D1->D6 south headland toe & floating OA_D1_01 (-243.8 cm) / OA_D1_03 (-134.4 cm) boat-shed pilings.: Bench D1 south toe behind SM_Conn_MasonryRetain_12 (CONN_D1_091), extend SM_Port_BoatShed_01 to local Z=-270 & SM_Port_BoatShed_03 to local Z=-170, and re-bake Mask_InteriorDry/PavingExclude/ContactMap. |
| Terrain Repair | `H16_Repair_D2_SouthSlopeCladAnd8ADryMask` | Wave 1 | `[-7800, 13800, 6400, 15800]` | v0.2.12 Art Review HIGH: unclad 45-58 deg stretched-stone slope beside CONN_D2_069 & East Terrace bank, plus wet specular bleed under CONN_D2_022 veranda (8A).: Bench southern terrace behind SM_Conn_MasonryRetain_12 (CONN_D2_098/099/100), fix T_Shuangjin_Mask_InteriorDry coverage beneath CONN_D2_022 veranda (8A), and smooth BLD_D2_085/095 foundations. |
| Terrain Repair | `H16_Repair_D3_EastRimAndGuildBench` | Wave 1 | `[11000, -27600, 14800, -14800]` | Raw 37-46.5 deg D3->D5 eastern border slope (X=14700..15000) beside new eastern guild quarter.: Bench eastern guild rim cleanly behind SM_Conn_MasonryRetain_12 (CONN_D3_107/108) with zero drift west of D5 X>=15000. |
| Terrain Repair | `H16_Repair_D4_TeahouseCourtAndRidgeBench` | Wave 1 | `[8400, -4800, 14800, 15200]` | Jagged stepped concrete slabs in HUB_D4_02 (D4/C4_SubZone_B.png), 53-85 cm ridge-lot deltas (BLD_D4_040/046/048/050), and steep 47-54.6 deg D4->D5 east border.: Level HUB_D4_02 forecourt terrace smoothly around LM_GrandTeahouse west approach (preserving Door_01 Z=800), bench ridge lots within <=25 cm, and clad east border behind SM_Conn_MasonryRetain_12. |
| Terrain Repair | `H16_Repair_D6_HeadlandBenches` | Wave 1 | `[-16800, 16400, 22800, 27200]` | 56-136 cm lot-to-link deltas on EastRidgeVillage (BLD_D6_002/003/007/008) & unclad terrace lips along new west/south/east headland loops.: Bench EastRidgeVillage lots flush (<=25 cm) and seat new west sea-cliff & south headland walkways cleanly behind SM_Conn_MasonryRetain_12 balustrades (preserving natural outer sea-cliff rock below balustrades). |

## 5. Baseline Defects & Remediations

| Category | Target | Baseline | Planned Fix |
|---|---|---|---|
| Waterfront / Pilings | `D1 OA_D1_01 (-243.8 cm) & OA_D1_03 (-134.4 cm)` | SM_Port_BoatShed_01 pilings end at -225 (28.8 cm gap); SM_Port_BoatShed_03 ends at Z=0 (144.4 cm floating gap) | Extend SM_Port_BoatShed_01 to local Z=-270 & SM_Port_BoatShed_03 to local Z=-170 so all 5 city boat sheds seat >=16 cm into the bed. |
| Overlap / Kits | `D1 (20), D3 (11), D4 (kit 04), D6 (4) close building pairs` | 35+ un-trimmed close pairs across D1/D3/D6 + SM_Kit_D4_04 overlap eaves under default 55 cm side reach | Register WHARF_SIDES, GUILD_CUSTOMS_SIDES, SHRINE_HEADLAND_SIDES & SM_Kit_D4_04 (8 cm side reach, flush trim) -> 0 citywide roof/eave overlaps. |
| Spatial / Well Overhang | `D5 CONN_D5_053 Scholar Well (HUB_D5_02)` | Octagonal stone well base juts out in midair over LNK_D5_ScholarCourtClimb top steps (D5/C4_SubZone_B.png) | Relocate CONN_D5_053 +680 cm east-northeast to [19620, 1080, 1941] cleanly on flat HUB_D5_02 flagstones (shift ScholarWell_* in sync). |
| v0.2.12 Art Review (5B/8A) | `D2 BLD_D2_065/088/089/091/092/094/096 & CONN_D2_022` | 6 new D2 shops + 5B 70-90% empty floorboards; wet reflections bleed under CONN_D2_022 veranda (8A); sparse SubZone_A/C/D/E plazas; unclad 45-58 deg slope by CONN_D2_069; obstructed LM_CanalWarehouse captures | Full 5B commercial interior overhaul citywide, T_Shuangjin_Mask_InteriorDry veranda fix, SM_Conn_MasonryRetain_12 retaining walls, SM_Conn_OverheadSpan_13 4B shade islands, +12 stalls/+12 scenes, and unobstructed PT-17/19/26-30 framing. |
| Landmarks & Skeleton Stubs | `LM_BlackMarketDen, LM_PortGuildhall, LM_MartialHall + 17 low-poly connectives` | 3 untouched landmarks (15.6k-24.6k tri skeleton interiors) and 17 crude connectives (712-6,436 tris) | Bespoke multi-hall Song joinery rebuilds on all 3 landmarks (7/7 landmarks parity) and all 17 connectives (68/68 connectives parity) + 5 brand-new bespoke meshes. |
| Terrain / Stepped Lots | `D4 HUB_D4_02 slabs + 10 stepped lots (D2/D4/D6) + border scarps` | Jagged stepped concrete slabs in HUB_D4_02 (D4/C4_SubZone_B.png); 53-136 cm street deltas on 10 lots; raw 45-61 deg scarps | 5 clamped Stage-3 H16 patches, smooth HUB_D4_02 terrace, reseat all 10 lots within <=25 cm, clad built scarps with SM_Conn_MasonryRetain_12. |
| Voids, Corridors & Daily Life | `61 baseline voids across D1-D6, robotic stall rows & 13 inland dock/customs scenes` | Huge 30-87 m empty prairies in D1/D3/D4/D6, straight-line stalls in 5 hubs, 13 misplaced inland NetRepair/Freight/Customs scenes | +58 enterable lots, +16 cross-links, +43 connectives, +54 stalls, +72 scenes, 20 relocated hub stalls, 13 re-themed scenes, and citywide curb-skirt micro-detail. |

## 6. Two-Wave Vertical `ARCH-NNN` Plan

| Wave | Ticket | Owner | Depends On | Scope |
|---|---|---|---|---|
| Wave Wave 1 | `` | Implementer | None |  |
| Wave Wave 1 | `` | Implementer | ARCH-001 |  |
| Wave Wave 1 | `` | Technical Artist | ARCH-001 |  |
| Wave Wave 1 | `` | Technical Artist | ARCH-003 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 2 | `` | Technical Artist | ARCH-004 |  |
| Wave Wave 3 | `` | Technical Artist | ARCH-005, ARCH-006, ARCH-007, ARCH-008, ARCH-009, ARCH-010, ARCH-011, ARCH-012, ARCH-013, ARCH-014, ARCH-015, ARCH-016, ARCH-017, ARCH-018, ARCH-019, ARCH-020 |  |
| Wave Wave 3 | `` | Implementer | ARCH-002, ARCH-021 |  |

