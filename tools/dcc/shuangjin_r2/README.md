# Shuangjin cast, second pass

> **Draft study outside the game.** See the [current delivery table](../../../ArtSource/Characters/ShuangjinR2/README.md) and [hand-off](../../../ArtSource/Characters/ShuangjinR2/HANDOFF.md). The settings of all 24 residents match their packed models.
>
> Hair roots must stay strictly below 1 mm on either side of the body. Check the entire visible area through clothing in stance and walk. Slit notes do not waive the 300 mm² limit. The [Unreal lab](engine/README.md) uses fixed study lighting.
>
> - **Not reproducible from here alone:** the bakes, hair solves and settled cloth live in `Saved/ShuangjinR2`. Several maps carry small paint repairs that are set in after the bake. A plain bake brings the old paint back, so run `setin_cure.py`, `setin_touch.py`, `setin_dye.py` and `setin_touch.py --edges --maps Saved/ShuangjinR2/maps` after it, in this order. For 21 and 22 also run `cast/<NN>/surface.py Saved/ShuangjinR2/surface/cured` between `setin_cure.py` and `setin_touch.py`. Without `--maps` the last step writes to `surface/cured`, which the build does not read. The places stand in each `surface.json`.
> - **Start from the delivered textures.** They are the maps the builds used. `keep_packed.py <NN> --copy` puts them into `Saved/ShuangjinR2/maps`. A new bake is needed only for new paint. On 06, 09, 18 and 20 a bake also moves paint that was reviewed, so run `keep_packed.py <NN>` as the last step there. It keeps the new bake only in the places it names. Leave 05 and 15 on their delivered maps.

