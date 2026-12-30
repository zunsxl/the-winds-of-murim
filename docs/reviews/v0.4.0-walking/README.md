# Walking in Shuangjin

30 December 2026 · Windows editor · [Scope](../../specs/v0.4.0.md#acceptance-criteria) · [Reproduction commands](../../specs/v0.4.0-technical-spec.md#7-walking-to-a-destination)

**The porter reached every required destination without a reset.** The [runtime tests](../../../Source/MurimGameTests/Private/Tests/Runtime/MurimResidentTravelTests.cpp) load the saved city, including the detail level, the hero, all 24 residents and all 302 doors. Movement starts on request. The game assigns no daily routes.

## What the tests cover

The editor found 7,700,930 floor samples. A fresh bake reproduced the [13 route pages](../../../Content/Data/Footpaths/Index.json) with 18,491 points, 27,037 links and 4,284 names. Several names can refer to the same landing. The [census checks](../../../tools/shuangjin/navigation/test_footpaths.py) compare the pages with room plans, game tables, street lines, decks, door planes and stair runs.

| Required places | Coverage |
|---|---|
| Rooms and spaces | 1,067 distinct destinations in 213 lots on 343 storeys. D1 through D6 contain 19, 119, 307, 269, 226 and 127 respectively |
| Public routes | 98 streets, 9 squares, both bridge decks and 7 dry piers |
| Changes of level | 416 stair and entrance runs, with a check that the route between the ends goes up the flight |
| Shared passages | 302 doors and 63 transverse crossings on the six cart roads. The rest of the network clears the wheel tracks by a body radius |
| People and work | All 24 starting approaches, the rooms of all 373 recorded beds and indoor work assignments, and 28 outdoor workplaces |

- **T-ENG-70** sends the same person over every link in both directions using the public walk requests. The test advances doors and travel in quarter-second steps to cover 131,047 horizontal metres. It fails on six seconds without progress, a missed deadline, a skipped step, leaving the requested link, the wrong floor, moving before a door opens or a door that stays open. It also requests every alias at the place it names.
- **T-ENG-71** takes all 24 people out and back and follows consecutive long trips totalling 1,753 m through the six districts.
- **T-ENG-72 to T-ENG-74** exercise interruptions, the hero blocking a path, alternate routes, a crossing with both exits blocked, pause and restart. T-ENG-73 ticks the whole world at 20 Hz for the walk through the upper door to the tally room, including the pose and the return to the title.
- **T-CORE-44 and T-ENG-67 to T-ENG-69** cover route selection, walk clips and standing poses, shared door use and route file validation. The existing 32 pedestrian routes also passed after reloading the map.

## Entrances and visual review

Five entrances needed smaller rises. Seven stone flights now reach the queue porch, Customs House side and rear, Guildhall rear and Grand Teahouse rear. The staged mesh tests check visible rises, collision, tread width, wall projections and foliage. All 41 landmark doors passed the geometry sweep. Room-dressing checks covered 66 rooms in the five affected lots.

Independent readers inspected local editor views at Epic (2560 × 1440) and Low (1920 × 1080). Earlier readings led to wider alley steps, stone bedding, trimmed wall projections, removal of spouts and plants from the approaches, and relocation of two stored sails. **Both final readers withheld visual approval.** They saw a buried sill at the teahouse and hanging cloth in the loft path. Two measurements distinguish what the views suggest from where a person actually walks.

- The teahouse doors swing inward. A one-degree sweep of both exported leaves found no contact, even with the leaves lowered by 4 mm for the check.
- The loft turns around two hanging sails. The nearest route centre is 60 cm from the bounds of the rendered cloth. The resident has a 30 cm radius. The route test checks both panels, including the cloth above their collision bars.

The readers also flagged dark joints and apparent overhangs under steps, wall and paving seams, a column base, ivy, and details of the loft partition, ropes and stock. These views have no art sign-off. The [standing cast decision](../../decisions.md#character-direction) covers the earlier poses. On stairs the body follows the measured floor using the supplied walk cycle. There is no individual foot placement on each tread.

## Limits

This is editor automation. It covers pedestrian routes and requests, including long walks, with no packaged playtest or crowd routines. A person physically trapped between two occupied exits holds the passage until one clears.

The separate wide-load check (`python -B tools/shuangjin/engine/traversal.py --loaded`) still passes 37 of 39 routes. The same paving obstructions at `gallery-to-well-branch` and `D5-05_R2` are documented in the [working surfaces review](../shuangjin-working-surfaces/README.md#checks-on-the-shipped-revision).
