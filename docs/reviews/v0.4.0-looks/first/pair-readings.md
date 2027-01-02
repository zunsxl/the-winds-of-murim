# Side-by-side readings · first catalogue

[Look review](README.md) · [Panel order and hashes](pair-readings.json)

Each of 3 fresh sessions saw up to twelve anonymous sheets. Each sheet shows the two people at noon and night on Epic, then Low. The second reading adds the IDs, scope, reference board and both lighting guides after the unaided record. There are 32 comparisons. The question here is whether the two looks can be told apart. These notes grant no model approvals.

The records omit local link destinations and wrap the replies as quotations. Hashes refer to the original messages.

## Q · Unaided

> All 10 sheets and all four panels per row were clearly visible.
>
> - **01.png: Distinguishable.** Top: olive mantle/tunic, bright grey sash, green pants. Bottom: tan mantle, teal tunic, brown sash, grey pants. Clear in all panels.
> - **02.png: Distinguishable.** Top: green sleeves/lower skirt, dark beard. Bottom: slate-grey sleeves/skirt, greying beard. Clear in all panels.
> - **03.png: Distinguishable.** Top: dark reddish-brown robe/sleeves, grey-white beard. Bottom: dark olive robe/sleeves, dark brown beard; subtler in far daylight.
> - **04.png: Distinguishable.** Top: purple tunic, charcoal-brown apron/pants. Bottom: blue tunic, dark green apron/pants. Clear in all panels.
> - **05.png: Distinguishable.** Top: dark teal bodice, red sash. Bottom: dark burgundy bodice, brown sash. Clear in all panels.
> - **06.png: Unclear.** Subtle teal vs forest-green robe shift in daylight merges into dark green under warm light and distance; collar, mantle, belt, and hat match.
> - **07.png: Unclear.** Minor teal vs forest-green robe shift fades in warm light; black vs brown hair shows close-up but is subtle at distance, with matching trim.
> - **08.png: Distinguishable.** Top: olive shirt, dark hair/beard, lighter grey pants. Bottom: brown shirt, grey-white hair/beard, darker pants. Clear in all panels.
> - **09.png: Distinguishable.** Top: purple/plum wrap top (dusty rose in warm light). Bottom: dark teal/green wrap top. Clear in all panels.
> - **10.png: Distinguishable.** Top: pale sage trousers, green tunic. Bottom: dark charcoal-brown trousers, muted taupe tunic. Clear in all panels.

## Q · Comparison

> **Checkout:** `t3/resident-looks-pr131-cc61181f` @ `ef7b93ca4`, VERSION `0.3.0`; local status: `M docs/reviews/v0.4.0-looks/README.md`, `M tools/shuangjin/residents/look_packets.py`, `?? docs/reviews/v0.4.0-looks/loads.md`.
>
> **Distinctness verdicts (supplementary only; no model waivers/overall approvals):**
> - **01 (214/23) PASS:** Olive vs tan mantle, teal vs olive tunic, grey vs brown sash, green vs grey pants hold in all four panels.
> - **02 (213/24) PASS:** Green vs slate-grey sleeves/skirt and dark vs greying beard stay clear across presets/lighting.
> - **03 (19/192) PASS (uncertain in Low noon):** Russet vs olive sleeves and grey-white vs darker beard separate in Epic and Low night, tightening in shaded Low noon.
> - **04 (89/212) PASS:** Plum vs blue tunic and brown vs dark-green apron/pants hold everywhere.
> - **05 (57/79) PASS:** Dark teal bodice/red sash vs burgundy bodice/brown sash stay distinct.
> - **06 (49/156) FAIL:** Subtle teal vs forest-green coat collapses under night light and flattens in Low noon; hat, yoke, red sash/collar, and hair match.
> - **07 (56/46) FAIL:** Near-matching teal vs forest-green robe merges at night with identical trim/silhouette; black vs brown hair is too subtle on Low.
> - **08 (165/3) PASS:** Olive vs brown shirt, dark vs grey-white hair/beard, and lighter vs darker pants clearly separate.
> - **09 (116/29) PASS:** Plum/dusty-rose vs dark teal/green top separates across all panels.
> - **10 (53/20) PASS:** Pale sage vs dark charcoal pants and greener vs taupe tunic give strong contrast everywhere.
>
> **Notes:** No unaided judgements reversed (panels 3–4 are Low 1080p, not farther distance). Opened only requested docs, code/tests (looks.py, Looks.json, `MurimResident*`, resident_wardrobe.py, look_audit.py), 10 sheets, shuangjin-dark.png, field.webp, street.webp; no review folders/edits/builds. Missing beyond this scope: rear/side views, rain, forced LODs, motion, capture metadata.

