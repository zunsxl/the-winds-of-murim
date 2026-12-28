# Shuangjin cast, second pass

> **State of 27 December 2026: work in progress, paused. Nothing here is in the game.** These are the tools and the settings of every person. The [models](../../../ArtSource/Characters/ShuangjinR2/README.md) are in the repository, finished or not, with the known faults of each.
>
> - **24 residents:** 12 are accepted (01 03 05 06 08 09 11 12 15 18 20 24), 12 are unfinished (02 04 07 10 13 14 16 17 19 21 22 23). Except for 07, the settings of the unfinished ones are newer than their models. The [hand-off](../../../ArtSource/Characters/ShuangjinR2/HANDOFF.md) says what is left for each.
> - **Hua Yan (25):** built and checked in Blender, her locked outfit unchanged. Not tested in Unreal.
> - **Not done:** Unreal tests of the final builds, independent reviews of the first nine, the review records and the assembled delivery.
> - **Limits that wait for the owner.** The tools already use them, but they are not approved: hair roots up to 8 mm under the skin (standard: 1 mm), Hua Yan's locked costume without the stretch and sole limits, the hair shading, extra joints and 51 face shapes, legs that show in long strides, and the places in the walk named in `cast/09`, `cast/16` and `cast/24/seen.json`.
> - **Not reproducible from here alone:** the bakes, hair solves and settled cloth live in `Saved/ShuangjinR2`. Several maps carry small paint repairs that are set in after the bake. A plain bake brings the old paint back, so run `setin_cure.py`, `setin_touch.py`, `setin_dye.py` and `setin_touch.py --edges` after it, in this order. The places stand in each `surface.json`.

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
| `M_SJ2_Hemp`, `Linen`, `Silk`, `Quilt`, `Leather`, `Lacquer`, `Iron`, `Bronze`, `Timber`, `Rope`, `Ceramic`, `Brocade` | New garments and equipment. Opaque tiles, dyed by `Dye` | `D` (near-white detail), `N`, `ORM` |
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
