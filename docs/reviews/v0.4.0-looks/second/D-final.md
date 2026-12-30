# Comparison · Designer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## D01 · Model 07

> FAIL on Model 07 (D01) variants (21c71e89, VERSION 0.3.0).
>
> Dyes/masks: PASS. All 14 IDs (164, 270, 247, 43, 180, 171, 227, 162, 7 control, 272, 38, 271, 202, 273) cleanly separate dress, apron/trousers, trim; skin, dyed hands, cap, skeins, shoes protected; c.png rain dry indoors.
> Hair: PASS. Black, chestnut, greying (a.png 247/38/272 and cast) read cleanly.
> Skin weathering: PASS. -1..+2 preserves freckles, eyes, lips, depth.
> Wear: PASS. Kept, dust, sun fade, rub read naturally.
> Carried items: PASS. 38 cuts paddles/lashing cleanly across LOD0-2 (b.png, d.png), keeping yoke/skeins; 272 keeps full load.
> Stature/feet: PASS. 97-103% heights stay planted with scaled sole shadows.
> Distinctness: FAIL. On 02.png, R1 (247) and R2 (43) are near-duplicates across robe, apron/trousers, collar/sash, collapsing in Epic night and Low noon/night: rust mains (593025/794847), identical tan trim (92856c), black hair, dark bottoms (45564b/323b4e; night_main 11.6, night_trim 0.0). Other 12 IDs separate cleanly. Fix: in look_outfits.py/Looks.json change 43 or 247 main or layer lightness, trim, hair; check dark-layer night contrast in looks.py.
> Dark wuxia: PASS. Matte palettes match shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Single-rope rack, stiff cloth tips, ID 7 apron stains, sleeve stitches, portrait bun crop match standing/07.png (DEC-180). Rear cuts on 270/247/171/227/202/273 unpictured (shared shader verified on 38/tests); greying subtle at 4.5m.
>
> Unaided changes: Cleared b.png 3x repeat (LOD0-2 of 38, capture_looks.py), 38 paddle cut/height (resident_loads.py, 97-103% scale), d.png bun crop (fixed load camera), inherited traits; upheld 247/43 duplicate via Looks.json/looks.py.
>
> Opened: all 15 images readable (D01 01-07, a-d; standing/07.png; shuangjin-dark.png; field.webp; street.webp) plus repo docs, specs, data, code, tests.

## D02 · Model 18

> FAIL on D02 variants (model 18 Weaver; rev 21c71e89a, VERSION 0.3.0; editor surface review).
>
> Dyes/masks: FAIL. Across all 14 IDs (112, 18, 160, 201, 205, 189, 184, 304, 144, 169, 174, 179, 153, 197), masks keep skin, hair, patch, shoes, shuttle, and kit clean, preserving control 18 (01B). On a (24°/75° viewer-left inner collar on 201, 197, 160), jagged mismatched seam appears (absent on standing/18.png): r18.py paint runs after WARDROBE.body() in materials.py, overwriting sawtooth W.x with fixed taupe-grey. Fix: run r18.py EDGE before WARDROBE.body() or dye it by Trim; rebuild M_SJ2_Body.
> Hair: PASS (1 black, 2 chestnut, 3 greying; matched roots).
> Skin weathering: PASS (-1..+2 subtle, depth kept; no -2 Weaver row).
> Wear: PASS (0–3 kept, dust 304, fade, rub clean).
> Carried items: PASS (kit/loop/shadow cleanly cut on light loads 201, 189, 304, 144, 169, 174, 197 in d, b backs/LOD0–2, c rain, Epic/Low; shuttle/thread kept on all 14).
> Stature/feet: PASS (97–103% grounded, Epic/Low).
> Distinctness: FAIL. 144 (05T) and 174 (06T) read near-identical at night (Epic/Low: chestnut, light load, olive top, near-black skirt, beige trim); 184 (04T) and 153 (07T) converge at night. Fix: separate 144/174 (and 184/153 trim/hair) in look_outfits.py; extend looks.py night checks.
> Dark wuxia: PASS (matte cloth fits shuangjin-dark.png, field/street; 304 [04B] low-contrast on stone).
>
> Inherited (standing/18.png, DEC-180): finger-thread gap, boxy shoulders, comb/ear, pouch-sash contact.
> Unaided changes: b bottom is LOD0–2 (capture_looks.py); d bun crop is waist camera; 01B apron is control 18 (garment_masks.py); shared face permitted (DEC-176); a collar confirmed regression; 144/174 night duplicate added.
> Opened: 01–07.png, a–d.png, standing/18.png, shuangjin-dark.png, field.webp, street.webp, assigned docs/code/tests.

## D03 · Model 04

> FAIL on D03 model 04 variants (rev 21c71e89a, VERSION 0.3.0, clean tree; distinctness).
>
> IDs: 65, 224, 260, 34, 262, 4 (control), 33, 185, 104, 77, 258, 261, 259, 120.
> Dyes/masks: PASS. Clean Epic/Low noon/night/rain masks; zero bleed on skin, eyes, hair, cowl, boots, metal or dispatch; ID 4 matches control.
> Hair: PASS. Black, chestnut (33, 185, 77, 259) and greying (262, 258) keep strands, roots, sheen; greying subtle at 4.5m.
> Skin weathering: PASS. Natural -2..+2 range (a.png); 104 (-2) slightly pale in c.png Epic rain.
> Wear: PASS. Kept, dust, sun-fade and rub (261) stay subtle.
> Carried items: PASS. All 7 light loads cleanly omit knife/hangers without shadow/LOD0-2 ghosts (b.png, d.png), keeping dispatch; all 7 full loads keep knife.
> Stature/feet: PASS. 97%-103% heights stay grounded.
> Distinctness: FAIL. 104 (05.png top) and 258 (06.png top) read near-twin in daylight (a.png bottom-left/right, b.png top) and collapse at Epic/Low night on tunic/hood/trousers (5a2e38 vs 593025, night CIE76 3.8; shader rolloff compresses 808b90 toward 415660). Secondary night closeness: 224 (01.png bot) vs 259 (07.png top). Fix: shift 258/104 main/layer apart and enforce model 04 night contrast in looks.py.
> Dark wuxia: PASS. Matte palettes match shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (equal on standing/04.png): violet mark on wearer's-right/viewer's-left cheek (persists, intent unresolved), stepped hairline, waxy rear-skirt folds, hood pinch.
> Unaided changes: retracted b.png repeat (104 LOD0-2, capture_looks.py), 03.png bot monochrome (control 4), boots/knife (ART-048, resident_loads.py); moved hairline, cheek mark, skirt to inherited (standing/04.png).
> Opened (15/15): D03 01.png-07.png, a.png-d.png; standing/04.png, shuangjin-dark.png, field.webp, street.webp.