Brings the 24 residents and Hua Yan up to the **current baseline** ([character model minimum](../../../docs/character-model-standard.md), including its [raised floor](../../../docs/character-model-standard.md#raised-floor) and every [known limit](../../../docs/character-model-standard.md#known-limits-of-the-reference) it says a new candidate must fix) and works toward the *Phantom Blade Zero* **target baseline** ([character baseline](../../../docs/character-baseline.md), which holds the [target frames](../../../docs/character-baseline.md#target-frames) and [order of work](../../../docs/character-baseline.md#order-of-work); see [target and current baselines](../../../docs/decisions.md#target-and-current-baselines)). [Dark wuxia](../../../docs/decisions.md#character-direction) sets the look.

The first pass in `ArtSource/Characters/Shuangjin`, `Staging/Characters/Shuangjin` and `tools/dcc/shuangjin_npc` is the **pinned current baseline** (read-only). **Read it, import from it and never write to it.** The private sculpt downloads and the `Saved/ShuangjinNPC` caches are gone, so this pass starts from the packed `.blend` files and the staged textures.

## Run it

Python 3.12 with NumPy, SciPy and Pillow, and Blender 5.2.5, the version of every final build of the 24 residents (another version settles the cloth differently). Hua Yan stays with 5.2.3. `render station` in `made_with` means a computer of the last builds, not one certain machine. `slot.py` keeps each computer within its limit of engine and DCC processes and serves the queue fairly. Start every Blender and Unreal job through it.

```powershell
$t = "tools/dcc/shuangjin_r2"
python -B "$t/bake.py" --ids 10 19 24
python -B "$t/slot.py" blender build.py -- --ids 24 --views portrait torso hair hand_r full --folder mytest
python -B "$t/slot.py" blender views.py -- --pinned --ids 24 --views portrait --folder before
python -B "$t/sheet.py" out.jpg --columns 2 before.png after.png
```

`--only` and `--skip` limit the stages. Give parallel tests their own `--folder` and `--scene`.

### Rebuild a refined resident

[refine.py](refine.py) starts from the delivered packed scene at `714b5ce28492c20b53a78ad7088b8b8febf46612`. Keep that commit accessible and fetch its LFS objects. The command checks the SHA-256 of the input rig and each retained clip against the Git pointers. It uses the current delivered textures except for the weaver's body colour and ORM maps. It recovers those two from the same commit before applying the correction below the ear. This route preserves the settled garments, hand repairs and painted maps. A fresh simulation of the earlier stages can give different folds.

With Git LFS, the pinned first-pass sources, the delivered textures, Node and `gltf-validator` installed, run from the repository root. Set `MURIM_BLENDER` to Blender 5.2.5. The example uses the watchman. See `RESIDENTS` for the supported numbers.

```powershell
$t = "tools/dcc/shuangjin_r2"
$i = 24
$out = "Saved/ShuangjinR2/refine/{0:D2}" -f $i
git lfs fetch origin 714b5ce28492c20b53a78ad7088b8b8febf46612 --include="ArtSource/Characters/ShuangjinR2/rig/**,Staging/Characters/ShuangjinR2/Clips/**,Staging/Characters/ShuangjinR2/Textures/Weaver/**"
python -B "$t/slot.py" blender "$t/hair_mesh.py" -- --ids $i
python -B "$t/hair_groom.py" --ids $i
$env:MURIM_ROLE = "render station"
python -B "$t/slot.py" blender "$t/refine.py" -- --id $i
python -B "$t/check_hair.py" --folder "$out/staging/GLB" --out "$out/art/hair.json"
python -B "$t/check_head.py" --folder "$out/staging/GLB" --out "$out/art/head.json"
python -B "$t/check_khronos.py" --art "$out/art" --stage "$out/staging"
python -B "$t/check_seen.py" "$out/art" --workers 3
python -B "$t/check_record.py" "$out/art"
python -B "$t/slot.py" blender "$t/check_rebuild.py" -- --id $i --build Saved/ShuangjinR2/refine
python -B "$t/assemble.py" $out --replace --dry
```

Stop on any failure. Inspect `$out/art/CHECKS.md` for missing or stale evidence. When reproducing this delivery, [check_rebuild.py](check_rebuild.py) compares the packed scene to the checked-in rig. For a new design, pass `--reference` with the directory of the approved trial's packed rigs. Compare the vertices, weights, UVs, dye, expression shapes, stance and animation keys after export on both sides. A round trip to centimetres during FBX export can change the last bit of a coordinate.

The inputs to the final build include the packed rig and the hair solve. Only the thinning priorities come from the solve. [finish_levels.py](finish_levels.py) takes each surviving card's geometry, dye, normals and UVs from the edited model. It refuses an ambiguous match.

The per-person `cast/NN/finish.py` hook handles fitted details and lists performances to replace in `CLIPS`. The staff and spear are specified in `pose.json`. Cloth colour, drape and weight repairs have separate settings. [finish_hair.py](finish_hair.py) works last, before export. The output under `Saved` includes a packed source, all clips, three FBX detail levels, GLB, reimport report and posed meshes. Review those same bytes in the [Unreal lab](engine/README.md), then run the assembly command without `--dry` for accepted builds. Refresh the separate head, hair, Khronos and visibility records with the matching rows.

#### Prepare the working build for Unreal

Use the same `$t`, `$out` and `$i` as above. Set `MURIM_UNREAL` to the editor command executable. The lab needs a numbered copy of the **exported** rig and reads working textures from a shared directory. Save any local paint edits first and let other lab runs finish. This step replaces differing copies in `Saved/ShuangjinR2/maps`, including the weaver's corrected colour and ORM maps when rebuilding 18. It verifies every copy before capture. The mesh levels and clips come directly from this build's staging directory.

```powershell
$scenes = "$out/scenes"
@'
import hashlib, shutil, sys
from pathlib import Path

build, scenes = map(Path, sys.argv[1:3])
number = int(sys.argv[3])
rig, = (build / "art/rig").glob(f"SK_SJ2_{number:02d}_*.blend")
textures = build / "staging/Textures"
maps = Path("Saved/ShuangjinR2/maps")
files = [(rig, scenes / f"{number:02d}.blend")]
files.extend((p, maps / p.relative_to(textures)) for p in textures.rglob("*") if p.is_file())
if len(files) == 1:
    raise SystemExit("No staged textures")
for source, target in files:
    target.parent.mkdir(parents=True, exist_ok=True)
    expected = hashlib.sha256(source.read_bytes()).digest()
    if not target.exists() or hashlib.sha256(target.read_bytes()).digest() != expected:
        shutil.copy2(source, target)
    if hashlib.sha256(target.read_bytes()).digest() != expected:
        raise SystemExit(f"Copy mismatch at {target}")
'@ | python -B - $out $scenes $i
if ($LASTEXITCODE) { throw "Lab preparation failed" }
python -B "$t/engine/capture.py" --source r2 --ids $i --scenes $scenes --stage "$out/staging" --sets look close --label "refine_$i"
```

Keep these input paths for the other [camera sets](engine/README.md). Check the imports and poses against the rebuilt files before accepting the views.

### Verify the delivered residents

Fetch the full second pass with LFS. From the repository root, run the following in PowerShell. The resident audit checks the package and the pinned first pass, and compares the reopened Unreal records to the delivered meshes, detail levels and clips. Resident numbers stop at 24 because Hua Yan has a separate review.

```powershell
$t = "tools/dcc/shuangjin_r2"
$residents = 1..24
python -B "$t/check_record.py" ArtSource/Characters/ShuangjinR2 Saved/ShuangjinR2
python -B "$t/audit_r2.py" --ids @residents
```

Read [the comparison notes](../../../ArtSource/Characters/ShuangjinR2/REFINEMENT.md) alongside the result. A technical pass leaves the visual decisions and owner questions open.

### Check the face on the exported model

```powershell
python -B "$t/check_face_fit.py" --ids 7 10 13 14 --pitch 0.15
python -B "$t/slot.py" blender face_views.py -- --ids 7 10 13 14 --folder faces
```

The first command casts rays through the final GLBs at rest and full blink. The second reopens packed rigs and writes matched views, camera data and hashes under `Saved/ShuangjinR2/review/faces`. Compare the performed pose against rest before changing a lid. Inspect the texture when a painted glint survives a closed blink. Review an open smile separately from closed-lip geometry.

Run the full `check.py` after changing a packed rig. Keep its posed geometry for `check_seen.py`. The visibility report carries the hash of those poses. `check_record.py` reports incomplete evidence when separate model, clip or visibility measurements are missing or stale.

## Order and owners

| Step | Module | Owner | Result |
|---|---|---|---|
| Maps | `face_maps.bake(p)` | Face | Face chart, plus head and neck skin in the body maps |
| Maps | `surface_maps.bake(p)` | Surface | Cloth, leather, metal, and hand, arm and foot skin in the body maps |
| Maps | `hair_maps.bake(p)` | Hair | The hair shell under the cards, on both charts |
| 1 | `face.apply(ctx)` | Face | Eyeballs, lids, lashes, mouth, corrected marks, face shapes |
| 2 | `strip.apply(ctx)` | Costume | Webbing, sliders and floating blocks removed |
| 3 | `hair.apply(ctx)` | Hair | Hair, brow and beard cards that replace the old strips |
| 4 | `costume.apply(ctx)` | Costume | New garments, armour, ties, hems and props |
| 5 | `surface.apply(ctx)` | Surface | Materials and the detail UV on every piece |
| 6 | `hands.apply(ctx)` | Rig | Wrist joins and finger shapes |
| 7 | `pose.apply(ctx)` | Rig | Stance, and props held in the hands |
| 8 | `rig.apply(ctx)` | Rig | Final weights and checks |
| After | `deliver.py`, `levels_r2.py`, `check.py` | Rig | Exports, detail levels and reports |
| After | `assemble.py` | Coordinator | Accepted builds in the two delivery folders. `--dry` only looks |
| After | `check_hair.py`, `check_head.py`, `check_khronos.py` | Coordinator | `hair.json`, `head.json` and `khronos.json` for the delivered files |
| After | `engine/` | Engine | Unreal lab, materials, light scenes, captures and the Unreal reports |
| Last | `audit_r2.py` | Coordinator | With `--list` the manifest, then the audit, which only reads |

`assemble.py BUILD [BUILD ...]` stops if a report says FAIL, a file is not the measured one, a person is in two builds, a shared map differs, or a file holds a personal path or name. `--private` adds names to look for, and `MURIM_BLENDER` names the Blender whose Python opens the `.blend` files. `check_khronos.py` needs Node and its package `gltf-validator`. `MURIM_GLTF_VALIDATOR` can name the folder of that package. The full order stands under [Rebuild and audit](#run-it).

The three map steps run in this order. Surface leaves head and hair texels as Face wrote them, and Hair paints last. Surface raises `D`, `N` and `ORM` to 4096 while `MSK` and `CLS` stay at 2048, so never assume one size for all maps. `bake.py` starts from the pinned maps every time: a run with `--only` drops the other artists' work, so finish with a full run.

Per-person values live in `cast/<NN>/<domain>.json`. Work that only one person needs goes in `cast/<NN>/<domain>.py`. Shared modules hold no resident numbers.

## Names and data

- Mesh objects are `SK_SJ2_<NN>_<Key>_<Part>`: `Body`, `Equipment`, `Hair`, `Garments`, `Eyes`, `Mouth`, `Lashes`. The old `Fibres` object goes when `Hair` replaces it. The pilot's straw belongs to Costume.
- Metres, +Z up, −Y forward. New pieces are modelled in the **bind pose** and joined with `ctx.link(obj)`. Use 1 to 4 influences per vertex that sum to 1. Keep the 89 joints and their names. Helper bones are allowed only as extra leaves named `aux_*`. Ask Rig first.
- Every mesh has `UVMap`. Body, Equipment and Garments also have `Detail`: 1 unit is **10 cm of cloth**, U along the weft and V along the warp of that garment. The weave must follow the cut and stay continuous inside a panel. `surface.apply` shifts each new garment, so U can reach about 30: import with full precision UVs. **Negative U marks a quilted, pleated or gathered garment that takes no added folds.** Never shift `Detail` on equipment or props.
- Dye is a linear point colour attribute `Dye`. Its alpha is wear, from 0 clean to 1 worn through.

| Material slot | Used for | Maps |
|---|---|---|
| `M_SJ2_<Key>` | Body | `D`, `N`, `ORM`, `MSK`, `CLS` |
| `M_SJ2_<Key>_Face` | Face chart | `D`, `N`, `ORM`, `MSK` |
| `M_SJ2_Eye`, `M_SJ2_EyeWet` | Eyeball, tear line | `D` with iris variants |
| `M_SJ2_Mouth`, `M_SJ2_Lash` | Teeth and tongue, lashes | `D`, `ORM` or `DA` |
| `M_SJ2_Hair` | All hair cards, dyed by `Dye` | `DA` (alpha strands), `HRT` (R root to tip, G strand ID, B depth), `FLOW` optional |
| `M_SJ2_Hemp`, `Linen`, `Silk`, `Quilt`, `Leather`, `Lacquer`, `Iron`, `Bronze`, `Timber`, `Rope`, `Ceramic`, `Brocade`, `Damask` | New garments and equipment. Opaque tiles, dyed by `Dye` | `D` (near-white detail), `N`, `ORM` |
| `M_SJ2_Fray`, `M_SJ2_Straw` | Torn hems, straw. Two-sided masked cards | `DA`, `N` |
| `M_SJ2_HuaYan_Hair` | Hua Yan's hair cards, with values of their own. The maps are those of `M_SJ2_Hair` | `DA`, `HRT` |
| `M_SJ_HuaYan_Body` | Hua Yan's skin, moulded hair and painted dress. Locked but for the skin, with new maps under the pinned names in `Textures/HuaYan` | `D`, `N`, `ORM`, `MSK` |
| `M_SJ_HuaYan_Jewelry`, `M_SJ_HuaYan_HairCard`, `M_SJ_Damask` | Hua Yan's locked jewellery, hair strips and fine loose strands, with the pinned maps of the first pass | `D`, `N`, `ORM` |

`MSK` keeps R skin, G eye, B hair. `CLS` weights the detail weaves on the body: R coarse hemp or ramie, G fine silk or satin, B leather or lacquer, A padded or quilted cloth. Metal is `ORM` blue. Shared tiles are `Saved/ShuangjinR2/maps/T_SJ2_<Tile>_<TAG>.png` with their real width in `maps/tiles.json`. `Drape` (cloth) and `Hide` (leather) are not material slots. They are folds 0.72 m wide that lie over the weave of new garments, in the normal and in an `ORM` that holds masks: R open, G even tone, B ridge. The formula and the values per slot are `FOLDS` in `surface.py`. Normal maps are OpenGL +Y. Names stay stable, so Engine can bind by slot.

## What to protect

- Each person keeps their face, age, trade, build and recognisable outline. **Faces keep their painted depth and warmth.** The owner rejected a flatter, paler version. Compare whole portraits side by side.
- Hua Yan keeps her amber eyes, liner, blossom motif and approved outfit.
- Dark wuxia darkens cloth, not skin. Use matte dark dyes, one large shape per person, one or two small accents, and wear with a cause. Give near-black only to small areas. Neighbours differ in at least two large features.
- Nothing is copied from *Phantom Blade Zero*. Study frames stay in `Saved/ShuangjinR2/pbz` and out of the repository, builds and prompts. No downloads of textures, scans or models. Everything is made here in code.