## J · Unaided

> All 11 sheets and panels were clearly visible.
>
> 01: Unclear. Charcoal quilted robe (top) vs muted lavender-grey (bottom) is subtle in daylight (1, 3) and nearly identical brown-grey at night (2, 4); same gear.
> 02: Distinguishable. Darker indigo quilted robe (top) vs lighter denim-blue (bottom), reading dark plum-charcoal vs lighter slate at night.
> 03: Distinguishable. Dark plum tunic, grey apron and pants (top) vs rust tunic, olive apron and pants (bottom) throughout.
> 04: Distinguishable. Cream sash, teal skirt, charcoal pants (top) vs dusty-rose sash, pale sage skirt, brown pants (bottom) throughout.
> 05: Unclear. Jade-green robe (top) vs cooler teal (bottom) shows in daylight (1, 3), but both read nearly identical dark green in warm light (2, 4); same trim.
> 06: Distinguishable. Dark charcoal tunic, tan pants (top) vs lighter teal-grey tunic, ochre chest/belt trim, slate-purple pants (bottom) throughout.
> 07: Distinguishable. Beige robe, maroon trim, grey hair, hip tube (top) vs terracotta robe, olive trim, cream hem, brown hair, no tube (bottom).
> 08: Distinguishable. Slate-purple capelet, sleeves, hem, seafoam robe (top) vs brown capelet, sleeves, hem, moss robe (bottom); clear in daylight, subtler at night.
> 09: Distinguishable. Slate-blue tunic (taupe warm), charcoal apron (top) vs teal-green tunic (olive warm), russet apron (bottom) throughout.
> 10: Distinguishable. Cooler violet robe, left-hip tube (top) vs warmer burgundy-mauve robe (redder even warm), no tube (bottom).
> 11: Distinguishable. Slate-blue jacket, coral-red trim/sash/stripe (top) vs olive-green jacket, brown trim/sash/stripe (bottom) throughout.

## J · Comparison

> Rev ef7b93ca4128ee6b5ff41c8add6d77c80d3ed9b3, VERSION 0.3.0; dirty docs/reviews/v0.4.0-looks (unopened) and look_packets.py. Opened all listed guides, DEC-169/176/180, v0.4.0 specs, character-art.md, looks.py, Looks.json, Resident look/subsystem/actor/wardrobe/audit code and tests, pairs-J 01-11, shuangjin-dark.png, field.webp, street.webp.
>
> Supplementary distinctness check only; no waivers or overall approvals. DEC-176 allows repeated faces; DEC-169 and ART-048/AC-018 require distinct looks across Epic/Low noon and night at 4.5 m.
>
> 01 143/241: FAIL. Subtle noon charcoal vs lavender-grey coat collapses into near-identical brown-grey on Epic/Low night; same trim and gear.
> 02 92/216: PASS. Darker indigo vs lighter denim-blue coat keeps clear value and hue contrast on Epic/Low noon and night.
> 03 270/247: PASS. Dark plum/grey vs rust/olive tunic, apron and pants separate clearly throughout.
> 04 45/231: PASS. Cream/teal/charcoal vs dusty-rose/sage/brown sash, skirt and pants stay distinct throughout.
> 05 278/31: FAIL. Noon jade vs teal collapses to near-identical dark green on Epic/Low night; same trim and scale.
> 06 4/224: PASS. Dark tunic/tan pants vs lighter teal-grey tunic, ochre trim and slate-purple pants hold throughout.
> 07 22/243: PASS. Beige/maroon, grey hair, hip tube vs terracotta/olive, cream hem, brown hair, no tube separate strongly.
> 08 298/90: PASS (uncertain Low night). Slate-purple vs warm brown capelet/sleeves/hem read clearly at noon, subtly at night as green robes converge.
> 09 187/117: PASS. Slate-blue/charcoal vs teal-green/russet tunic and apron hold across noon and night.
> 10 100/194: PASS. Violet robe with hip tube vs redder burgundy robe without tube holds throughout.
> 11 153/205: PASS. Slate-blue/coral-red vs olive-green/brown jacket and trim hold throughout.
>
> No unaided judgement reversed (01/05 unclear -> FAIL; 08 night subtlety flagged). Missing evidence: back/profile, wet, LOD captures and metadata.