## D04 · Model 02

> PASS on D04 model 02 variants (87, 45, 231; control 2 matches standing/02.png at 01.png R2).
>
> Dyes/masks: PASS. 87 (madder/stone/ink), 45 (teal/iron/sand), 231 (lichen/umber/seal) dye smock, trousers, sash cleanly; skin, hair, hat, cape, coil, cuffs, leather, fid stay protected on Epic/Low, noon/night/rain, LODs.
> Hair: PASS. 45 black, 87 chestnut, 231 greying match roots/strands cleanly; silver holds across LODs/night.
> Skin weathering: PASS. 87 (+1), 45/231 (+2) warm skin subtly, keeping painted depth, eyes, lips (negative unused).
> Wear: PASS. 87 kept, 45 subtle fade, 231 side-waist/elbow rub, no back stripe (dust unused).
> Carried items: PASS. 2/45 keep fid, strap, coil; 87/231 cleanly omit fid/strap in mesh/shadow across LODs (d.png, b.png), keeping coil.
> Stature/feet: PASS. 87 (97%), 2/231 (100%), 45 (102%) scale cleanly, soles grounded.
> Distinctness: PASS. All four separate clearly by day; 2/231 narrow at 4.5 m night yet differ in smock value, sash hue, hair, fid.
> Dark wuxia: PASS. Matte palettes and damp rain darkening (c.png) fit shuangjin-dark.png and PBZ field/street light; 45 teal stays matte/grounded.
>
> Inherited/uncertainty: Chin-strap gap, hat weave, smile, ponytail touch, straw/coil overlap, warm night face bounce match standing/02.png (DEC-180). Right-ear pale wedge unverified without side profile; no front regression.
>
> Change from unaided: FAIL to PASS. standing/02.png and capture_looks.py confirm chin-strap/coil are inherited, b.png bottom trio is clean LOD0-2 parity (231), a.png head shifts are height scaling, c.png rain darkens vs 02.png R2.
>
> Opened: 10 images (D04 01/02/a-d.png; standing/02.png; shuangjin-dark.png; field.webp; street.webp); rev 21c71e89a, VERSION 0.3.0, shared/character/v0.4.0 docs, Looks.json, looks/wardrobe/loads/capture scripts, resident actor/subsystem, tests.

## D05 · Model 22

> FAIL on D05 variants (model 22: 242, 243, 248; control 22 matches standing/22.png).
>
> Dyes/masks: PASS. Clean masks on 242 (slate/clove/fawn), 243 (cedar/oat/oak), 248 (pine/pearl/seal), 22; no bleed onto skin, eyes, metal, boots.
> Hair: FAIL. 242 (greying), 248 (black) pass. 243 (chestnut) shows a pale jagged forehead hairline halo in a.png col 2 and c.png top-left/top-right (silver roots miss resident_wardrobe.py beds() forehead coverage), plus dark-brow contrast. Fix: extend model 22 mixed-root recoloring in beds() to the forehead hairline and harmonize brows.
> Skin weathering: PASS. Subtle -1 (242), +1 (243/248) keep painted depth.
> Wear: PASS. 242 kept, 243 shin dust, 248 shoulder fade; LOD0-2 hold (b.png bottom).
> Carried items: FAIL. Bell/cord kept on all; full load kept on 242/22/248. On 243 (carry=1), incense case/sticks/cap clear in 01.png row 2, b.png, c.png, yet d.png right (1.8m left hip) still shows their dark silhouette/remnant. Fix: fix M_SJ2_Tile mask/shadow or resident_loads.py in load view, recapture d.png.
> Stature/feet: PASS. 242 (103%), 243 (97%), 22/248 (100%) grounded cleanly.
> Distinctness: PASS. All four separate noon/night, Epic/Low (DEC-176 allows face reuse).
> Dark wuxia: PASS. Matte palettes fit DEC-169, shuangjin-dark.png, field.webp, street.webp; 243 stays dry indoors (c.png bottom).
>
> Inherited/uncertainty: Night wall shadow still omits crown/pin on 22 and all variants (01/02/c.png, r22.py). Crown gloss, portrait crop, rear dimness match standing/22.png. Exact cause of d.png right's remnant is uncertain.
>
> Unaided changes: Crown gloss/crop and rear dimness inherited (standing/22.png); b.png bottom is LOD0-2, c.png bottom Epic/Low rain (capture_looks.py); 242 lantern shift stays distinct (looks.py); 01.png row 2 cut is carry=1, isolating d.png right.
>
> Opened: 10/10 images readable (D05 01, 02, a-d; standing/22.png; shuangjin-dark.png; field.webp; street.webp); rev 21c71e89a, VERSION 0.3.0, assigned docs, specs, data, shaders, runtime, tests, capture_looks.py.

## D06 · Model 10

> FAIL on D06 variants (model 10 Scribe, rev 21c71e89a, VERSION 0.3.0).
>
> Dyes/masks: PASS. All 13 variants (283, 281, 75, 199, 57, 66, 284, 68, 232, 280, 115, 79, 282) cleanly dye vest/layer/trim without skin, collar, shoe or prop bleed; control 10 preserved.
> Hair: PASS. Black, chestnut, greying keep strands, roots, highlights (a, b, c).
> Skin weathering: PASS. Natural -2..+2 range on face/hands (a); painted depth and eyes/lips clean.
> Wear: PASS. Kept (0), dusty shins (283, 281), faded shoulders (75) and rubbed waist/elbows (66) read subtly.
> Carried items: FAIL. Manifest cut is clean across LOD0-2, keeping brush, seal and tally, but exposes a dark rectangular baked-AO ghost on the left-hip vest flap below the waist cord: clear in d right (115), visible at 4.5 m on 07B (282), 06T (280), 04T (66), affecting all six light loads (199, 66, 68, 280, 115, 282). Fix: lift vest D/ORM AO there when Carry=1 in resident_wardrobe.py, or keep manifest.
> Stature/feet: PASS. 97-103% heights stay grounded with scaled sole contact.
> Distinctness: PASS. All 14 distinct (283/199, 284/115 narrow at night yet stay separable).
> Dark wuxia: PASS. Matte dyes fit shuangjin-dark, field, street; 115 stays dry in rain (c), tight in backlight/Low rain.
>
> Inherited/uncertainty: Brush grip/loop, collar band, bun crop match standing/10.png (DEC-180). Close d covers 79/115 only; editor stills only.
> Changes from unaided: Dropped repetition (DEC-176), b-bottom repeat (115 LOD0-2), brush/bun (standing/10.png), dark-crush fail (watchpoint vs shuangjin-dark); upheld AO ghost (resident_loads.py).
> Opened: 15 images (01-07, a-d, standing/10.png, shuangjin-dark.png, field.webp, street.webp) plus required docs, code, Looks.json, tests; none missing/unreadable.

