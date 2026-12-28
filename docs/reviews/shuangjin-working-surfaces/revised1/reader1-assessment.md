# Shuangjin working surfaces · Designer's informed assessment of the revised city

Session 26760865 · 28 December 2026 · Revised build `5eb1a654f` against original `ad3ab72d2`

## Verdicts

| Stage | Epic 2560 x 1440 | Low 1920 x 1080 |
|---|---|---|
| **A · Form, scale and air at neutral noon** | **FAIL** | **FAIL** |
| **B · Surfaces, weather, light, props, plants, water, motion** | **FAIL** | **FAIL** |

The revised city is better than the original in most places I compared. The Low gate reveal is repaired. Joinery, practice wall, paper, pools and grass are all improved. It does not pass, for three reasons:

1. Stage A keeps two faults from the original: the scale figure disappears against the hall door jamb, and a coarse mountain shard crosses the moon opening.
2. Stage B still fails on falling rain, the unlit water window, lantern paper, dark stairs and sheltered work at D4-10.
3. Stage B also has new faults: broken roof pieces in the rain gate walk on both presets, damaged roof tiles on Low, and a grey night floor in the Epic hall.

Stage C is deferred. I make no district or baseline decision.

## Evidence and method

**Key.** My key (SHA-256 `c117ce13...`) matches the packet. For all 80 stills, the packet file, key, `hashes.tsv` and original capture agree. For the eight walks, the manifest hash matches the key's proof, frame counts match, and 12 or 13 sampled frames per walk match. The other walk frames were not re-hashed. My sealed first reading still has its recorded hash.

**Compared.** Original and revised captures at the same pose, preset and condition, side by side. I looked at the gate, axis, ridge, hall, hall-steps and hall-descent walks at chosen frames, and at consecutive frames where a fault was reported or measured. I did not view every still or every walk frame, or play the walks at speed. I read both reference views, the rain and arrival concepts, and the wharf, court, orchard and Goldrice boards.

**Names.** Still names such as `SJ-03-centre__rain` are under `Saved/Patina/final/<preset>` and `Saved/Patina/before/<preset>`. Diagnostic groups are named by hash. Walk names such as `B-gate-rain-low` are index files. Frames start at 0.

**Status words.** *New*, *worse*, *unchanged*, *improved but not enough*, *fixed*.

**Cause.** The two builds also differ by merged rendering changes: texture pools, shadow pages, Lumen surface cache, distance field atlas and Substrate glints. I say where I suspect these. No capture isolates them, so every such attribution is a suspicion, not a finding.

**Corrections to my first reading.** I listed objects missing at the smaller size in I067. The matched original and revised Low views do not show a loss caused by this study, so I do not carry it forward. The lurch at gate frame 625 is in the camera move, and I make no art finding from it.

## Stage A

| Required comparison | Epic | Low | Evidence and status |
|---|---|---|---|
| South Arch and landing hide the court | PASS | PASS | `3d725e099483`, `SJ-01-landing`, haze off, on and figure. Unchanged. |
| Low bank turn | PASS | PASS | `SJ-02-2-out`, `SJ-02-4-out`, `SJ-02-5-back`. Bend, posts and return landmark hold. Low retaining wall is dark but legible. Unchanged. |
| Gate reveal, neutral | PASS | PASS | `A-gate-noon-*` 577, 590, 600, 640, 700. The hall front is whole. |
| Reverse turn, neutral | **FAIL** | **FAIL** | `A-gate-noon-*` 865-867. A flat angular mountain shard stands in the moon opening, then resolves. Unchanged. |
| Signal view and parallax | PASS | PASS | `SJ-03-centre` and `A-axis-noon-*` 0, 110, 240, 330, 457. The near seat and column slide against a steady tower. Unchanged. |
| Water view, at neutral noon | PASS | PASS | `SJ-03-centre__noon` and `-nohaze`. Water, near bank and sail are clear in the right window. |
| Hall and court with scale figure | **FAIL** | **FAIL** | `SJ-04-open-exit__noon-figure`. The body lies on the dark right jamb. Epic shows a faint edge. Low loses it. Unchanged. `SJ-04-court` is clear on both. |
| Haze off and on, linear contrast | PASS | PASS | `air-epic`, `air-low`. In the group I read, 6 / 35 / 100 / 253 m keep 1.00 / 0.92 / 0.68 / 0.48 on Epic and 1.00 / 0.98 / 0.86 / 0.64 on Low. Identical to the original to at least four decimals. |

