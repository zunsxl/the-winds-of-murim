# Unaided · Art Reviewer

[Look review](README.md) · [Sheets and look IDs](capture.json) · [Frame index](frames.tsv)

## R01 · Model 17

> **Shared (`01`–`07`)**: 14 palette swaps on one face/mesh/pose/patches; col-3 faces crush dark, night faces glow orange, day left-apron shows dark wedge (shadow vs mesh?). Order: *repeats; issues; unreadables; uncertain; verdict*.
>
> - 01.png Base only; bot hat-basket tangent, bokeh; col-3 faces, bot night pants; basket pop-in; **Conditional/Revise**.
> - 02.png Bot near-repeats `06` bot; day hat tangents; col-3 faces, night patches; overlap intent; **Revise**.
> - 03.png Top echoes `01` bot at night; hat tangents, bokeh; col-3 faces, dark bottoms; unseen backs; **Revise**.
> - 04.png Top near `05` bot at night; bot tangent, bokeh; col-3 faces, night detail; basket pop-in; **Conditional**.
> - 05.png Both grey-haired, bot near `04` top; hat tangents, muddy bot; col-3 faces, crushed night; separation; **Revise**.
> - 06.png Bot near-repeats `02` bot; hat tangents, bokeh; col-3 faces, bot night pants; dedup intent; **Revise**.
> - 07.png Top echoes `05` bot; hat tangents, bokeh; col-3 faces, bot night crush; shorter bot scale; **Revise**.
> - a.png One face across 3 variants; drifting gaze, flat teeth, blotchy skin, chunky bangs, faceted brim, stiff grip, strap clip; body cropped; face/height intent; **Revise**.
> - b.png 3 identical `01`-top far shots; clean top backs, slight strap pinch; far detail, 12 backs absent; LODs vs dupes; **Conditional**.
> - c.png `01` top only; waxy orange night face, pale rain face, dry cloth on wet stone; blank quadrant; wet-cloth shader; **Revise**.

## R02 · Model 05

> - 01.png: Near-repeat rows (olive/brown vs olive/maroon). Cool-far crushes darks; weave unreadable. Uncertain if subtle delta intended. Revise.
> - 02.png: No repeats. Cool-far crushes darks; top skirt shifts grey-to-tan warm; far detail unreadable. Uncertain on shift limit. Conditional pass.
> - 03.png: Near-identical dark skirts. Bottom indigo shifts grey-green warm; folds/canister unreadable cool. Uncertain on canister role. Revise.
> - 04.png: Echoes 02B/03B. Bottom crushes black; top shifts blue-to-green warm; col-3 faces unreadable. Uncertain on overlap. Revise.
> - 05.png: No repeats. Top muddy, bottom crushes cool; skirt shifts warm; far canister unreadable. Uncertain on exposure target. Conditional pass.
> - 06.png: Top recalls 01. Bottom navy shifts plum-brown warm; col-3 canisters/brocade unreadable. Uncertain on contrast target. Conditional pass.
> - 07.png: No repeats. Top collapses near-black cool (canister unreadable); bottom clear. Uncertain on dark floor. Revise top, pass bottom.
> - 08.png: Bottom repeats 06B/01T. BR crops eyes, sleeve blocks chin; BL clips bun; lid hovers; top-far unreadable. Uncertain on crop. Revise.
> - a.png: Repeats 06B/03T/01T. Col-1 framed low; grey hair keeps brown brows; lid hovers. Unreadables: none. Uncertain on shared face. Conditional pass.
> - b.png: Top repeats 06B/01T (back); bottom repeats identical 01T 3×. Awkward rear arm silhouette; bottom diffs unreadable. Uncertain if LOD bug. Revise.
> - c.png: Repeats 01T 4×. Cool distance severely underexposed, black-crushed; empty BR; far face/jar unreadable. Uncertain on distance light. Revise.
>
> Overall provisional verdict: Revise before sign-off.

## R03 · Model 11

> **Shared (01–07):** Same mesh/face/hat/mantle/belt/boots/pose; only tunic/skirt recolored. Night light browns blues/greens; far shots lose trim/pendant.
>
> - 01.png: Near-repeats: top≈03-bot, bot≈05-top (night). Issue: night hue flattening. Uncert: monochrome intent. Unread: far belt/boots. **Conditional.**
> - 02.png: Bot skirt≈05-bot. Issue: teal turns green at night. Uncert: pauldron symmetry. Unread: far weave/face. **Pass.**
> - 03.png: Repeat: bot≈01-top (merges night/far). Issues: slate-blue browns at night; red skirt seam. Uncert: seam intended? Unread: far folds. **Revise.**
> - 04.png: Top reused in a/b/c. Issue: bot blue greys at night. Uncert: night albedo target. Unread: far pendant/hilt. **Pass.**
> - 05.png: Near-repeats: top≈01-bot; bot≈02-bot/04-top (night). Issue: weak night separation. Uncert: palette budget. Unread: far seams. **Conditional.**
> - 06.png: Near-repeat: top≈07-top. Issue: bot navy loses hue at night. Uncert: plum target. Unread: far trousers. **Conditional.**
> - 07.png: Strong near-repeat: top≈06-top (near-identical night). Issue: bot skirt crushes dark. Uncert: subtle value split? Unread: far quilting. **Revise.**
> - a.png: Repeat: identical face across 3 cols. Issues: col-1 hat cropped; nostril smudge; boxy mantle; waxy cap. Uncert: face variety scoped? Unread: skirts. **Revise.**
> - b.png: Repeat: bottom 3 identical (04-top). Issues: unstrapped scabbard, slight hand-hilt clip; muddy back mantle; right-edge bar. Uncert: LOD test? Unread: bottom deltas. **Revise.**
> - c.png: Repeat: all 4=04-top. Issues: cropped hat, nostril/chin shadow, faceted mantle; dry boots on wet stone; black void. Uncert: active rain? Unread: far face/pendant. **Conditional.**

