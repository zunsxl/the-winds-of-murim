# Comparison · Designer

[Review](README.md) · [Sheet key](sheets.json) · [Native frames](frames.tsv)

## D01

> FAIL
>
> 01 FAIL — olive and sage converge into olive at night, leaving mostly hem flip and case.
> 02 PASS — rose/terracotta cleanly separates from indigo/charcoal across all views.
> 03 PASS — pale grey/taupe and maroon hem separate from green/moss and tan hem.
> 04 FAIL — slate and indigo collapse to dark brown-grey at night, leaving mainly tan hem.
> 05 PASS — rose/terracotta and light hem separate from dark slate and dark hem.
> 06 PASS — stone grey/taupe and tan hem separate from teal/green and dark hem.
> 07 FAIL — stone-grey and lavender-grey merge into near-identical taupe at night.
> 08 FAIL — yellow-olive and moss-olive share one olive family in all views.
> 09 PASS — lighter taupe-grey, maroon hem, grey beard separate from darker olive, tan hem, dark beard (tighter Low night).
> 10 FAIL — dark slate and lavender-grey share grey coats and gear, collapsing in Low noon and night.
> 11 PASS — olive smock/dark pants invert value against plum-brown smock/jade pants in all views.
>
> Dyes/masks: 09 isolates coat, hem, ankles without skin/leather/brass bleed. 06 keeps hat/rope/basket clean, but the tan front apron stays undyed on 172/269 despite layer mapping; verify mask. Warm lamps collapse indigo/grey into brown-grey; widen night coat value/hue gaps on 01, 04, 07, 08, 10 without relying on hems/trousers.
> Hair: 09 greying beards read; chestnut looks near-black at 4.5 m and 06 brim hides hair; scalp/roots/brows/strands BLOCKED.
> Skin weathering: faint noon shift only, lost at night/shade; close skin/eye check BLOCKED.
> Wear: dust, fade, rub barely read at 4.5 m; close/back check BLOCKED; boost work-point contrast for street range.
> Items: 09 carry=1 cleanly drops case/strap in front while keeping belt/scales; rear/shadow check BLOCKED.
> Height/feet: 97–103% steps read with grounded soles; close footing/motion BLOCKED.
> Dark wuxia: matte cloth and pale cuffs fit DEC-169, but flat shading and warm collapse trail shuangjin-dark.png depth and street.webp cool/warm contrast; deepen contrast and check wear up close.
>
> Changed opinion: 100/48 keep their chest strap (confirmed via A.png); tightened 01 to FAIL and 09 to PASS for both-times separation.
> Inherited: 09 stiff grip/cuff and 06 hand-rope pose/brim shade come from delivered R2 models (DEC-180).
> Limits: e3a9269da (VERSION 0.3.0), 4.5 m standing figures only; close-ups, backs, load/rain/LOD views and other models BLOCKED; no catalogue approval or waiver.
> Images opened (15): sixth-pairs-A/01.png–11.png, sixth-standing/A.png, controls/shuangjin-dark.png, visual-fidelity/field.webp, visual-fidelity/street.webp.

## D02

