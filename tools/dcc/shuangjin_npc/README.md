# Shuangjin character tools

Use the [character model minimum](../../../docs/character-model-standard.md) for new work ([target and current baselines](../../../docs/decisions.md#target-and-current-baselines)). These tools verify the **pinned current baseline** — the fixed Shuangjin reference cast at `98285c04b`, part of the non-regression floor, distinct from the *Phantom Blade Zero* [target baseline](../../../docs/character-model-standard.md#target). Keep candidates, comparison renders and reports separate from the pinned reference files.

[Gallery](../../../ArtSource/Characters/Shuangjin/index.html) · [Art notes](../../../ArtSource/Characters/Shuangjin/README.md) · [Staged models](../../../Staging/Characters/Shuangjin/)

The gallery, packed Blender files and embedded GLBs work without the build tools. Run the commands below from the repository root. The scripts make no Tripo requests. A rebuild replaces the generated Shuangjin studies, so save any further hand edits in a separate copy first.

## Check a delivery

Use Python 3.12 with NumPy, SciPy and Pillow. For a quick integrity check of a complete local delivery, run these commands in PowerShell.

```powershell
$tools = "tools/dcc/shuangjin_npc"
python -B "$tools/audit.py"
python -B "$tools/huayan_audit.py"
python -B "$tools/hair_check.py"
```

The first command verifies the package manifest and the inspection reports. The second checks the native comparison, character and material bindings, the protected Peach Vale texture regions and the absence of weapon assets. Add `--sources` to the first command to also verify the 27 private downloads against the two ledgers.

`hair_check.py` reads the 24 resident GLBs in bind space without Blender or the source caches. It checks the shared fibre material, card geometry, UVs, dye and skin weights. Invalid exports fail the command. Review warnings about gaps, clipping, stretches or folds against the posed images. Use `--ids 2 17 21 --json` for individual card measurements or `--folder` to select another GLB directory. Hua Yan uses a separate hair setup and follows the hero checks above.

In the offline gallery choose **Hair** or press **H** in a profile. Use **Front ¾**, **Side** and **Back** to compare angles without losing the zoom or pan position. At **Fit**, ← and → switch angles and ↑ and ↓ move between residents. At **2×** or **1:1**, drag or use the arrow keys to pan. The **1:1** setting displays one source pixel per screen pixel.

## Rebuild from the local sources

Use Blender 5.2, the Python environment above and the existing Peach Vale sources. The original Tripo exports are private files in `Saved/ShuangjinNPC/tripo/` and `Saved/ShuangjinNPC/huayan/upscale.glb`. Their names and digests are recorded in the [resident ledger](../../../ArtSource/Characters/Shuangjin/ledger.json) and [hero ledger](../../../ArtSource/Characters/Shuangjin/HuaYan/ledger.json). The directory under Saved also holds intermediate measurements, source maps and renders. Keep the private GLBs if clearing intermediate files.

Blender runs use the following command form. Replace the script name and pass its arguments after the final double dash. For the other Python scripts, use `python -B`. Independent jobs can share the project’s three engine and DCC slots. Run the listed steps in order when they depend on the preceding outputs or use the same inspection project.

```powershell
blender -b --factory-startup --disable-autoexec -noaudio --python-exit-code 1 --python "$tools/survey.py" --
```

| Step | Runtime | Scripts in order |
| --- | --- | --- |
| Measure the original sculpts | Blender | `survey.py`, then `occlusion.py` with all 24 numbers after `--` (PowerShell expands `(1..24)`) |
| Bake equipment, the shared fibre atlas and skin maps | Python | `surfaces.py`, `finish.py --workers 3` |
| Rebuild hands, repair garment maps, then hair detail and face charts | Python | `hands.py --workers 3` (runs `costume.py` on each resident), `portrait.py --workers 3` |
| Fit, rig and export | Blender | `build.py --deliver --no-render`, `verify.py`, `levels.py`, `retarget.py`, `pose_sample.py` |
| Inspect resident hair cards | Python | `hair_check.py --report` |
| Assemble and inspect the six scenes | Blender | `lineup.py --render`, `lineup_check.py`, `review.py --force` |
| Prepare the approved hero and the high-resolution study | Python, then Blender | Python `huayan_source.py`, Blender `huayan_extract.py` |
| Bake the hero maps | Python | `huayan_portrait.py`, `huayan_stage.py` |
| Export the unarmed study and compare with the original | Blender | `huayan_build.py --reference --gallery --views`, `huayan_build.py --deliver --gallery --views`, `huayan_compare.py` |
| Render hair from all saved rigs | Blender | `hair_views.py` |
| Package the gallery | Python | `plates.py --workers 3`, `plates.py --boards`, `plates.py --hero --gallery` |

For **Previous version** in **Face detail**, the packed studies from before the face refinement are in `Saved/ShuangjinNPC/pre_focus/art`. The packaged previous views remain available without this archive. To rebuild them, run Blender with `review.py --previous Saved/ShuangjinNPC/pre_focus/art --ids 25 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 --force` after Blender's argument separator. Then run `python -B "$tools/plates.py" --previous --gallery`. Render a prior version only from its archived rig. A fresh build with no prior images omits the comparison buttons.

The latest face pass is part of `portrait.py`. The eye, lid, brow, nose, skin and lip modules work in each resident's own face chart. For Hua Yan, `huayan_portrait.py` samples the original Peach Vale pigment before rebuilding the eye surface and refining the skin and lips. `huayan_audit.py` checks both eyes against the original palette, measures pupil and highlight contrast, and tests the tear film position independently of the outfit comparison.

Resident eyes carry no painted highlight. `eye_detail.py` and `cornea.py` shape the iris and the clear front surface so reflections follow the scene lights. `skin_tone.py` pulls isolated stains towards the neighbouring skin hue and keeps the light and shade of the original sculpt. `face_mend.py` refills named smears.

`verify.py` puts every resident through eleven poses and records stretched, folded and penetrating skin in `validation.json`. `audit.py` limits the stretch in every pose except arms overhead, where long sleeves and capes still pull. `retarget.py` writes the bone rotations that bring all 24 bind poses to one shared A-pose. The bind poses stay as they are.

| Repair module | What it changes |
| --- | --- |
| `hang.py` | Seats belt props clear of the lap and blends their straps into the belt |
| `press.py`, `costume.py` | Removes stray studs and stains from garments and separates sash and strap colours |
| `mend.py`, `mend_marks.py` | Takes melted lumps off heads without changing the topology |
| `upsweep.py`, `topknot.py`, `coils.py`, `temples.py` | Rebuilds napes, topknots and the temple hairline |
| `ornaments.py`, `headwrap.py` | Replaces melted combs and pins, and matches the halves of the signal keeper's headwrap |

For Hua Yan’s jaw, `huayan_stage.py` calls `huayan_jaw.py` to blend the four body maps in surface coordinates. `huayan_build.py` uses the same module to fit the cheek to the surrounding skin and unfold the neck triangle below the earring. `huayan_audit.py` checks those areas in the exported GLB.

Run `python -B "$tools/focus_check.py"` to compare the two sets of lossless face crops in `pre_focus/review` and `review`. Use the flagged areas to guide inspection at native size. The contrast between spatial frequency bands can also rise with added noise or a change in lighting.

The two extra camera codes in `review.py` are `998` for the 1600 px face close-up and `999` for the 1440 px portrait. Both use a 2 m viewing distance. The detail images are rendered from the saved character files at a narrower field of view.

### Hair bake and inspection

**Residents.** `surfaces.py` calls `hair_atlas.strands()` to build the shared 2048 × 2048 RGBA texture `T_SJ_Fibres_DA.png`. The first three strips carry wisps, longer locks and facial hair. The fourth preserves the pilot’s rain-cape fringe. Rebuild and export every rig that embeds the atlas after changing it.

Run `hands.py` before repeating `portrait.py` to reset the working body maps from the clean bake. For example, `hands.py 19` and `portrait.py 19` rebuild the pot mender. The portrait bake calls `hair_surface.py` for directional colour, normal and roughness detail and `hairline.py` for exposed hairlines. Blender’s `build.py` fits the cards to the reduced mesh and transfers nearby body weights to locks that cross the neck. For a single resident use `build.py --ids 19 --deliver --no-render`. Run the full verification and level passes to refresh the combined reports.

**Hua Yan.** `huayan_stage.py` refines the opaque hair on the body maps and copies the original Peach Vale hair-card and jewelry textures. `huayan_build.py` seats the nape flyaways and adds fine strands to the swept hair and crown. Use the hero bake and export steps above to refresh her saved rig.

**Three-angle renders.** Run `hair_views.py` after both exports and before packaging. It writes `hair.png`, `hair_side.png` and `hair_back.png` at 1440 × 1440 under `Saved/ShuangjinNPC/review/<id>/` for residents 01–24 and Hua Yan 25. The regular resident and `--hero` passes of `plates.py` package these alongside the other previews. To inspect a subset at lower resolution, use a separate scratch folder so the delivery frames stay intact.

```powershell
blender -b --factory-startup --disable-autoexec -noaudio --python-exit-code 1 --python "$tools/hair_views.py" -- --ids 2 17 21 25 --views hair_side hair_back --pixels 720 --samples 12 --folder hair_test
```

With the pre-hair archive available, `hair_views.py --reference` reads `Saved/ShuangjinNPC/before_hair/art` and defaults to `Saved/ShuangjinNPC/hair_reference` for its renders. Use `python -B "$tools/plates.py" --prior-hair --gallery` to package these 75 comparisons. Press **V** in **Hair** to switch at the selected angle and magnification. **Face detail** has an independent set of previous views.

## Import tests and sign-off

The following phases use `lab.py` with Unreal Editor 5.8. The script creates an isolated content-only project in `Saved/ShuangjinNPC/Lab`. Use `--editor` to specify an alternative location for `UnrealEditor-Cmd.exe`. Point the lab at an empty Content folder for a clean import. Each phase checks the project path before editing any assets. Lighting uses offscreen rendering on the GPU. All other phases use NullRHI.

```powershell
foreach ($phase in 'import','reopen','materials','verify','pose','compare','light','hero','hero-reopen','hero-light') {
    python -B "$tools/lab.py" $phase
    if ($LASTEXITCODE -ne 0) { throw "Failed phase $phase" }
}
python -B "$tools/captures.py"
python -B "$tools/plates.py" --gallery
```

Run `node tools/dcc/shuangjin_npc/khronos.mjs` with the Khronos `gltf-validator` package (tested with 2.0.0-dev.3.10) available to Node. The script reads only the local GLBs and records the exact file hashes with each result. After checking the renders and exported models, run the final audits. Write the manifest only for the newly verified files.

```powershell
python -B "$tools/huayan_audit.py" --report
python -B "$tools/hair_check.py" --report
python -B "$tools/audit.py" --sources --write-manifest
python -B "$tools/audit.py"
```
