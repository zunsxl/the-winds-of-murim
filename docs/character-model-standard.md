# Character model minimum

**[ART-RULE-005](decisions.md#art-sourcing-rules) · Current baseline (non-regression floor, raised 27 December 2026) and PBZ target baseline** · [Target and current baselines](decisions.md#target-and-current-baselines) · [Target](#target) · [Raised floor](#raised-floor) · [Reference cast](#reference-cast) · [Known limits](#known-limits-of-the-reference) · [Matched views](#matched-views) · [Technical checks](#technical-checks) · [Review record](#review-record)

Every new or revised production character must equal or exceed our **current baseline** — the repaired Shuangjin cast plus the 27 December 2026 raised floor — **in every applicable check**, while playable, principal and featured characters are also judged against the *Phantom Blade Zero* **target baseline**. This includes passers-by, modular combinations, outfit changes, replacements and imported or generated work. A strong costume cannot compensate for a blurry face. One failed character holds back that character and any variants that share the defect.

| Who appears on screen | Minimum comparison |
|---|---|
| Every character, including crowd variants | Choose a finished resident with comparable exposed features, clothing and task. Match the individual at close range and the [cast](../ArtSource/Characters/Shuangjin/previews/lineup.png) at street distance. Add another resident where a hat, beard or prop hides something you need to judge. |
| Playable characters, principals and anyone featured in close-up | Pass the resident checks **and** match the repaired [Hua Yan](../ArtSource/Characters/Shuangjin/README.md#hua-yan) for facial definition, identity, hair, layering, attachments and finish through a turn. |
| Non-human characters | Apply the same standard of construction, surface detail, contact and motion to the approved anatomy. Identify equivalent focal features, supports, moving parts and silhouettes in the brief. Preserve the species' body plan. |

Choose the references **before modelling**. Record the role, region, nearest view, scale, task, distinguishing features, approved outfit, equipment and what must stay unchanged. Follow the [world art direction](art-direction.md#8-people-characters-and-faction-identity) and the approved character sheets. Every human character follows [Dark wuxia](decisions.md#character-direction). Its [guide](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md#character-brief) has a worked costume and performance brief. A greybox, concept or raw generation cannot pass as a finished model.

**Two baselines** ([Target and current baselines](decisions.md#target-and-current-baselines)):

| Baseline | Standard | Role in review |
|---|---|---|
| **Target baseline** ([Target](#target)) | Released *Phantom Blade Zero* (PBZ) | What we aim to reach. Fails Stage B for playable, principal and featured characters when two of three independent reviewers mark a feature `well behind`; recorded without failing for passers-by. |
| **Current baseline — non-regression floor** ([Reference cast](#reference-cast) + [Raised floor](#raised-floor)) | Pinned `98285c04b` reference cast (24 residents + Hua Yan) **plus** the 27 December 2026 raised floor proved by the 9 accepted second-pass residents | The state of our current models that no new or revised model may fall below. The second pass (`ShuangjinR2`) does **not** replace the pinned cast, has no independent review or Unreal test, and retains unwaived owner exceptions. |

## Target

The **current baseline** ([Reference cast](#reference-cast) and [Raised floor](#raised-floor)) is the non-regression floor. For playable, principal and featured characters, the **target baseline** is the released *Phantom Blade Zero* (PBZ).

1. **Use the listed frames.** The [character baseline](character-baseline.md#target-frames) covers faces, hair, layered dress and hands. Every frame has a link, date, file hash and label: gameplay, in-engine cinematic, photo mode or marketing render. Keep the images out of the repository.
2. **Compare like with like.** Set gameplay beside gameplay and a cinematic beside a cinematic. Place the candidate's Unreal frame next to the nearest listed frame, with the heads at the same height in pixels.
3. **Take three readings.** Three reviewers who did not make the character each mark face, hair, dress and hands **level**, **behind** or **well behind**. Mark movement too once a clip is listed. Here it means how the body, cloth and hair look in motion. How the hero should feel to control stays with the open [movement decisions](movement-baseline.md#decisions-for-the-owner).
4. **Apply the result.** A playable, principal or featured character fails Stage B when two reviewers mark the same feature well behind. For everyone else, record the gap without failing the model.

Compare finish and response to light. Never copy a face, garment, emblem or pose ([ART-RULE-003](decisions.md#art-sourcing-rules)). Passing here does not replace any check against the current baseline (the reference cast and raised floor).

## Raised floor

This section is the second layer of the **current baseline** (non-regression floor). On 27 December 2026 the owner asked for the finished models of the [second pass](../ArtSource/Characters/ShuangjinR2/README.md) to be examined and the bar to be raised with them. Nine residents show the results below, so **every new or revised human character must now show them too**, in addition to matching the pinned reference cast. The [character baseline](character-baseline.md#what-the-nine-prove) holds the evidence and the [next bar](character-baseline.md#the-next-bar).

| Feature | Required result |
|---|---|
| Hanging garments | Skirts, coat tails, aprons, sashes, cloaks and hanging sleeves are surfaces of their own, with an edge, an inside and a closure that would hold. In stance and walk no lower layer shows through the one above it. |
| Cloth detail | At least 100 texture pixels per cm on every garment built new, with a weave that follows the cut. |
| Straps and closures | Rope, tied cloth, hide, toggles or rings that fit the period, attached at both ends and lying on the garment. |
| Armour | Plates and scales are modelled, overlap and carry a metal or lacquer material. |
| Hair | Cards or strands cover the head, brows and beard. No bare moulded shell shows between them. |
| Eyes and mouth | Separate eyes, lids that close, a jaw with teeth and tongue. Lips and mouth, and lids and eyes, follow the same joints, so nothing slips when the head turns. |
| Hands and stance | Fingers close round the tool or rest on what they touch within 0.8 mm. The stance belongs to the trade. |
| Legs | In stance and walk at most 300 mm² of leg shows through a hanging garment from any side. An open slit that is part of the cut needs its own approval. |
| Reduced models | Against full detail the outline moves at most 3 mm in LOD1 and 7.2 mm in LOD2. No tool, plate or fold turns inside out. |
| Close look | Before acceptance, inspect the [views that numbers miss](character-baseline.md#what-numbers-miss) at 500 pixels or more. One visible fault from that list fails the model, whatever the measurements say. |

The second pass does **not** replace the pinned reference cast of the current baseline: it has not been reviewed independently or tested in Unreal. Its open exceptions stay exceptions. The limits for hair roots, joints, stretch and sole contact are unchanged until the owner decides.

## Reference cast

This pinned cast is the comparison foundation of the **current baseline** (non-regression floor). Use the **24 repaired residents and the repaired unarmed study of Hua Yan** from [revision 98285c04b](https://github.com/zunsxl/the-winds-of-murim/tree/98285c04b84818d5a5ff480066d90a1bd2227069/ArtSource/Characters/Shuangjin). Fetch the Git LFS files and open the [offline gallery](../ArtSource/Characters/Shuangjin/index.html). Use **F** for face, **H** for hair, **1** for native size and **0** to fit. **V** shows earlier work for diagnosis. Only the finished views set the minimum. Exclude discarded heads, raw generations, earlier passes and the original Peach Vale comparison.

On 26 December 2026 the owner replaced the first reference, [revision fbe9bc502](https://github.com/zunsxl/the-winds-of-murim/tree/fbe9bc502aca2f97ac5b562fb15e21b6d02caa76/ArtSource/Characters/Shuangjin), with this set. The repair corrected the rigging, hair, ornaments, eyes and stained surfaces. Keep the first set as history. It no longer sets the minimum. The owner made this change directly, without the separate Designer and Art Reviewer verdicts described under [Production review](#production-review).

| [10 · Customs scribe](../ArtSource/Characters/Shuangjin/previews/10/detail.webp) | [19 · Pot mender](../ArtSource/Characters/Shuangjin/previews/19/detail.webp) | [25 · Hua Yan](../ArtSource/Characters/Shuangjin/previews/25/detail.webp) |
|---|---|---|
| ![Scribe with fine brow hairs, clear eyelid edges and a defined lip line](../ArtSource/Characters/Shuangjin/previews/10/detail.webp) | ![Pot mender with age lines, varied skin and pale facial hair](../ArtSource/Characters/Shuangjin/previews/19/detail.webp) | ![Hua Yan with amber irises, swept liner and a smooth jaw beside the flower earring](../ArtSource/Characters/Shuangjin/previews/25/detail.webp) |
| Trace the lid against the iris and the lower lip into the corners. | Follow a crease into the cheek and the moustache into the skin. | Inspect each eye, the lash roots and the cheek-to-neck contour beside the earring. |

Use the [district lineups](../ArtSource/Characters/Shuangjin/README.md#casting-and-art-direction) to judge neighbours. Compare the [constable](../ArtSource/Characters/Shuangjin/previews/11/180.webp) and [watchman](../ArtSource/Characters/Shuangjin/previews/24/180.webp) from behind, then check their fittings in the [equipment views](../ArtSource/Characters/Shuangjin/previews/equipment.png). Compare the [lantern maker's profile](../ArtSource/Characters/Shuangjin/previews/14/hair_side.webp) with the [back of Hua Yan's hair](../ArtSource/Characters/Shuangjin/previews/25/hair_back.webp) for different treatments of fibres, ties and weight.

Keep candidates and repairs separate from the pinned files. The [937-file manifest](../ArtSource/Characters/Shuangjin/files.sha256) has SHA-256 `ca1b7cfd41dd6d916bd2dcdeae85df0315f658ebf995a67b66a18ab383ef35d4`. Its README entry changed on 26 December 2026 for a rights record and a corrected link. No model, texture or image changed. If it differs, recover the pinned reference for comparison. Only the owner can replace it or waive a requirement. Preserve earlier evidence and findings.

### Known limits of the reference

The reference still has the faults below. **They are not part of the minimum, and a candidate cannot use them as an excuse.** Where a fault hides the feature you need to judge, compare with another resident.

| Reference | Remaining fault | What a candidate must show |
|---|---|---|
| Raised arms, worst on the [signal keeper (23), constable (11) and lantern maker (14)](../ArtSource/Characters/Shuangjin/validation.json) | Shoulders and garment sides stretch. The worst figure has 3.11% of its body surface on edges pulled past twice their length. | If the role raises its arms, no visible stretching at the nearest view. |
| Wide sleeves (12, 22) and capes (02, 23) | Sleeves spread and can pass through belt items. Capes lift with the arms. | Use cloth simulation or extra bones where the role needs them. No visible penetration. |
| Long stride and deep crouch | Frayed spots on 12 and 22, calf showing through on 10, 18 and 21, folded strap ends on 01, 20 and 24. | Clean cloth and straps in each pose the role uses. |
| Skin, eyes, hair and cloth in Unreal | All 25 use the plain default surface. The published [engine views](../ArtSource/Characters/Shuangjin/previews/engine/captures.json) were taken with global illumination, ambient occlusion and reflections off. | Pass the [Unreal check](#matched-views) with the game's own lighting and proper skin, hair and eye shading. |
| Moulded hair | Most of the hair is a solid shell on the head. Fine strands cover a median of about 10% of it. Side locks end in blunt strips. | Strands or cards that break the outline at the hairline, temples, nape and ends. |
| Garments | Folds and shadows painted into the cloth stay put when the light moves. Eight residents wear modern webbing braces (01, 06, 07, 08, 14, 17, 20, 21). Six wear a cross strap with a modern slider (03, 09, 15, 16, 23, 24). | Folds that respond to the light. Ties, straps and buckles that fit the period, with both ends attached. |
| Hands | Most free hands share one open claw, and none grips a tool. Skin ends in a ragged edge under a cuff on 06 and 08. The forearms of 06 and 20 are patchy. | Varied hands, even skin that runs up under the cuff, and fingers closed around the prop. |
| Eyes | The colour maps of all 24 residents carry a small pale glint. | No painted glint. Every reflection comes from the scene. |
| Faces and hair | Mismatched brow, stained chin and a notch in one upper lid (11), purple blotches in the beard (03), a crease by the eye (21), a 2 mm slit in the earlobe (05), a blunt moustache end (24). | None of these marks. Match brows, beard colour and strand ends to a clean resident. |
| Hua Yan (25) | A fleck below the collarbone, pale in Blender and dark in Unreal, with more beside the straps in Unreal. Lashes that break into specks in Unreal. Faint seams near the ears and pins, a small shadow under the lower lid. | Clean skin at the same views. |

None of the 25 has a face rig, so none can blink, look or speak. The set has not been tested with gameplay animation, cloth simulation or eyes under an open sky. Supply that evidence from the candidate when the role needs it.

## Matched views

Pair each candidate's full turn, portrait, face, hair and Unreal portrait with the corresponding finished views. Include a group comparison for cast or kit work. Match scale, lens, framing, light, exposure, pose and output size within each renderer. On revisions, repeat the previous candidate's settings. Keep native, unretouched files. Upscaling, post-sharpening or depth of field cannot establish a pass. **Blender renders help find a fault. They cannot pass a character.**

The table gives the human capture setup. For another body plan, record how the framing and equivalent features preserve the same inspection detail. Hair-hidden views, prop release, expression tests and motion clips are additional evidence from the candidate. They need no matching footage from the studies.

| Required evidence | What to inspect and when to fail |
|---|---|
| **Full figure** · 6 m, 1.57 m eye height, 12 views every 30°, 960 × 1440 | Show front, back, both profiles and intervening turns. Check stature, balance, hands, soles and the spaces between limbs, garment and equipment. Reject distorted anatomy, a broken outline or a load with no credible support. |
| **Casting** · common floor and scale, colour and grayscale | Put the tools down. Identify the job or faction from cut, stance and bearing. Neighbours need at least two substantial differences such as build, head shape, sleeve volume, hem or gait. Reject repeated faces dressed in different dyes, except among ordinary residents and visitors under [DEC-176](decisions.md#character-direction). Check each allowed combination through turns and bends. |
| **Face** · 2 m, 1440 × 1440 portrait and 1600 × 1600 face with a narrower field of view | Inspect at native size. Also show a neutral front, three-quarter and both profiles with hair pulled away. Check both eyes, nose, mouth, ears, jaw and neck under moving side light. Reject smeared features, pinched or folded geometry, a floating eye, a dark triangle or a seam that appears as the light turns. |
| **Hair and attachments** · 2 m, 1440 × 1440 front three-quarter, side and back | Against pale sky and dark timber, trace the part, roots, temple, nape, tie, beard and loose ends. Require a convincing mass, directional locks and fine tapered strands. Reject helmet-like hair, exposed card edges, floating roots, repeated strips, bald gaps, clipping, shimmer or pins that drift. |
| **Dress and hands** · close views at rest, under load and on release | Follow the inner collar, overlap, closures, seams and belt to the point of contact. Folds pull at ties and compress at joints. A handle polishes under the fingers while a sheltered seam stays dry. Inspect both hands. Test pickup, loaded turn, set-down and release with the actual prop where used. Reject fused digits, sliding grips, floating straps, rigid cloth across a bend or a blade cutting through the body. |
| **Imported model** · saved and reopened in Unreal, with the project's Epic settings and global illumination and reflections on | Repeat the full turn, face, hair and hands in Unreal in noon sun, open shade, rain and lamplight. Capture the chosen resident in the same scene, because its published engine views lack that lighting. Skin scatters light beneath its surface. Hair uses hair shading. The eye has a clear front surface over the iris. Reject skin that reads as painted plaster, a hair highlight that stays still when the light moves, or a face that holds up only in Blender. Supply a front portrait at least 1152 × 1152 and fixed-camera comparisons forcing each delivered detail level. State the distance at which each level takes over. Compare the [D3 group at full detail](../ArtSource/Characters/Shuangjin/previews/engine/D3_LOD0.webp), [middle](../ArtSource/Characters/Shuangjin/previews/engine/D3_LOD1.webp) and [far](../ArtSource/Characters/Shuangjin/previews/engine/D3_LOD2.webp). Reject a lost identity, changed scale, missing section, broken alpha or a visible jump at the intended transition. |
| **Face in motion** · Unreal, anyone who speaks, fights in close-up or is framed nearer than 2 m | Supply one unbroken clip of 10 to 15 seconds at normal speed. Hold neutral, blink, let the eyes lead a turn of the head, change expression, speak a line if the role speaks, and return to neutral. Watch it with the sound off. A person who has not read the brief says what changed in the character's mind. Reject a stiff brow, a lid that does not close, teeth that slide or a different face at the end. |

### Faces and identity

- Build the person from skull, cheek planes, brow, lids, jaw, ears and asymmetry. Age must agree across face, neck, posture and hands. Preserve natural skin variation without waxy smoothing, sharpening halos or pores stamped over blurred forms.
- Check a steady gaze, pupil and iris edges, lid contact, lashes, brows, nostril rims, lip contour and mouth corners. Reflections must follow the light and stay on the eye. Reject painted glare, a wet cheek mask, mismatched pupils or cosmetic drift. Anyone who speaks, fights in close-up or is framed nearer than 2 m must also pass the [face in motion](#matched-views) check on the same head.
- On a revision, compare protected areas to the approved source. Keep eye colour, makeup, hair, garment cut, palette, jewellery, handedness and equipment unchanged unless the brief changes them. For Hua Yan the [study](../ArtSource/Characters/Shuangjin/previews/25/portrait.webp) retains amber eyes, swept liner and the Peach Vale outfit. Her sword is absent in this study. Other characters follow their own briefs.
- **Regression test beside the earring.** Trace the jaw into the neck with hair hidden, then restore the jewellery. A point in silhouette requires a geometry check. A line that stays in flat colour needs an atlas check. A line that appears under grazing light needs a normal and tangent check. Inspect adjacent triangles, UV coverage and material masks, then repeat the turn. The [repair report](../ArtSource/Characters/Shuangjin/HuaYan/verification.json) illustrates the checks for this specific face.

Inspect the seams around the ear and pins, the lower-lid shadow and transitions between solid hair and strands. Every reflection in an eye must come from the scene lights. The pilot's straw cape has no clipping flags in [the card diagnostic](../tools/dcc/shuangjin_npc/hair_check.py) (`--ids 2 --json`). The [hair-only report](../ArtSource/Characters/Shuangjin/hair.json) excludes that fringe. Inspect it separately in pose. The [known limits](#known-limits-of-the-reference) grant no exception to a candidate.

## Technical checks

The Character Artist supplies the editable model, textures, rig, export settings and checks. Record the source revision, rights, tools and reproducible steps in the [art ledger](../ArtSource/ART_README.md). Verify repository redistribution rights before sharing assets and commercial rights before shipping. Keep secrets and private downloads out of the package. This reference decision grants no licence or inventory approval.

| Check | Required result |
|---|---|
| Geometry and UVs | Correct scale, normals and tangents. No degenerate faces, folded skin, accidental holes, non-manifold body edges or collapsed UV triangles. Inspect seams, padding and overlaps under neutral and raking light. Identify intentional open surfaces such as hair cards. Check contact in bind and posed meshes. |
| Materials | Preserve the effective detail of the resident 2K face maps or the hero 4K body atlas at the matched distance. Resolve skin, eyes, hair, cloth, leather and metal separately. Check that weave follows folds, silk catches a moving highlight and worn metal stays distinct from skin. Reject uniform gloss and material bleed. **Painted depth in faces.** On 26 December 2026 the owner chose to keep the depth and warmth painted into the residents' faces. Paint may deepen a form that exists, such as an eye socket, the side of the nose or a fold by the mouth. Reject a painted highlight, a cast shadow edge or a whole side of the face painted darker. Compare whole portraits after any correction, and fail a flatter or paler face. Reject baked scene shadows everywhere else. Follow the [texture channel conventions](../ArtSource/Characters/Shuangjin/README.md#material-setup), including sRGB colour, linear masks and the normal-map green channel on Unreal import. |
| Rig and deformation | For the shared human rig use metres, +Z up, −Y forward in Blender, one root, 89 joints, 16 weighted twists and 1–4 normalised influences per vertex. Fit each bind pose. Check rest, idle, flexed hands, walk, both stride extremes, reach, bent elbows, crouch, twist and arms overhead. Reject one leg dragging the other, hand intersections, a shoulder pulling the face, collapsing joints, sliding attachments and visible penetration. Document equivalent checks for a different approved rig. The 89 joints cover the body. Anyone who speaks, fights in close-up or is framed nearer than 2 m also needs an approved face rig with jaw, eyes, lids, brows and lips, and a modelled mouth with teeth and tongue. |
| Exports | Keep packed editable sources in `ArtSource/`, self-contained skinned GLB, skeletal FBX and texture maps in `Staging/`. Reimport both formats. Check bind pose, scale, pivots, sockets, joints, skin weights, material sections and maps. Require zero [Khronos errors or warnings](../ArtSource/Characters/Shuangjin/khronos.json) and no missing dependencies. Record hashes of the files tested. |
| Detail levels | Resident deliveries include full detail, LOD1 and LOD2. Preserve silhouette, rig and contacts as complexity falls. The [Hua Yan study](../ArtSource/Characters/Shuangjin/HuaYan/summary.json) demonstrates full detail only. Deliver every level required by the production brief and test transitions in motion. A single study level cannot clear untested levels. |

For the **Shuangjin resident pipeline**, retain the measured checks below. Use the relevant asset contract for other rigs and document how it demonstrates the same visible result. Triangle, strand and texture counts alone cannot establish quality.

- [Native and reimport checks](../ArtSource/Characters/Shuangjin/validation.json) require bind sole error ≤ 0.1 mm and posed GLB part bounds within 0.25 mm of the source. The [package audit](../tools/dcc/shuangjin_npc/audit.py) requires the nearest point of each hair card's root row to lie under 1 mm from the body, with no reversed cards or hair warnings.
- **Motion.** The [eleven-pose test](../ArtSource/Characters/Shuangjin/validation.json) measures the share of body surface on edges pulled past twice their bind length. The [package audit](../tools/dcc/shuangjin_npc/audit.py) allows at most 0.7% in a long stride and 0.2% in every other pose except arms overhead, which it records without a limit. No point on a shin may take more than 2% of its skin weight from the other leg. The reference cast measures 0. Passing these limits cannot excuse a tear you can see.
- **Shared animation.** Each resident needs an entry in the [retarget pose](../ArtSource/Characters/Shuangjin/retarget.json) that brings its bind pose to the common A-pose, with the wrists within 5 mm of each other's height and no more than 0.2% stretched surface.
- [Reduced body bounds](../ArtSource/Characters/Shuangjin/levels.json) must change by less than 2 mm. [Sampled joint positions](../ArtSource/Characters/Shuangjin/poses.json) in Unreal must stay within 1 mm. Verify the reopened [resident](../ArtSource/Characters/Shuangjin/unreal.json) and [hero](../ArtSource/Characters/Shuangjin/HuaYan/unreal.json) material bindings.
- Use the [read-only package checks](../tools/dcc/shuangjin_npc/README.md#check-a-delivery) to verify the references. They target these 25 models. Produce equivalent evidence against the candidate's own files. A clean audit or a higher [edge-contrast measurement](../ArtSource/Characters/Shuangjin/focus.json) cannot overrule a visible defect.

## Production review

A model comparison establishes **model quality only** against the current and target baselines. The Shuangjin studies were inspected in a separate Unreal project. Their stills and sampled poses do not certify retargeted gameplay, cloth simulation, facial animation, lip sync or a packaged build.

In the paired specs, name the nearest player view, task, protected views and dependencies. Follow the [staged visual checks](visual-fidelity.md#required-visual-checks) on Epic 2560 × 1440 for visual sign-off and Low 1920 × 1080 for completeness.

1. **A · Form.** Check the untextured figure, contact, silhouette and moving return view. Fail a model that depends on lighting, colour or a badge to read.
2. **B · Surface.** Turn in dry daylight, rain, shade and night. Cross a bright opening into shelter and back. Check pale and dark clothing, exposed and protected folds, moving highlights, eye response and hair edges.
3. **C · Play.** In the packaged game repeat the applicable views with the real HUD and shoulder camera at 2 m and 6 m behind the player. Record the actual subject distance for NPCs. Walk past, turn, stop, perform the task and return. For combat, include a planted exchange, deflection, evade and recovery with effects reduced and restored. Reject clipping, foot slide, disappearing grips or unreadable attack cues.

Apply [PROC-004](decisions.md#standing-rules) before integration or **current-baseline promotion**. The Designer and independent read-only Art Reviewer each compare every required capture with the current guides, approved boards and [both target lighting references](art-direction.md#2-visual-thesis). Withhold the Designer's verdict until the reviewer records an independent reading. Retain both verdicts and the automated review. Route failures to their owners and repeat the affected checks and protected views. Record both post-repair reviews. Keep existing packaged current baselines and open findings intact.

## Review record

Copy this block per model and variant into the character ticket or implementation review. Add a row per check and required view. Attach the [capture record](visual-fidelity.md#capture-route-and-review-record) for scene tests.

| Record | Fill in |
|---|---|
| Candidate | Asset ID, variant, revision, owner, stage, role, task and nearest view |
| Comparisons | Resident IDs, Hua Yan where required, approved sheets, protected features and views |
| Target | PBZ frames used, and each reviewer's mark for face, hair, dress, hands and, once a clip is listed, movement |
| Unreal capture | Preset, `r.DynamicGlobalIlluminationMethod` and `r.ReflectionMethod` (both above 0), and the skin, hair and eye shading used |
| Evidence | Source, hashes, export and engine reports, rights record, previous candidate |
| Review | Reviewer names and dated links to separate verdicts, automated findings and repeat reviews |

| View and check | Reference and candidate files | Verdict and observed result | First failing frame or missing proof | Owner, fix and retest |
|---|---|---|---|---|
| | | | | |

**PASS** requires demonstrated parity or better in every applicable check at that stage. **FAIL** records a visible defect, failed technical check or regression. **BLOCKED** records missing, stale or incomparable evidence. Both FAIL and BLOCKED stop advancement. **DEFERRED** is reserved for a later capability explicitly scheduled in the spec. It cannot excuse a check due now. An aggregate score, a batch sample or approval of a different variant cannot pass a model.

For example, a portrait that matches the scribe from the front still **fails** if the jaw pinches behind an earring in profile. Record the first angle where the contour breaks. After repair, repeat that angle, the adjoining views, the full turn and the reopened Unreal check. Retain the original failure beside the new evidence.
