# Hua Yan, playable rig

These tools turn the approved [Hua Yan study](../../../../ArtSource/Characters/Shuangjin/README.md#hua-yan) into the playable hero. The study and its textures are pinned and only read. Her outfit, jewellery and ornaments stay exactly as approved: `costume_proof.py` fails on any other difference.

Run from the repository root with Python 3.12, NumPy, SciPy and Pillow. Blender and Unreal start through the shared queue. `.env.local` names both programs. A clean checkout needs nothing else: the scripts create their working folder `Saved/HeroTeam/character/work`, which git ignores. Each step reads what the ones above it wrote, and says so if that is missing.

```powershell
$dcc = "tools/shuangjin/common/dcc.py"; $hero = "tools/dcc/hero/character"
# 1 Read the study, then weights and shading data (no Unreal needed)
python $dcc blender "$hero/read_source.py"
python -B "$hero/hair_weights.py"
python -B "$hero/sandal_weights.py" --report
python -B "$hero/hip_weights.py"
python -B "$hero/shading_data.py"
# 2 Rig, FBX files and the added mask
python $dcc blender "$hero/build_rig.py"
python -B "$hero/worn_mask.py"
# 3 Into Unreal
python -B tools/ue_import/import_hero_character.py physics,textures,mask,materials
# 4 Proof, then check what was saved
python -B tools/ue_import/import_hero_character.py export
python $dcc blender "$hero/costume_proof.py"
python -B tools/ue_import/import_hero_character.py verify
# 5 Tests and pictures
python -B tools/ue_import/test_import_hero_character.py
python -B "$hero/test_proof_rules.py"
python -B "$hero/look.py"
```

**Only checking?** The assets are in the repository, so step 5 works at once. For a new proof run step 1, then step 4.

**Every import or change in Unreal needs a new proof.** Run `import_hero_character.py export`, `costume_proof.py`, then `verify`. `verify` accepts only the very files the proof read. After a wanted change in `ue_materials.py`, run the proof once with `accept-materials` and read the diff of the record. It never accepts the two local repairs.

**Rebuilding the weights only.** After steps 1 and 2, use `python -B tools/ue_import/import_hero_character.py mesh,physics,materials --new-mesh`. Retain the original skeleton, collision files and materials if the importer resaves them. Check that their bytes match the originals before step 4, then run `python -B tools/ue_import/import_hero_animations.py verify` on the reopened mesh.

**Mesh and skeleton are tied to the clips.** The importer keeps the saved mesh unless you pass `--new-mesh`, and refuses joint axes that differ from [joint_axes.json](../../../../Staging/Characters/HuaYan/joint_axes.json). Import mesh and clips with Convert Scene, Convert Scene Unit and Force Front XAxis on. Clips also need Import Rotation yaw -90. If one side lacks the third switch, every limb is torn although all joint positions agree. After a change to the capsule list, run `import_hero_character.py physics --new-collision`.

| File | What it does |
|---|---|
| `regions.py` | Sorts the fused body surface into skin, eye, hair and worn pieces. Hair is found by hue, because the delivered mask's blue channel marks metal. Run alone it writes [loose_hair.json](../../../../ArtSource/Characters/HuaYanHero/loose_hair.json), the only vertices that may take hair weights |
| `hair_weights.py` | Lays seven chains of loose hair (40 joints) and blends them in with distance from where the hair joins the neck and back |
| `sandal_weights.py` | Gives heel, sole and straps to the foot. The owner allowed this weight change on 26 December 2026 |
| `hip_weights.py` | Shares existing pelvis, thigh and first thigh twist weights across the hip fold. The [owner-approved](../../../../docs/decisions.md#playable-hero) brush touches 6,406 vertices on the body section between 66 and 98 cm. `proof_rules.py` checks the exact edit and the entire prior skin independently |
| `shading_data.py` | Reads the strand direction from the painted hair and splits eyes, hair and fine strands into their own sections |
| `build_rig.py` | Saves the editable rig, then exports the skeletal and collision FBX files. No file keeps a local path |
| `clean_blend.py` | Cuts the folders of a computer out of a `.blend` file and changes nothing else. Used by `build_rig.py` |
| `costume_proof.py` | Holds the rig, the staged FBX, the mesh saved in the game and its 13 textures against the pinned study, lists the added mask apart, holds the 14 materials against [their record](../../../../ArtSource/Characters/HuaYanHero/hero_materials.json) and writes the [report](../../../../ArtSource/Characters/HuaYanHero/costume_proof.json). `verify` fails when the assets on disk are not the ones it read |
| `proof_rules.py` | What may differ and by how much. Includes seventeen wrong copies the proof must refuse |
| `read_game_asset.py` | Reads mesh, vertex colours, weights, textures and materials out of the saved Unreal assets. Changes nothing |
| `limb_girth.py` | Skins her with what Unreal plays and compares limb girth with the rest pose. Part of the importer's `verify` |
| `worn_mask.py` | Draws the one added texture, `T_HuaYan_Worn_MSK`: red for worn parts the approved mask calls skin, green for ornaments that lie in the hair section. There the materials keep the approved roughness, metal and highlight. The outlines drawn by eye are in [worn_outline.json](../../../../ArtSource/Characters/HuaYanHero/worn_outline.json) |
| `ue_materials.py` | Builds the Substrate materials for the [importer](../../../ue_import/import_hero_character.py) |
| `look.py` | Photographs her in Unreal: four kinds of light, test poses, real clips, the Low preset (`--low`) and city streets (`--city`) |

The mesh faces +X in Unreal. `HeroOpacity` on every material fades her from 1 (solid) to 0 while her shadow stays whole. Relief and painted cavities use the approved material's strengths, 0.65 and 0.66. Two local repairs, `fleck` and `crease`, are kept in `ue_materials.py` but switched off: only the owner can allow a spot to be drawn differently from the approved maps.
