# Comparison · Designer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## D01 · Model 19

> FAIL on D01 variants (01 top control 19 matches standing/19.png). Rev ef7b93ca4, VERSION 0.3.0; editor review under PROC-004, DEC-169/176/180, ART-048, AC-016-018.
>
> Verdicts (19, 177, 305, 109, 196, 39, 54, 192, 32, 158, 69, 118, 26, 220):
> Dyes/masks: PASS. Clean main/layer/trim splits (01-07, a-c; Epic/Low, noon/night/rain, LOD0-2); cap, apron, skin, tools protected.
> Hair: FAIL. All 13 variants (01 bot 177-07 bot 220; a 69/26/109, c 69): (1) painted grey chin patch and temples (Body/Face Msk.b) stay undyed beside dark Lock cards, visibly split at 75 deg; (2) hair=3 greying (02 bot 109, 04 54/192, 05 32/158, 07 bot 220) reads near-black (hair.json grey=0 overwritten by ink/Share 0.24). Fix: tint Msk.b by HairTone; boost greying silver in resident_wardrobe.py locks().
> Skin weathering: PASS (-1..+2 subtle/natural on 109/69/26; painted depth kept).
> Wear: PASS (kept 19/177/109/39/54, dust 305, sun-fade 158/220, rub 196/192/32/69/118/26).
> Carried items: PASS (belt roll/tools cleanly cut at 177/196/54/158/69/118/220 through LOD0-2; jar/drill kept).
> Stature/feet: PASS (97-103% grounded across Epic/Low/LODs).
> Distinctness: FAIL. 07 top 26 and 07 bot 220 read near-duplicate at 4.5m (slate-blue coat, cream sash, dark scarf/pants). Fix: re-dye 220 main/trim.
> Dark wuxia: PASS (matte muted cloth fits shuangjin-dark.png, field.webp, street.webp; 54 green upper-edge acceptable).
>
> Inherited (equal on standing/19.png): glossy drill knob, goatee-drill clip, stiff scarf gap, Low-noon shadow crush.
> From unaided: b bottom 3x repeat cleared as 69 LOD0-2 (capture_looks.py); drill/scarf/Low crush inherited; 01 top control 19; face reuse under DEC-176.
> Uncertainty: editor stills only (no packaged play, motion, crowds, weather=-2).
> Opened (14/14 readable): D01 01-07/a/b/c, standing/19.png, shuangjin-dark.png, field.webp, street.webp; required docs, Looks.json, scripts, Resident actor/subsystem/tests.

## D02 · Model 14

> FAIL on D02 variants (model 14; rev ef7b93ca4, VERSION 0.3.0).
>
> Opened: 10 candidate PNGs (01-07, a, b, c) and 4 references (standing/14.png, shuangjin-dark.png, field.webp, street.webp); 14 images total, all readable. Checked repo guides, DEC-169/176/180, v0.4.0 specs (ART-048, AC-016-018, s9), Looks.json, wardrobe/load/capture tools, actor/subsystem, and tests.
>
> Verdicts (IDs 50, 212, 14, 108, 91, 89, 121, 225, 291, 93, 111, 134, 85, 218):
> Dyes/masks: PASS. Clean cloth/trim separation, kept patches, protected skin/leather/tools, valid rain darkening.
> Hair: FAIL. All 13 variants (01 R1/R2 50/212; 02 R2 108; 03 R1/R2 91/89; 04 R1/R2 121/225; 05 R1/R2 291/93; 06 R1/R2 111/134; 07 R1/R2 85/218; original 02 R1 14 passes). At 4.5m (worst Low cols 3-4) and close-ups (a 85/225/89, b 89 back/LOD2, c 89), un-recolored painted silver hairline, brows, and beard base on Face/Body clash with darkened Lock cards, leaving white brow blocks, blotchy goatee/lip patches, and LOD1/2 silver temple pop. Fix: tint model 14's painted hair/brow/beard base in resident_wardrobe.body() (before Face HairIsSkin) and remap Lock silver Share for silver-haired bases.
> Skin weathering: PASS (-2..+2 natural on a 89/85/225 vs 14).
> Wear: PASS (kept; dust 291; fade 111; rub 108/91/225/93).
> Carried items: PASS. Pouch/scissors cleanly cut on 212, 108, 89, 291, 134, 85, 218 across views/LODs; kept on 50, 14, 91, 121, 225, 93, 111; cross-belt, lantern, brush intact.
> Stature/feet: PASS (97-103% grounded).
> Distinctness: PASS (14 distinct; DEC-176 allows reuse).
> Dark wuxia: PASS (fits board/targets; 89 plum, 291 teal slightly lively; 134/218 softer night wrist contrast).
>
> Inherited (standing/14.png, DEC-180): brush at goatee, unlit lantern, stiff cuff. Uncertainty: none.
> Unaided changes: reuse permitted (DEC-176); prop/cuff inherited (standing/14.png); b bottom is 89 LOD0-2; hair clash confirmed variant regression (clean silver on standing/14.png).

## D03 · Model 10

> PASS on D03 model 10 variants (rev ef7b93ca4, VERSION 0.3.0; editor surface review only).
>
> Dyes/masks: PASS. Clean vest/layer/trim masks across 280, 283, 115, 79, 75, 199, 66, 232, 282, 57, 281, 284, 68 and unchanged control 10 (06-R2); weave, stitches and rain hold with zero bleed onto skin, hair, shoes, leather, jade or wood.
> Hair: PASS. Black (280,283,79,199,57,68), chestnut (115,66,282,281) and greying (75,232,284) keep strands/sheen; greying reads clearly in a, subtly at 4.5m.
> Skin weathering: PASS. -2 to +2 shifts read naturally on face/hands (a) without tinting eyes or flattening depth.
> Wear: PASS. Kept (0), dusty shins (283,281), sun-faded shoulders (75) and rubbed waist/elbows (66) stay grounded and clean.
> Carried items: PASS. Light loads (280,115,199,66,282,68) cleanly omit only the left-hip manifest on Epic/Low and LOD0-2; full loads keep it; brush, ledger, seal, tally stay intact on all 14.
> Stature/feet: PASS. 97-103% heights (115/284 shortest, 75/281 tallest) stay proportional with planted soles and contact shadows.
> Distinctness: PASS. No obvious duplicates; 280/57 sit closest at night yet differ by vest depth, stone vs oat, load.
> Dark wuxia: PASS. Matte palettes, hand legibility and rain/night response fit shuangjin-dark, field and street.
>
> Inherited (equal on standing/10.png): unseen rear hairpin, choppy tips, brush loop, stiff grip, loose cuff cord, darker/letterboxed Low.
>
> From unaided FAIL: standing/10.png proved hairpin/prop quirks inherited; DEC-176 permits shared faces/meshes; b bottom is 115 LOD0-2; a top-right crop is 103% height; 66/282 invert values; 115/284 separate.
>
> Uncertainty: subtle 4.5m greying; packaged/crowd play untested.
>
> Opened (14 readable images): D03 01-07/a/b/c, standing/10.png, shuangjin-dark.png, field.webp, street.webp; required docs, specs, Looks.json, wardrobe/load/capture/runtime code, tests.

