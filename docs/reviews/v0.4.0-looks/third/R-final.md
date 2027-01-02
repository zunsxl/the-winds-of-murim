# Comparison · Art Reviewer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## R01 · Model 14

> FAIL on Model 14 R01 variants (bf901aa02, clean, VERSION 0.3.0; editor surfaces only).
>
> Dyes/masks: FAIL. garment_charts.py maps Coat skirt back left/right to layer while front stays main, splitting the coat at the hip seam (b top, d 225/89, rear skirt). Fix: set back coat skirt to main; collars/cuffs/leather/metal clean.
> Hair: FAIL. Unrecoloured silver roots leave a jagged grey forehead hairline halo (a top/bottom centre 225, top-left 85, c top-left 89; visible at 75° shoulder). Fix: add Model 14 forehead mixed-root pass in resident_hair.py like 22.
> Skin weathering: PASS (-2..+2 on 85/225/89 clean on bare skin).
> Wear: PASS (291 dust, 111 sun-fade, 225/108/91/93 rub; 212/85/134/89/121/50/218 kept).
> Carried items: PASS (light 291/212/85/108/134/89/218 drop pouch/scissors cleanly across LOD0-2 in b/d, keeping cross-belt, ring, lantern, brush; full 111/14/225/91/93/121/50 intact).
> Stature/feet: PASS (97-103%, all 14 grounded Epic/Low).
> Distinctness: FAIL. 291 (01 top) and 108 (04 top) near-duplicate (black hair, light load, teal/green coat, blue sash/wraps, brown apron; worst night/Low); 134 (05 top) crowds them; 218 (07 bottom) loses night apron contrast. Fix: add 14 to looks.py contrasts_at_night, re-hue 108/291, lift 218 apron. 111/212/14/85/225/91/93/89/121/50 distinct; 14 (02 bottom) matches control.
> Dark wuxia: PASS (matte dyes/wear fit shuangjin-dark.png and field/street, bar 218 night contrast).
>
> Inherited (standing/14.png): mottled cheeks, bunched cuff, diamond brush tip, unlit night lantern, tight pouch.
> Uncertainty: a-d sample 85/225/89 only (10 others 4.5m); standing/14.png lacks d's side angle for rear-skirt folds.
> Unaided changes: 02 bottom is control 14; cheek/cuff/brush/lantern inherited (standing/14.png); b bottom LOD0-2 pass (capture_looks.py); c dry rain sheltered (v0.4.0.md F-02).
> Opened (15 images): R01 01-07, a-d; standing/14.png; shuangjin-dark.png; field.webp; street.webp; assigned docs, specs, Looks.json, scripts, C++, tests.

## R02 · Model 05

> PASS — Model 05 (Tea Factor) R02 variants, bf901aa02 (VERSION 0.3.0; editor surface review).
> IDs: 264, 80, 135, 263, 52, 94, 105, 62, 25, 229, 5 (control), 244, 183, 119, 83.
>
> Dyes/masks: PASS. Clean main/layer/trim separation; brocade, stitching, cuffs, skin, hair, pin, shoes, props unbleeded across noon, night, rain, LOD0–2.
> Hair: PASS. Black, chestnut, greying hold strands, matched roots/brows, stable LOD0–2 silver (263, 83, 244).
> Skin weathering: PASS. Subtle -2..+2 shift (83, 263, 244) keeps painted depth; eyes/lips clean.
> Wear: PASS. Kept, hem dust (263), shoulder fade (229, 119), elbow rub (135, 52, 244) read naturally.
> Carried items: PASS. Tin/net cleanly cut on all 8 light looks (264, 94, 62, 25, 229, 244, 119, 83) with no shadow/LOD leaks (08 lower, b); caddy, lid, tassels preserved.
> Stature/feet: PASS. 97–103% scaling clean (a, 08 lower); soles/contact grounded.
> Distinctness: PASS. No duplicates; 62/244 are closest at night, separated by value inversion and height.
> Dark wuxia: PASS. Matte muted dyes fit shuangjin-dark.png and PBZ targets; dry indoors in rain.
>
> Inherited/uncertainty: Pale face vs brown hands persists from standing/05.png (wider at -2 on 83, narrower at +2 on 244), plus earlobe speck, light lid grip and rear hairpin occlusion. Low rainnoon (c) is dim without Lumen GI but complete.
>
> Unaided change (FAIL/BLOCKED to PASS): 08 lower is fixed load-camera aim (Z=93 cm); a top-left offset is 97% height; b bottom is LOD0–2; c bottom-middle is Low rainnoon; lid/earlobe/hairpin match standing/05.png.
>
> Opened (15 images): R02 01–08, a, b, c; standing/05.png; shuangjin-dark.png; field.webp; street.webp; plus required docs, Looks.json, scripts, C++, tests.

## R03 · Model 21

> FAIL on R03 (model 21) variants, rev bf901aa0 (clean, VERSION 0.3.0).
>
> Dyes/masks: PASS. 13 variants clean; 21 matches control; zero bleed onto skin/hair/kerchief/cuffs/facing/basket/peony across Epic/Low/rain/LOD0-2.
> Hair: PASS. 1 black, 2 chestnut, 3 greying keep strands/roots/highlights; 142 darker brows fit Dark wuxia.
> Skin weathering: PASS. -2 (141) to +2 (178) reads naturally across face/neck/arms.
> Wear: PASS. 0 kept, 1 dust (307/181), 2 fade (178/155/37), 3 rub (142/215/28) stay subtle.
> Carried items: PASS. Light loads (141/142/102/155/106/215/307/28/181/127) cleanly cut bouquet/shadow and keep peony; full loads (238/178/37/21) intact.
> Stature/feet: PASS. 97-103% heights sit planted.
> Dark wuxia: PASS. Matte muted cloth fits shuangjin-dark and field/street (106 shifts taupe at night, acceptable).
> Distinctness: FAIL. On 05.png top (37) vs 07.png bottom (21), Epic/Low night cols 2/4, 37's mauve jacket (83687b), dark sash/pine skirt (182a22), black hair and bouquet collapse into 21's rose-brown/olive-green look (looks.py skips night checks on model 21/originals). Fix: re-dye 37 off mauve/dark-green and extend night checks to model 21/originals. Secondary: 215 (04.png bot) and 238 (01.png bot) converge at night (brown skirt/tan sash) but differ by top value/hair/flowers. All other IDs (141/142/178/102/155/106/307/28/181/127) stay distinct.
>
> Inherited/uncertain: Low dark faces, throat crease, peony grip, ear buds and night right-cheek pale line/smudge (c.png top-left equals standing/21.png; unseen at 4.5m). Empty liner (d.png right) looks slightly flat at 55 deg; post hides head/back (in a/b).
>
> Changed from unaided: 07.png bot is control 21; a.png height diff is 101/97/98%; b.png bot 3x is clean 141 LOD0-2; d.png liner is intact (costume.json/resident_loads.py); Low faces/neck/grip match standing/21.png.
>
> Opened (15): R03 01-07.png, a-d.png; standing/21.png; shuangjin-dark.png; field.webp; street.webp.

