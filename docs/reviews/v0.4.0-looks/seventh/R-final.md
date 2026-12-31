# Art Reviewer · comparisons

[Study](README.md) · [Reading key](capture.json) · [Receipt hashes](notes.json)

Each entry quotes an independent session. Local file links and checkout prefixes are omitted. Model numbers are supplied for the record.

## R01 · model 09

> **Model 09 (Inspector) · Rev `691add990` vs Control `09` (`684373f6e`)**
>
> **Constraints & Evidence:** Judged under ART-050, AC-022, v0.4.0 technical spec §10, T-ART-26, DEC-169/176/180, PROC-004, and pinned Dark wuxia guidance. All §10 views are present across `01`–`07` and `a`–`d`; editor captures do not certify packaged play or crowd spacing, and `b`/`d` rear views omit a greying nape (not required by §10).
>
> **Changes from First Sight:** Control `09` confirms the scale prongs/grip, goatee card edge, cap rim/ties, case-belt intersection, rear skirt seam, left-armpit fold, and dark unlit Low-noon interior are inherited. `b` bottom is forced LOD0–2 on `71` (not accidental duplicates), `c` bottom is sheltered indoor rainy noon, heights vary smoothly (97–103%, not binary by row), and `04t`'s skirt blotch is `wear=3`.
>
> **Diagnostics:** On `71` (`a`, `c`, `d`), the document case and strap remove cleanly in camera and shadow passes; the eased chest normal leaves only a faint, natural cloth fold up close, invisible at 4.5 m, with an unmarked back shoulder. On `100` (`a`, `b`, `d`), brows, underpaint, temples, beard, and nape shift cohesively to black without warm bleed. On `129` (`a`), silvered brows, painted beds, visible temples, mustache, and goatee unify cleanly without brown root halos.
>
> **Decisions:**
> - **Distinctness (PASS):** All 91 same-cut pairs (including all 21 listed pairs; no other unresolved pairs) separate across Epic/Low noon and night (`01`–`07`). `167/277` (`02t`/`05b`) converges closest on the coat at night but remains distinct via `277`'s near-black skirt and light tan hem vs `167`'s dark brown skirt and dark hem.
> - **Cloth (PASS):** Clean masks on `01`–`07`, `a`–`d`; pale cuffs/collar, oxblood sash, belt, cap, boots, and gear stay un-dyed; light (`01b`, `03t`, `07t`) and dark (`02t`, `05b`, `07b`) fabrics hold value and weave under both lights.
> - **Hair (PASS):** Black, chestnut, and greying match roots/brows (`a`); greying (`01t`, `05t`, `06t`) reads clearly at Epic noon and subtly at night, compressing in dim Low noon.
> - **Skin (PASS):** Slight weathering `-2` to `+2` (`a`: `100`, `129`, `71`) preserves painted depth, eyes, and lips.
> - **Wear (FAIL):** `wear=1` dust (`03t`, `06t`, `06b`) and `wear=2` shoulder fade (`02t`, `05t`) are subtle and credible, but `wear=3` on `04t` (`148`) creates glaring, chalky symmetrical bleached patches on the upper-front skirt and elbows in all four settings. Remedy: cut the linear additive lift and break up the front-waist rub mask in `resident_wardrobe.py` (`DYE`, `Wear == 3`), then re-verify `04t`.
> - **Gear & Removal (PASS):** Retained belt, sash, scales, and full loads match `09`; light loads (`01b`, `02t`, `03t`, `04t`, `05b`, `06b`, `07t`, `b`, `d`) remove cleanly.
> - **Stature (PASS):** Smooth 97–103% scaling with grounded soles (`01`–`07`, `a`, `b`, `d`).
> - **Wet/LOD (PASS):** `71` stays properly dry indoors during rainy noon (`c`) and holds steady across forced LOD0–2 (`b`).
> - **Direction (PASS):** Muted matte palettes and lighting response match `shuangjin-dark`, `field`, and `street` once `04t`'s `wear=3` blotch is fixed.
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 100/167=PASS 48/148=PASS 129/279=PASS 9/148=PASS 48/9=PASS 277/275=PASS 277/129=PASS 71/100=PASS 129/100=PASS 9/129=PASS 277/279=PASS 71/275=PASS 48/167=PASS 71/148=PASS 71/129=PASS 129/148=PASS 129/275=PASS 148/275=PASS 71/276=PASS 167/277=PASS 9/278=PASS

## R02 · model 21

> **Repo review & first-sight changes**
> Clean checkout `691add99` (`VERSION` 0.3.0) matches control `standing/21` on `07t` (21) across all four settings. Governed by ART-050, AC-022, v0.4.0 tech spec §10, T-ART-26, DEC-169/176/180, PROC-004, `Looks.json`, `resident_wardrobe`, `resident_hair`, and `resident_loads` (no removable item on model 21; editor surface scope separate from packaged play). Against control and key, earlier blind objections changed: Low-noon face darkening (col 3), lower-neck creases (`a` col 1), and wall lantern halo (`c` top-right) are inherited; shared face/props and greying on this face follow DEC-176/ART-050; `b` bottom's uniform trio confirms clean LOD0/1/2 continuity on 141.
>
> **Distinctness (91 pairs): FAIL**
> At the 4.5 m player lens across Epic/Low noon and night, 90/91 pairs read apart, including 16/17 named pairs (`238/127`, `238/21`, `28/238`, `178/238`, `127/307`, `215/307`, `102/178`, `28/215`, `37/102`, `141/307`, `106/127`, `106/141`, `127/141`, `106/215`, `127/215`, `141/215` PASS). One pair fails: **106/307 (`05t`/`02b`) FAIL** at Epic night and Low night—warm lamplight collapses both skirts (slate-grey vs slate-blue) into matching taupe-grey with identical charcoal sashes and chestnut hair, while dusty-blue and plum jackets compress into near-equal mid-dark tones. No other pair is indistinguishable. Remedy: separate `106` (`05t`) and `307` (`02b`) in `Looks.json` via jacket/skirt value polarity or sash luminance and recapture all four settings.
>
> **Category verdicts**
> - **Dyes/masks:** PASS. Clean masks on `01t`–`07b`, `a`, `b`, `c` with no bleed onto skin, inner collar, headscarf, hair, or props; light (`01b`, `03t`) and dark (`02t`, `04t`, `06t`, `07b`) cloth keep matte fold depth in both lights.
> - **Hair:** PASS. Black (141), chestnut (178), and greying (142) align roots and darker brows (`a`); greying (`03t`, `04b`) reads lighter ash at 4.5 m by day and night.
> - **Skin:** PASS. Subtle sheltered-to-weathered shift (`a`: `141` −2 < `142` 0 < `178` +2) preserves freckles and clean eyes/lids.
> - **Wear:** PASS. Visible, restrained wear: `wear=2` sun-fading clear on shoulders (`02t`/`a` col 2/`b` top-left, `04t`, `06b`); `wear=1` shin dust subtle on blue `02b` (faint on olive `03b`, player-lens only); `wear=3` elbow/hip rub subtle on `a` col 3 (`142`), `04b`.
> - **Gear / Removal:** PASS / NA. Retained basket, lotus, headscarf, pins, and shoes stay untinted and gripped; no removable item by design.
> - **Stature:** PASS. 97%–103% scaling (`a`, `b` top, `02t`/`02b`) stays grounded without distortion.
> - **Wet/LOD:** PASS. `b` bottom (141 LOD0/1/2) holds silhouette/dye; `c` bottom (rainy Epic/Low) darkens matte cloth naturally.
> - **Dark wuxia:** PASS. Muted matte palettes and restrained wear match DEC-169 (`shuangjin-dark`), `field`, and `street`.
> - **Overall:** FAIL (`106/307` night collapse).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 238/127=PASS 238/21=PASS 28/238=PASS 178/238=PASS 106/307=FAIL 127/307=PASS 215/307=PASS 102/178=PASS 28/215=PASS 37/102=PASS 141/307=PASS 106/127=PASS 106/141=PASS 127/141=PASS 106/215=PASS 127/215=PASS 141/215=PASS

## R03 · model 16

> **Baseline & coverage:** Model 16 at 691add990 (clean tree, v0.3.0) reviewed against control 16.png (684373f6e), shuangjin-dark, field, street, ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004, pinned character-art, Looks.json, and wardrobe/hair/load shaders. Coverage satisfies §10 (editor stills only; packaged play, motion, crowd lineup, and weather -2 on cut 16 are unavailable).
>
> **Changed from first sight:** Control 16.png proves the boxy mantle edge, hovering left hand, rear scabbard exit, cheek smudges, hairline step, warm night skin cast, and exposed background truss on shorter figures are inherited (DEC-180); b bottom is LOD0–2 on 67.
>
> **90 (06b) noon:** Deep petrol-teal tunic/upper sleeves (main), muted rose-rust mantle/forearms/under-hem (layer), and cool grey scarf/facing/sash (trim) read cleanly in Epic/Low noon with inner tan shirt, leather belt/boots, and sword untouched.
>
> **Distinctness (FAIL):** 104 of 105 same-cut pairs read apart across all four settings (18 of 19 listed pairs PASS, including 107/221 via cream vs olive mantle/trim polarity and 16/188 via opposite mantle value/chestnut hair). Unresolved: **16/67** (06t/01t) FAIL in Epic and Low night—lamplight collapses 67's indigo into dark brown-charcoal matching 16's tunic and taupe mantle on black hair. No other indistinguishable pairs. Remedy: increase 67's main/layer night separation in Looks.json.
>
> - **cloth (PASS):** Clean masks (01–08/a/b/c); light (221, 301, 123) and dark (90, 107, 188) garments hold matte folds in noon and night without bleed.
> - **hair (FAIL):** Black, chestnut, and greying read apart at 4.5m across settings with matched roots, but 107's brows (a col 3) stay near-black under uniformly pale slate-grey scalp hair. Remedy: lift cut 16 greying brow bed/cards and retain dark strand depth in resident_hair.
> - **skin (PASS):** Weathering -1..+2 reads subtly across a (123 < 107 < 67); eyes, lips, and depth hold.
> - **wear (FAIL):** Wear 2 (02t/02b/03t shoulders vs hem) passes cleanly; wear 3 (04t/05t/05b, a col 3) reads subtly but visibly; wear 1 (01t=67, 03b=188) climbs above the knees as a smooth pale-lavender ombre wash. Remedy: clamp wear 1 below knees with sharper breakup in resident_wardrobe.
> - **gear (PASS) / removal (NA):** No removable item on cut 16; sword, belt, and boots stay intact and undyed (01–08/b/c).
> - **stature (PASS):** 97–103% variation reads naturally with grounded soles (01–08/a/b).
> - **wetLod (FAIL):** LOD0–2 (b bottom) match cleanly, but Epic rainy noon (c bottom-left) blows out 67's face to chalky white and washes out wet boots/cloth vs Low rain (c bottom-right). Remedy: tame Epic wet specular/exposure wash on face and cloth.
> - **direction (PASS):** Matte palettes and silhouettes fit Dark wuxia.
>
> **Overall: FAIL** (distinct, hair, wear, wetLod).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=FAIL direction=PASS
> PAIRS 228/188=PASS 90/298=PASS 16/221=PASS 16/188=PASS 67/300=PASS 16/67=FAIL 221/228=PASS 298/300=PASS 221/298=PASS 107/298=PASS 228/298=PASS 107/221=PASS 107/228=PASS 300/301=PASS 297/301=PASS 123/301=PASS 297/300=PASS 123/300=PASS 123/297=PASS

