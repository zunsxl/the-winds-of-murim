# Designer independent reading · Shuangjin R2 city integration · AC-009

Candidate 6a7dc01c94e2ef95fc46150aeed828179ea3862a, t3/shuangjin-residents-second-pass, VERSION 0.3.0, initial status clean. Followed AGENTS.md and decisions Repository review in order. I froze my unaided D reading (4F24D36781628F2BC43994BD564159658F5F26E8B85C79BA7F614912CE07AD4B) before seeing the identity and prior issue list. Its observations and sheet inventory are preserved below. The table supersedes those provisional decisions only where explicitly explained.

## Authority and checks

I used the shared index, vision, scope and decisions with docs/specs/v0.4.0.md and v0.4.0-technical-spec.md F01–07, T-ART-22, PROC-003/004, ART-045/046 and docs/reviews/v0.4.0-residents/README.md. This is one independent city integration vote for the 24 Tier 2 residents. Any visible integration fault at player size, even on the reverse, at a side or through a natural switch, fails. A delivered flaw stays with the model unless import, motion, lighting, staging or a transition creates or amplifies a visible problem. I reserve EXCEPTION for concerns I would return to the owner, including inherited ones. A city PASS cannot waive one. Both roles must clear all residents. Route surface and light to Technical Artist with ARCH-002 import, runtime to ARCH-003 and placement to ARCH-004. Return source changes to Character Artist only on owner direction, then repeat both reviews. No Stage C, release, model approval, future routine or walk signoff. DEC-161/171 boundaries apply.

Art direction §§1, 4, 6, 8, 13, visual-fidelity Controlled comparisons, city-life-contract Working edges, proposals/phantom-blade-zero What is binding and DEC-164/167/169 inform my calls. I checked shuangjin-dark.png for the weathered palette, occupational silhouettes, asymmetric wrapped layers and paying attention to what the hands do. Field.webp shows a strong readable back and load against sunset, street.webp a dark grounded figure against reflected cool light with discrete warm pools. In clear spring noon and 22:30 I look for the same separation, local light and weight, credible foot and hand connections, hair roots, lids, changing skin relief and wear that follows the material. No demand for the same grading or weather. DEC-176 allows repeated faces only. Hua Yan remains separate under DEC-173.

I checked character-model-standard.md and character-baseline.md, ART-RULE-001/005. Non-regression uses the repaired 24 plus Hua Yan at 98285c04b84818d5a5ff480066d90a1bd2227069. The 937-entry files.sha256 digest matches ca1b7cfd41dd6d916bd2dcdeae85df0315f658ebf995a67b66a18ab383ef35d4. The pinned preview images match. One metadata mismatch in engine/captures.json is LF in this worktree, re-encoding newlines to CRLF in memory matches the listed hash. I looked at lineup, portraits, equipment, 10/19/25 detail, 11/24 rear, 14 side hair, 25 rear hair and all three engine/D3_LOD levels. D3 carries distinctive collar, official metal, belt and hem shapes but also loses fineness around the eyes and skirt in forced reductions. Different poses and lighting limit direct comparison. The scribe side lock and mender brow bulk already have precedents. Baseline faults grant no exemption.

Against ShuangjinR2/README.md and all 24 states I examined cast, faces (earlier study, not definitive for later changes), finished, refined, profile, face-study, repairs, work, hands, carry, apron, drape, florist, host8, levels, poles, tassel and wraps. The nine finished examples from 27 Dec (03/05/06/08/09/11/15/18/24) raise the floor for weight, sewn edges, joints and props, particularly 24's individually overlapping scales, 05's lifted lid and 18's work stance. Compared with the old group I see stronger trade gestures, quieter dyes, less decoration and more legible separate locks, though some thick brows and hard outlines remain. Character requirements include shaped eyes, lids, teeth and hair, genuine drape and closures, 100 px/cm new weave, grip accuracy to 0.8 mm, leg coverage tolerance 300 mm² and silhouette tolerances 3/7.2 mm. I have not remeasured the model or performed fresh 500 px head acceptance. The Tripo rights record is dated 26 Dec. No owner decision inferred on maps, extra bones, hair, masks, placement, idle-only staging, acting, far lids or exceptions.

All 442 shared and per-person input hashes in Staging/Characters/Residents/game.json match files on disk and delivery pins (R2 files.sha256 digest 2F1E89A2C9EFF6591F876B4215089FC529B20D17F2CB3012842DD65466F583D7). I traced tools/ue_import/import_residents.py check_sources through material recipes and step_verify into the UE 5.8.4 reopened records and tools/dcc/shuangjin_r2/engine/materials.py. 24 three-level imports, 89 base joints each and helpers on 15, 51 face shapes, 48 idle and walk clips, maximum reported joint error 0.0169 mm. 275 textures, 8 parent records, projected contact in selected rooms. Checked body, eye, film, lock, tile, plate relief, darn, cloth clearance and wetness paths, including per-person complexion and lid adjustments, stitch and scale compensation by predicted level and quilt on 08/11/13. Config/DefaultEngine.ini specifies GI and reflection method 1 and the subsurface override, DefaultScalability biases Low toward simpler meshes. Config is not per-frame measurement. The recipes now include 15 and 16 alongside 23 for skin balancing, beyond earlier notes.

