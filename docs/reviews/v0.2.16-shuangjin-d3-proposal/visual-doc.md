# Visual Proposal Documentation — v0.2.16 · Shuangjin D3 — Guild & Maritime Customs Quarter Full-District Composition & Repair

- **Generated UTC:** `2026-12-21T19:07:13Z`
- **Interactive Viewer:** [`index.html`](index.html) *(100% offline, zero-CDN, open directly via `file://`)*
- **Product Spec:** `docs/specs/v0.2.16.md`
- **District Survey & Craft Dossier:** `docs/specs/v0.2.16-shuangjin-d3-dossier.md`

Full-district composition, architectural enclosure, interior craft, and environmental verification pass across Shuangjin D3 (4 disjoint zones, named Integration Lead d3-integration-lead). Resolves carried-forward D3-GW-001 (31.9 m Guild West gap -> 8.72 m), fixes PROBE2-03 Paifang-wall clipping (CONN_D3_103 relocated 16 m east), closes the 24.6 m Guild East Cross gap (district max gap 31.9 m -> 13.52 m, 0 gaps >= 15 m), adds 8 architectural infill lots (BLD_D3_051-058), 4 connectives (CONN_D3_109-112), 6 stalls (STL_D3_027-032), 8 scenes (SCN_D3_29-36), converts 4 mis-assigned ground-floor Bedroom rooms (BLD_D3_038-041, with BLD_D3_040 as audited mundane interior) + 6 generic trade ground floors to lived-in customs/brokerage/courier spaces, clads/re-grades steep eastern and western perimeter banks, and preserves protected HUB_D3_01 Customs Weighing Yard & LM_CustomsHouse with zero byte drift.

## 1. Before vs. Proposed Spatial Comparison

| Metric | Baseline | Proposed | Delta |
|---|---:|---:|---:|
| Standing Building Lots | 52 | 60 | `+8` |
| Ground Street / Alley Links | 7 | 7 | `+0` |
| Connectives | 17 | 21 | `+4` |
| Market Stalls & Dining | 26 | 32 | `+6` |
| Outdoor Scenes | 28 | 36 | `+8` |
| Localized Terrain / H16 Patches | 0 | 2 | `+2` |
| Spatial Relocations / Removals / Terrain Repairs | 0 | 3 | `1 move / 0 remove / 2 terrain` |

### Baseline Survey Map
![Baseline Survey Map](images/baseline-map.jpg)

### Proposed Full-District Fill-Out Map
![Proposed Fill-Out Map](images/proposed-map.jpg)

## 2. Baseline Camera Views

### `C1_OverviewNW`
![C1_OverviewNW](images/baseline/C1_OverviewNW.jpg)
_Elevated NW D3 overview showing Guild West infill (BLD_D3_051-055) and protected HUB_D3_01_

### `C2_OverviewSE`
![C2_OverviewSE](images/baseline/C2_OverviewSE.jpg)
_Elevated SE D3 overview showing Guild East Cross infill (BLD_D3_056-058) and East Cliff retaining terrace_

### `C3_SubZone_A`
![C3_SubZone_A](images/baseline/C3_SubZone_A.jpg)
_Protected HUB_D3_01 Customs Weighing Yard zero-drift control view_

### `C4_SubZone_B`
![C4_SubZone_B](images/baseline/C4_SubZone_B.jpg)
_HUB_D3_02 Silver Exchange showing baseline PROBE2-03 Paifang/wall clip resolved by relocating CONN_D3_103_

### `C5_SubZone_C`
![C5_SubZone_C](images/baseline/C5_SubZone_C.jpg)
_Mid-district Guildhall court & connective sightline_

### `C6_LargestVoid`
![C6_LargestVoid](images/baseline/C6_LargestVoid.jpg)
_NW perimeter margin behind Guildhall Promenade framed by new BLD_D3_055 north terminus_

## 3. Craft Zones & Building-History Stories

### `Z1_GuildWest` — Guild West Cross & North Terminus Showcase (4-Stage Hero Street)
Closes the 31.9 m Guild West sparse interval (D3-GW-001 -> 8.72 m max gap) with 5 infill lots (BLD_D3_051-055), eliminates BLD_D3_040's blank north plaster gable (pent-roof return + CONN_D3_111), converts BLD_D3_039/040/041 ground floors from Bedroom to authentic courier/brokerage trade, frames the HUB_D3_01 transfer court (CONN_D3_109/110), and closes the naked north cliff vista with 3-story BLD_D3_055.
- Covered Receiving Arcade CONN_D3_109 & Pierced Transfer Gate CONN_D3_110 channeling weighed tea chests out of protected HUB_D3_01 without bare paving
- Former rice shop BLD_D3_039 converted to Guild West Courier Post: half-wrapped tea brick, folded oil-paper, hemp twine spool, shears, and dispatch ledger
- Audited mundane interior BLD_D3_040 Shipping Brokerage: abacus mid-sum, wet brush, cinnabar wax stick, bill-of-lading packets, and articulated north timber return replacing blank gable
- New 3-story North Terminus Counting-House BLD_D3_055 paired with express kiosk BLD_D3_041 framing Guildhall Promenade and hiding the raw northern ridge

