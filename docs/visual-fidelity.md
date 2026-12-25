# The Winds of Murim · Lighting and atmospheric depth

**Art direction for grounded Yunchuan · Edition 02 · 25 December 2026**

[Compare the reference frames and game captures](references/visual-fidelity/index.html) · [Research and Unreal implementation](references/visual-fidelity/research.md) · [World guide](art-direction.md) · [Shuangjin drawings](shuangjin-architecture.md)

**Let the player see the next step in shadow and the next destination through haze.** Stand behind a traveller at the lip of a covered street. The nearest tiles should feel heavy enough to shelter under. Across the lane a hand has just pulled a bench out of the rain. Beyond the roofs, one mountain fades into cloud. The player should be able to point to the dry way through before a lamp comes on.

Take the contrast between intimate shelter and open distance from *Phantom Blade Zero*. Build the shapes, occupations and routes out of Yunchuan's own history. Keep the martial world inhabited, seamless and responsive to time and season. These rules govern future grounded work under [DEC-164 and DEC-165](decisions.md#world-art-direction-and-shuangjin-redesign). Carry forward [DEC-152’s lighting and shelter principles](decisions.md#shuangjin-canal-lighting) while allowing the old canal layout to change. The [Radiant Celestial Courts](art-direction.md#9-three-stage-cultivation-language) retain their own art direction.

## How agents should use this guide

Use this file for lighting, weather and atmospheric depth. Pair it with the [world art guide](art-direction.md) for the full visual target, including architecture, surface craft, characters, animation and regional identity. Before changing a scene, identify the intended player view, its stage and the specific visual problem. Keep the starting capture and compare the same walk afterward. A lighting review alone cannot establish overall fidelity.

## What the artist should build

| Element | Direction | What breaks the illusion |
|---|---|---|
| Composition | Frame a dark near edge, a useful middle distance and an isolated destination. Reveal the next action before the whole route. Check both directions at shoulder height. | A central avenue that explains the whole city, or a hidden step the player must guess at. |
| Light | Show where the light enters and what stops it. Use a roof return, a deep lintel and reflected sky on stone to model the threshold. Leave breathing room between warm sources. | A bright wash under every eave, a camera-following fill, identical garlands down the street. |
| Air | Keep the first weapon exchange clear. Let distant surfaces lose fine detail and color contrast before their large silhouettes disappear. Place low mist where water and cool hollows collect it. | A single gray veil, a bright outline around cutouts, haze that shifts as the player crosses a door. |
| Materials | Preserve the contrast between pale mineral plaster, weathered timber, gray tile, cloth and dressed stone. Show the drip line, porous edges and puddle basins at walking distance. | Blackening plaster to hit a histogram, wet metal-like paving, identical gloss inside and out. |
| People and movement | Read the hand, blade and leading foot against the surface immediately behind each. Try both dark and pale robes. Show trade, training and repair in the spaces people use. | A permanent rim light, a deserted ruin in every district, a bright technique that conceals an attack. |

### Rain street · Shuangjin

![Original Shuangjin study with a martial traveller approaching a wet court under dark eaves](references/art-direction/shuangjin-rain.png)

**The sky is the broad light. The occupied door is the warm accent.** Take the player from the south bridge into the narrow bank walk, past a recessed work bay and out into the practice yard. Interrupt the reflection at each tilted slab. Let the wet side of a post catch silver light while a wrapped staff under the roof stays dry. Give the far bank a quieter edge than the foreground. A sunlit limewashed wall may be brighter than the mountain behind it.

At noon, remove the lamps and check that the dry route, inhabited counter and exit remain obvious. At dusk use warm oiled paper, amber spill and occasional cinnabar at a consequential entrance. Keep a dimmer source behind the door. Only a few streaks should catch the eye against shadow. Turn off the streaks and the eave runoff, wet joints and ripples should still say rain.

Study the [rain street reference](references/visual-fidelity/index.html) for the sky gap, asymmetric roof lines and restrained warmth. Give Shuangjin its own working life and street plan.

### Low sun · Goldrice

![Original Goldrice field study with a traveller beside a water crossing and windblown grain](references/art-direction/goldrice-wind.png)

