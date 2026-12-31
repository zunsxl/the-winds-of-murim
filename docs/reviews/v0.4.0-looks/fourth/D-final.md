# Comparison · Designer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## D01 · Model 14

> FAIL on D01 variants (model 14, ea2a849e5; checkout 32e0793b7, VERSION 0.3.0; editor review).
>
> Verdicts:
> - Dyes/masks: PASS. All 13 variants (121/134/89/218/108/111/91/291/212/93/85/50/225) and unchanged control 14 cleanly mask coat/trousers, apron, sash/wraps; zero bleed onto skin, hair, collar, cuffs, shoes, patches, cross-belt, ring, tools, lantern, brush.
> - Hair: PASS. Black (134/108/291/85), chestnut (121/50/225), greying (89/218/111/91/212/93) read cleanly on scalp, roots, brows, beard (a, c).
> - Skin weathering: PASS. Subtle -2..+2 shift reads on face/hands in a (89/85/225), preserving painted depth.
> - Wear: PASS. Kept, dust (291), sun fade (111), rub (108/91/93/225) read naturally.
> - Carried items: PASS. Light loads (134/89/218/108/291/212/85) cleanly cut pouch/contents, no holes/shadow ghosts (d right, b LOD0-2); cross-belt, ring, lantern, brush, and full loads (121/111/14/91/93/50/225) intact.
> - Stature/feet: PASS. 97-103% heights stay grounded (Epic, Low, rain).
> - Distinctness: FAIL. Sheet 06 top (93, reed/hemlock/fog) vs bottom (85, cloud/juniper/iron), Epic/Low night cols 2,4: warm light merges coats (CIE76 main 13.4) and dark-green aprons (layer 6.3) into near-twins at 4.5 m. Fix: shift 85/93 apron off dark green, widen night coat contrast. Other IDs distinct.
> - Dark wuxia: PASS. Muted matte palettes and rain/night response match shuangjin-dark.png, street.webp, field.webp.
>
> Inherited/unaided changes: standing/14.png, surface.json, resident_wardrobe.py confirm brush-tip contact (a/c/d), unlit night lantern (c, 01-07), rear occlusion (b), rear-skirt gloss, pouch-sash overlap, faceted cuff (d) are inherited; 04 top is DEC-180 control 14; b bottom is passing LOD0-2 (89); 134/218/212 pass vs control 14 and shuangjin-dark.png. Uncertainty: Epic rain (c bottom-left) darkens 89's wet hair more than Low (bottom-right), still legible.
>
> Opened (15 images): 01-07, a-d, standing/14.png, shuangjin-dark.png, field.webp, street.webp; plus required docs, ART-048/AC-016-018/§9, ea2a849e5 data, code, tests.

## D02 · Model 10

