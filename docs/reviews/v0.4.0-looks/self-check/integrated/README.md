# Resident looks on draft PR #131

[First self-review](../README.md) · [All 310 looks](../cast/README.md) · [Build and captures](capture.json) · [Native frames](frames.tsv) · [Inspection record](inspection.tsv)

I checked the city at `f661bf24a`, which includes the movement changes through `7250049ff`. The owner asked for a self-review on this draft. No independent verdict or baseline change follows from it.

I could distinguish all 101 disputed pairs in the four dry settings. This includes the 21 from the [sixth study](../../sixth/pairs.tsv). On [2 and 231](sixA1.webp) I looked below the reed cape, where the dark trousers give way to light grey. On 213 and 219 the sleeve, shoulder and two layers below the scales change together. The [inspector’s linen](sixB1.webp) and the [mender’s sash](sixC1.webp) still stand out in Low shade.

I changed 65 after the [first comparison](../details/runnerLow.webp) showed how close its stone tunic was to 4’s charcoal in noon shade. On [Low at native resolution](runnerLow.webp), the new blue sleeve and hip panel are visible against 4. The pale trousers distinguish 65 from 34 even when the lamp turns both tunics greener. I checked all 14 runners again, including [77](runner1.webp) and [261](runner2.webp) in similar blue-greens.

I also checked [nearby outfits in the shade](closeNoon.webp) and [by lamplight](closeNight.webp). The [two green robes on 46 and 60](nearRobe1.webp) are close on Low at noon. I used the warm edging and tan ankles on 46 to tell them apart. Constables 47 and 143 both look red under the lamp, with deeper red on 47.

The [shipwright’s brows](newDay3.webp) are dark on 257, with a few bright tips, and warm brown on 165. [Inspector 100](newDay9.webp) has dark brows, while 129 shows silver at the ear, across the brow and in the beard. I checked a greying portrait on every model, including [weaver 160](newDay18.webp) and [tea host 36](newDay13.webp). I also checked the extremes of [skin weathering](complexion.webp) and all [seven heights](height.webp). Scars and freckles stayed in place. The runners’ boots met the same paving stones at each height.

The [tray on 29](tray.webp) has an even surface between the hands. There is no diagonal ridge across [71’s coat](case.webp) where the strap came off. The [armhole stitches](stitches.webp) follow the jacket dye. Those stitches belong to the fitted seam’s rope material, so I changed the garment chart. The [weaver’s inner collar notch](weaverCollar.webp), [fish seller’s off-centre apron](apron.webp) and [lantern maker’s trouser cut](trousers.webp) match their originals. [Constable 234](constable.webp) now has indigo quilting on both sides of the belt.

I checked [44, 257 and 234](toneStart.webp) and [90 and 249](toneEnd.webp) at noon. The rose mantle on 90 still catches the sun. The blue, green and slate panels are more muted. I compared all 13 removable loads and checked two rear views and three forced mesh levels per model. The cups, tools and cases come away where intended. The remaining equipment still supports each grip. I could see dust at [95’s hem](hem95.webp), fading on 45 and 77, and [rubbing near the hip and elbow](rubSleeves.webp). The shoulder on 222 and the cloth below the armour on 213 are more subtle.

In [noon rain](rainC.webp) I compared each original with a variant on both presets. Wet folds on the escort and the scales on [watchman 239](rainD.webp) catch the light. In dark Low interiors the broad colour panels remain easier to see than fine wear or grey strands. That affects the originals too, particularly the [tea factor](rainA.webp), [dyer and inspector](rainB.webp) and [shrine attendant](rainD.webp).

## Scope of the check

The editor captured 1,689 frames. They include all 310 looks in four dry settings and 449 additional views. I compared crops from 897 distinct frames on this build across 91 sheets. The [inspection record](inspection.tsv) gives the source, look, frame path, crop in pixels and scale for each position. The [frame index](frames.tsv) records mesh levels, changes in eye position since the previous capture, run and frame IDs, exposure and image hashes.