> FAIL
>
> 01 PASS — 256 olive tunic, pale sash, pegs, taller vs 257 teal, dark sash, no pegs, shorter.
> 02 PASS — 87 terracotta smock, slate sash, grey pants vs 45 moss, green sash, tan pants, taller.
> 03 PASS — 231 khaki smock, dark navy pants invert 45 moss, tan pants.
> 04 PASS — 126 dark indigo tunic, slate pants invert 165 sage, dark plum pants.
> 05 PASS — 246 dark sash, light pants, grey hair, no pegs vs 165 green sash, dark pants, pegs (tunics merge nightly).
> 06 PASS — 165 sage tunic, dark plum pants invert 253 dark olive, tan sash, slate pants.
> 07 PASS — 2 slate smock, dark olive pants vs 45 moss, tan pants (night leans on pants).
> 08 PASS — 231 khaki smock, dark navy pants oppose 87 terracotta, grey pants.
> 09 PASS — 3 grey hair, blue sash, dark pants, pegs vs 137 black hair, dark sash, tan pants, no pegs (tunics warm close).
> 10 FAIL — 2 slate/olive vs 231 khaki/navy reads at noon; Epic/Low night sashes/dark pants collapse under identical capes.
> 11 PASS — 2 slate smock, dark olive pants oppose 87 terracotta, grey pants.
>
> Dyes/masks: Skin/hair/apron/straw/tools/shoes stay undyed. Issues: 10 collapses nightly; 05/09 tunics converge at 2850 K (looks.py skips originals/02 in contrasts_at_night, letting trim mask main convergence); 87 dyes 02 shoulder sliver pink. Fix: enforce main night contrast on originals/02; split 231/2, 246/165. Back/wet/LOD1-2 masks BLOCKED.
> Hair: 03 black/chestnut/greying read at noon (1/2 narrow nightly); 02 brim hides hair except 231 greying. Roots/brows/nape/highlights BLOCKED.
> Weathering: Subtle -1..+2 shifts look natural (05/07); -2 absent. Face seams/detail BLOCKED.
> Wear: 45 fade (2), 231 rub (3) hide under 02's cape; 253 dust (1), 03 rub (3) faint. Fix: avoid cape-hidden wear. Close/back BLOCKED.
> Items: 03 carry=1 cleanly drops pegs (137/246/257), keeping adze. 02 fid cut (87/231) cape-occluded; removal/shadows BLOCKED.
> Height/feet: 97–103% scaling reads clearly, soles planted. Sub-2 mm contact/stride BLOCKED.
> Dark wuxia: Matte tones fit shuangjin-dark; 257 teal, 45 sash read slightly vivid; night darks flatten vs street. Fix: mute 257/45 chroma; widen night values.
> Notes: Changed opinion — blind read mistook Low 1080p columns 3–4 for far views; as 4.5 m Low, 02/07/09 lift to PASS, 10 stays FAIL. Inherited (non-DEC-176): 02 shoulder sliver, hat-shaded face, unchanged cape/apron, flatter noon light vs PBZ. Opened 15 images (e3a9269da): sixth-pairs-B 01–11, sixth-standing/B, shuangjin-dark, field, street. No close-ups, other views, full-catalogue approval, or waiver.

## D03