## R04 · model 13

> **Basis (`691add990`, clean, `VERSION` 0.3.0):** Reviewed under `ART-050`, `AC-022`, tech spec §10, `T-ART-26`, `DEC-169`/`176`/`180`, `PROC-004`, and `character-art.md`, traced through `Looks.json`, `resident_wardrobe.py`, `resident_hair.py`, `resident_loads.py`, `garments.json`, and `MurimResidentLook.cpp`. All §10 coverage is present (no close-up of `wear` 1–3 or `weather` +2, outside §10 minimums).
>
> **Control (`13.png`) & first-sight changes:** Pinched right earlobe, single earring, mottled neck shadow, sleeve stitch flecks, cup/handle spacing, and `b r1` floor streak are inherited from approved control `13.png`. `b r2` is forced LOD0–2 (not static repeats); `05b`/`06b` skirt gradients are `wear=1` dust, not mask bleed.
>
> **Tray (`29`) & greying (`36`):** On `29` (`d`, `a r2`, `c r1`, `b r1`, `b r2`), teapot, bail, and cup omit cleanly with no ghosts; the exposed lacquer deck reads evenly matte-satin with intact brass rim and grip, free of cup marks. On `36`, greying hair reads cool silver-grey in `a r1`/`a r2` with clean roots and cooled dark-ash brows (uniform silver rather than salt-and-pepper); at 4.5 m (`01t`), it separates from black and chestnut in Epic/Low noon and stays paler ash-taupe than both in Epic/Low night.
>
> **Distinctness (91 pairs, 4 settings): PASS.** Zero unresolved pairs across all 91 combinations in Epic/Low noon and night; all ten listed pairs pass. Warm night narrows `110/114` skirts (`07t`/`07b`), `41/222` (`04b`/`05t`), and `110/95` (`07t`/`05b`), but jacket hue/value and hair separate them cleanly.
>
> **Decisions:**
> - **cloth (PASS):** Clean masks (`01`–`07`, `a`–`d`); collars/cuffs/props stay undyed; light (`36`, `136`, `64`, `290`) and dark (`186`, `29`, `41`, `13`) folds hold under noon/night.
> - **hair (PASS):** Black, chestnut, and greying read distinctly at both distances with clean roots/brows and moving highlights.
> - **skin (PASS):** Subtle `-2..+2` weathering (`a r1` `41` vs `36`; `04b` vs `05t` `222`) preserves face depth.
> - **wear (FAIL):** `wear=1` climbs to mid-thigh (`z=40..83` cm), turning `290`'s teal skirt (`06b`) and `95` (`05b`) into a muddy two-tone fade instead of shin dust; `wear=2` (`222` `05t`) is subtle on shoulders; `wear=3` (`186` `04t`, `114` `07b`) is virtually invisible at 4.5 m. *Remedy:* keep `wear=1` below-knee with lighter blend on long skirts; boost/verify `wear=3` elbow/hip rub.
> - **gear / removal (PASS):** Retained props match control; `29` removal holds across front, side (`d`), rear (`b r1`), and LOD0–2 (`b r2`).
> - **stature (PASS):** 97–103% (`03b` `101` vs `03t` `64`) stays planted cleanly.
> - **wetLod (PASS):** Sheltered rainy noon (`c r2`) stays dry with legible darks; `b r2` LOD0–2 holds silhouette/dyes/tray without pop.
> - **direction (PASS):** Grounded matte midtones and cuff/collar framing fit Dark wuxia (`shuangjin-dark.png`, `field.webp`, `street.webp`).
>
> **Overall: FAIL** (on `wear`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 36/29=PASS 13/29=PASS 222/136=PASS 13/41=PASS 41/290=PASS 36/64=PASS 29/95=PASS 41/222=PASS 110/114=PASS 29/290=PASS

## R05 · model 05

> **Baseline & scope:** Clean `691add990` (`VERSION` 0.3.0); traced `Looks.json`, `game.json` (`reopened`), `garments.json`, wardrobe/hair/load shaders, `MurimResidentLook.cpp`, and 52 passing unit tests. Governed by ART-050, AC-022, §10/T-ART-26, DEC-169/176/180, and PROC-004 against control `05`, Dark wuxia lineup, field, and street references. All §10 editor evidence is present (live play outside this review).
>
> **Control & first-sight changes:** `06b` (`5`) matches control `05` across all four settings. Wrist bend, hovering lid, bunched cuff, and stiff pleats are inherited (DEC-180). Fixed cameras explain `08b` head crop on `244` (101%) and lower `a` framing on `263` (97%); `b` bottom proves LOD0–2 parity; `c` bottom is rainy noon; `b` top-right's pale elbow smudge is new `wear=3` (absent on `05`/`263`), not cuff bleed.
>
> **Distinctness (105 pairs — PASS):** All 105 same-cut pairs read apart across Epic/Low noon and night (0 unresolved pairs; all 17 listed pairs PASS; no other indistinguishable pairs). Closest night pairs still separate via trim, skirt value, hair, or tin: `94/119` (`07t`/`04b`, dark vs pale lapels/skirt), `80/244` (`08t`/`01b`, emerald vs olive jacket, hair, tin), `25/52` (`07b`/`05t`, tan vs dark trim), `83/135` (`04t`/`03b`, brown vs forest skirt), `5/135` (`06b`/`03b`, mahogany/green vs cinnamon/tan).
>
> **Decisions:**
> - **Cloth (PASS):** Clean `main`/`layer`/`trim` masks (`01`–`08`, `a`–`c`), preserved brocade/stitching on light (`244`, `80`) and dark (`62`, `105`, `25`, `52`) cloth across lights; zero bleed onto skin/hair/props.
> - **Hair (FAIL):** Black (`263`) and chestnut (`83`) match roots/brows (`a`), but greying `244` keeps warm-brown brows (`a` col 3, `c` top-left), dims near charcoal in Low noon (`01t`/`01b`/`02b`/`07t` col 3), and shifts olive at night (`c`). *Remedy:* raise model 5 greying brow blend/coolness and Low-noon silver lift in `resident_hair.py`.
> - **Skin (PASS):** Subtle `-2` (`83`) to `+2` (`244`) weathering keeps painted depth and clean eyes/lips (`a`, `c`).
> - **Wear (FAIL):** Wear 1 (`263`, `b` top-left/`03t`) gives subtle hem dust; wear 2 (`229` `02b`, `119` `04b`) reads naturally on shoulders; wear 3 reads on `01b`/`03b`/`05t`/`a`/`c`, but on `244` back (`b` top-right) creates a fuzzy chalky elbow smudge under window light. *Remedy:* lower `Wear==3` additive lift and tie to weave grain in `resident_wardrobe.py`.
> - **Gear / Removal (PASS / PASS):** Retained caddy/lid, hairpin, tassels, and full-load tin/net (`08b` left) match control; light loads (`08b` right, `b` top-right, `a`, `c`) remove tin/net cleanly with no ghosts/holes.
> - **Stature (PASS):** 97%–103% scales visibly (`a`, `01`–`08`) with grounded soles.
> - **Wet/LOD (PASS):** `b` bottom holds LOD0–2 without pop; `c` bottom dampens cloth without plastic sheen.
> - **Direction (PASS):** Restrained matte dyes and pale cuffs fit Dark wuxia, field, and street references.
> - **Overall (FAIL):** Fails on `hair` and `wear`.
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 62/25=PASS 244/62=PASS 25/5=PASS 94/119=PASS 80/244=PASS 83/135=PASS 52/119=PASS 62/264=PASS 119/229=PASS 105/263=PASS 105/119=PASS 119/263=PASS 52/83=PASS 25/83=PASS 25/52=PASS 52/263=PASS 94/229=PASS

## R06 · model 19

> **Repo & constraints:** Verified clean checkout `691add990` (`VERSION` 0.3.0). Traced cut 19's 14 `Looks.json` rows through `resident_wardrobe`, `resident_hair`, `resident_loads`, `garment_masks`, `garments.json`, `MurimResidentLook/Actor`, `capture_looks`, and `game.json` (all four parent stamps match; 7 wardrobe/load unit tests pass). Governed by `ART-050`, `AC-022`, `§10`, `T-ART-26`, `DEC-169/176/180`, and `PROC-004`. Scope is standing-actor editor previews; packaged play and crowd spacing remain outside this review, with no required `§10` evidence missing.
>
> **Distinctness (PASS):** All 91 same-cut pairs (0 unresolved; no other indistinguishable pairs) read apart at 4.5m across Epic/Low noon and night. All 13 named pairs pass: `220/177` (02b/01t), `118/196` (02t/06b), `54/19` (04b/04t), `109/118` (05t/02t), `109/196` (05t/06b), `26/305` (07t/05b — closest dark-green full-load pair, split by sage vs brick trousers and olive vs rust collar), `19/39` (04t/03t — dark maroon/silver beard vs clay/black beard), `19/26` (04t/07t), `54/158` (04b/03b), `19/109` (04t/05t — mulberry/pale sash vs dark maroon/sash), `19/305` (04t/05b), `54/69` (04b/01b), and `158/192` (03b/07b).
>
> **Feature verdicts:**
> - **Cloth (PASS):** Clean dye masks across `01`–`07`, `a`–`d`; leather apron, cap, skin, sandals, and props stay undyed; light and dark garments preserve matte weave and fold depth in noon and night.
> - **Hair (PASS):** `a`–`c` confirm clean black (`69`), chestnut (`26`), and greying (`109`) on cards, brows, chin roots, and nape without silver halos; greying (`220, 158, 54, 109, 32, 192`) reads at 4.5m.
> - **Skin (PASS):** `a` shows subtle sheltered-to-weathered shifts (`109` -1, `69` +1, `26` +2 vs `standing/19` 0) keeping painted depth, hands, eyes, and lips clean.
> - **Wear (PASS):** Sun-faded shoulders (wear 2) read clearly on `220/158` (02b/03b); elbow rub (wear 3) reads subtly on `69/26/118` (`a`, `d`, `02t`; apron shields front waist); dust (wear 1) on `305` (05b) is subtle on brick trousers, faintly legible along the lower pine skirt and shins.
> - **Gear & removal (PASS/PASS):** Retained jar, drill, and full-load belt rolls match `standing/19`; `d` and `b` confirm clean belt-roll omission on `69` with intact sash/apron and no stray shadows.
> - **Stature (PASS):** 97–103% scaling (`02`, `06`, `a`) changes height cleanly with grounded soles.
> - **Wet/LOD (PASS):** `c` bottom shows credible Epic/Low rain darkening; `b` bottom confirms seamless LOD0/1/2 continuity on `69`.
> - **Direction (PASS):** Muted matte dyes and jar-hand contrast fit `shuangjin-dark`, `field`, and `street`.
>
> **Changed from first sight:** `b` bottom's blind flag resolves as forced LOD0–2; Low-noon shadow depth, belt-roll sash seating (`d` left), portrait drill-chin overlap, and jar-hand grip are inherited from `standing/19`, not introduced faults. Overall cut 19: **PASS**.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 220/177=PASS 118/196=PASS 54/19=PASS 109/118=PASS 109/196=PASS 26/305=PASS 19/39=PASS 19/26=PASS 54/158=PASS 19/109=PASS 19/305=PASS 54/69=PASS 158/192=PASS

## R07 · model 10

> **Repo & scope:** Checked 691add990 (clean tree; game.json parent stamps and 34 tests pass). Governed by ART-050, AC-022, §10, T-ART-26, DEC-169/176/180 and PROC-004 across all 14 model-10 looks, control 10 and Dark wuxia references (shuangjin-dark, field, street).
>
> **Changed from first sight:** Control 10 confirms bang tips, ear seams, brush grip and top-bun crop are inherited. DEC-176 allows greying hair on this young face. Sheet b bottom is LOD0–2 (steady continuity, not duplicates), c bottom-right is padding, and wear=1 shin dust reads subtly on 02b (283) and 04t (281) in Epic noon.
>
> **Distinctness (91 pairs — FAIL):** 87/91 pairs separate across all four settings, including 17/21 listed pairs (68/79 tightens at Low night yet retains warm-brown vs olive-grey vest and load cues). Four fail under lamplight (no other indistinguishable pairs): 10/281 (03b/04t, Epic/Low night: dark vests, olive sleeves, charcoal-brown skirts, full loads merge); 232/281 (04b/04t, Low night, tight Epic night: green vests, olive-brown skirts, full loads converge); 57/199 (06t/01t, Low night, tight Epic night: black hair, near-identical golden-olive skirts/sleeves, dark vests leave mainly sash); 57/232 (06t/04b, Low night: green vests, olive skirts, dark sashes, full loads converge). Remedy: shift a large garment plane's value/hue on 281 and 57 under 2850K light.
>
> **Decisions:**
> - **cloth PASS:** Clean main/layer/trim masks without skin/hair/collar/prop bleed; weave and light (66) vs dark (10, 281, 68, 79) folds hold by day and night.
> - **hair PASS:** Black/chestnut/greying match roots and lifted brows (a, c); greying (75, 232, 284) reads clearly at 4.5m by day and stays lighter/cooler at night.
> - **skin PASS:** Weathering -2..+2 reads subtly on a (79/115/75) vs control 10; eyes/lips stay clean.
> - **wear BLOCKED:** Wear 1 dust (02b, 04t) and wear 2 sun-fade (05t, a col 3) read subtly; wear 3 rub on pale 66 (07t) is invisible at 4.5m and lacks a §10 close view. Remedy: capture 66 close-up and boost pale rub contrast if absent.
> - **gear/removal PASS/PASS:** Brush, ledger, tally and seal stay clean; d and b top (79 vs 115) confirm clean left-hip manifest removal with no holes or shadow remnants.
> - **stature PASS:** 97–103% scaling reads naturally (a, b top) with planted soles across 01–07.
> - **wetLod FAIL:** LOD0–2 silhouette/cut hold on b bottom (heavy backlight hides face/hair detail) and Epic rainy noon (c bl) stays cleanly sheltered, but Low rainy noon (c bm) crushes 115 into murk. Remedy: lift Low rainy exposure and add un-backlit LOD framing.
> - **direction PASS:** Matte mineral palettes and hand contrast fit DEC-169 Dark wuxia.
>
> **Overall: FAIL** (lamplight collisions, Low rainy crush, blocked wear=3).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=BLOCKED gear=PASS removal=PASS stature=PASS wetLod=FAIL direction=PASS
> PAIRS 281/115=PASS 66/79=PASS 282/75=PASS 199/232=PASS 68/282=PASS 57/232=FAIL 79/284=PASS 57/199=FAIL 10/75=PASS 66/199=PASS 57/66=PASS 66/232=PASS 280/282=PASS 68/280=PASS 79/280=PASS 79/282=PASS 68/79=PASS 10/281=FAIL 10/232=PASS 232/281=FAIL 66/284=PASS

## R08 · model 03

> **Baseline & scope:** Reviewed clean `691add990` (`VERSION 0.3.0`) against `ART-050`, `AC-022`, `§10`, `T-ART-26`, `DEC-169`, `DEC-176`, `PROC-004`, `Looks.json`, wardrobe/hair/load shaders, and `control 03`. Required §10 coverage for model 03 is complete; editor surface review excludes packaged motion, crowd spacing, and raw viewport JSON readbacks. Hovering left hand, stiff grip, strap/collar overlap, cheek grime, pointed goatee, sack projection overlap, and warm night skin are inherited from `control 03` (`DEC-180`); shared face/cut is permitted (`DEC-176`).
>
> **165/257 eyes & 257 noon dye:** In `a`, `257` shows darkened charcoal brows across inner and outer arcs, dark roots meeting the headband with faint salt sheen, and clean lids; `165` shows warm chestnut roots cleanly to the headband (bun edge cropped at 102% frame top) and warm brown brows with only a subtle cooler taupe highlight on the viewer's right outer ridge, lids clean. In `01t`, `a`, `b top`, and `d`, `257`'s noon dye reads as matte dark yew-green coat, near-matching dark cypress trousers (low coat-to-trouser contrast at 4.5 m), and dark clove sash, with crisp masks leaving linen cuffs/collar, headband, apron, rivets, and gear undyed.
>
> **Decisions:**
> - **Distinctness (PASS):** All 91 same-cut pairs (including all 16 named pairs) resolve across Epic/Low noon and night; zero unresolved pairs. Tightest night pairs (`3/257` `04t`/`01t`, `203/253` `05b`/`04b`) still separate via jacket hue, hair, sash, and trousers.
> - **Cloth (PASS):** Clean masks and weave across `01`–`07`; light coats (`03t`, `06t`, `07t`) stay muted, dark coats (`01t`, `04t`–`06b`) retain fold depth under both lights; `04t` matches `control 03`.
> - **Hair (PASS):** Black, chestnut, and greying read cleanly (`a`, `b top`, `c top`); greying (`01b`, `03b`, `04t`, `05b`, `07b`) stays readable at 4.5 m on Epic/Low day and night.
> - **Skin (PASS):** Weathering `-1`..`+2` subtly warms bare skin (`a`, `01b`, `03t`, `07t`, `07b`) without tinting eyes or lips.
> - **Wear (PASS):** Subtle, not invisible—dusty shins clear on `04b`, subtle on `07t` (wear 1); sun-faded shoulders clear on `01b`/`07b` even at night, subtle on `03t` (wear 2); rubbed elbows/waist clear on `02b`/`d`/`b top`/`06b`, subtle on `02t`/`05b`/`06t` (wear 3).
> - **Gear & removal (PASS):** Retained adze, apron/rivets, and tool roll stay intact (`b top`, `d`); pegs/drift omit cleanly on `carry=1` (`d` right, `b top` right, `b bottom`) with no holes or orphan shadows.
> - **Stature (PASS):** 97%–103% scaling reads cleanly (`01`–`07`, `a`, `b top`, `d`) with planted soles.
> - **Wet/LOD (PASS):** Rain (`c bottom`) adds restrained shoulder sheen on Epic/Low without plastic gloss; forced LOD0–2 (`b bottom`) hold silhouette, dye, and apron spots.
> - **Direction (PASS):** Matte earthy tones, pale cuffs, and job-linked wear fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Changed from first sight:** Reversed Hold to **PASS**—`b bottom` is verified LOD0–2 continuity, hand/strap/skin details are inherited from `control 03`, rain response is appropriately restrained, and all 91 pairs separate across all four settings.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 256/257=PASS 126/165=PASS 246/165=PASS 165/253=PASS 3/137=PASS 203/257=PASS 40/226=PASS 131/255=PASS 246/257=PASS 3/253=PASS 126/203=PASS 40/255=PASS 3/257=PASS 203/246=PASS 126/253=PASS 165/257=PASS

## R09 · model 17

> **Repo review:** Clean `691add990` (`VERSION` 0.3.0). Governed by DEC-169 (`shuangjin-dark`, pinned guide), DEC-176 (shared face/cut allowed), DEC-180 (approved originals), PROC-004, ART-050, AC-022, and §10/T-ART-26. Traced model 17's 14 looks through `Looks.json`, `garments.json`, `garment_masks`, `resident_wardrobe`, `resident_hair`, `resident_loads` (no removable item), `MurimResidentLook`, and verified `game.json` parent stamps. §10 coverage is complete; packaged play and crowd spacing lie outside this editor review.
>
> **Changed from first sight:** Control `17` shows the left-hip hem spike, Low-noon under-brim darkening, warm night lamplight, fruit angle, hand/rope fit, gaze/teeth, apron patches, and black-bangs notches are inherited standing details, not regressions. `b` bottom confirms forced LOD0/1/2 continuity on 303, and `04t` preserves `17`.
>
> **Distinctness (91 pairs): PASS** (0 unresolved across `01`–`07`, Epic/Low, noon/night). All 12 named pairs (`145/182`, `78/176`, `78/145`, `182/198`, `176/303`, `145/176`, `151/166`, `17/128`, `128/145`, `128/176`, `17/145`, `17/176`) **PASS** in all four settings via outer/lower value blocks, sash/lapel inversion, and hair. Tightest Low-night pairs (`17/303`, `150/303`, `150/17`, `17/128`, `17/176`) still separate by apron luminance, sleeve hue, trim, and hair; no other pair merges.
>
> **Decisions:**
> - **cloth=PASS:** Jacket, shirt/apron/trousers, and lapel/sash dye cleanly (`01`–`07`, `a`, `b`, `c`) preserving weave/cuffs with zero bleed onto skin, hat, rope, basket, fruit, or shoes. Light (`151`, `157`, `78`, `303`) and dark (`128`, `145`, `176`, `163`) cloth stay matte and readable day and night.
> - **hair=PASS:** Black (`145`), chestnut (`303`), and greying (`128`) match locks, roots, brim temples, and brows (`a`, `c`, `b` top); greying reads apart at 4.5 m (`03`–`05`), softening slightly in Low-noon shade.
> - **skin=PASS:** Sheltered (`145`, -1) vs weathered (`303`/`128`, +2) shifts read naturally on `a` without tinting eyes, teeth, or lips.
> - **wear=PASS:** Shin dust (`303`: `06b`, `b` top-right, `c` bottom) and shoulder sun-fade (`163`/`157`/`78`/`176`: `01b`/`03b`/`06t`/`07t`) read clearly; wear 3 elbow/hip rub (`150`/`128`/`198`/`166`) is subtle at 4.5 m yet visible on `128` (`a`/`b` top) and `198`/`166` elbows, not invisible.
> - **gear=PASS / removal=NA:** Hat, basket, fruit, rope, gaiters, and shoes match `17` intact; no removable load by design.
> - **stature=PASS:** 97–103% scaling (`128`/`166` shortest, `163`/`303` tallest) keeps soles grounded (`01`–`07`, `a`, `b`).
> - **wetLod=PASS:** `303` rain (`c` bottom, Epic/Low) darkens exposed surfaces without uniform gloss; LOD0/1/2 (`b` bottom) keeps silhouette and apron masks intact.
> - **direction=PASS:** Restrained matte earth/indigo/olive/oxblood palettes fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall:** PASS.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 145/182=PASS 78/176=PASS 78/145=PASS 182/198=PASS 176/303=PASS 145/176=PASS 151/166=PASS 17/128=PASS 128/145=PASS 128/176=PASS 17/145=PASS 17/176=PASS

## R10 · model 22

> **Baseline & scope**
> Reviewed `691add990` (clean, `VERSION 0.3.0`) against `ART-050`, `AC-022`, `§10`, `T-ART-26`, `DEC-169`/`176`/`180`, `PROC-004`, `character-art.md`, `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `MurimResidentLook`, and tests. Governing constraint: `DEC-176` permits the shared Model 22 cut (`22`, `242`, `243`, `248`), but all six pairs must read apart at 4.5 m in Epic/Low noon and night, fit Dark wuxia (`shuangjin-dark`, `field`, `street`), and preserve control `22`. §10 coverage is complete; wear 3 is unassigned, indoor shelter keeps rain-noon dry (F-02), and packaged play is out of scope.
>
> **Crown, hairline & upper layers**
> In `a` (`248`/`243`/`242`) and `c` (`243` night), the bronze crown stays undyed; bumpy crown specular, stiff bell-cord grip, backlit rear crush (`b` top), and tight crown-top crop (`a` right, `22` bottom) are inherited from `22`. Forehead/temple roots blend cleanly without grey halo on black `248` or chestnut `243`; `242` keeps greying roots and softer dark-salt brows. Robe, trim, and inner shirt separate cleanly with zero bleed onto skin, beard, or metal.
>
> **Decisions**
> - **Distinctness (PASS):** All six pairs (`22/248`, `22/243`, `243/242`, `243/248`, `22/242`, `248/242`) read apart across all four settings (`01`, `02`), with no other indistinguishable pairs: cream/oxblood `22`, wine/russet `243`, hemlock/olive black-haired `248`, and indigo/cool-slate grey-haired `242` separate even at Low night (`248/242`: olive vs slate robe, black vs silver hair).
> - **Cloth (PASS):** Matte dyes/masks preserve folds on light (`22`) and dark (`243`/`248`/`242`) robes in noon and night (`01`, `02`, `a`, `c`, `d`).
> - **Hair (PASS):** Black, chestnut, and greying cards/roots/brows match (`a`, `c`); `242` greying reads clearly at player distance (`02b`).
> - **Skin (PASS):** Subtle +1 (`248`/`243`) vs −1 (`242`) weathering shows in `a` portraits/hands without losing depth or tinting eyes/lips.
> - **Wear (PASS):** Wear 1 dusty shins marks `243`'s hem (`01t`, `b` bottom, `d` right); wear 2 subtly sun-fades `248`'s shoulders vs deeper skirt (`02t`, `a` left).
> - **Gear/removal (PASS/PASS):** Retained crown, bell, cord, and full hip cases (`22`, `248`, `242`) stay intact; `243` cleanly omits incense case, sticks, loop, and cap (`d`, `b` top/bottom).
> - **Stature (PASS):** 97%/100%/103% heights read cleanly (`a`) with planted soles (`01`, `02`).
> - **Wet/LOD (PASS):** Forced LOD0/1/2 (`b` bottom) hold form, dyes, and removal without pop; sheltered rain-noon Epic/Low (`c` bottom) stay dry and legible.
> - **Direction (PASS):** Matte textiles, aged bronze, and grounded wear fit `shuangjin-dark`, `field`, and `street`.
>
> **Changed from first sight**
> Control `22` and the key cleared first-sight flags: `242`'s night slate-grey is physical and distinct; `243`'s removal, dust, and stature are intended; `b` bottom proves LOD continuity; `c` bottom shows sheltered rain; crown, grip, and backlit rears are inherited. Overall: **PASS**.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 22/248=PASS 22/243=PASS 243/242=PASS 243/248=PASS 22/242=PASS 248/242=PASS

## R11 · model 06

> **Scope & baseline:** Reviewed `691add990` (clean, `VERSION 0.3.0`) under ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, and PROC-004. All required editor views for model 06 are present; packaged play, animation, and crowd spacing sit outside §10 editor proof.
>
> **Changed from first sight:** Control `06` proves the waxy skin, painted stubble, chunky hat weave, puffy collar, held cloth, rope end, under-eave shade, `04b` shin dust, and right-mustache cluster are inherited (`74` black on `a` left slightly deepens that cluster). Sheet `b` bottom's matching profiles are forced LOD0–2 on `74`, showing clean LOD continuity rather than duplication.
>
> **Apron & cloth (`PASS`):** Across control `06`, `01t–07b`, and `c`, the oilcloth apron keeps its undyed weathered leather finish and smoother sheen over matte hemp with a crisp overlap boundary and zero dye bleed onto apron, skin, hair, or gear. Light (`74`, `193`, `84`, `190`, `267`) and dark (`6`, `172`, `268`, `266`) cloth hold weave and folds in Epic/Low noon and night.
>
> **Distinctness (`FAIL`, 89/91 pass):** All 14 rows (`01t–07b`) separate cleanly in Epic/Low noon. Under lamps, two pairs fail: `6/266` (`04b/07b`, Low night; tight Epic night)—dark olive vs. umber smocks and dark dusty-shin trousers converge, leaving only `266`'s narrow rust sash—and unlisted `268/235` (`03b/07t`, Low night; tight Epic night)—olive vs. taupe smocks, dark trousers, and matching pale collars/sashes merge. The other seven named pairs pass all four settings. *Remedy:* lift `266` smock/trousers off `6`; darken `235` trim or separate `235`/`268` smock value under 2850 K light.
>
> **Other checks:** `hair=PASS`: `a` and `b` top match roots and cohesive darker brows across black (`74`), chestnut (`84`), and greying (`172`); greying reads at 4.5 m in Epic noon/night (`05t/07t/07b`; brim-shaded in Low noon). `skin=PASS`: subtle `-1/+1/+2` shifts hold cleanly (`a`, control `06`). `wear=PASS`: wear 1 dusty shins (`07b`, subtler `05b`), wear 2 sun-faded shoulders (`01t/03b/04t/06b`), and wear 3 rubbed elbows/waist (`01b/02t/03t/05t/07t`, `a`, `c`) read visibly. `gear=PASS`, `removal=NA`: retained creel, rope, toggle, hat, cloth, wraps, and shoes match control `06`. `stature=PASS`: 97–103% variation reads cleanly (`a`, `b` top) with planted soles. `wetLod=PASS`: `b` bottom LOD0–2 hold steady; `c` rain Epic/Low stay clean without plastic gloss. `direction=FAIL`: eleven rows match `shuangjin-dark`, `field`, and `street`, but `269` (`03t` plum/emerald), `149` (`06t` vivid woad trousers), and `235` (`07t` bright indigo/pine) read over-saturated in Epic noon. *Remedy:* mute `269`/`149`/`235` chroma.
>
> **Overall:** `FAIL` (night pairs `6/266`, `268/235`; Epic-noon chroma on `269`, `149`, `235`).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=FAIL
> PAIRS 172/269=PASS 6/74=PASS 193/266=PASS 6/266=FAIL 74/269=PASS 6/190=PASS 172/268=PASS 6/235=PASS

## R12 · model 11

> **Scope & baseline (`691add990`, clean; `VERSION` 0.3.0):** Reviewed under DEC-169, DEC-176, PROC-004, ART-050, AC-022, and §10/T-ART-26 against `standing/11`, `shuangjin-dark`, `field`, and `street`. All §10 editor coverage is present (`01`–`07` all 14 rows × Epic/Low × noon/night; `a` hair portraits/shoulders; `b` backs & LOD0–2; `c` night/rain); packaged play/motion stays outside this editor review, not blocking.
>
> **Changed from first sight:** `standing/11` confirms the night chin shadow (`c`), nostril smudge (`a`), and frog-less scabbard (`b`) are inherited; `06b` (`11`) matches control without regression. `b` bottom is forced LOD0–2 (consistent, not duplicate slots), and `05`/`07` show Row 2 taller than Row 1 per height key.
>
> **Coat halves, belt seam & `234` at noon:** Unlike monochrome `11`, `garment_charts` splits the coat into `main` bodice and `layer` skirt/trousers; the belt, waistband, and red cord hide the seam cleanly front (`01`–`07`, `a`, `c`) and back (`b`) with zero dye bleed. At noon (`02b`, `a` mid), `234` pairs mulberry over pale lavender—low tonal contrast and too lilac/pastel for Dark wuxia.
>
> **Distinctness (91 pairs — FAIL):** All 14 separate at noon (Epic/Low), but warm night light collapses 7 listed pairs—`47/216` (`06t`/`01t`), `216/234` (`01t`/`02b`), `216/286` (`01t`/`04t`), `47/234` (`06t`/`02b`), `47/286` (`06t`/`04t`), `234/286` (`02b`/`04t`), `76/237` (`01b`/`07b`)—plus unlisted `161/237` (`03b`/`07b`, Low night; tight Epic night) into brown/tan or olive-tan/dark-brown twins (`285/92` is tight at Low night). All remaining pairs PASS across all four settings, including listed PASS pairs `216/76`, `156/143`, `76/241`, `76/234`, `11/237`, `76/161`, `11/234`, `92/216`, `47/92`, `92/234`, `92/286`, `143/234`, `11/143`, `92/143`, `11/92`.
>
> **Decisions:** **Cloth PASS**—clean masks off skin/leather/metal/collar/cuffs; light/dark quilting holds in both lights. **Hair PASS**—`a`/`b` show clean black (`216`), chestnut (`234`), greying (`161`) temples/nape; `161` brows shift only subtly, and the cap hides front greying at 4.5 m (`01b`/`03b`/`05t`, clear at nape `b`). **Skin PASS**—subtle `-1`/`+2` weathering reads in `a` without losing face depth. **Wear PASS**—Wear 1 dust reads (`05t`/`05b`), Wear 3 elbow/hip rub reads (`01t`/`02t`/`06t`/`c`), Wear 2 shoulder fade reads subtly below the yoke (`01b`/`03b`/`07b`/`b`). **Gear PASS / Removal NA**—no removable item; gear intact. **Stature PASS**—97–103% scales cleanly (`01`–`07`, `a`, `b`), soles planted. **Wet/LOD PASS**—`b` LOD0–2 holds silhouette/dyes; `c` rain adds restrained dampening/sheen on Epic/Low. **Direction FAIL**—`234` noon (`02b`/`a`) reads too pastel-lavender against `shuangjin-dark`.
>
> **Overall FAIL & remedies:** Re-dye `234` into grounded Dark wuxia tones and widen night luminance/cool-warm separation across `{47, 216, 234, 286}`, `76/237`, and `161/237`.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=FAIL
> PAIRS 216/76=PASS 156/143=PASS 76/241=PASS 76/234=PASS 47/216=FAIL 11/237=PASS 76/161=PASS 11/234=PASS 76/237=FAIL 92/216=PASS 216/234=FAIL 216/286=FAIL 47/92=PASS 47/234=FAIL 47/286=FAIL 92/234=PASS 92/286=PASS 234/286=FAIL 143/234=PASS 11/143=PASS 92/143=PASS 11/92=PASS

## R13 · model 20

> **Baseline & scope:** Clean `691add9902dd13bd57bcddbb4fdd0af36e6932c3` (`VERSION 0.3.0`). Judged under ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004, and `character-art.md` against control `20`, `shuangjin-dark`, `field`, and `street`. §10 editor coverage is complete (no removable item; packaged play/motion outside scope; `a` top-left clips 73's bun tip).
>
> **Changed from first sight:** Control `20` shows the single-strap barrel, stiff gourd grip, fixed face/vest/headband, and warm orange night skin are inherited; `02b` (20) has no regression. `b` bottom confirms clean LOD0–2; `c` bottom confirms rainy wetness. DEC-176 allows the shared face/cut.
>
> **249 (`04t`) noon dye & layers:** In Epic and Low noon, cool slate-grey shirt separates cleanly from brown vest and kept cuffs; pale oat sash reads lightest; `WINE` trousers read muted dark dusty plum-brown (warmed by shin dust, darker brown in Low noon), clearly distinct from shirt and sash with zero bleed.
>
> **Distinctness (91 pairs) — FAIL:** All 15 named pairs separate across all four settings via sash, trouser, or warm/cool shirt contrast. Two other pairs are unresolved: `103/249` (`01b`/`04t`) collapses at Low night and is borderline at Epic night (grey-taupe shirt, tan sash, near-black trousers); `20/168` (`02b`/`02t`) collapses at Low night and is tight at Epic night (olive-khaki shirt, dark sash, near-black trousers). Remedy: separate night shirt value or sash polarity on `103`/`249` and `168`.
>
> **Decisions:**
> - **Cloth — PASS:** Clean shirt/trouser/sash masks (`01`–`07`, `a`, `b`); light/mid cloth stays matte; dark trousers (`02t`, `05b`, `06t`) darken at Low night like control `20`.
> - **Hair — FAIL:** Topknots vary black/chestnut/greying (`a`, `b`), but brows/temples stay near-black on `103`/`306` (`a`), and greying (`03t`, `03b`, `06t`) vanishes at Low/night player distance. Remedy: tint model 20 brow/temple roots and lift bun silver.
> - **Skin — PASS:** Subtle, clean progression `103` (−1) → `73` (+1) → `306` (+2) in `a` keeps painted depth and clear eyes/lips.
> - **Wear — FAIL:** Wear 1 (shin dust: `03t`, `04t`, `06t`, `b` left) and wear 2 (faded short sleeves/chest: `04b`, `05b`, `06b`) read visibly; wear 3 (`01t`, `02t`, `03b`, `05t`, `07b`, `a` left, `b` right) is invisible (bare elbows, rub lost in sash folds). Remedy: place wear 3 on sleeve hems, chest sling edge, and hip skirt.
> - **Gear — PASS / Removal — NA:** Barrel, rope, gourd, vest, headband stay dye-free, matching `20`.
> - **Stature — PASS:** 97%–103% (`a`, `b`, `01`–`07`) stay grounded.
> - **Wet/LOD — PASS:** `b` bottom LOD0–2 holds silhouette/dyes; `c` bottom rainy Epic/Low darkens naturally.
> - **Direction — PASS:** Muted matte dyes fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall — FAIL** on night distinctness (`103/249`, `20/168`), hair brows/roots/greying, and invisible wear 3.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 195/146=PASS 20/195=PASS 20/249=PASS 146/249=PASS 20/223=PASS 103/245=PASS 223/306=PASS 53/168=PASS 20/130=PASS 73/223=PASS 20/73=PASS 138/245=PASS 53/61=PASS 195/223=PASS 73/195=PASS

## R14 · model 12

> **Baseline & coverage:** Audited clean `691add990` (`VERSION` 0.3.0) against `12` control (`684373f6e`), `shuangjin-dark`, `field`, `street`, `ART-050`, `AC-022`, §10, `T-ART-26`, `DEC-169`/`176`/`180`, `PROC-004`, and pinned character guide. Traced `Looks.json`, `resident_wardrobe`/`hair`/`loads`, `garments.json`, and `MurimResidentLook` (slots 12–25; 49/49 tests pass). All §10 views exist (15 figures × 4 settings, 3 hair details, matched side/rear load, LOD0–2, rainy-noon Epic/Low); packaged play/crowd spacing sit outside this editor review. `01t` matches `12` without regression.
>
> **Changed from first sight:** Cloned face/pose/hairpin, stiff sleeve, fingertip-at-abacus contact, close hair cards, greying brown brows (`191`), and dim Low-noon exposure are inherited from `12` (`DEC-180`) or allowed (`DEC-176`). `b` bottom is LOD0–2 on `98` (clean stability, not repeats). `08b` right shows intended hip-load removal (head crop is the hip-aimed camera); `a` top-mid bun clip reflects 103% height. Stature matches 97–103% across hair modes (`288` 97%, `287` 103%).
>
> **Group distinctness (105 pairs — PASS):** Zero unresolved or other indistinguishable pairs across all 4 settings; all 31 named pairs PASS. Tightest margin is `58/210` (`03b`/`04b`, shared grey hair and dark-brown trim), still separable across all 4 settings (`58` lighter warm yellow-olive vs `210` deeper forest-green and pale ankles). `56/170` (`05b`/`01b`) splits via darker petrol/pine + bold ochre sash vs brighter teal/jade + muted sage trim; `12/124` (`01t`/`02t`) splits at night via warm chocolate + grey hair vs cool charcoal + black hair + pale ankles.
>
> **Decisions (all PASS):**
> - **Cloth:** Clean masks, intact brocade, zero bleed onto skin, hair, gold embroidery, cuffs, shoes, or props; light (`08t`, `04t`) and dark (`02t`, `05b`, `06t`, `07b`) robes hold form across presets/lights.
> - **Hair:** Black (`124`), chestnut (`98`), greying (`191`) match roots/temples cleanly; brows track dark/chestnut and match control on greying; greying reads at 4.5 m in all 4 settings.
> - **Skin:** Subtle `-2` (`98`) to `+1` (`124`/`191`) shift on `a`, clear of eyes/lips/collars.
> - **Wear:** Shin dust (`287`/`06b`) and shoulder fade (`191`/`07b`/`a`) read clearly; elbow/hip rub (`46`/`60`/`210`) is subtle at 4.5 m (faintest Low) yet visible over kept silk.
> - **Gear & removal:** Abacus stays untinted/intact; `08b`/`b` top show clean right-hip book/tally removal on `98` vs `124`.
> - **Stature:** 97–103% legible (`a`, `b` top), soles grounded.
> - **Wet/LOD:** `c` bottom stays dry indoors in rainy noon (Epic/Low); `b` bottom holds silhouette/dye/removal across LOD0–2.
> - **Direction:** Grounded matte dyes and quiet wear fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 46/60=PASS 287/56=PASS 124/289=PASS 287/60=PASS 12/58=PASS 56/60=PASS 60/191=PASS 210/289=PASS 12/98=PASS 58/289=PASS 60/210=PASS 56/170=PASS 58/210=PASS 58/60=PASS 191/289=PASS 42/289=PASS 42/191=PASS 133/287=PASS 12/124=PASS 12/288=PASS 12/46=PASS 124/288=PASS 46/124=PASS 46/288=PASS 12/133=PASS 12/287=PASS 124/133=PASS 98/124=PASS 124/287=PASS 98/133=PASS 98/287=PASS

## R15 · model 23

> **Baseline & scope:** Reviewed `691add990` (clean tree, VERSION 0.3.0) against ART-050, AC-022, tech-spec §10, T-ART-26, DEC-169/176/180, PROC-004, pinned Dark wuxia guide, Looks.json, resident_wardrobe/hair/loads, and tests. Governing constraint: shared face/cut allowed (DEC-176), but all 91 pairs must separate at 4.5 m by day and lamplight across Epic/Low with clean masks, hair/brows, wear, wet/LOD continuity, and Dark wuxia fit. Coverage meets §10 (editor surface scope only; packaged play/crowd spacing separate; no removable load on model 23).
>
> **Changed from first sight:** Control `standing/23` confirms the under-chin gray crescent, chest-strap clip, rear rack attachment, and minor ear/hair overlap are inherited from DEC-180, not regressions. Sheet `b` bottom's 3-way repeat is forced LOD0/1/2 showing seamless continuity; `02t` dark cape holes reflect shadowed mulberry cloth.
>
> **Distinctness (91/91 PASS):** All 91 same-cut pairs separate across Epic/Low noon and night; zero indistinguishable pairs. Tightest night pairs (`207/250` on `01t/07b`, `207/310` on `01t/01b`, `217/309` on `02t/05b`, `23/250` on `04b/07b`) still split via trouser hue/value, cape lightness, and sash contrast. All 10 named pairs (`309/233`, `233/23`, `217/309`, `250/309`, `209/236`, `207/310`, `209/250`, `207/250`, `309/310`, `23/209`) PASS across all four settings.
>
> **Category decisions:**
> - **Cloth (PASS):** Crisp masks (`01`–`07`, `a`, `b`); dyes avoid skin, cap, leather, wood, metal; light (`05b`, `02b`, `04t`) and dark (`05t`, `01b`, `07t`) garments preserve weave/folds under noon and night without clipping or crush.
> - **Hair (FAIL):** Roots match cleanly (`a`, `b` top); chestnut (`206`, `a` mid) and greying (`308`, `a` right, `b` top-right) read clearly up close/rear. However, `308` brows stay warm brown (`a` top-right, `c` top-left), mismatched with silver locks, and front greying at 4.5 m (`03t`, `03b`, `07t`) fades near-invisible in night/Low under the cap. **Remedy:** lift/cool Mode 3 brows (and optionally front temple silver) for model 23 in `resident_hair.py`.
> - **Skin (PASS):** `-1` (`217`, `a` left) reads subtly paler than `+2` (`206`, `308`, `a` mid/right) with intact painted depth and clean eyes/lips.
> - **Wear (PASS):** All modes read credibly: wear 1 dusty shins (`01b`, `03t`, `07t`, `b` top-right), wear 2 sun-faded shoulders (`02b`, `04t`, `06t`/`a`, `06b`), wear 3 rubbed waist/elbows (`01t`, `03b`, `05t`, `07b`).
> - **Gear (PASS) / Removal (NA):** Staff, bell, belt, and rack match `standing/23`, un-dyed; no removable item.
> - **Stature (PASS):** 97–103% scaling (`a`, `b` top, `02t`/`02b`, `07t`/`07b`) keeps grounded soles.
> - **Wet/LOD (PASS):** `c` bottom rainy Epic/Low darkens exposed shoulders naturally; `b` bottom LOD0–2 hold silhouette and dyes cleanly.
> - **Direction (PASS):** Muted matte dyes, work wear, and light response fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Overall: FAIL** (sole objection: `hair` greying brow mismatch on `308`, `a` top-right / `c` top-left).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=FAIL skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 309/233=PASS 233/23=PASS 217/309=PASS 250/309=PASS 209/236=PASS 207/310=PASS 209/250=PASS 207/250=PASS 309/310=PASS 23/209=PASS

## R16 · model 14

> **Baseline & scope:** Checked `691add9902` (clean tree, `VERSION` 0.3.0) against ART-050, AC-022, v0.4.0 tech spec §10, T-ART-26, DEC-169/176/180, PROC-004, character-art guide, `Looks.json`, `garments.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `MurimResidentActor`, and controls (`14.png`, `shuangjin-dark.png`, `field.webp`, `street.webp`). All §10 coverage is present; packaged play and motion remain outside this editor surface check.
>
> **Changed from first sight:** Comparing `14.png` clears the unlit night lantern, brush-goatee graze, pouch-sash overlap, blotchy aged skin, rolled cuffs, and `d` coat-skirt fold streaks (identical on `wear=0` 89 and `wear=3` 225) as inherited on the DEC-180 control. `06t` is control 14; `b`-bottom's matching trio proves clean LOD0–2 continuity; `c`-bottom's matte cloth fits sheltered rain response; `91/225` (`07b`/`07t`) separate clearly on coat/apron value and inverted trim.
>
> **Trousers:** On all 13 variants (`01`–`07`, `b`, `d`), woven trouser legs cleanly take `main` (coat) dye, separating clearly from contrasting `layer` aprons above and untinted shin wraps/shoes below with zero `layer` bleed; `06t` matches `14.png`.
>
> **Distinctness (91 pairs) — FAIL:** 90/91 pairs separate across Epic/Low × noon/night. One pair fails: **50/93 (`03b`/`05t`) at Epic night and Low night**—dark olive and dark teal coats collapse under lamplight, aprons share identical tan, and both keep the pouch, leaving only trim contrast at Low night. Remedy: shift one apron (or lighten one coat) for large-field lamplight separation. Tightest passing pair: `85/218` (`02t`/`02b`) at Low night (green vs dark-charcoal apron and black vs greying hair hold). Required pairs: `85/93`, `14/111`, `14/85`, `14/225`, `91/225`, `14/134` PASS; `50/93` FAIL.
>
> **Category decisions:**
> - **Cloth (PASS):** Clean three-channel masks across light/dark garments in both lights; leather, metal, cuffs, patches, and props stay untinted.
> - **Hair (PASS):** Black (`85`), chestnut (`225`), and greying (`89`) cleanly recolour locks, roots, and brows (`a`, `b`, `c`); greying reads between black and `14`'s white at 4.5 m day/night.
> - **Skin (PASS):** Subtle, visible `-2..+2` weathering (`89`/`85`/`225` in `a`), eyes/lips clean.
> - **Wear (PASS):** Subtle but visible: dusty lower apron/shins (`291` `03t`), clear sun-faded shoulders (`111` `01b`), soft hip-apron rub (`225` in `07t`/`b`/`d`, `108` `04b`; faintest on pale aprons `93`/`91`).
> - **Gear & Removal (PASS/PASS):** Retained cross-belt, ring, lantern, brush, and full pouches intact; `carry=1` (`89` in `b`/`d`, 7 rows) removes pouch/tools cleanly across LODs with seamless cloth beneath.
> - **Stature (PASS):** 97–103% reads cleanly (`05t`/`05b`, `07t`/`07b`) with planted soles.
> - **Wet/LOD (PASS):** Clean LOD0–2 (`b`-bottom), Epic/Low parity, restrained rain response (`c`-bottom).
> - **Direction (PASS):** Muted matte dyes and layering fit Dark wuxia (`shuangjin-dark.png`, `field.webp`, `street.webp`).
>
> **Overall:** FAIL solely on `50/93` night distinctness.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 85/93=PASS 14/111=PASS 50/93=FAIL 14/85=PASS 14/225=PASS 91/225=PASS 14/134=PASS

## R17 · model 24

> **Baseline & changes from first sight:** Checked `691add990` (clean, `0.3.0`) against `DEC-169`/`176`/`180`, `PROC-004`, `ART-050`, `AC-022`, `§10`, `T-ART-26`, pinned `character-art.md`, `Looks.json`, `resident_wardrobe.py`, `resident_hair.py`, `resident_loads.py`, and `MurimResidentLook.cpp`. All §10 cut evidence is present (`wear=1` unassigned; no removable item, `removal=NA`). Control `24` proves the hovering left hand, smooth cap/finial, shared face/pose, and `01b` night slate darkening are inherited (`DEC-180`), and `01b` preserves `24` faithfully. First-sight repeat concern on `b` bottom resolves: forced LOD0/1/2 on `239` hold cleanly without pop.
>
> **Scales vs coats & group distinctness (`PASS`):** Fixed iron scales remain undyed and separate clearly from all coats across Epic/Low × noon/night (`01`, `02`, `a`, `b`, `c`). `213` (`02b`, `a` left) pairs cool scales with the lightest warm clay coat and dark cypress mantle/hem, staying strongly legible day and night. `219` (`02t`, `a` mid, `b` top-left) inverts value—deep teal coat with pale sage mantle/hem—holding green/sage contrast against bronzed scales at night. `239` (`01t`, `a` right, `b` top-right, `c`) wears muted plum/bistre, keeping warm burgundy-brown separation at night against `24`'s (`01b`) cooler charcoal-slate coat and lighter taupe mantle. All 6 same-cut pairs (`239/24`, `24/213`, `239/219`, `239/213`, `24/219`, `213/219`) PASS across all four settings; zero unresolved or other indistinguishable pairs.
>
> **Decisions:**
> - **Cloth (`PASS`):** Clean dyes/masks on coats, layers, trim knots, and hem fray (`01`, `02`, `a`, `b`); scales, leather, neckband, brass, and polearm remain untouched.
> - **Hair (`FAIL`):** `213` black (`a` left) is cohesive; `239` greying beard reads clearly at 4.5 m (`01t`, `c` top-right) and nape (`b` top-right). However, `239` keeps near-black brows and a dark left temple under the brim (`a` right, `c` top-left) against its cool-silver beard—`resident_hair.py` omits model 24 from `shaded` brow silvering and `silverLift`. `219` (`a` mid) also keeps overly dark brows beside warm chestnut temples/beard. *Remedy:* include model 24 in shaded brow/temple silvering (mode 3) and warm the mode 2 brow blend in `resident_hair.py`, then recapture `a` and `c`.
> - **Skin (`PASS`):** Slight `weather` progression `219`(0) → `213`(+1) → `239`(+2) on exposed skin only (`a`), clean eyes/lips.
> - **Wear (`PASS`):** Subtle, not invisible—`239` (`wear=2`) softens upper mantle/sleeves vs deeper skirt (`01t`, `a` right, `b` top-right); `213` (`wear=3`) lightens outer elbow sleeves vs skirt (`02b`, `a` left) relative to `219` (`wear=0`), though fixed scales occlude waist rub.
> - **Gear (`PASS`), Removal (`NA`):** Retained lamellar, leather, polearm, and grip match `24`.
> - **Stature (`PASS`):** Clear `219`(97%) < `24`(100%) < `213`(101%) < `239`(103%) (`a`, `b` top), soles grounded.
> - **Wet/LOD (`PASS`):** `b` bottom LOD0/1/2 holds; `c` bottom rainy Epic/Low shows natural damp darkening and sky sheen without plastic gloss.
> - **Direction (`PASS`):** Muted matte dyes, dark-red trim, and damp/night restraint fit `shuangjin-dark`, `street`, and `field`.
>
> **Overall:** `FAIL` (solely for `hair` brow/temple mismatch on `239`/`219`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=FAIL skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 239/24=PASS 24/213=PASS 239/219=PASS 239/213=PASS 24/219=PASS 213/219=PASS

## R18 · model 02

> **Cut 02 (Pilot) · Rev `691add990` vs control `standing/02` (`684373f6e`)**
> Governing: `DEC-169`, `DEC-176`, `DEC-180`, `ART-050`, `AC-022`, `v0.4.0-technical-spec §10`, `T-ART-26`, `PROC-004`, pinned `character-art.md`, `shuangjin-dark`, `field`, `street`. Coverage is complete (no unavailable evidence; `wear 1` is unassigned on cut 02).
>
> **Cape, under-garments, and `2` vs `231`:** The fixed reed cape, hat, shoulder coil, and sandals remain undyed across `01`, `02`, `a`–`d`, matching `standing/02` with zero regression on `01b` (`2`). Below the cape, smock, sash, and rolled trousers carry clear player-lens separation across Epic/Low noon and night: `01t` (`231`, reed smock, pale fog trousers, clove sash) directly inverts `01b` (`2`, dark slate smock, dark olive trousers, russet sash) in value and warmth, reinforced by `231`’s pale greying hair at all four settings.
>
> **Group distinctness — PASS (0 unresolved pairs across Epic/Low noon and night):**
> - `87/45` (`02b`/`02t`) **PASS**: madder/stone/ink (97%) vs hemlock/fawn/smoke (102%), distinct in hue, trouser lightness, and height under both lights.
> - `231/45` (`01t`/`02t`) **PASS**: light olive/fog/greying vs dark green/fawn/black; fid removed vs kept (`b` top, `d`).
> - `2/45` (`01b`/`02t`) **PASS**: dark slate/dark olive trousers vs deep green/bright tan trousers (trouser value separates cleanly at night).
> - `231/87` (`01t`/`02b`) **PASS**: olive/pale-grey/greying vs madder/stone/chestnut across all settings.
> - `2/231` (`01b`/`01t`) **PASS**: opposite smock/trouser lightness plus greying hair at player lens.
> - `2/87` (`01b`/`02b`) **PASS**: cool dark slate/dark olive vs warm madder/medium stone, clear even at Low night.
> No other indistinguishable pairs.
>
> **Decisions:**
> - **Dyes/masks (`cloth`) — PASS:** Clean panel isolation (`01`, `02`, `d`); matte folds hold on both dark (`45`, `2`) and light (`231`, `45` trousers) cloth day and night; zero bleed onto skin, straw, rope, or gear.
> - **Hair (`hair`) — PASS:** Black (`45`), chestnut (`87`), and greying (`231`) read clearly in `a`; `231`’s greying reads unmistakably at player distance (`01t`, `b` top right, `c` bottom) with clean roots/nape. Brows stay natural and clean (`231`’s remain fairly dark under brim shade, subtly softer than `45`).
> - **Skin (`skin`) — PASS:** Slight progressive warming on `+1` (`87`) and `+2` (`45`, `231`) vs `standing/02` (`a` top), preserving painted depth, eyes, and lips.
> - **Wear (`wear`) — PASS:** `wear 1` unassigned. Subtle rather than invisible: under matched lighting in `d` and Epic noon (`02t`, `b` top right), `45` (`wear 2`) shows a faint pale sun-wash on the lower front lap, while `231` (`wear 3`) shows subtle hip rub directly below the sash (cape occludes shoulders/elbows; recedes at Low/night).
> - **Gear (`gear`) — PASS:** Hat, reed cape, coil, sandals, and `45`’s fid/strap stay intact (`01`, `02`, `b`, `d`).
> - **Removal (`removal`) — PASS:** Matched rear (`b` top) and side (`d`) confirm `231` cleanly omits the fid and leather strap with no remnant, shadow, or torn cloth while keeping the coil.
> - **Stature (`stature`) — PASS:** Visible step `87` (97%) < `2`/`231` (100%) < `45` (102%) against the net frame (`01`, `02`), mortar (`b`), and framing (`a`, `d`), with grounded soles.
> - **Wet/LOD (`wetLod`) — PASS:** `b` bottom (`231` LOD0/1/2) holds silhouette, dyes, and cape cleanly with no pop. `c` bottom (rain Epic/Low) adds cool sky sheen on the upper straw cape while keeping sheltered cloth matte; `c` top matches control night shading.
> - **Direction (`direction`) — PASS:** Muted matte dyes, working silhouette, and grounded contrast align with `shuangjin-dark`, `field`, and `street`.
>
> **Changed from first sight:** `b` bottom’s apparent 3× repeat resolved as clean LOD0/1/2 continuity; `01b` is the control (`standing/02`), completing `§10` coverage; chinstrap pinhole, eye asymmetry, straw-through-rope overlap, splayed hands, brim-shadow face darkening, and warm night lamp cast all appear identically on `standing/02` (inherited `DEC-180` traits, not variant faults); `c` bottom’s dry-reading lower cloth appropriately avoids uniform wet gloss. **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 87/45=PASS 231/45=PASS 2/45=PASS 231/87=PASS 2/231=PASS 2/87=PASS

## R19 · model 04

> **Basis:** Model 04 (Runner) at `691add990` (clean tree, `VERSION` 0.3.0; 14 `Looks.json` rows, matching `game.json` stamps, 52 tests passing). Governed by ART-050, AC-022, §10, T-ART-26, DEC-169, DEC-176 (shared face/cut allowed), DEC-180, and PROC-004. §10 editor coverage is complete (01–07, a–d, control `04`, `shuangjin-dark`, `field`, `street`); packaged play lies outside this surface pass.
>
> **Changed from first sight:** Control `04` proves the stepped hairline, hairpin, hip bulge, floating cowl hem, molded rear-skirt shading, and shared face/boots are inherited. `b` bottom shows forced LOD0–2 on 104 (not duplicates); `d` isolates intended knife removal (post only clips the opposite edge); 185's tan upper sleeve is masked cloth; 104's pale rain face is `weather=-2`.
>
> **Distinctness (91 pairs — PASS):** Zero unresolved of 91 same-cut pairs across Epic/Low noon and night; 4 (01t) matches control `04`. All 10 named checks PASS: 34/259, 33/65, 34/33, 65/261, 4/261, 33/260, 65/260, 65/259 separate by inverted cowl/skirt/trouser values and hues; 262/224 by indigo/greying hair vs khaki/black; 120/224 by chestnut/olive/brown vs dark-cowl/ochre/espresso. Closest Low-night neighbors (104/120 on 01b/06t; 260/185 on 05b/06b) remain distinguishable by brightness, chroma, and hair.
>
> **Checks:**
> - **Cloth (PASS):** Clean main/layer/trim masks without skin/hair/leather/metal bleed (01–07, a, b, d); light (65, 34, 104, 259) and dark (262, 224, 260, 77) garments stay matte under both lights.
> - **Hair (PASS):** Black (104), chestnut (185), and greying (258) match roots and brows cleanly (a); greying (262, 258) stays readable at 4.5 m in Epic/Low noon/night (02t, 07t).
> - **Skin (PASS):** Subtle `-2` (104) to `+2` (185) shift preserves painted facial depth without stain (a, 01–07).
> - **Wear (PASS):** Wear 1 dust is subtle above tall boots yet visible on cool trouser cuffs (258 in 07t/b, 65 in 02b); wear 2 sun-faded shoulders read clearly (224 vs 262, 77, 259 vs 260); wear 3 hip/elbow rub reads clearly (261 in 05t).
> - **Gear / Removal (PASS / PASS):** Retained dispatch, belt, and full knife hold cleanly (a, b, d); light 104 removes knife, hangers, and shadow cleanly without stubs or holes (b, d).
> - **Stature (PASS):** Uniform 97–103% scaling reads cleanly against sail/wall seams with grounded soles (01–07, a, b).
> - **Wet & LOD (PASS):** Forced LOD0–2 on 104 hold without pop or drift (b); rain darkens exposed cloth naturally on Epic/Low without uniform gloss (c).
> - **Dark wuxia (PASS):** Grounded matte dyes and restrained wear fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 34/259=PASS 262/224=PASS 33/65=PASS 34/33=PASS 65/261=PASS 4/261=PASS 120/224=PASS 33/260=PASS 65/260=PASS 65/259=PASS

## R20 · model 15

> **Baseline & changes from first sight.** Reviewed model 15 at `691add99` (clean tree, `VERSION 0.3.0`) under `DEC-169/176/180`, `PROC-004`, `ART-050`, `AC-022`, `§10`, and `T-ART-26`, tracing `Looks.json`, wardrobe/hair/load shaders, masks, `r15.py`, and runtime callers. Control `15` resolves four unaided flags: the right-earlobe dot is an inherited stud; the tucked left arm, gaunt neck, chunky hairline, and tassel are inherited; `b` bottom is forced LOD0–2; and `97`'s dark hem is `wear=1` dust. Conversely, `97`'s reddish right inner-collar smudge (`a` left, `c` top-left) is confirmed as an introduced mask gap showing original maroon shirt paint. Unavailable evidence: no close/rear diagnostic view of `wear=3` (`296`, `132`) per `§10`, no wet control on `15`, and editor stills exclude packaged crowd play.
>
> **Group distinctness (`FAIL`).** Across all 91 same-cut pairs in all four settings (`01`–`07`), 90 separate cleanly at 4.5 m. One pair fails: **`70/200`** (`04t`/`07t`) converges under 2850 K night light—plum and russet coats merge into dark brown with tan sashes, dark green skirts, and dark hair (tight at Epic night, unresolved at Low night). The other 10 requested pairs (`204/70`, `293/122`, `97/70`, `122/294`, `82/294`, `293/296`, `132/296`, `97/132`, `97/204`, `139/200`) pass in all four settings; no other pair is indistinguishable.
>
> **Criteria & remedies.**
> - **Cloth (`FAIL`):** Dyes keep weave/folds and spare skin/gear across light/dark coats, but `97` shows undyed maroon bleed on the wearer's right inner collar (`a` left, `c` top-left) and `70`'s skirt (`04t`) crushes near black at Low night. Fix: extend model 15's `shirt` mask; separate `70`/`200` night values.
> - **Hair (`PASS`):** Black (`97`), chestnut (`82`), greying (`122`) keep strand depth, clean roots/brows (`a`, `b`), and readable 4.5 m greying day/night (`01t`, `02b`, `03t`, `05b`).
> - **Skin (`PASS`):** Subtle `-1`..`+2` weathering (`122`/`15`/`97`/`82`, `a`) preserves face depth and clean eyes/lips.
> - **Wear (`BLOCKED`):** Dust (`97`, `03b`/`b`) reads clearly and sun-fade (`82` `a`, `204` `04b`) subtly; rubbed waist/elbows (`296` `03t`, `132` `06b`) are near-invisible at 4.5 m (occluded by staff/tassels/pose) with no close/rear capture. Fix: capture `296`/`132` closely and boost rub if invisible.
> - **Gear (`PASS`) / Removal (`NA`):** Staff, tassels, bracers, patch, wraps, and shoes stay undyed and grounded; no removable load exists.
> - **Stature (`PASS`):** 97%–103% scaling (`a`, `b`, `01`–`07`) stays grounded.
> - **Wet/LOD (`FAIL`):** LOD0–2 (`b`) holds cleanly, but rainy Epic (`c` bottom-left) washes `97`'s skin chalky-pale versus rainy Low (`c` bottom-right) and dry noon without wet cloth darkening. Fix: restrain wet Epic skin specular and verify cloth darkening.
> - **Direction (`PASS`):** All 13 variants match `shuangjin-dark`, `street`, and `field` matte wuxia restraint.
>
> RESULT overall=FAIL distinct=FAIL cloth=FAIL hair=PASS skin=PASS wear=BLOCKED gear=PASS removal=NA stature=PASS wetLod=FAIL direction=PASS
> PAIRS 204/70=PASS 293/122=PASS 97/70=PASS 122/294=PASS 82/294=PASS 293/296=PASS 132/296=PASS 70/200=FAIL 97/132=PASS 97/204=PASS 139/200=PASS

## R21 · model 18

> **Model 18 (Weaver) · Independent Art Review (`691add990`)**
>
> **Baseline & governance.** Verified `691add990` against `18` (`684373f6e`), `shuangjin-dark`, `field`, `street`, ART-050, AC-022, v0.4.0 technical spec §10, T-ART-26, DEC-169/176, PROC-004, and pinned `character-art.md`. Wardrobe parent stamps match `game.json`, and offline look/wardrobe/load tests pass. All §10 views are present; editor stills verify appearance only (motion and crowd spacing stay separate).
>
> **Changed from first sight.** `03t` is original `18` (explaining its contrasting tan apron on slate-blue); `b` bottom's three identical-looking panels are forced LOD0–2 on `197` (confirming clean LOD stability); height shifts in `a`, `b`, `d` reflect intended 97–103% scaling (`160`/`201` 97% vs `197` 101%), not a chestnut-only scale bug.
>
> **Targeted checks.**
> - *Collar (`201`, `197`, `160` in `a` vs `18`)*: Reserved ash collar stays undyed with crisp jacket borders; the dark notched flecking along the viewer-left inner lapel edge is inherited directly from `18`.
> - *`160` upper armhole (`a`, `b`, `d`)*: Seam thread and folds match the dark-brown jacket cleanly with no original-plum bleed or pinch.
> - *`160` brows/temples (`a`, `d`)*: Silver-grey temple strands blend seamlessly into matched roots; brows lift to cool grey clear of lids (viewer-right arch reads slightly lighter/softer than viewer-left up close, natural at player lens).
>
> **Distinctness (91 pairs): PASS.** All 91 same-cut pairs across `01t`–`07b` read apart in Epic/Low noon and night, with zero unresolved or other indistinguishable pairs. All eight named pairs **PASS** across all four settings (`197/160`, `179/304`, `18/160`, `18/153`, `144/189`, `112/197`, `160/184`, `144/197`); tightest at Low night are `144/189` (`04t`/`07t`, separated by green vs plum jacket) and `179/304` (`01t`/`03b`, separated by brown vs terracotta jacket, skirt value, and pouch).
>
> **Category verdicts.**
> - *Cloth (PASS)*: Masks protect ash collar, apron darn, and skin; light cloth (`179`, `197`, `153`) stays matte without blowout; dark cloth (`144`, `189`, `160`, `112`) holds noon pleats and night silhouette/hem separation matching `18`.
> - *Hair (PASS)*: Black (`201`), chestnut (`197`), and greying (`160`) match roots/brows; greying (`179`, `205`, `18`, `304`, `160`) stays legible at player distance across both presets and lights.
> - *Skin (PASS)*: Subtle weathering progression from `201` (-1) to `160` (+1) and `197` (+2) (`a`, `c`, `d`) keeps painted depth and clean eyes/lips.
> - *Wear (PASS)*: Wear 2 faded shoulders (`197` `b`/`d`/`05t`, `174` `05b`, `184` `07b`) and wear 3 rubbed elbows/hips (`160` `a`/`d`/`04b`, `144` `04t`, `205` `02t`, `179` `01t`) read subtly; wear 1 dusty shins (`304` `03b`) is faintest against ochre-brown cloth and fades at night, yet stays subtly visible in noon vs `174`.
> - *Gear & Removal (PASS / PASS)*: Shuttle, thread (inherited grip), shoes, pins, and full-load mending kit stay undyed; light load (`197` `b`/`d` and six others) cleanly removes pouch and belt loop with no stub or shadow ghost.
> - *Stature (PASS)*: 97–103% remains sole-grounded (`01`–`07`, `a`, `b`, `d`; slight bun-top crop on `197` in `d` is fixed-camera framing).
> - *Wet/LOD (PASS)*: `197` forced LOD0–2 (`b`) show zero pop; rainy noon Epic/Low (`c`) dampen matte cloth credibly.
> - *Direction (PASS)*: Muted mineral/plant dyes, matte weave, and restrained wear fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 197/160=PASS 179/304=PASS 18/160=PASS 18/153=PASS 144/189=PASS 112/197=PASS 160/184=PASS 144/197=PASS

## R22 · model 01

> **Scope & baseline:** Model 01 at `691add990` (clean tree, `VERSION 0.3.0`) judged under ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004, and `character-art.md`. §10 editor coverage is complete (`01t`–`08t`, `a`, `b`, `c`, `control 01`, `shuangjin-dark`, `field`, `street`); packaged play, crowd spacing, and wear-1 close-ups are absent.
>
> **Changed from first sight:** `control 01` confirms the hand-on-rope pose, crate seating, cheek/eye shading, right pillar, and shared cut are inherited/approved (DEC-176/180). `b-bottom` is forced LOD0–2 on 173 (clean continuity), `c-bottom` wet cloth darkens properly while staying matte, and `08t` (1) matches `control 01`.
>
> **44 noon dye & layers (`04b`):** At Epic/Low noon, 44's light sage jacket (`main`) separates cleanly from darker slate-olive trousers (`layer`), pale stone-grey sash/cuffs (`trim`), and undyed collar/patch, framing the hands with zero bleed; at night, bright cream cuffs/sash keep layers distinct as the jacket warms olive.
>
> **Group distinctness (105 pairs) — FAIL:** All 21 named pairs (`1/44`, `88/59`, `1/72`, `44/154`, `152/252`, `44/173`, `152/159`, `55/72`, `1/251`, `44/72`, `44/55`, `72/173`, `72/154`, `55/173`, `55/154`, `154/173`, `59/159`, `59/152`, `59/125`, `125/159`, `125/152`) PASS across all four settings (`44/173` and `1/88` are tightest at Low night yet remain separable). **Unresolved pair: `59/147` (`01b`/`07b`, Low night; tight Epic night)**—shared warm tan trousers and pale grey-cream trim leave 147's dusk-purple jacket collapsing under 2850 K lamps into dark grey-brown near 59's rust. Remedy: darken 147's trousers/trim or shift its jacket value.
>
> **Checks:**
> - **Cloth (PASS):** Clean 3-zone masks (`01t`–`07b`), protected skin/leather/rope/collar/patch; light (`125`, `44`, `252`) and dark (`88`, `173`, `152`) garments hold weave/folds across all four settings.
> - **Hair (PASS):** Black (`88`), chestnut (`35`), greying (`173`) read cleanly on temple roots (`a-top`) and nape (`b-top`) with subtle brow shift; front 4.5 m greying (`01b`, `03t`, `06b`) is concealed by the approved headcloth and muted in `c-top` night, while nape grey reads at street distance.
> - **Skin (PASS):** Subtle `-1` (`88`) to `+2` (`35`, `173`) tanning (`a-top` vs `control 01`) preserves facial depth and eyes.
> - **Wear (FAIL):** Wear 2 (`06t`, `06b`, `a-bottom`, `b-top`) and wear 3 (`02t`–`04b`, `a-bottom`) read naturally; **wear 1 (`05t`/251, `05b`/72, `07b`/147) is invisible** as warm brown dust merges into warm brown/tan trousers above undyed wraps. Remedy: add lighter/cooler silt contrast on lower trousers/hem or pair wear 1 with darker/cooler trousers.
> - **Gear (PASS) / Removal (NA):** Retained crate, yoke, rope, wraps, and sandals match `control 01`; no removable item.
> - **Stature (PASS):** 97%–103% scaling reads cleanly (`a`, `b-top`, `01`–`08`) with planted soles.
> - **Wet/LOD (PASS):** `b-bottom` (173 LOD0–2) holds form/dye; `c-bottom` (173 rain Epic/Low) darkens matte cloth with soft leather sky sheen.
> - **Direction (PASS):** Muted matte palettes and cuff boundaries fit `shuangjin-dark`, `field`, and `street` (R2-vs-PBZ gap non-blocking for passers-by).
>
> **Overall: FAIL** (`59/147` night collapse on `01b`/`07b`; invisible wear 1 on `05t`/`05b`/`07b`).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 1/44=PASS 88/59=PASS 1/72=PASS 44/154=PASS 152/252=PASS 44/173=PASS 152/159=PASS 55/72=PASS 1/251=PASS 44/72=PASS 44/55=PASS 72/173=PASS 72/154=PASS 55/173=PASS 55/154=PASS 154/173=PASS 59/159=PASS 59/152=PASS 59/125=PASS 125/159=PASS 125/152=PASS

## R23 · model 07

> **Baseline & constraints.** Reviewed at `691add990` (clean worktree, `VERSION` `0.3.0`, `game.json` reopened, 4/4 wardrobe shader stamps matched, 52/52 look/wardrobe tests pass; 14 model-07 rows in `Looks.json`). Governed by DEC-169, DEC-176, DEC-180, ART-050, AC-022, Tech Spec §10, T-ART-26, and PROC-004. §10 coverage is complete; limits are editor-only stills (no packaged play/crowds) and indoor sheltered rain (`c` proves dry shelter, not open-sky wetting).
>
> **Changes from first sight.** Control `07` proves the stiff pose, blue hands/skein, single-shoulder yoke rope, cap-brim seam, and youthful face with greying hair are inherited or allowed (DEC-176). `05t` (7) matches `07` without regression. `b` bottom's matching frames are forced LOD0–2 on 38, proving continuity rather than duplicate captures.
>
> **Group distinctness (91 pairs): FAIL.** 87/91 pass across Epic/Low noon/night; 4 fail under lamplight (no other indistinguishable pairs):
> - `270/273` (`03b`/`07t`), Epic/Low night (tight Low noon): both olive-green dress, dark apron/trousers, dark brown-maroon trim.
> - `38/273` (`05b`/`07t`), Epic/Low night: 38's slate-blue shifts sage-olive matching 273 over dark apron/trousers.
> - `38/270` (`05b`/`03b`), Epic/Low night: warm-shifted 38 collides with 270's spruce over matching dark brown apron/trousers and chestnut hair.
> - `227/272` (`04t`/`02t`), Low night (tight Epic night): 227's plum darkens brown and 272's fog warms beige on matching short grey-haired figures.
> PASS pairs: `273/227`, `202/273`, `171/273`, `7/164`, `164/202`, `38/202`, `38/164`, `7/227`, `227/247`, `180/227`, `7/272`, `7/247`, `7/180`, `38/271`.
> **Remedies:** Separate main/layer values at 2850 K—lighten `273` (`07t`) apron or shift `270`/`273` dress hue/value; raise `38` (`05b`) apron contrast against `270`/`273`; shift `227` (`04t`) main lighter/warmer or separate `227`/`272` apron values.
>
> **Criteria.**
> - **Cloth (PASS):** Clean masks (`01`–`07`, `a`–`d`), zero bleed to skin/hair/cap/rope/wood/skeins; light (`227`/`272`/`171`/`43`) and dark (`7`/`162`/`164`/`180`/`271`/`273`) fabrics hold weave in both lights.
> - **Hair (PASS):** Black (`247`), chestnut (`38`), greying (`272`/`227`/`171`) read clearly close up and at 4.5 m across all settings; roots, nape, and darker brows match (`a`, `c`, `d`).
> - **Skin (PASS):** Weathering `-1`..`+2` (`a`: `247`/`272`/`38`) shifts warmth subtly without flattening depth or tinting eyes/lips.
> - **Wear (PASS):** Wear 1 dust reads clearly on hems/aprons (`03b`, `07t`); wear 2 shoulder fade is subtle but visible (`a`/`b`/`d` 38, `01t`/`07b`); wear 3 elbow rub is subtle (`a`/`d` 272, `02t`/`02b`) while waist rub is mostly hidden by sash/apron.
> - **Gear & Removal (PASS):** Yoke, skeins, sling, and held skein hold cleanly (`b`, `d`); `38` omits paddles and lashing cleanly across shadow and LOD0–2 (`b`, `d`).
> - **Stature (PASS):** 97–103% reads naturally (`a`, `b`, `d`, `01`–`07`) with grounded soles.
> - **Wet/LOD (PASS):** Sheltered rainy noon (`c`) stays dry on Epic/Low; LOD0–2 (`b`) hold form, dyes, and omission cleanly.
> - **Direction (PASS):** Matte earthy dyes and wear fit `shuangjin-dark`, `street`, and `field`.
> **Overall:** FAIL (`distinct` night collisions block AC-022).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 273/227=PASS 270/273=FAIL 202/273=PASS 171/273=PASS 7/164=PASS 164/202=PASS 38/270=FAIL 38/273=FAIL 38/202=PASS 38/164=PASS 7/227=PASS 227/272=FAIL 227/247=PASS 180/227=PASS 7/272=PASS 7/247=PASS 7/180=PASS 38/271=PASS

## R24 · model 08

> **Repo & baseline:** Verified `691add990` (clean tree, `VERSION` `0.3.0`, 22/22 wardrobe/load/capture tests pass, `game.json` parent hashes match `Body`/`Tile`/`Lock`/`Card`, 14 model-08 rows in `Looks.json`, all `carry=0`). Governed by DEC-169, DEC-176, DEC-180, ART-050, AC-022, §10, T-ART-26, and PROC-004. Editor surface scope only (packaged motion/crowds outside slice); model 08 stands sheltered indoors so rainy noon (`c`) checks overcast shelter response rather than open-sky soaking (within §10 coverage; nothing blocks).
>
> **Changed from first sight:** Control `08` confirms the soft beard edges, skin sheen, chopstick grip, strap contact, and shared mesh/pose are inherited DEC-180 traits; `04t` (`8`) matches `08` identically. The right-shoulder rim is stall parallax tracking 97–103% heights. `b` bottom is forced LOD0–2 on `230` (clean continuity, not a fault), and the smaller right panels are Low-preset frames.
>
> **Distinctness (91 pairs) — PASS:** All 91 same-cut pairs separate across Epic/Low noon and night; zero unresolved or other indistinguishable pairs. All 14 named pairs PASS (`211/99`, `8/51`, `86/117`, `96/274`, `8/99`, `63/211`, `81/274`, `81/96`, `113/230`, `86/113`, `86/230`, `51/99`, `27/187`, `63/96`). Warm lamplight narrows cool hues, making `51/99` (`07t`/`02t`) and `27/187` (`01b`/`05t`) the tightest night pairs, yet brighter camel-vs-khaki aprons (`51/99`) and light ochre/green-sash vs darker taupe/russet-sash (`27/187`) remain readable at 4.5 m on Epic and Low.
>
> **Category verdicts:**
> - **Cloth (PASS):** Clean tunic/layer/trim masks across `01t`–`07b`, `a`–`c`; zero bleed onto skin, cap, towel, straps, carrier, or shoes; light (`04t`, `02t`, `05b`, `07b`) and dark (`02b`, `06b`, `07t`) cloths keep weave without blowout or crush.
> - **Hair (PASS):** Black (`230`), chestnut (`99`), greying (`187`) match across cards, roots, brows, beard, nape (`a`–`c`); front greying at 4.5 m is subtle under the cap like control `08`, unmistakable up close/rear.
> - **Skin (PASS):** `99` (`+2`) reads deeper/warmer than `230` (`0`) and `187` (`-1`) on face/hands (`a`); eyes, lips, painted depth intact.
> - **Wear (PASS):** Wear 1 dusty lower apron/shins (`03t`), wear 2 sun-faded shoulders (`02b`), wear 3 waist/elbow rub (`01b`, `02t`, `05t`, `05b`, `07t`, `a`, `b`) all read (`05b` slightly chalky on blue, still natural).
> - **Gear (PASS) / Removal (NA):** Retained steamer, ropes, towel, chopsticks match `08`; no removable item.
> - **Stature (PASS):** 97–103% heights read naturally (`a`, `b`, `01t`–`07b`) with grounded soles.
> - **Wet/LOD (PASS):** `b` bottom holds silhouette/dyes across LOD0–2; `c` bottom holds matte sheltered shading in Epic/Low rain.
> - **Direction (PASS):** Matte earthy palettes and wear fit `shuangjin-dark`, `field`, `street`.
>
> **Overall:** PASS for cut 08.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 211/99=PASS 8/51=PASS 86/117=PASS 96/274=PASS 8/99=PASS 63/211=PASS 81/274=PASS 81/96=PASS 113/230=PASS 86/113=PASS 86/230=PASS 51/99=PASS 27/187=PASS 63/96=PASS
