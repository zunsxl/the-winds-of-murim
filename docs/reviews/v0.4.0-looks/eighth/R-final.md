# Art Reviewer · comparisons

[Study](README.md) · [Reading key](capture.json) · [Receipt hashes](notes.json)

Each entry quotes an independent session. Local file links and checkout prefixes are omitted. Model numbers are supplied for the record.

## R01 · model 22

> **Model 22 (Attendant) — `c136feef3` (clean, `VERSION` 0.3.0)**
>
> **Authority & coverage:** DEC-169 (`character-art`, `shuangjin-dark`), DEC-176, DEC-180, PROC-004, ART-050, AC-022, §10, T-ART-26. All §10 views are present (shrine roof keeps `c` bottom sheltered/dry per F-02; open-sky wetting is untested). Control `02t` matches `22.png` across all four settings.
>
> **Crown, hairline & upper layers:** Bronze crown/hairpin stay undyed with crisp sheen (`a`, `c`, `22.png`; `a` col3 clips the crown top slightly at 103%, matching tight `22.png` framing). Hairlines/roots recolor cleanly on `248` (black) and `243` (chestnut) without silver halos; `242` (greying) keeps crisp salt-and-pepper strands. Upper layers (`a`, `c`, `01`, `02`) cleanly separate matte robes, shirts/linings, and collars/sashes/bands without bleed.
>
> **Distinctness (PASS):** All 6 same-cut pairs (`22/248`, `22/243`, `243/242`, `243/248`, `22/242`, `248/242`) **PASS** at 4.5 m across Epic/Low noon and night (`01`, `02`); zero unresolved or other indistinguishable pairs, and no remaining unlisted combinations exist on scarce model 22. At night (`01b`/`02b` cols 2, 4), `242` shifts toward dark slate-teal yet separates clearly from `248`'s warmer olive via robe tone, opposite trim brightness (pearl vs ash), hem, hair, and height.
>
> **Decisions:**
> - **Cloth (PASS):** Light (`02t`) and dark (`01t`/`01b`/`02b`) robes keep matte folds and clean masks under both lights (`a`, `c`, `d`).
> - **Hair (PASS):** Modes 1–3 hold strand depth and clean roots (`a`, `c`); greying (`242`) reads clearly at 4.5 m in all settings (`02b`). Dark brows on `242` are inherited from `22.png`.
> - **Skin (PASS):** `+1` (`248`/`243`) vs `-1` (`242`) subtly shifts warmth (`a`) while preserving painted depth and clear eyes/lips.
> - **Wear (FAIL):** `248` (`wear=2`) sun-fades shoulders/sleeves naturally (`01b`, `a` col1); `242` (`wear=0`) stays kept; `wear=3` unassigned. On `243` (`01t` all cols, `b` bottom, `d` right), `wear=1` climbs toward mid-thigh and over-brightens the wine skirt into a pale-tan ombré above a darker hem ring instead of localized hem dust. **Remedy:** clamp model 22 `Wear==1` lower (~25–50 cm) and scale dust luminance to robe tone in `resident_wardrobe.py`.
> - **Gear (PASS) / Removal (PASS):** Crown, bell/cord, and full-load case stay intact; `243` cleanly omits incense case, sticks, cap, and loop in matched side (`d`) and rear (`b` top) views.
> - **Stature (PASS):** 97/100/103% shifts cleanly (`a`, `01`, `02`) with planted soles.
> - **Wet/LOD (PASS):** `243` matches `22`'s sheltered rainy-noon shading on Epic/Low (`c` bottom) and seamless LOD0/1/2 (`b` bottom).
> - **Direction (PASS):** Matte dyes, subdued bronze, and calm bearing fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Changed from first sight:** `242` dark brows and dim backlit rears (`b` top) are inherited from `22.png`; stature, `243` removal, `b` bottom LODs, and `c` bottom rain controls pass; `248/242` night clears on full comparison; `243`'s "tan fade" is confirmed a `wear=1` **FAIL**, giving **overall FAIL**.
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 22/248=PASS 22/243=PASS 243/242=PASS 243/248=PASS 22/242=PASS 248/242=PASS

## R02 · model 11

> **Baseline & scope:** Clean checkout `c136feef3` (`VERSION` 0.3.0); governed by `DEC-169`/`176`, `ART-050`, `AC-022`, tech spec §10, `T-ART-26`, `PROC-004`, and `character-art.md`. Controls: `standing/11`, `shuangjin-dark`, `field`, `street`. Editor stills only (packaged play, motion, and crowd spacing are unavailable and outside §10 surface scope). Model 11 has no removable item.
>
> **Coat halves, belt seam & 234:** Unlike unified slate `11` (`01b`), mapping bodice to `main` and skirt panels to `layer` splits one padded coat into two dyed halves (`01`–`07`, `b` top), exposing a sharp horizontal color splice beneath the belt/cord (`01t`, `03b`, `04t`, `06b`, `b` top). At noon (`03b` Epic/Low, `a` center), `234`’s chalky pale-grey skirt nears paving value against bright teal, breaking Dark wuxia.
>
> **Distinctness (91 pairs) — FAIL:** 83/91 pass across all four settings; all 52 unlisted pairs PASS. Eight pairs FAIL at 4.5 m: `11/92` (`01b`/`07t`, charcoal-brown Epic/Low night), `241/286` (`02b`/`03t`, maroon-brown Epic/Low night, close Low noon), `47/76` (`04t`/`05t`, warm tan Epic/Low night), `143/161` (`06b`/`06t`, muddy olive-brown Low noon, Epic/Low night), `216/285` (`04b`/`01t`, dark pine torso/blotched skirt Epic/Low night), `237/285` (`05b`/`01t`, dark olive Low noon/night), `216/237` (`04b`/`05b`, dark pine/olive Epic/Low night, close Low noon), and `156/237` (`07b`/`05b`, matched light-top/dark-skirt olive Epic/Low night).
>
> **Decisions & remedies:**
> - **Cloth (FAIL):** Masks protect gear/skin/collar, but coat split/belt seam, pale `234`, and night blue-to-green/charcoal shifts (`02t`, `07t`) fail. *Remedy:* keep coat halves tonal, darken `234` skirt, widen night dye separation.
> - **Hair (FAIL):** Temples (`a`) and nape (`b` top-left `161`) shift cleanly, but brows stay near-black on `234`/`161` (`a`) and greying vanishes from front at 4.5 m (`01t`, `05t`, `06t`). *Remedy:* tint model-11 brows and lift temple silver.
> - **Skin (PASS):** `-1` (`234`) vs `+2` (`216`, `161`) reads subtly (`a`, `c`), preserving painted depth.
> - **Wear (FAIL):** Wear 3 stains cool teal `216` muddy-brown/bleached (`04b`, `b` top-right, `c` bottom); Wear 1 dust barely reads on olive hems (`01t`, `07b`); Wear 2 is mild (`05t`, `05b`, `06t`). *Remedy:* neutralise Wear 3 on cool cloth; boost Wear 1 contrast.
> - **Gear (PASS) / Removal (NA):** Retained yoke, plates, cap, belt, token, saber, and boots stay intact.
> - **Stature (PASS):** 97–103% scales cleanly (`a`, `b`, `c`) with planted soles.
> - **Wet/LOD (PASS):** Forced LOD0–2 (`b` bottom) hold form/dye; `216` rain response matches `11` on Epic/Low (`c` bottom).
> - **Direction (FAIL):** Split coats, chalky `234`, and stain-like Wear 3 break Dark wuxia.
>
> **Changed from first sight:** `standing/11` confirms nostril smudge, cap sheen, mantle tips, stiff hands, and scabbard hang are inherited (DEC-180); `b` bottom is steady LOD0–2 rather than duplicates; heights match 97–103% (not R1>R2); `216`’s blotch is Wear 3. **Overall: FAIL.**
>
> RESULT overall=FAIL distinct=FAIL cloth=FAIL hair=FAIL skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=FAIL
> PAIRS 216/76=PASS 156/143=PASS 76/241=PASS 76/234=PASS 156/285=PASS 47/161=PASS 11/143=PASS 47/216=PASS 47/234=PASS 47/286=PASS 76/237=PASS 161/237=PASS 216/234=PASS 216/286=PASS 234/286=PASS 161/285=PASS 143/237=PASS 11/92=FAIL 11/234=PASS 11/237=PASS 47/92=PASS 76/161=PASS 92/143=PASS 92/216=PASS 92/234=PASS 92/286=PASS 143/234=PASS 11/49=PASS 49/92=PASS 241/286=FAIL 47/76=FAIL 47/143=PASS 76/143=PASS 143/161=FAIL 216/285=FAIL 237/285=FAIL 216/237=FAIL 156/216=PASS 156/237=FAIL

## R03 · model 10

> **Baseline & scope (`c136feef3`, `VERSION` 0.3.0)**
> Governed by `ART-050`, `AC-022`, `§10`, `T-ART-26`, `DEC-169/176/180`, `PROC-004`, `F-02`. Unavailable/out-of-scope evidence: editor surface captures only (not packaged play); viewport JSON logs lie outside assigned images; indoor shelter prevents outdoor wet-cloth proof; `wear=1` has 4.5 m views only.
>
> **Changed from first sight**
> Control `10.png` confirms jagged bang tips, faint ear peek, angular brush loop, and dim Low-noon exposure are inherited (`DEC-180`). `DEC-176` permits the repeated youthful face. `b` bottom is clean forced LOD0–2, `c` bottom is indoor rainnoon, `d` bottom-right is an odd-slot blank, and `57` (`02b`) retains its left-hip manifest.
>
> **Wear on 66 & rain on 115 vs control 10**
> On `66` (`06b`, `d` bottom-left, 2 m), `wear=3` elbow rub vanishes into the pale grey sleeves and hip rub below the navy sash is unreadable against clean shading (`a` bottom), with lower hips cropped. On `115` (`c` bottom), Epic and Low rainnoon match control `10`: dimmer cool overcast bounce, dry matte cloth under roof (`F-02`), zero artifacts.
>
> **Checks**
> - **Cloth (PASS):** Masks preserve weave, pleats, stitching, and untinted inner collars/props across light (`57`, `66`, `284`) and dark (`199`, `79`, `68`) cloth in all four settings.
> - **Hair (PASS):** Black, chestnut, and greying strands/roots hold (`a`, `b`, `c`); greying (`232`, `284`, `75`) reads at 4.5 m on Epic/Low, noon/night; `75`'s brows soften naturally with mild inherited warmth.
> - **Skin (PASS):** Weathering `-2..+2` shifts subtly from `79` to `75` (`a`) across face/hands, keeping eyes and lips clean.
> - **Wear (FAIL):** `wear=1` dust reads on `281` (`01b`), faintly on `283` (`05b`); `wear=2` fades `75`'s shoulders subtly (`a` Col 3, `04b`); `wear=3` on `66` (`06b`, `d` bottom-left) is invisible. Remedy: increase rub contrast/texture on Model 10 pale cloth (or assign `wear=3` to darker cloth) and frame full hips at 2 m.
> - **Gear & removal (PASS):** Brush, tally, seal tube, pin, and shoes stay clean; `d` top/`b` top verify residue-free left-hip manifest removal on `115` (`carry=1`).
> - **Stature (PASS):** 97–103% heights ground cleanly (`a`, `b`, `01`–`07`).
> - **Wet/LOD (PASS):** `c` bottom matches control shelter response; `b` bottom holds LOD0–2 cleanly.
> - **Direction (PASS):** Matte mineral dyes fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Distinctness (91/91 PASS) & overall (FAIL)**
> Zero unresolved pairs: all 26 listed pairs and all 65 remaining unlisted combinations PASS across all four settings; closest night pairs (`75/115` via greying hair, brightness, load, stature; `280/282` via sash value and vest hue) stay legible. Overall **FAIL** due to `wear` on `66`.
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 281/115=PASS 66/79=PASS 282/75=PASS 57/66=PASS 66/283=PASS 10/75=PASS 10/281=PASS 57/199=PASS 57/232=PASS 232/281=PASS 68/282=PASS 75/281=PASS 10/232=PASS 66/199=PASS 66/232=PASS 66/284=PASS 68/79=PASS 68/280=PASS 79/280=PASS 79/282=PASS 79/284=PASS 199/232=PASS 280/282=PASS 75/115=PASS 75/284=PASS 66/75=PASS

