# Shuangjin v0.2.22-atmosphere · Independent art review of R74

**Art Reviewer, read-only · 26 December 2026 · PROC-004**

## Verdict

**Do not lock a baseline.** The atmosphere now works, and most of the last repair is a real gain. Two Epic fog shapes in rain and Low's floating daytime interiors still fail.

| Stage | Epic | Low | Deciding reason |
|---|---|---|---|
| A · Form and air | **FAIL** | **BLOCKED** | Epic fog has a hard vertical edge on the quay and a rectangle in the court sky. This build has no fog-off or matte-card set. |
| B · Surface and shelter | **FAIL** | **FAIL** | Epic: noon halls settle at two brightness levels, and the covered wall has an unexplained red stain. Low: props float in lamp-less rooms and puddles break into dots. |
| C · Playable world | **DEFERRED** | **DEFERRED** | Needs the shoulder camera, character, HUD and combat. |

| Rows | PASS | FAIL |
|---|---|---|
| Epic stills (60) | 59 | 1 |
| Low stills (60) | 51 | 9 |
| Walks (4) | 2 | 2 |

A row fails when a fault is visible at normal viewing size and breaks a named check. Smaller faults are noted in passing rows. PASS here is a stage result for one frame, not acceptance.

## What to fix, in order

| # | Severity | Where | What is wrong | Owner and next check |
|---|---|---|---|---|
| 1 | Major | I0030, `wharf-quay` rain, Epic, native x 1320-1340 from the top of frame down through the sheds | Fog begins at a vertical line. The sky steps from RGB 155,164,169 to 166,178,185. The near shed is black (about Y 22) and the next is veiled (about 75). It looks like a pane of glass. | Technical Artist. Same pose with volumetric fog off, then local fog volumes off, then a sideways pan. |
| 2 | Major | C003, `axis` rain, Epic, frames 380-450, native 830-1170, 190-420 | A soft grey-brown rectangle hangs beside the inn. It is about 10 levels darker than the sky next to it. I0001 shows it faintly. | Technical Artist. Same isolation at frames 10 and 400. |
| 3 | Major | Low rooms without lamps: I0039, I0048, I0065, I0071, I0083, I0090, I0102, I0109 | Legs, staves and drum have no soft contact with the floor, and light has no direction. The teahouse stage is lost as a destination. | Technical Artist. Add a cheap contact or occlusion cue and a window-side bias. Do not just raise bounce. |
| 4 | Major | Epic noon hall and exit | Five launches give two results at identical EV (-3.45). Hall floor is Y 85.5 twice and 77.8 three times. Exit side wall is about 51.5 or 43.3. Both drifts exceed the 5-level limit. The packet's I0015 and I0073 are the brighter state. | Technical Artist for lighting, Implementer for capture. Find what settles late, then repeat five clean launches. |
| 5 | Moderate | I0059 at native 700-1190, 745-800, and C001 frames 690-720 | Low puddles break into dots and diagonal hatching. The pattern holds while walking. | Technical Artist. Still plus a 60-frame walk. |
| 6 | Moderate | C003 frame 244, native 1480-1950, 330-600 | Red-brown stain on grey plaster, with no lamp or red object in view. | Technical Artist. Isolate indirect bounce. |

**History matters here.** Items 1 and 2 are absent from Low and clear in both earlier v0.2.22 packages. The original build shows at most a slight step on the quay, so this version introduced or exposed them. They are not new to R74. Items 5 and 6 are in the original build too. Low's contact problem also predates this version, but its noon rooms are now darker than the original (teahouse mean 75 to 63). Fog volumes are my likely suspect for 1 and 2. I have not proved that.

## Requested rechecks

| Concern | Result |
|---|---|
| Night sky above the ridge | **Better.** Sky falls from Y 118 to 100, and in the court from 106 to 79. It sits behind the windows now. I0088 still looks slightly smoke-like. |
| Signal fire and doors | **Hold.** The tower is small but distinct in rain. Doors stay the warmest shapes at night. |
| Far dawn light on Low market and bridge | **Better.** Blue distance has warmed without a sepia wash. |
| Low teahouse and quay haze, olive dawn rooms | **Haze and olive cast gone.** The rooms are neutral brown, but flat. |
| Low shop facade at night (I0036) | **Marginal.** 54% of the frame is below Y 16, from 56%. The doorway carries it. Do not go darker. |
| Covered walk, frames 213-244 | **Recovered.** Rafters rise from Y 9 to 15 and the bench from 28 to 38 on Epic. |
| Low hall exit, frames 660-716 | **Acceptable.** Mean rises from 116 to 124 over 30 frames, then holds. No flash. |
| Epic staves in the noon hall | **Read in both launch states.** |
| Rack through the doorway, frame 462 | **Partly recovered.** The recess rises from Y 11 to 17. The original was 27. The frame shows, the staves do not. |
| White court puddle | **Still competes.** It is a believable sky reflection, but it is the brightest thing on the floor. |
| Wet-to-dry crossing | **Protected on both presets.** |
| Lost menace | **Mostly answered.** See below. |