**What must change**

- **Mountain shard, 865-867.** The far mountain must have its full outline in every frame of the turn on both presets. Owner: **rendering**, with **planting and distance** checking the peak meshes. The three ridges are in the study's scope. Streaming and detail settings are not.
- **Figure at the exit.** Head, sleeve and foot must separate from the jamb at the registered pose. A slightly paler or worn jamb face could do this inside the study. Moving the camera, figure or light is outside it. Owner: **architecture and dressing**, with **form** confirming the pose.

## Stage B · required comparisons

### Stone and weather

| Comparison | Epic | Low | Evidence and status |
|---|---|---|---|
| Crowns, joints and damp edges, noon and rain | **FAIL** | **FAIL** | Improved but not enough. `craft-D1-quay-stone-100cm`, `craft-D6-shrine-step-100cm`, `D6-shore-near-out__noon`. See below. |
| Pools and reflections | **FAIL** | **FAIL** | Improved but not enough. `B-hall-descent-rain-*` 230, 290; `B-hall-rain-*` 600, 640. |
| Dry shelter edge | PASS | PASS | `customs-canopy__rain`, `__snow`; `B-hall-descent-rain-*` 100-170. Usable dry ground. The pale edge still looks powdery. |
| Fixed and automatic exposure | PASS | PASS | `50db44baad45` against normal views of `SJ-05-street`, `SJ-04-open-exit`, `lane-D5-garden`. The same route and warmth remain. |
| Real shower through clearing | PASS | PASS | `shower-epic`, `shower-low`, 14 stills. Ground wets, pools fill, crowns dry before basins. This passes the sequence only. |
| **Falling rain** | **FAIL** | **FAIL** | Improved but not enough. See below. |
| Snow | PASS | **FAIL** | Route, sheltered floor and treads read in `orchard-stair`, `SJ-05-street`, `market-lane`, `customs-canopy`. Low fails for the damaged roof in `SJ-03-centre__snow`. |
| **Step noses and stairs in rain** | **FAIL** | **FAIL** | Unchanged. See below. |

**Stone at hand height.** The combed lines on the quay are weaker and moss has left the shrine treads. Both are real gains. The replacement is an even spread of the same small pits and scratches, so the stone still looks stamped. The shore slabs remain thin, sharp-sided polygons resting on gravel. The wharf and court boards show wear gathered where loads turn and feet land. *To pass:* vary pits by stone, soften the edges walked on, and bed the slabs. Texture and mesh edits are in scope. Layout and collision are not. Owner: **stone and weather**.

**Pools.** Edges are more broken and small dry islands appear. Water still lies as one flat sheet across several raised joints. Low shows a dotted reflection patch at hall frame 600, where Epic shows a soft blur. Both are unchanged. *To pass:* raised edges must interrupt the sheet, and the Low reflection must not break into dots. Owner: **stone and weather** for the breaks, **rendering** for the dots. Only the first is clearly in scope.

**Falling rain.** Stills with drops shown and hidden look the same on `SJ-05-ridge`, `SJ-04-open-exit` and `customs-canopy`. I compared `B-ridge-rain` with `B-ridge-rain-nostreaks` at 112, 118, 124 and 130. Pixels more than 12 codes brighter with drops shown:

| | Original | Revised |
|---|---|---|
| Epic | 0.018-0.028% | 0.026-0.039% |
| Low | 0.012-0.025% | 0.029-0.045% |

The gain is real but too small to see at normal size. One or two streaks appear in a crop at frame 117. In `street.webp` a few streaks catch against shadow. *To pass:* a viewer must see rain against dark posts and doorways in a still and in the ridge hold, without white wires across the sky. The city rain material is in scope. Shared effects and weather settings are not. Owner: **stone and weather**.

