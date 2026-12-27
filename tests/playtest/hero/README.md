# Hero playtests · PT-36 to PT-51

Scripts that walk Hua Yan through `L_ShuangjinCrossings` with the player's own controls and check every v0.3.0 row of the [movement](../../../docs/movement-baseline.md#checks) and [camera](../../../docs/camera-baseline.md#checks) baselines. The [technical spec](../../../docs/specs/v0.3.0-technical-spec.md#test-plan) lists what each number proves.

## On a new machine

You need the checkout with its Git LFS files, Python 3.12 with NumPy and Pillow, Unreal 5.8 and Visual Studio 2022. `.env.local` in the repository root needs `UE_ROOT`, `UE_EDITOR_CMD` and `TWOM_UE_DDC_DIR`. The packaged run also needs `UE_UAT`.

Run everything from the repository root in PowerShell.

```powershell
git lfs pull
python -m pip install numpy pillow
python tools/shuangjin/engine/build_cpp.py
python -m unittest tools.hero.test_rules tools.hero.test_playtest
python tools/hero/playtest.py PT-36 --fps 30
```

The last line is a trial. It should end with a table and the name of a report. A failed check is a result. `never opened the city` or only `BLOCKED` rows mean the setup is wrong.

Exit code 0 means that everything passed, 1 that something failed, was blocked or was reported by the game, and 2 that nothing was played because the build is missing or older than the source. Until Hua Yan's mesh and clips are imported, every foot contact and step rate is `BLOCKED`.

## The full sweep

```powershell
python tools/hero/playtest.py --zip
```

This plays every script at 1/30, 1/60 and 1/120 s, with the pictures of PT-51 on both presets, and packs `Saved/HeroPlaytest/editor.zip`. Send that file back. It holds the game's own output, which names folders of the machine, so do not commit or publish it.

- **Interrupted?** Run the same command again. It keeps every finished script of the same build and goes on from there. A new build, a changed script or changed content plays again.
- **A script crashed the game?** It is named and left out, and the ones after it still run. Run the same command again to retry it.
- **Only a part?** Give the start of one or more names, and time steps if you like: `python tools/hero/playtest.py PT-39-routes PT-41 --fps 30 120`
- **Play finished scripts again:** add `--again`.
- **Judge the saved logs again after a rule changed:** `python tools/hero/playtest.py --judge-only --zip`. Add names and `--fps` as for a run. It starts no game and needs no build. Logs of a script whose steps have changed since are `BLOCKED` and have to be played again.

## In the package

```powershell
python tools/shuangjin/engine/run.py inspect
python tools/shuangjin/engine/package.py build
python tools/hero/playtest.py --packaged --zip
```

Close every Unreal editor first. The results go to `Saved/HeroPlaytest/packaged` and `packaged.zip`.

## What is in the results

| Path | Content |
|---|---|
| `report-all.md` | The table, then every failure with its first failing frame, numbers and owner |
| `results-all.json` | The same for a program, with the hashes of source, modules and content |
| `30`, `60`, `120` | One log per run at that time step, and the pictures |
| `logs` | What the game printed |
| `progress.json` | What is finished |

**PASS** and **FAIL** follow the baselines' own limits. **BLOCKED** means the evidence is missing, and it is never a pass. **RECORDED** has no limit at v0.3.0. **REVIEW** needs a person to look at the pictures. Evade, deflect, guard and lock-on are deferred to combat in v0.6.0 and listed at the end of the report.

## Set-up faults and pictures

- **Placement.** She is only put down on paving or a floor. A second later she must stand within 50 cm of the spot and not on a prop. Otherwise the game reports `set-up fault` with the position, and every log from that spot is `BLOCKED`. The unit tests check each spot against the placement tables before anything runs. Obstacle, furniture and corner tests start from `tools/hero/spots.json`, whose floors and body room were measured on the city's real collision.
- **Waiting.** PT-48 and PT-51 walk through their scene once, wait until every shader, texture and mesh is built, and only then take the pictures. The limit is 30 minutes for each wait, for the first run on a new machine. A picture taken while something was still being built is `BLOCKED` with `NOT READY` and the number left.
- **6 m.** In play the view stops at 4 m × 1.25 = 5 m, or 5.06 m with the side offset. `5m-sprint-widest-in-play` shows that. The action check asks for 6 m, so `6m-test-distance` moves the resting distance for the test alone. The camera's own 6 m limit, wall probes and fades still apply. Logs, records and the report mark it, and no other rule accepts such a log.
- **Direction.** PT-36 also compares the drawn pelvis and feet with the logged facing, standing and at each gait. The pelvis has to agree within 5 degrees and the two feet together within 10. A foot counts only while it is held on the ground, and left and right weigh the same. A foot that stands upright on its toes has no direction seen from above. Such frames are left out and counted, and more than 5% of them is `BLOCKED`. Both limits are ours, not the baseline's.

## How some rules are read

