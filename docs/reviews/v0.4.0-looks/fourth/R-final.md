# Comparison · Art Reviewer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## R01 · Model 17

> FAIL on R01 variants (model 17, ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0; IDs 303, 175, 157, 182, 176, 78, 163, 151, 166, 17, 198, 145, 150, 128).
>
> Dyes/masks: PASS. Clean main/layer/trim separation on 13 variants and control 17; zero bleed on skin, hair, hat, rope, cuffs, wraps, shoes, fruit, or patches across fronts, backs (b), LOD0-2 (b), and rain (c).
> Hair: PASS. Black, chestnut, and greying hold noon/night without brim-root leak (a, c).
> Skin weathering: PASS. -1 to +2 shifts exposed skin naturally without tinting eyes/teeth/lips (a).
> Wear: PASS. Kept, dusty shins (303), sun-faded shoulders (157, 176, 78, 163), rubbed waist/elbows (166, 198, 150, 128) stay restrained.
> Carried items: PASS. No load cut; hat, harness, persimmon, and back basket preserved.
> Stature/feet: PASS. 97-103% scaling stays grounded on flagstones across rows and LODs.
> Distinctness: FAIL. 182 (02.png bottom, cols 1-4, jacket/collar/apron/trousers) and 145 (06.png bottom, cols 1-4) read as near-duplicates: shared black hair, -1 weathering, kept wear, red-brown jacket, green collar, and green lowers converging at night/Low. Fix: move 145 layer/trim off green (bistre/flax) or shift 182 jacket/hair. Other 12 separate well.
> Dark wuxia: PASS. Muted matte palettes fit shuangjin-dark.png, field.webp, and street.webp.
>
> Inherited/changes: Gaze, teeth, mottled/waxy skin, bangs, brim, grip, strap, apron wedge, Low-noon shadow, night uplight, and bokeh match standing/17.png (inherited, unwaived). DEC-176 allows shared face; standing/17.png plus 97-103% height explain hat-peak basket; capture_looks.py confirms b bottom is LOD0-2 continuity. Uncertainty: no rain control in standing/17.png; 12 backs unseen.
>
> Opened: 14 images (R01 01-07, a, b, c; standing/17.png; shuangjin-dark.png; field.webp; street.webp), required docs, ea2a849e5 Looks.json/look_outfits.py, shader/runtime/test code.

## R02 · Model 05

> FAIL: model 05 variants at ea2a849e5 (HEAD 32e0793b7, VERSION 0.3.0; IDs 244, 62, 264, 94, 83, 52, 119, 25, 229, 105, 183, 263, 5, 80, 135).
>
> Dyes/masks: PASS. Clean separation/weave on 14 variants; 5 matches control; no bleed onto skin, hair, pins, shoes, gear.
> Hair: PASS. Black, chestnut, greying hold on 01-08, a-c (244 darker brows fine at 75 deg).
> Skin weathering: PASS. Subtle -2 (83, 183) to +2 (244) keeps painted depth, eyes, lips.
> Wear: PASS. Kept, hem dust (263), shoulder fade (119, 229), sleeve rub (244, 52, 135) clean.
> Carried items: PASS. Light loads (244, 62, 264, 94, 83, 119, 25, 229) cut tin/net cleanly across presets, rain, LOD0-2, keeping caddy/lid/tassels; other 7 keep gear.
> Stature/feet: PASS. 97-103% heights grounded with scaled sole contact.
> Distinctness: FAIL. On 01.png top (244: olive/copper/shell, grey, light) vs bottom (62: smoke/wine/sand, grey, light), cols 2-4 (Epic night, Low) collapse into near-duplicates; 62 also nears 25 (04.png bottom col 2) at night. Fix: recolor 62/244 in look_outfits.py off olive/smoke+tan+brown; add model 5 to looks.py contrasts_at_night.
> Dark wuxia: PASS. Matte cloth matches shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Pale face vs brown hands indoors persists on standing/05.png (softer on +2 244, wider on -2 83 at 24 deg). Rear arm, lid, bright back, dim Low noon match control. No rainnoon control for c.png BR Low dimness (Epic rain dry/legible).
>
> Unaided changes: Cleared b.png bottom (LOD0-2), 08.png bottom crop (load camera), a.png col-1 (97% height) and inherited pose/lighting via capture_looks.py, standing/05.png.
>
> Opened: 01-08.png, a-c.png, standing/05.png, shuangjin-dark.png, field.webp, street.webp (15 images); listed docs, code, tests, ea2a849e5 data.

## R03 · Model 11

> FAIL: R03 model 11 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0; editor-only).
>
> IDs: 11, 47, 49, 76, 92, 143, 156, 161, 216, 234, 237, 241, 285, 286.
> Dyes/masks: PASS. Clean cloth masks, zero bleed onto skin/leather/metal/cap/collar/cuffs on all 13 variants; 11 (03 top) matches control; Epic/Low, b LOD0-2 hold.
> Hair: FAIL. Chestnut 234 reads at temples (a top-mid); greying 161 (a top-right, b top-left temples/nape/brows) stays near-black like 216; 76/285 unreadable under cap at 4.5m. Fix: boost resident_hair.py BEDS[11] silver (0.1917), brow blend (0.24).
> Skin weathering: PASS. Subtle -1 (234) to +2 (161/216) shift (a/c) keeps painted depth.
> Wear: PASS. Kept (49,92,143,234,286), dust (156,285), faded (76,161,237), rubbed (47,216,241) and c rain read cleanly.
> Carried items: PASS. No load cut; sword, pendant, plates, cap intact on all 14 IDs/presets/LODs.
> Stature/feet: PASS. 97-103% heights (161/285 to 76/216) grounded throughout.
> Distinctness: FAIL. Night/Low 4.5m near-duplicates: 143 (01 top) vs 156 (03 bot, green); 234 (06 top) vs 76 (07 top, plum); milder 161/286 skirt, 237/47 night overlap. Fix: separate 143/156 and 234/76 hues/values.
> Dark wuxia: FAIL. 234 (06 top, a mid-bot), 76 (07 top) plum/purple and 143 (01 top) bright green clash with shuangjin-dark.png, field.webp, street.webp. Fix: re-dye to dark slate, umber, russet or pine.
>
> Inherited/unaided deltas: Nostril/chin marks, boxy/muddy mantle, waxy cap, unstrapped scabbard, hand-hilt contact, 11's red vent match standing/11.png. Shared face allowed (DEC-176); a/c hat crop is 216 at 103%; b bottom 3 are LOD0-2; c rain matches 04-top.
>
> Opened: 01-07.png, a/b/c.png, standing/11.png, shuangjin-dark.png, field.webp, street.webp (14 images); ea2a849e5 Looks.json/look_outfits.py, assigned docs/scripts/code/tests.

## R04 · Model 02