## D04 · Model 05

> FAIL on D04 model 05 variants.
>
> Verdicts: Dyes/masks PASS (clean cloth masks; skin, eyes, hair, wood, shoes, caddy/lid, tins untouched). Hair PASS (1/2/3 clean at player views; slight night crispness on 244 in c top-left). Skin weathering PASS (-2..+2 natural, face depth kept). Wear FAIL (wear=3). Carried items PASS (light 62, 83, 229, 119, 244, 264, 25, 94 cleanly cut tin/net on Epic/Low, rain, 3 LODs, keeping caddy/lid and tassels; 80, 105, 263, 183, 5, 135, 52 keep tin/net). Stature/feet PASS (97-103% grounded, sole contact holds). Distinctness PASS (15 distinct; 5 matches control). Dark wuxia FAIL (palettes fit DEC-169; wear=3 breaks craft).
>
> IDs: 5 control; 135, 52, 244 fail wear; other 11 pass.
>
> Failure: b top-right (244 rear) has a chalky pale-grey band across the lower unbelted back and left elbow; cuffs/elbows wash pale on a col 3, c top, 06 R2 (244), 05 R2 (135), 06 R1 (52). Cause: resident_wardrobe.py Wear==3 applies abs(Rest.z-97) across the back with linear +0.055 lift. Fix: use subtle relative lift/desaturation, restrict rub to contact points off the back.
>
> Inherited/uncertainty: Standing 05 shares the stiff wrist/lid pose, rear hand, right inner-cuff fold, dark Low skirts, and indoor pale-face vs brown-hands contrast (persists; eased at +2 on 244, wider at -2 on 83/183). Backs of 135/52 unseen, same Wear==3 shader.
>
> From unaided: Still FAIL, narrowed to wear=3; standing/05.png, DEC-176, Looks.json, capture_looks.py cleared face reuse, cuff fold, b LOD0-2 trio, c 4-panel/Low-rain layout, hair=3 strands.
>
> Opened: All 15 images readable (D04 01-08, a-c; standing/05.png; shuangjin-dark.png; field.webp; street.webp); repo ef7b93ca4 (0.3.0), required docs/specs/code/tests.

## D05 · Model 16

> FAIL on D05 model 16 variants (ef7b93ca, v0.3.0; 16 matches control).
>
> Dyes/masks: Masks PASS (zero bleed across 14 variants); dyes FAIL (excess lift, bright hexes).
> Dark wuxia: FAIL vs shuangjin-dark, street, field. 301 (02 bottom, tunic) vivid turquoise; 299 (04 top, tunic/mantle) pastel mauve/pink; 302 (01 top, mantle) bright cyan; 228 (07 bottom, tunic) pale sky-blue; 221 (06 top, mantle), 90 (05 top, tunic), 298 (07 top, tunic) read light/pastel. 300, 297, 107, 123, 188, 140, 67, 16 fit better. Fix: darken/desaturate those dyes, cap DYE contrast lift (resident_wardrobe.py).
> Hair: FAIL. Greying (hair 3: 107 a top-right/03 top, 300, 221, 298) reads nearly black; chestnut (hair 2: 123 a top-mid/03 bottom, 297, 301, 188) darkens near black at 75 deg under Lock Dark. Fix: raise hair 3 silver floor, exempt hair 2 from Dark.
> Skin weathering: PASS with uncertainty. Subtle -1..+2 shift (123, 107, 67 vs 16 in a) preserves depth; 67 Epic rainnoon face (c bottom-left) looks chalky vs Low, uncertain without standing rainnoon control.
> Wear: PASS (0/1/2/3 clean; wear 2 over-lightens 221 mantle).
> Carried items: PASS (no cut; hilt, tassel, scabbard intact across IDs/LODs).
> Stature/feet: PASS (97-103 height, grounded soles hold across Epic/Low, LOD0-2).
> Distinctness: PASS (15 distinct noon looks; night narrows cool/dark pairs).
>
> Inherited (equal on standing/16): hand-mantle overlap, rear scabbard protrusion, col-3 face shadow, cropped topknot.
> From unaided: shared mesh allowed (DEC-176); b bottom confirmed LOD0-2 (capture_looks.py); above faults inherited (standing/16); hair/Dark wuxia failures added.
> Opened: all 15 images (01-08, a-c, standing/16, shuangjin-dark, field, street), required docs/specs, Looks.json, looks/wardrobe/loads/capture, resident C++/tests (test_looks OK).

## D06 · Model 03

