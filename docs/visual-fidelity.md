# The Winds of Murim · Lighting and atmospheric depth

**Art direction for grounded Yunchuan · Edition 03 · 25 December 2026** · [DEC-167](decisions.md#visual-production-contract)

[Compare Phantom Blade Zero with the Murim concepts](references/visual-fidelity/index.html) · [Research and Unreal implementation](references/visual-fidelity/research.md) · [World guide](art-direction.md) · [Shuangjin drawings](atlas/cities/shuangjin/architecture.md)

**Let the player see the next step in shadow and the next destination through haze.** Stand behind a traveller at the lip of a covered street. The nearest tiles should feel heavy enough to shelter under. Across the lane a hand has just pulled a bench out of the rain. Beyond the roofs, one mountain fades into cloud. The player should be able to point to the dry way through before a lamp comes on.

Take the contrast between intimate shelter and open distance from *Phantom Blade Zero*. Build the shapes, occupations and routes out of Yunchuan's own history. Keep the martial world inhabited, seamless and responsive to time and season. These rules govern future grounded work under [DEC-164 and DEC-165](decisions.md#world-art-direction-and-shuangjin-redesign).

For the [Radiant Celestial Courts](art-direction.md#garden-of-immortals), judge the floating garden and Rime Peak together. The peach canopy and pavilion roofs should stand out at the same exposure as the snow. Keep detail in the waterfalls as they pass into cloud. Check that gold trim reads as metal and that soft light at a doorway leaves the threshold visible.

## How agents should use this guide

For a character or costume change, pair these scene checks with the [character model minimum](character-model-standard.md) (the current non-regression baseline) and the *Phantom Blade Zero* [character target baseline](character-model-standard.md#target). Inspect the same character under neutral light and on the playable route. If a face, hairline or grip fails in either view, isolate the cause and repeat both views after repair.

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

![Phantom Blade Zero · Rain street with a dark traveller, wet stone, warm lanterns and a pale mountain gap](references/visual-fidelity/street.webp)

*Phantom Blade Zero · S-GAME · 2560 × 1440* · [Shuangjin concept](atlas/cities/shuangjin/images/shuangjin-rain.png)

**The sky is the broad light. The occupied door is the warm accent.** Take the player from the south bridge into the narrow bank walk, past a recessed work bay and out into the practice yard. Interrupt the reflection at each tilted slab. Let the wet side of a post catch silver light while a wrapped staff under the roof stays dry. Give the far bank a quieter edge than the foreground. A sunlit limewashed wall may be brighter than the mountain behind it.

At noon, remove the lamps and check that the dry route, inhabited counter and exit remain obvious. At dusk use warm oiled paper, amber spill and occasional cinnabar at a consequential entrance. Keep a dimmer source behind the door. Only a few streaks should catch the eye against shadow. Turn off the streaks and the eave runoff, wet joints and ripples should still say rain.

Study the [rain street reference](references/visual-fidelity/index.html) for the sky gap, asymmetric roof lines and restrained warmth. Give Shuangjin its own working life and street plan.

### Low sun · Goldrice

![Phantom Blade Zero · Low sun behind a traveller, a windswept field and hazy ridges](references/visual-fidelity/field.webp)

*Phantom Blade Zero · S-GAME · 960 × 540* · [Goldrice concept](references/art-direction/goldrice-wind.png)

**Light the tips of the grain and keep the earth cool beneath it.** Leave a shaded sluice, cross one glinting irrigation cut and find a single vertical landmark between staggered banks. Give the traveller a clear outline against moving stalks. Let cloth, reeds and ripples agree on the wind. Turn away from the light and check that the color of soil, cloth and foliage returns. Reject a uniform sepia wash.

Study the [low sun reference](references/visual-fidelity/index.html#field) for the narrow strip of glint, near cover and receding land. A coastal dawn translates these relationships into rope, a sail against sky and silver water under an arch. At noon judge material color. At night keep the path cool between occupied doors. Preserve alpine clarity, distinct snow forms and regional weather. In the martial world, qi briefly lights nearby material while the next attack remains visible.

The two screenshots are supplied visual references. Never ship them, use them as textures or trace their layouts, props or characters. [Evidence and limitations](references/visual-fidelity/research.md#evidence)

## Required visual checks

**Review each location in stages.** Agree on the stage, views and controls before the first capture. A failed required view stops that stage for that location. Missing required evidence is **blocked**. Future locations and later-stage checks are **deferred**, with the dependency recorded. They neither pass nor hold up unrelated milestones. No packaged build has cleared this standard yet.

**Target baseline vs. current baseline.** See [Target and current baselines](decisions.md#target-and-current-baselines).

- **Target baseline:** The two *Phantom Blade Zero* reference views ([street.webp](references/visual-fidelity/street.webp), [field.webp](references/visual-fidelity/field.webp); [ART-RULE-001](decisions.md#art-sourcing-rules)), the [world art guide](art-direction.md), the [Garden of Immortals](art-direction.md#garden-of-immortals) lighting target, and the Stages A–C outcomes below.
- **Current baseline:** **No packaged build has locked a current visual baseline under this standard yet.** `L_ShuangjinCrossings` reviews ([`v0.2.21-claude`](reviews/v0.2.21-claude/README.md), [`v0.2.22-atmosphere`](reviews/v0.2.22-atmosphere/README.md), [`shuangjin-crossing-return`](reviews/shuangjin-crossing-return/README.md), [`shuangjin-working-surfaces`](reviews/shuangjin-working-surfaces/README.md), [`shuangjin-interior-lighting`](reviews/shuangjin-interior-lighting/README.md)) all leave Stages A–B open and Stage C deferred. Starting captures of the current build act as matched before/after controls only; legacy `v0.2.20` `L_Shuangjin` and `Home Valley` stay off the cook list as comparison controls; nightly verification runs under [DEC-174](decisions.md#nightly-verification) promote no current baseline.

| Stage | Required work | What a pass permits |
|---|---|---|
| A · Form and air | Test neutral geometry without fog, then controlled atmospheric layers, grayscale and a moving return view. Use a 1.6 m eye-height proxy and scale figure. Include the route, its reveal and a room. | Proceed to material trials on that route. A separate field strip tests backlight while Goldrice remains unbuilt. |
| B · Surface and shelter | Check the dressed route in dry daylight, rain and at night. Test occupation, thresholds, source falloff, wetness and exposure in both directions. Check the field in wind and backlight on its own schedule. | Proceed to playable review for the tested location. A field strip or inspection camera cannot clear Stage C. |
| C · Playable world | Repeat applicable A and B checks in the packaged location. Add playable motion and combat at 2 m and 6 m, light and dark clothing, actual HUD, time and weather changes. Include the real GR-01 for Goldrice. | Eligibility for independent PROC-004 review. Only that review can clear final visual acceptance. |

Check Epic 2560 × 1440 and Low 1920 × 1080 from Stage A onward. Judge composition on both. Low must preserve navigable shapes, light hierarchy and shelter without depending on volumetric fog or Lumen. Stage C requires real gameplay. For each earlier stage test the applicable rows below with the available proxy.

| Check | Required evidence | Reject if |
|---|---|---|
| Depth | At the stage camera, identify near cover, middle route, far terrain and a separate sky opening in color and grayscale. Pan far enough for parallax to expose the layers. | Two planes merge, haze follows the camera, a flat backdrop substitutes for a traversable bank, or a roof tangent cuts the landmark. |
| Occupation and originality | At each inhabited stop, identify a local task, a repair or sign of recent use, and a route that still reads with practical lights off. In A reserve the working space. In B and C show the evidence. | Generic ruin dressing, a copied reference layout, or a lit door with no usable space behind it. |
| Shadows | Compare a grounded post with a prop touching the floor. Lift the prop under direct light and look for the shadow to separate and soften. Follow the eave shadow over the sill at high and low sun. Repeat in overcast shade. Pan away from moving foliage and back. | Contact floats or crawls, the shadow stays glued to the base or equally sharp at every height, a cast edge snaps with distance, a moving shadow freezes or the step disappears in shade. |
| Action | At 2 m and 6 m with both dark and pale cloth, turn, sprint, cross a door and recover from a planted exchange. Repeat a deflection and evade with effects reduced, then restored with the live HUD. Read the head, weapon hand, leading foot, ground shadow, opponent's attack and step nose. | An action depends on a flash to make sense, the next cue falls behind the HUD or anything essential disappears in blur, bloom, particles, adaptation or black crush. Reject a painted rim or camera light. |
| Shelter | Walk outside → under the eave → furnished room → outside, then reverse. Pause with actor and camera on opposite sides of the threshold in each direction. Open and close the door. Keep the exterior readable through the opening and a dark sleeve distinct from timber. | A post halo, leaking sun, indoor streak, wet protected floor, flipped normals, floating contact, brightened empty corner or sudden exposure jump breaks the crossing. |
| Rain and drying | Follow the same slab crown, porous joint, shallow basin and sheltered continuation from dry to rain to clearing. Trace runoff to an outlet and ripples downstream. Hide only precipitation sprites during rain. | A reflection bridges raised seams, the whole lane mirrors, the basin dries before the crown, covered boards pool water, only the tint changes, bright streaks fill the sky like white wires or wetness disappears with the streaks. |
| Light sources | Identify the occupied threshold in grayscale. At fixed time, sky, exposure and lamp weight isolate emission, spill and bloom one at a time. Check falloff across a post and turn until the emitter leaves the frame. Repeat at noon with lamps off. | Every bay competes, paper ribs clip away, light leaks through the post, spill vanishes when the source leaves frame or a reflection is the only navigation cue. |
| Open ground | Check backlight, noon and the view away from the sun. Follow the gust across crops, cloth and water into shelter. Test the path outside the landmark's best season. | The traveller merges into the field, glare covers the crossing, soil and foliage retain the same amber cast in every direction or sheltered objects move like exposed ones. |
| Motion and weather | Review normal-speed motion, pauses, the return path, dawn and dusk ramps, storm onset, clearing, snow and a cultivation effect crossing a dark doorway. | Trails follow a blade or lamp, clouds pop, shadows detach, distant geometry shimmers, the mist switches at a doorway or a weather change erases the route. |

### Controlled comparisons

For each affected view, keep a matched capture of the existing build and the last accepted version where one exists. Register the pose and name the cue at risk before tuning. Include the least favourable approach and any previously protected routes affected by a shared change. If a layout moves, record the old and new poses and compare the same player decision. Keep a missing current baseline explicit. Never promote an archived still, target reference or concept study to fill the gap.

Change one cause at a time. Inspect light and shadow at fixed exposure before grading, then repeat the transition under normal adaptation. Compare natural rain with any forced setup used for diagnosis. A prefilled puddle cannot demonstrate accumulation or drying. At both presets, check that exposed edges catch light, open shade retains form and distant detail settles as the camera moves. Verify the playable result with overrides removed.

Use the [research trials](proposals/phantom-blade-zero.md#what-is-binding) to investigate failures. Source angles, lamp radii, fog densities, wetness formulas, grade settings and pixel targets are experimental. The required controls, capture conditions and visible outcomes govern acceptance.

### Proving atmospheric depth

First require a convincing foreground, route and silhouette **with haze disabled**. Walk sideways and forward so the layers separate by parallax. At fixed exposure compare air off and on. In a companion test lane measure the light-minus-dark difference on identical matte pairs at **6, 35, 100 and 253 m**, in linear light before tone mapping. Divide each difference with air by the difference without air at the same distance. Keep illumination, apparent card size and sky capture fixed. Repeat to establish variation. [Detailed setup](references/visual-fidelity/research.md#isolating-depth)

Record the ratios for each preset alongside the walk. In rain, look for clear nearby action and progressive loss of fine contrast with distance, while the unlit signal survives. Investigate a flat response, abrupt jump or strong near loss before advancing. Reject a scene where the layers exist only after grading. A 90% near-retention trial is provisional. No numerical threshold grants or denies art acceptance.

## Capture route and review record

Use the [Shuangjin capture route](atlas/cities/shuangjin/review.md) for the port. Define repeatable views for each new location. The field trial below can run independently of city work.

| View | Repeatable setup | Required result |
|---|---|---|
| GR-01 · field anchor | Use an autumn field strip. Compare the current rendered sun with isolated 10° and 6° trials from the sluice, with grass, water and a distant roof. Repeat at noon and facing away. | Record simulated and rendered elevations. Check shadow stability and wind. Require the final field to work on the production solar cycle without overrides. |

Use the actual simulation phase and verify the sun's elevation and the lamp weight at capture. If an initial staging time cannot yield the intended light, record and freeze the revised fixture before comparisons. Grounded regional variants retain their own weather. Snow needs distinct white forms and an unfrozen navigable edge where appropriate. Clear mountain air can show longer distances. Night needs readable dark intervals between sources. See the [solar discrepancy and test plan](references/visual-fidelity/research.md#solar-direction).

1. **Diagnostic.** Begin with dry neutral forms. At the ghost camera use a measured 1.6 m eye-height proxy and dark scale figure. Label it provisional. A proxy can test geometry and fog. Only a playable shoulder pass can clear the action gate.
2. **Evidence.** Record build SHA, map revision, frame ID, capture method, preset, actual resolution, render scale, FOV, actor and camera transforms, shoulder distance, season/day/tick, seed, weather history, precipitation, wetness, puddle fill, mist, wind, simulated and rendered sun directions, lamp weight, adaptation, EV100 and overrides. Keep the native frame, continuous walk, turn, pauses and settled return. Label offscreen and diagnostic buffers separately. Stage C requires the packaged player viewport. No retouching, letterbox, photo mode, hidden replacement lights or rescaling.
3. **Repeatability.** Save an identical-pose clean pair after two independent resets. At steady weather and frozen time, verify convergence on a static matte patch away from leaves and speculars. Investigate a drift above 5 luma codes between settled medians as a diagnostic. Log actual EV100 to distinguish adaptation from wind or simulation drift. Review transition footage even when the endpoints match.
4. **Decision.** Compare Epic and Low against their responsibilities above (automated `PT-29` playtests are retired under [DEC-171](decisions.md#automated-playtests-retired)). For each view and preset, link the stage, capture hashes, control, observed difference, verdict, owner and next capture in the review record. Keep this record separate from anonymous packets and diagnostic JSON.

Use **PASS** for a demonstrated result at the stated stage, **FAIL** for a missed requirement or a regression in a protected view, **BLOCKED** for missing required proof and **DEFERRED** for a future dependency named in the spec. A good hero view cannot cancel a failure elsewhere. Preserve prior findings and accepted current baselines until the affected views pass again.

For [PROC-004](decisions.md#standing-rules), the Designer and an independent read-only Art Reviewer each compare candidate captures with both supplied target views, the guides, approved boards and relevant controls. Withhold the Designer's verdict from the reviewer. Record both independent assessments on the implementation branch. Route failures to their owners and repeat both reviews after remediation before promoting a current baseline. Automated playtest captures are retired under [DEC-171](decisions.md#automated-playtests-retired) and do not block the release pipeline. Retain the separate [district procedure](city-life-contract.md#proof-and-independent-acceptance) where applicable.

## Diagnostic sampling

The [offline board](references/visual-fidelity/index.html) pairs each screenshot with its corresponding Murim concept. These concepts illustrate intent. Only in-engine captures can establish the result. The sample areas refer only to the verified source images. Their compositions, surfaces and camera conditions differ. The board records display values for discussion. Flat patches, blur and a contrast curve can imitate those values without creating depth. Use the walk, matte cards and local edge checks to decide.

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

[The tool](../tools/art/visual_fidelity.py) reports descriptive measurements. It validates file identity and structure. The reviewer verifies registration, metadata accuracy and color space. Invalid evidence returns a nonzero status. Exit zero means the data were processed. `--check` verifies both supplied WebPs against their pinned hashes, remeasures the screenshots and concepts, and checks the [board data](references/visual-fidelity/measurements.js). Use `--write` only for an intentional refresh.

Luma Y′ uses 0.2126 R′ + 0.7152 G′ + 0.0722 B′ on encoded 0–255 channels, rounded half up. Percentiles use nearest samples. RGB medians are separate. Inspect channel clipping in the original. These display values cannot substitute for the linear card measurements.
