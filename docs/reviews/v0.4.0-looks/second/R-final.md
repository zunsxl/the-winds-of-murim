# Comparison · Art Reviewer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## R01 · Model 21

> FAIL on R01 (model 21 variants).
>
> Verdicts:
> Dyes/masks: PASS (clean Body/Tile/Card masks across Epic/Low, rain, LOD0–2; original 21 on 04 bottom matches control).
> Hair: PASS (black, chestnut, greying keep strand depth and matched roots in a/b/d; dark brows under greying fit DEC-176 and shuangjin-dark).
> Skin weathering: PASS (-2..+2 shifts exposed face/neck/hands cleanly on 141/178/142; eyes/lips/hair untouched).
> Wear: PASS (kept/dust/fade/rub subtle across all 14 IDs).
> Carried items: PASS (light loads 28, 102, 106, 127, 141, 142, 155, 181, 215, 307 cleanly empty basket across Epic/Low/night/rain/LODs while keeping rim, liner, peony; full loads 21, 37, 178, 238 preserved).
> Stature/feet: PASS (97–103% scale stays planted on all 14 IDs).
> Distinctness: FAIL.
> Dark wuxia: PASS (muted matte palettes fit shuangjin-dark, field, street).
>
> Failure:
> 37 (01 top) vs 141 (05 top): jacket/skirt/sash/hair collapse into near-duplicate muted purple/dark-green/pale-taupe/black across all four settings, merging at night/Low because DYE compression/desaturation narrows MAUVE/PINE/SHELL toward MULBERRY/SMOKE/OAT. Other IDs (21, 28, 102, 106, 127, 142, 155, 178, 181, 215, 238, 307) read distinct. Fix: repalette 37 or 141 in look_outfits.py off purple-over-dark-green with a night-safe hue/value contrast, rebuild Looks.json, and check post-shader night contrast on model 21.
>
> Inherited & changes from unaided:
> Neck crease, pinched chin, peony grip/float, full-basket flower contact, Low noon face crush, night warmth/lantern halo, and right-cheek night pale line/smudge match standing/21.png equally (inherited, no regression). Reversed unaided flags on b bottom (LOD0–2 parity on 141), d beam (clears basket/peony), and 215 hair (greying on 06 top). Uncertainty: editor-only review, no packaged play.
>
> Opened: git 21c71e89a, VERSION 0.3.0, all assigned docs/specs/code/tests; all 15 images (01–07, a–d, standing/21.png, shuangjin-dark.png, field.webp, street.webp), all readable.

## R02 · Model 06

> PASS on R02 model 06 variants (265, 30, 267, 266, 172, 6, 190, 74, 84, 149, 235, 269, 193, 268; editor surface review only).
>
> Verdicts:
> - Dyes/masks: PASS. Smock, trousers, trim dye cleanly on all 13 variants with zero bleed onto skin, hat, rope, creel, apron, cloth, wraps, shoes; ID 6 (03B) matches control.
> - Hair: PASS. Black (74), chestnut (84), greying (172) read cleanly at temples (a) and nape (b) at player lens.
> - Skin weathering: PASS. Natural span 84(-1) to 74(+2); eyes and painted face depth intact.
> - Wear: PASS. Kept (6, 149, 193), dust (267, 266), fade (265, 30, 190, 268), rub (172, 74, 84, 235, 269) read subtly.
> - Carried items: PASS. No load cut; creel, fish, rope, toggle, hat, cloth preserved across all rows, rain, LOD0–2.
> - Stature/feet: PASS. 97–103% heights (172 vs 74 in b) keep soles grounded on Epic, Low, LOD0–2.
> - Distinctness: PASS. All 14 separate clearly at noon; 30 vs 268 narrow slightly at night without duplicating.
> - Dark wuxia: PASS. Matte palettes fit shuangjin-dark.png and field/street targets (74 Epic rain clean; 268/84 near upper chroma; 74 Low rain dark without GI yet complete).
>
> Inherited/notes: Control 06.png shares chin tuft, jawline rim, chunky hat weave, shoulder stitches, ID 6 shin dust, 2850K night shift (DEC-180). Diagnostic only: 74 moustache cards darken over r06.py bed; 172 painted facial-hair bed stays dark.
>
> Change from unaided: FAIL to PASS—b.png bottom 3× are LOD0–2 (capture_looks.py), showing stable reduction; 03B shin dust and face/hat marks match control 06.png; c.png bottom-right is Low rain.
>
> Opened (14 readable; rev 21c71e89a, VERSION 0.3.0): 01–07.png, a–c.png, standing/06.png, shuangjin-dark.png, field.webp, street.webp; required docs, Looks.json, wardrobe/load/capture code and Python tests verified.

## R03 · Model 07

> PASS on R03 model 07 variants (21c71e89a, VERSION 0.3.0, editor surface review; all 14 IDs: control 7; variants 164, 270, 247, 43, 180, 171, 227, 162, 272, 38, 271, 202, 273). No variant failures.
>
> Dyes/masks: PASS. Clean dress, apron/trousers, and trim separation on Epic/Low noon, night, rain (c); no bleed onto skin, cap, rope, skeins, or shoes; control 7 (05 top) matches standing/07.png.
> Hair: PASS. Black (247), chestnut (38), restrained greying (272) hold strands, roots, moving highlights (a, c, d).
> Skin weathering: PASS. Subtle -1..+2 shift (247, 272, 38) keeps painted depth, freckles, clear eyes/lips.
> Wear: PASS. Kept (0), hem dust (1), shoulder fade (2), waist/elbow rub (3) read organically.
> Carried items: PASS. 38 vs 272 (b, d) cleanly omits paddles/lashing across LOD0–2, keeping yoke, skeins, rope, held skein.
> Stature/feet: PASS. 97–103% heights stay planted with aligned contact shadows.
> Distinctness: PASS. No duplicates; closest night pair 247/43 separates in value and sage vs slate layer.
> Dark wuxia: PASS. All 13 stay matte and muted against shuangjin-dark.png, street.webp, field.webp.
>
> Inherited (equal on standing/07.png, no waiver): single-rope yoke, slight cap-brim faceting, stiff pose/rigid skein, blue hands, control 7 apron stain. Uncertainty: front views occlude back cuts on 270, 247, 171, 227, 202, 273 (shared resident_loads.py cut verified on 38 vs 272).
>
> Unaided FAIL->PASS (standing/07.png, Looks.json, resident_loads.py, capture_looks.py): b bottom is 38 LOD0–2; d right is intended cut; 05 top is control 7; bun crop/letterboxing are fixed-camera height and unscaled Low; structural quirks inherited.
>
> Opened: 15/15 images (01–07, a–d, standing/07.png, shuangjin-dark.png, field.webp, street.webp) and required docs, specs, data, code, tests, capture_looks.py.

