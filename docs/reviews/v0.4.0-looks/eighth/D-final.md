# Designer · comparisons

[Study](README.md) · [Reading key](capture.json) · [Receipt hashes](notes.json)

Each entry quotes an independent session. Local file links and checkout prefixes are omitted. Model numbers are supplied for the record.

## D01 · model 06

> **Baseline & scope:** Clean `c136feef` (`VERSION 0.3.0`) reviewed against `ART-050`, `AC-022`, §10, `T-ART-26`, `DEC-169`/`176`/`180`, `PROC-004`, and `character-art.md`, tracing `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `garment_charts`/`garment_masks`, `MurimResidentLook`/`Actor`, and tests. Required §10 coverage for cut 06 is complete (no missing evidence; optional-load removal is N/A because the creel loses its lining at LOD1).
>
> **Changed from first sight:** Control `06` (`04b=6`) proves the olive-tan oilcloth apron, pale knees, brim-band, mustache patch, Low-noon/rain under-brim face darkening, and 2850K lamp blue-to-olive shift are inherited, not look faults. `b` bottom is forced LOD0–2 on `74` (clean continuity, not duplicates), and closer night inspection clears initial `74/266`, `190/268`, and `30/149` concerns.
>
> **Apron & cloth (`PASS`):** Across `01t–07b`, `a`, `b`, and `c`, the reserved oilcloth/leather apron keeps its weathered sheen and crisp boundary over dyed smock, trim/sash, and trousers with zero dye bleed onto apron, skin, hat, rope, creel, wraps, or shoes. Light (`04t=266`, `02b=265`, `06b=74` trousers) and dark (`06b=74`, `07t=190`, `05t=269`, `05b=193`) cloth hold folds across Epic/Low noon and night; `74`'s warm-lamp shift matches control `06`.
>
> **Group distinctness (`PASS`):** All 91 same-cut pairs (0 unresolved)—all 18 listed pairs and all 73 remaining unlisted combinations—pass across all four settings. Tightest night pairs still separate cleanly: `6/269` (olive/charcoal vs cocoa/taupe), `74/193` (olive-charcoal/green trim vs mahogany), `149/267` (ochre/dark-green vs rust/taupe), `6/190` (dark vs pale sash/lighter trousers), `172/268` (khaki/dark sash vs moss/pale sash), `74/84`, and `149/235`.
>
> **Other checks:**
> - **Hair (`PASS`):** `a` (`74` black, `84` chestnut, `172` greying), `b` backs, and `c` night match roots, temples, brows, and mustache cleanly; greying reads at player distance on `04t=266`, `03b=235`, `07b=172` (clearer on Epic/rear, brim-shaded on Low like `6`).
> - **Skin (`PASS`):** Subtle weathering separates `74` (+2), `172` (+1), `6` (0), `84` (-1) in `a`/`c` with intact painted depth and clean eyes/lips.
> - **Wear (`PASS`):** Wear 1 dusty shins visibly warm `02t=267` vs matched-grey `07t=190` (`04t=266` consistent); Wear 2 softly fades shoulders (`03t=268`, `07t=190`, `02b=265`, `06t=30`); Wear 3 shows believable elbow/hip rub in `a`/`b`/`c` (`74`, `84`, `172`) and subtle player-lens lift (`01b`, `03b`, `05t`, `06b`, `07b`).
> - **Gear (`PASS`) / Removal (`NA`):** Hat, creel, leaves, rope, toggle, packet, wraps, and shoes stay intact.
> - **Stature (`PASS`):** 97–103% scaling reads clearly (`a`, `b`: `74` over `84`, `172`) with planted soles.
> - **Wet/LOD (`PASS`):** `b` LOD0–2 stays seamless; `c` rain on `74` matches control `6` on Epic and Low.
> - **Direction (`PASS`):** Grounded matte dyes and working wear align with `shuangjin-dark`, `field`, and `street`.
>
> **Overall:** `PASS`.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 172/269=PASS 6/74=PASS 6/269=PASS 84/235=PASS 6/266=PASS 235/268=PASS 172/268=PASS 6/190=PASS 6/235=PASS 74/269=PASS 193/266=PASS 74/193=PASS 190/268=PASS 30/149=PASS 74/266=PASS 149/267=PASS 6/265=PASS 74/265=PASS

## D02 · model 18

> **Repo & scope:** Checked `c136feef` (clean tree, VERSION 0.3.0), ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004, `character-art`, `Looks.json`, wardrobe/hair/loads shaders, `MurimResidentLook.cpp`, and 34 passing tests. Governing constraints: DEC-169 Dark wuxia, DEC-176 distinctness across all four settings, §10 coverage, and control parity with `18`. Unavailable/out-of-scope: packaged play, motion, and crowd spacing (editor surface review; `304` wear=1 has `05t` only, still readable).
>
> **Collar & 160:** On `a` vs `18`, the jagged inner-left collar seam on `201`/`197`/`160` matches `18` (inherited); collars stay undyed with no bleed. `160`'s upper armhole (`a`, `b`, `d`) shows continuous umber cloth with no plum leak or mask break, while soft elbow rub sits lower on the sleeve (`d`). `160`'s temples blend silver strands/roots cleanly; brows lift from `18`'s charcoal to softer warm grey-taupe without harsh edges.
>
> **Distinctness (91 pairs): PASS.** Zero unresolved pairs across `01t`–`07b` in Epic/Low noon and night. All 12 listed pairs pass (`197/160`, `179/304`, `18/160`, `18/153`, `18/179`, `112/160`, `153/179`, `112/197`, `144/189`, `144/197`, `160/184`, `189/197`), and all 79 remaining unlisted combinations pass. Tightest night pair is `144/189` (`04b`/`01t`), yet olive-green vs burgundy-plum tunics stay separable even on Low night; `205/174` (`02t`/`03t`) splits via value inversion, hair, and kit.
>
> **Checks:**
> - **Cloth (PASS):** `01`–`07`, `a`–`d` vary main/layer/trim cleanly, keeping weave, collar, patch, shoes, and tools intact; light dyes (`179`, `197`, `153`) stay matte at noon and dark skirts match `18` at night.
> - **Hair (PASS):** Black (`201`), chestnut (`197`), and greying (`160`) hold clean roots/brows (`a`–`d`); greying (`205`, `160`, `179`, `304`) reads clearly at 4.5 m day/night.
> - **Skin (PASS):** Weathering `-1` (`201`) to `+2` (`197`) shifts face/hands subtly (`a`, `d`), preserving depth and eyes.
> - **Wear (PASS):** Visible hem dust (`304`, `05t` dusted lower skirt/hem), sun-faded shoulders (`197` in `a`/`b`/`d`; `174`/`184`), and elbow/hip rub (`160` in `d`/`a`; `205`/`179`/`144`).
> - **Gear/removal (PASS/PASS):** Shuttle, thread, and full kits stay undyed (`d`-left); light loads (`197` in `b`/`d`, 7 rows) cleanly drop kit and shadow.
> - **Stature (PASS):** 97–103% reads cleanly (`a`–`d`), soles grounded (`d`-right bun crop is framing).
> - **Wet/LOD (PASS):** `197` matches `18`'s matte rain response on Epic/Low (`c`) and holds steady across LOD0–2 (`b`).
> - **Dark wuxia (PASS):** Matte Jiangnan palettes fit `shuangjin-dark`, `street`, and `field`.
>
> **Changed from first sight:** Collar seam, bun ring, night face warmth, frown, and grip are inherited from `18`; `b`-bottom confirms LOD0–2 continuity; `197` stature is intentional; §10 coverage is met. **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 197/160=PASS 179/304=PASS 18/160=PASS 18/153=PASS 18/179=PASS 112/160=PASS 153/179=PASS 112/197=PASS 144/189=PASS 144/197=PASS 160/184=PASS 189/197=PASS

## D03 · model 19

> **Baseline & governance:** Clean checkout `c136feef` (`VERSION` 0.3.0). Judged under ART-050, AC-022, tech spec §10, T-ART-26, DEC-169/176/180, PROC-004, and pinned `character-art.md`. All §10 editor evidence for model 19 is present (packaged play/crowd spacing stay outside §10). `03b` (19) matches `standing/19` across all four settings without regression.
>
> **Changed from first sight:** `03b` is the DEC-180 control, so dark crush, Low-noon face shadow, glossy whorl, cap folds, brow edges, and stiff apron corner are inherited. `b` bottom is forced LOD0/1/2 on 69 (seamless continuity, not triplication); `b`'s right edge is montage padding. Under DEC-176, `54/69` (`03t`/`01t`) and `305` (`02t`) separate cleanly.
>
> **Distinctness (PASS, all 91 pairs, 0 unresolved):** Across Epic/Low noon and night (`01`–`07`), all 21 listed pairs (220/177, 118/196, 54/19, 109/118, 109/196, 19/39, 19/26, 26/305, 19/109, 19/305, 54/69, 54/158, 158/192, 109/177, 196/305, 32/305, 26/196, 32/196, 26/32, 39/305, 26/39) and all 70 remaining unlisted same-cut pairs PASS; none are indistinguishable. Closest pairs hold in all four settings: `54/69` (coat lightness, black vs olive trousers, beard), `158/192` (warm-lamp coats converge, separated by cinnamon vs navy sash, blue vs olive trousers, load), `26/32` and `32/305` (khaki vs blue vs brown trousers), `19/39`, `19/109`, `19/305` (coat value/hue, pale sash on `109`, beard).
>
> - **Cloth (PASS):** Clean masks (`01`–`07`, `a`, `b`, `d`); no bleed onto skin, apron, patches, jar, drill, or roll. Matte weave/folds match `standing/19` on light (`192`, `158`, `39`) and dark (`69`, `118`, `305`, `109`) dyes across both lights.
> - **Hair (PASS):** `a` and `b` top confirm clean black (`69`), chestnut (`26`), greying (`109`) strands, roots, brows, and nape; night `69` (`c`) stays dark. Greying (`192`, `54`, `158`, `220`, `109`, `32`) reads at 4.5 m.
> - **Skin (PASS):** `a` shows subtle `-1` (`109`) to `+1`/`+2` (`69`/`26`) shift vs `standing/19`, keeping painted depth, eyes, and lips.
> - **Wear (PASS):** Subtle hem/shin dust on `305` (`02t`, wear 1); clear sun-faded shoulders on `158`/`220` (`04b`/`06t`, wear 2); rubbed elbows and upper back hips on wear-3 looks (`69`, `26`, `118`, `192`, `196`, `32`; `a`, `b`, `d`).
> - **Gear / removal (PASS / PASS):** Jar, drill, apron, and `load=0` rolls stay intact; `d`, `b`, and `load=1` rows remove the belt roll cleanly with continuous sash/apron.
> - **Stature (PASS):** 97–103% (`54`/`220` vs `196`/`26`) scales about grounded soles.
> - **Wet/LOD (PASS):** Rainy `69` matches `19` on Epic/Low (`c`); LOD0/1/2 (`b`) keep silhouette, dye, and removal.
> - **Direction (PASS):** Matte palettes and work wear fit `shuangjin-dark`, `field`, `street`.
>
> **Overall: PASS** for model 19.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 220/177=PASS 118/196=PASS 54/19=PASS 109/118=PASS 109/196=PASS 19/39=PASS 19/26=PASS 26/305=PASS 19/109=PASS 19/305=PASS 54/69=PASS 54/158=PASS 158/192=PASS 109/177=PASS 196/305=PASS 32/305=PASS 26/196=PASS 32/196=PASS 26/32=PASS 39/305=PASS 26/39=PASS

## D04 · model 16

> **Baseline & Coverage.** Audited clean checkout `c136feef` (`VERSION` 0.3.0) against ART-050, AC-022, tech spec §10, T-ART-26, DEC-169/176/180, PROC-004, `character-art.md`, `Looks.json`, `resident_wardrobe.py`, `resident_hair.py`, and `resident_loads.py`. Required §10 evidence for model 16 is complete across 01–08, a–c, and control 16 (removal N/A; packaged play and crowd spacing stay outside editor surface scope).
>
> **Changed from First Sight.** Against control 16, reused face/blemishes (allowed by DEC-176), hairline contour, left-hand/mantle contact, and bright overcast rain face exposure (c) are inherited; b’s bottom trio is forced LOD0–2 confirming continuity; height differences (a, b) are intended 97–103% scaling.
>
> **Category Decisions.**
> - **Cloth (PASS):** All 15 rows preserve matte weave, reserved pale neckband, and clean mask isolation off skin, leather, metal, and gear across light/dark garments, both lights, and both presets. On 90 (06b noon), deep teal coat, dusty madder mantle/wraps/under-hem, cool grey scarf/sash, and undyed throat cloth separate cleanly and hold at night.
> - **Hair (PASS):** Black (67), chestnut (123), and greying (107) in a match roots and brows cleanly without lid bleed; greying remains legible at 4.5 m noon/night on 300, 298, 221, 107.
> - **Skin (PASS):** Slight weathering (−1 on 123 to +2 on 67 in a, c) keeps painted depth and clean eyes/lips.
> - **Wear (FAIL):** Wear 1 dusty hems (02t/03b/06t/07b/08t) and wear 2 sun-faded shoulders (01t/02b/05t) look grounded, but wear 3 (297 01b, 140 04b, 107 05b) leaves symmetric chalky-noon and glaring warm-olive/brown night blotches on both front hips and elbows. Remedy: add a model-16 wear-3 branch localizing rub to the left scabbard hip and lowering the warm additive lift.
> - **Gear (PASS) / Removal (NA) / Stature (PASS):** Retained sword, scabbard, belt, and boots stay undyed and seated; 97–103% scale keeps planted soles.
> - **Wet/LOD (PASS):** Rainy 67 (c Epic/Low) matches control 16’s damp darkening and sheen; forced LOD0–2 (b) holds silhouette and dyes.
> - **Direction (PASS):** Restrained matte palettes and travel silhouette fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Distinctness (FAIL — 100/105 pass).** Five pairs fail: **221/298** (05t/02b, all 4 settings—near-twin grey hair, cream mantle, dark scarf, olive coats); **16/188** (03t/08t, Epic/Low night—charcoal coat, dark mantle, ochre scarf merge); **300/301** (02t/01t, Epic/Low night—plum/cedar coats and lavender/clay mantles converge); **107/297** (05b/01b, Epic/Low night—green-on-green panels and wear-3 blotches merge); plus unlisted **123/299** (04t/07t, Epic/Low night—pewter warms toward clay beside matching rust mantles). The other 19 listed pairs and all remaining 81 unlisted pairs PASS across all four settings. Remedy: widen night main/layer separation in `look_outfits.py`.
>
> **Overall:** FAIL.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 228/188=PASS 90/298=PASS 16/221=PASS 16/188=FAIL 123/298=PASS 16/67=PASS 107/221=PASS 107/228=PASS 221/228=PASS 297/301=PASS 298/300=PASS 16/297=PASS 67/300=PASS 107/298=PASS 123/297=PASS 123/300=PASS 123/301=PASS 221/298=FAIL 228/298=PASS 297/300=PASS 300/301=FAIL 67/123=PASS 107/297=FAIL 123/299=FAIL

## D05 · model 14

> **Baseline & scope.** Verified clean `c136feef3` (`VERSION` 0.3.0; `Looks.json`, `garments.json`, and `game.json` stamps match shader sources). Governed by ART-050, AC-022, Tech Spec §10, T-ART-26, DEC-169/176/180, PROC-004, and `character-art.md`. All §10 coverage is present (`01`–`07`, `a`–`d`) for editor surface review (packaged play remains separate). Control `14.png` matches `03t` across all four settings.
>
> **Changed from first sight.** `14.png` confirms the unlit night lantern, brush-tip mark, brow pads/hairline step, and skirt-fold sheen are inherited DEC-180 details. `b` bottom is seamless forced LOD0/1/2 on `89`, not duplicate captures. Full-setting checks resolve `91/225` (`04`) and `134/212` (`07b`/`01t`) via inverted sash/apron values, while isolating `93/212` at night and invisible wear-3 rubbing.
>
> **Trousers & cloth (`PASS`).** On all 13 variants (`01`–`07`, `b`, `d`), trouser legs take the `main` coat dye and separate cleanly beneath the `layer` apron with zero bleed onto skin, cuffs, neckband, gaiters, leather, metal, or patches. Light aprons (`89`, `50`, `108`, `91`) hold weave without clipping; dark cloth (`212`, `93`, `85`, `218`, `134`) matches `14.png` shading at noon and night.
>
> **Hair (`PASS`), skin (`PASS`), wear (`FAIL`).** All three hair modes read cleanly at 4.5 m and in `a`/`b`/`c`; roots and glazed brows match without halos, and greying (`89`, `91`, `93`, `111`, `212`, `218`) stays distinct from black, chestnut, and `14`'s white. Skin (`-2..+2`, `a`) shifts subtly while keeping painted depth. Wear-2 (`111`, `05t`) clearly sun-fades shoulders and wear-1 (`291`, `05b`) subtly dusts lower shins, but wear-3 (`93` `02b`, `108` `03b`, `91` `04t`, `225` `04b`/`a`/`b`/`d`) is invisible against wear-0 (`89`, `50`). Remedy: strengthen and shift model 14's rub onto exposed upper sleeves and apron folds clear of cuffs, sash, and pouch.
>
> **Gear (`PASS`), removal (`PASS`), stature (`PASS`), wet/LOD (`PASS`), direction (`PASS`).** Cross-belt, brass ring, lantern, brush, and full pouches stay intact; light loads cleanly omit the pouch and tools with no gap or ghost shadow (`b`, `d`). Heights (97–103%, `04`/`05`) scale cleanly from planted soles. Rain on `89` matches `14` on Epic/Low (`c`); LOD0/1/2 (`b`) is seamless. Palettes fit Dark wuxia (`shuangjin-dark.png`, `field.webp`, `street.webp`).
>
> **Distinctness (`FAIL`).** Of 91 same-cut pairs, 90 PASS (all 78 unlisted combinations PASS) and 1 FAILS: `93/212` (`02b`/`01t`) separates at noon but collapses on Low night (borderline Epic night) into matching dark coat/apron, pale sash/wraps, and greying hair. Remedy: diverge apron value or sash contrast on `93` or `212` under lamplight. Named pairs: all PASS except `93/212` FAIL. Overall: **FAIL**.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 85/93=PASS 14/225=PASS 14/85=PASS 85/111=PASS 50/93=PASS 93/111=PASS 14/111=PASS 14/134=PASS 91/225=PASS 93/212=FAIL 14/50=PASS 134/212=PASS 93/218=PASS

## D06 · model 17

> **Baseline & First-Sight Changes**
> Reviewed clean `c136feef` (`VERSION` 0.3.0) against DEC-169/176/180, PROC-004, ART-050, AC-022, §10/T-ART-26, `character-art`, `Looks.json`, `resident_wardrobe`/`hair`/`loads`, C++ callers and passing tests (34/34). §10 coverage is complete; load removal is N/A on model 17. Against control `17`, first-sight issues—Low-noon brim shadow, warm night uplight/chin sheen, teeth/gaze, `03b` olive tones, bright rainy faces (`c` bottom)—are inherited (DEC-180), not variant regressions. `b` bottom confirms clean forced LOD0/1/2 on `303`.
>
> **Group Distinctness (91 Pairs) — PASS**
> All 91 same-cut pairs (all 22 listed comparisons and all 69 remaining unlisted pairs) **PASS** across Epic/Low noon and night; zero unresolved pairs. Closest night pairs stay distinct at 4.5m: `17/150` (`03b`/`01t`) via maroon sash, brown jacket, paler apron vs olive/grey hair; `78/145` (`06t`/`07b`) via ochre/blue sash vs russet/sage sash; `128/166` (`03t`/`02b`) via green-teal/charcoal apron vs slate/burgundy apron; `151/166`, `175/176`, `182/198` keep clear jacket/sash/hair contrast.
>
> **Category Verdicts**
> - **Cloth (`cloth`) — PASS:** Clean jacket/layer/trim masks (`01`–`07`, `a`, `b`); zero bleed onto skin, hair, hat, basket, fruit, ropes or wraps; light (`78`, `151`, `303`) and dark (`163`, `176`, `182`, `145`) garments keep matte weave in both lights/presets.
> - **Hair (`hair`) — PASS:** Black (`145`), chestnut (`303`), greying (`128`) match locks, brim roots, nape (`b`) and brows (`a`, `c` top) without haloing; greying reads at 4.5m in day/night/Low (`02b`, `03t`, `05t/b`, `06b`).
> - **Skin (`skin`) — PASS:** Slight `-1` cooling (`145`) and `+2` tan (`303`, `128`) vs `17` (`a`), preserving painted depth, eyes and lips.
> - **Wear (`wear`) — FAIL:** Wear 1 dusty shins read clearly on `303` (`07t`, `b` top-right). Wear 2 sun-fading reads subtly on dark shoulders (`163` `01b`, `176` `04t`, `157` `06b`), faintly on `78` (`06t`). Wear 3 rubbed hips/elbows are invisible on `150` (`01t`), `166` (`02b`), `128` (`03t`, `a`, `b` top-left) and `198` (`05b`)—unadjusted `z=93` sits under the sash and `x=47` misses model 17's shorter elbows. *Remedy:* add a model-17 branch in `resident_wardrobe` targeting hips below the sash and actual elbows, and lower wear-2 shoulder Z for `78`.
> - **Equipment (`gear` PASS / `removal` NA):** Retained hat, basket, fruit, ropes, wraps and grip match control `17`.
> - **Stature (`stature`) — PASS:** 97%–103% steps read cleanly (`01`–`07`, `a`, `b`) with grounded soles.
> - **Wet/LOD (`wetLod`) — PASS:** Rain response matches `17` on Epic/Low (`c` bottom); LOD0/1/2 on `303` (`b` bottom) hold silhouette and masks.
> - **Direction (`direction`) — PASS:** Grounded matte dyes fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Overall — FAIL** (solely due to invisible wear 3 on `01t`, `02b`, `03t`/`a`/`b`, `05b`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 145/182=PASS 175/176=PASS 182/198=PASS 128/166=PASS 17/128=PASS 17/176=PASS 17/303=PASS 17/145=PASS 78/145=PASS 78/176=PASS 128/145=PASS 128/176=PASS 145/176=PASS 151/166=PASS 176/303=PASS 17/150=PASS 128/150=PASS 150/176=PASS 78/150=PASS 145/150=PASS 78/128=PASS 17/78=PASS

## D07 · model 03

> **Repo & scope (`c136feef`, `VERSION 0.3.0`, clean):** Governed by `ART-050`, `AC-022`, `§10`, `T-ART-26`, `DEC-169/176`, and `PROC-004` (traced via `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `garment_masks`, `MurimResidentLook`). All §10 editor coverage for cut 03 is present (`01`–`07`, `a`–`d`, control `03`, lineup, field/street); packaged play and motion remain outside this static editor review (no coverage block).
>
> **Changed from first sight:** Control `03` confirms the hovering left hand, stiff grip, jagged headband rim, inward gaze, apron stains, and `165` topknot crop (`a`, 102% vs control 100%) are inherited. `b` bottom is clean forced LOD0–2 on `257`; `c` rain shading matches control `03`; `05b` (255) keeps shaded pegs (`carry=0`); per-pair night checks resolve earlier overlap doubts.
>
> **165 vs 257 (eyes/above) & 257 noon dye:** In `a`, both clear eyes/lids with matched roots down to the headband (no silver scalp band). `257` shows dense charcoal brows/crown and paler skin (`-1`); `165` shows warm chestnut crown/brows, warmer tanned skin (`+1`), and only a faint pale sunlit trace at the outer-left brow tip. `257`'s noon dye (`04b`, `a`, `b`, `d`) reads matte dark pine jacket, deeper pine trousers, and dark plum sash/inner band with crisp masks and zero bleed; its low value tightens Low-noon/night contrast yet keeps folds.
>
> **Decisions:**
> - **distinct (PASS):** All 91 same-cut pairs (0 unresolved)—all 24 listed pairs and all 67 remaining unlisted pairs—read apart across all four settings; narrowest Low-night pairs (`126/253` on `02b`/`05t`, `40/255` on `01t`/`05b`) still separate via sash and trousers.
> - **cloth (PASS):** Crisp masks protect collars, cuffs, leather, metal, and skin; light (`254`, `226`, `256`, `246`) and dark (`257`, `126`, `203`, `253`) garments hold matte folds in noon/night.
> - **hair (PASS):** Black, chestnut, and greying match roots/brows (`a`, `c`); greying (`01t`, `03b`, `05b`, `07b`) reads clearly at player distance by noon and warms at night like control `03`.
> - **skin (PASS):** `-1` to `+2` weathering reads subtly on face/chest/arms (`a`, `01`–`07`), clear of eyes/lips.
> - **wear (PASS):** Wear 1 dusts lower shins (`01b`, `05t` vs clean `07t`); wear 2 sun-fades shoulders (`01t`, `05b`, `07t`); wear 3 rubs outer elbows and side/rear hips (`02t`, `02b`, `03t`, `03b`, `06b`, `a`, `b`, `d`).
> - **gear & removal (PASS/PASS):** Adze, strap, tool roll, apron, and rivets stay intact (`01`–`07`, `b`, `d`); pegs/drift omit cleanly on all 6 light rows (`d`, `b`) without holes or stray shadows.
> - **stature (PASS):** 97%–103% scales visibly (`a`–`d`, `01`–`07`) with grounded soles.
> - **wetLod (PASS):** Rain darkening/sheen matches control `03` on Epic/Low (`c`); forced LOD0–2 on `257` holds silhouette, dyes, apron spots, and removal (`b`).
> - **direction (PASS):** Muted matte dyes and restrained trade wear fit `DEC-169` and target refs.
>
> **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 256/257=PASS 126/165=PASS 246/165=PASS 165/253=PASS 3/137=PASS 203/257=PASS 3/253=PASS 40/226=PASS 131/255=PASS 3/257=PASS 40/255=PASS 126/203=PASS 126/253=PASS 165/257=PASS 203/246=PASS 246/257=PASS 203/253=PASS 131/203=PASS 126/255=PASS 126/257=PASS 203/255=PASS 253/255=PASS 253/257=PASS 255/257=PASS