**Stairs.** `warehouse-climb__rain` on Epic is almost black: no tread can be found. `customs-climb__rain` on Epic shows only faint treads. Low shows both flights clearly. On Low, the lower flights of `tea-descent__rain` run together, and the outer step in `district-D2-room-in__night` is nearly black. The hall steps and `orchard-stair` read on both presets. *To pass:* each nose must be visible at normal exposure. A paler worn nose is in scope and may be enough on Low. The black Epic room probably needs light, which is out of scope. Owner: **stone and weather** for noses, **rendering** for the Epic interiors.

### Architecture and dressing

| Comparison | Epic | Low | Evidence and status |
|---|---|---|---|
| **Gate reveal in rain** | PASS | PASS | `B-gate-rain-*` 582, 590, 600, 700. **Fixed on Low.** The original showed a hollow hall at 582. The revised front is whole at the frames I checked and at 582 in all four Low retakes. |
| **Reverse turn in rain** | **FAIL** | **FAIL** | The route home reads well at 895, 940, 1010 and 1300. It fails on the geometry faults below. |
| Joints, hinges and repairs | PASS | PASS | `craft-D3-customs-desk-100cm`, `craft-D2-shop-counter-100cm`, `district-D5-work__noon`. Clearly improved. The framed desk with its butterfly repair is the best work in the study. |
| **Plaster at hand height** | **FAIL** | **FAIL** | Improved but not enough. `craft-D4-practice-wall-50cm`, `-100cm`, `-300cm`. |
| Work in the six districts | **FAIL** | **FAIL** | D2 weighing, D4 tea, D5 weaving and D3 desk read. D4-10 fails. In `district-D1-room-in__rain` the shed is dark with no clear current task. |
| **Sheltered work at D4-10** | **FAIL** | **FAIL** | Improved but not enough. See below. |
| Doors open clear, usable space, loads | BLOCKED | BLOCKED | Open doors look clear in the stills. I found no revised collision, route sweep or cargo result. |
| **Lantern paper** | **FAIL** | **FAIL** | Unchanged. See below. |

**Gate walk geometry in rain.** These faults repeat in every retake I viewed, so they are not chance.

| Frames | What is seen | Epic | Low |
|---|---|---|---|
| 775-776, left eave | Flat black wedge | Unchanged | Unchanged |
| 774-777, far roof | Tile rows turn to blotches | Not seen | Worse |
| 842-843, right edge | Pale roof slab floats without its post; whole at 844 | **New** | Worse |
| 865-867 | Coarse mountain shard | Unchanged | Unchanged |
| 917-919, kiosk eave | Rafters become a smooth orange flap; whole at 920 | Not seen | **New** |

Low also gains something: the white awning flake at 894-896 is gone. *To pass:* these frames must show complete shapes on both presets in a fresh walk and repeat. Owner: **rendering**, with **form** checking the affected meshes. The merged streaming changes and the re-exported meshes are both candidates. Test the revised art with the old rendering settings before editing anything. Mesh export is in scope, project rendering settings are not.

**Low roof tiles, new.** In `SJ-03-centre__noon`, `__snow` and `__dawn`, two bands of the teahouse-side roof lose their tile curves and become smooth strips. The original Low roof and the revised Epic roof are complete. *To pass:* full tile rows at this pose. Owner: **rendering**. The same scope limits apply.

**Plaster.** The scattered black bars are gone, and trowel arcs, fine cracks and practice scars replace them. At 3 m the wall is far better. At 1 m the broken patch still has a folded polygon edge around toy-like bricks, with an unexplained dark peg at the bottom. *To pass:* give the break a crumbled edge with visible thickness and explain or remove the peg. In scope. Owner: **architecture and dressing**.