All placements in tools/shuangjin/residents/places.json agree with Content/Data/Residents.json and keys with game.json. Survey hashes match those inputs. I checked survey.py and details/survey.json against 2 cm support, 120 cm access, 60 cm spacing and 4 cm loose object tests. No outstanding survey entries, max ground deviation 1.9751 cm on 24. Lamp estimates ignore occlusion and precede the .24 factor. Current 03 is on the quay near the den (2.30 before multiplier), superseding the earlier south shed description and 1.47 figure. 02 waits near folded sails and 18 stands outside the porch. Judge these stands on the images.

I traced MurimResidentSubsystem spawning, shelter reading, line of sight, 8 m / 75° attention with three nearest, MurimCore gaze and instance/proxy pose and morph application including head distribution, independent AimEyes, lid lift and far shape limits. I checked tools/shuangjin/residents/capture.py through the Dev playtest hooks for resident_face and resident_lod, check_resident and packets.py, test_residents.py, MurimResidentTests.cpp and MurimResidentRuntimeTests.cpp (including CheckLid, CheckAim, T-ENG-61/63/65). Saved/Crossings/logs/residents-e.log shows 204 successes including 31 Resident entries and exit 0. Log and runtime test source match details/aim.json. The separate full-mesh test world measured both pupils after deformation over 30 frames at five targets per resident, worst 0.287° on 17 against 1.5°. No own reruns, engine launch or builds.

## How to read the evidence

All 694 original PNG hashes in Saved/Residents/captures/manifest.json checked against disk, 550 Epic and 144 Low on this commit, no recorded mesh versus garment level mismatch. I read the native D packet first, 347 sheets including 72 Low. Epic 2560 × 1440 at 75° governs especially at 2 m. Low 1920 × 1080 checks completeness. These are offscreen editor stills. No continuous traversal, motion, wet weather, HUD or packaged claims. I use 24° shots and forced levels for diagnosis only. The 35 accessible natural switch pairs (19 first, 16 second) use 78-frame separation without restart per details/README. Supplied range is 8 and 16 m except 03 at 16 and 24, 24 at 8 and 32. The packet excludes obstructed views by design. I leave inaccessible switches unverified and judge the visible areas only.

Numbers in a row refer to its D packet sheets. The ID also indexes previous/NN-figure and -shoulder (draft above, candidate below), sides/NN (native 2 m), edges/NN where available (automatic left, fixed-distance forced control right), and targets/NN. I use the uninterrupted repeats for the extra 06 first, 16 second and 22 first switch where the original extra pairs cross a restart. Angles and surroundings vary with clearance. The survey, cloth diagrams and skin projections constrain explanations, without deciding visibility. Projected chart boundaries have pixel uncertainty. Unshadowed lamps, clipping, paint and real changes in depth can look alike on a single frame.

The four target columns use the ordinary passer-by comparison against the available gameplay references F02/F10/B01 with F04 or D01 as applicable. The five JPG hashes and all 24 board hashes match source.json. I judge form, texture and interaction at estimated head heights 113 and 79 px, allowing for camera and pose. These scaled boards cannot decide city visibility. F01 and D02 unavailable, A07 cinematic, no movement clip. One reader here, no three-reader result or automatic gate from a target gap.

