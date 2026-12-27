# Designer, round 1

The verdict as given. Picture names refer to the capture set of that round, which is not stored in the repository.

## Designer verdict, v0.3.0 "Hua Yan on foot": REJECT

She is recognisably the approved woman, and the camera distances match the baseline. Four things stop AC-011:
- broken shadows on her skin in Low
- a near-black figure indoors in Epic
- hair that kinks as she starts to sprint
- arms and knees that do not carry like a trained fighter's

The set also lacks views AC-011 needs.

**What I checked:** I opened all 18 stills at full frame, plus native-pixel crops. I saw all 27 sequence pictures as crops of her figure, and three of them at full frame. I changed no project file.

**Source of the captures:** they come from commit `7d5364d8b`, the `t3/hero-wip` line. This checkout sits on `adbe19745` with uncommitted changes, so I cannot confirm that the pictures show the current files.

### 1. Is she the approved woman?

| | Low | Epic |
|---|---|---|
| Face | **CANNOT TELL.** `3.5m-recover` and `3.5m-turn` match the study's profile, but the cheek and jaw go dark brown. No front view. | **CANNOT TELL.** The same pictures match in profile, with softer shade. No front view. |
| Skin | **FAIL.** Speckled and ragged dark patches (see 2). | **PASS** outdoors. The far thigh turns strong orange in `3.5m-recover` and `3.5m-turn`, more than in the study. |
| Hair | **PASS** at rest. Colour, braid and lengths match in `3.5m-rest`. | **PASS** at rest outdoors. **FAIL** indoors, where `2m-rest` shows dark brown hair, not pink. |
| Proportions | **PASS.** `3.5m-rest` and `3.5m-recover` match the turnaround. | **PASS.** Same pictures. |
| Costume and materials | **PASS.** I see no missing or changed piece. | **PASS.** Same. |

### 2. Does she belong to the city?

| | Low | Epic |
|---|---|---|
| Light on her | **FAIL.** `3.5m-rest`: dotted shadow on the left forearm, waist and thigh. `3.5m-jog`: torn dark patches on the lower back. `3.5m-turn`: a saw-toothed dark band across the rear shin. | **PASS** outdoors. The same shadows are soft and whole. |
| Exposure indoors | **PASS.** `2m-rest` is dim but readable. | **FAIL.** `2m-rest`, `2m-feet`: the hair is about a third as bright as in Low (RGB 22/15/14 against 76/57/53), yet the floor is brighter than in Low. The left of her head sinks into the timber. |
| Exposure and colour outdoors | **PASS.** She is a little brighter than the street and stands out. | **PASS.** Same. |
| Ground contact | **PASS.** Shadow meets the sandals in `3.5m-rest`. Its edge is ragged. | **PASS** on the street. **CANNOT TELL** in `stair-climb-4`, where the heel hangs over the tread edge in shade. |
| Edges and sharpness | **FAIL.** Stepped outline in `3.5m-turn` and `6m-test-distance-sprint`, beside clean buildings. | **PASS.** A fine dot pattern shows on moving edges in `3.5m-jog`, only at native pixels. |

Against the two lighting references, only clear noon can be compared. Low sun and rain are not in the set.

### 3. Framing

Both presets frame her the same way. Figures are my measurements from the pictures.

| Distance | Low | Epic | What I see |
|---|---|---|---|
| 2 m | **PASS** | **PASS** | Centred at 40%, cut at the thighs as the baseline expects. She covers part of the window, and the door on the right stays clear. The feet view still cuts the sandals. |
| 3.5 m, rest | **PASS** | **PASS** | She fills 56% and is centred near 36.5%, against 56% and 36% in the baseline. Her head starts 41% down. The street ahead is open. |
| 3.5 m, jog | **CANNOT TELL** (no sequence) | **FAIL** | The push-off foot reaches the lower edge in `jog-2`, `-4` and `-7`, and nearly in `-9`. The standing margin is only 3%. |
| 5 m | **PASS** | **PASS** | She fills 39%, centred near 41%. The whole body and the route are clear. |
| 6 m, test distance | **PASS** | **PASS** | She fills 32%, centred near 42%. She still reads against the paving. |

### 4. Pose and bearing

Low has no sequence, so sprint start and stairs are **CANNOT TELL** there. The other Low poses match Epic.

| Moment | Result | What I see |
|---|---|---|
| Rest | **PASS** | Balanced, level head, not posed. Both arms hang away from the body with matching half-open hands, which looks a little like a mannequin. |
| Jog | **FAIL** | Elbows stand wide and the wrists flick outward. The knees close and the heel swings out in `jog-3`, `-6` and `-8`. |
| Sprint | **FAIL** | Good forward drive in `sprint-start-3`. In `sprint-start-7` the knees fall inward and the shin splays. |
| Hair at sprint start | **FAIL** | In `sprint-start-3` the lengths bunch up and bend into hooks, clearly shorter than at rest. They recover by `-7`. |
| Turn | **PASS** | Long stride, head level and facing the new way, closed hands. |
| Stop | **PASS** | `3.5m-recover`: upright, soft knees, weight over the feet. |
| Stair | **FAIL** | In `stair-climb-4`, `-6` and `-7` both hands hang beside the hips with the elbows out. The arms do not answer the legs. |

### 5. What a player notices first

- **Low:** dirty-looking speckles and torn shadows on her back, arm and legs, at the normal 3.5 m.
- **Epic:** she steps indoors and her pink hair turns nearly black.
- **In motion:** the wide elbows, then the hair kinking at each sprint start.

### Missing for AC-011

- **Views:**
  - face from the front and three-quarter
  - walk
  - stairs going down
  - a door crossing in both directions
  - Low sequences for jog, sprint start and stair
  - a side view of the stair climb, to judge foot contact and the hip fold
- **Light:** low sun, dusk, night with lamps, open shade on Low, and a view facing the sun.
- **Weather:** rain, wet ground and overcast.
- **Pale and dark cloth:** the action row asks for both. Her locked costume has only pale cloth, so the owner must rule on this.
- **Owner rulings still open:** whether 2 m must show the feet, and whether the 6 m test distance counts.
- **Deferred, not a fault:** deflection, evade and planted exchange wait for v0.6.0.

### Fixes, in order of weight

1. **Lighting: Low shadows on her body.** Remove the speckle, torn patches and saw-toothed bands. A likely cause, not tested, is the coarse Low shadow sampling in DefaultScalability.ini:103. Retake all nine Low views.
2. **Lighting: Epic rooms.** Her hair must read as pink and her head must separate from the timber, using light that belongs to the room. The action row rejects a camera light or painted rim.
3. **Character: loose hair.** Keep its length and curve through a sprint start, turn and stop.
4. **Animation: arms and knees.** Bring the elbows in, quiet the wrists, track the knees forward, and make the arms oppose the legs on stairs.
5. **Camera: jog at 3.5 m.** Keep the push-off foot inside the frame without leaving the baseline's 2% tolerance.
6. **Character: orange far thigh.** Check how light passes through the skin. Leave the locked textures alone.
7. **Animation: rest pose.** Let the arms hang closer and make the two hands differ.

Fixes 1 to 4 block acceptance. Fix 5 must be settled before the retake. Fixes 6 and 7 are notes.

Keep this verdict from the Art Reviewer until their own reading is recorded.
