# Comparison · Designer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## D01 · Model 21

> FAIL on D01 variants (model 21; rev bf901aa, VERSION 0.3.0, clean tree).
>
> Dyes/masks: PASS (clean Body/Tile/Card/LOD separation; no bleed on skin/kerchief/facing/cuffs/props).
> Hair: PASS (black 141/238/102/37/181/127, chestnut 178/155/106/307/28, greying 142/215; mild youth/greying tension on 142/215 at 24° permitted under DEC-176/ART-048).
> Skin weathering: PASS (-2..+2 clean on 141/178/142 face, neck, hands).
> Wear: PASS (0–3 natural on hems, shoulders, waist/elbows).
> Carried items: FAIL on all 10 carry=1 IDs (141/142/102/155/106/215/307/28/181/127: 01-top, 02-top, 03-top/bot, 04-top/bot, 05-bot, 06-top/bot, 07-top; d right rim, c top-right 75° shoulder). Cutting peonies above z=112.3 cm exposes back/Linen liner's solid flat top cap ~2 cm below rim (SK_SJ2_21_Florist.glb), matching model 17's barred solid surface (resident_loads.py). Fix: drop model 21 from resident_loads.MODELS/WITHOUT_LOAD (keep carry=0) or hollow the liner cap across LOD0–2. Carry=0 (238/178/37) and control 21 preserve basket and hand peonies.
> Stature/feet: PASS (97–103% grounded across all IDs and b LOD0–2).
> Distinctness: PASS (13 variants distinct from control 21 and each other; night narrows 37/21 and 102/307, sash/value still separate).
> Dark wuxia: PASS (muted matte dyes match shuangjin-dark.png, field.webp, street.webp).
>
> Inherited/uncertainty: standing/21.png confirms Low-noon dark faces, neck crease, cap beads/flap, peony grip, petal proximity, rear flower occlusion, seam stitches, and night right-cheek pale line/smudge (persisting equally on c top-left) are inherited. Rain control absent (c darkening looks consistent).
>
> From unaided: Cleared inherited faults (standing/21.png), b bottom 3x as consistent LOD0–2, a height shift as 97–101% stature on fixed camera, and palettes (shuangjin-dark.png/looks.py); confirmed d basket plug FAIL (GLB/resident_loads.py).
>
> Opened: 01–07, a–d, standing/21.png, shuangjin-dark.png, field.webp, street.webp (15 images), required docs, Looks.json, scripts, C++ and tests (22/22 test_looks pass).

## D02 · Model 10

> FAIL on D02 model 10 variants (bf901aa02, clean, VERSION 0.3.0).
>
> Dyes/masks: FAIL. Masks hold cleanly across all 14 IDs (282, 75, 57, 199, 284, 281, 280, 10, 232, 115, 283, 66, 68, 79). Faults: 115 (05 bottom, d right, b/c bottom) puts near-black layer 39221a (L* 15.9) on the broad skirt, crushing pleats in noon close-up and Low rain; 232 (05 top, 20273c) nears black at night; 284 (03 top, 83687b/6f4b68/a38480) flattens monochrome mauve-plum. Fix: lift model 10 layer floor (L*>=24), lighten 115 skirt to warm umber/taupe (nudge 232), contrast 284 with dark neutral.
> Hair: PASS (1-3 consistent across strands, roots, brows).
> Skin weathering: PASS (-2 on 79 to +2 on 75, bare skin).
> Wear: PASS (0-3 restrained: 281/283 hem, 75 shoulders, 66 waist/elbows).
> Carried items: PASS (left-hip manifest cleanly cut on 282, 199, 280, 115, 66, 68 across d, b LOD0-2; brush/book/seal/tally kept).
> Stature/feet: PASS (97-103% scale, grounded soles across all 14).
> Distinctness: FAIL. 115 (05 bottom) and 79 (07 bottom) share maroon vest/green sash over dark skirts, converging at night; shift 115 vest/sash hues. Others separate.
> Dark wuxia: FAIL on 115 (broad near-black skirt breaks DEC-169) and 284 (monochrome mauve-plum); others fit shuangjin-dark.png, field/street.
>
> Inherited (standing/10.png, unwaived): loose brush grip/loop, portrait crops, unseen rear pin, cheek cards, backlit b-bottom, dim Low rain. Uncertainty: wear 1/3 lack close-ups; backlit b-bottom hides LOD1/2 pleats; editor-only.
>
> From unaided: DEC-176 allows repeated face/silhouette; standing/10.png proved grip/pin/crops inherited; capture_looks.py identified b-bottom (115 LOD0-2), c-bottom (rain); kept 115 crush/overlap FAIL, added 284.
>
> Opened 15 images (01-07, a-d, standing/10.png, shuangjin-dark.png, field.webp, street.webp), required docs/specs, Looks.json, scripts, C++ sources, test_looks (22/22).

## D03 · Model 16

