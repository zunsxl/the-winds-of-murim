# After the second readings

Two new readers saw the revised city blind, then with their keys. The [Designer](designer2-first.md) and the [Art Reviewer](art2-first.md) each read a separately shuffled packet of 34 stills and all eight walks. Both followed the warm light through the lane to the hall. Both named the same three best moments: the hall across the wet court, the doorway looking back out, and the lantern, tree and peak at the return. Their keyed verdicts, from the [Designer](designer2-assessment.md) and the [Art Reviewer](art2-assessment.md), agree that the city is clearly more mysterious and inviting than the original on both presets. Neither cleared it. This pass answers the shared faults that sit inside the fixed plan, lamps and clock.

| What they saw | Cause | Change |
|---|---|---|
| The hall and customs roofs glitter and pull the eye off the door | The wet lip on each tile was tuned for the eave overhead. At 30 m one tile is a few pixels and the lips light whole blocks | The lip keeps its full gloss to 14 m and falls to a fifth by 32 m |
| Gold pools in the corner of the court with nothing warm above them | The low sun added for the last light left a broad mirror highlight on still water | In evening rain that sun keeps its light on stone and gives 0.3 of its highlight. The new `sunSpecular` key defaults to 1 everywhere else |
| Rain marks stamped on the water at even spacing | The map of drops repeats every metre and every copy fired together | The basin's own slow noise staggers the drops and chooses which of them fall |
| Stripes like frozen rain on the single peak | The far noise was projected at a lean of 0.69, close to the pitch of the high rock, so it drew out down the slope | The projection is now plan only |
| Rain is hard to see in the air although the ground is soaked | The shorter strokes also lost strength | Stroke opacity 0.26 to 0.36, length and count unchanged |
| The spout runs dry in mid-air under a flat dark square | Drops lived 0.21 s, a fifth of the fall. The mouth was a flush panel that caught the wet sky | The five bank outlets fall 1 m to the paving. Each mouth is a dry throat behind four stones |
| The covered seat near the start is empty | Nothing had been left there | A porter's straw rain cape and bamboo hat hang behind the seat |

## Checks before the camera

- **High rock.** Of the high faces that look back at the town, the share stretched more than five times fell from 15% to 1.6% by area. This did not settle the picture. See the third readings below.
- **Rain marks.** In a plan simulation the marked share of open water falls from 6.6% to about 2.6%. No texture read was added.
- **Materials.** After a fresh launch the pixel instruction counts are 998 on Ground, 1,038 on Blend and 753 on Surface. Samplers stay at three and texture reads at 9, 15 and 7. Of the 30 instances, 24 are unchanged byte for byte. The other six change on purpose.
- **Bank walls.** A rebuild changed only faces beside the seven mouths and added the cape and hat. Hulls, bounds, outlets and the approach wall are identical. The new recess test rejects the previous walls. The cape test rejects the empty bay. The tall load and the hauling line still clear.
- **Shelter texture.** Kept at `285f55afb33a`. The new stones stand 8 cm further out, under the tray that already shades that ground. No new bake was made.
- **Placements, lamps, clock and map.** Unchanged. The map SHA-256 is still `64ccfbd356873fa5eea3dfe9b82e077feaaff1ee627876c4949c85b3145fde1a`.

## On screen

Fresh editor captures at the native sizes cover 154 stills and eight rain walks. Every launch log is clean of late lighting builds. All 6,396 walk frames match the original in camera, clock, lamps, wetness and standing water. The Low `axis` walk started 31 seconds out in wind phase, so use it for light and layout only.

| Measure | | Original | First round | Second round | This round |
|---|---|---:|---:|---:|---:|
| Hall roof standing out from its surroundings, gate walk 665–735 | Epic | 4.63% | 12.13% | 10.55% | 4.30% |
| | Low | 3.76% | 7.90% | 6.98% | 3.76% |
| Near pool in the lower left of the court, hall walk 690, median R G B | Epic | 136 152 162 | | 193 191 190 | 172 180 188 |
| | Low | 124 141 154 | | 189 181 175 | 160 164 170 |

