# Everyday movements of the 24 residents

How the residents walk, turn, sit, eat, sleep, work, use doors, make room, stumble, ask somebody to leave and answer a salute. Fighting, injury and talking faces are not part of this.

**Done when every movement plays without sliding feet or visible clipping.**

## Who does what

| Part | Where | Owns |
|---|---|---|
| Feet | Game, `MurimCore/MurimResidentStepModel` and the pose proxy | A planted foot is locked to its place in the world. It leaves that place only by a step. Starting, stopping, turning, making room and stumbling are steps, so nothing slides at any angle or speed |
| Bodies | Here, in NumPy | One clip per person and move: pelvis, back, arms, hands, fingers, legs. Solved and measured offline, then written straight into Unreal sequences |
| Loads and tools | `Content/Characters/Residents/<Key>/SM_…` and the surfaces | The delivered mesh keeps its load and tools. A move that sets them aside hides them on the body and shows the same thing as a mesh of its own, riding a spare joint and then resting on the floor |

The delivered maps and the `Idle` and `Walk` clips stay byte for byte. The rigs gained joints that only shift hanging cloth ([CLOTH.md](CLOTH.md)). At rest they change nothing, so shape, stance, `Idle` and `Walk` look as delivered.

## Space and names

Metres in the packed rig, +Z up, the person faces −Y, left is +X. Unreal: centimetres, `(x, y, z)` becomes `(100x, −100y, 100z)`, so the mesh faces +Y, and the actor turns the mesh by −90° so the person faces the actor's +X. A rotation `R` becomes `M R M` with `M = diag(1, −1, 1)`. The actor's origin is the ground between the feet of the stance.

Assets: `/Game/Characters/Residents/<Key>/A_SJ2_<NN>_<Key>_<Move>`, 30 frames a second, no root motion.

## The moves

| Move | Kind | Notes |
|---|---|---|
| `Walk` | Gait, 1.4 m/s at most | Delivered clip |
| `Loaded` | Gait, 1.0 m/s | Under the person's own back load. Whoever has none carries the shared bundle in both arms |
| `Frail` | Gait, 0.6 m/s | Bent back, short flat steps |
| `Snow` | Gait, 1.1 m/s | Knees high, feet set down flat, arms out for balance |
| `SitDown` `Sit` `StandUp` | Once, loop, once | Seat top at 47 cm. The seat's middle lies `seatBackCm` behind the origin. The game moves the pelvis for other heights from 37 to 50 cm |
| `Eat` | Loop, seated | Bowl on `ik_hand_l`, chopsticks on `ik_hand_r` |
| `LieDown` `Sleep` `GetUp` | Once, loop, once | Bed top at 47.5 cm. The person sits on the long edge first, then lies along the bed |
| `Work` | Loop, standing | The trade of each person with their own tool |
| `PickUp` `PutDown` | Once | A bundle from and to the ground |
| `Sweep` | Loop | Broom on `ik_hand_gun` |
| `DoorPush` `DoorPull` `DoorSlide` | Once | The right or left hand reaches the leaf at 1.05 m. The game aims the hand at the real leaf, and turns the person as far as the thing in the other hand asks for |
| `GestureOut` | Loop with a way in and out | An open hand shows the way out, the other stays with its load |
| `Salute` | Once | By kind, see below |
| `StumbleF` `StumbleB` `StumbleL` `StumbleR` | Once | Upper body only: thrown towards front, back, left, right. The feet catch the body in the game |
| `TakeOff` `PutOn` | Once | Sets the load down beside the free hand and the tools in front, or takes them up again |
| `Rest` `WalkBare` `FrailBare` `SnowBare` `SitDownBare` `SitBare` `StandUpBare` | As their namesakes | With load and tools put away, so both arms are free |

Eating, lying down, sweeping, lifting and the bundle walk begin and end with load and tools put away. `TakeOff` leads there and `PutOn` back. Four people sleep sitting on the bed's edge (`doze`): 2, 6 and 17 wear a wide straw hat that cannot come off, and the armour skirts of 24 would open over his legs.

While somebody sits or lies, the surfaces raise whatever is under the seat or bed top onto it (`settle.py`).

Turning on the spot, making room and the steps of a stumble have no clip. The feet do them under whatever the body plays.

| Kind | People | Answer to a salute |
|---|---|---|
| Labourers | 1, 2, 3, 6, 7, 19, 20 | A short nod |
| Shopkeepers and hosts | 5, 8, 12, 13, 14, 21 | A shallow bow |
| Officials | 9, 10, 11 | A measured nod |
| Fighters | 15, 16 | The full fist-and-palm salute |
| Householders | 17, 18 | A bow, half a step back over the threshold |
| Shrine and watch | 22, 23, 24 | 22 bows with joined palms, 23 and 24 raise a hand |
| Den | 4 | Looks away with a crooked shrug |

## Spare joints carry things

Nothing is weighted to `ik_hand_l`, `ik_hand_r`, `ik_hand_gun` and `interaction`. A clip that shows something apart from the body moves one of them, and the game attaches a mesh to it. **The origin and axes of every such mesh are the origin and axes of the bind pose of the whole person** (own load and tools) or its own (bowl, chopsticks, broom, bundle). For own things the joint's motion `W` from the bind pose applies: a joint that carries the thing in the right hand has the same `W` as `hand_r`.

| Joint | Own things | Shared things |
|---|---|---|
| `ik_hand_l` | What the left hand holds | Bowl |
| `ik_hand_r` | What the right hand holds | Chopsticks |
| `ik_hand_gun` | The load on back, shoulder or hip | Bundle, broom |

