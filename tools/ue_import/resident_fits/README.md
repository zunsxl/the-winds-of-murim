# Repairs for one person

Each `rNN.py` holds the game's repairs for one resident. The delivered models and maps stay as they are. The importer compiles the repairs into the shared surfaces, and every instance picks its own case through the scalar `Fit`.

```python
OWN = {'Cook': dict(HandLeast=.62)}          # {slot without M_SJ2_: values}, laid over those in import_residents.py
FIT = {'Hemp': dict(move='...', paint='...', bend='...')}      # {slot: {stage: HLSL}}
```

`LIDS = {'Dyer_Face': dict(eye=..., upper=..., ...)}` adds the closed lids of [lids.py](lids.py) with that person's numbers.

| Stage | Surfaces | Changes | May read |
|---|---|---|---|
| `move` | Cloth and body | `float3 o`, cm along the axes of the standing mesh: +X is the person's left, +Y forward, +Z up | `Rest`, `Main`, `Detail` |
| `mask` | Body, face | `float3 m`: skin, eye, hair | `Rest`, `Main`, `D`, `W` (raw cloth classes) |
| `paint` | Cloth and body | `float3 c`, linear colour, and `float r`, roughness | `Rest`, `Main`, `Detail`, `Msk`, `W`, `Level`, `Depth`, `Shut` |
| `bend` | Cloth and body | `float3 n`, tangent normal | as `paint`, and `Side`, `Ahead`, `Up` |
| `cut` | Hair | `float a`, coverage | `Rest`, `Main`, `Depth` |

`Rest` is the vertex in the bind pose, in cm and before any animation or `move`. `Main` and `Detail` are both UV sets as imported. `Msk` is skin, eye, hair after repairs and `W` the weight of hemp, silk, leather and quilt. `Level` is the detail level shown. `Depth` is the distance to the camera in cm. `Shut` runs from 0 to 1 as the lids close, and stays 0 on cloth. `Side`, `Ahead` and `Up` are the axes of `move` in tangent space, so `n = normalize(lerp(n, Side * d.x + Ahead * d.y + Up * d.z, weight))` points a normal along `d` on every chart. No `return`. A repair must fade out at its rim and hold on all three meshes. Moves assume the present stance.

`python -B tools/ue_import/check_fits.py [NN]` compiles them in a second without Unreal. After a change run `python -B tools/ue_import/import_residents.py import --ids NN --masters Body Tile Lock`, naming the surfaces that the change touches.

## Load and tools set aside

[aside.json](aside.json) says for each person which vertices are the load, the tool in the left hand and the one in the right. [aside.py](aside.py) turns it into a vertex node of `Tile` and `Card`. The custom primitive data slot `Aside` (3) picks the person: **the resident's number folds that person's things onto one point inside the body, and 0 leaves the surface exactly as it was.** No other surface may read the slot. Meshes and instances are not touched.

`python tools/dcc/resident_moves/things_surface.py` writes the file from [things.json](../../dcc/resident_moves/things.json) and proves it on all three detail levels: no thing stays behind, no cloth goes, no triangle is torn. Then run `python -B tools/ue_import/import_residents.py surfaces --masters Tile Card`, and `python -B tools/dcc/resident_moves/things_meshes.py` for the same things as meshes of their own. `import_residents.py verify` reads the nodes back.

## Resting on a seat

A vertex node of every surface but the eyes, the tear line and the mouth. While somebody sits or lies, each vertex that hangs below the top of the seat or bed and over its footprint is raised to between 0.2 and 1 mm above it. The deeper it hung, the lower it lies, so coat, skirt and skin keep their order. It is the rule of [settle.py](../../dcc/resident_moves/settle.py), which puts them all on one plane. Primitive data slots, in world cm and degrees: 4 height (0 without a seat), 5 and 6 middle, 7 and 8 half sizes along its own axes, 9 yaw. After a change to this node build all five: `python -B tools/ue_import/import_residents.py surfaces --masters Body Tile Card Lock Strand`.