## R04 · Model 02

> - **01.png**: Repeats: none. Issues: identical silhouette across both palettes; stiff hands; navy pants crush in far night. Uncertainty: intended silhouette reuse. Unreadables: far day faces (brim shadow); hip tool. Verdict: Conditional pass.
> - **02.png**: Repeats: none (reuses `01.png` mesh/views). Issues: palette-only variety across all 4; harsh warm night uplight; far day face crush. Uncertainty: required variant distinction. Unreadables: far day faces; hip props. Verdict: Conditional pass.
> - **a.png**: Repeats: same young face across all 3. Issues: chin strap clips with bright jaw gaps; grey hair clashes with young face; blobby hat weave; rope embeds in straw; uneven gaze. Uncertainty: center height intentional or framing. Unreadables: 4th variant missing. Verdict: Needs fixes.
> - **b.png**: Repeats: bottom 3 wide panels identical. Issues: bystander arm intrudes top-right edges; black right border; cluttered left rope junction. Uncertainty: capture bug vs sequence; object under left rope. Unreadables: wide faces; variants 3–4 backs. Verdict: Fail (recapture).
> - **c.png**: Repeats: none. Issues: chin-strap jaw artifacts persist; waxy cheek uplight; minimal wet cloth darkening. Uncertainty: expected rain shader response; single variant tested. Unreadables: far wet face; other variants untested. Verdict: Conditional pass.
> - **d.png**: Repeats: none. Issues: straw cards pierce shoulder rope; left fid clips sash unattached; stiff sash ends. Uncertainty: absent right fid intentional or bug. Unreadables: head, hat, legs cropped. Verdict: Needs fixes.

## R05 · Model 06

> **Shared (01–07):** 14 recolors on one mesh/hat/basket/apron/pose; warm night shifts cool dyes olive/brown (uncertain if intended torch tint); col 3 (shaded day) crushes face/collar under hat brim; left-hand item unreadable.
>
> - **01.png**: Both rows repeat brown tunics; night darkens top blue sash, shifts bottom teal green. *Verdict: Pass (minor).*
> - **02.png**: Teal/plum (top), olive/tan (bottom); night shifts teal olive; bottom echoes 06-top tunic/sash. *Verdict: Pass (minor).*
> - **03.png**: Top vivid blue collapses to drab grey-olive at night; bottom forest/grey holds. *Verdict: Tune top.*
> - **04.png**: Charcoal-brown/rust (top), grey/navy/green (bottom) distinct; grey warms tan at night. *Verdict: Pass.*
> - **05.png**: Slate-blue (top), green/pink/charcoal (bottom) distinct; pale calf dust stands out on dark pants. *Verdict: Pass.*
> - **06.png**: Top olive/dark-sash near-repeats 02-bot; bottom purple-indigo pants read slightly vivid in day, near-black at night. *Verdict: Tune.*
> - **07.png**: Plum/grey (top), navy/green/beige (bottom); night warms plum rust, navy olive-brown. *Verdict: Pass.*
> - **a.png**: Shows 07-bot, 02-bot, 06-top (confirms 02-bot/06-top closeness; slight height/hair-tint shifts). Issues: flat painted mustache (dark right clump), blurry chin streak, mottled glossy skin, chunky hat normals, collar gap, unreadable held item. *Verdict: Needs polish.*
> - **b.png**: Dim back views (06-top, 07-bot) clean; **bottom 3 profile panels appear identical** (repeat or unreadable LOD diff; uncertain intent). *Verdict: Flag repeat.*
> - **c.png**: 07-bot night repeats `a.png` face/hat flaws; wet/foggy day reads well; dark shaded-dusk panel crushes face/torso unreadable (uncertain if intended exposure; blank lower-right slot). *Verdict: Flag dark panel.*

## R06 · Model 22

> - **01.png** (8 panels): Repeats: identical face, mesh, pose across green and maroon at two distances. Issues: warm light shifts maroon to rust and hair reddish; right black bars. Uncertainty: maroon lacks hip tube—intentional? Unreadables: distant detail. Verdict: Conditional.
> - **02.png** (8 panels): Repeats: same mesh and prop as 01; blue and cream share grey hair. Issues: warm light turns blue robe muddy olive grey, losing hue identity. Uncertainty: shared grey hair intentional? Unreadables: distant detail. Verdict: Fail.
> - **a.png** (6 panels): Repeats: identical face, skin spots, crown across all three. Issues: center brown hair clashes with darker brows; beard tips look flat. Uncertainty: auburn tint intentional? Unreadables: top right crown cropped. Verdict: Revise.
> - **b.png** (5 panels): Repeats: bottom three maroon views look duplicate. Issues: backlighting crushes rear robes near black, killing green vs maroon contrast. Uncertainty: intended difference in bottom trio? Unreadables: rear folds, colors, sash; tiny distant faces. Verdict: Fail.
> - **c.png** (4 panels): Repeats: maroon only, overlapping 01 and a. Issues: warm light makes hair ginger, robe brick orange, crown overly glossy; dark lower shots; blank corner. Uncertainty: why two dim cool shots? Unreadables: dark lower folds and face. Verdict: Revise.
> - **d.png** (2 panels): Repeats: matched side framing. Issues: backlit shadow crushes robe contrast; sleeve tips and hip prop cap look rigid. Uncertainty: maroon missing hip prop. Unreadables: cropped heads; shadowed torso. Verdict: Revise.

## R07 · Model 07