## R04 · model 14

> **Baseline:** Model 14 at `c136feef` (`VERSION` 0.3.0, clean tree), traced through `Looks.json`, wardrobe/hair/load shaders, masks, charts, and loader. Governed by `DEC-169`, `DEC-176`, `DEC-180` (control `14`), `PROC-004`, `ART-050`, `AC-022`, §10, and `T-ART-26`. All §10 views are present; editor stills cannot certify packaged motion/spacing.
>
> **Changed from first sight:** Against control `14` and specs, the unlit lantern, brush-goatee touch, beard edge, dark monochrome on `03t` (control `14`), retained cross-belt/ring on light loads, and side skirt fold highlights (`d`) are inherited/required. `b` bottom confirms LOD0/1/2 continuity on `89`. `91/225` (`04t/b`) separates cleanly across all four settings via inverted oxblood/cream sashes, coat/apron value, and grey vs chestnut hair.
>
> **Trousers:** Across `01`–`07`, `b` top, and `d`, both woven legs take `main` dye cleanly beneath the contrasting `layer` apron with zero Body/Tile mismatch or wrap/shoe/patch bleed; contrast narrows only on dark night combos (`01t`, `02b`, `03t`, `06b`).
>
> **Distinctness (`FAIL`):** 90 of 91 pairs PASS across all four settings (all 78 unlisted pairs PASS; 12 of 13 listed PASS). Unresolved: `93/212` (`02b`/`01t`) separates at noon, but under warm lamps (Low night fail, Epic night weak) both converge into dark muted coat/trousers, very dark apron, pale beige-grey sash/wraps, and greying hair while `93`'s pouch merges into its apron. Remedy: lighten `93`'s apron or darken `212`'s sash/coat at night.
>
> **Checks:**
> - **Cloth (`PASS`):** Weave, patches, and light/dark values hold across lights/presets; zero bleed onto skin, cuffs, leather, or metal.
> - **Hair (`PASS`):** Black (`85`), chestnut (`225`), and greying (`89`) match across cards, roots, brows, and beards (`a`–`c`); greying reads at 4.5 m day and night.
> - **Skin (`PASS`):** Slight `-2` (`89`) to `+2` (`225`) shift vs `14` (`a`/`c`) keeps depth and clean eyes/lips.
> - **Wear (`FAIL`):** `wear=2` shoulder fade reads on `111` (`05t`), but `wear=1` shin dust (`291` `05b`) is faint at noon and lost at night/Low, and `wear=3` (`93` `02b`, `108` `03b`, `91` `04t`, `225` `04b`/`b`/`d`) is invisible under cuffs and pouch/sash. Remedy: move `wear=3` clear of cuffs/pouch and lift `wear=1`/`3` contrast.
> - **Gear/removal (`PASS`/`PASS`):** Retained gear stays undyed; light loads omit pouch/scissors cleanly without shadow artifacts (`d`, `b`, `c`).
> - **Stature (`PASS`):** 97–103% heights shift cleanly with planted soles.
> - **Wet/LOD (`PASS`):** `89` matches `14` in Epic/Low rain (`c`) and holds across LOD0/1/2 (`b`) and Low.
> - **Direction (`PASS`):** Matte Song/Jiangnan palettes and pale cuffs fit `shuangjin-dark` and `field`/`street`.
>
> **Overall (`FAIL`):** Fails on `distinct` (`93/212` night) and `wear` (`wear=3` invisible).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 85/93=PASS 14/225=PASS 14/85=PASS 85/111=PASS 50/93=PASS 93/111=PASS 14/111=PASS 14/134=PASS 91/225=PASS 93/212=FAIL 14/50=PASS 134/212=PASS 93/218=PASS

## R05 · model 06

> **Baseline & coverage:** Verified clean `c136feef3174` (`VERSION` 0.3.0) against DEC-169/176/180, PROC-004, ART-050, AC-022, v0.4.0-technical-spec §10, T-ART-26, `character-art.md`, `Looks.json` (14 cut-06 rows, all `carry=0`), and wardrobe/hair/load shaders. Required §10 evidence is complete across `01`–`07`, `a`–`c`, standing control `06`, Dark wuxia lineup, and PBZ references; removal is N/A on cut 06 (creel retained).
>
> **Changes from first sight:** Control `06` confirms the mustache smudge, chin streak, pale jaw rim, glossy night skin, hand/rope closeness, stiff creel leaves, and dark Low-shade/Low-rain faces are inherited (DEC-180), not regressions. `b` bottom's apparent repeats are forced LOD0/1/2 on `74`.
>
> **Distinctness (FAIL):** Across all 91 same-cut pairs in all four settings, 90 pass and one fails: **`6/269` (`04b`/`05t`) fails at Epic night and Low night**, where warm lamplight collapses `6`'s dark teal/slate-blue and `269`'s dark charcoal/indigo into near-identical dark olive-brown smocks and dark grey-brown trousers, leaving only a faint sash shift. The other 17 listed pairs pass (`6/74`, `6/190`, `30/149`, `149/267`, `74/193` converge on one panel at night yet read apart via trouser/smock value or hue). All 73 unlisted combinations pass across all four settings. **Remedy:** Separate `269`'s trouser or smock value under 2850 K lamps in `look_outfits.py`, rebuild `Looks.json`, and recapture `04b`/`05t`.
>
> **Verdicts:**
> - **Cloth (PASS):** Clean masks on smock/hip-tail, trousers, and collar/sash; light and dark garments match `06`'s matte fold shading across both presets and lights. The protected leather/oilcloth apron keeps its matte khaki finish with zero dye bleed and crisp vertical/top boundaries against the dyed hip-tail and sash (`01`–`07`, `c`).
> - **Hair (PASS):** Black (`74`), chestnut (`84`), and greying (`172`) read cleanly across locks, roots, brows, and whiskers (`a`–`c`); silver temples read at player distance (`03b`, `04t`, `07b`).
> - **Skin (PASS):** Slight weathering (`-1`..`+2`, `a`/`c` vs `06`) warms subtly without eye/lip bleed or flattened depth.
> - **Wear (PASS):** Wear 1 dusts lower shins (`02t`, `04t` vs `07t`); wear 2 sun-fades upper shoulders (`02b`, `03t`, `06t`, `07t`); wear 3 visibly lightens hip-flaps and outer elbows (`01b`, `03b`, `05t`, `06b`, `07b`, `a`–`c`).
> - **Gear (PASS) / Removal (NA):** Hat, rope, creel, cloth, wraps, shoes stay undyed matching `06`; no removable item.
> - **Stature (PASS):** 97%–103% scaling reads cleanly (`a`, `b`, `01`–`07`) with grounded soles.
> - **Wet/LOD (PASS):** `74` matches control `6`'s rain response on Epic and Low (`c`); LOD0–2 (`b`) preserve silhouette, dye, and creel.
> - **Direction (PASS):** All 13 variants fit Dark wuxia's muted working-folk cloth (`shuangjin-dark`, `field`, `street`).
>
> **Overall: FAIL** (sole objection: `6/269` night distinctness).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 172/269=PASS 6/74=PASS 6/269=FAIL 84/235=PASS 6/266=PASS 235/268=PASS 172/268=PASS 6/190=PASS 6/235=PASS 74/269=PASS 193/266=PASS 74/193=PASS 190/268=PASS 30/149=PASS 74/266=PASS 149/267=PASS 6/265=PASS 74/265=PASS

## R06 · model 12

> **Basis (`c136feef3`, clean; `VERSION` 0.3.0):** Reviewed under ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004, and `character-art.md` against standing control `12`, `shuangjin-dark`, `field`, and `street`. All §10 views are present (none blocked); model 12 stands indoors, so `c` checks dry shelter under rain rather than direct outdoor wetting.
>
> **Changed from first sight:** Control `12` proves the stiff elbow pose, fingertip-at-abacus grip, glossy night hairpiece, portrait bun crop, dark Low-noon exposure, and brown brows on grey hair are inherited (DEC-180). `08b` head crop reflects hip-load framing; `b` bottom proves clean LOD0–2 continuity rather than duplicate frames.
>
> **Group distinctness (105 pairs, 4 settings) — FAIL:** Four pairs fail at 4.5 m under lamplight: `56/170` (`03b`/`06t`, Epic/Low night: both forest-teal, tan-olive trim/sash, black hair), `58/210` (`01t`/`05b`, Epic/Low night: both olive-green, dark brown trim/sash, grey hair), `46/288` (`06b`/`05t`, Epic/Low night: steel-blue and grey collapse to matching olive-taupe, dark sashes, chestnut hair), and `46/58` (`06b`/`01t`, Low night, tight Epic night: steel-blue collapses to muted olive-grey with matching dark brown trim/sash). The other 46 listed pairs and all 55 unlisted pairs PASS across all four settings; no additional pairs are indistinguishable. Remedy: widen 2850 K main-cloth value/hue separation on `46`, `56`/`170`, and `58`/`210`.
>
> **Decisions:**
> - **Cloth (`PASS`):** Clean masks (`01`–`08`, `a`–`c`), no bleed onto skin, hair, gold embroidery, or abacus; matte brocade shading and light (`42`, `133`, `288`) vs dark (`191`, `124`, `60`, `56`) robes hold control parity across lights.
> - **Hair (`FAIL`):** Clean roots (`a`, `b`) and legible 4.5 m greying (`01t`, `01b`, `05b`, `08t`), but black-hair `124` (`a` top-left) keeps lighter warm-brown brows (`Mode==1` skips model 12 in `resident_hair.py`). Remedy: darken model 12 brows for black hair.
> - **Skin (`PASS`):** Subtle `-2` (`98`, `a` mid) vs `+1` (`124`/`191`, `a` sides) weathering reads without flattening painted depth.
> - **Wear (`FAIL`):** Wear 2 (`191`, `01b`/`a` right) shows subtle shoulder fade, but wear 1 dust on `287` (`02t`) is invisible against madder, and wear 3 on `46` (`06b`; milder `60` `02b`, `210` `05b`) reads as a chalky blotch on the bent silk elbow. Remedy: raise warm-hem dust contrast; soften silk elbow rub.
> - **Gear (`PASS`):** Retained abacus, pin, earrings, and shoes stay intact and untinted.
> - **Removal (`PASS`):** Matched side (`08b`) and rear (`b` top) show `98` cleanly omits the right-hip book/tally.
> - **Stature (`PASS`):** 97%–103% scaling (`04t`/`05t` vs `02t`/`07b`, `a`, `b`) stays proportional with grounded soles.
> - **Wet/LOD (`PASS`):** `b` bottom holds LOD0–2 cleanly; `c` bottom matches control `12` dry indoor rain response on Epic/Low.
> - **Direction (`PASS`):** Muted matte Song/Jiangnan silk palettes fit DEC-169 Dark wuxia alongside `shuangjin-dark`, `field`, and `street`.
>
> **Overall: FAIL.**
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 46/60=PASS 287/56=PASS 124/289=PASS 287/60=PASS 12/58=PASS 56/60=PASS 210/289=PASS 60/191=PASS 12/124=PASS 58/289=PASS 12/46=PASS 12/98=PASS 12/133=PASS 12/287=PASS 12/288=PASS 42/191=PASS 42/289=PASS 46/124=PASS 46/288=FAIL 56/170=FAIL 58/60=PASS 58/210=FAIL 60/210=PASS 98/124=PASS 98/133=PASS 98/287=PASS 124/133=PASS 124/287=PASS 124/288=PASS 133/287=PASS 191/289=PASS 46/58=FAIL 46/289=PASS 42/46=PASS 42/58=PASS 56/210=PASS 60/170=PASS 170/210=PASS 12/191=PASS 124/191=PASS 191/287=PASS 58/191=PASS 58/170=PASS 191/210=PASS 170/191=PASS 60/289=PASS 42/60=PASS 170/289=PASS 42/210=PASS 42/170=PASS