| Alias | ID | City | Model | Face | Hair | Dress | Hands | First issue or reason, evidence and comparison |
|---|---|---|---|---|---|---|---|---|
| D07 | 01 | FAIL | EXCEPTION | level | behind | level | behind | Porter. Keep FAIL but change cause. In sides +30° noon two ink-black bars with detached flecks cut the much lighter temple hair over the ear (13 confirms triangular ends). This now reads as broken material coverage at player size. Check lock opacity and align base hair tone under the strips, then check both sides. Shoe asymmetry in 03 is already exact in cast and even the pinned lineup, including the open forefoot. Withdraw the claim of new penetration but retain the model concern. Dark V still there, varies with side light as a recess. Ropes run over separate shoulder pads into the loaded crate. At 8 m edges the patch keeps a fine light border in both frames, loss of all stitches gone. Strong cheek form and worn layers, stiff grip and blocky temple lag the targets. |
| D20 | 02 | PASS | EXCEPTION | level | behind | level | behind | Pilot. Keep. Night eye loss gone in 05 and both sides, the shadow sits above the pupils. Ear and tie still darken and brighten with angle, the strap sits below the jaw, the pointed fold at the throat stays closed. Block steps near temple, uneven forehead and smoky skirt marks still there as in faces and refined. They hurt hair detail and hand pose falls short of the examples, though the rope and straw match the layered reference. No distinct edge jump. |
| D05 | 03 | PASS | EXCEPTION | level | behind | behind | behind | Shipwright. Change FAIL to PASS. Rounded gap at V and much paler sternum in 04/05 also appear in faces and carry, where the left lapel turns away at the exact same point. Sides show an uneven opening with dark binding, no extra skin emerging through the cloth. Retain as a source concern with striped beard, straight hair ends, open left hand and over-soft spots. Grey nose rim changes with view. Red and blue tool-arm stipple gone (follow-up). The 16 m loss is gone in edges and 07-1, spots visible across both switches despite the earlier model report. Distinct aged face, less convincing layered wear and free hand. |
| D04 | 04 | FAIL | EXCEPTION | level | behind | behind | behind | Runner. Keep FAIL on the reverse. In 10 two narrow yellow slits interrupt otherwise continuous dark cloth above the right cape hem, one at a black triangular notch. Check the back seam for light leaking at overlap and correct coverage or shadowing, then retake the reverse. I now read 04 hand and nose streaks as reflections. They shift and soften at night and the nose glint recedes on the +42° side, the sole side angle. Fork and diamond gone from current front, consistent with a raised fold that cast a shadow in the earlier stance (cloth-sections). Socket contrast better, eyes distinct, layered scarf sound. Stepped roots, cloudy skirt bands and hem notch still as in cast. Stiff fingers and skirt shading lag the reference. Edges stable. |
| D16 | 05 | PASS | EXCEPTION | level | behind | level | level | Tea factor. Keep. One red lid gone in 06 versus draft. Night arc better but still faint below the jaw, stronger edge below ear at +30°. Varies with angle consistent with hearth glint and separate depth step in skin notes. Floor detachment gone (03), 10 shows plum back and pleats. Tin rings, woven patterns and lid grip hold up with targets, bun remains dark. Brown beside smile and irregular inner collar and cuff still there as delivered (faces, work). No natural distance pair. |
| D18 | 06 | FAIL | EXCEPTION | level | behind | behind | behind | Fish seller. Keep FAIL. 04/06 and +30° side noon show a fine discontinuous slash from the left throat down into the centre. Subtle but angular and separate from the broad hollow at the clavicle, also in the draft. Blend adjoining skin normals and paint or mask response through the join and verify in shade and lamplight. In 10 there is still air above the lower loop, though finished and the uninterrupted 8 m profile suggest the rope goes behind the lip, so actual disconnection uncertain. Dark open cuff, smudged whiskers and square card-like handcloth (what I called papers) remain as in work. Reported 2.02 mm finger gap at far belongs with model, unresolved visually. No jump in 06-continuous or second pair. Expression convincing, folds and stiff hand less so. |
| D13 | 07 | PASS | EXCEPTION | level | behind | behind | behind | Dyer. Keep. 03 shoes now darken the stone, suspended read gone. Noon darkness better but still visible. +30° resolves window-side locks, heads of both skeins and fingers are legible in 04. The fringe remains a thick sheet with finer ends as in face-study. Collar teeth gone front in follow-up. At −30° a short notch still shows at the lower join at night, consistent with two layers turning under each other. I see no black ladder or open cut. Model caution on jagged lapel and reduced overlaps. No natural pair to resolve far peg. Face compares well, silhouette and repeated finger curves lag. |
| D22 | 08 | FAIL | EXCEPTION | level | behind | level | behind | Cook. Keep FAIL. Wrist discontinuity still there in 04/06 and in 05 as two dark arcs. Some shadow is consistent with bent hand, but the pale forearm abruptly ending in a uniformly darker hand in even shade reads as two surfaces. Match forearm and hand material and normal response through the join, retest both lights. Side plates crop the join. Beard bars better, bright root contrast gone in shoulder, individual blunt hanging tips still as delivered in work. Some grain left below chin, within ordinary shade variation. 03 foot issue gone. No natural pair. Good quilt and stance but thick digits. |
| D15 | 09 | PASS | EXCEPTION | level | behind | behind | behind | Inspector. Keep. Floor issue gone, 03 and follow-up show a darker contact line at both soles. Cheek still pale at −30° noon, nasal and cheek contour retained, reverses toward the window as expected. Cuff teeth obvious on +30°, beard wedge with a rigid top still there, cap band edge better though slightly uneven. The same costume and chin shape in finished and faces leave source finish concerns. Hands especially round, plain hem and stiff back lag. No natural pair. |
| D02 | 10 | FAIL | EXCEPTION | behind | behind | behind | level | Scribe. Keep. 05 angular forehead patch clearer still at +30° night. Fits the Body versus Face reflectance and roughness split despite matched paint in details. Confine hand adjustment to arms so the two forehead regions respond identically. At −30° night a dotted fringe persists across the cheek toward the eye, less extensive than draft, review mask coverage too. Knuckles better with less washout, pale wrist crescent now chiefly inner cuff. Foot issue gone. Stiff shoulder and comb-like ends in face-study remain inherited concerns. 8 m dark silhouette holds, 16 unverified. Book grip convincing, smooth clothing compared to target. |
| D06 | 11 | FAIL | EXCEPTION | level | behind | level | well behind | Constable. Keep. The 04 tile edge breaks into displaced triangular fragments below the V beside the lapel, clearer below the side plate crop than in previous/shoulder. This interrupts several diamond rows apart from the broad cast shadow. Refit the quilt coordinates and padding along this join. Cream step chiefly diagnostic. Hat teeth gone. Palm wedge better, pale facet remains but the cool crease differs from a hole and projected blue pixels adjoin the silhouette. Side plates miss the hand. Hooked splay as in finished and bar brows still there, fingers notably below reference. Door stone looks crude behind him, separate from the resident. No new switch fault. |
| D11 | 12 | FAIL | EXCEPTION | level | level | level | behind | Broker. Keep. 04/05 and +30° night show teeth of skin colour down into the dark inner band, also in draft. Clean the neck and lapel boundary masks, check clearance under the held turn. The visible saw edge exceeds a soft fray. Night cheek is still hot but shaped. Shoes grounded now in 03 and 10. Sleeve bulge, nicked belt corner and cuff line still there (refined, faces). Side angle clarifies which fingers curl under, still stiff from front. Rich cloth and hair comparable. Forced and Low trim changes carry uncertainty with both natural pairs absent. |
| D24 | 13 | PASS | EXCEPTION | level | behind | behind | level | Host. Keep. Grey field gone in follow-up, a little soft lacquer grain left. Lid difference better but still slight in 06 and aligned with cheek light, no strip of open eye. Scalloped temple line still evident on both sides as in face-study, less strand separation than B01. Lower lip difference confined to Low close evidence and the faded pot design to forced far, 8 m steady, 16 unverified. Weak foot shadow still a concern without a visible gap. Good thumb placement, plainer sleeve fall than target. |
| D19 | 14 | PASS | EXCEPTION | level | level | level | level | Lantern maker. Keep. Pale bars through nostril gone in 05, follow-up and +30° side. Hair and shadow still meet below it. Padded brows and split cuff remain, brush wrist line changes from pale to dark with the angle and lamp. Lantern teeth still there but equally spaced at the folded ribs as in faces, retain edge concern for owner. Longer pairing has limited foreground intrusion, no observed jump. Fine hair, load gesture and worn wraps give a strong match at reference scale. |
| D12 | 15 | PASS | EXCEPTION | level | level | behind | level | Instructor. Keep. Broad ash cheek gone. At +30° the spot reads as a stud, cool sliver below remains in shade continuing into the shadow under the jaw. Strong copper hair split softer but still a central streak in 05, angle varies. Dark lid better, joins in 06. Redder cheeks and nose, rough collar and lighter face paint remain source issues in faces and finished. Sides show light and shade separation. Edge at 8 m still softens fine black stitches but outline persists, no visible snap of the patch. Especially good staff grip, plain rear fall. |
| D08 | 16 | PASS | EXCEPTION | level | behind | well behind | behind | Escort. Keep. Pale forehead spots better, narrow lighter area still under stepped roots on +30° noon. Front and sword hand washout gone, hilt hand still lit by sun like adjacent cloth (follow-up). Dropped wrist shows an angled highlight confined to daylight. Stiff splay, smeared brows, cream step and face paint difference remain model concerns (faces, refined). A tiny catchlight at the near eye varies in 8 m edges. I see similar fluctuations within a level in the −12° and −40° approach, no discrete eye loss. Uninterrupted 16 m pair steady. Plainer mantle, leather and hem fall well short of D01 material separation. |
| D03 | 17 | PASS | EXCEPTION | level | behind | level | level | Grower. Change FAIL to PASS. Pale 04 cheek stripe fades on +30° and turns dark in the night side. Knuckle lines follow the raised fingers and spread onto the thumb at −30°, better explained by glancing light. Rope drawn outward with the hand. 05 smile stripe and uneven whites still there, softer from other side, plausible crease shadow and lid asymmetry. Retain hard roots, teeth and double lid crease (dark ovals improved) as source concerns. Looking past gone in the supplied meeting. Both live 75° panels show turn toward Hua Yan at settled look and away at rest, less clear on Low. First samples may still be turning. Intended gaps first/settled 0.070/0.013 cm noon and 0.075/0.030 night, both presets. Actual pupil test separate, no live angular measurement. Patch seam remains at 8 m, no abrupt loss. Good weight, hands and face. Hair less distinct. |
| D01 | 18 | PASS | EXCEPTION | level | level | behind | level | Weaver. Keep. Speckle and face or wall washout gone at current stance. +30° noon bright with distinct wrinkles and wall detail. Dark armhole folds more visible in both sides, deepen around stitching without a clear opening through to the scene. Retain this, the cheek smudge and ragged inside collar as model issues (finished and profile). Light stitches reappear in follow-up and stay in the natural 8 m pair. No new second switch issue. Excellent shuttle tension and hair separation, blunter upper folds than reference. |
| D09 | 19 | PASS | EXCEPTION | level | level | level | behind | Mender. Change FAIL to PASS. Triangular pinch in 04 and 06 still visible. +30° shows the forearm continuing around the bend with the light confined to the sharply folded thumb base. −30° shows the inside of that bend. Retain wrist shape as a pose concern, no visible skin or cuff break. Raised brows persist as in pinned detail and faces. Glossy apron still picks up the lamp but below glaze sheen. Trace between lids diagnostic only. Stitch edge slightly softer at 8 m, outline and patch hold. Rich aged face and fine grey hair, stiff tool pinch. |
| D23 | 20 | PASS | EXCEPTION | level | behind | behind | behind | Carrier. Change FAIL to PASS on integration. Hard elbow corner is a real silhouette problem, already clear in refined and cast. No new distortion in stance or switch. Keep with model alongside narrow knot stalk, crumpled vest, bent apron weave and extreme lean under the barrel. Shoulder washout gone. Noon collarbone step still visible but changes extent across both sides and vanishes at night. Skin projections support a real shadow crossing changes in paint. Jaw edge corresponds to changing neck shadow. Load tie stays connected. Strong profile, less convincing elbow and open dipper grip. |
| D21 | 21 | PASS | EXCEPTION | level | behind | behind | behind | Florist. Keep. Night black slot at lower V better in 05 and sides, small dark seam left consistent with inner brown cloth and reduced normal slope (cloth-sections). Cheek light varies across sides. Collar edge and nicks at neck, temple and braid still rough. Petals thick and palm stiff. I disagree with unsupported basket, arm and hand press it against hip in 03/10 as in repairs and florist, though no sling visible. No automatic jump. Fine facial planes, plainer pleats and coarser braid than reference. |
| D17 | 22 | FAIL | EXCEPTION | level | behind | behind | behind | Attendant. Keep. Visible change toward a paler forehead and cheeks with less black moustache in primary 07-1. Discount the interrupted −12° approach and first extra edge for light comparisons. The uninterrupted 22-continuous and 22-temple automatic −12° show a smaller step at 7.98 to 8.02 m in facial hair and upper cheek compared with either level held, wall sample 33 to 34. Weaker at −20°. No claim all lightening is from the model. Match reduced hair coverage and face light response, retest those approaches. Low left tip also thins. Wood read gone at −30° noon, pin and crown reflect separately. Differing hair colours, grey brow patch and blunt nape remain, cuff gathers as in hands. Plain dress and fingers lag. Second switch unavailable. |
| D10 | 23 | PASS | EXCEPTION | behind | behind | behind | behind | Signal keeper. Keep integration, but correct my role read. Furled signals looked like parasols and the horn a bell to me unaided, so the trade could read more clearly. Noon glare and broad white face gone. Muted streaks and face-to-hand variation still as in faces. Both sides resolve pupils. Grey jawline better, a dark night patch still visible beneath it changes with angle as expected from mapped normals and full projected skin. Wrap holes consistent with wear. Belt line appears to meet hand in 03, cannot confirm horn attachment itself and retain source warning. Both switches stable. Mantle and hair less layered than target. |
| D14 | 24 | PASS | EXCEPTION | level | behind | level | behind | Watchman. Keep. Loss of iron rows gone at 8 m in edges and follow-up. Bright dots shift but horizontal courses stay distinct. Some softening at 32 m, especially from 4.45 m above (diagnostic only). No clear jump in accessible reverse 07-2 or extra rear pair. 24-stair gives a similar read looking down from the side. Wood masks feet, offline clearance only. Rectangular iron differences include highlight motion. Both sides show silver at a frayed edge, consistent with rays through the fray rather than exposed penetration. Pole thumb triangle gone in follow-up. Offline cuff clearance is local and extra wrist contacts remain unresolved. Keep hovering belt hand, blunt beard and flat forced far plates as model issues against poles, tassel and levels. Strong working layers, stiffer hands than D01. |