> **Shared (01–07):** 2 variants × 4 views; dim letterboxed right panels leave faces, weave, and dark apron/trouser edges unreadable. Uncertain if blue-stained hands are intentional dye wear or shader tint.
>
> - 01.png: No repeat. Bottom dark apron/trousers merge dim. **Provisional: Pass.**
> - 02.png: Top nears 03 bottom; bottom charcoal lowers crush unreadable. **Provisional: Revise.**
> - 03.png: Echoes 01 top (green/tan) and 02 top (brown/green); dim panels unreadable. **Provisional: Revise.**
> - 04.png: Both rows share rust bottoms, near-repeat in warm light; overlaps 01/03. **Provisional: Flag.**
> - 05.png: Both rows share slate bottoms; plum/espresso merge in warm light; bottom navy trim unreadable dim. **Provisional: Flag.**
> - 06.png: Distinct rows. Top apron shows muddy blotch (uncertain: wear vs defect); bottom blue shifts olive warm. **Provisional: Revise.**
> - 07.png: Both rows repeat green/dark-bottom palette (overlaps 01/03/04); darks unreadable dim. **Provisional: Flag.**
> - a.png: No repeat. Middle bun cropped/high; slight hairline gap; finger/skein pinch; uncertain if right ashy hair is intended. **Provisional: Revise.**
> - b.png: Bottom 3 panels look 3× identical repeats (06 bottom); dim distance unreadable; top packs differ on sticks. **Provisional: Flag.**
> - c.png: All views 06 bottom; blank bottom-right quadrant; warm light turns blue tunic olive; bun cropped; dimmest wide unreadable. **Provisional: Revise.**
> - d.png: No repeat. Left pack adds sticks + dotted sleeve seam (uncertain: stitch vs UV artifact); right crops bun; stiff scarf tail. **Provisional: Revise.**

## R08 · Model 19

> **Shared (01–07):** Same mesh, face, cap, apron, pose, props across 14 rows (recolors, beard tint, pouch toggle). Unreadable: far-day faces/waists.
>
> - **01.png:** No exact repeat. Bottom sash/apron/pouch merge in shade. Uncert.: pouch intent. **Pass.**
> - **02.png:** No repeat. Top plum/blue/green busy at night; dark apron. Uncert.: greying intent. **Pass.**
> - **03.png:** No repeat. Top navy coat/sash/apron collapse into dark mass. Uncert.: monochrome intent. **Flag.**
> - **04.png:** Bottom nears 01-bot at distance; dark apron crush. Uncert.: intended separation. **Conditional.**
> - **05.png:** Top nears 01-top; bottom near-black hides pouch/folds. Uncert.: dark intent. **Flag.**
> - **06.png:** No repeat. Top pants/apron merge; bottom cream sash reads well. Uncert.: none. **Pass.**
> - **07.png:** No repeat. Night warms purple coat brown; dark pants merge. Uncert.: tint cause. **Conditional.**
> - **a.png:** Repeats 06b/01b/02b; identical sculpt. Glossy spindle, stiff beard cards, tight tool grip. Unreadable: lower body. Uncert.: spindle material. **Conditional.**
> - **b.png:** Repeats 02b/06b; **3 seemingly identical 06b bottom panels**. Minor foot-stone clip. Unreadable: side details. Uncert.: LOD test? **Flag.**
> - **c.png:** Repeats 06b (all 4). Glossy spindle; warm night face key vs cool sky. Unreadable: far-rain face. Uncert.: diegetic light? **Pass.**
> - **d.png:** Repeats 02b/06b. Stiff floating apron corner, awkward jar grip, tight pouch-sash fit. Unreadable: head/feet cropped. Uncert.: cloth sim? **Flag.**

## R09 · Model 08

> **Shared (01–07):** Identical mesh/pose/cap/towel/shoes; background hoop causes shoulder tangent; col 3 backlights face; warm night shifts blues/purples olive-brown.
> *Fields: Repeats; Issues; Uncertain; Unreadable; Verdict.*
>
> - 01.png: T lower=`04T`, T night≈`07B`; B purple browns nightly; night LUT intent; col 3 face; **Pass**.
> - 02.png: T/B near-black tops, muted earth lowers; crushed tops, B sash vanishes; dark-pair intent; cols 3–4 weave, B sash; **Revise**.
> - 03.png: B lower≈`04B`; T blue shifts grey-green nightly; night cast; cols 3–4 B folds, face; **Pass**.
> - 04.png: T lower=`01T`, B≈`03B`; T sash merges, B lower crushes; reuse intent; col 3 face, B pants; **Pass**.
> - 05.png: Distinct pair; T blue turns olive-grey nightly, B navy crushes; night cast; col 3 face, B lower; **Pass**.
> - 06.png: B top≈`01B`; B purple browns nightly, T sole two-tone lower; T apron/pant split intent; col 3 face, B top; **Pass**.
> - 07.png: B=`a/b/c`; T navy sash merges into dark lower; B monochrome teal intent; cols 3–4 T lower, face; **Pass**.
> - a.png: Same sculpt/expression/cap (3 ages); flat painted beard, lumpy cap brim, stiff hands; shared-head spec; none; **Conditional pass**.
> - b.png: Bottom 3 identical (`07B`), top=`01B`/`07B`; rack clips sash slightly; LOD strip?; bottom faces; **Pass**.
> - c.png: `07B`+`a`-left; bottom-right rain severely underexposed, flat beard, stiff hand; rain exposure intent; bottom-right figure, bottom-left face; **Conditional pass**.

## R10 · Model 23