## R04 · Model 20

> FAIL on R04 model 20 variants (rev 21c71e89a, v0.3.0; editor review only).
>
> IDs: 20 (control; 06 top matches standing/20.png), 130, 73, 61, 249, 53, 146, 223, 103, 195, 306, 138, 245, 168.
>
> - Dyes/masks: PASS. Clean shirt/trousers/sash masks across Epic/Low, noon/night/rain, rear (b), LOD0-2 (b bottom); no bleed onto skin, cuffs, vest, headband, hair, props.
> - Hair: PASS. Black (73), chestnut (103), greying (306) read cleanly across strands, temples, nape (a, b).
> - Skin weathering: PASS. Subtle -1/+1/+2 steps (103/73/306, a) keep face depth.
> - Wear: PASS. Kept (61/103), dust (130/249/306), fade (146/195/245), rub (73/53/223/138/168) read naturally.
> - Carried items: PASS. Barrel, rope, ladle intact (no cut; carry=0).
> - Stature/feet: PASS. 97-103% stays grounded.
> - Dark wuxia: PASS. Matte, muted dyes fit shuangjin-dark.png, field.webp, street.webp.
> - Distinctness: FAIL. At night, 195 (05.png top, cols 2/4) and 245 (07.png top, cols 2/4) merge across shirt/trousers/sash (lantern CIE76 9.4/8.1/6.6); 130 (01.png top, cols 2/4) vs 138 (06.png bot, cols 2/4) also converge on shirt/trousers (6.3/7.0). Fix: move 245 or 195 off green/plum/charcoal (new hue, light sash), widen 130/138 night gap, apply looks.py night check to model 20.
>
> Inherited (standing/20.png, DEC-180, no regression): finger/rope clip, unlashed barrel base, stiff vest shoulder, faceted collar, chest sheen, ladle grip; recurring face allowed (DEC-176).
>
> Changed from unaided: mesh/grip/sheen moved to inherited (standing/20.png); b.png bottom is clean LOD0-2 of 73 (PASS); c.png bottom-left is Epic rain (shader leaves roughness untouched; uncertain without standing rain control).
>
> Opened: 14 readable images (01-07.png, a-c.png, standing/20.png, shuangjin-dark.png, field.webp, street.webp), required docs, ART-048/AC-016-018/§9, Looks.json, looks.py, resident_wardrobe.py, resident_loads.py, capture_looks.py, Resident C++/tests.

## R05 · Model 13

> PASS on R05 model 13 variants (original 13 matches control). Editor review, rev 21c71e89ac clean, VERSION 0.3.0; no packaged play or baseline promotion.
>
> Verdicts:
> Dyes/masks: PASS. Clean jacket/skirt/sash masks on Epic/Low; collar, cuffs, towel, skin, hair, shoes, tray, tea dye-free.
> Hair: PASS. Black (64, 29, 136, 110, 222), chestnut (114, 101, 290, 95, 41), greying (116, 186, 36) keep strands, roots, LOD0-2 (a-c).
> Skin weathering: PASS. Ordered -2..+2 ramp (41, 186, 222, a/d); eyes, lips, painted depth kept.
> Wear: PASS. Restrained dust (290, 95), fade (222), rub (114, 186); no banding.
> Carried items: PASS. Light loads (114, 64, 116, 29, 186, 290, 110, 95) cleanly cut tea/cup/shadows, keeping lacquer tray, brass rim, grip; full loads (13, 101, 136, 222, 36, 41) intact (b, d).
> Stature/feet: PASS. 97-103% heights grounded with clean soles/shadows across presets, LODs.
> Distinctness: PASS. All 14 IDs separate by noon, keep value/sash/hair/load cues at night (29/110, 136/36 closest, distinct).
> Dark wuxia: PASS. Matte cloth, pale cuffs/towel, dry shelter fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Right earring, tray faceting, warm night contrast equal 13.png; faint baked tray AO only in close d.png; dim Low rain (c) is no-Lumen GI while complete; greying hair on young face/brows per DEC-176.
>
> From unaided (FAIL to PASS): b.png bottom is clean LOD0-2 (capture_looks.py), not duplicates; shared face/trim allowed (DEC-176, garment_masks.py); 13.png/Looks.json proved night separation, Low completeness, inherited traits.
>
> Opened: 01-07/a-d.png, standing/13.png, shuangjin-dark.png, field.webp, street.webp (15/15); required docs, ART-048/AC-016-018/§9, Looks.json, looks.py, resident_wardrobe.py, resident_loads.py, capture_looks.py, resident C++/tests (test_looks.py 21/21).

## R06 · Model 23

> PASS on R06 model 23 variants (rev 21c71e89a, clean, VERSION 0.3.0; editor appearance only).
>
> IDs (01: 23, 240; 02: 310, 209; 03: 208, 206; 04: 236, 309; 05: 250, 233; 06: 207, 308; 07: 217, 214):
> Dyes/masks: PASS. Control 23 matches standing/23.png; all 13 variants dye tunic, cape/trousers/fray, and wrap with zero bleed onto skin, hair, headwrap, leather, metal, boots, or props.
> Hair: PASS. Black (217), chestnut (206), greying (308) hold across strands, roots, nape, and bun in noon, night, and LODs; fixed brown brows match shader design.
> Skin weathering: PASS. Sheltered 217 (-1) to sun-weathered 206/308 (+2) shifts naturally; painted depth, eyes, lips stay intact.
> Wear: PASS. Kept (217, 309), dust (310, 236, 308), sun fade (240, 209, 206, 214), and rub (208, 250, 233, 207) stay subtle; 308 rain (c.png Epic/Low) reads damp matte.
> Carried items: PASS (preserved, no cut). Baton, spindle, back rack stay intact across views and LOD0-2 (b.png).
> Stature/feet: PASS. 97-103% scaling reads cleanly (217-308) with planted soles.
> Distinctness: PASS. All 14 separate; 236 is low-contrast at night; 209/233 share value rhythm but differ in hue.
> Dark wuxia: PASS. Matte palettes fit shuangjin-dark.png, field.webp, street.webp on Epic and Low.
>
> Inherited (unwaived, equal on standing/23.png): left-waist rope clip, detached lower back rail, daylight under-chin grey crescent, loose left grip, dark Low-noon faces.
> Uncertainty: only 217/206/308 have close/rear/LOD/rain views.
> Unaided change: FAIL to PASS; standing/23.png proved mesh/chin faults inherited, and capture_looks.py confirmed b.png bottom row is clean LOD0-2.
>
> Opened: 14 images (R06 01-07, a-c; standing/23.png; shuangjin-dark.png; field.webp; street.webp) and all requested docs, Looks.json, scripts, C++, tests.

## R07 · Model 22