> PASS on R04 model 02 variants (IDs 45, 87, 231; original ID 2 preserved; capture ea2a849e5, checkout 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: PASS. 45 (mugwort/fawn/fir), 87 (madder/stone/ink), 231 (reed/night/clove) dye tunic, trousers, and sash cleanly across Epic/Low noon/night, rain, LOD0-2; cape, hat, coil, sandals, skin, 45's fid stay undyed. 2 matches control.
> Hair: PASS. 45 black, 87 chestnut, 231 greying keep strand depth, moving sheen, harmonised brows, clean back/LOD parity.
> Skin weathering: PASS. 87 (+1), 45/231 (+2) warm exposed skin smoothly; eyes/lips untouched.
> Wear: PASS. 87 kept, 45 shoulder fade, 231 waist/elbow rub read naturally without back striping; 231 darkens credibly in rain (wear=1 unused on 02).
> Carried items: PASS. 2, 45 keep fid, loop, coil; 87, 231 excise fid/loop cleanly (d/b/01/02.png), coil intact.
> Stature/feet: PASS. 87 (97%), 2/231 (100%), 45 (102%) stay grounded across presets/LODs.
> Distinctness: PASS. All four separate by value split, dyes, hair, height, load, day and night.
> Dark wuxia: PASS. Matte cloth and weather fit shuangjin-dark.png, field.webp, street.webp (45's fir sash reads slightly bright at noon yet muted).
>
> Inherited/uncertainty: Chin-strap jaw gap, soft hat weave, straw-coil piercing, gaze, night sheen, far brim shadow match standing/02.png (DEC-180). No side view checks the standing right-ear wedge; frontal views show no regression.
>
> Changes from unaided: Reversed b.png Fail and a.png/d.png fixes to PASS; capture_looks.py, resident_loads.py, ea2a849e5 Looks.json, standing/02.png, and DEC-176 confirm LOD0-2 parity, intentional height/load cuts, and inherited flaws.
>
> Opened: 10 images (R04 01.png, 02.png, a.png, b.png, c.png, d.png, standing/02.png, shuangjin-dark.png, field.webp, street.webp), assigned docs/specs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture scripts, Resident C++, tests.

## R05 · Model 06

> FAIL (R05, model 06 FishSeller, ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0; IDs 6, 30, 74, 84, 149, 172, 190, 193, 235, 265, 266, 267, 268, 269).
>
> Dyes/masks: PASS. Control 6 (05 top) matches standing/06.png; clean masks on 13 variants, zero bleed to skin/hat/apron/creel/rope/cloth/wraps/shoes; 74 rain (c bottom) holds.
> Hair: FAIL. 74 (a col 1, c top-left, hair=1) makes right mustache cards pitch-black (harsher than control; Lock bypasses r06.py Dark=0.5). 172 (a col 3, b top-left, hair=3) greys temples/nape while painted mustache/chin stay dark (84 similar): r06.py FACE runs outside resident_hair.beds(). Fix: soften Mode 1 on 06 mustache; tint r06 facial hair by HairTone.
> Skin weathering: PASS (-1..+2 natural on 84/172/74; 24° lip softening from r06 skin constant not player-visible).
> Wear: PASS (0-3 clean).
> Carried items: PASS (no cut; creel/fish/rope/toggle/cloth intact across all IDs, 74 LOD0-2 b bottom).
> Stature/feet: PASS (97-103%; soles flush).
> Distinctness: PASS (caution). All 14 distinct at noon; night converges 269 (04 bot)/172 (06 top) and 265/84 (02).
> Dark wuxia: FAIL. Noon 149 (06 bot trousers, WOAD) reads vivid violet-indigo, 235 (03 top smock, INDIGO) bright cobalt vs shuangjin-dark.png (268 05 bot FIR/SHELL, 269 04 bot FIR borderline). Fix: mute/darken 149 layer, 235 main.
>
> Inherited (standing/06.png): glossy mottled face, chunky hat normals, collar gap, blurry chin tuft, calf dust, Low shade, warm night shift. Uncertainty: no -2 weather.
> Unaided changes: b bottom = clean 74 LOD0-2; c bottom-right = Low rainnoon (DEC-161); face/hat/apron = control/oilcloth; control+code exposed hair regression, 269/172 night convergence.
> Opened: 01-07, a-c, standing/06.png, shuangjin-dark.png, field.webp, street.webp (14 images); ea2a849e5 Looks.json/look_outfits.py, DEC-169/176/180, ART-048, AC-016-018, guides/specs/code/tests.

## R06 · Model 22

> PASS on R06 model 22 variants (248, 243, 242; original 22 matches standing/22.png; ea2a849e5 data, checkout 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: PASS. 248 (hemlock/pearl/ash), 243 (wine/sand/stone), 242 (indigo/flax/ash) stay matte with clean masks, no bleed onto skin, hair, bronze, leather, or shoes.
> Hair: PASS. 248 black, 243 chestnut, 242 greying keep clean strands and roots; 243 warms auburn at night beside darker brows (a.png, c.png), fine at player range (01.png).
> Skin weathering: PASS. Subtle +1 (248, 243) and -1 (242) preserve eyes, lids, lips, and painted depth.
> Wear: PASS. 243 dusty shins, 248 faded shoulders, 242 kept read naturally; 243 stays dry indoors in rainnoon (c.png). Wear 3 unused on 22.
> Carried items: PASS. 248 and 242 preserve incense case, sticks, cap, bell, cord; 243 cleanly removes case, sticks, cap, loop across Epic/Low, back, load, LOD0-2 (01/b/c/d.png), keeping bell and cord.
> Stature/feet: PASS. 243 (97%), 248 (100%), 242 (103%), 22 (100%) scale cleanly with planted soles.
> Distinctness: PASS. All four separate day and night on Epic/Low; 242 turns cool slate-grey at night, distinct from 248 olive-green, 243 russet-wine, 22 ochre.
> Dark wuxia: PASS vs shuangjin-dark.png, field.webp, street.webp.
>
> Inherited: night wall shadow still omits crown/pin equally on 248, 243, 242, 22, control (01/02/c.png); dim backlit backs (b.png, inspectable), night crown gloss (c.png), 103% crown crop (a.png), sleeve/beard-tip stiffness match control.
>
> Unaided changes: reversed fails/revises using standing/22.png, ea2a849e5 Looks.json/look_outfits.py, and capture_looks.py confirming 243 carry=1, b.png LOD0-2, c.png rainnoon, 242 lamp shift, d.png load framing.
>
> Opened: 10 images (R06 01/02/a/b/c/d.png, standing/22.png, shuangjin-dark.png, field.webp, street.webp) plus required guides, specs, ea2a849e5 data, scripts, runtime, tests.

## R07 · Model 07

> FAIL on R07 variants at ea2a849e5 (checkout 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: PASS (all 14 IDs clean; no bleed onto skin/hair/hands/skeins/yoke/scarf/shoes; dim trim on 273/272).
> Hair: PASS (black 43/162/180/247/271/273, chestnut 38/164/202/270, greying 171/227/272 in a/c/d).
> Skin weathering: PASS (-1..+2 in a/c; -2 unused).
> Wear: PASS (kept 7/162/247, dust 270/273, fade 38/171/202/271, rub 43/164/180/227/272; 38 dry indoors in c).
> Carried items: PASS (light 38/171/202/227/247/270/273 cleanly cuts paddles/lashing in b/d/LOD0-2; full kept on 7/43/162/164/180/271/272).
> Stature/feet: PASS (97-103% scale, grounded soles across all 14).
> Dark wuxia: PASS (matte tones fit shuangjin-dark, field, street).
> Distinctness: FAIL.
>
> Failures:
> 1) 05 top (270) vs 05 bot (272), dress/lowers noon/night: mulberry/umber and cloud/fog merge to brown-over-grey at night (dE 8.5/10.0); shift one dress or lower.
> 2) 01 top (164) vs 03 top (271), dress/lowers night: petrol/pine over copper/reed merge to dark-green-over-tan (dE 7.1/15.1); recolour one main/layer.
> 3) 07 top (273) vs 07 bot (227), dress/lowers night: lichen/moss over night/tar merge to olive-over-charcoal (dE 9.4/11.8), 273 clove trim crushes on apron; separate dress/lower, lift 273 trim.
> Tighten looks.py contrasts_at_night against trim-only passes. Remaining IDs (7/38/43/162/171/180/202/247) read distinct.
>
> Inherited (standing/07.png, DEC-180): blue hands/grip, 7 apron blotch (06 top), hairline shadow, stiff tail, armhole seam (d left). Uncertainty: 38 bun cropped in a/c/d (102% height, fixed camera); editor-only.
>
> Unaided changes: cleared 06 top blotch (standing/07.png), b bottom repeats (capture_looks.py LOD0-2), b/d paddles (resident_loads.py carry=1), a right hair (hair=3), 02/03/04 overlap (ea2a849e5 data).
>
> Opened (15): 01-07, a-d, standing/07.png, shuangjin-dark.png, field.webp, street.webp; all readable (Epic sign-off, Low completeness).

## R08 · Model 19

> PASS on R08 (model 19 Mender variants at ea2a849e5; editor surface review only, no packaged play or baseline promotion).
>
> Dyes/masks: PASS across 13 variants (54, 26, 196, 109, 177, 158, 220, 32, 118, 39, 69, 192, 305) plus unmodified control 19 (05 bottom); jacket, layer, trim separate cleanly without skin, hair, apron, cap, or prop bleed.
> Hair: PASS; black (196/39/69), chestnut (26/177/118/305), greying (54/109/158/220/32/192) recolor strands/roots cleanly in noon/night (a, c), no silver halo or lip bleed.
> Skin weathering: PASS for assigned -1..+2 (a: 109/69/26); -2 unused on model 19.
> Wear: PASS; kept, dust (305), sun fade (158/220), and rub (26/196/32/118/69/192) read naturally (305/158/220 at 4.5m only).
> Carried items: PASS; belt roll/tools cut cleanly on 54/196/177/158/220/118/69 (d, c rain, b LOD0-2, 01-07 Low), kept on other 7; jar/drill preserved on all 14.
> Stature/feet: PASS; 97-103% anchors cleanly at soles.
> Distinctness: PASS; all 14 separate on Epic/Low noon/night.
> Dark wuxia: PASS; matte muted dyes fit shuangjin-dark, field, street, and DEC-169 (196 three-hue mix stays muted).
>
> Inherited (equal on standing/19.png, no waiver): stiff/glossy apron, glossy drill whorl, stiff beard cards, splayed jar grip, rear left-sandal stone contact, warm night key, Low-noon shadow depth (Low passes completeness).
>
> Changes from unaided: cleared 05-bottom (ea2a849e5 Looks.json, standing/19.png confirm control 19), b-bottom (brief/capture_looks.py confirm 69 LOD0-2), d apron/grip (inherited; roll cut clean), 03-top/pair flags (checked vs standing/19.png, shuangjin-dark.png).
>
> Opened (15 readable images): R08 01-07, a-d; standing/19.png, shuangjin-dark.png, field.webp, street.webp. Repo review: HEAD 32e0793b7, VERSION 0.3.0, ea2a849e5 Looks.json/look_outfits.py, required guides/specs (ART-048, AC-016-018, §9), wardrobe/hair/loads/capture tools, resident actor/subsystem/look code/tests.

## R09 · Model 08

> PASS on R09 model 08 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0; editor only).
>
> Dyes/masks: PASS. Variants 86, 187, 99, 51, 113, 96, 117, 274, 81, 27, 211, 63, 230 cleanly dye cloth with zero bleed onto skin, cap, collar/cuffs, towel, sling, wood, or shoes; original 8 (06 top) matches standing/08.png. Minor: 02 bottom (51) TAR sash reads dim on OLIVE jacket (Low noon); optional: lighten trim.
> Hair: PASS. Black (230), chestnut (99), greying (187) hold cleanly noon/night and rear (a/b/c); no bleed.
> Skin weathering: PASS. -1 (187), 0 (230), +2 (99) keep facial depth and match hands (a).
> Wear: PASS. Kept (8/113/96/117/81/63/230), dust (274), fade (211), rub (86/187/99/51/27) read organically.
> Carried items: PASS. No load cut; chopsticks, towel, sling, steamer rack stay intact/undyed across all 14 and LOD0-2 (b).
> Stature/feet: PASS. 97-103% scaling (187 vs 230, a/b) stays flat-planted with scaled sole shadows.
> Distinctness: PASS. All 14 separate day/night; 99/51 share dark night jackets (dE 6.0) but separate via apron/sash.
> Dark wuxia: PASS. Muted matte cloth, pale cuffs/collar fit shuangjin-dark, street, field; sheltered rain stays dry (c).
>
> Inherited (equal on standing/08.png): lumpy cap, stiff beard tufts, rigid hands, hoop tangent, rack-sash touch, dim Low faces. Uncertainty: no weather -2 on model 08; wear 1/2 lack close-ups; Low rain (c bottom-right) dims face yet keeps completeness.
> Unaided changes: cleared 06 top (original 8), b bottom (230 LOD0-2), shared face (DEC-176), inherited faults (standing/08.png), and 02 bottom (51) Revise to Pass-with-note via shuangjin-dark.
>
> Opened (14 images): R09 01-07, a-c, standing/08.png, shuangjin-dark.png, field.webp, street.webp; ea2a849e5 Looks.json/look_outfits.py, required docs, resident code/tests.