## Outcome

16 city PASS, 8 FAIL, 0 BLOCKED. Failures by ID are 01, 04, 06, 08, 10, 11, 12 and 22. No city signoff. All 24 retain model concerns for owner disposition. I changed provisional city failures to passes for 03, 17, 19 and 20, and revised the principal cause on 01 and 04. The new side evidence is included in the rows. Corrections are proposed checks and fixes, not proven causes. I compared all 24 previous figure and 24 shoulder sheets, 24 native side plates, 24 target boards, 19 edge sheets, 2 live panels and all 8 detail PNGs, including follow-up, cloth-sections, approach, 06/16/22 continuous repeats, temple and stair controls. Primary sheets remain the basis where controls conflict. Comparisons remain local.

## Audit appendix

My original unaided observations follow. The provisional verdicts in this appendix predate all identity and control comparisons.

# Designer unaided city reading, five/D

Revision 6a7dc01c94e2ef95fc46150aeed828179ea3862a, t3/shuangjin-residents-second-pass, 0.3.0, clean initial status. Repository review blind sequence and FIRST.md apply. Each provisional verdict concerns the visible city result only. I checked native sheets including Low, using diagnostic closeups and forced levels to investigate player views. One visible fault including reverse or automatic switches fails. Unseen surfaces, absent switches and motion are unverified. Directions are screen relative unless specified.

