# Comparison · Art Reviewer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## R01 · Model 21

> FAIL on R01 (model 21 variants; rev ef7b93ca4, VERSION 0.3.0).
>
> IDs: 155, 181, 37, 106, 102, 141, 28, 238, 178, 142, 127, 215, 307, control 21.
> Dyes/masks: PASS. Jacket, skirt/apron, and facing/cuffs/sash dye cleanly without bleeding onto skin, hair, kerchief, basket, peony, or shoes; hold in rain (c.png) and LOD0–2 (b.png).
> Hair: FAIL. Greying (hair=3) on 142 (05.png R2, a.png col 3) and 215 (06.png R2) reads black at 75° and barely streaks at 24° (a.png top-right). Chestnut (hair=2) on 155 (01.png R1), 106 (02.png R2), 28 (04.png R1), 178 (05.png R1, a.png col 2, b.png top-left), 307 (07.png R1) nearly merges with black at 75°. Cause: resident_wardrobe.py sets Mode 3 Share=0.24 (<0.5 Hrt.g mip mean in materials.py, zeroing silver at distance) and Mode 2 luma below DarkFrom (crushed by Dark=0.2). Fix: higher/mip-safe Mode 3 grey share and relaxed Dark on Mode 2.
> Skin weathering: PASS (-2 to +2 natural on bare skin).
> Wear: PASS (dust 181/307, fade 155/37/178, rub 28/142/215).
> Carried items: PASS (10 light loads cleanly empty basket, peony kept; 37/238/178/21 intact).
> Stature/feet: PASS (97–103%, grounded soles).
> Distinctness: PASS (no duplicates; 155/21 closest).
> Dark wuxia: PASS (matte muted dyes match board/targets).
>
> Inherited (equal on standing/21.png, no waiver): unheld peony, strapless basket, Low-noon shadow, throat creases, braid gap, faint night right-cheek line/smudge (persists equally on c.png top-left 141). Uncertainty: extra views sample 141/178/142; editor-only, unpacked.
>
> Unaided changes: Retracted b.png repeat fault (confirmed LOD0–2 of 141) and reclassified grip/basket/shadow/neck issues as inherited via standing/21.png; caught hair failure from Looks.json and shader trace.
>
> Opened: 01–07.png, a/b/c.png, standing/21.png, shuangjin-dark.png, field.webp, street.webp (14/14 readable); required docs, specs, Looks.json, wardrobe/load/material/capture/runtime code, tests.

## R02 · Model 09

> FAIL on R02 (model 09) variants.
>
> Dyes/masks: FAIL. Non-cloth clean, 9 (07R2) matches control; linen collar/cuffs in trim with 2.2x lift turn red trim pastel pink on 129 (03R2, a col 3), 31 (06R1), 278 (06R2); dark trim muddies cuffs on 276 (04R2), 167 (05R2). Fix: exclude linen lining from trim.
> Hair: FAIL. Black (279, 194, 100, 277, 167, 31) and chestnut (148, 71, 276, 278) pass; greying (hair=3) reads black on 129 (03R2, a col 3), 275 (02R2), 48 (07R1) as r09 RootTone/TipTone (.24/.34) crushes silver. Fix: exempt Mode=3 silver from dark scaling.
> Skin weathering: PASS (-2..+2 clean on 100/129/71 (a) and all rows).
> Wear: PASS (dust 275/71/278, fade 129/167, rub 148, kept clean; 71 dry indoors in rain, c).
> Carried items: PASS (case/strap cleanly cut on all 7 light IDs in front, b back/LOD0-2, c; full loads/belt/scales intact).
> Stature/feet: PASS (97-103% grounded, sole contact across Epic/Low/LOD0-2).
> Distinctness: FAIL. Coat hides layer trousers: 279 (01R1)/100 (03R1) purple/tan twins; 31 (06R1)/278 (06R2) night twins. Fix: separate main/trim/load directly.
> Dark wuxia: FAIL. Pink cuffs/collars (129/31/278) and pastel coats on 279 (01R1) and 275 (02R2) clash with shuangjin-dark.png/street.webp; darken main dyes.
>
> Inherited/changes: Night ragged dark left-shoulder patches persist equally on standing/09.png and variants (c top-right). Scale/hand clipping, strap overlap, collar seam, darker mustache vs goatee are inherited. Unaided revised (standing/09.png, DEC-176, Looks.json): shared face/pose allowed; b bottom is 71 LOD0-2; 07R2 is control 9; hair=3 failure and pink-trim leak attributed. Editor-only scope.
>
> Opened (ef7b93ca4, VERSION 0.3.0): 01-07.png, a-c.png, standing/09.png, shuangjin-dark.png, field.webp, street.webp (all readable); assigned docs, Looks.json, wardrobe/loads/capture code, tests.

## R03 · Model 18

> FAIL on R03 (model 18 Weaver; ef7b93ca4, VERSION 0.3.0; IDs 18, 112, 144, 153, 160, 169, 174, 179, 184, 189, 197, 201, 205, 304).
>
> Verdicts:
> Dyes/masks: FAIL on 201/160 chroma/value; mask isolation PASS (non-cloth clean; 05 R2 matches control 18).
> Hair: FAIL on greying (160, 179, 205, 304); black/chestnut PASS.
> Skin weathering: PASS (-1..+2 across 201, 160, 197 keeps painted depth; -2 unused).
> Wear: PASS across 0–3 (dust, fade, rub natural).
> Carried items: PASS; light loads (144, 169, 174, 189, 197, 201, 304) omit kit cleanly (LOD0–2 on b), keeping shuttle/thread; full loads intact.
> Stature/feet: PASS (97–103% grounded on Epic/Low, rain, LODs).
> Distinctness: PASS (14 unique palettes; DEC-176 permits shared face/mesh).
> Dark wuxia: FAIL.
>
> Failures:
> 1. Greying hair: 160 (07 R1; a col 3 crown/bun; b top-left rear), 179 (01 R1), 304 (04 R1), 205 (06 R1) show stark white-on-black striping vs standing/18.png. Fix: raise Mode 3 base and soften contrast in resident_wardrobe.py locks().
> 2. Teal dyes: 201 (04 R2, a col 1 RIVER jacket) and 160 (07 R1, b top-left TEAL skirt/apron) read too bright/saturated vs shuangjin-dark.png, field.webp, street.webp. Fix: darken/desaturate RIVER/TEAL in look_outfits.py or curb Tile dye lift.
>
> Inherited (equal on standing/18.png): center-part scalp/card gap, viewer-left inner-collar seam, left-hand/thread gap/aliasing, tall-bun portrait crop, dark night crush. Uncertainty: 304 dust seen at 4.5m only.
>
> Changed from unaided: b triple-panel is passing LOD0–2 (197); face/mesh reuse permitted (DEC-176); collar/scalp/hand/bun/night moved to inherited (standing/18.png, ShuangjinR2/README.md); added 201/160 Dark wuxia fail.
>
> Opened: 14/14 images (01–07, a–c, standing/18.png, shuangjin-dark.png, field.webp, street.webp) plus required docs, Looks.json, wardrobe/loads/capture/runtime code/tests.

