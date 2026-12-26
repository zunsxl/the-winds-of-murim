# Landmarks

The eight landmark footprints of Shuangjin, one module each: `den` D1-01, `warehouse` D2-01, `customs` D3-01, `guildhall` D3-02, `teahouse` D4-01, `hall` D4-02, `shrine` D6-01, `tower` D6-02. Roofs and joinery come from [the shared library](../LIBRARY.md). `kit.py` adds what only landmarks need.

```
python -m tools.shuangjin.arch.landmarks.build [names]     meshes to Saved/Landmarks/cache, all placement tables
python -m tools.shuangjin.arch.landmarks.check [names]     walks a 0.34 m capsule through the collision hulls
python tools/shuangjin/common/dcc.py blender tools/shuangjin/arch/landmarks/dcc_job.py export|culls|review [names]
python -m tools.shuangjin.arch.landmarks.check_stairs      measures the treads in the exported FBX files
python -m tools.shuangjin.arch.landmarks.solidity [names]  finds visible walls, screens and fittings without collision
python -m tools.shuangjin.arch.landmarks.stairways [names]  widest way on and off every timber flight, --staged likewise
python -m tools.shuangjin.arch.landmarks.doorways [names]  sweeps every door leaf in memory, --staged for the exported files
```

Omit names to rebuild all eight landmarks. A named build also fills any missing `.sjc` caches before writing the five placement tables. On a fresh checkout the first named build generates all eight caches. Later named builds reuse the other cached landmarks.

Export after every build. The tables are written by `build`, the FBX files and the manifest by `export`, so stopping between the two leaves them out of step.

For a partial export, add `--only=SM_Name,SM_Other` to the export command. Include every changed mesh. The stair check measures 12 timber flights and 12 stone or platform approaches against the 18 cm limit. For timber flights it also checks the boards and paving at each landing. The den's exterior stair starts at the surveyed quay height.

On the warehouse and customs house freight stairs, the check also tests the centre 1.8 m of every tread for overhead obstructions up to 3.2 m. It reads the rendered quads in the shell, interior, roof and fixtures so that a brace without collision still counts. Headers and trimmers support the cut beams outside this clearance.

The den's eight hanging cords use the same 3.2 m rail height as the repair room and loft. Regenerate their dressing when the rails move.

## Where the build departs from the drawing

Written dimensions are in [architecture.md](../../../../docs/atlas/cities/shuangjin/architecture.md).

| Place | Drawing | Built | Why |
|---|---|---|---|
| Martial Hall, veranda | Six 4 m bays, which puts a column on the centre line | The middle column is a short carved pendant on a deep double beam, tip 2.33 m above the veranda floor | A standing column would block the 2.4 m door, the steps and the view out along S259. All other columns are where the bays put them. |
| Martial Hall, front beam | 3.4 m clear inside, no figure given for the veranda edge | Soffit at 2.32 m above the veranda floor, 8 m wide, no collision | **To resolve later.** It carries the roof over the open middle bays, but is low for a tall figure or a raised staff. Raise it by making the beam shallower. |
| Teahouse, south eaves | Survey allows 0.25 m over the public way | Up to 1.5 m | Shelter over the guest door and the tea court. The lowest edge is well above head height. The eave is cut away where the tea gallery meets the wall. |
| Teahouse, third floor | 3.2 m clear room height | Clear in the room, about 2 m under the beam along the outer walls | The floor sits under the main eave. Doors and the walking line keep full height. |
| Den, outside stair | 2 m primary stair | 1.5 m wide, 26 rises of 17.36 cm | It serves only the loft and leaves the gap to D1-09 open. The south and west entrances each rise from the quay in three 17.1 cm steps. |
| Customs House, stair | One flight along the north wall | Seven risers north from a 2 m passage, a 2 × 2 m landing, then seventeen east. All 2 m clear. The strong room and its door stand 1.45 m further south | The bay is 7.5 m long. A straight flight of 24 left 0.3 m between its foot and the west wall. |
| Signal Tower, landing | Loaded passage | 2.0 m of headroom under the half-landing on the terrace, routes 0.95 m wide | The braced frame fixes both. One person passes with a load up to 1.9 m tall. |
| Signal Tower, stairs | 2 m primary stair | 1.8 m in the store, 1.55 m on the timber stage | The keeper uses 22 rises in the store and two flights of 13 around the open fire chamber. |
| Warehouse, upper south door | Hoist door | A 2.8 × 1.78 m landing projects above the cart lane. | Braced cantilevers leave the lane clear. Side rails and a removable rope guard protect the loading edge. |

The Martial Hall's daylight (review 1, SJ-04) comes from four 3.1 m clerestory openings on the east, sill 2.12 m, barred openings above the west peg rails and slatted gables. No written dimension changed.

## Rules learned here

- Unreal culls back faces. `culls` casts rays from every room and from outside and lists back faces a player would meet. A few hits in 100,000 are rays grazing a joint. A cluster is a fault.
- A two-tier `Skirt` runs its flying rafter as one straight timber. On a deep concave roof it rises through the tiles, so `teahouse.RingRoof` stops it at 1.4 m.
- Put a lamp's light below its shade (`kit.lantern` returns the point). Inside the paper it lights nothing.
- Sweep a leaf through its whole travel before placing it. `doorways` measures the gap to every wall, post and frame, the way through for a loaded porter and how far a closed sliding leaf laps its opening. It counts render triangles, so a screen without collision still shows.
- A sliding leaf is wider and taller than its opening. One cut to the exact width shows the room at both jambs and over its head.
- `L.door` picks the `_L` leaf for a door that slides towards +x, so the handles always lead the closing edge.
- Let skirtings into the floor. A beam centred at .12 with a height of .16 hovers 4 cm up.
- Cut an opening for a pair of swung doors with the `leaf` fill (`leafback` if it opens the other way from the wall as drawn) and give `L.door` the wall thickness. The leaves then hang on the inner face, the cut is 5 cm wider on each side and stops close the gap. Leaves turned in the middle of a wall dig into both jambs.
- Keep thresholds flush under a leaf, or hang the leaf above them as at the shrine.
- Every fitting taller than a step needs a hull. `solidity` also catches screens whose hull was lost because one sash stands open.