## D01 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03, 04 and 10 show weight between shoes on uneven paving. A wooden shuttle rests in curled fingers with a fine taut thread to the other hand, extra reels on the hip and fabric behind. Muted plum, stitched repair and pleats hold at night. Separate grey locks and pin make a clear rear profile. Brow planes are deep, but cheek light changes sides, warm lined skin retains depth and the bright forehead still has detail. Eyes align and seal at player size. 12-14 show paired shifts and progressive closure. Low has hard black nasal and orbital shadows and little angular gaps along the bun ornament in 08. I cannot resolve the gaps in 09, where the full work silhouette remains. 11 softens mouth and apron stitching at distance, with no disruptive jump in either 07 pair.


## D02 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 08, 09, 10, 11, 12, 13, 14.

05 night at 2 m, small but distinct pale angular step on forehead just above right brow, the top edge and right corner break the skin gradient. 02 and 08 confirm the patch. Otherwise daylight skin has subtle blush, some grey in left nostril, warmer with shaped cheeks at night. Dark pinned bun catches fine light. Gaze shifts together and both lids shut in 06, 12-14. Brush and open stitched book are supported within a room of scrolls. Glints on hip fittings contrast with matte pleats. Close heels look planted in 03 and 10. Low retains the outfit, tools and gaze despite dim day exposure. 07-1 and 11 are backlit, steady silhouettes with limited dark detail. 07-2 absent.


