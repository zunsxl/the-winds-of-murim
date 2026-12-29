# Sixth city reading · interrupted during comparison

**No final pair of city decisions.** On 29 December both readers separately completed the 347 blind sheets and submitted their digests. During the second stage the temporary checkout and its raw images became unavailable. The [review log](retained.json) records the interruption. No earlier or provisional decision was carried forward.

The candidate was `d5210a1130af0db050c8dcdacde601802ee7f4f0`. The [first twelve](cast-01-12.webp) and [last twelve](cast-13-24.webp) are shown at noon and by lamplight through the 75° lens. The [comparison with the incoming draft](changes.webp) and the [previous set of repairs](../five/follow-up.webp) give the context for this reading.

### What survived

The primary checkout retained the full frame table, the two alias orders, run measurements and the comparison pictures below. The table lists the SHA-256 digests independently verified before the interruption. Each recovered record had to match the original bytes. The [verbatim file](verbatim.json) stores the original line endings for verification. Concatenate each record’s lines with no separator, encode as UTF-8 and compare the digest. The separate target reader has no city vote. The [partial Designer report](D-partial.md) covers source and guide checks without a city verdict. The [partial Art Reviewer comparison](R-partial.md) covers 01 to 10 only and was saved separately after the interruption. The complete second stage could not be recovered. Its missing decisions remain uncounted.

| Record | Retained material | Original SHA-256 |
|---|---|---|
| Designer, unaided | [Exact text recovered](D-blind.md) | `662ff579d7b0a550a8fd5ae96393e5a2247ce4871045ad8314b50709bc8d6c58` |
| Art Reviewer, unaided | [Exact text recovered](R-blind.md) | `c5a632e359d8ce001197e33ff8f00363cbd8863a9c2758a8bb3c24554a9dbedc` |
| Target reader | [Exact text recovered](target-reader.md) | `ee05c0f7f49be9af32203821f23fe9600997775f701bacb0a8c7c0abd5d9f10c` |

## What changed

Six residents use a different finish on the hands and forearms. Their skin material also covers the temples, jaw and a strip above the brows. When a correction for shiny hands reached this strip, it could split the highlight on the forehead. On 10, the split followed the face chart boundary in the +30° night view. Three optional material values now blend across a band on the forearms in bind coordinates. Both sides of the head join have the same finish. This changes no delivered pixels or geometry. The lab path still uses its original controls.

[![The scribe at the same angle, time, exposure and head pose](10-night-head.webp)](10-plus.webp)

The [wider view](10-plus.webp) includes both hands. The prior capture is on the left and this revision on the right, night above noon. The [54 technical comparisons](pairs.json) span 07, 08, 10, 11, 16 and 24. The separate matched take for 10 keeps the eye position, head yaw and pitch, camera, time and exposure identical. Other comparisons have some pose drift. These are separate editor checks outside the blind sheets.

- On the night forehead, 76 sample pairs 1.5 pixels to either side of the projected join give a median signed luma step of 7.37 before and 0.98 after, on the 0–255 scale. Mean absolute difference fell from 7.48 to 3.21. The projection uses a rigid head and omits roll.
- Mean absolute change in the three sampled patches inside the hands was 0.52, 0.67 and 0.66. In the [escort’s diagnostic portrait](16-brow.webp) the earlier highlight over the eyebrow got a little stronger. Peak luma in the sample changed from 123.62 to 130.56.
- A [repeat with the full cast](10-city.webp) gave a median step of 1.02 on the same night join, and 0.16, 0.11 and 0.12 in the three hand samples. Of the [54 views](city-pairs.json), 51 matched the earlier eye position within a thousandth of a millimetre. Three on 08 shifted by 2.94 mm. The largest exposure difference was under 0.001 EV.
- The [geometry and material checks](hand.json) cover all three meshes for each wearer. All 51,130 tested vertices with dominant hand or finger weights receive the hand setting. No sampled face vertex receives it. No sampled skin with another dominant bone outside the hand and forearm receives it. These are vertex checks on the source mask. Interpolation, light and camera position still matter in the image.

## What counts