## R04 · Model 22

> FAIL on R04 model 22 variants (243, 248, 242; control 22 matches standing/22.png).
>
> Dyes/masks: FAIL. Masks spare skin/metal/leather/boots/gear on all IDs, but robes over-brighten: 242 (02.png R2 cols 1-4, a.png col 3) reads chalky sky-blue noon, pale sage night; 248 (02.png R1 cols 1-4) overly bright green; 243 (01.png R2) slightly bright terracotta. resident_wardrobe.py DYE Reference 0.045/0.035 lifts 22's bright robe ~2x linearly (plus 242's 53748b). Fix: normalize Reference to base robe; darken 242/248 dyes.
> Hair: FAIL. 243 chestnut exposes pale-grey forehead/temple band (c.png top-left/right, a.png col 2, 01.png R2 col 2); faint trace on 248 (a.png top-left); 242 passes. locks() tints cards; body() leaves 22's grey Msk.b scalp untinted. Fix: tint Msk.b by HairTone in resident_wardrobe.body().
> Skin weathering: PASS (248/243 +1, 242 -1 subtle; depth intact).
> Wear: PASS (243 dusty shins, 248 faded shoulders; 22/242 kept; wear 3 unused).
> Carried items: PASS (243 cleanly cuts hip case/sticks/cap across front/back/Epic/Low/LOD0-2, keeps bell/cord; 22/248/242 keep gear; crown/pin intact).
> Stature/feet: PASS (243 97%, 248 100%, 242 103%, grounded soles).
> Distinctness: PASS (four distinct looks, DEC-176).
> Dark wuxia: FAIL (242 sky-blue/sage, 248 bright green clash with shuangjin-dark.png, street.webp, field.webp).
>
> Inherited/uncertainty: Night shadow omits crown/pin equally on 22/243/248/242 (01/02 cols 2/4, c.png top-right); backlit backs (b.png top), crown crops (a.png 1/3), grip match control. Editor stills only; wear 3 untested.
>
> Unaided changes: Cleared b.png repeats (243 LOD0-2), missing hip case (243 carry=1), shared face (DEC-176), crown crops (height), dim rainnoon (sheltered dry) via standing/22.png, Looks.json, resident_loads.py, capture_looks.py.
>
> Opened (9/9): 01.png, 02.png, a.png, b.png, c.png, standing/22.png, shuangjin-dark.png, field.webp, street.webp; ef7b93ca (0.3.0), required docs/specs/code/tests; no review folders.

## R05 · Model 04

> FAIL on R05 variants (model 04 Den runner; IDs 104/261/258/77/259/33/4/224/262/34/185/260/65/120; original 4 on 04 R1 matches standing/04.png).
>
> Dyes/masks: FAIL. Sheet a top-right (258), top-left (104), bottom-right (258 shoulder) and c top-left (104 night) show a jagged dark sawtooth strip on the upper front inner neck cowl under the chin; standing/04.png is smooth. Exposed by lighter layer dyes at the garment_masks.py cowl/head edge (T_SJ2_Runner_Garment.png). Fix: extend/smooth cowl layer mask to upper collar fold without skin bleed; re-verify 258/104. Skin/leather/metal/dispatch protection, Epic/Low and rain hold.
> Hair: PASS (strands/highlight kept; chestnut 77/259/33/185 and greying 258/262 subtle at 4.5 m).
> Skin weathering: PASS (-2..+2 clean; 104 weather=-2 slightly pale/cool in c rainnoon).
> Wear: PASS (0/1/2/3 natural across all IDs).
> Carried items: PASS (knife/hangers cleanly cut on 104/261/259/33/224/65/120 through Epic/Low and b LOD0-2; dispatch kept; full gear kept on 258/77/4/262/34/185/260).
> Stature/feet: PASS (97-103%, soles planted).
> Distinctness: PASS (no duplicates; 262/185 closest at night, clear at noon).
> Dark wuxia: PASS (261 noon teal, 259 blue near upper chroma/value edge).
>
> Inherited/uncertainty: Hairline notch, right-hip bulge, elbow lining, bun crop (height>=100) and violet-brown cheek mark (wearer's right / viewer's left; faint shadow opposite) match standing/04.png (cooler at -2, warmer at +2). Unverified close-up: cowl on light-layer 77/33/262/65.
>
> Changes from unaided: b bottom is 104 LOD0-2 (capture_looks.py), omitted knife is carry=1 (resident_loads.py), dye-only reuse is DEC-176, hairline/hip/elbow are inherited (standing/04.png); collar sawtooth confirmed variant-exposed.
>
> Opened: 14 readable images (R05 01-07/a/b/c, standing/04.png, shuangjin-dark.png, field.webp, street.webp); rev ef7b93ca4, VERSION 0.3.0, all assigned docs, Looks.json, looks.py, resident_wardrobe.py, resident_loads.py, garment_masks.py, Resident actor/subsystem, tests, capture_looks.py.

## R06 · Model 24

> FAIL on R06 model 24 variants (control 24 matches standing/24.png).
>
> Dyes/masks: FAIL. Armor, leather, metal, hat and skin masks hold cleanly, but DYE contrast lift turns 239 pastel mint/lilac/peach (02.png r2, a.png col 3, b.png top-right/bottom, c.png), lifts 219's coat to cornflower blue (01.png r1, b.png top-left), and turns inner collars pink/peach on 213/219/239 (a.png top).
> Hair: FAIL. 213 black and 219 chestnut pass (a.png col 1-2); 239 (hair=3 greying) reads jet-black, darker than 24 (02.png r2, a.png col 3, c.png top).
> Skin weathering: PASS (natural 0/+1/+2 on 219/213/239; eyes, lips, depth intact).
> Wear: FAIL. 213 wear=3 passes subtly (01.png r2); 239 wear=2 (+0.055 fade) bleaches wrap/chest pastel lilac/mint (02.png r2, a.png col 3, b.png top-right, c.png).
> Carried items: PASS (no cut; polearm, tassel, grip, plates, hat intact on 219/213/24/239).
> Stature/feet: PASS (97/101/100/103% scaling clean; soles/polearm grounded on Epic/Low, day/night/rain, backs, LOD0-2).
> Distinctness: PASS (219/213/24/239 distinct; mild 219/24 night overlap fine; 239 LOD0-2 steady in b.png bottom).
> Dark wuxia: FAIL (239 mint/lilac/peach even in rain vs street.webp, bright blue 219, pink collars clash with shuangjin-dark.png, field.webp, DEC-169).
>
> Fixes: Raise Mode=3 greying share/value past Dark=.2 in resident_wardrobe.py; cap DYE contrast on lifted coats/collars, lower wear=2 offset, darken 239 in look_outfits.py.
> Inherited/uncertainty: Close-up hat faceting and beard-card edges match standing/24.png (inherited). Editor-only scope; 213 lacks back/rain/LOD views.
> Change from unaided: Provisional PASS to FAIL via Looks.json (239 hair=3) and shuangjin-dark.png/street.webp/DEC-169 (pastel dyes/wear); b.png bottom resolved as LOD0-2; DEC-176 covers reused face.
> Opened: 01.png, 02.png, a.png, b.png, c.png, standing/24.png, shuangjin-dark.png, field.webp, street.webp (9/9 readable), plus repo docs/specs/code/tests at ef7b93ca (VERSION 0.3.0).

