# Shuangjin v0.2.22-atmosphere: independent art review (R48)

**Art Reviewer, PROC-004, 26 December 2026. Read-only. No baseline, waiver or visual acceptance is given.**

The air pass is a real artistic gain outdoors. Rain now has depth and a sky, and lamps matter at night. It is not ready: Low puts haze inside a room and blue fog inside the quay sheds, daylight rooms got darker, and the covered walk lost its roof on Epic.

| Stage | Epic | Low | Deciding reason |
|---|---|---|---|
| A: form and air | BLOCKED | **FAIL** | Low haze fills the teahouse and the quay sheds. Neither preset has matte-card ratios or an unlit tower in rain. |
| B: surface and shelter | **FAIL** | **FAIL** | Covered walk (Epic), hall exit and dawn rooms (Low), smeared night road (both) |
| C: playable world | DEFERRED | DEFERRED | Needs the playable character, combat and HUD |

| Rows | PASS | FAIL | BLOCKED |
|---|---|---|---|
| Epic stills (60) | 56 | 2 | 2 |
| Low stills (60) | 52 | 8 | 0 |
| Movies (4) | 2 | 2 | 0 |

A still's PASS covers only the light and air visible in that frame. Every row, with image and sidecar hashes, is in [art48-views.tsv](art48-views.tsv).

## Fix first

Numbers are display luma, 0-255, control to candidate. They illustrate what I saw and are not pass marks. The control is the `d180f897f` still or walk at the same pose. Causes come from reading the profile and code. No single setting was isolated.

| # | Severity | Where | What is wrong | Why a player cares | New or old | Owner and action |
|---|---|---|---|---|---|---|
| 1 | Major | I0086, Low teahouse in rain, left gallery (native x 0-700, y 220-640) | Slate haze hangs indoors. The back wall, screen and door fade. | Shelter should be clear of weather. This looks like fog in the room. | **New** | Technical Artist (TA): rain fog start moved from 22 m to 11 m and dusk-rain density doubled (0.016 to 0.032). Push the start back for Low, or keep analytic fog out of rooms. |
| 2 | Major | I0053, Low quay at dawn (native x 690-1530, y 310-620) | Dark shed fronts become flat pale blue against amber paving | The destination looks like a cut-out, and Epic shows a different, amber morning | **New** | TA: dawn fog start moved from 60 m to 32 m and density rose from 0.010 to 0.016. Restore dark openings first, then bring the hue closer to Epic. |
| 3 | Major | C002, Epic covered walk, frames 213-244 | Wall under the roof 55 to 38, open wall 110 to 86. Rafters merge into one dark mass. | A protected return walk loses its shelter structure. Low keeps it. | **Worse** | TA: dusk-rain sky light fell from 1.15 to 0.83. Recover some there, not with a global lift. Trace the dull red patch high on the wall (old). |
| 4 | Major | C004, Low hall exit, frames 660-716 | The court is dark and brown, then lifts (patch 47 to 67). The same patch holds at about 80 on Epic. | A visible change of picture just as the player steps out | Old, unsolved (58 to 83 before) | Implementer with TA: EV100 stays at -2.70, so this is not eye adaptation. `ApplyIndoorLight` dims and tints the whole sky light indoors and eases out over 1.5 s. Start the change before the sill, or reduce its depth. |
| 5 | Major | I0011, I0023, I0037, I0116: Low rooms at dawn | Olive-green murk. 86-99% of the frame is below 64. | Staffs, dark cloth and floor would merge | **Worse** | TA: the dawn shadow grade cuts red (0.895) but not green (0.995). Neutralise it indoors and restore room bounce. |
| 6 | Moderate | I0111, Low shopfront at night, left half | Near void: 39% of the frame at luma 8 or less, was 29% | No porch edge on that side | **Worse** | TA: small sky-fill recovery on Low nights |
| 7 | Moderate | I0065, I0108, market road at night | Smeared streaks look like blur or a stain | Muddies the ground plane | Old | TA and Implementer: compare with the willow shadow off |
| 8 | Moderate | I0029, I0116, dawn hall sun patch | Speckled, dirt-like shadow edge | Eye-level flaw beside the main wall | Old | TA and Implementer: check foliage shadow filtering |

**Watch, not failed:** noon rooms are clearly darker (Epic teahouse median 74 to 55). Do not go further. The market's near post at noon, already an open defect, fell again (42 to 36 on Epic).

**Repeat needed:** I0107 and I0021 (Epic hall, noon) differ from the same build's editor stills by 8 and 6 codes at identical exposure. The guide says to investigate above 5. Capture two resets after indirect light settles.

## Did the earlier concerns survive?

| Concern | Finding |
|---|---|
| Flat skies | **Answered.** Rain and night skies now have form in every covered view. |
| Dim lamps | **Answered.** The calligraphy leads the hall at night (148 to 180), and the exit floor is no longer crushed. |
| Weak depth | **Answered outdoors.** Bridge, market and quay fall away in steps. Low overshoots (items 1 and 2). |
| Smoke-like night clouds | **Partly survives.** At SJ-03-centre, the quay and D6 shore, brown-grey plumes seem to rise from roofs. I first read the night clouds as a strength and still do overall. Cool the plumes and break their rising shape. |
| Green shadows | **Survives in Low dawn rooms**, faintly at noon. Gone in rain and at night. |
| Competing puddles | **Survives** at SJ-03-centre. The white puddle outweighs the tower. This is surface work, not air. |
| Lost menace | **Contrary evidence in rain:** median luma across the 15 Epic views fell from 68 to 55, while the pale sky stayed. Night is less menacing because its sky is now bright (80 to 98 at SJ-03-centre). |