> Shared (`01`–`07`): identical face, pose, turban, boots, props; unlabeled; far-dusk details & hip prop unreadable.
>
> - 01.png: Shared base. Bottom muddies at dusk; capelet=pants. Unclear: dusk separation. Unreadable: far faces. **Hold.**
> - 02.png: Bottom repeats in `a`. Dusk turns top blue olive, flattening contrast. Unclear: light vs shader. Unreadable: far trim. **Conditional pass.**
> - 03.png: Shared base. Tan holes look black; dusk greens bottom blue. Unclear: cutouts vs paint. Unreadable: far hands. **Hold.**
> - 04.png: Top near-repeats `07` top; bottom repeats in `a`–`c`. Low dusk contrast. Unclear: overlap intent. Unreadable: far buckle. **Hold.**
> - 05.png: Shared base (bottom splits capelet/pants). Both crush dark at dusk, worst top-right. Unclear: value intent. Unreadable: top-right silhouette. **Fail.**
> - 06.png: Bottom repeats `a`/`b`. Tan holes black; purple browns at dusk. Unclear: shadow vs bake. Unreadable: far tunic. **Hold.**
> - 07.png: Top near-repeats `04` top; bottom compresses at dusk. Unclear: distinctness from `04` top. Unreadable: far belt. **Hold.**
> - a.png: Reuses `06`b/`02`b/`04`b; same face/dirt. Grey under-chin artifact, left-ear speck (all 3), black holes. Unclear: height/hair intent. Unreadable: chin cause. **Fail.**
> - b.png: Reuses `06`b/`04`b; bottom repeats `04`b 3×. Black back-holes; head-wall tangent. Unclear: LODs vs duplicates. Unreadable: bottom delta, 12 backs. **Hold.**
> - c.png: Reuses `04`b. Waxy night face, faint chin seam, awkward pinch, wall tangent. Unclear: hip-prop identity. Unreadable: far prop. **Hold.**

## R11 · Model 20

> **Across sheets:** Identical brown vest, headband, sandals, pose, and face across all 14 variants. Rolled cuffs stay tan on blue, plum, and indigo tunics (uncertain: trim or mask miss?). Left hand prop reads unclearly; far night shots crush dark fabrics and hide hair/face.
>
> - 01.png: No internal repeat. Top brown tunic merges into vest (night unreadable); bottom cuffs mismatch blue tunic. **Revise.**
> - 02.png: Top nears 01 bottom blue; bottom nears earthy sets. Night crushes top pants; cuffs mismatch. **Pass w/ notes.**
> - 03.png: Both green; top teal tunic and pants merge at night; bottom shifts olive. **Revise.**
> - 04.png: Repeats 03 green/teal (bottom mirrors 03 bottom grey pants). Night crushes top pants. **Revise.**
> - 05.png: Top drab echoes 02/07 and muddies at night. Bottom plum cuffs mismatch; pants crush. **Revise.**
> - 06.png: Both repeat indigo tunic; muddies into vest at night; cuffs mismatch. **Revise.**
> - 07.png: Repeats brown/olive (01/05). Too dark; vest fuses with tunic. **Revise.**
> - a.png: 3 hair/tunic variants, same face; black brows clash with grey/brown hair. Top left bun cropped; stiff rope grip. **Revise.**
> - b.png: Bottom 3 identically repeat 01 top (any diff unreadable). Top back views mismatch scale; plum cuff mismatches. **Revise.**
> - c.png: All 4 repeat 01 top; blank bottom right (missing?). Night skin too orange; daylight chalky; flared left ear, pinched collar. **Revise.**
>
> **Provisional verdict: Revise** — redundant palettes (green, brown, indigo), dark value collisions, cuff/brow mismatches, and duplicate/blank panels.

## R12 · Model 14

> **Blind First Read (R12)**
>
> - 01.png: Top (navy/rust, pouch) clear; bottom (charcoal/navy/teal) crushes near-black at night/distance. Distant faces/tools unreadable.
> - 02.png: Top (green/grey/blue) repeats in a–d; bottom (sage/navy/brown) muddies at night/distance.
> - 03.png: Top (maroon/tan/blue) clear; bottom (slate/olive/rust, pouch) loses robe-apron contrast at night.
> - 04.png: Top (monochrome dark-brown, white hair, pouch) collapses dark-on-dark; bottom (tan/grey/maroon) clear.
> - 05.png: Top (olive/maroon/navy) clear; bottom (navy/charcoal-apron/grey) crushes apron detail at night/distance.
> - 06.png: Near-repeat pair (dark-green apron, muted olive vs grey robe) collides at night; bottom repeats in a.
> - 07.png: Top (green/tan/charcoal, pouch) loses sash contrast at night; bottom (maroon/slate/beige, pouch) repeats in a/b/d.
> - a.png: Repeats 06-bot, 07-bot, 02-top. Hard hairline seam, blotchy skin, wire/diamond brush-tip artifact, bulky cuffs; cropped lanterns unreadable.
> - b.png: Back views (07-bot, 02-top): waxy tunic sheen; fence hides hand/lantern (unreadable). Bottom: 3 identical 02-top repeats (uncertain if LOD test).
> - c.png: Repeats 02-top (4 panels). Night close-up: stick clips goatee; lantern unlit. Rain panels readable; distant details unreadable.
> - d.png: Side close-ups (07-bot, 02-top). Glossy plastic specular streaks on lower tunic cloth vs matte apron; blobby cuffs; cropped heads/lanterns unreadable.
>
> **Uncertainties:** Pouch toggle, unlit night lantern, mottled skin, and b.png's triple panel intent.
>
> **Provisional Verdict: Revise** — fix tunic specular streaks (d/b), brush artifact and beard clip (a/c), dark collapse (04-top, 01/05-bot), 06 near-repeat, and b.png's triple repeat.

## R13 · Model 21