The hall roof is as calm as in the original. The door is again the brightest thing across the court. The near pool has lost its gold and keeps a paler patch with a straight edge where the last light is cut off. On Low that patch is still slightly warmer than the sky around it. The river under the arch keeps a softer gleam. These figures locate a change. They set no artistic target.

At 17:48, before any lamp is lit, the signal tower still stands clear in the pale gap at both ends of the `axis` walk on both presets.

## The third readings

Two more new readers took the finished set blind, then with their keys. The [Designer](designer3-first.md) and the [Art Reviewer](art3-first.md) again followed the warm light to the hall without being told to. Both chose the hall reveal and the way out from amber into blue rain as the strongest moments. In their keyed verdicts the [Designer](designer3-assessment.md) and the [Art Reviewer](art3-assessment.md) each call this the best round so far, clearly more mysterious and inviting than the original on both presets, with no material regression against the second round. **Neither cleared it.** Form and air pass on most views. Surface and shelter fail on the views they name, so stages A and B both stay open.

| Request from the second round | Epic | Low |
|---|---|---|
| Glitter on the hall and customs roofs | Resolved | Resolved |
| Evenly stamped rain marks | Resolved | Resolved for the Art Reviewer, mostly for the Designer |
| Spout running dry in mid-air | Resolved for the Designer, mostly for the Art Reviewer. Faint on the return | Resolved |
| Empty seat | Resolved | Partly. The hat and cape sink into shadow on the way in |
| Gold in the court | Partly. The near pool is neutral, the far-left puddles are still tan | Partly |
| Stripes on the peak | Partly | Partly |
| Repeated bank and long plaster | Partly | Partly |
| Rain visible in the air | Not resolved | Not resolved |
| Broad flat puddles | Not resolved | Not resolved, with stipple |
| Circular lamp pools in the hall | Not resolved | Not resolved |
| D2 scale and outer tread at night | Weak | Not resolved, the worst view |
| Bucket contact and green haze | Tolerable | Not resolved |

The stretched projection explained only part of the stripes. From the hall door they have turned from slanted to vertical. The face still needs less contrast at that distance and a rougher outline.

## Recorded after the readings

Both readers listed these views as unproved. They were captured from the same build afterwards. I checked selected frames against the original. No independent reader has seen them.

- **Unlit signal.** Fourteen stills and both 17:48 `axis` walks, with every lamp weight at zero. The tower roof and platform stay clear against the pale gap.
- **Stairs.** The 816-frame `hall-steps` walk on both presets. The doors, the rafters and the calligraphy arrive in the same order as before. The hall keeps its light.
- **A passing shower.** Fourteen moments per preset on Lantern Street, from dry through full puddles to dry again. In the five moments I compared, pools fill, drain and leave the street dry. As the rain clears at dusk, the wall and the porters' ledge on the left turn more orange than in the original, most of all on Low, while the sky is still grey. Soften this with the warm stone on the bank.
- **Form and scale.** Sixty-nine neutral noon views per preset, with and without air and the scale figure. The files are verified and still need a reader.

All 8,944 frames in the twelve walks match the original in camera, clock and lamps. The [take list](closing-takes.tsv) gives the run and the SHA-256 of every walk manifest and of all 306 registered stills.

## What to do next

Both readers name the water and the missing rain as what matters most in the living image. The order below merges their two lists.

1. **Break the pools by slab.** Raised edges and joints should interrupt them without the old white rims. Start with the lane at 43 s, the court at 20–23 s and the foreground of `SJ-05-street`.
2. **Show rain against dark things.** Try eave drips and a few near streaks across posts and doorways. A stronger stroke has not been enough.
3. **Finish the peaks.** Remove the last stripes, roughen the outline and add mist at the base.
4. **Repair Low.** Neutralise the haze, lift the first shelter, and recover the D2 step and the bucket contact.
5. **Convert the last two bank outlets.** They still use the old effect. It left one hard white stroke in the Epic `SJ-02-0-out` rain still.
6. **Reshape the hall lamps** through shade or falloff. The wider shadow angle was already rejected.
7. **Show the way out of `SJ-05-street`** through wear or runoff. It still reads as a dead end.

Frame cost is unmeasured. The player, shoulder camera, clothing, combat and interface stay with the deferred Stage C. This record grants no baseline, stage or release approval.
