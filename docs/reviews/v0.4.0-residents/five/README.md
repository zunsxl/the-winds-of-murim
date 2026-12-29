# Fifth city reading · 29 December 2026

**15 of 24 residents passed both independent city reviews at `6a7dc01c9`. AC-009 remains open.** The Designer passed 16 and the independent Art Reviewer passed 20. Only one reader passed 6, and neither passed 3. Neither reader reported a blocked decision. They both retained a model exception on every resident.

The candidate was `6a7dc01c94e2ef95fc46150aeed828179ea3862a`. Each reader received a different order of the 24 residents and all 347 sheets. The native cast sheets cover [districts one to three](cast-01-12.webp) and [districts four to six](cast-13-24.webp) by day and night. The [six paired views](changes.webp) compare the incoming draft against this build.

Both reviewers flagged the scribe’s forehead, the broker’s collar and the temple attendant’s moustache. The Designer also flagged two bars in the porter’s hair, narrow slits on the runner’s cape, a line across the fish seller’s throat, the cook’s wrist and broken diamonds on the constable’s quilt. The Art Reviewer saw the lantern maker’s white brow and hair disappear against the paving. Both credited the workroom footing, the watchman’s armour, the shipwright’s apron marks and the grower’s live response.

[Six workroom floors](workrooms.webp) show the change in contact under the shoes by lamplight. The [face comparison](faces.webp) shows 15, 16 and 23 at noon and at night. The [source coordinates](pairs.json) identify both builds. Camera exposure and position can differ. The delivered textures are the same.

| ID | Resident | Designer | Art Reviewer |
|---|---|---|---|
| 01 | Freight porter | D07 · **Fail** | R23 · Pass |
| 02 | Lighter pilot | D20 · Pass | R16 · Pass |
| 03 | Shipwright | D05 · Pass | R14 · Pass |
| 04 | Den runner | D04 · **Fail** | R19 · Pass |
| 05 | Tea factor | D16 · Pass | R08 · Pass |
| 06 | Fish seller | D18 · **Fail** | R17 · Pass |
| 07 | Skein dyer | D13 · Pass | R09 · Pass |
| 08 | Dumpling cook | D22 · **Fail** | R22 · Pass |
| 09 | Scales inspector | D15 · Pass | R05 · Pass |
| 10 | Customs scribe | D02 · **Fail** | R11 · **Fail** |
| 11 | Yamen constable | D06 · **Fail** | R15 · Pass |
| 12 | Guild broker | D11 · **Fail** | R21 · **Fail** |
| 13 | Teahouse host | D24 · Pass | R03 · Pass |
| 14 | Lantern maker | D19 · Pass | R04 · **Fail** |
| 15 | Martial instructor | D12 · Pass | R02 · Pass |
| 16 | Caravan escort | D08 · Pass | R13 · Pass |
| 17 | Orchard grower | D03 · Pass | R06 · Pass |
| 18 | Weaver | D01 · Pass | R20 · Pass |
| 19 | Pot mender | D09 · Pass | R10 · Pass |
| 20 | Water carrier | D23 · Pass | R07 · Pass |
| 21 | Offering florist | D21 · Pass | R24 · Pass |
| 22 | Temple attendant | D17 · **Fail** | R12 · **Fail** |
| 23 | Signal keeper | D10 · Pass | R01 · Pass |
| 24 | Headland watchman | D14 · Pass | R18 · Pass |

### What the readers saw

The [Designer’s unaided notes](D-blind.md) and [Art Reviewer’s unaided notes](R-blind.md) precede the comparison with earlier evidence. Their [Designer](D-final.md) and [Art Reviewer](R-final.md) records give the final city and separate model decisions for each alias, including where they changed their minds. The [target reader](target-reader.md) compared features only. The [result index](results.json) gives the individual marks and SHA-256 digests of the [original records](verbatim.json). The [brief archive](../briefs.json) preserves both briefs. To verify a record, concatenate its JSON `lines` in order with no separator and take the SHA-256 of the UTF-8 bytes. The Markdown copies normalize line endings, the UTF-8 signature and trailing whitespace. Links to local reference boards are printed as labels. The [target inputs](target-inputs.json) preserve their hashes and measured positions. The original local index uses CRLF with no trailing newline. The [first](../FIRST.md) and [second](../SECOND.md) briefs describe the order. The earlier points ([D](D-known.md) and [R](R-known.md)) were disclosed only after both unaided reports were frozen.

## What counts

