# Shuangjin building library

`tools/shuangjin/arch/` holds the roof and joinery kit every Shuangjin building is made from. Signatures here are stable: arguments may be added with defaults, never renamed.

- Every function takes a `Mesh` first and local metres in the Blender frame (x east, y **north**, z up).
- Nothing imports `bpy`. Build a `Mesh` in plain Python (fast, parallel), then export it inside Blender.
- Vertex colour is painted by the kit (R grime, G wear, B moss, A shelter). `weather.finish()` completes it for a whole building.
- `side` names are `"N" "S" "E" "W"`: Blender +y, −y, +x, −x.

```python
from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.arch import roofs, joinery as jn, weather
```

## Roofs · `roofs.py`

### `Roof(x0, x1, y0, y1, z, form="gable", axis="x", over=0.9, pitch=30, curve=0.34, ...)`

`x0..y1` is the rectangle of the outer wall faces, anywhere in the local frame. `z` is the top of the wall plate, where the rafters rest. `axis` is the ridge direction. `hip` and `halfhip` need the ridge along the longer side.

| Argument | Meaning |
|---|---|
| `form` | `"gable"`, `"hip"`, `"halfhip"` (xieshan) |
| `over` | overhang in metres, one number or `{"N":..,"S":..,"E":..,"W":..}` |
| `pitch`, `curve` | mean pitch in degrees, concavity 0–0.5 (0.34: about 21° at the eave and 38° at the ridge for a mean of 30°) |
| `lift`, `sag` | corner upturn and ridge sag in metres |
| `gable_in` | half-hip only: distance from the side eave line to the upper gable |
| `row`, `course` | tile row spacing 0.32 and course exposure 0.40 |
| `age`, `moss` | 0–1, slipped and replaced tiles, growth |
| `exposed` | `True`: rafters and purlins run the whole slope, for rooms open to the roof. `False`: only the eaves show them |
| `tiers` | 1 round rafters, 2 adds square flying rafters (civic, landmark) |
| `ridge_kind` | `"cap"` `"curl"` `"owl"`, in rising grandeur. `ridge_h` sets its height |
| `verge` | `{side: "board"｜"plaster"｜"flush"}` for gable ends. Default from the overhang: board ≥ 0.3 m, plaster 0.05–0.3, flush below |
| `seed` | any hashable |

```python
roof = roofs.Roof(-5, 5, -6, 6, 7.6, form="halfhip", axis="y", over=1.1, pitch=31, lift=0.3, tiers=2, ridge_kind="owl")
roof.build(m)                      # tiles, eave discs, ridges, soffit, rafters, purlins, boards, hulls
roof.under(x, y)                   # underside of the rafters: carry walls up to this. Scalars or arrays
roof.top(x, y)                     # upper face of the boarding (tiles stand about 0.1 above)
roof.wall_top("E")                 # wall plate height on that side, midway. Equals z when all overhangs are equal
roof.ridge_z, roof.eave_z          # top of the ridge, tile lip at mid eave
roof.gables                        # [{"side","at","a0","a1"}]: planes that need an infill wall (see jn.gable_infill)
roof.eave_line("S")                # polyline of the tile lip, for lanterns, chains and gutters
```

### `Skirt(x0, x1, y0, y1, z, sides="S", depth=1.2, ...)`

Pent roof or waist eave leaning on a wall rectangle. `z` is where its tiles meet the wall. `sides` is any of `N S E W`, adjacent sides mitre with a hip at the shared corner. `depth` is wall face to lip, one value. `extend={"W":0.0}` lengthens or shortens a free end, `hip_ends=True` returns a free end round the corner instead of stopping with a verge.

```python
roofs.Skirt(-6, 6, -6, 6, 4.1, sides="NSEW", depth=1.4, pitch=23, lift=.2, tiers=2).build(m)
```

Same queries: `.under(x, y)`, `.top(x, y)`, `.eave_line(side)`, `.eave_z`. `carry=True` also adds a wall ledger and an outer purlin for posts or corbels to hold.

## Joinery · `joinery.py`

Angles are `yaw` degrees counter-clockwise in Blender. A part at `yaw=0` faces **south** (−y): that is its outside.

