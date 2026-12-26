# Shuangjin in changing light · v0.2.22-atmosphere

[Art direction](../../art-direction.md) · [Visual standard](../../visual-fidelity.md) · [City](../../atlas/cities/shuangjin/README.md) · [Specification](../../specs/v0.2.22.md) · [Technical checks](../../specs/v0.2.22-technical-spec.md)

**Review build · Visual acceptance remains open.** The night sky recedes behind the shop lights, the stair leads from cold rain into a warm hall and the return still opens onto a cool, wet court. The remaining issues are most visible where the rain meets the sheds, in unlit Low rooms and on reflective stone. The [Designer](designer74-review.md) marked Stages A and B failed at both settings. The independent [Art Reviewer](art74-review.md) marked Stage A failed on Epic and blocked on Low, and Stage B failed on both. Both defer Stage C.

Keep the wet-to-dry crossing, porcelain counter, night windows, dawn depth and covered bench. The Low shop step and Epic side rack remain hard to see. A return view still faces an inherited blank wall. The additional controls below narrow the remaining questions. They do not override the two reviews.

[Before and after](#ten-paired-views) · [Independent reviews](#review-record) · [Continuous passes](#what-the-continuous-passes-showed) · [Rain clearing](#the-shower-that-clears) · [Evidence and scope](#provenance-and-coverage)

## What changed on the walk

From the court in rain the eye crosses three distinct distances. The nearest slabs keep their dark seams. The workshop and trees sit in cooler air. The tower loses contrast against a break in the cloud. Looking back from the market, amber light still picks out the porcelain, counter edge and dry boards. At night the glow through the lattice and the pale edge of a step carry more of the route.

At dawn the low sun casts the willow across the market counter. By noon the sunlit court keeps more of its joints when seen from the hall. Compare the clear and wet versions together. The deliberately wet fixture starts with filled puddles.

Only the rebuilt port’s appearance changes. The town plan, lantern positions, work surfaces, lamp hours, shelter mask and shared sky assets stay in place. The source recipes and [rights record](../../../ArtSource/ART_README.md) describe the local changes. The two supplied game stills guided the relationship of light, distance and shelter. No reference pixels enter the build.

## How the picture changed

| Study | Reading | Response |
|---|---|---|
| Starting build | Night left the beams hard to distinguish. Removing haze brightened the blank sky. The counter in rain and the gold at dawn already worked. | Keep the sources local. Change the city's cloud layer and the balance between direct and indirect light. |
| Rain at fixed EV100 −2.65 | New banks broke up the bright sky. Lower fill gave weight to the eaves. Moving mist forward separated the bridge and far roofs. The first shadow correction turned the wood green. | Keep the depth. Let the sky and air supply most of the cool colour and return the shadow channels toward neutral. |
| First adaptive pass | The independent critique valued the layered rain and more legible doors. Smoke-like clouds and a pale night weakened the tower. | Compress the banks toward the horizon, lower the moonlit fill and reduce the lift. Retain a small blue bias in deep shadow. |
| Second pass | The tower separated again. Large openings and the puddles below still competed with lamps. | Reduce light from the thicker banks away from the sun and check the same wet paving, rooms and tower on both presets. |
| First package | The room readings on Low showed a pale veil in the teahouse, flat shed fronts at dawn and murky timber. The covered walk lost the bench and roof beams. The yard brightened slowly after the Low return. | Move rain and dawn haze farther from the eye. Rebalance Low indoor skylight, keep the warm tint subtractive and ease the change at the rainy sill. Restore some light to the eaves and the night shopfront. |
| Second package | The veil receded and the Low exit settled. The ridge sky still drew attention from the lanterns. A rack vanished in the dark side room on Epic. The sunlit street on Low ended in cold haze. | Dim the moonlit banks, rebalance night exposure against moon and sky light, soften the darkest rain shadows, return warmth to distant dawn roofs and protect the staves at noon. |

The starting build was `d180f897f173ff3c2873402eecc57c1a6bf6031c`. It is a comparison point only. Uncommitted trials are diagnostic. The first package (R48) came from `b92a8f47ab99149196a8cccdbd224a61ca9d3a7b`. The second package (R62) came from `44ae552d5580b6793eaea58befda1f9cbddc1796`. The final lighting pass (R74) came from `5eafaf08373693806b3b4057c2ef0d6edca1dd5c`. The [build records](builds.tsv) identify the earlier editor relink and keep both receipts. All four versions share the same map.



## Ten paired views

The left column shows the starting editor build. The right column shows the packaged candidate. These are native-size JPEG viewing copies made directly from the verified PNGs without changes to framing or lighting. Use the lossless originals for judgement.

| Starting build | Packaged candidate |
|---|---|
| ![Epic · Rain across the practice yard before](frames/base-epic-SJ-03-centre__rain.jpg) | ![Epic · Rain across the practice yard after](frames/packaged-epic-SJ-03-centre__rain.jpg) |
| ![Epic · Counter and bridge in rain before](frames/base-epic-market-lane__rain.jpg) | ![Epic · Counter and bridge in rain after](frames/packaged-epic-market-lane__rain.jpg) |
| ![Epic · Crossing at dawn before](frames/base-epic-SJ-01-crown__dawn.jpg) | ![Epic · Crossing at dawn after](frames/packaged-epic-SJ-01-crown__dawn.jpg) |
| ![Epic · Hall exit at noon before](frames/base-epic-SJ-04-open-exit__noon.jpg) | ![Epic · Hall exit at noon after](frames/packaged-epic-SJ-04-open-exit__noon.jpg) |
| ![Epic · Return from the gallery at night before](frames/base-epic-SJ-05-ridge__night.jpg) | ![Epic · Return from the gallery at night after](frames/packaged-epic-SJ-05-ridge__night.jpg) |
| ![Low · Watch cottage at night before](frames/base-low-district-D6-room-out__night.jpg) | ![Low · Watch cottage at night after](frames/packaged-low-district-D6-room-out__night.jpg) |
| ![Low · Tower in rain before](frames/base-low-SJ-03-centre__rain.jpg) | ![Low · Tower in rain after](frames/packaged-low-SJ-03-centre__rain.jpg) |
| ![Epic · Looking along the quay before](frames/base-epic-wharf-quay__rain.jpg) | ![Epic · Looking along the quay after](frames/packaged-epic-wharf-quay__rain.jpg) |

| ![Epic · Lamp on the quay at night before](frames/base-epic-wharf-quay__night.jpg) | ![Epic · Lamp on the quay at night after](frames/packaged-epic-wharf-quay__night.jpg) |
| ![Low · Bridge at dawn before](frames/base-low-SJ-01-crown__dawn.jpg) | ![Low · Bridge at dawn after](frames/packaged-low-SJ-01-crown__dawn.jpg) |

## Low after the first review

Both columns are packaged Low views. Compare the dark opening behind the tables, the posts under the sheds and the wall left of the stage.

| First package | Revised package |
|---|---|
| ![Tea room at dawn in R48](frames/r48-low-teahouse-interior__dawn.jpg) | ![Tea room at dawn in R62](frames/packaged-low-teahouse-interior__dawn.jpg) |
| ![Quay at dawn in R48](frames/r48-low-wharf-quay__dawn.jpg) | ![Quay at dawn in R62](frames/packaged-low-wharf-quay__dawn.jpg) |
| ![Tea room in rain in R48](frames/r48-low-teahouse-interior__rain.jpg) | ![Tea room in rain in R62](frames/packaged-low-teahouse-interior__rain.jpg) |

## Sheltered detail and the night sky

Two parts of the second review pulled the lighting in opposite directions. The ridge needed a darker sky. The covered walk and hall needed more detail in shadow. The sky material now limits light through broad cloud gaps and keeps a rim toward the moon. The clear-night profile rebalances moonlight and ambient light against the lower exposure. The rain profile softens contrast in the deepest shadows. Low’s dawn mist picks up some of the light on the walls.

| Second package | Final lighting pass |
|---|---|
| ![Ridge at night, R62](frames/second-epic-SJ-05-ridge__night.jpg) | ![Ridge at night, R74](frames/packaged-epic-SJ-05-ridge__night.jpg) |
| ![Noon staff, R62](frames/second-epic-SJ-04-open-exit__noon.jpg) | ![Noon staff, R74](frames/packaged-epic-SJ-04-open-exit__noon.jpg) |

On Epic the median of the [same sky patch](focus.tsv) dropped from 117 to 100 while the approach stayed within three levels of its earlier value. The staves beside the open doors recovered from 35 to 42, close to their original 44. Bright paving and pools still vie for attention with the light at the doorway. The point of these numbers is to locate a visual change. They cannot show which object someone will look at first.

## Review record

| Package | Designer | Independent Art Reviewer | Response |
|---|---|---|---|
| R48 | [Original reading](designer48-first.md) · [Review](designer48-review.md) | [Original reading](art48-first.md) · [Review](art48-review.md) | Opened up the dawn rooms and restored dark shed openings. |
| R62 | [Original reading](designer62-first.md) · [Review](designer62-review.md) | [Original reading](art62-first.md) · [Review](art62-review.md) | Retested the noon floor. Revisited ridge light, sheltered detail and the colour of distance. |
| R74 | [Original reading](designer74-first.md) · [Review](designer74-review.md) | [Original reading](art74-first.md) · [Review](art74-review.md) | Keep the recovered light on the crossing. Investigate the Epic fog edge, Low contact shadows, reflections and the two noon brightness levels. |

The reports preserve independent judgments, including disagreement about which shadows lose too much detail. Each has a per-view record with exact media IDs. The [earlier city’s findings](../v0.2.21-claude/finding-map.md) keep their original status. A visible improvement at one position does not close a finding.

The reviews are assessments of the named packets. The later instrument tests, additional resets, district work and remaining routes have separate coverage. Read the results below alongside the reports. No approval, waiver or visual baseline is implied.

## What the continuous passes showed

* **Through the hall** · The lit panels frame the training floor. The rack in the side room comes briefly into view on the turn. The doorway is still dark. The median brightness of the [region at frame 462](focus.tsv) rose from 11 to 17, compared with 22 in the starting city. On the return, the grey paving appears between two bright leaves before the reflective patches fill the view.
* **Low at the sill** · Between frames 660 and 716 the court still lifts, but less. Over the same [central rectangle](walk-regions.tsv) the mean moves from 70 to 74. The first package moved from 64 to 74. The camera is moving, so use the numbers to locate this stretch in the recording.
* **Across the yard** · The tower emerges again on the return. The wall still occludes it at the west end. At frame 229 of the Epic walk, the bench area rose from 41 to 52 and the sheltered wall from 37 to 47 on a 0–255 scale. The starting view was 56 and 47 respectively. Low keeps more of the pattern under the eaves.
* **Signal and water** · The additional R62 rainy noon passes with the lamps out showed the silhouette from the centre and its occlusion on the western leg. The water through the right opening is hard to separate from the sky. The tower fire in the dusk recording cannot stand in for this check.
* **Continuity** · No adjacent pair in the four final walks (2,544 frames) tripped the checks described below. The largest step was 0.0194 EV. Exposure stayed constant during both lateral passes. Shimmer still needs a real-time viewing.
* **Editor and package** · All 120 final pairs matched in setting, pose and condition, with at most two clock ticks of difference. The median of the mean absolute display differences was 0.44/255 on Epic and 0.36/255 on Low. The largest differences were in the dawn market room on Epic and the practice yard at night on Low.

## Why repeat the noon views

The standard Epic noon comparisons [in the second package](comparison-R62.tsv) were close between the editor and the packaged game. The hall and exit had mean absolute differences of 0.74 and 0.46 out of 255, down from 4.85 and 6.12. On [two independent resets](noon-R62.tsv) the second launch was visibly darker, even at the same −3.155 EV100. The floor beside the staff changed from 69 to 62. Two more runs with longer waits agreed with the darker result to within a tenth of a level. The first wait changed from 180 to 360 frames, and the following waits from 75 to 240. This is evidence of variation with the usual timing. It does not establish a cause.

In the [final package](noon-resets.tsv), the floor near the staves still had two distinct readings around 72 and 80 at −3.45 EV100. The patch inside the exit varied from 103 to 109. Both repeated even at the longer wait. For two further independent launches the ordinary lamps and exposure remained active while the clock was frozen at tick 21600. The two floor patches agreed within 0.07 levels, both close to the dimmer reading. This pair alone cannot explain the earlier variation. The ordinary noon stills show the lighting of one launch and cannot establish repeatable floor brightness.

## The shower that clears

The seed 52 run follows the simulation through a spring shower at SJ-05-ridge. Each preset has 14 [timed samples](weather.tsv) with clock skips between them. The road darkens before the first pool fills. When the rain stops, the late sky still reflects in the depressions. The high parts of the road then dry while water remains below. With falling streaks hidden, pools and wet masonry still give the weather away.

| Dry street · Epic | Filled pools |
|---|---|
| ![Dry paving before the shower](frames/shower-final-dry.jpg) | ![Rain fills the joints and depressions](frames/shower-final-full.jpg) |
| **Shower past, pools remain** | **Dry again** |
| ![Warm light on the walls, cool pools below](frames/shower-final-draining.jpg) | ![The last pools have gone by night](frames/shower-final-dry-again.jpg) |

## Air, shadow and controls

At the Estuary the [linear card test](air.tsv) held the same sky and divided light–dark contrast with fog by contrast at the same distance without it. Each preset and condition had two fresh processes and two readings per process. Ratios were the same across repeats. Fog-off contrast varies with distance, especially at the far card. Compare each pair at its own distance. The test isolates attenuation and cannot prove a player can see the signal.

| Setting with local pockets | 6 m | 35 m | 100 m | 253 m |
|---|---:|---:|---:|---:|
| Epic, rain | 100% | 86% | 59% | 33% |
| Low, rain | 100% | 94% | 77% | 46% |
| Epic, clear noon | 100% | 99% | 96% | 90% |
| Low, clear noon | 100% | 100% | 98% | 91% |

The final [Epic controls](stills.tsv) include the quay and yard at EV100 −2.7 with normal rain, haze off and directional lights off. On the shed front, between x 1300 and 1360 at y 670–755, successive ten-pixel columns rise from a median of 30 to 48. The same rise remains with the sun off. With haze off the values fall from 37 to 33. This supports a haze contribution at the shed. The sky changes much more gradually in this reset. Check a moving return with local fog pockets disabled before attributing either shape to a specific volume.

At EV100 0 the first package’s clear noon floor showed the shadow detach as the staff lifted. That setting left dawn too dark to judge. The R62 dawn and rainy noon checks use EV100 −2.65 at contact and at 10 and 100 cm above the floor. Dawn shows the separation more clearly than rainy noon. On reflective stone, the reflection and the slab joints can still mask the contact cue. These are lighting controls under a fixed camera.

## Engineering checks and what remains

* The editor target compiled, the map inspection passed and the Win64 Development cook verified against its payload manifest. The map retained 8,594 actors, 123,384 instances across 1,289 meshes, 302 doors, eight berths and 521 practical lights. Thirty practicals cast shadows.
* The engine tool suite passed 232 Python tests. The non-rendering Unreal run passed 65 tests, including T-ENG-33 for the atmosphere profile and its fallback. The unrelated UI preview test requires a renderer and was excluded. The product specification, art inventory, requirements and architecture gates passed. The reference check found both supplied images and both local concepts.
* PT-29 confirmed all 75 preset requests on the earlier city. [PT-35](presets.tsv) stepped from Low through Cinematic and returned to Low and included a separate Low-only control. The return to Low differed from the starting image by 0.26 to 0.33 levels out of 255. The all-Low control varied by 0.27 to 0.35.
* The [second package](presets-R62.tsv) supplied the additional rainy-noon tower walks, the shadow-staff repeats, the mist, dusk, snow and hidden-streak comparisons. The [R62 weather sequence](weather-R62.tsv) and [R62 air readings](air-R62.tsv) are separate from the final evidence. The first package supplied the fixed controls isolating emission, spill and bloom. Keep those conclusions scoped to their builds.
* The final neutral and card checks completed separately from the anonymous reviewer packets. They add evidence for the form and air stage without changing a reviewer’s verdict. The neutral series covers seven poses, each at noon with and without haze and with a scale figure at EV100 0, on both settings. The figure is easy to locate in the yard. At the hall exit the lower body disappears into the floor, especially on Low. The ordinary moving views use adaptive exposure. The neutral study still matters for the later shoulder camera.
* Remaining work includes the full registered routes on both settings, the missing room and gate controls, separate district acceptance and comparison of all weather combinations in motion. Stage C awaits a playable character, shoulder camera, clothing, interface and action. The four inspection walks cannot close it.

## Provenance and coverage

[PROC-004 and DEC-161](../../decisions.md#standing-rules) require separate readings and native evidence at both quality levels. [DEC-167](../../decisions.md#visual-production-contract) keeps form, surface response and playable combat separate. A good view of the tea counter cannot stand in for the return through the hall.

* Each package was shown under anonymous IDs. Each reviewer saved an unaided first reading before consulting the key, guides, two supplied views or one another’s conclusions. Reports disclose any prior context. Later pairs received the previous images and concerns after recording their readings. The Designer’s verdict was withheld from the Art Reviewer.
* The [R48](R48-media.tsv), [R62](R62-media.tsv) and [R74](R74-media.tsv) indexes identify the native files, sidecars, movies and manifests. The [still register](stills.tsv) gives the measured state. In that register, `packaged`, `revised-packaged` and `third-packaged` identify R48, R62 and R74. The build table identifies the revision of every diagnostic. The [matched comparison](comparison.tsv) uses Rec.709 weights on display RGB downsampled to 640 × 360 with Lanczos. Its absolute pixel differences locate suspect pairs. They do not grade the art.
* Each round uses 15 positions across clear dawn, noon, dusk rain and clear night. Fourteen positions belong to the full 90-view register. The customs canopy is an additional study. See the [missing rows](designer48-coverage.tsv) for the other 76 positions across both settings. Diagnostic controls do not replace those ordinary views. The separate district reading remains outstanding.
* The camera is the registered 1.6 m inspection eye with a 75° horizontal field of view. The game is Win64 Development in an offscreen viewport at 100% scale. Epic is 2560 × 1440 and Low is 1920 × 1080. The original comparison uses the game running through the editor. Independent packets use the packaged game. Neither supplies the future shoulder camera.
* The native PNGs, frame metadata and uncut 30 fps sequences are retained in the local capture archive. The MP4s are viewing copies. The [walk table](returns.tsv) uses `base`, `candidate`, `final` and `third` for the original, R48, R62 and R74 respectively. The clocks advance during the takes. Every hall take lasts 814 frames (27.13 s), every lateral return 458 (15.27 s).
* The automatic check verifies native size, time, camera, unblocked movement, graphics settings and weather. It checks every frame and metadata hash. From R62 onward the hall pass also checks both stationary open leaves on every frame. A second scan checks adjacent frames for a 5/255 change in mean or motion-aligned median tile brightness, a 0.25 EV step or a frame whose 95th percentile is below 12/255. These are inspection cues. Gradual shifts, local noise and distracting reflections still need eyes.

## Repeating the comparison

Use a clean checkout at the [recorded revision](builds.tsv) and the [Crossings tool setup](../../../tools/shuangjin/engine/README.md). Keep the results of each revision separately. The committed weather assets are already built. To regenerate them from source use `run.py weather,inspect` before freezing the build.

```powershell
$engine = 'tools/shuangjin/engine'
$views = 'SJ-05-street,market-lane,SJ-03-centre,SJ-04-open-exit,SJ-04-hall,SJ-01-crown,SJ-02-5-back,SJ-05-ridge,wharf-quay,customs-canopy,lane-D5-garden,lane-D6-shore,district-D2-room-in,district-D6-room-out,teahouse-interior'
$conditions = 'dawn,noon,rain,night'
python "$engine/build_cpp.py"
python "$engine/run.py" inspect
python "$engine/package.py" build
python "$engine/package.py" verify
python "$engine/build_cpp.py"
foreach ($preset in 'epic','low') {
    python "$engine/capture.py" --views $views --conditions $conditions --preset $preset
    python "$engine/package.py" shots --views $views --conditions $conditions --preset $preset
}
python "$engine/motion_pass.py" --packaged --preset both --routes axis,hall --async-png
python "$engine/air_pass.py" --preset both --condition both
python "$engine/weather_pass.py" --preset both
```
