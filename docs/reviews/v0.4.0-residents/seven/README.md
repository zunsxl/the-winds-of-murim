# Seventh city reading · 29 December 2026

**10 of 24 residents passed both independent city reviews at `5a34cd326`. AC-009 remains open.** The Designer passed 10 and the independent Art Reviewer passed 16. Only one reader passed 6, and neither passed 8. Neither reader reported a blocked decision. They both retained a model exception on every resident.

The candidate was `5a34cd3263e017b743bc8476179f7979fa61863d`. The [first twelve](cast-01-12.webp) and [last twelve](cast-13-24.webp) are shown at noon and by lamplight through the 75° lens. The [comparison with the incoming draft](changes.webp) and the [previous set of repairs](../five/follow-up.webp) give the context for this reading.

Both readers found player-visible faults on 04, 08, 09, 10, 12, 18, 20 and 22. The Designer alone also returned 06, 07, 11, 15, 21 and 23. Both passed the porter and lantern maker after their changes. The earlier joint total was 15. Seven earlier joint passes did not repeat. The new readers found several of those issues in additional side views or when comparing with earlier evidence.

| ID | Resident | Designer | Art Reviewer |
|---|---|---|---|
| 01 | Freight porter | D10 · Pass | R07 · Pass |
| 02 | Lighter pilot | D14 · Pass | R24 · Pass |
| 03 | Shipwright | D09 · Pass | R20 · Pass |
| 04 | Den runner | D15 · **Fail** | R04 · **Fail** |
| 05 | Tea factor | D04 · Pass | R19 · Pass |
| 06 | Fish seller | D05 · **Fail** | R16 · Pass |
| 07 | Skein dyer | D11 · **Fail** | R03 · Pass |
| 08 | Dumpling cook | D13 · **Fail** | R14 · **Fail** |
| 09 | Scales inspector | D03 · **Fail** | R21 · **Fail** |
| 10 | Customs scribe | D02 · **Fail** | R22 · **Fail** |
| 11 | Yamen constable | D18 · **Fail** | R06 · Pass |
| 12 | Guild broker | D23 · **Fail** | R13 · **Fail** |
| 13 | Teahouse host | D24 · Pass | R09 · Pass |
| 14 | Lantern maker | D12 · Pass | R11 · Pass |
| 15 | Martial instructor | D21 · **Fail** | R05 · Pass |
| 16 | Caravan escort | D07 · Pass | R23 · Pass |
| 17 | Orchard grower | D19 · Pass | R02 · Pass |
| 18 | Weaver | D08 · **Fail** | R01 · **Fail** |
| 19 | Pot mender | D17 · Pass | R17 · Pass |
| 20 | Water carrier | D20 · **Fail** | R15 · **Fail** |
| 21 | Offering florist | D22 · **Fail** | R12 · Pass |
| 22 | Temple attendant | D01 · **Fail** | R08 · **Fail** |
| 23 | Signal keeper | D16 · **Fail** | R10 · Pass |
| 24 | Headland watchman | D06 · Pass | R18 · Pass |

### From the fifth reading to the seventh

01 and 14 newly passed both readers. Earlier joint passes on 07, 09, 15, 18, 20, 21 and 23 did not repeat. These are different readers. Several of the decisions changed when the readers saw the previous points and additional angles. A changed vote alone cannot establish a rendering regression. The [fifth record](../five/README.md) and the [interrupted sixth comparison](../six/README.md) are preserved separately. A vote from one set cannot be combined with an earlier vote.

[![The same views in the fifth and seventh readings](changed.webp)](changed.json)

**What changed in the images?** Each pair shows the fifth reading on the left and the seventh on the right. The inspector’s cuff already had pale steps in the earlier view. Both versions show the cuts below the weaver’s sleeve, the texture change across the carrier’s chest and the dark patch under the keeper’s jaw. For the instructor, compare the two pairs on the last row to see the effect of crossing 8 m.

The [eight matched crops](changed.json) have identical recorded camera and eye positions across builds. The mean absolute difference in 8-bit brightness across each rectangle ranges from 0.064 to 0.910. A crop includes nearby surfaces and may dilute the signal from a narrow edge. The apparent change in voting is larger than the image differences suggest. Fix the specific edges and repeat the same angles. Reverting to the earlier build would leave visible issues in place.

### What the readers saw

