# Reviewing the Twin-Ford Wharves

**D1 · 25 December 2026 UTC · Staged for review.** Run `20261224T204831Z-5241623cf` starts at `5241623cf` (v0.2.20). The nine passes cover the environment. Unreal import, runtime checks and visual acceptance are still open.

Compare the [city silhouette](../../docs/references/shuangjin/city_top_down.png) and [working quay](../../docs/references/shuangjin/d1.png) with the staged district. Use the [walking route and expansion path](handoff.md) for context. The [city ledger](CITY_PROGRESS.md) records what changed at each stop. The [art manifest](../ART_README.md) lists the Blender sources and export contracts.

## Six repeatable views

Use the same camera on both revisions. Positions and targets are Unreal world coordinates in centimetres. Aim at the target with zero roll and a 36 mm sensor width. These settings come from the Blender studies. The first two views were used during construction, so revisit them with the final roofs and fleet in place.

| Stop | Camera XYZ | Look at XYZ | Lens and light | What to look for |
|---|---|---|---|---|
| Offshore | −24700, −11600, 5650 | −13400, −17200, 550 | 25 mm, dawn | Find the break in the roofs at the slipway and the water between the traders at berths 001–012. |
| Second freight pier | −18421, −14449, 1100 | −15581, −12530, 704 | 32 mm, day | Follow the hoist down to the spare rail. Check that the open frames of `Stocks_Hull` remain visible. |
| Rib Walk | −14431, −15947, 360 | −12670, −16886, 504 | 26 mm, day | Look through the net loft at `CONN_D1_134`. Walk both aisles past the repair boat. |
| Ferry Row | −17127, −6004, 632 | −15132, −8270, 915 | 37 mm, dawn | Compare the plaster gable, vented hip and tall gallery. Check the view back toward the stair. |
| Arrival on foot | −15195, 1173, 354 | −15320, −66, 577 | 24 mm, day | Pass under the sail at `CONN_D1_001`. Turn beside stall 022 and enter `BLD_D1_030`. |
| Arrival from above | −16414, 1762, 1643 | −15118, −336, 361 | 31 mm, day | Check the bell, the original arcade and the open strip of paving through the gateway. |

## Offline checks

From the repository root with Git LFS assets and the project Python dependencies available, run the following checks. Use a fresh output folder for the assembly plan.

```powershell
python -B tools/city/build_layout.py --check
python -B tools/city/build_layout.py --check-sources
python -B tools/ue_import/assemble_shuangjin.py --plan Saved/WharfReview/Saved
python -B -m pytest -q tools/city
$d1 = Get-ChildItem tools/art/test_shuangjin_*.py | Where-Object Name -Match '^test_shuangjin_(wharf_|d1_|keel_lane|shipyard|west_foundation)'
python -B -m pytest -q $d1.FullName
python -B -m unittest discover -s tools/terrain
python -B -m unittest discover -s quality-gates/tests
python -B quality-gates/run_gates.py art-quality --spec docs/specs/v0.2.16-technical-spec.md
```

The final plan has 20,196 placements, 1,090 designs, 5,210 plant and rock sites, 582 covers, 485 doors and 84 berths. Its semantic SHA-256 is `e500d94d868c1bba21daff71ab1d9e6ec3af4d6f96cdc904171427d88cdc9145`. Repeating the final build produced the same plan. The layout and source checks passed. All 13 layout review flags are in D2 or D6.

The D1 and wharf tests passed (96), as did the city (64), terrain (49) and quality-gate (64) suites. Art lint passed for 63 changed FBXs and five terrain maps. All eight art-quality checks passed.

The full Shuangjin art suite had **454 passed, 13 skipped and 8 failed**. All eight failures also occurred on the starting revision. Keep these findings visible when reviewing the branch.

| Area | Findings to reconcile |
|---|---|
| D2 · 2 | The boatshed piling test sees −270 cm against an expected −225 cm. The roof test reports 38.65 cm of overlap between buildings 054 and 100. |
| D5 · 5 | Four checks disagree with subzone or district counts and stall membership. The fifth compares non-D5 heights with `8347dfbb0`. It reports 9,352 differing D1 cells, up from 3,799 at the start. Comparing directly with `5241623cf` shows 5,644 changed height cells, all in D1 and none in D2–D6. |
| D6 · 1 | The crest test expects a different error message when it supplies an unassigned trade model. |

## Before accepting D1

1. Import the changed assets and regenerate the district in Unreal. Build and run the city validator and runtime tests. Check both freight platforms, the quay edge, gallery jumps, new doors and the gate with player collision enabled.
2. Walk in rain and at dusk. Check the two loft drains and dry edges, swinging cloth and mooring lines, inside exposure and light spill. Watch for daylight beneath structures and for branches cutting through eaves.
3. Check frame time and collision cost on the tall galleries and from the high city camera. Compare both directions along each route. Record the result in the ledger before extending the water stair toward Tally Lane.