| Function | Notes |
|---|---|
| `column(m, x, y, z0, z1, r=.16, shoe="drum", mat="Timber_Dark")` | round, entasis, stone shoe `drum` `square` `None`. Adds a hull |
| `post(m, x, y, z0, z1, s=.22, yaw=0, shoe="square")` | square chamfered post |
| `beam(m, p0, p1, w=.2, h=.28, tenon=0, mat=...)` | tie beam. `tenon` projects the ends as stepped tongues with a peg |
| `bracket(m, x, y, z, yaw=0, level=1, scale=1)` → height | bracket set on a post head. `level=1` one block, cross arm, three bearing blocks. `level=2` two outward steps with slanting arms |
| `corbel(m, x, y, z, yaw=0, reach=.6, drop=.6, style="curved")` | brace from a wall or post, `z` its top. Styles `curved stepped strut` |
| `lattice(m, x, y, z, w, h, yaw=0, pattern="grid", paper=True, skirt=0)` | window or screen panel, `x, y, z` bottom centre. Patterns `grid bars steps diamond lantern ice`. `skirt` makes the lower part a timber panel. `sheet_tone=paper_tone(m)` gives every light of one window or door the same dirt and the same lit or vacant paper |
| `shutter(m, x, y, z, w, h, yaw=0, open=0, hinge="L")` | battened plank shutter, `open` degrees outward |
| `awning_sash(m, x, y, z, w, h, yaw=0, open=35, pattern=...)` | top-hung lattice propped with a stick |
| `balustrade(m, p0, p1, h=.95, pattern="bars")` | rail between two points at floor level. Adds a hull |
| `stair(m, x, y, z0, z1, yaw=0, w=2.0, going=.26, rise=.175, mat=..., closed=True)` → run | `x, y` is the middle of the foot. Climbs toward local +y. Ramp hull included |
| `stone_steps(m, x, y, z_top, z_foot, w, yaw=0, going=.32, rise=.17, cheeks=True)` → run | top nosing line at `x, y`, descends toward its outside |
| `wall(m, p0, p1, z0, z1, out="plaster", inn="plaster", thick=.2)` | infill between posts. Outside is on the **right** of p0→p1. `z1` may be a function `f(x, y)`. Faces `plaster damp planks worn lap brick stone` |
| `gable_infill(m, roof, gable, z0, ...)` | plaster or plank gable up to the rafters, with truss timbers |
| `counter(m, p0, p1, z=0, h=.95)` | sales counter with a worn slab |
| `cover(m, p0, p1, z0, z1, edges="LRTB")` | bevelled cover strips where a boarded panel meets post, beam or sill |
| `floor_boards(m, x0, x1, y0, y1, z, along="x")`, `floor_stone(...)` | top at `z`. Hull optional |
| `ceiling(m, x0, x1, y0, y1, z)` | boards, underside at `z` |
| `plinth(m, x0, x1, y0, y1, z1, z0, cap=True)` | coursed ashlar or rubble base |
| `vent(m, roof, x, y)`, `chimney(m, roof, x, y)` | smoke louvre, brick flue. Return the smoke point |

**Boards.** Most room lamps cast no shadow and light any face turned toward them, through walls. Boards are therefore faces in front of a closed sheet, with no edge between them, and doors and shutters have a core. `check.py` fails on a board edge that faces along an outer wall.

## Doors

Group `Doors`, origin at the hinge jamb at floor level, leaf along +x, both faces alike. `w` is one leaf in cm.

`SM_Door_Plank_{80,90,100,160}`, `SM_Door_Lattice_{80,90,100,120}`, `SM_Door_Shutter_{80,90,100}`, `SM_Door_Gate_{120,150}`, sliding (origin bottom centre) `SM_Door_Slide_{120,160,240}`. All are 2.50 m high: make the clear opening 2.52 m.

## Rooms · `Staging/Crossings/Placements/rooms_houses.json`

One entry per lot, all coordinates **lot-local metres: `[east, south, up]`** before the lot yaw, `up` above the finished ground floor. Place with `frame.lot_to_plan(lot, de, ds)`.

```
{"schemaVersion":1,"lots":[{
  "lot":"D4-12","family":"merchant","trade":"Brush shop","upkeep":"Daily Trade","frontage":"Timber Arcade",
  "floor":10.2,                                  metres above water, copied from city.json
  "rooms":[{
    "id":"D4-12_R1","storey":0,"floor":0.0,"ceiling":3.62,      lowest beam above this floor
    "rect":[e0,s0,e1,s1],                        clear rectangle between finished wall faces
    "purpose":"shop|store|kitchen|living|sleep|office|workshop|hall|porch|gallery|alcove|watch",   alcove: shallow front bay open to the room behind it
    "openings":[{"kind":"door|window|counter|open|stair","side":"N","at":[e,s],"width":1.7,"sill":0.9,"head":2.5,
                 "keepout":[e0,s0,e1,s1],"paper":true}],
    "runs":[{"side":"N","from":[e,s],"to":[e,s],"free":3.4}],   wall lengths clear of openings, up to free height
    "lit":true                                   takes daylight through an opening without paper
  }],
  "counters":[{"room":"..","from":[e,s],"to":[e,s],"top":0.95,"faces":"S"}],
  "workbays":[{"room":"..","rect":[e0,s0,e1,s1],"faces":"S"}],
  "hooks":[{"kind":"lantern|sign|rail|smoke","at":[e,s,up],"faces":"S"}],
  "stairs":[{"width":2,"foot":[e,s],"top":[e,s],"from":0,"to":4,"well":[e0,s0,e1,s1]}],   keep 1.2 m clear at both ends
  "hearths":[[e,s]],                             sooted corner for a stove or brazier, under the flue when there is one
  "steps":{"side":"S","rect":[e0,s0,e1,s1]}      entry steps outside or inside the front line, keep clear
}]}
```

## Working with the shells

```
python tools/shuangjin/arch/make_houses.py build [lots]     meshes and tables, about a minute, no Blender
python tools/shuangjin/arch/check.py                        clear doors, stairs, eaves limits, room heights
python tools/shuangjin/arch/shots.py soft <lots> <shot>...  quick numpy render on real plan positions
python tools/shuangjin/arch/make_houses.py export [lots]    FBX and manifest through the Blender queue
```

Use `geo.Fast` in place of `Mesh`. It is the same class with a vectorised `box`, ten times quicker, and writes a data-only `.sjc` file for later export.

Rebuild local caches from source when changing formats. Never rename or convert old caches. Run the complete house, landmark, infrastructure and nature builders before partial exports, then refresh dressing inputs and rebuild the dressing tables. The architecture export checks the new cache bytes against the house manifest. A format change can therefore require a full house export. Infrastructure and nature retain staged meshes absent from partial caches. Only after verifying the complete inventory, use `--export all --prune 1` on the infrastructure exporter or `--prune` on the nature exporter to retire obsolete meshes.