> FAIL
>
> 01 PASS — 22 oatmeal/tan, grey hair vs 248 forest/olive, black hair across all four frames.
> 02 PASS — 22 pale robe, dark collar, grey hair, case vs 243 maroon/rust, pale collar, chestnut hair, no case.
> 03 PASS — 46 slate-blue/sage, dark trim, chestnut hair vs 60 dark mahogany, pale trim/sash, black hair.
> 04 PASS — 243 maroon/rust, pale collar, chestnut hair, shorter vs 242 blue/grey-slate, dark collar, grey hair, case, taller.
> 05 PASS — 287 rose/terracotta vs 56 deep teal/forest-green with brighter ochre sash across both times/presets.
> 06 FAIL — 124 indigo and 289 slate-violet collapse into dark/medium brown at Epic/Low night with matching black hair, relying on trim/sash lightness.
> 07 PASS — 243 maroon/rust, pale collar, no case vs 248 forest/olive, dark collar, hip case.
> 08 FAIL — 287 rose-mauve and 60 mahogany collapse into near-identical reddish-brown with matching black hair and tan trim/sash at night/Low.
> 09 PASS — 22 oatmeal/golden-tan separates by value/warmth from 242 blue (noon) and grey-olive (night).
> 10 PASS — 248 forest/olive, black hair/beard vs 242 blue/grey-slate, grey hair/beard; warm light narrows robe gap on Low night.
> 11 PASS — 12 dark plum/chocolate, gold trim vs 58 sage/olive, dark brown trim/sash.
>
> Dyes/masks: Front masks stay off skin/hair/metal/props, but 2850 K lamps shift blues to grey-olive/sage (46, 242) and collapse 124/289 and 287/60 to browns. Fix: drop trim-only night waivers in looks.py; re-dye one look in 06, 08. Back/side masks, rain, LOD1/LOD2 BLOCKED.
> Hair: Black, chestnut, greying read cleanly; strands, roots, brows, highlights BLOCKED.
> Skin weathering: Unreadable across -2..+1 (+2 absent); close checks BLOCKED.
> Wear: Hem dust (243, 287) and shoulder fade (248) are faint; rubbed waist/elbows (46, 60) unreadable/BLOCKED. Fix: inspect closer/back views; boost contrast if meant for 4.5 m.
> Items: 243 carry=1 cleanly drops Model 22's incense case; Model 12 carry=1 (46, 60 hip book/tally) occluded/BLOCKED.
> Height/feet: 97–103% height and grounded shoes/sole occlusion hold; sub-cm contact and motion BLOCKED.
> Dark wuxia: Matte tones fit DEC-169, but Model 12 dark indigo/brown merges into dark timber on Low. Fix: boost robe-to-wood separation.
> Notes (e3a9269da, VERSION 0.3.0): Changed—cols 3–4 are Low 1920x1080, 243's missing case is carry=1, 10 shifts borderline to PASS. Inherited: Model 12 boxy sleeve, Model 22 stiff grip, repeated faces (DEC-176). Front ~4.5 m only; no close-ups, other views, catalogue approval or waiver.
> Images opened (15): sixth-pairs-C/01.png–11.png, sixth-standing/C.png, shuangjin-dark.png, field.webp, street.webp.

## D04

> FAIL
> 01 PASS — 239 plum robe/brown shawl vs 24 slate robe/pale shawl; narrowest at Low night.
> 02 PASS — 220 burgundy coat/blue trousers/dark sash vs 177 ochre coat/navy trousers/pale sash.
> 03 PASS — 24 slate robe/pale shawl vs 213 tan robe/dark-green shawl across all panels.
> 04 PASS — 118 navy coat/moss sash/pale trousers vs 196 sage coat/blue sash/plum trousers.
> 05 PASS — 239 plum robe/brown shawl vs 219 olive robe/rust shawl and shorter height.
> 06 PASS — 239 dark plum vs 213 lighter tan robe; dark shawls merge at night.
> 07 PASS — 24 slate robe/pale shawl vs 219 olive robe/rust shawl across all panels.
> 08 FAIL — 213 tan and 219 olive robes converge warm-brown at Epic/Low night, leaving small shawls.
> 09 FAIL — 54 dark-brown coat mirrors 19 over the shared brown apron; Low noon shadow collapses silhouettes.
> 10 PASS — 109 plum coat/pale sash/dark trousers vs 118 navy coat/green sash/pale trousers even in Low noon shadow.
> 11 PASS — 109 plum coat/pale sash vs 196 olive coat/blue sash across all panels.
>
> Dyes/masks: Skin, metal, leather and props stay clean. Fix: re-dye 54 main away from brown, widen 213/219 night separation, add models 19/24 and originals to looks.py lantern contrast. Rear/profile/rain/LOD seams BLOCKED.
> Hair: Watchman 1/2/3 beards read at noon; Mender hair=3 (54/109/220) reads darker than original 19 silver, and 1 vs 2 blurs at 4.5m. Fix: raise 19 greying contrast. Under-cap roots/edges BLOCKED.
> Skin weathering: Faint 0 to +2 warming (239/24) and -1 to +1 (109/118); -2 absent and close skin detail BLOCKED.
> Wear: BLOCKED — wear=1 absent; wear=2/3 occluded by armour/apron or unreadable at 4.5m.
> Items: 19 carry=1 cleanly removes belt roll, keeping jar/drill; close/oblique edges BLOCKED.
> Height/feet: 97-103% height shifts read cleanly with grounded soles; stride/motion BLOCKED.
> Dark wuxia: Matte muted hues fit DEC-169 and street/field references; fix Mender Low-noon shadow crush and 08/09 night/value convergence.
>
> Changed: Cols 3-4 are Low preset, not far distance; 219 height/chestnut beard misread as hat swap; 24 warm under-hem is inherited; 08 moved to FAIL.
> Inherited: 24 warm-taupe under-hem, 19 apron gloss and un-dyed apron, dark D5 Low-noon shadow.
> Opened (15): sixth-pairs-D/01-11.png, sixth-standing/D.png, shuangjin-dark.png, field.webp, street.webp at e3a9269da (VERSION 0.3.0). Front dry 4.5m sample only; no close-ups, other views, full catalogue approval or waiver.