[AC-009](../../../specs/v0.4.0.md#acceptance-criteria) and [T-ART-22](../../../specs/v0.4.0-technical-spec.md#test-plan) require the Designer and an independent Art Reviewer each to pass **every** resident under [PROC-004](../../../decisions.md#standing-rules). One player-visible integration fault is enough to fail a resident. The reviewers use Epic for the visual decision and Low for completeness. Each must judge both clear spring noon and 22:30 on the running city map.

[ART-045 and ART-046](../../../specs/v0.4.0.md#art-requirements) put the changes in the imported materials, their assignment and the residents’ places. The 442 files used by the importer must match the delivered hashes. The [model exceptions](../README.md#exceptions-in-the-models) remain with the owner. None is waived here. This review does not promote the models, accept a district, certify packaged play or authorize release.

## How to read the evidence

Each reader saw the whole cast in a different random order. The packet maker copied each sheet to the second order, without changing a pixel. An independent check decoded every sheet back to the corresponding boxes of the source PNGs. It found all 646 clear-weather images exactly once per role. Neither role received the key, previous decisions, delivery previews, target images or the other role's work before recording its unaided impressions. Both first readings were frozen by SHA-256 before the comparison step.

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

The 35 pairs in the blind sheets all show the next detail level automatically. In each pair the two frames share a camera angle, lens shelter, session and run. Exactly 78 frames separate the two captures. The largest exposure difference was 0.3835 EV for the porter over the metre from 15.5 to 16.5 m. At 15.96 and 16.04 m, the two extra cameras read +0.10 and +0.09 EV. The buildings block both pairs for 05, 07, 08, 09 and 12 and the longer pair for 10, 13 and 22. The fixed-camera diagnostic covers all 24. None of the blocked approaches is recorded as a successful automatic switch.

### Comparison controls

The controls include both [lighting references](../../../visual-fidelity.md#what-the-artist-should-build), the approved [character direction](../../../decisions.md#character-direction), [finished pinned residents](../../../../ArtSource/Characters/Shuangjin/README.md), the [second-pass delivery](../../../../ArtSource/Characters/ShuangjinR2/README.md), the [raised floor](../../../character-model-standard.md#raised-floor) and new offscreen views of the draft at `f0839f65a`. For the separate [target comparison](../../../character-model-standard.md#target), three readers assessed face, hair, dress and hands beside verified gameplay frames F02, F10, F04, B01 and D01 as applicable. The local comparison boards used the measured camera, eye point and an estimated 23 cm head for like-sized views. Only these secondary boards were scaled. F01 and D02 returned HTTP 403. A07 is cinematic. No movement clip is listed. A target gap is recorded for a passer-by and does not on its own fail city integration. The reference images stay outside the repository.


### Additional checks after the unaided reading

The [ten comparisons](follow-up.webp) show a crop from the preceding review on the left and the same subject in this build on the right. [Screen coordinates and hashes](follow-up.json) identify the inputs. Sunlight and camera angle can change with the position. The [supplementary frame index](additional.json) covers 94 side shots and 187 distance checks. The side shots are 75° at 2 m, noon and night, normally 30° to each side of the stance. The den wall allows only a +42° view on 04. These held looks cannot demonstrate tracking.

For each of the 35 accessible detail changes we narrowed the approach to 2–8 cm on each side. We also held a camera at exactly the switching distance and forced the adjacent meshes. Those controls help distinguish a change in the character from the effect of moving through space. The automatic series remains the test of player visibility.

#### Session boundaries

The game returns to the title screen periodically in a long capture run. That happened between three pairs in the extra distance series, on 06 at 8 m, 16 at 16 m and 22 at 8 m. It also happened between two of the 64 close approach shots of 16 and 22. It never split a pair in the blind packet. In the shrine, at the same automatic middle-mesh camera position at 8.2 m, the median across five projected patches of wall was 68.4 in the primary capture and 29.8 after the restart. Both exposures were −3.45 EV. The digest of the requested frame inputs does not describe the preceding lighting history.

We [repeated the three interrupted pairs](continuous.json) in a single session, then compared the [automatic and fixed approaches in the shrine](temple.webp) from two directions. For −12°, the wall sample in the eye-centred crop went from 33 to 34 on the 0–255 scale. The full mesh held throughout gave 36 to 36. The middle mesh held throughout gave 37 to 37. In the interrupted sequence the same two positions had given 60 to 32. A [separate measurement of five projected wall patches](wall.json) found the uninterrupted switch in both the bright and dim lighting states. The [camera and patch measurements](temple.json) accompany the images. The [original approach series](approach.webp) includes [measurements](approach.json) on 16 as well as 22. Both readers had the original and repeated frames. The precise reason for the change in wall lighting across sessions is unresolved.

#### Watchman at 32 m

The main sight line is from behind. A raised camera 4.45 m above local ground shows the front of the iron at 31 and 33 m. This is an inspection angle. At a lower [shoulder position by the stair](stair.webp), firewood hides the feet. At the five positions used for this [additional series](stair.json), fifteen test lines to the skirt passed the obstruction. The lens follows a solution for the left Explore shoulder checked against exported collision at 101 points. The game took six frames there with its inspection camera. No live walk was recorded on this route.

The [armour samples](relief.json) compare the same screen boxes on consecutive forced levels. At 8 m, the mean absolute difference in 8-bit luma fell from 10.78 to 4.09. At the raised 32 m position it fell from 10.21 to 5.44. Highlights and changes of outline can affect that number. Neither comparison replaces judgement of the automatic switch.

### Meeting the orchard grower

[The Epic encounter](meeting-epic.webp) and [the Low encounter](meeting-low.webp) show Hua Yan facing 17 from 30° off the body axis at a horizontal distance of 2 m from the eyes. Each row shows the first observed tracking, the settled look and the return to rest. Noon is above night. In this run the hero stands still in front of the grower. The game controls the eyes, head and blink. Each time of day has 25 samples through the actual 75° shoulder camera, with automatic mesh choice. The hero’s temporary starting position was put back byte for byte. These are samples, so the onset of an event can precede its first appearance in the table.

The largest separation between the settled target and Hua Yan’s eye point was 0.030 cm. This measures the point the resident intended to look at. Separately, [T-ENG-63](aim.json) measures both pupils on the full mesh after the applied shapes and head transform. It uses five positions relative to each resident’s stance, including each side, for 30 settled frames each in an Unreal test world. The largest error over all 120 cases was 0.287°, below 1.5°. Neither measurement substitutes for the visual decision.

### Conditions outside the blind packet

Two additional editor starts repeated the 144 clear Epic player views. In [the original order](ordered.json), every frame ID matched and the largest change of median luma in the central 256 × 256 pixels was one on the 0–255 scale. Exposure differed by at most 0.020947 EV. In [a different order](repeat.json), looking from behind before taking the shoulder and blink views changed the fish seller’s noon exposure by up to 0.431697 EV. The median changed by six there. At the 95th percentile of changes across all 144 views it changed by one. All corresponding poses match to better than one billionth of a centimetre. The two orders help explain why it matters which view precedes a comparison.

The 48 additional rain captures were Epic noon portraits and figures. The pairs below are native crops of the figure camera with the clear view at left and rain at right. They use the same viewpoint in both conditions. They are a separate lighting check. The runner, escort, orchard grower and weaver get particularly pale in the rain. Indoors, the attendant loses face contrast. The weather readout gives world wetness 1 in all 48 rain frames. The camera's shelter flag cannot prove an individual resident stayed dry.

[01–06](rain-0.webp) · [07–12](rain-1.webp) · [13–18](rain-2.webp) · [19–24](rain-3.webp) · [Crop locations](weather.json)

Everything in the main [frame table](frames.tsv) was captured on `6a7dc01c9`. The full-resolution inputs remain in `Saved/Residents/round-five` in the review checkout. No packaged or Shipping build was tested. Fog-only, snow, dawn and dusk remain outside this reading.

## Target comparison

Each cell counts **level / behind / well behind**, with 24 judgements per feature per reader. These are separate impressions. The third reader has no vote on integration.

| Reader | Face | Hair | Dress | Hands |
|---|---|---|---|---|
| Designer | 22 / 2 / 0 | 5 / 19 / 0 | 10 / 13 / 1 | 7 / 16 / 1 |
| Art Reviewer | 19 / 5 / 0 | 0 / 23 / 1 | 4 / 19 / 1 | 11 / 12 / 1 |
| Target reader | 17 / 7 / 0 | 3 / 21 / 0 | 8 / 16 / 0 | 6 / 16 / 2 |

## Verification record

- The fresh import read-back verified 24 residents, 365 bound slots and 275 maps against the pinned inputs. The city placement survey reported no unresolved placements. The den runner, shipwright, escort, weaver and keeper all changed stance or position during the work.
- The 97 Python checks and 204 Unreal automation cases in `Residents+Hero+Camera+Hook` passed at the reviewed build. The [test log digest and pupil measurements](aim.json) describe the Unreal run.
- The [additional exhibit index](exhibits.json) records the files and hashes. PNG crops prepared for publishing were encoded as lossless WebP. Each was decoded and compared pixel for pixel. The internal [technical index](details.json) gives the local files supplied to the two readers after their initial observations.
- These results apply to the editor build. The original frame cost on the RTX 3080 predates the material and floor changes.

## Follow-up

The next material change confines the wrist finish to the hands and forearms on six residents. The comparison includes a matched night view of 10. Character art still needs to trace the mask boundary at 12’s neck, the moustache shape on 22’s middle mesh and the local cloth and hair edges. Check the lantern maker’s placement with the camera inside and outside the nearby shelter. The model lists remain with the owner.