## D08 · model 01

> **Baseline & constraints:** Clean `c136feef` (`VERSION` 0.3.0); traced `Looks.json`, `resident_wardrobe`/`hair`/`loads`, `MurimResidentLook`, `ART-050`/`AC-022`/`§10`/`T-ART-26`/`DEC-169`/`176`/`180`/`PROC-004`. All §10 editor evidence for cut 01 is present (packaged play and crowd spacing lie outside this editor surface review).
>
> **Changes from first sight:** Standing control `01` confirms the loose rope grip, grey hem patch, fixed crate/gear, and noon cheek sheen are inherited (`DEC-180`), not regressions. `b`b shows forced LOD0–2 on `173` (continuous, not duplicate captures). Night pair failures narrow to three pairs.
>
> **44 (`05t`) noon dye & layering:** Matte slate-blue jacket, pale cool-stone trousers, and dark clove sash/cuffs hold crisp value contrast across Epic and Low noon without pastel washout; hip/elbow rub (`wear=3`) reads naturally while collar, patch, leather, ropes, and skin stay un-dyed.
>
> **Group distinctness (105 pairs) — FAIL:** All 105 pairs separate at noon, but three collapse under lamplight as warm light merges cool slate/lavender into murky olive-brown over matching dark olive-grey trousers: `1/147` (`03b`/`07b`, Epic/Low night), `1/72` (`03b`/`06t`, Low night, tight Epic night), and `72/147` (`06t`/`07b`, Epic/Low night). All other 30 listed pairs and all 72 unlisted combinations PASS across all four settings. Remedy: separate `72` and `147` in 2850 K trouser/tunic value.
>
> **Aspect verdicts:**
> - **cloth PASS:** Clean masks and matte fold depth across light (`44`, `125`, `252`) and dark (`88`, `152`, `173`, `154`) cloth; Low-night dark-trouser compression tracks control `03b`.
> - **hair FAIL:** Temples (`a`t) and nape (`b`t) separate black (`88`), chestnut (`35`), and greying (`173`), but `173`’s painted brow arch stays nearly black (`a`t-right, `c`t-left), mismatching silver temples, and greying is invisible from front at 4.5 m (`02b`, `05b`, `07t`, `c`b). Remedy: lift model 01’s grey brow arch/cards.
> - **skin FAIL:** Weathering `-1..+2` reads naturally in `a` off eyes/lips/hair, but `c`t-left shows a jagged dark blotch on `173`’s lower throat (with flat cap smudge) absent on control `01` night portrait. Remedy: fix night throat shadow/mask cutoff on `173`.
> - **wear PASS:** Hem dust (`wear=1`: `04t`, `06t`, `07b`), faded upper sleeves (`wear=2`: `05b`, `06b`, `a`b-right, `b`t-right), and hip/elbow rub (`wear=3`: `01b`, `02t`, `02b`, `03t`, `04b`, `05t`) read clearly; `wear=0` stays kept.
> - **gear PASS / removal NA:** No removable item; retained crate, pads, ropes, wraps, and sandals match control un-dyed (note `c`t-left cap smudge).
> - **stature PASS:** 97–103% steps cleanly (`a`, `b`t) with grounded soles.
> - **wetLod PASS:** Rainy `173` matches control `1` on Epic/Low (`c`b); forced LOD0–2 (`b`b) holds silhouette and dyes.
> - **direction PASS:** Grounded matte Dark wuxia palettes fit `shuangjin-dark`, `field`, and `street`.
>
> **Overall: FAIL** (`distinct`, `hair`, `skin`).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=FAIL skin=FAIL wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 1/44=PASS 88/59=PASS 1/147=FAIL 152/252=PASS 44/173=PASS 55/72=PASS 59/147=PASS 1/72=FAIL 1/251=PASS 44/55=PASS 44/72=PASS 44/154=PASS 55/154=PASS 55/173=PASS 59/125=PASS 59/152=PASS 59/159=PASS 72/154=PASS 72/173=PASS 125/152=PASS 125/159=PASS 152/159=PASS 154/173=PASS 72/147=FAIL 35/44=PASS 88/152=PASS 88/147=PASS 88/154=PASS 147/152=PASS 152/154=PASS 147/154=PASS 59/72=PASS 55/59=PASS