## R10 · Model 23

> FAIL on R10 variants (model 23, ea2a849e5; HEAD 32e0793b7, v0.3.0; editor-only).
>
> Verdicts:
> Dyes/masks: FAIL (masks clean on headwrap/leather/metal/skin/props; 233 night crush, 310 clash).
> Hair: PASS (black 217, chestnut 206, greying 308 clean on a/b/c).
> Skin weathering: PASS (-1 217 to +2 206/308; depth kept, eyes/lips clean).
> Wear: PASS (0–3, c rain clean; uncertainty: wear=3 seen at 4.5 m only).
> Carried items: PASS (no cut on 23; flags, frame, hand props preserved).
> Stature/feet: PASS (97–103% planted, clean shadows; b LOD0–2 hold).
> Distinctness: FAIL (236/209 near-duplicate; 207/250 close at night).
> Dark wuxia: FAIL (310 clash; 233 night crush; 214/308 wrap slightly bright).
>
> IDs: control 23 (05.bot) matches standing/23.png. Pass: 309 (01.bot), 240 (02.top), 206 (02.bot), 214 (03.top), 308 (04.bot/a/b/c), 217 (06.bot), 208 (07.bot).
> FAIL 310 (01.top, noon cols 1/3, tunic/cape/trousers): plum+petrol+blue clash; shift tunic ash/umber or cape charcoal.
> FAIL 236 (04.top) & 209 (07.top, cols 1–4, tunic/cape/trousers): near-duplicate blue+teal (CIE76 22.3); move one to warm earth/slate.
> FAIL 233 (05.top, night cols 2/4, cape/wrap/trousers): NIGHT/WOAD crush into shadow; lift layer/trim value.
> Warn 207 (03.bot) & 250 (06.top, night cols 2/4, tunic/cape): wine/cedar tunics merge (night ΔE 3.8); widen contrast.
>
> Inherited (standing/23.png, unwaived): chin grey crescent, left-ear speck, black cape holes, waxy night face, hand pinch, wall head-tangent.
>
> Unaided changes: chin/ear/holes/pinch/tangent now inherited (standing/23.png); 05.bot is control 23 (ea2a849e5 Looks.json); b bottom is LOD0–2 pass (capture_looks.py); a height/hair intended.
>
> Opened: 01–07, a, b, c; standing/23.png, shuangjin-dark.png, field.webp, street.webp; shared docs, DEC-169/176/180, ART-048, AC-016–018, spec §9, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture/tests.

