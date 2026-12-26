# Shuangjin v0.2.21-claude · Finding map

[District exceptions](../district-exceptions.json) · [Art review 1](art-review-1.md) · [Technical spec](../../specs/v0.2.21-technical-spec.md) · [DEC-168](../../decisions.md#world-art-direction-and-shuangjin-redesign)

**This map closes nothing.** All seven findings and all three exceptions keep the status `open` in the ledger. It records whether each site exists in the new city and which check now covers the same kind of fault. A layout change is not a repair.

Each listed building, street and connective ID belongs to v0.2.20. None of those sites exists in the new city, which has its own IDs from `D1-01` to `D6-34` and uses no v0.2.20 mesh or placement. The sites remain in the v0.2.20 map, which stays in the project and out of the package.

Snapshot of 25 December 2026. Results marked `PENDING` have a source in the [slot register](../../specs/v0.2.21-technical-spec.md#pending-slot-register).

## Findings

| Finding | Old site in the new city | Same kind of place now | Check that covers it | State of that check |
|---|---|---|---|---|
| **D2-SHOP-001** · bare market shops | Gone. The 16 buildings are not reused. | 24 D2 buildings, 23 open storefronts, 119 dressed rooms with 2,153 object rows | `dressing/verify.py` requires the objects of each room's purpose and an open route. Captures `market-turn`, `market-lane`, `lane-D2-north`, `lane-D2-south`. | `PENDING` P-06. No review view stands inside a D2 shop. The finding asks for both the entrance and the interior, so coverage is **partial**. |
| **D2-ENV-001** · stretched slope, wet covered floors, blown-out night hoist | Gone. The hoist now stands on the D1 wharf. | Retaining walls and planted banks, both public galleries, the hoist | Slope: `survey/verify.py` and snow captures. Covered floors: T-CORE-20, T-XNG-01, T-XNG-03, `surface/shelter.py` and rain captures. Night hoist: `wharf-hoist` at night and `engine/measure.py` for clipping. | Art review 1 **failed** shelter: puddles lie under the inspection-yard canopy and part of the west gallery (defect 6). Highlights were not clipped in the images it sampled. |
| **D3-GW-001** · sparse Guild West Cross | Gone. The street is not in the plan. | Customs street, Freight road, Lanes 15 to 18 and the inspection yard | Captures `inspection-yard`, `lane-D3-west`, `lane-D3-hill`. `dressing/verify_streets.py` checks placement and clear widths. It does not measure sparseness. | Art review 1 found stock but little current work in `lane-D3-west`. Coverage is **partial**: no reverse view of these lanes is defined. |
| **D3-SHOP-001** · bare or misread D3 shops | Gone. The six lots are not reused. | 52 D3 buildings, 14 open storefronts, 306 dressed rooms with 7,661 object rows | `dressing/verify.py` for roles, support and routes | `PENDING` P-06. No review view stands inside a D3 room, so the visual half has **no coverage**. |
| **D3-STREET-001** · wide paving, blank gable, raw cliff at the end of a view | Gone. The three streets are not in the plan. | D3 streets on the measured plan | Captures `inspection-yard`, `lane-D3-west`, `lane-D3-hill`. `survey/verify.py` for street widths and wall setbacks. | Art review 1 records raw trenches beside `lane-D3-hill` (defect 5). **Open in kind.** |
| **D3-SLOPE-001** · stretched stone, snow ramps and seams | Gone. Both repairs belong to the old terrain. | 692 retaining runs, 21 cut cliff faces and new ground | `survey/verify.py` for masonry at steps over 0.5 m and soil against paved edges. `survey/terrain_check.py`. Snow captures. | Every step over 0.5 m has masonry. 97.6 m of paved edge is off by more than 5 cm, 0.29 m at worst. No packaged snow review exists. |
| **D4-DOOR-001** · obstructed upper door | Gone. The kit is not reused. | 81 D4 door leaves, 5 of them on an upper floor. 9 upper leaves in the city. | `arch/check.py` tests each ordinary door for obstruction. `arch/landmarks/check.py` walks a capsule through each landmark door. T-XNG-03 checks registration and leaf. | `PENDING` P-05 and P-06 |

## Exceptions

| Exception | Further sites named | New coverage |
|---|---|---|
| **EXC-v0.2.12-D2** | Shops, broad paving in Zones A, C and D, rebuilt warehouse exterior, slope, wet covered floors, night hoist | D2-SHOP-001 and D2-ENV-001 above. The Canal Warehouse is a new building at `D2-01`, checked by `arch/landmarks/check.py`. No capture is named for its exterior, so confirm that a market view shows it. |
| **EXC-v0.2.14-SHUANGJIN** | Guild West Cross | D3-GW-001 above |
| | Arch and wall interference (`PROBE2-03`) | The arch does not exist. `dressing/verify_streets.py` rejects overlaps between street pieces and buildings. `infra/audit.py` covers faces seen from behind, not overlaps between walls and arches. |
| | Bare flank at the D4 lantern stairs | The stairs do not exist. Nearest views are `lane-D4-back`, `lane-D4-south` and `lantern-workshops`. A dusk capture must be requested because the committed scripts cover dawn, noon, rain and night. |
| | D6 East Ridge, South Headland and striping on `BLD_021` (`PROBE2-04`) | The sites do not exist. Nearest views are `lane-D6-climb`, `lane-D6-shore`, `shrine` and `tower`. Art review 1 records broken wedges on the climb and an unfinished shrine forecourt (defect 10). |
| **EXC-v0.2.16-D3** | Shops, three streets, slopes and the D4 upper door | The four rows above |
| | No independent post-repair review | Art review 1 is independent and failed Stages A and B. Review 2: `PENDING` P-09. |

## Gaps to settle before anyone proposes a disposition

1. Add interior views of ordinary D2 and D3 shops, each from the street and from inside.
2. Add return views for the D3 lanes.
3. Capture snow and dusk for the slope and stair cases.
4. Rerun every builder check on the final tables and record the output.
5. Hold art review 2 on packaged frames. The ledger owner then decides on each finding.
