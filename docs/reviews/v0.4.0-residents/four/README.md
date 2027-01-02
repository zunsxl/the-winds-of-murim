# Fourth city reading · 29 December 2026

**Four of 24 passed both reviewers. AC-009 was not met.** The Designer passed eight, the independent Art Reviewer seven. Seven passed one reader and thirteen neither. Both retained a model exception on every person. No verdict was blocked.

The candidate was `842331af0292e02bb9f23695f6987b6e84b92bdf`. The pilot’s eyes were clear under the brim, the crown reflected the shrine and the carrier’s shoulder kept its brown leather. Both readers saw the shipwright’s spots survive at 16 m. The Designer also saw new speckling on his arm at night. Both cleared the grower’s live response in the sampled encounter. They flagged the border stitches vanishing on reduced meshes, bright tray noise and missing armour detail. Six people looked suspended over planks or paving to the Art Reviewer. The reports preserve the differences over specific hands, cloth edges and changes of light.

| ID | Resident | Designer | Art Reviewer |
|---|---|---|---|
| 01 | Freight porter | D14 · **Fail** | R23 · **Fail** |
| 02 | Lighter pilot | D05 · Pass | R19 · Pass |
| 03 | Shipwright | D15 · **Fail** | R13 · Pass |
| 04 | Den runner | D02 · **Fail** | R16 · **Fail** |
| 05 | Tea factor | D21 · **Fail** | R04 · **Fail** |
| 06 | Fish seller | D03 · Pass | R15 · Pass |
| 07 | Skein dyer | D06 · Pass | R12 · **Fail** |
| 08 | Dumpling cook | D20 · **Fail** | R08 · **Fail** |
| 09 | Scales inspector | D12 · Pass | R06 · **Fail** |
| 10 | Customs scribe | D23 · **Fail** | R18 · **Fail** |
| 11 | Yamen constable | D08 · **Fail** | R09 · Pass |
| 12 | Guild broker | D04 · Pass | R07 · **Fail** |
| 13 | Teahouse host | D13 · **Fail** | R22 · **Fail** |
| 14 | Lantern maker | D01 · Pass | R24 · **Fail** |
| 15 | Martial instructor | D19 · **Fail** | R20 · **Fail** |
| 16 | Caravan escort | D22 · **Fail** | R11 · **Fail** |
| 17 | Orchard grower | D18 · **Fail** | R05 · **Fail** |
| 18 | Weaver | D17 · **Fail** | R21 · **Fail** |
| 19 | Pot mender | D07 · Pass | R01 · Pass |
| 20 | Water carrier | D16 · **Fail** | R10 · **Fail** |
| 21 | Offering florist | D11 · **Fail** | R02 · Pass |
| 22 | Temple attendant | D24 · Pass | R03 · Pass |
| 23 | Signal keeper | D10 · **Fail** | R17 · **Fail** |
| 24 | Headland watchman | D09 · **Fail** | R14 · **Fail** |

### What the readers saw

The [Designer’s unaided notes](D-blind.md) and [Art Reviewer’s unaided notes](R-blind.md) precede the comparison with earlier evidence. Their [Designer](D-final.md) and [Art Reviewer](R-final.md) records give the final city and separate model decisions for each alias, including where they changed their minds. The [target reader](target-reader.md) compared features only. The [result index](results.json) gives the individual marks and SHA-256 digests of the [original records](verbatim.json). The [brief archive](../briefs.json) preserves both briefs. To verify a record, concatenate its JSON `lines` in order with no separator and take the SHA-256 of the UTF-8 bytes. The Markdown copies normalize line endings, the UTF-8 signature and trailing whitespace. Links to local reference boards are printed as labels. The [target inputs](target-inputs.json) preserve their hashes and measured positions. The original local index uses CRLF with no trailing newline. The [first](../FIRST.md) and [second](../SECOND.md) briefs describe the order. The earlier points ([D](D-known.md) and [R](R-known.md)) were disclosed only after both unaided reports were frozen.

## What counts