## R11 · Model 20

> FAIL on R11 model 20 variants (ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: PASS (clean masks across Epic/Low, noon/night, rain, LOD0-2; no bleed).
> Hair: PASS (black/chestnut/greying clean on a/b; 306 brows dark in portrait a, fine at 4.5m).
> Skin weathering: PASS (natural -1/+1/+2 on a, preserves depth).
> Wear: PASS (kept/dust/fade/rub subtle, no banding).
> Carried items: PASS (no cut; barrel/rope/dipper preserved).
> Stature/feet: PASS (97-103% on b; soles grounded across views/LODs/rain).
> Distinctness: FAIL.
> Dark wuxia: FAIL.
>
> IDs and failures:
> Control 20 (05 top) matches standing/20.png. Pass: 245 (02 top), 249 (02 bot), 306 (05 bot). Pass w/ notes: 103 (01 bot, cool blue/green), 53 (03 bot), 130 (06 top), 138 (06 bot; indigo shirts merge at night—separate hue/value).
> Fail:
> 223 (07 top, chest): cedar shirt fuses with vest/headband day/night; lighten/cool shirt.
> 73 (01 top, c top-right, chest/legs): bark merges with vest at night, shell pants pale on stone; cool/lighten shirt, deepen pants.
> 61 (03 top, torso/legs): monochrome teal/petrol merges at night/Low; separate trouser hue/value.
> 195 (07 bot, full): dark olive/cypress duplicates 20 at night/Low, merges with vest; re-dye off green.
> 146 (04 bot), 168 (04 top): 6/14 green cluster; 146 mirrors 53 at Low/night, 168 fir bright at noon; move one off green, mute fir.
>
> Inherited (standing/20.png): orange night skin, flared ear, pinched collar, dipper/grip, 103% bun crop, unchanged vest/headband/sandals/face (DEC-176/180).
>
> Changed from unaided: Retracted cuff mismatch (undyed cuff hem: garment_masks.py, garment_charts.py, character-art.md), b scale/repeat (97/103%, LOD0-2: capture_looks.py), c repeat/blank/ear/skin (73 layout, standing/20.png).
>
> Opened (14 readable): R11 01-07, a, b, c; standing/20.png; shuangjin-dark.png; field.webp; street.webp; ea2a849e5 Looks.json/look_outfits.py, specs/code.

## R12 · Model 14

> FAIL (R12 model 14, ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: FAIL (masks clean, zero bleed; night palette fails on 134, 212).
> Hair: PASS (black 85/108/134/291, chestnut 50/121/225, greying 89/91/93/111/212/218 hold in portrait/rear/rain/LOD0-2).
> Skin weathering: PASS (-2..+2 natural on 89/85/225; eyes/lips clear).
> Wear: PASS (kept, dust 291, fade 111, rub 91/93/108/225 clean).
> Carried items: PASS (pouch cut cleanly on 85/89/108/134/212/218/291, verified d.png and b.png LOD0-2; cross-belt/lantern/brush intact; pouch kept on 14/50/91/93/111/121/225).
> Stature/feet: PASS (97-103% grounded on all 14 IDs).
> Distinctness: FAIL (93 vs 85 collide at night).
> Dark wuxia: FAIL (212 near-black apron, 134 night crush; 50/89/91/108/111/121/218/225/291 fit; 14 matches control).
>
> Failures:
> 1. 06.png top (93) vs bottom (85), cols 2/4 (Epic/Low night): olive-grey coat and dark-green apron collide (night dE apron 6.3, coat 13.4). Fix: move one apron off dark green and widen coat contrast.
> 2. 01.png bottom (134), cols 2/4 (night): graphite coat and indigo apron crush near-black under warm light. Fix: lift/warm apron or coat.
> 3. 05.png bottom (212), cols 2/4 (night): near-black cypress apron (182a22) crushes folds/patch. Fix: lift apron to dark midtone.
>
> Inherited/uncertainty: Hard hairline, mottled skin, brush/goatee contact, bulky cuffs, unlit lantern, monochrome control 14, and glossy Body skirt sheen vs matte Tile apron (b.png/d.png) are inherited (standing/14.png, colour-only resident_wardrobe.py). Uncertainty: no d.png side control; no close-ups for wear 1 (291) or 2 (111).
>
> Changed from unaided: 04.png top is control 14; b.png bottom is LOD0-2 parity; face/cuff/brush/sheen issues are inherited (standing/14.png, shader).
>
> Opened: 01-07.png, a-d.png, standing/14.png, shuangjin-dark.png, field.webp, street.webp (15 images); repo docs/specs/DEC-169/176/180, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/actor/tests.

## R13 · Model 21

> FAIL on R13 model 21 variants at ea2a849e5 (HEAD 32e0793b7, VERSION 0.3.0; IDs 215, 141, 155, 21, 28, 178, 181, 37, 307, 106, 102, 238, 127, 142).
>
> Verdicts: Dyes/masks PASS (clean masks, zero bleed; original 21 on 02.png bottom matches control). Hair PASS (black/chestnut/greying strands/brows/roots clean; mild youth-face tension on 142/215 fits DEC-176/ART-048). Skin weathering PASS (-2..+2 clean on 141/142/178). Wear PASS (subtle dust 181/307, fade 155/178/37, rub 215/28/142). Carried items PASS (basket/flowers preserved; no load cut). Stature/feet PASS (97-103% grounded). Distinctness FAIL. Dark wuxia PASS (matte muted dyes fit shuangjin-dark.png, field.webp, street.webp; 141 fir skirt cleanest yet grounded).
>
> Failure: 238 (06.png bottom, Epic noon/night jacket/skirt/sash/hair) duplicates original 21 (02.png bottom). Walnut/sage/cypress with black hair collapses into 21's brown/olive/dark-sash look, worst at night (jacket lantern dE 8.1; looks.py skips originals in contrasts_at_night). Fix: shift 238 off brown-over-sage (vary jacket/skirt hue/value, add sash/hair contrast) and check originals in contrasts_at_night. 102 (06.png top) and 178 (03.png bottom) share a green/maroon night family yet differ in jacket value/hair; other IDs read distinct.
>
> Inherited (equal on standing/21.png, not waived): Low noon/rain face darkening, neck creases, cap buds, apron folds, dappled noon shadow, warm night face, and faint right-cheek pale line/smudge at night (21.png and c.png top-left 141; absent at 4.5m). Uncertainty: only 141 has night portrait, rain, LOD views.
>
> Unaided changes: standing/21.png proved Low darkening, creases, buds, apron, night warmth inherited; capture_looks.py confirmed b.png bottom trio is LOD0-2 (PASS); 307/127 and hair cleared.
>
> Opened: 01.png-07.png, a.png, b.png, c.png, standing/21.png, shuangjin-dark.png, field.webp, street.webp (14 images); required docs, specs, code, tests, ea2a849e5 Looks.json/look_outfits.py.

## R14 · Model 09

> FAIL on R14 model 09 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: FAIL. On d.png (100 left, 71 right) and player-distance b.png top (100, 71), a pale grey undyed blotch sits in the rear left armpit crease; standing/09.png bottom-left is uniform grey. Fix: close the coat mask gap in 09/surface.json or garment_masks.py, rebuild T_SJ2_Inspector_Garment.png. Skin, cuffs, sash, leather and brass stay clean.
> Distinctness: FAIL. On 01.png top (278 CLAY/INK) and bottom (276 BARK/CLOVE), brown coats, dark trims, brown hair and 103/102% heights collapse at night (cols 2, 4). Fix: re-dye 278 or 276 in look_outfits.py. Greens crowd at night (279/71, 129/31); 48, 100, 148, 167, 194, 275, 277 and control 9 otherwise separate.
> Hair: PASS (100 black, 71 chestnut, 129 greying; minor: 129 brows stay darker in a.png top-right).
> Skin weathering: PASS (-2 on 100 to +2 on 71/148/167/278; clean on a.png).
> Wear: PASS (kept 276/100/279/48/277/31/194, dust 278/275/71, fade 129/167, rub 148).
> Carried items: PASS (case/strap cleanly cut on 278, 148, 277, 31, 71, 167, 194 through LOD0-2; belt/scales kept).
> Stature/feet: PASS (97-103%, grounded soles).
> Dark wuxia: PASS (matte muted cloth; c.png bottom-right 71 Low rain too dark indoors to judge dye/trim, completeness only).
>
> Inherited/changes: Night left-shoulder dark mottling persists equally on standing/09.png (inherited). Goatee edge, chin gloss, cropped hats, grip/pan (a/c) and case ring/loop (d left) reclassified inherited via standing/09.png. b.png bottom confirmed clean LOD0-2 of 71; c.png bottom Epic/Low rain.
>
> Opened 15 images: R14 01-07.png, a-d.png, standing/09.png, shuangjin-dark.png, field.webp, street.webp; plus required docs, ea2a849e5 data, wardrobe/hair/loads/actor/capture code, tests.

## R15 · Model 10

> PASS on R15 model 10 editor variants (ea2a849e5; no packaged play or baseline promotion). All 14 IDs covered (control 10 + 13 variants).
>
> Dyes/masks: PASS. Clean vest/sleeve-skirt/sash separation; inner collar, skin, hair, props, shoes, weave and stitches unbled.
> Hair: PASS. Black (68/79/199/283/57/280), chestnut (115/282/281/66) and greying (75/232/284) match roots, strands and brows (a/b/c).
> Skin weathering: PASS. Sheltered (-2/-1) to weathered (+1/+2: 232/283/75/281) shifts naturally; eyes/lips clean (a).
> Wear: PASS. Kept (0), hem dust (283/281), shoulder fade (75) and waist/elbow rub (66) stay subtle, no banding.
> Carried items: PASS. Left-hip manifest cleanly cut on 68/115/199/282/66/280 with intact cord/shadow; brush, seal, tally and ledger preserved across all 14 (d/b).
> Stature/feet: PASS. 97–103% scaling stays grounded with scaled sole shadows (Epic/Low).
> Distinctness: PASS. No duplicates; closest night pairs (68/79, 75/282) separate by vest, sash, hair, load.
> Dark wuxia: PASS. Matte midtones fit shuangjin-dark.png, field.webp, street.webp; 115 stays dry in rain (c) and stable at LOD0–2 (b).
>
> Inherited/uncertainty: Skirt flare, off-book gaze, grips, ear, cheek hair tips, brush loop, glued props, night skin sheen and rear black-hair sheen match standing/10.png unchanged (no waiver). Uncertainty: backlit LOD0–2 detail (b), dim Low rain (c), cropped 75 bun top (a), no wear 1/3 closeups.
>
> Changed from unaided (Fail/Revise to PASS): DEC-176 permits shared face; standing/10.png proves mesh/pose/sheen inherited and 05t is control 10; resident_loads.py and ea2a849e5 Looks.json explain 6 manifest cuts; b bottom is LOD0–2; c bottom is Epic/Low rain plus padding; character-art.md fits fir/wine cloth.
>
> Opened: 15 images (R15 01–07, a–d; standing/10.png; shuangjin-dark.png; field.webp; street.webp); HEAD 32e0793b7, VERSION 0.3.0, ea2a849e5 Looks.json/look_outfits.py, shared/character/v0.4.0 docs, wardrobe/hair/loads/capture scripts, Resident C++/tests.

## R16 · Model 01

> FAIL on R16 variants (model 01, ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Verdicts:
> Dyes/masks: FAIL (masks clean, no bleed; palette defects below).
> Hair: PASS (35 chestnut clear at temples; 173 greying subtle under scarf).
> Skin weathering: PASS (-1 to +2 natural across 88/35/173; depth kept).
> Wear: PASS (kept/dust/fade/rub subtle on Epic/Low/rain).
> Carried items: PASS (no cut; crate, ropes, pads, grip intact across LOD0-2).
> Stature/feet: PASS (97-103% visible, soles planted).
> Distinctness: FAIL (night lantern convergence).
> Dark wuxia: FAIL (washed 125; night trouser crush).
>
> IDs (all 15):
> Pass (9): 1 (control, 04 bot), 35, 72, 59, 252, 251, 55, 147, 159.
> Fail (6):
> 125 (02 bot, jacket/trousers): REED/SAND reads flat pale khaki, echoing 72; deepen jacket or trousers.
> 88 (03 top), 152 (05 bot), 173 (07 bot) night trousers (Epic/Low): CLOVE/IRON/CYPRESS crush near-black past control 1, with dark-on-darker 88/173; lift trouser value, separate 173 hue.
> 44 (06 bot), 154 (08 top) night figures (Epic/Low): RAIN/LICHEN jackets dull olive-grey over dark trousers, converging with control 1; shift jacket hue/value or lift trim/trousers.
>
> Inherited (on standing/01.png): cheek/chin mottling, ear specular, smooth pads, stiff hand, loose lower crate rope, pinched rear cuff, pilot/pillar overlap, fixed scarf/footwear. Uncertainty: rear views only for 88/173; subtle 173 greying.
>
> Unaided changes: b.png bottom is clean LOD0-2 (capture_looks.py); a.png top is 88/35/173 hair/weather/height span; matte rain cloth (c.png) fits DEC-169/visual-fidelity; 08 single row fits 15-look count; 04 bot is control 1.
>
> Opened (15 images): R16 01-08, a, b, c; standing/01.png; shuangjin-dark.png; field.webp; street.webp; plus required repo docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/load/capture/runtime/tests.

## R17 · Model 12

> FAIL on R17 (Model 12, Broker, ea2a849e5).
>
> Verdicts: Dyes/masks PASS; Hair PASS; Skin weathering PASS; Wear PASS; Carried items PASS (hip cut clean, abacus kept); Stature/feet PASS; Dark wuxia PASS; Distinctness FAIL.
>
> IDs: 12 (03B control), 98 (01B), 287 (02T), 133 (02B), 124 (03T), 191 (04T), 56 (04B), 42 (06T), 288 (08T) pass; 170 (05T) has low trim contrast; 289 (01T) narrows toward 124 (03T) at night (non-blocking).
>
> Failures (Distinctness):
> 1. 05B (210 fir), 07T (60 sage), 07B (46 rain), cols 2 & 4 (night) plus 05B vs 07T col 1 (noon): robe and shared clove sash/trim (352028) converge into near-duplicate olive-sage coats under warm light in a 7-green set. Fix: shift 60 or 210 out of green and give 46/60 contrasting light or ochre trim.
> 2. 06B (58 woad/cord, grey hair) vs 03B (12 control), cols 2 & 4 (night): navy darkens to charcoal-plum with dark sash, mimicking 12. Fix: lighten 58's sash/trim or change hair.
>
> Inherited (standing/12.png, unwaived): bulging right sleeve, dim Low-noon/rain exposure, bun-tip portrait clip, grey-hair brown brows, stray bun wisps. Uncertainty: weather=+2 absent on model 12; right-hip cut directly seen on 98 (08BR, b LOD0-2), shared-mask inferred on 133, 191, 210, 60, 46, 288.
>
> Unaided changes: overturned b triplicates (LOD0-2 parity), 08/a/c crops (fixed hip/portrait cameras), missing hip ledger (carry=1 cut), and inherited sleeve/brow/Low-dim flags via standing/12.png, capture_looks.py, resident_loads.py, DEC-161; retained night/green distinctness failure.
>
> Opened: 15 images (01-08, a, b, c; standing/12.png, shuangjin-dark.png, field.webp, street.webp), HEAD 32e0793b7, VERSION 0.3.0, ea2a849e5 Looks.json/look_outfits.py, required docs/code/tests.

## R18 · Model 13

> FAIL on R18 model-13 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: FAIL (masks clean, zero bleed on skin, flax collar/cuffs, towel, hair, brass, lacquer; palettes fail 114, 136).
> Hair: PASS (black 29/136/64/110/222, chestnut 101/95/41/290/114, greying 116/186/36 keep strands, roots, LODs).
> Skin weathering: PASS (-2..+2 subtle on 41/186/222; eyes/lips clean).
> Wear: PASS (dust 95/290, fade 222, rub 186/114 restrained).
> Carried items: PASS (light 29/64/95/116/110/186/290/114 cleanly omit teapot/cup, preserving lacquer tray/brass rim; 136/101/13/222/36/41 intact).
> Stature/feet: PASS (97-103% grounded across LODs/rain).
> Distinctness: FAIL.
> Dark wuxia: PASS except 114.
>
> IDs: 13 matches standing/13.png. 64, 101, 95, 116, 186, 222, 36, 41, 290 pass (c.png bottom-middle Low rain dims 186 without Lumen, crushing navy folds while keeping silhouette/sash).
>
> Failures:
> 1. 07.png bottom (114, night cols 2/4): wine/madder collapses to monochrome russet blending into warm timber; shift skirt to cool slate/indigo.
> 2. 01.png top (29) vs 04.png top (110, night cols 2/4): shared black hair, empty tray, 101% height and green/russet night palettes read near-duplicate (36 echoes hue with teapot/grey hair); separate 29/110 in lantern light and guard model 13 in looks.py.
> 3. 01.png bottom (136, night cols 2/4): lichen/fir turns monochrome olive-green, crowding night 222/41; contrast skirt hue.
>
> Inherited (standing/13.png, ShuangjinR2/README.md): single right earring, night face gloss/mottling, inner cuff contact, handle-over-cup angle. Unaided changes: 13 is control; b.png bottom 3x 186 are clean LOD0-2 (capture_looks.py); grey hair on young face and flax trim fit DEC-176/ART-048; d.png tray mark is lacquer grain (r13.py), not AO.
>
> Opened 15 images (01-07.png, a-d.png, standing/13.png, shuangjin-dark.png, field.webp, street.webp) plus all assigned docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture scripts, resident C++ and tests.

## R19 · Model 03

> FAIL on R19 (model 03, ea2a849e5; checkout 32e0793b7, VERSION 0.3.0).
>
> Dyes/masks: PASS. 131, 255, 226, 246, 126, 253, 254, 40, 165, 256, 203, 257, 137 dye jacket, trousers, sash/lapel cleanly without bleed across Epic/Low, noon/night, rain, LOD0-2; 3 (07 top) matches control.
> Hair: FAIL. Scalp/beard recolor cleanly, but painted silver brow backing stays pale on black (126, 253, 254, 257, 137) and chestnut (131, 226, 165, 256) hair, worst on wearer's left outer brow (+X). Visible in 75-deg shoulder shots (a.png bot-left 257, bot-mid 256; c.png top-right 257 night), 03-07 night figures, and portraits (a.png top-left/mid, c.png top-left). Fix: glaze +X/-X brow beds in resident_hair.py BROWS (Model 3, Modes 1-2).
> Skin weathering: PASS (-1..+2 on a/d; eyes/lips clean). No night lit-left-cheek blue-black marks on 257 (c.png) vs standing/03.png.
> Wear: PASS (kept/dust/fade/rub natural).
> Carried items: PASS. Light loads (226, 246, 254, 203, 257, 137) cleanly cut pegs/drift (d.png right, b.png LOD0-2, c.png), keeping adze/tool roll; full loads keep pegs.
> Stature/feet: PASS (97-103% grounded).
> Distinctness: PASS (14 distinct; 226 grey-on-grey separates via apron/sash).
> Dark wuxia: PASS (matte dyes fit shuangjin-dark.png, field.webp, street.webp).
>
> Inherited (standing/03.png, DEC-180): ragged headband seam, dark back topknot, cheek mottling, goatee, adze grip, hovering hand, cuff gap, apron blotches, night darkening.
> Uncertainties: no rain control for 257 pale overcast face (c.png); no +2 night portrait for cheek marks.
> Unaided changes: control proved headband/topknot/hand/cuff/apron/face inherited; b.png bottom is clean LOD0-2; garment_masks.py confirms fixed headband; ea2a849e5 hexes clear clustering; resident_hair.py confirms brow bug.
> Opened: 15 images (01-07, a-d, standing/03.png, shuangjin-dark.png, field.webp, street.webp), assigned docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture code, Resident runtime/tests.

## R20 · Model 18

> FAIL on R20 model 18 variants (ea2a849e5; HEAD 32e0793b7, VERSION 0.3.0).
>
> Verdicts: Dyes/masks FAIL; Hair PASS; Skin weathering PASS; Wear PASS; Carried items PASS (kit and loop cleanly cut on 201, 189, 169, 174, 197, 304, 144 across Epic/Low/LODs; shuttle/thread kept on all 14; full kit intact on 184, 112, 18, 205, 153, 160, 179); Stature/feet PASS (97-103%, grounded); Distinctness PASS (14 unique palettes; 18 preserved on 03B); Dark wuxia FAIL (160, 144).
>
> Passing IDs: 201, 184, 189 (dark skirt borderline), 112, 169, 18, 205, 174, 153, 304, 179.
> Failures:
> 1. 160 (06.png bottom, Epic/Low night cols 2/4): UMBER/CLOVE/JUNIPER crush near-black, losing pleats and cuff/waist separation; spotlights undyed Rope armhole stitches (a.png bottom-right). Fix: lift layer/main value, brighten trim.
> 2. 144 (07.png bottom, Epic/Low cols 1-4): monochrome FIR/CYPRESS with CLOVE trim crushes near-black below waist at night. Fix: switch layer/trim to lighter contrasting earth/stone midtone.
> 3. 197, 160 (a.png top-mid/right, faint bottom-mid): jagged dark notches on viewer-left inner collar edge at noon, absent on standing/18.png and night c.png. Fix: inspect M_SJ2_Tile masked shadow and r18.EDGE/garment-mask collar border.
>
> Inherited (standing/18.png): dark brows on grey hair, comb/pin tangent, sleeve pinch, grip, loop_over strap, night sheen. Uncertainty: weather -2 absent on model 18; collar notch root cause.
> Changed from unaided: repeated face/pose allowed (DEC-176); b.png bottom is passing 197 LOD0-2 (capture_looks.py); c.png rain matches street.webp; d.png bun crop is fixed LOAD_CAMERAS[18] at height 101; a.png shoulder dots are undyed Rope stitches (r18.py, resident_wardrobe.py).
>
> Opened (15/15 readable): R20 01-07, a-d; standing/18.png, shuangjin-dark.png, field.webp, street.webp; assigned docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture scripts, actor/subsystem/tests.

## R21 · Model 16

> FAIL on R21 model-16 variants (ea2a849e5; checkout 32e0793b7, VERSION 0.3.0; editor surface review).
>
> Dyes/masks: PASS (clean cloth/skin/leather/metal masks across Epic/Low, backs, rain, LOD0-2; 16 matches control).
> Hair: PASS (black 67, chestnut 123, greying 107 match roots/brows).
> Skin weathering: PASS (-1..+2 natural, no eye/seam bleed).
> Wear: PASS (0-3 organic; 3 subtle at 4.5m).
> Carried items: PASS (no cut; sword/scabbard preserved across all 15 IDs).
> Stature/feet: PASS (97-103% grounded across Epic/Low, backs, LOD0-2).
> Distinctness: FAIL. 300 (04 top) & 140 (08 top), Epic/Low night cols 2/4 (coat, capelet, scarf/sash): matching lightness (L~25/36/60) collapses umber/slate/shell and wine/dusk/flax into twin dark-brown coats, grey-brown capelets, pale tan trim under 2850K lamps (lantern pair 18.80, trim 6.92). Fix: darken 140 trim or split main/layer lightness.
> Dark wuxia: FAIL. 302 (01 bottom), Epic/Low noon cols 1/3 (capelet, hem, wraps): sunlit 235f63 teal pops too bright/cyan beside shuangjin-dark.png and street.webp. Fix: deepen/desaturate 302 layer toward muted dark slate-green/smoke.
>
> IDs: 67, 299, 301, 297, 16, 188, 107, 90, 123, 228, 298, 221 pass; 300, 140, 302 fail.
>
> Inherited (standing/16.png, DEC-180): boxy capelet, stiff hilt hand, rear scabbard exit, face mottling, grooved hair, orange night cast, Low shade/boot crush, right-shoulder tangent, 103% bun crop (a/c 24deg). Uncertainty: no rain control for sky-reflecting boots on 67 (c Epic); weather=-2 unused.
>
> Unaided changes: standing/16.png proved face/hair/hand/scabbard/Low/tangent inherited; ea2a849e5 Looks.json/capture_looks.py proved 03b is control 16 (distinct from 67), 301/123 invert cleanly, and b bottom 3x 67 are passing LOD0-2.
>
> Opened: 15 images (01-08, a, b, c, standing/16.png, shuangjin-dark.png, field.webp, street.webp), requested docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture scripts, Resident code/tests.

## R22 · Model 04

> FAIL on R22 model 04 variants (ea2a849e5).
>
> Verdicts:
> Dyes/masks: FAIL (masks protect skin, scarf, leather, metal; palette fails 34, 261).
> Hair: PASS (104 black, 185 chestnut, 258 greying hold strands, brows, roots).
> Skin weathering: PASS (-2..+2 shifts naturally on 104, 258, 185).
> Wear: PASS (0-3 stay subtle, no bands).
> Carried items: PASS (light loads 33, 261, 224, 259, 120, 65, 104 cleanly drop left-hip knife/hangers in b/d and keep the held dispatch).
> Stature/feet: PASS (97-103% grounded across Epic/Low, rain, LOD0-2).
> Distinctness: PASS (no duplicates across 14 IDs; 33/65 closest nightly).
> Dark wuxia: FAIL (34, 261).
>
> IDs: 4 matches standing control. Pass: 33, 77, 185, 262, 224, 259, 120, 258, 260, 65, 104.
> Failures:
> - 34 (06.png top, Epic/Low night, cowl/skirt/trousers): indigo 173d5e + cypress 182a22 crushes near-black under lamps. Fix: lift layer to a lighter neutral (stone/cloud) or brighten main.
> - 261 (02.png top, noon skirt/trousers, night torso/legs): bright teal 235f63 + mulberry 4b334a reads too saturated for dockside hemp vs shuangjin-dark.png and flattens nightly. Fix: desaturate main and separate layer value.
>
> Inherited (equal on standing/04.png): glossy lumpy rear skirt, jagged hairline, stiff hairpin, hip flare, elbow strap, and cheek marks (handoff's cheek mark persists equally on a/c without regression). Uncertain: no close-up of wear=3 (261); no rain control for 104's pale weather=-2 face (c.png).
>
> Changes from unaided: rear gloss, hairline, hairpin, cheek mark reclassified inherited (standing/04.png, BaseColor-only wardrobe shader); b.png bottom 3 frames PASS as LOD0-2 (capture_looks.py); d.png/b.png missing knife PASS as carry=1 (resident_loads.py; post blocks right torso only); 01.png bottom confirmed original 4; 261 changed Pass to FAIL vs shuangjin-dark.png.
>
> Opened: 15 images (01-07, a-d, standing/04.png, shuangjin-dark.png, field.webp, street.webp); checkout 32e0793b7, VERSION 0.3.0, all listed docs/specs, ea2a849e5 Looks.json/look_outfits.py, looks/wardrobe/hair/loads/capture/tests, Resident C++.

## R23 · Model 15

> FAIL on R23 model 15 variants (32e0793b7, VERSION 0.3.0; ea2a849e5 Looks.json/look_outfits.py; DEC-169/176/180, ART-048, AC-016-018).
>
> Dyes/masks: FAIL. 97 (a.png/c.png top-left, faint in a.png bot-left shoulder) shows undyed wine-red on wearer-right inner shirt lapel (subtle on 82, a.png top-center); expand shirt layer mask in T_SJ2_Instructor_Garment.png. 132 (05.png top, cols 1-4) petrol/indigo/rain flattens sash into skirt day/night; warm/lighten trim. 97 (06.png bot cols 2/4, c.png top-right) petrol sash merges into deep-indigo skirt at night; lighten trim. Minor: 292 (04.png top cols 1/3) cloud skirt nears grey brick.
> Hair: PASS (black 295/204/132/97/70, chestnut 82/200/139/294, greying 296/292/293/122; clean strands, roots, brows, LODs).
> Skin weathering: PASS (-1..+2 keeps painted depth, eyes, lips).
> Wear: PASS (0-3 restrained, seam-free).
> Carried items: PASS (no cut on 15; staff/tassels intact, all 14 IDs, LOD0-2).
> Stature/feet: PASS (97-103% grounded, all IDs).
> Distinctness: FAIL. 295 (02.png bot) and 70 (07.png bot) share copper skirt, black hair, kept wear, dark top/sash, height 102/101, reading close at Low/night; change 70 or 295 skirt/hair. Clean passes: 15 (control), 82, 296, 200, 204, 139, 293, 122, 294.
> Dark wuxia: PASS overall (matte muted palettes match shuangjin-dark, field, street), bar 132/97 sash merge.
>
> Inherited/uncertain: ear stud, hairline facets, cheek mottling, red tie/cuffs, rear wrist, slit edge, Low-night boot shadow match standing/15.png. Rain face paleness (c.png bot) uncertain without rain control.
> Unaided changes: cleared 15 (01.png top control), ear stud/cuffs/hairline (standing/15.png, r15.py), b.png bottom LOD0-2 of 97 (capture_looks.py), c.png blank corner; shifted duplicate flag 132/97 to 295/70.
> Opened: 14 images (R23 01-07, a, b, c; standing/15.png; shuangjin-dark.png; field.webp; street.webp), required docs, ea2a849e5 data, wardrobe/hair/load/actor/test sources.

## R24 · Model 24

> PASS on R24 variants 219, 213, 239 (control 24 preserved; ea2a849e5 capture, checkout 32e0793b7, VERSION 0.3.0; editor surface scope).
>
> Dyes/masks: PASS. 219 (indigo/raisin/wine), 213 (clay/graphite/seal), 239 (lac/bistre/cord), 24 (matches standing/24.png) dye Body, Tile, Card hems cleanly; zero bleed onto skin, hair, armor, leather, bronze, polearm. 219's skirt runs dark on Low night (01.png row 1 col 4) yet clears paving/drape.
> Hair: PASS. Black (213), chestnut (219), greying (239) align across cards, roots, nape; darker 239/219 brows match resident_hair.py and control 24 (starkest in rain, c.png bottom).
> Skin weathering: PASS. 0 (219), +1 (213), +2 (239) shift subtly; eyes, lips, face depth intact.
> Wear: PASS. Kept (219), sun-faded shoulders (239), rubbed elbows/waist (213) read naturally; wear 1 unused.
> Carried items: PASS. No load cut; polearm, tassel, lamellar, belt, hat intact across views/LODs.
> Stature/feet: PASS. 97% (219), 100% (24), 101% (213), 103% (239) scale cleanly on planted soles/polearm (b.png top).
> Distinctness: PASS. All four separate clearly on Epic/Low noon/night; no duplicates.
> Dark wuxia: PASS. Matte palettes and wet rain response (c.png) fit shuangjin-dark.png, field.webp, street.webp.
>
> Inherited/uncertainty: Blunt mustache, smooth hat, stiff left hand, jagged hem, warm night skin, dark night blade match standing/24.png (DEC-180). 213 back and 213/219 rain/LODs unsampled per capture design; LOD micro-shifts subtle at b.png bottom distance.
> Changed from unaided: Upgraded to PASS via standing/24.png, DEC-176/180, Looks.json, resident_hair.py, capture_looks.py: repeated face allowed, b.png bottom is 239 LOD0-2, cropped 239 finial (a.png top-right, c.png top-left) is fixed-camera 103% framing, remaining faults inherited.
> Opened: R24 01.png, 02.png, a.png, b.png, c.png; standing/24.png; shuangjin-dark.png; field.webp; street.webp (9 images); assigned docs, ea2a849e5 Looks.json/look_outfits.py, wardrobe/hair/loads/capture scripts, Resident C++/tests.