## D07 · Model 12

> PASS on D07 (model 12 Broker; rev 21c71e89a, v0.3.0; DEC-169/176/180, ART-048, AC-016-018, editor scope).
>
> Dyes/masks: PASS. Control 12 (03r1) matches standing/12.png. All 14 variants (287, 46, 289, 56, 58, 191, 170, 60, 210, 288, 98, 124, 133, 42) keep dyes off skin, hair, gold trim, inner collar, abacus, shoes across Epic/Low noon/night, rain (c, sheltered) and LOD0-2 (b).
> Hair: PASS. Black, chestnut, greying keep clean roots, strands, highlights (a, b, c).
> Skin weathering: PASS. -2 to +1 keeps painted depth, no eye/lip bleed (a, c).
> Wear: PASS. Dusty hem (287), sun-faded shoulders (191), elbow/waist rub (46, 60, 210) read naturally; rest kept.
> Carried items: PASS. Right-hip book/tally omit cleanly on 98 (08r2, b LOD0-2); abacus kept on all light (46, 191, 60, 210, 288, 98, 133) and full IDs.
> Stature/feet: PASS. 97-103% scale keeps soles grounded and contact shadows aligned.
> Distinctness: PASS. No obvious duplicates; 60/210 (05) is tightest (shared trim) yet separates via sage vs forest green and black vs greying hair.
> Dark wuxia: PASS. Matte palettes fit shuangjin-dark.png, field.webp, street.webp; 170 (04r2) is liveliest yet within merchant silk.
>
> Inherited/uncertainty: Stiff right sleeve, chunky hairpin, Low dimness, warm-lamp shift, tight bun crop match standing/12.png. Non-98 light-load cuts are sleeve-occluded in front views (shared Carry=1 shader).
>
> Changed from unaided FAIL: standing/12.png, Looks.json, resident_loads.py, capture_looks.py explain 98's hip cut, 103% framing in fixed hip/portrait cameras, inherited pose/lighting and b's LOD0-2 parity.
>
> Opened (15 readable images): D07 01-08, a-c; standing/12.png; shuangjin-dark.png; field.webp; street.webp; plus assigned docs, Looks.json, scripts, Resident C++, tests.

## D08 · Model 01

> PASS on D08 (model 01 Porter variants; rev 21c71e89a, clean, VERSION 0.3.0; editor-only).
>
> Dyes/masks: PASS. ID 1 (03r1) matches standing control. Variants 154, 152, 88, 251, 59, 252, 173, 55, 159, 35, 44, 72, 147, 125 separate main, layer, trim (sash/cuffs) across Epic/Low, day/night/rain, LOD0-2; no bleed onto skin, hair, kerchief, collar, pads, rope, patch, wraps, shoes, crate.
> Hair: PASS. 88 black, 35 chestnut, 173 greying read cleanly at temples/nape (a-c), no shimmer.
> Skin weathering: PASS. -1 (88) to +2 (35, 173) shift exposed skin naturally; face depth, eyes, lips stay intact.
> Wear: PASS. Kept (154/88/59), dust (251/72/147), fade (173/55), rub (152/252/159/35/44/125) read subtly, no seams.
> Carried items: PASS (preserved). Carry=0 on all 15; crate, ropes, pads match control front, back (b), LOD0-2.
> Stature/feet: PASS. 97-103% heights (88/251 to 173/44) stay grounded on Epic/Low.
> Distinctness: PASS. All 15 separate clearly by day and night (closest: 55/72 under lamp; 252/125 share grey pants, differ in trim value and day hue).
> Dark wuxia: PASS. Matte dyes, restrained wear, dark-on-wet-stone rain contrast (c) fit shuangjin-dark.png (DEC-169), street.webp, field.webp.
>
> Inherited (equal on standing/01.png, separate): right hand clips chest rope; smooth pads; mismatched shoes.
> Uncertainties: close/back/rain/LOD views cover 88/35/173 only; kerchief hides most hair at 4.5 m.
>
> Change from unaided (FAIL to PASS): standing/01.png shows rope clip/smooth pads are inherited; b.png bottom is 173 LOD0-2 (parity, not duplicate); Looks.json/resident_wardrobe.py confirm 35 chestnut hair; c.png darkens wet cloth vs 04r2.
>
> Opened (15/15 images, 0 unreadable): D08 01-08, a-c; standing/01.png; shuangjin-dark.png; field.webp; street.webp; assigned docs, specs, Looks.json, scripts, runtime, tests.

## D09 · Model 16

> PASS on D09 (model 16, Escort) variants, rev 21c71e89 (VERSION 0.3.0, clean). Control 16 (05 r1) matches standing/16.png; all 14 variants (298, 297, 228, 301, 302, 221, 107, 67, 90, 140, 123, 300, 188, 299) pass Epic/Low noon/night and extras.
>
> Dyes/masks: PASS. Clean main/layer/trim separation and kept neckband on all 14; zero bleed onto skin, hair, leather, metal, or sword.
> Hair: PASS. Black, chestnut, and greying keep strands, highlights, and roots (a, b); dark brows on chestnut (123, a) follow shader design, fine at play distance.
> Skin weathering: PASS. Smooth -1 (123) to +2 (67) range keeps painted depth, eyes, and lips (a vs control).
> Wear: PASS. Kept, dust, shoulder fade, rub, and rain wetness (67, c) read matte.
> Carried items: PASS. No cut (carry=0); sword, hilt, tassel, scabbard intact across all 15, backs, and LOD0-2 (b).
> Stature/feet: PASS. 97-103% span reads cleanly (123 vs 67, b); soles grounded.
> Distinctness: PASS. All 15 clear in daylight; 301 (02 r2) and 90 (05 r2) narrow at night but differ in daylight hue, hair, and fade.
> Dark wuxia: PASS. Matte dark-midtone cloth fits shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (equal on standing/16.png): hovering left fingers, warm night skin/cloth shift, cropped 24 deg topknots, mild capelet faceting, rear hem notch.
> Uncertainty: extras sample 67/123/107; editor surfaces only.
> Changes from unaided: b bottom repeat confirmed clean LOD0-2 of 67 (capture_looks.py); hand, night shift, crop, faceting now inherited (standing/16.png); face reuse permitted (DEC-176).
> Opened: 01-08.png, a/b/c.png, standing/16.png, shuangjin-dark.png, field.webp, street.webp (15 images) plus assigned docs, specs, Looks.json, shaders, actors, tests.

## D10 · Model 15