## D09 · model 08

> **Repo & scope:** Verified clean `c136feef` (VERSION 0.3.0) against ART-050, AC-022, spec §10, T-ART-26, DEC-161/169/176/180, PROC-004, pinned character-art, Looks.json, garments.json, wardrobe/hair/loads shaders, callers and tests. All §10 evidence for model 08 is present; no removable load exists (removal N/A).
>
> **Changed from first sight:** Standing control 08 clears three unaided flags as inherited DEC-180 details: 07b is original 8 (pale apron/dark trousers), cheek mottling and soft goatee edges match 08 portraits, and rear rack-to-sash contact matches 08 rear. Sheet b bottom's matching teal panels confirm seamless LOD0/1/2 on 230, and 02b's earthy lower-apron shift is assigned Wear 1. Against shuangjin-dark, dark matte 63, 86, 211, and tonal 230 fit Dark wuxia.
>
> **Distinctness (91 pairs): PASS.** All 25 listed pairs and all 66 unlisted combinations PASS across Epic/Low noon and night (zero unresolved pairs). Warm lamplight pulls cool cloth toward olive/brown (closest: 63/230, 113/230, 86/230, 86/117), yet all stay separable at 4.5m via top/bottom value polarity, lower hue, and sash contrast (63 dark sash/charcoal vs 230 tan sash/forest; 113 grey-olive/rust sash vs 230 olive/tan sash; 86 dark-top/light-bottom vs 230 light-top/dark-bottom; 117 warm brown/dark sash vs 86 dark green/pale sash).
>
> - **Cloth (PASS):** Masks isolate jacket, apron/trousers, and sash/band/cuffedge; cap, pale cuffs, collar, towel, rope, rack, and shoes stay undyed. Quilted ribs, folds, light (96, 51, 99) and dark (96, 117, 86, 63, 211) matte values hold across presets/lights.
> - **Hair (PASS):** Black (230, a/b/c), chestnut (99, a), and greying (187, a/b) keep matched roots, nape, beard, and darker brows without haloing; greying reads at night at 4.5m and subtly in noon eave shade like control 08.
> - **Skin (PASS):** Weathering -1/0/+2 (187/230/99 on a) shifts warmth subtly on exposed face/hands while keeping eyes and lips clean.
> - **Wear (PASS):** Wear 1 dusty hems/shins (02b/274), Wear 2 sun-faded shoulders (06t/211), and Wear 3 rubbed elbows/hips (03t/86, 04b/187, 05t/51, 05b/99, 06b/27) read naturally.
> - **Gear (PASS) / Removal (NA):** Chopsticks, towel, sling, and steamer rack stay intact and undyed matching 08.
> - **Stature (PASS):** 97–103% heights read clearly (a, b top, 01–07) with grounded soles.
> - **Wet/LOD (PASS):** Forced LOD0/1/2 on 230 (b bottom) shows no pop; rainy noon 230 matches 8's wet response on Epic/Low (c bottom).
> - **Direction (PASS):** Muted matte dyes and pale wrist framing align with shuangjin-dark, street, and field.
>
> **Overall: PASS** (model 08).
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 211/99=PASS 86/117=PASS 8/99=PASS 51/274=PASS 51/99=PASS 63/96=PASS 8/96=PASS 8/51=PASS 27/187=PASS 63/211=PASS 81/96=PASS 81/274=PASS 86/113=PASS 86/230=PASS 96/274=PASS 113/230=PASS 63/86=PASS 63/113=PASS 63/81=PASS 63/230=PASS 81/86=PASS 81/113=PASS 81/230=PASS 51/81=PASS 117/274=PASS

## D10 · model 07

