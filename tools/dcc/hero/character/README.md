# Hua Yan, playable rig

These tools turn the approved [Hua Yan study](../../../../ArtSource/Characters/Shuangjin/README.md#hua-yan) into the playable hero. The study and its textures are pinned and only read. Her outfit, jewellery and ornaments stay exactly as approved: `costume_proof.py` fails on any other difference.

Run from the repository root with Python 3.12, NumPy, SciPy and Pillow. Blender and Unreal start through the shared queue.

```powershell
$dcc = "tools/shuangjin/common/dcc.py"; $hero = "tools/dcc/hero/character"
python $dcc blender "$hero/read_source.py"
python -B "$hero/hair_weights.py"
python -B "$hero/sandal_weights.py" --report
python -B "$hero/shading_data.py"
python $dcc blender "$hero/build_rig.py"
python $dcc blender "$hero/costume_proof.py"
python -B tools/ue_import/import_hero_character.py
python -B "$hero/look.py"
python -B tools/ue_import/test_import_hero_character.py
```

| File | What it does |
|---|---|
| `regions.py` | Sorts the fused body surface into skin, eye, hair and worn pieces. Hair is found by hue, because the delivered mask's blue channel marks metal |
| `hair_weights.py` | Lays seven chains of loose hair (40 joints) and blends them in with distance from where the hair joins the neck and back |
| `sandal_weights.py` | Gives heel, sole and straps to the foot. The owner allowed this weight change on 26 December 2026 |
| `shading_data.py` | Reads the strand direction from the painted hair and splits eyes, hair and fine strands into their own sections |
| `build_rig.py` | Saves the editable rig, then exports the skeletal and collision FBX files |
| `costume_proof.py` | Compares rig and export with the pinned study and writes the [report](../../../../ArtSource/Characters/HuaYanHero/costume_proof.json) |
| `ue_materials.py` | Builds the Substrate materials for the [importer](../../../ue_import/import_hero_character.py) |
| `look.py` | Photographs her in Unreal at noon, in shade, in rain and by lamplight, at rest and in test poses |

The mesh faces +X in Unreal. `HeroOpacity` on every material fades her from 1 (solid) to 0 while her shadow stays whole.