## K · Unaided

> All 11 sheets and all panels were clearly visible.
>
> 01: Unclear. Close cool panels show black hair, purple robe, and dark ankles on top versus brown hair, dusty rose robe, and pale blue ankles below; robes merge in warm and far panels.
> 02: Distinguishable. Top blouse is olive green versus muted purple below in all panels.
> 03: Distinguishable. Top has olive tan robe, crimson sash, dark cuffs and trousers; bottom has sage green robe, brown sash, white cuffs, and beige trousers.
> 04: Distinguishable. Top has green tunic and brownish trousers; bottom has khaki olive tunic and blue trousers, clearest in daylight.
> 05: Unclear. Top has warm olive quilted robe and dark red collar; bottom shifts subtly to cooler sage green and paler tan collar, nearly identical in warm and far panels.
> 06: Distinguishable. Top jacket is slate blue versus olive green below in all panels.
> 07: Distinguishable. Top has rust brown tunic and whitish trousers; bottom has plum brown tunic and dark green trousers in all panels.
> 08: Distinguishable. Top has dark blue waist and hem bands; bottom has brick red waist and hem trim, pinkish cuffs, diagonal strap, and hip scroll case.
> 09: Distinguishable. Top has steel blue quilted robe and crimson collar versus sage green robe and pale rose collar below; clear in daylight, subtler warm.
> 10: Distinguishable. Top has rust brown jacket; bottom has plum purple jacket and dark hanging waist pouch.
> 11: Distinguishable. Top has brown hair, rust brown robe, and green ankles; bottom has black hair, muted purple robe, and purple grey ankles.

## K · Comparison

> Supplementary distinctness check only; no model waivers or overall approvals. Checkout ef7b93ca4, VERSION 0.3.0, dirty look_packets.py and two unopened v0.4.0-looks files. Opened the 11 pair sheets, shuangjin-dark.png, field.webp, street.webp, all requested docs and v0.4.0 specs (DEC-169, DEC-176, DEC-180, ART-048, AC-016 to AC-018, technical 9), character-art.md, Looks.json, looks.py, resident_wardrobe.py, resident_loads.py, look_audit.py, Resident Look/Actor/Subsystem code, and look tests.
>
> 01 289/133: FAIL. Noon shows hair, purple vs rose robe, and blue ankles, but night robes merge on both presets.
> 02 28/141: PASS. Olive vs purple blouse holds across all four settings.
> 03 15/204: PASS. Olive robe, crimson sash, dark cuffs and trousers vs sage robe, brown sash, white cuffs, beige trousers.
> 04 30/84: PASS. Green tunic and brownish trousers vs khaki tunic and blue trousers across settings.
> 05 285/161: FAIL. Olive vs sage coat and slight collar tint collapse nearly to twins at Epic and Low night.
> 06 198/163: PASS. Slate blue vs olive jacket holds across all settings.
> 07 125/88: PASS. Rust tunic and pale trousers vs plum tunic and dark green trousers.
> 08 167/129: PASS. Blue trim without gear vs red trim, pink cuffs, strap, and hip case.
> 09 47/161: PASS, uncertain at Low night. Blue vs sage coat and crimson vs pale collar read clearly at noon, narrowing at night.
> 10 264/183: PASS. Rust vs plum jacket and hanging waist pouch stay distinct.
> 11 288/60: PASS. Brown hair, rust robe, green ankles vs black hair, purple robe, dark ankles.
>
> No earlier reading reversed; 01 and 05 moved from unclear to FAIL. Missing evidence: back/profile turns, rain, LOD/motion, crowd spacing, and capture metadata.