> FAIL on Model 15 variants (D10, rev 21c71e89a clean, VERSION 0.3.0).
>
> Dyes/masks: FAIL. Body linen (CLS.R=158/255≈0.62) enters resident_wardrobe.py body() unnormalized, dyeing upper coat/collar ~62% vs 100% on Tile skirt (Reference 0.035 vs 0.045). All 13 split at the sash: severe khaki-taupe bodice on 139 (01-bot), 295 (02-bot), 293 (03-bot), 292 (05-bot), 200 (06-top), 122 (05-top, b-top-left); milder on 204 (01-top), 294 (02-top), 132 (04-top), 97 (04-bot, b-top-right), 70 (06-bot), 296 (07-top), 82 (07-bot). Exclusions/trousers/sash/shirt pass. Fix: threshold linen coverage to 1.0 in body(), align Reference.
> Hair: PASS (black/chestnut/greying, roots, sheen hold on a/b/c; control 15 matches).
> Skin weathering: PASS (-1..+2 clean; no seams/eye-lip tint).
> Wear: PASS (dust/fade/rub clean; wear=2 compounds bodice washout on 204/82).
> Carried items: PASS (no cut; staff/tassels preserved across all 14 IDs/LODs).
> Stature/feet: PASS (97–103% planted cleanly).
> Distinctness: FAIL. Long coat hides layer; looks.py skips contrasts_at_night on 15. Night cols 2/4 collapse 204 (01-top) with 97 (04-bot) (lantern ΔE 8.6/12.5) and 70 (06-bot) with 296 (07-top) (ΔE 10.4/13.7; 82 close); bodice bleed flattens 139/295/293. Fix: apply contrasts_at_night to 15, separate 204/97 and 70/296.
> Dark wuxia: PASS (matte palettes, rain/night fit DEC-169 and PBZ targets; bodice split is dye bug).
>
> Inherited (standing/15.png, 03-top 15): stumpy front left arm, staff over shoulder, mottled cheeks, gaunt neck, hairline edge, fixed red wraps/ribbon/patch.
> Unaided changes: DEC-176 allows reuse; standing/15.png shows arm/face/hairline inherited; Looks.json/capture_looks.py explain a heights, b LOD0–2; shader trace proves linen dye bug. Editor scope only; play/crowds untested.
> Opened: D10 01–07, a, b, c; standing/15.png; shuangjin-dark.png; field.webp; street.webp; all listed docs/specs/data/tools/C++/tests.

## D11 · Model 20

> FAIL — D11 model 20 variants (rev 21c71e89a, VERSION 0.3.0).
>
> Dyes/masks: PASS. Clean shirt/trouser/sash masks on all 13 variants; cuffs, leather vest, headband, skin, wraps, sandals dye-free; ID 20 (06 R1) matches standing/20.png.
> Hair: PASS. Black (73), chestnut (103), greying (306) strands/nape read cleanly (a, b); minor jet-black brows on 306 (!brow skip, a top-right, slight at 75°).
> Skin weathering: PASS. -1 (103) to +2 (306) subtly shifts exposed skin (a), keeping face depth.
> Wear: PASS. Kept (61, 103, 20), dust (130, 249, 306), fade (146, 195, 245), rub (73, 53, 223, 138, 168), rain (c) read cleanly.
> Carried items: PASS. No cut (carry=0); keg, rope, dipper intact across all 14 IDs, backs (b), rain (c), LOD0-2 (b).
> Stature/feet: PASS. 97-103% (306/138 to 73/195) grounded cleanly on Epic/Low/LOD0-2.
> Distinctness: FAIL. At night (cols 2, 4 Epic/Low), 195 (05 R1: MOSS/WINE/IRON) and 245 (07 R1: LICHEN/RAISIN/INK) collapse across shirt/sash/trousers (lantern CIE76 9.4/8.1/6.6); 130 (01 R1: INK/BARK/FLAX) merges with 138 (06 R2: COAL/RAISIN/REED; 6.3/7.0/13.9). IDs 73, 61, 249, 53, 146, 223, 103, 306, 20, 168 separate adequately. Fix: re-dye 245 off green/dark-sash/plum and shift 138 value/trim in look_outfits.py; enforce model 20 night contrast in looks.py.
> Dark wuxia: PASS. Matte dark/midtone dyes fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Fixed vest/headband, warm night skin, rope-finger contact match standing/20.png (DEC-180); shared face allowed (DEC-176). Editor stills only; weather -2 unused; rain/LODs only on 73.
>
> Unaided changes: Retracted b.png duplicates (LOD0-2, capture_looks.py), fixed vest/headband (ART-048/garment_masks.py), night skin/rope contact (standing/20.png), face-age (DEC-176); narrowed FAIL to night distinctness.
>
> Opened (14/14): 01-07.png, a-c.png, standing/20.png, shuangjin-dark.png, field.webp, street.webp.

## D12 · Model 09

> PASS on D12 Model 09 variants (editor appearance; rev 21c71e89a, VERSION 0.3.0, clean).
> IDs (01-07): 48, 279, 194, 275, 9 (control), 129, 71, 276, 100, 278, 148, 167, 31, 277.
>
> Dyes/masks: PASS. Coat, trousers, trim dye cleanly on all 13 variants (9 matches control); cuffs, collar, cap, skin, hair, leather, boots, scales stay unbled across Epic/Low, rain, LOD0-2. Diagnostic: tiny oxblood belt sliver at rear waist on 71 (d.png right), unseen in player views.
> Hair: PASS. Black (279,194,100,167,31,277), chestnut (71,276,278,148), greying (48,275,129) keep depth, roots, silver; dark brows on 129 read natural.
> Skin weathering: PASS. Clean -2..+2 face/hand shift (100 to 71), keeping depth.
> Wear: PASS. Kept, dust (275,71,278), sun-fade (129,167), rub (148) stay subtle.
> Carried items: PASS. Light loads (194,71,278,148,167,31,277) cleanly omit case, rings, strap without shadow ghosts on Epic/Low, LOD0-2 (b/d.png), keeping belt/scales; full loads match control.
> Stature/feet: PASS. 97-103% scaling keeps soles planted, shadows aligned.
> Distinctness: PASS. No duplicates; 275/148 sit closest at night, separated by load, beard, noon hue.
> Dark wuxia: PASS. Matte dyes, legible cuffs, dry indoor rain (71, c.png) match DEC-169, PBZ refs.
>
> Inherited (equal on standing/09.png): lit left-shoulder ragged dark night patches persist on control/variants (c.png, 01-07 col 2); strap-sash overlap, vent seam, rough collar, armpit fold, scale-rack overlap, dim Low-noon. Uncertainty: 148 rub front-only; packaged play/crowds excluded.
> Change from unaided FAIL: standing/09.png proved faults inherited; capture_looks.py/Looks.json clarified b.png bottom is 71 LOD0-2, top is 98%/103% height, 277 hair black.
> Opened: 15/15 images (01-07, a-d, standing/09.png, shuangjin-dark.png, field.webp, street.webp) and required docs, specs, data, code, tests (40 Python pass).