> FAIL on D02 model 10 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: PASS. Clean vest/skirt/sash masks across 68, 75, 79, 232, 115, 199, 284, 283, 282, 57, 281, 66, 280; original 10 (05.png top) matches standing/10.png; collar/skin/hair/shoes/props clean.
> Hair: PASS. Black, chestnut, greying (a.png 79/115/75; c.png 115) keep strands, roots, brows, sheen.
> Skin weathering: PASS. Clean -2..+2 progression (a.png); depth, eyes, lips intact.
> Wear: PASS. Subtle dust (283, 281), fade (75), rub (66).
> Carried items: PASS. Clean left-hip manifest cut on 68, 115, 199, 282, 66, 280 (d.png 115 vs 79); brush/ledger/keeper/seal/tally intact.
> Stature/feet: PASS. 97-103% scaling grounded, Epic/Low.
> Distinctness: FAIL.
> Dark wuxia: PASS (matte tones fit shuangjin-dark.png, field.webp, street.webp; 115/281 FIR borders vivid).
>
> Failures:
> 1. 03.png top (115) vs 06.png bottom (281), skirt/sleeves/hair: identical FIR (#345e46) skirt+sleeves and chestnut hair read as near-duplicates. Move 281 layer off green, vary hair, check Scribe layer in looks.py.
> 2. 01.png top (68) vs 02.png top (79), skirt/sash night: black hair, matching grey-sage sashes (FOG/SALT), and plum/wine skirts converge under lamps. Change one sash; widen night skirt contrast.
> Remaining 10 IDs distinct.
>
> Inherited/uncertainty: Stiff hand, loose brush grip, sharp bangs match standing/10.png. Backlit b.png bottom (115 LOD0-2) and dark Low rainnoon c.png bottom-center prove silhouette/dryness only (face/trim crushed); wear 1/3 at 4.5m.
>
> Unaided changes: 05.png top is control 10; face/75 grey hair allowed (DEC-176/ART-048); hand/bangs inherited; b.png bottom is LOD0-2; 57/280, 232/282, 199/66 cleared; 115/281, 68/79 confirmed via Looks.json.
>
> Opened: 15 images (01-07.png, a-d.png, standing/10.png, shuangjin-dark.png, field.webp, street.webp); assigned guides, v0.4.0 specs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture tools, Resident C++/tests.

## D03 · Model 01

> PASS on D03 model 01 variants (ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0; IDs 1, 35, 44, 55, 59, 72, 88, 125, 147, 152, 154, 159, 173, 251, 252).
>
> Dyes/masks: PASS. Clean jacket/trouser/sash/cuff masks across 14 variants (Epic/Low, rain, LOD0-2); ID 1 matches control; zero bleed on skin, hair, kerchief, collar, pads, rope, patch, wraps, sandals, crate.
> Hair: PASS. 88 black, 35 chestnut, 173 greying read cleanly at temples/nape (a, b), zero bleed; subtle under kerchief.
> Skin weathering: PASS. 88 (-1) vs 35/173 (+2) shift cleanly (a), keeping face depth, eyes, lips.
> Wear: PASS. Kept (1/59/88/154), dust (72/147/251), fade (55/173), rub (35/44/125/152/159/252) read subtly, including rain (c).
> Carried items: PASS. No cut on model 01; pads, rope, grip, crate preserved across looks/LODs.
> Stature/feet: PASS. 97-103% range (88 vs 173 on a, b) stays planted with grounded shadows.
> Distinctness: PASS. All 15 IDs separate by day; at night 44 (06 bot) and 154 (08) converge on jacket tone, split by green vs wine trim.
> Dark wuxia: PASS. Matte low-chroma dyes fit shuangjin-dark, DEC-169, field.webp, street.webp.
>
> Inherited (equal on standing/01.png): background pilot/pillar, smooth pads, stiff grip, flat backs, stubble, warm-lamp olive shift, dark low-night trousers.
> Uncertainty: backs/portraits/rain/LODs sampled on 88/35/173 only; motion, crowds, packaged play untested.
> Unaided change: Hold/Revise to PASS via standing/01.png, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/mask/capture code, DEC-169/176/180: b triplicates are 173 LOD0-2, 04 bot is ID 1, fixed gear intentional, a framing is height, 173 greying holds, surface/light notes inherited.
> Opened: 15 images (D03 01-08, a, b, c; standing/01.png; shuangjin-dark.png; field.webp; street.webp) plus required docs, specs, scripts, C++, tests.

## D04 · Model 12

> FAIL on D04 (model 12, ea2a849e5) variants.
>
> Verdicts:
> Dyes/masks: FAIL dyes (night collapse), PASS masks.
> Hair: PASS (124/98/191 roots/brows/LODs clean).
> Skin weathering: PASS (-2..+1 subtle; +2 unused).
> Wear: PASS (287 dust, 191 fade, 210/60/46 rub; c rain dry).
> Carried items: PASS (08b cuts 98 hip book/tally, keeps abacus; 124 intact).
> Stature/feet: PASS (97-103%, grounded soles).
> Distinctness: FAIL.
> Dark wuxia: PASS (matte silk fits board; 58 Low-noon trim dim).
>
> IDs (15): Control 12 (03b); Pass 98 (01b), 133 (02b), 42 (06t, wood blend minor), 288 (08t).
> Failures (sheet/row/cols -> fix):
> 07b (46) vs 07t (60), night 2/4: RAIN turns olive-sage with same CLOVE trim (near-duplicate) -> light trim or new main on 46.
> 02t (287) vs 04b (56), night 2/4: INDIGO/COPPER and PETROL/OCHRE merge as dark-olive/warm-trim -> separate trim value/main hue.
> 04b (56), 05t (170), 05b (210), 04t (191), 07t (60), night 2/4: green/teal crowding (56/170; 210/60 share CLOVE) -> move 170/210 off green/CLOVE.
> 01t (289) vs 03t (124), night 2/4: DUSK/PEARL turns brown-grey, crowding BARK/FAWN -> cool/darken 289 trim or shift main.
> 06b (58), Low noon 3: dark WOAD+CORD loses front-border read vs 12 -> lighten 58 trim.
>
> Inherited/Changes: standing/12.png confirms stiff sleeve, abacus touch, night forehead gloss and dark Low-noon shadow are inherited (DEC-180); shared face allowed (DEC-176). From unaided: 08b absent hip tag/crop is intended carry=1 cut and 103% hip camera (resident_loads.py, capture_looks.py); b bottom 3x is passing LOD0-2; a/c scale is 97-103%.
>
> Opened: 15 images (D04 01-08, a-c; standing/12.png; shuangjin-dark.png; field.webp; street.webp); HEAD 32e0793b7, VERSION 0.3.0, ea2a849e5 Looks.json/look_outfits.py, required docs/code/tests. Editor-only.

## D05 · Model 03

> FAIL on D05 model 03 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Verdicts: Dyes/masks PASS; Hair FAIL; Skin weathering PASS; Wear PASS; Carried items PASS; Stature/feet PASS; Distinctness PASS; Dark wuxia PASS.
>
> IDs: Control 3 (07t) matches standing/03.png. Greying 40 (04b), 203 (06t), 246 (02b), 255 (01b) pass. Black/chestnut 126 (03t), 131 (01t), 137 (07b), 165 (05t), 226 (02t), 253 (03b), 254 (04t), 256 (05b), 257 (06b) fail hair only. Light loads (137, 203, 226, 246, 254, 257) cleanly cut pegs/drift, keeping adze, roll, rivets, sash tie; others keep full loads.
>
> Failure: Un-dyed silver-grey brow paint stays player-visible on actor-left (+X, viewer-right) brow and right-brow upper rim on black/chestnut variants: clear in 75° shoulder views a bottom-left (257), a bottom-mid (256), c top-right (257), diagnostic portraits a top-left/mid and c top-left, faintly on 01t–07b. Cause: resident_hair.py BROWS glazes only a -X patch and skips +X skin-marked paint. Fix: extend Model 3 Mode!=3 brow glaze across both brows via cool-grey hue/roughness bounds guarding headband/skin; recheck a/c.
>
> Inherited/uncertainty: Jagged headband/bun edge, hollow cuff, roll pressing sash, floating left hand, blocky grip/adze, stiff apron and night cheek mottling match standing/03.png (no blue-black cheek regression in player views). Night/rain closeups test only 257 (weather -1), not +2.
>
> Unaided changes: Cleared blind flags on repeats, Low night darkness, b bottom trio (257 LOD0–2), d peg cut and mesh traits via standing/03.png, lighting/art boards, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture code, tests and resident C++.
>
> Opened: 01–07, a–d, standing/03.png, shuangjin-dark.png, field.webp, street.webp (15 images) plus assigned docs, specs (ART-048, AC-016–018, §9), code/tests.

## D06 · Model 17

> FAIL on D06 (model 17 variants, ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: PASS. Clean Body/Tile/Card masks across all 13 variants, backs, rain, LOD0-2; cuffs, hat, rope, patches, basket, fruit, skin undyed.
> Hair: PASS. Black (145), chestnut (303), greying (128) hold strand depth and brim roots.
> Skin weathering: PASS. -1 to +2 shifts stay natural, preserving painted depth, eyes, teeth.
> Wear: PASS. Kept, dusty shins (303), faded shoulders (157/176/78/163), rubbed waist/elbows (166/198/150/128) stay restrained.
> Carried items: PASS. No cut on 17; basket, fruit, straps, held persimmon intact.
> Stature/feet: PASS. 97-103% scale plants soles cleanly across all rows and backs.
> Dark wuxia: PASS. Matte cloth fits shuangjin-dark.png, field.webp, street.webp (198 fir slightly lively; 157 mildly tri-hue).
> Distinctness: FAIL.
>
> IDs: Control 17 (05B) matches standing/17.png. Pass: 303(01T), 175(01B), 157(02T), 176(03T), 78(03B), 163(04T), 151(04B), 166(05T), 198(06T), 150(07T), 128(07B). Fail: 182 (02.png bot) and 145 (06.png bot) near-duplicate on jacket, lapel, apron, trousers (wine/madder over green trim/lowers, identical black hair, weather -1, wear 0), collapsing at Epic/Low night (cols 2, 4). Fix: move 182 or 145 off red-on-green (e.g., 182 layer to slate/cloud) and vary hair/wear.
>
> Inherited (equal on standing/17.png): Low-noon brim crush, night orange face under-light/lower crush, dark straight-on persimmon, background basket tangency, shared face/grin/neck mottling (DEC-176/DEC-180). Uncertainty: c.png pale rain face lacks standing rain control.
>
> Unaided changes: b.png triplet now PASS as 303 LOD0-2 (capture_looks.py); a.png and lighting/prop notes reclassified inherited (standing/17.png, DEC-176); 175/176 and 150/17 separate, isolating 182/145.
>
> Opened: 01.png-07.png, a.png, b.png, c.png, standing/17.png, shuangjin-dark.png, field.webp, street.webp; required docs/specs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture/runtime code/tests.

## D07 · Model 22

> FAIL on D07 variants (model 22: 248, 243, 242; control 22 preserved).
>
> Dyes/masks: PASS front/side (248, 243, 242; no bleed on skin/bronze/bell/case/shoes across noon/night/rain/Low/243 LOD0-2); BLOCKED rear (b.png top row crushed black).
> Hair: FAIL 243; PASS 248 black, 242 greying; rear unreadable. On 01.png row 2 cols 2,4 and c.png top row (night), 243 chestnut turns bright coppery-auburn, clashing with dark brows/mustache core. Fix: darken/desaturate resident_hair.py Mode 2 pigment (0.097,0.045,0.026), align brows.
> Skin weathering: PASS (248/243 +1, 242 -1 vs 22; depth kept).
> Wear: PASS front (248 faded shoulders, 243 dusty shins, 242 kept); BLOCKED rear (248 shoulders crushed, b.png top-left).
> Carried items: PASS (248/242 preserve case/sticks/cap/bell/cord; 243 cleanly removes case/sticks/cap/strap on 01.png, b.png, c.png, d.png right, keeping bell/cord).
> Stature/feet: PASS (243 97%, 248/22 100%, 242 103%; soles planted).
> Distinctness: PASS (248 hemlock, 243 wine/light, 242 indigo/night-slate, 22 beige).
> Dark wuxia: FAIL 243 night hair; PASS cloth/silhouettes.
> Rear fix: b.png top row (248 left, 243 right) crushes rear cloth/hair/wear black against backlit doors; recapture off-axis without altering lamps.
>
> Inherited (matching standing/22.png): night wall shadow still misses crown/pin on 22/248/243/242 (01.png/02.png cols 2,4; c.png top-right), glossy night crown, grey-hair dark brows, hairline/jaw strands, stiff sleeves, floor shadow, backlit rear angle, 242 portrait crown crop.
> Changed from unaided: 243 carry=1 intentional (ea2a849e5 Looks.json, resident_loads.py, d.png); b.png bottom is clean LOD0-2; c.png dim/blank is sheltered rain/4-shot grid (capture_looks.py); 242 night slate expected at 2850K; d.png readable.
> Opened: 01.png, 02.png, a.png, b.png, c.png, d.png, standing/22.png, shuangjin-dark.png, field.webp, street.webp; ea2a849e5 Looks.json/look_outfits.py, 32e0793b7, VERSION 0.3.0, required docs/code/tests.

## D08 · Model 16

> FAIL on D08 variants (model 16, ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> IDs reviewed: 67, 302, 299, 301, 297, 16, 300, 188, 107, 90, 123, 228, 298, 221, 140.
> Dyes/masks: PASS. Clean Body/Tile/Card masks; zero bleed onto skin, hair, leather, metal or cream collar across Epic/Low, rain, LODs; 16 (03 bot) matches control.
> Hair: PASS. Black (67), chestnut (123), greying (107) keep sheen, brows, roots.
> Skin weathering: PASS. -1..+2 (a.png) tints naturally; eyes/lips clean.
> Wear: PASS. Dust, fade, rub read subtly without banding.
> Carried items: PASS. No cut; hilt, tassel, scabbard stay intact, undyed.
> Stature/feet: PASS. 97–103% grounded with clean sole shadows.
> Distinctness: FAIL. Noon separates all 15, but night lamps (cols 2, 4) collapse 299 (02 top), 123 (06 top), 298 (07 top) into brown robe/dark capelet (301, 02 bot, also swaps 123's cedar/clay with chestnut hair), and 188 (04 bot), 90 (05 bot), 228 (06 bot) into olive-grey robe/dark capelet/tan scarf, while 300 (04 top) crowds 16. Fix: shift main lightness or invert capelet on 299/298, 90/228, 300; re-dye 301. Clear day/night: 67, 297, 107, 221, 140.
> Dark wuxia: FAIL. 302 (01 bot, noon capelet/cuffs/hem) reads bright cyan-teal vs shuangjin-dark.png; darken/desaturate to petrol/slate.
>
> Inherited (equal on standing/16.png): clawed hilt hand, scabbard hang, blemishes, glossy night skin, hair sheen, cropped bun, Low-noon face shadow. Uncertainty: c.png Epic rain washes 67's face pale with chalky boots vs street.webp; likely inherited ART-046 wetness, unverified without standing-16 rain control.
>
> Changes from unaided: standing/16.png proved face/hand/gloss/shadow/bun inherited and 03 bot original; DEC-176 permits recurring face; capture_looks.py clarified cols 3–4 as Low 1080p and b.png bot trio as clean LOD0–2.
>
> Opened: 01–08, a, b, c; standing/16.png, shuangjin-dark.png, field.webp, street.webp (15); required docs/specs/code/tests, ea2a849e5 Looks.json/look_outfits.py.

## D09 · Model 19

> FAIL on D09 model 19 variants (ea2a849e5): 13/14 pass; ID 196 fails Dark wuxia.
>
> Dyes/masks: PASS. Clean masks on all 14 (Epic/Low noon/night, rain, LOD0-2); no bleed onto skin, hair, cap, apron, patches or tools.
> Hair: PASS. Black (196, 39, 69), chestnut (26, 177, 118, 305), greying (54, 109, 158, 220, 32, 192), silver (19) recolour cleanly, no root halos (a, c).
> Skin weathering: PASS. Subtle -1 (109) to +2 (26, 158, 220) preserves painted depth, eyes/lips (a).
> Wear: PASS. Natural dust (305), fade (158, 220), rub (26, 196, 32, 118, 69, 192).
> Carried items: PASS. Belt roll/tools cut cleanly (no fragments/shadows) on 54, 196, 177, 158, 220, 118, 69 (d right); full loads, jar/drill intact.
> Stature/feet: PASS. 97-103% heights stay planted.
> Distinctness: PASS. No duplicates; closest pairs (54/118, 26/32, 220/305, 109/69) separate clearly.
> Dark wuxia: FAIL on ID 196 (02.png top row, Epic/Low noon/night, jacket/scarf-trousers/sash-cuffs): sage 617559, plum 714050, indigo 3e5579 clash over brown apron, breaking DEC-169/ART-048 restraint. Fix: swap indigo trim or plum layer to neutral/earth dye, keeping separation from 109/32.
>
> Inherited (equal on standing/19.png, unwaived): glossy flywheel, night skin sheen, stiff grip, mustache/drill overlap, sunken eyes, shared face (DEC-176), patches, stiff apron, roll crowding sash, sloped sandal. Uncertainty: no -2 weather sample; small detail on b LODs/c rain-far.
>
> Unaided changes: cleared 01, 03-07, a-d via standing/19.png, boards, ea2a849e5 Looks.json/look_outfits.py, resident_loads.py, capture_looks.py (darks match/beat 19; mesh/light inherited; d right is cut; b bottom is LOD0-2).
>
> Opened: 15 images (01-07, a-d, standing/19.png, shuangjin-dark.png, field.webp, street.webp), HEAD 32e0793b7, VERSION 0.3.0, required docs/specs/code/tests, ea2a849e5 Looks.json/look_outfits.py.

## D10 · Model 09

> FAIL on D10 variants (model 09, ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: FAIL. On d.png (100 left, 71 right; hinted b.png top-right 71), a pale grey back-left armpit patch breaks dyed coats via Body mask dropout. Fix: fill the armpit gap in garment_masks/Inspector coat mask; re-verify dyed backs. Non-cloth stays clean.
>
> Distinctness: FAIL. On 01.png (278 top, 276 bot), clay/bark coats, dark hems and chestnut hair merge at night. Lamps crowd greens (02 bot 100/06 bot 167; 02 top 129/06 top 71/03 bot 279) and pull blues (04 top 48, bot 148) toward control 9 (07 bot); trousers are hidden. Daylight standouts: 275, 277, 31, 194. Fix: re-hue 278/276, spread greens, separate night coats/hems.
>
> Hair: PASS (100 black, 71 chestnut, 129 greying on a-d; 129 brows fit 75°).
> Skin weathering: PASS (-2..+2 preserves painted depth).
> Wear: PASS (0..3 subtle; 148 rub 4.5 m only).
> Carried items: PASS (case/strap cut cleanly on 278, 148, 277, 31, 71, 167, 194 across LODs; belt/scales kept on all; full-load 276, 129, 100, 275, 279, 48, 9 intact).
> Stature/feet: PASS (97-103%, grounded soles across presets/LODs).
> Dark wuxia: PASS in daylight/Epic rain (c bot-left dry/matte); no surface pass on crushed Low rainnoon (c bot-right, completeness barely legible).
>
> Inherited/uncertainty: Control 09.png shares the night left-shoulder blotch (01-07 col 2, c top-right), goatee stiffness, chin highlight, vent seam, strap routing, dim Low noon; no d-angle control.
>
> Changed from unaided: b.png bottom confirmed 71 LOD0-2 pass; shared face/cut (DEC-176), 129 brows (resident_hair.py) and control-matched defects reclassified.
>
> Opened: 15 images (D10 01-07, a-d; standing/09.png; shuangjin-dark.png; field.webp; street.webp), ea2a849e5 Looks.json/look_outfits.py, required docs/code/tests.

## D11 · Model 07

> FAIL on D11 variants (model 07, ea2a849e5; HEAD 32e0793b7, v0.3.0).
>
> Dyes/masks: PASS. No bleed on all 14 IDs; 7 matches standing/07; LOD0-2 (b bot) and sheltered rain Epic/Low (c bot) hold.
> Hair: PASS (1-3 clean, a/c/d).
> Skin weathering: PASS (-1..+2 natural, a; eyes/lips clear).
> Wear: PASS (0-3 subtle).
> Carried items: PASS (272 keeps paddles/lashing; 38 drops them across LOD0-2, keeping yoke/skeins).
> Stature/feet: PASS (97-103%, grounded soles/shadows).
> Dark wuxia: PASS (matte muted cloth fits shuangjin-dark, field, street).
> Distinctness: FAIL at 4.5 m (mostly night; trim passes looks.py while dress+apron merge):
> - 270 (05 top) vs 272 (05 bot), dress+apron: mulberry/cloud and umber/fog merge brown/grey; shift one dress off brown/plum, layer off grey.
> - 164 (01 top) vs 271 (03 top), dress+apron night (202, 04 bot, echoes green/russet/navy): petrol/copper and pine/reed merge green/tan; shift one dress off green, vary layer value.
> - 273 (07 top) vs 227 (07 bot), dress+apron night: lichen/night and moss/tar merge olive/black; shift one dress off green or lighten layer.
> IDs 7, 38, 43, 162, 171, 180, 247 separate well (38 warms olive at night, blue by day).
>
> Inherited/uncertainty: apron mottling, blue hands, scarf/brow edge, stance, yoke strap, indoor dryness, Low dimming match standing/07. Light loads 171/247/202/270/273/227 lack rear views (shared Carry 1 shader).
>
> Unaided changes: 06 top stain inherited (standing/07); b bot is 38 LOD0-2 (capture_looks.py); d right paddle cut intended (resident_loads.py); d left 272 shoulder dots are 5A6471 seam thread (cast/07/costume.json), unseen at 4.5m.
>
> Opened: 01-07.png, a-d.png, standing/07.png, shuangjin-dark.png, field.webp, street.webp; required docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/load/capture/runtime code, tests.

## D12 · Model 08

> PASS (D12 retrospective, Model 08, ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0; editor-only). Control 8 (06 top) matches standing/08.png unchanged. Variants 86, 187, 99, 51, 113, 96, 117, 274, 81, 27, 211, 63, 230 pass Epic/Low noon, night, rain and LOD0-2.
>
> Dyes/masks: PASS. Clean jacket/lower/sash masks; no bleed onto skin, eyes, cap, cuffs, towel, sling, steamer, chopsticks or shoes.
> Hair: PASS. Black (230,51,113,81), chestnut (99,86,117,274), greying (187,96,27,211,63) shade locks, temples, nape, brows and beard cleanly.
> Skin weathering: PASS. Subtle -1..+2 shift (a: 187,230,99) keeps painted depth and hand match; no -2 row.
> Wear: PASS. Kept (113,96,117,81,63,230), ankle dust (274), shoulder fade (211), elbow/waist rub (86,187,99,51,27) read naturally.
> Carried items: PASS. No cut (carry=0); steamer, sling, towel, chopsticks preserved across backs/LODs.
> Stature/feet: PASS. 97-103% scaling keeps proportions and planted soles across all 14 rows.
> Distinctness: PASS. No duplicates across all 14 IDs. Caveats: 99/51 (02) share dark tops nightly (Clay+Flax vs Silt+Tar separates); 211 (06 bottom) warms near 99 nightly; 63 sash softens on Low noon.
> Dark wuxia: PASS. Matte earth/mineral dyes and pale cuffs fit shuangjin-dark.png, field.webp and street.webp.
>
> Inherited (equal on standing/08.png): wavy cap hem, mottled cheeks, stiff goatee, strap-towel contact, chopstick grip, hoop tangent, dim Low shade. Uncertainty: 274 dust and 211 fade lack close-ups.
>
> Changed from unaided: 06 top is control 8; face/strap/hoop/Low flags match standing/08.png; b bottom triplet is clean LOD0-2 of 230 (Hold to PASS); c 4-panel rain/Low completeness and night contrast cleared vs controls/refs (Revise to PASS).
>
> Opened (14 images): 01-07.png, a/b/c.png, standing/08.png, shuangjin-dark.png, field.webp, street.webp; plus required docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture scripts, Resident C++, tests.

## D13 · Model 05

> FAIL on D13 model 05 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Verdicts: Dyes/masks PASS; Hair PASS; Skin weathering PASS; Wear PASS; Carried items PASS; Stature/feet PASS; Distinctness FAIL; Dark wuxia PASS.
>
> IDs: Control 5 (07 top) matches standing/05.png. Distinct passing: 264, 94, 83, 52, 119, 25, 229, 105, 183, 263, 80, 135. Duplicate failure: 244 vs 62.
>
> Failure: 01.png top (244: olive/copper/shell, grey hair, light) and bottom (62: smoke/wine/sand, grey hair, light) merge at Epic/Low night (cols 2, 4) and stay close at noon (cols 1, 3)—same hair, load, green-olive coat, tan trim, russet/brown skirt (night main dE 8.6, trim 8.7). Fix: re-dye 62 off green/tan/russet (non-green coat or dark/cool trim, contrasting skirt, optionally new hair).
>
> Checks: Masks cleanly isolate coat, skirt/dress, facing/obi/tail with brocade intact, zero bleed onto skin/hair/pin/cuffs/collar/props. Hair 1-3, weather -2..+2, wear 0-3, grounded 97-103% soles, 8 light-load tin/net cuts (244, 62, 264, 94, 83, 119, 25, 229) and 7 full loads keeping caddy/lid pass.
>
> Inherited/uncertain: Indoor pale face vs brown forearm/hands persists equally to standing/05.png across -2..+2, plus portrait forearm intrusion (a, c), ridged hair, bright window-lit rear lift (b 263), dark Low-noon skirts (83, 25, 94). Uncertain: c bottom-right (244 Low rain) is dim indoors without a rain control, yet silhouette, dyes and dryness read.
>
> Unaided changes: 08 bottom->PASS (LOAD_CAMERAS[5] aims Z=93cm waist, 244 taller); b trio->PASS (clean LOD0-2); a/b brows, forearm, back lift and 80 teal/oat resolved via standing/05.png, shuangjin-dark.png, character-art.md; c bottom-right eased to dim Low-rain completeness.
>
> Opened 15 images: 01-08, a-c, standing/05.png, shuangjin-dark.png, field.webp, street.webp. Checked ea2a849e5 Looks.json/look_outfits.py, docs guides, v0.4.0 specs, character-art.md, ShuangjinR2/README.md, wardrobe/hair/loads/capture tools, Resident C++/tests.

## D14 · Model 24

> PASS on D14 model 24 variants (219, 213, 239); standing 24 matches control (ea2a849e5 retrospective on 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: PASS. Main/layer/trim and fray map cleanly across 219 (indigo/raisin/wine), 213 (clay/graphite/seal), 239 (lac/bistre/cord), and 24; skin, flax neckband, lamellar, leather, hat, polearm stay undyed through rain and LOD0-2.
> Hair: PASS. Black (213), chestnut (219), greying (239) strands, roots, nape match cleanly across LOD0-2 and night; mild dark-brow contrast on 239 (a.png) reads naturally at 75-deg.
> Skin weathering: PASS. Neutral (219), +1 (213), +2 (239) warm face/hands while preserving painted depth, eyes, lips.
> Wear: PASS. Kept (219), sun-faded shoulders (239), rubbed elbows (213) read subtly without stripes.
> Carried items: PASS. No cut on model 24; lamellar, polearm, tassel, belt, fittings stay intact across IDs/LODs.
> Stature/feet: PASS. 97% (219), 100% (24), 101% (213), 103% (239) scale cleanly with grounded soles and polearms.
> Distinctness: PASS. All four separate clearly on Epic/Low noon and night (219 dark coat/warm mantle inverts 239).
> Dark wuxia: PASS. Matte hues fit shuangjin-dark.png and PBZ field/street light; 213 clay stays anchored by dark graphite, iron, leather.
>
> Inherited/changes/uncertainty: Hovering hand, stiff mantle, smooth hat, blobby hem, cardy beard are inherited (standing/24.png, DEC-180). Revised from unaided via standing/24.png, DEC-176, capture_looks.py, resident_hair.py: 02.png row 2 is original 24, b.png trio proves 239 LOD0-2 parity, finial crops reflect fixed framing/height, repeated faces permitted. Uncertainties: no 213 rear/rain views; editor-only, no packaged play or baseline promotion.
>
> Opened: D14 01.png, 02.png, a.png, b.png, c.png; standing/24.png; shuangjin-dark.png; field.webp; street.webp; required docs, specs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/load tools, resident C++, tests.

## D15 · Model 18

> FAIL on D15 variants (model 18, ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: FAIL. Sheet a top (201, 197, 160) and faintly bottom shoulder (197, 160) show jagged dark teeth on viewer's-left inner ash collar, absent on standing/18.png; a bottom-right (160) has a pale dotted viewer's-right shoulder seam. Sheets 06 bottom (160) and 07 bottom (144) crush dark-on-dark at Epic/Low night (umber/clove; cypress/clove); 02 top (189) merges plum/cord over near-black cypress. Fix: audit M_SJ2_Tile OPACITY_MASK shadow/prepass and WARDROBE.body/r18.EDGE collar overlap, shoulder seam padding, and 160/144/189 night contrast.
> Hair: PASS (black 201/184/112/169/153, chestnut 189/174/197/144, greying 205/304/160/179 clean in cards, brows, roots, rain, LOD0-2).
> Skin weathering: PASS (-1..+2 clean on 201/160/197; -2 absent).
> Wear: PASS (0 kept, 1 dust 304, 2 fade 184/174/197, 3 rub 205/160/179/144).
> Carried items: PASS (kit/loop cleanly cut on 201/189/169/174/197/304/144; undyed on 184/112/18/205/153/160/179; shuttle/thread kept on all 14).
> Stature/feet: PASS (97-103% grounded across all 14, rain, LOD0-2).
> Distinctness: PASS with notes (all 14 distinct by day; 189/144 split by plum/fir top; 205/174, 304/179 split by polarity/load, closer at night).
> Dark wuxia: PASS with notes (matte dyes fit shuangjin-dark.png and PBZ lighting, bar 160/144/189 night crush).
>
> Inherited (standing/18.png): aged face, patch, boxy sleeves, ear pinch, stiff grip, night brow shadow. Uncertainty: no 2m shoulder control for 160 seam. Unaided changes: cleared face/hair reuse (DEC-176, ART-048, standing/18.png), b triple (LOD0-2, capture_looks.py), d bun crop (hip-aim LOAD_CAMERAS[18]), c blank slot (2-preset rain), 189/144 and 205/174 day separation (ea2a849e5 Looks.json).
>
> Opened 15 images (D15 01-07, a-d; standing/18.png; shuangjin-dark.png; field.webp; street.webp) plus required docs, specs, ea2a849e5 data, code, tests.

## D16 · Model 15

> PASS on D16 model 15 editor variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0; no packaged/baseline promotion). IDs (01-07 T/B): 15 (control), 82, 296, 295, 200, 204, 292, 139, 132, 293, 122, 97, 294, 70.
>
> Dyes/masks: PASS. Clean Epic/Low, back, rain, LOD0-2 masks. Minor diagnostic-only bleed on a.png/c.png TL (97, wearer-right inner-collar rim): unmasked 3A2326 oxblood speck, faint on 75 deg a.png BL, unseen at 4.5 m; widen shirt G-channel seam in garment_masks.py.
> Hair: PASS. Black/chestnut/greying keep strands, roots, highlights, ribbon.
> Skin weathering: PASS. Natural -1..+2 span (122/97/82), depth kept, eyes/lips clear.
> Wear: PASS. Kept, dust (292/97/294), fade (82/204), rub (296/132) subtle; uncertainty: wear=3 lacks close-ups.
> Carried items: PASS. No cut; staff, grip, tassel preserved undyed across IDs/LODs.
> Stature/feet: PASS. 97-103% clean (a/b); soles/staff grounded; 97 bun clips only fixed 24 deg framing.
> Distinctness: PASS. No duplicates; 295/70 share COPPER skirts (closer Low night, PINE/WINE tops hold); 132/97 invert values; 200/204/139 separate cleanly.
> Dark wuxia: PASS. Matte dyes match shuangjin-dark.png, field.webp, street.webp; 122/132 legible at night; rain stays matte.
>
> Inherited on standing/15.png (unwaived, not re-approved): ear stud (r15.py), tucked arm, cramped wrist, dark slit, dark brows on grey hair, stiff hairline, kept red ties/ribbon/patch/wraps, DEC-176 face.
>
> Unaided changes: reversed holds/revises; 15.png/r15.py/garment_masks.py proved ear stud, pose, brows, accents, 01T sage inherited; capture_looks.py proved b.png bottom is clean 97 LOD0-2; DEC-169/street.webp confirmed matte rain; ea2a849e5 cleared 132/97 and green-skirt overlap; 97 collar speck diagnostic-only.
>
> Opened 14 images (D16 01-07/a/b/c, standing/15.png, shuangjin-dark.png, field.webp, street.webp); read required docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/masks/r15, Resident C++, capture_looks.py, tests.

## D17 · Model 06

> FAIL on D17 variants (model 06, ea2a849e5).
>
> Verdicts:
> Dyes/masks: Masks PASS (no bleed on skin/hair/apron/wraps/props; ID 6 matches control); dyes FAIL.
> Hair: PASS (74 black, 84 chestnut, 172 greying clean on a/b).
> Skin weathering: PASS (84 -1 cooler to 172 +1, 74 +2 warmer on a; depth kept).
> Wear: PASS (kept 193/149, dust 266/267, fade 30/265/190/268, rub 84/235/269/172/74 natural).
> Carried items: PASS (creel, fish, rope, toggle, cloth, hat, apron intact across LOD0-2).
> Stature/feet: PASS (97-103%; soles planted).
> Distinctness: FAIL (269/172 collapse at night).
> Dark wuxia: FAIL (five breach matte restraint).
>
> Failures (sheet/row/area/fix):
> 149 (06.png bot, trousers/smock): WOAD reads violet-periwinkle under pale CLAY; darken to slate-indigo, deepen smock.
> 268 (05.png bot, smock/trim): FIR reads vivid jade with pink SHELL sash/collar; mute to dark pine, flax/soot.
> 269 (04.png bot, trousers/smock): FIR reads bright green at noon, merges with 172 (06.png top) at night; shift trousers to slate/umber, cool smock.
> 30 (01.png bot, trim): TEAL sash/collar pops cyan over brown/maroon; darken/mute.
> 235 (03.png top, smock): INDIGO reads bright cobalt at noon; mute to salt-faded indigo.
> Pass: 6 (control), 74, 84, 172, 190, 193, 265, 266, 267.
>
> Inherited/uncertainty: Standing 06.png shares Low-noon crush, night warm-olive/orange shift, waxy skin, faceted hat, shin dust, leather apron, DEC-176 face. Low rain (c.png bot-right) lacks a control but renders complete.
>
> Unaided changes: b.png bot-3 revised to clean LOD0-2 (capture_looks.py); b.png top offset is 97 vs 102% height (Looks.json); c.png revised Reject to Pass via standing 06.png and costume.json.
>
> Opened: 14 images (D17 01-07, a-c; standing/06.png; shuangjin-dark.png; field.webp; street.webp); 32e0793b7, VERSION 0.3.0, ea2a849e5 Looks.json/look_outfits.py, required docs/code/tests.

## D18 · Model 23

> FAIL on D18 variants (model 23 SignalKeeper, ea2a849e5): Look 233 fails night readability; other 12 variants (310, 309, 240, 206, 214, 207, 236, 308, 250, 217, 209, 208) and control 23 pass.
>
> Dyes/masks: FAIL. Zero-bleed masks across all 14 IDs, rain, LOD0-2; 233 palette fails.
> Hair: PASS (black 217, chestnut 206, greying 308 distinct in a/b/c, clean brows/roots).
> Skin weathering: PASS (-1 on 217, +2 on 206/308 natural in a/c; -2 unused).
> Wear: PASS (0-3 subtle, no banding; wear 3 at 4.5m only).
> Carried items: PASS (no cut; flagstaff, back rack/flags, hip piece intact, un-dyed).
> Stature/feet: PASS (97-103% clear in a/b/01-07; soles grounded, Epic/Low/rain/LOD0-2).
> Distinctness: PASS (14 distinct; closest 236/209 and night 207/250 separate by value/wrap).
> Dark wuxia: FAIL (12 variants match shuangjin-dark and field/street; 233 collapses dark layers at night).
>
> Failure: 05.png top row (Look 233, Epic/Low night cols 2, 4). All-dark cool dyes (TEAL/NIGHT/WOAD, night L* 24/9/16) crush cape, wrap, and trousers into boots/stone. Fix: lift layer off NIGHT (SLATE/SILT) or lighten trim off WOAD (FLAX/FAWN), clear of 23/309.
>
> Inherited (equal on standing/23.png, unwaived): chin grey sliver (a), strap ending in tunic (a/c), stiff left pinch (a/c), rack standoff (b), torn cape/rolled hood. Uncertainty: no close-ups for wear 3 (207, 233, 250, 208).
>
> Unaided changes: a/b/c mesh/chin faults inherited, 05.png bottom (23) confirmed DEC-180 control (standing/23.png, ea2a849e5 Looks.json), b.png bottom clean LOD0-2, 309/236/209 upgraded to PASS.
>
> Opened: 14 images (01-07, a-c, standing/23.png, shuangjin-dark.png, field.webp, street.webp); 32e0793b7, VERSION 0.3.0, ea2a849e5 Looks.json/look_outfits.py, required docs/specs (PROC-004, DEC-169/176/180, ART-048, AC-016-018, §9), wardrobe/hair/loads/capture/runtime code/tests.

## D19 · Model 20

> PASS — D19 variants (model 20, Water carrier; ea2a849e5 retrospective, editor-only, no packaged play/baseline promotion).
>
> IDs: 73/103 (01), 245/249 (02), 61/53 (03), 168/146 (04), 20 original/306 (05), 130/138 (06), 223/195 (07); a (73/103/306), b (306/73 backs, 73 LOD0-2), c (73 night/rain). No failures.
>
> Dyes/masks: PASS. Shirt, trousers, sash, fray dye cleanly on Epic/Low, noon/night/rain, LOD0-2; vest, headband, cuffs, wraps, sandals, skin, gear untouched; 20 matches control.
> Hair: PASS. Black/chestnut/greying keep strands and 306 nape match (b top-left); 306 brows/sideburns stay darker up close (a top-right, resident_hair.py 0.24 blend), fine at player range.
> Skin weathering: PASS. -1/+1/+2 (103/73/306) preserves painted depth, eyes, lips.
> Wear: PASS. Kept, dust (249/306/130), fade (245/146/195), rub (73/53/168/138/223) read naturally.
> Carried items: PASS. No cut (carry=0); rope, keg, dipper intact, untinted.
> Stature/feet: PASS. 97-103% scale keeps proportions and grounded soles across IDs/LODs.
> Distinctness: PASS. All 13 separate from 20 and each other day/night; dark-night 61/195/223 separate via sash/trousers.
> Dark wuxia: PASS. Matte muted palettes fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (on standing/20.png): invariant vest/headband/wraps, orange night key, left-ear rim flare, glossy chest, stiff rope grip, single-strap keg, unclear dipper. Uncertainty: no standing rain control for Epic rain pale facial sheen (c bottom-left; wardrobe edits base colour only); backs sample 306/73, rain/LOD sample 73.
>
> Change from unaided: Revise/Hold to PASS via standing/20.png (inherited defects, 20 parity), shuangjin-dark.png (dark matte validity) and ea2a849e5 data/code (b LOD0-2, 97-103% scale).
>
> Opened (14 images): D19 01-07, a, b, c; standing/20.png; shuangjin-dark.png; field.webp; street.webp; plus repo docs, DEC-169/176/180, v0.4.0 specs, wardrobe/hair/loads/capture/runtime/tests at 32e0793b7 (VERSION 0.3.0) and ea2a849e5 Looks.json/look_outfits.py.

## D20 · Model 21

> FAIL on D20 variants (model 21, ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Verdicts: Dyes/masks PASS (clean masks, no bleed; 307 dark waist on Low noon). Hair FAIL (1,2 pass; 3 fails on 142, 215). Skin weathering PASS (-2..+2). Wear PASS (0..3). Carried items PASS (no cut; basket/flowers intact). Stature/feet PASS (97..103% grounded). Distinctness FAIL (238 duplicates control 21). Dark wuxia PASS (matte muted dyes fit shuangjin-dark and field/street).
>
> IDs: Control 21 (02B). Pass: 141, 155, 28, 178, 181, 37, 106, 102, 127. Caution: 307 (05T Low noon col 3 dark waist; lighten sash).
> Failures:
> 1. 238 (06B cols 1,2,4; outfit/black hair): duplicates control 21 (02B), especially nightly (looks.py skips night check vs originals). Fix: redye 238 off brown/olive; check originals nightly.
> 2. 142 (07B; a right shoulder/portrait) and 215 (01T): hair 3 crown/braid reads uniform pale grey over dark brows on young face (age mismatch). Fix: lower resident_hair.py silver share for salt-and-pepper streaks, closer brows.
>
> Inherited (equal on standing/21.png, no waiver): night right-cheek line/smudge persists faintly in c top-left diagnostic only (not player-visible in c top-right or 01-07), chest creases, loose grip, lumpy ornament, Low-noon shadow. Uncertainty: rain/LOD/night-closeup only on 141; backs on 178, 141.
>
> Unaided changes (standing/21.png, garment_masks.py, capture_looks.py, ea2a849e5 Looks.json): creases, grip, ornament, Low-noon shadow, fixed kerchief/trim and b bottom LOD0-2 triplet (stable) are inherited/intended; 02B is control 21; 102/178 downgraded (inverted value, hair/height differ); 141 night warming normal.
>
> Opened: 14 images (D20 01-07, a-c; standing/21.png; shuangjin-dark.png; field.webp; street.webp); assigned docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture tools, resident C++ and tests.

## D21 · Model 11

> FAIL on D21 (model 11, ea2a849e5).
>
> Verdicts:
> Dyes/masks: FAIL on dyes; masks PASS (no bleed on skin, hair, collar, leather, metal, cap, boots).
> Hair: PASS (216 black, 234 chestnut, 161 greying clean; greying subtle under cap, clearer at b top-left nape).
> Skin weathering: PASS (234 -1 paler vs 216/161 +2 warmer; depth intact).
> Wear: PASS (dust 156/285, fade 237/161/76, rub 216/47/241 subtle; c rain clean).
> Carried items: PASS (no cut; saber, scabbard, token, cord intact, b LOD0-2).
> Stature/feet: PASS (97-103% grounded soles, Epic/Low/rain).
> Distinctness: FAIL.
> Dark wuxia: FAIL.
>
> IDs: 11 (03 top, control), 237, 49, 161, 216, 92, 47, 286, 285 pass. Failures:
> 143 (01 top) vs 156 (03 bot), chest/skirt, cols 1-4 (worst night 2,4): SAGE/FIR and FIR/PETROL duplicate as olive-green under lamps. Fix: re-dye one chest/skirt slate or umber.
> 234 (06 top, a middle), chest/skirt, noon 1,3/shoulder: monochrome MULBERRY/PLUM with lighter violet skirt breaks Dark wuxia and overlaps 76. Fix: charcoal/ink skirt, muted chest.
> 76 (07 top) vs 241 (07 bot), chest/skirt, night 2,4: PLUM/CLOVE and MADDER/CYPRESS converge to russet over crushed dark skirts on Low. Fix: re-dye 76 off plum/clove, lift skirt value.
>
> Inherited (standing/11.png, DEC-180): stiff mantle, collar flaps, splayed fingers, hilt clip, unstrapped scabbard, night chin shadow, 11 night browning. Unaided changes: above faults reclassified inherited via standing/11.png; b bottom 3x cleared as LOD0-2; a shifts confirmed via hair/weather/height data. Uncertain: 12 unseen backs, 1 rain/LOD sample, no motion.
>
> Opened: D21 01-07/a/b/c, standing/11.png, shuangjin-dark.png, field.webp, street.webp; HEAD 32e0793b7 (VERSION 0.3.0), ea2a849e5 Looks.json/look_outfits.py, docs/specs/code/tests.

## D22 · Model 13

> FAIL on D22 model 13 variants (ea2a849e5 at 32e0793b7, VERSION 0.3.0; editor only).
>
> Dyes/masks: FAIL. Masks pass Epic/Low, LOD0-2 (no bleed on collar/cuffs/towel, skin, hair, pin, shoes, tray/rim). Dyes fail on 136 (01 bot, monochrome green jacket/skirt) and 114 (07 bot, wine/madder flattens to russet at night cols 2/4).
> Distinctness: FAIL. Seven jackets are green/teal (29, 136, 95, 110, 222, 36, 41). Night cols 2/4: 29 (01 top) and 110 (04 top) are near-twins (green top, brown skirt, black hair, empty tray), 136/41/222 merge as green teapot hosts, 95/36 share olive tops; looks.py skips model 13 in contrasts_at_night.
> Dark wuxia: FAIL on 114 (flat vs timber at night), 136 (monochrome/slightly bright fir skirt at noon vs shuangjin-dark.png, street.webp); control 13 (04 bot) and other 11 fit.
> Hair: PASS (1/2/3 clean on a-d).
> Skin weathering: PASS (-2..+2 natural on a/d).
> Wear: PASS (dust 95/290, fade 222, rub 186/114).
> Carried items: PASS (empty tray/rim clean on 29, 64, 95, 116, 110, 186, 290, 114; faint d-right mark minor; full tea kept on 136, 101, 13, 222, 36, 41).
> Stature/feet: PASS (97-103%, grounded).
>
> Fixes: Contrast jacket/skirt on 136, 114; shift 110, 136, 95/41 off green/teal; add model 13 to contrasts_at_night.
>
> Inherited/changes/uncertainty: Face, earring, cuffs, edge prop, control 13, dim Low rainnoon (c bot-right, deepened by 186 skirt) inherited; DEC-176 allows greying hair on young face. Unaided 04 bot, b bot (186 LOD0-2), a face/cuffs, c bot-right revised via standing/13.png, capture_looks.py. Close/back/LOD cover only 222, 41, 186.
>
> Opened: 15 images (D22 01-07, a-d; standing/13.png; shuangjin-dark.png; field.webp; street.webp), required guides, DEC-169/176/180, PROC-004, v0.4.0 specs, ea2a849e5 Looks.json/look_outfits.py, scripts, C++, tests.

## D23 · Model 04

> FAIL on D23 model 04 variants (ea2a849e5; control 4 preserved).
>
> Dyes/masks FAIL: clean masks, no bleed; palette failures below.
> Hair PASS: 1/2/3 black/chestnut/greying clean (a-c); greying subtle 4.5m night.
> Skin weathering FAIL: dry -2..+2 clean (a); 104 (-2) rain face chalky (c bottom).
> Wear PASS: 0-3 clean; wear=3 (261) at 4.5m only.
> Carried items PASS: light 33, 65, 104, 120, 224, 259, 261 cut knife+hangers, keep dispatch; full 4, 34, 77, 185, 258, 260, 262 keep knife (b, d).
> Stature/feet PASS: 97-103% grounded Epic/Low, noon/night/rain, LOD0-2 (b bottom).
> Distinctness FAIL: 33/65 converge nightly; 261 crowds 77; cypress (34/259/260), sand (65/104) repeat.
> Dark wuxia FAIL: other 10 match shuangjin-dark/field/street (dry 104); 34, 261, 262, wet 104 fail.
>
> Failures:
> 34 (06 top, night cols 2/4, body): indigo+cypress crushes near-black; lighten layer.
> 261 (02 top, cols 1-4, skirt/trousers): teal+mulberry clashes noon, crushes night, crowds 77; shift main off teal, widen contrast.
> 33 (01 top)/65 (07 top, night cols 2/4, body): fawn/sand match, madder/mulberry converge; darker/cooler layer on 65 (splits 104).
> 262 (03 bot, noon cols 1/3, trousers): madder lifts flesh-pink; deepen layer.
> 104 (c bottom, Epic/Low rain, face): weather=-2 G/B boost (resident_wardrobe.py) looks chalky; damp lift.
>
> Inherited (standing/04.png): violet-brown mark on wearer's right cheek (viewer's left; unresolved), stepped hairline, lumpy rear skirt, capelet flare, cuff fold. Uncertainty: no rain control, wear=3 unmagnified, d post clips right hip.
>
> Unaided changes: 4 is DEC-180 control; 104 knife cut is carry=1 (Looks.json, resident_loads.py); b bottom is LOD0-2 (capture_looks.py); face/mark/hairline/cuff/skirt inherited (standing/04.png, DEC-176).
>
> Opened 15 images: D23 01-07.png, a-d.png, standing/04.png, shuangjin-dark.png, field.webp, street.webp.

## D24 · Model 02

> PASS (D24 model 02 variants 45, 231, 87 vs control 2 at ea2a849e5; editor scope only).
>
> Dyes/masks: PASS. Control 2 matches standing/02.png. 45 (mugwort/fawn/fir), 231 (reed/night/clove), 87 (madder/stone/ink) read clean across Epic/Low, noon/night, rain, LOD0-2 with no bleed onto skin, hair, hat, cape, coil, sandals, fid.
> Hair: PASS. 45 black, 87 chestnut, 231 greying match across locks, brows, roots, back, night, LOD0-2 without lid tint or shimmer.
> Skin weathering: PASS. 87 (+1), 45/231 (+2) warm exposed skin vs 2 (0), keeping painted depth, eyes, lips.
> Wear: PASS. 87 kept, 45 faded (under cape), 231 rubbed stay subtle without stripes (wear=1 unused on 02).
> Carried items: PASS. 45 keeps fid/strap; 231, 87 cleanly omit both without ghosts while preserving shoulder coil across IDs/LODs.
> Stature/feet: PASS. 45 (102%), 2/231 (100%), 87 (97%) stay grounded on Epic/Low.
> Distinctness: PASS. All four IDs separate by hue and value polarity at noon and night on Epic/Low.
> Dark wuxia: PASS. Matte palettes fit shuangjin-dark.png and PBZ field/street targets (45's fir sash is briskest yet restrained).
>
> Unaided changes and inherited/uncertainty: Reversed unaided rejects on chin-strap seam/sliver, rope-straw overlap, warm night face, clone face via standing/02.png (inherited, DEC-180) and DEC-176; 87 sits lower at 97% height, b.png bottom confirms 231 LOD0-2 parity, black voids are Epic/Low packing. Inherited: strap seam, rope/straw overlap, warm quay lamp, mild wet-cloth contrast. Uncertain: right-ear side paler wedge lacks a profile view (no front regression).
>
> Opened: D24 01.png, 02.png, a.png, b.png, c.png, d.png; standing/02.png; shuangjin-dark.png; field.webp; street.webp; HEAD 32e0793b7, VERSION 0.3.0, ea2a849e5 Looks.json/look_outfits.py, plus all listed guides, specs, shaders, runtime code, and tests.
