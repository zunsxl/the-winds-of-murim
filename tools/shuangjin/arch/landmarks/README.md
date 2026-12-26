# Landmarks

The eight landmark footprints of Shuangjin, one module each: `den` D1-01, `warehouse` D2-01, `customs` D3-01, `guildhall` D3-02, `teahouse` D4-01, `hall` D4-02, `shrine` D6-01, `tower` D6-02. Roofs and joinery come from [the shared library](../LIBRARY.md). `kit.py` adds what only landmarks need.

```
python -m tools.shuangjin.arch.landmarks.build [names]     meshes to Saved/Landmarks/cache, all placement tables
python -m tools.shuangjin.arch.landmarks.check [names]     walks a 0.34 m capsule through the collision hulls
python tools/shuangjin/common/dcc.py blender tools/shuangjin/arch/landmarks/dcc_job.py export|culls|review [names]
```

Export after every build. The tables are written by `build`, the FBX files and the manifest by `export`, so stopping between the two leaves them out of step.

## Where the build departs from the drawing

Written dimensions are in [architecture.md](../../../../docs/cities/shuangjin/architecture.md).

| Place | Drawing | Built | Why |
|---|---|---|---|
| Martial Hall, veranda | Six 4 m bays, which puts a column on the centre line | The middle column is a short carved pendant on a deep double beam, tip 2.33 m above the veranda floor | A standing column would block the 2.4 m door, the steps and the view out along S259. All other columns are where the bays put them. |
| Martial Hall, front beam | 3.4 m clear inside, no figure given for the veranda edge | Soffit at 2.32 m above the veranda floor, 8 m wide, no collision | **To resolve later.** It carries the roof over the open middle bays, but is low for a tall figure or a raised staff. Raise it by making the beam shallower. |
| Teahouse, south eaves | Survey allows 0.25 m over the public way | Up to 1.5 m | Shelter over the guest door and the tea court. The lowest edge is well above head height. The eave is cut away where the tea gallery meets the wall. |
| Teahouse, third floor | 3.2 m clear room height | Clear in the room, about 2 m under the beam along the outer walls | The floor sits under the main eave. Doors and the walking line keep full height. |
| Den, outside stair | 2 m primary stair | 1.5 m wide, 0.20 m rises | It serves only the loft, and must not close the 2.5 m gap to D1-09. |
| Signal Tower, stairs | 2 m primary stair | 1.8 m in the store, 1.55 m on the timber stage | The 10 m base cannot hold wider flights and still leave the fire chamber open to the sky. |
| Warehouse, upper south door | | Opens on to air | It is the hoist door. `check.py` always reports it as blocked. |

The Martial Hall's daylight (review 1, SJ-04) comes from four 3.1 m clerestory openings on the east, sill 2.12 m, barred openings above the west peg rails and slatted gables. No written dimension changed.

## Rules learned here

- Unreal culls back faces. `culls` casts rays from every room and from outside and lists back faces a player would meet. A few hits in 100,000 are rays grazing a joint. A cluster is a fault.
- A two-tier `Skirt` runs its flying rafter as one straight timber. On a deep concave roof it rises through the tiles, so `teahouse.RingRoof` stops it at 1.4 m.
- Put a lamp's light below its shade (`kit.lantern` returns the point). Inside the paper it lights nothing.