## D05

> FAIL
>
> 01 PASS — Plum skirt, tan shawl/trousers vs slate-blue skirt, dark olive shawl/trousers; value inversion holds everywhere.
> 02 FAIL — Both sage jacket over dark red-brown skirt; barely distinct at Epic noon, collapses at night/Low.
> 03 PASS — Forest-green jacket, dark teal skirt vs khaki jacket, steel-blue/sage skirt hold across presets/times.
> 04 PASS — Shared dark shawl/trousers, but indigo/near-black skirt vs lighter olive/ochre skirt separates cleanly everywhere.
> 05 PASS — Sage jacket, dark brown skirt vs terracotta jacket, dark green skirt hue-swap holds everywhere.
> 06 PASS — Sage over dark brown vs eggplant/mauve (dark burgundy over lighter red-brown at night); softer on Low night.
> 07 PASS — Jade robe, dark apron/trousers vs dark plum robe, light tan apron/trousers separates strongly everywhere.
> 08 PASS — Terracotta skirt, tan shawl/trousers vs pale-grey/taupe skirt, dark navy/charcoal shawl/trousers holds everywhere.
> 09 FAIL — Noon separates plum/light-sash vs tan/dark-sash; Epic/Low night collapses jackets to dark brown and aprons to warm brown, leaving only a thin sash.
> 10 FAIL — Shared tan shawl/trousers; weak plum vs terracotta skirt shift in noon collapses to dark red-brown at night.
>
> Dyes/masks: Clean off skin, leather, metal, M07 skeins at 4.5m. Issue: looks.py trim bypass (02, 09) and M04 missing from contrasts_at_night (10) cause night collapse. Fix: enforce night main+layer separation on all models, drop trim bypass. Seams, rain, LODs: BLOCKED.
> Hair: M04 chestnut vs black and M07 greying read at noon. Issue: M04 262 (hair=3) looks near-black at noon, warm brown at night; M11/M08 under hats BLOCKED. Fix: boost cool silver on hair=3.
> Skin weathering: Too subtle at 4.5m; BLOCKED.
> Wear: Dust, sun-fade, rub unreadable at 4.5m; BLOCKED.
> Items: M04 knife (33, 65, 224, 259) and M07 paddles (273, 227) occluded behind body; BLOCKED.
> Height/feet: 97–103% scaling reads cleanly; soles stay planted with matched shadows.
> Dark wuxia: Matte cloth fits DEC-169/PBZ, except M11 234 mauve skirt (6f4b68) reads pastel at noon; deepen/desaturate toward slate/earth/ink.
>
> Changed opinions: Cols 3–4 are Low preset, not mid-distance; 09 downgraded to FAIL on night collapse; 262 hair shift traced to hair=3.
> Inherited (E.png/DEC-180): M07 blue-stained hands/stiff skein tips, M08 bandana brightening at night, M11 hot palm highlight.
> Checked e3a9269da (VERSION 0.3.0, clean). Opened 14 images: sixth-pairs-E/01–10.png, sixth-standing/E.png, shuangjin-dark.png, field.webp, street.webp. No close-ups, other views, full-catalogue approval or waiver claimed.

## D06