> **Shared (01–07):** Identical cap/trim/pose/props; col 3 (far-day) faces darken sharply (unread); warm night muddies cool dyes; puffy apron folds.
>
> - **01.png:** Repeat 01B in a/b/c. 01T purple browns nightly. Uncert: warmth spec. Unread: col 3. **Pass (prov).**
> - **02.png:** Repeat 02B≈06B. 02T blue greys nightly. Uncert: 02B/06B intent. Unread: col 3. **Hold.**
> - **03.png:** Repeat 03B in a/b, ≈06T nightly. Low 03T far contrast. Uncert: contrast spec. Unread: col 3. **Pass (prov).**
> - **04.png:** Repeat 04T green echoes 01B/02B/06B. 04B teal turns olive nightly. Uncert: shift limit. Unread: col 3. **Pass (prov).**
> - **05.png:** Repeat 05T≈07T. 05B grey turns beige nightly; sash blends. Uncert: 05T/07T intent. Unread: col 3 sash. **Hold.**
> - **06.png:** Repeat 06T≈03B, 06B≈02B. 06T sash lost nightly. Uncert: overlap intent. Unread: col 3. **Hold.**
> - **07.png:** Repeat 07B in a, 07T≈05T. 07T blue turns olive nightly; 07B grey hair clashes with young face. Uncert: age intent. Unread: col 3. **Hold.**
> - **a.png:** Repeats 01B/03B/07B. Neck-hollow crease lines (col 1); harsh cheek shadows; wig-like grey hair (col 3). Uncert: neck seam/texture. Unread: none. **Revise.**
> - **b.png:** Top repeats 03B/01B; bottom trio identical (01B). Right black edge. Uncert: LOD/shader test? Unread: trio diffs, sash knot. **Hold.**
> - **c.png:** All repeat 01B. Hot night face; blobby cap buds; rain face chalky (BL), dark afar (BR); uneven BR crop; dry cloth. Uncert: wet shader. Unread: BR face. **Revise.**

## R14 · Model 09

> **Shared (01–07):** Same pose, sash, hat, boots; dim panels crush dark trims, boots, scale cords; warm light dulls cool hues.
>
> - 01.png: Near-repeat warm browns (tube and faint trim tint only); dim crushes trims; uncertain if intended. **Revise.**
> - 02.png: Two greens (both with tubes) converge in warm light; dim darkens trims. **Provisional pass.**
> - 03.png: Mauve echoes 07 top in warm; emerald echoes 02; dim cool muddies mauve. **Provisional pass.**
> - 04.png: Two blues; warm shifts indigo to charcoal, steel to grey-green (like 06, 07); dim cool crushes indigo. **Revise.**
> - 05.png: Grey echoes 07 bottom (warms like 01); teal turns green in warm; dim cool hides maroon trim. **Provisional pass.**
> - 06.png: Olive and celadon converge in warm; olive repeats 02, b–d; dim cool dulls navy trim. **Revise.**
> - 07.png: Burgundy (near-black in dim cool) echoes 03 top; slate echoes 05 top, warms olive. **Provisional pass.**
> - a.png: Three beard tints, same face (uncertain if intended); card goatee, dark brows mismatch grey beard, waxy chin, cropped hats, stiff grip. **Revise.**
> - b.png: Back views show pale left armpit blotch; bottom three wide shots look repeated (if LODs, face and detail unreadable). **Revise.**
> - c.png: Repeats 06 top (plus blank slot); cropped hat, card goatee, blotchy pan, pinched cord; bottom-right dim cool unreadable. **Revise.**
> - d.png: Glaring grey left armpit defect (both), unattached lower tube ring, awkward sash strap (left), cropped head, sharp back seam (right). **Fix.**

## R15 · Model 10

> Shared (01.png–07.png): 14 rows reuse one face/hair/pose, stiff skirt flare, off-book gaze; cols 3–4 dim/crushed (unreadable face/trim); unexplained 1-vs-2 hip-prop toggle.
>
> - 01.png: Bottom green repeats 03t/05b/06b; darks muddy; top lacks scrolls. Unreadable: cols 3–4. Uncertain: prop toggle. **Revise**
> - 02.png: Top wine≈06t, bottom olive≈05t/07t; warm light dulls plum. Unreadable: cols 3–4. Uncertain: hue intent. **Revise**
> - 03.png: Top green≈06b; both lack scrolls; green bright. Unreadable: cols 3–4. Uncertain: prop omission. **Revise**
> - 04.png: Bottom sage joins green group; warm light grays slate. Unreadable: cols 3–4. Uncertain: warm shift. **Revise**
> - 05.png: Murky darks≈01b/02b/07t; shadow crush; bottom lacks scrolls. Unreadable: cols 3–4. Uncertain: live read. **Fail**
> - 06.png: Top oxblood≈02t, bottom green≈03t. Unreadable: cols 3–4. Uncertain: distinctness. **Revise**
> - 07.png: Top taupe≈02b/03b, bottom rust≈02t/06t; both lack scrolls. Unreadable: cols 3–4. Uncertain: prop rule. **Revise**
> - a.png: 3× same face/hair; cropped top-right bun; jagged cheek hair; floating book; stiff grip; blank gaze. Unreadable: waist-down. Uncertain: face variety. **Revise**
> - b.png: Bottom 3 backlit panels duplicate; static skirt flare; gray hair spec. Unreadable: bottom 3 crushed. Uncertain: variant vs LOD. **Fail**
> - c.png: Repeats 03t; brush loop pokes top-left; waxy skin; jagged hair; off-book gaze. Unreadable: bottom-mid crushed, bottom-right blank. Uncertain: bottom ID. **Fail**
> - d.png: Same rig (left adds scrolls); claw grip; weightless book; glued props; bright ear; blank gaze. Unreadable: legs/back. Uncertain: hidden bristle clip. **Revise**

## R16 · Model 01