**D4-10.** A wall bracket now carries a balance with two pans, one loaded. It is dry under the eave and reads in `B-ridge-rain-*` 60-132 and `SJ-05-ridge__night`. It fades into the wall at noon and in snow. It is not yet a workplace. It hangs beside a window on a dark wall, high above the broom, with no counter, packets or place to stand. From `SJ-05-street` it is a small dark outline beside the lit bay, and the eye still ends on an empty orange wall with two hard rectangular shadows. The rain concept shows a room where someone has stayed late. *To pass:* a stranger must name the job from both SJ-05 poses, in rain and with lamps off. Show a reachable surface, goods and a waiting place. A prop edit inside the existing footprint is in scope. A new placement or lamp is not, and would need approval. Owner: **architecture and dressing**.

**Lantern paper.** At 1 m and 0.5 m (`craft-D4-lantern-*__rain`, I028, I040, I071, I002) the middle of the paper is almost white, ribs are thin lines, and the blind roll above is whiter still. The hoops are straight segments. In `8f58f6b3c225`, switching off emission or bloom barely changes the paper. The nearby lamp light is therefore the main cause. Dark specks on the window paper are gone, which is better. *To pass:* paper fibre and ribs must survive in the lit centre, and the roll must be dimmer than the lamp. Paper and bamboo response are in scope. Lamp strength and position are not. Owner: **architecture and dressing**, with **rendering** if the material alone cannot do it.

### Planting and distance

| Comparison | Epic | Low | Evidence and status |
|---|---|---|---|
| **Grass and plants** | **FAIL** | **FAIL** | Improved but not enough. `SJ-05-street__noon`, `SJ-05-ridge__noon`, `D6-shore-near-out`, `D6-shore-near-back`. |
| Moving tips back to their supports | BLOCKED | BLOCKED | In the ridge hold (112-130) grass changes no more than a plain wall. I found no revised plant or gust study that proves the movement. |
| Winter path | PASS | PASS | `D6-shore-near-out__snow`, `orchard-stair__snow`. The way stays clear, though coverage is very even. |
| D6 bank joint | PASS | PASS | `D6-climb-near-back__noon`, `__rain`. The brown soil cut under the wall end is replaced by a stone foot. Improved. Passage is not proved. |
| **Signal view** | PASS | PASS | `SJ-03-centre__rainbefore` and `B-axis-rainbefore-*`. The unlit tower stands clear at 0-115 and 342-457 and is hidden by the wall between. Unchanged. |
| **Water view beside the signal** | **FAIL** | **FAIL** | Unchanged. See below. |
| **Distant ridges** | **FAIL** | **FAIL** | Improved but not enough. See below. |
| Coast in the wide view | **FAIL** | PASS | `arrival-boat__dawn`. Epic buries sheds, shore and sail in one amber veil. Low separates them. Unchanged. |

**Grass.** In rain the Epic grass no longer turns almost black, and the beds are fuller. Close up, blades are still thick, kinked ribbons. Beside the shore path, clumps were cleared and the rest stop in a straight line on bare soil. `field.webp` and the orchard board show uneven growth rooted in the margin. *To pass:* thinner mixed blades and broken, rooted edges. Plant meshes are in scope, placements are not. Owner: **planting and distance**.

**Water window.** At noon the right window shows bands of water and a sail. In `SJ-03-centre__rainbefore` and `__rain` it is a pale blank panel. At dawn a ghost of a sail remains. At night it is a flat blue inset. `SJ-03-water` is a separate turn, and its water is also weak in rain, at dawn and at night. *To pass:* an unaided viewer must see water on the right in rain, at dawn and at night, at normal size. More contrast in the water surface is in scope. Air and light are fixed, so this may need approval. Owner: **planting and distance**, with **rendering**.

**Ridges.** Outlines are rougher and the vertical stripes are weaker in `craft-D2-bridge-cap-100cm__rain` and `B-hall-rain-*` 560. At noon in `SJ-05-ridge` the peaks are still smooth cut-outs above a uniform tree line. *To pass:* large rock planes and a broken foot that settle quietly with distance. In scope. Owner: **planting and distance**.

### Light, night and motion

