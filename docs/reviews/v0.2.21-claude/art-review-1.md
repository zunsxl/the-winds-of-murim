# Shuangjin v0.2.21-claude · Independent art review 1

**PROC-004 · 25 December 2026 · Round 3 captures**

| Stage | Verdict | Deciding reason |
|---|---|---|
| A · Form and air | **Fail** | SJ-03 shows no water on the right in any condition. SJ-02 has see-through holes and unfinished wall ends on the required walk. Fog-off, scale figure and motion evidence is also missing. |
| B · Surface and shelter | **Fail** | Rain pools under two roofs. Warm light with no visible source crosses the bank walk. Hall timber and cloth are lost to black at noon. Streaks-off and wet-noon controls were not supplied. |
| C · Playable world | **Deferred** | Uncooked `-game` captures, inspection camera, no character or combat. It cannot be judged from this set. |

The city is a very large step up from `tests/playtest/baselines/v0.2.0`. Streets now have real frontages, levels, trades and distance. The failures are mostly local and fixable. They are still the kind a player walks straight into.

## What was reviewed

- **Epic:** 223 stills, 2560 × 1440. Every view was seen in dawn, noon, rain and night on contact sheets. All 54 noon views except `overview-north` were opened singly, as were nearly all rain views and a sample of dawn, night and snow. Suspect areas were cropped at 1:1. Eight views were tested in greyscale.
- **Low:** `Saved/Review/round3/low/` is empty. I used 100 stills (the 25 SJ views, four conditions) found part-written in `Saved/PlaytestCaptures/crossings/low/`. Eight views were studied on sheets, not at full size. The other 29 views have no Low evidence.
- **Motion:** all five contact sheets are black (mean luma below 0.2 of 255). The source frame folder disappeared during the review, before I could open a frame. **No motion was reviewed.**
- **Capture record:** the metadata file opened has pose, FOV, preset, clock and weather. It has no build SHA, map revision, EV100, sun elevation, wetness or puddle value.

Pixel regions below are native, written x0–x1, y0–y1. Causes are inferred from images unless a file is named.

## SJ views

| View | A | B | Finding | Proof |
|---|---|---|---|---|
| SJ-01 crown | Pass (stills) | Pass (stills) | Court hidden. Landing, paired red lamps and tower give three clear steps. Legible at night. | `SJ-01-crown__rain.png`, `SJ-01-crown__night.png` |
| SJ-01 landing | Pass (stills) | Pass (stills) | Next turn reads. One street's kerb cuts diagonally across the other. | `SJ-01-landing__rain.png`, `SJ-01-landing__noon.png` |
| SJ-01 arch | Pass (stills) | Fail | Arch and mist are excellent. A hard pale disc surrounds the skiff. | `SJ-01-arch__dawn.png`, `SJ-01-arch__noon.png` |
| SJ-02 walk | **Fail** | **Fail** | Two pinches, a real bend and the gate reveal work. Holes, hollow wall ends and floating coping do not. Unmotivated amber in rain. Continuous sweep blocked. | `SJ-02-0-out__noon.png`, `SJ-02-1-out__noon.png`, `SJ-02-1-back__rain.png` |
| SJ-03 centre | **Fail** | **Fail** | The unlit tower is small but clear at noon and dawn, so the landmark passes. The required water on the right is walled off. | `SJ-03-centre__noon.png` |
| SJ-03 mid, west | Blocked | Blocked | Tower gone at both. E285 is about 5 m off the axis, outside the ±4 m strip, so loss there is allowed. The clip position between E291 and E285 was not logged. | `SJ-03-mid__rain.png`, `SJ-03-west__noon.png` |
| SJ-04 court, both doors | Pass (stills) | Pass (stills) | The hall is the unmistakable threshold. Stair and entry read. | `SJ-04-court__rain.png`, `SJ-04-open-court__rain.png` |
| SJ-04 hall and exit | Blocked | **Fail** | The rain exit is right: cool, brightest, obvious. At noon wall, frame and dark robe merge. No figure or staff-in-hand test. | `SJ-04-open-exit__rain.png`, `SJ-04-open-exit__noon.png` |
| SJ-05 street | Deferred | Blocked | Strong occupied threshold. No open ridge in this pose. | `SJ-05-street__rain.png` |
| SJ-05 ridge | Deferred | Blocked | Meets the composition: wet oblique route, ridge, local warmth. **Wet noon at the same pose was not supplied**, so the view cannot clear. Lock this pose as the anchor. | `SJ-05-ridge__rain.png`, `SJ-05-ridge__noon.png` |