> **Shared:** Unlabeled panels; 13/15 variants lack rear views; NPC/pillar edge overlap; fixed headscarf, pads, ropes, footwear (intentional?).
>
> - 01.png: Top teal repeats `05` top; bottom nears `02` bottom. Clean day read; minor dusk foot loss. **Pass.**
> - 02.png: Bottom overlaps `01` bottom; low olive-khaki tunic/pants contrast. Top rust/tan works. **Revise.**
> - 03.png: Top dark-plum pants crush black at dusk (folds unreadable); bottom mauve/grey clean. **Revise.**
> - 04.png: Both rows repeat grey tunic/brown sash; dusk muddies bottom charcoal pants. **Revise.**
> - 05.png: Top teal repeats `01` top; bottom charcoal pants crush black at dusk (unreadable). **Revise.**
> - 06.png: Both rows repeat blue tunics; dusk shifts blues grey-olive, crushes bottom brown pants. **Revise.**
> - 07.png: Bottom green-on-green lacks separation, crushes dark at dusk; top tan/green works. **Revise.**
> - 08.png: Single row (missing 16th variant?); dusk crushes navy pants, dulls sage tunic. **Pass w/ caveat.**
> - a.png: Top repeats same face 3× (zoom only; intent uncertain). Blotchy cheek/chin dirt, ear specular, reddish mid-panel sideburn, clay-like pads, stiff hand. **Revise.**
> - b.png: Bottom repeats 3 identical `07` bottom frames (duplicate vs LOD—uncertain). Loose rear crate rope at sash; pinched bent cuff. **Revise.**
> - c.png: Repeats `07` bottom. Wet dock vs dry matte cloth (wetness uncertain); pillar crowds bottom-right; stiff hand, smooth pads. **Pass w/ caveat.**
>
> **Provisional verdict:** **Revise** (duplicate frames, dusk crush, palette repeats, face dirt).

## R17 · Model 12

> **Shared:** Single face, hair, pose; stiff bulging right sleeve; col-3 dim on 01–08 (prop, brocade, face unreadable).
>
> 01.png (lavender, plum): No repeat; lavender turns taupe in warm light; R2 height scale uncertain; col-3 dim. **Conditional**
> 02.png (blue, camel): No repeat; blue turns grey-green in warm light; col-3 dim. **Conditional**
> 03.png (walnut, dark plum): R2 echoes 01-R1/03-R1 warm; walnut blends into wood; col-3 dim. **Revise**
> 04.png (olive, teal): Opens repetitive green group (04–07); warm light narrows contrast; col-3 dim. **Conditional**
> 05.png (jade, forest): R2 near-repeats 07-R1; col-3 dim. **Revise**
> 06.png (khaki, navy): Khaki nears 02-R2/03-R1; navy turns charcoal-brown warm; col-3 dim. **Revise**
> 07.png (sage, slate-blue): R1 near-repeats 05-R2; blue shifts olive warm; col-3 dim. **Revise**
> 08.png (burgundy + 2 sides): Repeats 03-R1, 01-R2; bottom-right head cropped; missing plum hip ledger uncertain (variant vs clip); col-3 dim. **Revise**
> a.png (faces, mids): Repeats 03-R1, 01-R2, 04-R1; middle bun cropped; stray bun specks; grey hair has brown brows; scale uncertain. **Revise**
> b.png (backs, sides): Repeats 03-R1, 01-R2; bottom row 3 identical plum frames (LOD/anim intent uncertain). **Revise**
> c.png (plum set): Repeats 01-R2; top-left bun clipped; bottom-right severely underexposed, unreadable. **Revise**
>
> **Overall provisional verdict:** Revise — fix crops, b triplicates, dark exposure, palette collapse, sleeve stiffness.

## R18 · Model 13

> **Global:** All 14 variants share one silhouette, pose, face, beige collar/cuffs, and single right earring (uncertain if intentional); only recolors, 3 hair shades, and teapot on/off vary. Far panels obscure faces, cords, and dark folds.
>
> - 01.png: Top warm palette repeats `04t`/`06t` (green/russet); bottom green-on-green low contrast. Far pleats unreadable. **Revise.**
> - 02.png: Top turns flat taupe in warm light, blending into wood; bottom crisp. Far faces unreadable. **Conditional pass.**
> - 03.png: Top warm skirt echoes `02t`; bottom distinct. Uncertain if `03b` hair is grey or brown far. **Conditional pass.**
> - 04.png: Top echoes `01t`/`06t` warm; bottom overly dark/muddy, far folds unreadable. **Revise.**
> - 05.png: Top repeats in `a–d`; dark skirt crushes far. Bottom blue shifts olive warm (near `01b`/`06b`). **Revise.**
> - 06.png: Top echoes `01t`/`04t` warm; bottom repeats in `a,b,d` and shifts green-on-olive warm. Far hair unclear. **Revise.**
> - 07.png: Top crisp; bottom monochrome maroon-brown merges into warm wood, far folds unreadable. **Revise.**
> - a.png: Repeats `05b`/`06b`/`05t`. Identical young face/dark brows with grey hair (uncertain intent); matte grey hair, flat black bun. **Revise.**
> - b.png: Repeats `06b`/`05t`. Bottom repeats `05t` 3× identically (uncertain: LOD/anim?); side detail unreadable. **Revise.**
> - c.png: Repeats `05t`. Warm light turns grey hair olive, skin glossy/blotchy; bottom-middle underexposed/unreadable. **Revise.**
> - d.png: Repeats `06b`/`05t`. Far cuff gap/hand-rim clip; handle blocks cup; uncertain if tray center mark is inlay or leftover AO. **Revise.**
>
> **Overall:** **Revise.**

## R19 · Model 03

