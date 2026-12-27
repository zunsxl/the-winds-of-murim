# Designer, round 2

The verdict as given. Picture names refer to the capture set of that round, which is not stored in the repository.

## Designer verdict, round 2: Hua Yan on foot, v0.3.0

**ACCEPT WITH NOTES, on Epic and on Low.** All five deferred-free actions read on both presets, and nothing left is heavy enough to reject. The first thing to fix is the view on the way down stairs.

**Governing rule:** the action row (visual-fidelity line 70) under AC-011. I checked it at 2 m, 3.5 m and 6 m on both presets.

**How I looked**
- A to E: every picture, as whole-frame overviews or crops of her. Most were near native size, but only some were opened as full frames.
- F and G: as sequences, with close crops of the pier, the sprint start and the stop.
- The "-again" takes match the first takes.
- The set mixes two commits. A, D, E and Epic B were taken before the change to feet and hair. I took the commit names from the index and did not check them.

### Round 1 findings

| # | Finding | Result | Pictures and facts |
|---|---|---|---|
| 1 | Low: shadows, outline, face | **BETTER** | Speckled and torn shadows are gone, and so is the brown cheek (`low/A/3.5m-recover`, `3.5m-turn`). The outline is still stepped in motion (`low/F/jog-3`, `low/G/pier-stop-2`). |
| 2 | Epic: hair dark indoors | **SAME, accepted** | From behind, hair measures 25/17/16 against timber 24/23/21 (`epic/E/room-behind`). From the front and three-quarter it is clearly pink. The room is dark there, not her. A player accepts it, but the view from behind is the usual one. |
| 3 | Hair hooks at sprint start | **BETTER** | Locks now trail separately. Small hooked tips remain at 0.13 to 0.23 s (`G/sprint-start-0133ms`, `0233ms`). |
| 4 | Arms, wrists, knees, hands | **BETTER** | Elbows are in and wrists no longer flick. Knees still close inward (`F/jog-3`, `jog-5`, `G/sprint-start-1033ms`). On stairs the hands move, but stay as fists near the hips (`F/stairs-up-jog-3`, `-6`, `-7`). |
| 5 | Orange far thigh | **SAME** | `A/2m-test-recover`, `E/room-three-quarter`. It is in the locked map, so it does not count. |
| 6 | Rest pose | **BETTER** | Arms hang closer and differ from each other. Both legs are still straight with even weight (`A/3.5m-rest`). |

### Views, each preset separately

| View | Epic | Low | Reason |
|---|---|---|---|
| Rest, turn, sprint, recover (A) | PASS | PASS | Head, hands, feet and shadow read at 3.5 m and 6 m. At 2 m the feet need the tilted view. |
| Door in and out (A) | PASS | PASS | She stands out from the timber both ways, and the prompt does not cover her. Low is flatter. |
| Face, sun (B) | PASS | PASS | Eyes, lids and mouth hold at 1.3 m. On Low, shadow edges by the nose and eyes turn orange (`near-sun-front`). |
| Face, shade (B) | PASS | PASS | On Low it is dim but still readable (`3.5m-shade-front`). |
| Walk (C) | PASS | PASS | Both feet meet the ground, with a long, clear stride. |
| Stairs up (C, F) | PASS | PASS | Feet land on the visible treads. |
| Stairs down (C, F) | PASS, note 1 | PASS, note 1 | With the view tilted, feet and treads read. In the level view they do not. |
| Jump at a jog (C) | PASS | PASS | The shadow separates and she lands on one foot. |
| Jump from a stand (C) | PASS, note 2 | PASS, note 2 | Readable but weak. |
| Low sun, backlit (D) | PASS | PASS | On Low the backlit face is dark, 66/52/44, but readable. |
| Dusk (D) | PASS, note 3 | PASS, note 3 | Her skin is overbright. |
| Night (D) | PASS | PASS | On Low at rest she is nearly a silhouette: thigh 18/19/22, ground 123/90/57. Feet and hands still read against the ground. |
| Rain, overcast (D) | PASS | PASS | She is clear against the wet and the grey stone. I saw no wet response on her skin. |
| Room (E) | PASS | PASS | See finding 2. |
| Open rack, D3-33 corner 2 (E) | PASS | PASS | **The rack does not hide her.** She fills the middle of the frame, a quarter see-through, and window light shows as a bright strip through her forehead. |
| Pier's edge (G) | PASS | PASS | She ends with only the front of her feet over the edge and does not fall. |
| Foot slide, trembling, timing | CANNOT TELL | CANNOT TELL | Stills 0.1 to 0.2 s apart cannot show it. |
| The 10 cm limit at the pier (EC-7) | CANNOT TELL | CANNOT TELL | It needs the measured position, not a picture. |

### Movement as a whole: BEHIND the target

This mark is provisional. The standard has no movement clip listed, so I judged from stills and the movement baseline.

- **What holds:** the sprint start drops and drives. Steps land on the treads. The sprint stop plants, then rises.
- **What keeps it from level:** knees close inward, the hands are always fists, and the jump from a stand has little push or landing weight. I also see no lean back to brake (`G/sprint-stop-2` to `-4`).
- **Why not well behind:** no broken pose, no visible tear, and weight shows in the start and the stop.

### What a player notices first as wrong

1. Jogging down stairs, she sinks into the lower part of the picture.
2. At dusk, her skin glows more than anything around her.
3. From behind, her calves look paler than her thighs, with a line at the knee, like stockings.

### Fixes, in order of weight

1. **View down stairs. Implementer (camera).** At a jog the top of her head sits about 62% down the frame, against about 43% on flat ground. She is cut at the hips, and the next treads are out of view (`C/stairs-down-jog`). From the side the standing foot leaves the frame (`F/stairs-down-jog-3`, `-8`). The follow point should keep up with her. Do not tilt the view for the player.
2. **Jump from a stand. Character Artist.** At the top she stands in the air on flat soles with bent knees (`C/jump-stand-top`). She needs a clear stretch, then a deeper landing.
3. **Skin at dusk. Technical Artist, with the Character Artist.** On 62 to 74% of her leg skin the red channel is at its limit, against under 2% of the whole picture (`D/dusk-rest`, `dusk-jog`). Adjust how the skin answers light, not the map.
4. **Low only. Technical Artist.** Lifted soles turn flat black where Epic keeps them brown (`low/F/jog-4`, `low/G/sprint-stop-3`). A small hard black dash sits on the back of the costume (`low/A/3.5m-rest`). The outline is stepped in motion.
5. **Line at the knee. Character Artist.** In overcast the tone jumps from 210 to 225 on Epic and from 193 to 216 on Low. The approved render has no such jump. Compare surface normals with the approved file in the same light. If it lies in the locked mesh or map, it is the owner's decision.
6. **Knees, fists, hooked hair tips. Character Artist.** See findings 3 and 4.
7. **Pier. Implementer, with the Character Artist.** At 0.2 s her front foot stands on air beyond the edge (`G/pier-stop-2`). She then holds a forward lean with bent knees, as if about to jump.

**For the owner**
- **Fade distance:** may the fade start nearer than 1 m, so she stays solid in a corner like the rack's?
- **Dark flecks:** small ones show beside the straps on Epic (`E/corner-rack-rest`, `E/room-front`). The standard wants clean skin, but the map is locked.
- **Movement clip:** one must be listed before anyone can give a final movement mark.

None of these seven fixes needs a third full round. Repeat the affected views on both presets, and add a short clip at normal speed for stairs down, the jump from a stand and the pier.
