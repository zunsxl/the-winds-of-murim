# Unreal look development for the Shuangjin cast

Use this isolated Unreal project to compare models under repeatable light. It copies the game's renderer and scalability settings. The lab's fixed lighting and exposure differ from the current city. A visible fault here needs a repair. The [character model minimum](../../../../docs/character-model-standard.md#matched-views) still requires review under the game's lighting.

## Run it

Set `MURIM_BLENDER` and `MURIM_UNREAL` first. With `--source r2` the default inputs are the packed rigs in `ArtSource/Characters/ShuangjinR2/rig` and the meshes, clips and textures in `Staging/Characters/ShuangjinR2`. Fetch the reference rig, textures and portrait too. The lab samples each person's skin on the reference.

For a working build supply both `--scenes DIR` and `--stage OUT`. The lab then reads `<NN>.blend` from `DIR`, textures from `Saved/ShuangjinR2/maps` and `FBX`, `LOD1`, `LOD2` and `Clips` from `OUT`. Every command skips steps whose inputs did not change and waits for a slot and free video memory.

```powershell
$c = "tools/dcc/shuangjin_r2/engine/capture.py"
$new = "--source r2 --scenes DIR --stage OUT --act 24".Split()
python -B $c --ids 10 19 24 @new --prepare                       # export and import only
python -B $c --ids 10 19 24 @new --sets all --label r2           # the whole evidence for the new people
python -B $c --ids 10 19 24 --source pinned --sets look close turn shoulder bind   # the first pass in the same light
python -B $c --ids 25 --source pinned --sets close               # Hua Yan, the reference for face, hair and finish
python -B tools/dcc/shuangjin_r2/engine/pairs.py 10 19 24        # sheets that set both side by side
python -B tools/dcc/shuangjin_r2/engine/pairs.py 24 --beside 25  # face, eyes, hair and finish beside Hua Yan
python -B $c --ids 24 @new --sets clip walk --label clip_24      # any set alone
python -B $c --source r2 --ids 24 --sets turn steps --states shade --label steps_24
python -B $c --ids 10 --meter                                    # measure the locked exposures again
python -B tools/dcc/shuangjin_r2/engine/lab.py stage skyproof    # prove the sky light again
```

Give the same `--scenes`, `--stage` and `--act` in every command, or the person is exported again. `--act` performs the acting clip of `face_act.py` on a scene that does not hold it. If `OUT` has that clip, the pictures show the delivered one. It is then checked for face curves that arrive and move, and `poses.json` names it under `not_in_the_scene`, because Blender has nothing to compare its joints with. With 10 GB of video memory, keep to three people and two sets per session. `--force` starts over.

| Set | Pictures of each person | Light |
|---|---|---|
| `look` | The standard's portrait at 2 m. Pinned people appear twice, with the first pass's surfaces and with the new ones | all four |
| `close` | Face, hair from three sides, both hands and torso. In shade also the face from three more sides, eyes, back and legs. Of Hua Yan only face and hair | all four |
| `turn` | Twelve views at 6 m in shade, four in each other light. The person turns, the camera stays | all four |
| `steps` | Collar at 330°, both sleeves and waist at 2 m. Six evenly spaced phases of the delivered Walk seen from the front, side and back. R2 only | shade |
| `shoulder` | The game's 75° lens at 2560 × 1440, 2 m and 6 m from the subject | all four |
| `hair` | The three hair views before pale sky and before dark timber, two panels that glow evenly | shade |
| `bald` | Hair and beard hidden, brows left. Front, three-quarter and both profiles while a low sun swings from one side to the other | sun |
| `bind` | Front and portrait in the bind pose, because the stances differ from the first pass | shade |
| `clay` | Twelve views in untextured grey clay | sun |
| `light` | The key light swings 168° around a still head in 7° steps, by day and by lamplight | noon, night |
| `lod` | Every detail level from the same camera from 3 m to 38 m, with the nearest distance that hides each swap | shade |
| `approach` | Walking up from 9.5 m to 3.5 m at 1.5 m/s. The levels change where the game changes them, `SWITCH` in `cameras.py`. In `lod` and `approach` the garden wall behind the camera is away at every distance, so the light does not change and the shade is cooler than elsewhere | shade |
| `clip` | Every action in the person's scene with its face shapes, or a trial head turn when there is none | shade |
| `walk` | Out of the sun into the shade of the house, a turn and back, with the person's own walk, from the sunlit side | shade |
| `group` | All named people on one floor, whole, and with the game's camera at 2 m and 6 m. Again without equipment. More than four stand in two rows | all four |
| `low` | The game's camera at 2 m at the Low preset in 1920 × 1080. It shows that nothing is missing and judges no look | all four |

Pictures are PNG files at native size in `Saved/ShuangjinR2/engine/shots/<source>/<NN>`, and reviewers get those. The JPG and WebP boards beside them are for a quick look. Group pictures also have a grey copy at native size.

For the six walk poses, use fractions 0 through 5/6 of the loop. The first and last keys coincide. A phase can fall between keys, so `shoot.py` compares the displayed joints to the animation evaluated at that exact time. The separate comparison against Blender in `verify.py` still uses the recorded key frames. The 1 mm tolerance applies to both.

| Report in `Saved/ShuangjinR2/engine` | Holds |
|---|---|
| `record_<label>.json` | Preset, renderer settings, shading notes, cameras, and for each picture its hash and the hash of the FBX it shows |
| `unreal.json` | Slots, sections, bounds and bound textures after reopening the project, in the form of the first pass |
| `poses.json` | The worst joint against Blender, bind pose, stance and the middle of each clip. More than 1 mm stops the run |
| `skin_<label>.json` | Forehead and cheeks beside the approved Blender portrait |
| `shots/r2/<NN>/lod.json`, `approach.json` | How visible each change of level is, from a fixed camera and while walking up |

## Light and exposure

The lab uses fixed values from the earlier `tools/shuangjin/surface/swatches.py` study. The [current city profile](../../../../Content/Data/Crossings/Atmosphere.json) has different sun, moon, sky and exposure settings. For example, the lab's day sky intensity is 1 and the city's is 2.02. The lab uses a wetness parameter for rain, an explicit sky capture and steady lanterns at night. Exposure is locked per light. Depth of field, bloom, sharpening and vignette are off.

| Light | Locked EV | Lab meter | Grey card shows |
|---|---|---|---|
| Noon | 0.2 | 0.2 | 199, 193, 183 |
| Open shade | −1.3 up close, 0.2 in `shoulder` | −0.05, held at 0.2 by the lab's limit | 128, 130, 134 |
| Rain | 0.0 | 0.0 | 133, 134, 133 |
| Night lamplight | −1.85 | −1.85 | 246, 223, 179 |

**The sky light.** The game captures its sky in real time. The engine leaves scene captures out of that, and a headless editor has nothing else, so real-time capture shows whatever was there while loading. The lab captures the sky explicitly in `Set.photograph()`, after every shader and texture has finished, because the editor silently puts a capture off until then. `skyproof.py` checks the result against the sky itself: a grey card must be as bright as the sum of the light the camera sees. On an even test sky the card reads 0.98 of that sum, which proves the capture. Lumen then loses 7 to 9% on the card, and it does so in the game too. With that loss divided out, all four lights match their skies within 3%.

**A wrong light stops the run.** Before the first picture of a session `shoot.py` reads the wall, the floor and a grey card in each light it will use, and compares them with `KNOWN`. After a change to the set or the lights, copy the new `SJ2_LIGHT` lines from two runs that agree.

Lumen stores a picture of every wall for bounced light. The lab clears that store for each person and light, which makes two runs match. Compare people only inside one run, because the number of people loaded shifts the wall slightly.

`skin_<label>.json` gives the skin twice: as shown, and as `neutral` with the tint of the grey card taken out. Judge the colour of a light by the first and the shader by the second.

## Files

| File | Job |
|---|---|
| `lab.py`, `session.py`, `probe.py` | The isolated project, one batch per editor start, and the settings that are really active |
| `graph.py`, `materials.py` | Node vocabulary, eight masters and one instance per slot |
| `maps.py` | Pores, the set's textures, stand-ins for missing maps, and each person's own skin colour |
| `export.py` | Blender: poses, clips, landmarks, and the person without equipment |
| `guest.py` | Where each person's files are, Hua Yan included |
| `people.py`, `verify.py` | Import and bind, then check again after a restart |
| `stage.py`, `cameras.py`, `shoot.py` | Set, lights, exposure, cameras and pictures |
| `skyproof.py` | Proof of the sky light |
| `levels.py` | Blender: reduced levels of an undelivered scene, for the lab only |
| `boards.py`, `pairs.py`, `capture.py` | Boards, detail-level table and animations, sheets beside the first pass, and the command itself |

[import_residents.py](../../../ue_import/import_residents.py) runs `people.py`, `materials.py` and parts of `verify.py` inside the game project. It sets other names and folders, reads the maps from Staging, and takes the rain from the city's weather. People look different there on purpose, because the city's noon sky is twice as bright and its lamps are strong. The tables `TUNE` and `OWN` in that script hold the game's values for hair, leather, silk, lacquer, skin and mouth, and `FILM` those of the film on the eye. The eye scatters no light there, and hair casts the shadow of its plain cut-out. Here `TUNE` is empty and nothing changes. Residents 08, 11 and 13 show the delivered quilt maps where the lab's [record](../../../../ArtSource/Characters/ShuangjinR2/unreal.json) names flat stand-ins. Any other change to a surface here also changes the game at its next import with `--masters`.

Every import starts from an empty folder and compares the material slots with the exported mesh. Unreal otherwise keeps the slots of the mesh it replaces and binds new parts to the wrong ones.

Before the first picture `verify.py` compares every joint with the rig in Blender, in the bind pose, standing and halfway through each clip, and stops at more than 1 mm. `shoot.py` checks six joints again for every picture of a clip, because an editor that never ticks can keep an old pose on screen.

## Set one person's values

Write `cast/<NN>/engine.json`. Keys are slot names without `M_SJ2_`. Leave out what already looks right.

```json
{"Watchman_Face": {"SkinGloss": 0.95, "SkinDepth": 1.0}, "Hair": {"Roughness": 0.4}}
```

| Slot | Values |
|---|---|
| Body and face | `SkinDepth` scattering, `SkinGloss` roughness factor, `PoreRelief`, `WeaveRelief`, `WeaveShade`, `FuzzGain`, `MetalGain`, `Occlusion` |
| Hair, brows, beard | `F0` strength of the sheen, `Tan` how much of the sky's blue it loses, `Roughness`, `Broad` and `BroadShare` the wide second sheen, `Stretch` across the locks, `Floor` the brown under black dye, `RootTone`, `TipTone`, `StrandVary`, `StrandWarm`, `StrandTilt` highlight shift per strand, `Fan` its spread sideways, `AlphaBias` |
| Lash | `RootTone`, `TipTone`, `Roughness`, `Specular`, `Scatter`, `Backlit`, `AlphaBias` |
| Cloth, leather, metal | `Gloss` roughness factor, `Fuzz`, `Aniso`, `Coat`, `CoatRough`, `F0`, `Wet` how much rain it drinks. Cloth also has `Fold`, the strength of the fold layer, and `FoldFree` and `FoldMax`, see below. Metal also has `Bare`, the reflectance of the metal under its dye, and `WearBright` and `WearRough`, what the alpha of `Dye` does |
| Eye | `IrisTone` brightness, `IrisChroma`, `IrisDepth`, `ScleraTone`, `ScleraRoughness` |
| Mesh | Not a slot, but the mesh. `CastContactShadow` false on its component where the sun's contact shadows draw a comb under a thin eyelid (Hua Yan) or a triangle beside every stitch (19). Look at the beard, scales and cords before setting it: 24's lost depth, 19's beard did not. `NoShadow`: slots whose sections cast no shadow, for a slot that holds only sewing. **Whoever brings the person into the game must set the same** |
| EyeWet | `Peak` strength of the sky's reflection, `Horizon` how low it still shows, `SkySoft` and `SkyCurve` its lower edge, `FilmRough`, `LidBlock` how much of it the lids cut off, `LidShade` how dark they shade the eye |

Hair, brows and beards are a surface with a highlight stretched across the locks, not the engine's hair model. On cards that model mirrors neither the sky nor Lumen, so black hair was a flat black shape in shade and rain. Lashes keep it, because they need no sheen.

The iris has no reflection and no scattering of its own. Both laid a grey veil over the pupil. The clear film mirrors only what lies above the eye, fourteen times stronger than water. That number was picked by eye from 1, 3.2, 5, 6, 9 and 14, together with a soft lower edge that curves with the ball.

The fold layer tilts the cloth without moving it. At the strength hemp uses, 2.8, its deepest folds would lean 73° and face the ground. Folds therefore stay as they are up to 35° and never pass 50°. Blender and Unreal use the same formula, with the maps read as −1 to 1, weave `N` and folds `F`:

```hlsl
float  K     = Fold * On;                                     // On is 0 where a garment has folds of its own
float2 fold  = F.xy * K / max(1 - K * (1 - F.z), .2);
float  t     = length(fold);
fold *= t > .700 ? (.700 + .492 * (1 - exp((.700 - t) / .492))) / t : 1;
float2 slope = (N.xy / max(N.z, .2) + fold) * Relief;
```

`FoldFree` is .700, the slope of 35°. `FoldMax` is 1.192, the slope of 50°, and .492 is the room between them.

40° becomes 39.4°, 45° 42.8°, 50° 45.3°, 60° 48.5° and 73° 49.9°. The limit touches 16% of the Drape map on hemp, 0.3% on quilt and nothing on linen, silk, brocade and damask.

**Every material that scales `Detail` must take 1 off its V first.** Unreal stores 1 − V. For a map laid over the UVs as they are that is harmless, but `Detail` is scaled to the real width of a tile, and then the whole pattern moves along the cloth, the folds by 10 cm:

```hlsl
float2 at = float2(Detail.x, Detail.y - 1) * .1 / WidthM;      // width in metres from tiles.json. Without the - 1 folds and seams lie elsewhere than in Blender
```

The directions need no such care. The tangents of all three people agree with their UVs, on mirrored cloth too.

Skin needs one setting the game does not have yet: `r.SSS.Burley.NumSamplesOverride=32`. With the engine's own number the edge of a shadow on skin turns into red grain. At 1920 × 1080 on an RTX 5080 it costs 0.3 ms when a face fills the picture and nothing measurable at 2 m. `shoot.py` sets it for the lab.

Slots such as `Hair` and `Hemp` are one material for the whole cast, coloured by `Dye`. A person with values of their own gets their own copy, so nobody else changes.