The [108 dye changes](dyes.tsv) preserve the 24 standing looks and every other appearance field. Only the two dye slots on 65 changed since the [first self-review](../README.md). The game module and animation assets changed during integration. The resident materials, cameras and other city inputs stayed the same. Between the two self-reviews, eye positions differed by up to 2.72 cm and exposure varied by up to 0.060 EV. The [lamp comparisons](lamp.tsv) retain all 101 disputed pairs, even those well above the contrast limits. The [full matrix](matrix.tsv) gives the measured colour differences for all 1,985 same-model pairs. Both tables follow the [earlier method](../README.md#catalogue-and-comparison).

**Scribe lighting.** At noon on Epic, the room lighting around 232, 280, 281 and 282 differed from the other ten scribes despite similar exposure. The 40 comparisons between these groups include that difference. For the disputed pairs [10/281 and 57/232](othersD1.webp) and [75/282](sixB2.webp), use Low at noon and both night views to check the garment differences under matched lighting. The tables retain the original measurements.

I rebuilt the Windows editor and ran 470 Unreal automation tests plus the two rendering tests, all successful. The Python suites passed 504 tests across population (115), residents (117), import (62), character authoring (205) and camera capture (5). The catalogue regenerated byte for byte, both Git LFS checks passed, and all nine local PR gates passed on the captured revision. The [reproduction steps](../../README.md#reproduction) describe the authoring and editor checks.

## Selected comparisons

The two runner groups and the [disputed pairs](#disputed-pairs) show Epic noon, Epic night, Low noon and Low night from top to bottom. “Original” identifies the standing appearance. “First self-review” refers to `c8510c54f`. The [standing controls](../standing.tsv) come from `fb812bdd3`. The close views help locate seams, marks and brow colours. I used the wider player view to judge visibility.

| View | Left to right |
|---|---|
| [Runner in noon shade on Low](runnerLow.webp) | First self-review 65 · original 4 on this build · revised 65 · 34 |
| [Runners, part 1](runner1.webp) | First self-review 65 · current 4 · 65 · 33 · 34 · 77 · 104 · 120 |
| [Runners, part 2](runner2.webp) | 65 · 185 · 224 · 258 · 259 · 260 · 261 · 262 |
| [Stature at the player lens](height.webp) | 104 · 33 · 120 · 65 · 185 · 34 · 77, from 97% to 103% in one-point steps |
| [Less common models at noon on Low](rareLow.webp) | 2 · 45 · 87 · 231 / 22 · 242 · 243 · 248 / 24 · 213 · 219 · 239 |
| [Less common models at night on Low](rareLamp.webp) | 2 · 45 · 87 · 231 / 22 · 242 · 243 · 248 / 24 · 213 · 219 · 239 |
| [Noon cloth in the harbour and watch post](toneStart.webp) | 44 · 257 · 234. Eighth study above and current below |
| [Noon cloth and armour](toneEnd.webp) | 90 · 249 · 103 · 213 · 219. Eighth study above and current below |
| [Shipwright](newDay3.webp) | Original 3 · 257 · 165 · 246 |
| [Scales inspector](newDay9.webp) | Original 9 · 100 · 71 · 129 |
| [Weaver](newDay18.webp) | Original 18 · 201 · 197 · 160 |
| [Tea host](newDay13.webp) | Original 13 · 29 · 41 · 36 |
| [Weathered skin](complexion.webp) | 104 and 185 · 83 and 244 above. 100 and 71 · 141 and 178 below. Each pair goes from −2 to +2 |
| [Tea host at the player lens](noonHost.webp) | Standing control 13 · current 13 · 29 · 41 · 36 · 95 |
| [Tea host by lamplight](nightHost.webp) | Standing control 13 · current 13 · 29 · 41 · 36 · 95 |
| [Hair at noon on Low](lowHair.webp) | 3 · 257 · 165 · 246 / 18 · 201 · 197 · 160 / 13 · 29 · 41 · 36 |
| [Hair at night on Low](lowHairLamp.webp) | 3 · 257 · 165 · 246 / 18 · 201 · 197 · 160 / 13 · 29 · 41 · 36 |
| [Lacquer tray](tray.webp) | 41 with the service · 29 cleared |
| [Coat and fastening](case.webp) | 100 with the strap · 71 without it |
| [Equipment by lamplight](lampRepairs.webp) | 257 · 71 · 29 · 197 |
| [Jacket stitches](stitches.webp) | 160 · 197. Front above and back below |
| [Inner collar](weaverCollar.webp) | Original 18 · 201 · 197 · 160 |
| [Fish seller’s apron](apron.webp) | Standing control 6 · current 6 · 235 · 266 · 268 · 269 |
| [Lantern maker’s trousers](trousers.webp) | Standing control 14 · current 14 · 50 · 93 · 212 |
| [Constable](constable.webp) | Original 11 · 234 in the eighth study · current 234 · 161 · 216 · 76 |
| [Wear on sleeves and hips](rubSleeves.webp) | 148 · 66 · 114 · 222. Eighth study above and current below |
| [Dust on the skirt](hem95.webp) | 95 at 2 m |
| [Backs and mesh detail, models 09–12](lodC.webp) | 100 and 71 · 79 and 115 · 161 and 216 · 124 and 98. Two backs followed by levels 0, 1 and 2 on the second look |
| [Rain on Epic and Low, models 01–06](rainA.webp) | 1 and 173 · 2 and 231 · 3 and 257 · 4 and 104 · 5 and 244 · 6 and 74. Epic at left and Low at right |
| [Rain on Epic and Low, models 07–12](rainB.webp) | 7 and 38 · 8 and 230 · 9 and 71 · 10 and 115 · 11 and 216 · 12 and 98. Epic at left and Low at right |
| [Rain on Epic and Low, models 13–18](rainC.webp) | 13 and 29 · 14 and 89 · 15 and 97 · 16 and 67 · 17 and 303 · 18 and 197. Epic at left and Low at right |
| [Rain on Epic and Low, models 19–24](rainD.webp) | 19 and 69 · 20 and 73 · 21 and 141 · 22 and 243 · 23 and 308 · 24 and 239. Epic at left and Low at right |
| [Standing controls](controlProbe.webp) | Original and first self-review for each. 10 and 21 at noon above. 8 and 9 by lamplight below. |
| [Neighbours in Low noon shade](closeNoon.webp) | 277 and 279 · 46 and 60 · 15 and 70 above. 95 and 116 · 203 and 257 · 6 and 74 below |
| [Neighbours at night on Low](closeNight.webp) | 59 and 88 · 55 and 173 · 47 and 143 above. 277 and 279 · 46 and 60 · 203 and 257 below |
| [Green robes in the four settings](nearRobe1.webp) | 46 · 60 · 56 · 58. Epic noon and night above, Low noon and night below |

## Disputed pairs

Each sheet repeats its columns at noon and night on Epic, then at noon and night on Low. Some pairs appear on more than one sheet to keep nearby looks together. The study names identify the source of the objections. These are new pictures.

| Group | Columns by look ID | Pairs visible together |
|---|---|---|
| [Sixth study, group 1](sixA1.webp) | 2 · 231 · 213 · 219 · 33 · 34 | 2/231 · 33/34 · 213/219 |
| [Sixth study, group 2](sixA2.webp) | 62 · 244 · 99 · 211 · 76 · 216 | 62/244 · 99/211 · 76/216 |
| [Sixth study, group 3](sixB1.webp) | 9 · 129 · 148 · 277 · 71 · 100 · 167 | 9/129 · 9/148 · 71/100 · 100/167 · 129/277 · 167/277 |
| [Sixth study, group 4](sixB2.webp) | 66 · 79 · 75 · 282 · 29 · 36 | 66/79 · 75/282 · 29/36 |
| [Sixth study, group 5](sixC1.webp) | 60 · 287 · 124 · 289 · 19 · 54 | 60/287 · 124/289 · 19/54 |
| [Sixth study, group 6](sixC2.webp) | 146 · 249 · 28 · 238 · 178 · 233 · 309 | 146/249 · 28/238 · 178/238 · 233/309 |
| [Later studies, group 1](othersA1.webp) | 1 · 72 · 147 · 44 · 173 · 55 · 59 | 1/72 · 1/147 · 44/173 · 55/72 · 59/147 · 72/147 |
| [Later studies, group 2](othersA2.webp) | 4 · 34 · 65 · 259 · 104 · 120 · 83 · 135 | 4/34 · 4/65 · 4/259 · 34/65 · 34/259 · 65/259 · 104/120 · 83/135 |
| [Later studies, group 3](othersB1.webp) | 6 · 266 · 269 · 235 · 268 | 6/266 · 6/269 · 235/268 |
| [Later studies, group 4](othersB2.webp) | 38 · 270 · 273 · 227 · 272 · 70 · 200 | 38/270 · 38/273 · 227/272 · 270/273 · 70/200 |
| [Later studies, group 5](othersC1.webp) | 51 · 99 · 63 · 96 | 51/99 · 63/96 |
| [Later studies, group 6](othersC2.webp) | 48 · 100 · 276 · 167 · 277 | 48/100 · 48/276 · 100/167 · 167/277 |
| [Later studies, group 7](othersD1.webp) | 10 · 281 · 57 · 199 · 232 · 79 | 10/281 · 57/199 · 57/232 · 79/199 · 232/281 |
| [Later studies, group 8](othersD2.webp) | 68 · 79 · 280 · 282 | 68/79 · 280/282 |
| [Later studies, group 9](othersE1.webp) | 11 · 92 · 143 · 161 · 47 · 76 · 216 · 237 | 11/92 · 11/143 · 11/161 · 47/76 · 47/216 · 76/216 · 76/237 · 143/161 · 161/237 · 216/237 |
| [Later studies, group 10](othersE2.webp) | 234 · 286 · 237 · 156 · 285 · 241 · 47 · 216 | 47/216 · 47/234 · 47/286 · 156/237 · 216/234 · 216/237 · 216/285 · 216/286 · 234/286 · 237/285 · 241/286 |
| [Later studies, group 11](othersF1.webp) | 12 · 98 · 46 · 58 · 288 · 210 | 12/98 · 46/58 · 46/288 · 58/210 |
| [Later studies, group 12](othersF2.webp) | 56 · 170 · 210 · 289 | 56/170 · 170/289 |
| [Later studies, group 13](othersG1.webp) | 29 · 95 · 41 · 222 · 50 · 93 · 212 | 29/95 · 41/222 · 50/93 · 93/212 |
| [Later studies, group 14](othersG2.webp) | 16 · 67 · 188 · 107 · 221 · 228 · 297 · 298 | 16/67 · 16/188 · 107/221 · 107/228 · 107/297 · 221/228 · 221/298 |
| [Later studies, group 15](othersH1.webp) | 297 · 123 · 299 · 298 · 301 · 300 | 123/299 · 297/301 · 298/300 · 300/301 |
| [Later studies, group 16](othersH2.webp) | 17 · 128 · 176 · 303 · 20 · 168 · 103 · 249 | 17/128 · 17/176 · 17/303 · 20/168 · 103/249 |
| [Later studies, group 17](othersI1.webp) | 106 · 307 · 22 · 242 | 106/307 · 22/242 |
