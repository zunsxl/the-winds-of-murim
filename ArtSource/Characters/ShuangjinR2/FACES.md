# Shuangjin face review · 28 December 2026

This review records the 28 December builds. See the [next comparison](REFINEMENT.md) for the florist's jaw, hair changes and later Unreal readings.

An independent reviewer examined all 25 packed studies from `3c5ae5b41` against the pinned cast at `98285c04b`. Each had a work pose, a level front view and a three-quarter view. The reviewer checked 11 additional blink pairs. All 25 exported heads were also tested at rest and full blink from the front and both 31° angles. These are close views at 2 m, with a narrow lens.

![Earlier work pose, revised work pose and revised rest shape for each delivered model](previews/face-study.webp)

## Why the host looked uneven

In the earlier image of 13 the eyes dropped about 22 pixels across the 1080-pixel frame. With her head level the difference was about four pixels. The 3° roll amplified a small anatomical difference, and heavier shading on one upper lid made that eye look smaller. The revision reduces the roll to 0.35°, fits the lid rims and adjusts local shading. It keeps the smile, one-sided dimple and original eye size.

The same symptom had different causes across the cast. On several bearded faces, fitting the hair moved the outside of the lips and left the mouth lining behind. The revised face step moves the lining with both lips and tapers the displacement before it reaches the teeth. A painted highlight can also look like an open eye on a closed lid, even when the geometry blocks the iris.

## Observations on the incoming models