## Legs under a closed skirt

[legs.json](legs.json) holds the eight people in [slim.py](../../dcc/resident_moves/slim.py) whose long skirt hides the legs. In `Tile`, their trousers go in along the normal of the cloth by up to 85 % of the distance from the middle of the leg, full from a hand's width above the hem to the middle of the thigh, so that they do not come through the skirt in a crouch. Primitive data slot 10 is the strength: **0 in the approved stance and walk, which leaves the surface exactly as it was**, and 1 while any other move plays. Slot 11 is the resident's number and never changes, because the surface is shared and the trouser charts are the same on several people. `things_surface.py` writes the file and proves on all three detail levels that no corner of a skirt, coat, boot or thing moves, that no seam opens and that every corner goes where slim.py puts it. Bare skin ends below the hem on all eight, so `Body` has no such rule.

## Steps along the line of sight

The last vertex node of all eight surfaces. While a move plays, every point goes back from the camera by its own number of steps of 4.5 cm, or one step towards it. That never moves it on the screen and only changes what stands in front of what: aprons stay before coats, coats before legs, and hands before clothes. The levels come from [under.py](../../dcc/resident_moves/under.py). Slot 10 is the strength here as well, slot 11 tells whose levels.

Vertex colours were no place for the levels, because all four channels hold the dyes and their wear. [steps.py](../../dcc/resident_moves/steps.py) writes them into the texture `T_SJ2_Steps` instead, a perfect hash by resident and place in the bind pose, which the vertex shader reads. Nothing is kept per mesh, instance or person in the game, face shapes do not disturb it, and it does not matter in which order a cooked build keeps its vertices. Whatever has no number in slot 11, such as a bowl or an own thing in the hand, takes one step towards the camera like the hands.

Layers that stand apart would throw shadows beside themselves: a patch in front of a coat that has stepped back, a sash on a skirt. So each entry also holds the gap to the deepest clothes within 15 cm, and where shadows are drawn a point goes back by its level and that gap. It cannot go along the light instead, because virtual shadow maps draw all lights in one pass and no vertex knows which one it is drawn for.

After new levels run `python tools/dcc/resident_moves/under.py` and `python tools/dcc/resident_moves/steps.py`, both with the previewer's Python. The surfaces need no rebuild, because the length of a step and the sizes of the tables are in the texture. `steps.py verify` reads all 72 saved meshes back from Unreal and looks every drawn point up. `things_proof.py depth` measures in Unreal that every pixel goes as far as it should. A changed mesh fails `test_steps.py`.

## Cloth joints

Whoever has a design in `Staging/Characters/Residents/Cloth` gets more joints below the waist ([CLOTH.md](../../dcc/resident_moves/CLOTH.md)). Each hangs on a delivered joint and takes over a share of what that one carried. **At rest every point is where it was delivered, in every pose**, so the delivered `Idle` and `Walk`, the rules and the tables above stay as they are. Only the other moves have tracks for these joints.

The delivered FBX files stay untouched. [cloth_rig.py](../../dcc/resident_moves/cloth_rig.py) copies them to `Saved/ResidentMoves/rigged` byte for byte, except for the new joints and the weights of the points that the design names, and `import_residents.py` takes those copies. It replaces the mesh and its skeleton only. Clips, instances and things of the same folder stay. These people have up to eight joints a point and keep the weights in 16 bits: with the usual 8 a skirt was up to 3.4 mm off.

After a new design and newly solved clips, one command makes the files, imports meshes and clips, reads both back, bends the meshes in Unreal and beside it, and compares pictures of stance and Walk with the delivered ones:

```
python -B tools/dcc/resident_moves/cloth_build.py
```

The pictures to compare with come from the bodies as delivered: `things_proof.py shoot delivered --states stance stance2 walk0 walk1 walk2 walk3`, run on a checkout from before the cloth joints.