> FAIL
>
> 01 PASS — teal vs taupe trousers and pale tan vs rust sash separate across all frames.
> 02 FAIL — night lamps shift 29's jacket sage-green near 36's and merge skirts dark brown-plum, worst Low night.
> 03 PASS — 13's chestnut jacket and tea service separate from 29's blue/sage jacket and empty tray everywhere.
> 04 PASS — dark navy vs ochre-tan apron/trousers separate across all frames despite close jackets.
> 05 PASS — sash/tunic luminance inverts (dark/olive vs pale/charcoal) plus charcoal vs teal trousers.
> 06 PASS — dark green over blue/sage inverts against taupe/tan over dark maroon everywhere.
> 07 PASS — 13's brown jacket/black hair separate from 41's teal/green jacket/chestnut hair everywhere; skirts nearly match.
> 08 PASS — slate-grey/green-apron vs dark-teal/tan-apron inversion, greying hair and pouch separate strongly everywhere.
> 09 PASS — drab olive/charcoal separates from 249's teal tunic, pale sash and camel trousers.
> 10 FAIL — shared vest/headband, green tunics and brownish trousers converge nights (worst Low night), leaving mainly sash value.
>
> Dyes/masks: Skin/leather/straw/lacquer stay clean. Model 13 omits looks.py night checks (02); 41's skirt copies 13 (07); 145/182 jackets barely split (04); 14's trousers take main, not layer (08). Fix: add 13 to night checks; widen 36/29, 41 skirt, 146/249, 145/182 splits. Edges/backs/rain/LODs: BLOCKED.
> Hair: 41 chestnut and 93 greying read; 36 greying reads too faint (raise mid-distance silver); headband hides 146 chestnut. Roots/strands/highlights: BLOCKED.
> Skin weathering: 29 (-1), 41 (-2) read paler; 29's night face runs hot (soften 13's negative lift); +2 reads warmer. Close depth/lids: BLOCKED.
> Wear: Wear 1–3 barely shows at ~4.5m (vest hides 195/146 fade). Close wear: BLOCKED; strengthen if meant for 4.5m.
> Items: carry=1 cleanly drops 29's tea service and 85's pouch; tray/belt intact. Seams/backs/transfer/other 11 models: BLOCKED.
> Height/feet: 98–103% reads subtly; soles grounded at ~4.5m. Millimetre contact/stride/motion: BLOCKED.
> Dark wuxia: Mostly grounded; mute 249's noon teal and 29's hot night face to match shuangjin-dark/street.
>
> Changed: Cols 3–4 are Low preset, not far distance; 29/85 item removals are carry=1; 07 moved to PASS, 10 to FAIL.
> Inherited (F.png): 17's hip protrusion, 20's stiff rope/gourd grip, 14's lumpy cuff.
> Scope (e3a9269da, 0.3.0): ~4.5m front sample only; no close-ups, other views, catalogue approval or waiver.
> Images opened (14): sixth-pairs-F/01.png–10.png, sixth-standing/F.png, controls/shuangjin-dark.png, visual-fidelity/field.webp, visual-fidelity/street.webp.

## D07