[AC-009](../../../specs/v0.4.0.md#acceptance-criteria) and [T-ART-22](../../../specs/v0.4.0-technical-spec.md#test-plan) require the Designer and an independent Art Reviewer each to pass **every** resident under [PROC-004](../../../decisions.md#standing-rules). One player-visible integration fault is enough to fail a resident. The reviewers use Epic for the visual decision and Low for completeness. Each must judge both clear spring noon and 22:30 on the running city map.

[ART-045 and ART-046](../../../specs/v0.4.0.md#art-requirements) put the changes in the imported materials, their assignment and the residents’ places. The 442 files used by the importer must match the delivered hashes. The [model exceptions](../README.md#exceptions-in-the-models) remain with the owner. None is waived here. This review does not promote the models, accept a district, certify packaged play or authorize release.

## How to read the evidence

Each reader saw the whole cast in a different random order. The packet maker copied each sheet to the second order, without changing a pixel. An independent check decoded every sheet back to the corresponding boxes of the source PNGs. It found all 644 clear-weather images exactly once per role. Neither role received the key, previous decisions, delivery previews, target images or the other role's work before recording its unaided impressions. Both first readings were frozen by SHA-256 before the comparison step.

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

The clear set includes 500 Epic frames at 2560 × 1440 and 144 Low frames at 1920 × 1080. The editor ran `L_ShuangjinCrossings` offscreen with a fixed 30 Hz step, seed 20260101, spring day 3, scale 100%, TSR and the game's own lights. `r.DynamicGlobalIlluminationMethod` and `r.ReflectionMethod` were 1. The city uses Burley skin scattering, a strand-directed hair surface and a separate film over the iris. Face, gaze and blink stills use the typed switches. The recording checks the requested person, settled eyes and blink, shapes on the first two meshes and render-thread level. The third level has no facial shapes. Camera shelter refers to the lens, not a measurement of the resident's roof.

The standard figure camera stands 4.5 m away, with shorter alternatives indoors. The portrait is 2 m from the eyes. The table gives the actual lens-to-subject distance. For natural switches it is measured to the centre of the extended mesh bounds. Changes are at 8 and 16 m except for the shipwright at 16 and 24 m and the watchman at 8 and 32 m. At 7.8 m three earlier cameras already saw the middle mesh. Those frames failed validation. Measuring to the extended bounds fixed the comparisons without changing the switches. A capstan, a maple branch and a shelter boundary required paired retakes for 04, 16 and 24. The two watchman views now read the same exposure.

Every one of the 34 natural pairs shows adjacent rendered levels, with neither forced. Six interiors prevent both pairs and two others prevent the longer pair. All 24 have the same-camera diagnostic. The 48 extra Epic rain views in the table were kept out of the blind packets.

### Comparison controls

The controls include both [lighting references](../../../visual-fidelity.md#what-the-artist-should-build), the approved [character direction](../../../decisions.md#character-direction), [finished pinned residents](../../../../ArtSource/Characters/Shuangjin/README.md), the [second-pass delivery](../../../../ArtSource/Characters/ShuangjinR2/README.md), the [raised floor](../../../character-model-standard.md#raised-floor) and new offscreen views of the draft at `f0839f65a`. For the separate [target comparison](../../../character-model-standard.md#target), three readers assessed face, hair, dress and hands beside verified gameplay frames F02, F10, F04, B01 and D01 as applicable. The local comparison boards used the measured camera, eye point and an estimated 23 cm head for like-sized views. Only these secondary boards were scaled. F01 and D02 returned HTTP 403. A07 is cinematic. No movement clip is listed. A target gap is recorded for a passer-by and does not on its own fail city integration. The reference images stay outside the repository.


### Extra angles and repeated views

The second reading also had a native 75° view on either side of the main two-metre view, at noon and at night. A wall allows only one side for 03 and 05. The eyes are held on the body axis in these images. The [supplementary observations](additional.json) record the actual offsets, lighting and hashes.

To tell a change in the mesh from a change in distance, we also compared adjacent levels through a fixed 75° camera at each switch with a matched sight line. This diagnostic shows the effect of forcing one level and then the other without moving the camera. The natural pairs remain the test of switching in play. For 14 and 21 another angle clears the foreground at their feet. For 24 we used a second rear angle and a raised camera 4.45 m above the base of the tower approach to inspect the front of the armour from 31 and 33 m. The latter is an inspection viewpoint above the normal camera height. It supplements the outdoor view from behind and cannot by itself establish what a player sees from the path.

### Meeting the orchard grower

[The Epic encounter](meeting-epic.webp) and [the Low encounter](meeting-low.webp) show Hua Yan approaching 17 from 30° off the body axis at a horizontal distance of 2 m from the eyes. Each row shows the first observed tracking, the settled look and the return to rest. Noon is above night. In this run the hero stands still in front of the grower. The game controls the eyes, head and blink. Each time of day has 25 samples through the actual 75° shoulder camera, with automatic mesh choice. The hero’s temporary starting position was put back byte for byte. These are samples, so the onset of an event can precede its first appearance in the table.

The largest separation between the settled target and Hua Yan’s eye point was 0.030 cm. This measures the point the resident intended to look at. Separately, [T-ENG-63](aim.json) measures both pupils on the full mesh after the applied shapes and head transform. It uses five positions relative to each resident’s stance, including each side, for 30 settled frames each in an Unreal test world. The largest error over all 120 cases was 0.287°, below 1.5°. Neither measurement substitutes for the visual decision.

### What was repeated

We compared [144 separate resets](repeat.json) of the same Epic figure, shoulder, closed and back views. The largest difference in median luma across the centre 256 × 256 pixels was two 8-bit codes. The maximum absolute change in exposure was 0.002402 EV. This tests repeatability only. For the temple attendant the additional approach along the shrine showed intermediate shades between 7.8 and 8.2 m. Neither reader found a distinct brightness jump at the 8 m switch.

The frame ledger includes 638 images from `abd10cf61` whose build, assets, neighbourhood, requested views and observed state were still valid. The remaining 54 were captured at `842331af0`. The separate feature reader saw the same portrait subjects, shoulders, figures and rear angles at the earlier revision. The six clear retakes changed three pairs of distance cameras. The other 48 were rain checks. The source archive is `Saved/Residents/round-four` in the implementation checkout.

## Target comparison

Each cell counts **level / behind / well behind**, with 24 judgements per feature per reader. These are separate impressions. The third reader has no vote on integration.

| Reader | Face | Hair | Dress | Hands |
|---|---|---|---|---|
| Designer | 11 / 13 / 0 | 1 / 22 / 1 | 3 / 20 / 1 | 8 / 14 / 2 |
| Art Reviewer | 15 / 8 / 1 | 3 / 18 / 3 | 6 / 18 / 0 | 13 / 10 / 1 |
| Target reader | 20 / 4 / 0 | 3 / 20 / 1 | 8 / 15 / 1 | 9 / 14 / 1 |

## Next work

Character art and rendering took the material edges, tray, missing stitches and plate relief. The city and runtime work concerned standing light, camera clearance and contact with the floors of the six rooms. Geometry and paint issues in the delivery remain with the owner. A subsequent review uses a fresh pair of readers and a new order for each of them.