> **Shared (01–07, 14 variants):** No exact row repeats; mesh, pose, apron blotches, cuffs, boots, tube, and slate-blue headband repeat across all 14 (uncertain if fixed headband is intended); greens cluster (6/14). Far-night panels leave faces, belt props, and dark cloth unreadable.
>
> **01.png:** Indigo/maroon, blue/khaki; top nears 03-top, night crushes top.
> **02.png:** Monochrome grey-blue top lacks contrast; dark-teal bottom crushes at night.
> **03.png:** Indigo/blue, olive/blue; overlaps 01-top/05, night crushes both.
> **04.png:** Tan/olive, steel-blue/navy; bottom sash/pants merge at night.
> **05.png:** Moss/tan, olive/navy; both share green tunic, brown hair, pegs (near-repeat).
> **06.png:** Teal/navy, sage/brick; extends green cluster, night flattens top.
> **07.png:** Brown/charcoal (near-black nightly), plum/tan.
> **a.png:** 3 close/mid variants. Jagged headband/hair clipping, dusty pale brows on dark hair, mottled cheeks, stiff goatee; mid/right topknots cropped.
> **b.png:** Top (2 backs): minor strap/sash overlap; left grey-hair topknot reads dark (uncertain: AO vs tint). Bottom: 3 duplicate 06-bottom frames; distant figure unreadable.
> **c.png:** All 06-bottom repeats. Top (night): ragged headband seam, pale brows, orange cast. Bottom (rain): chalky left face, matte cloth on wet stone (uncertain if wetness intended), far unreadable.
> **d.png:** 2 profiles (04-bot, 06-bot); good weave. Loose adze grip, hovering left hand, cuff-rim gap, flat apron stains; cropped heads unreadable.
>
> **Provisional verdict: Revise** — fix headband clipping, brow mismatch, night crush, palette/headband repetition, hand grip/hover, chalky rain face, and duplicate b.png bottom frames.

## R20 · Model 18

> **Shared (01–07):** 14 variants repeat one mesh, face, pose, shuttle, patch, backdrop (only palette, 3 hair tones, pouch vary; uncertain if intentional). Wide dusk Col 4 obscures thread/fingers.
>
> - **01.png:** No palette repeat; slight dusk darkening; thread unreadable wide. **Pass.**
> - **02.png:** No repeat; dark skirts crush near-black in dusk (pleats unreadable). **Conditional.**
> - **03.png:** No repeat; unique tan apron (bottom) reads well; minor dusk softening. **Pass.**
> - **04.png:** No repeat; clean day/dusk separation; minor wide detail loss. **Pass.**
> - **05.png:** No repeat; dark skirts crush in dusk Col 4 (pleats unreadable). **Conditional.**
> - **06.png:** Both grey hair; bottom dark brown/plum merges near-black in dusk (pleats unreadable). **Revise.**
> - **07.png:** Bottom green-on-green echoes 02T/03T, crushes dusk; top clear. **Conditional.**
> - **a.png:** Reuses 01T/05B/06B. Jagged collar clipping (mid/right), dotted shoulder UV seams (bottom-right), dark brows on grey hair, hairpin/post tangent (uncertain). **Revise.**
> - **b.png:** Reuses 06B/05B; bottom repeats 05B 3× (uncertain if LODs; differences/faces unreadable); thin right black bar; slight bun-ring clip. **Revise.**
> - **c.png:** 4× 05B repeat; dusk skirt crushes, mild collar seam, waxy skin, pale overcast face, wide face/thread unreadable. **Conditional.**
> - **d.png:** Reuses 06B/05B. Right bun cropped; pouch strap clips sash; bulbous shoulder/elbow pinch; stiff grip; thread unreadable. **Revise.**
>
> **Overall (provisional):** **Revise** (collar/UV seams, pouch clip, right crop, dusk crush, `b` repeats).

## R21 · Model 16

> **Shared (`01`–`08`, `a`–`c`):** Same mesh/face/pose/boots; only dyes, hair tint, height vary. Issues: boxy capelet, awkward hilt hand, matte clay cloth, orange night key collapsing dark/cool dyes to brown, slotted diagonal piece behind right shoulder on shorter variants (uncertain: background tangent/prop). Unreadable (`01`–`08`): shaded col-3 faces, crushed col-4 boots/hems.
>
> - 01.png: Navy/slate (`01`t≈`03`b), taupe/teal. `01`t dark at night; `01`b tangent. Uncertain: weave. **Conditional Pass**.
> - 02.png: Grey/rust, brown/tan (`02`b≈`06`t). Night muddies; tangents. Uncertain: `06`t overlap. **Revise**.
> - 03.png: Rose/sage (night≈`08`), slate/grey (`03`b≈`01`t). `03`b muddy; tangents. Uncertain: redundancy. **Revise**.
> - 04.png: Brown/teal, blue/brown. No repeat/tangent. Night muddies both. Uncertain: normals. **Conditional Pass**.
> - 05.png: Forest/sage, olive/brown (`07`b echo). Night dark; tangents. Uncertain: crowd separation. **Conditional Pass**.
> - 06.png: Tan/rust (`06`t≈`02`b), blue/teal (`01`b echo). `06`b dulls at night; `06`t tangent. Uncertain: `02`b split. **Revise**.
> - 07.png: Olive/indigo, olive/off-white (`05` echo). `07`t loses indigo at night; tangents. Uncertain: weave. **Pass** (`07`b best).
> - 08.png: Single burgundy/lavender row (night≈`03`t). Night browns; tangent. Uncertain: half-sheet intent. **Conditional Pass**.
> - a.png: Repeats `01`t/`06`t/`05`t. Blotchy face, grooved hair, waxy nose, cropped `01`t bun. Unreadable: legs. Uncertain: final skin. **Revise**.
> - b.png: `06`t/`01`t backs + **3× identical** `01`t shots. Unstrapped scabbard clips robe; edge strip. Unreadable: bottom faces. Uncertain: LOD test? **Revise**.
> - c.png: Repeats `01`t (night+rain; blank slot). Orange/waxy face, cropped bun, tangent; **dry cloth/boots in wet puddles**. Unreadable: far rain face. Uncertain: wet shader. **Revise**.

