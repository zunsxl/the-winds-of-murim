# Cloth joints

The delivered rigs bind skirts, coats, aprons, mantles and belt things to pelvis, thighs, calves and spine. In a deep bend legs come through them, and no pose can cure that. On 30 December 2026 the owner allowed the models to change ("Change the models"). Each resident gets joints that shift what hangs, so that cloth lies outside legs, hands, seat and ground.

**Nothing approved changes.** A cloth joint is a child of one delivered joint and takes over part of what that joint carried. While all of them rest, every point is exactly where the delivered weights have it, in every pose. So the stance, `Idle` and `Walk` stay as they were, and only the everyday movements move the cloth.

## Joints

`cloth_000`, `cloth_001`, … after all delivered joints, at most 160 a person and 255 with the delivered ones. Rest rotation identity, armature space of [person.py](person.py), metres. The cloth is divided into about 80 cells. For every delivered joint that carries points of a cell there is one child. All children of a cell take the same shift in the world. Their tracks hold places only, the rotation is always identity.

## The design file

`Staging/Characters/Residents/Cloth/<NN>.npz`, written by [cloth_design.py](cloth_design.py):

| Array | Meaning |
|---|---|
| `joints`, `parents`, `cell`, `at` | name, delivered joint it hangs on, number of its cell, rest place |
| `<Part>_which` | numbers of the points of a part (order of person.py, detail level 0) that change their weights |
| `<Part>_ids`, `<Part>_w` | (k, 8) joints and weights. Numbers count the delivered joints first. For every delivered joint, its own share and those of its children sum to the delivered weight |

Points that no file names keep their weights. Detail levels 1 and 2 keep their own delivered weights and divide them over the cells of the nearest point on level 0.

## Clips

`clips.py` writes bodies to `Saved/ResidentMoves/clips_body`. [cloth_solve.py](cloth_solve.py) reads them, solves the cloth on the graphics card (NVIDIA Warp, `pip install warp-lang`) and writes `Saved/ResidentMoves/clips`, which is what `check.py` and the importer read. About one minute a person. [cloth_join.py](cloth_join.py) then leads the cloth of each clip into the pose with which the next one begins, and `check_chain.py` measures these hand-overs with the cloth:

```powershell
$v = "Saved/ResidentMoves/venv/Scripts/python.exe"
& $v -B tools/dcc/resident_moves/clips.py --ids 5
& $v -B tools/dcc/resident_moves/cloth_solve.py --ids 5 --watch        # tells how deep cloth lies in the body before and after
```

**Where cloth falls.** The solver pushes cloth out of the body, and on somebody who lies it also lets it sink onto the legs. Two lists in `cloth_solve.py` extend that. `PLEATED`: skirts that sink on level thighs too, while the legs swing onto the bed or off it. `STOOPS`: robes that also fall behind the thighs in a crouch. Without it the back of the robe of 12 stood out like a shelf, and one looked under it. Try both on a new person and keep what the checker and the eye prefer.

**At a meal** the hands go up to the bowl, but hips and legs stay as in `SitBare`. So `Eat` takes over that cloth at both ends, and seated cloth stays within 1 cm of its place all through the loop, because somebody can get up at any moment. `check_chain.py` compares only the shift of the cloth there, from every frame.

`cloth_build.py` brings rigs, clips and tables into Unreal in one go and then runs the checks and pictures. It does not run `under.py`. After a change to the ranks run `under.py` and `steps.py` first.