## Required visual checks

| Check | Verdict | Finding | Proof |
|---|---|---|---|
| Depth | **Blocked** | Stills separate near eave, street, trees and ridge, also in greyscale. No fog-off set, parallax pan or matte-card ratios. At night the bank behind the arch nearly merges. | `lane-D6-climb__rain.png`, `arrival-boat__dawn.png`, `arrival-gap__night.png` |
| Occupation and originality | **Pass**, with exceptions | Loom court, tea tables, scales and net repair are specific. No copied reference layout. The quay and D3 west lane show stock but little current work. | `well-court__noon.png`, `inspection-yard__noon.png`; weak: `lane-D3-west__rain.png` |
| Action | **Deferred** | No character, opponent, weapon or HUD. | None supplied |
| Shelter | **Fail** | Gallery and shop floors do stay matte. The canopy at the inspection yard and part of the west gallery hold puddles. Thin light slots show beside a hall column. Crossing on foot is blocked. | pass: `market-lane__rain.png`; fail: `inspection-yard__rain.png`, `SJ-04-open-exit__rain.png` |
| Rain | **Fail** | Dark joints, puddles and wet stone carry the weather without relying on streaks. Puddle shapes are artificial and ripples appear in the sky. Streaks-off pair not supplied. | `SJ-02-3-out__rain.png`, `tower__rain.png` |
| Light sources | **Fail** | Selective lamps at the hall and SJ-05 are right. Bank walk, plinth joints and one blank wall are lit with no emitter in view. | pass: `SJ-05-street__rain.png`; fail: `SJ-02-1-back__rain.png`, `lantern-workshops__rain.png` |
| Motion and weather | **Blocked** | Black motion sheets. No ramps, onset, clearing or cultivation effect. | `walk-out.jpg`, `rain-street.jpg` |
| Epic and Low | **Fail** on the partial Low set | Low keeps navigable shapes. It washes one bank-walk view amber in every condition, noon included, and flattens the hall. | Low `SJ-02-2-out__noon.png`, `SJ-02-2-out__night.png`, `SJ-04-hall__noon.png` |

No image sampled had meaningful highlight clipping (0.1% or less of pixels at luma 245 and above). Black crush is the exposure problem.

## Against the references

The layout answers the rain-street reference: dark eaves, a pale sky gap and one warm door. *Phantom Blade Zero* still has much stronger tonal grouping. Its near roofs join into one dark mass and its far ridge falls away in clear steps. Here every wall, tile and slab carries similar mid-grey contrast, so rain views flatten. Quieter plaster and wood would do more than extra haze.

## Ranked defects