## Atmosphere against the references

The rain reference and Shuangjin's concept each have about 42% of pixels below Y 64. R74's eight Epic rain views I measured range from 26% to 54%. The previous package ranged from 40% to 65%. The lift recovered shelter detail and kept the dark eaves in most views. The south crossing (I0044) paid for it: 44% fell to 26%, and it now looks a little milky. Do not lift rain any further.

| | Rain street and concept | Low sun and Goldrice | This candidate |
|---|---|---|---|
| Composition | Heavy near edge, one route, far shape | One figure and one landmark | `SJ-05-ridge` and `market-lane` come close. Noon court and quay stay plain. |
| Light | Luminous sky, few red accents | Sun rims the edges | Amber doors and dawn shadows are convincing. |
| Air | Several soft steps | Land dissolves in bands | Good steps in rain and dawn, broken by items 1 and 2. |
| Materials | Dark wet stone, thin silver | Dry, matte, warm | Wet and dry stone separate. Some puddle edges are still cut-outs. |
| Evidence of use | Litter, damage, clutter | Tracks and work | Trades are clear. Ground is still clean. |

The references have a figure for scale and danger. That absence is deferred, not a fault of the air.

## Required checks

| Check | Verdict | Basis |
|---|---|---|
| Depth | **FAIL** on Epic, **BLOCKED** on Low | Items 1 and 2. No current fog-off pairs. |
| Occupation and originality | **PASS** in supplied views | Tea shop, customs desk and watch room explain themselves. |
| Shadows | **FAIL** on Low, **BLOCKED** on Epic | Item 3. No raised-prop test. |
| Action | **DEFERRED** | No character or combat. |
| Shelter | **PASS** on the supplied walks | Closed-door crossing not supplied. |
| Rain and drying | Epic **PASS**, Low **FAIL** | A natural shower on this build fills, drains and dries, and still reads as rain without streaks. Item 5 fails Low. I saw it as reduced stills only. |
| Light sources | **FAIL** on Epic, **BLOCKED** on Low | Item 6. No lamp isolation on this build. |
| Open ground | **BLOCKED** | No gust or field sequence. |
| Motion and weather | **FAIL** on Epic, **BLOCKED** on Low | Item 2. No snow, mist or dawn and dusk ramps. |
| Epic and Low | **FAIL** | Low keeps routes and warm doors, but loses grounding in rooms. |

## Protect these

- **Hall crossing, C002, and I0066:** cold court, amber threshold, cold court again.
- **I0037, I0019 and I0095:** dark eaves, silver stone, one place someone uses.
- **I0028, I0075, I0117 and I0120:** dawn shafts and long shadows. Epic dawn barely changed from the last package. Keep it that way.
- **I0026, I0116 and I0045:** calligraphy and stage lamp own the room.
- **I0077, I0092 and I0098:** moon shadows that touch the ground.
- **I0002:** spears against gold air.

## Earlier defects

All 45 are in the table. At the regions I could check, 17 are no longer seen, 9 are partly fixed and 5 remain. The original view was not supplied for 14. Those five are the path-edge gap, Low's flat noon hall, flaky wet edges, near-white noon paving and dashed wet joints. This closes no finding.

## Evidence and limits

- **Candidate:** commit `5eafaf08373693806b3b4057c2ef0d6edca1dd5c`, clean, packaged Win64 Development. Package SHA-256 `0c87752ef3d841be4e5f34e4987cd036f295a4b84e4ff77c55122b70419628f0`. All 124 items share one build record.
- **Capture:** offscreen viewport, inspection eye, 100% scale. Epic 2560 × 1440, Low 1920 × 1080. Weather in the stills is forced.
- **Blind reading:** `art74-first.md`, SHA-256 `a337f6c3d06269f78c87f8958dc64a73abb27065cd53f9865710d7fd728050e3`. I hashed it before opening the key, brief or repository. The session prompt had already shown me the project, branch and five commit subjects.
- **Looked at:** all 120 stills, one by one. Epic files were displayed at 2000 × 1125, with native crops where in doubt. For the walks I read every 8th or 6th frame in order, a few native frames and four six-frame bursts, and measured all 2,544 frames for jumps. **I did not watch them at playing speed.**
- **Hashes:** all 120 stills and sidecars match the key. For each walk I checked the MP4, the manifest and 20 sampled frames.
- **Compared with:** r62, r48 and the original for every still, by measurement, and by eye for selected views. I did not open the pilot, polish or earlier diagnostic images.
- **Coverage:** 15 of 90 poses. No snow, mist, dusk-clear, return through SJ-02, ordinary-room pairs or preset-switch images reviewed.
- I opened no colleague's report. Folder listings showed me their file names only.

**Tables:** [120 views](art74-views.tsv) · [4 walks](art74-clips.tsv) · [45 earlier defects](art74-earlier.tsv)