### `Z2_CustomsAvenue` — Customs Avenue & Protected Weighing Yard Rim
Preserves protected HUB_D3_01 Weighing Yard & LM_CustomsHouse with zero byte drift while unifying the full east-west Customs Avenue spine (BLD_D3_001-017, 037, 044, 050), upgrading all open storefronts to deep 5B trade counters, and stabilizing the steep western bank (H16_Repair_D3_WestBank).
- Pre-inspection tea-sample bowls and tariff rate sheets on BLD_D3_007 & BLD_D3_003 open counters leading into protected HUB_D3_01
- Uninterrupted protected ceremonial axis through CONN_D3_003, odd stalls STL_D3_001-015, CONN_D3_057 balance, and LM_CustomsHouse
- Western arrival courier & manifest staging at BLD_D3_002/037 above the repaired D3->D1 stone-curbed bank

### `Z3_SilverExchange` — Guildhall Promenade, Silver Exchange (HUB_D3_02) & Guild East Cross
Resolves PROBE2-03 by relocating CONN_D3_103 Paifang 16 m east clear of CONN_D3_015, closes the 24.6 m Guild East Cross gap with 3 infill lots (BLD_D3_056-058), converts BLD_D3_038 from Bedroom to courier receiving, and preserves an open civic plaza center around LM_PortGuildhall & dry arcade CONN_D3_104.
- Relocated Silver Exchange Paifang CONN_D3_103 cleanly framing the eastern approach into HUB_D3_02 20.8 m clear of CONN_D3_015 moon-gate wall
- Bullion-contract weighing and touchstone assaying beneath dry arcade CONN_D3_104 contrasting sharply against rain-darkened plaza flags
- Newly enclosed Guild East Cross (BLD_D3_056 Assay Room, BLD_D3_057 Notary, BLD_D3_058 Broker Office) replacing a 24.6 m open gap with continuous timber storefronts

### `Z4_EastGuildQuarter` — East Guild Quarter, Civic Lanes & Eastern Escarpment Retaining Terrace
Upgrades the eastern notary, brokerage, and customs annex lanes (BLD_D3_018-020, 047-049) from generic domestic ground floors to archival/notarial workshops, and completes continuous dressed retaining masonry along the 38-47 deg D3->D5 cliff bank (H16_Repair_D3_EastCliff + CONN_D3_112).
- Notarial deed sealing and wax-stamped charter storage inside upgraded open storefronts BLD_D3_048 & BLD_D3_049
- Continuous dressed ashlar retaining terrace (CONN_D3_107, CONN_D3_108, new CONN_D3_112) eliminating stretched hillside terrain and snow ramps along X=14350-15000
- Archive chest transfer and customs annex filing outside BLD_D3_047 along East Guild Quarter Lane

## 4. Spatial & Terrain Repairs

| Action | Target | Sub-Zone | Coordinates / Box (cm) | Rationale |
|---|---|---|---|---|
| Relocate | `CONN_D3_103` | Z3_SilverExchange | `[2600, -25100, 605]` -> `[4200, -25100, 630]` | Resolves PROBE2-03 Paifang-vs-moon-gate-wall clipping (was 586 cm from CONN_D3_015; relocated 16 m east to 2076 cm clear of CONN_D3_015 and 457 cm clear of BLD_D3_031). |
| Terrain Repair | `H16_Repair_D3_EastCliff` | Z4_EastGuildQuarter | `[14200, -27000, 15000, -15000]` | 932 steep D3 dry cells > 18 deg (up to 47.4 deg at [14800, -17100]) risk stretched stone and snow-ramp defects in Winter Snow.: Localized Stage-3 H16 terrace grading backed by continuous dressed ashlar retaining wall CONN_D3_107/108/112 plus ContactMap/PavingExclude/ShelterGrid rebake. |
| Terrain Repair | `H16_Repair_D3_WestBank` | Z2_CustomsAvenue | `[-7800, -25000, -6400, -20500]` | 32.8 deg western escarpment slope at [-6700, -23900] behind BLD_D3_038 risks foundation reveal and snow stretching.: Localized H16 bank seat and stepped stone curb apron with Mask_InteriorDry and shelter cover box update. |

