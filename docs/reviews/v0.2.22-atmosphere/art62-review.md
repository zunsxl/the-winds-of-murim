# Shuangjin v0.2.22-atmosphere · Art review R62

**Verdict: Stage B FAILS on both presets.** The rain, the night interiors and most of dawn are now memorable, and the repair fixed most of what it targeted. What remains is a short list, mostly narrow. No baseline is locked and nothing is waived.

| Stage | Epic | Low | Deciding reason |
|---|---|---|---|
| A · Form and air | **BLOCKED** | **BLOCKED** | Haze-off, scale-figure and matte-card controls exist only for earlier builds. Depth reads well in the supplied stills and in greyscale. |
| B · Surface and shelter | **FAIL** | **FAIL** | Defects 1–8 below. |
| C · Playable world | **DEFERRED** | **DEFERRED** | Needs the playable shoulder camera, character, combat and HUD. |

| Stills | PASS | FAIL | BLOCKED |
|---|---:|---:|---:|
| Epic, 60 | 55 | 4 | 1 |
| Low, 60 | 53 | 7 | 0 |

All four clips FAIL on a local defect, although their continuity and final holds are sound. A still's PASS covers only what that still shows.

Tables: [120 views](art62-views.tsv) · [4 clips](art62-clips.tsv) · [45 earlier defects](art62-earlier.tsv) · [first reading](art62-first.md)

## Defects to fix

Regions are native pixels, x then y. Luma is display brightness, 0–255. "Base" is `d180f897f`. "r48" is the previous package, `b92a8f47a`.

| # | Severity | Where | What is wrong | Why a player cares | Owner and next check |
|---:|---|---|---|---|---|
| 1 | Major, regression | SJ-05-ridge night, I0009 and I0084. Epic 667–1600, 53–400 | On Epic the open sky rose from 83 to 117 while the street stayed near 53. It is a pale, almost empty sheet. | It outranks the lit doors. The street loses its threat just where night should feel dangerous. | Technical Artist. Darken the clear gaps and leave the ground and doors alone. |
| 2 | Major, regression from base | SJ-04-open-exit noon, Epic I0095. 2000–2560, 500–815 | The staves sink into the wall. Mean RGB there was 61/55/46 in base, 46/44/39 in r48 and is 50/47/41 now. | A weapon should be findable by day. | Technical Artist. Restore the base separation. |
| 3 | Major, regression from base | Hall walk, Epic C004, frame 462, doorway at 1893–2053, 667–800 | The side room fell from median 22 to 11. The rack inside disappears. Low shows it at 57. | The better preset hides a room the player can enter. | Technical Artist. Recheck frames 429 and 462. |
| 4 | Major, older and reduced | Low dawn at market-lane I0103, SJ-01-crown I0056 and SJ-03-centre I0012 | The distance is cold blue behind gold walls. At market-lane it is 98/113/112 on Low and 131/109/82 on Epic. | Two hours of the day appear in one picture. Both low-sun references keep haze in the sun's colour. | Technical Artist. Match Low's hue to Epic at the same poses. |
| 5 | Moderate, worsened | SJ-03-centre rain, I0107 and I0116. Epic 800–1800, 900–1440 | The Epic floor fell from 58 to 46 while the puddle stayed at 160. The white shape competes with the lit door at 180. | The eye lands on the ground, not on shelter. | Technical Artist. Calm this puddle without darkening the sky. |
| 6 | Moderate, older | Low customs-canopy dawn I0101, SJ-05-street rain I0064. Clips C001 frames 60–65 and C002 frames 700–705 | Dappled light breaks into dots. Puddles show a regular screen. Both stills match base. | It is visible at native size and moves with the camera. | Technical Artist. Test shadow and reflection filtering separately. |
| 7 | Minor to moderate | Axis walk, Epic C003, frames 213–240 | Rafters still look nearly black, although their median rose from 6.9 in r48 to 8.6. A dull red patch on the rear wall has no visible source. Base has it too. | Shelter overhead loses its structure. | Technical Artist. Lift the rafters slightly. Repeat with lamps off to trace the red. |
| 8 | Minor | wharf-quay rain, Epic I0068, near x 1320 | A soft, straight vertical step crosses the sky. Low has none. Base Epic has a similar, weaker step. Cause unproven. | A straight edge betrays the cloud. | Technical Artist. Repeat with volumetric fog off, then cloud off. |

