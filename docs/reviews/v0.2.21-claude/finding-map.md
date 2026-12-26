# Shuangjin v0.2.21-claude · Finding map

[District exceptions](../district-exceptions.json) · [Art review 1](art-review-1.md) · [Art review 2](art-review-2.md) · [Form review](form-review.md) · [Technical spec](../../specs/v0.2.21-technical-spec.md) · [Shuangjin build record](../../decisions.md#world-art-direction-and-shuangjin-redesign)

**All seven findings and all three exceptions remain `open`.** This map identifies where to look for the same faults in the rebuilt city. Only the ledger owner can change their disposition.

Each listed building, street and connective ID belongs to v0.2.20. None of those sites exists in the new city, which has its own IDs from `D1-01` to `D6-34` and uses no v0.2.20 mesh or placement. The sites remain in the v0.2.20 map, which stays in the project and out of the package.

## What the current tables and cameras cover

On 25 December 2026 the [staged placement tables](../../../Staging/Crossings/Placements/) listed 1,066 spaces. Joining the room IDs in `rooms_houses.json` and `rooms_landmarks.json` to the `room` field in `rooms_dressing_D*.json` gives 21,725 prop rows in 1,043 spaces. A space can contain several props. A space without a separate prop row can still contain built-in features.

| District | Buildings | Open storefronts | Published spaces | Spaces with separate props | Prop rows | Spaces classified as shops with props |
|---|---:|---:|---:|---:|---:|---:|
| [D2](../../../Staging/Crossings/Placements/rooms_dressing_D2.json) | 24 | 23 | 119 | 113 | 2,153 | 23 of 23 |
| [D3](../../../Staging/Crossings/Placements/rooms_dressing_D3.json) | 52 | 14 | 306 | 301 | 7,661 | 17 of 17 |

On 26 December 2026, after the [second assembly](../../specs/v0.2.21-technical-spec.md#verification-after-the-second-assembly), the same tables list 1,067 spaces and 21,198 prop rows in 1,044 spaces.

| District, 26 December | Buildings | Open storefronts | Published spaces | Spaces with separate props | Prop rows | Spaces classified as shops with props |
|---|---:|---:|---:|---:|---:|---:|
| D2 | 24 | 23 | 119 | 113 | 2,093 | 23 of 23 |
| D3 | 52 | 14 | 307 | 302 | 7,362 | 17 of 17 |

The [D2](../../../Content/Data/Crossings/SJ_Lots_D2_01.json) and [D3](../../../Content/Data/Crossings/SJ_Lots_D3_01.json) lot registers count open storefronts by building. The room tables classify shops by purpose. In D2 the six spaces without separate props are the `_R1` porches at `D2-02`, `D2-12`, `D2-15`, `D2-16`, `D2-18` and `D2-24`. In D3 they are two galleries (`D3-01_Bridge`, `D3-02_Ante`), a hall (`D3-02_Gate`), a stair (`D3-02_StairFoot`) and a porch (`D3-35_R1`).

The [camera register](../../../tools/shuangjin/engine/views.py) includes 83 walk stops. In each [district pair](../../../tools/shuangjin/engine/district_views.py), `room-in` looks in from the street and `room-out` looks back from inside. The six `work` views turn toward the task from the same interior positions. These and `SJ-03-water` bring the full selection to 90 cameras. Request the [separate studies](../../../tools/shuangjin/engine/round.py) by name. The counts describe available views. [Current verification](../../specs/v0.2.21-technical-spec.md#verification-after-the-lighting-revision) and the [earlier results](../../specs/v0.2.21-technical-spec.md#pending-slot-register) track what was actually tested.

## Findings

| Finding | Old site in the new city | Same kind of place now | Check that covers it | State of that check |
|---|---|---|---|---|
| **D2-SHOP-001** · bare market shops | The 16 original buildings are absent. | Tea shop `D2-12_R2`, 27 prop rows | `district-D2-room-in`, `district-D2-room-out`, `district-D2-work`. Check the market context at `market-turn`, `market-lane` and both D2 lanes. | **Partial coverage.** One shop has a dedicated pair. The finding asks for entrance and interior views of every changed shop. Check the floor, counter and route with the door open. |
| **D2-ENV-001** · stretched slope, wet covered floors, blown-out night hoist | The new hoist stands on the D1 wharf. | Retaining walls, planted banks, inspection canopy, west gallery and hoist | Check cover with T-CORE-20, T-ENG-32, T-ENG-34 and `surface/shelter.py`. Revisit `inspection-yard` and compare `customs-canopy` and `SJ-03-mid` at noon, in rain and with streaks hidden. | Art review 1 **failed** shelter under the canopy and west gallery (defect 6). It found little clipping in its sample. Measure `wharf-hoist` at night with `engine/measure.py` and inspect the hoist itself. Matched slope and snow evidence is outstanding. |
| **D3-GW-001** · sparse Guild West Cross | The original street is absent. | Customs street, Freight road, Lanes 15 to 18 and inspection yard | Pair `lane-D3-west` with `district-D3-return`. Compare `district-D3-edge-out` and `district-D3-edge-back` across the customs yard. | Art review 1 found stock but little current work in the west lane. The registered return covers that lane. `lane-D3-hill` still lacks a matched reverse. Inspect both directions without a detail image first. |
| **D3-SHOP-001** · bare or misread shops | The six original lots are absent. | Seal cutter `D3-21_R2`, 32 prop rows | `district-D3-room-in`, `district-D3-room-out`, `district-D3-work`. Use `dressing/verify.py` for roles, support and routes in both districts. | **Partial coverage.** One of 17 shop spaces has a dedicated pair. Record the trade a reader can infer unaided, then check the desk, stock, unused floor area and repetition across shops. |
| **D3-STREET-001** · wide paving, blank gable, raw cliff at the end of a view | The original three streets are absent. | D3 streets on the measured plan | Check `inspection-yard`, the west lane pair and `lane-D3-hill`. Compare street widths and wall setbacks with `survey/verify.py` and clear widths with `dressing/verify_streets.py`. | Art review 1 records raw trenches beside `lane-D3-hill` (defect 5). Recheck the revised ground and the end of the view from both directions. |
| **D3-SLOPE-001** · stretched stone, snow ramps and seams | Both repairs belong to the old terrain. | [695 retaining runs](../../../ArtSource/Shuangjin/Crossings/city.json) citywide, cut cliff faces and new ground | Compare the `survey/verify.py` edge check with `survey/terrain_check.py` and matched clear and snow views of the hill. | The plan survey identified 97.6 m of paved edge with a height difference over 5 cm, up to 29 cm. Inspect the rendered joins separately. The standard snow selection omits `lane-D3-hill`. Packaged review remains open. |
| **D4-DOOR-001** · obstructed upper door | The old kit is absent. | Of 81 D4 leaves, the five upper leaves are all at `D4-01`. There are nine upper leaves citywide. | `arch/landmarks/check.py` tests capsule clearance. [T-ENG-34](../../specs/v0.2.21-technical-spec.md#automation-tests) checks map bindings, leaves and variants. `teahouse-upper` covers the room. | Verify the swing and loaded passage at each of `D4-01_UpperDoor_01` through `_05`. One room view cannot establish clearance through all five doors. |

### What changed by the second assembly

These notes add evidence to look at. They close nothing.

| Finding | Change on 26 December 2026 | Still needed |
|---|---|---|
| **D2-SHOP-001**, **D3-SHOP-001** | Shops set out goods by trade. 45 of the 85 shop rooms carry separate counter and stock items. Study cameras for more shops are registered. | Entrance and interior views of every shop, read blind. |
| **D2-ENV-001** | Open paving darkens in rain. Paved edges off the soil by more than 5 cm fell from 97.6 m to 5.8 m. | Slope, canopy, snow and night hoist on screen. [Review 2](art-review-2.md) failed the canopy on the earlier build. |
| **D3-GW-001**, **D3-STREET-001** | The customs yard now follows one consignment, and the west lane has a packing bench. A return camera for the D3 hill is registered. | Matched walks both ways without a detail image first. |
| **D3-SLOPE-001** | Soil banks and retaining walls were regraded. | Clear and snow views of the hill. |
| **D4-DOOR-001** | All five upper leaves at `D4-01` swing clear in the offline sweep. The loaded teahouse stairs pass. | A loaded walk through each doorway in the game. |

## Exceptions

| Exception | Further sites named | New coverage |
|---|---|---|
| **EXC-v0.2.12-D2** | Shops, broad paving in Zones A, C and D, rebuilt warehouse exterior, slope, wet covered floors, night hoist | D2-SHOP-001 and D2-ENV-001 above. The new `warehouse-climb` and `warehouse-return` studies cover the stair at `D2-01`. Confirm the warehouse frontage, loading door and pedestrian approach separately. |
| **EXC-v0.2.14-SHUANGJIN** | Guild West Cross | D3-GW-001 above |
| | Arch and wall interference (`PROBE2-03`) | The arch does not exist. `dressing/verify_streets.py` rejects overlaps between street pieces and buildings. `infra/audit.py` covers faces seen from behind, not overlaps between walls and arches. |
| | Bare flank at the D4 lantern stairs | Pair `lane-D4-back` with `district-D4-return`. Include `lane-D4-south` and `lantern-workshops` at dusk, outside the four standard conditions. |
| | D6 East Ridge, South Headland and striping on `BLD_021` (`PROBE2-04`) | Pair `lane-D6-climb` with `district-D6-return`. Include `lane-D6-shore`, `shrine` and `tower`. Art review 1 records broken wedges on the climb and an unfinished shrine forecourt (defect 10). |
| **EXC-v0.2.16-D3** | Shops, three streets, slopes and the D4 upper door | The four rows above |
| | No independent post-repair review | Art review 1 failed Stages A and B and art review 2 failed Stage B, both on uncooked captures. P-09 records the second review and Designer decisions as **BLOCKED** on evidence. |

## Gaps to settle before anyone proposes a disposition

1. Extend entrance and interior coverage beyond the two sampled shops. Keep the [district reading](../../city-life-contract.md#proof-and-independent-acceptance) blind until the reader has recorded the activity and route. Keep this map outside the anonymous packet.
2. Add a return for the D3 hill. Record continuous walks through the rooms and along the lanes in both directions. Capture the missing slope, snow, dusk, warehouse and door witnesses at Epic and Low.
3. Recheck changed exports against the assembled map and baked shelter. Record measured outcomes and unresolved construction findings alongside the [builder checks](../../specs/v0.2.21-technical-spec.md#builder-checks).
4. Keep each [per-view decision](../../visual-fidelity.md#capture-route-and-review-record) tied to its control, capture hashes, owner and next test. Obtain independent packaged review and the Designer's assessment before proposing any change to the ledger.
