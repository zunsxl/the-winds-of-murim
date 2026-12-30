# Walking in Shuangjin

30 December 2026 · Windows editor · [Scope](../../specs/v0.4.0.md#acceptance-criteria) · [Reproduction commands](../../specs/v0.4.0-technical-spec.md#8-walking-to-a-destination)

**The porter reached every required destination without a reset.** The [runtime tests](../../../Source/MurimGameTests/Private/Tests/Runtime/MurimResidentTravelTests.cpp) load the saved city, including the detail level, the hero, all 24 residents and all 302 doors. Movement starts on request. The day model does not send walking orders.

## What the tests cover

The editor found 7,710,145 floor samples. A fresh bake reproduced the [24 route pages](../../../Content/Data/Footpaths/Index.json) with 18,289 points, 26,537 links and 4,328 names. These names refer to 3,950 different points. For example, 17 outdoor workplaces share a stop with a public place. The [census checks](../../../tools/shuangjin/navigation/test_footpaths.py) compare the pages with room plans, game tables, street lines, decks, door planes and stair runs. An independent segment test checks every link against 13,600 clearance boxes. These cover 13,598 non-blocking props and two cloth panels built into the den. The [mesh test](../../../tools/shuangjin/arch/landmarks/test_stairways.py) compares the transformed vertices of all 176 prop meshes with their bounds to within 0.2 mm.

| Required places | Coverage |
|---|---|
| Rooms and spaces | 1,067 distinct destinations in 213 lots on 343 storeys. D1 through D6 contain 19, 119, 307, 269, 226 and 127 respectively |
| Public routes | 98 streets, 9 squares, both bridge decks and 7 dry piers. All 1,601 outdoor names remain connected even with every door link removed |
| Changes of level | 416 stair and entrance runs, with a check that the route between the ends goes up the flight |
| Shared passages | 302 doors and 63 transverse crossings on the six cart roads. The rest of the network clears the wheel tracks by a body radius |
| People and work | All 24 starting approaches, the rooms of all 373 recorded beds and indoor work assignments, and 28 outdoor workplaces |
| Public places in the [population tables](../../../tools/shuangjin/population/README.md) | All 102 stops. The 58 indoor stops use room IDs. Of the 44 outdoor stops, 43 lie within a metre of their marker. The walker stops 1.91 m from the Council Court marker, outside the clerk’s awning. At Quay Steps the stop is 36.5 cm from the edge, leaving room for the full 30 cm standing radius |

- **T-ENG-70** sends the same person over every link in both directions using the public walk requests. The test advances doors and travel in quarter-second steps. The porter covers 127,677 horizontal metres. The test fails if he stands still for over six seconds, misses a deadline, skips a step, leaves the requested link, reaches the wrong floor, moves before a door opens or leaves a door open. The test also requests every alias at the place it names. A second porter run supplies only the 4,328 destination names in sorted order. The walker chooses the intermediate links and travels 106,744 m with no waits inserted between orders. The test checks that all doors finish closed and solid.
- **T-ENG-71** takes all 24 people out and back and follows consecutive long trips totalling 1,756 m through the six districts.
- **T-ENG-72 to T-ENG-74** exercise interruptions, the hero blocking a path, alternate routes, a crossing with both exits blocked, pause and restart. T-ENG-73 ticks the whole world at 20 Hz for the walk through the upper door to the tally room, including the pose and the return to the title.
- **[T-ENG-75 and T-ENG-76](../../../Source/MurimGameTests/Private/Tests/Runtime/MurimResidentPassageTests.cpp)** cover the parked hero, the hanging sail and net, and a stop or change of order while a door opens. The porter makes 1,139 turns just after going through a door. He also approaches from each of those routes with the door already open. On 106 of the 1,139 approaches he must close the leaf to reach the landing, then open it again to pass.
- **Two walkers at a door.** T-ENG-76 starts two people on opposite sides of each of the 302 doors, then repeats in snow with the walkers swapped and a longer time step. It also checks a late arrival at every door. One person has stepped through when the other walks up. The first returns to make room, and both finish their orders. A separate case at `D3-28_Door_01` starts the second walker a metre inside the room while its only door opens. Both used to get stuck there. All 604 simultaneous and 303 staggered cases check for jumps, overlap, arrival and a closed door that blocks bodies again. The tests set the starting positions before each case.
- **T-CORE-49, T-ENG-68, T-ENG-69 and T-ENG-77** cover route selection, walk clips and standing poses, shared door use and route file validation. The existing 32 pedestrian routes also passed after reloading the map.

## Entrances and visual review

Five entrances needed smaller rises. Seven stone flights now reach the queue porch, Customs House side and rear, Guildhall rear and Grand Teahouse rear. The staged mesh tests check visible rises, collision, tread width, wall projections and foliage. All 41 landmark doors passed the geometry sweep. Room-dressing checks covered 66 rooms in the five affected lots.

Independent readers inspected local editor views at Epic (2560 × 1440) and Low (1920 × 1080). Earlier readings led to wider alley steps, stone bedding, trimmed wall projections, removal of spouts and plants from the approaches, and relocation of two stored sails. **Both readers withheld visual approval.** They flagged the teahouse sill and hanging cloth in the loft path.

- The teahouse doors swing inward. A one-degree sweep of both exported leaves found no contact, even with the leaves lowered by 4 mm for the check.
- The readers were right about the loft. The first geometry check measured only the two cloth panels in the building mesh. A separate sail and net hung across the walk without blocking the physics sweep. The revised test reads all four from the exported meshes. The new route centres stay at least 69 cm from the fixture panels, 148 cm from the sail and 80 cm from the net, measured at intervals of at most 2 cm. A resident has a 30 cm radius.
- In Customs a tally board hung across the strong-room door. It now sits above the lintel. The revised route and this board placement have automated clearance checks only.

The readers also flagged dark joints and apparent overhangs under steps, wall and paving seams, a column base, ivy, and details of the loft partition, ropes and stock. These views have no art sign-off. The [standing cast decision](../../decisions.md#character-direction) covers the earlier poses. On stairs the body follows the measured floor using the supplied walk cycle. There is no individual foot placement on each tread.

## Limits

This is editor automation. It covers pedestrian routes and requests, including long walks, with no packaged playtest or crowd routines. Two active requests in opposite directions can share a doorway. An idle person who occupies the only way in can still block the request. The tests do not simulate crowds or moving carts. A person physically trapped between two occupied exits holds the passage until one clears.

The separate wide-load check (`python -B tools/shuangjin/engine/traversal.py --loaded`) still passes 37 of 39 routes. The same paving obstructions at `gallery-to-well-branch` and `D5-05_R2` are documented in the [working surfaces review](../shuangjin-working-surfaces/README.md#checks-on-the-shipped-revision).
