# Character baseline

**Target baseline (*Phantom Blade Zero*) vs. current baseline (non-regression floor raised 27 December 2026)** · [Target and current baselines](decisions.md#target-and-current-baselines) · [Where we stand](#where-we-stand) · [What the nine prove](#what-the-nine-prove) · [The next bar](#the-next-bar) · [What numbers miss](#what-numbers-miss) · [How PBZ does it](#how-pbz-makes-its-characters) · [Target frames](#target-frames) · [Order of work](#order-of-work) · [Evidence](#evidence-and-limits)

This file separates the **target baseline** — what we want our characters to reach (*Phantom Blade Zero*, PBZ) — from the **current baseline** — the state of our current models used as the non-regression floor so future models do not fall below this standard — and tracks the gap between them. Numbers such as 24 are resident IDs.

**The second pass closed much of the gap in construction. The gap in finish remains.** Skirts, coat tails, aprons, sashes, armour, hands and stances are now built. Hair, the fall of cloth, wear and colour are what still give our people away beside PBZ.

**What binds.** The [character model minimum](character-model-standard.md) holds the approved rules under [ART-RULE-005](decisions.md#art-sourcing-rules): the pinned comparison cast and the [raised floor](character-model-standard.md#raised-floor) form the **current baseline** (non-regression floor), and [PBZ](character-model-standard.md#target) sets the **target baseline** using the frames below. [Dark wuxia](decisions.md#character-direction) (`DEC-169`) sets the look for human characters; Hua Yan's costume stays locked under [DEC-173](decisions.md#playable-hero). The [next bar](#the-next-bar) is a non-binding work list closing current to target and fails no model by itself.

| Role | Standard | What it covers and current status |
|---|---|---|
| **Target baseline** (what we want) | *Phantom Blade Zero* + Murim direction | Released PBZ ([Target frames](#target-frames), [How PBZ makes its characters](#how-pbz-makes-its-characters)), governed by [ART-RULE-001](decisions.md#art-sourcing-rules) and [Target](character-model-standard.md#target), alongside [Dark wuxia](decisions.md#character-direction) (`DEC-169`; Hua Yan's costume locked under [DEC-173](decisions.md#playable-hero)). |
| **Current baseline** (non-regression floor) | Pinned first pass (`98285c04b`) + 27 Dec 2026 raised floor | Two layers under [ART-RULE-005](decisions.md#art-sourcing-rules) comprise the pinned [reference cast](character-model-standard.md#reference-cast) (24 repaired Shuangjin residents + repaired Hua Yan study) and the [raised floor](character-model-standard.md#raised-floor) evidenced by the 9 team-accepted second-pass residents ([What the nine prove](#what-the-nine-prove), [What numbers miss](#what-numbers-miss)). The second pass remains outside the game. [PROC-004](decisions.md#standing-rules) and owner exceptions stay open. |
| **Gap & next bar** (non-binding work list) | Current → target diagnostics | [Where we stand](#where-we-stand), [The next bar](#the-next-bar), [What light explains](#what-light-explains) and [Order of work](#order-of-work) measure how far our current baseline sits from the PBZ target baseline and fail no model by themselves. |

## Where we stand

This comparison measures the gap between the **current baseline** and the *Phantom Blade Zero* **target baseline**. The scores and measurements below describe the nine [second-pass residents](../ArtSource/Characters/ShuangjinR2/README.md) whose pictures were accepted by 27 December 2026 (03, 05, 06, 08, 09, 11, 15, 18 and 24). The [per-person record](../ArtSource/Characters/ShuangjinR2/README.md#state-of-every-person) covers the other 15, Hua Yan and subsequent refinements. Those later studies leave the pins, floor and historical scores unchanged.

![The nine finished residents, front and back](../ArtSource/Characters/ShuangjinR2/previews/finished.webp)

| Feature | First set beside PBZ townspeople | The nine beside PBZ townspeople | What still gives it away |
|---|---|---|---|
| Variety | **Ahead** | **Ahead** | Boots and flat shoes repeat |
| Eyes | **Level** at talking distance | **Level** | |
| Pose | **Well behind** | Slightly behind | Upright and square. PBZ's farmer stoops under his load |
| Hands | Behind | Slightly behind | They hold and rest. Knuckles and nails are soft up close |
| Costume design | Behind | Slightly behind | Little is torn, tucked or mended out of need |
| Material separation | Behind | Slightly behind | Dyed cloth still shares one dry finish |
| Face | Slightly behind | Slightly behind | One strong expression, held still |
| Skin | Behind | Behind | Patches of red and brown instead of pores |
| Silhouette | Behind | Behind | Round, inflated shoulders and upper sleeves, mostly where the old sculpted jacket remains |
| Colour | Behind | Behind | 05, 06, 08 and 18 are too bright for Dark wuxia |
| Cloth | **Well behind** | Behind | Smooth planes. Folds do not start at the ties, elbows and armpits |
| Hair | **Well behind** | Behind | Ropey locks of one width, a hard hairline, blunt beards |

The first score is that of 26 December, by one reviewer who saw no other notes. The second score and the last column are a reading by the coordinator **who directed the second pass**. They compare Blender studio renders with PBZ gameplay. Treat them as a work list, never as a verdict. See [later readings in the Unreal lab](../ArtSource/Characters/ShuangjinR2/REFINEMENT.md) separately.

**Beside PBZ's main characters nothing is level.** The watchman (24) comes closest: overlapping metal scales, a torn cloak and a loaded belt. His cloak, hair and boots are still behind the hero dress frames.

### What the examination measured

| | First set | The nine |
|---|---|---|
| Triangles at full detail | 90,000 to 101,000 | 127,000 to 209,000 |
| Clothes | Part of the body's single skin | New layers with 28,000 to 111,000 triangles. **Not everything is new:** between 0.4 m² (18) and 1.5 m² (09) of old cloth, footwear and headwear stays on the body surface. On 03, 06, 09, 15 and 24 that includes large parts of the upper garments |
| Detail on new cloth | 8 to 23 texture pixels per cm | **127 to 196** |
| Detail on what is left of the body map: hands, forearms, shoes, remaining jackets and collars | 8 to 21 | 16 to 21. **A close view needs about 24** |
| Detail on faces | 58 to 82 | The same. No gain |
| Hair | A shell with fine strands on about 10% of it | 1,143 to 2,429 cards for hair, brows and beard |
| Face | Cannot move | Separate eyes, closing lids, teeth and tongue, 51 face shapes |
| Joints | 89 | 91 to 106, the extra ones for hanging cloth and cords |
| Stretched cloth, both arms overhead | 0.2 to 1.6% on the same nine | **0.1 to 2.2%.** Worse on 03, 05, 06 and 08 |

## What the nine prove

**Current-baseline evidence (raised floor).** These results exist in the nine accepted second-pass residents, so the [raised floor](character-model-standard.md#raised-floor) of the current baseline now requires them.

- **Layers.** A skirt, a coat tail, an apron, a sash and a cloak can each be a surface of its own and survive a walk. Look at 09's split coat and 24's cloak over scales.
- **Period closures.** Every webbing brace and slider is gone. Rope, knots, toggles and bronze rings carry the loads instead (06, 08).
- **Armour.** 24 wears modelled scales that overlap and move with him.
- **Hands with a job.** Fingers close round the staff (15), the rope (06) and the thread (18), or rest on the belt (24).
- **A stance per trade.** Nobody shares the open claw or the preview pose.
- **Faces that keep their warmth.** The painted depth survived the new eyes, lids and mouth.

## The next bar

**Gap and non-binding work list (current → target).** Ordered by how much of the gap to the PBZ target baseline each item would close at 2 to 6 m. The last column says who already shows it.

| Aim | Pass when | Nearest today |
|---|---|---|
| **1 · Hair that reads as hair** | At 2 m no lock looks like a cord: widths and values vary within a lock, the hairline breaks into single hairs over at least 1 cm, and beards thin out towards the cheek and the tips. Compare with the [elder](#target-frames) and [Yu'er](#target-frames) | 15 from the side. No beard passes |
| **2 · Cloth with weight** | No sculpted jacket is left: every visible garment is cut and draped, sleeves included. Folds start at a tie, a strap, an elbow or an armpit and die out. No plane wider than a hand is smooth on a bent arm or a back. Upper sleeves hang from the shoulder instead of standing out round | 24's cloak, 18's jacket |
| **3 · Wear with a cause** | Each figure shows at least three kinds of wear in the places its work makes them: a frayed or trodden hem, polish under the hand, dirt that climbs from the ground, a mend that holds something | 03's scorched apron, 06's hems |
| **4 · Darker dyes** | In grey light one large shape and at most two small accents carry colour. Bright russet, teal and purple step down until the face is the brightest warm area | 09, 11, 24 |
| **5 · Skin at talking distance** | Pores and fine lines in the surface, varied over nose, cheek and lip, seen under moving side light. No red or brown patch without a cause. No soft-edged paint between beard and lip | None |
| **6 · No weak spot below the face** | At least 24 texture pixels per cm on hands, shoes and every visible part of the body map. Three or more shapes of footwear across the cast | None |
| **7 · Arms overhead** | At most 0.5% stretched surface, and no tear one can see, for everybody who raises both arms in the game | 09, 15 and 18 |
| **8 · Proof in the engine** | The same nine in Unreal under the game's lighting, in noon sun, shade, rain and lamplight, in motion | None on 27 December. Later lab captures use fixed lighting. |

## What numbers miss

**Current-baseline evidence (required close look).** All nine passed about 300 measured checks each. **The same checks also passed 27 December builds of 13 other residents that had faults one can see**, justifying the raised-floor close-look rule (rows 1–5 were repaired on those residents in the subsequent 27–28 December rebuilds; see the [per-person record](../ArtSource/Characters/ShuangjinR2/README.md#state-of-every-person)). Every fault below was found by looking at close views, so look before calling anyone finished: head and collar from 330°, chest, both sides of the waist, both hands and the back, each at least 500 pixels wide.

| Look for | Found on |
|---|---|
| A lower layer coming through the one above: sash through straw, sleeve through a band, apron through a sash end | 02, 12, 19, 22 |
| Skin colour painted on cloth, or cloth colour on skin, at collars, cuffs and openings | 01, 14, 17, 20 |
| Remains of the old sculpt: a scrap of cord, a flap, a cut band end lying on skin | 10, 13, 16 |
| Something floating: a fringe or a thread that lost its cloth | 04 |
| A strap that dives into the garment instead of lying on it | 23 |
| Teeth coming through the lip when the head turns, because mouth and lips follow different joints | Hua Yan, repaired |
| A tool that turns into a crooked wedge in the reduced models | 14 and 19, repaired |

A test for the first row is started but unreliable: it finds three of five known places.

## What light explains

**Gap diagnostic (current → target).** We relit eight current models in Blender to resemble PBZ's scenes. The share of the gap to the target baseline that went away, by eye:

| Part | Share |
|---|---|
| Whole figure | About half |
| Faces of older residents | About half |
| Faces of young women | About a third |
| Cloth | About a quarter |
| Hands | Almost none |

This shows potential. Blender traces light more completely than the game does, so repeat the test in Unreal before relying on it.

## How the first set fell short

**Current-baseline history (pinned first pass).** This record explains why the second pass was built. The faults below belong to the [reference cast](character-model-standard.md#reference-cast) at revision `98285c04b`, which remains the pinned comparison layer of the current baseline.

| Fault | Evidence |
|---|---|
| Nothing moves | 89 body joints on every model. No face joints, morph targets, animation, cloth or physics. *Measured* |
| Hair is moulded | Head, hair, eyes and clothes share one surface. Fine strands lie over a median of about 10% of the hair. *Measured* |
| Cloth lacks detail | 8–23 texture pixels per cm, against 58–82 on faces. A 30° lens at 2 m and 2560 pixels wide needs about 24. *Measured* |
| Shadow is painted into cloth | Brightness within one dye varies by a median of 4.5 times inside 10 cm. Part of that is wear. *Measured* |
| Armour is not metal | The sculpted armour, crowns and buckles have almost no metal in their material maps. *Measured* |
| One response for everything | Every material shares a coarse 5.5–7.5 mm weave. Unreal uses no skin, eye, hair or cloth shading. *Measured* |
| Modern webbing | Paired braces on eight residents, a cross strap with a modern slider on six more. *Seen* |
| Hands | Most free hands share one open claw. None grips a tool. *Seen* |

## How PBZ makes its characters

**Target-baseline reference (*Phantom Blade Zero*).** Publicly documented craft and limits of the released game we aim to match.

- **Scans first.** S-GAME says its models are "built upon 3D scans of our phenomenal cast, who also provided the facial capture performances" ([quoted by GamingBolt][gb]). Its 3D lead describes [reshaping a scan][gs] and adjusting skin and make-up afterwards.
- **Two sets of hair.** Key characters have strands for cutscenes and cards for combat ([GamerSky][gs]). On PC the high-quality hair option also affects play and costs 19% of performance ([Wccftech][wtune]).
- **Three levels of quality.** Compare main characters in cutscenes, main characters in play and ordinary people in play separately.
- **Weak spots.** Stiff faces are the most consistent criticism, from [ComputerBase][cb] to the only drawback in [IGN China's 10/10][ign]. Some players also report repeated faces and fixed stares among townspeople ([TapTap][tap]). Those reports are consistent but uncommon.
- **Unknown.** We found no published triangle counts, texture sizes, joint counts, detail levels, or cloth, skin and eye methods. Do not present a number as PBZ's.

## Target frames

**Target-baseline reference (*Phantom Blade Zero*).** These published frames define the [target comparison](character-model-standard.md#target). **Gameplay** includes the dialogue camera. Download the file, check its hash and keep it out of the repository. If a link changes, record the replacement here with a new hash.

| Use for | Frame | Label and date | SHA-256 |
|---|---|---|---|
| Face, hair, layered dress, hands | [Yu'er and Soul in dialogue][f01], 4K, Ultra. **The best single frame** | Gameplay · 27 October 2026 | `47a12bdab29518afb44281296dedbc63c2e0388f723b198810d22fdbc7a337b8` |
| Face, hands, posture of an ordinary man | [Shopkeeper Niu][f02] | Gameplay · 30 October 2026 | `456556bfbf69af19f849534e7798ff75c90d7c3bf26ee300bb0da0153ffcac80` |
| Townsperson, full figure in daylight | [Yu'er in the bamboo][f10] | Gameplay · 29 October 2026 | `9465ecc978f092e52568fde2d4ce254376a712141d894a075403d97f1856c5f7` |
| Posture and worn dress | [Old farmer in a straw cape][f04] | Gameplay · 30 October 2026 | `89be70c2a90e4de902a07a2ec7a446e0e193fef4993fc8e7f6353ab27e2a66ca` |
| Hair from behind | [Young lord's topknot][b01] | Gameplay · 30 October 2026 | `8b4c769aa073684593667df8bd7d8e6981fefc5eba707590ba2dd68a966486fe` |
| Hero dress, front | [Soul standing][d01] | Gameplay · late October 2026 | `2dba34bb016417cc2be8eef73e0da691b83e8d3ba23b8d9697cc967286a5b5f4` |
| Hero dress, back | [Soul from behind][d02], 4K, Ultra | Gameplay · 27 October 2026 | `3d75e15f7ffd898e1b1729479169152ad894569584cb274e53d7a24bd13a5535` |
| Aged face, hairline, beard | [Elder with goggles][a07] | In-engine cinematic · 21 July 2026 | `08dae21de32f2530316377f2516f08b42d26e518b7d0f675ac458d28fae44a96` |

Two gaps remain. No movement clip is listed yet, so choose and hash one before judging motion. No clear close view of an unnamed townsperson turned up. Yu'er is a named villager and stands in for them.

PBZ's frames have faults too. In the first one Yu'er's hair dissolves over the shoulder and the lower hand is simplified. In the second the shopkeeper's skin is waxy. Match the strengths.

## Order of work

**Work list of 27 December.** This was the suggested sequence for bringing the cast closer to the PBZ target frames. See the [28 December rebuilds](../ArtSource/Characters/ShuangjinR2/HANDOFF.md), the [28 December facial detail review](reviews/shuangjin-faces/README.md) and [subsequent refinements](../ArtSource/Characters/ShuangjinR2/REFINEMENT.md) for current results and remaining work.

1. **Finish the second pass.** Repair the faults listed for the other 15, then repeat the close look on all 24.
2. **Open the finished ones in Unreal.** Half of the full-figure gap was light. Nobody knows yet how much of the new cloth, hair and armour survives the game's own lighting.
3. **Hair, then the fall of cloth.** They are the two features still furthest from the frames. Try both on 24, 15 and 18. Replace the sculpted upper garments of 03, 06, 09, 15 and 24 in the same step, because no setting can make them hang.
4. **Dyes and wear** for 05, 06, 08 and 18. This needs new maps and no new shapes.
5. **Hands, shoes and skin detail** in the body maps.
6. **One acting clip in Unreal**, by the watchman or Hua Yan, before any claim about faces in motion.

Keep the [painted depth and warmth](character-model-standard.md#technical-checks) of the faces throughout.

## Evidence and limits

- **The nine.** The table under [What the examination measured](#what-the-examination-measured) measured the delivered GLB files of 27 December 2026 and their 27 December check reports (preserved in Git history); [ArtSource/Characters/ShuangjinR2/checks/](../ArtSource/Characters/ShuangjinR2/checks/) now holds the rebuilt and refined reports (hair roots under 1 mm on all 24 residents, 89 to 99 joints, front slits closed). Pictures are Blender studio renders at 1440 pixels. Density is the median over the surface, weighted by area. The stretch figures come from the [first set's report](../ArtSource/Characters/Shuangjin/validation.json) and the 27 December ones.
- **What acceptance meant on 27 December.** The coordinator accepted the pictures before independent review. The nine then exceeded two limits that only the owner can waive. Hair roots lay up to 6 mm under the skin (allowed 1 mm), and the rigs carried extra joints. On 09 and 24 the leg stood in an open front slit during the walk. A painted patch under the nose had a hard edge on 09 and a softer one on 06 and 08. See the [open exceptions](../ArtSource/Characters/ShuangjinR2/README.md#not-approved-yet) for which limits remain open after the later rebuilds.
- **Playable `v0.3.0` Hua Yan is separate.** The in-game playable hero ([ART-043](../ArtSource/ART_README.md#hua-yan-on-foot--26-december-2026--v030)) derives from the pinned `98285c04b` study — adding 40 loose-hair joints, `T_HuaYan_Worn_MSK`, owner-allowed sandal weight adjustments, and the 28 December 2026 owner-allowed local hip and upper-thigh skin-weight repair under [DEC-173](decisions.md#playable-hero) ([costume proof](../ArtSource/Characters/HuaYanHero/costume_proof.json): 6,406 rig/FBX vertices and 6,405 stored vertices on existing joints, with rest surface, costume and textures unchanged) — and received "Accept with notes" from both reviewers on the 27 December editor-mode [PROC-004 captures](reviews/v0.3.0/README.md), followed by a working editor-mode [PROC-004 still reading](reviews/v0.3.0/stride-and-cuts.md#visual-review) on 28 December (both readers passed the revised offscreen stills). The [working turn review](reviews/v0.3.0/turn-recovery.md#verification) closed the `HeroLegs.SlidesAlongWalls` finding. Real-time playback, live HUD, packaged review and owner acceptance remain open. The playable model is separate from the second pass's unreviewed `SK_SJ2_25_HuaYan`.
- **The first set.** Separate passes covered PBZ's published methods, PBZ's images, our model files, our documents and an art review of the pictures, all on 26 December 2026.
- **Stills only.** Nobody judged either game in motion.
- **The first set's engine views undersell it.** The published [captures](../ArtSource/Characters/Shuangjin/previews/engine/captures.json) were taken with global illumination, ambient occlusion and reflections off. The game turns global illumination and reflections on.
- **Source quality.** Several PBZ frames are compressed images from guides with unknown settings.
- **Sourcing.** We used public pages and opened no game file, mod or leak. Follow [ART-RULE-003](decisions.md#art-sourcing-rules).

See also the [movement baseline](movement-baseline.md) and [camera baseline](camera-baseline.md).

[gb]: https://gamingbolt.com/phantom-blade-zero-studio-says-every-single-piece-of-content-is-hand-crafted-by-real-artists
[gs]: https://www.gamersky.com/news/202610/2235997.shtml
[wtune]: https://wccftech.com/how-to/phantom-blade-zero-pc-performance-analysis-tuning-guide-how-to-get-the-best-experience-on-pc/
[cb]: https://www.computerbase.de/artikel/gaming/phantom-blade-zero-benchmark-test.100022/
[ign]: https://www.ign.com.cn/phantom-blade-zero/63609/ying-zhi-ren-ling-you-xi-ping-ce-10-fen-ign-zhong-guo
[tap]: https://www.taptap.cn/review/51066550
[f01]: https://cdn.wccftech.com/wp-content/uploads/2026/10/20261025030757_1.jpg
[f02]: https://img1.gamersky.com/image2026/10/20261030_fxy_625_1/16410.jpg
[f04]: https://img1.gamersky.com/image2026/10/20261030_fxy_625_1/14057.jpg
[f10]: https://img1.gamersky.com/image2026/10/20261029_fxy_625_3/1362.jpg
[b01]: https://img1.gamersky.com/image2026/10/20261030_fxy_625_1/14569.jpg
[d01]: https://pics.computerbase.de/1/2/5/6/3/0-57387e781f4cac7f/24-1080.7cc551ec.jpg
[d02]: https://cdn.wccftech.com/wp-content/uploads/2026/10/20261025032027_1.jpg
[a07]: https://pbz.s-game.com/assets/media/screenshots/001.jpg