## Clip files

`clips.py` writes the bodies to `Saved/ResidentMoves/clips_body`. `cloth_solve.py` adds the cloth and writes `Saved/ResidentMoves/clips/<NN>/<Move>.npz` (`turns` as quaternions w x y z per frame and joint in armature axes after the parent, `moves` in metres) and one `Saved/ResidentMoves/clips/<NN>/moves.json`:

```json
{"id": 1, "key": "Porter", "seatBackCm": 40.0, "moves": {"Loaded": {"frames": 36, "loop": true, "kind": "Gait",
  "cycleCm": 96.0, "plant": {"l": [[0.0, 0.62]], "r": [[0.5, 1.12]]}, "aside": false, "carry": {}}}}
```

`plant` lists the shares of the clip in which a sole stays put. `aside` says that own load and tools are off the body. `carry` maps a spare joint to `Bowl`, `Chopsticks`, `Broom`, `Bundle`, `Left`, `Right` or `Load`.

The game reads the same facts from `Content/Data/ResidentMoves.json` (at most 64 KiB, checked like the other data files). It is a compact form with the usual value left out, because 24 people with 32 moves would not fit otherwise:

```json
{"schemaVersion": 1, "people": [
  {"id": 1, "seatBackCm": 44.41, "feetCm": [-2.436, -0.696], "bedCm": [-75.41, 8], "doze": true, "moves": {
    "Loaded": {"frames": 36, "cycleCm": 66.125, "l": [0, 0.64], "r": [0.5, 1.14]},
    "SitDown": {"frames": 54, "l": [0.12, 1], "r": [0, 0.1, 0.22, 1]},
    "Sleep": {"frames": 150, "l": [], "r": [], "aside": true},
    "TakeOff": {"frames": 58, "aside": [0.24, 1], "carry": {"ik_hand_gun": "Load"}}}}]}
```

| Field | Meaning | From `moves.json` |
|---|---|---|
| `feetCm` | Middle of the feet from the actor's origin, ahead and to the person's right | `[-y, -x]` of `feetCm` |
| `bedCm` | Middle of the bed from the middle of the feet, ahead and to the right | `[aheadCm, -sideCm]` |
| `doze` | Sleeps seated. Left out when false | `doze` |
| `right` | Opens doors with the right hand. Left out for the left | `free` is `r` |
| `frames`, `cycleCm` | Length, and for the gaits the ground of one cycle | The same |
| `l`, `r` | Plants as one flat list of from and to. **Left out: the sole stays down throughout. Empty: it never stands** | `plant` |
| `aside` | `true`, or from and to of the part with load and tools off the body. Left out when false | `aside` |
| `carry` | Spare joint to thing. Left out when empty | `carry` |

Whether a clip loops follows from its name. `Walk` needs no row: the game measures the delivered clip. The game ignores the plants of `Stumble…`, since it steps by itself there. A field that cannot be read leaves out that person, and a value out of range that one clip.

## Cures that several people share

| Fault | Cure |
|---|---|
| One looks up into a long robe while the legs swing onto the bed | `moves.swept`: the legs go round nearly straight, just over the mattress |
| One looks into a cape or under a coat in a deep bend | A deeper squat with a straighter back in `S['squat']` (02) |
| The load goes down with no hand on it | `p07.by_the_loop`: the hand holds its highest loop |
| A thing falls through the open palm | `p07.drawn_out`: the hand draws out from under it first |
| The neck of somebody who dozes comes through a collar | A head that sinks less, see `drowsy` (24) |
| A forearm comes through its own sleeve at a meal | The bowl held farther out, `stout` (06) |
| A hand comes up through skirt or coat | `p01.detour`, `p07.curved` or `p19.round_by` lead it round |

## Tools

```powershell
$env:MURIM_BLENDER = "<Blender 5.2.5>"
python -B tools/dcc/shuangjin_r2/slot.py blender tools/dcc/resident_moves/dump.py     # once, reads the packed rigs
```

Everything after that runs without Blender. `person.py` reads a person, `render.py` draws contact sheets on the graphics card.

Garments keep their order through the surfaces, not through the clips. `under.py` holds one line of garment ranks per person and works out how many steps each point goes back along the line of sight. `steps.py` brings that into Unreal, and `check.py` draws and measures with it. After a change to the ranks:

```powershell
& $v -B tools/dcc/resident_moves/under.py                                # about 5 minutes
python -B tools/dcc/resident_moves/steps.py                              # texture, import and read-back
```

`moves.py` holds every move once for any build. `cast/pNN.py` holds one person: `S`, the settings listed in `moves.DEFAULT`, and any function named like a move, `def Work(b, S)`, which then replaces the shared one.

```powershell
$v = "Saved/ResidentMoves/venv/Scripts/python.exe"          # NumPy, SciPy, Pillow and moderngl
& $v -B tools/dcc/resident_moves/strip.py --ids 5 --moves Sit Eat        # pictures in Saved/ResidentMoves/look
& $v -B tools/dcc/resident_moves/clips.py --ids 5                        # the bodies
& $v -B tools/dcc/resident_moves/cloth_solve.py --ids 5                  # the cloth, see CLOTH.md. Writes the clip files
& $v -B tools/dcc/resident_moves/check.py --ids 5                        # sliding, clipping, joints
```

A finding is a place to look at, not always a fault. `far` marks what may be visible in the whole figure. That grade is a rough ranking and misses a leg through a skirt of like colour.
