# Crossing and return · Water on stone and tile

In the [street reference](../../references/visual-fidelity/street.webp) a broken patch of silver leads past the dark wall. At SJ-03 the starting city gave nearly every joint a bright rim. Following the lines led to the edges of individual flags instead of the next opening. Solving this by dimming the sky would also take the glint out of the water and the roofs.

## Following the puddle across a joint

Compare the [20 paired views](basins-pairs.tsv). `R0` has the corrected fog grid, Low contact radius and blur limit. `G6` changes the two ground masters and the three instances for paving, pale stone and grit. Both runs use the original sky, clock, lamps, geometry and rain streaks. All ten pairs on each setting matched for camera, frame number, lamp output, tick, EV100, wetness, pool fill, wind time and gust. Neither set had a late field or card build.

The red vertex channel carries dirt at an edge as well as silt in an actual drain. The old material treated both as low ground. On a steep bevel, a second problem appeared. The projection used the height of the wall as a texture coordinate. A pair of stones could therefore disagree about the location of the pool between them. The [material](../../../tools/shuangjin/surface/build_materials.py) now takes the basin from the plan position on a submersible bevel. A shallow sheet reflects the same sky across stones with different slopes and grain directions. The grit participates in the basin and the cut gutter still fills. See the [slot definitions](../../../tools/shuangjin/surface/slots.py) and [wetting tests](../../../tools/shuangjin/surface/test_rain.py).

| Rain at 18:30 | Narrow bright marks on Epic | Narrow bright marks on Low |
|---|---:|---:|
| SJ-02 · second approach | 5.08% → 3.52% | 3.02% → 1.27% |
| SJ-03 · centre | 7.69% → 1.83% | 8.96% → 2.74% |
| SJ-04 · open court | 2.52% → 2.47% | 2.02% → 2.07% |
| SJ-05 · street | 4.74% → 2.50% | 4.70% → 1.81% |
| Quay | 3.54% → 3.36% | 3.09% → 2.78% |

Use display luma with Rec. 709 weights in the native half-open pixel rectangles in the table of pairs. Exclude ten pixels around each border. Count a pixel if it exceeds both neighbours along a horizontal, vertical or diagonal line by more than 17 levels. Test distances of 3 and 6 pixels at Low, scaled by 4/3 at Epic. Passing droplets can count too. This locates thin marks and has no acceptance threshold.

The wet centre still catches a broad reflection. The share above 90 levels changed from 28.23% to 25.15% at Epic and from 28.01% to 25.51% at Low. The high sides of the road went dark. Round impacts remain visible at the quay, and the reflection of the warm window holds together better along the climb. Some straight dark cuts remain through the large pool at the bridge foot. On Low the reflected sky on the far half of that pool has fine stipple. Check these on the approach in motion and during drainage.

## The step outside the tea shop

The lamp inside D2-12 catches a row of glazed jars. Outside, the tread and the road almost match after closing. Increasing sky fill had lifted the whole approach together. The second trial instead follows the wear on the stone. Repeated foot traffic exposes lighter grains on the upper face. Keep the riser, dirt in the corners and the wet response.

The [twelve Low pairs](footfall-pairs.tsv) use G6 as the control. GN6 adds only this response to the two ground masters and enables it on `Stone_Step`. Each comparison matched for frame, camera, exposure, lamps, time, weather and gust. On the outer tread use x810–1029, y905–915 and compare the riser at y935–946. The road patch covers x807–1044, y987–1039. See the [night](stone-night.tsv) and [noon](stone-noon.tsv) measurements.

| Fixed exposure | Difference from the riser | Difference from the road |
|---|---:|---:|
| 22:30 · EV100 −1.46 | 3.72 → 6.51 | 0.07 → 2.86 |
| 12:00 · EV100 0 | 10.22 → 32.36 | 10.79 → 32.93 |

The change at night was small but confined to the worn passage. The pottery and warm wall held their original levels. At noon the faded patch in the middle became easier to distinguish from the ends. Its surface still had grain. The nearest stone on the crown also gained about 11 levels at noon, with more variation across its face. Compare the joint and the high edge at normal exposure in the finished light. Check each tread on the approach and return.

## Drops that fall one at a time

The ripple map repeats every metre, and every copy of a drop used to land at once. Across a still court that made a grid of matching rings. The [material](../../../tools/shuangjin/surface/build_materials.py) now offsets the timing of each drop with the slow noise that already shapes the basins, and lets the same noise rest some of them for a while. The [wetting tests](../../../tools/shuangjin/surface/test_rain.py) check that neighbouring flags differ and that a court is never marked all over at once. No texture read was added.

## Looking up from the street

On DESKTOP-R78U3KH the first runoff trial, `T2`, made a pitch of roof into a broad silver plane and drew a bright line along the crest. `T3` uses the wear at the leading edge of each curved tile. It leaves the crest, the vertical face and the dry underside alone. The existing tile profile and moss break the highlight into unequal lengths. There is no simulation of a separate flowing sheet.

In the matched Epic `ridge` walk, the median of the longest continuous bright run across 145 crest columns was 145 for T2 and zero for T3. The maximum for T3 was three. These 74 samples measure an increase of at least 24 display luma levels against the same frame from the starting material. At the far hold the original, T2 and T3 had respective crest medians of 93, 162 and 92. The upper face still caught light at the lower edges of the tiles. Its 95th percentile rose from 90 to 139 with T3, while the timber beneath stayed near 21.

The Low stills show the same selective sheen. At the ridge the median face rose from 59 to 66 and the underside stayed at 28. Look again at the small white marks on sun-facing courses at wet noon. The Low T3 walk started at a different wind phase, so it supports a judgement of motion within that take only. All 240 Epic frames matched for time, pose, EV, wind and lamps. Exclude the two incomplete rainy still pairs in rows 44 and 88 of the device's eligibility table. Seven Low dry views also differed in wind phase. No associated log reported a completed field or card build.

The device retained 1,656 native frames with sidecars under `Saved/Cinematic/T2`. The report SHA-256 is `7f3479f0b184e8f12d9a325932dffff95ba8fe242fae6ba69107762320f935a2`. The controls SHA-256 is `09363c135515f8866324492bf090facac5076df2c7efa8c88eefff3a4265d50b`. The manifest SHA-256 is `35f8e3857a41302eefe037acdb2bee7cdfa39c520ecbec759a8b489059b742bc`. These are comparisons within one device. The combined game needs its own walks on both settings.

Those walks showed the lips lighting whole blocks of tiles across the court. One tile covers only a few pixels at 30 m. The gloss now fades from 14 m and settles at a fifth by 32 m. The eave overhead is unchanged. See the [last pass](closing.md) for the measurements.