| Comparison | Epic | Low | Evidence and status |
|---|---|---|---|
| **Night route and thresholds** | **FAIL** | **FAIL** | `market-lane`, `SJ-02-4-back`, `district-D6-room-out` and the teahouse read. Epic fails in the hall. Low fails at the D2 outer step. |
| Noon with lamps off | **FAIL** | **FAIL** | `7408163621ac`, `SJ-05-street__noon-nolamps`. The road still seems to end at a wall. `SJ-05-ridge` reads. Unchanged. |
| Emission, spill and bloom apart | PASS | PASS | `8f58f6b3c225`, `SJ-05-street`. Spill alone makes the warm landing. Bloom is not needed. |
| Staff contact and lift | BLOCKED | BLOCKED | At noon the shadow separates at 100 cm. Dawn and wet noon at fixed exposure are too dark to judge. |
| Mist | PASS | PASS | Five views. Layers and tower hold. Epic `SJ-04-open-exit__mist` washes out the court more than before. |
| Hall walks in rain | PASS | PASS | `B-hall-rain-*`, `B-hall-steps-rain-*`. Entry, turn and exit are strong. Hard round lamp pools at 480 are unchanged. |
| Independent repeats | PASS | BLOCKED | 88 pairs, `warm` against `final`, noon and rain. Most agree closely. Low `lane-D4-back` differs by up to 27 codes in shade under trees, in 20 of 192 blocks. No night repeat exists on either preset. |
| Night, dawn and snow walks; repeated night hall starts | BLOCKED | BLOCKED | None in the evidence I was given. |

**Epic hall at night, new.** The floor lost its warmth at the same exposure. Median colour of the lower floor:

| View | Original R G B | Revised R G B |
|---|---|---|
| `SJ-04-open-exit__night` | 55 36 23 | 56 45 42 |
| `SJ-04-exit__night` | 56 36 22 | 58 45 41 |
| `SJ-04-hall__night` | 80 52 30 | 78 56 42 |

Low is unchanged, and Epic in rain is nearly unchanged. A grey film lies over boards that should be amber. I suspect the merged Lumen change, because Low does not use it and the same boards stay warm in rain. The revised timber cannot be ruled out. *To pass:* repeat the three stills, then test the new art with the old Lumen setting, and restore the warm floor. Owner: **rendering**. A Lumen correction is outside the study. A timber correction is inside it.

**SJ-05 dead end.** *To pass:* show the way out through wear, runoff or a clearer opening, without a lamp. Surface wear is in scope, layout is not. Owner: **stone and weather**.

## Against the approved boards and target views

- **`street.webp` and the Shuangjin rain concept.** The city has the dark eaves, pale sky and warm doorway. The hall across the court comes closest. It lacks visible rain, water broken at every raised edge, and a job being done in the light.
- **`field.webp` and Goldrice wind.** The dawn harbour has the warmth. Epic loses the cool, separate lower planes. Grass does not yet catch light as fine blades.
- **Wharf board.** The crane and freight carry the idea. Wear is still spread evenly.
- **Court board.** The hall, wall and gallery are recognisable, and the quieter practice wall helps.
- **Orchard board.** The terraces and loom fit. Planting at wall and path edges is too tidy.
- **Arrival concept.** The hanging load and shore are clear on Low and veiled on Epic at dawn.

## Blocked evidence to supply

1. Collision, route sweep, cargo and shoulder clearance results for the revised city. Owner: **form**.
2. A plant and gust study in wind. Owner: **planting and distance**.
3. Repeated night starts for the hall, plus night, dawn and snow walks. Owner: **rendering**.
4. Staff lifts at dawn and wet noon at an exposure where they can be seen. Owner: **rendering**.
5. A repeat of Low `lane-D4-back` that explains the difference. Owner: **rendering**.

## What to do first

1. **Isolate rendering from art** with one build: the revised art with the original settings. That decides who owns the roof pieces, Low tiles and grey hall.
2. **Make the rain and the water visible**, on dark posts and in the right-hand window.
3. **Finish the lit places:** paper that keeps its ribs, a real job at D4-10, and stair noses a foot can find.
4. **Finish what a hand touches:** plaster breaks, slab edges and grass margins.

After repairs, repeat the affected views and both independent reviews. A better view elsewhere does not cancel these failures.