## R07 · model 08

> **Governance & baseline:** Reviewed model 08 (Cook) at c136feef3 (clean, VERSION 0.3.0) against standing control 08 (684373f6e), shuangjin-dark, field, street, ART-050, AC-022, §10, T-ART-26, DEC-169/176, PROC-004, Looks.json, resident_wardrobe, resident_hair, resident_loads, and runtime callers/tests. Governing constraint: DEC-176 allows shared face/cut on ordinary residents while requiring cut, mask, material, Dark wuxia, and day/night distinctness parity at 75° across Epic and Low. Required §10 evidence is complete; removal is N/A (no optional load); motion/packaged play remain outside this editor review.
>
> **Changes from first sight:** Control 08 proves boxy cap corners (a, c), grey goatee edge (a), stiff chopstick grip (c), and shaded noon/rain darkening (01–07, c) are inherited, not regressions. Sheet b bottom tests forced LOD0/1/2 on 230—its uniformity proves LOD continuity, not a duplicate. Sheet 02b's dusty apron is assigned wear 1.
>
> **Verdicts:**
> - **Distinctness (PASS):** All 91 same-cut pairs (01t–07b) read apart across Epic/Low noon and night; 0 unresolved pairs. All 25 listed pairs pass, and the remaining 66 unlisted combinations also pass. Closest lamplight pairs stay distinct via value flip or sash/panel contrast: 86/230 (03t/07t), 27/187 (06b/04b), 81/274 (04t/02b), 63/230 (01t/07t), 113/230 (03b/07t), 63/113, 86/117, 8/99.
> - **Cloth (PASS):** Quilted/linen weave holds on pale (96, 99, 8) and dark (63, 117, 86, 211) cloth in both lights; masks keep skin, hair, cap, collar, cuffs, towel, and gear clean (01–07, a, b).
> - **Hair (PASS):** Black (230), chestnut (99), and greying (187) separate across locks, roots, nape, and brows (a, b); greying reads at 4.5 m at night and matches control 08 in shaded noon.
> - **Skin (PASS):** Weathering -1/0/+2 (187/230/99 in a) gives a subtle warmer tan preserving painted depth, eyes, and lips.
> - **Wear (PASS):** Wear 1 dusty hems/apron (274, 02b), wear 2 sun-faded shoulders (211, 06t), and wear 3 hip/elbow rub (86, 187, 51, 99, 27 on 03t/04b/05t/05b/06b; subtle on pale 51) respect matte cloth.
> - **Gear (PASS) / Removal (NA):** Carrier, sling, towel, chopsticks, cap, and planted soles match control 08 (01–07, a, b).
> - **Stature (PASS):** 97–103% scaling reads clearly (a, b top, 01–07) with grounded feet.
> - **Wet/LOD (PASS):** Forced LOD0/1/2 on 230 holds cleanly (b bottom); rainy noon 230 matches dry-under-eave control 8 on Epic/Low (c bottom); night 230 matches control 08 (c top).
> - **Direction (PASS):** All 14 muted matte palettes fit shuangjin-dark, field, and street.
>
> **Overall:** PASS.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 211/99=PASS 86/117=PASS 8/99=PASS 51/274=PASS 51/99=PASS 63/96=PASS 8/96=PASS 8/51=PASS 27/187=PASS 63/211=PASS 81/96=PASS 81/274=PASS 86/113=PASS 86/230=PASS 96/274=PASS 113/230=PASS 63/86=PASS 63/113=PASS 63/81=PASS 63/230=PASS 81/86=PASS 81/113=PASS 81/230=PASS 51/81=PASS 117/274=PASS

## R08 · model 24

> **Model 24 (Headland Watchman) · Rev `c136feef31` (clean, VERSION 0.3.0)**
>
> **Authority & coverage:** Governed by ART-050, AC-022, tech spec §10, T-ART-26, DEC-169/176/180, PROC-004. All §10 evidence is present (4 figures across Epic/Low noon/night, 3 hair diagnostics, wet control/variant, forced LOD0–2; removal N/A).
>
> **Changed from first sight:** Standing control `24` proves the stare, clumpy goatee cards, flat collar, cropped portrait hats, warm night skin, boxy pleats, stiff left hand, and 24's night olive-grey shift are inherited. `b` bottom is forced LOD0–2 on 239 (now Pass).
>
> **Distinctness — PASS:** All 6 same-cut pairs read apart across all 4 settings (zero unresolved; 4 looks leave no unlisted pairs). At 4.5 m (`01`, `02`), 213 (clay/cypress), 219 (juniper/sage), 239 (plum/bistre), and 24 (slate/grey) stay distinct even at Low night (239 russet-plum/dark mantle vs 24 olive-charcoal/lighter mantle; 219 green vs 24 slate).
>
> - **Cloth (PASS):** Masks cleanly isolate coat, mantle/under-skirt/collar, trim, and fray (`01`, `02`, `a`, `b`) without bleeding onto scales, leather, or skin. Against fixed scales, 213's light clay gives crisp dark-plate contrast in both lights; 219's muted teal/sage separates matte cloth from metal; 239's plum/bistre stays grounded.
> - **Hair (PASS):** 213 black (`a` left), 219 chestnut (`a` mid, `b` top-left), and 239 greying (`a` right, `b` top-right, `c` top) align across locks, roots, nape, and brows (219 brows warm chestnut; 239 subtly lifted). 239's grey beard reads at 4.5 m (`02t`, `c` bottom).
> - **Skin (PASS):** Weathering 0→+1→+2 (219→213→239, `a`) warms exposed skin naturally without eye/lip bleed, matching control `24`.
> - **Wear (FAIL):** Wear 1 unassigned. 239's wear 2 shows subtle shoulder/mantle fade (`02t`, `a` right, `b` top-right), but 213's wear 3 (hips/elbows) is invisible: lamellar tassets/belt occlude hips, and pale rub vanishes into light clay sleeves (`01b`; elbows cropped in `a` left). *Remedy:* target exposed cut-24 elbow/hem zones with stronger contrast or assign wear 1, then recapture.
> - **Gear (PASS), Removal (NA):** Retained scales, leather, bronze, hat, polearm, and grip match control `24`.
> - **Stature (PASS):** 97/100/101/103% read cleanly (`a`, `b` top, `c` bottom) with grounded soles.
> - **Wet/LOD (PASS):** `b` bottom LOD0–2 hold scales/silhouette cleanly; `c` bottom rainy Epic/Low matches control `24`'s darkening and shoulder sheen on 239.
> - **Direction (PASS):** Matte cloth, subdued accents, and material separation fit Dark wuxia (`shuangjin-dark`, `street`, `field`).
>
> **Overall: FAIL** (invisible `wear=3` on 213).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 239/24=PASS 24/213=PASS 239/219=PASS 239/213=PASS 24/219=PASS 213/219=PASS

## R09 · model 20

