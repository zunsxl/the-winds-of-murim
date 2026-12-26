# Shuangjin v0.2.21-claude · Form and route review

**Provisional Stage A reading · 25 December 2026 · build `f87072ab72db6e39e571ffab1e0ef2f44c203b19`**

These are automated readings of editor captures. They promote no baseline, grant no approval and close no finding. [Art review 1](art-review-1.md) still governs: Stages A and B failed and Stage C is deferred. The [visual standard](../../visual-fidelity.md#required-visual-checks), [measured approach](../../atlas/cities/shuangjin/architecture.md#02a--south-crossing-to-the-practice-yard) and [capture route](../../atlas/cities/shuangjin/review.md) set the comparisons. The [acceptance checklist](../../specs/v0.2.21-technical-spec.md#release-acceptance-checklist) records what remains.

## What was captured

Seven poses on Epic at 2560 × 1440 and Low at 1920 × 1080, three images each, 42 in all. The first shows clear noon without haze, the second restores haze and the third adds the 1.75 m scale figure. Every image came from the uncooked game's offscreen viewport on the inspection camera, with neutral shading and fixed EV100 0.

Neutral shading also covers the figure's indigo cloth. Window paper, sky and some foliage keep their colour. Use these views for scale and silhouette. Check dark clothing and normal eye adaptation separately.

The capture receipts are `116ec247ee71d252` (Epic) and `8d56454380ea5b6f` (Low). All 42 images and sidecars match their recorded SHA-256. Every sidecar names the build above and map `ae9d95b109711811862015f2625aa035c4622a132a9ade839b8449d65523bd18`.

## What the readers saw

A Designer and an independent Art Reviewer read anonymous groups for each preset before seeing the view names, intended subjects or references. The reviewers saw no Designer feedback. The Epic Designer inspected 20 of 21 images because the landing without haze exceeded the viewer limit. The Epic reviewer covered that set in consecutive native strips. Both Low readers saw all 21.

The readers' own notes are not kept with the capture records. This account of who saw what, and the attributed remarks below, rest on the draft of this review. The descriptions of each scene were compared with the images.

| Registered pose | First reading across the two presets | Required follow-up |
|---|---|---|
| SJ-01 landing · E183 S388 | Paired lamp posts mark the path by the retaining wall. Drying racks and tubs suggest work by the water. The high street climbs separately and the practice floor stays concealed. The stair itself is hard to pick out. | Check the branch and rise while approaching from the bridge, including the crown, arch and skiff. |
| SJ-02, outward stop 2 · E264 S286 | The sliver of roof suggests a left turn. A pale upright at the end of the passage briefly reads as a door. | Follow both pinches and the water interval. Compare the tall wall with the stepped and bent approaches. |
| SJ-02, outward stop 4 · E274 S259 | Posts frame the open floor, stairs and central doors. The silhouette overlaps a post. The hall and much of the floor already read here, 6 m before the registered reveal at E280. | Find where the reveal starts on the continuous approach, then check the floor from E280. |
| SJ-02, reverse stop 5 · E280 S259 | The screen reads as a dead end. A diagonal paving joint and thin wedges draw more attention than the obscured continuation on the left. | Check the return in motion and inspect the stone edges. Keep the screen that hides the yard from the bridge. |
| SJ-03 centre · E291 S259 | Both reviewers recognized the unlit tower without prompting, with and without haze. Neither identified water in the narrow opening at the right. | Check the same bearing at dawn, in rain and at night, then move to E285 and E282. A separate view facing the moon opening cannot establish the required cue. |
| SJ-04 court · E297.5 S259 | The stepped approach and paired patterned doors read clearly. Hanging gear is visible at the edge. The doors are shut. | Verify the open approach and the return with matched door states. |
| SJ-04 open exit · E314 S259 | The bright opening is unmistakable. In the shaded room the lower figure, floor and threshold nearly merge on Epic and disappear on Low. | Compare adapted colour, dark cloth, staff and footing on the same view. Check both sides of the threshold in motion. |

At the open exit with haze on, the lower third of the frame has a median luma of 10.9 of 255 on Epic and 3.9 on Low. On Low practically every pixel there is at 8 or below. These are fixed-exposure display values for diagnosis. They cannot fail the adapted view.

## Limits of these results

- **Shown.** The unlit tower has a distinct silhouette from SJ-03 at noon. The yard is hidden at the landing and open from the gate at E274.
- **Unresolved.** The safe route back, the water cue and the readability of the hall floor.
- **Timing.** On both presets the first landing frame was taken at tick 21610 and the other 20 at 21608. The landing's haze comparison is therefore two ticks apart.
- **Exposure setup.** At the open exit the sidecars list an exposure bias of 0.72 on Epic and −0.08 on Low. Both report fixed EV100 0 as applied. Confirm the bias has no effect before comparing the two presets there.
- **Not covered.** SJ-01 crown and arch, nine of the 12 SJ-02 poses, E285 and E282, dawn, rain, night, motion, player movement and combat. The [technical spec](../../specs/v0.2.21-technical-spec.md#verification-after-the-lighting-revision) separates editor checks, packaged tests and the future playable stage.