> **Model 07 (Skein Dyer) — Independent Comparison (`c136feef3`, v0.3.0)**
>
> **Authority & coverage:** Governed by DEC-169, DEC-176, DEC-180, PROC-004, ART-050, AC-022, §10, and T-ART-26 (slots 12–25 across `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, and `MurimResidentActor`). All required §10/T-ART-26 evidence is present (`01`–`07`, `a`–`d`, `standing/07`); none is unavailable within this unpacked standing editor surface review.
>
> **Changed from first sight:** `01b` (7) is the approved standing control, so its mottled apron, dim navy depth, blue-dyed hands, kinked skein, single-strap yoke/skeins, headscarf, and shared face are inherited. Apparent chestnut height bias was 97–103% scaling (`a`, `b`, `d`); missing back sticks on `38` are intended paddle removal (`b`, `d`); `b`’s bottom row is forced LOD0–2 on `38`.
>
> **Decisions:**
> - **Distinctness (PASS):** All 91 same-cut pairs (0 unresolved) separate at 4.5 m across Epic/Low noon and night (`01`–`07`). All 31 named pairs PASS (273/227, 7/270, 202/273, 180/247, 38/270, 38/273, 227/272, 270/273, 171/227, 7/164, 7/180, 7/227, 7/247, 7/272, 38/164, 38/202, 38/271, 164/202, 171/273, 180/227, 227/247, 164/227, 164/271, 164/273, 202/227, 202/271, 227/271, 38/227, 271/273, 162/273, 162/270). All 60 remaining unlisted combinations PASS, with no other indistinguishable pairs (tightest night pairings—38/271, 164/271, 7/270, 247/270—still separate by collar/sash value, apron warmth, and hair).
> - **Cloth (PASS):** Masks isolate dress, apron/trousers, and trim cleanly with weave intact and zero bleed onto skin, hair, cap, rope, skeins, or shoes (`01`–`07`, `a`–`d`). Light (`03b`, `07b`) and dark (`03t`, `05b`, `06b`, `07t`) garments hold shading under both lights without crushing past `01b`.
> - **Hair (PASS):** Black (`247`), chestnut (`38`), and greying (`272`) keep clean strand/root/nape continuity (`a`, `c`, `d`); brows harmonize (`272` stays naturally darker than silver bangs). Greying reads clearly at player lens in all four settings (`03t`, `03b`, `07b`).
> - **Skin (PASS):** Weathering (-1 `247`, +1 `272`, +2 `38`) shifts tone subtly while preserving freckles, eyes, and lips (`a`, `c`).
> - **Wear (PASS):** Wear 1 dusts lower hems/trousers on `06t` (subtler on `07t`); wear 2 sun-fades shoulders (`02t`, `05t`, `06b`, `07b`, `a`, `c`, `d`); wear 3 visibly rubs outer elbows/hips (`02b`, `03b`, `04t`, `a`; subtler on `01t`/`03t`).
> - **Gear & Removal (PASS / PASS):** Retained yoke, skeins, rope, and grip match `standing/07`; `38` removes both stirring paddles and lashing cleanly without artifacts or shadow ghosts (`b`, `d`).
> - **Stature (PASS):** 97–103% scaling keeps soles grounded and contact shadows intact (`01`–`07`, `b`).
> - **Wet/LOD (PASS):** Rainy noon `38` matches control `7` on Epic/Low (`c`); forced LOD0–2 hold silhouette, dyes, and omission (`b`).
> - **Direction (PASS):** Matte earth/plant dyes fit `shuangjin-dark`, `street`, and `field`.
>
> **Overall:** **PASS** for model 07.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 273/227=PASS 7/270=PASS 202/273=PASS 180/247=PASS 38/270=PASS 38/273=PASS 227/272=PASS 270/273=PASS 171/227=PASS 7/164=PASS 7/180=PASS 7/227=PASS 7/247=PASS 7/272=PASS 38/164=PASS 38/202=PASS 38/271=PASS 164/202=PASS 171/273=PASS 180/227=PASS 227/247=PASS 164/227=PASS 164/271=PASS 164/273=PASS 202/227=PASS 202/271=PASS 227/271=PASS 38/227=PASS 271/273=PASS 162/273=PASS 162/270=PASS

## D11 · model 02

> **Governance (`c136feef3`, clean):** Reviewed against `ART-050`, `AC-022`, `§10`, `T-ART-26`, `DEC-169`/`176`/`180`, `PROC-004`, `character-art`, `shuangjin-dark`, `field`, `street`, and `standing/02` (`684373f6e`). `Looks.json` (model 02: `2`, `45`, `87`, `231`), shaders, and `game.json` stamps agree. All §10 evidence is present; `wear=1` is unassigned on cut 02, and packaged play/motion remain outside this editor surface review.
>
> **Changed from first sight:** Shared face/cut/pose and preserved reed cape are permitted/required (`DEC-176`, `ART-050`). The right jaw/ear gap, chinstrap line, warm night face lamp, cape-coil overlap, and thigh fold mark all appear on `standing/02` (inherited, `DEC-180`), and `b` bottom confirms stable forced LOD0/1/2 rather than duplicates. `02t` (`2`) matches `standing/02` with no regression.
>
> **Cape, cloth & `2` vs `231`:** The reed cape, hat, collar knot, and shoulder coil remain undyed (`01`, `02`, `a`–`d`); beneath them, smock/sleeves (`main`), trousers (`layer`), and sash/cuff edging (`trim`) dye cleanly. Original `2` (`02t`, `c`) pairs cool slate over dark olive trousers with black hair; `231` (`02b`, `a`–`d`) inverts value with warm olive-khaki over pale blue-grey trousers, dark plum sash, greying hair, and fid removed—clear at 4.5 m in Epic/Low noon, night, and rain.
>
> **Group distinctness (PASS):** All 6 same-cut pairs (`87/45`, `231/45`, `2/45`, `231/87`, `2/231`, `2/87`) separate clearly in Epic/Low noon and night (`01`, `02`) through smock/trouser values, hue temperature, hair, and stature; zero unresolved pairs. Cut 02 has only 4 looks (`AC-020`), so no unlisted same-cut combinations remain.
>
> **Decisions:**
> - **cloth (PASS):** Clean masks, weave/folds intact; dark (`45` smock, `2` pants) and light (`45`/`231` pants) cloth stay matte and uncrushed under noon and lamplight (`01`, `02`, `c`).
> - **hair (PASS):** Black (`45`), chestnut (`87`), and greying (`231`) hold coherent roots/brows (`a`–`c`); `231` greying reads clearly at player distance in all four settings (`02b`).
> - **skin (PASS):** Subtle warming (`87` +1, `45`/`231` +2 vs `standing/02`) keeps painted depth and clean eyes/lips (`a`, `c`).
> - **wear (PASS):** `45` (`wear=2`) shows subtle front-lap sun fade (`01b`, `d`); `231` (`wear=3`) shows hip rub below the sash (`02b`, `b`, `d`); `87` (`wear=0`) stays kept.
> - **gear / removal (PASS / PASS):** Cape, coil, sandals, and `45` fid stay intact (`b`, `d`); `231`/`87` remove fid and strap cleanly without holes or stray shadows (`a`, `b`, `d`).
> - **stature (PASS):** `87` (97%) < `2`/`231` (100%) < `45` (102%) scales visibly with grounded soles (`01`, `02`, `a`, `b`).
> - **wetLod (PASS):** Rain darkening on `231` matches `2` on Epic/Low (`c`); forced LOD0/1/2 on `231` preserve silhouette, dye, hair, and removal (`b`).
> - **direction (PASS):** Matte dock palettes and trade wear fit `shuangjin-dark`, `field`, and `street`. Overall cut 02: **PASS**.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 87/45=PASS 231/45=PASS 2/45=PASS 231/87=PASS 2/231=PASS 2/87=PASS

## D12 · model 05

> **Baseline & scope**
> Reviewed `c136feef` (clean tree, `VERSION` 0.3.0) under `ART-050`, `AC-022`, §10, `T-ART-26`, `DEC-169/176/180`, `PROC-004`, and Dark wuxia guidance. All §10 coverage is present (01–08t figures, a/c portraits/shoulders, b backs/LOD0–2, c rainnoon, 08b load pair, control 05, lineup/field/street refs); unavailable: out-of-scope packaged motion/crowds and 2m closeups for wear 1–2 rows (263/119/229).
>
> **Changed from first sight**
> Control 05 confirms the bent wrist, hovering lid, sleeve-over-chin, molded hair, tin-over-tassels, and dim darkness on original 5 (05t, c-bottom) are inherited (`DEC-180`). 08b's crop on 244 is waist-aimed load framing; b-bottom confirms LOD0–2 stability; height shifts are valid 97–103% scaling; c-bottom matches sheltered rainnoon.
>
> **Distinctness (105 same-cut pairs): PASS**
> All 20 listed pairs and all 85 unlisted same-cut pairs pass across all four settings (01–08t); zero unresolved pairs. Closest night pairs stay legible via trim/chest polarity, skirt hue/value, hair, and tin (94/229, 83/135, 5/135, 80/244, 52/119).
>
> **Decisions**
> - **cloth=PASS:** 3-zone masks cleanly spare skin, hair, pin, cuffs, collar, shoes, and caddy (01–08t, a, 08b, b-top); light (80, 244, 83, 229) and dark (25, 62, 5, 105) cloth preserve control 05 weave and shading under both lights.
> - **hair=FAIL:** Black (263, a-L) and chestnut (83, a-M) read naturally, and greying separates at 4.5m (04t/b, 06b, 08t) with clean roots/brows; however, 244 (a-R, 04t, b, c-bottom) and 62/229/94 turn flat cool slate-blue in noon/rain (unlike the lineup host's salt-and-pepper), neutralized only under warm lamps (c-top). *Remedy:* neutralize model-5 blue-biased `silverTone` in `resident_hair.py` and add dark-strand root contrast.
> - **skin=PASS:** Subtle `-2..+2` weathering (83 vs 244 on a, c-top) keeps painted depth, lips, and clear eyes.
> - **wear=FAIL:** Wear 1 hem dust on 263 (02b, b-top-L) is faint and wear 2 shoulder fade is subtle on 119 (01b) and faint on 229 (06b); wear 3 elbow rub on 244 (04t, a-R, 08b-R, b-top-R, c-top-R), 52 (03b), and 135 (07t) is visually invisible vs original sleeves (`resident_wardrobe.py` retains 84% dye near cuff `x=47`). *Remedy:* move model-5 wear-3 window onto the elbow and raise contrast.
> - **gear=PASS / removal=PASS:** Retained caddy/lid, pin, and tins match control; 08b-R, b-top-R, and light rows cleanly omit tin and net with intact tassels.
> - **stature=PASS / wetLod=PASS / direction=PASS:** 97–103% scaling stays grounded; sheltered rainnoon (c-bottom) matches control 5 on Epic/Low and LOD0–2 (b-bottom) hold steady; muted matte palettes fit Dark wuxia.
>
> Overall: **FAIL** (`hair`, `wear`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 62/25=PASS 244/62=PASS 25/5=PASS 94/119=PASS 80/244=PASS 83/135=PASS 5/135=PASS 62/264=PASS 25/52=PASS 25/83=PASS 52/83=PASS 52/119=PASS 52/263=PASS 94/229=PASS 105/119=PASS 105/263=PASS 119/229=PASS 119/263=PASS 5/94=PASS 94/135=PASS

## D13 · model 13

> **Review basis:** Clean `c136feef3` verified against `ART-050`, `AC-022`, §10, `T-ART-26`, `DEC-169`/`176`/`180`, `PROC-004`, `character-art`, `character-model-standard`, `Looks.json`, `resident_wardrobe`/`hair`/`loads`, and 51/51 tests. §10 coverage is complete (`d` top-right is padding; `d` bottom-left crops `114`'s lower apron).
>
> **First-sight changes:** Control `13` confirms thick cuffs, single viewer-left earring/lobe, and shoulder specks are inherited; `DEC-176` permits the reused face and greying hair. `b` bottom proves LOD0–2 continuity (`29`), `c` bottom-right is rainy Low noon, and `04b` (`114`)'s "glossy sheen" is an over-bright `wear=3` apron rub.
>
> **Focused checks:**
> - **Tray (`29`):** Tea set cleanly omitted in visible/shadow passes (`d` top-mid, `a1`, `b` top-right, `c` top-right); lacquer deck and brass rim read evenly without cup rings.
> - **Greying (`36`):** `a3` shows silver-grey strands, clean roots, and lifted ash-taupe brows; mean silver holds at 4.5 m across all settings (`03t`, `05t` `186`, `07b` `116`).
> - **Finishes:** `222` (`02t`, `d` bottom-right, wear=2) shows natural shoulder sun-fade at 2 m and 4.5 m. `290` (`01t`, wear=1) shows warm hem dust in Epic night, subtle in Epic noon/Low night, faint in Low noon; `95` (`04t`, wear=1) dust is nearly invisible in night/Low. `114` (`04b`, `d` bottom-left, wear=3) has subtle elbow rub at 2 m, but its apron rub blows out into a bright, glossy-looking vertical blotch across all four settings on `04b` (fainter streak on `186` `05t`).
>
> **Distinctness (91 pairs):** PASS. All 23 listed and all 68 unlisted same-cut pairs separate cleanly at 4.5 m across Epic/Low noon and night (zero unresolved pairs) by value polarity, hue, hair, and load.
>
> **Decisions:** `cloth` PASS (clean masks/weave/cuffs, light/dark range); `hair` PASS (all modes, roots/brows); `skin` PASS (subtle `-2..2` across `a`, `d` bottom, clean eyes/lips); `wear` FAIL (`114` `04b` blown-out apron blotch; `95` `04t` near-invisible dust — remedy: reduce Model 13 `Wear == 3` luminance boost and break up the `waist` trail in `resident_wardrobe`; slightly raise `Wear == 1` contrast on pale hems); `gear` PASS; `removal` PASS; `stature` PASS (97–103%, grounded soles); `wetLod` PASS (`29` matches `13` rain on Epic/Low `c`, stable LOD0–2 on `b`); `direction` PASS (grounded Dark wuxia fit vs `shuangjin-dark`, `field`, `street`). Overall: **FAIL** on `wear`.
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 36/29=PASS 13/29=PASS 222/136=PASS 13/41=PASS 95/116=PASS 41/290=PASS 29/186=PASS 29/95=PASS 41/222=PASS 186/290=PASS 13/136=PASS 101/222=PASS 29/290=PASS 36/64=PASS 110/114=PASS 13/186=PASS 29/136=PASS 29/114=PASS 114/136=PASS 101/290=PASS 41/95=PASS 41/116=PASS 29/110=PASS

## D14 · model 12

> **Scope & baseline:** Read-only Designer comparison of model 12 (Guild Broker, 15 looks) at `c136feef3` (clean, `VERSION` 0.3.0) against standing control `12.png` (`684373f6e`), `shuangjin-dark.png`, `field.webp` and `street.webp`, governed by DEC-169/176/180, ART-050, AC-022, §10, T-ART-26 and PROC-004. §10 coverage is complete (nothing blocked); broker stands indoors so `c` R2 verifies dry-under-roof continuity, and `wear` 1/3 appear at 4.5 m only.
>
> **Changed from first sight:** Pinched raised sleeve, clay hairpin, shared face, portrait bun-top crop and dim Low interior light are inherited from `12.png`; `08b` crop reflects fixed hip-load framing. `b` R2 is forced LOD0/1/2 proving tight continuity, not duplicate frames. `03t` matches `12.png`.
>
> **Distinctness (`FAIL` — 100/105 pass, 5 unresolved):** Unresolved pairs: `56/170` (`03b`/`06t`, Epic+Low night: both black hair, forest-green robe, pale tan trim/sash); `58/210` (`01t`/`05b`, Epic night, Low noon+night: both greying hair, green robe, dark brown trim/sash); `170/289` (`06t`/`04b`, Epic+Low night: `170` teal turns green matching `289` + pale trim + black hair); `46/58` (`06b`/`01t`, Epic+Low night: `46` steel-blue turns sage matching `58` + dark brown trim/sash); `12/98` (`03t`/`07b`, Low night: both collapse into dark mahogany-brown with thin gold piping). All 45 other listed pairs and all 55 unlisted same-cut pairs **PASS** across all four settings. *Remedy:* widen lamplight main/trim separation on `170`, `58`/`210`, `46` and `98`.
>
> **Verdicts:**
> - **Cloth (`PASS`):** Clean `main`/`layer`/`trim` masks, intact brocade/gold trim, zero bleed; light (`133`/`42`) and dark (`191`/`60`/`124`) cloth match `12.png` shading across lights/presets.
> - **Hair (`FAIL`):** Clean roots/strands and clear player-lens greying (`01t/01b/05b/08t`), but black-haired `124` (`a` R1 left) keeps original light warm-brown brows (`Mode == 1` un-dyed on model 12). *Remedy:* darken model 12 `Mode == 1` brows.
> - **Skin (`PASS`):** Subtle −2..+1 weathering (`a` R1 `98` vs `124`/`191`) keeps painted depth and clean eyes/lips.
> - **Wear (`FAIL`):** `191` sun-fade (`01b`/`a` R2) reads naturally, but `287` hem dust (`02t`) is virtually invisible on russet cloth, and `46`/`60` `wear=3` (`06b`/`02b`) puts a chalky pale blotch on the raised wide damask sleeve. *Remedy:* lift hem dust on warm-brown robes and soften/localize model 12 elbow rub.
> - **Gear (`PASS`):** Abacus, pin, shoes and `124` hip book/tally (`08b` left) keep original materials/grip.
> - **Removal (`PASS`):** `98` cleanly omits right-hip book/tally/strap (`08b` right, `b` R1/R2) without remnants.
> - **Stature (`PASS`):** 97–103% scaling (`a`, `b` R1, `c` R2) keeps planted soles/shadows.
> - **Wet/LOD (`PASS`):** `98` matches sheltered `12` in Epic/Low rainnoon (`c` R2); LOD0/1/2 (`b` R2) hold seamlessly.
> - **Direction (`PASS`):** Muted matte dyes and silhouette fit Dark wuxia.
> - **Overall (`FAIL`):** Fails `distinct`, `hair`, `wear`.
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 46/60=PASS 287/56=PASS 124/289=PASS 287/60=PASS 12/58=PASS 56/60=PASS 210/289=PASS 60/191=PASS 12/124=PASS 58/289=PASS 12/46=PASS 12/98=FAIL 12/133=PASS 12/287=PASS 12/288=PASS 42/191=PASS 42/289=PASS 46/124=PASS 46/288=PASS 56/170=FAIL 58/60=PASS 58/210=FAIL 60/210=PASS 98/124=PASS 98/133=PASS 98/287=PASS 124/133=PASS 124/287=PASS 124/288=PASS 133/287=PASS 191/289=PASS 46/58=FAIL 46/289=PASS 42/46=PASS 42/58=PASS 56/210=PASS 60/170=PASS 170/210=PASS 12/191=PASS 124/191=PASS 191/287=PASS 58/191=PASS 58/170=PASS 191/210=PASS 170/191=PASS 60/289=PASS 42/60=PASS 170/289=FAIL 42/210=PASS 42/170=PASS

## D15 · model 21

> **Scope & baseline:** Model 21 (Florist) at `c136feef` (`VERSION 0.3.0`), reviewed under DEC-169, DEC-176, PROC-004, ART-050, AC-022, spec §10, T-ART-26, Dark wuxia lineup, field/street targets, and `21.png`. Required §10 coverage is complete (editor surface scope only; packaged play/motion excluded). No removable load (`carry=0`, removal=NA).
>
> **Changes from first sight:** `21.png` proves Low-noon face darkening (`01`–`07` col 3), throat creases (`a` col 1), and mild apron mottling on kept light rows (`01b`, `06b`) are inherited. Sheet `b` bottom is forced LOD0–2 on `141` (clean). DEC-176 allows shared face/cap/props.
>
> **Distinctness (91 pairs): PASS.** All 26 listed pairs and all 65 remaining unlisted pairs pass across Epic/Low noon and night (no unresolved pairs). Warm lamplight tightens `178/215` (`01t`/`04t`, matched olive jackets; separated by burgundy vs. paler mauve-taupe skirts), `106/215` (`06b`/`04t`, grey vs. olive jackets), and `37/307` (`03t`/`06t`, sage vs. umber jackets plus `307`'s dusty hem), yet all remain separable at 4.5 m.
>
> **Category verdicts:**
> - **Cloth (PASS):** Clean masks across `01`–`07`, `a`–`c` with no bleed onto skin, hair, cap, cream cuffs/collar, shoes, or basket; light/dark matte folds match `21.png` in noon and night.
> - **Hair (FAIL):** Black (`a` col 1, `c`) and chestnut (`a` col 2, `b`) harmonize roots/brows; greying reads at 4.5 m (`02b`, `04t`). On `142` (`a` col 3), heavily silvered hair clashes with dark brown-black brows (Model 21 lacks brow-arch greying in `resident_hair.py`). *Fix:* grey Mode 3 brow arch and soften silver uniformity.
> - **Skin (PASS):** Slight `-2` (`141`) to `+2` (`178`) weathering (`a`) preserves freckles, depth, and clean eyes/lips.
> - **Wear (FAIL):** `wear=1` hem dust reads softly on `181` (`05t`) and strongly on dark `307` (`06t`); `wear=2` shoulder fade reads subtly (`01t`/`b`, `03t`, `05b`). On `wear=3` (`02t`, `02b`/`a` col 3, `04t`), basket-hip rubbing shows—over-brightening `142`'s inherited apron highlight into a pale blotch—while short-sleeve edge rubbing is faint in `a` col 3 and invisible at 4.5 m. *Fix:* curb light-apron hip stacking and raise sleeve-edge rub in `resident_wardrobe.py`.
> - **Gear (PASS), Removal (NA):** Basket, lotuses, grip, and trim stay intact across all rows.
> - **Stature (PASS):** 97%–103% scaling (`a`, `b`, `01`–`07`) holds grounded soles.
> - **Wet/LOD (PASS):** `c` bottom rain matches `21` on Epic/Low; `b` bottom LOD0–2 hold steady.
> - **Direction (PASS):** Restrained matte palettes fit Dark wuxia (`shuangjin-dark`, `field`, `street`).
>
> **Overall: FAIL** (`hair`, `wear`).
>
> RESULT overall=FAIL distinct=PASS cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 238/127=PASS 238/21=PASS 28/238=PASS 178/238=PASS 106/238=PASS 28/307=PASS 178/307=PASS 106/307=PASS 37/307=PASS 28/215=PASS 37/102=PASS 102/178=PASS 106/127=PASS 106/141=PASS 106/215=PASS 127/141=PASS 127/215=PASS 127/307=PASS 141/215=PASS 141/307=PASS 215/307=PASS 21/307=PASS 178/215=PASS 21/28=PASS 28/141=PASS 21/141=PASS

## D16 · model 04

> **Baseline & scope (`c136feef3`, clean, `VERSION 0.3.0`)**
> Reviewed against `ART-050`, `AC-022`, `v0.4.0` tech spec §10, `T-ART-26`, `DEC-169/176/180`, and `PROC-004` via `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, garment masks/charts, `MurimResidentLook`, and tests. §10 coverage is complete; editor stills omit packaged play/motion and `wear=2/3` lack close views.
>
> **Changed from first sight**
> Against `standing/04`, jagged hairline, cheek scar, stiff hand, glossy back-skirt sheen, tan boots, under-collar, and overcast brightness are inherited (`DEC-180`). `b` bottom is seamless forced LOD0–2 on `104`; `b` top/`d` show clean knife removal on `104` keeping the dispatch; `d`'s post clears the load side.
>
> **Distinctness (91 pairs) — FAIL**
> All 14 rows (`01t`–`07b`) separate at Epic/Low noon. At night, **2/91 fail**: `65/259` (`06t`/`05t`, Epic/Low night—`CLOUD`/`RAIN` skirts and `DEEP_INDIGO`/`CYPRESS` hoods/trousers collapse) and `4/34` (`01t`/`03b`, Low night, borderline Epic night—`INDIGO`/`RAIN` loses blue, mirroring `4`'s values). Remedy: widen 2850K value/hue separation on `65`/`259` and `34`. The other 23 listed and all 66 unlisted pairs **PASS** across all four settings.
>
> **Decisions**
> - **Cloth (`PASS`)**: Masks protect skin, eyes, hair, under-collar, boots, metal, rope, and dispatch (`a`, `b`, `d`); light (`65`, `33`, `185`) and dark (`104`, `262`, `77`) cloth hold folds matching `standing/04` across both lights (note: `185` `02t`/`a` c2 `CLAY` sleeve borders flesh tone).
> - **Hair (`FAIL`)**: Black (`104`) and chestnut (`185`) pass (`a`, `c`); greying reads at noon (`04t`, `06b`) and lighter at night, but `258` (`a` c3) keeps dark painted brows under grey hair. Remedy: lift model 04 painted brows in `resident_hair`.
> - **Skin (`PASS`)**: Progressive weathering (`-2` `104`, `0` `4`, `+1` `258`, `+2` `185`, `a`) preserves painted depth, eyes, and lips.
> - **Wear (`FAIL`)**: `wear=1` reads faintly on cool hems (`65` `06t`, `258` `04t`/`b`) but vanishes on warm cloth (`260`, `185`, `33`); `wear=2` (`224`, `77`, `259`) is faint; `wear=3` (`261` `05b`) is invisible across all settings. Remedy: boost wear 1/3 contrast and add a `261` close view.
> - **Gear (`PASS`) / Removal (`PASS`)**: Retained dispatch, belt, boots, and full-load knife (`258`, `185`) hold cleanly; `104` removes knife/hangers without residue (`b` top, `d`).
> - **Stature (`PASS`)**: 97–103% heights (`104`/`259` vs `260`/`77`) keep grounded soles (`01`–`07`).
> - **Wet/LOD (`PASS`)**: `104` matches `4`'s rain sheen/darkening on Epic/Low (`c` bottom) and holds across LOD0–2 (`b` bottom).
> - **Direction (`PASS`)**: Muted matte palettes fit `shuangjin-dark`, `field`, and `street` (`DEC-169`).
>
> **Overall: FAIL** (`distinct`, `hair`, `wear`).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=FAIL skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 34/259=PASS 262/224=PASS 33/65=PASS 34/33=PASS 65/261=PASS 4/261=PASS 120/224=PASS 104/120=PASS 4/260=PASS 4/77=PASS 33/260=PASS 65/259=FAIL 65/260=PASS 4/65=PASS 185/260=PASS 4/34=FAIL 4/258=PASS 4/262=PASS 34/258=PASS 34/65=PASS 34/262=PASS 65/258=PASS 258/262=PASS 65/262=PASS 259/262=PASS

## D17 · model 09

> **Review & scope:** Checked clean `c136feef` (`VERSION` 0.3.0) against ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004 and the pinned Dark wuxia guide; traced `Looks.json` (14 model-09 rows), `resident_wardrobe`, `resident_hair`, `resident_loads`, `looks.py` and `MurimResidentLook`. All §10 coverage is present (non-blocking notes: cropped tall caps in `a`/`d`, blank `d`-bottom-right, hip near `d`-bottom-left crop).
>
> **Diagnostics:** 71's uncovered chest (`a`-mid, `c`-top) keeps even olive dye and weave with no strap ghost or baked shadow; only a faint soft sculpt ridge shows close-up, gone at 4.5 m. On 100 (`a`-left, black), brow-to-temple and moustache/goatee roots darken cleanly without brown halos or skin/lip bleed. On 129 (`a`-right, greying), salt-and-pepper brows, temple roots beneath the cap, ash moustache and silvered goatee blend cleanly into skin.
>
> **Decisions:**
> - **distinct=PASS:** All 91 pairs (all 30 listed and all 61 unlisted) read apart across Epic/Low noon and night; zero unresolved pairs. Closest lamplight pairs—48/276 (`07t`/`01t`), 71/167 (`02t`/`03t`), 71/275 (`02t`/`06b`)—still separate by coat/skirt lightness or hue inversion, load and beard.
> - **cloth=PASS:** Masks keep dyes off skin, cuffs, collar, sash, belt, cap, boots and gear; light (`167`/`278`) and dark (`277`/`279`/`48`) cloth preserve control `09.png` matte shading under both lights.
> - **hair=PASS:** Black (`100`), chestnut (`71`) and greying (`129`) retain strand depth; greying (`129`/`275`/`48`) reads on goatees at 4.5 m on Epic noon/night and subtly on Low.
> - **skin=PASS:** Slight weathered shift (`100` -2, `129` +1, `71` +2 in `a`) preserves painted facial depth and eyes/lips.
> - **wear=PASS:** Wear 1 hem dust (`02t`/`06b`/`b`/`d`) and wear 2 shoulder sun-fade (`a`-right/`04t`/`03t`) read naturally; wear 3 reads subtly on 148's outer blue elbows at 2 m (`d`-bottom-left), while hip rub is faint/cropped and unreadable at 4.5 m (`05t`).
> - **gear=PASS · removal=PASS:** Belt, sash and scales match `09.png`; document case/strap vanish cleanly on `carry=1` (`b`-top, `d`-top) with no shadow/mesh remnants.
> - **stature=PASS:** 97–103% scaling keeps grounded soles and shadows (`01`–`07`).
> - **wetLod=PASS:** Sheltered rainy noon (`c`-bottom) matches `09.png` dry indoor response on Epic/Low; forced LOD0–2 on 71 (`b`-bottom) hold silhouette and load omission cleanly.
> - **direction=PASS:** Muted matte palettes, pale cuffs and restrained light response fit `shuangjin-dark`, `field` and `street`.
>
> **Changed from first sight:** Grip/string proximity, strap-sash overlap, cap faceting, goatee shape and 100's back sheen are inherited on control `09.png` (DEC-180); `b`-bottom is foreshortened LOD0–2 (weight/pan intact); `c`-bottom is sheltered rain; pale marks on 129/148 are wear 2/3; heights vary across both rows; 129/148 and 48/276 separate by night contrast.
>
> **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 100/167=PASS 48/148=PASS 129/279=PASS 9/148=PASS 48/9=PASS 277/275=PASS 277/129=PASS 71/100=PASS 129/100=PASS 9/129=PASS 277/279=PASS 71/275=PASS 71/194=PASS 48/100=PASS 167/277=PASS 71/167=PASS 9/279=PASS 9/278=PASS 48/167=PASS 71/129=PASS 71/148=PASS 71/276=PASS 129/148=PASS 129/275=PASS 148/275=PASS 71/278=PASS 48/276=PASS 167/194=PASS 31/194=PASS 31/167=PASS

## D18 · model 20

> **Baseline & governance:** Clean checkout `c136feef317476a16e0b34b36230f3f5eca41ac0` (`VERSION` 0.3.0), judged under ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004, and the Dark wuxia guide after tracing `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `garment_masks`, look tooling, and tests. All §10 views are present; model 20 has no removable load (`removal=NA`) and no `weather=-2` row.
>
> **Targeted checks:** On `249` (`03b`) at noon (Epic/Low), the cool slate-grey shirt masks cleanly off vest, headband, skin, and props; the pale sand sash sits close in lightness to the shirt tail yet separates by warm hue and folds; dark maroon-brown trousers carry earthy shin dust (`wear=1`). On `103` (`a` mid, `04t`), hair, temples, and brows shift cleanly to warm chestnut without lid bleed (subtle at 4.5 m). On `306` (`a` right, `b` top-left, `05t`), topknot, temples, and nape read cool silver-grey with matched slate-grey brows; greying (`306`, `130`, `223`) reads clearly at 4.5 m across all four settings. For `wear=3` (`138`, `73`, `53`, `223`, `168`), rubbed short sleeves read unmistakably paler (`a`, `c`, `01`–`07`), while wearer-right hip rub is subtler yet visible below the sash clear of hanging ties (`01t`, `01b`, `04b`, `06t`, `07t`, `c` rain).
>
> **Distinctness (91 pairs):** All 91 same-cut pairs PASS across all four settings (zero unresolved pairs). All 20 listed pairs (`195/146`, `20/195`, `20/249`, `146/249`, `20/223`, `168/306`, `20/168`, `103/249`, `20/73`, `20/130`, `53/61`, `53/168`, `73/195`, `73/223`, `103/245`, `138/245`, `195/223`, `223/306`, `168/195`, `130/146`) and all 71 remaining unlisted pairs PASS; tighter night pairs (`168/195`, `20/245`, `73/223`, `130/146`, `53/61`) still separate by cloth values, hues, sashes, or greying buns.
>
> **Decisions:**
> - **Cloth (PASS):** Clean masks, preserved weave, readable light/dark garments across both lights/presets matching control `20`.
> - **Hair (PASS):** Matched roots/brows across black/chestnut/greying; greying holds at player lens.
> - **Skin (PASS):** Slight weathering (`-1` to `+2` in `a` vs control `20`) stays on bare skin.
> - **Wear (PASS):** Shin dust (`1`: `249`/`306`/`130`), sun-fade (`2`: `245`/`195`/`146`), and rubbed sleeves/hip (`3`) read naturally.
> - **Gear (PASS) / Removal (NA):** Vest, headband, rope, barrel, gourd, wraps, and sandals stay undyed and intact (`01`–`07`, `a`–`c`).
> - **Stature (PASS):** 97%–103% scaling (`a`, `b`, `c`, `01`–`07`) preserves grounded soles.
> - **Wet/LOD (PASS):** Rain (`c` bottom, Epic/Low) matches control `20`; forced LOD0/1/2 on `73` (`b` bottom) holds silhouette and dye cleanly.
> - **Direction (PASS):** Matte earth/mineral dyes and trade wear fit the Dark wuxia lineup and field/street lighting.
>
> **Changed from first sight:** Control `20` confirms night orange skin, ear rim, collarbone gloss, barrel seating, and `07b`'s palette are inherited; `b` bottom proves LOD continuity rather than duplicates; `103`'s tonal teal fits Dark wuxia. Overall: **PASS**.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 195/146=PASS 20/195=PASS 20/249=PASS 146/249=PASS 20/223=PASS 168/306=PASS 20/168=PASS 103/249=PASS 20/73=PASS 20/130=PASS 53/61=PASS 53/168=PASS 73/195=PASS 73/223=PASS 103/245=PASS 138/245=PASS 195/223=PASS 223/306=PASS 168/195=PASS 130/146=PASS

## D19 · model 24

> **Basis:** Clean checkout `c136feef` (`VERSION` 0.3.0); governed by `ART-050`, `AC-022`, tech spec §10, `T-ART-26`, `DEC-169/176/180`, `PROC-004` and `character-art.md`. Model 24 has four looks (`24`, `213`, `219`, `239`) and no removable item (`carry=0`). §10 coverage is complete for this editor pass; packaged play, motion and crowd spacing remain separate gates, and `wear=1`/negative weathering are unassigned.
>
> **First-sight changes:** `standing/24` confirms the floating left hand, angular hems, faceted hat/pauldron, card-like beard hover, mid-distance eye stare, `24` night muting and wet mantle sheen (`c`) are inherited from approved `24`. `b` bottom shows forced LOD0–2 on `239` (tight continuity, not duplicates).
>
> **Fixed scales, hair & coats:** Iron lamellar, leather, bronze, hat and polearm stay undyed. On `213` (`01b`, `a` C1), cool scales contrast cleanly against warm clay cloth and dark cypress drape, anchored by clean black hair/brows. On `219` (`01t`, `a` C2, `b` top-left), scales separate clearly over deep juniper teal and pale lichen drape, while warm chestnut hair, brows and nape roots complement the cool coat. On `239` (`02t`, `a` C3, `b` top-right, `c`), scales read crisply over plum/bistre; greying reads at 4.5 m in noon, rain, LOD0–2 and softly at night (minor flat noon left-ear temple patch on `a` C3 from inherited `r24` card trim resolves at night in `c`).
>
> **Distinctness (PASS; 0 unresolved pairs):** All six pairs (`239/24`, `24/213`, `239/219`, `239/213`, `24/219`, `213/219`) read apart across Epic/Low noon and night (`01`, `02`). At night, `239/24` separates via burgundy-plum skirt/dark brown drape vs charcoal-umber skirt/lighter grey drape; `24/219` separates via green coat/pale olive-sage drape and hem vs darker slate-umber. These six exhaust model 24; no unlisted combinations remain.
>
> **Criteria:** **Cloth PASS** (clean masks; matte weave holds on light `213` and dark `219`/`239` under both lights). **Hair PASS** (cohesive strands, brows and roots across all three modes; greying holds at 4.5 m). **Skin PASS** (subtle 0/+1/+2 tanning in `a`, `c` preserves depth, eyes and lips). **Wear PASS** (`239` wear 2 sun-fades upper mantle/sleeves vs darker hem in `02t`, `b`; `213` wear 3 rubs outer elbow sleeves in `01b`, `a` while armour shields hips; `219`/`24` kept). **Gear PASS / Removal NA** (armour/polearm intact; removal N/A). **Stature PASS** (97–103% grounded soles/polearm). **Wet/LOD PASS** (`239` matches `24` rain on Epic/Low in `c` and holds LOD0–2 in `b`). **Direction PASS** (matte palettes and material hierarchy fit `shuangjin-dark`, `field`, `street`, `DEC-169`). **Overall PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 239/24=PASS 24/213=PASS 239/219=PASS 239/213=PASS 24/219=PASS 213/219=PASS

## D20 · model 22

> **Baseline & governance.** Model 22 (Attendant) at `c136feef3` (`VERSION 0.3.0`, clean; 34 unit tests pass) reviewed under `ART-050`, `AC-022`, §10, `T-ART-26`, `DEC-169`, `DEC-176`, `DEC-180` and `PROC-004` against standing control `22` (`684373f6e`), Dark wuxia lineup, and both grounded references. Required §10 editor views are complete; packaged play, motion, and crowd spacing lie outside this editor scope, and wear `3` is unassigned on model 22.
>
> **Distinctness (PASS).** All six same-cut pairs (`22/248`, `22/243`, `243/242`, `243/248`, `22/242`, `248/242`) pass across Epic/Low noon and night (`01t`/`01b`/`02t`/`02b`); zero unresolved pairs, and no unlisted model-22 combinations exist. Lamplight shifts `242`'s indigo toward dark slate-teal, yet `248/242` separates clearly on Epic/Low night via hair (black vs greying), inverted lapel/sash and hem contrast, and olive vs slate-teal robe.
>
> - **Cloth (PASS):** `02t` matches control `22`. `243` wine/sand/stone, `248` hemlock/pearl/ash, and `242` indigo/slate/pearl stay matte with clean masks off skin, hair, metal, and props across light and dark robes in both lights (`01`, `02`, `a`, `d`).
> - **Hair (PASS):** Bronze crown stays untouched (`a`, `c`). Hairline, temple roots, and combed upper layers recolor cleanly without grey bleed on `248` (black) and `243` (chestnut); `242` reads greying at 4.5 m in all four settings (`02b`). Dark brows follow inherited control `22`.
> - **Skin (PASS):** Subtle `-1` (`242`) vs `+1` (`248`/`243`) tone shift flanks control `22` in `a`, keeping painted depth and clear eyes/lips.
> - **Wear (PASS):** `242` (`0`) stays kept; `243` (`1`) shows natural shin dust (`01t`, `c`, `d`); `248` (`2`) shows sun-faded shoulders/upper sleeves (`01b`, `a`, `d`).
> - **Gear & removal (PASS / PASS):** Retained crown, bell/cord, and full-load hip case (`22`, `242`, `248`) stay intact; `243` cleanly omits incense case, sticks, cap, and loop with zero artifacts (`d`, `b` R1/R2).
> - **Stature (PASS):** `97%`/`100%`/`103%` scale cleanly (`a`, `d`) with grounded soles (`01`, `02`).
> - **Wet/LOD (PASS):** Rainy noon (`c` R2) darkens `243` like control `22` on Epic/Low; forced LOD0/1/2 (`b` R2) holds silhouette, dyes, dust, and removal seamlessly.
> - **Direction (PASS):** Matte palettes, grounded wear, and day/lamp response fit Dark wuxia and both lighting references.
>
> **Changed from first sight.** Control `22` and key cleared every provisional hold: shared face (`DEC-176`), dark brows, crown specular, and backlit rear (`b` R1) are inherited; `243`'s light load and shin dust are assigned; `b` R2 proves LOD continuity; `c` R2 confirms matched rain response. **Overall: PASS.**
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 22/248=PASS 22/243=PASS 243/242=PASS 243/248=PASS 22/242=PASS 248/242=PASS

## D21 · model 15

> **Baseline & scope:** Reviewed rev `c136feef` (`VERSION` 0.3.0), `Looks.json`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `garment_masks`/`garment_charts`, `MurimResidentLook`/`Actor`, `game.json` (`reopened`), `DEC-169`/`176`/`180`, `PROC-004`, `ART-050`, `AC-022`, §10, `T-ART-26`, control `15`, `shuangjin-dark`, `field` and `street`. Editor surface scope only; packaged play, motion and crowd spacing remain unavailable per §10. All required §10 views are present; model 15 has no removable item (`carry=0`, `removal=NA`).
>
> **Changes from first sight:** Control `15` and `r15` confirm the weathered face, ear stud, tucked left arm and pale sage monochrome (`05t=15`) are inherited DEC-180 traits, and uniform 97–103% sole-anchored scaling (including staff) follows §10. With control and key, dark fabrics retain warm lamp modeling and pair separation across all four settings, clearing unaided holds.
>
> **Collar & rubbed wear vs control `15`:** On `97` (`a`, `c`, `06t`), the deep-indigo shirt collar cleanly replaces the original brown inner collar with intact fold depth, crisp throat borders and no undyed neck-fold gap in noon or night. Rubbed wear (`wear=3`) on `132` (`02b`, `d`) and `296` (`03b`, `d`) shows subtle paler/warmer abrasion on hip flanks below the sash and outer elbows—clearly legible on `132`'s indigo hip at 4.5 m and 2 m and `296`'s madder elbows at 2 m, subtler on `132`'s dark petrol elbow and `296`'s dark woad hip, preserving weave without blotches.
>
> **Category verdicts:**
> - **Distinctness (91/91 PASS, 0 unresolved):** Every row (`01t`–`07b`) reads apart at 4.5 m across Epic/Low noon and night via coat/skirt value inversions (`97/132`, `293/122`, `122/296`), sashes (`200/204`), hues (`82/294`, `97/204`) and hair. All 28 named pairs and all 63 unlisted combinations PASS.
> - **Cloth (PASS):** Clean coat/layer/sash masks (`01`–`07`, `a`–`d`); light (`70`, `82`, `139`, `292`) and dark (`122`, `132`, `295`, `204`, `296`) garments preserve shading under both lights.
> - **Hair (PASS):** Black (`97`, `132`), chestnut (`82`) and greying (`122`, `296`) match roots/brows cleanly (`a`–`d`); greying (`293`, `122`, `296`, `292`, `15`) reads at 4.5 m across all settings.
> - **Skin (PASS):** Subtle `-1..+2` weathering (`a`, `d`) stays on exposed skin, protecting painted depth, eyes and lips.
> - **Wear (PASS):** Dusty hems (`wear=1`: `97`, `292`, subtle `294`), sun-faded shoulders (`wear=2`: `82`, `204`) and rubbed hips/elbows (`wear=3`: `132`, `296`) read cleanly.
> - **Gear (PASS) & stature (PASS):** Staff, wrist wraps, tassels, mend patch, puttees, shoes, hairpin/tie and stud stay undyed; 97–103% scaling keeps soles grounded.
> - **Wet/LOD (PASS) & direction (PASS):** Rainy noon (`c`: `97` vs `15`, Epic/Low) matches matte cloth dampening; forced LOD0–2 (`b`) stays seamless. All variants fit muted matte Dark wuxia (`shuangjin-dark`, `field`, `street`). Overall: **PASS**.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 204/70=PASS 293/122=PASS 97/70=PASS 15/70=PASS 122/294=PASS 82/294=PASS 70/200=PASS 70/295=PASS 97/132=PASS 97/204=PASS 132/296=PASS 139/200=PASS 293/296=PASS 15/204=PASS 139/204=PASS 200/204=PASS 97/296=PASS 292/296=PASS 122/132=PASS 122/200=PASS 122/292=PASS 122/295=PASS 132/200=PASS 132/292=PASS 132/295=PASS 200/292=PASS 200/295=PASS 292/295=PASS

## D22 · model 23

> **Repo review & constraints:** Clean HEAD `c136feef` checked against `ART-050`, `AC-022`, §10, `T-ART-26`, `DEC-169`, `DEC-176`, `PROC-004`, and `character-art.md`, traced through `Looks.json`, `MurimResidentLook`, `MurimResidentActor`, `resident_wardrobe`, `resident_hair`, `resident_loads`, `garment_masks`, `looks.py`, and `MurimResidentLookTests`. Model 23 (SignalKeeper) has 14 looks, no removable item, and full §10 editor coverage; packaged motion/crowds remain outside editor scope.
>
> **Changed from first sight & inherited details:** Control `23` confirms the pale chin rim (`a`), cape voids, strap tuck, bell grip, and wall bracket (`b`) are inherited (`DEC-180`), not regressions. `04b` is control `23`, `b` bottom is LOD0–2 on `308` (proving LOD stability), and `c` bottom is rainy noon. Earlier height/hair groupings are revised by the key.
>
> - **Distinctness (91/91 PASS):** Zero unresolved pairs across Epic/Low noon and night; all 13 listed pairs and all 78 remaining unlisted combinations pass. Tightest night pair is `236/308` (`05t`/`02t`), where dark cape, dusty trousers, dark sash, and grey hair converge in Low night, yet warm olive-tan (`308`) vs cool grey-slate (`236`) tunic remains distinct; `207/250` (`05b`/`07t`) and `217/309` (`04t`/`03t`) separate via panel hue/value and light-vs-dark sashes.
> - **Cloth (PASS):** Clean masks on tunic, cape/trousers, sash/ties, and frayed cape cards (`a`, `b`); zero bleed onto wrap, skin, leather, wood, or brass. Matte weave holds on light (`309`, `214`) and dark (`233`, `310`, `250`) cloth across both lights/presets.
> - **Hair (PASS):** Vs `23` (black locks/bun, warm-brown brows), `217` shows black locks/roots/bun and charcoal brows (`a`, `b`); `206` shows warm chestnut locks/roots/brows (`a`; subtle under wrap at 4.5 m); `308` shows silver-grey strands, lifted roots, ash brows (`a`, `c`), and grey bun (`b`), with greying legible under the wrap at 4.5 m in all 4 settings and rain (`01t`, `02t`, `05t`, `c`).
> - **Skin (PASS):** Slight sheltered (`217`, -1) to weathered (`206`, `308`, +2) shift preserves painted face depth, eyes, and lips (`a`, `c`).
> - **Wear (PASS):** Wear 1 dusty trousers/hems (`308`, `236`, `310`) and wear 2 sun-faded shoulders (`206`, `240`, `209`, `214`) read clearly; wear 3 hip/elbow rub reads clearly on `233` (`03b`), subtly on `208`/`207`, faintly on dark brown `250` (`07t`).
> - **Gear (PASS) / Removal (NA):** Back frame, spools, staff, belt, and bell match `23`; no removable item.
> - **Stature (PASS):** Uniform 97–103% scaling (`a`, `b`, `01`–`07`) keeps soles and shadows grounded.
> - **Wet/LOD (PASS):** Rainy `308` matches `23`'s upper-cloth darkening/sheen on Epic/Low (`c`); LOD0–2 hold silhouette, masks, and grey hair (`b`).
> - **Direction (PASS):** Muted mineral dyes and grounded wear fit `shuangjin-dark`, `field`, and `street`.
>
> RESULT overall=PASS distinct=PASS cloth=PASS hair=PASS skin=PASS wear=PASS gear=PASS removal=NA stature=PASS wetLod=PASS direction=PASS
> PAIRS 309/233=PASS 233/23=PASS 236/310=PASS 217/309=PASS 250/309=PASS 236/308=PASS 207/250=PASS 23/209=PASS 207/310=PASS 209/236=PASS 209/250=PASS 309/310=PASS 206/217=PASS

## D23 · model 10

> **Baseline & limits:** Clean `c136feef` (`VERSION` 0.3.0); governed by ART-050, AC-022, §10, T-ART-26, DEC-169/176/180, PROC-004, pinned `character-art.md`, and traced through `Looks.json`, `resident_wardrobe`/`hair`/`loads`, and `MurimResidentLook`. Unavailable: editor stills only (no packaged motion/crowd check), and this indoor post stays dry in rain under F-02 (open-sky cloth wetting untested).
>
> **Changes from first sight:** `10.png` confirms sharp bang tips and dim Low-night floor exposure are inherited, with `01t` matching `10.png` in all four settings. DEC-176 allows the youthful face under greying hair. `b` bottom proves LOD0–2 continuity rather than duplicate captures, `d` bottom-right is layout padding, and `115`'s matte pine skirt fits Dark wuxia.
>
> **Decisions:**
> - **Cloth (`PASS`):** Masks cleanly isolate vest, layer, and trim across `01`–`07`, `a`–`d` with undyed collar, skin, hair, shoes, and tools. Light (`57`/`66`) and dark (`199`/`75`/`68`/`79`/`281`) cloth preserves weave and fold shading under Epic/Low noon and night, matching `10.png`.
> - **Hair (`PASS`):** Black (`79`), chestnut (`115`), and greying (`75`, `a`) match roots and soften brows cleanly; greying (`232` `02t`, `284` `03b`, `75` `04b`) reads at 4.5 m in all four settings.
> - **Skin (`PASS`):** `a` shows subtle, clean weathering (`79` −2 paler, `115` −1, `75` +2 warmer face/hands) retaining painted depth.
> - **Wear (`FAIL`):** Wear 1 dust grades `281` (`01b`) and subtly `283` (`05b`) lower skirts; wear 2 sun-fades `75` shoulders/sleeves (`04b`, `a`). Wear 3 on `66` (`06b`, `d` bottom) is invisible even at 2 m noon on pale `FOG`/`RAIN` cloth—*remedy:* boost hip/elbow rub contrast or darken rub on pale dyes.
> - **Gear (`PASS`) / Removal (`PASS`):** Brush, ledger, right-hip case, and hairpin stay intact and undyed; left-hip manifest removes cleanly on all six `carry=1` rows (`d` top, `b` top/bottom `79` vs `115`) with no orphan straps, shadows, or holes.
> - **Stature (`PASS`):** 97%–103% reads naturally (`a`, `b`, `01`–`07`) with grounded soles.
> - **Wet/LOD (`PASS`):** `c` bottom `115` matches sheltered dry `10` in Epic/Low rain with no indoor wetness leak; `b` bottom holds silhouette, dyes, and removal across LOD0–2.
> - **Direction (`PASS`):** Matte palettes fit `shuangjin-dark.png`, `field`, and `street`.
> - **Distinctness (`FAIL`, all 91 pairs):** Three pairs fail in lamplight: `280/282` (`05t`/`04t`, Epic/Low night—dark vests and terracotta skirts collapse, leaving only sash trim), `68/79` (`07b`/`06t`, Low night, tight Epic night—black hair, dark vests, light sashes, dark plum-brown skirts merge), and unlisted `79/199` (`06t`/`03t`, Low night—black hair, dark brown vests, pale/tan sashes, very dark skirts converge). All remaining 88 pairs (other listed and all other unlisted combinations) **PASS** across all four settings. *Remedy:* widen `280`/`282`, `68`/`79`, and `79`/`199` main/layer luminance/hue separation under 2850 K lamps.
>
> **Overall (`FAIL`):** Fails on `wear` (`66`) and night `distinct` (`280/282`, `68/79`, `79/199`).
>
> RESULT overall=FAIL distinct=FAIL cloth=PASS hair=PASS skin=PASS wear=FAIL gear=PASS removal=PASS stature=PASS wetLod=PASS direction=PASS
> PAIRS 281/115=PASS 66/79=PASS 282/75=PASS 57/66=PASS 66/283=PASS 10/75=PASS 10/281=PASS 57/199=PASS 57/232=PASS 232/281=PASS 68/282=PASS 75/281=PASS 10/232=PASS 66/199=PASS 66/232=PASS 66/284=PASS 68/79=FAIL 68/280=PASS 79/280=PASS 79/282=PASS 79/284=PASS 199/232=PASS 280/282=FAIL 75/115=PASS 75/284=PASS 66/75=PASS 79/199=FAIL

## D24 · model 11

> **Baseline:** Reviewed Model 11 (Constable, 14 looks) at clean `c136feef` (`VERSION 0.3.0`) under `DEC-169`, `DEC-176`, `DEC-180`, `PROC-004`, `DEC-161`, `ART-050`, `AC-022`, `v0.4.0-technical-spec §10`, `T-ART-26`, pinned `character-art`, `11.png`, `shuangjin-dark`, `field`, and `street`. Editor surface review only (packaged play/crowds out of scope); all required Model 11 coverage is present.
>
> **Coat halves, belt seam, 234 at noon:** Splitting one quilted coat into `main` bodice and `layer` skirt (`garment_charts`) creates a two-piece jacket-and-skirt look on contrasting rows (`03b` 234, `06b` 143, `04t` 47, `01t` 285, `06t` 161). A narrow `main` sliver peeks beneath the leather belt above the red cord before jumping abruptly to `layer` across continuous quilting (`03b`, `01t`, `04t`, `06b`, `a` mid/right, `b` top-left). At noon (`03b`, `a` mid), `234`'s bright aqua-teal bodice over chalky `SALT` skirt washes toward the paving and breaks Dark wuxia weight.
>
> **Distinctness (91 pairs — FAIL):** Across Epic/Low noon and night at 4.5 m, 86/91 pairs separate; 5/91 fail at night: `143/161` (`06b`/`06t`, ENi/LNi, weak LN), `11/92` (`01b`/`07t`, ENi/LNi), `11/143` (`01b`/`06b`, LNi, tight ENi), `156/237` (`07b`/`05b`, LNi, tight ENi), and unlisted `11/161` (`01b`/`06t`, ENi/LNi). All remaining 51 unlisted combinations PASS across all four settings.
>
> **Verdicts & remedies:**
> - **Cloth (FAIL):** Masks protect skin/gear/collars cleanly, but the coat split, sub-belt seam, and `234` fail; match coat halves closely, hide the boundary under the belt, and deepen `234`.
> - **Hair (PASS):** Black (`216`), chestnut (`234`), greying (`161`) read cleanly at roots/temples/nape (`a`, `b`); cap naturally limits front greying at 4.5 m and `161`'s brows stay fairly dark.
> - **Skin (PASS):** Weathering (`-1`..`+2`, `a`, `01`–`07`, `c`) shifts face/hands subtly, keeping painted depth.
> - **Wear (FAIL):** `wear=2` sun-fade (`05t`, `05b`, `06t`, `b`) works, but `wear=3` turns `216`'s teal skirt into muddy brown blotches (`04b`, `b` top-right, `c`), and `wear=1` dust barely shows on olive `285`/`156` (`01t`, `07b`). Neutralize `wear=3` chroma, tighten contact zones, and raise `wear=1` contrast.
> - **Gear (PASS) / Removal (NA):** Retained cap, yoke, plates, belt, token, saber, boots stay clean; no removable item by design.
> - **Stature (PASS):** 97–103% scaling (`a`, `b`, `01`–`07`) stays grounded.
> - **Wet/LOD (PASS):** `216` LOD0–2 (`b` bottom) hold seamlessly; Epic/Low rain (`c` bottom) matches `11`.
> - **Direction (FAIL):** `234`, stark two-half splits, and blotched `216` break `shuangjin-dark`/`street`/`field` restraint.
>
> **Changed from first sight:** `11.png` proved the nostril smudge, yoke lift, night specular, and `01b` night shift are inherited; `b` bottom's trio is clean LOD0–2 continuity; `01`–`07` height shifts were crop framing. Overall: **FAIL**.
>
> RESULT overall=FAIL distinct=FAIL cloth=FAIL hair=PASS skin=PASS wear=FAIL gear=PASS removal=NA stature=PASS wetLod=PASS direction=FAIL
> PAIRS 216/76=PASS 156/143=PASS 76/241=PASS 76/234=PASS 156/285=PASS 47/161=PASS 11/143=FAIL 47/216=PASS 47/234=PASS 47/286=PASS 76/237=PASS 161/237=PASS 216/234=PASS 216/286=PASS 234/286=PASS 161/285=PASS 143/237=PASS 11/92=FAIL 11/234=PASS 11/237=PASS 47/92=PASS 76/161=PASS 92/143=PASS 92/216=PASS 92/234=PASS 92/286=PASS 143/234=PASS 11/49=PASS 49/92=PASS 241/286=PASS 47/76=PASS 47/143=PASS 76/143=PASS 143/161=FAIL 216/285=PASS 237/285=PASS 216/237=PASS 156/216=PASS 156/237=FAIL 11/161=FAIL
