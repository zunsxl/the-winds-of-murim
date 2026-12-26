# Shuangjin | Independent Designer recheck R74

**26 December 2026 · Hold Stages A and B.** I want to step in out of this rain. I feel less danger walking through the court than I do in the reference street. Darkness works best here where it hides the back of a room while leaving the evidence of someone's shift in the light. The porcelain counter does that beautifully. Three things still cost the player something concrete. The Low tea shop loses its step, Epic can lose the practice rack, and the way back from the yard is still hard to find. The last is an inherited framing problem.

| Stage | Epic visual quality | Low completeness | Deciding evidence |
|---|---|---|---|
| A · Form and air | FAIL | FAIL | The return cue at SJ-02-5-back leads into a blank wall. Neutral controls corroborate the composition. Other legs and unlit rain and night bearings remain BLOCKED. |
| B · Surface and shelter | FAIL | FAIL | Epic noon shading changes across resets and the side rack disappears in the rain turn. Low loses a stair nose at night. Both show artificial wet seams. |
| C · Playable world | DEFERRED | DEFERRED | Playable shoulder, clothing, live HUD, combat and cultivation. Repeat both 2 m and 6 m exchanges with light and dark clothing. |

The governing test is whether the next step, local work and a distant bearing survive on the return. DEC-161, DEC-167, PROC-004, the art and city guides, and v0.2.22 AC-001–005 apply. A visible miss stops that stage. Missing proof stays BLOCKED. This is one independent assessment of a slice. No waiver, acceptance, finding closure, district verdict or baseline lock.

## Record and scope

- My [blind reading](designer74-first.md) was frozen before opening the key, assignment brief, guides, references or earlier reviews. SHA-256 `4f9b3e7e902d543acf39c0edb5d0b9817bb36154086811a070f72df0fd7de45a`. Earlier context was the workspace and folder names, repository review instruction and blind recheck request. The only media sources before hashing were anonymous media and previews.
- Win64 Development offscreen inspection eye, 1.6 m, horizontal 75°, native 100%, Epic 2560 × 1440 and Low 1920 × 1080. Spring clear 07:15 and 12:00, rain 18:30 and clear 22:30. Forced rain stills and walks start saturated. Clock, light, camera, weather and door state remain bound to each sidecar.
- [Per-view decisions and hashes](designer74-review-views.tsv) cover all 120 stills and four 30 fps clips. PASS applies only to the visible relationship described in that row. Named missing tests remain open. TA means Technical Artist. The Implementer owns capture integrity and runtime isolation, the Designer owns the judgment and the Release Manager collects independent records after both are complete.
- I inspected every still on anonymous sheets, decoded the originals and checked doubtful regions at native size. I decoded the four MP4s to ordered inspection sheets covering every frame, with larger samples and original PNG frames and consecutive native crops at the turn, rack, step, occlusion and terminal holds. This was chronological frame inspection. Normal-speed playback remains BLOCKED. I used the supplied media and sidecar hashes, including the frame registers in the key and original clip manifests. I did not independently rehash the package or every native frame.
- Under `Saved/PlaytestCaptures/crossings/` I compared each shot at matched pose, preset and condition in `base/{preset}` (d180f897f editor), `r48/packaged-{preset}` (b92a8f47a), `r62/packaged-{preset}` (44ae552d5), current `{preset}` editor and current `packaged-{preset}`. No conspicuous staging mismatch in primary stills. Each walk was sampled against base/motion and both previous motion/packaged sets with the same route, preset and rain. Current native runs are in motion/packaged under the IDs in the table. Same-build editor walks were unavailable.
- [Earlier defects](designer74-review-earlier.tsv) checks all 25 + 20 original regions by number. Only the named parts of each old finding can be compared. [Epic noon controls](designer74-review-resets.tsv) bind the primary and four repeats of both shots for R62 and six repeats for R74.

| Candidate field | Receipt in Saved/Crossings/package.json and packet |
|---|---|
| Commit and map | `5eafaf08373693806b3b4057c2ef0d6edca1dd5c`, clean, `/Game/Maps/L_ShuangjinCrossings` |
| Map SHA-256 | `64ccfbd356873fa5eea3dfe9b82e077feaaff1ee627876c4949c85b3145fde1a` |
| Game module SHA-256 | `acadd5af95e975712f48b33107882503d4ae8424b8b4512d26e25f8e7f2dfd3c` |
| Atmosphere SHA-256 | `bf37eaf887d6f390c781f64e8ed3a7c046391648b878f8eb2fca2d33b3cccb23` |
| Archive | `archive-v0.2.22-atmosphere-dev`, 3,995,575,792 bytes, SHA-256 `0c87752ef3d841be4e5f34e4987cd036f295a4b84e4ff77c55122b70419628f0` |

## What needs repair