The [Designer’s unaided notes](D-blind.md) and [Art Reviewer’s unaided notes](R-blind.md) precede the comparison with earlier evidence. Their [Designer](D-final.md) and [Art Reviewer](R-final.md) records give the final city and separate model decisions for each alias, including where they changed their minds. The [target reader](target-reader.md) compared features only. The [result index](results.json) gives the individual marks and SHA-256 digests of the [original records](verbatim.json). The [brief archive](briefs.json) preserves both briefs. To verify a record, concatenate its JSON `lines` in order with no separator and take the SHA-256 of the UTF-8 bytes. The Markdown copies normalize line endings, the UTF-8 signature and trailing whitespace. Links to local reference boards are printed as labels. The [target inputs](target-inputs.json) preserve their hashes and measured positions. The original local index uses CRLF with no trailing newline. The [first](FIRST.md) and [second](SECOND.md) briefs describe the order. The earlier points ([D](D-known.md) and [R](R-known.md)) were disclosed only after both unaided reports were frozen.

## What changed

The [previous comparison](../six/README.md) shows why the forehead of 10 picked up a sharp highlight when the finish of her hands changed. The new work keeps that correction and revisits eight residents. These measurements test specific causes. A smaller number does not override a visible fault.

[![Day and night at the lamp shop, the cook’s wrist and the repaired cloth](work.webp)](work.json)

In each pair the [fifth reading](../five/README.md) is on the left and this build is on the right. These are unscaled crops from the 75° lens. [View the camera records](work.json). For 08 and 14 the camera follows the person. The [side comparisons](sides.webp) and their [record](sides.json) show a second angle for several of the other changes.

### Light and skin

- **14 · Lantern maker.** With the old placement, a camera on the edge of the shop shelter exposed a face still in direct sun. His light eyebrows could merge with the paving. A move of 93 cm in plan and a turn of 40° keep the face in shade at the same shop. His night lamp comparison is 1.85 against the 1.7 minimum. The [survey](survey.json) uses lamp strength before the city’s 0.24 multiplier. These figures do not measure the light at a pixel.
- **08 · Dumpling cook.** Turning him 15° towards the lamp left his feet in place. On 200 corresponding samples of the darkest part of the wrist fold, median brightness by night rose from 33.4 to 71.9. The underside remains shaded. See the [wrist](08-wrist.webp), [day](pair8_noon.webp) and [night](pair8_night.webp) against the sixth build.
- **06 · Fish seller.** Where the skin mask stopped across the exposed throat, the material now continues the scattering over warm skin. Across 158 samples on the earlier line, the median local contrast fell from 1.31 to 0.58 at noon and 1.48 to 0.67 at night. Nearby texture gave 0.66 and 0.64. The [sample sheet](06-tiles.webp) includes projected coverage and a contrast diagnostic. The [day](pair6_noon.webp) and [night](pair6_night.webp) pairs are native colour.

The [06 and 08 records](skin.json) preserve the sixth build’s measured sources and transforms, checked while that checkout still existed. Reported brightness is 0.2126 R + 0.7152 G + 0.0722 B on 8-bit display channels. Local contrast on 06 is the absolute difference from a Gaussian blur with a standard deviation of 0.85 pixels. The wrist projection fitted idle timing to the eye point. Allow a pixel or two of error. Changes of angle or ambient light do not isolate a change in the material.

### Cloth

- **11 · Yamen constable.** Two intact coat panels used different origins for the quilt diamonds. The game aligns the fine weave through the seam and leaves the large fold maps where they were. Across the 222 measured horizontal and vertical seam crossings, mean absolute brightness difference fell from 5.96 to 2.91 by day and 4.85 to 2.32 by night. The largest remaining day step follows a diagonal stitch across the join. The grain shifts across the viewer-left panel. Check both shoulders in the [noon](11-noon.webp) and [night](11-night.webp) views and [measurements](quilt11.json).
- **12 · Guild broker.** A small piece of the inner collar sampled the neck colour. Moving the one chart corner by seven texels reduced the fleck at (1319,719) from 16.5 to 1.4 above the surrounding median at noon and from 21.5 to 0.5 at night. A separate overlap near the earring called for a shoulder adjustment of up to 3.5 mm under the facing. The dark rim now covers the sampled intrusion. A small warm neck edge remains lower down. The [measurements](seams.json) include the changes just outside the contact.

