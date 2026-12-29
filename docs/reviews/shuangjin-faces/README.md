# The faces of Shuangjin

[Illustrated report, 20 pages](../../../output/pdf/Shuangjin-faces-vs-Phantom-Blade-Zero.pdf) · [Measurements and source hashes](Shuangjin-face-measurements.csv) · [Phantom Blade Zero reference frames](../../character-baseline.md#target-frames)

**28 December 2026 · [Reviewed revision](https://github.com/zunsxl/the-winds-of-murim/commit/3d4b67f177923b43eb902d949bf231aa4f86cadf) · [24 second-pass residents](../../../ArtSource/Characters/ShuangjinR2/README.md)**

*Subsequent refinements:* This review and its [measurements CSV](Shuangjin-face-measurements.csv) record the `3d4b67f17` builds. PR #125 ([REFINEMENT.md](../../../ArtSource/Characters/ShuangjinR2/REFINEMENT.md)) subsequently rebuilt twelve of the 24 residents (`03`, `05`, `06`, `08`, `13`, `15`, `18`, `19`, `20`, `21`, `22` and `24` — including smoothing florist 21’s jaw and softening weaver 18’s ear/jaw shadow) and added 86-view isolated Unreal lab captures per revised resident.

The residents are easy to tell apart. The largest visible gap with *Phantom Blade Zero* is how skin, creases and facial hair catch light up close. The lantern maker’s forehead lines nearly disappear under a plain grey material. The florist’s jaw step remains visible in grey. The first calls for a closer look at surface detail and wrinkle depth, the second at the outline of the mesh.

The PDF compares dialogue and cinematic references separately on pages 2–3. Pages 4–5 examine eyes, lips, facial hair and side lighting. Page 6 gives the action plan. Pages 7–18 show each resident from the front, with a plain material and at a three-quarter angle. Pages 19–20 cover jaw contours, measurements and evidence limits.

## Action plan

| Order | Work | First check |
|---|---|---|
| 1 | Separate contour defects from changes in colour and lighting. | Inspect the florist’s jaw (21), weaver’s shadow (18), constable’s brows (11) and escort’s hairline (16) in silhouette, flat colour and side light. |
| 2 | Vary the width and density of facial hair. | Start on 14 and 19. Look for short roots and fine tips between the skin and the main locks. |
| 3 | Tune skin detail by region while preserving warmth. | Compare 07, 10, 14 and 18 under opposing lights. Check pore normals and roughness separately on the nose, brow, cheeks and lips. |
| 4 | Verify eye and mouth detail under city lighting. | Compare 10, 13, 17 and 24 in noon sun, open shade, rain and lamplight. Inspect iris contrast, lower lids, lip edges and tooth shadows. |
| 5 | Review each role against the project standard. | Match view type and head height in Unreal and obtain the required independent readings before any baseline change. |

## Scope and evidence

This study covers facial appearance in still images. It uses Blender portraits and material tests, plus isolated Unreal shade views for the host and scribe. The [character model standard](../../character-model-standard.md#target) requires the PBZ frames to stay outside the repository. The PDF links to the verified sources. Matched city captures and formal production review remain open.

All 24 face materials use 2048 × 2048 colour, normal, mask and ORM maps. Median texture density spans 58.0 to 81.7 texels per centimetre. The CSV reports area-weighted percentiles measured on the full-detail face material. The numbers describe the Shuangjin models only.

## Resident findings

### 01 · Freight porter

A long central ridge, blunt chin and unequal brow heights give the face weight. The raised chin in the work pose makes him watchful without needing a frown.

The cheek hollows break into irregular dark patches beside a very even lip edge. Niu’s jaw stays legible through a softer transition into the neck. Keep the weathering and separate it from the turn of the cheek.

**First refinement**

Move light across the cheek with colour held constant. Keep the blunt jaw and the dark stubble under the lower lip.

### 02 · Lighter pilot

Raised cheek pads push the lower lids up with the small smile. The nose and wide mouth still describe a person even when the brim hides the forehead.

The cheek reads clearly in shade, but the dark mass at the temple merges with the strap and ear. Yu’er’s warm ear edge separates hair from skin even with little direct light.

**First refinement**

Check a bright opening behind the hat. Break up the thick lock above the ear without lightening the whole socket.

### 03 · Shipwright

The converging grey brows, compressed lids and heavy nose carry an unusually clear scowl. Dropping the chin intensifies an expression already present at rest.

Dark cheek marks are louder than the smaller folds. The separated chin tuft starts abruptly. The elder’s creases thin out into quieter skin and his beard grows through a wider range of densities.

**First refinement**

Keep the projecting cheek and narrow lids. Add finer relief where the deep brow furrow fades in grey, then reduce the contrast of isolated cheek marks.

### 04 · Den runner

The high brow peaks, narrow chin and unilateral cheek mark are easy to track in a turn. The eyes lead the work pose convincingly.

The dark lid on one side, razor-straight side lock and sharp hairline draw nearly equal attention. Yu’er’s fringe varies in thickness and leaves the gaze dominant.

**First refinement**

Check the alignment of the cheek mark and lower lid under side light. Thin the temple ends and preserve the strong brow angles.

### 05 · Tea factor

Full cheeks, a short chin and the slight lift at one lip corner distinguish this restrained smile from the host’s. The nose projects well in the oblique view.

The lower cheek has a broad brown band while the bridge is very smooth. Niu’s face keeps its volume with fewer hard transitions. The old split lobe is recorded as repaired.

**First refinement**

Check cheek volume in flat colour and clay, then bring the warm fold back gradually. Inspect both lobes in profile.

### 06 · Fish seller

The low hat, unequal squint, speckled cheeks and crooked smile give an immediate sense of the person. The narrowing chin is clear from an angle.

The moustache runs into a dark flat area below the nostrils. A pale shelf beside it catches the eye before the smile. Niu’s lip opening stays readable under the whiskers.

**First refinement**

The grey view reveals a gap between the two moustache masses. Feather the painted base into short hairs, especially beside the pale shelf above the lip.

### 07 · Skein dyer

The freckles cross the bridge naturally. The oblique view separates the nose tip, small full lips and soft jaw. The working gaze is more guarded than the resting one.

A good counterpart to Yu’er for quiet attention. The dark upper rims, bright iris reflections and nearly even side locks look more graphic, particularly against the pale cheeks.

**First refinement**

Preserve the freckles. Soften the dark upper rim where it meets the inner corner and give the tear edge a thinner highlight under side light.

### 08 · Dumpling cook

Arched inner brows, broad cheeks and the long unequal under-eye fold give the face a sympathetic expression. The upper lip remains easy to find.

The grey moustache forms a smooth paired arc. The chin beard begins in a row of dark upright tips. Niu’s mouth and cheeks read together at a smaller scale.

**First refinement**

Keep the repaired mouth corner. Thin the beard in irregular groups and leave more skin visible between the moustache roots and the top lip.

### 09 · Scales inspector

The long nose, narrow gaze and descending moustache make a strong vertical design. The downturn reads even with the chin hair hidden.

A few dark strands appear isolated directly beneath the nose. The chin tapers into broad flat strips. The elder’s brows and whiskers split into finer groups before reaching bare skin.

**First refinement**

Keep the joined moustache. Replace the patch of short horizontal marks beneath the nostrils with finer, directionally varied roots.

### 10 · Customs scribe

A straight nose, small bow of the upper lip and fine lashes support a very quiet face. The lifted gaze at rest distinguishes eye direction from the bowed work pose.

In the Unreal shade pair the eyes darken to near-black centres. The cheeks have less colour separation than Yu’er’s nose, ear and far cheek. The narrow jaw still reads well.

**First refinement**

Use the scribe as a lighting control. Track the iris rim and lower lid from shade into sun, then add local variation only where the transition goes flat.

### 11 · Yamen constable

The square jaw and sharp inward brows make the stern look readable without a beard. The two openings are much better balanced than the incoming review describes.

The clean outline reads well, but the brows are very dark against the forehead. The pink lower lid and the fine vertical stripes in the lips attract more attention than on Yu’er.

**First refinement**

Keep the balanced eye openings. Feather the inner brow into the skin, soften the lip stripes and retain the straight jawline.

### 12 · Guild broker

A shaded dimple and one heavier brow pull the smile to one side. The oblique view shows a fuller cheek and softer lower face than the host’s.

The clean lip outline and regular temple layers are more emphatic than Yu’er’s subtle lip corners and flyaways. One dark socket draws attention away from the dimple.

**First refinement**

Break up the front hair edge. Keep the dimple, vary the width of the lip margin and soften the dark outer lid without erasing the natural brow difference.

### 13 · Teahouse host

The repaired gaze, asymmetrical smile and single dimple work together. In the earlier pose the head roll exaggerated the eye tilt. The revised pose keeps her personality.

The shade portrait holds its smile, but the dark eyes and uniform temple sweeps make it feel posed next to Yu’er. A visible smile remains even in the rest shape.

**First refinement**

The smile is present in grey. Let that shape carry more of the expression, soften the dark lip outline at its ends and break up the matching temple ridges.

### 14 · Lantern maker

The long nose, pointed cheek and sweeping white brows make the strongest direct study of age. The restored brow covers the shelf while preserving a distinct arch.

The forehead lines repeat in broad warm bands. The white moustache turns down in two fairly solid ribbons. The elder shows fine cross-lines, changing sheen and irregular silver roots.

**First refinement**

Light the forehead from both sides. Let the small creases taper across the main folds and split the moustache into fine and coarse groups.

### 15 · Martial instructor

The vertical pinch between the brows, level mouth and firm jaw support quiet authority. The small white ear stud belongs to the design.

The reddish cheeks change abruptly into a pale temple and ear. Repeated short points at the hairline look cut out beside the elder’s broken leading edge.

**First refinement**

Keep the stern furrows and stud. Test for a fixed cheek boundary as the key moves, then vary the spacing of the shortest hairs.

### 16 · Caravan escort

A long bridge, hollow cheek and almost level compressed mouth make the face distinct. The oblique view keeps the cheek plane after the documented pinch repair.

Dense dark sockets and a broad patch on the outer cheek make the face look tense even at rest. The cheek has much less contrast in grey.

**First refinement**

Check the dark cheek patch in flat colour. Preserve the angular cheekbone and narrowed gaze, and separate the side lock from the ear.

### 17 · Orchard grower

The broad asymmetrical grin pulls one cheek higher and exposes a short run of teeth. The lower lid follows the cheek. This is the clearest open-mouth expression in the group.

The teeth are noticeably regular and bright under a shaded brim. Niu’s parted lips show an uneven light break across the mouth. The measured opening here belongs to a designed smile.

**First refinement**

Give the teeth more variation in value and edge length. Deepen the contact shadow just under the upper lip and preserve the offset smile.

### 18 · Weaver

The thin, uneven brows, shallow forehead folds and compressed mouth suggest concentration. The sharp cheek-to-chin plane makes the face easy to identify.

The darker socket and hard left jaw edge survive a very detailed map. The elder’s forehead changes from glossy to matte within a single fold. Here broad value changes dominate.

**First refinement**

The fine forehead stripes largely vanish in grey. Keep their warmth, but taper the relief. Check the small ridge near the chin separately from the left jaw shadow.

### 19 · Pot mender

The heavy pale brows, broad cheekbones and compressed under-eye folds hold a tired squint. A few long hanging whiskers add character in profile.

The moustache still reads as two bands with long isolated ends. Warm spots under the eyes are more prominent than fine relief. The elder’s fine hairs and crease ends vary at several scales.

**First refinement**

The upper cheek keeps its breadth in grey. Build smaller secondary folds beneath the lower lid and stagger the pale whisker tips along the lip.

### 20 · Water carrier

The flat cheek planes, long lower face, dense brows and guarded eyes separate him from the porter. A small neck mark remains visible in the working portrait.

The darker socket and broad cheek tone dominate the subtle lip forms. The delivery flags warmer skin beside the right collar. Yu’er’s warm rim follows the lit edge of the ear.

**First refinement**

Move the light across the neck seam. Correct any fixed orange step locally and preserve the darker socket when the light supports it.

### 21 · Offering florist

The rounded cheeks, exposed ear, bright attentive eyes and small closed smile are highly recognizable. The warm freckling is worth keeping.

A small step interrupts the character’s left jaw, on the viewer’s right in front view. There is also a sharp line near the opposite temple. Yu’er’s jaw turns more continuously into shade.

**First refinement**

The small change of angle survives in grey. Smooth only the local silhouette after checking both sides, and inspect the nearby temple join separately.

### 22 · Temple attendant

Long, narrow cheeks and a high arch of dark whiskers frame a tiny visible mouth. The lowered work pose makes the brows feel heavier.

The chin hair starts in a dark fence of tips, and the moustache and skin merge near the philtrum. The elder keeps a clear change from skin to short roots to longer hair.

**First refinement**

Taper the hairs at the upper edge of the beard. Leave a narrow strip of visible skin under the lower lip and vary the width of the two long side groups.

### 23 · Signal keeper

The lifted chin, squint and weathered cheeks make the upward look convincing. The mouth remains firm while the eyes take most of the expression.

Clouds of brown across the cheeks compete with the gaze. The lower lid reads as a continuous dark line. Yu’er’s cheek variation stays quieter than her eyes.

**First refinement**

Keep the sun exposure cues. Separate pigment from relief in moving light and check the pale ear edge from the side.

### 24 · Headland watchman

The knitted brow and broad moustache make the face unmistakable. The V between the brows survives in grey, as do the projecting nose and blunt lower jaw.

The chin beard begins in dark, separated clumps. The moustache masks the upper lip almost completely. The PBZ elder has a clearer progression from stubble to full strands.

**First refinement**

Preserve the strong frown. Let short hairs bridge the bare area below the lip and thin the outer moustache edge before it descends beside the chin.