## 5. Baseline Defects & Remediations

| Category | Target | Baseline | Planned Fix |
|---|---|---|---|
| Carried-Forward (D3-GW-001) | `LNK_D3_GuildWestCross` | 31.9 m sparse building gap at [-1350, -19205], isolated overhead span & lone tables on broad stone. | 5 infill lots (BLD_D3_051-055) + 3 connectives (CONN_D3_109-111) drop max gap to 8.72 m and anchor continuous trade edges. |
| Carried-Forward (PROBE2-03) | `CONN_D3_103 / CONN_D3_015` | SM_Conn_Paifang_07 eave beam & pier clip straight into SM_Conn_CourtyardWall_09 curved coping (586 cm apart). | Relocate CONN_D3_103 16 m east to [4200, -25100, 630] (20.8 m clear of CONN_D3_015, verified by C07_Probe203_PaifangResolved). |
| Architecture (Blank Gable) | `BLD_D3_040 North Wall` | Huge blank two-story white plaster gable dominates southbound Guild West view (PROBE-p2-span-d3-102-front). | Wave 2 timber pent-roof return + upper gallery relief on BLD_D3_040 paired with CONN_D3_111 moon-gate screen wall & BLD_D3_053. |
| Architecture (Cliff Vista) | `Guild West North Mouth` | 9.8 m gap between BLD_D3_028 and BLD_D3_041 stares straight onto bare gray outer ridge (PT-30-d3-subzone-a-day). | 3-story TallBalcony3F counting-house BLD_D3_055 at [-1140, -26350, 545] closes the northern sightline cleanly. |
| Corridor Gap (>= 15 m) | `LNK_D3_GuildEastCross` | 24.6 m unbuilt building interval centered at [5400, -23250]. | 3 infill lots (BLD_D3_056-058) close the gap completely (district-wide max gap drops from 31.9 m to 13.52 m, 0 gaps >= 15 m). |
| Interior Content Defect | `BLD_D3_038/039/040/041 + 6 Open Shops` | 4 ground-floor CourierPost/BrokerOffice lots mis-assigned purpose=Bedroom (literal bed in BLD_D3_040 brokerage); 6 open shops carry generic Kitchen/FamilyLiving floors. | Re-purpose all 4 Bedroom ground floors and 6 generic open-shop floors to authentic customs, brokerage, courier, and notary interiors; audit every changed shop from entrance and inside. |
| Environmental / Slope | `D3 East Cliff (47.4 deg) & Covered Arcades` | 932 steep perimeter cells > 18 deg risk snow ramps; new/existing covered arcades require dry-surface proof. | H16_Repair_D3_EastCliff/WestBank + CONN_D3_112 retaining wall + Mask_InteriorDry/ShelterGrid rebake + 5 matched clear/rain/snow/night witnesses. |

## 6. Seven-Wave Vertical `ARCH-NNN` Plan

| Wave | Ticket | Owner | Depends On | Scope |
|---|---|---|---|---|
| Wave 1 | `W1-Foundation` | Implementer + Technical Artist | None | Layout evolution (+8 lots, +4 conns, CONN_D3_103 PROBE2-03 fix, 4 Bedroom->Trade fixes), Stage-3 H16 cliff/bank repairs, shelter/dry masks, street walkways & zero-overlap shells |
| Wave 2 | `W2-Architecture` | Technical Artist | W1-Foundation | Street enclosure, BLD_D3_040 north pent-roof return (killing blank gable), BLD_D3_055 north terminus, roof repairs, repeated-kit variation & transitions |
| Wave 3 | `W3-Craft` | 4 Zone Owners | W2-Architecture | 4 disjoint zone craft passes (Z1 Guild West, Z2 Customs Ave, Z3 Silver Exchange, Z4 East Quarter; <= 3 concurrent Cycles workers) |
| Wave 4 | `W4-Microdetail` | 4 Zone Owners | W3-Craft | Hand-scale material response, seams, ties, fasteners, tool marks & interrupted work traces at 0.5, 1, 2, and 3 m |
| Wave 5 | `W5-Weathering` | 4 Zone Owners | W4-Microdetail | Building-history surface ageing, drainage dampness, tread abrasion, contact polish & matched before/after ageing captures |
| Wave 6 | `W6-Integration` | d3-integration-lead | W5-Weathering | Cross-zone merge, weakest-route audit, UE5 import/rebind/assembly, weather/shelter/night check & funded combined repair pass |
| Wave 7 | `W7-Acceptance` | Playtester + Independent Cold Reviewers | W6-Integration | Build-bound packaged sweep, changed-set & PT-29 5-preset checks, weakest-views-first 4-stage viewer, blind cold review & finding verification |