> FAIL on D03 model 16 variants (bf901aa02, clean, VERSION 0.3.0). Original 16 (05 top) matches control; clean: 140, 90, 302, 228, 67, 188, 123; failing: 301, 299, 297, 300, 298, 107, 221.
>
> Dyes/masks: PASS. Clean separation; no bleed on skin, eyes, hair, leather, metal or sword across presets, rain, LOD0-2.
> Hair: FAIL. Black/chestnut pass; greying hair=3 (300 01 bot, 298 03 top, 107 04 top, 221 06 bot, cols 2/4 night) shifts sandy-blond under 2850K lamps. Fix: cool/lower Mode==3 silver albedo/share in resident_hair.py.
> Skin weathering: PASS. Subtle -1..+2 shift on a.png (67, 123, 107) and c.png; eyes/lips clean.
> Wear: PASS. Modes 0-3 read naturally without seams.
> Carried items: PASS. No cut on model 16; sword/tassel intact, undyed.
> Stature/feet: PASS. 97-103% scale grounded on soles.
> Distinctness: FAIL. 299 (02 bot) and 297 (07 top), cols 2/4 night, collapse to near-duplicates (dark red-brown coat, tan mantle/hem, dark scarf). Fix: separate layer/trim in look_outfits.py; add model 16 to looks.py contrasts_at_night().
> Dark wuxia: FAIL. 301 (03 bot, cols 1/3 noon, #337774 coat) reads overly bright turquoise on hemp vs shuangjin-dark.png and street.webp. Fix: darken/desaturate 301 main in look_outfits.py.
>
> Inherited (on standing/16.png): hovering grip under stiff mantle, rear scabbard through skirt, orange night skin, Low-noon shadow, hairline edge, cropped bun. Uncertainty: no standing rain control for c.png bottom.
> Unaided changes: shared face/mesh allowed (DEC-176); b.png bottom confirmed LOD0-2 parity (capture_looks.py); grip/scabbard/lighting/hairline/crop inherited (standing/16.png); 107 dark brows intentional (resident_hair.py).
> Opened: 01-08.png, a/b/c.png, standing/16.png, shuangjin-dark.png, field.webp, street.webp (15 images); all required docs, specs, data, tools, runtime, tests.

## D04 · Model 05

> PASS on D04 (model 05 Tea Factor; editor-only, no packaged play or baseline promotion). All 15 IDs: control 5 (06 top), variants 264, 80, 135, 263, 52, 94, 105, 62, 25, 229, 244, 183, 119, 83.
>
> Dyes/masks: PASS. Clean main/layer/trim masks on all 14; cuffs, collar, brocade, skin, hairpin, shoes, caddy and lid stay unbled.
> Hair: PASS. Black, chestnut, greying keep strand flow, brows and roots (a-c).
> Skin weathering: PASS. -2..+2 shifts naturally without flattening depth or tinting eyes/lips.
> Wear: PASS. Dust (263), sun fade (229, 119), elbow rub (135, 52, 244) read subtly.
> Carried items: PASS. Tin/net cleanly cut on light loads (264, 94, 62, 25, 229, 244, 119, 83; 08 bottom, b LOD0-2), keeping tassels, caddy, lid; full loads kept on 80, 135, 263, 52, 105, 5, 183.
> Stature/feet: PASS. 97-103% scaling grounded on Epic and Low.
> Distinctness: PASS. All 15 separate cleanly noon/night; Low completeness holds.
> Dark wuxia: PASS. Matte, muted dyes fit DEC-169, shuangjin-dark, field.webp, street.webp.
>
> Inherited (unwaived): pale face vs brown hands indoors persists from standing/05.png (slightly wider at -2 on 83/183 in closeup via Rest.z falloff, subtle at 4.5 m); earlobe mark, portrait forearm, lifted-lid look, rear arm shadow, hidden hairpin and smooth backlit back match standing/05.png. Uncertainty: indoor shelter keeps rain dry (c); distant LODs (b) verify silhouette/dyes/cut, not micro-detail.
>
> Changed unaided FAIL to PASS via DEC-176, locked load/height/LOD/Low framing (capture_looks.py) and standing/05.png parity.
>
> Opened (bf901aa02, VERSION 0.3.0): 15 images (D04 01-08, a-c; standing/05.png; shuangjin-dark.png; field.webp; street.webp), assigned docs, specs, Looks.json, code, tests.

## D05 · Model 06

> FAIL on D05 variants (model 06 FishSeller; bf901aa02 clean, VERSION 0.3.0).
>
> Dyes/masks: PASS (13 variants mask smock/trousers/trim; non-cloth/oilcloth apron undyed; 6 matches control; Low complete).
> Hair: PASS (74 black, 84 chestnut, 172 greying clean on temples/nape/facial hair, a-b).
> Skin weathering: PASS (-1..+2 on 84, 6/193/267, 172, 74 natural; depth/eyes/lips intact).
> Wear: PASS (0-3 kept/dust/fade/rub plausible on 01-07, a-c).
> Carried items: PASS (no cut; creel/fish, rope/toggle, cloth, hat intact across all 14, LOD0-2, b).
> Stature/feet: PASS (97-103% grounded on 01-07, b).
> Distinctness: PASS (265, 149, 266, 193, 172, 6, 74, 269, 268, 30, 84, 235, 267, 190 separate at noon; 149 nears 6 at night, non-duplicate).
> Dark wuxia: FAIL (other 11 fit shuangjin-dark.png, field.webp, street.webp, DEC-169; three fail):
> - 84 (06 top, a mid; smock/collar/sash): plum 6f4b68 + green 345e46 clashes. Fix: dark neutral/earth trim, deeper plum.
> - 269 (04 bot; trousers): mauve 83687b reads pastel lilac by apron. Fix: darken layer (tar/soot/umber).
> - 30 (05 bot; smock/trousers): sage 617559 + celadon 758c7a reads pale mint monochrome. Fix: darken layer (umber/tar/ink).
>
> Inherited (standing/06.png, unwaived): night blue-to-olive shift, 6 shin scuff, hat weave, mustache/goatee/jaw sheen, armhole stitches, dark Low shadows (c bot-right rain dark yet complete), table framing. Uncertainty: details sample 74/84/172; weather -2 unused.
> Unaided changes: standing/06.png, Looks.json, capture_looks.py, briefs.md/garment_masks.py show 03 bot is control 6, b bot is 74 LOD0-2, apron is oilcloth, hat/face/stitch/night issues inherited; FAIL narrows to 84, 269, 30.
> Opened (14 images): 01-07.png, a-c.png, standing/06.png, shuangjin-dark.png, field.webp, street.webp; required guides, DEC-169/176/180, v0.4.0 ART-048/AC-016-018/s9, Looks.json, looks.py, resident_wardrobe/hair/loads.py, Resident runtime/tests, capture_looks.py.

## D06 · Model 24

> PASS (D06, model 24 Watchman; rev bf901aa02, clean, VERSION 0.3.0; editor surface review under PROC-004, DEC-169/176/180, ART-048, AC-016-018, spec s9).
>
> IDs 24, 213, 219, 239:
> Dyes/masks: PASS. 24 matches standing/24.png unchanged. 239 (lac/bistre/cord), 219 (indigo/raisin/wine), 213 (straw/petrol/madder) dye coat, mantle, trim, fray cleanly on Epic/Low; skin, neckband, leather, iron, bronze, polearm stay clean.
> Hair: PASS. 213 black, 219 chestnut, 239 greying align cards/roots front, back, night, LODs; 219 darker-brown brows (resident_hair.py) read naturally at 75 deg.
> Skin weathering: PASS. Clean progression 24/219 (0), 213 (+1), 239 (+2); eyes/lips untinted.
> Wear: PASS. 219 kept (0), 239 shoulder fade (2), 213 rub (3) read credibly (wear 1 unused).
> Carried items: PASS. No load cut; polearm, armour, belt gear, hat preserved across all IDs/LODs.
> Stature/feet: PASS. 219 (97%), 24 (100%), 213 (101%), 239 (103%) scale uniformly; soles and shaft grounded.
> Distinctness: PASS. All four separate day/night on Epic/Low; 219 darkens near 24 at night; raisin mantle, chestnut hair, height separate them.
> Dark wuxia: PASS. Matte low-chroma cloth and wet darkening fit shuangjin-dark, field, street.
>
> Inherited (equal on standing/24.png; not waived/re-approved): hovering left hand, blunt moustache, spiky goatee, jagged mantle hem, low brim, dark night hems, flat overcast iron. Uncertainty: 213 lacks back/rain shots per capture_looks sampling.
>
> Changed from unaided FAIL to PASS: b.png bottom is 239 LOD0-LOD2 (clean parity); recurring face allowed (DEC-176); 239 finial crop and b.png scale reflect 97%-103% height on fixed cameras; craft faults inherited on standing/24.png.
>
> Opened: 01.png, 02.png, a.png, b.png, c.png, standing/24.png, shuangjin-dark.png, field.webp, street.webp; assigned docs, Looks.json, looks/wardrobe/hair/loads/capture scripts, Resident C++/tests.

## D07 · Model 03

> PASS on D07 Model 03 Shipwright variants (editor appearance only; no packaged play or baseline promotion).
>
> IDs (14): 165, 3 (control), 246, 126, 131, 226, 137, 256, 255, 203, 40, 253, 257, 254.
> Dyes/masks: PASS. 3 (01 bottom) matches standing/03.png; 13 variants dye jacket, trousers, sash/band cleanly on Epic/Low with no bleed onto skin, headband, cuffs, apron, rivets, strap, roll, adze.
> Hair: PASS. Black (126/137/253/257/254), chestnut (165/131/226/256), greying (246/255/203/40) match cards, brows, roots (a–c).
> Skin weathering: PASS. -1..+2 shifts subtly (a) preserving face depth; 257 night left-cheek marks (c) match standing/03.png without blue-black regression.
> Wear: PASS. Kept, dust, fade, rub read credibly across all 14, plus 257 rain (c).
> Carried items: PASS. Pegs/drift cleanly cut on 246/226/137/203/257/254 (d, b LOD0–2), kept on other 8; adze/roll intact on all 14.
> Stature/feet: PASS. 97–103% heights stay grounded on Epic/Low, rain, LODs.
> Distinctness: PASS. No duplicates; 255/203 (05) are closest but separate via cypress vs mauve trousers and load.
> Dark wuxia: PASS. Matte dyes fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Shared face (DEC-176), headband, apron stains, left hand, headband rim (a 40), pegs-sash overlap (d 40), night cheek marks match standing/03.png. Only 257 has night portrait/rain/LOD views.
>
> Unaided FAIL->PASS: standing/03.png, DEC-169/176/180, ART-048, Looks.json, capture_looks.py show b bottom is stable 257 LOD0–2, 254 has flax ties not pegs, dark cloth fits Dark wuxia, and a topknot crop is framing at 101–103%.
>
> Opened: 15 images (D07 01–07, a–d; standing/03.png; shuangjin-dark.png; field.webp; street.webp); required docs, v0.4.0 specs, Looks.json, wardrobe/hair/loads/capture scripts, Resident C++, tests at bf901aa02 (0.3.0).

## D08 · Model 04

> FAIL on D08 (model 04) variants.
>
> Verdicts:
> - Dyes/masks: PASS. Clean main/layer/trim masks; skin, hair, cowl, boots, cords, dispatch, sheath protected; ID 4 matches control.
> - Hair: PASS. 104 black, 185 chestnut, 258/262 greying hold roots, brows, sheen.
> - Skin weathering: PASS. -2..+2 clean across 104/258/185, eyes/lips untinted (104 pale in rain).
> - Wear: PASS. Modes 0-3 (kept/dust/fade/rub) read naturally.
> - Carried items: PASS. 258 keeps knife/hangers; 104 omits both cleanly on b/d/LOD0-2, keeping dispatch (light: 33, 65, 104, 120, 224, 259, 261).
> - Stature/feet: PASS. 97-103% planted across Epic/Low, noon/night/rain, LOD0-2.
> - Distinctness: PASS. All 14 IDs (4, 33, 34, 65, 77, 104, 120, 185, 224, 258, 259, 260, 261, 262) distinct; 259/34 share cypress, differ in skirt value.
> - Dark wuxia: FAIL on 120, 185, 262 (other 11 pass):
>   120 (01.png top, noon/night): FIR+SAGE reads monochrome green, minty trousers; swap layer to iron/clove/coal.
>   185 (06.png bottom, a.png mid, noon): pastel MAUVE tunic/sleeves + JUNIPER hood/wraps/trousers clashes with shuangjin-dark.png; swap one to muted earth/neutral.
>   262 (07.png bottom, noon): pastel MAUVE hood/trousers over MOSS skirt reads costumey; darken layer to umber/clove/slate.
>
> Inherited/uncertainty: jagged hairline, cheek strands, rear-skirt sheen, elbow-crease lining (clearer on 104/185), tan boots, violet cheek mark (wearer's right/viewer's left, matches control; intent unresolved); d.png post clears left-hip load.
>
> Unaided changes: standing/04.png, look_packets.py, resident_loads.py, ShuangjinR2/README.md resolved b.png bottom (104 LOD0-2), 104 knife cut (intended), inherited faults; FAIL narrows to 120/185/262.
>
> Opened: D08 01-07, a-d; standing/04.png; shuangjin-dark.png; field.webp; street.webp; repo bf901aa0 (clean, 0.3.0) docs, specs, data, tools, C++, tests.

## D09 · Model 17

> FAIL (model 17, D09; editor review at bf901aa02, VERSION 0.3.0).
>
> Verdicts: Dyes/masks FAIL (masks clean, zero bleed on cuffs/patches/skin/hair/gear; palette fails below); Hair FAIL; Skin weathering PASS (-1..+2 preserves depth); Wear PASS (0-3 restrained, clean back); Carried items PASS (intact, no cut); Stature/feet PASS (97-103%, grounded); Distinctness FAIL; Dark wuxia FAIL.
>
> IDs: 17 matches standing/17.png. Palettes pass on 175, 128, 145, 150, 182, 78, 303; hair 1/2 IDs (175, 145, 150, 182, 78, 163, 176, 303) share the temple root bug.
>
> Failures and fixes:
> 1. Hair: a.png top-center (303, faint on bot-center shoulder) and top-left (145) show undyed grey roots at viewer-right (+X) temple under brim. resident_hair.py BRIM face17 opens -X only; extend to +X and rebuild Body/Lock.
> 2. Palette/Dark wuxia: 04.png top (157) reads flat pale sage with weak trim separation; 05.png top (151) and 06.png top/bot (198, 166) repeat chalky mauve lowers (83687b), blurring 151 sash (a38480) and clashing on 166. Replace 83687b and darken 157 apron/trim in look_outfits.py.
> 3. Distinctness: 04.png bot (163) and 07.png top (176) cols 2/4 converge into olive-tan-dark near-twins at night. Diverge coat/trim and add model 17 to looks.py night contrast check.
>
> Inherited/changes from unaided: standing/17.png proves Low noon face crush, night sheen/teeth/dark lowers, hovering hand, hat-basket tangent and hip wedge are inherited; capture_looks.py confirms b.png bottom is clean LOD0-2, not repeats. Uncertainty: c.png bottom pale wet skin appears base rain reflection, unverified without a standing rain control.
>
> Opened: 01.png-07.png, a.png, b.png, c.png, standing/17.png, shuangjin-dark.png, field.webp, street.webp, plus required repo docs, code and tests.

## D10 · Model 19

> PASS on D10 model 19 Pot Mender variants (editor surface review, rev bf901aa02, VERSION 0.3.0).
>
> IDs: 196, 54, 26, 220, 158, 305, 177, 118, 109, 192, 39, 32, 69 (variants); 19 (unchanged control, 07-T).
>
> Dyes/masks: PASS. Jacket, scarf/trousers, and sash/cuffs/cord dye cleanly; cap, apron, patches, wraps, sandals, skin, eyes, and props stay untouched. Quiet sashes on 192/39 stay grounded beside control 19.
> Hair: PASS. Black (196/39/69), chestnut (26/305/177/118), and greying (54/220/158/109/192/32) match brows, temples, nape, and chin roots on a/b/c without pale halos.
> Skin weathering: PASS. -1 (109) to +2 (26/220/158; rest 0/+1) preserves painted depth and clear eyes/lips.
> Wear: PASS. Kept (54/177/109/39), dust (305), fade (220/158), and rub (196/26/118/192/32/69) read subtly without seams.
> Carried items: PASS. Light loads (196/54/220/158/177/118/69) remove the belt roll cleanly across d, b LOD0-2, and c rain without remnants/holes; jar/drill preserved.
> Stature/feet: PASS. 97-103% height (54/220 to 196/26) keeps soles planted on Epic and Low.
> Distinctness: PASS. All 14 looks separate across jacket, layer, sash, hair, and load; no duplicates.
> Dark wuxia: PASS. Matte cloth, muted dyes, and rain/night response fit shuangjin-dark, field, and street.
>
> Change from unaided (FAIL to PASS): b bottom is 69 across LOD0-2 (not a repeat); Col 3 is Low matching standing/19.png; 07-T is control 19; fixed cap/apron/face follow DEC-176/ART-048; 54/158 differ on trousers, jacket value, and sash.
>
> Inherited/uncertainty: Low-noon darkness, apron gloss/hem darks, and drill-over-beard foreshortening match standing/19.png. Close/back/rain/LOD views sample 69/26/109 only; weather -2 unused on M19.
>
> Opened: 01-07.png, a-d.png, standing/19.png, shuangjin-dark.png, field.webp, street.webp; all listed docs, specs, data, shaders, tests.

## D11 · Model 18

> PASS on D11 model 18 variants (IDs 304, 179, 169, 205, 153, 174, 197, 112, 189, 160, 184, 201, 144; control 18 matches standing/18.png on 05 top). Editor-only surface review; no packaged play or baseline promotion.
>
> Dyes/masks: PASS. Matte 3-zone cloth separation holds across Epic/Low noon, night and rain (c), keeping ash collar, patch, skin, slippers, shuttle/thread and mending kit undyed.
> Hair: PASS. Black (169, 153, 112, 184, 201), chestnut (174, 197, 189, 144) and greying (304, 179, 205, 160) read cleanly on a/b/c/d with matched roots; greying runs slightly lighter than control 18.
> Skin weathering: PASS. Natural -1..+2 progression on a/c (201, 160, 197) keeps painted depth; no -2 variant on model 18.
> Wear: PASS. Subtle dust (304), fade (174, 197, 184) and rub (179, 205, 160, 144) without banding.
> Carried items: PASS. Mending kit and loop cleanly cut on 304, 169, 174, 197, 189, 201, 144 across Epic/Low, rain and LOD0-2 (b/c/d) with shuttle/thread kept; kit intact on 179, 205, 153, 112, 18, 160, 184.
> Stature/feet: PASS. 97-103% scale (a/b) keeps soles grounded.
> Distinctness: PASS. All 14 separate at 4.5m; 179/205 are closest at night (pale vs dark trim), 144 darkest.
> Dark wuxia: PASS. Grounded matte tones fit shuangjin-dark.png, field.webp and street.webp.
>
> Inherited (equal on standing/18.png): viewer-left collar-neck seam, comb/pin, boxy rear shoulders, ear/lock, sash-pouch touch, flat patch.
> Changed from unaided: Revise/Hold to PASS via standing/18.png (inherited faults, control 18 apron), garment_masks.py, Looks.json and capture_looks.py (LOD0-2, rain, load camera).
> Opened: bf901aa02, VERSION 0.3.0, required docs/specs/code/tests, all 15 images (D11 01-07, a-d, standing/18, shuangjin-dark, field, street).

## D12 · Model 13

> PASS on D12 model 13 variants (64, 101, 290, 136, 29, 36, 186, 116, 95, 222, 114, 110, 41; original 13 preserved). Editor appearance pass only; no packaged play or baseline promotion.
>
> Dyes/masks: PASS. Jacket, apron/skirt, sash dye cleanly across all 13 variants; collar, cuffs, skin, hair, cord, shoes, props stay unbled; 13 (04 bottom) matches standing/13.png.
> Hair: PASS. Black (64, 136, 29, 222, 110), chestnut (101, 290, 95, 114, 41), greying (36, 186, 116) keep strands, brows, matched roots (a-c).
> Skin weathering: PASS. -2 (41) to +2 (222) shifts cleanly off eyes/lips (a).
> Wear: PASS. Kept, dust (290, 95), sun fade (222), rub (186, 114) read matte, localized.
> Carried items: PASS. Empty lacquer tray and brass rim stay clean on 64, 290, 29, 186, 116, 95, 114, 110 across Epic, Low, LOD0-2 (b, d); tea service preserved on remaining six.
> Stature/feet: PASS. 97-103% heights stay grounded cleanly across all 14 rows and LOD0-2.
> Distinctness: PASS. No duplicates; at night 222, 41, 136 cluster green yet separate by value, sash, hair.
> Dark wuxia: PASS. Matte muted dyes and dry indoor rain (c) fit DEC-169, shuangjin-dark.png, field.webp, street.webp.
>
> Inherited (equal on standing/13.png): single earring, night forehead gloss, cuff gap, rear sleeve pinch, tray parallax. Uncertainty: faint tray-center mark on d right (invisible at 4.5m); dim Low rainnoon on c bottom-right (completeness readable).
> Unaided FAIL changed to PASS: standing/13.png proved earring/gloss/cuff inherited; DEC-176/ART-048 permit recurring face/greying hair; capture_looks.py confirmed b bottom is seamless LOD0-2.
> Opened: bf901aa02 (clean), VERSION 0.3.0, assigned docs/specs/code/tests; 15 images (01-07.png, a-d.png, standing/13.png, shuangjin-dark.png, field.webp, street.webp).

## D13 · Model 22

> PASS on D13 variants (model 22: IDs 248, 22, 242, 243; editor appearance).
>
> Dyes/masks: PASS. Control 22 matches standing/22.png; 248 (pine/grey/oxblood), 242 (slate/plum/tan), 243 (russet/oat/olive) protect skin, eyes, hair, bronze, gear (Epic/Low). Diagnostic collar bleed (248, a.png top-left) and pale collar edge (242, a.png top-right) are unseen in play.
> Hair: PASS. 248 black, 243 chestnut, 242 greying match strands, brows, beards, roots; 243 warms at night like control.
> Skin weathering: PASS. Subtle -1 (242) vs +1 (248/243) keeps depth, clean eyes/lips.
> Wear: PASS. 242 kept, 243 dusty hem, 248 faded shoulders (wear 3 unused).
> Carried items: PASS. 22/248/242 keep case, sticks, cap, bell/cord; 243 cleanly drops hip assembly across d.png, Epic/Low, b.png LOD0-2, keeping sash, bell/cord.
> Stature/feet: PASS. 97% (243), 100% (248/22), 103% (242) stay grounded.
> Distinctness: PASS. All four separate noon/night by value, trim/hem, hair, load, height; 242 shifts sage at night yet stays distinct.
> Dark wuxia: PASS. Matte dyes fit shuangjin-dark.png and field/street; 243 stays dry in c.png rain.
>
> Inherited/uncertainty: Missing night crown/pin wall shadow persists on control 22 and variants. Control explains 22 warm-wall blend, unaged face/dark brows, stiff sleeves, backlit rear; 243 rear folds (b.png top-right) and faint night armhole specks (c.png top-right, no control shoulder) stay uncertain.
>
> Unaided changes: Shifted to PASS via standing/22.png, Looks.json, ART-048/§9, resident_loads.py, capture_looks.py (b.png bottom is 243 LOD0-2; carry=1; hair=2 chestnut; 242 +3% height crops a.png top-right crown).
>
> Opened: 10 images (D13 01, 02, a-d; standing/22.png; shuangjin-dark.png; field.webp; street.webp); bf901aa02a3a clean, v0.3.0, assigned docs, specs, Looks.json, scripts, runtime, tests.

## D14 · Model 11

> PASS (D14, model 11 editor variants; no packaged play or baseline promotion).
>
> IDs: 01(216,237) 02(47,156) 03(11 control,49) 04(92,286) 05(161,143) 06(76,285) 07(241,234).
> Dyes/masks: PASS. Clean upper/lower/trim masks; zero bleed on skin, inner collar, leather, metal, boots; holds on Epic/Low, noon/night/rain (c), backs (b), LOD0-2 (b bottom); 11 matches control.
> Hair: PASS. Black (216, a1), chestnut (234, a2), greying (161, a3/b1) clean; greying is understated under cap (161, 76, 285).
> Skin weathering: PASS. Sheltered (-1: 92, 234) to sun-weathered (+2: 216, 237, 161, 76) preserves face depth.
> Wear: PASS. Kept (11, 49, 92, 286, 143, 234), dust (156, 285), fade (237, 161, 76), rub (216, 47, 241) read naturally.
> Carried items: PASS. No load cut on model 11; saber, scabbard, token, cord, plates intact across all IDs.
> Stature/feet: PASS. 97-103% heights stay grounded at soles on Epic/Low, rain, LOD0-2.
> Distinctness: PASS. All 14 separate by hue/value day and night (156/143 tightest at night; 76/234 invert value).
> Dark wuxia: PASS. Matte muted palettes fit shuangjin-dark.png, field.webp, street.webp (143 green, 234 mauve liveliest at noon, still muted).
>
> Inherited on standing/11.png (separate, unwaived): unstrapped scabbard, grip, splayed right hand, asymmetric pauldron, faceted mantle, nostril mark, cropped portrait crown, night specular. Uncertainty: editor-only; detail/back/rain/LOD sample 216, 234, 161.
>
> Change from unaided (FAIL to PASS): standing/11.png, DEC-176, DEC-180, Looks.json, capture_looks.py confirm single-mesh dyes, 97-103% heights, and b bottom LOD0-2 are intentional; flagged mesh/framing flaws are inherited.
>
> Opened (14 images; rev bf901aa02 clean, VERSION 0.3.0): D14 01-07, a, b, c; standing/11.png; shuangjin-dark.png; field.webp; street.webp; required docs, Looks.json, wardrobe/hair/loads/capture scripts, resident C++ and tests.

## D15 · Model 08

> FAIL (D15 model 08 variants; bf901aa02a3a, clean, VERSION 0.3.0).
>
> Dyes/masks: PASS. Weave/masks hold on all 14 IDs (8, 27, 51, 63, 81, 86, 96, 99, 113, 117, 187, 211, 230, 274); no bleed to skin, hair, cap, shoes, towel, props (Epic/Low, LOD0-2).
> Hair: PASS. Black (230), chestnut (99), greying (187) tint cards/roots cleanly; no halos or spill.
> Skin weathering: PASS. Subtle -1..+2 shift stays on bare skin; eyes/lips clean.
> Wear: PASS. Kept, dust (274), fade (211), rub (27/51/86/99/187) read naturally.
> Carried items: PASS. No cut on 08; steamer, ropes, towel, chopsticks intact, undyed.
> Stature/feet: PASS. 97-103% heights stay proportional, grounded, sole shadows aligned.
> Distinctness: FAIL. 01.png bottom (81) and 07.png bottom (274) converge at night (cols 2, 4): lamps turn woad/mulberry coats dark brown, rain/sand sashes pale tan, clove/cypress aprons near-black. 04.png bottom (211, all cols) loses sash contrast (clove merges into bistre); minor reed/silt sash blend on 05.png bottom (96). Fix in look_outfits.py: separate 81/274 night coat/apron value/hue; lighten 211 sash. Remaining IDs distinct.
> Dark wuxia: PASS. Matte dyes and dry rain cloth fit shuangjin-dark.png, DEC-169, field.webp, street.webp.
>
> Inherited (standing/08.png): lumpy cap seam, stiff beard/apron, chopstick grip, dim Low shade, cropped hands.
> Uncertainties: close-ups on 230/99/187 (no -2 skin), 187/230 backs, 230 LOD/rain; editor stills only.
> Unaided changes: b.png bottom now LOD0-2 PASS (capture_looks.py); c.png blank BR/dim BM fit Low framing/shade; cap/beard/grip inherited (standing/08.png, ShuangjinR2/README.md); fixed cap/shoes/props intentional (ART-048, garment_masks.py).
> Opened (14 images): D15/01.png-07.png, a-c.png, standing/08.png, shuangjin-dark.png, field.webp, street.webp; plus assigned docs, v0.4.0 specs, Looks.json, wardrobe/hair/loads/capture scripts and resident runtime/tests.

## D16 · Model 20

> PASS. Model 20 (D16) variants pass editor surface review at bf901aa02 (VERSION 0.3.0; clean; no packaged play or baseline promotion).
>
> Dyes/masks: PASS. Control 20 (01 top) matches standing/20.png. Variants 245, 306, 249, 130, 195, 223, 73, 138, 168, 103, 146, 53, 61 dye shirt/trousers/sash cleanly without bleed onto skin, vest, headband, cuffs, wraps, sandals or props on Epic/Low, rain (c), LOD0-2 (b).
> Hair: PASS. Black (73), chestnut (103), greying (306) read naturally on cards, brows and nape (a, b).
> Skin weathering: PASS. Subtle -1..+2 span (103, 73, 306 vs 20) keeps painted depth and clean eyes/lips (no -2 on model 20).
> Wear: PASS. Kept (103, 61), dust (306, 249, 130), fade (245, 195, 146), rub (223, 73, 138, 168, 53) look organic.
> Carried items: PASS. No load cut (carry=0); rope, gourd, barrel intact.
> Stature/feet: PASS. 97-103% heights (306/138 to 195/73) stay flat and grounded.
> Distinctness: PASS. All 14 IDs separate day and night; T-TOOL-02 passes.
> Dark wuxia: PASS. Matte dyes fit shuangjin-dark.png and field/street lighting; minor notes: tight night sash 138 (05 top), quieter vest/shirt 223 (04 top), busier hue mix 53 (07 top), 103 (06 top), 130 (03 top).
>
> Inherited (equal on standing/20.png, unwaived): single-rope barrel hang, chest sheen, faceted collar, stiff rope end, warm night key, dark night legs.
> Changed from unaided Hold to PASS: standing/20.png proves those inherited; DEC-176, ART-048, garment_masks.py explain shared face, fixed hide vest/headband, undyed cuffs; capture_looks.py explains b LOD0-2 and c rain.
> Opened (14 images): D16 01-07, a, b, c; standing/20.png; shuangjin-dark.png; field.webp; street.webp; plus required docs, Looks.json, shaders, runtime, tests.

## D17 · Model 01

> FAIL on D17 (model 01) variants: Dark wuxia fails on 251 (252 borderline).
>
> Verdicts:
> - Dyes/masks: PASS. Clean jacket/trouser/cuff/sash masks across Epic/Low, noon/night, rain, backs, LODs; zero bleed on skin, inner collar, bandana, yoke, rope, crate, patch, footwear; ID 1 (02.png row 2) matches standing/01.png.
> - Hair: PASS. Clean roots/strands; 35 chestnut visible at left temple (a.png top-mid); 173 greying (a/b top-right, c top-left) very faint under bandana.
> - Skin weathering: PASS. Smooth shift on 88 (-1), 1 (0), 35/173 (+2) in a.png; eyes/lids clean.
> - Wear: PASS. Subtle dust (251/72/147), fade (173/55), rub (35/159/125/152/252/44); c.png rain matte.
> - Carried items: PASS. No cut on 01; harness and crate intact.
> - Stature/feet: PASS. 97-103% clear (88/35/173 in a/b); soles planted across presets/LOD0-2.
> - Distinctness: PASS. All 15 IDs separate; closest 125/72 (03/05 row 2) differ in jacket value.
> - Dark wuxia: FAIL. Grounded: 1, 35, 44, 55, 59, 72, 88, 125, 147, 152, 154, 159, 173. Fail: 251 (04.png row 1, Epic/Low noon, trousers) mauve-plum 6f4b68 reads synthetic; 252 (07.png row 2, Epic/Low noon, jacket) aubergine 4b334a reads purple. Fix: 251 layer to indigo/umber/slate; 252 main to charcoal/walnut/oxblood.
>
> Inherited (equal on standing/01.png): ear speck, chin grime, rigid mouth/gaze, smooth yoke, flat rear tunic, truncated rear arm, rope-thumb contact, grey patch, straw-hat tangent, dark night trousers. Uncertainty: diagnostics sample 88/35/173; editor-only.
>
> Unaided changes: cleared b.png bottom (173 LOD0-2), a.png top (DEC-176 face + stature/hair/weather), c.png rain, 125/72 split and standing/01.png inherited traits; kept 251/252 Dark wuxia fail.
>
> Opened: bf901aa02 (clean), VERSION 0.3.0, assigned docs/specs, Looks.json, looks/wardrobe/hair/loads/capture_looks.py, Resident subsystem/actor/tests, 15 images (D17 01-08/a/b/c, standing/01.png, shuangjin-dark.png, field.webp, street.webp).

## D18 · Model 23

> FAIL on D18 (model 23 variants).
>
> Verdicts: dyes/masks PASS; hair PASS; skin weathering PASS; wear PASS; carried items (preservation, no cut) PASS; stature/feet PASS; distinctness PASS; Dark wuxia FAIL.
>
> IDs: 23 (05 bot) matches standing/23.png. PASS: 236 (01 top), 250 (01 bot), 308 (02 top, a/b/c), 208 (02 bot), 233 (03 bot), 310 (04 top), 309 (04 bot), 207 (05 top), 214 (06 top), 209 (06 bot, bright-edge noon cape), 217 (07 bot, a/b). Clean masks, 97-103% height, planted soles, intact props, hair 1-3, weathering -1/+2, wear 0-3, distinct noon/night, Epic/Low.
>
> Failures:
> 206 (07.png top, all panels; a.png middle): pale mauve (83687b) cape/trousers clash with saturated hemlock-green (254b30) tunic at noon, breaking Dark wuxia and turning beige at night. Fix: replace layer 83687b with darker earth/neutral keeping CIE76 gap.
> 240 (03.png top, all panels): mauve (83687b) tunic and madder (794847) cape/trousers read pastel pink-purple at noon and flatten into low-contrast brown at night. Fix: darken cape/trousers or deepen tunic for lightness separation and grounded hue.
>
> Inherited (matching standing/23.png, ShuangjinR2/README.md): chin seam, waist rope bend, dark cape holes, back-rack standoff, stiff stance/grip, waxy night skin, bracket head tangent. Uncertainties: backs only 217/308, rain/LODs only 308, no weather -2, editor stills only.
>
> Unaided changes: b.png bottom PASS (308 LOD0-2); 05 bot is control 23; chin/rope/rack/holes/stance/repeated face are inherited or DEC-176/180 per standing/23.png and docs; dark sets 233/309/214/207 PASS against shuangjin-dark.png and street.webp.
>
> Opened (14/14 readable): D18 01-07/a/b/c.png, standing/23.png, shuangjin-dark.png, field.webp, street.webp. Checked git bf901aa02 (clean), VERSION 0.3.0, assigned docs, specs, Looks.json, wardrobe/hair/loads/capture tools, Resident C++ and tests.

## D19 · Model 15

> PASS for D19 (model 15, Martial instructor; git bf901aa0, clean, VERSION 0.3.0; editor appearance scope only).
>
> IDs (01-07 R1/R2): 296, 295, 97, 294, 15 (original), 204, 70, 122, 200, 132, 292, 82, 293, 139. Zero variant failures.
>
> Verdicts:
> Dyes/masks: PASS. Control 15 matches standing/15.png. All 13 variants dye coat/collar, shirt/trousers, and sash cleanly across Epic/Low, noon/night, rain, backs, and LOD0-2 (b); zero bleed onto skin, hair, cuffs, patch, wraps, or staff.
> Hair: PASS. Black (97/295/204/70/132), chestnut (82/294/200/139), greying (122/296/292/293) keep strands, highlight, and matched roots without halos (a/b/c).
> Skin weathering: PASS. Subtle -1..+2 span (a: 122/97/82) preserves painted depth; eyes/lips clear.
> Wear: PASS. Kept (295/15/70/122/200/293/139), dust (97/294/292), sun fade (204/82), rub (296/132) stay subtle and clean.
> Carried items: PASS. No load cut on 15; staff, grip, and hip cord intact across all 14 IDs.
> Stature/feet: PASS. 97-103% heights (122/82/97 in a/b) keep soles and staff grounded.
> Distinctness: PASS. All 14 IDs separate day and night via coat/sash/hair contrast; no duplicates.
> Dark wuxia: PASS. Matte muted dyes and restrained wear fit DEC-169, shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/changes/uncertainty: Held PASS from unaided. Standing/15.png, garment_masks.py, garment_charts.py, resident_hair.py, and resident_wardrobe.py confirm the tucked left elbow/fist, dark brows on greying hair, fixed red pin/wraps/patch, and b LOD0-2 strip are inherited/intentional. Pale wet face on c (97) is inherited rain-skin sheen (weather +1 darkens albedo); standing/15.png lacks a rain frame, and 11 non-sampled IDs lack close/back/rain views.
>
> Opened (14/14): D19/01-07.png, a/b/c.png, standing/15.png, shuangjin-dark.png, field.webp, street.webp; all listed docs, Looks.json, scripts, resident C++ and tests.

## D20 · Model 14

> FAIL on D20 model 14 variants (editor review; rev bf901aa02, VERSION 0.3.0).
>
> Dyes/masks: PASS. Clean main/layer/trim masks on 291/111/212/85/225/108/91/134/93/89/121/50/218; control 14 unchanged. Cuffs, neckband, patches, leather, metal, tools, skin, eyes stay dye-free across Epic/Low, noon/night/rain, LOD0-2.
> Hair: FAIL. On a.png top-center (24 deg) and bottom-center (75 deg shoulder), 225 (hair=2 chestnut; shared shader on 50, 121) shows a pale silvery-grey rim along the central forehead hairline above the brows: model 14's silver transition paint escapes resident_hair.py (MIXED_ROOTS covers beard/temples abs(q.x)>5.8, omitting central forehead). 85 (hair=1) has a faint 24 deg trace; 89 (hair=3) passes. Fix: extend model 14 mixed-root coverage in resident_hair.py across central forehead (abs(q.x)<=5.8 above brows) for Mode 1-2, guarding skin.
> Skin weathering: PASS (-2..+2 on 89/85/225 vs 14 keep depth, eyes, lips).
> Wear: PASS (kept 212/85/134/89/121/50/218; dust 291; fade 111; rub 225/108/91/93).
> Carried items: PASS. Light loads (291/212/85/108/134/89/218) cleanly cut tool pouch/contents while keeping cross-belt, ring, lantern, brush across LOD0-2 and rain (b-d); full loads (111/14/225/91/93/121/50) preserve it.
> Stature/feet: PASS (97-103% grounded, Epic/Low).
> Distinctness: PASS (all 14 separate Epic/Low noon/night; 50/218 narrow slightly at Low night).
> Dark wuxia: PASS (matte dyes, flax cuffs, rain match shuangjin-dark, field, street).
>
> Inherited: 14's dusk crush, unlit lantern, brush tip, rear-skirt fold highlights (standing/14.png). Uncertainty: 50/121 lack close-ups (same hair=2 shader as 225).
>
> Changes from unaided: cleared 02B crush/white-hair gap (standing/14.png is control 14), b.png bottom (capture_looks.py LOD0-2), cross-belt (resident_loads.py keeps it), and repeat calls (distinct apron values/trims); attributed 225 hairline fail to resident_hair.py.
>
> Opened (15 readable images): D20 01-07.png, a-d.png, standing/14.png, shuangjin-dark.png, field.webp, street.webp; plus required guides, specs, Looks.json, shaders, runtime, capture, tests.

## D21 · Model 07

> FAIL on D21 (model 07) variants for dark crush on ID 180; other 12 variants and control ID 7 pass.
>
> Verdicts
> Dyes/masks: FAIL (180); PASS on masks and IDs 7, 164, 270, 227, 273, 202, 171, 162, 43, 271, 247, 272, 38 (skin/hair/rope/yoke/skeins/shoes clean).
> Hair: PASS (1/2/3 on a, c, d, 01-07).
> Skin weathering: PASS (-1..+2 on a, c; freckles/eyes intact).
> Wear: PASS (0-3 natural on 01-07, a-d).
> Carried items: PASS (d, b: paddles/lashing cleanly cut on 38 across LOD0-2; yoke, skeins, held skein kept; full load kept on 272).
> Stature/feet: PASS (97-103% grounded soles, all 14 IDs, Epic/Low, rain, LOD0-2).
> Distinctness: PASS (all 14 separate noon/night).
> Dark wuxia: FAIL (180); PASS on other 13 vs shuangjin-dark and field/street.
>
> Failure
> 02.png bottom row (ID 180), apron/collar/sash/trousers across all panels (worst Epic night, Low noon/night): main 343d3a, layer 182a22, trim 173d5e all fall below Lab L=25, merging into near-black under 2850K lamps (fails DEC-169 layer separation). Fix: lift layer or trim to muted midtone (L 42-55), keeping dark-wuxia chroma and pair margins.
>
> Inherited, uncertainty & changes
> Inherited (standing/07.png, DEC-180): held skein/grip, headscarf tail, cap-rim facet, sleeve stitch, pillar framing, ID 7 stain, dim Low rain room (c).
> Revised from unaided: b bottom is LOD0-2 of 38 (capture_looks.py); d cut is intended (resident_loads.py); 227/273 and 270/272 separate by trim/hair/load (Looks.json).
> Uncertainty: other six light-load backs (270, 227, 273, 202, 171, 247) inferred from shared model-7 cut.
>
> Opened (bf901aa02a, VERSION 0.3.0): 15 images (01-07, a-d, standing/07.png, shuangjin-dark.png, field.webp, street.webp), assigned docs/specs, Looks.json, resident look/wardrobe/hair/load/capture code and tests.

## D22 · Model 09

> FAIL on D22 model 09 variants (148, 31, 277, 100, 275, 279, 167, 71, 194, 278, 48, 129, 276; control 9 matches standing/09.png).
>
> Dyes/masks: FAIL. Contrasting trim exposes a ragged facing edge at 75-deg views/portraits (a.png rows 1-2 cols 1-3 on 100/71/129; c.png top on 71; d.png nape on 100/71); smooth facing mask in T_SJ2_Inspector_Garment.png and surface.json. d.png left/right (100/71) expose a desaturated grey rear-left armpit patch (check coat mask/shading); d.png right (71) shows an undyed red-brown belt sliver above the rear sash (extend mask/trim).
> Hair: PASS (black 31/277/100/279/167/194, chestnut 148/71/278/276, greying 275/48/129; clean on a/c/d).
> Skin weathering: PASS (-2..+2 subtle on 100/129/71 in a.png; depth kept).
> Wear: PASS (0..3 subtle; wear=3 back on 148 unseen).
> Carried items: PASS (light 148/31/277/167/71/194/278 cleanly cut case/strap/hoops, keep belt/scales; full 100/275/279/48/129/276/9 match control).
> Stature/feet: PASS (97-103% grounded on 01-07 and b.png LOD0-2).
> Distinctness: PASS (14 distinct palettes; 148/275 closest at night (load/value separate); DEC-176 permits recurring face).
> Dark wuxia: PASS (matte muted dyes fit shuangjin-dark.png, field.webp, street.webp; craft hurt only by masks).
>
> Inherited/uncertainty: Handoff's night lit-left-shoulder dark patches persist equally on standing/09.png col 2 and variants (c.png top-right 71, 01-07 col 2). Also inherited: strap/ring clip, goatee wedge, cord graze, bulbous boot, ear-ribbon, dim Low noon. Low rainnoon (c.png bottom-right, 71) is unreadable for surfaces (completeness only; no rain control).
>
> Unaided changes: Reclassified inherited faults, DEC-176 reuse, b.png LOD0-2 parity, night separation, control 9 via standing/09.png, Looks.json, wardrobe/hair/loads/capture scripts; narrowed FAIL to dyes/masks.
>
> Opened: 15 images (01-07.png, a-d.png, standing/09.png, shuangjin-dark.png, field.webp, street.webp); rev bf901aa02, VERSION 0.3.0, required docs/specs/R2 README/Looks.json/tools/Resident C++/tests.

## D23 · Model 12

> PASS on D23 (Model 12 Guild broker, bf901aa02, VERSION 0.3.0; editor surface review only, no packaged play or baseline promotion).
>
> Dyes/masks: PASS. 133, 124, 287, 46, 191, 288, 98, 60, 170, 289, 58, 210, 42, 56 cleanly dye brocade, hem, trim/sash while protecting skin, eyes, gold embroidery, inner collar, shoes, abacus; ID 12 (04 R2) matches standing/12.png.
> Hair: PASS. Black, chestnut, greying match roots/strands (a, b, c).
> Skin weathering: PASS. Subtle -2..+1 shifts (a, c) preserve depth off eyes/lips.
> Wear: PASS. Kept (0), dust (287), fade (191), rub (46, 60, 210) read naturally.
> Carried items: PASS. 08 bottom confirms 124 keeps hip book/tally while 98 cleanly omits both; abacus holds on all light loads (133, 46, 191, 288, 98, 60, 210) and LOD0-2 (b).
> Stature/feet: PASS. 97-103% heights keep grounded soles and scaled contact shadows across all 15 IDs/LODs.
> Distinctness: PASS. No duplicates day/night (60 vs 210 closest green pair, separated by shade, hair, hem).
> Dark wuxia: PASS. Muted matte brocades, dry sheltered rain (c) fit DEC-169, shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Stiff sleeve, blocky hairpin, stray wisps, dark brows on grey hair, Low-noon dimness, bun crop match 12.png (DEC-180); 08 BR head crop is hip-aimed framing at 103%. Only 98 shows the hip cut close-up (shared selector); indoor site tests dry shelter only.
>
> Changes from unaided: Reversed FAIL/BLOCKED to PASS via 12.png, DEC-176/180, Looks.json, resident_wardrobe/hair/loads.py, capture_looks.py (b bottom is LOD0-2 parity; 08 BL/BR full vs light load; dimness/brows/crops inherited).
>
> Opened: 15 images (D23 01-08, a, b, c; standing/12.png; shuangjin-dark.png; field.webp; street.webp); all assigned docs, specs, data, tools, C++, tests (looks.py/test_looks.py passed).

## D24 · Model 02

> FAIL on D24 model 02 variants (bf901aa0, VERSION 0.3.0, clean tree). IDs 2, 87, 231 pass; ID 45 fails Dark wuxia palette restraint.
>
> Dyes/masks: FAIL on ID 45 main dye; PASS on masks and IDs 2, 87, 231. Zero bleed on skin, hair, straw, rope, fid, sandals; ID 2 matches standing/02.png.
> Dark wuxia: FAIL (ID 45). On 02.png row 2 (Epic/Low noon smock), b.png top-left (back) and d.png left, teal 235f63 reads too bright/clean for a quay pilot vs shuangjin-dark.png and street.webp. Fix: darken/desaturate 45 main toward muted petrol (near 104148), keeping iron pants and sand sash. IDs 87, 231 fit Dark wuxia and both targets.
> Hair: PASS. Black (45), chestnut (87), greying (231) read cleanly in a.png, b.png, c.png with matched roots/brows and stable LOD0-2 silver.
> Skin weathering: PASS. +1 (87), +2 (45, 231) preserve painted depth, eyes, lips.
> Wear: PASS. Kept (87), faded (45), rubbed (231) show no banding (partly under cape).
> Carried items: PASS. Fid/strap kept on 2, 45 (d.png left), cleanly cut with no stub/shadow ghost on 87 (01.png, a.png) and 231 (d.png right, b.png LOD0-2); coil kept on all.
> Stature/feet: PASS. 97% (87), 100% (2, 231), 102% (45) stay grounded.
> Distinctness: PASS. All four separate day/night, Epic/Low.
>
> Inherited/unaided changes: Chinstrap float/gap, chin clip, eye drift, night uplight, rope-straw clipping and Low brim shadow match standing/02.png (reclassified inherited). b.png bottom row is 231 LOD0-2 (reclassified duplicate to PASS). Right-ear pale wedge unchanged on front views vs control; unverified laterally (no side view).
>
> Opened: D24 01, 02, a-d.png; standing/02.png; shuangjin-dark.png; field.webp; street.webp; all assigned docs, specs, Looks.json, scripts, runtime sources, tests.
