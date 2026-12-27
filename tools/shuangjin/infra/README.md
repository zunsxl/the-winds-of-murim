# Shuangjin infrastructure

Bridges, banks, paving, walls, works and boats for the two-crossing city. Everything is generated from [`city.json`](../../../ArtSource/Shuangjin/Crossings/city.json) and the Study 02 dimensions in the [architecture guide](../../../docs/atlas/cities/shuangjin/architecture.md).

```
python tools/shuangjin/infra/build.py [bridges banks streets walls works boats]      meshes to Saved/infra_cache, placement tables
python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/export.py --export all [--shots name,name]
python tools/shuangjin/infra/check.py                                                clearances against the drawing
python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/stair_check.py --fbx
python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/audit.py court estuary walk streets
```

`audit.py` looks for faces seen from behind, which the engine does not draw, and proves the court stays hidden from the bridge. `views.py` names the review cameras. Previews draw front faces only, as the engine does.

The [construction limits](../../../docs/city-life-contract.md#construction-and-integration-dec-133) apply to the finished walking surfaces. Run `stair_check.py` after export to measure the two sides of each tread on the reloaded meshes, check their collision setting and confirm the five level rests at the waterfront. It tests terrain intrusion at nine points across each tread and checks that the street footings reach the cut on both sides. The four shared flights of the headland climb are built once at the wider street width. Rebuild paving without `INFRA_CELLS=reuse` after changing the survey. The turn out of the gallery in `turn.py` is fitted to the joints around it and stops the build if they move.

The `court` audit checks 432 floor positions from both the bridge crown and landing at two eye heights. It also traces rays through the paired openings from the centre of the yard against the walls, building masses and surveyed terrain. Independent captures facing the signal at dawn, in rain and at night are still required to judge whether the water reads in SJ-03.

## Rules for edges and ends

- **Two ways that part at different levels** get a low wall on the parting line ([`survey/forks.py`](../survey/forks.py), [`forks.py`](forks.py)). The ground keeps to the way on each side, the terrain is cut under the wall and the slabs are sawn along it. `test_forks.py` measures every corner of the plan and fails for a drop that has no wall. After a change to `FORKS`, rebuild the terrain tiles it touches.
- **Paving without a kerb of its own** ends in edging stones where it meets soil. A steep bank behind a kerb stays bare earth for the planting. No single stones lie on it.
- **A wall that runs down** faster than its lane goes down in level courses and ends on a stone in the ground. No coping lies on a slope steeper than 14 %.
- **Grit stays under the soil.** Where a way without a kerb ends at soil, the bed ends 3 cm inside the paving, under the lip of the terrain (`rim_cells` in [`streets.py`](streets.py)). `check.py` measures it on the exported terrain, so run the check after the terrain export.

## Deviations from the documents

| Where | Document | Built | Reason |
|---|---|---|---|
| Slip screen, north | Continuous +15 m screen | Round opening, 2.2 m clear, centre E276.44 / S252.90, sill +10.9 m, head +13.1 m, with a stone ring and tiled hood | Retains the separate view towards the estuary approved on 25 December 2026. |
| Court and slip screen, south | Water on the right when facing the signal from E291 / S259 (SJ-03) | A 1 m opening at E277.35, sill +10.76 m and head +11.75 m, aligned with a 1.28 m opening at E271.8, sill +10.44 m and head +11.90 m | Angled returns on the south jambs screen the yard from the bridge. The tiled wall heads continue above the lintels. |
| Slip screen, bank wall, sling and tile lanes | Tops at +15, +11 and +13 m | Heads step below those levels | Study 02 asks for a stepped edge with no fortress face. |
| West walk | 3.4 m clear in the survey, +14 m roof limit | 3.2 m clear over the 3 m walk, ridge +13.99 m, roof pitch 15° | Rafters, tiles and ridge take the rest of the 4 m. 3.4 m would need a pitch near 8°, too flat for tile. Cambered beams at the rafter level replace the ties that hung at 2.56 m. |
| Bank walk, gallery turn | A gate at E274 / S259, no form given | One tiled beam at S261.78 between the slip screen and the court wall, 2.7 m clear, no post in the 4 m way | On the way back from the yard the walk continues out of sight. The beam gives the turn a shape without lamps. The stones run round the corner as one worn band. |
| North crossing | Three masonry spans on the elevation sheet | Masonry piers with a timber cart deck | Build brief. Openings, clear deck and navigation box follow the sheet. |
| Orchard rill | A continuous channel in the survey | Open for about 145 m, in a covered culvert under lanes and where the bank rises above the water | Water cannot climb the graded banks. |
| South arch | 20 rises up and 12 down at 20 cm | Two flights of 12 up and two of 7 down, with 0.45 m and 0.833 m goings | Keeps the original seats, rests and level 8 m crown while limiting each rise to 18 cm. |
| Teahouse water stair | 50 rises from E252 to E271 | 56 rises on 0.26 m goings from E250.44 to E271 with four level 1.5 m rests | Extends the lower platform toward the water so the road above stays put. The pier and its skiff mooring follow the platform. |
| East quay pier | Descent from E208.6 | A timber apron to E213.5 and 14 rises to the stage at E217.42 | Keeps the lower treads and mooring clear of the bank at S263. |