## R04 · Model 16

> FAIL — R04 variants (model 16; bf901aa02 clean; VERSION 0.3.0).
>
> Dyes/masks: PASS (clean tunic/shawl/trim masks, zero bleed on skin/hair/leather/toggles/sword; 16 on 05.png R1 matches standing/16.png).
> Hair: PASS (black/chestnut/greying clean; greying warms tan at 2850K night on 300, 298, 107, 221, matching control).
> Skin weathering: PASS (-1..+2 natural; eyes/lips/neck clean on a/c.png).
> Wear: PASS (0–3 subtle, no banding).
> Carried items: PASS (no cut; sword/scabbard/tassel intact undyed on all 15 IDs and LOD0–2).
> Stature/feet: PASS (97–103% planted with shadows).
> Distinctness: FAIL — 02.png R2 (299) and 07.png R1 (297) merge at night (cols 2/4) across tunic/shawl/trim (lantern dE 9.9/6.9/9.7; heights 97/98). Fix: shift 299 shawl/trim contrast; add model 16 to looks.py night check.
> Dark wuxia: FAIL — 03.png R2 (301) noon cols 1/3 show an over-bright turquoise tunic (#337774) clashing with shuangjin-dark.png, field.webp, street.webp. Fix: darken/desaturate 301 main to deep muted petrol/slate.
>
> IDs: PASS 16, 67, 90, 107, 123, 140, 188, 221, 228, 298, 300, 302; FAIL 299, 297 (night twins), 301 (noon chroma).
>
> Inherited (standing/16.png, DEC-180): bright hovering left hand, stiff shawl, faceted scarf, forehead/cheek blotches, cropped 24° topknot, rear hem notch, Low-noon shadow, warm night face, background slats.
>
> Uncertainty: no rain panel on standing/16.png leaves c.png matte cloth and bright overcast face unverified vs control (code keeps exposure/roughness unchanged).
>
> Unaided changes: b.png bottom trio is 67 LOD0–2 (clean stability, not duplicate); shared face/mesh/boots permitted (DEC-176); inherited faults confirmed via standing/16.png.
>
> Opened: 15 images (01–08.png, a–c.png, standing/16.png, shuangjin-dark.png, field.webp, street.webp), all assigned docs/specs, Looks.json, wardrobe/hair/loads/capture scripts, Resident C++ and tests.

## R05 · Model 08

> PASS on R05 model 08 (Cook) variants at bf901aa02a (clean, VERSION 0.3.0; editor surfaces only, no packaged play/promotion). All 14 IDs reviewed: 86, 81, 8 (original), 51, 99, 187, 113, 211, 63, 96, 27, 230, 117, 274.
>
> Dyes/masks: PASS. ID 8 matches standing/08.png; 13 variants separate coat, layer, trim cleanly on Epic/Low and LOD0-2 (b bottom), zero bleed onto skin, hair, cap, towel, straps, bamboo, shoes.
> Hair: PASS. Black (230), chestnut (99), greying (187) recolour locks, temples, beard, nape cleanly (a, b, c).
> Skin weathering: PASS. Neutral (230), +2 (99), -1 (187) shift exposed skin subtly (a), keeping eyes, lips, painted depth intact.
> Wear: PASS. Kept (0), dusty shins (274), sun-faded shoulders (211), rubbed waist/elbows (86, 51, 99, 187, 27) read naturally.
> Carried items: PASS. No load cut on 08; steamer, ropes, towel, straps, chopsticks stay intact and undyed.
> Stature/feet: PASS. 97-103% scaling (187 vs 230 in b top) keeps soles planted, contact shadows aligned.
> Distinctness: PASS. All 14 separate at noon/night; no duplicates.
> Dark wuxia: PASS. Matte dyes and sheltered rain read (c) fit shuangjin-dark, field, street.
>
> Inherited (equal on standing/08.png, not excused): chopsticks over straps/grip, sash-frame touch, wavy cap hem, stiff beard tufts, warm hands, stall rim behind shoulder, dim backlit Low noon/rain face.
>
> Unaided FAIL to PASS: b bottom's 3 panels are 230 LOD0-2 (capture_looks.py); fixed cap/towel/straps/shoes are intentional (ART-048, garment_masks.py); night shifts stay distinct (looks.py); other faults match standing/08.png (DEC-180).
>
> Opened 14 images (R05 01-07, a-c; standing/08.png; shuangjin-dark.png; field.webp; street.webp) and required docs, specs, Looks.json, scripts, Resident C++, tests.

## R06 · Model 07

> FAIL on R06 model 07 variants (rev bf901aa02, clean, VERSION 0.3.0).
>
> Dyes/masks: FAIL (ID 180 palette; masks clean across all 14, no skin/hair/scarf/gear bleed).
> Hair: PASS (1/2/3 clean across locks, bun, nape, brows in a, c, d).
> Skin weathering: PASS (-1 on 247 to +2 on 38 natural; depth/freckles kept).
> Wear: PASS (0–3 subtle, no banding).
> Carried items: PASS (272 keeps paddles/lashing matching control; 38 cuts both cleanly across LOD0–2 in b, d keeping yoke/skeins).
> Stature/feet: PASS (97–103% sole-anchored, grounded across all 14 and LOD0–2).
> Distinctness: PASS (all 14 distinct under DEC-176; 273/38 closest at night, separated by trim/hair).
> Dark wuxia: FAIL (ID 180 only).
>
> IDs: 7 matches control; 164, 270, 227, 273, 202, 171, 162, 43, 271, 247, 272, 38 PASS.
> Failure: ID 180 (02.png bottom row, dress/apron/trousers/sash) pairs coal 343d3a, cypress 182a22, indigo 173d5e, crushing layers on Epic night and Low noon/night (weak at Epic noon). Fix: raise 180 layer or trim to mid-value matte cloth (stone, silt, flax).
>
> Inherited (standing/07.png): dyed hands, stiff skein/grip, ID 7 apron stains, single-end rope, stiff scarf tail, faceted brim/cheek cards, soft sole shadows, bun crop, dim Low GI.
> Uncertainty: six light-load IDs (270, 227, 273, 202, 171, 247) are front-only (selector proved on 38); faint d.png armhole dashes are close-up only.
>
> Unaided changes: b.png bottom is LOD0–2 (capture_looks.py); d.png right is carry=1 cut (resident_loads.py); c.png bottom-mid is dry Low rainnoon; mesh faults inherited (standing/07.png, r07.py).
>
> Opened: 15 images (01–07.png, a–d.png, standing/07.png, shuangjin-dark.png, field.webp, street.webp); assigned docs, specs, Looks.json, tools, runtime, tests.

## R07 · Model 12

> PASS (Model 12 Guild Broker R07 editor variants: 133, 124, 287, 46, 191, 288, 98, 12, 60, 170, 289, 58, 210, 42, 56; control 12 preserved on 04 R2; editor scope only).
>
> Dyes/masks: PASS. Clean main/layer/trim separation on all 14 variants; brocade intact; skin, inner collar/cuffs, gold trim, pin, abacus, hip book/tally and shoes undyed.
> Hair: PASS. Black (124/287/60/170/289/56), chestnut (133/46/288/98) and greying (191/58/210/42) hold clean roots, nape, night highlights and LODs (a-c).
> Skin weathering: PASS. Subtle -2 (98) to +1 (124, 191) shift in a preserves painted depth, eyes and lips.
> Wear: PASS. Restrained shin dust (287), shoulder fade (191), waist/elbow rub (46, 60, 210); kept looks clean.
> Carried items: PASS. Abacus preserved on all 15; 08 R2 and b confirm clean right-hip book/tally cut on 98 across LOD0-2 without orphan strap/hole.
> Stature/feet: PASS. 97-103% scale grounded at soles with aligned contact shadows.
> Distinctness: PASS. All 15 distinct by day, separable at night despite warm-lamp compression on 289/124 and 58/12.
> Dark wuxia: PASS. Muted matte dyes, wrist/collar contrast and dry sheltered rain (c) match DEC-169 and PBZ lighting.
>
> Inherited on standing/12.png (unwaived): elbow pinch, chunky pin, warm brows on greying hair, bun crop, dim Low fill (col 3, c rain). Uncertainties: wear 1/3 and non-98 light loads (133/46/191/288/60/210) unseen close-up.
>
> Unaided FAIL to PASS: standing/12.png shows pose, pin, brow, crop, Low dimness inherited; DEC-176 allows shared face; capture_looks.py explains 08 R2 hip framing (98, 103%) and b LOD0-2 parity.
>
> Opened: 15 images (R07 01-08, a-c; standing/12.png; shuangjin-dark.png; field.webp; street.webp); bf901aa02 (clean, 0.3.0), assigned guides, specs, Look/wardrobe/hair/load/capture code, tests.

## R08 · Model 03

> PASS on R08 (model 03 Shipwright variants; editor appearance only; bf901aa02 clean, VERSION 0.3.0).
>
> IDs (01-07): 165, 3, 246, 126, 131, 226, 137, 256, 255, 203, 40, 253, 257, 254.
> Dyes/masks: PASS. Clean jacket/trouser/sash masks; 3 matches control; zero bleed onto skin, hair, headband, cuffs, apron, rivets, gear.
> Hair: PASS. Black, chestnut, greying hold noon/night, Epic/Low. Diagnostic-only: tiny grey fleck on 256 outer left brow (a top-center), unseen at 75 deg.
> Skin weathering: PASS. Natural -1..+2 range; painted depth intact. 257 night lit left cheek (c top-left) shows no worsened blue-black marks vs control; none at 75 deg.
> Wear: PASS. Grounded kept/dust/sun-fade/rub wear.
> Carried items: PASS. Peg/drift bundle cleanly omitted on 246, 226, 137, 203, 257, 254 (d, b LOD0-2), kept on others; adze, tool roll intact.
> Stature/feet: PASS. 97-103% scale; planted soles across presets, rain, LODs.
> Distinctness: PASS. No duplicates noon/night; 255/203 separate via trousers/sash/load.
> Dark wuxia: PASS. Matte dyes fit shuangjin-dark.png and PBZ field/street light.
>
> Inherited (unwaived, standing/03.png): hovering left hand, blocky adze grip, serrated headband hairline, 24 deg topknot crop, shared apron/headband, faint night cheek mottling. Uncertainty: only 257 (weather -1) has night portrait/rain/LODs; Low-night P4 compresses dark trousers.
>
> Changed from unaided FAIL/BLOCKED: 255 noon pegs present against sandbags; height-aligned checks confirm matching hair=3 night beards (weather +2 lowered contrast); standing/03.png proves grip/hand/hairline/crop inherited; garment_masks.py confirms 40 V-neck band; capture_looks.py confirms b LOD0-2 and c rain/night scope.
>
> Opened: 15 images (01-07, a-d; standing/03.png, shuangjin-dark.png, field.webp, street.webp) plus listed docs, specs, Looks.json, wardrobe/hair/loads/capture scripts, Resident subsystem/actor and tests.

## R09 · Model 17

> FAIL (R09, model 17, rev bf901aa02, VERSION 0.3.0).
>
> Dyes/masks: PASS across all 14 IDs (01: 175/128, 02: 145/150, 03: 182/78, 04: 157/163, 05: 151/17 control, 06: 198/166, 07: 176/303). Clean jacket/layer/trim masks; skin, hat, ropes, basket, cuffs, shoes untouched; Low complete; 303 LOD0-2 (b bottom) and rain cloth (c bottom) hold.
> Hair: FAIL. On a.png top-center (303, chestnut, 24 deg) and faintly bottom-center (75 deg shoulder), undyed grey leaks at wearer's left temple (viewer-right, beside outer brow); faint trace on 145 (a top-left, black). Cause: resident_hair.py BRIM allows face17 (Hemp>.999) only at right temple (Rest.x -6.3), blocking +X left temple on Face. Fix: extend face17 to +X temple, rebuild Body/Lock, recheck hair 1-2. Greying (128/157/151/198/166) passes.
> Skin weathering: PASS (-1..+2 keeps painted depth).
> Wear: PASS (kept 175/145/182/151/17; dust 303; faded 78/157/163/176; rubbed 128/150/198/166).
> Carried items: PASS (no cut on 17; fruit, hamper, ropes intact).
> Stature/feet: PASS (97-103% grounded on Epic, Low, LOD0-2).
> Distinctness: PASS (no duplicates; 151/198/166 share mauve lowers/grey hair, 163/176 close at night, separated by jackets/trims).
> Dark wuxia: PASS (muted matte dyes match shuangjin-dark.png and PBZ targets).
>
> Inherited/changes: standing/17.png proves Low-noon brim crush, night chin bounce/dark lowers, mottling/sheen, neck streaks, teeth, ear, faceted brim, fruit/grip/basket faults are inherited (DEC-180); DEC-176 permits shared face/props; b bottom is LOD0-2; height is intentional. Uncertainty: c bottom rain face reads pale vs street.webp with no standing rain control, though weather=+2 only darkens skin.
>
> Opened: 14 images (01-07, a-c, standing/17.png, shuangjin-dark.png, field.webp, street.webp) plus all assigned docs, specs, data, C++/Python sources and tests.

## R10 · Model 04

> FAIL on R10 variants (model 04, bf901aa02, VERSION 0.3.0, clean).
>
> Dyes/masks: PASS. Clean across all 14; no bleed onto skin, hair, cowl, boots, rope or props; 4 (06.png top) matches standing/04.png.
> Hair: PASS. Black, chestnut (259, 33, 77, 185) and greying (258, 262) show matched roots, highlights, clean lids.
> Skin weathering: PASS. -2..+2 keep noon/night depth; rain attribution uncertain below.
> Wear: PASS. Kept, dust, sun fade, rub (261, 4.5m only) read organically.
> Carried items: PASS. Light loads (120, 261, 104, 259, 33, 65, 224) keep dispatch; b.png top/d.png show knife/hangers cleanly cut on 104 vs 258.
> Stature/feet: PASS. 97-103% heights (104/259 to 77/260) planted across Epic, Low, rain, LOD0-2.
> Distinctness: PASS. All 14 distinct; closest 259 (03.png top)/34 (05.png top) share 182a22, differing in skirt value, hair, height, carry.
> Dark wuxia: FAIL.
> 120 (01.png top, noon, hood/skirt/trousers): monochrome green (345e46/617559); shift layer to dark neutral or mute main.
> 185 (06.png bottom, a.png center, noon, skirt/sleeves/hood): lilac 83687b + teal 245751 reads pastel; darken/desaturate main.
> 262 (07.png bottom, noon, trousers): 83687b lifts pastel pink-lilac over light base; darken layer to muted plum/charcoal.
>
> Inherited/uncertainties: hairline, wisps, rear arm, flared hood, waxy/lumpy skirt (d.png), violet cheek mark match standing/04.png (intent unresolved). 104 (-2) reads chalky in c.png rainnoon without rain control vs +8-10% G/B lift; temper negative weather. d.png pole spares knife.
>
> Unaided changes: b.png bottom LOD0-2 (look_packets.py); 104 cut carry=1 (resident_loads.py); boots undyed per garment_masks.py; model faults inherited (standing/04.png); 259/34 distinct (Looks.json).
>
> Opened: 01.png-07.png, a.png-d.png, standing/04.png, shuangjin-dark.png, field.webp, street.webp (15 images), assigned docs/specs/code/tests.

## R11 · Model 06

> FAIL on R11 model 06 variants (bf901aa02, clean tree, VERSION 0.3.0; PROC-004, DEC-169/176/180, ART-048, AC-016-018).
>
> Dyes/masks: PASS. Smock, trousers, collar, sash, ties dye cleanly on all 13 variants, no skin/prop bleed; ID 6 (03.png bottom) matches standing/06.png.
> Hair: PASS at player views (74 black, 84 chestnut, 172 greying on a.png/b.png). Diagnostic: a.png top-left (74, hair=1) adds dark viewer-right mustache blotch absent on standing/06.png; soften resident_hair.py beds() threshold for 06.
> Skin weathering: PASS (-1 on 84 to +2 on 74 natural; eyes/lips clean).
> Wear: PASS (kept 149/193, dust 266/267, fade 265/268/30/190, rub 172/74/269/84/235 subtle).
> Carried items: PASS (no cut; hat, fish creel, rope, cloth intact across LOD0-LOD2).
> Stature/feet: PASS (97-103% grounded; b.png 172 vs 74 clean; LODs stable).
> Distinctness: PASS (no duplicates among 6, 30, 74, 84, 149, 172, 190, 193, 235, 265, 266, 267, 268, 269; night pairs separate via trousers/sash).
> Dark wuxia: FAIL. 84 (06.png top, a.png middle) pairs plum smock with green collar/sash, reading costumey at 4.5m and shoulder; 269 (04.png bottom col 1) puts pastel lilac-mauve trousers under purple. Fix in look_outfits.py: ground 84 trim/main and 269 trousers to matte earth/slate/stone per shuangjin-dark.png.
>
> Changes from unaided and inherited: standing/06.png proves faceted hat/jaw, hat normals, chin halo, earlobe notch, temple gap, armhole dots, ID 6 shin dust (03.png bottom col 1), night shift, Low shade are inherited; b.png bottom is 74 LOD0-LOD2, not repeats. Uncertainty: c.png bottom-middle (rain Low) confirms completeness only, with heavy shadow crush and no rain-Low control.
>
> Opened: 01-07.png, a/b/c.png, standing/06.png, shuangjin-dark.png, field.webp, street.webp (14 images); listed docs, Looks.json, scripts, C++ runtime, tests.

## R12 · Model 13

> PASS on R12 model 13 variants (control 13; 64, 101, 290, 136, 29, 36, 186, 116, 95, 222, 114, 110, 41) at bf901aa02 (clean, VERSION 0.3.0; editor review).
>
> Dyes/masks: PASS. Control 13 matches standing/13.png; 13 variants dye jacket, apron/skirt, sash cleanly across Epic/Low noon/night/rain and LOD0-2 without bleeding onto skin, collar, cuffs, cord, shoes, hair, or tray.
> Hair: PASS. Black, chestnut, greying keep strands, roots, moving highlights.
> Skin weathering: PASS. -2 (41) to +2 (222) shifts exposed skin naturally, keeping painted depth, eyes, lips.
> Wear: PASS. Kept (0), dusty shins (1: 290, 95), faded shoulders (2: 222), rubbed waist/elbows (3: 186, 114) read cleanly.
> Carried items: PASS. Light loads (64, 290, 29, 186, 116, 95, 114, 110) omit tea service across presets/LOD0-2, keeping lacquer tray, brass rim, grip; full loads stay intact.
> Stature/feet: PASS. 97-103% heights stay grounded.
> Distinctness: PASS. No duplicates; 29/110 closest at night, differs in cinnamon vs plum skirt.
> Dark wuxia: PASS. Muted matte palettes fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainties: Right-ear-only earring and cuff proximity (a, c, d) inherit from standing/13.png and R2; faint empty-tray AO (a, d) is unseen at 4.5m; Low rain (c) is dim without Lumen but readable; 11/14 lack close/back views (§9).
>
> Unaided change (FAIL->PASS): DEC-176 allows face/cut reuse; standing/13.png proves earring inherited; capture_looks.py explains b bottom (LOD0-2) and c bottom (rain); Looks.json confirms separation.
>
> Opened (15): R12/01-07.png, a-d.png, standing/13.png, shuangjin-dark.png, field.webp, street.webp. Refs: docs/README, vision, scope, decisions, art-direction, visual-fidelity, city-life-contract, phantom-blade-zero, character-model-standard, npc-baseline, character-art.md, ShuangjinR2/README, v0.4.0 (ART-048, AC-016-018), v0.4.0-technical-spec §9, Looks.json, looks.py, resident_wardrobe/hair/loads.py, garment_masks.py, Resident subsystem/actor/tests, capture_looks.py.

## R13 · Model 20

> FAIL on R13 (model 20, WaterCarrier; rev bf901aa02, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: FAIL (masks clean, zero bleed onto skin/vest/cuffs/wraps/sandals/tools; ID 138 palette fails).
> Hair: PASS (black 73, chestnut 103, greying 306 clean at crown/temples/nape; darker brows deliberate per resident_hair.py).
> Skin weathering: PASS (-1 103, +1 73, +2 306 natural, off eyes/lips).
> Wear: PASS (0-3 kept/dust/sun/rub subtle, no striping).
> Carried items: PASS (no cut; rope, ladle, back barrel match standing/20.png).
> Stature/feet: PASS (97-103% grounded across noon, night, rain, Epic/Low, LOD0-2).
> Distinctness: PASS (all 14 IDs—20, 245, 306, 249, 130, 195, 223, 73, 138, 168, 103, 146, 53, 61—separate; 20 matches control).
> Dark wuxia: FAIL (12 variants fit; 138 collapses).
>
> Failure: 05.png top row (ID 138), waist sash/torso/trousers in all 4 panels (worst Epic/Low night, cols 2 and 4). Slate shirt (323b4e, L* 24.8) and navy sash (173d5e, L* 24.7) merge by day and crush with dark trousers (352028) into near-black at night. Fix: lift 138 sash to muted ash/flax (L*>=45) and/or lighten trousers to mid khaki/grey.
>
> Inherited (equal on standing/20.png): faceted ear/collar, chest specular, hand/rope-end overlap, ladle/single-strap barrel, warm night skin.
>
> Changes from unaided: b.png bottom confirmed as ID 73 LOD0-2 (capture_looks.py); a.png height shift/bun crop as 103/98/97% scale (Looks.json); darker brows deliberate (resident_hair.py); rain sandal softness as overcast/Low (street.webp); teal/brown pairs distinct. Uncertainty: editor-only scope; b.png LOD micro-detail small at 4.5m.
>
> Opened: R13/01-07.png, a.png, b.png, c.png, standing/20.png, shuangjin-dark.png, field.webp, street.webp (14 images); required docs, specs, Looks.json, scripts, C++, 41 passing Python tests.

## R14 · Model 18

> PASS on R14 model 18 (Weaver) variants (editor review, rev bf901aa02, VERSION 0.3.0; IDs 304, 179, 169, 205, 153, 174, 197, 112, 18, 189, 160, 184, 201, 144).
>
> Dyes/masks: PASS. Control 18 (05-top) matches standing/18.png. All 13 variants dye jacket, apron+skirt, and cuffs/sash/hem cleanly across Epic/Low noon/night and rain (c); collar, skin, hair, patch, shoes, shuttle, and kit stay untinted.
> Hair: PASS. Black (169,153,112,184,201), chestnut (174,197,189,144), greying (304,179,205,160) keep strands, roots, brows, and comb clean (a-d).
> Skin weathering: PASS. -1 to +2 shifts (a, c) preserve painted depth, eyes, lips.
> Wear: PASS. Kept (0), dusty hem (1: 304), faded shoulders (2: 174,197,184), rubbed waist/elbows (3: 179,205,160,144) stay grounded without striping (a, b, d).
> Carried items: PASS. Light loads (304,169,174,197,189,201,144) cleanly omit mending kit/loop with no holes or shadow ghosts (d, b LOD0-2); full loads keep kit; all retain shuttle/thread.
> Stature/feet: PASS. 97-103% heights (160/201 shortest, 112/184 tallest) stay planted.
> Distinctness: PASS. All 14 separate by day; dark skirts (197,112,189,160,144) compress mildly at night without duplicates.
> Dark wuxia: PASS. Matte earth/slate/pine/plum dyes and rain fit shuangjin-dark.png, field.webp, street.webp.
>
> Change from unaided (Revise to PASS): standing/18.png, r18.py, ShuangjinR2/README.md, garment_masks.py, Looks.json, capture_looks.py confirm ear/hair clipping, hunched shoulders, night glare, stiff thread, pale Rope stitches, and lower inner-collar edge are inherited on DEC-180 model 18 (a crops lower than 18.png; clean at 75 deg). DEC-176 allows face reuse; 05-top is 18; b bottom is 197 LOD0-2; d frames hip kit (cropping bun).
>
> Inherited/uncertainty: inherited faults remain unwaived; editor stills exclude motion, crowds, packaged play.
>
> Opened: 15 images (R14 01-07, a-d; standing/18.png; shuangjin-dark.png; field.webp; street.webp), all assigned docs/specs/code, 41 passing tests.

## R15 · Model 09

> FAIL on R15 model 09 (IDs 148, 31, 277, 100, 275, 279, 167, 71, 194, 278, 48, 129, 276; 07.png bot 9 matches standing/09.png).
>
> Dyes/masks: FAIL. Contrasting trims expose ragged sawtooth facing edges at front collar/clasp and back neck (75 deg a.png bot-mid/right 71/129, c.png top-right 71, d.png 100/71, portraits; hidden dark-on-dark on standing/09.png). In d.png right (71), an unmasked red sliver peeks above rear beige sash. Fix: clean facing mask in T_SJ2_Inspector_Garment.png (or merge facing into coat) and extend upper-back sash mask.
> Distinctness: FAIL. 01.png top (148, indigo/pearl) and 03.png top (275, rain/oat) read as near-twins at night/Low (pale trims match; only strap differs). Others separate cleanly. Fix: give one dark trim or shift coat hue.
> Hair: PASS (100/71/129 black/chestnut/greying match roots/brows/nape).
> Skin weathering: PASS (-2..+2 clean on face/hands).
> Wear: PASS (0..3 subtle, grounded).
> Carried items: PASS (light 148/31/277/167/71/194/278 cleanly omit case/strap across LOD0-2; full 100/275/279/48/129/276/9 and belt/scales preserved).
> Stature/feet: PASS (97-103% grounded soles).
> Dark wuxia: PASS (matte palettes fit board/targets; 278 near light edge).
>
> Inherited/uncertainty: Standing-handoff ragged dark patches on lit left shoulder at night persist (c.png top-right 71; 02-07 col 2, clearest on 277/278/71), equally on standing/09.png. Scale grip, strap-sash clip, wedge goatee, armpit pinch, back seam, ear ties, and dim Low interiors (c.png bot-right rainnoon completeness-only) are inherited.
>
> Unaided change: Kept FAIL, narrowed to mask/distinctness; standing/09.png proved grip/strap/goatee/seam/ties inherited, capture_looks.py confirmed b.png bot is LOD0-2 and d.png cap crop is fixed load-camera.
>
> Opened: 15 images (01-07, a-d, standing/09.png, shuangjin-dark.png, field.webp, street.webp); git bf901aa02, VERSION 0.3.0, all required docs/specs/code/tests.

## R16 · Model 22

> FAIL on R16 variants (model 22: 248, 22, 242, 243; bf901aa02, clean, v0.3.0).
>
> Dyes/masks: FAIL. Absent on standing/22.png: (1) 242 (a.png r1c3, r2c3 75 deg, faint 02.png r1c1-2): pale-beige upper collar cuts into dark clove shirt under beard, from r22.py hardcoded beige after resident_wardrobe.body and/or clipped shirt mask; fix: tint r22.py fill by Layer (or run upstream) and complete T_SJ2_Attendant_Garment.png shirt mask. (2) 248 (a.png r1c1, faint r2c1): red-brown trim bleeds blotches onto pearl inner collar beside viewer-left lapel (subtle 243 a.png r1c2); fix: tighten collar/shirt weights.
> Hair: PASS (248 black, 243 chestnut, 242 greying; clean hairlines).
> Skin weathering: PASS (242 -1, 243/248 +1 natural; eyes/lips clean).
> Wear: PASS (242 kept, 243 dusty shins, 248 faded shoulders; dry in c.png rain).
> Carried items: PASS (248/242 preserve case/bell/cord/crown; 243 cleanly drops case/sticks/cap on d.png right, b.png bottom LOD0-2, keeping bell/cord).
> Stature/feet: PASS (248/22 100%, 242 103%, 243 97%; grounded soles, Epic/Low).
> Distinctness: PASS (four distinct noon/night, Epic/Low; night sage 242 still separates from 248 pine, 22 stone).
> Dark wuxia: PASS (matte palettes fit shuangjin-dark.png, field.webp, street.webp; hands legible).
>
> Inherited/uncertain: night wall shadow omits crown/pin on control/variants equally (r22.py); crown gloss (c.png r1c1), dark brows/mustache, ear wisps, backlit backs (b.png top; weave dim) match standing/22.png. Uncertain: dotted seam, 243 right shoulder (c.png r1c2; no night-shoulder control).
>
> Unaided changes: 243 cut and b.png bottom 3x now PASS (Looks.json/resident_loads.py carry=1; capture_looks.py LOD0-2); gloss/brows/wisps/backs inherited (standing/22.png); 242 collar split confirmed FAIL (r22.py).
>
> Opened: 01.png, 02.png, a.png, b.png, c.png, d.png, standing/22.png, shuangjin-dark.png, field.webp, street.webp; required docs, specs, Looks.json, scripts, actor/subsystem, tests.

## R17 · Model 10

> PASS on R17 model 10 variants (editor appearance only; no packaged play or baseline promotion).
>
> IDs 282, 75, 57, 199, 284, 281, 280, control 10, 232, 115, 283, 66, 68, 79:
> Dyes/masks: PASS. Clean vest/layer/trim splits (01-07, a-d); inner collar, cuffs, skin, hair, cord, shoes, props stay undyed.
> Hair: PASS. Black (57/199/280/283/68/79), chestnut (282/281/115/66), greying (75/284/232) preserve roots, brows, strands, sheen (a-c).
> Skin weathering: PASS. Smooth -2..+2 range (79/115/75 in a) preserves painted depth, clean eyes/lips.
> Wear: PASS. Subtle dust (281/283), shoulder fade (75), waist/elbow rub (66); kept IDs clean.
> Carried items: PASS. Manifest cleanly cut on 282/199/280/115/66/68 with intact cloth/cord and LOD0-2 continuity (b, d); brush, seal, tally preserved on all 14, manifest intact on remaining 8.
> Stature/feet: PASS. 97-103% heights stay grounded with sole contact on Epic/Low.
> Distinctness: PASS. No duplicates; closest night pair (115/79) separates in vest value, skirt hue, hair, load; 284 is tonal yet distinct.
> Dark wuxia: PASS. Matte dyes and dark skirts (115/232) fit shuangjin-dark and both PBZ targets; pale cuffs keep hands legible; sheltered rain stays dry (c).
>
> Inherited (equal on standing/10.png, unwaived): brush grip/loop, stiff book fingers, sharp bang tips, viewer-right ear peek, tight bun crops, Low letterboxing, backlit b-levels dimness.
> Uncertainty: wear 1/3 shown only at 4.5 m; no motion/crowd spacing.
> Change from unaided: FAIL to PASS; standing/10.png, DEC-176/180, Looks.json, resident_wardrobe/hair/loads.py and capture_looks.py confirmed pose/hair/crop/letterbox faults are inherited or fixed-camera, b bottom is 115 LOD0-2, c bottom is sheltered rainnoon, and palettes do not duplicate.
> Opened (15 images): 01-07, a-d, standing/10.png, shuangjin-dark.png, field.webp, street.webp; rev bf901aa02 (clean), VERSION 0.3.0, assigned docs/specs/code/tests.

## R18 · Model 01

> PASS (R18 Model 01 Porter variants, editor pass only; bf901aa02 clean, VERSION 0.3.0).
>
> Dyes/masks: PASS. Clean jacket, trouser, sash/cuff dyes across 01-08 (35/154, 173/1, 159/125, 251/55, 152/72, 147/88, 59/252, 44); ID 1 matches control. Zero bleed onto skin, collar, kerchief, pads, ropes, patch, wraps, sandals, or crate on Epic/Low, rain (c), backs (b), LOD0-2 (b).
> Hair: PASS. Black (88), chestnut (35), greying (173) read cleanly on sideburns, nape, brows (a, b, c); subtle at 4.5 m under kerchief.
> Skin weathering: PASS. Sheltered (-1: 88) vs sun-weathered (+2: 35, 173) shifts face, neck, hands cleanly without seams or eye/lip bleed (a, c).
> Wear: PASS. Modes 0 (1, 154, 88, 59), 1 dust (251, 72, 147), 2 fade (173, 55), 3 rub (35, 159, 125, 152, 252, 44) read clean.
> Carried items: PASS. No load cut on Model 01; harness, pads, crate preserved.
> Stature/feet: PASS. 97-103% height (88/251 to 173/44) reads in fixed views (a, b); soles grounded Epic/Low/rain.
> Distinctness: PASS. All 15 IDs stay distinct noon/night (125/72 and 159/152 separate by value/trim).
> Dark wuxia: PASS. Matte, muted work palettes fit shuangjin-dark, field, street without plastic gloss.
>
> Changed from unaided FAIL to PASS: standing/01.png, Looks.json, look_packets.py, ShuangjinR2/README.md, DEC-176/180, ART-048 show hand/rope clipping, Pilot overlap, pillar, night crush, cheek dirt/specular, and asymmetric shoe are inherited; a-top is stature/hair/weathering; b-bot is LOD0-2 parity.
>
> Inherited/uncertainties: Inherited control faults stay unwaived; wear/hair subtle at 4.5 m; editor stills only.
>
> Opened: 15 images (R18 01-08, a, b, c; standing/01.png; shuangjin-dark.png; field.webp; street.webp) plus all assigned docs, specs, data, tools, C++ actor/subsystem, and tests.

## R19 · Model 24

> PASS on R19 (model 24) variants 213, 219, 239; control 24 preserved (editor appearance only, no packaged play or baseline promotion).
>
> Dyes/masks: PASS. 213 (straw/petrol/madder), 219 (indigo/raisin/wine), 239 (lac/bistre/cord), 24 untouched: cloth-only dye, zero bleed on skin, lamellar, leather, hat, brass, or glaive across Epic/Low, day/night/rain, and LODs.
> Hair: PASS. 213 black (1), 219 chestnut (2), 239 greying (3) shade cards, brows, and nape cleanly.
> Skin weathering: PASS. Subtle 219 (0), 213 (+1), 239 (+2) shift preserves face depth, eyes, and lips.
> Wear: PASS. 219 kept (0), 239 sun-faded shoulders (2), 213 rubbed waist/elbows (3) read naturally.
> Carried items: PASS (preserved, no load cut). Lamellar, glaive, tassel, belt gear, and grip stay intact across IDs and LODs.
> Stature/feet: PASS. Fixed cameras verify 97% (219), 100% (24), 101% (213), 103% (239) with grounded soles and polearm.
> Distinctness: PASS. All four separate clearly by day and remain distinct at night (219's dark indigo skirt separates via mauve drape and chestnut hair).
> Dark wuxia: PASS. Matte muted cloth and wet/metal shading fit DEC-169 and both PBZ targets.
>
> Inherited (equal on standing/24.png, unwaived): hovering curled left hand, stiff hem, mild hat faceting, clumpy goatee tips, Low-night skirt crush. Uncertainty: 213 back uncaptured (capture_looks.py samples min/max heights 219/239); no motion/crowd proof.
>
> Unaided BLOCKED to PASS: DEC-176 allows repeated faces; 01.png row 2 is control 24 (portraits/back in standing/24.png); a.png confirms scaling; b.png bottom confirms LOD0-2; pose/hem/hat/beard quirks match standing/24.png.
>
> Opened: bf901aa02a3a (clean), VERSION 0.3.0, assigned docs/specs, Looks.json, wardrobe/hair/load/capture scripts, Resident C++/tests; 9 images (01.png, 02.png, a.png, b.png, c.png, standing/24.png, shuangjin-dark.png, field.webp, street.webp).

## R20 · Model 15

> FAIL on R20 model 15 variants (editor review, bf901aa02, VERSION 0.3.0).
>
> Dyes/masks: FAIL. Across all 13 variants (296/295/97/294/204/70/122/200/132/292/82/293/139; control 15 on 03 top matches standing/15.png), the coat's left sleeve end stays undyed khaki (8A8169), visible at the left elbow in 75-degree views: a bottom (97/82/122), b top (122/97), c top-right (97). garment_charts.py reserves 15 ("sleeve end") as keep, though cast/15/costume.json builds Left sleeve end as coat Linen 8A8169. Fix: unreserve and map model 15 left sleeve end to main (not trim), regenerate garments.json, rebuild Tile, recapture. Other cloth, collar, mend, skin, metal, tools mask cleanly.
> Hair: PASS (black 295/97/204/70/132, chestnut 294/200/82/139, greying 296/15/122/292/293; clean cards/roots/brows).
> Skin weathering: PASS (-1..+2 subtle on a; preserves face depth/eyes/lips).
> Wear: PASS (dust 97/294/292, fade 204/82, rub 296/132).
> Carried items: PASS (no cut; staff and hip bindings preserved across all 14 IDs, Epic/Low, b LOD0-2).
> Stature/feet: PASS (97-103% clear between 122 and 97; soles/staff planted).
> Distinctness: PASS (all 14 distinct noon/night, Epic/Low; mild night closeness on 295/292/293/139 separates via sash/hair).
> Dark wuxia: PASS (muted matte dyes fit shuangjin-dark.png, field.webp, street.webp).
>
> Inherited/uncertainty: standing/15.png confirms cropped portrait bun, right-earlobe stud (r15.py), stepped hairline, and tight rear-sash hand are inherited; missing standing rainnoon control leaves c bottom pale face uncertain (likely inherited brightness/sky fill).
> Change from unaided: Flipped provisional PASS to FAIL: standing/15.png, costume.json, and garment_charts.py prove the khaki left-elbow cuff is a mask regression; other unaided flags are inherited or b LOD0-2.
> Opened: all 14 images (01-07.png, a/b/c.png, standing/15.png, shuangjin-dark.png, field.webp, street.webp) plus all assigned docs, specs, data, tools, C++, tests.

## R21 · Model 23

> FAIL on R21 (model 23 SignalKeeper, rev bf901aa02, VERSION 0.3.0, clean).
>
> Verdicts:
> Dyes/masks: PASS. Clean tunic/layer/trim and fray-card separation; no bleed onto skin, hair, cap, leather, metal, boots, tools (Epic/Low, LOD0-2, rain).
> Hair: PASS. Black (217), chestnut (206), greying (308) clean on locks, nape, bun (a/b/c).
> Skin weathering: PASS. -1 (217) to +2 (206/308) shifts exposed skin naturally; eyes/lids/depth intact.
> Wear: PASS. Levels 0-3 (kept, dust, fade, rub) read subtly without banding.
> Carried items: PASS. No cut on 23; baton, rack/spools, bell, rope, grips intact.
> Stature/feet: PASS. 97-103% heights keep planted soles and shadows (presets/LODs).
> Distinctness: PASS. All 14 IDs distinct (206 nears 308 at night; darker tunic/sash separates).
> Dark wuxia: FAIL on 206, 240; PASS on control 23 and 236, 250, 308, 208, 233, 310, 309, 207, 214, 209, 217.
>
> Failures:
> 240 (03.png top cols 1/3, tunic/cape/trousers): light lilac #83687b tunic over dusty rose #794847 reads pastel/low-contrast vs shuangjin-dark.png. Fix: replace #83687b with darker matte charcoal, slate, or umber.
> 206 (07.png top cols 1-4; a.png middle, cape/trousers vs tunic): light lilac #83687b layer over green #254b30 tunic breaks Dark wuxia and warms toward 308 at night. Fix: replace #83687b with darker taupe, slate, or brown clear of 308 at night.
>
> Inherited/changes/uncertainty: Chin band, dark cape holes, rope bend, rack standoff match standing/23.png and ShuangjinR2 README (reclassified inherited from unaided); b.png bottom is clean LOD0-2 parity on 308 (capture_looks.py); 05.png bottom is control 23 (Looks.json). Uncertainty: backs 217/308, rain/LODs 308 only.
>
> Opened: 14 images (01-07, a-c, standing/23.png, shuangjin-dark.png, field.webp, street.webp) plus required docs, Looks.json, tools, C++ resident files, tests.

## R22 · Model 19

> PASS: R22 model 19 variants (editor appearance only; no packaged play or baseline promotion).
>
> IDs (01–07 top/bot): 196, 54, 26, 220, 158, 305, 177, 118, 109, 192, 39, 32, 19, 69.
> Dyes/masks: PASS. Clean main/layer/trim separation on all 13 variants (19 matches control); no bleed on skin, hair, cap, apron, patches, sandals, jar, or drill; rain holds (c). Quiet trims on 192 (05 bot) and 39 (06 top) stay at or above control 19.
> Hair: PASS. Black (196/39/69), chestnut (26/305/177/118), greying (54/220/158/109/192/32), and original silver (19) render cleanly (a/b/c) without root ghosting or lid/lip tint.
> Skin weathering: PASS. Subtle -1..+2 range (109/69/26 in a) keeps painted depth, eyes, and lips clean.
> Wear: PASS. Kept (54/177/109/39/19), dust (305), sun fade (220/158), and rub (196/26/118/192/32/69) read naturally.
> Carried items: PASS. Belt roll/tools cleanly cut (no stubs, holes, or shadows) at 196/54/220/158/177/118/69 (d, b LOD0–2, c) and preserved at 26/305/109/192/39/32/19; jar and drill intact on all.
> Stature/feet: PASS. 97–103% scaling stays planted on soles.
> Distinctness: PASS. All 14 IDs stay distinct noon/night (looks.py/test_looks pass).
> Dark wuxia: PASS. Matte restrained palettes fit shuangjin-dark.png, field.webp, and street.webp.
>
> Inherited (equal on standing/19.png): Low noon shadow (col 3), apron gloss spot, loose jar fingertips, drill near goatee, angled left sandal, dark control 19.
> Uncertainty: Wear 1/2 viewed at 4.5 m only; editor scope only.
> Unaided change: Reversed FAIL to PASS via standing/19.png, Looks.json, capture_looks.py, DEC-176, DEC-180 (07 top is control 19; b bottom is 69 LOD0–2; col 3 shadow and shared head/props are inherited/permitted).
> Opened: bf901aa02 (clean, VERSION 0.3.0), all required guides/specs/code/tests; 15 images (01–07, a–d, standing/19.png, shuangjin-dark.png, field.webp, street.webp).

## R23 · Model 11

> PASS on R23 Model 11 variants (editor review only, no packaged play/baseline promotion; bf901aa02 clean, VERSION 0.3.0).
>
> IDs (01-07): 216, 237, 47, 156, 11, 49, 92, 286, 161, 143, 76, 285, 241, 234.
> Dyes/masks: PASS. Control 11 (03 R1) matches standing/11.png. All 13 dye coat, skirt/trousers, vent lining cleanly without bleed onto skin, eyes, hair, cap, leather, collar, plates, boots, saber; quilting, rain (c 216), LOD0-2 (b bottom 216) hold Epic/Low.
> Hair: PASS. Black (216), chestnut (234 temples/brows), greying (161 nape/temples) clean; front greying subtle under cap.
> Skin weathering: PASS. -1 (92, 234) to +2 (216, 237, 161, 76) preserve painted depth/eyes (no -2 on 11).
> Wear: PASS. Kept 0 (11, 49, 92, 286, 143, 234), dust 1 (156, 285), fade 2 (237, 161, 76), rub 3 (216, 47, 241) natural.
> Carried items: PASS. No load cut (carry=0); saber, token, cord, plates intact.
> Stature/feet: PASS. 97% (161, 285) to 103% (216, 76) grounded Epic/Low, LODs.
> Distinctness: PASS. No duplicates; 156/143, 76/234, 11/286 separate day/night (lamplight narrows 11/286 hue; chest value separates).
> Dark wuxia: PASS. All 14 match shuangjin-dark.png, field.webp, street.webp muted matte cloth; dark skirts (76, 241) readable.
>
> Inherited (equal on standing/11.png): hand/saber contact, absent scabbard strap, nostril smudge, night chin blotch, cap faceting, stiff capelet, overlit night hand. Uncertainty: close/rear/rain/LOD sample 216, 234, 161.
>
> Change (FAIL->PASS): standing/11.png shows mesh/lighting faults inherited (DEC-180); capture_looks.py confirms b bottom is LOD0-2; DEC-176/ART-048 cover shared face/trim; Looks.json, looks.py --check, shaders, C++, tests verify all 14.
>
> Opened: 14 images (R23 01-07.png, a-c.png; standing/11.png; shuangjin-dark.png; field.webp; street.webp); required repo docs, character-art.md, ShuangjinR2 README, v0.4.0 specs, Looks.json, tools, C++, tests.

## R24 · Model 02

> PASS on model 02 R24 variants (IDs 45, 87, 231; control 2 unchanged; editor review only).
>
> Dyes/masks: PASS. ID 2 matches standing/02.png; 45 (teal/charcoal/flax), 87 (russet/stone/slate), 231 (olive/indigo/plum) dye smock, trousers, sash cleanly across Epic/Low, noon/night, rain (231); zero bleed on skin, hair, straw, hat, coil, sandals.
> Hair: PASS. 45 black, 87 chestnut, 231 greying match roots, brows, backs (45, 231), night, LOD0-2 (231).
> Skin weathering: PASS. Subtle warm tan on 87 (+1), 45/231 (+2) vs 2 (0) preserves depth, eyes, lips.
> Wear: PASS. Kept (2, 87), shoulder fade (45, wear 2), waist/elbow rub (231, wear 3) stay subtle without bands (wear 1 unused).
> Carried items: PASS. Fid and strap removed on 87, 231 with coil intact and zero ghosts (d right, b LOD0-2); preserved on 2, 45 (d left).
> Stature/feet: PASS. 87 (97%), 2/231 (100%), 45 (102%) stay grounded with clean shadows.
> Distinctness: PASS. IDs 2, 45, 87, 231 separate clearly day/night, Epic/Low (DEC-176 allows recurring face/cape).
> Dark wuxia: PASS. Matte midtones fit DEC-169, shuangjin-dark.png, field.webp, street.webp; 45 teal is punchiest at noon (02 bottom, b top-left) yet matte within petrol-teal guidance.
>
> Inherited/uncertainty: Inward left iris, chin-strap clip/jaw gap, lumpy hat weave, straw/coil/sash contact, night warmth/dark pants match standing/02.png (DEC-180). No paler wedge before right ear vs control in front views (a, c); side profile absent.
>
> Unaided change: FAIL to PASS; face/strap/straw/fid items match standing/02.png (45 carry=0), b bottom row is 231 LOD0-2, a middle drop is 87 at 97%.
>
> Opened: bf901aa02a3a (clean), VERSION 0.3.0, assigned docs/specs/code/tests; 10 images: R24 01/02/a/b/c/d.png, standing/02.png, shuangjin-dark.png, field.webp, street.webp.