## R07 · Model 14

> FAIL on R07 (model 14) variants.
>
> Verdicts (all 14 IDs: 01-top 50, 01-bot 212, 02-top 14 control, 02-bot 108, 03-top 91, 03-bot 89, 04-top 121, 04-bot 225, 05-top 291, 05-bot 93, 06-top 111, 06-bot 134, 07-top 85, 07-bot 218):
> - Dyes/masks: PASS (all 13 variants and control 14; clean coat/layer/trim separation on Epic/Low, noon/night/rain, LOD0-2; zero bleed onto skin/leather/metal/props/shoes).
> - Hair: FAIL (all 13 variants: every row except 02-top 14). Visible at 75-deg player lens (01-07 Epic/Low, a-bottom 85/225/89, c-shoulder/rain 89) and portraits (a-top, c-top-left): forehead hairline halo, brows, and mustache/goatee underlay stay silver-white against black/chestnut/greying Lock cards. Fix: tint Face/Body painted hairline/brows/beard bed by HairTone in resident_wardrobe.body before Face HairIsSkin clears Msk.b.
> - Skin weathering: PASS (-2 on 89 to +2 on 225 keep painted depth).
> - Wear: PASS (0 kept; 1 dust 291; 2 fade 111; 3 rub 108/91/225/93).
> - Carried items: PASS (pouch/contents cleanly cut on 212/108/89/291/134/85/218 across LOD0-2; kept on 50/14/91/121/225/93/111; cross-belt/lantern/brush intact).
> - Stature/feet: PASS (97-103%, all 14 grounded).
> - Distinctness: PASS (all 14 distinct; mild night narrowing on 50/121 and silt lowers on 111/134 stay separable).
> - Dark wuxia: PASS (matte cloth fits shuangjin-dark/field/street; 291 teal and 89 plum sit near the brighter chroma edge).
>
> Inherited on standing/14.png (unwaived): bulky left cuff, brush crowding goatee, unlit night lantern, dark original 14. Editor surface scope only.
>
> Change from unaided: Kept FAIL, isolated to hair regression via standing/14.png and resident_wardrobe.py; cleared shared mesh (DEC-176), b-bottom LOD0-2 strip (capture_looks.py), sheltered dry rain/pale face (ReadShelter, weather=-2), and pouch cuts (resident_loads.py).
>
> Opened (rev ef7b93ca4, VERSION 0.3.0): all 14 images (01-07, a, b, c, standing/14.png, shuangjin-dark.png, field.webp, street.webp; zero unreadable) and all assigned docs, Looks.json, wardrobe/loads/capture scripts, actor/subsystem/tests.

## R08 · Model 06