## D03 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04, pale upright stripe across the shadowed left cheek in front of the ear and grey-white streaks on the hand around the shoulder rope. These read like highlights stuck in the same places even in the dim side of 05, clearer in 01/02. Different from the hot chin crescent that changes with head angle in 13. Warm freckled cheeks and a crooked toothy smile remain legible below the brim. Slightly inward-looking eyes, conjugate shifts and sealed blink including Low. Fine grey hair, woven straw, patched olive cloth, backed fruit basket and fruit in cupped palm sell the roadside role. Both feet on stone with a convincing lean. In 07-1 the chest tie stands away from the torso beneath the pulling hand. Stable outfit and load in 11 and visible switch areas. Foliage hides part of apron and legs in 07-2. Low keeps the main shapes, deepens under-chin shadows.


## D04 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04, narrow chalky slash runs down the hanging wrist into the hand in shade. Also a blue-grey highlight in the left nostril and a pale stripe across the nose despite heavy shade, visible in 06, 12 and 13. The jagged cheek marking and interrupted brow themselves read as scars. Stronger warmth and depth at night. Hairline is blunt in 01 and Low, with fine reflective lines at the forehead edge. 10 shows two tiny bright breaks in the cape at the right shoulder. Planted bent stance, wraps, cord belt, sheathed sidearm and grip on a capped cylinder give a wary dockside impression. Eyes shift together and lids meet at 2 m. 14 has a pinpoint glint in the right closed lid, 08 very dark brow and nose shadows. Low silhouette complete. 11 shows slight waist and facial detail changes, no marked switch in 07 pairs.


## D05 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04, skin overlaps the green inner collar at the base of the V in an irregular rounded tongue with a sharp brown notch. Also in 05. Nose underside has a hard grey rim at noon, right cheek and sternum markedly pale beside the reddish neck. Strong lines under brows read at night too. White topknot has a blunt comb edge above band, beard pointed and stranded except for obvious angular planes across the chin on Low 08 and 14. Eye turns paired and blink closes even on Low. Stance and boots convincing on the quay. Curled hand carries a long metal-headed tool, studs catch light on the dark stained apron, rear case and tied implements stay attached. No apparent loss in Low figure or abrupt switch in either 07 pair. 11 has slight belt and hair simplification.


## D06 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04 and 06, diamond quilting breaks up into a stair-stepped column of angular pieces immediately alongside the dark diagonal lapel midway down the chest, also seen in 05. Inner cream collar shows sawtooth steps in 01. Tall capped sentry with planted boots, hand resting on scabbard, soft leather beside crisp metallic plate edges, red cord and badge read distinctly by the steps. Hair is mostly covered. Facial warmth shifts naturally, thin bright nose line changes with light, gaze coherent and blink closes. Low portrait has especially harsh shadows, small triangles in hat and brow and a step in upper lip, full equipment visible in 09. 11 and both switches hold silhouette and color with slight loss in face and tassel detail. Steps obscure left toe in 07-1 and 11.


## D07 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03 shows toes emerging through the otherwise closed-looking left shoe at the front. The other shoe has a continuous upper. Also visible in 09, 07 and from behind on the right of 10. Could be wear given the repaired tunic, but the skin comes straight through with no clear torn edge. Balance and forward lean support the lashed timber crate, hand across rope and leather shoulder guards fit the quay. Skin looks glossy on hands and nose, cool near nostrils but holds warmth and form with changing light. Patchy short hair under cap in 13. Stubble and brows read at 2 m. Both lids seal, four gaze positions align. Low exaggerates broken shadows over cheeks, still complete. Only minor changes in cloth and face definition across 11 and both natural pairs.


## D08 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03-05 and 10 give a steady street watch pose with boots set on one slab. Hand drapes over the hilt, green bead and metal fittings stand out against worn cloth. Long sheath clears the ground. Tied scarf and dark knot with temple wisps carry to reverse. Stern narrow gaze coherent, closed lids meet in 06, 12 and Low. Mottled cheeks with lighter right chin under shade, warmth changes direction in 05. Rectangular step in folded inner collar, blunt hairline and dark nose edge in diagnostics, no clear exposed break at normal size. Low 08 gets black patches round nose and lip and dim day eyes, but 09 retains the full figure and kit. Eyes lose definition at distance, no distinct jump in 07 or major change to shape or palette in 11.


## D09 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04, 06 show a conspicuous pale triangular notch in the inside of the sharply bent tool wrist at cuff height. 05 still shows a pinch. The cupped glazed vessel with metal staples, tool held to the crack and extra tools suggest a skilled mender at the bridge. Stooped with sandals on the edge of the stones. Soft cap, patched coat, fine descending moustache and beard and weathered cheek volume read in shade and warmer light. Brows have pale raised backing in diagnostics. Thin grey traces between lids in closed 12/14, closed read at player size and gaze shifts together. Low quite dark by day but kit present. Side pairs and 11 hold beard, pot, tool and palette.


