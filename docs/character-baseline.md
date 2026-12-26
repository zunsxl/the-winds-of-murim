# Character baseline

**Measured against Phantom Blade Zero** · 26 December 2026 · [Where we stand](#where-we-stand) · [What light explains](#what-light-explains) · [What it cannot explain](#what-light-cannot-explain) · [How PBZ does it](#how-pbz-makes-its-characters) · [Target frames](#target-frames) · [Order of work](#suggested-order-of-work) · [Evidence](#evidence-and-limits)

Use this file to see how far the cast is from *Phantom Blade Zero* (PBZ) and which published frames to compare against. It covers the 24 Shuangjin residents and the Hua Yan study at revision `98285c04b`. Numbers such as 24 are resident IDs.

**Beside townspeople our faces are close. Hair, cloth and pose are not.** Our cast has more variety than PBZ's ordinary people, and its eyes hold up at talking distance. Beside PBZ's main characters nothing is level or ahead. About half of the full-figure gap is light and colour, by eye.

**What binds.** The [character model minimum](character-model-standard.md) holds the approved rules, including the [target](character-model-standard.md#target) that uses the frames below. [Dark wuxia](decisions.md#character-direction) sets the look. The findings here are evidence, and the [order of work](#suggested-order-of-work) is a suggestion.

## Where we stand

One reviewer judged the still images without seeing the other notes.

| Feature | Residents beside PBZ townspeople | Fighters and Hua Yan beside PBZ main characters |
|---|---|---|
| Variety | **Ahead** | Behind |
| Eyes | **Level** at talking distance | Behind |
| Face | Slightly behind | Behind |
| Skin | Behind | Well behind |
| Costume design | Behind | Well behind |
| Material separation | Behind | Behind |
| Hands | Behind | Behind |
| Silhouette | Behind | Well behind |
| Colour | Behind | Behind |
| Hair | **Well behind**, beards behind | Well behind |
| Cloth | **Well behind**, behind in matched light | Well behind |
| Pose | **Well behind**, behind once preview poses are allowed for | Well behind |

- **Closest to PBZ:** watchman (24), pot mender (19), guild broker (12). A separate audit of the model files also put 24 and 19 near the top.
- **Furthest:** offering florist (21), skein dyer (07), lighter pilot (02).
- **Closest to Dark wuxia:** 24, 04, 12, 11, then 09 and 16. **Too colourful for it:** 21 most of all, then 13, 17, 19, 08, 18, 07, 06 and 02. The cast is further from that direction than from PBZ's townspeople.
- **Hua Yan** has the finest face. She has no layered costume, weapon or reduced detail level, so she cannot show whether a playable hero is finished.

**Ours holds up well** in the range of faces, ages and trades, the aged faces of 08, 17 and 19, and the thickness of cuffs and collars.

## What light explains

We relit eight models in Blender to resemble PBZ's scenes. The share of the gap that went away, by eye:

| Part | Share |
|---|---|
| Whole figure | About half |
| Faces of older residents | About half |
| Faces of young women | About a third |
| Cloth | About a quarter |
| Hands | Almost none |

This shows potential. Blender traces light more completely than the game does, so repeat the test in Unreal before relying on it.

## What light cannot explain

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

The [known limits](character-model-standard.md#known-limits-of-the-reference) say what a new character must show instead. None of the 25 models is imported into the game.

## How PBZ makes its characters

- **Scans first.** S-GAME says its models are "built upon 3D scans of our phenomenal cast, who also provided the facial capture performances" ([quoted by GamingBolt][gb]). Its 3D lead describes [reshaping a scan][gs] and adjusting skin and make-up afterwards.
- **Two sets of hair.** Key characters have strands for cutscenes and cards for combat ([GamerSky][gs]). On PC the high-quality hair option also affects play and costs 19% of performance ([Wccftech][wtune]).
- **Three levels of quality.** Compare main characters in cutscenes, main characters in play and ordinary people in play separately.
- **Weak spots.** Stiff faces are the most consistent criticism, from [ComputerBase][cb] to the only drawback in [IGN China's 10/10][ign]. Some players also report repeated faces and fixed stares among townspeople ([TapTap][tap]). Those reports are consistent but uncommon.
- **Unknown.** We found no published triangle counts, texture sizes, joint counts, detail levels, or cloth, skin and eye methods. Do not present a number as PBZ's.

## Target frames

These are the published frames for the [target comparison](character-model-standard.md#target). **Gameplay** includes the dialogue camera. Download the file, check its hash and keep it out of the repository. If a link changes, record the replacement here with a new hash.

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

## Suggested order of work

Try steps 1 to 4 on the watchman (24), pot mender (19) and customs scribe (10) before the whole cast. They cover armour, an aged worker and a young woman. Keep the [painted depth and warmth](character-model-standard.md#technical-checks) of the faces.

1. **Light and colour.** Show them in Unreal with the game's own lighting. Make the garment colours darker and dirtier.
2. **Hair.** Replace the moulded hair with cards, and use strands for close-ups.
3. **Cloth.** Add a real weave and a separate roughness for each material. Fray the hems. Take the painted shadow out of garments only.
4. **Costume and hands.** Remove the webbing, rebuild the watchman's scales, vary the stances and put tools in hands.
5. **A face that moves.** Give one principal a layered costume, a face rig and the acting clip.

## Evidence and limits

- **Method.** Separate passes covered PBZ's published methods, PBZ's images, our model files, our documents and an art review of the pictures. The joint and animation counts were repeated on all 25 files, and the metal check on four.
- **Stills only.** Nobody judged either game in motion.
- **Our captures undersell us.** The published [engine views](../ArtSource/Characters/Shuangjin/previews/engine/captures.json) were taken with global illumination, ambient occlusion and reflections off. The game turns global illumination and reflections on.
- **Source quality.** Several PBZ frames are compressed images from guides with unknown settings. The scorecard is one reviewer's judgement of a small sample.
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