> **Baseline & coverage:** Model 20 reviewed at `c136feef317476a16e0b34b36230f3f5eca41ac0` (`VERSION` 0.3.0, clean tree) under `DEC-169`, `DEC-176`, `PROC-004`, `ART-050`, `AC-022`, technical spec §10, `T-ART-26`, and pinned `character-art.md`, against standing control `20` and Dark wuxia/field/street references. All §10 coverage is present (profiles and motion remain outside editor surface scope).
>
> **Changed from first sight:** `b` bottom is forced LOD0–2 on `73`, resolving duplicate uncertainty into clean continuity. Night orange skin cast (`c` top), rain pale skin sheen (`c` bottom), and back shoulder-rope contact (`b` top) match control `20` as inherited traits. Beside `73` (`a` col 1) and control `20`, `306`'s brows (`a` col 3) shift visibly to charcoal-grey rather than untouched black, and `130` (`05b`) reads greying at 4.5 m.
>
> **Distinctness (91 pairs — PASS):** All 20 listed pairs and all 71 remaining unlisted combinations pass across Epic/Low noon and night (0 unresolved pairs). Tightest night pairs (`168/195`, `20/249`, `73/223`, `146/61`) stay readable apart by tunic warmth, sash polarity, trouser lightness, or hair tone.
>
> **Decisions:**
> - **Cloth (PASS):** Masks isolate shirt, trousers, and sash cleanly off skin, vest, headband, cuff hems, and props (`07b` matches control `20`). Light (`249`, `53`, `73`) and dark (`138`, `195`, `168`, `245`, `306`) cloth preserve weave/folds in noon and night. On `249` (`03b`) noon, cool-grey shirt, warm oat sash, and muted wine-brown trousers stay cleanly separated.
> - **Hair (PASS):** Black (`73`), chestnut (`103`), and greying (`306`, `130`, `223`) read at player distance; `103` (`a` col 2) matches chestnut bun, roots, and brows; `306` (`a` col 3) matches silver bun/roots with naturally darker charcoal-grey brows and clean lids.
> - **Skin (PASS):** Weathering `-1` (`103`) to `+2` (`306`) shifts exposed skin subtly (`a`), preserving painted depth and eyes.
> - **Wear (PASS):** Wear 1 dusts lower shins (`306` `05t`/`b`, `249` `03b`, subtler on `130`); wear 2 sun-fades chest/sleeves (`245`, `195`, `146`); wear 3 clearly rubs short-sleeve edges (`138`, `73` `01b`/`a`, `53`, `223`, `168`), while viewer-left hip rub is subtle (faintest on dark `223`/`168`).
> - **Gear (PASS) / Removal (NA):** Retained vest, headband, rope, basket (`b`), ladle, wraps, and sandals stay undyed and grounded. No removable load on model 20.
> - **Stature (PASS):** 97%–103% scaling (`a`, `b`, `c`) stays proportional and planted (`a` col 1 slightly clips 103% bun top).
> - **Wet/LOD (PASS):** `73` matches control `20` rain darkening/sheen on Epic/Low (`c` bottom); forced LOD0–2 (`b` bottom) show zero pop.
> - **Direction (FAIL):** Thirteen looks fit Dark wuxia, but `103` (`04t`) stacks bright teal shirt over matching teal trousers (`wear=0`), reading monochrome and high-chroma in noon daylight against the lineup. **Remedy:** shift `103` trousers (`layer`) to a muted neutral/earth tone or desaturate the teal.
>
> **Overall:** FAIL (`direction` on `04t` / `103`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=FAIL
> PAIRS 195/146=PASS 20/195=PASS 20/249=PASS 146/249=PASS 20/223=PASS 168/306=PASS 20/168=PASS 103/249=PASS 20/73=PASS 20/130=PASS 53/61=PASS 53/168=PASS 73/195=PASS 73/223=PASS 103/245=PASS 138/245=PASS 195/223=PASS 223/306=PASS 168/195=PASS 130/146=PASS

## R10 · model 04

> **Review (c136feef, clean):** Audited against ART-050, AC-022, §10, T-ART-26, DEC-169/176, PROC-004, character-art, standing control 04, shuangjin-dark, field, and street. All §10 coverage views are present; no 2 m detail covers wear 2–3, and a post clips d's right edge (clear of the left-hip knife). Control 04 proves the stepped hairline, cheek grime, tan boots, rear skirt sheen, dappled noon shadows, and warm night-lamp falloff are inherited. Changes from first sight: b bottom is forced LOD0–2 (strong continuity, not a duplicate), 104's absent knife (a/b/d) is intentional load 1, and a col 2's higher head reflects 101% stature.
>
> **Distinctness (FAIL; 85/91 PASS):** All 14 rows separate in Epic/Low noon, but lamplight collapses cool blues/greys {4, 34, 65, 259} into muted grey-brown/olive. Six pairs fail: 4/65 (01t/06t), 4/34 (01t/03b), 34/65 (03b/06t), and 65/259 (06t/05t) in Epic and Low night; 34/259 (03b/05t) and unlisted 4/259 (01t/05t) in Low night (marginal Epic night). The other 20 listed pairs and all 65 remaining unlisted pairs PASS across all four settings.
>
> **Criteria:**
> - **Cloth (PASS):** 01t matches control 04; dyes respect masks off skin, hair, cowl, rope, boots, and dispatch (a/b/d), preserving matte shading on light/dark garments across presets and lights.
> - **Hair (PASS):** Black (104), chestnut (185), and greying (258, 262) keep strands, highlights, roots, and darker brows cleanly (a/c); greying reads at player distance in all four settings (04t, 06b, b).
> - **Skin (PASS):** -2..+2 weathering (a/c vs 04) reads subtly without losing painted depth.
> - **Wear (FAIL):** Wear 1 dusty shins read (01b=260, 02t=185, 04t=258, 06t=65), but wear 2 is invisible on 04b=77 (faint on 02b=224, 05t=259) and wear 3 hip/elbow rub on 05b=261 is invisible at 4.5 m in all four settings.
> - **Gear/Removal (PASS/PASS):** Dispatch, rope, boots, and full knife (185, 258) hold cleanly; 104 (a/b/d) removes knife and hangers cleanly while keeping the dispatch.
> - **Stature (PASS):** 97–103% heights read cleanly with grounded soles (01–07, a).
> - **Wet/LOD (PASS):** Rainy c bottom (4 vs 104, Epic/Low) matches control wetness; b bottom LOD0–2 holds silhouette and dyes.
> - **Direction (PASS):** All 14 fit matte Dark wuxia (05b=261 teal/plum sits near the brighter edge).
>
> **Overall: FAIL.** Remedies: separate night values/hues on 34, 65, and 259 from 4 and each other; strengthen wear 2 shoulder fade (especially pale 77) and wear 3 rub on 261, adding 2 m wear checks.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 34/259=FAIL 262/224=PASS 33/65=PASS 34/33=PASS 65/261=PASS 4/261=PASS 120/224=PASS 104/120=PASS 4/260=PASS 4/77=PASS 33/260=PASS 65/259=FAIL 65/260=PASS 4/65=FAIL 185/260=PASS 4/34=FAIL 4/258=PASS 4/262=PASS 34/258=PASS 34/65=FAIL 34/262=PASS 65/258=PASS 258/262=PASS 65/262=PASS 259/262=PASS 4/259=FAIL

## R11 · model 09

> **Baseline:** Checked clean `c136feef` (`0.3.0`) against `ART-050`, `AC-022`, tech spec §10 (`T-ART-26`), `DEC-169`/`176`/`180`, `PROC-004`, and `character-art`. Governing rule: all 14 cut-09 looks must fit Dark wuxia, preserve control `09`, and read apart across Epic/Low noon/night (`EN`/`ENi`/`LN`/`LNi`). Unavailable evidence: exposed-rain wetness (indoor post stays dry per `F-02`), full lower-hip view of `148` (`d` bottom crops below upper hip), and packaged play.
>
> **Control & Changes:** Against `09`, tube-belt overlap, back-left sleeve pinch, hand-cord grip, lumpy collar, stiff goatee, and shared face/hat/sash/boots are inherited (`DEC-180`); `04b` matches `09`. Revised from first sight: `c` bottom-left-1 is rainy control `9`, `b` bottom is forced LOD0–2 on `71`, and inherited faults leave AC-022 scope.
>
> **Close Checks:** On `71` (`a`, `c`), the uncovered chest clears the strap cleanly with continuous weave and only a faint fold-like crease beside the fastening; rear/side (`b`, `d`) keep belt/sash intact. On `100` (`a`), black brows, under-cap temples, and beard meet skin without brown halos or lid/lip bleed. On `129` (`a`), silver-grey mustache/goatee blend cleanly into skin without brown rings; brows stay darker cool grey-brown and under-cap temples slightly darker charcoal-grey, cohesive and bleed-free.
>
> **Verdicts:**
> - **Distinctness (FAIL):** Of 91 same-cut pairs (`01`–`07`, all four settings), 90 pass—29/30 listed and all 61 unlisted combinations. **48/276 (`07t`/`01t`) FAILS** in `ENi`/`LNi`, collapsing to warm brown coat, dark forest-green skirt, dark hem, and full case. *Remedy:* separate `48`/`276` night hue/value or load.
> - **Cloth (PASS):** Masks isolate coat/skirt/hem with zero bleed; matte light (`167`, `194`, `71`) and dark (`100`, `277`, `279`, `31`) weaves match `09` in both lights/presets.
> - **Hair (PASS):** Black (`100`), chestnut (`71`), greying (`129`) hold roots/brows cleanly; greying (`04t`, `06b`, `07t`) reads at 4.5 m in noon/`ENi`.
> - **Skin (PASS):** `-2..+2` weathering (`100`/`9`/`129`/`71`) stays subtle, preserving eyes, lips, and painted depth.
> - **Wear (FAIL):** Wear 1 hem dust reads on `71`/`275` (subtle `278`); wear 2 shoulder fade reads subtly on `129`/`167`; wear 3 on `148` (`05t`, `d`) is invisible at 4.5 m and barely an elbow sheen with unread/cropped hip at 2 m. *Remedy:* strengthen model-09 wear-3 contrast and frame full hip.
> - **Gear / Removal (PASS / PASS):** Retained scales, belt, sash, and full case match `09`; light loads cleanly omit case, hoops, and strap (`b`, `d`).
> - **Stature (PASS):** 97–103% scales cleanly about grounded soles.
> - **Wet/LOD (PASS):** Rainy `71` matches sheltered `9` on Epic/Low (`c`); LOD0–2 (`b`) holds dyes, dust, removal, and silhouette.
> - **Direction (PASS):** Muted matte civic palette fits `shuangjin-dark` and `field`/`street`.
> - **Overall (FAIL):** Remediate `48/276` night convergence and `148` wear-3 visibility.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 100/167=PASS 48/148=PASS 129/279=PASS 9/148=PASS 48/9=PASS 277/275=PASS 277/129=PASS 71/100=PASS 129/100=PASS 9/129=PASS 277/279=PASS 71/275=PASS 71/194=PASS 48/100=PASS 167/277=PASS 71/167=PASS 9/279=PASS 9/278=PASS 48/167=PASS 71/129=PASS 71/148=PASS 71/276=PASS 129/148=PASS 129/275=PASS 148/275=PASS 71/278=PASS 48/276=FAIL 167/194=PASS 31/194=PASS 31/167=PASS

## R12 · model 17

> **Repo & scope:** Clean `c136feef317476a16e0b34b36230f3f5eca41ac0` (`VERSION` 0.3.0); `Looks.json` (14 model-17 rows), `garments.json`, `game.json` stamps, `resident_wardrobe.py`, `resident_hair.py`, `resident_loads.py`, and 40 unit tests align. Governed by DEC-169, DEC-176, DEC-180, ART-050, AC-022, §10, T-ART-26, and PROC-004 against `17` control, `shuangjin-dark`, `field`, and `street`. All §10 editor evidence is present; removal is N/A by design (`resident_loads.py`). Packaged play/motion stays outside this editor review.
>
> **Changes from first sight:** Comparing `03b`, `a`, `b`, `c` to `17` control resolves all earlier unaided objections: teeth, gaze, waxy night face specular, hat/collar faceting, and rope grip are inherited from approved `17` (DEC-180); shared face/cut is permitted (DEC-176); flat overcast under-hat fill in `c` matches control `17`; `b` bottom confirms clean forced LOD0–2.
>
> **Distinctness (91/91 PASS):** Across `01t`–`07b` in all four settings (Epic/Low, noon/night), `03b` matches `17` control and every variant separates at 4.5 m. All 22 listed pairs and all 69 remaining unlisted pairs PASS with zero unresolved pairs. Tightest Low-night pairs (`17/150`, `17/176`, `128/166`, `78/175`, `157/175`) still split via apron value/hue, sash polarity, jacket cast, and hair.
>
> **Category verdicts:**
> - **cloth (PASS):** Clean 3-zone masks (`01t`–`07b`, `a`, `b`), zero bleed onto skin/rope/straw/basket/fruit/shoes; matte weave and mend patches hold on light (`151`, `78`, `303`) and dark (`145`, `128`, `166`) cloth in both lights.
> - **hair (PASS):** Black (`145`), chestnut (`303`), and greying (`128`) keep strand depth, matched brows, nape continuity (`b`), and clean under-brim roots (`a`, `c`); greying (`02b`, `03t`, `03b`, `05t`, `05b`, `06b`) reads at player distance across all four settings.
> - **skin (PASS):** Sheltered `145` (-1) reads subtly paler/cooler than weathered `303`/`128` (+2) and `17` (`a`), keeping painted depth and clean eyes/lips.
> - **wear (PASS):** Dusty shins/hem on `303` (1: `07t`, `b`), sun-faded shoulders on `163`/`176`/`78`/`157` (2: `01b`, `04t`, `06t`, `06b`), subtle rubbed elbow/hips on `128` (`a`, `b`, `03t`) and `150`/`166`/`198` (3).
> - **gear (PASS) / removal (NA):** Retained hat, basket, persimmons, straps, and grip match `17` control (`01t`–`07b`, `a`, `b`, `c`).
> - **stature (PASS):** 97%–103% range (`128`/`166` vs `163`/`303`; `a`, `b`) scales uniformly with grounded soles.
> - **wetLod (PASS):** Forced LOD0–2 on `303` (`b`) hold silhouette and apron masks cleanly; rainy noon (`c`) matches control `17` on Epic/Low.
> - **direction (PASS):** Muted matte earth/mineral palettes fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall cut 17:** PASS.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 145/182=PASS 175/176=PASS 182/198=PASS 128/166=PASS 17/128=PASS 17/176=PASS 17/303=PASS 17/145=PASS 78/145=PASS 78/176=PASS 128/145=PASS 128/176=PASS 145/176=PASS 151/166=PASS 176/303=PASS 17/150=PASS 128/150=PASS 150/176=PASS 78/150=PASS 145/150=PASS 78/128=PASS 17/78=PASS

## R13 · model 02

> **Model 02 (Pilot) · `c136feef3`**
> Governing constraints: DEC-169 (Dark wuxia), DEC-176 (shared face/cut), DEC-180 (`standing/02` control), ART-050, AC-022, §10, T-ART-26, PROC-004. All §10 coverage is present (`wear=1` and negative `weather` are unassigned on cut 02; packaged play/motion remain outside this editor review).
>
> **Changed from first sight:** `standing/02` shows rope-through-straw clipping, chin-strap ear gaps, stiff hands, warm night faces, and the unaged face under grey hair are inherited (`DEC-180`) or allowed (`DEC-176`). `b` bottom row is forced LOD0/1/2 on `231`, not duplicate captures.
>
> **Cape, garments beneath, and `2` vs `231`:** Across `01`–`02` and `a`–`d`, the hat, reed cape, and shoulder coil remain undyed, matching `standing/02`; in `c` rain (Epic/Low), `231`'s cape and cloth darken identically to `2`. Beneath the cape, `02t` (`2`) preserves the slate smock, dark olive trousers, and russet sash, while `02b` (`231`) inverts values with a lighter reed smock, fog-blue trousers, and clove sash across all four dry settings, rain (`c`), and night (`c` top).
>
> **Group distinctness (PASS):** All 6 same-cut pairs (`87/45`, `231/45`, `2/45`, `231/87`, `2/231`, `2/87`) separate clearly at 4.5 m across Epic/Low noon and night (`01`, `02`). No unresolved pairs; these 6 are the complete set for this 4-look cut (no unlisted combinations remain).
>
> **Decisions:**
> - **cloth=PASS:** Clean masks protect skin, straw, rope, and sandals; weave holds on light (`231`/`45`/`87` trousers) and dark (`45`/`2` smocks) cloth by day and night (`01`, `02`, `d`).
> - **hair=PASS:** Black (`45`), chestnut (`87`), and greying (`231`) match roots, nape (`b`), and brows (`a`, `c`); greying reads at player distance (`02b`, `b`, `c`).
> - **skin=PASS:** Subtle warm tanning on `87` (+1) and `45`/`231` (+2) vs `standing/02` keeps freckles, lips, and eyes clean (`a`).
> - **wear=FAIL:** Assigned `wear=3` on `231` is invisible on hips and short sleeve cuffs (`02b`, `b` top-right, `c`, `d` right): the elbow band misses bare elbows/short sleeves, and the waist band sits behind the sash and vanishes into pale reed cloth. Assigned `wear=2` on `45` (`01b`, `d` left) is faint against sunlight. *Remedy:* add a model-02 `wear=3` branch for lower hips (`z≈74–88`) and short cuffs (`x≈24–34`) with stronger contrast, and lift `wear=2` lap fade on `45`.
> - **gear=PASS, removal=PASS:** Retained cape, hat, coil, and `45`'s fid match `standing/02`; `231` (`d` right, `b` top-right) and `87` (`01t`) cleanly remove fid and strap.
> - **stature=PASS:** `87` (97%), `2`/`231` (100%), `45` (102%) scale cleanly with planted soles (`01`, `02`, `a`, `b`).
> - **wetLod=PASS:** `231` matches `2` in Epic/Low rain (`c`) and stays stable across LOD0/1/2 (`b`).
> - **direction=PASS:** Grounded matte palettes fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall=FAIL** (assigned cloth wear fails visibly on `231` and reads faintly on `45`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 87/45=PASS 231/45=PASS 2/45=PASS 231/87=PASS 2/231=PASS 2/87=PASS

## R14 · model 07

> **Scope & Governance:** Independent read-only review of Model 07 (Dyer) at `c136feef` (`VERSION` 0.3.0, clean tree) under ART-050, AC-022, v0.4.0 tech spec §10, T-ART-26, DEC-169, DEC-176, DEC-180, PROC-004, and the pinned Dark wuxia guide. All §10 editor coverage is present (`01`–`07`, `a`–`d`, `standing/07`, lineup, field/street); packaged play, motion, and crowd spacing sit outside this editor surface check.
>
> **Changed from First Sight:** `01b` (7) matches `standing/07` with zero regression; apron mottling, dim navy crush, blue-dyed hands (grey-green in lamplight), stiff yarn grip, cap tail, and rope float are inherited DEC-180 traits. `d`'s omitted paddles/lashing are intended `carry=1` removal, height deltas (`a`, `b`, `d`) are 97–103% scaling, `b` bottom proves LOD0–2 continuity, and greying hair on the shared youthful face is permitted under DEC-176/ART-050.
>
> **Distinctness (91/91 PASS):** Across `01`–`07` in all four settings (Epic/Low, noon/night), all 31 listed pairs—including tight night pairs `164/271` (dark indigo vs pale sand collar/sash, rust vs khaki apron), `38/271` (all-green vs tan collar/khaki apron), `202/273` (brick vs espresso apron), `162/270` (maroon/charcoal/tan vs plum/rust/oxblood), and `38/227` (green/chestnut vs brick trim/grey)—and all 60 remaining unlisted pairs read apart at the 4.5 m player lens. Zero unresolved pairs.
>
> **Category Decisions:**
> - **Cloth (PASS):** Clean masks (`01`–`07`, `a`–`d`) keep dyes off skin, hair, cap, rope, and props; light (`03b`, `07b`, `02b`) and dark (`01t`, `04t`, `05b`, `07t`) cloth retains control matte weave and fold contrast in both lights.
> - **Hair (PASS):** Black (`a` left), chestnut (`a` mid, `c` top, `d` right), and greying (`a` right, `d` left) keep strand depth, moving sheen, and matched roots/brows; greying stays legible at player distance (`03t`, `03b`, `07b`) across all settings.
> - **Skin (PASS):** Subtle `-1` to `+2` weathering (`247` vs `7` vs `272` vs `38` on `a` top, `standing/07`) preserves freckles, painted depth, and clean eyes/lips.
> - **Wear (PASS):** Natural rendered wear: dusty hems/shins (`wear=1`: `06t`, `07t`), sun-faded shoulders/sleeves (`wear=2`: `38` on `a`/`b`/`d`/`06b`, `02t`, `05t`, `07b`), rubbed elbows/hips (`wear=3`: `272` on `a`/`d`/`03b`, `01t`, `02b`, `03t`, `04t`).
> - **Gear & Removal (PASS/PASS):** Yoke, skeins, rope, and held yarn stay intact (`b`, `d`); `38` cleanly drops both paddles and lashing with no stray geometry or shadow residue (`d` right).
> - **Stature (PASS):** 97–103% scaling (`02b`/`03t`–`04t`/`06t`, `a`/`b`/`d`) keeps planted soles and contact shadows.
> - **Wet/LOD (PASS):** Indoor rainy noon (`c` bottom) stays dry matching control `7` on Epic/Low; `b` bottom holds silhouette, dyes, and omitted paddles across forced LOD0–2.
> - **Direction (PASS):** Muted matte dyes fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 273/227=PASS 7/270=PASS 202/273=PASS 180/247=PASS 38/270=PASS 38/273=PASS 227/272=PASS 270/273=PASS 171/227=PASS 7/164=PASS 7/180=PASS 7/227=PASS 7/247=PASS 7/272=PASS 38/164=PASS 38/202=PASS 38/271=PASS 164/202=PASS 171/273=PASS 180/227=PASS 227/247=PASS 164/227=PASS 164/271=PASS 164/273=PASS 202/227=PASS 202/271=PASS 227/271=PASS 38/227=PASS 271/273=PASS 162/273=PASS 162/270=PASS

## R15 · model 23

> **Baseline & coverage**
> Checked clean c136feef (VERSION 0.3.0), DEC-169/176/180, PROC-004, ART-050, AC-022, §10, T-ART-26, character-art, Looks.json, garments.json, resident_wardrobe/hair/loads, MurimResidentLook/Actor, and tests. §10 coverage is complete (14 figures × 4 settings; hair details a; backs/LOD0-2 b; night/rain vs 23 c); editor stills exclude packaged play and crowd spacing.
>
> **First-sight changes**
> Control 23.png confirms the chin smudge, left-ear speck, black cape-hole voids, strap tuck, stiff pose, hip-bell grip, and back-rack harness are inherited (DEC-180); those objections drop. b-bottom is LOD0/1/2 on 308. The pale hip blotch on 03b (233) remains, caused by wear=3.
>
> **Distinctness (91 pairs: PASS)**
> All 13 listed pairs and all 78 unlisted same-cut pairs read apart across Epic/Low noon and night; no unresolved pairs. Tightest at Low night is 236/308 (05t/02t): green capes, trousers, sashes, and greying hair converge, yet 308’s warm ochre tunic separates from 236’s cool slate-grey tunic (clear at noon). 233/23, 236/310, 217/309, 207/250, 209/250, and 206/217 separate via tunic hue/value, cape lightness, or inverted sashes.
>
> **Verdicts**
> - **Cloth (PASS):** Tunic, cape/trousers, frayed hems, and sash/ties dye cleanly with zero bleed onto skin, wrap, leather, brass, or props; light (309, 214, 209) and dark (233, 250, 217, 310) cloth holds matte folds across both lights.
> - **Hair (PASS):** Vs 23.png (black locks/bun, warm-brown brows): 217 (04t/a1/bL) keeps black locks/bun and darkens brows cleanly, visible at 4.5 m; 206 (01b/a2) warms locks/roots to match chestnut brows, clear in a and subtle under the wrap on Low; 308 (02t/a3/bR/c) shows matched silver-grey locks, roots, brows, and bun, legible at player lens in day, night, and rain (with 208/01t, 236/05t).
> - **Skin (PASS):** Weathering steps cleanly from paler 217 (-1) through 23 (0) to tanned 206/308 (+2) in a without flattening painted depth.
> - **Wear (FAIL):** Wear 1 dust (02t/05t/06b) softens hems/trousers naturally below dark capes; wear 2 sun-fade (01b/02b/06t/07b) bleaches shoulder capes believably. Wear 3 on 03b (233) puts un-tuned warm `fibres` over cool dark teal, leaving a glaring sandy-tan hip stain across all four settings (worst at night; milder on 05b/207). Remedy: add a model 23 wear-3 override in resident_wardrobe preserving dyed hue with tighter hip rub; recapture 03b/01t/05b/07t.
> - **Gear (PASS) / Removal (NA):** Retained wrap, leather, rack, and grips match 23.png; no removable item.
> - **Stature (PASS):** 97–103% scales cleanly in a/b/c with grounded soles.
> - **Wet/LOD (PASS):** Forced LOD0/1/2 (b-bottom) holds silhouette, dyes, and greying; Epic/Low rain (c-bottom) matches control 23’s damp darkening without plastic gloss.
> - **Direction (PASS):** Muted matte palettes fit shuangjin-dark, field, and street.
>
> Overall **FAIL** on wear=3 (03b/233).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 309/233=PASS 233/23=PASS 236/310=PASS 217/309=PASS 250/309=PASS 236/308=PASS 207/250=PASS 23/209=PASS 207/310=PASS 209/236=PASS 209/250=PASS 309/310=PASS 206/217=PASS

## R16 · model 03

> **Scope & review:** Checked clean checkout `c136feef3` (`VERSION` 0.3.0) against `ART-050`, `AC-022`, tech spec §10, `T-ART-26`, `DEC-169`/`176`/`180`, `PROC-004`, `character-art.md`, `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `garment_masks`, and `MurimResidentLook`/`Actor`. Coverage satisfies §10 (14 looks × 4 settings on `01`–`07`, 3 hair modes on `a`, rear/LODs on `b`, night/matched rain on `c`, side load on `d`); motion, crowds, and packaged play stay outside this static editor review.
>
> **Changed from first sight:** `standing/03` and the key resolve earlier objections: noon apron angle, arm-shaded noon pegs, night chin-shadow on greying goatees (`01t`/`04t`), serrated headband rim, stiff goatee, hovering left hand, and muted rain response are inherited from the approved control (`DEC-180`). Sheet `b` bottom is forced LOD0–2 of `257`, and all 14 rows match their `carry` flags.
>
> **165 & 257 eyes/brows and 257 noon dye:** On `a`/`c`, both keep clean eyes/lids, undyed headband, and cleanly dyed roots above the band with no silver halo. `257` has crisp charcoal-black brows matching hair/beard; `165` has warm chestnut brows with matched inner stroke, slightly softer at outer tips. On `04b`/`a`/`b`/`c`/`d`, `257`'s noon dye renders a muted matte dark pine-teal jacket, deeper pine trousers, and dark plum sash/inner band, cleanly off cuffs, collar, apron, rivets, and gear.
>
> **Distinctness (91 pairs):** PASS. All 91 same-cut pairs (24 listed plus all 67 remaining unlisted combinations) pass across all four settings, with zero unresolved pairs. Dark/slate jackets compress at night (closest: `126/253`, `126/257`, `253/257`, `40/255`), yet trouser value/hue, sash contrast, hair tint, and pegs separate every pair even on Low night.
>
> **Decisions (overall PASS):**
> - **cloth (PASS):** Clean masks and matte fold shading on light (`226`/`254`/`256`) and dark (`257`/`126`/`203`/`253`) garments in both lights; zero bleed.
> - **hair (PASS):** Cohesive black/chestnut/greying strands, roots, and brows; greying (`40`/`203`/`255`/`246`) reads at player lens (`40` night goatee matches `standing/03` shadow).
> - **skin (PASS):** Subtle `-1` (`257`/`246`) vs `+1`/`+2` (`165`/`40`/`254`/`255`/`226`) shifts preserve painted depth.
> - **wear (PASS):** Visible, material-true wear 1 shin dust (`253` vs `226`; subtle on `254`), wear 2 shoulder sun-fade (`40`/`255`/`226`), wear 3 elbow/hip rub (`165` on `b`/`d`; `137`/`126`/`203`/`256`).
> - **gear (PASS):** Adze, tool roll, strap, apron stains/rivets, wraps, and boots stay intact/undyed.
> - **removal (PASS):** Pegs/drift cleanly removed on `257` (`d`/`b`/LODs) and all six `carry=1` rows; no holes or floaters.
> - **stature (PASS):** Uniform 97–103% scaling (`a`/`b`/`c`/`01`–`07`), grounded soles.
> - **wetLod (PASS):** `257` matches control `3` in Epic/Low rain (`c`); LOD0–2 (`b`) and Epic/Low hold dye/removal.
> - **direction (PASS):** Muted matte dyes and purposeful wear fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 256/257=PASS 126/165=PASS 246/165=PASS 165/253=PASS 3/137=PASS 203/257=PASS 3/253=PASS 40/226=PASS 131/255=PASS 3/257=PASS 40/255=PASS 126/203=PASS 126/253=PASS 165/257=PASS 203/246=PASS 246/257=PASS 203/253=PASS 131/203=PASS 126/255=PASS 126/257=PASS 203/255=PASS 253/255=PASS 253/257=PASS 255/257=PASS

## R17 · model 05

> **Review & scope:** Verified clean `c136feef317476a16e0b34b36230f3f5eca41ac0` (`VERSION` 0.3.0), traced through `Looks.json`, `resident_wardrobe.py`, `resident_hair.py`, `resident_loads.py`, `garment_masks.py`, `MurimResidentLook`/`Actor`, and tests. Governed by `ART-050`, `AC-022`, `§10`, `T-ART-26`, `DEC-169`, `DEC-176`, `DEC-180`, `PROC-004`, and `character-art.md`. All §10 coverage is present (`01`–`08`, `a`–`c`, control `05.png`, Dark wuxia/PBZ references); `08b` crops `263` above wear 1's hem and wear 2 lacks a close-up, though player/rear views cover both.
>
> **Changed from first sight:** Bent right wrist, lid hover, stiff left cuff, plain back, and indoor dry rain shading are inherited from control `05.png` (`DEC-180`); face/cut reuse is allowed (`DEC-176`). `05t` matches control `5`, `b` bottom is forced LOD0–2 (clean continuity), and `08b` right reflects fixed load framing on taller `244`.
>
> **Decisions:**
> - **Cloth (PASS):** Clean dye/mask boundaries (`01`–`08`, `a`–`c`) keep brocade roundels and lapel stitching with zero bleed onto skin, hair, cuffs, collar, or props. Light (`80, 244, 264, 83, 229`) and dark (`25, 62, 94, 105, 135`) cloth hold folds across Epic/Low noon and night without blowout or worse crush than `5`.
> - **Hair (FAIL):** Black (`263`, `a`) and chestnut (`83`, `a`) match roots/brows cleanly. Greying on `244` (`a`, `b`, `04t`) and `62, 229, 94` (`04b, 06b, 08t`) reads flat slate-blue—overtly blue on Low noon and rainnoon (`c` bottom)—lacking `shuangjin-dark.png`'s salt-and-pepper breakup. Remedy: neutralize Model 5 `silverTone` in `resident_hair.py` and keep dark strand contrast.
> - **Skin (PASS):** `-2..+2` (`83, 263, 244` in `a` vs `05.png`) progresses cleanly with intact painted depth and untinted eyes/lips.
> - **Wear (FAIL):** Wear 2 sun-fade reads cleanly on shoulders (`119` `01b`, `229` `06b`). Wear 3 elbows (`244` `08b`/`a`/`c`, `52` `03b`, `135` `07t`) preserve weave vs `05.png` sleeves, but look bleached on `244`'s back left elbow (`b` top right) and pale blotches on `135` (`07t`). Wear 1 hem dust (`263` `02b`, `b` top left) nearly vanishes into floor shadow. Remedy: lighten Model 5 dust silt and reduce elbow lift in `resident_wardrobe.py`.
> - **Gear/removal/stature/wetLod/direction (PASS):** Held caddy/lid/pin stay clean (`gear`); tin/net removes cleanly (`08b`, `a`–`c`) keeping tassels (`removal`); 97–103% heights stay grounded (`stature`); `244` holds across LOD0–2 (`b` bottom) and matches `5`'s dry indoor rain shading on Epic/Low (`c` bottom) (`wetLod`); matte palettes fit `DEC-169` (`direction`).
>
> **Distinctness (105 pairs — FAIL):** 104/105 pass across all four settings, including all 85 unlisted pairs and 19/20 listed pairs (`80/244`, `94/119` still separate at night via jacket hue/value, trim, hair, and tin). Unresolved: `83/135` (`06t`/`07t`) fails at Low night (marginal Epic night) as `135`'s bright rubbed bark elbows converge with `83`'s clay jacket over shared tan lapels and very dark skirts. Remedy: separate `135`'s jacket/trim value and temper elbow lift. **Overall: FAIL** (`distinct`, `hair`, `wear`).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 62/25=PASS 244/62=PASS 25/5=PASS 94/119=PASS 80/244=PASS 83/135=FAIL 5/135=PASS 62/264=PASS 25/52=PASS 25/83=PASS 52/83=PASS 52/119=PASS 52/263=PASS 94/229=PASS 105/119=PASS 105/263=PASS 119/229=PASS 119/263=PASS 5/94=PASS 94/135=PASS

## R18 · model 13

> **Basis (`c136feef`, `VERSION` 0.3.0, clean):** Governed by DEC-169/176/180, ART-050, AC-022, §10, T-ART-26, and PROC-004 across Epic/Low noon/night. Editor surface captures only (packaged play, motion, and crowd spacing remain outside §10); `d` bottom-left crops above `114`'s hip rub (visible on `04b`). `07t` (`13`) matches `standing/13` across all settings.
>
> **Changed from first sight:** Single right earring, bulky cuff grip, night forehead highlight, and Low rainy darkness (`c` bottom-right) are inherited on `standing/13`; `b` bottom is forced LOD0–2 on `29`; `d` top-right is an unused slot; grey hair on the shared face is allowed (DEC-176/ART-050); `36`'s brows lift cool grey-taupe (`a` top-right), and warm-light pairs stay distinct. `04b` (`114`) overskirt blotch persists as a wear fault.
>
> - **Distinctness (PASS):** All 91 same-cut pairs pass across all four settings—all 23 listed (`36/29`, `13/29`, `222/136`, `13/41`, `95/116`, `41/290`, `29/186`, `29/95`, `41/222`, `186/290`, `13/136`, `101/222`, `29/290`, `36/64`, `110/114`, `13/186`, `29/136`, `29/114`, `114/136`, `101/290`, `41/95`, `41/116`, `29/110`) and all 68 remaining unlisted combinations; zero unresolved pairs. Closest night pairs (`101/290` `06b`/`01t`, `13/101` `07t`/`06b`, `110/114` `06t`/`04b`, `29/41` `03b`/`02b`) separate by jacket value/hue, skirt hue, hair, and load.
> - **Cloth (PASS):** Clean main/layer/trim masks (`01`–`07`, `a`–`d`); collar, cuffs, towel, and shoes stay undyed; light (`36`, `95`, `64`) and dark (`186`, `29`, `41`) garments hold folds under both lights.
> - **Hair (PASS):** `36` (`a`, `03t`) reads clearly greying at 2 m and 4.5 m across all settings with matched roots and lifted cool grey-taupe brows; `29` black, `41` chestnut, `186` (`05t`), and `116` (`07b`) hold cleanly.
> - **Skin (PASS):** `-2..+2` weathering (`41`, `29`, `36` on `a`; `114`, `222` on `d`) preserves face depth, eyes, and lips.
> - **Wear (FAIL):** `222` (`02t`, `d` bottom-right) shows natural shoulder sun-fade; `290` (`01t`) shows warm dusty hem on dark petrol; `186` (`05t`) is subtle. On `114` (`04b`, all settings), `wear=3` creates an over-bright bleached hip blotch; on `95` (`04t`), `wear=1` hem dust is nearly invisible on pale celadon. *Remedy:* lower Model 13 `Wear==3` luminance gain, raise `Wear==1` dust contrast on pale skirts, and frame `114`'s hip at 2 m.
> - **Gear & Removal (PASS):** Tray, brass rim, porcelain, and pin stay untinted; `29`'s empty lacquer tray (`a`, `b`, `c`, `d` top vs `41`) shows clean satin finish with no cup-mark ghosts or LOD fragments.
> - **Stature (PASS):** 97–103% scaling (`05`, `01`) keeps soles planted and contact aligned.
> - **Wet/LOD (PASS):** `29` matches `13`'s sheltered rain shading on Epic/Low (`c` bottom) and holds LOD0–2 (`b` bottom).
> - **Dark wuxia (PASS):** Muted matte palettes and framing cuffs fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall: FAIL** (wear defects on `04b`/`114` and `04t`/`95`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 36/29=PASS 13/29=PASS 222/136=PASS 13/41=PASS 95/116=PASS 41/290=PASS 29/186=PASS 29/95=PASS 41/222=PASS 186/290=PASS 13/136=PASS 101/222=PASS 29/290=PASS 36/64=PASS 110/114=PASS 13/186=PASS 29/136=PASS 29/114=PASS 114/136=PASS 101/290=PASS 41/95=PASS 41/116=PASS 29/110=PASS

## R19 · model 16

> **Baseline & scope:** Reviewed model 16 at `c136feef3` (clean checkout, VERSION 0.3.0) against control `16`, Dark wuxia lineup, field/street refs, ART-050, AC-022, v0.4.0 tech spec §10, T-ART-26, DEC-169/176, PROC-004, `Looks.json`, `resident_wardrobe`, `resident_hair`, and `resident_loads`. All §10 editor-review evidence is present (`01`–`08`, `a`–`c`); removal is N/A (model 16 has no removable load).
>
> **First-sight revisions & inherited traits:** Control `16` confirms the smudged face, hard hairline, bent left wrist, rear scabbard pass, warm night skin cast, and blown-out rainy forehead (`c` bottom) are inherited. `b` bottom is forced LOD0–2 on 67 (not duplicate captures), and `a` col 3's pale mantle edge is wear 3.
>
> **Category verdicts:**
> - **Cloth (`PASS`):** All 14 variants cleanly separate coat, layer, and trim while keeping throat linen, leather, bronze, wood, and skin undyed; light (`01t`, `02b`, `05t`) and dark (`01b`, `03b`, `06b`, `08t`) garments retain matte weave and shading in both lights. Noon `90` (`06b`) separates deep petrol-teal coat, dusty-rose mantle/cuffs/underpanel, slate-grey scarf/sash, and reserved pale throat linen cleanly.
> - **Hair (`PASS`):** `a` confirms black (`67`), chestnut (`123`), and greying (`107`) strands, roots, and matched/lifted brows with zero lid bleed; greying (`02t/b`, `05t/b`) reads silver-grey at noon and pale ash-grey at night at 4.5 m on Epic and Low.
> - **Skin (`PASS`):** Subtle `weather` (-1..+2) shift (`a`, `c`) preserves painted depth, eyes, and lips.
> - **Wear (`PASS`):** Wear 1 hem dust reads clearly on `188` (`08t`) and subtly on `300`/`67`/`228`/`302`; wear 2 shoulder fade reads clearly on `301`/`298`/`221`; wear 3 hip/elbow rub reads on `297`/`140`/`107` (`a` col 3, slightly soft/warm on dark teal) while preserving weave.
> - **Gear (`PASS`), Removal (`NA`), Stature (`PASS`):** Retained sword/belt/boots match control `16`; 97–103% scaling (`04t`/`07t` vs `03b`/`06t`, `b` top) stays planted.
> - **Wet/LOD (`PASS`):** `c` bottom `67` matches control `16` rain response on Epic and Low; `b` bottom LOD0–2 holds silhouette and dyes.
> - **Direction (`PASS`):** Muted matte palettes fit Dark wuxia.
>
> **Distinctness (105 pairs — `FAIL`):** 104 of 105 pairs pass across all four settings—the other 22 listed pairs and all 82 unlisted pairs pass (tightest passing night pairs `123/299` `04t`/`07t`, `221/298` `05t`/`02b`, `300/301` `02t`/`01t` remain separable by coat value/hue, mantle brightness, scarf, or hair). **`16/188` (`03t`/`08t`) fails** in Epic night (marginal) and Low night: warm lamps collapse `188`'s denim coat into `16`'s dark slate coat alongside matching dark mantles and ochre scarves/sashes. **Remedy:** shift `188`'s coat value/hue or swap its ochre trim/dark mantle contrast.
>
> **Overall:** `FAIL` (sole blocker: `16/188` night distinctness).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 228/188=PASS 90/298=PASS 16/221=PASS 16/188=FAIL 123/298=PASS 16/67=PASS 107/221=PASS 107/228=PASS 221/228=PASS 297/301=PASS 298/300=PASS 16/297=PASS 67/300=PASS 107/298=PASS 123/297=PASS 123/300=PASS 123/301=PASS 221/298=PASS 228/298=PASS 297/300=PASS 300/301=PASS 67/123=PASS 107/297=PASS

## R20 · model 18

> **Model 18 (Weaver) · `c136feef` (`VERSION 0.3.0`, clean tree)**
> Governing constraints: ART-050, AC-022, Tech Spec §10, T-ART-26, DEC-169/176/180, PROC-004 (traced `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `garments.json`, `r18`, runtime/tests). All §10 evidence is present; scope is editor surface review only (packaged play/crowd spacing separate; `304` `wear=1` judged at player distance per §10).
>
> **Control & first-sight updates:** `standing/18` shows the ear contour, inner-left collar serration, shared face/patch, posture, and shuttle grip are inherited (DEC-176/180), not regressions. `b` bottom is clean forced LOD0–2 on `197` (not duplicates); `d` right's cropped bun is hip-load framing.
>
> **Targeted checks:**
> - **Collar (`160`, `197`, `201` vs `standing/18`):** Outer ash collar stays neutral (`keep`) with no jacket bleed (`a`); the serrated inner-left fold matches `standing/18`.
> - **`160` armhole, brows, temples:** Upper armholes show clean umber cloth and matched stitches without plum bleed or pinch (`a`, `b`, `d`). Temples have clean grey cards over matched roots; brows soften to muted warm grey-brown versus `standing/18` and `201` with no lid spill (`a`, `d`).
>
> **Category verdicts:**
> - **Distinctness (PASS · 91/91):** All 14 rows (`01t`–`07b`) separate across Epic/Low noon and night (0 unresolved pairs). All 12 named pairs pass (`144/189` holds via olive-green vs maroon-plum jacket at night; `112/160` via cool-slate vs umber jacket, ochre vs teal trim, hair, height; `179/304` via brown/tan vs rust/darker-brown and kit; `18` via pale apron). All remaining 79 unlisted combinations pass across all four settings.
> - **Cloth (PASS):** Matte weave, folds, and light/dark cloth match `standing/18` in noon/night; dyes exclude skin, hair, metal, shoes, patch, collar, gear.
> - **Hair (PASS):** Black (`201`), chestnut (`197`), and greying (`160`) keep matched roots, sheen, and player-distance greying on Epic/Low (`205`, `160`, `179`, `304`, `18`).
> - **Skin (PASS):** Weathering (`201=-1`, `18=0`, `160=+1`, `197=+2`) progresses subtly with intact eyes, lips, and painted depth (`a`).
> - **Wear (PASS):** `wear=1` dusty skirt (`304`, `05t`), `wear=2` sun-faded shoulders (`197` in `a`/`b`/`d`; `174`, `184`), and `wear=3` rubbed elbows/hips (`160` in `a`/`d`; `205`, `179`, `144`) read credibly.
> - **Gear & Removal (PASS / PASS):** Shuttle, thread, and full kits (`d` left) stay untinted; kit and leather loop remove cleanly on `197` (`b`, `d`) and all `carry=1` rows without ghosts.
> - **Stature (PASS):** Uniform 97–103% height (`a`, `b`, `d`, `01`–`07`) stays grounded at soles.
> - **Wet & LOD (PASS):** Rain darkening/sheen on `197` matches `18` on Epic/Low (`c`); LOD0–2 hold dyes, patch, hair, and removal (`b`).
> - **Direction (PASS):** Muted Song/Jiangnan palettes and wear fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 197/160=PASS 179/304=PASS 18/160=PASS 18/153=PASS 18/179=PASS 112/160=PASS 153/179=PASS 112/197=PASS 144/189=PASS 144/197=PASS 160/184=PASS 189/197=PASS

## R21 · model 19

> **Baseline & governance:** Clean checkout at `c136feef` (`VERSION` 0.3.0). Governed by ART-050, AC-022, v0.4.0 technical spec §10, T-ART-26, DEC-169, DEC-176, DEC-180, and PROC-004, traced across `Looks.json`, wardrobe/hair/load shaders, masks, `r19`, and actor code. Representative §10 coverage is complete; packaged Stage C play, motion, and crowd spacing remain outside this editor slice.
>
> **Changed from first sight:** Control `19` confirms `03b` is the approved original (DEC-180), so its dark values, belt-roll sash overlap (`d` left), drill gloss, apron edge, and night skin sheen (`c` top) are inherited. `b` bottom shows forced LOD0–2 on `69`, not duplicate captures. Belt-roll omission (`d` right, `b` top-right) now passes cleanly.
>
> **Decisions (all PASS):**
> - **Cloth:** Clean dye separation on `01t`–`07b`, `a`, `b`, `d`; zero bleed onto skin, hair, cap, apron, jar, or drill. Light (`02b`, `04b`, `05b`) and dark (`01t`, `01b`, `02t`, `06b`, `07t`) panels keep matte weave and folds in noon and lamp light.
> - **Hair:** All three modes read cleanly in `a` (`69` black, `26` chestnut, `109` greying) with matched brows, roots, and nape (`b` top). Greying (`02b`, `03t`, `04b`, `06t`, `07t`, `07b`) stays readable at 4.5 m across all four settings.
> - **Skin:** Subtle weathering steps from `109` (−1) to `69` (+1) and `26` (+2) in `a`, preserving eyes, lids, lips, and painted depth.
> - **Wear:** Visible and weave-faithful: wear 1 dusty shins (`02t`), wear 2 sun-faded shoulders (`04b`, `06t`), wear 3 rubbed hips/elbows (`b` top-right, `a` col1/2, `01t`, `01b`, `02b`, `04t`, `06b`, `07b`).
> - **Gear & removal:** Retained jar, drill, apron, and full rolls match `19` (`d` left). Light-load rows (`01t`, `01b`, `03t`, `04t`, `04b`, `05t`, `06t`) cleanly omit the belt roll and shadow (`b` top/bottom, `c` bottom, `d` right).
> - **Stature:** 97–103% range (`03t`/`06t` vs `04t`/`06b`) stays grounded.
> - **Wet/LOD:** `69` matches `19`'s rain darkening on Epic/Low (`c` bottom) and preserves dyes/omission across LOD0–2 (`b` bottom) and Low.
> - **Direction:** Muted matte palettes fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Distinctness (91/91 pairs PASS, 0 unresolved):** Every pair separates across Epic/Low noon and night by coat value/hue, pants, sash, beard, and load—including the closest checks (`196`/`305` lighter sage/plum/blue/light vs dark pine/brick/indigo/full; `54`/`69` bright teal/black pants vs deep teal/olive pants; `19`/`109` brown/dark sash vs plum/pale sash and cuffs). All 21 listed pairs (`220/177`, `118/196`, `54/19`, `109/118`, `109/196`, `19/39`, `19/26`, `26/305`, `19/109`, `19/305`, `54/69`, `54/158`, `158/192`, `109/177`, `196/305`, `32/305`, `26/196`, `32/196`, `26/32`, `39/305`, `26/39`) PASS, and all 70 remaining unlisted combinations PASS. **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 220/177=PASS 118/196=PASS 54/19=PASS 109/118=PASS 109/196=PASS 19/39=PASS 19/26=PASS 26/305=PASS 19/109=PASS 19/305=PASS 54/69=PASS 54/158=PASS 158/192=PASS 109/177=PASS 196/305=PASS 32/305=PASS 26/196=PASS 32/196=PASS 26/32=PASS 39/305=PASS 26/39=PASS

## R22 · model 21

> **Baseline & constraints:** Audited model 21 (Florist) at `c136feef` against standing control 21 (`684373f6e`), Dark wuxia lineup (`shuangjin-dark`), and both PBZ references (`field`, `street`) under DEC-169/176/180, PROC-004, ART-050, AC-022, §10, and T-ART-26. §10 editor coverage is complete; packaged and motion checks remain separate per §10.
>
> **Changed from first sight:** Control 21 confirms the loose lotus grip, strap-free basket, lower-neck crease, Low-noon face shadow, apron blotches/two-tone split (`03b` = original 21), and shared face/cut are inherited or permitted (DEC-176/180). `b` bottom trio is forced LOD0–2 on 141 (stable, not duplicates). Two real variant faults remain: greying brows and wear-3 sleeve rubbing.
>
> **Distinctness (`PASS`):** All 91 same-cut pairs read apart at 4.5 m across Epic/Low noon and night (`01t`–`07b`), with zero unresolved pairs. All 26 named pairs (listed in PAIRS below) and all 65 remaining unlisted combinations PASS. Closest night pairs (`37/307` `03t/06t`, `28/37` `02t/03t`, `21/181` `03b/05t`, `178/215` `01t/04t`) still separate cleanly by top/skirt hue, sash/hem value, or hair.
>
> **Categories:**
> - **Cloth (`PASS`):** Clean Body/Tile/Card masks protect kerchief, cream facing, cuffs, skin, hair, ankle wraps, shoes, and props (`01`–`07`, `a`–`c`). Light (`238`, `142`, `106`) and dark (`28`, `37`, `307`, `127`) garments hold matte weave and apron-over-skirt depth under both lights; darkest skirts sit deep in Low noon matching control GI.
> - **Hair (`FAIL`):** Black (`141`) and chestnut (`178`) strands, roots, and brows match (`a`–`c`); greying (`142` `02b`, `215` `04t`) reads clearly at 4.5 m in all four settings with silver roots (`a` right). Fault: `142` (`a` top-right) retains dark warm-brown painted brows under silver hair (model 21 is absent from `darkArch` in `resident_hair.py`). Remedy: add model 21 brow-arch greying for hair 3 and recheck `142`/`215`.
> - **Skin (`PASS`):** `-2..+2` weathering (`141`, `142`, `178` in `a`; `01`–`07`) shifts gently, keeping freckles, painted depth, and clean eyes/lips.
> - **Wear (`FAIL`):** Wear 1 hem dust reads clearly as pale silt along `307`'s (`06t`) dark lower pleats and subtly on `181`'s (`05t`) olive hem across all four settings. Wear 2 sun-fading lightens shoulders/upper back subtly (`178` `01t`/`a`/`b`, `37` `03t`, `155` `05b`). Wear 3 (`28` `02t`, `142` `02b`/`a`, `215` `04t`) shows faint hip rubbing beside the basket on `28`/`215`, vanishes into `142`'s tan apron, and is unreadable on shorter sleeves at 4.5 m and even in `142`'s 2 m view (`a` right). Remedy: boost/retarget wear-3 sleeve-edge and light-apron hip rub while preserving weave.
> - **Gear (`PASS`) / Removal (`NA`):** Retained wicker basket and lotus props match control `21` undyed everywhere; no removable item exists by design.
> - **Stature (`PASS`):** 97–103% scaling (`a`, `b`, `06`) stays grounded.
> - **Wet/LOD (`PASS`):** Rain darkening on `141` matches `21` on Epic/Low (`c` bottom); forced LOD0–2 (`b` bottom) stay stable.
> - **Direction (`PASS`):** Muted matte dyes fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Overall: FAIL** (remediate greying brows and wear-3 rubbing).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 238/127=PASS 238/21=PASS 28/238=PASS 178/238=PASS 106/238=PASS 28/307=PASS 178/307=PASS 106/307=PASS 37/307=PASS 28/215=PASS 37/102=PASS 102/178=PASS 106/127=PASS 106/141=PASS 106/215=PASS 127/141=PASS 127/215=PASS 127/307=PASS 141/215=PASS 141/307=PASS 215/307=PASS 21/307=PASS 178/215=PASS 21/28=PASS 28/141=PASS 21/141=PASS

## R23 · model 01

> **Baseline & Scope:** Clean revision `c136feef` (`VERSION` 0.3.0), model 01 (Porter), reviewed under ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, and PROC-004 against control `01`, Dark wuxia lineup, and field/street references; traced `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `looks.py`, masks, slots 12–25, and tests. §10 surface coverage is complete; packaged motion/crowds are out of scope, and wear-1/non-173 night close-ups are absent.
>
> **First-Sight Changes:** Control `01` shows crate-rope contact (`b` top), chest grip, rear sleeve, and matte cloth over puddles (`c` bottom) are inherited; `b` bottom's repeat is clean forced LOD0/1/2 continuity on 173. `c` top-left's jagged throat/bandana blotches are absent on control `01`, and night review exposes two collisions.
>
> **Distinctness (FAIL, 103/105 pass):** All 105 pairs separate on Epic/Low noon. On Epic/Low night, lamplight collapses `1/147` (`03b`/`07b`, dark olive tunics/trousers) and `72/147` (`06t`/`07b`, muted olive-taupe tunics, olive-grey trousers, dark trim). The other 31 listed pairs (`1/72` is close at Low night but separates via tunic value and russet vs dark sash) and all 72 unlisted combinations PASS across all four settings. Remedy: separate 147's trousers/tunic value and brighten its sash for night.
>
> **Cloth & 44 (PASS):** Masks cleanly isolate tunic, trousers, and trim across 01–08/`a`–`c`; skin, bandana, yoke, rope, inner collar, patch, wraps, and sandals stay undyed. On 44 (`05t`, Epic/Low noon), matte steel-blue tunic, pale ash-grey trousers, dark plum sash/cuffs, and undyed V-collar separate cleanly with intact weave. Light (`125`, `44`, `55`, `252`) and dark (`88`, `173`, `35`, `154`) garments match control shading in both lights.
>
> **Hair & Skin:** Exposed temples/nape separate black (`88`), chestnut (`35`), and greying (`173`) in `a`/`b` top without bleed (`hair=PASS`); `35` brows warm subtly, while `173` brows stay dark and the bandana hides front greying (`125`, `173`, `59`) at 4.5 m. Noon weathering (`-1` on `88` vs `+2` on `35`/`173` in `a`) reads subtly with intact depth, but `c` top-left (`173` night) has jagged dark blotches on lower throat and bandana forehead absent on control `01` (`skin=FAIL`). Remedy: fix 173 night shadow/VSM artifact and recapture `c`.
>
> **Wear, Gear, Stature, Wet/LOD, Direction:** Wear 2 (`55`, `173`) sun-fades upper sleeves below yoke; wear 3 (`252`, `35`, `125`, `152`, `159`, `44`) rubs hips/elbows (slightly pale on `44`/`252`); wear 1 (`251`, `72`, `147`) adds subtle dusty lower trouser cuffs at noon, faint on `251`/night (`wear=PASS`). Retained yoke, rope, crate, wraps, and sandals pass (`gear=PASS`); no removable item (`removal=NA`). Stature 97–103% stays grounded (`stature=PASS`). Rain (`c` bottom) matches control `1` on Epic/Low and LOD0/1/2 (`b` bottom) holds steady (`wetLod=PASS`). Muted matte palettes fit Dark wuxia (`direction=PASS`). Overall: **FAIL**.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=FAIL wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 1/44=PASS 88/59=PASS 1/147=FAIL 152/252=PASS 44/173=PASS 55/72=PASS 59/147=PASS 1/72=PASS 1/251=PASS 44/55=PASS 44/72=PASS 44/154=PASS 55/154=PASS 55/173=PASS 59/125=PASS 59/152=PASS 59/159=PASS 72/154=PASS 72/173=PASS 125/152=PASS 125/159=PASS 152/159=PASS 154/173=PASS 72/147=FAIL 35/44=PASS 88/152=PASS 88/147=PASS 88/154=PASS 147/152=PASS 152/154=PASS 147/154=PASS 59/72=PASS 55/59=PASS

## R24 · model 15

> **Baseline & scope:** Clean `c136feef3` (`VERSION 0.3.0`) reviewed against `DEC-169`/`176`/`180`, `PROC-004`, `ART-050`, `AC-022`, tech spec §10/`T-ART-26`, `character-art`, `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, tooling, `MurimResidentLook`, and tests. Coverage meets §10 (`01`–`07`, `a`–`d`, control `15`, `shuangjin-dark`, `field`, `street`); viewport JSONs, motion, and packaged play lie outside this editor packet.
>
> **Changed from first sight:** Control `15` shows the right-earlobe dot, jagged hairline, stiff rear hand, rigid skirt slit, dark brows on grey hair, and shared face/pose/patch are inherited (`DEC-180`/`176`). `b` bottom is confirmed as forced LOD0/1/2. Rechecking `292/296` (`05b`/`03b`) and `139/204` (`02t`/`07b`) confirms inverted skirt/coat luminance separates them in all four settings; dark coats retain fold modeling at night.
>
> **Collar (`97`) & rubbed cloth (`132`, `296`):** Against `15`, `97`'s inner collar (`a`, `c`, `06t`) dyes cleanly to navy matching its skirt with no undyed fold gap or skin bleed, preserving seam shadow at noon and night. Conversely, `wear=3` on `132` (`02b`, `d` left) and `296` (`03b`, `d` right) is invisible at 4.5 m across all four settings and illegible at 2 m (`d`): the sash/cord hide the waist zone and elbows show no rub beyond ambient shading.
>
> **Decisions:**
> - **Distinctness (PASS):** All 91 same-cut pairs—all 28 listed plus all 63 unlisted combinations—read apart across Epic/Low noon and night (0 unresolved; closest at Low night are `82/294` and `70/295`, still separated by coat hue/value and skirt warmth).
> - **Dyes/masks (PASS):** Clean masks (`01`–`07`, `a`–`d`), no bleed; light (`70`, `82`, `139`, `15`) and dark (`122`, `132`, `295`, `200`, `204`) cloth keep weave/shading under both lights; `05t` matches `15`.
> - **Hair (PASS):** Black, chestnut, greying match roots/brows to `15` (`a`–`d`); greying reads clearly at 4.5 m in all four settings (`01t`, `01b`, `03b`, `05b`).
> - **Skin (PASS):** Weathering `-1`..`+2` (`a`, `d`) reads subtly with painted depth and clear eyes/lips intact.
> - **Wear (FAIL):** `wear=1` dust reads on `97` (`06t`, `b`, `c`) and `292` (`05b`, subtler on rust `294`); `wear=2` sun-fade reads on `82` (`03t`, `a`) and `204` (`07b`); `wear=3` fails on `132`/`296` (`02b`, `03b`, `d`). *Remedy:* move/strengthen model 15 `wear=3` below the sash onto hip panels and posed elbow folds clear of wrist wraps.
> - **Equipment/Removal (PASS/NA):** Retained staff, grip, wraps, cord, patch, shoes, pin stay untouched/grounded; no removable item (`NA`).
> - **Stature (PASS):** 97–103% scaling (`a`–`d`, `01`–`07`) stays grounded.
> - **Wet/LOD (PASS):** `97` matches `15` rain response on Epic/Low (`c`); LOD0/1/2 (`b`) hold dye, dust, patch, silhouette.
> - **Dark wuxia (PASS):** Muted matte palettes match `DEC-169`, `shuangjin-dark`, `field`, `street`.
>
> **Overall:** **FAIL** (`wear=3` invisibility on `132`/`296`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 204/70=PASS 293/122=PASS 97/70=PASS 15/70=PASS 122/294=PASS 82/294=PASS 70/200=PASS 70/295=PASS 97/132=PASS 97/204=PASS 132/296=PASS 139/200=PASS 293/296=PASS 15/204=PASS 139/204=PASS 200/204=PASS 97/296=PASS 292/296=PASS 122/132=PASS 122/200=PASS 122/292=PASS 122/295=PASS 132/200=PASS 132/292=PASS 132/295=PASS 200/292=PASS 200/295=PASS 292/295=PASS