## D10 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04-05 grips on folded parasol and tethered bell-like object, rear rack of similar stock, torn wrap and boots credible for a traveling vendor by the steps. Small gap under toe shadow in 03 but 10 shows soles well supported. Weathered cheeks and narrow eyes read under the wrap in shade, deep warmth in evening and metal tips catch highlights. Dark locks break cleanly beside the ears. Small left cheek light varies with angle in 13. Gaze moves in pairs, blink meets. Low 08 brings heavy black brow and nose contrast and dim eyes but figure and props remain in 09. 11 simplifies the belt object and face, stable shapes in both automatic pairs.


## D11 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 08, 09, 10, 11, 12, 13, 14.

04 and 05 the skin at the left base of the neck spills in a serrated edge onto the dark collar, small spikes on the other side near the V. Clear in 01, 02, 08. Dark fleck on pointing cuff grows to broken patches on Low 09 and in far 11. Hair-like streaks on right pin shaft in 02. Graceful silver bun and metallic ornament read well otherwise. Warm smiling face gets very bright at night but retains eye, nose and lip shape. Gaze and closure consistent through Low. Steady stance and finger on an abacus supported in the palm among ledgers and tags make sense, figured sleeves drape well. 11 changes trim thickness. Both 07 views absent.


## D12 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03 and 10 show centered weight, free hand curled at the back, other hand encircling an upright staff with metal end on paving. Red sash, practical tunic and wraps sit naturally by the practice equipment. Crisp pinned knot with narrow streaks catching night light. Shaded face holds depth, reads warmer in 05. Small pale ear spot and cool nostril edge in closeups, no clear break at 2 m. Gaze paired, lids shut, small mark at left eye corner remains in 12-14. Low keeps kit and silhouette despite heavier facial shadows and broken strand highlights. 11 softens belt rolls and loses tassel definition on far, no abrupt change seen in either side pair.


## D13 - PASS

Inspected 01, 02, 03, 04, 05, 06, 08, 09, 10, 11, 12, 13, 14.

03 through 06 show a broad planted stance, both hands folded over twisted fibre, indigo staining that fits the apron, vat and bundled skeins seen on 10. Freckles and red lips retain depth through the warm night lighting, deeper daytime nose shadow with a grey edge in diagnostic. Tied wrap, loose locks and bun coherent from both sides. Gaze shifts together and blink reads closed even in Low. Dim Low day still resolves the hands and cloth. 11 loses the upright peg on the back and coarsens loops at far setting. Neither natural pair supplied, so visibility of the peg change at switch range is unknown.


## D14 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03/10 grounded armored lookout by the tower, right toe crosses the paving joint. Fingers curl loosely round the glaive at its cuff, butt down. Bright silver and bronze scale edges turn orange at night against worn leather and a frayed grey wrap. 04/05 strong brow shadow, warm cheeks, shifting nose sheen, dark moustache with lit tips and a separate chin tuft still readable. Eyes travel together in 13, lids meet in 06/12 and Low 14. Low 08/14 shows a black nick on the bridge and right cheek, triangular mark between brows, broken brim shadow. Cannot resolve those at 09 where kit and silhouette persist. 11 loses scale definition, beard and tassel detail at distance. Stable 07-1 and no clear jump in visible rear 07-2, feet partly hidden by parapet.


## D15 - PASS

Inspected 01, 02, 03, 04, 05, 06, 08, 09, 10, 11, 12, 13, 14.

03/10 boots squarely on boards, tall hat, back strap follows tunic to tube, at work amid ledgers and goods. In 04/05 both hands curl around different cords, beam, weight and suspended dish distinguishable. Stubby fingers and angular inner edge on raised cuff but no clear separation. Lantern picks up worn brass distinctly against soft cloth and brown leather. Warm freckles and cheek relief turn amber, thin sideburns, pointed lighter goatee and dark moustache retained. 01/13 stray horizontal hairs under nose and flecks at ear are minor at player size. Coordinated gaze, lids meet in 06/12/14. Low noon interior very dim, scale wires hard to follow, gear still present 09. 11 softer beard, hat and hem folds far, scale retained. Neither 07 pair supplied, automatic transitions unknown.


## D16 - PASS

Inspected 01, 02, 03, 04, 05, 06, 08, 09, 10, 11, 12, 13, 14.

03 feet close, angled outward but planted on slabs beside mortar and stove. 04/05 lacquered jar rests on lower hand, fingers close on raised lid knob, especially legible in profile 10. Patterned sleeves and long pleats take broad highlights apart from hard glints on jar bands. 01/02 warm full cheeks, deeper smile folds and hair highlights in lamp glow. Lower edge of left ear square and very faint dotted arc high on forehead in 01/13, no distinct break discernible at 2 m. Pupils travel together 13, eye closure complete 06/12 and 14. Low dark by day with angular wrist at cuff in 08, 09 retains pin, containers and folds. 11 similar pose, kit and colours at all levels. No 07 pairs to test.


## D17 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 08, 09, 10, 11, 12, 13, 14.

07-1 visible light step across forehead and upper cheeks as the face recedes, from brown to pale grey-tan while the hands stay brown. Beard and moustache also look thinner. 11 shows much less of a colour change at fixed distance, all large pieces persist. Cannot check 07-2. Low 08/14 loses most of left drooping moustache tip relative to 01/02, long arc remains only at right. At 09 the tips are too small to separate. Otherwise good ritual pose among cushions, shoes down 03, bell hangs from cord between fingers 04/05, tarnished bell and crown catch sharp highlights against matte sleeves. Freckled cheeks take warm side light, dark moustache versus grey hair. Coordinated 13 and closed lids 06/12/14. 10 back in very deep shade limits detail.