> FAIL
>
> 01 PASS — 62/25 (M05): green vs tan trim, plum vs charcoal skirt, greying vs black hair hold across Epic/Low noon/night.
> 02 FAIL — 244/62 (M05): dark coats match; warm night merges terracotta/plum skirts, leaving thin trim at Low night.
> 03 PASS — 1/44 (M01): slate tunic, rust sash, dark pants vs sage tunic, pale sash, green pants separate cleanly everywhere.
> 04 PASS — 238/127 (M21): dark olive top/pale sash vs lighter steel-blue top/taupe sash hold across Epic/Low noon/night.
> 05 PASS — 238/21 (M21): dark olive/espresso vs russet top, dark sash, lighter olive-over-teal skirt separates sharply everywhere.
> 06 PASS — 88/59 (M01): dark pants, blue sash/cuffs vs khaki pants, pale sash/cuffs hold; tunics converge at night.
> 07 FAIL — 28/238 (M21): moss/olive tops and pale sashes match closely; dark teal vs espresso skirts crush at night/Low.
> 08 PASS — 197/160 (M18): tan vs brown jacket, teal trim, chestnut vs greying hair, omitted kit hold despite dark night skirts.
> 09 FAIL — 178/238 (M21): sage/olive tops and maroon/espresso skirts collapse at night/Low, leaving only sash value.
> 10 PASS — 25/5 (M05): hue swap (teal+tan/charcoal vs plum+green/pine) and tin removal separate clearly everywhere.
>
> Rev e3a9269da (clean, VERSION 0.3.0; DEC-169/176/180, ART-050, AC-020–022).
> Dyes/masks: Skin/leather/metal/props stay clean. Issues: night convergence on 02/07/09 (M05 skips looks.py night guard; trim-only pass admits 09), 06 tunics merge waist-up at night, M18/M21 flatten apron+skirt vs G.png. Fix: guard warm-light main+layer contrast on all models; restore apron/skirt separation.
> Hair: Black/chestnut/greying read on M05/M18/M21; hidden under M01 headband (03/06). Close strands/roots/highlights BLOCKED.
> Weathering: Subtle noon tan shift (02/07/09); faint at night/Low; close face depth BLOCKED.
> Wear: Faint wear=2 shoulder fade (08/09 noon); wear=3 barely readable; wear=1 absent, BLOCKED.
> Items: Carry=1 cleanly omits M05 tin/net (01/02/10) and M18 kit (08); other 11 models, close/back views BLOCKED.
> Height/feet: 97–103% scale subtly reads; soles stay planted. Stride/motion/LODs BLOCKED.
> Dark wuxia: Grounded overall, though 44's green pants (03) run slightly bright at noon vs shuangjin-dark.png; mute chroma and preserve dark-layer contrast.
> Notes: Blind read mistook Low panels for distance; 02/07 moved marginal to FAIL. Inherited DEC-180 quirks (M05 pose, M01 background NPC) excluded. Portraits, backs, rain, LODs, 20 models BLOCKED (no catalogue approval/waiver). Opened 14 images: sixth-pairs-G/01–10.png, sixth-standing/G.png, controls/shuangjin-dark.png, visual-fidelity/field.webp, street.webp.

## D08

> FAIL
>
> 01 PASS — charcoal skirt, teal vest, tan sash (281) vs moss skirt, olive vest, dark sash (115), all frames.
> 02 FAIL — shared dark maroon skirts (66/79); warm night light shifts sage vest toward brown, collapsing Epic/Low night.
> 03 PASS — olive coat, navy sash, sage skirt (204) vs plum coat, cream sash, dark skirt (70), all frames.
> 04 FAIL — noon splits brown vs navy cape/trousers (309/233), but torchlight flattens both and tunics, leaving only waist wrap.
> 05 FAIL — forest-green vs dark teal-green skirts (282/75) and muted vests merge under Epic/Low night light.
> 06 PASS — dark navy cape/trousers (233) vs lighter original olive-tan cape/grey trousers (23), all frames.
> 07 PASS — steel-blue coat, tan sash, brown skirt (293) vs charcoal coat, sage sash, plum skirt (122), all frames.
> 08 PASS — sage coat, dark sash, navy skirt (97) vs plum coat, cream sash, dark skirt (70), all frames.
> 09 PASS — light grey shawl/hem, olive robe (228) vs dark brown shawl/hem, slate-blue robe (188), all frames.
> 10 PASS — terracotta shawl/hem, teal robe (90) vs slate-purple shawl/hem, khaki-brown robe (298), all frames.
>
> Dyes/masks: Clean off skin/props at 4.5m; 02/04/05 fail night contrast because looks.py omits 10/23 from lantern checks and ignores layer planes. Fix: check all models/layers, re-dye 66/79, 309/233, 282/75. Close seams, backs, rain, LODs: BLOCKED.
> Hair: Tones 1–3 read on 10/15/16, but 298 (model 16, hair=3) warms brown at night; raise neutral silver on 16. Model 23 hair (covered), roots, brows, highlights: BLOCKED.
> Skin weathering: Subtle shifts seen (01/02/10); close face/hand/lid edges: BLOCKED.
> Wear: Dust, fade, rub barely read at 4.5m; close/back checks BLOCKED (lift subtly if street-range read is intended).
> Items: Model 10 carry=1 drops left-hip manifest (115/66/282) cleanly without stray shadows. Seams, transfers, other 12 load models: BLOCKED.
> Height/feet: 97–103% scaling and grounded soles hold on 10; sub-cm footing, stride, capsule: BLOCKED.
> Dark wuxia: Fits shuangjin-dark.png and PBZ refs; slightly mute 115 green skirt and 90 night terracotta shawl.
>
> Changed opinion: Verdicts unchanged; corrected cols 3–4 (Low 1920x1080, ~4.5m) and 298 hair (hair=3 warming at night).
> Inherited: DEC-180 covers original stances only; R2 faults on 10/15/16/23 stay unverified up close.
> Images (14): sixth-pairs-H/01–10.png, sixth-standing/H.png, shuangjin-dark.png, field.webp, street.webp (e3a9269da, VERSION 0.3.0). No close-ups, other views, catalogue approval or waivers claimed.

