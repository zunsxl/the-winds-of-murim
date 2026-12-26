# Shuangjin residents and Hua Yan

[Open the offline gallery](index.html) · [Open all six Blender scenes](Shuangjin.blend) · [View the exports](../../../Staging/Characters/Shuangjin/)

The gallery works offline. Choose **Hair** or press **H** in a profile for 1440 × 1440 views of the front three-quarter angle, side and back. At Fit, use ← and → to change angles. Press **V** to switch between the previous and current hair at the same angle, magnification and pan. Press **1** to check individual strands at native resolution.

The face comparisons use a separate set of earlier images. Select **Face** and open a resident, or press **F** in a profile, for a 1600 × 1600 close-up of the model. **V** switches between the previous local study and the current version while preserving magnification and pan. Both use the same camera, lighting, exposure and render settings. For a pixel-level comparison, press **1** for native size, drag or use the arrow keys to pan, then press **0** to fit.

Use **Portrait** to compare the residents’ faces at their original framing. Select **Hua Yan** for a close-up of the Peach Vale hero, then switch between **Original** and **Refined**. Both Blender portraits use the same pose, camera, lights and exposure. Choose **Unreal** to see the refined mesh in its original bind pose under the engine lights.

- Select a person, then drag the figure or press ← and → to rotate in 30° increments. Press Z or choose **2×** to magnify a view and drag to pan. At Fit, use ↑ and ↓ to change residents.
- In an individual resident’s portrait, choose **Unreal** for a straight-on view of the imported high-detail skeletal mesh. The **Blender** view gives a slightly turned portrait under the studio lights. Use ↑ and ↓ to compare different residents without changing the selected renderer.
- Choose **Group** to compare all four residents in a district. Switch between Blender and three Unreal detail levels to inspect silhouettes, material response and the readability of tools and straps. The Unreal camera stays fixed across detail levels.

[Lineup](previews/lineup.png) · [Portraits](previews/portraits.png) · [Equipment](previews/equipment.png)

## Casting and art direction