### Hair

- **01 · Freight porter.** The locks over his right temple sat against a brighter hair surface. Its highlight is locally weaker now. The cards still have the same shape. On 69 high-coverage and 246 low-coverage samples, the difference between median brightnesses at +30° fell from 16.74 to 8.92 at noon and from 3.07 to 0.93 at night. These [locations](temple-and-cape.json) use the earlier coverage estimate. The [native views](temple-and-cape.webp) have matching cameras and measured eye positions.
- **10 · Customs scribe.** Concentrate the existing thin outer lock around its measured centre where a screen pixel covers 55 to 150 texels of the atlas. In the 20 sampled rows at 2 m, the centre pixel was the darkest of three in 16 rows at noon and 17 at night, formerly 11 and 12. Isolated dark samples remain. This front view cannot establish temporal stability or judge the side of the cheek.
- **22 · Temple attendant.** On the middle and far meshes the material gives the existing dark hair more contrast under the missing bend. At a fixed camera the brightness difference between the near and middle levels in a 5 × 4 pixel sample fell from 4.88 to 1.09. The brightness at the tip barely changed. This cannot replace a lost lock. Between 7.8 and 8.2 m the automatic sample still changes by 6.71, previously 11.52. The camera moves and the exposure changes between those two frames.

[Automatic and forced levels](switches.webp) · [Capture records](switches.json) · [Strand and moustache samples](hair4.json)

**04 · Den runner.** The earlier yellow slits on the back of the cape line up with two small folded triangles in the work pose. The earlier projection on 04 found two opaque Hemp triangles, 63755 and 63685. They reverse their winding relative to the vertex normals in the posed mesh. Other cloth lies less than 0.1 mm behind them. The dark notch still reaches RGB (5, 8, 13) at (1416,563). See the last row in the [reverse comparison](temple-and-cape.webp). The exact surface seen can depend on depth and pose. No cape geometry was changed. The original issue and the new readers’ judgement remain separate.

## What counts