> FAIL on R08 (model 06 FishSeller, ef7b93ca4, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: FAIL (masks clean, zero bleed; DYE contrast lift above Reference 0.045 in resident_wardrobe.py and vivid hexes break six looks).
> Hair: FAIL (clean shading, but chestnut 84 and greying 172 read black like 74 in a/b under hat shade; lift chestnut past Lock Dark clamp, raise greying Share floor).
> Skin weathering: PASS (natural -1/+1/+2 across 84/172/74 in a, c).
> Wear: PASS (kept 6/149/193, dust 266/267, fade 30/190/265/268, rub 74/84/172/235/269).
> Carried items: PASS (no cut; creel, rope, cloth, hat, apron intact across presets, rain, LOD0-2).
> Stature/feet: PASS (97-103% scales cleanly, planted soles).
> Distinctness: PASS (14 distinct looks).
> Dark wuxia: FAIL (six looks break shuangjin-dark.png and PBZ targets).
>
> Passing IDs: 6 (03 R2, control), 30 (02 R2), 74 (06 R1, a/b/c), 172 (04 R1, a/b), 193 (01 R1), 235 (02 R1, slightly bright noon blue), 266 (07 R1), 267 (06 R2).
> Failing IDs: 190 (05 R2 trousers 8f634b read bare lumpy flesh, worst night; use dark earth/slate); 268 (01 R2 smock 337774 synthetic cyan; darken/mute); 265 (03 R1 trousers 6f4b68 pastel lavender; darken/mute); 269 (04 R2 smock/trousers 4b334a/345e46 garish purple/green; mute green); 149 (05 R1 smock/trousers 53748b/235f63 bright sky/aqua; darken/mute); 84 (07 R2 trousers 36385b vivid royal-blue; clamp DYE lift, mute indigo).
>
> Inherited (standing/06.png): flat goatee, stiff collar, hat-rim lip, chalky shin wear on 6, warm-night blue shift.
> Changed from unaided: b bottom cleared as 74 LOD0-2 (capture_looks.py); goatee/collar/shin wear inherited (standing/06.png); hair 2/3 unreadable added (Looks.json, a/b, materials.py).
>
> Opened (14/14 readable): R08 01-07/a/b/c, standing/06.png, shuangjin-dark.png, field.webp, street.webp, plus all assigned docs, specs, data, code, tests.

## R09 · Model 02

> FAIL on R09 model 02 variants (IDs 231, 87, 45 vs control 2; rev ef7b93c, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: FAIL (masks PASS, zero bleed across Body/Tile, Epic/Low, LOD0-2; dyes FAIL on value/chroma).
> Hair: FAIL.
> Skin weathering: PASS (0 on 2, +1 on 87, +2 on 45/231; eyes/lips clean).
> Wear: PASS (87 kept, 45 fade mostly under cape, 231 soft waist/cuff rub; c.png rain clean).
> Carried items: PASS (fid/strap cleanly removed on 87/231, kept on 45/2; shoulder coil preserved).
> Stature/feet: PASS (87=97%, 231/2=100%, 45=102%; soles grounded across Epic/Low, LOD0-2).
> Distinctness: PASS (all four IDs clearly distinct).
> Dark wuxia: FAIL.
>
> Failures:
> 1. Hair: 87 chestnut (a.png top-mid, 01.png row 2) reads black because M_SJ2_Lock multiplies warm (.105,.046,.027) by Dark=0.2 below DarkFrom=0.16; 231 greying (a.png top-right, b.png top-right ponytail) reads near-black at player/back views. Fix: compensate Mode 2 for Dark and raise Mode 3 silver floor in resident_wardrobe.locks / M_SJ2_Lock.
> 2. Dyes/Dark wuxia: 45 teal smock (02.png row 1, a.png col 1, b.png top-left) reads vivid turquoise; 231 sage smock (01.png row 1, c.png rain) reads pale mint; 87 rose smock and stone trousers (01.png row 2) read pastel/off-white vs shuangjin-dark.png and street.webp. Fix: deepen values and mute chroma in Looks.json or tune DYE lift.
>
> Inherited and changes:
> Jaw-strap gaps, eye gaze, shoulder lining sliver, warm night quay-lamp light, and straw/hat weave match standing/02.png equally. Right-ear side wedge is unconfirmed without a profile; front matches control. Unaided b.png bottom and a.png mid flags cleared as LOD0-2 (231) and 97% stature (87) via capture_looks.py and Looks.json.
>
> Opened 9/9 images: 01.png, 02.png, a.png, b.png, c.png, standing/02.png, shuangjin-dark.png, field.webp, street.webp; required docs, code, and tests reviewed.

## R10 · Model 03

> FAIL on R10 model 03 variants (ef7b93ca4, VERSION 0.3.0).
>
> Dyes/masks: PASS. Clean cloth masks on all 14 IDs, zero bleed on skin, leather, metal or tools; ID 3 (03 bot) matches control.
> Hair: FAIL. On hair 1,2 (131, 253, 226, 254, 126, 137, 165, 256, 257), undyed grey Body shell shows pale jagged fringes at headband top and bun tie (a top-left/mid, bot-left; c top-left); r03 WhiskerEven greys whiskers (256 grey-taupe beard, 257 frosted brows). Fix: tint Body Msk.b by HairTone (resident_wardrobe.py); gate WhiskerEven to hair 0,3 (materials.py).
> Skin weathering: PASS (-1/0/+2 shift across 257, 256, 40).
> Wear: PASS (0–3 dust, fade, rub clean on Epic/Low).
> Carried items: PASS (pegs/drift cut on 246, 203, 226, 254, 137, 257; kept on 131, 40, 253, 3, 126, 255, 165, 256; adze/roll intact across LOD0–2).
> Stature/feet: PASS (97–103% grounded, Epic/Low).
> Distinctness: PASS (14 IDs distinct by day; slight night overlap 203/255).
> Dark wuxia: FAIL. ID 257 (07 bot, a left, b right/bot, c all) purple with contrast-boosted bright green trim and mint pants clashes with shuangjin-dark and PBZ targets; 226 (04 top) pants mildly vivid. Fix: mute 257 dyes in look_outfits.py, cap trim lift.
>
> Inherited: faint night left-cheek mottling (c top-left, unobtrusive at 4.5m), axe-sack overlap (01–07), roll-sash contact (b top), muddy night apron match standing/03.
> Unaided changes: b bot cleared as LOD0–2 parity (capture_looks.py); axe/roll inherited (standing/03); matte rain cloth cleared (character-art); headband seam confirmed regression.
> Uncertainty: editor stills only; motion, spacing, packaged play untested.
> Opened: 14 readable images (01–07, a, b, c; standing/03.png; shuangjin-dark.png; field.webp; street.webp) plus required docs, specs, Looks.json, scripts, tests.

## R11 · Model 08

> FAIL on R11 (model 08 variants).
>
> Verdicts:
> Dyes/masks: PASS (clean separation across cloth, skin, cap, shoes, props, LODs, rain; shader contrast over-lifts pale aprons).
> Hair: PASS (a, b nape show 230 black, 99 chestnut, 187 greying; minor dark mustache underlay on 99).
> Skin weathering: PASS (a shows -1 on 187, 0 on 230, +2 on 99 without eye/lip bleed).
> Wear: PASS (0: 96/117/8/230/63/113/81; 1 shins: 274; 2 shoulders: 211; 3 waist/elbows: 86/99/187/51/27; mild waist band on 27).
> Carried items: PASS (no cut; chopsticks, towel, straps, carrier preserved across all 14 looks, LODs, rain).
> Stature/feet: PASS (97-103% grounded, aligned sole shadows on Epic/Low).
> Distinctness: PASS (02 R2 control 8 matches standing 08; all 13 variants distinct).
> Dark wuxia: FAIL.
>
> Failures:
> 03.png R2 (ID 274, noon cols 1, 3, apron/trousers/cuffs/sash): plum tunic, lifted bright sky-blue apron/trousers and green cuffs/sash clash with shuangjin-dark.png and DEC-169. Fix: use muted dark earth/neutral layer/trim in look_outfits.py and cap apron lift in resident_wardrobe.py.
> 05.png R2 (ID 51, noon cols 1, 3, apron/trousers): 808b90 over-lifts icy-pale; darken/warm layer dye. (ID 230 green on 04.png R1/b borderline vivid at noon, fine in rain/night.)
>
> Inherited/uncertainty: 08.png confirms chopstick grip, cap brim, stiff beard tufts, pack/sash contact, Low/rain dimness and counter prop are inherited; b bottom confirmed LOD0-2 of 230; no uncertainty.
>
> Change from unaided: Provisional PASS revised to FAIL via shuangjin-dark.png, character-art.md, Looks.json, resident_wardrobe.py (274/51 palette); 08.png cleared inherited faults and b LODs.
>
> Opened (ef7b93ca4, VERSION 0.3.0): 14 images (01-07, a-c, 08.png, shuangjin-dark.png, field.webp, street.webp) plus assigned guides, specs, Looks.json, wardrobe/load/capture tools, Resident actor/subsystem and tests.

## R12 · Model 11

> FAIL on R12 (model 11) variants.
>
> Verdicts (IDs 241, 76, 11, 285, 156, 216, 234, 286, 49, 143, 161, 92, 237, 47):
> Dyes/masks: FAIL. Skin, cap, leather, metal stay clean and original 11 (02T) matches control, but all 13 variants (01T-07B except 02T; a, b top, c top) dye inner collars/cuffs salmon-pink and lapels brick-red via oxblood trim, while layer lining turns side vents pale on 49 (05T), 143 (05B). Fix: keep collar/cuffs neutral linen, facing dark, vents on trim.
> Hair: PASS (subtle under cap; faint chestnut/grey on a 234/161, dark nape on b).
> Skin weathering: PASS (a 234 vs 216/161; depth/eyes intact).
> Wear: PASS (kept, dust 285/156, fade 76/161/237, rub 241/216/47).
> Carried items: PASS (no cut; saber, token, finial intact on Epic, Low, rain, LOD0-2).
> Stature/feet: PASS (97-103% on b 161/216, 01-07; soles grounded).
> Distinctness: PASS (14 distinct by day; night narrows 156/49, 76/47, 241/143, 161/237).
> Dark wuxia: FAIL. Pink collars/cuffs across 13 variants plus light/bright coats on 76 (01B), 156 (03T), 286 (04B), 49 (05T), 237 (07T) drift from shuangjin-dark, standing/11, street, field. Fix: darken/desaturate those dyes; restore neutral collars/cuffs.
>
> Inherited (equal on standing/11, unwaived): arm-guard flip, floating mantle flaps, back hilt clip, seam pinch, nostril smudge, faceted brim, hot night face, splayed fingers. Uncertainty: hair barely reads at 4.5m.
>
> From unaided: Reclassified mesh/light faults inherited (standing/11); cleared face reuse (DEC-176), b LOD0-2 (capture_looks.py), a top-left crop (103% height, Looks.json); traced collar/vent defects to garment_masks.py, character-art.md.
>
> Opened: 14 readable images (01-07, a-c, standing/11, shuangjin-dark, field, street) and assigned docs, specs, data, C++, tools, tests at ef7b93ca (0.3.0).

## R13 · Model 12

> FAIL (model 12 variants; carried-item cut BLOCKED). Rev ef7b93ca4, VERSION 0.3.0. All 15 images opened: R13 01-08, a, b, c; standing/12.png; shuangjin-dark.png; field.webp; street.webp.
>
> IDs: 60(01T), 289(01B), 288(02T), 170(02B), 42(03T), 210(03B), 56(04T), 124(04B), 287(05T), 133(05B), 58(06T), 98(06B/a/b/c), 46(07T), 191(07B/a), 12(08).
>
> Dyes/masks: PASS. Clean main/layer/trim masks across 14 variants and rainnoon (c); skin, eyes, gold trim, hairpin, shoes, abacus, original 12 intact.
> Hair: PASS. Black, chestnut, greying keep strands and highlights (greying subtle at 4.5m).
> Skin weathering: PASS. Natural -2..+1 shift (56/98 paler; 42/124/287/191 warmer); painted depth kept.
> Wear: PASS. Subtle dust(287), sun fade(191), rub(60/210/46); no banding.
> Carried items: BLOCKED. Abacus intact across all IDs and LOD0-2 (b bottom); right-hip book/tally cut (60/288/210/133/98/46/191) occluded by right sleeve (01-08, a, b bottom, c) and torso (b top, standing/12). Fix: unobstructed right-hip carry 0/1 view.
> Stature/feet: PASS. 97-103% heights stay grounded with scaled sole contact across presets/LOD0-2.
> Distinctness: FAIL. 56(04T) and 46(07T) converge to near-twins in night panels 2/4 (dark green robe, tan trim); 60(01T)/289(01B) close mauve cousins. Fix: shift 46/56 trim value/hue; widen 60/289 contrast.
> Dark wuxia: FAIL. 170(02B, main 337774) reads overly bright turquoise (noon) and vivid emerald (night) vs shuangjin-dark.png and street.webp. Fix: darken/desaturate 170 main toward muted slate-pine.
>
> Inherited (standing/12.png): right-temple hairline gap, bun specks, elbow/sleeve stiffness, left-wrist cuff edge, Low-noon dimness, tight portrait crop (more on 103% 98). Uncertainty: right-hip load visibility in motion.
>
> Changes from unaided: b bottom confirmed LOD0-2 PASS; shared face/pose permitted (DEC-176); hairline/specks/pose/cuff/dimness reclassified inherited via standing/12.png; load cut marked BLOCKED.

## R14 · Model 07

> FAIL on R14 (model 07; rev ef7b93ca4, VERSION 0.3.0).
>
> Dyes/masks: PASS. All 14 IDs (7, 38, 43, 162, 164, 171, 180, 202, 227, 247, 270, 271, 272, 273) dye tunic, apron/trousers, collar/sash cleanly on Epic/Low, noon/night/rain without bleed onto skin, hair, wrap, yoke, skeins, shoes.
> Hair: FAIL. Black (43/162/180/247/271/273) and chestnut (38/164/202/270) read cleanly. Greying (hair=3: 272 03-bot/a-top-right/b-top-left, 227 04-top, 171 05-bot) fails: faint bangs specks only in a-top-right, collapsing to black at 75° (Mode==3 Share=0.24 < ~0.5 lower Hrt.g mips). Fix: raise Mode==3 silver share or add mip-safe greying in resident_wardrobe.py/materials.py.
> Skin weathering: PASS. Natural -1..+2 range in a-top (247, 272, 38) vs control 7; painted depth intact.
> Wear: PASS. Clean wear 0 (7/162/247), 1 shins (270/273), 2 shoulders (38/171/202/271), 3 waist/elbows (43/164/180/227/272).
> Carried items: PASS. Full loads intact (b-top-left 272); light loads (38/171/202/227/247/270/273) cleanly cut rear paddles/lashing, keeping yoke, skeins, grip across LOD0–2 (b-top-right, b-bot 38).
> Stature/feet: PASS. 97–103% scaling and SoleContact stay grounded across Epic/Low, rain (c-bot), LOD0–2.
> Distinctness: PASS. All 14 palettes separate cleanly across settings.
> Dark wuxia: FAIL. 162 (06-top, main 337774) reads bright teal at noon and vivid emerald-green at night vs shuangjin-dark.png and street.webp. Fix: darken/desaturate 162 main in look_outfits.py.
>
> Inherited (standing/07.png): blue-dyed hands, stiff skein grip, 02-top (7) apron stain, b pillar, c-top-left jaw hair gap.
> Changed from unaided: b-bot is 38 LOD0–2 (not repeats), 02-top is control 7, blue hands/pillar are inherited (standing/07.png, Looks.json, capture_looks.py); hair=3 collapse newly diagnosed.
> Opened: all 14 images (01–07, a–c, standing/07.png, shuangjin-dark.png, field.webp, street.webp), required guides, specs, Looks.json, wardrobe/load/capture code, tests.

## R15 · Model 20

> FAIL on R15 (model 20) variants.
>
> Dyes/masks: FAIL. Masks isolate shirt, trousers, cuffs/sash cleanly with no bleed onto vest, headband, skin, hair, props; 20 (05t) matches control. Yet shirt/cuffs lift well above authored targets, splitting bright salmon/pale cuffs from dark sashes on 146 (02t), 61 (04t), 249 (06t), 223 (03t), 53 (04b), 245 (07t).
> Dark wuxia: FAIL. Versus shuangjin-dark, street, field, shirts/cuffs read too bright, pastel or saturated on 103 (03b, a mid: sky-blue/green), 306 (05b, a right, b top-left: pink), 245 (07t: mint), 168 (02b), 249 (06t: vivid green), 146 (02t: teal/salmon cuffs), 195 (07b: bright blue), 53 (04b: pastel pants). 130 (01t), 73 (01b, a left, b, c), 223 (03t), 61 (04t), 138 (06b) sit closer, still light.
> Hair: PASS (1-3 clean, subtle under headband).
> Skin weathering: PASS (-1 to +2 clean).
> Wear: PASS (0-3 clean; fade 2 pales 146/245/195 shoulders).
> Carried items: PASS (no cut; rope, ladle, barrel preserved).
> Stature/feet: PASS (97-103% grounded across presets, rain, b LOD0-2).
> Distinctness: PASS (14 distinct; 130/195, 146/249 narrow at night).
>
> Fix: Normalize resident_wardrobe.py DYE Reference per garment luminance (or clamp contrast near 1.0) so light shirt/cuffs keep dark matte values matching sashes; darken 53's celadon pants.
>
> Change/inherited: Revised unaided PASS to FAIL via shuangjin-dark, Looks.json, resident_wardrobe.py (fixed 0.045/0.035 Reference lifts shirt/cuffs up to 2.2x). Rope, ladle, night sclera, chest gloss, rear leg stain (starker on 73) inherit from standing/20.png; vest/headband invariance, b LODs confirmed intentional.
>
> Opened (14/14): 01-07, a, b, c, standing/20.png, shuangjin-dark.png, field.webp, street.webp; repo docs/specs/code/tests at ef7b93ca4 (v0.3.0).

## R16 · Model 01

> FAIL on R16 model 01 variants (ef7b93ca4, VERSION 0.3.0; editor surface review).
>
> Dyes/masks: PASS mask isolation (clean off skin/leather/rope/crate/kerchief/wraps/sandals/patch, Epic/Low, LOD0-2); FAIL dye calibration.
> Hair: PASS (1/2/3 black/chestnut/greying subtle on brows/temples/nape in a/b top; faint at 4.5m under kerchief, no defects).
> Skin weathering: PASS (88 paler than control 1; 35/173 tanned cleanly, no eye/lip bleed).
> Wear: PASS (0: 154/88/59; 1 dust: 251/72/147; 2 fade: 173/55; 3 rub: 252/44/152/125/35/159).
> Carried items: PASS (no cut; yoke, ropes, grip, crate preserved in b).
> Stature/feet: PASS (97-103% visible in a/b; soles grounded across Epic/Low, rain, LODs).
> Distinctness: PASS (all 15 distinct; 03 top is control 1; closest 44/147 differ in trousers).
> Dark wuxia: FAIL. Clean: 1, 252, 72, 152, 125, 88. Borderline noon: 55, 154, 147, 35. Fail: 173 (02 top, a col 3, b top-right/bottom, c all; bright emerald jacket worsened by wear=2, clashes in rain/dock), 44 (04 top; powdery sky-blue jacket), 251 (01 top; pastel mauve trousers), 59 (08 row 1; vivid teal trousers), 159 (07 top; bright tan jacket, vivid green trousers). Fix: lower dye luma/chroma in Looks.json and Tile contrast lift in resident_wardrobe.py.
>
> Inherited (on standing/01.png): background NPC tangent, pillar crop, yoke facet, face dirt, open/closed shoe mismatch, dark Low-night legs. Uncertainty: 12 looks lack extra views; unpacked editor only.
>
> Unaided PASS changed to FAIL against controls, shuangjin-dark.png, field.webp, street.webp, DEC-169 and AC-018; b bottom cleared as 173 LOD0-2 via capture_looks.py; staging/yoke/night legs reclassified inherited.
>
> Opened all 15 images (01-08, a-c, standing/01.png, shuangjin-dark.png, field.webp, street.webp) and required docs/code/tests; none missing.

## R17 · Model 16

> FAIL (R17, model 16 Escort; ef7b93c, VERSION 0.3.0). Opened all 15 images (01-08, a-c, standing/16.png, shuangjin-dark.png, field.webp, street.webp) plus required guides, v0.4.0 specs, Looks.json, tools, code, tests.
>
> Verdicts (16, 67, 90, 107, 123, 140, 188, 221, 228, 297-302):
> Dyes/masks: PASS (clean separation; skin, hair, boots, metal, leather, sword untouched).
> Dark wuxia: FAIL. Epic/Low noon: 301 (02 r2 coat) and 302 (01 r1 mantle/hem) pop bright synthetic teal; 299 (04 r1 coat/mantle) reads pastel pink-plum (228, 07 r2, slightly bright blue). Fix: mute 337774, 235f63, 6f4b68/a38480 in look_outfits.py or cap DYE lift in resident_wardrobe.py. Others fit shuangjin-dark.png.
> Hair: FAIL. Hair=2 chestnut (123, 188, 297, 301) and hair=3 greying (107, 221, 298, 300) read near-black at 4.5 m, faint even in a top-mid/right; hair=1 passes. Fix: raise chestnut tone and silver share in resident_wardrobe.py locks().
> Skin weathering: PASS (-1..+2 natural in a; depth/eyes/lips intact).
> Wear: PASS (0-3 clean; wear=2 mildly pales 298, 301 shoulders).
> Carried items: PASS (no cut; sword/tassel intact across IDs, b LOD0-2).
> Stature/feet: PASS (97-103% grounded across Epic/Low, b LOD0-2; 103% crops topknot in a top-left).
> Distinctness: PASS (15 distinct looks; no duplicates).
>
> Inherited/uncertainty: standing/16.png matches 05 r2 (16), proving stiff cape, clawed hand, rear scabbard clip, wrist seam (accented on 67 b top-right), boxy boots, hairline/temple strand, glassy eyes, cheek mottling are inherited. c bottom (67 rain) shows chalky skin and dry boots vs street.webp; lacking a standing rain control, attribution stays uncertain.
>
> Unaided delta: Reclassified face reuse (DEC-176), 05 r2 (control 16), b bottom (67 LOD0-2, PASS), inherited faults via standing/16.png; added hair=2/3 failure via Looks.json, a.

## R18 · Model 10

> FAIL on R18 variants (model 10 Scribe, rev ef7b93ca4, VERSION 0.3.0).
>
> Dyes/masks: PASS. Clean vest, skirt/sleeves, and collar/facing/sash separation on all 14 IDs; no bleed onto skin, hair, shoes, or props. Original 10 (06 bottom) matches control.
> Hair: PASS. Black (280,283,79,199,57,68), chestnut (115,66,282,281), greying (75,232,284) keep strands/sheen; greying reads in portrait (a right), subtle at 4.5m.
> Skin weathering: PASS. -2/-1 (79,115,57,282,284,68), 0 (280,199,66,10), +1/+2 (283,232,75,281) keep painted depth without tinting eyes/lips.
> Wear: PASS. Kept (280,115,79,199,232,282,57,10,284,68), dusty shins (283,281), sun-faded shoulders (75), rubbed waist/elbows (66) read naturally.
> Carried items: PASS. Left-hip manifest cleanly cut on 280,115,199,66,282,68 (including 115 LOD0-2 in b) and kept on 283,79,75,232,57,281,10,284; brush, ledger, seal, tally intact.
> Stature/feet: PASS. 97-103% scaling (115,284 shortest; 75,281 tallest) stays sole-grounded with aligned contact shadows.
> Distinctness: FAIL. 280 (01 top) and 57 (05 bottom) read as near-duplicates across all 4 panels, worst in Epic/Low night (cols 2,4): dominant skirt/sleeves are pale cream (9a9991/ad9e8b), collar/sash are maroon (5a2e38/59282a), dark blue/teal vests merge in lamplight, hair/wear/height match. Fix: re-dye 280 or 57 in look_outfits.py with a distinct darker layer dye, non-maroon trim, and varied hair/wear. Close night pairs: 115/284, 66/282.
> Dark wuxia: PASS. Matte grounded palettes fit shuangjin-dark, field.webp, and street.webp; 115 stays dry indoors in rain (c).
>
> Inherited (equal on standing/10.png): fringe tips, right-temple ear sliver, brush loop, unseen rear hairpin, dim Low interiors. Unaided changes: b bottom is 115 LOD0-2, a top-right crop is height 103, c blank slot is layout, and hair/brush faults are inherited (standing/10.png, Looks.json, capture_looks.py). Scope: editor stills only.
>
> Opened: 01-07, a-c, standing/10.png, shuangjin-dark.png, field.webp, street.webp (14/14 readable) plus all assigned docs, specs, code, and tests.

## R19 · Model 19

> FAIL on R19 variants (control 19 intact; all 13 variants 177, 305, 109, 196, 39, 54, 192, 32, 158, 69, 118, 26, 220 fail Hair).
>
> Verdicts:
> Dyes/masks: PASS (clean separation; no bleed onto skin, apron, cap or tools in rain and LOD0-2).
> Hair: FAIL.
> Skin weathering: PASS (-1 on 109 to +2 on 158, 26, 220).
> Wear: PASS (kept 19, 177, 109, 39, 54; dust 305; fade 158, 220; rub 196, 192, 32, 69, 118, 26).
> Carried items: PASS (belt roll cleanly cut on 177, 196, 54, 158, 69, 118, 220; kept on others; jar/drill intact).
> Stature/feet: PASS (97-103% grounded).
> Distinctness: PASS on cloth/loads/height (07 pair 26 and 220 closest in night/Low; hair tones collapse).
> Dark wuxia: PASS (fits board/lighting targets; 54 green slightly bright).
>
> Failure diagnosis: On 01 bottom to 07 bottom, a (69, 26, 109) and c (69), Lock mustache/beard cards darken while Body/Face Msk.b painted hair stays silver-white at chin patch, temples and brow beds, visibly clashing at 4.5 m. Also, hair=3 greying (109, 54, 192, 32, 158, 220) crushes near-black because R19 hair.json uses pale dye with Share=0 under OWN[19] Dark (over-darkening chestnut 26, 177, 305, 118). Fix: tint Msk.b hair in resident_wardrobe.body() and adjust resident_wardrobe.locks() for pale Share=0 locks and OWN[19] Dark.
>
> Inherited (equal on standing/19.png): glossy spindle, beard-disc overlap, stiff scarf gap, dark Low-noon face. Changed from unaided PASS via control, Looks.json and shaders; b bottom confirmed clean LOD0-2 parity on 69.
>
> Opened: 01-07, a, b, c, standing/19.png, shuangjin-dark.png, field.webp, street.webp, required docs, code, 32 passing tests at ef7b93ca4 (VERSION 0.3.0).

## R20 · Model 17

> FAIL on R20 (model 17) variants.
>
> IDs: 163, 182, 198, 128, 17, 303, 151, 166, 150, 78, 175, 176, 157, 145.
> Dyes/masks: PASS (clean separation; hat, patches, ropes, fruit, wraps, shoes untouched; 166 clay shirt nears skin tone, no bleed).
> Hair: FAIL. Hair=1/2 (163 01R1, 182 01R2, 303 03R2, 150 05R1, 78 05R2, 175 06R1, 176 06R2, 145 07R2; a left/mid 24°/75°, c top) expose a pale-grey scalp shell at forehead/temples behind black/chestnut cards; hair=3 (198, 128, 151, 166, 157) and 17 blend. resident_wardrobe.body skips Msk.b; locks tints cards only. Fix: tint Body/Face Msk.b by HairTone (modes 1–2).
> Skin weathering: PASS (-1..+2 subtle on 145/17/303/166; eyes/teeth clean).
> Wear: PASS (0–3 kept/dust/fade/rub natural).
> Carried items: PASS (303 b top-right hamper cleared cleanly; hand fruit and ropes kept on all loads).
> Stature/feet: PASS (97–103% grounded on Epic/Low, b LOD0–2).
> Distinctness: PASS (14 distinct looks; 17 matches control).
> Dark wuxia: FAIL. 182 (01R2 apron/trousers, noon) pops bright turquoise via DYE lift on 235f63; 145 (07R2, a left jacket) reads pastel lilac in sun. Fix: darken/desaturate 182 layer, 145 main.
>
> Inherited (standing/17.png, DEC-180): right-hip hem triangle, night face glow, Low-noon dark face, grin/gaze, grip. Uncertainty: c rain face lacks a rain control; only 303 shows cleared rear hamper.
>
> Unaided changes: retracted hat-top cylinder (standing/17.png + Looks.json heights prove background basket hidden at 103% on 163/303); hip triangle, night/Low lighting, grin/grip are inherited; b bottom is LOD0–2.
>
> Opened: 14 readable images (01–07, a–c, standing/17.png, shuangjin-dark.png, field.webp, street.webp), ef7b93ca, VERSION 0.3.0, requested docs, Looks.json, wardrobe/loads/masks/capture code, Resident C++/tests.

## R21 · Model 15

> FAIL on R21 (model 15) variants (rev ef7b93ca, VERSION 0.3.0).
>
> Verdicts: dyes/masks FAIL; hair PASS; skin weathering PASS; wear PASS; carried items PASS (preserved, no cut); stature/feet PASS; distinctness FAIL; Dark wuxia FAIL.
>
> IDs: 15 (03-R2) matches standing control. Passing: 132 (03-R1), 97 (04-R1 dry), 293 (04-R2), 204 (06-R1), 292 (06-R2), 82 (07-R1), 295 (07-R2). Failing: 296 (01-R1 cyan), 122 (01-R2 near-white), 139 (02-R1 pink), 294 (02-R2 bright sage), 200 (05-R1 bright blue), 70 (05-R2).
>
> Failures:
> 1. Dark wuxia/dye lift (01-R1 296, 01-R2 122, 02-R1 139, 02-R2 294, 05-R1 200; mild on 06-R1 204, 07-R1 82 coat): resident_wardrobe.py fixed Reference (0.035/0.045) lifts 15's pale base up to 2.2x. Fix: normalize Reference to model base coat luminance and darken/mute those dyes.
> 2. Masks/capture (a top-left 97 face/neck/collar): low-mip blur causes blocky collar-neck bleed; settle streaming and recapture. On a top-mid (82), a top-right (122), c top-left (97), contrasting trim exposes wavy outer-collar mask edges; straighten T_SJ2_Instructor_Garment lapel border.
> 3. Distinctness (05-R1 200 vs 05-R2 70 coat/sash): close blue mains plus identical red trim (59282a) read as near-duplicates, especially at night, with differing layer trousers hidden. Fix: separate trim and main hue/value.
>
> Inherited/uncertainty: eye asymmetry, pinched front left arm, staff grip, dark Low-night match standing control. Pale rain coat on 97 (c bottom) lacks a standing rain control; editor-only scope.
>
> Unaided changes: shared face/mesh/tie/patch/staff allowed (DEC-176, ART-048); b top scale is 97%/103% height (Looks.json); b bottom is LOD0-2; 01-07 sizing is Epic/Low (DEC-161).
>
> Opened: required docs/specs/code/tests; 14/14 images readable (R21 01-07, a, b, c; standing/15.png, shuangjin-dark.png, field.webp, street.webp).

## R22 · Model 05

> FAIL on R22 (model 05, rev ef7b93ca4, VERSION 0.3.0).
>
> IDs (orig 5; 62, 80, 83, 105, 263, 229, 119, 183, 135, 52, 244, 264, 25, 94):
> Dyes/masks: PASS (clean off skin/hair/props; tiny close-up green cuff seam on 244 in a/c).
> Hair: PASS (black 80/105/263/135/25, chestnut 83/119/183/52/264, greying 62/229/244/94; strands/highlights hold in a/c).
> Skin weathering: PASS (-2..2 stays on skin, keeps painted depth; subtle shift on 83/263/244 in a).
> Wear: FAIL. b top-right (244, wear=3) has a large chalky grey blotch across unbelted lower jacket back and left elbow; milder elbow chalkiness on 05 r2 (135), 06 r1 (52). Cause: resident_wardrobe.py DYE adds +0.055 linear lift and a wide Rest.z=97 waist band (fade 0.32). Fix: use albedo-scaled desaturation, lower fade, mask waist band off unbelted jackets, recheck backs (244/135/52/229/119).
> Carried items: PASS (tin/net cut on 62/83/229/119/244/264/25/94 through LOD0-2; kept on 80/105/263/183/5/135/52; caddy/lid intact).
> Stature/feet: PASS (97-103% scale, grounded sole shadows on all IDs).
> Distinctness: PASS (all 15 clearly distinct).
> Dark wuxia: PASS on matte palettes and lighting vs shuangjin-dark, field, street (wear=3 blotch breaks realism).
>
> Inherited (standing/05.png): wrist/lid pose, rear dark sleeve, ear-hair overlap, dim cool Low panels, indoor pale-face vs brown-hands contrast (persists on 263/83/244; weather=-2 widens slightly on 83/183 via Rest.z).
>
> Unaided changes: wrist/lid, rear sleeve, ear-hair, dim Low are inherited (standing/05.png); b bottom is passing LOD0-2 (capture_looks.py); c bottom is sheltered rain Epic/Low; b blotch traced to wear=3. Uncertainty: unseen backs (135/52/229/119), outdoor wetness, editor-only scope.
>
> Opened: 01-08, a, b, c, standing/05.png, shuangjin-dark.png, field.webp, street.webp, plus required docs, Looks.json, shaders, runtime, tests.

## R23 · Model 13

> PASS on R23 (model 13 TeaHost; editor scope; rev ef7b93ca4, v0.3.0; IDs: control 13; variants 116, 95, 29, 136, 41, 101, 186, 36, 114, 290, 110, 64, 222).
>
> Dyes/masks: PASS. Clean jacket, apron/skirt, trim masks across Epic/Low noon/night and backs (41, 186); no bleed onto skin, hair, pin, earring, shoes, or tea set. Softer far-Low collar contrast on 29 (02.png top), 290 (06.png top).
> Hair: PASS. Black (222), chestnut (41), greying (186) read cleanly (a.png); 186 silver strands glint slightly at night (c.png top-left), clean at 4.5m.
> Skin weathering: PASS. Smooth -2 (41) to +2 (222) shift (a.png); painted depth, eyes, lips intact.
> Wear: PASS. Subtle dust (95, 290), sun-fade (222), rub (114, 186); no banding.
> Carried items: PASS. Empty lacquer tray, brass rim, grip intact on light loads (116, 95, 29, 186, 114, 290, 110, 64), 186 LOD0-2 (b.png), dry rain (c.png); full service undyed on 136, 41, 13, 101, 36, 222.
> Stature/feet: PASS. 97% (101, 186) to 103% (136, 64) stay planted.
> Distinctness: PASS. No duplicates; 36/222 closest yet distinct.
> Dark wuxia: PASS. Matte palettes fit shuangjin-dark.png and field/street light; 110 (06.png bottom) nears upper chroma.
>
> Inherited (equal on standing/13.png, unwaived): single right earring, feathered hairline, inner V-collar faceting, stiff cuffs.
> Uncertainty: 11 variants lack backs/portraits; motion/crowds outside scope.
> Changes from unaided: standing/13.png showed those four inherited; capture_looks.py/Looks.json resolved b.png bottom as 186 LOD0-2 stability, c.png bun glint as hair=3 greying, c.png lower-right as sheltered Low rainnoon.
>
> Opened (14/14 readable): R23 01-07.png, a-c.png; standing/13.png; shuangjin-dark.png; field.webp; street.webp; guides, v0.4.0 specs, Looks.json, looks.py, resident_wardrobe.py, resident_loads.py, Resident C++/tests, capture_looks.py.

## R24 · Model 23

> FAIL on R24 (model 23) variants.
>
> Verdicts: Dyes/masks FAIL; Hair FAIL; Skin weathering PASS; Wear FAIL; Carried items (preserved, no cut) PASS; Stature/feet PASS; Distinctness PASS; Dark wuxia FAIL.
>
> IDs: 23 (04T) matches standing 23.png; 207 (02B), 208 (04B), 209 (03B), 217 (05T), 233 (01T), 250 (01B) read grounded (233 teal, 250 sage slightly bright at noon); 206 (02T), 240 (03T), 309 (05B), 308 (06T), 236 (06B), 214 (07T), 310 (07B) fail below.
>
> Failures:
> 1. Hair (a top-mid 206 chestnut; a/b top-right, c top-left 308 greying): TUNE Dark=0.2 crushes chestnut to black; Share=0.24 leaves greying near-invisible on locks/bun/brows. Fix: bypass Dark for Mode 2, raise Mode 3 silver share in resident_wardrobe.locks.
> 2. Dyes/masks (cape holes/hems on 206, 308, 236, 310, 309; a bot-mid/right, b/c top-right): untinted M_SJ2_Fray leaves khaki fringes on cool/pale capes, spotting 206/236/310. Fix: tint Card fray with layer dye/wear.
> 3. Wear & Dark wuxia (206, 240, 308, 214; borderline 309/310): wear=2 bleaches 206 OAT cape chalk-white and flattens 240/214 into monochrome; 308 lavender/sage breaks shuangjin-dark.png and street.webp. Fix: mute/darken 206/308/309/310, clamp wear=2 on pale cloth, widen 240/214 value gap.
>
> Inherited (equal on 23.png): chin grey crescent, cape holes, back-tunic tears, cord/rail standoff, left-waist rope bend. Changes from unaided: 04T is DEC-180 control; chin/holes/cord/rail reclassified inherited; b bottom is clean 308 LOD0-2; reuse allowed by DEC-176. Uncertainty: hair/skin/back on 10 non-a/b variants inferred from 4.5 m views.
>
> Opened: all 14 images (01-07, a-c, standing/23.png, shuangjin-dark.png, field.webp, street.webp) and assigned docs, data, tools, C++ and tests at ef7b93ca4 (VERSION 0.3.0).
