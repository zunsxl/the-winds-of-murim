[City atlas](../v0.2.18-shuangjin/index.html) · [After views](after.html) · [Craft dossier](../../../specs/v0.2.18/v0.2.18-shuangjin-d1-dossier.md)

# Visual Proposal Documentation — v0.2.18 · D1 · Salt and sawdust

- **Generated UTC:** `2026-12-23T00:20:00Z`
- **Interactive Viewer:** [`index.html`](index.html) *(100% offline, zero-CDN, open directly via `file://`)*
- **Product Spec:** `../../../specs/v0.2.18.md`
- **District Survey & Craft Dossier:** `../../../specs/v0.2.18/v0.2.18-shuangjin-d1-dossier.md`

Follow the quay from the rope turn at 028 to the third freight pier. Take the inland lane through 017. Return behind the saw horses by the north yard. Preserve the working radius of a full length rib. Recess the rope rack under the loft instead of standing it on the apron.

## 1. Before vs. Proposed Spatial Comparison

| Metric | Baseline | Proposed | Delta |
|---|---:|---:|---:|
| Surveyed lots including open structures | 69 | 69 | `+0` |
| Ground Street / Alley Links | 21 | 21 | `+0` |
| Connectives | 19 | 19 | `+0` |
| Market Stalls & Dining | 46 | 46 | `+0` |
| Outdoor Scenes | 36 | 95 | `+59` |
| Localized Terrain / H16 Patches | 0 | 0 | `+0` |
| Spatial Relocations / Removals / Terrain Repairs | 0 | 8 | `0 move / 0 remove / 8 terrain` |

### Baseline Survey Map
![Baseline Survey Map](images/baseline-map.jpg)

### Proposed Full-District Fill-Out Map
![Proposed Fill-Out Map](images/proposed-map.jpg)

## 2. Baseline Camera Views

### `C1_OverviewNW`
![C1_OverviewNW](images/baseline/C1_OverviewNW.jpg)
_Elevated NW District Overview_

### `C2_OverviewSE`
![C2_OverviewSE](images/baseline/C2_OverviewSE.jpg)
_Elevated SE District Overview_

### `C3_SubZone_A`
![C3_SubZone_A](images/baseline/C3_SubZone_A.jpg)
_Eye-Level Twin-Ford Arrival Fish & Cargo Market_

### `C4_SubZone_B`
![C4_SubZone_B](images/baseline/C4_SubZone_B.jpg)
_Eye-Level North Pier Freight Yard_

### `C5_SubZone_C`
![C5_SubZone_C](images/baseline/C5_SubZone_C.jpg)
_Eye-Level South Shipyard & Net-Drying Quay_

### `C6_SubZone_D`
![C6_SubZone_D](images/baseline/C6_SubZone_D.jpg)
_Eye-Level Twin-Ford Wharves & Timber Docks Outer Lanes & Perimeter Infill_

## 3. Craft Zones & Building-History Stories

### `Quay` — Lay out mooring lines for inspection
A dock family brings a covered meal past the rope racks. The clerk returns the forked tally to the quay with one corner clipped.
- Keep the rope turn between two bollards clear.
- A dock family brings a covered meal past the rope racks.
- The clerk returns the forked tally to the quay with one corner clipped.
- Use the inner landing past the drip edge. Leave the swing clear.

### `Lofts` — Fit a replacement rib before the next tide
Bent rib patterns leave the loft with a forked tally. Off-shift carriers take the blunt tools up to the terraces.
- Keep the long timber swing at the saw horses clear.
- Bent rib patterns leave the loft with a forked tally.
- Off-shift carriers take the blunt tools up to the terraces.
- Use the inner landing past the drip edge. Leave the swing clear.

### `Yard` — Sort dry stock from fresh arrivals
The quay crew chalks a fork on dry stock. Lunch carriers stack empty bowls on the return shelf before collecting tool wraps.
- Keep the sled run along the skid rail clear.
- The quay crew chalks a fork on dry stock.
- Lunch carriers stack empty bowls on the return shelf before collecting tool wraps.
- Use the inner landing past the drip edge. Leave the swing clear.

## 4. Spatial & Terrain Repairs

