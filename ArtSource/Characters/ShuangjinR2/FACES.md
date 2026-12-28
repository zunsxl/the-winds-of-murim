# Shuangjin face review · 28 December 2026

An independent reviewer examined all 25 packed studies from `3c5ae5b41` against the pinned cast at `98285c04b`. Each had a work pose, a level front view and a three-quarter view. The reviewer checked 11 additional blink pairs. All 25 exported heads were also tested at rest and full blink from the front and both 31° angles. These are close views at 2 m, with a narrow lens.

![Earlier work pose, revised work pose and revised rest shape for each delivered model](previews/face-study.webp)

## Why the host looked uneven

In the earlier image of 13 the eyes dropped about 22 pixels across the 1080-pixel frame. With her head level the difference was about four pixels. The 3° roll amplified a small anatomical difference, and heavier shading on one upper lid made that eye look smaller. The revision reduces the roll to 0.35°, fits the lid rims and adjusts local shading. It keeps the smile, one-sided dimple and original eye size.

The same symptom had different causes across the cast. On several bearded faces, fitting the hair moved the outside of the lips and left the mouth lining behind. The revised face step moves the lining with both lips and tapers the displacement before it reaches the teeth. A painted highlight can also look like an open eye on a closed lid, even when the geometry blocks the iris.

## Observations on the incoming models

These are review findings. Only **07, 10, 13 and 14** have new packed files in this checkpoint. See the [hand-off](HANDOFF.md) for the open repairs.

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
| 15 | Check a pale dot by the ear. Keep the stern creases. |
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

Each of these four revisions passed two independent Blender readings. Reviewers inspected turns, six walk poses at three angles, close views, the earlier model and pinned controls. The maximum hair distance must stay under 1 mm in either direction. The ordinary stance and walk limit is 300 mm² of visible skin or trouser. The separate long-stride column reports a stress pose.

| Resident | Root distance, mm | Ordinary, mm² | Long stride, mm² | LOD1 / LOD2 outline change, mm |
|---|---:|---:|---:|---:|
| 07 Dyer | 0.854 | 76 | 916 | 1.20 / 3.24 |
| 10 Scribe | 0.881 | 0 | 0 | 1.19 / 2.74 |
| 13 Host | 0.907 | 0 | 7 | 2.12 / 4.18 |
| 14 Lantern maker | 0.910 | 0 | 738 | 1.55 / 3.55 |

The host's thumbs stayed within 0.402 mm of the tray rim and the fingers within 0.210 mm of the base across 28 sampled poses. No tested fingers, sleeves or hands crossed the tray. The dyer's thumbs pressed 1.43 and 1.81 mm into the yarn. The lantern maker's little finger pressed 2.73 mm into the handle. These fit the team's 3 mm allowance for contact pressure. Both remain useful close-up checks.

## Unreal and the target baseline

![Pinned studies on the left and revised models on the right in the shade lab](previews/lab-shade.webp)

The isolated Unreal 5.8 lab saved and reopened the host and scribe. It recorded 191 host frames and 101 scribe frames, including pinned controls. The lab used noon, shade, rain and lamp lighting and matched 2 m and 6 m shoulder views on Epic and Low. Both presets selected LOD0 throughout. The recorded images predate the reduced-level normal repair. The full-detail mesh, clips and textures were unchanged by it.

The collars retain a narrow band of painted cloth in left profile. Both outfits lose midtones in shade at 6 m. The scribe's ledger can hide his face during the raised-arm test. The clips exercise body motion only. Live facial acting, detail-level transitions and lighting in the city still need verification.

Against the [target frames](../../../docs/character-baseline.md#target-frames), the main gaps are evenly spaced locks, the way cloth bends under weight and finger definition. The reviewers could identify each trade without labels. These observations are informal. The [production review](../../../docs/character-model-standard.md#target) remains open. No reference imagery was added to the repository.

Use the [face commands](../../../tools/dcc/shuangjin_r2/README.md#check-the-face-on-the-exported-model) to repeat the checks. Keep identical camera settings when comparing builds. The face projection reports area in mm² and cannot judge expression or identity.