## D09

> FAIL for this sample on e3a9269da (clean, VERSION 0.3.0). Opened controls a.png, b.png, shuangjin-dark.png, field.webp, street.webp.
>
> Per-kind findings (LOD0–2 clean on 257/71/29/197; masks protect skin/collars/leather/metal; wear/weathering subtle, Dark wuxia mostly holds):
> - Shipwright 03 (257/165/246; full/light 165/257): Peg removal (257) clean. Defect: frosted pale brow tips/beds remain on black 257 and chestnut 165. Minor: 165 plum trousers slightly vivid at noon.
> - Inspector 09 (100/71/129; 100/71): Case/strap removal (71) clean. Defects: 100 keeps brown brows with black beard; 129 splits brown brows, charcoal mustache, silver goatee; 71 exposes a pinched chest ridge without strap; 129 sits close to 09 in shoulder view.
> - Tea host 13 (29/41/136; 41/29): Dyes, red cord, chestnut roots (41) hold. Defect: empty tray (29) exposes dark baked teapot/cup AO shadows (05, 10).
> - Weaver 18 (201/197/160; 160/197): Kit removal (197) clean. Defects: pale dotted left-armhole seam on 160 (07); 160 keeps dark brows with silver hair.
>
> Inherited (separate, no waiver): 03 hovering fingers, muddy apron, tight back roll; 09 sash/strap clip, armpit crease, hem-vent shadow, stiff scale grip; 13 single earring/pinched lobe, blocky cuffs; 18 jagged inner-collar seam, harsh ear/hair crossing, rigid thread.
>
> Corrections:
> 1. Clear baked teapot/cup AO on 13's empty tray (29).
> 2. Update resident_hair.py brows: cover both 03 beds (257, 165); dye Mode 1 brows (100); raise Mode 3 brow/mustache greying (129, 160).
> 3. Fix 160's left-armhole seam and smooth 71's chest ridge (or retain strap).
> 4. Sample hair=3 on host 13; fix tall top crops and 02/04/06/08 right-edge black bars.
>
> Unjudgeable (unapproved): host 13 hair=3 (136 is hair=1), night/lantern contrast (including e3a9269da's 36 dye edits), rain/wetness, Low preset, full-load LODs, motion, other 20 models.
>
> Changed since first read: 02/04/06/08 bottom strips are LOD0–2 (clean); 257's sash knot and 246's navy tie are intentional; 09's sash clip/crease/vent shadow, 13's earring, 18's collar seam/ear crossing are inherited; 136's black hair is a missing hair=3 sample.