[AC-009](../../../specs/v0.4.0.md#acceptance-criteria) and [T-ART-22](../../../specs/v0.4.0-technical-spec.md#test-plan) require the Designer and an independent Art Reviewer each to pass **every** resident under [PROC-004](../../../decisions.md#standing-rules). One player-visible integration fault is enough to fail a resident. The reviewers use Epic for the visual decision and Low for completeness. Each must judge both clear spring noon and 22:30 on the running city map.

[ART-045 and ART-046](../../../specs/v0.4.0.md#art-requirements) put the changes in the imported materials, their assignment and the residents’ places. The 442 files used by the importer must match the delivered hashes. The [model exceptions](../README.md#exceptions-in-the-models) remain with the owner. None is waived here. This review does not promote the models, accept a district, certify packaged play or authorize release.

## How to read the evidence

The two readers received the same native pixels in different random orders. Both used 168 sheets covering 646 clear frames. These sheets regroup the usual material into seven boards per person. Each frame appears once per order. The [panel map](panel-map.json) gives the precise source crop and position in each sheet. The local packet builder used the project’s shot list, camera checks and frame seals. It joined new rectangles in the layout below and checked the build, sidecars, source and output hashes, 100% render scale and actual lens. The standard packet command still produces the larger numbered layout used in the previous rounds. A separate check decoded every board and compared each pasted rectangle byte for byte with its source. Lossless WebP copies of the larger sheets also matched the original RGB pixels. The full local key was assembled after all five batches had arrived. Neither reader had the identity list, controls, other opinions or source previews before both initial digests were recorded.

Read the panels from left to right, then down. The [frame ledger](frames.tsv) gives the cameras, times, actual levels, session IDs, frame numbers, hashes and sheet positions. The [capture index](capture.json) lists aliases, controls, source revisions, missing approaches and the live samples. The evidence directories named `captures` during the review moved to `round-seven` in the same checkout after the reading.

| Sheet | Evidence |
|---|---|
| A | Epic player at 2 m, noon and night. Each panel is 1000 × 1280, centred horizontally from pixel row 160 to the bottom |
| B | Epic full figure by day and night, then reverse at noon |
| C | Low full figure by day and night, then Epic closed lids at 2 m |
| D | Available natural before and after pairs above three forced levels. Without an available pair only the three forced panels appear |
| E | Low diagnostic portrait by day and night, closed lids and look to the left |
| F | Epic diagnostic portrait by day and night |
| G | Epic open, half closed, closed, then left and right, then up and down |

### Camera and light

The clear set includes 502 Epic frames at 2560 × 1440 and 144 Low frames at 1920 × 1080. The editor ran `L_ShuangjinCrossings` offscreen with a fixed 30 Hz step, seed 20260101, spring day 3, scale 100%, TSR and the game's own lights. `r.DynamicGlobalIlluminationMethod` and `r.ReflectionMethod` were 1. The city uses Burley skin scattering, a strand-directed hair surface and a separate film over the iris. Face, gaze and blink stills use the typed switches. The recording checks the requested person, settled eyes and blink, shapes on the first two meshes, render-thread level and the separate garment material value. The third level has no facial shapes. The shelter flag describes the camera location. Each resident has a separate five-point test of the roof overhead.

The standard figure camera stands 4.5 m away, with shorter alternatives indoors. The portrait is 2 m from the eyes. The table gives the actual lens-to-subject distance. For natural switches it is measured to the centre of the extended mesh bounds. Changes are at 8 and 16 m except for the shipwright at 16 and 24 m and the watchman at 8 and 32 m. The new standing place in the customs room also clears the 8 m approach for 10. The shipwright and the pilot both clear the lamp comparison in the [placement survey](survey.json). Measured at the fitted soles, the largest absolute ground discrepancy in the cast was 1.9751 cm against a 2 cm limit.

The 35 pairs in the blind sheets all show the next detail level automatically. In each pair the two frames share a camera angle, lens shelter, session and run. Exactly 78 frames separate the two captures. The largest exposure difference was 0.3837 EV through the 15.5 to 16.5 m approach to the porter. The buildings block both pairs for 05, 07, 08, 09 and 12 and the longer pair for 10, 13 and 22. The fixed-camera diagnostic covers all 24. None of the blocked approaches is recorded as a successful automatic switch.

### Comparison controls

The controls include both [lighting references](../../../visual-fidelity.md#what-the-artist-should-build), the approved [character direction](../../../decisions.md#character-direction), [finished pinned residents](../../../../ArtSource/Characters/Shuangjin/README.md), the [second-pass delivery](../../../../ArtSource/Characters/ShuangjinR2/README.md), the [raised floor](../../../character-model-standard.md#raised-floor) and new offscreen views of the draft at `f0839f65a`. For the separate [target comparison](../../../character-model-standard.md#target), three readers assessed face, hair, dress and hands beside verified gameplay frames F02, F10, F04, B01 and D01 as applicable. The local comparison boards used the measured camera, eye point and an estimated 23 cm head for like-sized views. Only these secondary boards were scaled. F01 and D02 returned HTTP 403. A07 is cinematic. No movement clip is listed. A target gap is recorded for a passer-by and does not on its own fail city integration. The reference images stay outside the repository.


### Further player views

The [additional evidence](additional.json) covers 94 side views at 2 m by day and night. A wall prevents one camera for 04. It also includes 187 views around switches. For each reachable boundary, cameras just to either side show the automatic choice. A fixed lens with both levels forced helps distinguish geometry and lighting. The inspection view at 4.45 m above ground on 24 is unusually high. The normal player views decide visibility.

The capture script now rejects a reused half-pair from a different session. The [session record](sessions.json) has 35 original and 38 extra automatic pairs. Each has the same run, script and first frame in the untruncated weather history, followed by a change of one mesh level 78 game frames later. The exposure history can still differ between game launches.

### Meeting the orchard grower

[The Epic encounter](meeting-epic.webp) and [the Low encounter](meeting-low.webp) show Hua Yan facing 17 from 30° off the body axis at a horizontal distance of 2 m from the eyes. Each row shows the first observed tracking, the settled look and the return to rest. Noon is above night. In this run the hero stands still in front of the grower. The game controls the eyes, head and blink. Each time of day has 25 samples through the actual 75° shoulder camera, with automatic mesh choice. The hero’s temporary starting position was put back byte for byte. These are samples, so the onset of an event can precede its first appearance in the table.

The largest separation between the settled target and Hua Yan’s eye point was 0.030 cm. This measures the point the resident intended to look at. Separately, [T-ENG-63](aim.json) measures both pupils on the full mesh after the applied shapes and head transform. It uses five positions relative to each resident’s stance, including each side, for 30 settled frames each in an Unreal test world. The largest error over all 120 cases was 0.287°, below 1.5°. Neither measurement substitutes for the visual decision.

### Additional checks

A [lower camera at the stairs](stair.webp) checks the watchman from a plausible shoulder position. The [route check](stair.json) used exported collision. Firewood occludes the feet. The hero did not traverse it in a live game. The Designer viewed the lower stair check. It fell outside the Art Reviewer’s reading.

On a separate editor start, [144 repeated player views](repeat.json) matched the original frame numbers. The maximum absolute change of median brightness in the central 256 × 256 pixels was 7 on the 0–255 scale. The largest difference in exposure was 0.019990 EV. The seven-step difference is the host seen from behind at noon, with a shift from 40 to 33 at identical reported exposure. At least 95% of pairs differed by at most one step. This checks the same sequence only.

The 48 supplemental rain frames are separate from the blind packets. The [attendant’s portrait in rain](22-rain.webp) measured 39.9 on the capture tool’s 0 to 255 face scale, below the 40 needed for judgement. No clear-weather portrait triggered that warning. The rainy portrait remains unjudged. The following sheets pair clear and rainy Epic views at the same camera. World wetness and shelter at the lens alone do not measure wetness on a person.

[01–06](rain-0.webp) · [07–12](rain-1.webp) · [13–18](rain-2.webp) · [19–24](rain-3.webp) · [Camera and crop details](weather.json)

### Integration with main

The [merge check](integration.json) and [three native view pairs](merged-player.webp) are on `3e0c1251b`, after `2c0ec09af` introduced cultivation and the Lotus Guard HUD. The shared constants and debt list retain both additions. The resident assets, places, material recipes, city map and lighting are unchanged. The merged Win64 Development editor built and passed 308 Unreal cases with Cultivation included.

A new editor launch took all 144 Epic player shots again, through 75° in the same order. Every camera transform and frame number matched. None of the rendered PNGs was byte-identical. The largest change of the eye position along any axis was 0.101 cm rounded up. Exposure differed by up to 0.020665 EV. In the central 800 × 1210 pixels, median 8-bit brightness moved by at most one step. The largest mean absolute difference was 4.2031 on the reverse of 13. It includes the light on the wall and floor. These are technical checks. The two independent opinions apply to the stated review revision only.

## Target comparison

Each cell counts **level / behind / well behind**, with 24 judgements per feature per reader. These are separate impressions. The third reader has no vote on integration.

| Reader | Face | Hair | Dress | Hands |
|---|---|---|---|---|
| Designer | 13 / 11 / 0 | 0 / 22 / 2 | 1 / 17 / 6 | 2 / 19 / 3 |
| Art Reviewer | 6 / 18 / 0 | 0 / 18 / 6 | 1 / 19 / 4 | 1 / 20 / 3 |
| Target reader | 21 / 3 / 0 | 2 / 22 / 0 | 5 / 19 / 0 | 5 / 17 / 2 |

## Verification record

All 24 pass the [placement survey](survey.json). The farthest sampled sole is 1.9751 cm from its support. Two fresh editor sessions reopened the 24 residents and checked 365 material slots, 275 maps and the 442 delivery pins. All 108 Python tests and 204 Unreal cases under `Residents+Hero+Camera+Hook` passed. The nine local PR gates passed on this implementation and on the merged editor revision. The [exhibit index](exhibits.json) gives file digests. Additional measurements use native crops unless the caption specifies a diagnostic or the target comparison.

The [frame table](frames.tsv) contains 694 images from `5a34cd326`. The full-resolution inputs remain in `Saved/Residents/round-seven` in the review checkout. The merged repeat is retained separately under `Saved/Residents/after-merge`. This work does not establish performance, packaged or Shipping quality. The two independent readings did not assess snow, fog alone, dawn or dusk.

## Follow-up

The [hand-off](../handoff.md#the-14-open-city-decisions) identifies the first issue and next verification for each of the 14. Keep the city and lighting fixed. Separate the automatic and fixed-camera changes at 8 m before attributing the attendant’s brighter face to the mesh alone. Revisit the former control views at player size after each repair. A later change needs two new independent readings of all 24. The model exceptions and any change to the pinned delivery remain decisions for the owner.