[AC-009](../../../specs/v0.4.0.md#acceptance-criteria) and [T-ART-22](../../../specs/v0.4.0-technical-spec.md#test-plan) require the Designer and an independent Art Reviewer each to pass **every** resident under [PROC-004](../../../decisions.md#standing-rules). One player-visible integration fault is enough to fail a resident. The reviewers use Epic for the visual decision and Low for completeness. Each must judge both clear spring noon and 22:30 on the running city map.

[ART-045 and ART-046](../../../specs/v0.4.0.md#art-requirements) put the changes in the imported materials, their assignment and the residents’ places. The 442 files used by the importer must match the delivered hashes. The [model exceptions](../README.md#exceptions-in-the-models) remain with the owner. None is waived here. This review does not promote the models, accept a district, certify packaged play or authorize release.

## How to read the evidence

Each reader saw the whole cast in a different random order. The packet maker copied each sheet to the second order, without changing a pixel. An independent check decoded every sheet back to the corresponding boxes of the source PNGs. It found all 646 clear-weather images exactly once per role. Neither role received the key, previous decisions, delivery previews, target images or the other role's work before recording its unaided impressions. Each reviewer received 347 PNGs in four batches as the editor completed the views. The first batch held 96 portrait, blink and gaze sheets. Then came 120 player sheets, 59 distance and fixed-level sheets and 72 Low sheets. The same layout and join functions were used throughout. An alias remained the same through all four batches. The full key was assembled only after all source frames verified. Both first readings were frozen by SHA-256 before the comparison step.

Each numbered sheet is a native crop. Read left to right and then down. For the person under review use the centre of the frame. Other residents may be in view. The [frame table](frames.tsv) gives the camera and observed state of each image. The [capture index](capture.json) contains the aliases, source revisions, import and build digests, actual run IDs, uncovered distance pairs and the live samples.

| Sheet | Evidence |
|---|---|
| 01, 02 | Epic 24° diagnostic portraits from 2 m, noon and night |
| 03 | Full figure through the 75° player lens, noon and night |
| 04, 05, 06 | Same lens at a horizontal offset of 2 m and height of 1.58 m, noon, night and closed lids at noon |
| 07-1, 07-2 | Matched views across each natural change of detail, where a sight line exists |
| 08, 09 | Low portrait and full figure, each at noon and night |
| 10 | Epic from behind or a rear quarter |
| 11 | All three meshes from a single camera. Diagnostic only for a distance change |
| 12, 13 | Blink at open, half and closed. Left and right, then up and down through 24° |
| 14 | Low closed lids and left gaze on the middle mesh |

### Camera and light

The clear set includes 502 Epic frames at 2560 × 1440 and 144 Low frames at 1920 × 1080. The editor ran `L_ShuangjinCrossings` offscreen with a fixed 30 Hz step, seed 20260101, spring day 3, scale 100%, TSR and the game's own lights. `r.DynamicGlobalIlluminationMethod` and `r.ReflectionMethod` were 1. The city uses Burley skin scattering, a strand-directed hair surface and a separate film over the iris. Face, gaze and blink stills use the typed switches. The recording checks the requested person, settled eyes and blink, shapes on the first two meshes, render-thread level and the separate garment material value. The third level has no facial shapes. The shelter flag describes the camera location. Each resident has a separate five-point test of the roof overhead.

The standard figure camera stands 4.5 m away, with shorter alternatives indoors. The portrait is 2 m from the eyes. The table gives the actual lens-to-subject distance. For natural switches it is measured to the centre of the extended mesh bounds. Changes are at 8 and 16 m except for the shipwright at 16 and 24 m and the watchman at 8 and 32 m. The new standing place in the customs room also clears the 8 m approach for 10. The shipwright and the pilot both clear the lamp comparison in the [placement survey](survey.json). Measured at the fitted soles, the largest absolute ground discrepancy in the cast was 1.9751 cm against a 2 cm limit.

The 35 pairs in the blind sheets all show the next detail level automatically. In each pair the two frames share a camera angle, lens shelter, session and run. Exactly 78 frames separate the two captures. The largest exposure difference was 0.3856 EV through the 15.5 to 16.5 m approach to the porter. The buildings block both pairs for 05, 07, 08, 09 and 12 and the longer pair for 10, 13 and 22. The fixed-camera diagnostic covers all 24. None of the blocked approaches is recorded as a successful automatic switch.

### Comparison controls

The controls include both [lighting references](../../../visual-fidelity.md#what-the-artist-should-build), the approved [character direction](../../../decisions.md#character-direction), [finished pinned residents](../../../../ArtSource/Characters/Shuangjin/README.md), the [second-pass delivery](../../../../ArtSource/Characters/ShuangjinR2/README.md), the [raised floor](../../../character-model-standard.md#raised-floor) and new offscreen views of the draft at `f0839f65a`. For the separate [target comparison](../../../character-model-standard.md#target), three readers assessed face, hair, dress and hands beside verified gameplay frames F02, F10, F04, B01 and D01 as applicable. The local comparison boards used the measured camera, eye point and an estimated 23 cm head for like-sized views. Only these secondary boards were scaled. F01 and D02 returned HTTP 403. A07 is cinematic. No movement clip is listed. A target gap is recorded for a passer-by and does not on its own fail city integration. The reference images stay outside the repository.


### Matched cameras

A [frame-by-frame check](matched-cameras.json) matched all 694 views with the fifth reading, including the supplemental rain views. The camera coordinates, frame numbers, clock ticks, lens shelter and rendered levels agreed in each pair. The largest exposure change was 0.0142 EV. The largest difference in the recorded eye point was 2.94 mm. A matching camera cannot remove the effects of an idle pose or the history of light in the room.

### Supplementary cameras

[Additional frames](additional.json) include 94 unscaled lateral shots and 187 distance checks. The lateral views are 2 m, Epic in daylight and at night, normally about 30° either side of the regular shoulder. The den wall limits 04 to one side. The head and eyes in the diagnostic stills are held. For every reachable switch we compared the automatic choice at a narrow interval and then forced both adjacent levels at a fixed lens position. The latter separates a change of mesh from a change in viewpoint.

A return to the title screen could change light on the shrine wall in the [previous work](../five/README.md#session-boundaries). The new control series groups the views in short sessions. The [73 automatic pairs](sessions.json) across the main and extra sets all stayed within their respective sessions. A patch on the temple wall read 56 on both main images and 28 and 29 in the extra pair. Light still differs between runs. For the porter the narrower pair at 15.96 and 16.04 m reads +0.100 and +0.088 EV. For the watchman, the forward-facing view 4.45 m above the ground is an inspection angle. A second [lower approach](stair.webp) follows a possible player camera along the stair. Firewood hides the feet. The [six-frame series](stair.json) uses a left shoulder position checked against exported collision. There was no live traversal of the route.

### Meeting the orchard grower

[The Epic encounter](meeting-epic.webp) and [the Low encounter](meeting-low.webp) show Hua Yan facing 17 from 30° off the body axis at a horizontal distance of 2 m from the eyes. Each row shows the first observed tracking, the settled look and the return to rest. Noon is above night. In this run the hero stands still in front of the grower. The game controls the eyes, head and blink. Each time of day has 25 samples through the actual 75° shoulder camera, with automatic mesh choice. The hero’s temporary starting position was put back byte for byte. These are samples, so the onset of an event can precede its first appearance in the table.

The largest separation between the settled target and Hua Yan’s eye point was 0.030 cm. This measures the point the resident intended to look at. Separately, [T-ENG-63](aim.json) measures both pupils on the full mesh after the applied shapes and head transform. It uses five positions relative to each resident’s stance, including each side, for 30 settled frames each in an Unreal test world. The largest error over all 120 cases was 0.287°, below 1.5°. Neither measurement substitutes for the visual decision.

### Holds, repeat and rain checks

The [scribe’s cheek fringe at night](10-night-hold.webp) and [the host’s tray at noon](13-noon-hold.webp) show nine native samples apiece. The [36 observations](hold.json) cover both noon and night. With the camera, gaze and head held, samples are 11 game frames apart. The mean absolute difference between successive 8-bit luma readings on the cheek and hair sample was 0.36 by day and 0.41 by night. For the tray it was 0.81 by day and 0.23 by night. This measures variation between samples. In a [narrower 150-pixel selection on the lock](10-fringe.json), the 95th percentile of temporal standard deviation was 0.67 at noon and 1.08 at night. Some dark points at the hair edge remain visible. The sequence cannot establish the appearance in motion.

Another editor start repeated the 144 Epic player views [in the same order](repeat.json). Camera coordinates matched to within one billionth of a centimetre. Every frame number matched. The largest absolute change of median luma in the central 256 × 256 pixels was 3 on the 0–255 scale. The largest exposure difference was 0.008831 EV. This checks repeatability in the same sequence only.

The 48 additional Epic rain frames were excluded from the blind decisions. The following paired views show each resident at the same lens position in clear weather and rain. The readout measures world wetness. The camera's shelter flag cannot establish whether a specific person is dry.

[01–06](rain-0.webp) · [07–12](rain-1.webp) · [13–18](rain-2.webp) · [19–24](rain-3.webp) · [Camera and crop details](weather.json)

## Verification record

The placement survey reproduced the preceding result byte for byte. See the [measured positions](survey.json). The largest sampled distance from the ground was 1.9751 cm, and all 24 positions passed. Two fresh Unreal sessions reopened the full import, with 365 bound slots, 275 maps and 442 hash-verified delivery inputs. The Development editor build, 105 Python tests and 204 Unreal automation cases in `Residents+Hero+Camera+Hook` passed on the candidate. The [exhibit index](exhibits.json) records file digests. The [additional technical material](details.json) indexes the local files supplied after both first readings were frozen. The native WebP sheets were decoded and checked against their source crops.

All 694 entries in the [frame ledger](frames.tsv) were captured on `d5210a113` in the isolated `t3-8cd1103d-28f78599790267f4` worktree. The source archive paths are historical. The native comparison exhibits and measurements were copied before the checkout disappeared. The raw screenshots, the original packet key and some working notes are unavailable. No performance, packaged or Shipping result is claimed. Snow, separate fog, dawn and dusk were outside this check.

## Follow-up

The next check starts with a fresh pair and all 24 people. Refer to the [review summary](../README.md) for the latest completed decisions.