**Tower watch.** In rain the tower outline's step from the sky fell from 136 to 80 (Epic) and 95 to 58 (Low). The fire still marks it. The unlit tower in rain is BLOCKED because the beacon is lit in every rain frame.

## Required checks

| Check | Verdict | Finding |
|---|---|---|
| Depth | BLOCKED | Same-build noon haze pairs show sound form without fog. Card ratios and rain pairs are missing. |
| Occupation and originality | PASS in stills | Trades read, and no reference layout is copied. |
| Shadows | BLOCKED | At noon the staff's shadow separates at 10 cm and 100 cm. Dawn controls are too dark to read. In rain there is almost no contact cue. |
| Action | DEFERRED | No character, opponent or HUD |
| Shelter | **FAIL** | Items 1, 3 and 4. The canopy's dry pad works on both presets. |
| Rain and drying | BLOCKED | Only fully wet, forced rain was supplied. No onset, drying or streaks-off set. |
| Light sources | PASS in stills | One warm source leads most frames. Emission, spill and bloom were not isolated. |
| Open ground | Not applicable | No field view |
| Motion and weather | BLOCKED | No dropped, repeated or jumping frames found. No weather or dusk ramps. Shimmer not judged. |
| Epic and Low | **FAIL** | Items 1, 2, 4, 5 and 6 are on Low |

## Against the references

| | Rain street and Shuangjin rain board | Low sun and Goldrice board | Candidate |
|---|---|---|---|
| Composition | Heavy near edge, clear route, pale gap | One figure and one landmark | Market lane and bridge come close. The yard is broad and empty. |
| Light | Luminous sky, small red accents | Glint on edges, cool ground | Rain now has the sky-to-eave relationship. Accents are amber, which suits this city. |
| Air | Several softer steps | Long warm recession | Epic convincing. Low jumps to one veil. |
| Materials | Dark stone, thin silver edges | Dry, wind-moved | Wet stone is dark at last. Puddles are still broad white sheets. |
| Evidence of use | Litter, vines, uneven slabs | Path, workers, boat | Goods are specific. Ground and plaster stay clean and evenly mottled. |

The boards have figures that carry scale and mood. Their absence here is a planned dependency, not a fault of this pass.

## Protect these

1. **Market lane in rain** (I0015, I0109): warm shop, cold lane, hazed bridge. The closest answer to the rain reference.
2. **Hall doorway in rain and at night** (I0070, I0120, I0097, I0085; walks near frame 488): lattice light on boards, cool court beyond.
3. **Bridge crown in rain** (I0046, I0048): tree, white house and tower in separate layers.
4. **Quay lamp and its broken puddle** (I0052, I0066).
5. **Dry pad under the customs canopy** (I0050, I0091): 93 against 49 on Epic.
6. **Moon shadows** at the customs canopy and corner wall (I0075, I0035, I0042).
7. **Dawn leaf shadows** on plaster and the market counter (I0008, I0018, I0083, I0101).
8. **Steadier Epic exposure at the hall exit**: sampled EV100 spans 0.13, was 0.90.

## Earlier 45 defects

By original region: 16 not seen, 7 improved, 7 still present, 15 without coverage. These are observations, not closures. Details are in [art48-earlier.tsv](art48-earlier.tsv).

Still present: 1.18 Low hall greyness, 2.2 blank noon corner, 2.3 noon shade (worse), 2.6 clean yard, 2.11 pale gravel patches, 2.17 dish cuts, 2.20 dragged noon clouds.

## Record and limits

| Field | Value |
|---|---|
| Build | `b92a8f47ab99149196a8cccdbd224a61ca9d3a7b`, clean, packaged Win64 Development |
| Map, module | `64ccfbd356873fa5eea3dfe9b82e077feaaff1ee627876c4949c85b3145fde1a`, `77cf2b5f59e3e6d99c2965e51a0294ccfda461e849d2e247db73232772bc981b` |
| Atmosphere | `4498052b27a1add147cc2b3bff4b86f37ef031791bb7a00e338811235bb9396a` |
| Package | `b29d51628bc46148b9ec3d751d89d551360219c215af13e774e663d4e7cfb0fc` |
| Key | `8a271b769647f53a26f3cbf4d08ee18370e604ab8b75684af3434443893e87e5` |
| First reading | `art48-first.md`, SHA-256 `257c06d0f67f54d041b48f33e80910ae4958fcfc226d43065a3c0241a5047bd8` |
| Capture | Inspection eye, offscreen, 100% scale. Epic 2560 x 1440, Low 1920 x 1080. |

- **Blindness was partial.** Before viewing, my session already showed the project and branch names and commit titles about storm banks, moonlight and graded shadows.
- **Stills.** I viewed all 120 at 956 px and checked doubtful areas in native crops. I did not open all 120 singly at full size. All 120 image and sidecar hashes match the key, and every control pose matches.
- **Movies.** Every frame was measured for brightness and jumps. By eye I read the contact sheets and selected frames at the doorways, turns, covered walk and final hold. I did not watch them in real time. I did not re-hash the movie files; their hashes come from the key.
- **Not compared:** the uncommitted `pilot` and `polish` trials. Peer reports were not opened.
- **Corrections to my first reading.** Matched controls showed that the red wall patch, slow Low exit, sun-patch speckle and road smear are older than this pass. I called the Epic shopfront night a void, but its boards survive and it improved. I also softened my view of the Epic dawn teahouse.

## Next packet

1. Low rain and dawn after items 1, 2 and 5, with haze on and off
2. Both walks on both presets after items 3 and 4
3. Epic noon hall, two resets
4. Rain with the beacon out at SJ-03-centre
5. A natural shower from onset to dry, plus a streaks-off pair