These findings describe the models **before** the rebuilds of 28 December. The [delivery table](README.md#state-of-every-person) names what is left today.

| ID | What the level and angled views showed |
|---|---|
| 01 | Brow offset and weathering read naturally. Keep the gaze and lip contact. |
| 02 | A deep recess beside the hat strap and a projecting temple lock drew the eye away from the smile. |
| 03 | Eye and mouth lines tilt together. The stern brow belongs to the pose. |
| 04 | The old side lock left a skin-coloured lobe in front of the ear. |
| 05 | The earlobe folds into a dark V. The gaze and smile hold. |
| 06 | A sliver of mouth lining shows through the lip. The tilted squint is intentional. |
| 07 | A small bright corner showed in the blink. Preserve the freckles and the half smile. |
| 08 | Several skin layers meet at one mouth corner. Retain the unequal squint. |
| 09 | A dark patch above the moustache and visible lining need attention together. |
| 10 | The eyes are nearly level at rest. The downward look follows the work pose. |
| 11 | One opening was about 8.4 mm shorter. A dark patch remained on the closed lid. |
| 12 | The dimple and thicker brow sit over aligned eyes and a continuous mouth. |
| 13 | Pose and unequal lid shading amplify a small resting asymmetry. |
| 14 | The pale brow shelf showed between sparse hairs. A small lip seam lay below the moustache. |
| 15 | The pale dot by the right ear is the white ear stud of the approved design. Keep it, and keep the stern creases. |
| 16 | The cheek has overlapping skin and a triangular pinch. The closed lid retains painted highlights. |
| 17 | A second painted edge crossed the open smile. The uneven smile itself matches the earlier study. |
| 18 | Eye and mouth lines follow the same tilt. Inspect the darker socket and jaw paint. |
| 19 | The moustache partly hides exposed mouth lining. Keep the asymmetrical squint. |
| 20 | The pose balances a slight resting tilt. The darker socket is a local tone difference. |
| 21 | The old side lock left seams at the temple and cheek. |
| 22 | A wedge of lining beneath the moustache was clearest in the frontal view. |
| 23 | The squint fits the role. Check the pale edge at the ear and the darker lower lid. |
| 24 | One eye opening was about 9 mm shorter. The outer crease detached and both corners of the mouth showed lining. |
| 25 | The amber gaze, jaw, liner and lip seam held across all three stills. The earlier Unreal eye-corner concern remains open. The unchanged study has 347 of 567 separate cards rooted at least 1 mm deep. |

## Reviewed files

The numbers come from the check reports of the packed files. The hair distance must stay under 1 mm in either direction. The limit in the stance and the walk is 300 mm² of visible skin or trouser. The long-stride column reports a stress pose. 22 of these residents passed two independent Blender readings on 28 December. 01 and 12 were accepted a day earlier.

| Resident | Root distance, mm | Ordinary, mm² | Long stride, mm² | LOD1 / LOD2 outline change, mm |
|---|---:|---:|---:|---:|
| 01 Freight porter | 0.881 | 0 | 4 | 0.91 / 4.08 |
| 02 Lighter pilot | 0.890 | 0 | 108 | 1.12 / 2.95 |
| 03 Shipwright | 0.889 | 7 | 1,251 | 2.40 / 4.38 |
| 04 Den runner | 0.890 | 29 | 0 | 1.70 / 2.77 |
| 05 Tea factor | 0.899 | 0 | 2,563 | 1.20 / 3.74 |
| 06 Fish seller | 0.895 | 230 | 4,426 | 1.20 / 6.58 |
| 07 Skein dyer | 0.854 | 76 | 916 | 1.20 / 3.24 |
| 08 Dumpling cook | 0.900 | 0 | 781 | 1.41 / 6.20 |
| 09 Scales inspector | 0.868 | 4 | 0 | 1.99 / 4.97 |
| 10 Customs scribe | 0.881 | 0 | 0 | 1.19 / 2.74 |
| 11 Yamen constable | 0.899 | 34 | 0 | 1.19 / 2.78 |
| 12 Guild broker | 0.892 | 0 | 1,834 | 1.35 / 5.26 |
| 13 Teahouse host | 0.907 | 0 | 7 | 2.12 / 4.18 |
| 14 Lantern maker | 0.910 | 0 | 738 | 1.55 / 3.55 |
| 15 Martial instructor | 0.899 | 0 | 0 | 2.52 / 5.76 |
| 16 Caravan escort | 0.899 | 0 | 610 | 2.39 / 3.79 |
| 17 Orchard grower | 0.889 | 0 | 65 | 1.35 / 4.77 |
| 18 Weaver | 0.900 | 38 | 5,634 | 1.33 / 5.18 |
| 19 Pot mender | 0.900 | 0 | 202 | 1.59 / 3.98 |
| 20 Water carrier | 0.924 | 0 | 619 | 0.68 / 5.20 |
| 21 Offering florist | 0.910 | 0 | 421 | 1.20 / 4.26 |
| 22 Temple attendant | 0.940 | 0 | 3,170 | 1.50 / 6.14 |
| 23 Signal keeper | 0.897 | 0 | 0 | 1.17 / 2.72 |
| 24 Headland watchman | 0.872 | 144 | 2,972 | 1.13 / 3.69 |

The host's thumbs stayed within 0.402 mm of the tray rim and the fingers within 0.210 mm of the base across 28 sampled poses. No tested fingers, sleeves or hands crossed the tray. The dyer's thumbs pressed 1.43 and 1.81 mm into the yarn. The lantern maker's little finger pressed 2.73 mm into the handle. These fit the team's 3 mm allowance for contact pressure. Both remain useful close-up checks.

## Unreal and the target baseline

![Pinned studies on the left and revised models on the right in the shade lab](previews/lab-shade.webp)

The picture compares the host and the scribe with their pinned studies. It comes from the first lab run of 28 December, which took 191 frames of 13 and 101 of 10 in noon, shade, rain and lamp light, at 2 m and 6 m, on Epic and Low.

A second run imported the final full and reduced meshes of all 24 residents. No joint stood more than 0.044 mm from Blender in any clip, and no switch of detail level changed the picture more than the largest ordinary walking step. The [hand-off](HANDOFF.md#unreal) shows the walk of everyone.

The collars of 10 and 13 retain a narrow band of painted cloth in left profile. Both outfits lose midtones in shade at 6 m. The scribe's ledger can hide the face during the raised-arm test. Live facial acting and the lighting of the city still need verification.

Against the [target frames](../../../docs/character-baseline.md#target-frames), the main gaps are evenly spaced locks, the way cloth bends under weight and finger definition. The reviewers could identify each trade without labels. These observations are informal. The [production review](../../../docs/character-model-standard.md#target) remains open. No reference imagery was added to the repository.

Use the [face commands](../../../tools/dcc/shuangjin_r2/README.md#check-the-face-on-the-exported-model) to repeat the checks. Keep identical camera settings when comparing builds. The face projection reports area in mm² and cannot judge expression or identity.