| # | Image and region | What is wrong | Why it matters | Owner | Fix |
|---:|---|---|---|---|---|
| 1 | `SJ-03-centre__noon.png` 1390–2560, 390–1030 | Continuous walls hide all water to the right of the tower. | Fails a written SJ-03 result. The player loses the harbor bearing. | survey, infra | Open or lower the screen run below the +11.6 m eye line where it hides the channel, then recheck that the court stays hidden. The +15 m screens and this requirement may conflict. If so, get a design ruling. |
| 2 | `SJ-02-0-out__noon.png` 1498–2138, 144–624 and 0–640, 848–1328; `SJ-02-1-out__noon.png` 1536–2176, 16–496; `SJ-03-centre__noon.png` 1695–1735, 690–950 | Sky through the wall, a black void behind a buttress, rubble shells with no core, floating coping, an open slot between wall runs. | The main pilgrim walk looks like a stage set. | infra | Cap every wall end, seat coping on the wall head, overlap runs at joints. Add a check for open boundary edges. |
| 3 | `market-turn__noon.png` 115–755, 848–1328; `lane-D2-north__rain.png` 1780–2040, 890–1020 | Porch steps are folded sheets with no sides and a void beneath. | Seen at foot level beside a main turn. | houses | Close risers, cheeks and undersides. Bed the lowest step in the ground. Rebuild every use. |
| 4 | `SJ-02-1-back__rain.png` 640–1280, 80–560 and 1600–2240, 822–1302; `SJ-01-arch__rain.png` 704–1344, 822–1302 | Amber rakes the walls and water at 18:30 in full rain. No emitter in view. It is absent in the matching night view. | Warmth stops meaning an occupied door. | engine | The rain-dusk profile already sets a cool 0.2 lux sun, so check whether the low sun is reddened by the atmosphere or left over from the clear state. Remove its direct contribution under full overcast. |
| 5 | `lane-D6-shore__rain.png` 540–960, 960–1440; `lane-D4-back__noon.png` 576–1216, 720–1200; `lane-D3-hill__noon.png` 512–1152, 960–1440 | Paths sit in raw, square-cut trenches. Slabs overhang the edge and leave black holes. | A trip line along ordinary lanes and the most repeated ground fault. | survey, infra | Grade verges to the kerb within 5 cm, or build a real drain with sides and floor. Cull slabs crossing the edge. |
| 6 | `inspection-yard__rain.png` 64–704, 960–1440 and 960–1600, 960–1440; `SJ-03-mid__rain.png` 1203–1843, 900–1242 | Reflective puddles under a canopy and under the gallery roof. | Shelter is no longer a readable rule. | surfaces, engine | Rasterise every cover into the wetness mask, pull puddles 0.5 m inside the drip line, then feather damp. |
| 7 | `SJ-02-3-out__rain.png` 870–2180, 1000–1440; `inspection-yard__rain.png` 960–1600, 960–1440 | Puddles are hard C and L shapes repeated slab by slab. | Reads as torn paper, not standing water. | surfaces | Drive puddles from a world-space low point crossing joints. Use slab height only to break the edge, with a wide damp falloff. |
| 8 | `SJ-04-open-exit__noon.png` 0–470, 340–920 and 2150–2560, 340–920 | Walls, frames and dark robe sink together. About 28% of the frame is at luma 8 or below. Paper is evenly cream. | A dark sleeve or staff would vanish by day. | engine, surfaces | Restore sky and floor bounce, lift the indoor toe slightly, shade paper by its outdoor light and ribs. No hidden fill lamp. |
| 9 | `SJ-02-4-out__noon.png` 473–1113, 182–662; `SJ-03-mid__rain.png` 1790–2560, 270–760 | Gallery knee braces stop in open air below the beams. | The structure is false at head height in the court. | infra | Extend each brace to the beam soffit with a seated joint, or remove it. |
| 10 | `shrine__noon.png` 512–1152, 886–1366; `lane-D6-climb__noon.png` 1920–2560, 960–1440; `tower__noon.png` 1060–1220, 1000–1440 | Shrine forecourt has a raw sunken pit, the climb has broken rock and earth wedges, a rail leans loose at the tower stair. | The sacred landmark looks unfinished on arrival. | landmarks, survey | Level and pave the forecourt, or build the basin with kerb and drain. Remove the wedges and seat the rail on posts. |
| 11 | `wharf-hoist__rain.png` 0–2560, 0–700; `shrine__rain.png` 0–1900, 0–560 | Rain sky is swirled like marbled ink. | Dominates every open view and contradicts a soft overcast. | engine | Cut the distortion and contrast. Use a broad gradient with a few slow, low cloud masses. |
| 12 | `tower__rain.png` 1651–2291, 0–480; `lane-D4-south__rain.png` 1110–1420, 620–650; `SJ-03-mid__rain.png` 1260–1790, 990–1010 | Ripple rings float in the sky. White streaks run horizontally across lanes and under the roof. | Immediately breaks rain and distracts from action. | engine | Spawn ripples only on upward ground hits. Kill runoff ribbons with no eave or downward velocity. |
| 13 | `SJ-04-hall__noon.png` 2040–2320, 760–860; `lane-D2-north__rain.png` 1900–2010, 750–810 | Incense smoke and food steam are small opaque white blobs. | Looks like missing effects at two focal props. | dressing, engine | Replace with thin, lit, soft-edged wisps with low opacity. Cut them until ready. |
| 14 | `wharf-quay__noon.png` 64–704, 144–624; `lane-D4-south__noon.png` 102–742, 208–688; `lantern-workshops__noon.png` 1920–2560, 182–662 | Drips restart in hard horizontal bands. Quay plaster shows zigzag tile seams and camouflage patches. | Blade and figure lose their quiet background. The repeat is visible on most streets. | surfaces | Start drips once, under real ledges. Halve stain contrast, remove tile rotation seams and leave most of each wall plain. |
| 15 | `wharf-yard__noon.png` 115–755, 784–1264; `SJ-04-court__noon.png` 480–1630, 230–300; `lane-D3-west__rain.png` 2300–2560, 165–890 | Wood grain has thick black cracks and the same knot repeats along beams and posts. | Crates and columns shrink to toy scale. | surfaces | Reduce grain scale and black depth. Offset UVs per piece and keep knots to a few boards. |
| 16 | `lane-D5-garden__noon.png` 1113–1753, 681–1161; `lane-D4-south__noon.png` 563–1203, 860–1340; `lane-D6-shore__rain.png` 260–920, 740–890 | Ivy is a flat slab hanging free of the wall or laid on it like turf. | Eye-level plants look like cards in the best lanes. | nature | Project stems onto the wall, vary leaf depth and break the outline. Delete unsupported cards. |
| 17 | `SJ-02-3-out__noon.png` 1425–1820, 650–890 | A bamboo screen stands across the final turn, leaving a narrow visible slot. | The gate reads as a dead end when lamps are off. | dressing, infra | Move or halve the screen. Show paving and court light through the 4 m opening. |
| 18 | Low `SJ-02-2-out__noon.png`, `SJ-02-2-out__night.png` whole frame; Low `SJ-04-hall__noon.png` | Unmotivated amber wash on both walls, in all conditions. The hall is evenly blue-grey. | Low loses light hierarchy and shelter. | engine | Remove that fill. Tie remaining Low fills to an occupied source, time of day and small radius. |
| 19 | `wharf-quay__night.png` whole frame; `market-lane__night.png` 1700–2560, 200–1100 | The quay has one barred window for a cue. The foreground counter is nearly black. | The working port has no destination after dark. | landmarks, dressing, engine | Light one duty door at the sheds and one dim shop lamp behind the counter. Keep dark intervals. |
| 20 | `market-turn__snow.png` 960–1600, 400–880; `SJ-05-street__snow.png` | Snowflakes are large six-point sprites. Benches and tables stay bare. | Turns a quiet weather state into clip art. | engine, surfaces | Use small soft flakes with motion blur. Add snow to exposed upward faces and keep covered faces clear. |
| 21 | `wharf-quay__rain.png` 0–915, 715–1010; `tower__rain.png` 350–1110, 1110–1440 | Rubble texture is wrapped onto cut blocks and stair treads. | Joints contradict the masonry and the step nose is camouflaged. | surfaces, landmarks | Use dressed ashlar on blocks and treads. Reserve rubble for modelled rubble walls. |
| 22 | `lane-D2-south__rain.png` 280–960, 780–1100; `lane-D5-upper__rain.png` 480–960, 580–1040; `well-court__rain.png` 110–560, 720–800 | Washing, dyed cloth, baskets of food and spinning gear stay out in heavy rain. | People appear not to notice the weather. | dressing, engine | Give exposed perishables a dry-weather state. In rain cover them, move them under eaves or remove them. |
| 23 | `SJ-01-arch__noon.png` 51–691, 758–1238 | Hard pale disc round the skiff and black cracks at the arch springing. | Spoils the signature view at the waterline. | surfaces, infra | Mask the shoreline foam near the hull, soften the water edge and close the springer joints. |
| 24 | `lane-D1-freight__rain.png` 1120–1410, 840–920; `SJ-01-landing__noon.png` 1000–1330, 1130–1290 | Kerbs run straight across merging streets. | Carts and players meet a barrier where the route should open. | infra | Union street outlines before generating kerbs. Lay one resolved paving fan at each junction. |
| 25 | `lane-D1-freight__noon.png` 0–640, 758–1238; `SJ-04-hall__noon.png` 1779–2419, 528–1008; `inspection-yard__noon.png` 100–420, 1110–1350 | Baskets shed flat flaps, the hall scroll is three black bars, sacks are faceted, robes are folded cards. | These sit within 3 m of the player and repeat. | dressing | Close basket weave, paint believable brush characters, smooth and sag sacks, give robes thickness. |

## Evidence needed for review 2

1. Fog-off and controlled-air pairs with a scale figure, a sideways pan and the matte-card ratios.
2. Rain with streaks off and wet noon at the locked `SJ-05-ridge` pose. Keep dry noon.
3. Readable motion for both SJ-02 directions, SJ-03 E291 to E285, and outside to hall to outside.
4. The full Low set in the named folder at 1920 × 1080.
5. Capture records with build, map revision, EV100, sun elevation, wetness and puddle values.

## Five strongest images

1. `SJ-01-arch__dawn.png`: low mist, warm stone and an open arch give the city its signature.
2. `SJ-05-ridge__rain.png`: closest answer to the reference, with route, shelter, trade and ridge in one frame.
3. `SJ-02-0-back__rain.png`: red lamps, houses and tower make a clear chain of destinations.
4. `SJ-04-court__rain.png`: one warm hall across cool wet stone, with an obvious way in.
5. `arrival-boat__dawn.png`: the hoist, roofs and layered hills identify the port by silhouette.