**Light the tips of the grain and keep the earth cool beneath it.** Leave a shaded sluice, cross one glinting irrigation cut and find a single vertical landmark between staggered banks. Give the traveller a clear outline against moving stalks. Let cloth, reeds and ripples agree on the wind. Turn away from the light and check that the color of soil, cloth and foliage returns. Reject a uniform sepia wash.

Study the [low sun reference](references/visual-fidelity/index.html) for the narrow strip of glint, near cover and receding land. A coastal dawn translates these relationships into rope, a sail against sky and silver water under an arch. At noon judge material color. At night keep the path cool between occupied doors. Preserve alpine clarity, distinct snow forms and regional weather. In the martial world, qi briefly lights nearby material while the next attack remains visible.

The illustrations above are [original concept studies](references/art-direction/prompts.md). The two owner-supplied frames remain local reference material. The board shows original Murim concepts by default. Use **Load original WebP** with the matching frame to inspect the source. Never ship them, use them as textures or trace their layouts, props or characters. [Evidence and limitations](references/visual-fidelity/research.md#evidence)

## Required visual checks

**Review each location in stages.** Agree on the stage, views and controls before the first capture. A failed required view stops that stage for that location. Missing required evidence is **blocked**. Future locations and later-stage checks are **deferred**, with the dependency recorded. They neither pass nor hold up unrelated milestones. No packaged build has cleared this standard yet.

| Stage | Required work | What a pass permits |
|---|---|---|
| A · Form and air | Test neutral geometry without fog, then controlled atmospheric layers, grayscale and a moving return view. Use a 1.6 m eye-height proxy and scale figure. For the first Shuangjin blockout use SJ-01–03 and the SJ-04 room geometry. | Proceed to material trials on that route. A separate field strip tests backlight while Goldrice remains unbuilt. |
| B · Surface and shelter | Check the dressed route in dry daylight, rain and at night. Test occupation, thresholds, source falloff, wetness and exposure in both directions. Add SJ-05 when building the tea gallery. Check the field in wind and backlight on its own schedule. | Proceed to playable review for the tested location. A field strip or inspection camera cannot clear Stage C. |
| C · Playable world | Repeat applicable A and B checks in the packaged location. Add playable motion and combat at 2 m and 6 m, light and dark clothing, actual HUD, time and weather changes. Include the real GR-01 for Goldrice. | Eligibility for independent PROC-004 review. Only that review can clear final visual acceptance. |

Check Epic 2560 × 1440 and Low 1920 × 1080 from Stage A onward. Judge composition on both. Low must preserve navigable shapes, light hierarchy and shelter without depending on volumetric fog or Lumen. Stage C requires real gameplay. For each earlier stage test the applicable rows below with the available proxy.

| Check | Required evidence | Reject if |
|---|---|---|
| Depth | At the stage camera, identify near cover, middle route, far terrain and a separate sky opening in color and grayscale. Pan far enough for parallax to expose the layers. | Two planes merge, haze follows the camera, a flat backdrop substitutes for a traversable bank, or a roof tangent cuts the landmark. |
| Occupation and originality | At each inhabited stop, identify a local task, a repair or sign of recent use, and a route that still reads with practical lights off. In A reserve the working space. In B and C show the evidence. | Generic ruin dressing, a copied reference layout, or a lit door with no usable space behind it. |
| Action | At both 2 m and 6 m framing, turn and walk with both dark and pale cloth, a weapon, an opponent and a ground shadow. Check the head, weapon hand, leading foot, opponent's attack and step nose. | Any one disappears in silhouette, bloom, streaks, particles, eye adaptation, excessive blur or black crush. A painted rim or camera light cannot rescue it. |
| Shelter | Walk outside → under the eave → furnished room → outside, then reverse. Keep the exterior legible through the opening and a dark sleeve separable from timber. | A post halo, leaking sun, indoor streak, wet protected floor, flipped normals, floating contact, brightened empty corner or sudden exposure jump breaks the crossing. |
| Rain | Run rain, turn only the precipitation sprites off, then run a dry control at the same pose. Show drains, matte sheltered material, wet joint, puddle and ripple. | The entire lane mirrors, the dry and wet states differ only in tint, rain fills the sky like white wires, or the shot stops reading as wet with streaks off. |
| Light sources | In grayscale identify which threshold is occupied. Check the source, lit planes and falloff on the correct side of a post, also with the emitter just off screen. | All fixtures have equal priority, highlights lose the paper ribs, illumination passes through walls or a reflection is the only navigation cue. |
| Motion and weather | Review normal-speed motion, pauses, the return path, dawn and dusk ramps, storm onset, clearing, snow and a cultivation effect crossing a dark doorway. | Trails follow a blade or lamp, clouds pop, shadows detach, distant geometry shimmers, the mist switches at a doorway or a weather change erases the route. |

### Proving atmospheric depth

First require a convincing foreground, route and silhouette **with haze disabled**. Walk sideways and forward so the layers separate by parallax. At fixed exposure compare air off and on. In a companion test lane measure the light-minus-dark difference on identical matte pairs at **6, 35, 100 and 253 m**, in linear light before tone mapping. Divide each difference with air by the difference without air at the same distance. Keep illumination, apparent card size and sky capture fixed. Repeat to establish variation. [Detailed setup](references/visual-fidelity/research.md#isolating-depth)

Record the ratios for each preset alongside the walk. In rain, look for clear nearby action and progressive loss of fine contrast with distance, while the unlit signal survives. Investigate a flat response, abrupt jump or strong near loss before advancing. Reject a scene where the layers exist only after grading. A 90% near-retention trial is provisional. No numerical threshold grants or denies art acceptance.

## Capture route and review record

Use [Study 02, section 02A](shuangjin-architecture.md#02a--south-crossing-to-the-practice-yard) coordinates in metres east and south. Heights below are **surface** datums. Stage the camera from the actor, never at the floor. The first blockout covers the crossing, last turn, yard and one room. The complete lighting review also needs the other views when they exist.

| View | Repeatable setup | Required result |
|---|---|---|
| SJ-01 | South crown E168.634 S344.902 +8 → landing E183 S388 +5.6. Clear dawn and rainy dusk. | No practice floor at crown or landing. Distinguish the low arch, the skiff line, the landing and the next light. |
| SJ-02 | Walk E210 S367 → E250 S307 → E264 S286 → E274 S271 → E274 S259 → E280 S259. Turn toward the hall. Repeat in reverse. | Before adding fog, compare the 115 m straight and tall wall with a stepped edge and a real bend. Require two pinches around open water and no fortress face. For each variant sweep continuously both ways from E264 S286 through the gate. Keep the main yard reveal at the gate and preserve SJ-03. Document small glimpses and the separate high-street view. |
| SJ-03 | At E291 S259 +10, face the signal at E151 S470, then move to E285 and E282 on the same line of paving. Dawn, rain, night. | Identify the unlit tower from the centre through the 8 m protected strip over 253 m. Water reads on the right. Log where the outer wall clips the view on the west, without requiring sight from every position. |
| SJ-04 | From the court enter the hall along S259. Cross the 2 m apron, 2 m stair run and internal veranda to +10.9. Test both door states. | A foot, dark sleeve, staff and the exit read together. Use written dimensions over the schematic stair section. |
| SJ-05 · street anchor | Stage an occupied frontage on the D4 approach near the tea gallery. Look obliquely along the wet route toward an open ridge, with one occupied threshold beside the route. Spring rain at 18:30, then dry and wet noon at the identical pose. | Lock the pose before tuning. Assess local warmth against adjacent timber. Keep the noon lamp schedule intact. No required sky value or red quota. |
| GR-01 · field anchor | Use an autumn field strip. Compare the current rendered sun with isolated 10° and 6° trials from the sluice, with grass, water and a distant roof. Repeat at noon and facing away. | Record simulated and rendered elevations. Check shadow stability and wind. Require the final field to work on the production solar cycle without overrides. |

Use the actual simulation phase and verify the sun's elevation and the lamp weight at capture. If an initial staging time cannot yield the intended light, record and freeze the revised fixture before comparisons. Grounded regional variants retain their own weather. Snow needs distinct white forms and an unfrozen navigable edge where appropriate. Clear mountain air can show longer distances. Night needs readable dark intervals between sources. See the [solar discrepancy and test plan](references/visual-fidelity/research.md#solar-direction).

1. **Diagnostic.** Begin with dry neutral forms. At the ghost camera use a measured 1.6 m eye-height proxy and dark scale figure. Label it provisional. A proxy can test geometry and fog. Only a playable shoulder pass can clear the action gate.
2. **Evidence.** Record build SHA, map revision, preset, resolution, FOV, actor and camera transforms, shoulder distance, season/day/tick, seed, weather history, current wetness and mist, adaptation state, graphics overrides and frame ID. Keep a settled start, continuous walk, turn and settled return. Save matching diagnostic buffers separately. No retouching, letterbox, photo mode, hidden replacement lights or rescaling.
3. **Repeatability.** Save an identical-pose clean pair after two independent resets. At steady weather and frozen time, verify convergence on a static matte patch away from leaves and speculars. Investigate a drift above 5 luma codes between settled medians as a diagnostic. Log actual EV100 to distinguish adaptation from wind or simulation drift. Review transition footage even when the endpoints match.
4. **Decision.** Run Epic 2560 × 1440 for visual acceptance and Low 1920 × 1080 for completeness. Low must retain the route, shelter, distant silhouette, readable attacks and weather differences without relying on Lumen or volumetrics. Preserve preset switching. A cold independent art review compares the packaged captures, motion and source plates under PROC-004. Log one verdict per view, failure, owner, and next required capture. Keep the existing packaged baselines and open findings intact.

## Diagnostic sampling

The [offline board](references/visual-fidelity/index.html) compares measurements from both references with eight archived v0.2.15 game views. The sample areas refer only to the verified source images. Their compositions, surfaces and camera conditions differ. The board records display values for discussion. Flat patches, blur and a contrast curve can imitate those values without creating depth. Use the walk, matte cards and local edge checks to decide.

For an optional Epic comparison, choose the corresponding scene, load an unaltered HUD-free 2560 × 1440 SDR sRGB PNG and mark eight separate rectangles of at least 8 × 8 pixels. Use near cover, middle bank or wall, far ridge, adjacent sky, traveller, ground, focal object and its immediate surround. The object is the threshold light or distant landmark. Lock the regions before tuning. Reuse only after verifying camera and subject registration. For a moved subject record a new control. Inspect the silhouette against its actual background, paper color against its support, and ridge against adjacent sky in motion. Ground brightness or unrelated red cloth cannot prove these relationships.

Save the board JSON and a separate capture record, both bound to the PNG's SHA-256. Supply the record as UTF-8 JSON with the following fields. Copy the values from the recorded run. Keep the full evidence log above with the pair.

| Fields | Format |
|---|---|
| `sha256`, `build`, `mapRevision`, `view`, `preset` | PNG digest, full Git SHA, map revision, fixture ID and `Epic` |
| `camera`, `fov` | Six numbers in order X, Y, Z in cm, pitch, yaw, roll in degrees. Horizontal FOV in degrees. |
| `ev100`, `sunSimDeg`, `sunRenderedDeg`, `wetness`, `puddle` | Numeric exposure, both sun elevations in degrees and normalized surface values |

Use Python 3.10+ with Pillow and NumPy ≥1.22 from the repository root.

```powershell
python tools/art/visual_fidelity.py --check
python tools/art/visual_fidelity.py --evaluate street street.png street.json capture.json
python tools/art/visual_fidelity.py --evaluate field field.png field.json field-capture.json
```

[The tool](../tools/art/visual_fidelity.py) reports descriptive measurements. It validates file identity and structure. The reviewer verifies registration, metadata accuracy and color space. Invalid evidence returns a nonzero status. Exit zero means the data were processed. A clean checkout verifies the pinned [reference measurements](references/visual-fidelity/measurements.js) and remeasures eight archived captures. For source verification place the two supplied originals in the board directory as `field.webp` and `street.webp` locally. Both are ignored by Git. `--write` requires both and is reserved for intentional refreshes. Review any change to the pinned digests.

Luma Y′ uses 0.2126 R′ + 0.7152 G′ + 0.0722 B′ on encoded 0–255 channels, rounded half up. Percentiles use nearest samples. RGB medians are separate. Inspect channel clipping in the original. These display values cannot substitute for the linear card measurements.