## D18 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04 thin broken diagonal line across left side of bare throat toward centre, faint angular colour boundary extends across upper chest. Also see 06 and much clearer in 01/02. 10 basket rope ends in a knot just above rim at right, with a gap to the loop below. Attachment unclear. Market carrier leans well back with knees bent, feet over paving joints 03/10. One hand on rope, other supports papers. Stitching, worn apron and hat ridges distinct. Bright cheek and nose gloss in 05, much cooler in 04, short dark uneven moustache, squared sideburns. Lids show thin pale edge in 12, read closed 06/14. Gaze follows turns together with strong up reflections. Low 09 darker noon, retains gear. Both 07 side views hold outline and kit. Basket weave coarsens at far 11.


## D19 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03/10 wide stance at edge of stones and dirt. Patched apron, leather tool case, scissors and brush grip support lantern trade. 04/05 fingers close on handle, taut frame around pleated red shade with regular triangular spaces at side and straight hanging tassel. Unlit even at night. Sharp glints on rims, softer on grey hair. 01/13 abrupt blocks at front hairline and hard brow and cheek shadows, move with turn. Forehead bright at noon yet wrinkles and cheek colour visible 04, warmer eye glints 05, gaze moves together and lids shut 06/12/14. Low 08 thinner beard, dark speck beside nose, 09 still reads with all large kit. 11 softens lantern ribs and fine beard ends. Stable profile and gesture at both natural switches.


## D20 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03/10 firm sandal contact, open hands and rope over shoulder by nets and sails. Very distinct dry straw ends, twisted rope, soft tunic folds and smoother belt tool. 04/05 dark hair under brim, chin strap just clear of right jaw, deep shade by day but cheeks and smile stay readable, warm band of light up to brows at night. 01/13 faceted exposed hair near left temple, gaze coordinated, lids close 06/12 and Low 14. 08/14 diagonal patch over nose and angular brow, not distinct on 09 where full kit remains. 11 keeps rope coil and straw silhouette, finest fringe merges at distance, no obvious switch pop in either 07 pair. 10 faces towards two other workers by a blank wall, no clear hand interaction to assess.


## D21 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

03/10 inclined toward offered bloom and counterbalanced by tall basket braced against hip and under other arm. Shoes at grass edge, elbow angular but joined. 04/05 stem meets index and thumb, fingers open, basket weave and tie clear against smooth pleats. Braid takes separate highlights, narrow pale part high up. Small light patches on forehead, left cheek and nose change with head angle and disappear into warm even light at night, cheeks retain depth. 13 eyes move together, 06/12/14 close. Low 08 slight black nick on scarf, angular brows and extra shade on cheek, 09 trade, clothing and hair present. 11 far basket rim and braid rougher, no abrupt change at either 07 transition.


## D22 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 08, 09, 10, 11, 12, 13, 14.

04/06 distinct light band ending at the darker hand on the chopstick wrist, vertical across the arm just outside the cuff. Much less clear at night 05 with dark shading. Portraits 01/13 angular patch boundaries by left jaw and sideburn. Warm skin, eye glints, creases and grey moustache and beard take stronger light at night. Both eyes travel together and close 06/12/14. Broad solid stance at food counter, fingers over two sticks and other hand on strap, stitched padding separate from towel, 10 stacked carriers lashed onto frame. White streaks through grey nape. Low beard thins, 09 outfit and sticks remain. 11 stitching fades, slight hem change, no natural 07 pairs available.


## D23 - FAIL

Inspected 01, 02, 03, 04, 05, 06, 07-1, 07-2, 08, 09, 10, 11, 12, 13, 14.

04 outer edge of raised elbow on left juts out into a blunt, faceted wedge with a sharp corner above the bend. Same distorted silhouette 05/06. Rope gripped higher and wooden ladle loosely held low at right. Barrel secured at back with metal bands separate from worn vest and faded cloth. 03/10 sandals straddle joins between slabs, slight toe overhang. Warm cheeks, dark hair knot still catches light, heavy orbital and throat shadows deepen at night. 13 gaze consistent, lids close 06/12/14. Low 08 night nearly black below nose and brows, still recognizable at 09 with kit retained. 11 slight thinning in folds and rope ends, no obvious jump in either 07 pair.


## D24 - PASS

Inspected 01, 02, 03, 04, 05, 06, 07-1, 08, 09, 10, 11, 12, 13, 14.

03/10 upright tea service where boards meet stone. Close heels, right toe overlaps threshold, weak contact shadow especially at night 09, but no clear space under the visible shoe in profile 07-1 or reverse. 04/05 both thumbs over level tray lip, cup and decorated pot seated, glaze and fine lacquer rim gleam against stitched matte sleeves. Modest colour and soft depth in cheeks, bright warm face at night with smile folds, changing highlights on pinned bun. Eyes turn together 13 and close 06/12/14. Low 08/14 angular light patch on right half of lower lip and dark nostril edge, not distinct 09 with full tea service. Profile steady first switch, pot decoration weakens far 11, second switch absent.