- **Snagging at the start.** Every walk of a log counts from the start time of its gait plus 0.1 s, whether or not she got up to speed. Lines over obstacles leave her 90 cm before she touches anything, which is what a jog covers in that time. Where the hall's sill and the quay stair have no room for 60 degrees at 60 cm off centre, the widest offset that fits is used and named in the result.
- **Doors.** PT-41 also judges its walks for snags, in through the door and out again, so a stop in the doorway fails (F-07). The view turns round inside while she stands.
- **Snagging after a stair or sill.** The set speed jumps up at once there. She gets one gait change of 0.30 s to follow, along a straight line, and nothing more. A fall in her own speed counts from its first frame, also during that time.
- **Water.** AC-007 asks for safe ground, standing, under control. She has to stand on level ground within 1 s of touching the water, 1.5 m or more from any edge and within 12 m of where she fell, and the held key then has to lead her inland.
- **Jump windows.** The press and the landing are only known to a frame, so within one frame of the limit either answer is right. Whether a window ends where it should is decided at 1/120 s, where a press 0.05 s or more outside must be refused. At 1/30 s some of these logs are `BLOCKED` for that reason.
- **Unfinished tests.** When a walk ends in `route_stuck` or `route_timeout`, or a moment that a script waits for never comes, no rule passes that log. Rules about movement also need her to have got up to speed. She is stuck when she has not come 15 cm nearer to the next point for 3 s, at every frame rate.
- **Planted feet.** PT-38 reads the feet as the engine test T-ENG-48 does, over the whole time that the clip wants the foot on the ground, also after the solver has let it go. A sole that is 2 cm or less above the floor slips, 3 cm at most in any direction from where it came down. A sole that goes higher takes an early step. None is allowed, except one for each foot just after the command of a 90 or 180 degree turn, and one for each foot when she starts from a stand straight into a flight. No foot may still be in the air when its plant begins. The worse foot is held for at least 90% of the time, 80% in turns. No floor under a planted foot is `BLOCKED`. The largest slip, every early step with its place and time, and the held share are printed when they pass too. The share out of reach and the height of the sole are recorded for each gait. The planted time comes from the animation itself, so the soles are also read without it. [`contact.py`](../../../tools/hero/contact.py) has that definition, which the engine test shares. A sole on the floor may not be dragged 3 cm, planted or not. The first and last 1/30 s of a contact are touch-down and lift-off. They are left out, and the largest movement with them is printed. No sole may be 2 cm under its floor. At a steady gait each foot is on the floor for the share of the stride in `HeroAnimation.json`, 0.05 less at least, and at most both edges and 0.02 more. The animation has to plant it for that share less 0.05 as well. Turns and gait changes have no single clip, so there the least share of the gaits less 0.10 is asked. PT-38-flat covers flat ground and all six gait changes, PT-38-slopes the ramp and the stairs, up and down, and PT-38-turns the 90 and 180 degree turns.
- **Stairs.** Where the city has steps, and how deep their treads are, comes from `tools/hero/flights.json`: 404 flights from the city survey and the building tables. Her set speed on stairs follows from her place on them and never from what her stair probe reports. Reading stairs away from a flight fails, and so does a flight that is not read as stairs. On the way to a flight she may read it no sooner than her probe looks by design, 0.22 s ahead at her speed and between 15 and 130 cm, plus 37 cm for a joint in the paving that the probe can take for the first step, plus 5 cm for the survey. That is 125.6 cm at a jog. A failure names the flight and both distances. Where a reading drops out and comes back at the same flight, the count, the longest gap and its place are listed. On the flight itself a gap of more than 0.1 s fails in PT-41. Every flight is judged. On a porch, which is shorter than two changes of stride, she may go no slower than its stair speed and no faster than on the flat.
- **View.** Every log of PT-45 to PT-50 fails if something solid stands nearer to the lens than the corner of the picture, 13 cm. The failure names the piece and the closest distance, to 0.2 cm. A wall in front of her head always fails. Walls, doors and unknown pieces have their own columns in the log, so clutter cannot hide them. Clutter, meaning goods, furniture, posts and plants, may stand that near to the lens for 0.6 s in one stretch. Shorter stretches are listed. An older log that names clutter first is `BLOCKED`, because it does not say what stood behind it. Her head may leave the picture only while the lens is within the configured fade distance and she really fades. Corner tests are judged from the first step back, not only during the turn. There, only the part of a lens step that runs straight in along the pull is left out of the 15 cm.
- **Same path beside walls.** PT-47-walls runs fixed keys past the corner of a house, past a post and through a door, and back. The view has to be pulled in twice at each time step, or to meet the post twice, else the log is `BLOCKED`. Her own path is compared too. When it differs by more than 2 cm, a gap between the lens paths says nothing about the camera and is `BLOCKED` with both numbers.
- **Hands off.** PT-46 walks a route out and back with the assists off. The two logs of a time step are judged together: both walked to the end, stairs up and stairs down between them, and no turn of the view without look input in either.
- **Jump.** The air time runs from the press to the moment her feet are back at the level they left, read between two frames. The grounded flag may come two frames after the frame of that moment. Both are printed when they pass.
- **Pivots.** Where the route itself turns by `pivotMinAngleDeg` or more, the baseline has her plant and pivot. When the command in the log has changed that far at such a corner, she gets the stop and start times of her gait plus 0.05 s, once, and has to be at 80% again when it ends. The settings are read from `Content/Data/HeroMovement.json`. Every pivot that was allowed is listed in the report with its place and time. Smaller corners get nothing, also when she overshoots them and the command swings further.
- **Furniture.** The key is held towards the piece for 2 s. She may stop at it or slide past. She fails if she ever stands on a prop or rises 10 cm beside the piece, and it is `BLOCKED` only if she never came within 110 cm of its middle.
- **Resting frame.** Her height is compared with the exact projection of the baseline's own pose, 54.5% of the picture. The baseline's table says 56%, which leaves out the 3 degree tilt.

## Changing a test

Edit [`tools/hero/scripts.py`](../../../tools/hero/scripts.py), then run `python -m tools.hero.scripts`. The JSON files here are written by it. After moving an obstacle, a piece of furniture or a corner test, or after the city's collision changed, run `python -m tools.hero.measure --again` first, and `python -m tools.hero.measure --check` afterwards. After a change to the stairs, `python -m tools.hero.measure --flights` compares the survey with the real steps. On public ways it also holds the first and last riser to 3 cm. All need the staged meshes and no Unreal. The rules are in [`tools/hero/rules.py`](../../../tools/hero/rules.py).