**Capture repeatability is BLOCKED for the Epic noon hall.** Three resets of this package gave hall medians of 67, 67 and 59, and open-exit medians of 76, 76 and 70. The guide asks for investigation above five codes. The two extra resets have matching weather, wind and clock records, so those do not explain the gap. The Implementer should find the cause before noon is tuned further, because defect 2 changes with it.

## Did the repair work?

| r48 concern | Result now |
|---|---|
| Low haze at the teahouse and quay, dawn | **Fixed.** The veil over the sheds is gone and the far bank is near neutral. |
| Olive rooms, Low dawn | **Fixed.** Hall, stage, tea shop and guard room are brown again. They remain dim and a little flat. |
| Low shop facade, night | **Slightly better.** The left side is still almost black, though better than base: 13% black pixels against 31%. |
| Epic rafters and bench, frames 213–244 | **Partly fixed.** The bench reads. The rafters do not. |
| Low hall exit lifting, frames 660–716 | **Fixed.** Brightness settles soon after the sill. Mean luma at frames 648, 664, 680 and 696 is 87, 117, 120 and 123. In r48 it was 75, 108, 113 and 121. |
| Epic noon staves | **Partly fixed,** and not repeatable. See defect 2. |

**Trade-offs.** Rain keeps its layers with less veil over the near ground. Rooms at noon are darker than base. That suits the brief, but Low's hall and stage lose hierarchy and carry a faint green-grey cast.

**The interim review's concerns.** Competing puddles survive at SJ-03-centre. Lost menace survives at SJ-05-ridge night. Night cloud still resembles brown smoke at lane-D6-shore, but at SJ-03-centre the same cloud makes the image, so I count it as taste. Green shadow is now only a slight noon cast on Low.

**The first diagnostic's concerns.** Flat skies are answered in rain and in most night views. Weak depth is answered in rain. Lamps now lead in every hall and shop view.

## Views to protect

1. **SJ-04-open-exit, rain and night:** lattice light on boards and a cool exit. Epic black pixels at night fell from 22% to under 1%.
2. **SJ-05-ridge, rain:** layered houses, one lit door and a quiet reflection. It is closest to the rain reference.
3. **customs-canopy, rain:** the dry patch explains shelter without a sign.
4. **SJ-03-centre, night:** the beacon under a heavy cloud.
5. **SJ-05-ridge and SJ-05-street, dawn on Epic:** branch shadows on plaster.
6. **district-D2-room-in, dawn:** one patch of sun on the scale.
7. **wharf-quay, dawn, rain and night:** long light, then a single lamp cone.
8. **market-lane, rain:** warm shop, bent lane, far tower.
9. **The hall walk:** the lit sign draws you in and the cool court releases you.

## Against the references

| | Rain street and Shuangjin rain board | Low sun and Goldrice board | This candidate |
|---|---|---|---|
| Composition | Heavy near roofs, one pale gap | Open field, single far shape | Strong at the ridge, market and exits. Weak at the garden lane. |
| Light | Bright cloud break, near-black eaves | One low sun | Rain now has a break. Epic dawn has one sun. Low dawn has two temperatures. |
| Air | Several soft steps | Haze shares the sun's colour | Rain has real steps. Low dawn haze disagrees with its sun. |
| Materials | Thin silver on slab edges | Lit tips, cool earth | Wet and dry separate well. Large white puddles replace thin silver. |
| Evidence of use | Litter, silt, repairs | Work in progress | Trades read. Floors remain clean. This is outside an air pass. |