> FAIL on R07 variants (model 22: 242, 243, 248; control 22 preserved, 02.png R1).
>
> Dyes/masks: PASS. 242 (slate-blue/plum/tan), 243 (russet/stone/olive), 248 (pine/ash/rust) keep clean masks; crown, bell, skin, collar undyed; 243 LOD0-2 (b.png bottom) and c.png rain hold.
> Hair: FAIL. 248 black, 242 greying pass. 243 chestnut fails: c.png TL/TR (75-deg shoulder), a.png TM, faintly 01.png R2C2 show an untinted pale forehead hairline band (darker brows). Fix: extend resident_wardrobe.py beds() mixed-root mask over model 22's forehead hairline; recheck 243.
> Skin weathering: PASS (242 -1 fresher, 243/248 +1 warmer; depth kept).
> Wear: PASS (242 kept, 243 dusty shins, 248 sun-faded shoulders).
> Carried items: FAIL. 242/248/22 keep full loads; 243 keeps bell/cord, clearing the hip in 01.png R2, b.png TR/bottom, c.png bottom, yet d.png right (243 load view) shows a dark remnant of case, sticks and cap below sash. Fix: clear hip artifact on 243; recapture d.png.
> Stature/feet: PASS (242 103%, 243 97%, 22/248 100%; grounded Epic/Low).
> Distinctness: PASS (four distinct day/night, Epic/Low).
> Dark wuxia: PASS (muted matte dyes match shuangjin-dark.png, field/street).
>
> Inherited/uncertainty: Night wall shadow still misses crown/pin on 22 and variants (r22.py CAST). Dark rears, temples, crown specular, stitches match standing/22.png. Sheltered 243 stays dry; d.png remnant needs engine check.
>
> Unaided changes: b.png bottom cleared (243 LOD0-2); shared face/22 omission cleared (DEC-176, standing/22.png); dark rears, temples, stitches, a.png TR 103% crop now inherited/framing; d.png right shifted from shadow crush to carried-item fail (carry=1).
>
> Opened: 01.png, 02.png, a.png, b.png, c.png, d.png, standing/22.png, shuangjin-dark.png, field.webp, street.webp; rev 21c71e89ac, VERSION 0.3.0, assigned docs, Looks.json, wardrobe/load/capture tools, Resident tests.

## R08 · Model 04

