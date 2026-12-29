# Shuangjin NPCs · 29 December 2026

This is a study of the 24 non-playable residents. The [28 December handoff](HANDOFF.md) identified the largest remaining problems in motion, silhouette and contact. This pass concentrates on twelve of them. The playable hero, both Hua Yan studies, maps and game content are unchanged.

## Comparisons

[ART-RULE-005](../../../docs/decisions.md#art-sourcing-rules) keeps the [pinned cast](../Shuangjin/README.md) at `98285c04b` and the [raised floor](../../../docs/character-model-standard.md#raised-floor) in force. Preserve the faces, jobs and supported loads. Count the entire visible area of a leg through the cloth, including any opening marked as a slit. No new exception was applied.

**Before** in the paired images means the packed R2 delivery at `714b5ce28`. Both sides use the isolated Unreal lab, the same preset and camera recipe. Separate editor runs can shift the bounced light slightly. Compare shape, grip and placement across a pair. The native PNGs were read before preparing these smaller sheets.

The [published reference frames](../../../docs/character-baseline.md#target-frames) of *Phantom Blade Zero* (PBZ) set the target for finish. Compare gameplay with f01, f02, f04 or f10, the fall of rear hair with b01 and guard dress with d01 and d02 where comparable. The lighting, framing and hairstyles differ. A cinematic such as a07 can guide the work but cannot stand in for gameplay. No external frame is included in this delivery.

| Matched Unreal views | What to look for |
|---|---|
| [Carried tools](previews/carry.webp) | The gap between the shipwright's adze and thigh, and the carrier's elbow behind the wrist in profile |
| [At work](previews/work.webp) | The open mouth below the raised lid, the fish seller's folded cloth and the ends of the cook's sling |
| [Oilcloth detail](previews/apron.webp) | The black triangle in the centre of the apron. Here the left side is the intermediate grip trial, before the apron adjustment. |
| [Hands and sleeves](previews/hands.webp) | The edge of the host's cuff beneath the tray and the attendant's fingers behind the bell cord |
| [Leg wraps](previews/wraps.webp) | The instructor's right trouser cuff and the mender's left shin |
| [Staff and polearm](previews/poles.webp) | The lower ends of both shafts as the foot lifts |
| [Pleats](previews/drape.webp) | The fall of the weaver's rear hem in the second and fifth steps |
| [Weaver's profile](previews/profile.webp) | The shadow beneath the ear and how far the comb projects from the bun |
| [Florist](previews/florist.webp) | The jaw beneath the hair, the peonies and the folds drawn towards the basket |
| [Belt](previews/tassel.webp) | The watchman's two red cords seated between the overlapping plates |
| [Detail levels](previews/levels.webp) | The three columns force full, middle and far detail on the revised models. The rows show 24 at 5 m and 06 and 22 at 8 m. |
| [Host at 8 m](previews/host8.webp) | Compare the tray, elbows and hem across the three forced levels at the far switch. |

Seven unchanged [export reports](checks/) retain their original `Saved/ShuangjinR2/rig/try` paths. The [resident audit](../../../tools/dcc/shuangjin_r2/audit_r2.py) matches the last directory and filename within each resident and verifies the SHA-256 of the delivered bytes. The twelve new reports use delivery paths.

## What changed

| Resident | Evidence from the packed model and motion samples | Limits to keep in view |
|---|---|---|
| 03 · Shipwright | The adze looked as if it touched the thigh. The nearest tested gap was 10.3 mm. Moving the carrying arm out brings that to 36.0 mm. The fraction of stretched surface at the peak of Raise fell from 0.381% to 0.260%. | Check the dark apron edge and undershirt seam in profile. |
| 05 · Tea factor | Refitted the loop, peg, double wrap and sling. The cord's lean in profile fell from 32.7° to 5.0°. The hanging tin clears the skirt by at least 9.27 mm in six steps. Opened the held caddy beneath its lifted lid and eased a fold at the left elbow. | The pattern still cuts across the side seam. The sleeve folds more in the artificial elbow and crouch tests. |
| 06 · Fish seller | Mended the break in the weave and drew the folds towards the creel strap. Recut the five layers of the folded handcloth and curled nine finger joints around them. | The inside of the right cuff remains dark. The grip loses contact at the far level. |
| 08 · Dumpling cook | Released the pinched apron corner and curled the two ends of the sling separately. | The apron still moves as a broad panel. The beard ends in distinct grey tufts. |
| 13 · Teahouse host | Reshaped the two borders of the left cuff. In stance and walk the intersecting triangle pairs fell from 192 within the outer cuff, 13 within the inner, 170 between them and 14 at the outer cuff and skin to zero in each test. Both thumbs keep contact with the tray. | The LOD2 outline error at rest rose from 3.03 to 6.98 mm against a 7.2 mm limit. The tray and elbow silhouettes hold in the 8 m stills. A dark recess remains beneath the tray. At step 4 the oblique torso test saw six cut edges instead of four. The hand view saw none. The inner cuff still has 67 hidden skin contacts. Raise frame 38 still has 46 inner and 94 between-cuff crossings. |
| 15 · Martial instructor | The staff went 42–63 mm below the ground in Walk. It now clears by 26–42 mm. Fitted a hemp binding over the grey stains. Lengthening the right trouser leg by 14 mm and tapering it 4.5% changed a 4 mm gap at the gaiter to at least 10 mm of overlap. | A small red fleck behind the pin, a crease near the thigh and separate subpixel openings along the calf outline remain. |
| 18 · Weaver | Adjusted the crossed jacket, cuffs and sash. A reader caught a shelf in the skirt when the calf lifted, even after the leg test passed. The rear pleats and their sewn band now take less motion from the calf. A 160 mm strip drops 121, 119 and 136 mm in steps 2, 5 and 6, up from 52, 39 and 66 mm. | In a deep crouch the folded share rises from 0.549% to 0.717%. The layers still touch internally. |
| 19 · Pot mender | The tool case now leans 20.4° and 19.6° in steps 3 and 4, down from 23° and 22°. No apron crossings in 136 samples. Moved 301 triangles of the lower left wrap onto the woven part of its own texture. Of 78,098 samples, 52,720 had picked up skin colour. None do now. | The case still swings. A bright rounded mark remains on the apron. |
| 20 · Water carrier | The first repair cleared the shirt but two readers returned the arm at 90°. The elbow projected ahead of the wrist. Lowering it 84 mm and moving it 179 mm back puts the wrist 82–193 mm ahead throughout Walk. The hand clears the clothes by at least 15.37 mm. | Check the left sleeve from the side, the lower sash and the nape. The right rope grip was unchanged. |
| 21 · Offering florist | Smoothed the left jaw at rest and in all 51 expression shapes. The change of direction on the front outline fell from 14.53° to 3.02°. Two readers singled out the folded-looking flowers. Rounding the six peonies reduced the sharpest turn of the held flower's outer rim from 56° to 39°. The madder jacket now pulls towards the basket hip. | The temple line, petal edges in profile and blunt braid tips remain visible in tight crops. |
| 22 · Temple attendant | The left hand gathers the right sleeve behind the bell cord. Thumb, index and middle finger had hovered 79–91 mm away. All three now stay within 0.504 mm in stance and six steps. | The wrist intersects its own cuff internally. The older sleeve-band overlap in Raise frames 18–59 remains. |
| 24 · Headland watchman | The polearm went 28–50 mm below the ground in Walk. It now clears by 22–38 mm. The acting clip kept its facial curves. After a return for the red tassels, the cords now enter the bindings and share their weights. Both joins held in 600 samples at all three levels. | The thigh plates still cross internally in step 1. Check the left arm guard and under-skirt corners. |

**Hands.** Two of the first three readers returned 05 for the sleeve and one for the closed top beneath a raised lid. The new opening measures 51.6 mm across with a rolled brass lip and a 72 mm deep lacquer interior. All 239 sampled poses cleared the vessel. At LOD1 all 598 triangles survive. In diagnostics of the left sleeve, pixels with opposed surface and shading normals fell from 1,867 to zero at 60° and from 1,299 to zero at 90° in the first step. Three isolated samples remain outside the original notch at 2 m.

All three first readers saw fingers cutting through 06's cloth. At full detail and LOD1 all five digits now meet the 0.8 mm contact limit with no intersections in stance and six steps. The relative grip changes by less than 0.001 mm across 232 animation frames. At LOD2 the thumb penetrates by 0.47 mm and the middle finger has a 2.02 mm surface gap. The far grip still needs work.

The next readers all took the folded cloth for papers. One also returned 06 for a fleck on the oilcloth. A corner of the left smock showed through at the same place in the waist and 2 m views. Moving 22 apron vertices by at most 1.61 mm gave the outer surface at least 0.79 mm clearance over that corner across ten poses. The inner layers still overlap.

**Ground contact.** In the 825 packed frames of 15 and 24, the butt stays within 0.17 mm of the floor when planted and lifts during Walk. The supporting hand follows the tool through breathing and recognition. The worst tested supporting digit gap stays below 0.64 mm. The [export checks](checks/) compare the animation files back to the packed actions.

**Cloth.** On 05, 06, 08, 18 and 21 the dye changes preserve local variations in the original weave. Small gathers and marks follow the work each person does. On five skirts the hem and the distribution of existing skin weights now follow the stride. Both the body and the layers underneath remain in the visibility test.

| Resident | Worst stance or walk, mm² before → revised | Worst long stride, mm² before → revised |
|---|---:|---:|
| 05 | 0 → 0 | 2,563 → 0 |
| 06 | 230 → 0 | 4,426 → 0 |
| 18 | 38 → 0 | 5,634 → 0 |
| 22 | 0 → 0 | 3,170 → 0 |
| 24 | 144 → 4 | 2,972 → 0 |

The [visibility report](seen.json) records the worst direction for each build. The 300 mm² limit applies to stance and walk. No game clip uses the long stride. That exercise trades some stretch for coverage. In the right stride, 18 rises from 0.050% to 0.199%, 22 from 0.343% to 0.378% and 24 from 0.618% to 0.668%, near the 0.7% limit. In the left stride 18 falls from 0.580% to 0.289%. A zero leg measurement says nothing about clashes between layers of cloth.

**Hair.** The revised cards keep the fitted roots. Their ends turn and gather in smaller groups, with variation along the fibres. Reduced levels take their shape, shading and UVs from the edited cards, so thinning the hair cannot bring back a discarded lock. Across 39,521 cards on the 24 residents, the largest root offsets are 0.924 mm outside the scalp and 0.940 mm inside it. Individual clumps and abrupt ends remain easier to see against a bright sky than on the PBZ references.

**Weaver's profile.** Two readers called out a stepped dark patch under the left ear. It crossed a continuous surface. The abrupt change came from the colour and occlusion painted into the body maps. Softening that boundary changed 8,810 colour texels and 9,141 ORM texels in the two 4,096 × 4,096 maps. The largest sampled step in the red channel dropped from 65 to 9 levels. The face maps and expression shapes are unchanged. One reader also questioned the comb. Eleven of its thirteen teeth had missed the bun. Moving the comb as a single piece seated all thirteen tips 6–24 mm inside the bun and left the pins clear.

**Stress poses and detail levels.** The artificial overhead pose still stretches 0.275% to 2.249% of the surface on the twelve revised models, with the highest value on 06. Across all 24 the highest is 2.712% on 16. The largest measured outline change on reimport was 2.52 mm on 15 at LOD1 and 7.08 mm on 22 at LOD2. The limits are 3 mm and 7.2 mm respectively. Unreal's MikkTSpace tangent builder reported zero-length normals during some imports, including on unchanged residents. Inspect the affected surfaces under moving light before integration.

The lab switches to LOD1 at 5 m and LOD2 at 8 m. The separate `lod` records force each level in shade at 3, 5, 8, 12, 18, 26 and 38 m. The watchman's far armour loses definition between the plates when forced at 5 m. The fish seller's hand contact cannot be judged at 8 m. These stills leave the approach in motion to be checked in the game.

## Independent readings

Each reader saw aliases and candidate views first and recorded an unaided reading before seeing controls and measurements. Each set included the six steps from three directions, turns at 6 m, the 2 m details and the shoulder camera. The comparison views for the earlier build vary by resident. The original captures for 05, 06 and 08 include four lights but lack the same walk series. For the other nine there are matched walk phases and shade details, with fewer lighting comparisons.

The letters in each cell give the three independent judgments against the closest PBZ frame, in reader order within that row. **L** means level, **B** behind and **W** well behind. Head-height matching was approximate. The ratings describe the final builds. A study reading is separate from production approval. A PBZ gap on an ordinary resident remains recorded even when the working pose and construction pass this round. The watchman also needs the featured comparison.

| Resident | Face | Hair | Dress | Hands | Reading at conversation distance |
|---|---|---|---|---|---|
| 03 · Shipwright | LLL | BBB | BBB | BBB | All three accepted the tool carry. |
| 05 · Tea factor | BBB | BBB | BBB | BLB | All three accepted the open caddy and revised sleeve. Inspect the cuff edge and stretched medallions up close. |
| 06 · Fish seller | BBL | WBB | BBB | BBB | All three accepted the revised grip and apron. The cloth still reads like paper and the hat obscures part of the hair. |
| 08 · Cook | LLL | BBB | BBB | LBB | All three accepted the utensils, sling and working pose. |
| 13 · Host | BBB | BBB | BBB | LBB | All three accepted the tray and cuff. The lower skirt still looks stiff. |
| 15 · Instructor | LBB | BBB | BBB | BBB | All three accepted the staff and gaiter. The grip looks evenly spaced and the coat still flares. |
| 18 · Weaver | BBB | BBB | BBB | BBL | All three accepted the comb, profile and revised pleats. The knee folds still move together. |
| 19 · Mender | LLL | BBB | BBB | BLL | All three accepted the work pose and wrap. The apron projects stiffly on the forward step. |
| 20 · Carrier | BBB | BBB | BBB | BBB | All three accepted the revised carry. The hands still look glossy. |
| 21 · Florist | BBB | BBB | BBB | BBB | All three accepted the flowers and basket carry. The petal rims and braids still look regular. |
| 22 · Attendant | LBL | BBB | BWW | BBB | All three accepted the gathered sleeve. The robe still reads as stiff and plain. |
| 24 · Watchman | BLB | BBB | BBB | BBB | All three accepted the stance and the grip, including the high index finger. Beard edges and the threading of the belt ring fall short of the featured control. |

## How to verify

1. Use the [packed-source rebuild](../../../tools/dcc/shuangjin_r2/README.md#rebuild-a-refined-resident) with Blender 5.2.5 LTS. Run the native, clip and three detail-level reimports. Keep the posed geometry in the build's `art/seen` folder under `Saved/ShuangjinR2`. Its digest ties the visibility report to that run.
2. Match the [head](head.json), [hair](hair.json) and [Khronos](khronos.json) rows to the GLB hashes in [checks](checks/). Run `python -B tools/dcc/shuangjin_r2/check_record.py ArtSource/Characters/ShuangjinR2 Saved/ShuangjinR2` for the joined resident report. This checks the recorded measurements. Independently hash the delivered files when checking a copy.
3. Use the [Unreal lab](../../../tools/dcc/shuangjin_r2/engine/README.md#run-it) to reopen all three detail levels and the delivered clips. The largest sampled joint error across the 24 residents was 0.044 mm on 17, within 1 mm. Repeat `turn steps` in shade, then `look close` and `hair shoulder` in all lights. The [lab record](lab.json) lists the files tested, joint errors, cameras and PNG hashes. The images come from Unreal 5.8.4 at Epic with fixed lighting. The 86 views per revised resident include 12 turns, all 18 Walk views, both sleeves, waist, collar, face, hair, hands and the 75° shoulder camera at 2 m and 6 m.

Two builds of the twelve packed models matched across 17,092 arrays, including vertices, skin weights, expression shapes, UVs, dye, stance and animation keys. The `repeat` rows give the counts and digest per person. The [facial fit check](../../../tools/dcc/shuangjin_r2/README.md#check-the-face-on-the-exported-model) at 0.15 mm pitch returned the same mouth and blink measurements from all three angles as before on all 24 residents. The small exposures recorded in [the face study](FACES.md) remain. Use the [resident audit](../../../tools/dcc/shuangjin_r2/README.md#verify-the-delivered-residents) to compare the delivery against both its manifest and the imported mesh and clip hashes.

## Remaining approvals

The [owner questions](HANDOFF.md#questions-for-the-owner) about omitted details, extra joints, the custom hair material and close-view faults remain open. Preserve the [historical baseline](../../../docs/character-baseline.md) and the [playable lock](../../../docs/decisions.md#playable-hero). Before integration, repeat the required views in the city's lighting, inspect the motions at speed, and complete [production review](../../../docs/character-model-standard.md#production-review) and packaged play evidence. There is no approved PBZ motion comparison.