> FAIL on D06 Model 03 variants (ef7b93ca4, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: FAIL palette (257; 226 minor), PASS masks (clean Epic/Low cloth separation; zero bleed onto skin, hair, apron, metal, tools).
> Hair: PASS (1/2/3 black/chestnut/greying clean; 256 chestnut beard tips slightly cool close-up).
> Skin weathering: PASS (-1..+2 natural; face depth, eyes, hair intact).
> Wear: PASS (0–3 kept, dusty shins, faded shoulders, rubbed waist/elbows clean).
> Carried items: PASS (light 246, 203, 226, 254, 137, 257 drop pegs/drift cleanly across presets, rain, LOD0–2 keeping adze/roll; full 3, 40, 126, 131, 165, 253, 255, 256 intact).
> Stature/feet: PASS (97–103% legible; soles planted).
> Distinctness: PASS (all 14 IDs distinct; no duplicates).
> Dark wuxia: FAIL (257 fails, 226 borderline; other 11 variants + 3 fit).
>
> Failures:
> 257 (07 R2; a left, b top-right/bottom, c): MULBERRY tunic, lifted FIR collar/cuffs/sash, LICHEN trousers read garish purple/bright-green/seafoam vs shuangjin-dark.png and street.webp. Fix look_outfits.py: swap FIR/LICHEN for muted earth/slate (SOOT/STONE layer, ASH/FLAX trim).
> 226 (04 R1 trousers): FIR lifts vivid emerald in noon sun; mute toward PINE/OLIVE/SMOKE.
>
> Inherited/uncertainty: Jagged hair-headband rim, fixed headband, apron blotches, orange night skin cast, night dark-hue compression match standing/03.png. No blue-black night left-cheek marks on c (257) or figures vs control; uncaptured +2 weathered night portraits remain uncertain.
>
> Unaided changes: Retracted b bottom repeat (257 LOD0–2 pass, capture_looks.py), shared mesh/face/apron repeats (DEC-176), and headband seam/color regressions (standing/03.png, garments.json).
>
> Opened: 14 readable images (01–07, a–c, standing/03.png, shuangjin-dark.png, field.webp, street.webp) plus assigned docs, specs, Looks.json, scripts, runtime, tests.

## D07 · Model 21

> PASS on D07 (Model 21, Florist): IDs 155, 181, 37, 106, 102, 141, 28, 238, 178, 142, 127, 215, 307, and intact control 21.
>
> Dyes/masks: PASS. Clean main/layer/trim separation across all 13 variants (rear trousers match on 178, 141), zero bleed onto skin, hair, cap, inner collar, peony, basket, wraps, or shoes on Epic/Low, noon/night, rain (c).
> Hair: PASS. Black (141), chestnut (178), greying (142) keep clean strands/highlights in a; greying reads subtly at 4.5 m (142, 215).
> Skin weathering: PASS. -2 (141), 0 (142), +2 (178) range preserves painted depth, freckles, eyes, lips.
> Wear: PASS. Kept (106, 102, 141, 238, 127), dust (181, 307), sun-fade (155, 37, 178), rub (28, 142, 215) stay subtle, clean.
> Carried items: PASS. Empty basket clips cleanly on all 10 light-load IDs (except 37, 238, 178, 21) across front, back, rain, LOD0-2 (b, c); flowers kept on those four; peony kept on all 14.
> Stature/feet: PASS. 97-103% heights (a: 178<142<141) stay grounded across presets/LODs.
> Distinctness: PASS. All 14 palettes separate clearly at noon and night.
> Dark wuxia: PASS. Matte, muted dyes fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (standing/21.png, unwaived): throat creases, peony grip, Low-noon face shadow, faint night right-cheek pale line/smudge (visible in c top-left matching control bottom-right; unseen at 4.5 m).
> Change from unaided: Provisional FAIL to PASS via standing/21.png (inherited faults), Looks.json (heights/dyes), capture_looks.py (b LOD0-2), DEC-176 (shared face).
> Uncertainty: Editor stills only; non-sampled IDs lack portrait/back/rain views.
> Opened/readable: 14 images (D07 01-07, a-c; standing/21.png; shuangjin-dark.png; field.webp; street.webp); repo review at ef7b93ca4 (VERSION 0.3.0; required guides, v0.4.0 specs, Looks.json, wardrobe/loads/actor/subsystem/capture/tests).

## D08 · Model 01

> FAIL on D08 variants (model 01, rev ef7b93ca4, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: FAIL (masks clean, zero bleed onto skin/kerchief/pad/rope/patch/crate/wraps/shoes across LOD0-2; palettes fail on 173, 251).
> Hair: PASS (88 black, 35 chestnut, 173 greying clean; subtle under kerchief/Dark=0.2).
> Skin weathering: PASS (88 sheltered vs 35/173 sun-weathered preserves painted depth).
> Wear: PASS (kept 59/88/154, dust 72/147/251, sun-fade 55/173, rub 35/44/125/152/159/252 clean; wear=2 lifts 173).
> Carried items: PASS (no cut on model 01; crate, harness, pads preserved).
> Stature/feet: PASS (97%-103% visible on a and b 88/173; soles grounded Epic/Low).
> Distinctness: PASS (1 control + 14 distinct variants under DEC-176).
> Dark wuxia: FAIL.
>
> IDs: Control 1 (03 R1) matches standing/01. Pass: 35, 44, 55, 59, 72, 88, 125, 147, 152, 154, 159, 252 (44 04 R1 jacket, 35 06 R2 trousers slightly bright noon blue 53748b; deepen toward indigo). Fail: 173 (02 R1 jacket, a right, b top-right/bottom, c) reads vivid emerald in noon/rain vs shuangjin-dark/street; darken/desaturate 345e46 and ease wear=2. 251 (01 R1 trousers) reads pastel mauve at noon; darken/desaturate 6f4b68 to muted plum/umber.
>
> Inherited (standing/01, DEC-180): gapping pad, hand/rope touch, waxy sheen, dirt smudges, bright left-ear spot, mismatched shoes, NPC tangent, dark night 1. Uncertainty: editor-only; detail/rain/LOD sample 88/35/173.
>
> Changed from unaided: standing/01, Looks.json and capture_looks show 03 R1 is control 1, b bottom is clean LOD0-2 of 173 (not repeats), c rain avoids fake gloss, and face/pad/rope/reuse notes are inherited or DEC-176/180.
>
> Opened (15 readable images): D08 01-08, a, b, c; standing/01.png; shuangjin-dark.png; field.webp; street.webp; listed docs, Looks.json, wardrobe/loads/capture scripts, runtime, tests.

## D09 · Model 17

> FAIL on D09 (model 17) variants (ef7b93ca4, VERSION 0.3.0; all 14 images clear).
>
> Dyes/masks: FAIL. Masks stay clean on Epic/Low (no skin/hat/rope/fruit/shoe bleed; 17 matches control), but apron value lift makes 182 (01 r2, apron) vivid cyan-teal and 175 (06 r1)/145 (07 r2, a left) aprons too pale; 166 (04 r2, a right chest) inner shirt nears skin tone. Fix: mute 182 layer, darken 145/175 layer or apron lift, shift 166 layer.
> Hair: FAIL. Hair=1 (163/182/175/145) and hair=2 (303/150/78/176) tint Lock only, exposing the grey Body/Face hair cap under the hat brim (a left/mid, c top-left/right); hair=3 (198/128/151/166/157) matches control. Fix: tint painted hair base via HairTone slot 12.
> Skin weathering: PASS (-1..+2 natural in a; depth/eyes/lips intact).
> Wear: PASS (0-3 clean across 01-07, a-c).
> Carried items: PASS (303 rear hamper cleanly cut in b; fruit/ropes kept on 163/182/198/128/303/150/145; full hamper kept on 17/151/166/78/175/176/157).
> Stature/feet: PASS (97-103% grounded; 303 LOD0-2 stable in b).
> Distinctness: PASS (14 distinct in day; slight night overlap 198/157; DEC-176 allows face reuse).
> Dark wuxia: FAIL (182 loud teal apron; 145 mauve and 175 green-rust with pale aprons drift bright versus shuangjin-dark).
>
> Inherited (standing/17): flat teeth, distant-noon hat face shadow, upward night glow, left-hem dark corner.
> Changed from unaided: behind-hat basket (background prop hidden at 102-103% on 163/303/145), 303 empty hamper (carry=1), b-bottom (LOD0-2), and face cloning (DEC-176) cleared via standing/17, Looks.json, resident_loads.py, capture_looks.py; hairline narrowed to hair=1/2 regression via resident_wardrobe.py.
> Uncertainty: rear carry=1 shown only on 303 (shared mask).
> Opened: 01-07, a-c, standing/17.png, shuangjin-dark.png, field.webp, street.webp, assigned docs/specs, Looks.json, scripts, resident code/tests.

## D10 · Model 18

> FAIL on D10 model-18 variants (IDs 179, 169, 189, 184, 112, 174, 304, 201, 197, 18, 205, 144, 160, 153).
>
> Dyes/masks: PASS. Clean Epic/Low noon/night/rain masks; skin, eyes, comb, shuttle, thread, shoes, patch and kits stay clean.
> Hair: FAIL. Hair 1 (169/184/112/201/153) and 2 (189/174/197/144) pass. Hair 3 (179/304/205/160) shows harsh white-on-black stripes at 75° on 160 (a top/bottom-right, b top-left: crown, temples, bun, nape) and faintly on 01/04/06/07 top. Fix: in resident_wardrobe.py Mode 3, lift ink base to charcoal and soften silver contrast.
> Skin weathering: PASS (-1..+2 preserves painted depth).
> Wear: PASS (0 kept; 1 dust 304; 2 fade 184/174/197; 3 rub 179/205/144/160).
> Carried items: PASS. Light loads (169/189/174/304/201/197/144) cleanly drop kit and shadow; rest keep kit; all keep shuttle/thread.
> Stature/feet: PASS (97-103% grounded soles across 01-07, b LOD0-2, c rain).
> Distinctness: PASS under DEC-176 (174/144 closest at night, distinct by day).
> Dark wuxia: FAIL. 201 (04 bottom, a left: jacket 337774) and 160 (07 top, b top-left: skirt 235f63) read bright turquoise in noon sun versus shuangjin-dark.png. Fix: darken and desaturate to muted petrol.
>
> Inherited (equal on standing/18.png): part/bun scalp gaps, inner-collar shadow, stiff thread/hand pose, centered patch. Uncertainty: hair 3 close-up covers only 160; wear 1 lacks close-up; editor-only scope.
>
> Changed from unaided: cleared clone silhouette (DEC-176), part/collar/thread faults (standing/18.png), night dark-skirt crush (standing/18.png, street.webp), b bottom repeat (197 LOD0-2) and c pale skin (rainnoon).
>
> Opened (14 images): D10 01-07, a-c; standing/18.png; shuangjin-dark.png; field.webp; street.webp. Checked ef7b93ca4, VERSION 0.3.0, docs/specs (DEC-169/176/180, ART-048, AC-016-018), Looks.json, looks/wardrobe/loads/materials/capture code and resident actor/subsystem/tests.

## D11 · Model 06

> FAIL on D11 variants (model 06, editor pass, rev ef7b93ca4, VERSION 0.3.0).
>
> Dyes/masks: FAIL. Masks keep skin, hat, apron, cloth and creel clean; 6 (03-bot) matches standing/06.png. 190 (05-bot, trousers, all 4 panels) uses 8f634b, reading as bare flesh with severe lumpy crease distortion. Tile contrast lift (resident_wardrobe.py) pushes 265 (03-top, 6f4b68 trousers) to pastel lavender and 269 (04-bot, 4b334a/345e46) to clashing purple/emerald; 268 (01-bot), 149 (05-top), 84 (07-bot) run borderline bright at noon.
> Hair: FAIL. In a (74/84/172) and b (172/74), chestnut (84,30,265,190,268) and greying (172,235,266) read nearly black like 74/193/269/149/267.
> Skin weathering: PASS (-1 to +2 reads naturally across 84/172/74 in a; painted depth intact).
> Wear: PASS (dust 266/267, fade 30/265/268/190-shoulders, rub 74/84/172/235/269, kept 6/149/193).
> Carried items: PASS (hat, creel/sprig, strap, cloth, apron intact across all 14 IDs, b backs/LOD0-2, c rain).
> Stature/feet: PASS (97-103% grounded across all 14 IDs, Epic/Low).
> Distinctness: PASS (14 distinct looks, zero duplicates).
> Dark wuxia: FAIL (193,235,30,6,172,74,267,266 fit; 190,265,269 fail; 268,149,84 borderline).
>
> Corrections: Replace 190 trousers 8f634b with dark matte dye and debug its abnormal fold pinching; mute 265/269 (soften 268/149/84) or cap Tile contrast lift; feed HairTone into r06.py facial hair and boost Lock chestnut/greying contrast.
>
> Inherited/uncertainty: Night olive shift, Low brim shadows (col 3, c low-rain), chunky hat, grip, 6 shin patch match standing/06.png (DEC-180); repeated face allowed (DEC-176). Cause of 190's extra creasing is uncertain.
>
> Changes from unaided: Cleared b-bottom repeat as 74 LOD0-2 (capture_looks.py); moved control traits to inherited; added hair FAIL via Looks.json.
>
> Opened: 14 images (D11 01-07/a/b/c, standing/06.png, shuangjin-dark.png, field.webp, street.webp) plus assigned docs, specs, Looks.json, scripts, C++, tests.

## D12 · Model 24

> FAIL on D12 (model 24) variants (IDs 24, 219, 213, 239).
>
> Dyes/masks: FAIL. 24 matches standing/24.png (02.png row 1). Masks protect skin, iron, leather, hat, polearm. Contrast lift (2.2x on bright cloth) turns WINE/SEAL collars pink/salmon on 213/239 (a.png top-left/right) and lifts 239's coat/shawl pale mint/lavender (02.png row 2, b.png, c.png).
> Hair: FAIL. 213 (black) and 219 (chestnut) pass (a.png left/middle); 239 (hair=3 greying) reads jet black at 75° and near-black in portraits (02.png row 2, a.png right, c.png top), darker than 24, as mip averaging zeroes Share=0.24 over ink.
> Skin weathering: PASS. 219 (0), 213 (+1), 239 (+2) tan naturally, keeping painted depth (a.png top, c.png top-left).
> Wear: FAIL. 219 (kept), 213 (rubbed) pass; 239 wear=2 (+0.055) washes its DUSK shawl chalky pale (02.png row 2, a.png bottom-right, c.png).
> Carried items: PASS. Polearm, tassel, armour, gear intact across IDs, Epic/Low, rain, 239 LOD0-2 (b.png bottom).
> Stature/feet: PASS. 97%-103% ground cleanly at soles/polearm (01.png, 02.png, b.png, c.png).
> Distinctness: PASS on cloth/height (no duplicates; 219/24 narrow at night); 239 hair matches 213.
> Dark wuxia: FAIL. 239 reads pastel mint/lavender even in rain (c.png bottom) vs shuangjin-dark.png and street.webp; 213's collar/noon skirt run bright.
>
> Fixes: Cap contrast lift on light cloth/collars; darken 239 dyes and wear=2; raise hair=3 mip-safe greying.
>
> Inherited/changes: Smooth hat, stiff hand, chin stubble inherited on standing/24.png (seam sharpened on 213/239); editor-only. Reversed unaided variety fail (DEC-176), b.png repeat (239 LOD0-2), scale mismatch (97%/103%), 02 row 1 omission (standing 24); added 239 greying fail (Looks.json).
>
> Opened: 01/02/a/b/c.png, standing/24.png, shuangjin-dark.png, field.webp, street.webp (9/9); ef7b93ca4 (0.3.0), listed docs, Looks.json, wardrobe/actor/tests.

## D13 · Model 23

> FAIL on D13 (model 23) variants.
>
> Verdicts: dyes/masks PASS; hair FAIL; skin weathering PASS; wear PASS; carried items (preservation) PASS; stature/feet PASS; distinctness FAIL; Dark wuxia FAIL.
>
> IDs: 23 (04-top) matches control. Fitting Dark wuxia: 233 (01-top), 207 (02-bot), 209 (03-bot), 208 (04-bot), 217 (05-top). Epic/Low, rain (c) and LOD0-2 (b-bot) pass masks, skin weathering (-1 on 217 vs +2 on 206/308 in a), wear (0-3), preserved torch/striker/back-rack, grounded 97-103% feet.
>
> Failures:
> 1. Hair (a top-mid 206 chestnut, top-right 308 greying; b top-right bun; c top-left): chestnut (233, 206, 309, 214) reads black and greying (208, 308, 236) barely shows; M_SJ2_Lock crushes Mode 2 (Dark 0.2 below DarkFrom 0.16) and Mode 3 Share (0.24) is weak. Fix: bypass Dark on Mode 2 and raise Mode 3 silver floor in resident_wardrobe.py/materials.py.
> 2. Dark wuxia (02-top 206, 07-bot 310, 06-bot 236 pale cream/grey cape+trousers; 06-top/a/b/c 308 lavender/moss-green; 05-bot 309 sky-blue; 01-bot 250 chalky sage): model 23 assigns cape+trousers to layer, bypassing main's dark-midtone cap. Fix: darken/mute layer dyes in look_outfits.py toward shuangjin-dark.png.
> 3. Distinctness (03-top 240 monochrome slate-blue; 07-top 214 monochrome dark-olive; 206/310 twin pale-layer/navy-sash split): separate main/layer value on 240/214 and differentiate 206/310.
>
> Inherited/uncertainty: Chin grey band (a), cape holes, cord grip and rack standoff match standing/23.png (inherited); repeated face allowed by DEC-176. Editor stills only.
>
> Change from unaided: Still FAIL; standing/23.png and capture_looks.py cleared chin band, holes, grip and b-bot LOD0-2 trio, while Looks.json and shuangjin-dark.png exposed hair and Dark wuxia layer failures.
>
> Opened: ef7b93ca4 (VERSION 0.3.0), assigned docs/specs/code/tests, all 14 images (01-07, a-c, standing/23.png, shuangjin-dark.png, field.webp, street.webp).

## D14 · Model 11

> FAIL on D14 variants (Model 11; 02t ID 11 matches control).
>
> Dyes/masks: FAIL. All 13 variants (01t 241, 01b 76, 02b 285, 03t 156, 03b 216, 04t 234, 04b 286, 05t 49, 05b 143, 06t 161, 06b 92, 07t 237, 07b 47; a, b top-right cuff, c top) turn pale oat linen collar/cuffs salmon-pink and dark facing maroon as garment_masks/garments.json assign them to oxblood trim, while layer hits only trouser slivers (241/237/47) and vent piping (tan stripe on 49 05t). Fix: keep collar/cuffs undyed, move facing to layer, limit trim to sash/vent lining. Non-cloth masks hold.
>
> Hair: FAIL. Chestnut (234 a-mid; 156/286/49) and greying (161 a-right, b-top-left nape; 76/285) read black. Fix: boost Lock brow/temple shift plus painted nape.
>
> Skin weathering: PASS (-1..+2 in a: 234 vs 216/161; depth intact).
> Wear: PASS (kept 11/234/286/49/143/92, dust 285/156, fade 76/161/237, rub 241/216/47; rain clean in c).
> Carried items: PASS (saber/token/cords/armour intact across Epic/Low/LOD0-2).
> Stature/feet: PASS (97-103%, soles planted).
> Distinctness: FAIL. Shared pink/maroon V-necks and flat hair merge 76/47, 286/143, 161/237, 241/92 at 4.5 m and night.
> Dark wuxia: FAIL. Pink collars and pale/vivid coats (76/286/237/156/241/234/49) clash with shuangjin-dark, street, field. Fix: darken/mute coats, restore oat collar/cuffs.
>
> Inherited (on standing/11.png, unwaived): mantle flaps, smooth cap, hilt/hand contact, arm-plate view. Uncertainty: rain/LODs only on 216; editor-only.
>
> Unaided updates: standing/11.png proved arm-plate/mantle/cap/hilt inherited; capture_looks/Looks.json explained b-bottom as 216 LOD0-2 and a/c cap crop (103% height); DEC-176 permits face reuse; control/masks revealed collar bleed and flat hair.
>
> Opened (14 readable images): D14 01-07, a-c, standing/11.png, shuangjin-dark.png, field.webp, street.webp; rev ef7b93c, VERSION 0.3.0, requested docs, Looks.json, scripts, resident C++/tests.

## D15 · Model 20

> FAIL on D15 (model 20; rev ef7b93ca4, VERSION 0.3.0).
>
> Dyes/masks: FAIL. Masks protect skin, vest, headband, props across all 14 IDs (20 control; 130, 73, 146, 168, 223, 103, 61, 53, 306, 249, 138, 245, 195) and rain (c). resident_wardrobe.py Reference=0.035/0.045 lifts #6E6551 shirt ~2x, over-brightening 73 (01 R2), 168 (02 R2), 103 (03 R2), 306 (05 R2), 245 (07 R1), 195 (07 R2). Fix: normalize DYE contrast per garment luminance.
> Hair: FAIL. Chestnut (146, 103, 61, 245; a col 2) reads black under Dark=0.2; greying (130, 223, 306; a col 3, b top-left) vanishes as mip IDs exceed Share=0.24. Fix: bypass Dark crush (mode 2); raise mip-safe silver (mode 3).
> Skin weathering: PASS (-1..+2 clean, a/01-07).
> Wear: PASS (0-3 clean; wear=2 worsens lift on 245/195).
> Carried items: PASS (no cut; barrel/rope/scoop intact, 01-07/b/c).
> Stature/feet: PASS (97-103% grounded, Epic/Low, b LOD0-2).
> Distinctness: FAIL. 130 (01 R1)/195 (07 R2) nearly duplicate (blue shirt, #a2917b trim, brown pants); 146 (02 R1)/249 (06 R1) merge at night. Fix: retint 195; separate 146/249.
> Dark wuxia: FAIL. 168, 103, 53 (04 R2 celadon pants), 306, 245, 195 read too bright/pastel vs shuangjin-dark.png and PBZ targets. Fix: curb shirt lift, mute bright dyes.
>
> Inherited (standing/20.png): night sclera glare, chest specular, stiff lapel, single-rope barrel, scoop, right-leg water streak (sharper on 73 b top-right). Uncertainty: editor stills omit motion/crowds.
> From unaided: standing/20.png proved sclera/barrel/lapel/streak inherited; DEC-176/specs resolved shared base, b LOD0-2, a col 1 crop; Looks.json/materials.py exposed hair crush, shirt lift.
> Opened (14/14 readable): D15 01-07/a/b/c, standing/20.png, shuangjin-dark.png, field.webp, street.webp; required docs, specs, data, code, tests.

## D16 · Model 22

> FAIL on D16 model-22 variants (243, 248, 242; 22 matches control).
>
> Dyes/masks: FAIL. Masks keep skin, metal, shoes clean, but Reference=0.045 (resident_wardrobe.py) lifts 22's pale linen ~2x, making 242 RAIN (53748b) bright sky-blue at noon and pale sage-mint at night (02.png row 2; a.png row 2 col 3). Fix: normalize Reference to base cloth or darken 242 main.
> Hair: FAIL. 242 greying passes; 243 chestnut shows a player-visible pale-grey forehead hairline halo (01.png row 2 cols 2/4; a.png col 2; c.png top), milder on 248 black (a.png row 1 col 1). Cause: locks() skips 22's grey scalp on Body/Face, plus lift past DarkFrom/DarkTo and Share*0.13. Fix: tint Body/Face hair-mask roots by HairTone; clamp lift/silver.
> Skin weathering: PASS (242 -1 paler, 243/248 +1 deeper vs 22; depth kept).
> Wear: PASS (242 kept, 243 dusty hem, 248 faded shoulders; rain dry, c.png bottom).
> Carried items: PASS (243 cleanly omits incense case/sticks/cap across views/shadows/LOD0-2, b.png bottom, keeping bell/cord; 22/248/242 intact).
> Stature/feet: PASS (243 97%, 22/248 100%, 242 103%, planted).
> Distinctness: PASS (22/243/248/242 distinct noon/night, Epic/Low).
> Dark wuxia: FAIL (243/248 fit shuangjin-dark.png; 242's bright blue/pale mint fails dark-matte palette).
>
> Inherited: Night wall shadow still misses crown/pin equally on standing/22.png and variants; dark rears, dim rain, glossy crown, blocky grip, rough collar inherited (DEC-180).
>
> Changed from unaided: Face reuse allowed (DEC-176); 243's cut hip tube is carry=1 (resident_loads.py); b.png bottom is LOD0-2 (capture_looks.py); a.png crown crop reflects fixed camera across heights matching control.
>
> Opened (9/9 images, ef7b93ca4, VERSION 0.3.0): 01.png, 02.png, a.png, b.png, c.png, standing/22.png, shuangjin-dark.png, field.webp, street.webp; guides, specs, Looks.json, wardrobe/loads, Resident C++/tests, capture_looks.py.

## D17 · Model 09

> FAIL — D17 model 09 variants.
>
> Verdicts: dyes/masks FAIL; hair FAIL; skin weathering PASS; wear PASS; carried items PASS; stature/feet PASS; distinctness FAIL; Dark wuxia FAIL.
>
> Dyes/masks, Dark wuxia: 03-bot(129), 06-top(31), 06-bot(278), a-right(129) turn linen collar/cuffs pastel pink (mauve on 04-bot 276) from collar/cuffs in trim (garment_masks) plus resident_wardrobe DYE lift (Reference 0.045, contrast <=2.2), which also lifts coats on 01-top(279), 02-bot(275), 05-bot(167), 07-top(48) (mildly 01-bot 148) into bright pastels vs shuangjin-dark/street/field; light trim also exposes the ragged collar-facing edge (a-mid/right, c-top-left). Skin/metal/leather stay clean. Fix: exclude collar/cuffs from dark trim; recalibrate DYE lift.
>
> Hair: Greying (hair=3) on 02-bot(275), 03-bot(129), 07-top(48), a-right(129) reads black like hair=1 (279,194,100,277,167,31); hair=2 (148,71,276,278) reads chestnut. Fix: boost Mode 3 silver blend in locks().
>
> Distinctness: 01-top(279)/03-top(100) nearly duplicate (purple/tan, full load, height 98; coat hides trousers); 06-top(31)/06-bot(278) collapse at night (same 59282a trim, light load); 194,71,276,277,167,48,9 distinct (148/275 split by load). Fix: re-dye 279 or 100; separate 31/278 trims.
>
> Passing: Weathering, wear, stature/feet (97-103%, grounded soles, clean LOD0-2 on b-bot 71, dry indoor rain on c), loads (clean case/strap cut on 148,194,71,277,167,31,278; intact on rest/9).
>
> Inherited/uncertainty: Grip/V-knot, cap ties, goatee card, rear strap pinch, dim Low-noon match standing/09.png; night left-shoulder dark patches absent on control/variants (c-top-right, 01-07 night). Uncertainty: dim Low-noon limits subtle wear/weather checks; only 100,71,129 have portraits.
>
> Unaided changes: DEC-176/ART-048 permit mesh reuse; standing/09.png moves grip/ties/goatee/Low-noon to inherited; b-bot confirmed LOD0-2 (capture_looks.py); Looks.json/resident_wardrobe.py exposed hair=3 and DYE-lift causes.
>
> Opened (14 readable images): D17 01-07, a-c; standing/09.png; shuangjin-dark.png; field.webp; street.webp; rev ef7b93ca4, VERSION 0.3.0, required docs/specs/data/code/tests.

## D18 · Model 07

> FAIL on D18 variants (Model 07 Dyer, ef7b93ca4, VERSION 0.3.0).
>
> IDs: 7 (control), 38, 270, 43, 202, 272, 227, 164, 247, 171, 162, 180, 271, 273.
> Dyes/masks: PASS. Control 7 (02-top) matches standing/07.png; 13 variants separate dress, apron/trousers, collar/sash/cuffs without bleed onto skin, scarf, rope, shoes, hands, skeins; 38 rain (c-bottom) holds.
> Hair: PASS. Black/chestnut read cleanly; greying (272, 227, 171) shows wisps in a-top-right (272), subtle at 4.5 m.
> Skin weathering: PASS. Natural shift 247 (-1), 272 (+1), 38 (+2) in a-top/c-top-left; freckles, face depth, eyes, lips intact.
> Wear: PASS. Kept, dusty shins, faded shoulders, rubbed waist/elbows read cleanly.
> Carried items: PASS. Paddles/lashing cut cleanly on 7 light loads (b-top-right, b-bottom LOD0-2 on 38), kept on full loads (b-top-left 272); yoke, skeins, yarn intact.
> Stature/feet: PASS. 97-103% heights keep planted soles and contact shadows (Epic/Low).
> Distinctness: PASS. All 14 separate cleanly noon/night.
> Dark wuxia: FAIL on ID 162 (06.png top row, dress, all 4 panels, worst Epic/Low night cols 2/4). RIVER (337774, wear=0) reads bright turquoise-jade at noon and vivid kelly green at night vs shuangjin-dark.png and street/field. Fix: darken/desaturate 162 main in look_outfits.py toward muted teal/slate, separating from 38/164/202/271. Other 13 fit.
>
> Inherited/changes: Mottled 7 apron, indigo hands, stiff yarn, rope, cheek gap, faceted lapel, rear pillar, letterboxed Low match standing/07.png (inherited, DEC-180). Blind reversals: b-bottom is 38 LOD0-2 (clean), 02-top is control 7, shared face/mesh follow DEC-176/ART-048. Uncertainty: editor-only scope; subtle distance greying.
>
> Opened: 01-07, a, b, c; standing/07.png, shuangjin-dark.png, field.webp, street.webp (14/14 readable); required docs, Looks.json, scripts, Resident C++, tests.

## D19 · Model 15

> FAIL on D19 model 15 variants (rev ef7b93ca4, VERSION 0.3.0).
>
> Verdicts: Dyes/masks FAIL; Hair PASS; Skin weathering FAIL (97 noon portrait degraded; 82, 122, 97 night clean); Wear PASS; Carried items PASS (staff/knots preserved, all IDs/LODs); Stature/feet PASS (97-103% grounded Epic/Low); Distinctness FAIL; Dark wuxia FAIL.
>
> IDs and diagnoses:
> 296 (01 top), 122 (01 bot), 139 (02 top), 294 (02 bot), mildly 132 (03 top)/200 (05 top): coat dyes read too bright/pastel vs shuangjin-dark.png and street/field targets (turquoise, near-white, pink, mint). resident_wardrobe.py DYE fixed Reference 0.045 boosts model 15's pale khaki coat near 2.2x; normalize Reference per garment.
> 204 (06 top), 97 (04 top, a bot-left, b top-right), 295 (07 bot) cuffs: hardcoded red bands overwrite dark trims (IRON/CLOVE/SOOT) because r15.py BANDS runs after WARDROBE.body; gate BANDS to Model<0.5 or tint by Trim/Layer.
> 97 (a top-left noon portrait): blurry low-mip skin and jagged forehead/neck/collar seams, absent in standing/15.png and c top-left; force mip residency before capture and verify close-approach streaming.
> 200 (05 top) vs 70 (05 bot): near-duplicate blue coats with identical CORD red collar/sash at 4.5m; diverge one coat hue or trim/sash value.
> 15 (03 bot) matches standing/15.png; 293 (04 bot), 292 (06 bot), 82 (07 top) pass.
>
> Inherited/changes: Left-ear dot and tucked left arm (a, c) are inherited on standing/15.png and r15.py. Shared silhouette permitted by DEC-176; b bottom confirmed clean 97 LOD0-2 (capture_looks.py). Added Dark wuxia brightness and BANDS bleed from controls/shaders; live repro of a top-left uncertain.
>
> Opened: all 10 D19 PNGs (01-07, a-c), 4 refs (standing/15.png, shuangjin-dark.png, field.webp, street.webp), assigned docs/specs, Looks.json, shaders, runtime C++, capture tools/tests; none missing/unreadable.

## D20 · Model 13

> FAIL on D20 model 13 variants (control 13 on 03 r2 passes; 95, 29, 136, 41, 101, 114, 290, 64 pass; 116, 186, 36, 222, 110 fail).
>
> Dyes/masks: PASS. Clean jacket/skirt/trim masks on all 14; zero bleed on skin, hair, tray, rim, tea, cord, shoes; 13 matches standing/13.png.
> Hair: FAIL. Black/chestnut pass. Greying (116 01 r1, 186 04 r2, 36 05 r1) creates aliased white streaks on 186's bun/crown in c top-left and specks top-right (absent on standing/13.png night) while barely reading grey at 4.5m. Fix: lower hair=3 silver contrast and blend lock-level grey in resident_wardrobe.py/materials.py.
> Skin weathering: PASS (-2..+2 clean in a on 41, 186, 222; eyes/lips untouched).
> Wear: PASS (dust 95/290, fade 222, rub 186/114 subtle, clean).
> Carried items: PASS (empty lacquer tray/brass rim clean across Epic/Low/LOD0-2 on 8 light loads; tea set intact on 6 loaded).
> Stature/feet: PASS (97-103% scale, planted soles across views/LODs).
> Distinctness: FAIL. 36 (05 r1) and 222 (07 r2) near-duplicate (green/cream/brown, tea set), collapsing at night (cols 2,4). Fix: shift 36 or 222 in look_outfits.py.
> Dark wuxia: FAIL. 110 (06 r2) RIVER 337774 jacket pops too bright/saturated (vivid green night cols 2,4) vs shuangjin-dark.png/street.webp; 290 warm-borderline. Fix: darken/desaturate 110 main.
>
> Inherited (standing/13.png, DEC-180): right earring, stiff cuffs, ribbed pleats, bun crop, dim Low rain-noon (c bottom-center). Unaided changes: clone face/cut allowed (DEC-176); earring/cuffs/pleats/crop inherited (standing/13.png); b bottom is clean LOD0-2 of 186 (capture_looks.py). Uncertainty: 11 variants lack close/rear/rain views.
>
> Opened: 01-07, a-c, standing/13.png, shuangjin-dark.png, field.webp, street.webp (14/14 readable); ef7b93ca4, VERSION 0.3.0, required docs, Looks.json, looks/wardrobe/loads/capture, Resident code/tests.

## D21 · Model 12

> FAIL on D21 (model 12: 60, 289, 288, 170, 42, 210, 56, 124, 287, 133, 58, 98, 46, 191; control 12).
>
> Dyes/masks: PASS. Clean main/layer/trim separation across all 14 variants, weave/gold intact, zero bleed on skin/hair/pins/shoes/abacus; 12 (08) matches control; 98 holds dry in rain (c) and LOD0-2 (b).
> Hair: PASS. Black (60,289,170,56,124,287), chestnut (288,133,98,46), greying (42,210,58,191) keep strands/highlights; 191 clear in a.
> Skin weathering: PASS. Natural -2..+1 shift (98,124,191 in a/c) keeps painted depth.
> Wear: PASS. Subtle dust (287), shoulder fade (191), waist/elbow rub (60,210,46); no banding.
> Carried items: BLOCKED. Abacus preserved across all 15/LOD0-2, but right-hip book/tally cut (60,288,210,133,98,46,191) is unverifiable: right sleeve hides belt_r in 01-08/a/c, and b shows only left-rear/left-3/4 views. Fix: capture right-side/right-rear views of 124 vs 98.
> Stature/feet: PASS. 97-103% heights stay grounded with sole contact across rows/LODs.
> Distinctness: FAIL. 01 top (60) and 01 bottom (289) are near-duplicates in all 4 settings (plum/mauve robe, matching pale collar/placket/sash, black hair, height 100; layer barely shows at hem); 56 (04 top) and 46 (07 top) converge at night. Fix: shift 289 hue/trim value; widen 56/46 trim/value gap.
> Dark wuxia: FAIL. 02 bottom (170, robe) is too bright/saturated turquoise-jade (vivid emerald at night) vs shuangjin-dark/street; 289/133 run pale. Fix: darken/desaturate 170 toward petrol/slate; deepen 289/133.
>
> Inherited/changes: Boxy sleeve pose, Low-noon dimness/12 hair darkening, shared face/mesh are inherited/allowed (standing/12, DEC-176/180); 98 bun crop (a top-mid, c top-left) is fixed 24-deg framing, clear at 75 deg. From unaided: b bottom verified clean LOD0-2 parity (capture_looks.py); right-hip cut blocked (resident_loads.py/costume.json). Uncertainty: no +2 weather or close wear 1/3 views.
>
> Opened (15/15 legible): D21 01-08, a, b, c; standing/12.png; shuangjin-dark.png; field.webp; street.webp. Checked ef7b93ca4, VERSION 0.3.0, assigned docs/code/tests.

## D22 · Model 02

> FAIL on D22 variants (model 02: 231, 87, 45; ID 2 matches control).
>
> Dyes/masks: FAIL. Masks keep skin, hair, hat, cape, rope, sandals clean on 231, 87, 45, 2 with weave/rain darkening intact (c.png bottom), but shader lift makes 45's smock bright cyan-teal (02.png top, b.png top-left), 231's pale mint (01.png top, c.png bottom), 87's trousers chalk-light (01.png bottom). Fix: darken/mute 45 main, 231 main, 87 layer or cap contrast lift.
> Hair: FAIL. 87 chestnut (a.png top-middle) crushes near-black under M_SJ2_Lock Dark=0.2 (below DarkFrom=0.16); 231 greying shows faint brim streaks (a.png top-right) yet reads black on rear ponytail (b.png top-right); 45/2 black match. Fix: exempt chestnut from Dark=0.2; boost greying contrast.
> Skin weathering: PASS (+1 on 87, +2 on 45/231; painted depth intact).
> Wear: PASS (87 kept, 45 subtle cape-covered fade, 231 waist rub clean).
> Carried items: PASS (fid/strap cleanly cut on 87/231 across LODs, coil kept; 45/2 preserved).
> Stature/feet: PASS (87 97%, 2/231 100%, 45 102% grounded on Epic/Low).
> Distinctness: PASS (four IDs read apart; DEC-176 allows shared face/cape).
> Dark wuxia: FAIL (45 turquoise, 231 mint, 87 pale trousers clash with shuangjin-dark.png and street.webp).
>
> Inherited/uncertainty: Chinstrap gap, right-shoulder sliver, hat normals, warm night lamp match standing/02.png. Right-ear pale side wedge unconfirmable without side profile; front portraits match control.
>
> Unaided changes: Retracted b.png duplicates (231 LOD0-2 pass), a.png middle drop (97% scale), face reuse (DEC-176); moved chinstrap/sliver/lamp to inherited (standing/02.png); added hair/Dark wuxia fails (Looks.json, materials.py, shuangjin-dark.png).
>
> Opened (9/9 readable): D22 01/02/a/b/c.png, standing/02.png, shuangjin-dark.png, field.webp, street.webp; ef7b93ca4, VERSION 0.3.0, all requested docs/code/tests.

## D23 · Model 08

> FAIL on D23 (Model 08) variants: 13 of 14 IDs pass (96, 117, 86, 8, 99, 230, 187, 63, 51, 113, 81, 211, 27); ID 274 fails palette and Dark wuxia.
>
> Dyes/masks: FAIL. Masks isolate jacket, apron/trousers, collar/cuffs/sash cleanly across Epic/Low, noon/night/rain, LOD0-2; ID 8 (02.png R2) matches standing/08.png. However, 03.png R2 (ID 274, Epic/Low noon) clashes with mulberry jacket, lifted sky-blue apron/trousers, and green cuffs/sash. 51 pale apron and 96 mauve lift stay acceptable.
> Hair: PASS (230 black, 99 chestnut, 187 greying clean on a/b/c; chestnut subtle under cap).
> Skin weathering: PASS (99 +2 tanned, 187 -1 lighter, 230 neutral on a; eyes/lips protected).
> Wear: PASS (274 dusty shins, 211 faded shoulders, 86/99/187/51/27 rubbed waist/elbows natural).
> Carried items: PASS (no cut; chopsticks, pack, straps, towel preserved undyed on all 14).
> Stature/feet: PASS (97-103% heights clear on a/b; soles and contact shadows grounded on Epic/Low/rain).
> Distinctness: PASS (all 14 distinct in daylight; 117/187 narrow at night but separate).
> Dark wuxia: FAIL on 03.png R2 (ID 274). Fix in look_outfits.py: swap 274's RAIN layer and PINE trim for muted neutrals (ASH/COAL, SOOT/FLAX).
>
> Inherited (equal on standing/08.png): stiff chopsticks, pack-to-sash contact, blocky cap rim, blotchy face/beard tufts, stall wicker prop, warm-lamp night shift. Uncertainty: editor only; packaged play/crowds untested.
>
> Unaided changes: b bottom is clean LOD0-2 (capture_looks.py); a height drop is 103/99/98% (Looks.json); shared face allowed (DEC-176); mesh/face issues inherited (standing/08.png, DEC-180); fail narrowed to 274 via shuangjin-dark.png.
>
> Opened: 14 readable images (D23/01-07,a,b,c.png, standing/08.png, shuangjin-dark.png, field.webp, street.webp); ef7b93ca4 (VERSION 0.3.0), required docs/specs, Looks.json, wardrobe/load/capture/Resident code/tests.

## D24 · Model 04

> FAIL Model 04 variants (ef7b93ca4, VERSION 0.3.0; IDs 104, 261, 258, 77, 259, 33, 4, 224, 262, 34, 185, 260, 65, 120; 4=control).
>
> Dyes/masks: FAIL. Jagged unmasked sawtooth cuts inner cowl on 104, 185, 258 (a top, c top-left; absent on standing/04); fix cowl mask (garment_masks.py). Contrast boost (resident_wardrobe.py) lifts layer trousers bright on 258 (02R1), 77 (02R2), 33 (03R2), 262 (05R1), 65 (07R1); clamp lift/normalize trouser reference.
> Hair: FAIL. Chestnut (185 a top-mid/06R1, 77, 259, 33) and greying (258 a top-right/02R1, 262) read near-black at 75 deg (faint 258 specks at 24 deg); bypass Dark on Mode 2, boost Mode 3 silver (resident_wardrobe.py/materials.py).
> Skin weathering: PASS. -2..+2 (104/258/185, a top) preserves depth; cheek marks (faint left-cheek violet patch) match standing/04.
> Wear: PASS. Modes 0-3 (rub on 261) clean on Epic/Low.
> Carried items: PASS. Light loads (104, 261, 259, 33, 224, 65, 120) cleanly drop left-hip knife/hangers (front, b top-right, b bottom LOD0-2); others keep knife; all keep dispatch.
> Stature/feet: PASS. 97-103% soles stay grounded (Epic/Low/LODs).
> Distinctness: PASS (262 05R1, 185 06R1 close at night).
> Dark wuxia: FAIL. Chalky trousers (258, 33, 65) and bright cyan/sky skirts (261 01R2, 259 03R1) break shuangjin-dark/field/street restraint; mute chroma/trouser lift.
>
> Inherited/uncertainty: Hairline facets, hip bulge, elbow lining (accented on 104/185), night cast, cheek marks inherit from standing/04. No rain control separating 104 rain paleness (c bottom) from weather -2.
> Unaided changes: Shared face/cut/boots allowed (DEC-176/ART-048); 04R1 is ID 4; b bottom is 104 LOD0-2 (capture_looks.py), PASS.
> Opened: 14 readable images (01-07, a-c, standing/04, shuangjin-dark, field, street), required docs/Looks.json/shaders/runtime/tests; no review folders.