> PASS on R08 (Model 04 Runner variants; rev 21c71e89a, clean, VERSION 0.3.0; PROC-004, DEC-169/176/180, ART-048, AC-016-018; editor-only).
> IDs (01-07 top/bottom, Epic/Low noon/night): 65, 224, 260, 34, 262, 4 (control), 33, 185, 104, 77, 258, 261, 259, 120; details a-d (104, 185, 258).
>
> Dyes/masks: PASS. Clean main/layer/trim separation across all 14 IDs, presets, rain, LOD0-2; zero bleed onto skin, hair, eyes, cowl, rope, boots, dispatch.
> Hair: PASS. Black, chestnut (33/77/185/259), greying (258/262) preserve strands, moving highlight, matched roots.
> Skin weathering: PASS. Smooth -2 (104) to +2 (185) span keeping depth, eyes, lips; 104 reads slightly pale in rain (c bottom-left) yet unclipped.
> Wear: PASS. Kept (0), dusty shins (1), faded shoulders (2), rubbed waist/elbows (3 on 261, 4.5m only) read subtly.
> Carried items: PASS. Knife/hangers cleanly cut on light loads (65, 224, 33, 104, 261, 259, 120; verified 258 vs 104 in b/d, LOD0-2); dispatch preserved.
> Stature/feet: PASS. 97-103% heights stay planted on soles.
> Distinctness: PASS. No duplicates; 104/258 tunics narrow at night but separate by trousers, hair, load.
> Dark wuxia: PASS. Matte dark midtones match shuangjin-dark, field, street restraint.
>
> Inherited/uncertainty: Angular hairline, screen-left (wearer's right) violet cheek mark (persists matching standing/04.png), back-elbow silhouette, back-skirt specular are inherited; 261 (wear 3) lacks closeup.
> Changed from unaided FAIL to PASS: b bottom is LOD0-2 (capture_looks.py), not duplicate error; hairline, cheek mark, elbow, skirt highlight, boots, night warmth match standing/04.png and DEC-176; d knife cut matches resident_loads.py with clear hip framing.
> Opened (15 readable images): R08 01-07, a-d, standing/04.png, shuangjin-dark.png, field.webp, street.webp; all requested docs, Looks.json, code, tests.

## R09 · Model 09

> PASS on R09 variants (48, 279, 194, 275, 129, 71, 276, 100, 278, 148, 167, 31, 277; 9 on 03-T matches standing control).
>
> Dyes/masks: PASS. Clean main/layer/trim separation across all 14 IDs, Epic/Low, noon/night, dry indoor rain (c), LOD0–2 (b); no bleed onto skin, hair, cap, inner collar, cuffs, leather, metal, or scales. Tiny diagnostic-only painted belt sliver above 71's rear sash (d right), unseen at 4.5m.
> Hair: PASS. Black, chestnut, and greying hold strand depth and highlights across all IDs (a, c, d).
> Skin weathering: PASS. Natural -2..+2 face/hands shift (a, c); eyes/lips clear.
> Wear: PASS. Kept, dust (275, 71, 278), fade (129, 167), rub (148) read subtly.
> Carried items: PASS. Document case/strap cleanly cut on light loads (194, 71, 278, 148, 167, 31, 277; a–d); belt, scales, and loaded sets preserved.
> Stature/feet: PASS. 97–103% scaling grounded across presets and LOD0–2 (b, d).
> Distinctness: PASS. No duplicates; warm night narrows 48/100 and 275/148, separated by value, trim, hair, load.
> Dark wuxia: PASS. Matte muted dyes align with shuangjin-dark.png and field/street targets.
>
> Inherited/limits: Night lit-left-shoulder ragged dark patches persist equally on control (standing/09.png, 03-T) and variants (clearest c top-right ID 71). Also inherited from standing/09.png: unattached case ring/strap clip (d left), scale grips/prongs, collar edge, goatee shape, back seam, ear ribbon, dim Low indoors. Editor review only; no packaged play/baseline promotion.
>
> Change from unaided: FAIL to PASS: standing/09.png proves unaided mesh/grip/strap/seam/Low faults are inherited (DEC-180); b bottom's three 71 panels are clean LOD0–2 checks.
>
> Opened: HEAD 21c71e89 (VERSION 0.3.0), all 15 images (01–07.png, a–d.png, standing/09.png, shuangjin-dark.png, field.webp, street.webp; all readable), assigned guides, ART-048/AC-016–018/§9, Looks.json, wardrobe/load/capture tools, Resident C++, tests.

## R10 · Model 11

> PASS on R10 model 11 variants (editor surfaces; no packaged play or baseline promotion).
>
> All 14 IDs (01–07: 49, 286, 161, 11 control, 92, 47, 237, 234, 143, 76, 285, 156, 241, 216; a, b, c):
> - Dyes/masks: PASS. Clean main/layer/trim splits across all 13 variants (11 matches control), Epic/Low noon/night/rain and LOD0–2; no bleed onto skin, hair, cap, leather, plates or linen.
> - Hair: PASS. 216 black, 234 chestnut and 161 greying read cleanly in a/b; brows unchanged.
> - Skin weathering: PASS. 234 (-1) reads paler than 216/161 (+2) in a/c; depth, eyes and lips stay clean.
> - Wear: PASS. Kept (49, 286, 11, 92, 234, 143), dust (285, 156), sun-fade (161, 237, 76) and rub (47, 241, 216) read naturally.
> - Carried items: PASS. No load cut; saber, scabbard and token stay intact across IDs and LODs.
> - Stature/feet: PASS. 97–103% scaling (161/285 to 76/216) stays sole-planted across presets and rain.
> - Distinctness: PASS. All 13 variants separate from control 11 and each other at noon/night; no duplicates.
> - Dark wuxia: PASS. Matte muted cloth, oxblood trim and wet darkening fit shuangjin-dark.png, street.webp and field.webp.
>
> Inherited on standing/11.png (separate, no waiver): hand/guard contact, scabbard strap stubs, nostril smudge, night chin crease, splayed right hand, warm-lamp blue shift. Uncertainties: no weather=-2 row on model 11; cap limits 4.5 m greying visibility.
>
> Unaided FAIL revised to PASS: standing/11.png proves prior faults are inherited; capture_looks.py confirms b's bottom row is clean LOD0–2 and a/c cap crop is 103% framing; DEC-176 allows shared faces.
>
> Opened (14 images, 0 unreadable; rev 21c71e89ac19, VERSION 0.3.0): 01–07, a–c, standing/11.png, shuangjin-dark.png, field.webp, street.webp; required docs, Looks.json, looks.py, resident_wardrobe.py, resident_loads.py, capture_looks.py, resident C++/tests.

## R11 · Model 15

> FAIL on R11 model 15 variants (rev 21c71e89a clean, VERSION 0.3.0; editor-only, no packaged play/baseline promotion).
>
> Dyes/masks: FAIL. Original 15 matches control; all 13 variants (204, 139, 294, 295, 293, 132, 97, 122, 292, 200, 70, 296, 82) split into paler khaki-tinted upper bodice/sleeves (Body) over darker skirts (Tile): glaring on 01r2/139, 02r2/295, 03r2/293, 05r2/292, 06r1/200; visible on 04r1/132, 07r1/296, 07r2/82, a (97/82/122), b (122/97). Cause: linen CLS.R=158/255 caps Body yarn at 0.62 in resident_wardrobe.body (~41% 8A8169 bleed) plus Reference 0.035 vs 0.045. Fix: normalize Body linen yarn to 1.0; match Tile value. Trousers, sashes, cuffs, patch, tassels, skin, hair hold clean.
>
> Hair: PASS (black, chestnut, greying across 01-07, a-c, b LOD0-2).
> Skin weathering: PASS (-1..+2 clean on a/c; painted depth intact).
> Wear: PASS (0-3 restrained; mode 2 on 204/82 worsens bodice paleness).
> Carried items: PASS (no cut; staff, grip, tassels intact on all 14 IDs/LODs).
> Stature/feet: PASS (97-103% clean on a/b; soles/staff grounded).
> Distinctness: FAIL. Bodice washout flattens night reads; 7/14 cluster green/teal. 01r1/204 (smoke/iron) vs 04r2/97 (olive/clove), both black/103%, blur at night/Low; 07r1/296 vs 07r2/82 crowd. Fix: add model 15 to looks.contrasts_at_night; separate 204/97, 296/82.
> Dark wuxia: FAIL. Matte dyes fit DEC-169 and target lighting, but pale-top/dark-skirt split breaks cloth cohesion.
>
> Inherited/changes: Control 15.png, DEC-176, r15.py and shader code reclassify shared face/bun/patch/cuffs, dark brows on grey hair, ear stud, rear hand, bun crop and b LODs as inherited/intended, confirming unaided two-tone uncertainty as a shader bug. Rain paleness on c/97 lacks standing rain control.
>
> Opened: 14 readable images (01-07, a-c, standing/15.png, shuangjin-dark.png, field.webp, street.webp) plus required docs/specs/code/tests.

## R12 · Model 18

> PASS on R12 (model 18 Weaver; rev 21c71e89a clean, VERSION 0.3.0). All 14 IDs verified Epic/Low noon/night: 112, 18 (control), 160, 201, 205, 189, 184, 304, 144, 169, 174, 179, 153, 197. No variant failures.
>
> Dyes/masks: PASS. Main, layer (apron+skirt), trim dye cleanly across 13 variants; zero bleed onto skin, eyes, hair, comb, shoes, patch, shuttle/thread, or kit. ID 18 matches control; 197 rain holds on Epic/Low.
> Hair: PASS. Black, chestnut, greying keep strands, highlight, and matched roots across views and LOD0-2.
> Skin weathering: PASS. -1..+2 shifts (a.png: 201, 197, 160) read naturally on face/neck/hands with painted depth intact.
> Wear: PASS. Kept (0), dusty hem (304), faded shoulders (184, 174, 197), rubbed sides/elbows (160, 205, 144, 179) stay subtle.
> Carried items: PASS. Kit stays un-dyed on 7 full loads, cuts cleanly (no stub/hole/shadow) on 7 light loads (201, 189, 304, 144, 169, 174, 197; d.png, b.png LOD0-2); shuttle/thread kept.
> Stature/feet: PASS. 97-103% heights stay grounded.
> Distinctness: PASS. All 14 separate by day; 144/174 are closest at night (chestnut hair, beige trim, light load, dark skirts) yet top hues differ.
> Dark wuxia: PASS. Matte earth/mineral dyes fit shuangjin-dark.png and field/street lighting.
>
> Inherited (standing/18.png): left inner-collar notch, dark brows with grey hair, loose thread grip, ear-rim highlight, hunched shoulder.
> Unaided changes: 01 R2 is control 18 (tan apron vs layer-dyed variants, garments.json); b.png bottom is 197 LOD0-2 (clean parity); c.png bottom is Epic/Low rainnoon (exposure, not pale skin); close-up faults inherited (standing/18.png). Uncertainty: 11 variants lack close-ups.
> Opened (15/15 readable): R12 01-07.png, a-d.png; standing/18.png, shuangjin-dark.png, field.webp, street.webp.

## R13 · Model 12

> PASS on model 12 (R13) variants at 21c71e89a (clean, VERSION 0.3.0). All 15 IDs checked: original 12 (03 top) matches standing/12.png; variants 287, 46, 289, 56, 58, 191, 170, 60, 210, 288, 98, 124, 133, 42 pass Epic/Low noon/night, rain and LOD checks.
>
> Dyes/masks: PASS. Clean brocade/layer/trim separation; zero bleed onto skin, hair, metal, abacus or hip book.
> Hair: PASS. Black (6), chestnut (4) and greying (4) keep strand depth and matched roots (a, b, c).
> Skin weathering: PASS. Subtle -2 (98) to +1 (124, 191) preserves painted depth (a, c).
> Wear: PASS. Restrained dust (287), fade (191), rub (46, 60, 210).
> Carried items: PASS. 98 cleanly cuts right-hip book/tally without stubs/shadows (08 bottom, b); all light loads (46, 191, 60, 210, 288, 98, 133) keep the abacus.
> Stature/feet: PASS. 97–103% scale stays planted with aligned sole contact.
> Distinctness: PASS. All 15 stay distinct day and night.
> Dark wuxia: PASS. Matte merchant silks fit shuangjin-dark.png and field/street lighting restraint; dry indoors in rain (c).
>
> Inherited (equal on standing/12.png): boxy right sleeve/wrist, opposite collar overlap, chunky hairpin, brown brows on grey hair, single right earring, night window glare, dim Low shadows.
>
> Change from unaided FAIL to PASS: standing/12.png proves sleeve, collar, hairpin and Low dimness are inherited; capture_looks.py, Looks.json and resident_loads.py confirm 08 bottom-right is fixed hip aim on 103% 98, b bottom is clean LOD0–2 parity, and 98's removed hip item is intended.
>
> Uncertainties: no +2 weather on model 12; wear 1/3 and six other light loads checked at player lens/code; editor-only scope.
>
> Opened (15/15 readable): R13 01–08.png, a–c.png; standing/12.png; shuangjin-dark.png; field.webp; street.webp.

## R14 · Model 08

> FAIL on R14 model 08 variants (IDs 27, 51, 63, 81, 86, 96, 99, 113, 117, 187, 211, 230, 274; original 8 on 06.png top matches standing/08.png).
>
> Dyes/masks: PASS. Jacket, apron/trousers, sash dye cleanly across all 14 IDs (Epic/Low, noon/night, rain); no bleed onto skin, hair, cap, cuffs, towel, sling, steamer, chopsticks, shoes.
> Hair: PASS. Black (51,81,113,230), chestnut (86,99,117,274), greying (27,63,96,187,211) hold cleanly (a.png, b.png).
> Skin weathering: PASS. -1 to +2 preserves painted depth; eyes/lips clean.
> Wear: PASS. Kept (0), dusty shins (274), faded shoulders (211), rubbed waist/elbows (27,51,86,99,187) read subtly.
> Carried items: PASS. No load cut; steamer, sling, towel, chopsticks preserved undyed.
> Stature/feet: PASS. 97–103% heights and sole shadows grounded across all IDs and 230 LOD0–2 (b.png bottom).
> Distinctness: FAIL. Look 81 (07.png top, cols 2/4 Epic/Low night) duplicates original 8 (06.png top): maroon 5a2e38 collapses into 8's russet under 2850 K lamps (lantern main dE 6.1) with matching dark sash and oat apron. Fix: darken 81's apron or shift jacket/sash off russet-dark-cream and check original night contrast in looks.py. 117/230 (03.png) close green siblings, pass.
> Dark wuxia: PASS. Matte palettes match shuangjin-dark.png and PBZ field/street; dry eave holds in c.png rain.
>
> Inherited (equal on standing/08.png): cap waviness, stiff grip/apron/beard tufts, left-shoulder sling-towel pinch, Low shade/rain dimness. Uncertainty: weather=-2 unused on 08.
> Changed from unaided: PASS to FAIL after Looks.json/surface.json/looks.py proved 81 duplicates 8 at night; b.png bottom confirmed clean 230 LOD0–2 (capture_looks.py); grip/cap/strap/dimness inherited; 99/51 separate by sash.
> Opened: R14 01–07, a–c, standing/08.png, shuangjin-dark.png, field.webp, street.webp; rev 21c71e89a (clean), VERSION 0.3.0, required docs/code/tests.

## R15 · Model 24

> PASS on R15 (model 24 Headland Watchman) variants 213, 219 and 239; control 24 in 01.png row 1 matches standing/24.png across Epic/Low noon and night.
>
> Dyes/masks: PASS. Matte cloth dyes cleanly on 219 (indigo/river/cord), 239 (lichen/dusk/seal) and 213 (moss/ochre/wine) across front, back (b.png), rain (c.png) and LOD0-2 (b.png bottom), with no bleed onto skin, armour, leather, metal, hat or polearm.
> Hair: PASS. Black (213), chestnut (219) and greying (239) match cards and roots cleanly. Brows stay untinted by shader rule (mild contrast on 219 in 24-deg portrait a.png mid; fine at 75-deg).
> Skin weathering: PASS. Neutral (219) matches control; +1 (213) and +2 (239) warm skin naturally without eye/lip tint (no sheltered look assigned on model 24).
> Wear: PASS. Kept (219), sun-faded shoulders (239) and rubbed elbows/waist (213) read subtly on cloth only (no dust look assigned).
> Carried items: PASS. No load cut; polearm, tassel, grip and scaled armour stay intact across all views/LODs.
> Stature/feet: PASS. Heights 97% (219), 100% (24), 101% (213) and 103% (239) stay flush on stone with grounded shadows.
> Distinctness: PASS. All four separate cleanly at noon and night; no duplicates.
> Dark wuxia: PASS. Muted cloth, iron/leather separation and wet-rain response fit shuangjin-dark.png, field.webp and street.webp.
>
> Inherited/changes: Verdict stays PASS. Sharp beard edges, upper-right moustache speck and tight portrait hat crop are inherited on standing/24.png (+3% height clips 239's fixed-camera portrait crown). Unaided doubts resolved: b.png bottom is 239 LOD0-2 (clean); shared mesh follows DEC-176.
>
> Opened: R15 01, 02, a, b, c; standing/24.png; shuangjin-dark.png; field.webp; street.webp; assigned docs/code/data at 21c71e89 (VERSION 0.3.0, clean).

## R16 · Model 17

> FAIL on R16 model 17 variants (21c71e89a, VERSION 0.3.0, clean). IDs (01–07): 175, 78, 157, 166, 150, 182, 145, 303, 198, 163, 151, 176, 17, 128.
>
> Dyes/masks: PASS. Jacket, shirt/apron/trousers, sash/trim dye cleanly on Epic/Low, noon/night/rain, and 303 LOD0–2 with zero bleed.
> Hair: FAIL. a top/bottom-middle & c top-left (303, hair=2) and a top-left (145, hair=1) show undyed grey hair-bed under left brim (visible in 303 75° shoulder) and right temple; resident_wardrobe.py beds() omits 17 from its pale mixed-root branch. Affects hair 1/2 (175, 78, 150, 182, 145, 303, 163, 176); hair 3 passes. Fix: cover 17 brim/temple in beds().
> Skin weathering: PASS (-1..+2 preserves painted depth; eyes/lips clean).
> Wear: PASS (0–3 dusty shins, sun fade, rubbed waist/elbows read naturally).
> Carried items: FAIL. d right (303, 75° lens): resident_loads.py's cut exposes a flat untextured grey-beige plug/cap under the hamper rim (hand fruit/ropes kept; b top-right hides rim). Affects 150, 182, 145, 303, 198, 163, 128; full loads pass. Fix: drop 17 from resident_loads.MODELS/WITHOUT_LOAD or recess/weave-texture hamper interior.
> Stature/feet: PASS (97–103% grounded across extremes/LODs).
> Distinctness: PASS (14 distinct noon/night; 157/166 on 02 closest, separated by sash/apron values; DEC-176 allows shared face).
> Dark wuxia: PASS (matte palettes fit shuangjin-dark, field, street; 145 plum brightest yet grounded).
>
> Inherited (standing/17.png, unwaived): apron-left spike (01–07), Low-noon face shadow, warm night face light, flat teeth, stiff leaves. Uncertainty: un-sampled IDs lack portrait/load views.
> Unaided changes: above reclassified inherited (standing/17.png); b-bottom 3× resolved as passing LOD0–2 (capture_looks.py); height/chestnut/face confirmed (Looks.json, MurimResidentActor.cpp, DEC-176).
> Opened: 15 images (01–07, a–d, standing/17.png, shuangjin-dark.png, field.webp, street.webp) and required docs, specs, data, tools, C++, tests.

## R17 · Model 14

> FAIL on R17 model-14 variants (editor review, rev 21c71e89a clean, VERSION 0.3.0).
>
> Verdicts: dyes/masks PASS; hair FAIL; skin weathering PASS; wear PASS; carried items PASS; stature/feet PASS; distinctness PASS; Dark wuxia PASS.
>
> IDs: Control 14 (01-R1) matches standing/14.png. All 13 variants hold across Epic/Low noon/night, rain (c) and LOD0-2 (b), grounded at 97-103% height. Light loads (134, 291, 85, 218, 212, 89, 108) cleanly omit only hip pouch/tools, keeping cross-belt, lantern and brush (d); loaded rows (93, 50, 111, 225, 121, 91) keep them.
>
> Failures:
> 1. Hair/brows: Painted brows stay pale silver-grey on hair=1 (134/01-R2, 291/02-R2, 85/03-R1+a-L, 108/07-R1), hair=2 (50/04-R2, 225/06-R1+a-C, 121/06-R2) and bright on hair=3 (93/02-R1, 218/03-R2, 212/04-R1, 111/05-R1, 89/05-R2+a-R+c, 91/07-R2), visible in 75-deg shoulder views (a bottom, c) and 4.5m figures (01-07). Cause: r14.py cuts brow cards; resident_wardrobe.py beds() glazes brows weakly for modes 1-2, skipping 3. Fix: deepen model-14 brow glaze toward pigment across modes 1-3.
> 2. Hair/beard rim: Silver left-goatee fringe on 89 (a top-right, c top-left). Cause: beds() limits r14.HAIR fibre recolor to modes 1-2. Fix: extend r14.HAIR recolor to mode 3.
>
> Inherited/uncertainty/changes from unaided: Brush-goatee contact, bunched left cuff and unlit night lantern reclassified inherited (standing/14.png). Triple 89 on b bottom confirmed clean LOD0-2 (capture_looks.py). Pale coat-pleat sheen in d cleared of wear since 225 (wear=3) and 89 (wear=0, Looks.json) match; likely grazing sheen (no side control). Night light narrows 93/91 and 134/108 slightly.
>
> Opened: 15/15 readable images (R17 01-07, a-d; standing/14.png; shuangjin-dark.png; field.webp; street.webp); assigned docs, v0.4.0 specs (ART-048, AC-016-018, §9), DEC-169/176/180, Looks.json, wardrobe/load/capture tools, resident C++ and tests.

## R18 · Model 03

> FAIL on R18 (model 03; 21c71e89a, 0.3.0; ID 3 on 06 R1 matches standing/03.png).
>
> Verdicts (IDs 203, 257, 126, 253, 256, 40, 131, 165, 137, 226, 3, 255, 246, 254):
> Dyes/masks: PASS. Clean jacket, trouser, sash masks; zero bleed onto skin, cuffs, collar, apron, leather, metal, tools (Epic/Low).
> Hair: FAIL. All nine hair=1/2 IDs (257 01 R2; 126/253 02 R1/R2; 256 03 R1; 131/165 04 R1/R2; 137/226 05 R1/R2; 254 07 R2) keep undyed silver-grey eyebrows against black/chestnut hair and beards (a top/bottom left, center at 24°/75°; c top-left; Epic noon). Greying (40, 203, 246, 255), head hair, roots, beards pass. Fix: extend LOCK brow tint in resident_wardrobe.py from Model 19 to Model 3 (Mode 1/2).
> Skin weathering: PASS (-1..+2 natural, eyes/lips clear).
> Wear: PASS (0–3 subtle).
> Carried items: PASS (pegs/drift cut cleanly on 203, 257, 137, 226, 246, 254 across Epic/Low and b LOD0–2; kept on others; adze/roll/rivets intact on d).
> Stature/feet: PASS (97–103% planted).
> Distinctness: PASS (no duplicates; night warmth compresses blues, layer/sash/hair separate).
> Dark wuxia: PASS (matte muted dyes fit shuangjin-dark.png, field.webp, street.webp).
>
> Inherited/uncertainty: Headband rim, pale chin, left hand, adze grazing, and cool dark marks on lit left cheek at night (c top-left) match standing/03.png (unworsened, minor at 75°). Rain skin paleness (c bottom) lacks a rain control.
>
> Change from unaided: Still FAIL, but prior faults proved inherited (standing/03.png), intended (DEC-176/ART-048), or clean LOD0–2 (b bottom); actual fault is undyed silver brows (a, c, resident_wardrobe.py).
>
> Opened (15/15): 01–07, a–d, standing/03.png, shuangjin-dark.png, field.webp, street.webp, plus all assigned docs, Looks.json, scripts, resident C++, tests.

## R19 · Model 01

> PASS on R19 Model 01 variants (21c71e89, clean, VERSION 0.3.0; editor stills only).
>
> IDs 01–08: 154, 152; 88, 251; 1 (control), 59; 252, 173; 55, 159; 35, 44; 72, 147; 125; a (88/35/173), b (88/173 backs, 173 LOD0–2), c (173 night/rain).
> Dyes/masks: PASS. Tunic, trousers, sash, cuffs dye cleanly across Epic/Low, noon/night/rain, LOD0–2; Look 1 matches standing/01.png; skin, cap, yoke, ropes, crate, inner collar, patch, footwear untinted.
> Hair: PASS. 88 black, 35 chestnut, 173 greying render cleanly; greying is subtle at 75° under cap, clear at temples/nape.
> Skin weathering: PASS. 88 (-1) to 35/173 (+2) shift smoothly, keeping painted face depth.
> Wear: PASS. Kept (0), dusty shins (1: 251/72/147), faded shoulders (2: 55/173), rubbed waist/elbows (3: 152/252/159/35/44/125) read organically.
> Carried items: PASS. No cut on Model 01; yoke, ropes, grip, crate preserved across variants/LODs.
> Stature/feet: PASS. 97–103% scaling stays grounded on soles with clean shadows.
> Distinctness: PASS. All 15 separate at noon; warm lamp narrows 154/44 and 55/72 (mainly Low night), no obvious duplicates.
> Dark wuxia: PASS. Matte dark dyes and rain/night response match DEC-169, shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (on standing/01.png, DEC-180): cheek/chin mottling, thumb-rope pinch, mismatched sandal, pillar clipping background NPC. Uncertainties: editor-only (no motion/crowds); subtle distance greying.
> Change from unaided FAIL to PASS: b.png bottom trio is 173 LOD0–2 (capture_looks.py), proving LOD parity; fixed cut/gear and mottling/grip/pillar match DEC-176, ART-048, resident_loads.py, standing/01.png; cuffs follow trim (garment_masks.py).
> Opened: R19 01–08/a–c (11), standing/01.png, shuangjin-dark.png, field.webp, street.webp; assigned docs, Looks.json, looks.py, wardrobe/loads/capture scripts, Resident subsystem/actor, tests.

## R20 · Model 05

> PASS (R20 model 05 TeaFactor; rev 21c71e89a, clean, VERSION 0.3.0; editor surface review only, no packaged play or baseline promotion).
>
> IDs: 229, 52, 25, 135, 5 (original), 264, 119, 263, 62, 94, 80, 105, 244, 83, 183.
>
> Dyes/masks: PASS. Jacket, skirt/bodice/hose, facing/obi/piping separate cleanly; skin, hair, pin, collar, cuffs, caddy, lid, cords, shoes stay undyed; 5 matches standing/05.png.
> Hair: PASS. Black (25,135,263,80,105), chestnut (52,264,119,83,183), greying (229,62,94,244) hold clean roots, highlights, and LOD0-2 silver.
> Skin weathering: PASS. Subtle -2..+2 shift (83 to 244 in a) preserves painted depth, clean eyes/lips.
> Wear: PASS. Kept, shin dust (263), shoulder fade (229,119), arm rub (52,135,244) read cleanly.
> Carried items: PASS. Tin and cord net cut cleanly on 229,25,264,119,62,94,244,83 (08r2, b LOD0-2, c rain); preserved on 52,135,5,263,80,105,183; caddy/lid intact.
> Stature/feet: PASS. 97-103% scaling stays grounded with aligned sole contact on Epic and Low.
> Distinctness: PASS. All 15 separate clearly; 119/263 are closest at night yet distinct by value, hair, tin.
> Dark wuxia: PASS. Matte muted palettes fit shuangjin-dark.png and field/street targets; sheltered rain (c) stays dry and complete on Low.
>
> Inherited: Pale face vs browner forearm/hands indoors persists from standing/05.png (mildly stronger at -2 on 83 in portrait a, softer at +2 on 244), plus pose, boxy shoulder, stiff wrist, rear arm/smooth back/hidden hairpin, conical pleats, tin lean, dim Low exposure.
>
> Unaided changes: Reclassified pose, smooth back, hidden hairpin, Low dimness as inherited (standing/05.png); b bottom 3x confirmed clean LOD0-2 (capture_looks.py); corrected 94 (05r2) to clean light load (Looks.json, resident_loads.py); repeated face allowed (DEC-176).
>
> Opened (15/15 readable): 01.png-08.png, a.png, b.png, c.png, standing/05.png, shuangjin-dark.png, field.webp, street.webp; required docs, specs, data, code, tests verified.

## R21 · Model 19

> FAIL on R21 (model 19) variants (IDs 196, 19, 54, 26, 39, 69, 177, 32, 158, 192, 118, 109, 305, 220).
>
> Dyes/masks: PASS. Clean separation across all 13 variants (control 19 intact); no bleed onto skin, hair, leather, cap or tools.
> Hair: FAIL. On a.png (portraits and 75-deg shoulders: 69, 26, 109), c.png (night/rain: 69) and 01-07 noon rows, brows stay pale silver-grey above black (196, 39, 69), chestnut (26, 177, 118, 305) and greying (54, 32, 158, 192, 109, 220) hair/beards; hair=3 reads near-black at 4.5 m. Standing 19.png has matching silver brows/beard, confirming regression. resident_wardrobe.py skips Lock brow recolor (weak multipliers on 19; none on hair=3) and omits Model 19 brow-bed darkening in beds(). Fix: darken Model 19 brow bed and Lock brow cards to match hair 1/2/3; lift hair=3 silver slightly.
> Skin weathering: PASS (-1 to +2 natural; eyes/lips clean).
> Wear: PASS (kept, dust 305, fade 158/220, rub 196/26/69/32/192/118).
> Carried items: PASS. Light loads (196, 54, 69, 177, 158, 118, 220) cleanly drop belt roll/tools across Epic/Low, rain and LOD0-2, keeping jar/drill; full loads keep all gear.
> Stature/feet: PASS (97-103%, grounded soles).
> Distinctness: PASS (all 14 distinct; closest night pairs 177/220, 26/158, 196/109).
> Dark wuxia: PASS (matte muted dyes fit shuangjin-dark.png, field.webp, street.webp).
>
> Inherited/uncertainty: Drill-to-goatee overlap, grip and Low-noon shadow crush match 19.png (inherited). Faint belt-roll AO imprint on apron in d.png right is diagnostic-only.
> Changed from unaided: b.png bottom 3x repeat -> PASS (LOD0-2 of 69); Low-noon crush and drill/grip -> inherited via 19.png; overall PASS -> FAIL on introduced brow mismatch via 19.png and resident_wardrobe.py.
> Opened: 01-07.png, a-d.png, standing/19.png, shuangjin-dark.png, field.webp, street.webp (15/15 readable); rev 21c71e89a, VERSION 0.3.0, required docs/specs/code/tests.

## R22 · Model 16

> FAIL (R22 model 16 variants; rev 21c71e89a, VERSION 0.3.0; editor scope).
>
> IDs: 298, 297, 228, 301, 302, 221, 107, 67, 16, 90, 140, 123, 300, 188, 299.
> Dyes/masks: PASS. Control 16 (05 top) matches standing/16.png; 14 variants hold clean masks across Epic/Low, noon/night, rain, LOD0-2, no non-cloth bleed.
> Hair: FAIL. Chestnut (297 01 bot, 301 02 bot, 123 06 bot & a center, 188 07 bot) pairs reddish-chestnut hair with black brows, visible at 75 deg shoulder (a bot-center) and 24 deg portrait (a top-center); greying (298/221/107/300) keeps stark black brows. Cause: resident_wardrobe.py LOCK skips !brow on model 16. Fix: softly tint brow lane for hair=2 (mildly hair=3); deepen chestnut.
> Skin weathering: PASS (-1..+2 clean on 123/107/67).
> Wear: PASS (0: 16/90/123/299; 1 dust: 228/302/67/300/188; 2 sun: 298/301/221; 3 rub: 297/107/140).
> Carried items: PASS (no cut; sword, scabbard, belt, beads intact un-dyed across IDs/LODs).
> Stature/feet: PASS (97% 123/299 to 103% 228/67 grounded).
> Distinctness: PASS (15 distinct daylight palettes; slight night closeness on 67 04 bot vs 299 08 top).
> Dark wuxia: PASS (matte tones fit shuangjin-dark.png, field.webp, street.webp; 302 teal, 301 jade stay matte).
>
> Inherited/uncertainty/unaided changes:
> Hilt hover, rear scabbard, cheek mottling, mantle flare, night warmth, portrait crop, ear tangent match standing/16.png (inherited). b bottom 3x strip changed from suspected duplicate to clean LOD0-2 proof (capture_looks.py). c bot-left Epic rain face blowout vs Low fits inherited wet-skin glare (weather=+2 darkens diffuse skin, resident_wardrobe.py), unverified lacking standing rain control.
>
> Opened (none unreadable): 15 images (01-08, a-c, standing/16.png, shuangjin-dark.png, field.webp, street.webp) and assigned docs, specs, data, tools, runtime, tests.

## R23 · Model 02

> PASS on R23 (model 02 variants, editor appearance scope; no packaged play or baseline promotion).
>
> IDs 2 (control), 45, 87, 231:
> - Dyes/masks: PASS. Smock, trousers, sash dye cleanly across Epic/Low noon, night, rain, backs, LODs; no bleed; ID 2 matches control.
> - Hair: PASS. Black (45), chestnut (87), greying (231) keep strands, roots, and rear ponytails clean (a, b, c).
> - Skin weathering: PASS. +1 (87), +2 (45, 231) preserve painted depth, eyes, lips in noon/night.
> - Wear: PASS. Kept (87), sun-faded upper cloth (45), rubbed waist/elbows (231) read naturally without back banding.
> - Carried items: PASS. Fid/strap intact on 2/45, cleanly cut (mesh/shadow) on 87/231 across a/d/b LODs; coil kept on all.
> - Stature/feet: PASS. 97% (87), 100% (2, 231), 102% (45) read clearly on a/b; soles grounded across presets and rain.
> - Distinctness: PASS. All four palettes, hair, heights, loads separate cleanly at 4.5 m; no duplicates.
> - Dark wuxia: PASS. Matte muted dyes and wet/night response fit DEC-169, shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Viewer-right jaw/strap gap, mild viewer-left gaze asymmetry, close straw-coil overlap match standing/02.png equally (inherited, no regression). No right-ear pale wedge appears on available views (no close right-profile exists); wear 1 and negative weathering unused on model 02.
>
> Change from unaided: FAIL revised to PASS via standing/02.png (inherited faults) and capture_looks.py/resident_loads.py (b.png bottom is a clean 3-LOD check; 45 keeps its fid strap).
>
> Opened: Rev 21c71e89a (clean, VERSION 0.3.0); 10 images (R23 01, 02, a–d; standing/02; shuangjin-dark; field.webp; street.webp); assigned docs, v0.4.0 specs, Looks.json, wardrobe/load/capture scripts, resident actor/subsystem, tests.

## R24 · Model 10

> FAIL on R24 model 10 variants (editor-only; rev 21c71e89a, VERSION 0.3.0).
>
> Dyes/masks: PASS. Original 10 (02.png R2) matches standing/10.png; all 13 variants (283/281/75/199/57/66/284/68/232/280/115/79/282) keep clean masks, weave, collars, props.
> Hair: PASS. Black (283/199/57/68/280/79), chestnut (281/66/115/282), greying (75/284/232) match roots cleanly.
> Skin weathering: PASS. Natural -2 (79) to +2 (75/281); face depth, eyes, lips intact.
> Wear: PASS. Restrained dust (283/281), sun fade (75), rub (66).
> Carried items: FAIL. Brush, seal, tally, full manifests (283/281/75/10/57/284/232/79) stay intact, and light-load cuts (199/66/68/280/115/282) remove geometry cleanly, but expose a dark rectangular baked-AO stain on the lower-left vest below the sash: clear on d.png right (115), player-visible on 07.png R2 (282), 06.png R1 (280), c.png top-right (115), fainter on 03-05.png R1 (199/66/68). Fix: lift under-manifest Body AO/albedo when Carry=1 in resident_wardrobe.py, or keep carry=0 on model 10.
> Stature/feet: PASS. 97-103% heights stay grounded with sole shadows across IDs/LODs.
> Distinctness: FAIL. 03.png R2 (57, night cols 2/4; upper body cols 1/3) reads near-duplicate of 10 (02.png R2: dark blue-teal vest, tan sleeves, maroon sash, black hair, full load). Fix: shift 57's vest/sash/hair/load and add looks.py night contrast for model 10 vs originals (watch 283 01.png R1 vs 199 03.png R1 at night).
> Dark wuxia: PASS. Matte muted palettes fit shuangjin-dark.png, field.webp, street.webp, DEC-169 (115 runs dark in Low rain).
>
> Inherited/changes/uncertainties: Rear hairpin absence (b.png top), brush grip, jagged bangs (a/c/d.png) match standing/10.png (reclassified inherited). Shared face/cut allowed (DEC-176); b.png bottom is 115 LOD0-2 (silhouette holds, backlit cloth obscured); c.png blank slot is padding.
>
> Opened all 15 images (01-07, a-d, standing/10.png, shuangjin-dark.png, field.webp, street.webp), required guides/specs (DEC-169/176/180, ART-048, AC-016-018, §9), Looks.json, scripts, runtime, tests.