Native regions use x then y from the top left. The first three observations concern existing problems that persist to different degrees. The last two primarily concern the underlying city.

| # | Severity and region | Finding, consequence and owner |
|---|---|---|
| 1 | Major · I0015 Epic noon x2130–2475 y510–1020 and x90–395 y390–900, I0073 floor x1250–1330 y1100–1180 | Staff and sash gain separation over R62 in the primary shot. On repeats 1, 2 and 4 the dark upper shafts and garment lose modeling. The same doorway can give a different read after a restart. Implementer should isolate indirect illumination and capture history after the final indoor adjustment, then TA should tune against the weaker result. Keep the paving joints. |
| 2 | Major · I0036 Low night x762–1146 y762–932 | The stool and jars are an excellent invitation. Immediately below them one dark strip swallows the lip and step face. Slightly better than R48, still less usable than I0035 or the starting Low shot. TA should separate cool tread from riser locally and repeat both ways. Preserve the dark shop exterior. |
| 3 | Major · C002 Epic f461–463, 15.37–15.43 s, x1825–2235 y535–1015 | The side rack behind the doorway reads as a black bar over a grey patch. A few tips were visible in base. R74 lifts the R62 background a little but I cannot identify the shafts in the moving glance. The brighter foreground staves remain distinct. TA and Implementer should compare a slow turn, held yaw and blur diagnostic before adding light. |
| 4 | Major · I0101/I0070/I0077 and I0043/I0029/I0084, Epic x400–1780 y90–1000, Low x300–1335 y68–750 | Review 2 #2 persists, also at dawn. A curved band at the feet hints left. Neither the middle route nor an onward task is readable from the stop. Designer and TA should preserve the registered view and record the reverse sweep. Keep any layout change in the city work. |
| 5 | Moderate · I0001 x800–2000 y920–1410, I0018 x550–1420 y670–1060, C003/C004 f0 and f436 | Silver catches lead into the yard, then thin bright lines trace rectangular slabs even across darker crowns. Some lines turn to dashes. Low adds a fine screen pattern. The white chain gets my eye before the tower. Similar footprint in the controls. TA should test direct sky reflection and seams with streaks hidden. Keep broken glints and the sheltered edge. Carry any material fix separately. |

At EV100 −3.45 the longer R74 resets 3 and 4 have equal ticks within each pair, identical pose and frame IDs 789 at the exit and 1385 inside. Median display Y′ on 80 px squares at x2180 y680 behind the staff was 54 vs 45. The mixed cloth and wall patch at x112 y530 was 54 vs 29, the hall floor at x1250 y1100 was 79 vs 67 and outdoor stone at x1280 y730 was 227 vs 228. R62's longer pair agreed at 38 behind the staff and 58 on the floor. The five-code diagnostic warrants investigation. The visible change in the shaded subjects drives my judgment. Repeats 1–4 were unpaused. The additional frozen pair 5 and 6 at tick 21600 agrees on the dim result (29, 45, 227 and 67 respectively for cloth, backdrop, paving and floor). This is evidence of repeatability at frozen time. Live launches still disagree. Verify the final sky and exposure after `ApplyIndoorLight` and compare fixed light contributors before grading. The evidence does not identify a root cause.

## Motion and controls

- **C001 Low / C002 Epic** run f0–813, 27.13 s. At f156 the warm dry landing leads to the scroll. Lattice edges sparkle on Low and smear on Epic at f429–434 (14.3 s), with the side rack at risk later. No whole-frame flash in the sheets. The shift from dry lip to wet court at f607–668 survives. Low no longer plunges as dark as R48 then lifts toward f716 (23.87 s). EV100 reads −2.70 across the sampled Low exit. The far lamp and round gate hold while the foreground changes. Terminal paving f808–813 stays legible, with Low stipple in reflections.
- **C003 Epic / C004 Low** run f0–457, 15.27 s. At E291 the roof and open frame read against sky, with water in the small right opening. As the eye moves west the near eave crosses the flame around f126 (4.2 s, E285.83), hides the remaining roof by about f134 (E285.4) and keeps it out at E285 and E282. Roof detail returns around f323, flame around f331 (11.03 s). C003 f213–244 (7.1–8.13 s) has a darker underside than Low. Beam planes now just separate, and the bench seat and supports have recovered from R48. A long stretch of wall and post is camera occlusion. The tower holds at f452–457. Clear dawn and noon show an unlit structure. Rain and night are lit, so EC-3 remains BLOCKED.
- In the same-build editor controls I inspected 42 noon neutral views (EV100 0, scale figure and haze variants under `diagnostics/3d725e099483`), grayscale comparisons of the bridge, bend, court, exit, shop, market and quay, and the 14 natural weather samples per preset under `weather/XW-*`. At SJ-05-ridge the pool persists with streaks hidden and recedes later than the crown. These are discrete weather samples. The extra Epic editor study in `diagnostics/50db44baad45` retains the broad court reflection with direct sun disabled.
- Linear card ratios from `air/XA-756b4010eb9e`, 6/35/100/253 m, repeat to four decimals in both files per condition. Rain with pockets is Epic 1/.8600/.5862/.3312, Low 1/.9396/.7690/.4623. Without pockets it is Epic 1/.8953/.6189/.3983, Low 1/.9693/.8254/.5651. Noon either way is Epic 1/.9911/.9649/.9007, Low 1/1/.9783/.9143. These support distance separation. The off contrast at 253 m differs from nearer cards, so use the matched denominator at each distance.