| Action | Target | Sub-Zone | Coordinates / Box (cm) | Rationale |
|---|---|---|---|---|
| Terrain Repair | `D1_bank_01` | Quay | `[-10950.0, 14650.0, -10450.0, 15150.0]` | 65.28 degrees, 8.2 m from LNK_D1_BlackMarketEastLane: Cut the path side to steps no higher than 18 cm. Seat a drained cross-jointed cheek to the uphill side. |
| Terrain Repair | `D1_bank_02` | Quay | `[-14750.0, 15150.0, -14250.0, 15650.0]` | 63.23 degrees, 17.2 m from LNK_D1_WharfQuayNorth: Keep the natural escarpment. Break stretched stone into contour courses and taper the snow edge to exposed rock. |
| Terrain Repair | `D1_bank_03` | Quay | `[-9450.0, 14650.0, -8950.0, 15150.0]` | 63.17 degrees, 12.8 m from LNK_D1_BlackMarketEastLane: Keep the natural escarpment. Break stretched stone into contour courses and taper the snow edge to exposed rock. |
| Terrain Repair | `D1_bank_04` | Quay | `[-12450.0, 14750.0, -11950.0, 15250.0]` | 56.2 degrees, 9.8 m from LNK_D1_BlackMarketEastLane: Cut the path side to steps no higher than 18 cm. Seat a drained cross-jointed cheek to the uphill side. |
| Terrain Repair | `D1_bank_05` | Quay | `[-15850.0, 5150.0, -15350.0, 5650.0]` | 47.91 degrees, 6.3 m from LNK_Port_Embankment_02: Cut the path side to steps no higher than 18 cm. Seat a drained cross-jointed cheek to the uphill side. |
| Terrain Repair | `D1_bank_06` | Lofts | `[-9650.0, -7350.0, -9150.0, -6850.0]` | 47.05 degrees, 16.4 m from LNK_D1_InlandMarketLane: Keep the natural escarpment. Break stretched stone into contour courses and taper the snow edge to exposed rock. |
| Terrain Repair | `D1_bank_07` | Yard | `[-16350.0, -19250.0, -15850.0, -18750.0]` | 43.91 degrees, 5.0 m from LNK_Port_Embankment_01: Cut the path side to steps no higher than 18 cm. Seat a drained cross-jointed cheek to the uphill side. |
| Terrain Repair | `D1_bank_08` | Yard | `[-16350.0, -27650.0, -15850.0, -27150.0]` | 31.23 degrees, 12.2 m from LNK_D1_NorthShipyardCross: Keep the natural escarpment. Break stretched stone into contour courses and taper the snow edge to exposed rock. |

## 5. Baseline Defects & Remediations

| Category | Target | Baseline | Planned Fix |
|---|---|---|---|
| Street edge | `LNK_D1_BlackMarketEastLane` | 25.3 m gap at [-9691.4, 11388.8] cm | Return the loft screen around the rope bay. Leave the central carry line clear and frame the sling visible on approach. |
| Street edge | `LNK_D1_BlackMarketEastLane` | 22.0 m gap at [-10636.2, 14082.6] cm | Stop the screen at the loading jamb. Leave a passing recess at the alley end so a returning carrier can see the turn. |
| Street edge | `LNK_D1_NorthShipyardCross` | 17.9 m gap at [-10859.6, -26446.1] cm | Retain the open timber swing between the saw horses. Mark its outer limit with the flush skid rail and finish the wall at the end of the load. |
| Street edge | `LNK_D1_NorthShipyardCross` | 16.5 m gap at [-13814.3, -26472.1] cm | Face the dry stock rack toward the cross lane. Keep the length of a rib clear in front and give the reverse walk a view of the saw bench. |
| Piles | `OA_D1_01` | 253.8 cm deck to bed | Survey the actual pile tip to the river bed. Extend the submerged pile to bearing. Retain deck height and navigable water. |
| Piles | `OA_D1_02` | 203.0 cm deck to bed | Survey the actual pile tip to the river bed. Extend the submerged pile to bearing. Retain deck height and navigable water. |
| Piles | `OA_D1_03` | 144.4 cm deck to bed | Survey the actual pile tip to the river bed. Extend the submerged pile to bearing. Retain deck height and navigable water. |
| Architecture | `D1` | Reverse walk and side elevations | Set thirsty end grain above the salt band. Fit shipwright doors with removable lower rails. Return the loft screens into Black Market East Lane. Keep the long timber turn at North Shipyard Cross clear between paired rope posts. |

## 6. Seven-Wave Vertical `ARCH-NNN` Plan

| Wave | Ticket | Owner | Depends On | Scope |
|---|---|---|---|---|
| Wave 1 | `Foundation` | Survey lead | None | Reconcile the final v0.2.17 lot digests. Repair grade, backs of steps, door clearances, retaining feet and drainage across the entire walking line. |
| Wave 2 | `Architecture` | Street architect | Foundation | Turn blank flanks into recessed thresholds, screen returns or stepped walls. Resolve eaves and door conflicts before furnishing. Prove the reverse approach. |
| Wave 3 | `Craft` | Zone owners | Architecture | Build each room and outdoor job from the paired layouts. Reload geometry to check contact, turn and sight lines. No ad hoc filler. |
| Wave 4 | `Microdetail` | Detail lead | Craft | Seat tool handles, match ties to actual loads, finish joints and inspect each study at 50, 100, 200 and 300 cm. |
| Wave 5 | `Weathering` | Surface lead | Microdetail | Apply local exposure and contact wear only where the history predicts it. Compare morning, dusk and night before and after ageing. |
| Wave 6 | `Integration` | Shuangjin integration lead | Weathering | Merge the six districts once. Walk every boundary with a load in both directions. Fund one combined repair pass before serialized import, rebind and map assembly. |
| Wave 7 | `Packaged acceptance` | Independent art and code reviewers | Integration | Bind captures to package hashes. Run all routes, interiors, weather, performance and PT-29. Quarantine failed attempts. Conduct anonymous review before opening the answer key. |
