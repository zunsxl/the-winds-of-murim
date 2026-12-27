# Crossing and return · Where the eye catches rain

The near post should give away the storm. A few drops cross the dark timber, then disappear against the bright opening. The player should still be able to find the beacon. Hiding the drops should leave wet roofs, darkening stone and water in the lower parts of the street.

## Past the balcony

Long pale stripes in the starting city crossed the sky, foliage and shop in one stroke. The [city material](../../../tools/shuangjin/engine/particles.py) shortens the visible part of each drop along its velocity. A short head catches a glint once during the fall. Individual seeds and particle age stagger those glints. A long stretch of open air behind the drop reduces its opacity. Keep the original texture, simulation, velocity, lifetime, depth fade, roof mask and light response. The snow selector returns the original opacity and light.

The device comparisons below use the same native 240 frames on the same `ridge` path, with a separate walk with the falling streaks hidden. Compare the full movement with a still at the post. At one instant a conspicuous drop in R2 looked like a better cue. Over the whole walk R1 showed the storm more often against the post, with fewer distractions above the roof. The decision uses the full turn.

| Control on DESKTOP-17M6601 | Original | R1 · behind the drop | R2 · age and distance to the drop |
|---|---:|---:|---:|
| Epic frames with a strong mark by the post | 238 | 148 | 104 |
| Low frames with a strong mark by the post | 237 | 102 | 61 |
| Epic long marks against the bright upper background | 3,890 | 0 | 55 |
| Low long marks against the bright upper background | 941 | 0 | 6 |
| Epic frame 67, strong stroke across dark balcony | 310 px | 67 px | 67 px |
| Low frame 67, corresponding stroke | 237 px | 51 px | 51 px |

The upper rows count frames with a mark by the post. The background rows count events, which can occur more than once in a frame. The 55 events in R2 at Epic occurred in 46 frames. Compare the balcony stroke in the last two rows at its own resolution. Its peak contrast on Epic fell from 137 display levels to 81 in R1 and 55 in R2. On Low the three readings were 93, 49 and 35. The shorter glint still separates from the wood. Inspect the roof and leaf boundaries for a drop cut short when it passes in front of a distant silhouette.

The operator checked all 3,528 native frames and sidecars across the trials. Two intermediate still batches had incomplete geometry. The first Low R2 walk started 142 game frames later than the original, with a different wind phase. Those three runs were set aside. The Low repeat matched the original at all 240 positions. This left 3,264 eligible images. No distance fields or mesh cards finished during the 29 capture launches.

The remote records are under `Saved/Cinematic/atmosphere/rain`. The verification SHA-256 is `ac462cbafe92b2d66cbcdf5ce9fa286ef8145e4fb34de747eaba6f802288e0a1` and the integrity SHA-256 is `dbfdd7ae19c002bf21c579eab578c025634c02f63e14c51a9aaf739146d4eaa7`. These comparisons used that device's original sky and street.

## Back in the local city

After two readers found the soaked ground wetter than the air, the [last pass](closing.md) raised the stroke opacity from 0.26 to 0.36. The expression, stroke length and particle count stay as described here.

The selected R1 expression has SHA-256 `02a5b84606cb0054e5c8d635beaf7fcd75c1ffe00b787b9f5314903e5761cb22`. A fresh editor process read the same eight input connections and both outputs. The saved precipitation master SHA-256 was `99f26c6cf63db1b6783862324765c2aa7a1059dff1417c41d60f7653b61c2650` in both launches. The editor reported 451 pixel instructions and four texture samples. The sample estimate alone cannot establish the number of GPU fetches. The original surface fade already needs scene depth. No extra Niagara emitter was added.