The candidate keeps its own identity: pale plaster, working quays and amber lamps, not the reference's red street. It should stay that way.

## Required checks

| Check | Verdict | Finding |
|---|---|---|
| Depth | BLOCKED | Layers read in colour and in greyscale. Current controls are missing. |
| Occupation and originality | PASS, stills only | Trades are clear and no reference layout is copied. |
| Shadows | BLOCKED | Staff contact and lift tests exist for this commit as editor captures. I saw them only on a contact sheet, where the staff's shadow was too faint to judge. |
| Action | DEFERRED | No character, weapon exchange or HUD. |
| Shelter | FAIL | The crossing is smooth. Defects 3 and 7 hide covered space. |
| Rain and drying | FAIL | Wet and dry separate. Defects 5 and 6. The drying sequence and streaks-off pair are missing. |
| Light sources | BLOCKED | Lamp isolation exists only for r48. |
| Open ground | Not applicable | No field view. |
| Motion and weather | BLOCKED | Only rainy hall and axis walks. No storm onset, clearing, snow or dusk ramp. |
| Epic and Low | FAIL | Routes and shelter match. Defects 3 and 4 make the presets disagree. |

## Earlier 45 defects

None is closed by this packet. **5** are still visible, **14** look improved, **11** were not reproduced in the supplied part, and **15** have no usable view or condition here. The visible ones are the holes beside the D6 path, hard puddles, dark noon timber, the unworn court floor and the pale gravel patch. Most belong to geometry or surfaces, not to the air.

## Record

| Field | Value |
|---|---|
| Role and date | Independent read-only Art Reviewer, 26 December 2026 |
| First reading SHA-256 | `91c1c58ada320987c5c1e825016bf3e2bd64134a3cdc8e3ee5cb05e738e62291` |
| Seen before the first reading | Project name, `CLAUDE.md`, branch name and five commit subjects naming storm banks, moonlight, Low dawn tint, port mist and hall crossings. The task called this a recheck. |
| Build | `44ae552d5580b6793eaea58befda1f9cbddc1796`, clean, Win64 Development package |
| Package SHA-256 | `ec3035bba1bd7eff66ca87ed01e614f004e9f7f1d5b6dcc6856caa43490f2e74` |
| Map SHA-256 | `64ccfbd356873fa5eea3dfe9b82e077feaaff1ee627876c4949c85b3145fde1a` |
| Game module SHA-256 | `acadd5af95e975712f48b33107882503d4ae8424b8b4512d26e25f8e7f2dfd3c` |
| Atmosphere SHA-256 | `a98bd0cc2fbd55088e81e29a5679e99b2d11b05f85fa40460f6ab41d7c4421c9` |
| Capture | Inspection eye, offscreen viewport, 100% scale. Epic 2560 × 1440, Low 1920 × 1080. |
| Integrity | All 2,792 packet hashes match the key. All 120 poses match base and r48. |

**How I looked.** I opened all 120 stills singly. The viewer reduced Epic frames to 2000 pixels wide, so I checked selected doubtful regions in native crops. I compared base, r48 and current on matched sheets at 640 pixels per frame. For the clips I inspected 24 evenly spaced frames each, denser runs at doorways and turns, consecutive native crops and the final hold. A script compared every adjacent frame pair and found no isolated jump. I did not watch playback at normal speed or view every movie frame.

**Corrections to my first reading.** The red I noted on the far buildings at SJ-01-crown is painted doors and walls. The black square at SJ-05-ridge is an unlit panel inside lamp light. The broken Low edges are in base as well, so they are not regressions.

**Not opened:** the Designer's record, colleagues' reports and other scratch folders. A directory listing showed their file names only.

**Still missing:** current haze-off, figure and matte-card controls. Lamp isolation, streaks-off, drying, snow and mist. The other 75 poses, ordinary-speed playback of transitions, and the SJ-02 return walk.