## R22 · Model 04

> **Shared (01–07):** Same mesh, pose, face, boots across 14 rows; dappled shadow obscures skirt hue; far-night panels crush darks.
>
> - 01.png: Top taupe/cream repeats 07; bottom grey muddies nightly. Unreadable: far-night. Uncertain: fixed boots. **Hold.**
> - 02.png: Both repeat teal skirt; night dims plum pants. Unreadable: far-night folds. Uncertain: plum pairing. **Pass.**
> - 03.png: Distinct; bottom burgundy/olive muddies nightly. Unreadable: far-night face. Uncertain: hip flare. **Hold.**
> - 04.png: Bottom blue/olive echoes 06 top; top pants crush nightly. Unreadable: far-night. Uncertain: ochre saturation. **Hold.**
> - 05.png: Top olive/green echoes 07 bottom; bottom reads clean. Unreadable: far-night. Uncertain: overlap. **Pass.**
> - 06.png: Top echoes 04 bottom, crushes black nightly. Unreadable: night panels. Uncertain: value floor. **Fail.**
> - 07.png: Both repeat taupe/cream (01 top); plum crushes nightly. Unreadable: far-night. Uncertain: sibling set. **Hold.**
> - a.png: Repeats face/scar/hair. Jagged hairline alpha, stiff hairpin, elbow strap pinch. Unreadable: none. Uncertain: scar reuse. **Hold.**
> - b.png: Bottom 3 panels identical. Glossy lumpy skirt, stiff arm, right lacks sheath. Unreadable: alley faces. Uncertain: sheath toggle. **Fail.**
> - c.png: Repeats 07 bottom. Rain face overlit, dry cloth, jagged hairline. Unreadable: far rain. Uncertain: wetness shader. **Hold.**
> - d.png: Waxy blobby skirt clashes with woven hood; floating cape. Unreadable: beam blocks right third. Uncertain: sheath/sash diff. **Fail.**
>
> **Overall:** **Fail** (waxy skirt, jagged hairline, night crush, b repeats, d occlusion).

## R23 · Model 15

> Shared (01–07): identical face/body/pose, red hair-tie, red-banded cuffs, beige tassels/patch/boots; unlabeled intent/backs; col-4 night crushes boots/darks.
> Per sheet (repeats; issues; uncertainties; unreadables; verdict):
>
> 01.png: base only; top monochrome sage lacks torso/skirt split, bot green sash merges into brown skirt; monochrome intent; col-4 folds/sash; Flag.
> 02.png: base only; bot teal sash crushes at night; red-cuff clash; col-4 boots/sash; Pass.
> 03.png: base only; bot red sash murky, night tops blend into wall; palette role; col-4 tops/hair; Pass.
> 04.png: base only; top grey skirt blends into brick wall, bot grey top near-blends; bg-only clash; col-4 sash; Flag.
> 05.png: top echoes 06-bot; top low contrast, bot monochrome teal; pairing intent; col-4 darks; Flag.
> 06.png: bot echoes 05-top; top charcoal loses folds, bot sash merges into navy skirt; dark spec; col-4 top/boots; Conditional.
> 07.png: bot night echoes 02-bot; top plum sash loses hue at night; contrast spec; col-4 sashes; Pass.
> a.png: 06-bot/01-bot/06-top, same face across hair colors; col-1 navy collar red smudge, pale ear-edge spot, faceted hairline, pinched rear wrist, col-1 hand cropped; face reuse/mottled cheeks; legs/back; Flag.
> b.png: 06-top/bot backs, bottom 06-bot ×3 near-identical; redundant strip, stiff slit edge; LOD vs duplicate; bottom faces/fronts; Flag.
> c.png: 06-bot ×4 (repeats a/06); red collar bleed, overcast face pale/chalky, night muddies green top, blank bottom-right; shader vs exposure; night skirt folds; Flag.

## R24 · Model 24

> **01.png** (8 panels)
> - Repeats: Identical mesh, face, pose across rows; palette swap only.
> - Issues: Night blue crushes dark; warm light oversaturates skin; stiff left hand.
> - Uncertainties/unreadables: Jagged hem intent; far face/lacing unreadable.
> - Verdict: Conditional pass.
>
> **02.png** (8 panels)
> - Repeats: Same clone base as 01; burgundy/slate swaps.
> - Issues: Slate reads brown at night; dark robes crush in far-night shadow.
> - Uncertainties/unreadables: Hem intent; far-night cloth unreadable.
> - Verdict: Minor night-value fix.
>
> **a.png** (6 panels)
> - Repeats: Identical face/hat across 3 variants.
> - Issues: Black brows mismatch brown/grey beards; mustache cards look pasted-on; low-detail hat; top-right finial cropped.
> - Uncertainties/unreadables: Slate variant absent; lower body unseen.
> - Verdict: Revise.
>
> **b.png** (5 panels)
> - Repeats: Bottom 3 panels appear identical (same burgundy shot).
> - Issues: Only 2 back variants; stiff shoulder drape.
> - Uncertainties/unreadables: Purpose of 3 identical shots (LODs?); distant detail unreadable.
> - Verdict: Backs pass; check bottom row.
>
> **c.png** (4 panels)
> - Repeats: All 4 panels repeat burgundy variant.
> - Issues: Brow/beard mismatch; stark brows in overcast; flat-dark night blade; top-left hat cropped.
> - Uncertainties/unreadables: Other variants untested here; bottom-right face unreadable.
> - Verdict: Revise.
>
> **Overall:** Conditional pass. Solid armor silhouette; fix brow/beard tint, hat detail, night crush, and duplicate/missing coverage.