## Required checks

| Check | Verdict | Evidence and limit |
|---|---|---|
| Depth | FAIL | I0028 and I0001 layer well, but the return in #4 loses its useful middle. Full gate sweep and unlit wet and night axis BLOCKED. |
| Occupation and originality | BLOCKED | The ceramics, watch tools, customs desk and brushed school scroll belong here. I0106/I0059 show lamp ribs, broom and boxes, little work surface from this angle. Missing district edges and lamps-off returns. |
| Shadows | FAIL | I0098 grounds the stool and cart with direction. #2 loses a foot cue. Earlier lift studies cannot prove current 10 and 100 cm controls. |
| Action | FAIL for proxy | #2 and #3. Character action DEFERRED to Stage C. |
| Shelter | FAIL | The open leaves and dry lip remain distinct in rain, but #1 and #3 fail the hall read. Reverse closed-door, alternate room and night reset evidence incomplete. |
| Rain and drying | FAIL | I0095 exposed stone darkens outside the desk, and the editor shower persists without streaks. #5 remains. Runoff to outlet, wet noon and snow BLOCKED. |
| Light sources | BLOCKED | I0019 holds the counter against the street. I0092 still gives too much attention to the barred lamp. Current isolated spill, emission, bloom and offscreen persistence unverified. |
| Open ground | BLOCKED | Narrow light on jars and grass in I0053 succeeds. Dawn I0075/I0076 has too broad a foreground glare but joints survive. No field strip in this port packet. |
| Motion and weather | FAIL | #3 and #5 in rain. No lost exit. Normal-speed review, remaining weather states, dawn and dusk ramps and repeat walks incomplete. |
| Epic and Low | FAIL | Different misses above. PT-35 parity file reports PASS and max Low drift 2, separate Low control diagnostic only. PT-29 and full automation unverified here. |

The anonymous packet covers 15 of 90 registered poses across both presets and four conditions. The other 75 × 8 dressed views, remaining district approaches and room pairs, close craft studies, full 16 combinations and fallback, and the independent companion and audit decisions are outside this reading. Earlier fixed controls inform the comparison only. Recheck affected routes against the starting build and both earlier packages on a frozen build and repeat both independent reviews.

## Against the two references

| Relationship | Rain street | Low sun field | Shuangjin R74 |
|---|---|---|---|
| Composition | Dark projecting eaves enclose a climb to a pale gap | Lone traveller and offset tower across descending banks | Market and crown have this depth. Broad square walls and central stalls often flatten the reveal. |
| Light | Small hot points beside usable shade | Narrow glint over cool ground | Glazed pot and amber counter work. Quay sun covers too much paving. |
| Air | Pale gap behind a heavy near roof | Gold breaks into successively quieter hills | The new distance behind Low bridge and market is warm again. Night ridge reads more like cloud than R62 smoke, with a few soft curls. |
| Materials | Rough wet lane beside dry timber | Grazing light catches moving tips | Dry steps and wet road differ. Regular mirrored joints and soft radial streaks high over I0094 still show construction. |
| Use | A person, a load and a place to stop | Wind gives the traveller and field one direction | Objects tell the strongest story. The formal hall and bare returns feel staged. Absent future actors are excluded from the air judgment. |

Shuangjin's rain board adds a working edge, bound staves and runoff against cool stone. Goldrice Wind keeps the crossing, a strip of sun and the cool land beneath it in one read. Preserve those relationships without importing their set dressing. I would keep the new cloud mass and warmer distance, and recover tension through selective shadow close to work. A citywide darkening would cost the threshold.

| Views to protect | What to retain |
|---|---|
| I0028/I0005 and I0031/I0113, rear trees and bridge caps | Golden depth behind crisp stone and willow |
| I0050/I0053, left grass and jars | Thin grazing light over a cool walk |
| I0019/I0014 and I0082/I0013, right stall | Ceramic glint, readable inventory and blue interval |
| I0095/I0023, under the desk and edge | Pale dry island against broken gold and soaked stone |
| C001/C002, landing, lip and far opening | Dry training floor, visible tread and the first wet slab together |
| I0003/I0085 and C003/C004, tower, opening and bench | Warm signal against heavier night cloud, right-hand water and sheltered bench |