These are adult residents of the trading port described in the [Shuangjin city brief](../../../docs/atlas/cities/shuangjin/README.md). The [character art direction](../../../docs/art-direction.md#8-people-characters-and-faction-identity) calls for eye-level inspection from 2 to 6 metres. The full figures share a 6 m camera and a 1.57 m eye height. Portraits use a 2 m camera. District shots place all four residents on the same floor at their actual standing heights.

| District | Residents, left to right | Details to compare |
| --- | --- | --- |
| [D1 · Twin-Ford Wharves](previews/D1.webp) | Freight porter, lighter pilot, shipwright, den runner | Battened tea chest, tarred line, capped adze, sealed dispatch |
| [D2 · Canal Market](previews/D2.webp) | Tea factor, fish seller, skein dyer, dumpling cook | Caddies, woven creel, hanging hanks, bamboo steamers |
| [D3 · Guild and Customs](previews/D3.webp) | Scales inspector, customs scribe, Yamen constable, guild broker | Steelyard, brush case, warrant and dao, counting frame |
| [D4 · Lantern Street](previews/D4.webp) | Teahouse host, lantern maker, martial instructor, caravan escort | Porcelain teapot, paper lantern, wrapped staff, traveling jian |
| [D5 · Residential terraces](previews/D5.webp) | Orchard grower, loom keeper, pot mender, water carrier | Persimmon hamper, shuttle, stapled celadon, staved barrel |
| [D6 · Harbor headland](previews/D6.webp) | Offering florist, shrine attendant, signal keeper, headland watchman | Peonies, ritual bell, furled signals, cased glaive |

The wharf crews wear weathered short layers, rolled sleeves, hemp and faded indigo. Brocade and formal headwear help distinguish the guild and customs staff at a distance. The constable and watchman share a paired-wave warrant, slate layers and iron fittings. Differences in headdress, blade and armor weight distinguish them when they turn.

## Hua Yan

[Editable study](HuaYan/SK_HuaYan_Shuangjin.blend) · [GLB](../../../Staging/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.glb) · [FBX](../../../Staging/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.fbx) · [Outfit comparison](HuaYan/verification.json) · [Unreal import](HuaYan/unreal.json)

Hua Yan travels through Shuangjin as a separate character. The study uses her existing [Peach Vale rig](../CHAR_PeachVale_HuaYan/rig/SK_HuaYan.blend) and approved outfit. Her sword and its fittings are absent. The project’s playable character, original textures and source files are untouched.

Hua Yan’s irises and liner use pigments sampled separately from each original Peach Vale eye. The revised eyes have round pupils, fine radial lines, a controlled reflection and a tear film fitted to the lid opening. The [comparison report](HuaYan/verification.json) checks the hue and saturation of each amber crescent, the dark liner, the highlight position and the mask on the cheek. The two sampled amber hues differ from the source by 0.44° and 0.12°. The shaded crescents are darker. The original and revised eye pixels differ. Repaired UVs around the jaw and temple keep hair and skin colors separate. A selective texture transfer smooths the steps in two locks of her bun. At high magnification, faint seams remain near the ears and beneath the pearl pins. A small angular shadow can also show beneath the lower lid.

The jawline beside the flower earring was reshaped to follow the cheek into the neck. The same patch has new skin color, surface normals and roughness. One folded triangle below the jaw now shares the neighbouring neck texture along its edge. The exported [jaw measurements](HuaYan/verification.json) include the corner position, texture coverage and largest angle to an adjacent triangle.

Her outfit is unchanged. The native comparison checks 46,959 vertices and 275,708 UV corners against the original at matched units, and the texture audit compares 5,185,867 protected texels on **each** of the four body maps. No outfit texel, UV or material slot differs. Skin weights were corrected at the elbows, knees and torso, and the knees have extra vertices, because the original weights tore the surface in motion. The same poses run on both versions, and only the original tears. Small areas of skin at the waist and back and the loose painted hair were also repaired. The new mask alpha controls specular intensity. All six jewelry and hair-card images match their project sources byte for byte.

Her swept fringe, side rolls and crown have 36 shaped locks and 188 finer strands. A tapered layer runs under the two pearl chains. The silhouette extends about 2 mm above the original 168 cm crown. Fine strands follow the head. The original long lengths retain the source rig.

The study has one full-detail mesh level. It uses ten [hero textures](../../../Staging/Characters/Shuangjin/HuaYan/Textures/) and the three shared Damask maps for the eyelashes and fine hair. The GLB embeds all thirteen maps. The FBX contains the original 89-joint bind pose in centimetres. After reimport into Blender, the largest measured difference from the editable mesh in the bind pose was 0.00153 mm for the GLB and 0.00030 mm for the FBX.

## Resident working files

- [Editable sources](rig/) contain one packed Blender 5.2 file per resident. The six scenes in [Shuangjin.blend](Shuangjin.blend) use relative links into this folder. Keep them together. The clothes, body and head share a continuous skinned surface. Tools and fine fibres are separate skinned objects.
- [GLB](../../../Staging/Characters/Shuangjin/GLB/) contains the full-detail posed figures with their rigs, weights and embedded PBR maps. Open one for a portable 3D review. The gallery uses renders of the editable models.
- [FBX](../../../Staging/Characters/Shuangjin/FBX/) contains the full-detail skeletal meshes in their individual bind poses. [LOD1](../../../Staging/Characters/Shuangjin/LOD1/) and [LOD2](../../../Staging/Characters/Shuangjin/LOD2/) hold the two matching reduced levels for each mesh. The far level drops the fine transparent hair cards.
- [Textures](../../../Staging/Characters/Shuangjin/Textures/) contains a folder per resident and shared materials at the top level. A resident's key matches the final component of their asset name. For example, `SK_SJ_01_Porter` uses the `Porter` folder.

Native files use metres, +Z up and −Y forward. Both feet meet the ground in the bind pose. Standing heights include headwear. Each rig has 89 joints, a single root, weights on all 16 twist joints and one to four influences per vertex. The hierarchy and joint axes are derived from the project's [Hua Yan armature](../CHAR_PeachVale_HuaYan/rig/SK_HuaYan.blend). Joint locations, arm angles and hand pivots are fitted to each resident. Use the rotations in [retarget.json](retarget.json) to bring every bind pose to the same A-pose before sharing animations.

The rigging was repaired on 26 December 2026. One leg no longer pulls the other, skirts and coats follow the stride, and belt props stay clear of the lap in a crouch. Raising the arms overhead still stretches the shoulders and sides of several garments, most of all on the constable, signal keeper, lantern maker and shipwright. The wide sleeves of the broker and shrine attendant spread as the arms move, and the capes of the pilot and signal keeper lift. These need cloth simulation or additional bones.

### Material setup

| Suffix | Import | Use |
| --- | --- | --- |
| `_D` | sRGB | Base color. Multiply the shared equipment maps by their linear vertex dye. |
| `_N` | Tangent-space normal | OpenGL +Y. Flip the green channel on import into Unreal. |
| `_ORM` | Linear masks | R for ambient occlusion, G for roughness, B for metallic. |
| `_MSK` | Linear masks | R for exposed skin, G for eye surface, B for hair. |
| `_DA` | sRGB color with linear alpha | Multiply by vertex dye. Use two-sided masked shading at 0.32. |

The resident meshes range from 90,158 to 105,234 triangles at full detail. LOD1 uses 35,012 to 47,710 triangles and LOD2 uses 11,680 to 14,446. These are inspection assets. The appropriate level and switching distance depend on the crowd size and target hardware.

The body uses a 2K or 4K base color and 2K supporting maps. The denser 2K facial charts retain the original island orientations. Their borders blend back into the surrounding skin. The four facial maps use the same channel conventions as the body. Five 512 px equipment sets carry the weave, grain and metal detail. A shared 2K map supplies fine strands on all 24 residents. Separate lanes describe wisps, swept locks, facial hair and the pilot’s rain cape. The opaque hair underneath has directional colour, normal and roughness detail.

The rigs carry 2,994 tapered hair strips in total. The longer locks and braids take weights from the adjacent surfaces where they cross the neck. The fine strands follow the skeleton without independent hair simulation. Some transitions between sculpted hair and fine strands remain visible at high magnification.

The face and neck use different skinning rules. In the high-detail rigs, 38,140 facial vertices follow the head joint fully. Weights fall off along the surface toward the neck so the shoulders cannot pull a cheek out of shape. The lids of the shipwright, cook, constable and headland watchman were unfolded where the surface cut into the iris. The face maps soften steep inherited normal changes around eyelids and lip edges before adding finer relief. The latest pass sharpens the edges of the irises and lower lids, separates individual brow hairs, and adds local texture to the skin, nostril rims and lips. **Face** compares these changes directly with the preceding hair study. Protected collar seams and tapered beard fibres improve the transition under the chin.

The Blender shader uses the skin mask for scattering and the eye mask for a clear coat. The portable GLBs express the surface response with standard metal/roughness channels. The local Unreal materials use the masks to vary specular response. Each renderer has its own lighting and tone mapping.

## Verification

| Evidence | What it covers |
| --- | --- |
| [Native and interchange checks](validation.json) | Packed textures, 72,300 preserved face triangles, rigid face weights, joints and weights, sole contact, hand clearance, eleven body poses with stretch and penetration limits, GLB and FBX round trips |
| [Facial detail comparisons](focus.json) | Eye, nose and lip regions in 25 matched pairs of 1600 px renders. These measurements flag changes in edge contrast for visual review. The left eyes of the den runner and Hua Yan, as viewed from the camera, changed in tone after the reflection repair. |
| [Hair checks](hair.json) | Bind-pose distances, strand roots, weights, surface normals and GLB hashes. The measurements exclude the pilot’s rain cape. |
| [Retarget pose](retarget.json) | Bone rotations from each bind pose to one shared A-pose, with the remaining wrist difference and stretch |
| [Reduced levels](levels.json) | Material sections, bounds, triangle counts, closed body surfaces and hand clearance |
| [Khronos checks](khronos.json) and [Hua Yan](HuaYan/khronos.json) | GLB format validation tied to the file hashes |
| [Unreal imports](unreal.json) and [poses](poses.json) | Saved and reopened skeletal meshes, sections, assigned materials, textures, joint locations and animation samples |
| [Engine views](previews/engine/captures.json) | Six district groups captured at three forced detail levels and 25 close-up portraits of the high-detail meshes |
| [File checksums](files.sha256) · [Local build guide](../../../tools/dcc/shuangjin_npc/README.md) | SHA-256 digests for the art and staging folders and steps to reproduce the checks |

The Unreal tests run in a separate local UE 5.8 project. The detailed close-ups in **Hair** and **Face** are Blender renders. The Unreal portraits are available under **Portrait**. These are character studies for visual review. The sampled poses do not exercise a complete movement set, facial animation, lip sync or cloth simulation. Before gameplay integration, evaluate the retargeted animations, garment motion, equipment collisions and performance in the intended scenes.

## Provenance and scope

The [source ledger](ledger.json) records the 24 selected Tripo Studio MCP generations, two superseded studies, prompts, task and export identifiers and SHA-256 digests of the downloads. The cook and florist use their second studies. All 24 replacements began as separate full-body generations. Only text descriptions were sent to Tripo. The discarded head set contributes no geometry or materials.

The [Tripo Studio credit schedule](https://github.com/Tripo-Developer/Tripo-Studio-MCP/blob/main/skills/tripo-studio-mcp/references/credit-rules.md) gives an estimated **1,500 credits** for the batch, including both replaced studies. Six standard texture jobs at 50 credits and twenty detailed texture jobs at 60 credits account for the full allowance. This is an estimate from the task options. Studio billing was not independently reconciled.

Hua Yan has a separate [study ledger](HuaYan/ledger.json). The same schedule estimates **10 of 200 credits** for one high-resolution texture upscale of her existing Tripo model. No new project files were uploaded. Only two hair regions use the result. The original facial atlas carried finer local detail.

The local [modeling tools](../../../tools/dcc/shuangjin_npc/) build trade equipment, straps, fastenings, hair cards and reed layers. They reconstruct the finger surfaces and joints, bake the materials and fit the skeleton and clothing weights. The face pass corrects local contours and lighting, traces the individual lid, brow and lip shapes, and adds fine normal detail in the new UV charts. All finishing runs locally on the selected sculpts. The face and hair revisions used only files already here and consumed no additional Tripo credits.

The owner confirmed the Tripo rights for these 24 residents and Hua Yan on 26 December 2026. Keep the source models private in Tripo Studio. New generations need their own confirmation before a public merge. The game project's content, maps and character assignments are unchanged.