The [cloud field](../../../tools/shuangjin/engine/sky_material.py) adds one sample of the original cloud noise. The lower bank crosses the smaller folds slowly. Deep columns transmit less daylight. The sun picks out the thinner folds. Rain intensity, overcast, solar height and the view from the port into the cloud layer determine this response. The [isolated trial](controls.md#the-opening-above-the-court) used the same field. The local rebuild removed the old expressions from a snapshot and checked the input and output connections before saving. Its build log had no material warnings. The saved cloud master SHA-256 was `eaf4708066ebaf082db7a5ed522a354876631edb0d55ca5913ec8f4791243be0`.

## The few leaves that remain

In the original autumn court, the strongest marks between the eaves belonged to the leaves. One landed across the rectangular view of the water in the Low mist control. A turn toward the bench should let the tower slip behind the real wall. Keep the rustle of the trees visible, especially on the return.

The [seasonal system](../../../tools/shuangjin/engine/particles.py) now emits 20 leaves a second at full strength. The original estimate of 900 live leaves gave about 129 births per second. The new estimate is 140. Their actual size, rotation, four painted shapes, shelter response and seasonal gate stay intact. We kept the occasional close leaf. Shrinking every leaf as it approaches the eye would risk an unfamiliar change of scale.

| Paired observation | Epic control | Epic 140 | Low control | Low 140 |
|---|---:|---:|---:|---:|
| SJ-03 centre, marks against mist | 79 | 13 | 98 | 6 |
| SJ-03 centre, marks at dusk | 101 | 15 | 102 | 11 |
| Median differing dark shapes in the upper part of the moving image | 84.5 | 19 | 90 | 19 |
| Frames with at least one differing shape spanning 135 px at 1920 width | 13 | 2 | 12 | 6 |

For the first two rows compare the same open sky patch in the [control](leaves-control.tsv) and [thinned](leaves-thinned.tsv) images. Count eight-connected dark regions 38 display codes below the median sky with an area of at least seven pixels at Low, scaled by image area at Epic. Adjacent marks can merge. Bright leaves can escape this check. All [36 still pairs](leaves-pairs.tsv) matched by camera, clock, wind and lamp weight.

For the [walks](leaves-walks.tsv), use the top 430 rows at Low and the corresponding band at Epic. Count the dark shapes more than 38 grayscale codes below the paired image where the latter is at least 166. Reverse the comparison to count the shapes unique to the other take. Other changes in the sky can contribute. Each preset matched all 458 poses, clock ticks, wind phases, lamp weights and surface states. The largest exposure differences were 0.017 EV at Epic and 0.020 EV at Low.

On Epic a broad leaf still clips the upper edge for frames 111–112, then disappears abruptly. It covered more area than any single shape measured in the control and stayed clear of the signal. On Low the six frames are one turning leaf at 40–45, above and to the right of the signal. The far roof and the thin line of trees return first to the eye. These two checks used the original street, the revised stone and weather materials and the original atmosphere profile. Repeat the passage once the shelter and mist are in place.

## Keeping the weather distinct

Use [the Crossings profile](../../../Content/Data/Crossings/Atmosphere.json) with the original clock, seasonal weights, lamps and weather state. The changes concentrate in three combinations. Compare the same hour and weather on both sides. The [controls](controls.md#where-the-rain-gives-way-to-sky) include the lower sky trial, the reversal at the quay and the sightline under the gallery.

- At clear dawn the low sun has a warmer edge. The sky cools the side facing away from the light. The entrance keeps a little more indirect light on Low. Watch the hard pull across the bridge paving and the still-shadowed store by the wharf.
- In evening rain the sky intensity falls from 1.055 to 0.765. A directional contribution of 0.82 under a 25° source puts a trace of last light on the moving water. The falloff increases with height. Secondary fog density falls to 0.012. The [last pass](closing.md) keeps this light on stone and cuts its mirror highlight to 0.3 with a new `sunSpecular` key, because the full highlight lay in gold sheets on the court. Every other entry leaves the key at 1. This works with the ground mist, cooler shadow gain and local fog shadow. Look for a clear edge to the upper ridge, separation below the eaves and a darker interval before each doorway.
- At clear night the moon rises from 0.337 to 0.451 lux and shifts towards blue. Check the narrow return paths, open door and unlit step. The explicit colour overrides on other weather entries retain inherited values that would otherwise follow the clear profiles.

The daytime mist on DESKTOP-R78U3KH warranted a separate trial. Use `Saved/Cinematic/Mist` on that machine. The report SHA-256 is `2aef841eae70b029fe334828b98ba6b75c84a1d55cb160d124c3c49ac41567c0` and the evidence ledger SHA-256 is `9b9360533f772a7136720c696085a6717792ef3ed26b4b986afefdb555010c0e`. The device verified 172 stills and five 458-frame walks. It retained 96 metered and eight fixed Epic comparisons with matched exposure mode, camera, clock, wind, gust and game frame. The fixed Low controls have a different wind phase. Use those for static objects only.

Changing the metering bias dulled the ceramics. Adding direction helped some plaster faces at the cost of roughly half the contrast on the customs seat. The mildest shadow gain adjustment, M3, separated the street and ridge boards from the eaves by another two to three display codes on Epic, one to two on Low. It gave little back to the foreground, bench, crate or tower. In the matched sidestep, 458 pairs on each preset, the largest exposure differences were 0.0055 EV at Epic and 0.0011 at Low. The earlier Low M3 walk had a wind offset of 6.09 seconds and is separate. The image inside the D2 counter and the light behind the hall door varied between Epic starts despite matching exposure. No field or card completion appears in the 24 logs. Leave the original daytime mist alone. These are profiles on the remote control city, separate from the local integrated runs.

## The narrow stroke below the bridge

The diagonal gleam in `SJ-01-arch` is easy to mistake for a water seam. DESKTOP-17M6601 used the selected profile on the original city. All 27 stills matched their simulation records. Use frame 411, tick 33300, wind time 20.695, EV100 −2.70. Treat the lamp-off image as diagnostic only since the registered lamp series uses EV100 −2.91.

| Gold samples on the water | Normal | Spill off | Directional light off |
|---|---:|---:|---:|
| Low | 2,164 | 2,167 | 0 |
| Epic | 3,142 | 3,140 | 0 |

Low kept 2,153 without streaks and 2,014 without haze. Setting only the direct sun coefficient to zero also removed the entire gleam. This change darkened the water at SJ-03 from 194 to 170 codes and the left wall at SJ-05 from 66 to 52. Projecting the light along a corner of D6-25 places the shadow edge within a median of 0.44 cm on Low and 1.53 cm on Epic. The nearest water grid diagonals are about 15 cm away in that section. This is consistent with a cast shadow. It does not establish the exact caster. Retain the last light on the water.

The remote report and images are under `Saved/Cinematic/atmosphere/a5-optic`. The verification file SHA-256 is `e8445a51d32d62f6d0888094d2f1f2ae371d1cc098d4e295722598c1ffaf2092`. Work on that device stopped as the host saturated. There are no remote port walks or Epic streak, haze or direct-only repeats. The original profile, map, city inputs, hook files and machine settings were restored.