## D13 · Model 14

> FAIL on D13 variants (model 14, rev 21c71e89, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: PASS. Control 14 matches standing/14; variants 134, 93, 291, 85, 218, 212, 50, 111, 89, 225, 121, 108, 91 dye coat, apron/trousers, and sash/wraps cleanly with zero bleed.
> Hair: FAIL. Pale frosted-grey eyebrows clash on black (134 01-bot, 291 02-bot, 85 03-top/a-left, 108 07-top), chestnut (50 04-bot, 225 06-top/a-mid, 121 06-bot), and greying (93 02-top, 218 03-bot, 212 04-top, 111 05-top, 89 05-bot/a-right/c-top, 91 07-bot) in 75-deg player and 24-deg views. Greying 89 (a-top-right, c-top-left) also shows untinted silver beard-bed rims. Fix resident_wardrobe.py beds() model 14: widen/darken brow glaze for hair 1-3 and include Mode 3 in r14.HAIR beard bed.
> Skin weathering: PASS (-2..+2 natural from 89 to 225 on a; eyes/lips clean).
> Wear: PASS (kept 14/134/85/218/212/50/89/121; dust 291; sun-fade 111; rub 93/225/108/91).
> Carried items: PASS. Light loads (134, 291, 85, 218, 212, 89, 108) cleanly omit pouch/contents on Epic/Low and LOD0-2 (b-bot, d-right), keeping cross-belt, lantern, brush; remaining 7 keep pouch.
> Stature/feet: PASS (97-103% grounded across all 14).
> Distinctness: PASS (no duplicates; 50/225 closest at night, apron separates).
> Dark wuxia: PASS (matte muted dyes and cuff contrast fit DEC-169 and PBZ targets; 89 plum near chroma edge).
>
> Inherited/uncertainty: Hairline, left cuff, rear fence, unlit lantern, and d-left pouch/sash contact match standing/14. d rear-skirt fold streaks match on wear 0 and 3 (no side control); mild Epic/Low wet-hair shift on c-bot (89).
>
> Changed from unaided: Shared mesh/pose allowed (DEC-176); b-bot is 89 LOD0-2 (capture_looks.py); standing faults separated (standing/14); hair defect traced (resident_wardrobe.py).
>
> Opened: 15 readable images (01-07, a-d, standing/14, shuangjin-dark, field.webp, street.webp) and required docs/specs/code/tests.

## D14 · Model 06

> PASS on D14 variants (model 06: 265, 30, 267, 266, 172, 6, 190, 74, 84, 149, 235, 269, 193, 268); editor check only.
>
> Dyes/masks: PASS. ID 6 matches control; 13 variants dye smock, trousers, collar, sash, ties cleanly across Epic/Low noon/night/rain, zero bleed onto skin, hat, rope, cloth, shoes, Leather apron.
> Hair: PASS. Black (74), chestnut (84), greying (172) read cleanly in a/b.
> Skin weathering: PASS. Subtle shift across 84 (-1), 172 (+1), 74 (+2) in a; eyes, lips, depth preserved.
> Wear: PASS. Kept (6, 149, 193), dust (267, 266), fade (265, 30, 190, 268), rub (172, 74, 84, 235, 269) read naturally.
> Carried items: PASS. No cut on 06; creel, fish, rope/toggle, cloth intact across all IDs and b LOD0-2.
> Stature/feet: PASS. 97-103% heights vary (172 vs 74 in b) with planted soles.
> Distinctness: PASS. All 14 separate in daylight; minor 2850K night convergence (6/149, 30/268) acceptable.
> Dark wuxia: PASS. Matte muted palettes and c rain cloth fit DEC-169, shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Low brim crush (darker on 74 rain), night warming, glossy night skin, patchy mustache, stiff grip, ID 6 shin haze match standing/06.png (DEC-180). Only 74/84/172 have portraits and 74 rain/LODs; rest inferred via shared shaders.
>
> Unaided change: FAIL to PASS. b bottom is 74 LOD0-2; 03 R2 is control 6; fixed apron/props/face fit ART-048/DEC-176/costume.json; lighting/face/grip faults inherited.
>
> Opened: all 14 images (D14 01-07, a-c; standing/06.png; shuangjin-dark.png; field.webp; street.webp) readable; rev 21c71e89, VERSION 0.3.0, listed docs/specs, Looks.json, scripts, actor/subsystem, tests.

## D15 · Model 11

> FAIL on D15 variants (model 11, 21c71e89a clean, VERSION 0.3.0, editor-only).
>
> IDs: 49, 286, 161, 11 (control), 92, 47, 237, 234, 143, 76, 285, 156, 241, 216.
> Dyes/masks: PASS. Clean on Epic/Low, noon/night, rain (c), LOD0-2 (b); zero bleed onto skin, hair, cap, leather, collar, metal, sword, boots.
> Hair: PASS. 216 black, 234 chestnut (clear in a), 161 greying (very faint charcoal under cap; slight distance uncertainty).
> Skin weathering: PASS. Natural shift (234 -1 vs 216/161 +2 in a); painted depth intact.
> Wear: PASS. Kept (49/286/11/92/234/143), dusty shins (285/156), faded shoulders (161/237/76), rubbed waist/elbows (47/241/216) all subtle.
> Carried items: PASS. No cut; sword, pouch, belt, plates preserved across all IDs/LOD0-2.
> Stature/feet: PASS. 97%-103% scale grounded without float or sink.
> Distinctness: FAIL. On 07.png bottom row (ID 216, Epic/Low noon/night) and b.png top-right, INDIGO/NIGHT/WINE coat+skirt with black hair near-duplicates control 11 (02.png bottom, standing/11.png), collapsing at night. looks.py omits night-contrast and lower-quilt checks vs original 11. Fix: re-dye 216 main/layer in look_outfits.py off blue/navy and check against lifted control coat. Other 12 distinct.
> Dark wuxia: PASS. Matte, muted palettes fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (on standing/11.png, unwaived): front-right vs back-left pauldron swap, unstrapped rear scabbard/hand contact, nostril crease, noon shadow, warm-night shift.
> From unaided: pauldron/scabbard inherited (standing/11.png); b bottom 3x is passing LOD0-2 (capture_looks.py); reuse/a-left crop per DEC-176/103% height; 02B/07B confirmed as 216 vs 11.
> Opened: 14 readable images (01-07, a-c, standing/11.png, shuangjin-dark.png, field.webp, street.webp) plus all assigned docs, v0.4.0 ART-048/AC-016-018/§9, Looks.json, scripts, Resident C++ and tests.

## D16 · Model 03

> FAIL on D16 (Model 03 Shipwright; rev 21c71e89a, clean, VERSION 0.3.0).
>
> Dyes/masks: PASS across all 14 IDs (203, 257, 126, 253, 256, 40, 131, 165, 137, 226, 3, 255, 246, 254), Epic/Low, rain (c), LOD0-2 (b); ID 3 (06 R1) matches control; zero bleed on skin, apron, cuffs, headband, metal.
> Hair: FAIL. Scalp/goatee tint cleanly, but brows stay silver-grey on all nine hair=1/2 looks: 257 (01 R2, a1, c top), 126/253 (02 R1/R2), 256 (03 R1, a2), 131/165 (04 R1/R2), 137/226 (05 R1/R2), 254 (07 R2), visible in 75-deg shoulder (a bottom, c top-right) and portraits. Fix: tint Model 3 brows for Mode 1/2 in resident_wardrobe.py (LOCK, like Model 19).
> Skin weathering: PASS (-1..+2 natural in a; depth/eyes intact).
> Wear: PASS (kept 257/131/246, dust 253/254, fade 40/226/255, rub 203/126/256/165/137).
> Carried items: PASS (pegs/drift cleanly cut on 203/257/137/226/246/254 across Epic/Low/rain/LOD0-2 in d right, b bottom; adze, tool roll, tie, rivets kept).
> Stature/feet: PASS (97-103% grounded on all 14).
> Distinctness: PASS (no duplicates; mild night convergence on 253/137, 131/165, 203/126 separated by trousers/sash/hair/pegs).
> Dark wuxia: PASS (matte cloth/rain fit shuangjin-dark, field, street; 203 teal liveliest yet muted).
>
> Inherited/uncertainty: standing/03.png confirms hand hover, grip, strap-sash overlap, cuff hollow, shoulder, goatee, cheek marks, and night blue-black left-cheek blotches (unchanged on 257 in c) are inherited (DEC-180). Uncertainty: no close night portrait for weather=+2.
>
> Changed from unaided: b bottom is 257 LOD0-2 (capture_looks.py); 256 topknot crop is 103% framing; 06 R1 is control 3; mesh/pose/cheek faults inherited.
>
> Opened (15/15 readable): D16 01-07.png, a-d.png; standing/03.png; shuangjin-dark.png; field.webp; street.webp; required docs, specs, Looks.json, wardrobe/loads/capture code, actor/subsystem, tests.

## D17 · Model 19

> FAIL on D17 (model 19; rev 21c71e89a, clean, VERSION 0.3.0; editor-only).
>
> Dyes/masks: PASS. Clean coat/layer/trim splits across control 19 and variants 196/54/26/39/69/177/32/158/192/118/109/305/220; cap, apron, skin, sandals, patches, jar, drill stay untinted (Epic/Low, rain c, LOD0-2 b).
> Hair: FAIL. Black (196/39/69) and chestnut (26/177/118/305) leave pale grey brows over dark mustaches/temples in shoulder (a bottom-left/mid 69/26; c top-right 69) and night views (01/04/06/07 top, 02 bottom, 03 both); milder gap on greying (54/32/158/192/109/220). Fix resident_wardrobe.py: tint model 19 brows in LOCK with pigment and glaze brow bed in beds().
> Skin weathering: PASS (-1 109 to +2 26 in a; depth/eyes/lips kept; -2 unused).
> Wear: PASS (kept, dust 305, fade 158/220, rub rest subtle).
> Carried items: PASS. Belt roll cleanly cut on 196/54/69/177/158/118/220 (Epic/Low, LOD0-2), jar/drill kept; other 7 keep roll. Faint apron AO ghost only in close d right (69).
> Stature/feet: PASS (97-103% grounded, all 14).
> Distinctness: FAIL. 177 (04 top) and 220 (07 bottom) read as near-twins (plum tunic, tan sash, no roll, merging at night/Low); 26 (02 bottom) and 158 (05 top) converge under lamps. Fix look_outfits.py: move 220 off plum/tan; separate 158/26 at night.
> Dark wuxia: PASS (matte muted cloth fits shuangjin-dark, field, street).
>
> Inherited (on standing/19.png): glossy drill disc, front-lit night face, stiff hem, Low-noon crush, apron sheen. Uncertainty: 10 variants lack extra views.
> Unaided changes: b bottom is 69 LOD0-2 (not duplicates); shared mesh/props allowed (DEC-176/ART-048); standing/19.png isolates inherited faults; brow defect confirmed via resident_wardrobe.py.
> Opened (15/15 readable): D17 01-07.png, a-d.png, standing/19.png, shuangjin-dark.png, field.webp, street.webp; all assigned docs/specs/data/code/tests.

## D18 · Model 08

> FAIL on D18 model 08 variants (distinctness; other checks pass).
>
> Dyes/masks: PASS. Jacket, apron/trousers, sash separate cleanly across all 14 IDs; cap, cuffs, collar, towel, ropes, steamer, chopsticks, shoes, skin, hair stay unbled.
> Hair: PASS (230 black, 99 chestnut, 187 greying; roots/strands hold in a, b, c).
> Skin weathering: PASS (187 -1, 230 0, 99 +2 in a; eyes/lips/depth intact).
> Wear: PASS (274 dust, 211 fade, 27/51/86/99/187 rub restrained).
> Carried items: PASS (no cut on 08; chopsticks, steamer, straps, towel preserved).
> Stature/feet: PASS (97–103% across 113/51–27/230; grounded soles/shadows, stable LOD0–LOD2 in b).
> Dark wuxia: PASS (matte palette fits shuangjin-dark; dry sheltered rain in c fits street).
> Distinctness: FAIL. 03 R1 (117, lichen/bistre/sand) and R2 (230, fir/coal/sand) share green jackets, dark lowers and sand sashes, collapsing into near-twins at night (c2/c4) and close at noon (c1/c3); 211 (05 R2, rain/ink/fawn) converges toward them at night (c2/c4). 81 (07 R1, wine/sand/ash) echoes original 8 (06 R1) waist-up at night (c2/c4). 27/51/63/86/96/99/113/187/274 separate cleanly. Fix: move 117 or 230 off green/dark-lower with distinct sash/lower value, shift 81's apron/sash contrast away from 8, extend looks.py night check to 08.
>
> Inherited (equal on 08.png): chopstick grip, left hand pose, cap brim, temple cards, stiff beard tufts, counter wicker tangent, backlit shade, dark Low rain.
>
> Change from unaided: Reattributed grip, cap/beard edges, wicker tangent and lighting crush to inherited control (08.png, R2 README) and b bottom to clean LOD0–LOD2 (capture spec); narrowed FAIL to distinctness.
>
> Opened (14 images readable; 21c71e89ac, v0.3.0 clean): D18 01–07, a, b, c; standing 08.png; shuangjin-dark.png; field.webp; street.webp; required docs, Looks.json, looks/wardrobe/loads/capture scripts, Resident C++/tests.

## D19 · Model 24

> FAIL (D19, model 24 Watchman; rev 21c71e89a clean, VERSION 0.3.0). 24 matches standing control; 213 and 239 pass; 219 fails Dark wuxia palette and hair.
>
> Verdicts:
> Dyes/masks: FAIL on 219 dye choice; masks PASS across 24, 219, 239, 213 (no bleed onto skin, hair, iron, leather, hat, collar, polearm; Epic/Low, noon/night/rain, LOD0-2).
> Hair: FAIL on 219 (chestnut); PASS on 213 (black), 239 (greying).
> Skin weathering: PASS (219=0, 213=+1, 239=+2 natural; eyes/lips/depth intact).
> Wear: PASS (219 kept, 239 faded shoulders, 213 rubbed sleeves/waist; 239 rain clean).
> Carried items: PASS (no cut; polearm, armor, belt gear preserved on all 4).
> Stature/feet: PASS (219 97%, 24 100%, 213 101%, 239 103% grounded).
> Distinctness: PASS (4 clear at noon; 24/239 closer at night, still separate).
> Dark wuxia: FAIL on 219; PASS on 24, 213, 239.
>
> Failures:
> 1. 219 palette (01.png R2 cols 1/3 noon; a.png R2 col 2 shoulder; b.png R1 col 1 rear): #337774 drape reads bright sea-teal and #3e5579 skirt shifts cobalt-blue in shade, breaking shuangjin-dark.png/street.webp restraint. Fix: mute/darken 219 main and layer in look_outfits.py.
> 2. 219 brows (a.png R1-2 col 2): chestnut beard/sideburns sit under black brows (resident_wardrobe.py skips !brow except model 19). Fix: tint brow lane dark chestnut for Mode 2.
>
> Inherited (standing/24.png): hovering left hand, cropped portrait finial. Uncertainties: wear=1 unused; 213 lacks rear/rain/LOD; editor-only.
>
> Change from unaided (PASS->FAIL): b.png bottom trio is 239 LOD0-2 passing (capture_looks.py); hand/finial inherited; shared face DEC-176; shuangjin-dark.png/street.webp and resident_wardrobe.py elevate 219 palette/brows to FAIL.
>
> Opened: 01.png, 02.png, a.png, b.png, c.png, standing/24.png, shuangjin-dark.png, field.webp, street.webp; all required docs/code/tests.

## D20 · Model 21

> FAIL on D20 model 21 variants (distinctness fails; other checks pass).
>
> Dyes/masks: PASS. All 13 cleanly dye jacket, apron/skirt, collar/sash without bleed onto skin, hair, facing/cuffs, kerchief, shoes, props; original 21 (04 R2) matches standing/21.png; Low, rain (c), LOD0-2 (b) hold.
> Hair: PASS. Black, chestnut, greying (215, 142) preserve strands, roots, sheen.
> Skin weathering: PASS. Natural -2..+2 (141, 142, 178 in a); depth intact.
> Wear: PASS. Kept, dust (181, 307), fade (37, 155, 178), rub (28, 215, 142) subtle.
> Carried items: PASS. Light loads (155, 106, 181, 28, 141, 102, 215, 127, 307, 142) cleanly clear basket flowers keeping basket/peony; full (37, 178, 238, 21) hold. Diagnostic d-right shows a shallow flat basket cap unseen in player views.
> Stature/feet: PASS. 97-103% heights grounded across all 14 IDs, LOD0-2.
> Dark wuxia: PASS. Matte palettes fit shuangjin-dark.png, field.webp, street.webp.
> Distinctness: FAIL. 01 R1 (37) vs 05 R1 (141) collapse into near-duplicate plum-over-green (pale sash, black hair) under shader compression, mainly differing by flowers; re-hue 37 or 141 in look_outfits.py. 05 R2 (102) vs 06 R2 (127) (teal/petrol over green-grey, black hair, empty) converge at night/Low (cols 2-4); re-hue 127 or 102. Minor night overlap: 03 R1 (178)/07 R1 (307).
>
> Inherited/changes: Neck lines (a top-left), night right-cheek line/smudge (c top-left, player-invisible), Low col 3 shadow/crush (238, 215), grip, flower-sleeve touch (d left) match standing/21.png; b-bottom is LOD0-2 (capture_looks.py); grey hair follows ART-048/DEC-176. Kept FAIL on distinctness.
>
> Opened: 01-07.png, a-d.png, standing/21.png, shuangjin-dark.png, field.webp, street.webp (15/15); git 21c71e89a, VERSION 0.3.0, docs, Looks.json, scripts, runtime, tests.

## D21 · Model 05

> PASS on D21 variants (model 05, editor surface review).
>
> IDs: 01(229,52), 02(25,135), 03(5 orig,264), 04(119,263), 05(62,94), 06(80,105), 07(244,83), 08(183).
> Dyes/masks: PASS. Clean jacket/skirt/trim masks across all 14 variants; 5 matches standing/05. Brocade, stitches, pin, cords, caddy/lid, and skin stay clean; 244 stays dry in rain (c).
> Hair: PASS. Black, chestnut, greying read naturally with matched roots (a, c) and stable LOD0-2 silver (b bottom).
> Skin weathering: PASS. Subtle -2..+2 shifts keep painted depth, clear eyes/lips.
> Wear: PASS. Kept, shin dust (263), shoulder fade (229,119), sleeve rub (52,135,244) read cleanly, no back stripes (b top).
> Carried items: PASS. Light loads (229,25,264,119,62,94,244,83) cleanly omit tin and net across presets/LOD0-2 (08 bottom, b) keeping tassels, caddy, lid; 7 full loads preserve them.
> Stature/feet: PASS. 97-103% scaling (a, 08 bottom) keeps planted soles and contact shadows.
> Distinctness: PASS. No obvious duplicates on Epic noon/night; 62/94 (05 R1/R2) is closest (grey hair, tan trim, light load) but splits wine vs charcoal skirt.
> Dark wuxia: PASS. Muted matte cloth fits shuangjin-dark, field.webp, and street.webp.
>
> Inherited/limits: Indoor pale face vs brown hands persists from standing/05 (eased on +2 244, firmer on -2 83/183). Rear hairpin occlusion, pose, smooth back, cone skirt, sculpted hair, dim Low indoors are inherited. Editor standing check only.
>
> Change from unaided: Provisional FAIL to PASS; standing/05 shows those faults inherited, b bottom proves LOD0-2 stability, 08 bottom is load framing, DEC-176 allows shared mesh.
>
> Opened: rev 21c71e89 clean, VERSION 0.3.0; all 15 images (D21 01-08/a/b/c, standing/05, shuangjin-dark, field.webp, street.webp); all listed docs, specs, data, C++/Python sources, 27 tests.

## D22 · Model 13

> PASS on D22 model 13 variants (editor appearance only; no packaged play or baseline promotion). Control 13 (02-T) matches standing/13.png.
>
> IDs (01-07 T/B): 114, 64, 13, 116, 101, 29, 136, 186, 290, 110, 95, 222, 36, 41.
>
> Dyes/masks: PASS. Clean jacket/skirt/sash masks across all 13 variants, Epic/Low, b, c; collar, cuffs, towel, skin, pin, shoes, tea set unbled.
> Hair: PASS. Black, chestnut, greying match roots across noon, night, LOD0-2.
> Skin weathering: PASS. Smooth -2..+2 span (41, 186, 222 in a/d); eyes, lips, painted depth intact.
> Wear: PASS. Natural dust (290, 95), sun fade (222), waist/elbow rub (114, 186).
> Carried items: PASS. Full tea set kept (13, 101, 136, 222, 36, 41); clean empty lacquer tray/brass rim on the 8 light loads through LOD0-2. Diagnostic-only: d right (186) shows faint baked teapot AO at tray center, unseen in player views.
> Stature/feet: PASS. 97-103% scale (101/186 to 64/136) stays planted.
> Distinctness: PASS. All 14 separate at noon and night (closest night pairs 29/110, 36/136 differ in value, sash, hair, or height).
> Dark wuxia: PASS. Matte cloth and dry sheltered rain fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (standing/13.png, unwaived): single right earring, cuff-wrist contact, warm-lamp shift.
>
> Unaided FAIL to PASS: DEC-176 allows face reuse; DEC-180 and standing/13.png confirm earring, cuffs, lamp shift are inherited; capture_looks.py explains b bottom (LOD0-2) and c bottom (sheltered rainnoon Epic/Low); shuangjin-dark.png supports dark brows on greying hair; d tray mark is diagnostic-only.
>
> Opened (21c71e89a, VERSION 0.3.0): 15 images (01-07, a-d, standing/13.png, shuangjin-dark.png, field.webp, street.webp), assigned docs/specs, Looks.json, wardrobe/load/capture tools, Resident runtime, passing offline looks tests.

## D23 · Model 23

> PASS on D23 variants (editor appearance only; rev 21c71e89a clean, VERSION 0.3.0).
>
> IDs (01-07): 23, 240, 310, 209, 208, 206, 236, 309, 250, 233, 207, 308, 217, 214.
> Dyes/masks: PASS. 23 matches control; all 13 variants cleanly dye tunic, cape/trousers, wrap, and fray with zero bleed onto skin, hair, turban, leather, metal, or wood across Epic/Low noon, night, rain (c).
> Hair: PASS. Black (217), chestnut (206), greying (308) read naturally on strands, roots, bun (a, b, c).
> Skin weathering: PASS. -1 (217) to +2 (206, 308) subtly shifts exposed skin; depth, eyes, lips intact.
> Wear: PASS. Kept (217, 309), dust (310, 236, 308), sun fade (240, 209, 206, 214), rub (208, 250, 233, 207) look natural; rain holds on Epic/Low (c).
> Carried items: PASS. No load cut; rod, bobbin, back rack stay intact, un-dyed.
> Stature/feet: PASS. 97-103% scales cleanly (a, b); soles planted, LOD0-LOD2 stable (b bottom).
> Distinctness: PASS. All 14 separate by day; 23/240 and 308/214 narrow at 2850 K night without duplicating.
> Dark wuxia: PASS. Matte muted palettes fit shuangjin-dark, field, street (236 monochrome indigo; 206 soft mauve, grounded).
>
> Inherited (unwaived, equal on standing/23): under-chin pale band, dark cape holes, waist rope/strap tuck, back-rack standoff, stiff pose, fixed turban, corbel tangent, warm night shift. Uncertainty: none blocking editor scope.
>
> Change: FAIL -> PASS. Standing/23, DEC-176/180, ART-048, Looks.json, resident_wardrobe.py, capture_looks.py confirmed prior flags were inherited, permitted reuse, or LOD0-LOD2 strips (b bottom).
>
> Opened (all 14 readable): D23 01-07, a, b, c; standing/23.png; shuangjin-dark.png; field.webp; street.webp; plus all assigned docs, specs, data, tools, runtime, tests.

## D24 · Model 17

> FAIL on D24 Model 17 variants (21c71e89a, v0.3.0; IDs 175, 78, 157, 166, 150, 182, 145, 303, 198, 163, 151, 176, 17 control, 128).
>
> Dyes/masks: PASS (all 13 clean on cloth; 17 matches control; skin, cuffs, hat, ropes, fruit, shoes intact across rain/LOD0–2).
> Hair: FAIL. a top-middle (303, hair=2) shows pale grey roots under upper-left brim and right temple (faint fleck on a top-left 145, hair=1); resident_wardrobe.py beds() excludes 17 from pale mixed-root matching (78/150/303/176, 175/182/145/163). Fix: add 17 to mixed-root path.
> Skin weathering: PASS (-1..+2 preserves depth, eyes, lips).
> Wear: PASS (0–3 dust, fade, rub stay subtle).
> Carried items: FAIL. Fruit and ropes hold, but d right / b top-right (303; same cut on 150/182/145/198/163/128) expose a flat untextured beige cap inside the cleared hamper. Fix: drop 17 from resident_loads.py (like 06) or model a woven interior.
> Stature/feet: PASS (97–103% grounded across IDs/LODs).
> Distinctness: FAIL. 02 R1 (157) and R2 (166) share grey hair, full hamper, short build, blue-grey coat, olive/reed bottoms, merging at night/Low (02 cols 2–4); remaining 12 separate cleanly. Fix: re-hue one in look_outfits.py, check lantern contrast.
> Dark wuxia: PASS (matte muted cloth fits shuangjin-dark.png, field.webp, street.webp).
>
> Inherited (standing/17.png, unwaived): left-hip triangle, dark basket leaves, Low-noon dark face, night crush, facial speculars.
> Unaided changes: above inherited (standing/17.png); stature and b bottom LOD0–2 now PASS (Looks.json, capture_looks.py); empty-hamper intent confirmed (resident_loads.py), cap stays FAIL.
> Uncertainty: c bottom rain face brightness lacks standing rain control.
> Opened: 15 readable images (D24 01–07/a–d, standing/17.png, shuangjin-dark.png, field.webp, street.webp); listed docs/specs, Looks.json, looks.py, resident_wardrobe.py, resident_loads.py, capture_looks.py, resident C++/tests.
