# ArtSource Inventory, Provenance & Pipeline Manifest — *The Winds of Murim*

**ART-045 · Lotus Guard HUD · 29 December 2026** · The seven [Slate SVGs](../Content/Data/LotusGuard/) are original artwork authored for this project from the selected Lotus Guard study (`docs/specs/p2-2-cultivation-paths.md`). The disc, petal, three reserve tracks, silk fill and notice are their own editable sources. No third-party game art, fonts or textures were imported. Unreal stages the files directly from `Content/Data`.

> **Shuangjin v0.2.21-claude** · [Two Crossings](#shuangjin--two-crossings--25-december-2026--v0221-claude) · 1,368 city meshes and one import test mesh. Visual acceptance remains open.
>
> **Earlier** · Shuangjin v0.2.19 · [`SJ0219` inventory](../docs/specs/v0.2.16-technical-spec.md#art-delivery-contracts) · 1,220 rules, 979 city FBXs and five regenerated terrain maps. The 761 counted variants include 336 trade designs, 207 interiors, 24 lights and 194 traces. See the [city register](Shuangjin/CITY_PROGRESS.md).
>
> The two v0.2.18 records below describe separate imports. The tables use the integrated sign IDs. D1 and D2 keep 43–51, D3 uses 52–56 and D4 uses 57–62.
>
> **Earlier** · Shuangjin `v0.2.17` imported and verified in UE 5.8.4 · [`SJ0217` inventory](../docs/specs/v0.2.16-technical-spec.md#art-delivery-contracts) · 1,051 rules, 810 city FBXs, three new designs, no new textures.
>
> **Earlier** · [`v0.2.16` Shuangjin `D3` Guild & Maritime Customs Quarter](../docs/specs/v0.2.16-technical-spec.md) — `SJ0216` (`1,048` rules, `807` city FBXs, `0` new meshes or PNGs, `+0 B` texture VRAM, `DEC-151`–`DEC-154`).
>
> **Earlier:** [`v0.2.14` Shuangjin Proper Full-City Expansion (`D1`–`D6`)](../docs/specs/v0.2.14-technical-spec.md) — `SJ0214` (`1,048`-rule closed inventory, `DEC-144`–`DEC-147`).
>
> **Earlier:** [`v0.2.13` Shuangjin `D5` Terraced Residential Lanes](../docs/specs/v0.2.13-technical-spec.md) — `SJ0213` (`1,043`-rule closed inventory, `DEC-139`–`DEC-142`).
>
> **Earlier:** [`v0.2.12` Shuangjin `D2` Canal Market & Arch Bridges](../docs/specs/v0.2.12-technical-spec.md) — `SJ0212` (`1,041`-rule closed inventory, `DEC-134`–`DEC-137`).
>
> **Earlier:** [`v0.2.2` Shuangjin Proper](../docs/specs/v0.2.2-technical-spec.md) — `ARCH-002` connective surfaces and architectural wear (`DEC-125`).
>
> **Earlier:** [`v0.2.1` Shuangjin Proper](../docs/specs/v0.2.1-technical-spec.md) — `ARCH-003` details and hardware (`DEC-117`), extending the [`v0.2.0` inventory](../docs/specs/v0.2.0-technical-spec.md) (`DEC-108`).
>
> **Previous:** [`v0.1.6` Phase E](../docs/specs/v0.1.6-technical-spec.md) (`ARCH-002` — font notices and source pins, `DEC-079`–`DEC-083`) · [`v0.1.5` Phase D](../docs/specs/v0.1.5-technical-spec.md) (`DEC-073`–`DEC-078`)
>
> **Earlier tickets:** `v0.1.4` Phase C (`ARCH-002` — Designer 2D Source Refresh, Separated Bamboo Culm, Song-Dynasty UI Polish & Calligraphic Serif Font — `DEC-064`–`DEC-069`) · `v0.1.3` Phase B (`ARCH-002`, `ARCH-003`, `REM2-DES` — `DEC-061`–`DEC-063`) · `v0.1.1` `ARCH-002` · Prior `v0.1.0` baseline: `ARCH-002`, `ARCH-010`, `REM2-DES`, `REM4-DES` (`DEC-045`)
>
> **Earlier specs:** [docs/specs/v0.1.1.md](../docs/specs/v0.1.1.md) (`DEC-046`–`DEC-056`, traced per `DEC-064`–`DEC-068` Owner Overrides) · [docs/specs/v0.1.4-technical-spec.md](../docs/specs/v0.1.4-technical-spec.md) (`DEC-064`–`DEC-069`) · [docs/specs/v0.1.3-technical-spec.md](../docs/specs/v0.1.3-technical-spec.md) · [docs/specs/v0.1.1-technical-spec.md](../docs/specs/v0.1.1-technical-spec.md)
>
> **Visual Direction:** [docs/art-direction.md](../docs/art-direction.md) ([DEC-164–165](../docs/decisions.md#world-art-direction-and-shuangjin-redesign), [Garden of Immortals](../docs/art-direction.md#garden-of-immortals) for the Radiant Celestial Courts). Historical locks include `DEC-055` Environmental Look Lock (`A, A, B, A`) and `DEC-064` Song-Dynasty Xuan-Paper & Calligraphic Serif UI Upgrade (extending `DEC-042` Family 4 Dark Lacquer-Ink Slate)
>
> **World atlas · 25 December 2026.** [Yunchuan](../docs/references/Yunchuan-Map.png) is a project design reference. The owner selected the softened Garden of Immortals illustration ([DEC-166](../docs/decisions.md#yunchuan-atlas)). The [image notes](../docs/references/art-direction/prompts.md#garden-of-immortals) document the project sources and generated edits. Keep this PNG outside runtime content and shipping asset counts.
> **Sourcing Compliance:** `ART-RULE-001`–`ART-RULE-004` (`docs/decisions.md`) — 100% original project-authored assets or verified commercial-licensed open fonts (`SIL OFL 1.1`). Zero external game extractions, zero copied/traced IP, zero watermarks, zero shipping files from `docs/references/`.

---

## Shuangjin · Crossing and return · 27 December 2026

This [study](../docs/specs/v0.2.22.md#follow-up-study--crossing-and-return) extends the original project work listed below. The same commercial use and redistribution terms under [ART-RULE-003](../docs/decisions.md#art-sourcing-rules) apply. The reference boards inform light and composition only. All models and surface responses come from the project's own survey, generators and materials. No third-party art enters the city.

The counts compare the manifests at `85dbeb27f` with the study. Earlier release tables retain their original counts. Nineteen existing FBXs change. The survey, asset names, placement pages and number of meshes stay the same.

| Source | Group | Meshes | Triangles before | Triangles after | Work |
|---|---|---:|---:|---:|---|
| ART-034 · [Relief](../tools/shuangjin/nature/vista.py) | [Vista](../Staging/Crossings/Manifest/Vista.json) | 51 | 765,300 | 753,368 | Nine existing ridge sections. Coastal spurs rise on land beyond the east road and behind the far shore. |
| ART-035 · [Masonry and eaves](../tools/shuangjin/infra/walls.py) | [Walls](../Staging/Crossings/Manifest/Walls.json) | 66 | 8,327,824 | 8,365,911 | Eight sections. Fitted coping, packing shade, a hauling line, a porter's straw rain cape and bamboo hat, recessed drain mouths, a ledge for porters, a lower parapet and a plaster return over brick. |
| ART-038 · [Gallery](../tools/shuangjin/infra/works.py) | [Works](../Staging/Crossings/Manifest/Works.json) | 18 | 290,480 | 292,788 | One west gallery. Cut timber knees, bench supports and a clear path under the beam shoulders. |
| ART-040 · [Water stand](../tools/shuangjin/dressing/props/masses.py) | [Furniture](../Staging/Crossings/Manifest/Furniture.json) | 114 | 189,869 | 189,957 | Two timber rails support the three loose boards of the existing stand. The four placements and single box hull are unchanged. |

The wall sections add 20 simple collision hulls. Vista has none and the Works count stays at 138. Keep the sightline and clearance checks with the [inspection record](../docs/reviews/shuangjin-crossing-return/controls.md). Visual acceptance remains open.

The [surface builders](../tools/shuangjin/surface/README.md) reuse the original colour, roughness, normal and rain maps. Six instances opt into the revised drain, wear and runoff parameters. `M_SJ_Ground`, `M_SJ_Blend` and `M_SJ_Surface` share the response. Keep the [selected shelter texture](../docs/reviews/shuangjin-crossing-return/revision.md#which-shelter-texture-is-in-the-build). Compare all its readings before replacing it with a new bake. The [stone and tile study](../docs/reviews/shuangjin-crossing-return/surfaces.md) identifies the trials and material checks.

For ART-042, the [cloud](../tools/shuangjin/engine/sky_material.py) and [precipitation](../tools/shuangjin/engine/particles.py) recipes use the original city noise, sprites and seasonal artwork. The city masters and the autumn leaf system change. Keep the shared fallback, the snow selector and both roof clips. See the [weather study](../docs/reviews/shuangjin-crossing-return/weather.md).

The [Niagara builder](../Source/MurimEditor/Private/MurimVfxBuilderLibrary.cpp) supplies the short fall from the existing bank trays. The city recipe reuses `T_VFX_RainStreak_D` in `M_CityBankRunoff` and `NS_CrossingsBankRunoff` under `/Game/VFX/Crossings`. Both packages are original project work under the same terms. The shared `NS_SJ_Drain` package stays intact. Rebuild the editor, then use `python tools/shuangjin/engine/run.py weather,inspect` to refresh the city effects in place.

## Shuangjin residents · 29 December 2026 · `v0.4.0`, first slice

**ART-045 · 24 residents, second pass (v0.4.0).** The [resident specification](../docs/specs/v0.4.0.md#art-045) and the [Lotus Guard specification](../docs/specs/p2-2-cultivation-paths.md#art-045) independently assigned ART-045. The paired specifications identify which entry is meant. For each person `SK_SJ2_<NN>_<Key>` with three detail levels, `SKEL_SJ2_<NN>_<Key>` and the clips `A_SJ2_<NN>_<Key>_Idle` and `_Walk` in `Content/Characters/Residents/<Key>`. Made from the [second pass](Characters/ShuangjinR2/README.md), which derives from the Tripo Studio models of the first pass and was finished in this project. The owner confirmed the Tripo rights for these 24 residents on 26 December 2026, as [recorded there](Characters/Shuangjin/README.md#provenance-and-scope). The sources are the delivered files, checked against [files.sha256](Characters/ShuangjinR2/files.sha256) before every import. Geometry, face shapes, clips and maps reach the game unchanged. By the owner's order of 30 December 2026 to change the models, the imported meshes and skeletons also carry 150 to 156 [cloth joints](../tools/dcc/resident_moves/CLOTH.md) a person for what hangs. Each takes over a share of the weight of the delivered joint it hangs on, so at rest every point stays where it was delivered. The joints are original project work, designed in `Staging/Characters/Residents/Cloth`, and [cloth_rig.py](../tools/dcc/resident_moves/cloth_rig.py) adds them to a copy of the delivered files at import. Set for the game: the distances of the detail levels, 8 m and 16 m through the shoulder camera's 75° lens (16 m and 24 m for 03, 8 m and 32 m for 24, whose reduced meshes lose the blots on the apron and the rows of scales), and no shadow from the mender's sewing. Hua Yan (25) of that study is not in the game. Records: [game.json](../Staging/Characters/Residents/game.json) read back after a restart, with the hash of every source, and [eyes.json](../Staging/Characters/Residents/eyes.json) with the eyeballs and how far each look turns them. Editable rigs: [rig](Characters/ShuangjinR2/rig/). Exports: [Staging](../Staging/Characters/ShuangjinR2/). Tools: Blender 5.2.5, Python 3.12 with NumPy, SciPy and Pillow, Unreal 5.8.4. Rebuild with `python -B tools/ue_import/import_residents.py`. No Tripo credits were used for this version. Review: [residents in the city](../docs/reviews/v0.4.0-residents/README.md).

**ART-046 · Surfaces for the residents.** Original project work. Eight parent materials, shared instances and scattering profiles are in `Content/Characters/Residents/Surfaces`. Individual instances live with the people. `Textures` holds one asset per delivered map. The [material recipe](../tools/dcc/shuangjin_r2/engine/materials.py) is shared with the [lab](../tools/dcc/shuangjin_r2/engine/README.md). The [game importer](../tools/ue_import/import_residents.py) supplies the game folders and values for Shuangjin’s brighter sky, lamps and weather. Slot 0 of mesh custom primitive data gates the city’s wetness, slot 1 follows the lids, slot 2 selects the garment and facial hair detail for the evaluated mesh, slot 3 sets load and tools aside, slots 4 to 9 hold the seat or bed that cloth rests on, slot 10 draws the trousers of eight residents in under their skirts and lets clothes step back behind each other along the line of sight while they move, and slot 11 holds the resident’s number. `T_SJ2_Steps` holds how far each point steps, [worked out from the models](../tools/dcc/resident_moves/steps.py). By default the film over the iris uses 4.5 times the reflection of water, with 30% of that under cover. The eye itself does not scatter. Hair, lashes and torn cloth cast plain cut-out shadows. The signal keeper uses a weaker reflection.

The [city settings](../docs/specs/v0.4.0-technical-spec.md#5-assets) keep the skin response consistent across charts, soften stretched lid creases, preserve the original marks on the shipwright’s apron, join split hat and scarf materials and tune hair, beard, hide and bronze. The approved files of maps, rigs, meshes and clips remain byte-identical. The game's meshes gain [cloth joints](../tools/ue_import/resident_fits/README.md#cloth-joints) at import. The owner decides [model exceptions](../docs/reviews/v0.4.0-residents/README.md#exceptions-in-the-models). Residents 08, 11 and 13 use the delivered quilt maps where the [lab record](Characters/ShuangjinR2/unreal.json) names flat stand-ins. Pores and `T_SJ2Lab_*` stand-ins come from [maps.py](../tools/dcc/shuangjin_r2/engine/maps.py) with fixed seeds. Skin scattering comes from each approved face. Six imported body instances confine the separate hand finish to the forearms and hands, keeping both head charts on the same skin settings. The review illustrations use in-game captures. No external art was incorporated.

Cloth in the city uses the original thread paths, stitch colour and armour coordinates to retain the detail of reduced meshes. Three cloth instances and the broker’s body instance ease the dyer’s lapels, the watchman’s cuff and the broker’s shoulder clear in their standing poses. The constable’s separate Quilt instance aligns the front panels. The attendant’s reduced moustache and the porter’s hair take their colour from the existing masks and maps. The lantern maker’s moustache omits two crossing cards. [The sole-contact surface](../tools/ue_import/resident_contact.py) uses the Unreal Engine basic cube with [the measured footprints](../tools/shuangjin/residents/soles.py) of the standing cast. It introduces no texture or third-party artwork.

**Everyday movements · 30 December 2026.** ART-048. Original project work without downloads, generators, motion capture or credits ([ART-RULE-003](../docs/decisions.md#art-sourcing-rules)). `A_SJ2_<NN>_<Key>_<Move>` in `Content/Characters/Residents/<Key>` holds 32 movements for each of the 24 residents, 768 clips at 30 frames a second and 357 MB in all, thinned from about 1.8 to 0.5 MB a clip by leaving out keys that a straight line gives back. They are [solved in code](../tools/dcc/resident_moves/README.md) from written goals for hands, feet and hips on each person's own delivered rig, and [imported with a read-back](../tools/ue_import/import_resident_moves.py) of every joint. The delivered stance, `Idle` and `Walk` stay byte-identical. The cloth joints of ART-045 rest in those and move in the others, where [cloth_solve.py](../tools/dcc/resident_moves/cloth_solve.py) keeps the clothes outside the body. `T_SJ2_Steps` holds how many steps each point of the clothes goes back along the line of sight while such a clip plays, written by [steps.py](../tools/dcc/resident_moves/steps.py). Record: [steps.json](../Staging/Characters/Residents/steps.json).

**Things that come off · 30 December 2026.** ART-049. Extends ART-045 and ART-046. Original project work without downloads, generators or credits ([ART-RULE-003](../docs/decisions.md#art-sourcing-rules)). `SM_SJ2_<NN>_<Key>_Left`, `_Right` and `_Load` in `Content/Characters/Residents/<Key>` hold what each resident carries in the hands, on the back or at the hip. They are the same triangles, UVs, dyes and normals as in the delivered FBX files and wear the same material instances, with the full mesh as level 0 and the most reduced one as level 1. `Shared` holds a bowl of rice, chopsticks, a broom and a tied bundle, [modelled in code](../tools/dcc/resident_moves/things_shared.py) with the city’s own prop kit and wearing the residents’ own cloth, wood, rope and clay. Slot 3 of mesh custom primitive data holds the resident’s number while load and tools are set aside, and their vertices then fold away in the [cloth and torn-hem surfaces](../tools/ue_import/resident_fits/README.md#load-and-tools-set-aside). At 0 the surfaces show what they showed before. The delivered meshes stay byte-identical. Record: [things.json](../Staging/Characters/Residents/things.json) with the hash of every source and asset. Rebuild with `python -B tools/dcc/resident_moves/things_meshes.py`.

**ART-050 · Ordinary residents and visitor looks, 30 December 2026.** Original project work derived from the same 24 rights-cleared studies as ART-045. The [outfits](../tools/shuangjin/population/look_outfits.py) and [city finish](../tools/ue_import/resident_wardrobe.py) reuse the delivered geometry, hair cards, loads, paint and clips. The [paint labels](../tools/shuangjin/residents/garment_masks.py) use the first-pass bind meshes and the second-pass painter. [Panel offsets](../tools/shuangjin/residents/garment_charts.py) come from the named garment pieces in the second-pass Blender files. Derived files live in [Residents](../Staging/Characters/Residents), apart from both pinned deliveries. Each `T_SJ2_<Key>_Garment` is an untagged 2048 px RGB weight map imported as linear masks. The four game parents (Body, Tile, Card and Lock) and their instances use [mesh slots 12–25](../docs/specs/v0.4.0-technical-spec.md#10-permanent-looks) for looks. Slots 0–11 retain the standing and movement controls. No external artwork, new models or Tripo credits. See [reproduction and review](../docs/reviews/v0.4.0-looks/README.md).

## Hua Yan on foot · 26 December 2026 · `v0.3.0`

**ART-043 · Hua Yan, playable model.** `SK_HuaYan`, `SKEL_HuaYan`, `PHYS_HuaYan`, 13 approved textures, one added mask and 14 materials in `Content/Characters/HuaYan`. The mask, `T_HuaYan_Worn_MSK`, tells worn pieces and hair ornaments from skin and hair, so that they keep the approved shine. Made from the approved [Shuangjin study](Characters/Shuangjin/README.md#hua-yan) (the pinned current-baseline Hua Yan study, separate from the unreviewed `SK_SJ2_25_HuaYan` study in `ShuangjinR2`), a Tripo Studio model finished by hand in this project ([source ledger](Characters/Shuangjin/HuaYan/ledger.json)). The owner confirmed the Tripo rights for Hua Yan on 26 December 2026. Outfit, jewellery, ornaments and textures are identical to the study. Changed for the game: 40 joints and new weights for the loose hair, and weights that keep the sandals on the feet, which the owner allowed on 26 December 2026. The owner also allowed a local hip and upper-thigh weight repair on 28 December. It uses the same skeleton and leaves the mesh at rest unchanged. The [costume proof](Characters/HuaYanHero/costume_proof.json) lists every difference. Editable rig: [SK_HuaYan.blend](Characters/HuaYanHero/SK_HuaYan.blend). Exports: [Staging](../Staging/Characters/HuaYan/). Tools: Blender 5.2.5, Python 3.12 with NumPy, SciPy and Pillow, Unreal 5.8.4. Rebuild steps: [README](../tools/dcc/hero/character/README.md). No Tripo credits were used for this version.

**ART-044 · Movement clips.** 32 clips, `A_HuaYan_*`, 60 fps. Made from 11 takes of the Open Motion Project by ACCAD/The Ohio State University, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), read 26 December 2026. Retargeted, cut, blended, mirrored where stated, re-timed and given new footfalls. IdleShift, the four turns on the spot, JumpRiseStand, Fall and Land are keyed by project script over the idle, and JumpRunL and JumpRunR over the jog. In every other clip the arms, hands and shoulders are keyed by project script. The [ledger](Animation/HuaYan/ledger.json) lists each take, its hash and where it is used. See the [rebuild instructions](Animation/HuaYan/README.md). Commercial use and redistribution are allowed with credit, which ships in [the notices](../Build/Notices/NOTICES.txt).

## Shuangjin · Atmosphere · 26 December 2026 · `v0.2.22-atmosphere`

ART-042 retains the rights and original sources listed below. The [cloud material](../tools/shuangjin/engine/sky_material.py) projects the existing cloud noise over the port and lights the banks from the sun and moon. The [rain recipe](../tools/shuangjin/engine/particles.py) changes the size, opacity and near fade of the city's sheltered rain. Rebuild both with `python tools/shuangjin/engine/run.py weather,inspect`. The [city profile](../Content/Data/Crossings/Atmosphere.json) supplies the light, air and shadow colours. No new external assets enter the game.

## Shuangjin · Two Crossings · 25 December 2026 · `v0.2.21-claude`

**Rights.** ART-034 through ART-042 are original project work for commercial use and redistribution with *The Winds of Murim* under [ART-RULE-003](../docs/decisions.md#art-sourcing-rules). The builders in [tools/shuangjin](../tools/shuangjin/) generate the new port from the [measured plan](../docs/atlas/cities/shuangjin/architecture.md) and [survey](Shuangjin/Crossings/city.json). The sky and particles also use existing project assets in `/Game/VFX`, including cloud noise, seasonal sprites, smoke, hearth and beacon effects. Their sources are recorded in `engine/sky_material.py`, `engine/particles.py` and `engine/assemble.py`.

The two *Phantom Blade Zero* frames in `docs/references/visual-fidelity/` guided composition, light and air. They are reference only. Nothing was sampled, traced or extracted from them, and they ship nowhere.

**Staged inventory.** Each of the 18 [manifests](../Staging/Crossings/Manifest/) lists a mesh group. Each row names one FBX under `Staging/Crossings/Meshes/<Group>` and its matching package under `Content/Shuangjin/Meshes/<Group>`. The triangle column counts each source once. At the second assembly of 26 December 2026 the city accounts for 52,563,315 triangles. The total below includes the import test. See the [city census and map inspection](Shuangjin/CITY_PROGRESS.md#shuangjin-v0221-claude--two-crossings) for placements and verification.

| Art | Group | Meshes | Triangles | Builder under `tools/shuangjin/` | Content |
|---|---|---:|---:|---|---|
| ART-034 | `Terrain` | 136 | 1,369,943 | `survey/terrain.py` | Ground cut along every street, court, terrace and bank |
| ART-034 | `Vista` | 51 | 748,528 | `nature/vista.py`, `nature/trees.py` | Near land, three ridge layers, Lantern Ward, Goldrice paddies and road, distant junks and trees |
| ART-035 | `Bridges` | 4 | 656,268 | `infra/bridges.py` | Freight bridge piers and timber deck, pilgrim arch body and deck |
| ART-035 | `Quays` | 37 | 1,656,838 | `infra/banks.py` | Quay faces, bank footings, seven piers, slip, haul steps and teahouse landing |
| ART-035 | `Walls` | 66 | 8,154,738 | `infra/walls.py`, `infra/stone.py` | Retaining masonry, stepped bank wall, court walls and the round moon opening |
| ART-035 | `Streets` | 112 | 9,890,022 | `infra/streets.py` | Individually laid paving, stairs, kerbs and drains |
| ART-036 | `Houses` | 205 | 20,862,222 | `arch/make_houses.py`, `arch/{houses,roofs,joinery,weather}.py` | 197 ordinary buildings and 8 open-air sheds in six families |
| ART-036 | `Doors` | 18 | 31,632 | `arch/doors.py` | Plank, lattice, shutter, sliding and gate leaves |
| ART-037 | `Landmarks` | 31 | 2,848,138 | `arch/landmarks/build.py` | Den, warehouse, Customs House, Guildhall, Teahouse, Martial Hall, shrine and signal tower |
| ART-038 | `Works` | 18 | 290,480 | `infra/works.py` | Hoist, sling rack, scale, capstan, both public galleries, well and orchard rill, including two water surfaces |
| ART-038 | `Boats` | 4 | 95,744 | `infra/boats.py` | Skiff, lighter, junk and ferry |
| ART-039 | `Plants` | 280 | 2,982,548 | `nature/{trees,undergrowth,creeper_bl}.py` | Trees, shrubs, ferns, grass, reeds, garden rows, pots, litter and 208 ivy meshes fitted to masonry and rock |
| ART-039 | `Rocks` | 40 | 2,072,626 | `nature/{rocks,cliffs}.py` | 21 cliff faces cut to the banks, boulders, riprap, scree and tidal rock |
| ART-040 | `Furniture` | 114 | 170,339 | `dressing/build_props.py`, `dressing/props/` | Beds, counters, cabinets, tables, lamps and training gear |
| ART-040 | `Trade` | 143 | 376,524 | `dressing/build_props.py`, `dressing/props/` | Tools, stock and work in progress |
| ART-040 | `Street` | 108 | 217,333 | `dressing/build_props.py`, `dressing/props/` | Awnings, signs, lanterns, laundry, carts and net gear |
| ART-041 | `Engine` | 1 | 139,392 | `engine/water_mesh.py` | Water sheet |
| None | `Proof` | 1 | 132 | `engine/axis_mesh.py` | Axis marker for the import test. Never placed in the city. |
| | **Total** | **1,369** | **52,563,447** | | |

| Art | Other work | Count | Builder under `tools/shuangjin/` | Source or use |
|---|---|---:|---|---|
| ART-041 | `Content/Shuangjin/Textures` | 157 | `surface/build_textures.py`, `surface/sets_*.py`, `nature/atlas.py`, `surface/shelter.py` | 156 procedural PNGs from `Staging/Crossings/Textures` plus `T_SJ_Shelter` baked from the map |
| ART-041 | `Content/Shuangjin/Materials` | 64 | `surface/build_materials.py` | 12 project materials and 52 instances |
| ART-042 | Light rows | 459 | `dressing/lights.py`, `infra/build.py`, `arch/landmarks/build.py` | Assembly omits 16 city fills and places 443 practical lights, including 26 with shadows |
| ART-042 | Effect rows | 279 | `engine/tables.py`, `engine/assemble.py` | Splitting angled strips produces 631 entries, comprising 5 flames and 626 sites in 40 batches |
| ART-041, ART-042 | `Content/Shuangjin/Engine` | 40 | `engine/sky_material.py`, `engine/particles.py`, `engine/import_assets.py` | 11 Niagara systems, 14 city materials and instances, 15 import stand-ins |

**Reconciliation, 25 December.** The 184 `SM_Ivy_*` meshes replace the six unlisted climbers from the first inventory. The retaining walls now include `SM_Retaining_04_06`. After reimporting the 31 revised street, quay, bridge and ivy meshes, all 1,340 city meshes matched the source and settings signatures in the local ledger for [import revision 6](../tools/shuangjin/engine/import_assets.py). All 6,389 slots resolved to existing materials. The saved map used no stand-ins.

**Reconciliation, 26 December.** The second assembly found all 1,368 city meshes current. New sources are two door leaves, two wall meshes and 24 ivy meshes. The ivy set now has 208 meshes, some kept without a placement. All of it is original work by the same builders.

**Review.** [Art review 1](../docs/reviews/v0.2.21-claude/art-review-1.md) failed Stages A and B and deferred Stage C. [Art review 2](../docs/reviews/v0.2.21-claude/art-review-2.md) failed Stage B. The [form review](../docs/reviews/v0.2.21-claude/form-review.md) is provisional. The [production review](../docs/decisions.md#visual-production-contract) remains open.

**[Geometry budget](../docs/specs/v0.2.21-claude-build-contract.md#geometry-rules) exceptions.** Of 205 meshes in `Houses`, 127 ordinary buildings and the D1-03 shed exceed 90,000 triangles. The largest is `SM_House_D3_34` at 171,048. Across `Furniture`, `Street` and `Trade`, 22 props fall below 300 triangles. Two court trees fall below 15,000 and `SM_Tree_Camphor_A` reaches 60,507 against the 60,000 upper target.

## Shuangjin hillside districts · `v0.2.18c` · offline production

Original project assets for commercial use and redistribution with *The Winds of Murim*. Authored in the project’s Blender 5.2 builders. The district boards and prior captures guide the construction and do not supply textures or geometry. Engine import is complete. Visual acceptance is pending.

| Art | Source and staged design | Where it appears | Materials and authorship |
|---|---|---|---|
| ART-022 | `tools/dcc/build_shuangjin_kits.py` → `Staging/Meshes/Shuangjin/Kits/SM_Kit_D5_03.fbx` through `SM_Kit_D5_10.fbx` and `SM_Kit_D6_03.fbx` through `SM_Kit_D6_10.fbx` | Upper floors of 85 terrace houses and 26 headland houses at the opening census. Six designs have courts. | Mortised head timbers, corner posts shared by two guard rails, stepped gate beams and tiled entrance hips fitted to each return wall. Reuses the six shell slots for timber, dry timber, limewash, stone, roof tile and lattice. Lot pivots, wall limits and sockets stay fixed. |
| ART-022 | `tools/dcc/build_shuangjin_kits.py` and `shuangjin_common.py` → `SM_Kit_D5_07`, `SM_Kit_D6_07` in the same kit folder | Both flights in eleven D5 terrace houses and two D6 headland houses | Original 15th-rise turning deck, trimmers, skirting boards, stringers, guard and rear post. The three-storey houses retain their exterior joinery, floor heights and materials. |
| ART-026, ART-028, ART-030 | `tools/dcc/build_shuangjin_interiors.py`, `regions/shuangjin/d5/subzone_a.py` and `tools/ue_import/{import_shuangjin_assets,assemble_shuangjin}.py` → `Staging/City/Rooms` and both district placement tables | Shelves, workbenches and their contents in the stair bays. Three terrace braziers have space on all four sides. | Reused the issued designs, textures and finishes. Reset 81 object transforms including six fixtures without changing their owners, variants or supports. |
| ART-020 | `tools/terrain/generate_shuangjin_terrain.py` → `Staging/Terrain/T_Shuangjin_H16.png` and the Cavity, InteriorDry, PavingExclude and Puddle masks | Shrine East Cross and the south headland between (106, 227) and (139, 252) metres | Fitted four building pads, two lower aprons and their shoulders to the issued terrain. Same terrain graph, controls, sea level, 1009-square grid and seed. The two displaced rocks use the existing boulder design. |
| ART-020 | `tools/dcc/build_shuangjin_world_infra.py` and `regions/shuangjin/d6/crest.py` → `Streets/SM_Street_D6_Connections.fbx` | The junction, all four landings, side work bays, sea parapet and 16 stone treads | Cut the crossing flags to the returning stair. The street retains its stone, timber, masonry, wear and curved flagstone slots. |
| ART-022 | `tools/dcc/build_shuangjin_kits.py` and `regions/shuangjin/d6/crest_houses.py` → `Kits/SM_Kit_D6_11.fbx` through `_14` | `BLD_D6_034` votive workshop, `035` tea room, `036` scripture archive, `037` incense shop | Original single-storey frames, plaster gables, inset lights, eaves, stone shoes, carved and painted screens. The fourth house has a fitted cane mat and a round back light. Reused the six kit materials. |
| ART-027 | `tools/dcc/build_shuangjin_doors_props.py` and `regions/shuangjin/d6/crest_work.py` → `Props/SM_Trade_CrestWork_01.fbx` through `_07` and `SM_Trade_CrestSign_01.fbx` through `_03` | Votive stand and paper frames at 034, tea bench and wash tubs at 035, sandal rack at 036, shavings and cut stock at 037. Hanging signs at 034, 035 and 037 | Original folded offerings, woven shoes, turned vessels, split billets, pegged boards and sign carriers. Reused timber, trade and street dressing atlases. The three medallions use the existing lettering atlas for 福, 茶 and 香. |
| ART-026 | `tools/dcc/build_shuangjin_interiors.py` and `regions/shuangjin/d6/{crest_craft,crest_rooms}.py` → `Interiors/SM_Int_CrestCraft_01.fbx` through `_13`, `Staging/City/Rooms` and `Placement_D6` | Paper counter, relief block and stock case at 034. Kettle stand, seat and pilgrim pack at 035. Press and scripture case at 036. Balance, display, counter, mortar and drying frame at 037. | Original fitted timberwork, folios, paper flowers, brass fittings, glazed ware, folded cloth, lidded jars and hanging balance. Reused dry furniture, household and textile/ceramic materials. The heated cup outside and the kettle inside share the existing cooking motion family. |
| ART-020 | `tools/terrain/generate_shuangjin_terrain.py` → `Staging/Terrain/T_Shuangjin_H16.png` and the Cavity, InteriorDry and Puddle masks | D5 south orchard, gate, crest arcade and tea landing | Lowered the bank at 149 height samples and regenerated the masks from the terrain and cover volumes. The paving exclusion raster remains unchanged. |
| ART-020 | `tools/dcc/build_shuangjin_world_infra.py` and `regions/shuangjin/d5/orchard_walk.py` → `Streets/SM_Street_D5_Connections.fbx` | South Orchard Cross, Upper Ridge Hutong, South Terrace Crest and adjacent house sills | Original stone beds, gate steps, timber guards, seat and foundations. Used the city’s existing soil as the sixth material. The planting plan in `tools/ue_import/assemble_shuangjin.py` reseats one existing bamboo clump on the raised bed. |
| ART-027 | `tools/dcc/regions/shuangjin/d5/persimmon.py` → `Props/SM_Trade_Persimmon_01.fbx` through `_04` | Eight trees at the picking fork, shrine and moon gate | Original bent trunks, branching crowns, folded leaves, calyces and lobed fruit. Wind weights run from the petioles to the tips. All 15 harvest designs use the original timber, trade and household materials. |
| ART-027 | `tools/dcc/regions/shuangjin/d5/orchard.py` → `Props/SM_Trade_Orchard_01.fbx` through `_05` | Nineteen plantings and water jars beside the route | Original heads of greens, chrysanthemums, trained gourds, onions, herbs and glazed earthenware. Their roots and bases use the soil and paving heights of the individual beds. |
| ART-027 | `tools/dcc/build_shuangjin_doors_props.py`, `regions/shuangjin/d5/{harvest,orchard_sites}.py` → `Props/SM_Trade_Harvest_01.fbx` through `_06` and `Staging/City/Placement_D5` | Picking and carrying at the lower fork, sorting and drying at the upper landing | Original tripod ladder, bound panniers, slicing trays, workbench, drying rack and covered sieves. The 34 placements share the shrine and gate anchors. No new texture files. |
| ART-020 | `tools/dcc/build_shuangjin_world_infra.py` → `Streets/SM_Street_D5_Connections.fbx` | Middle Terrace Hutong from the well to the cloister | Three new courses of flagstones and a slatted mat at the open workshop. Turned the curb between the cloister column and the neighbouring sill. Retained the terrain and the existing six street materials. |
| ART-026 | `tools/dcc/build_shuangjin_interiors.py` and `regions/shuangjin/d5/{weaving,silk_shop,weaver_rooms}.py` → `Interiors/SM_Int_Weaving_01.fbx` through `_06`, `SM_Int_SilkShop_01.fbx` through `_07`, `Staging/City/Rooms` and `Placement_D5` | `BLD_D5_103` weaver and `BLD_D5_054` cloth merchant | Original loom, wheel, bobbins, swift, hank rail, basket, measuring counter, stock, shears, display racks, plum embroidery frame and coffer. Reused the furniture wood, textile and textile/ceramic atlases with dry interior bindings. |
| ART-027 | `tools/dcc/build_shuangjin_doors_props.py` and `regions/shuangjin/d5/silk_banners.py` → `Props/SM_Trade_SilkBanner_01.fbx` and `_02` | The two recessed bays facing the well lane | A shuttle and a five-loop plum knot on stretched cloth held by rigid battens. Reused timber, trade and textile materials. |
| ART-022 | `tools/dcc/build_shuangjin_kits.py` and `regions/shuangjin/hill_walls.py` → `Kits/SM_Kit_D5_01.fbx` through `_10` and `SM_Kit_D6_01.fbx` through `_10` | 112 terrace and 33 headland houses | Recessed the backing under the stone course. Cut seats for the corner posts and fitted the party walls of `_03` and `_04` with staggered ashlar, pegs, braces and blind screens. Reused the existing timber, limewash and ashlar sheets. |
## Shuangjin Guild Quarter and Lantern Street · 24 December 2026 · `v0.2.18b`

All models below are original project work for commercial use and distribution with *The Winds of Murim*. The project boards guide composition and construction. No external models or texture images were added.

The UE import refreshed 123 meshes, five city textures and the Core copy of the interior dry mask. The new dry textile and trade instances use the existing detail plates. On `SM_Trace_Wear_42` and `SM_Trace_Wear_44`, the binding pass checks all three render LODs for zero tangents. If needed it bakes the two reductions before rebuilding tangents with UE’s built-in method. Reopened triangle positions and UVs matched the original reductions on both mats.

### Lantern makers’ court

The D4 workrooms use DEC-163 C and the DEC-125 street and counter boards. `tools/city/shuangjin_lantern_court.py` sets the plots along the north crossing. `tools/dcc/regions/shuangjin/d4/court_stones.py` turns the approaches around the shoulder below the writing house, press and bakery. `court_joinery.py` sets the balconies, trade windows, screens and service shelf. `shop_boards.py` builds the suspended boards. All measurements below are in centimetres. The paths start under `Staging/Meshes/Shuangjin/`.

| D4 premises | ART-022 shell in `Kits/` and footprint | ART-027 sign in `Props/` and span | Window facing the workbench |
|---|---|---|---|
| 065 · lantern maker and family | `SM_Kit_D4_11` · 900 × 880 | `SM_Trade_Sign_57` · 76 × 12 × 143 | Suspended lantern frames |
| 066 · sign writer, private lessons and lodging | `SM_Kit_D4_12` · 780 × 832 | `SM_Trade_Sign_58` · 116 × 14 × 89 | Bamboo on stretched paper |
| 067 · paper press | `SM_Kit_D4_13` · 636 × 528 | `SM_Trade_Sign_59` · 76 × 16 × 99 | Drying sheets held by six clips |
| 068 · rice cake kitchen | `SM_Kit_D4_14` · 660 × 612 | `SM_Trade_Sign_60` · 56 × 10 × 148 | Five-petal grille |
| 069 · tea room and lodging | `SM_Kit_D4_15` · 740 × 700 | `SM_Trade_Sign_61` · 102 × 14 × 82 | Staggered split-cane blinds |
| 070 · landscape painter and loft | `SM_Kit_D4_16` · 560 × 820 | `SM_Trade_Sign_62` · 49 × 9 × 150 | Mountain, river and rising moon |

The kits pivot at finished grade. The writing house has three levels, with its second flight stacked above the first. The painter’s flight climbs in the opposite direction to keep the narrow party wall free of projections. Each flight rises 360 in twenty steps. The tea room has two slate outlets on the rear gutter. The painter’s house repeats its mountain and moon grille in a small ridge seal between the stepped firebreaks. All signs pivot at `Suspension`. The six marks sit on both sides of the boards or cloth, with a separate UV orientation for each face. The lettering uses the existing `LetteringClamp` plate.

`atelier.py` selects the original ART-026 models in `Interiors/` from `paper_trades.py`, `court_household.py`, `ink_studio.py` and `court_kitchen.py`. The first and last material slots are `FurnitureWoodWrapDry` and `TextilesCeramicsClampDry`. The middle slot uses `JoineryClampDry`, `TradeClampDry` or `TextileClampDry`. `court_mats.py` supplies the ART-030 coverings in `Details/`. Each has one dry textile slot except 40, which uses `HouseholdClampDry`. These sit on the boards without collision. Both families have a bottom-centre pivot and `Support` and `Top` sockets. `court_rooms.py` fits the eleven rooms. `subzone_a.py` seats the matching tray on the kitchen shelf at `CakeWindow_Rice`.

Locations use the building number and one-based room number. For example, 066.2 is the private study above the sign writer.

| Design | Use | Span | D4 locations |
|---|---|---|---|
| `SM_Int_Atelier_01` | Openwork lamp counter with bamboo drawers | 158 × 78 × 94 | 039.1, 065.1 |
| `SM_Int_Atelier_02` | Eight-sided festival lantern with a lotus foot | 45 × 42 × 72 | 039.1, 065.1 |
| `SM_Int_Atelier_03` | Round bamboo lamp frame on the splitting jig | 74 × 43 × 48 | 054.1, 065.1 |
| `SM_Int_Atelier_04` | Lantern rack under a carved cloud rail | 176 × 68 × 194 | 065.1 |
| `SM_Int_Atelier_05` | Low frame maker's bench with a rush seat | 112 × 38 × 45 | 039.1, 054.1, 056.1, 065.1, 066.2 |
| `SM_Int_Atelier_06` | Household table with a recessed red apron | 175 × 76 × 77 | 053.1, 065.2, 068.1 |
| `SM_Int_Atelier_07` | Evening rice tray and two settings | 81 × 47 × 26 | 065.2 |
| `SM_Int_Atelier_08` | Calligrapher's counter with paper drawers | 172 × 68 × 98 | 066.1 |
| `SM_Int_Atelier_09` | Brush and fresh ink beside an open album | 78 × 46 × 10 | 066.1, 066.2 |
| `SM_Int_Atelier_10` | Suspended brushes and ink stick stand | 54 × 33 × 57 | 039.1, 066.1 |
| `SM_Int_Atelier_11` | Display screen with narrow bamboo scrolls | 151 × 43 × 195 | 066.1, 066.2 |
| `SM_Int_Atelier_12` | Pigment drawers and cubbies for seals | 108 × 48 × 179 | 066.1, 066.3, 070.1 |
| `SM_Int_Atelier_13` | Lattice daybed with a rolled summer cover | 194 × 98 × 158 | 065.2, 066.3 |
| `SM_Int_Atelier_14` | Brass mirror on an open comb box | 75 × 37 × 61 | 066.3, 069.2 |
| `SM_Int_Atelier_15` | Double rail with drying sheets of handmade paper | 150 × 45 × 184 | 067.1 |
| `SM_Int_Atelier_16` | Timber screw press with layered paper felts | 127 × 68 × 164 | 067.1 |
| `SM_Int_Atelier_17` | Pulp vat with a lifted screen and deckle | 118 × 65 × 79 | 067.1 |
| `SM_Int_Atelier_18` | Corded paper stacks and bone folder | 64 × 39 × 24 | 039.1, 053.1, 054.1, 065.1, 066.1, 067.1, 070.1 |
| `SM_Int_Atelier_19` | Blossom rice cakes on a woven cooling tray | 78 × 48 × 20 | 053.1, 068 hatch, 068.1 |
| `SM_Int_Atelier_20` | Stacked bamboo steamers under an offset lid | 66 × 52 × 55 | 068.1 |
| `SM_Int_Atelier_21` | Carved pastry mould, rolling pin and dough board | 85 × 49 × 25 | 053.1, 068.1 |
| `SM_Int_Atelier_22` | Rice bins with fitted lids, measure and scoop | 139 × 76 × 125 | 068.1 |
| `SM_Int_Atelier_23` | Tea counter with two levels of caddies | 173 × 68 × 99 | 069.1 |
| `SM_Int_Atelier_24` | Celadon tea set and loop-handled kettle | 71 × 43 × 36 | 069.1 |
| `SM_Int_Atelier_25` | Curved-back tea chair with a woven seat | 51 × 47 × 85 | 053.1 ×2, 065.2 ×2, 066.1, 069.1 ×2, 070.2 |
| `SM_Int_Atelier_26` | Tea shelf with a scalloped valance and lidded jars | 146 × 49 × 166 | 069.1 |
| `SM_Int_Atelier_27` | Standing river painting in a lacquered frame | 113 × 46 × 189 | 070.1, 070.2 |
| `SM_Int_Atelier_28` | Painter's long table with a split stretcher | 176 × 72 × 79 | 039.1, 066.2, 070.1 |
| `SM_Int_Atelier_29` | Painted scrolls rolled into clay jars | 119 × 48 × 149 | 066.2, 070.1 |
| `SM_Int_Atelier_30` | Shell palette with pestle and mineral colours | 64 × 42 × 18 | 039.1, 070.1 |
| `SM_Int_Atelier_31` | Narrow painter's berth with under-bed linen drawers | 197 × 74 × 72 | 070.2 |
| `SM_Int_Atelier_32` | Hawthorn and golden fruit skewers in a fan stand | 70 × 38 × 82 | 003.1 |
| `SM_Int_Atelier_33` | Stepped tray of peach and persimmon sweets | 74 × 39 × 31 | 003.1, 053.1 |
| `SM_Int_Atelier_34` | Sugar cupboard with cones, packets and compotes | 132 × 54 × 196 | 003.1, 053.1 |
| `SM_Int_Atelier_35` | Sugar slab with cut strips and a copper pan | 82 × 49 × 26 | 003.1 |
| `SM_Int_Atelier_36` | Divided gift case with an open silk lid | 88 × 48 × 26 | 053.1 |
| `SM_Int_Atelier_37` | Pastry counter with covered baskets and a scalloped rail | 148 × 69 × 96 | 003.1, 053.1 |
| `SM_Int_Atelier_38` | Red carp lantern on a low bamboo arch | 105 × 40 × 82 | 054.1 |
| `SM_Int_Atelier_39` | Two suspended carp lanterns over folded paper | 132 × 56 × 198 | 039.1 |
| `SM_Int_Atelier_40` | Tied splints and unfinished lantern hoops on a peg board | 78 × 43 × 46 | 039.1, 054.1 |
| `SM_Int_Atelier_41` | Double lotus lantern on a fluted pedestal | 49 × 39 × 65 | 039.1, 054.1 |
| `SM_Int_Atelier_42` | Indigo display frame with paired palace lamps | 135 × 54 × 196 | 054.1 |
| `SM_Int_Atelier_43` | Noodle drying frame with two rows of strands | 132 × 54 × 197 | 056.1 |
| `SM_Int_Atelier_44` | Celadon noodle bowl, pickles and chopsticks | 77 × 41 × 23 | 056.1 |
| `SM_Int_Atelier_45` | Noodle cutting board, rolling pin and portion coils | 85 × 51 × 24 | 056.1 |
| `SM_Trace_Wear_39` | Blue lamp-shop mat with a lotus-roundel border | 194 × 580 × 0.7 | 054.1, 065.1 |
| `SM_Trace_Wear_40` | Reed runner with an ink-brush binding | 194 × 500 × 0.7 | 003.1, 039.1, 066.1 |
| `SM_Trace_Wear_41` | Drying mat in the north paper room | 180 × 314 × 0.7 | 056.1, 067.1 |
| `SM_Trace_Wear_42` | Gold bakery mat with flower knots | 192 × 330 × 0.7 | 068.1 |
| `SM_Trace_Wear_43` | Celadon tea-house runner with a cup motif | 186 × 492 × 0.7 | 053.1, 069.1 |
| `SM_Trace_Wear_44` | Indigo runner with twin fern fronds for the painter | 192 × 528 × 0.7 | 070.1 |

Rebuild the city layout and terrain, then regenerate the catalog. Use the Blender 5.2 builders `build_shuangjin_kits.py`, `build_shuangjin_doors_props.py`, `build_shuangjin_interiors.py` and `build_shuangjin_details.py` with `--only` and the stems above. Rebuild `SM_Street_D4_Connections` through `build_shuangjin_world_infra.py`. Refresh room applications, the placement tables and offline assembly plan. `tools/art/test_shuangjin_d4_court.py`, `test_shuangjin_d4_court_ground.py` and `test_shuangjin_d4_court_interiors.py` reopen the staged assets, including the moving doors and the six rear window openings.

### North lantern crossing

Five open shops use the same palette as Lantern Court. `cross_shops.py` fits the street level at 003 (sugar and hawthorn), 039 (lotus lamps), 053 (pastry parcels), 054 (carp lanterns) and 056 (noodles). The hoop jig and cooling slab occupy the low bays beneath two flights. The narrow counters face the aisle so the work remains visible from the street. `atelier.py` selects 32–37 from `sugar_shop.py`, 38–42 from `lantern_shop.py` and 43–45 from `noodle_shop.py`. Rebuild with the interiors builder, refresh the room applications and placement tables, then run `tools/art/test_shuangjin_d4_cross_shops.py`. See the D4 table above for the placements shared with the court.

The ART-020 north walk uses the existing `SM_Street_D4_Connections` export and local materials. `tools/dcc/regions/shuangjin/d4/lantern_cross.py` fits the open thresholds of 053, 054 and 056, the header at 040 and the return to the osmanthus counter at `STL_D4_044`. The dark strips use the roof-tile wrap for their fired surfaces. Each pale lozenge is set into the strip. Run the street builder below and check the resulting FBX with `tools/art/test_shuangjin_d4_lantern_cross.py`.

`tools/ue_import/assemble_shuangjin.py` fits the existing `LNK_D4_TeahouseRidgeLane_Arc_0_3_Left` stay to the near ridge finial at 056, keeping the lanterns at their original station. Refresh the offline site plan with the street. The street and stay use the existing catalog and placement IDs.

### Martial Hall forecourt

`tools/dcc/regions/shuangjin/d4/martial_approach.py` supplies the fitted ART-020 stair, raking stones, guardian plinth and two raised returns at `HUB_D4_03`. The grade and the west sill of the hall set the nine rises. The steps reuse the long fifth slab in `T_SJ_CurvedFlagstone` with dressed edges. The masonry wrap faces the retaining wall. The local study is DEC-163 D4 C.

Rebuild `Staging/Meshes/Shuangjin/Streets/SM_Street_D4_Connections.fbx` with the Blender 5.2 builder `tools/dcc/build_shuangjin_world_infra.py` and `--only SM_Street_D4_Connections`. The existing `Street_D4` placement, world pivot, six material slots and all sill sockets are retained. The installed cuts for 37 stone beds at 21 D4 pitches live in `tools/dcc/regions/shuangjin/d4/courses.py`. These preserve the stonework when the removable stock changes. Check the assembled gate, side walks and stone bearings with `tools/art/test_shuangjin_d4_approach.py`.

The stone guardian at `CONN_D4_052` is an original D4 carving. `tools/dcc/regions/shuangjin/d4/guardian.py` supplies the turned head, overlapping mane, brocade ball, pendant and scroll plinth. The relief uses the existing `T_SJ_ConnectiveStone` atlas. The bell and inlaid eyes use `T_SJ_Joinery`, with a weathered timber toggle. The model retains the original bearing, pivot, two collision boxes, three material slots and `Foot` socket.

Rebuild `Staging/Meshes/Shuangjin/Connectives/SM_Conn_CivicFocal_04.fbx` (ART-033, 100 × 145 × 165 cm) through `tools/dcc/build_shuangjin_connectives.py` with `--only SM_Conn_CivicFocal_04` in Blender 5.2. Check the carving, stepped wall recess, bearings and both return walks with `tools/art/test_shuangjin_d4_guardian.py` and `tools/art/test_shuangjin_d4_approach.py`.

### D3 party houses

`tools/dcc/regions/shuangjin/d3/party_stairs.py` supplies inset stone joints, the timber foot post on its stone base, a raised grip, pegged balusters and the bearers under the lower flight. The keys in the 16 mm joints stop 18 mm short of both wall faces. The houses retain their existing collision, door mounts, material slots and party wall planes.

| Revised ART-022 kit | D3 buildings |
|---|---|
| `SM_Kit_D3_03` | 007, 018, 024, 026, 028, 038, 044, 049 |
| `SM_Kit_D3_04` | 003, 009, 019, 027, 040, 046 |

Use Blender 5.2 and `tools/dcc/build_shuangjin_kits.py --only SM_Kit_D3_03 SM_Kit_D3_04`. The FBXs live in `Staging/Meshes/Shuangjin/Kits/`. Check the stone faces, exact party boundaries and walking section with `tools/art/test_shuangjin_d3_architecture.py`. The broker and guild tests check the fitted rooms around those flights.

### Broker stairs and guild windows

Six D3 offices have individual counters, cabinets and woven floor pieces. The four deep offices at 003, 007, 044 and 046 keep a two-metre turning space at the foot of the stairs. The workbenches sit under the higher end of each flight. At 046 the packing clerk also uses the low rush bench `SM_Int_Atelier_05` from the D4 table. The two shorter offices use their back walls for express parcels at 041 and travel permits at 052.

The sources under `tools/dcc/regions/shuangjin/d3/` are `broker_counters.py` and `guild_cabinets.py` for ART-026 in `Interiors/`, and `guild_runners.py` for ART-030 in `Details/`. All dimensions are in centimetres. The counters and cabinets each have one collision box. The 7 mm weaves lie on the floor without collision.

| Design | Size | Ground floor | Purpose |
|---|---|---|---|
| `SM_Int_Registry_24.fbx` | 119 × 44 × 96 | D3 003 | Freight counter with a brass river apron and receipt trays. |
| `SM_Int_Registry_25.fbx` | 119 × 44 × 96 | D3 007 | Tariff counter with a coin grille and two weight drawers. |
| `SM_Int_Registry_26.fbx` | 119 × 44 × 96 | D3 044 | Bookmatched tea counter with woven sample baskets. |
| `SM_Int_Registry_27.fbx` | 119 × 44 × 96 | D3 046 | Cloth broker’s counter with swatches on two rails. |
| `SM_Int_Registry_28.fbx` | 119 × 44 × 96 | D3 041 | Express window with tied mail and a scalloped valance. |
| `SM_Int_Registry_29.fbx` | 119 × 44 × 96 | D3 052 | Pass office counter with six stamp drawers. |
| `SM_Int_Registry_30.fbx` | 133 × 53 × 198 | D3 003 | Freight archive with ribbon files and paired chests. |
| `SM_Int_Registry_31.fbx` | 134 × 54 × 198 | D3 007 | Tariff sample cabinet with paired tea caddies and scales. |
| `SM_Int_Registry_32.fbx` | 136 × 55 × 198 | D3 044 | Charter shelf with a fan of bamboo tally slips. |
| `SM_Int_Registry_33.fbx` | 136 × 55 × 198 | D3 046 | Rack of hanging cloth lengths and bolt ends. |
| `SM_Int_Registry_34.fbx` | 136 × 55 × 198 | D3 041 | Express sorting wall with addressed bundles and route tabs. |
| `SM_Int_Registry_35.fbx` | 133 × 53 × 198 | D3 052 | Pass cabinet with a bank of seal boxes and rolled permits. |
| `SM_Trace_Wear_45.fbx` | 140 × 592 × 0.7 | D3 003 | River bends woven into a freight-office runner. |
| `SM_Trace_Wear_46.fbx` | 132 × 554 × 0.7 | D3 007 | Chain of square-holed coins at the appraisal desk. |
| `SM_Trace_Wear_47.fbx` | 132 × 576 × 0.7 | D3 044 | Paired tea leaves on the broker’s indigo strip. |
| `SM_Trace_Wear_48.fbx` | 142 × 616 × 0.7 | D3 046 | Striped pattern book in the cloth house. |
| `SM_Trace_Wear_49.fbx` | 174 × 308 × 0.7 | D3 041 | Winged dispatch mark on a short blue runner. |
| `SM_Trace_Wear_50.fbx` | 188 × 332 × 0.7 | D3 052 | Cinnabar seal and paired key borders at the permit desk. |

Use the same interior and detail builders as for the records offices. Refresh the room applications and D3 placements from `subzone_customs_ave.py`, `subzone_silver_exchange.py` and `subzone_guild_west.py`. Run `tools/art/test_shuangjin_d3_broker_stairs.py` to check the issued rooms, counter supports, entrances and stair turns.

### East guild walk

Five premises share the approach to the existing east terrace. `tools/city/shuangjin_east_rim.py` sets out their positions and uses. Rebuild the layout with `tools/city/build_layout.py`, then the catalog through `tools/dcc/shuangjin_common.py`. The project studies are DEC-163 D3 A and DEC-125 1B, 4B and 5B. The following paths are relative to `Staging/Meshes/Shuangjin/`. Dimensions are in centimetres.

| Building and use | ART-022 shell in `Kits/` | ART-027 sign in `Props/` | Sign span |
|---|---|---|---|
| D3 059 · manifest clerk | Existing `SM_Kit_D3_02` with folding shutters | `SM_Trade_Sign_52` · 舟, blue hanging cloth | 52 × 8 × 143 |
| D3 060 · bonded store and study | `SM_Kit_D3_11` · 960 × 1,036 footprint, sliding grille | `SM_Trade_Sign_53` · 茶行, tea board | 150 × 15 × 63 |
| D3 061 · weighing room and archive | `SM_Kit_D3_12` · 920 × 1,020 footprint, open arcade | `SM_Trade_Sign_54` · 舟行, freight board | 145 × 14 × 58 |
| D3 062 · courier | Existing `SM_Kit_D3_01` with inward leaf | `SM_Trade_Sign_55` · 南行, vertical cloth | 51 × 8 × 158 |
| D3 063 · council room and family lodging | `SM_Kit_D3_13` · 840 × 1,010 footprint, double doors | `SM_Trade_Sign_56` · 福, square plaque | 85 × 16 × 89 |

`tools/dcc/regions/shuangjin/d3/rim_joinery.py` provides the timber work and stair enclosures. The new kits use finished-ground pivots, floor sockets at 0 and 360, twenty 18 cm rises and box collision. `rim_signs.py` mounts the lettering on both faces. Both horizontal texts read right to left. The two banners use the existing fabric weights. All five signs pivot at `Suspension`. In Blender 5.2 use the exact stems above with `--only` on `build_shuangjin_kits.py` and `build_shuangjin_doors_props.py` respectively.

`rim_walk.py` fits the ART-020 approaches, gutter covers, threshold beds and loading stones to the old street. Use `tools/dcc/build_shuangjin_world_infra.py --only SM_Street_D3_Connections` for the single replacement in `Streets/`. The placement remains `Street_D3`. The terrain writer `tools/terrain/generate_shuangjin_terrain.py` updates the five foundation benches in `Staging/Terrain/T_Shuangjin_H16.png` and the existing `Mask_PavingExclude`, `Mask_InteriorDry`, `Mask_Cavity` and `Mask_Puddle` maps. The height grid stays at 1,009 × 1,009. The packed cover map stays at 2,048 × 2,048.

`rim_trades.py` supplies the following ART-026 designs in `Interiors/`. `rim_rooms.py` assigns them to eight rooms and places the street items. The balance, woodblock, tasting tray and chart sit on furniture. Each piece has box collision, a bottom-centre pivot and `Support` and `Top` sockets. Bind `FurnitureWoodWrapDry`, `JoineryClampDry`, `TextilesCeramicsClampDry` in order. The middle slot uses `TradeClampDry` on 13, 14, 15 and 17 and `TextileClampDry` on 22.

| Design | Span | Used at | Work and construction |
|---|---|---|---|
| `SM_Int_Registry_10.fbx` | 152 × 72 × 96 | D3 059 | Two-tray manifest counter with river tracery. |
| `SM_Int_Registry_11.fbx` | 66 × 44 × 32 | D3 059 | Inked woodblock, rubbing pad and half-lifted manifest. |
| `SM_Int_Registry_12.fbx` | 143 × 54 × 192 | D3 059 | Drying frame for fresh shipping receipts. |
| `SM_Int_Registry_13.fbx` | 190 × 94 × 194 | D3 060, 061 | Loading rack of locked and tagged tea chests. |
| `SM_Int_Registry_14.fbx` | 108 × 77 × 86 | D3 060, 061 | Open shipping chest of tea cakes and straw. |
| `SM_Int_Registry_15.fbx` | 142 × 63 × 117 | D3 061 | Equal-arm balance with a tea sample and graduated weights. |
| `SM_Int_Registry_16.fbx` | 194 × 84 × 93 | D3 061 | Brass-shod weighing counter with weights drawer. |
| `SM_Int_Registry_17.fbx` | 72 × 46 × 26 | D3 060, 061 | Split tea cakes, scoop and tasting tray. |
| `SM_Int_Registry_18.fbx` | 176 × 58 × 194 | D3 060, 061 upper | Tally cabinet with matched slips and archive rolls. |
| `SM_Int_Registry_19.fbx` | 174 × 74 × 157 | D3 062 | Courier carrying pole and two document panniers. |
| `SM_Int_Registry_20.fbx` | 192 × 88 × 80 | D3 063 | Guild council table with pierced stretchers. |
| `SM_Int_Registry_21.fbx` | 106 × 58 × 10 | D3 063 | Unrolled harbor chart and cargo markers. |
| `SM_Int_Registry_22.fbx` | 196 × 98 × 160 | D3 063 upper | Canopied daybed with a folded coverlet. |
| `SM_Int_Registry_23.fbx` | 152 × 44 × 16 | D3 059 window | Sliding document tray with stepped bearings and brass pulls. The two shoes rest at 102 and 104 cm on the existing sill. |

`matting.py` supplies three 7 mm ART-030 coverings in `Details/`. They use contact-plane pivots, the existing `TextileClampDry` atlas and no collision.

| Design | Footprint | Used at | Weave |
|---|---|---|---|
| `SM_Trace_Wear_36.fbx` | 186 × 342 | D3 059 | Twill runner at the printing bench. |
| `SM_Trace_Wear_37.fbx` | 192 × 578 | D3 061 | Indigo scale runner with opposed measuring bars. |
| `SM_Trace_Wear_38.fbx` | 168 × 460 | D3 063 | Red guild hall carpet with a pierced border. |

Rebuild the registry and covering stems with the same interior and detail builders as the records offices below. Regenerate room and placement tables after the meshes. `tools/art/test_shuangjin_d3_rim.py` reads the staged triangles, collision, contacts and glyph directions. `tools/city/test_shuangjin_east_rim.py` checks the new pages, street connections and preservation of the other rooms.

### Guild records and freight samples

`tools/dcc/regions/shuangjin/d3/registry.py` supplies the ART-026 designs to `tools/dcc/build_shuangjin_interiors.py`. The Blender 5.2 exports live under `Staging/Meshes/Shuangjin/Interiors/`. The east quarter places the following articles in the ground-floor room of each listed building. The units are centimetres.

| Design | Size | Used at | Purpose |
|---|---|---|---|
| `SM_Int_Registry_01.fbx` | 156 × 66 × 96 | D3 049 | Locking walnut deed counter with open file bay, bronze pulls and guards. |
| `SM_Int_Registry_02.fbx` | 54 × 36 × 16 | D3 047, 049 | A seal with a pierced handle, paste dish and weighted paper on a lacquered tray. |
| `SM_Int_Registry_03.fbx` | 132 × 80 × 197 | D3 049 | Courier dispatch press with route tags below an arched file bay. |
| `SM_Int_Registry_04.fbx` | 198 × 70 × 96 | D3 048 | Long freight counter with a sample bay and paired doors. |
| `SM_Int_Registry_05.fbx` | 151 × 90 × 176 | D3 048 | Cloth samples looped over a roller above two matching shipments. |
| `SM_Int_Registry_06.fbx` | 168 × 62 × 156 | D3 047 | Sorting trays and labelled pigeonholes for customs receipts. |
| `SM_Int_Registry_07.fbx` | 33 × 28 × 43 | D3 047–049 | Three suspended brushes above an inkstone and ink cake. |
| `SM_Int_Registry_08.fbx` | 176 × 80 × 198 | D3 048 | A river steelyard with graduated arm, iron weights and a sample on the bronze pan. |
| `SM_Int_Registry_09.fbx` | 156 × 64 × 62 | D3 049 | Shallow dispatch case with paired delivery slips and ring handles beside the stair. |

Each has a bottom-centre pivot, box collision, and `Support` and `Top` sockets. The tray and brushes are tabletop pieces. Bind `FurnitureWoodWrapDry`, `JoineryClampDry` and `TextilesCeramicsClampDry` in order, with `TextileClampDry` in the second slot of the cloth frame. Rebuild the catalog first, then use the interior builder's `--assets` selection for the nine stems. Export the coverings below before running the interior builder with `--tables-only` and the canonical offline city compiler in `tools/ue_import/assemble_shuangjin.py`. The released map and import state remain separate from these sources.

### Ground-floor coverings

`tools/dcc/regions/shuangjin/d3/matting.py` and `tools/dcc/build_shuangjin_details.py` supply three ART-030 pieces under `Staging/Meshes/Shuangjin/Details/`. The detail builder takes `--assets SM_Trace_Wear_33 SM_Trace_Wear_34 SM_Trace_Wear_35`. Each is a 7 mm, noncolliding contact surface with a bottom contact pivot. The edge bindings use the same dry atlas as the centre.

| Design | Floor footprint | Used at | Material |
|---|---|---|---|
| `SM_Trace_Wear_33.fbx` | 192 × 526 cm | D3 049, indigo runner carrying the guild mark | `TextileClampDry` |
| `SM_Trace_Wear_34.fbx` | 158 × 264 cm | D3 048, bordered cloth between samples and scales | `TextileClampDry` |
| `SM_Trace_Wear_35.fbx` | 174 × 342 cm | D3 047, reed mat along the receiving desk | `HouseholdClampDry` |

## Shuangjin city work · 24 December 2026 · `v0.2.18a`

UE 5.8.4 imported 51 new meshes and rebuilt 11 changed meshes from the staged FBXs. Fresh editor readback verified all 861 source fingerprints, material bindings, bounds, collision and sockets. The 652 counted variants comprise 325 trade, 127 interior, 24 light and 176 trace designs. The terrain refresh used H16, Cavity, PavingExclude, Puddle and InteriorDry, with matching dry textures in Core and Materials/Shuangjin.

The FBX importer flagged near-zero tangent vectors on `SM_Int_Furniture_63`, `SM_Kit_D1_16`, `SM_Kit_D2_11` and `SM_Kit_D2_13`. The kits also reported degenerate tangent bases. Visual inspection of those surfaces remains open.

The D1 quay commissions below are original ART-027 designs for commercial use and redistribution with *The Winds of Murim*. Each design uses existing `TimberWrap`, `TradeClamp` and `StreetDressingClamp` materials, a bottom-centre pivot, named sockets and UBX collision. The case lands at the cart's deck socket, below the wheel tops.

| Staged under `Staging/Meshes/Shuangjin/Props/` | Placement at `LNK_Port_Embankment_02` by `BRTH_053` | Construction and dimensions in cm |
|---|---|---|
| `SM_Trade_Freight_41.fbx` | `QuayLift_Derrick` and the reused `SM_Light_StreetLantern_03` at `QuayLift_Lamp` | Braced timber derrick with windlass, reeved sheaves and a sewn bale under tension. 782.54 × 210 × 567.05. |
| `SM_Trade_Freight_42.fbx` | `QuayLift_Cart` | Chocked cart with spoked wheels, scarfed felloes, iron tyres and bound handles. 264.62 × 140 × 88. |
| `SM_Trade_Freight_43.fbx` | `QuayLift_Case` | Slatted tea case on two runners with a repaired corner and an indigo release tally. 120.82 × 82.10 × 68. |

The source is `tools/dcc/regions/shuangjin/d1/quay_freight.py`. Generate the catalog with `python -B tools/dcc/shuangjin_common.py --catalog`. Run Blender 5.2 with `-b --factory-startup --python-exit-code 1 -P tools/dcc/build_shuangjin_doors_props.py -- --only SM_Trade_Freight_41 SM_Trade_Freight_42 SM_Trade_Freight_43`. The D1 `subzone_b.py` site hook feeds `python -B tools/ue_import/assemble_shuangjin.py --compile Saved`, which publishes the placement pages. The importer consumes the catalog and checks each site against its design.

The D2 basketry shop on `LNK_D2_NorthBorderCartway` uses original ART-026 models from `tools/dcc/regions/shuangjin/d2/canework.py`, for commercial use and redistribution with *The Winds of Murim*. The models reuse `FurnitureWoodWrapDry`, `HouseholdClampDry` and `TextilesCeramicsClampDry`. All use bottom-centre pivots, named sockets and UBX collision.

| Staged under `Staging/Meshes/Shuangjin/Interiors/` | Item in `BLD_D2_097_Sp_01` | Construction and dimensions in cm |
|---|---|---|
| `SM_Int_Furniture_52.fbx` | `Counter` | Reed-panel sales counter with a worn lip, sliding doors and brass hardware. 160 × 78 × 96. |
| `SM_Int_Furniture_53.fbx` | `Return` | Low packing cabinet with a drawer ajar and stored bundles. 164 × 50 × 84. |
| `SM_Int_Furniture_54.fbx` | `Sieves` | Day chest with a pegged frame, hung open screen, lined tray and bound rolls. 176 × 68 × 236. |
| `SM_Int_Furniture_55.fbx` | `WorkBench` | Trestle bench with spare strips, a tool drawer and a pinned cloth. 172 × 88 × 78. |
| `SM_Int_Furniture_56.fbx` | `Seasoning` | Slatted stand with two bundles of hollow bamboo. 68 × 72 × 219. |
| `SM_Int_Decor_49.fbx` | `Basket` | Half-woven basket with a loose strip and fid. 65 × 64 × 63. |
| `SM_Int_Decor_50.fbx` | `TradeWares` | Celadon dish of star anise and tied bark rolls. 66 × 46 × 19. |
| `SM_Int_Decor_51.fbx` | `TeaCase` | Open tea case with wrapped bricks, iron straps and sliding cover. 70 × 42 × 49. |
| `SM_Int_Decor_52.fbx` | `WorkTools` | Strip gauge, bound splints and loose shavings on a worn board. 68 × 36 × 10. |
| `SM_Int_Decor_53.fbx` | `Carrier` | Finished basket with bent handle, bound rim, indigo courses and parcels. 54 × 42 × 54. |

Use the same catalog and offline compiler as for the quay. Between those steps run Blender 5.2 with `-b --factory-startup --python-exit-code 1 -P tools/dcc/build_shuangjin_interiors.py -- --assets` followed by the ten stems. `tools/dcc/regions/shuangjin/d2/subzone_e.py` places the stations. The compiler regenerates room applications and district placements.

At the same shop, `tools/dcc/regions/shuangjin/d2/cartway.py` supplies two original ART-027 models for commercial use and redistribution with *The Winds of Murim*. Both models reuse `TimberWrap`, `TradeClamp` and `StreetDressingClamp`. The seal also uses the 茶 cell from `LetteringClamp`.

| Staged under `Staging/Meshes/Shuangjin/Props/` | Placement | Construction and dimensions in cm |
|---|---|---|
| `SM_Trade_Sign_43.fbx` | `BLD_D2_097_Sign` | Fascia cleats, two braced arms, three cloth panels, crossed splints around a double-faced tea mark. 572 × 110.16 × 178.09. Suspension at the fascia, four UBX. |
| `SM_Trade_Domestic_29.fbx` | `Basketry_SoakTub` | Hooped stave tub on the stone sill with two tied bundles and three bent splints. 56 × 56 × 130. Bottom centre, three UBX. |

Pass both stems to the quay prop builder with `--only`. The offline compiler mounts the shade with `FITTED_SIGNS` and seats the tub from `subzone_e.py`. The other merchants keep their assigned signs.

The next three Cartway shops are original project designs for commercial use and redistribution with *The Winds of Murim*. The builders below live under `tools/dcc/regions/shuangjin/d2/`. Dimensions are centimetres along local X, Y and Z. All twelve designs use UBX collision.

| Staged stem | Consumer | Construction and size |
|---|---|---|
| `SM_Kit_D2_13` | `BLD_D2_102` | Grain shop with a serving hatch and bound rush catcher. 620 × 586 × 651. |
| `SM_Kit_D2_11` | `BLD_D2_103` | Porcelain shop and study, with a stair, screen pocket, carrier mat and paired flasks at the rear window. 542 × 1,060 × 1,030 envelope. |
| `SM_Kit_D2_12` | `BLD_D2_104` | Tailor’s workshop with stretchers behind the opening leaves. 704 × 524 × 595. |
| `SM_Int_Furniture_57` | `102` dry bins | Two ranks of open grain bins, tagged reserves and a scoop. 158 × 112 × 213. |
| `SM_Int_Decor_54` | `102` counter | Steelyard with suspended pan, graduated beam and sliding weight. 76 × 36 × 79. |
| `SM_Int_Furniture_58` | `103` display | Lit porcelain cabinet with stacked bowls, crackleware and a four-panel landscape. 172 × 55 × 236. |
| `SM_Int_Decor_55` | `103` counter | Stapled celadon bowl, hand drill and repair tools. 78 × 36 × 39. |
| `SM_Int_Furniture_59` | `104` loom | Foot treadles, two harnesses, reed, shuttle, indigo web and winding gear. 154 × 128 × 214. |
| `SM_Int_Decor_56` | `104` bench | Pinned facing, folded bolt, rule, shears and cushion. 104 × 66 × 26. |
| `SM_Trade_Sign_44` | `BLD_D2_102_Sign` | 米 seal and raised sheaf on a shared hood. 448 × 70 × 117. |
| `SM_Trade_Sign_45` | `BLD_D2_103_Sign` | Angled two-sided flask roundel with a 福 seal and a repaired shoulder. 112 × 98 × 142. |
| `SM_Trade_Sign_46` | `BLD_D2_104_Sign` | Framed 布 and three cloth swatches. 420 × 41 × 109. |

`cartway_shops.py` uses the six kit bindings for ART-022. The floor, door, light and shutter anchors come from the kit catalog. `cartway_goods.py` uses the same dry ART-026 sheets as the basketry shop. `cartway_signs.py` uses the four ART-027 sign bindings above. Only the three loose ends have nonzero wind weights. `cartway_flags.py` adds three stepped approaches to the existing ART-020 `SM_Street_D2_Connections` using its paving materials.

Regenerate the city data and terrain before the catalog. In headless Blender 5.2 pass these stems to `build_shuangjin_kits.py -- --only`, `build_shuangjin_interiors.py -- --assets`, `build_shuangjin_doors_props.py -- --only` and `build_shuangjin_world_infra.py -- --only` under `tools/dcc/` by family. The offline compiler places the four furnished rooms via `subzone_e.py` and mounts the signs via `FITTED_SIGNS`.

### D1 shipwrights’ court and Keel Lane

These 24 designs are original project work for commercial use and redistribution with *The Winds of Murim*. The two stocks stand beside the wheel court where `LNK_D1_KeelLane` meets `LNK_D1_LoftCross`. Each shop has its own trade mark, working furniture and tools. The sailmaker sleeps upstairs. Dimensions give the catalog envelope in local centimetres, X × Y × Z. All models use UBX collision and existing material sheets.

| Staged stem | Consumer | Construction and size |
|---|---|---|
| `SM_Trade_Freight_44` | `Slipway_Skiff` | Pegged sampan on repair ways with exposed ribs, thwarts and a loose plank. 554 × 246 × 187. |
| `SM_Trade_Freight_45` | `Slipway_Sail` | Sewn sail on six battens, tied back to a timber frame. 512 × 148 × 643. |
| `SM_Kit_D1_14` | `BLD_D1_066` | Ropemaker’s bay with winding pegs and a working apron. 744 × 666 × 659. |
| `SM_Kit_D1_15` | `BLD_D1_067` | Wide shipwright’s bay for bending ribs. 868 × 788 × 697. |
| `SM_Kit_D1_16` | `BLD_D1_068` | Sail loft with a lit stair, upper screen, high windows and wheel lights. 590 × 1,060 × 1,075. |
| `SM_Kit_D1_17` | `BLD_D1_069` | Net shop with paired doors and turned tie posts at the eaves. 810 × 698 × 631. |
| `SM_Kit_D1_18` | `BLD_D1_070` | Chandler facing the turn into the market. 848 × 674 × 676. |
| `SM_Trade_Sign_47` | `BLD_D1_066_Sign` | Three-strand loop with a spliced foot and 福 tablet. 120 × 72 × 135. |
| `SM_Trade_Sign_48` | `BLD_D1_067_Sign` | Section through a planked hull with a forked signal flag. 141 × 88 × 154. |
| `SM_Trade_Sign_49` | `BLD_D1_068_Sign` | Bound ochre sail between curved battens. 118 × 61 × 136. |
| `SM_Trade_Sign_50` | `BLD_D1_069_Sign` | Weighted net drying point down. 140 × 84 × 149. |
| `SM_Trade_Sign_51` | `BLD_D1_070_Sign` | Paired 舟行 roundels below a plaited rail. 476 × 86 × 119. |
| `SM_Int_Furniture_60` | `BLD_D1_066_Sp_01_RopeJack` | Hand crank, winding wheel and three-hole fairlead. 188 × 84 × 178. |
| `SM_Int_Furniture_61` | `BLD_D1_067_Sp_01_WorkBench` | Bent rib stock and go-bar clamp on a pegged bench. 232 × 86 × 88. |
| `SM_Int_Furniture_62` | `BLD_D1_068_Sp_01_Bolts` | Tensioned canvas and two folded lengths on a rack. 167 × 74 × 187. |
| `SM_Int_Furniture_63` | `BLD_D1_069_Sp_01_Stretcher` | Wet mesh, floats and a raised horn over a low trestle. 176 × 90 × 196. |
| `SM_Int_Furniture_64` | `BLD_D1_070_Sp_01_Counter` | Brass-bound drawer counter with a rail for the blocks. 168 × 77 × 96. |
| `SM_Int_Furniture_65` | `BLD_D1_068_Sp_02_BoxBed` | Drawer bed with a turned-down blanket. 190 × 103 × 74. |
| `SM_Int_Decor_57` | `BLD_D1_066_Sp_01_Fid` | Splicing tray with hawser, bobbin, awl and wooden fid. 70 × 37 × 43. |
| `SM_Int_Decor_58` | `BLD_D1_067_Sp_01_Scarf` | Scarf sample and adze blade on a caulking board. 117 × 58 × 31. |
| `SM_Int_Decor_59` | `BLD_D1_068_Sp_01_Palm` | Leather sailmaker’s palm and threaded needle. 80 × 48 × 21. |
| `SM_Int_Decor_60` | `BLD_D1_069_Sp_01_Shuttles` | Netting shuttles and bobbers. 86 × 42 × 36. |
| `SM_Int_Decor_61` | `BLD_D1_070_Sp_01_Blocks` | Reeved purchase with sheaves and cheeks. 66 × 44 × 54. |
| `SM_Int_Decor_62` | `BLD_D1_068_Sp_02_NeedleCase` | Open sewing case, thread and loose spool. 74 × 42 × 39. |

The builders live under `tools/dcc/regions/shuangjin/d1/`. `slipway.py` beds the ART-020 flags, approaches and two stone seats into `SM_Street_D1_Connections`. `keel_shops.py` adds joinery and woven floor coverings to ART-022 shells with finished-ground pivots. `keel_trades.py` and `keel_tools.py` share the three dry ART-026 bindings above. `shipyard.py` and `keel_marks.py` use the ART-027 freight and sign bindings. Only the sail cloth and two signs have wind weights. The five trade marks hang from `Suspension`. The stock, furniture and tools have bottom-centre origins and support sockets.

Use the same four Blender entry points as the Cartway, with the D1 stems and street above. `subzone_a.py` takes the six room recipes from `keel_rooms.py` and places both repair stocks. `FITTED_SIGNS` seats the marks and `FITTED_STAYS` locates the four overhead ties at the shell. Recompile the city pages and run `tools/art/test_shuangjin_shipyard.py` and `tools/art/test_shuangjin_keel_lane.py` against the staged FBXs.

## Shuangjin city work · 24 December 2026 · `v0.2.17`

Original project geometry, authored in the Shuangjin Blender 5.2 builders. The following revisions use existing project materials and their registered physical maps.

| Art | Source and staged design | Where it appears | Materials and authorship |
|---|---|---|---|
| ART-022 | `tools/dcc/build_shuangjin_kits.py` → `Staging/Meshes/Shuangjin/Kits/SM_Kit_D4_03.fbx` | Seven deep party houses on Lantern Street. Six ART-024 screens now run west. | Original pocket, plaster cheeks, paper sidelight, timber frame, open transom and housed canopy arms. The same six slots bind the existing timber, limewash, clay tile, stone and lattice textures. No new bitmap. |
| ART-026 | `tools/dcc/build_shuangjin_interiors.py` → `Staging/Meshes/Shuangjin/Interiors/SM_Int_Furniture_49.fbx` | At the beds in `BLD_D2_052` and `076` | Low 108 × 58 × 63 cm camphor chest. Three drawers with ring pulls, shod legs, pegged rails and folded linen on a recessed shelf. |
| ART-026 | Same builder → `Interiors/SM_Int_Furniture_50.fbx` | `BLD_D2_003` sample desk, `077` bookbinder and `081` study | 116 × 56 × 76 cm folio cabinet with slatted shutter, iron hinges, visible cloth bindings and a full work surface. |
| ART-026 | Same builder → `Interiors/SM_Int_Furniture_51.fbx` | Grain dealer at `BLD_D2_018` | 168 × 80 × 96 cm raised double bin. Strapped planks, half lid, banked grain and a turned scoop. Place articles on the lid. |

The three new ART-026 designs are original project assets for commercial use and redistribution with *The Winds of Murim*. They use `FurnitureWoodWrapDry`, `HouseholdClampDry` and `TextilesCeramicsClampDry` on the existing atlases, a bottom-centre pivot, a box hull and `Support` and `Top` sockets. Run the interior builder with `-- --assets SM_Int_Furniture_49 SM_Int_Furniture_50 SM_Int_Furniture_51` to export the three, then `--tables-only` and `--verify --shells` for the furnishings. The approved ART-026 and district boards are reference only.

## Shuangjin `D3` Guild & Maritime Customs Quarter — `v0.2.16` (`SJ0216` · `ARCH-001`)

**Project Original · Blender `bpy` procedural & hand-authored Song/Jiangnan carpentry, masonry & canvas craft · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`, `DEC-151`–`DEC-154`). Confirms closed **`SJ0216`** inventory (`1,048` rules = `209` `v0.2.0` rules + `807` Shuangjin city FBX stems + `18` `ART-030` detail PBR maps + `12` `ART-033` connective PBR maps + `T_Shuangjin_ContactMap.png` + `T_Shuangjin_Mask_PavingExclude.png`): `0` new FBX mesh stems, `0` new 2D PNGs (`160` locked `ArtSource/Concepts_2D/` PNGs preserved byte-identical, `+0 B` texture VRAM), and strict zero-drift preservation of hard-protected `HUB_D3_01` / `LM_CustomsHouse` and untouched Shuangjin districts (`D1`, `D2`, `D4`, `D5`, `D6`). Reuses locked `v0.2.2` Look-Lock boards (`1B`, `2A`, `3A`, `4B`, `5B`, `7A`, `8A`, `LD1`, `LD2`; reference only, never ships) verbatim across active `ART-020`, `ART-022`, `ART-032`, and `ART-033` deliveries.

## Shuangjin residents · Local review

**Production reference (current baseline — pinned comparison cast) under [ART-RULE-005](../docs/decisions.md#art-sourcing-rules).** The [character model minimum](../docs/character-model-standard.md) identifies the exact resident and Hua Yan studies to use as the non-regression floor when building and reviewing future characters ([target and current baselines](../docs/decisions.md#target-and-current-baselines)). The source and rights checks below still apply.

[Inspect the 24 residents and Hua Yan](Characters/Shuangjin/index.html) · [Blender district scenes](Characters/Shuangjin/Shuangjin.blend) · [Source notes and validation](Characters/Shuangjin/README.md)

Four residents represent each of Shuangjin’s six districts. The local review includes their editable rigs, skinned GLBs, three FBX detail levels and texture maps. The separate [Hua Yan study](Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.blend) preserves her approved Peach Vale outfit and omits her sword. The original playable hero remains unchanged. The owner confirmed the Tripo rights for all 25 on 26 December 2026. Keep the source models private in Tripo Studio. New generations need their own confirmation.

---

## Shuangjin residents, second pass · Work in progress

**Candidate under [ART-RULE-005](../docs/decisions.md#art-sourcing-rules).** The [first pass](Characters/Shuangjin/README.md) stays pinned. Nine residents from the second pass established the [raised floor](../docs/character-model-standard.md#raised-floor) of the current baseline on 27 December 2026. *Phantom Blade Zero* remains the [target baseline](../docs/character-baseline.md#target-frames). The owner requested all 24 residents and Hua Yan in this study, including unfinished work. The [per-person record](Characters/ShuangjinR2/README.md#state-of-every-person) tracks later repairs, independent reviews, isolated Unreal checks and open issues. The [v0.4.0 slice](../docs/specs/v0.4.0.md#art-requirements) uses imports of the 24 residents. The study’s Hua Yan and the lab previews stay outside the game.

| Record | Entry |
|---|---|
| Source models | The packed files and textures of the first pass above, whose [ledger](Characters/Shuangjin/ledger.json) lists the Tripo Studio generations. Hua Yan starts from her [study](Characters/Shuangjin/HuaYan/ledger.json) |
| [NPC refinements](Characters/ShuangjinR2/REFINEMENT.md) | The reviewed second-pass rigs and performances at `714b5ce28`, their delivered maps, and project-authored changes to the meshes, fibre colours, cloth, weights and poses in [refine.py](../tools/dcc/shuangjin_r2/refine.py) and the per-resident scripts. Hua Yan stays unchanged. |
| New generations or imported art | None. Reference photographs and frames stay outside the builds and repository. |
| New geometry and textures | Made in this project by the [scripts](../tools/dcc/shuangjin_r2/README.md) in Blender 5.2.5 (Hua Yan: 5.2.3) and Python 3.12 |
| References | [Target frames](../docs/character-baseline.md#target-frames) of *Phantom Blade Zero*, studied for finish only. None is in the repository |
| Rights | As recorded for the first pass: the owner confirmed the Tripo rights for these 24 residents and Hua Yan on 26 December 2026 |

---

## Playable Hero Character — `CHAR_PeachVale_HuaYan` · 22 December 2026

**Owner-approved concept + Tripo Studio MCP base + Blender 5.2 hero cleanup, accessories, hair cards & rig polish** (`ART-RULE-003`, `DEC-073`). *Rights: the owner confirmed the Tripo rights for this model on 26 December 2026. Keep the source models private in Tripo Studio, because this repository is public.*

- **Folder:** `ArtSource/Characters/CHAR_PeachVale_HuaYan/` (30 finished files + secret-free provenance [ledger.json](Characters/CHAR_PeachVale_HuaYan/ledger.json); raw Tripo exports and throwaway UE test project excluded).
- **Image source:** Owner-supplied concept illustration, adapted with owner approval into pixel-aligned orthographic front, left-side, back, and sword prop reference PNGs (`refs/body_front.png`, `refs/body_left.png`, `refs/body_back.png`, `refs/sword.png`) generated via Nano Banana (`image-generator`).
- **Tripo Studio MCP provenance (`v3.5-20261108`, `hd`, PBR; ~120 credits total):**
  - Body multiview generation: task `01a29b9f-9b4c-79ac-b610-a883771ad720` · model `01a29ba0-96a3-7812-9813-a7eb078a3987` · export `01a29ba0-d3b2-7379-9efa-18e47b8e7017` (`01a29ba0-d3c2-7b16-a011-a05161eaf0c1`).
  - Sword prop generation: task `01a29ba0-f1cb-7cd0-81d8-3cd4daf19510` · model `01a29ba1-d48b-7860-9ee2-dc0e8fd82b09` · export `01a29ba1-f778-7c16-ac02-2f61fea8602a` (`01a29ba1-f78d-7b3b-beb1-a1c2f327c82b`).
  - Unreal biped auto-rig: import `01a29bea-9460-75ab-8141-672d4177194c` · rig `01a29beb-91c8-7c32-87ae-ca838bb3da97` · export `01a29bec-080f-7eab-b669-0b752a226cbf` (`01a29bec-582f-7329-ad4f-612d1259f7d9`).
- **Finished hero assets & verification:**
  - `rig/SK_HuaYan.fbx` & `rig/SK_HuaYan.blend` (`119,226` tris total: `103,764` watertight sculpted body `0` open/`0` non-manifold edges + `13,982` Blender-modeled 3D sakura crown, drop earrings, pearl tassels & centerpiece gems + `1,480` wispy strand-alpha hair cards; `1.68 m` / `168 cm`, feet `Z = 0`, facing `-Y`; 6 hero material slots: `M_HuaYan_Skin`, `M_HuaYan_Eyes`, `M_HuaYan_Hair`, `M_HuaYan_OutfitGold`, `M_HuaYan_HeroJewelry`, `M_HuaYan_HairCards`; 89 Epic UE5 Mannequin bones repaired via `fix_tripo_rig.py`, all 16 twist bones weighted to Epic mannequin profiles, `1–4` influences, `1.000` normalized, `9,228` hair verts decoupled from clavicle/arm leakage).
  - `rig/SM_HuaYan_Sword.fbx` & `clean/sword.glb` (`8,000` tris watertight, `0.95 m` / `95 cm`, grip origin `(0,0,0)`, blade `+Z`, sharpened diamond-section forged Chinese *jian* steel blade + 2K forged steel/gold/enamel/silk PBR).
  - `clean/body.glb` & PBR texture sets: 4K `T_HuaYan_Body_{D,N,ORM,MSK}.png` (48-sample Cycles geometric AO, de-lit skin, micro-pores, SSS/specular masks), 2K `T_HuaYan_Jewelry_{D,N,ORM}.png`, 2K `T_HuaYan_HairCard_{D,A,N,ORM}.png`, 2K `T_HuaYan_Sword_{D,N,ORM}.png`.
  - Verified in headless Blender 5.2 Cycles GPU and throwaway Unreal Engine 5.8 (`SK_Mannequin` `MM_Idle`, `MF_Unarmed_Walk_Fwd`, `MF_Unarmed_Jog_Fwd`, hip-attached sword, `SSP_HuaYan_Skin` Burley Subsurface Profile); review sheets archived under `previews/`. Not yet imported into `TheWindsOfMurim.uproject` (`SKEL_MurimHumanoid` pending) and LOD1–LOD3 / turn animation not yet authored. For the active `v0.3.0` playable rig and 32 locomotion clips (including turns) derived from the repaired Shuangjin study and imported into `TheWindsOfMurim.uproject`, see [`ART-043` and `ART-044`](#hua-yan-on-foot--26-december-2026--v030); the 95 cm sword prop and LOD1–LOD3 remain outside `v0.3.0`.

---

## Shuangjin street repairs · 20 December 2026

**Project Original · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). Original geometry in centimetres, authored for the project in headless Blender 5.2.5 LTS. Build each registered `ART-020` street with `tools/dcc/build_shuangjin_world_infra.py -- --only <stem>`. The work reuses the project's stone, timber, flagstone and contact maps. No additional models, bitmaps or reference pixels were imported.

- `Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx` · `tools/dcc/regions/shuangjin/d2/hillside.py` carries the Shrine-Foot pavilion down to grade. Crosswise dressed steps, open timber guards, a wash stone, a channel and a bound scoop follow the adjoining rest stop and the 3A and 6A approaches (`DEC-125`, LD1). The street builder seats the long walk on the hillside, retains the full rice-measure apron by the quay and fits flags to the pickle seller’s back table.
- At the west end of the same D2 street, two flights link the apothecary lane to the existing 3A moon gate. The level sill, returned masonry, split-bamboo windbreak, hanging sieve and sliced roots on a second sieve are original parts of the street model. `tools/dcc/regions/shuangjin/d2/subzone_e.py` places two existing designs, `SM_Trade_Garden_19` and `SM_Trade_Garden_06`, on the garden shelf through `Placement_D2_017.json`.
- Beside the pavilion, an eight-step stone stair turns at the tea landing. Five cross steps lead to the pilgrim booth. The carved guard, timber seat, staff rack, shoe board and woven soles are part of the D2 street. The 3A stair approach and 5B counter view guided the layout. The existing recipes for `SCN_D2_55` and `STL_D2_111` now place visitors on these lower landings.
- At `BLD_D2_099` the potter’s stair connects North Market Alley to the 6A offering stop. The kick wheel, hollow jar with slip rings, stool, drying bench and prayer rack are original D2 street geometry. `Workshop099_` reuses `SM_Trace_Ceramic_12`, `02`, `21`, `27` and `SM_Light_StreetLantern_05` on the bench and bracket. The standing position for `SCN_D2_56` looks at the register from the lower landing.
- The ginger tea court joins the two flights around `STL_D2_112`. The preparation table, hand mill, bound sieves, cut ginger and two tea tubs use the existing D2 street material slots. The 5B working counter and 3A stair references guided the approach. The brazier, incense stall and cart keep their original goods and use the lower visitor positions in `SCN_D2_44`, `STL_D2_100` and `STL_D2_112`.
- At the east end above the tailor `BLD_D2_101`, `east_brow` in the same D2 builder returns five courses of flags to the rising bank. The return stones follow the crossfall. A timber handrail on masonry protects the alley edge. The original geometry uses the existing market paving, ashlar and timber slots, with the joint direction and open flank drawn from 3A and 6A.
- `Staging/Meshes/Shuangjin/Streets/SM_Street_D6_Connections.fbx` · `tools/dcc/regions/shuangjin/d6/lookout.py` builds the west lookout turn, stone bed and open timber drying stand. Three sliding trays hold separated sandalwood sticks and tied bundles above the existing workbench. The two new cross-stones meet the scripture-room threshold. The 5B counter and 6A pilgrimage approach inform the sight lines. `tools/dcc/shuangjin_street_levels.py` supplies the same stone level to the scene builder, street and final placement survey for `SCN_D6_16`.
- The same D6 builder fits the three existing levels at `SCN_D6_20` to the rise under `PlumTea_Stool` and returns a step round the wheel of `STL_D6_018`. Two stone shoes carry the seat overlooking the bend. The bowed crest rail, pierced lattice and bound hand fan reuse the street’s weathered wood and contact atlas. The low serving table, cart, ritual vessel, planters and tea service retain their surveyed poses.

## Shuangjin Proper Full-City Expansion (`D1`–`D6`) — `v0.2.14` (`SJ0214` · `ARCH-001` / `ARCH-006` / `ARCH-008` / `ARCH-010` / `ARCH-012` / `ARCH-014`)

**Project Original · Blender `bpy` procedural & hand-authored Song/Jiangnan carpentry, masonry & canvas craft · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`, `DEC-144`, `DEC-145`). Expands Shuangjin's closed art inventory from `SJ0213` (`1,043` rules / `802` city FBX stems) to **`SJ0214`** (`1,048` rules / `807` city FBX stems) by registering `5` original `ART-033` connective meshes authored deterministically in headless Blender (`bpy`):

- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d1/subzone_b.py`, `-- --subzone d1-b` / `-- --only SM_Conn_MarketArcade_11`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_MarketArcade_11.fbx` (`ART-033`, `840 × 520 × 595 cm`, `low_z = -40 cm`, top `Z = 555 cm`, `headroomClearCm = 360 cm`, Wharf & Tea-Court Covered Timber Canopy / Pavilion at `CONN_D1_085/088`, `CONN_D3_104`, `CONN_D4_109/116`, `CONN_D6_123/124`). Reuses exclusively existing project material slots (`ConnectiveStoneClamp`, `WeatheredPlasterClamp`, `RoofTileWrap`, `TimberWrap`) and existing `160` locked `ArtSource/Concepts_2D/` PNG sources (`0` new bitmaps, `0` Nano Banana generations, `0` third-party geometry or reference pixels).
- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d2/subzone_e.py`, `-- --subzone d2-e` / `-- --only SM_Conn_MasonryRetain_12`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_MasonryRetain_12.fbx` (`ART-033`, `960 × 140 × 385 cm`, `low_z = -240 cm`, top `Z = 145 cm`, `parapet = 105 cm`, Dressed Song Ashlar Retaining Wall & Pierced Sea-Cliff / Hillside Balustrade at `CONN_D1_091`, `CONN_D2_098/099/100`, `CONN_D3_107/108`, `CONN_D4_114`, `CONN_D6_122/125/126`). Reuses exclusively existing project material slots (`ConnectiveStoneClamp`, `CurvedFlagstoneClamp`, `TimberWrap`) and existing `160` locked PNG sources (`0` new bitmaps).
- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d3/subzone_b.py`, `-- --subzone d3-b` / `-- --only SM_Conn_Paifang_07`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_Paifang_07.fbx` (`ART-033`, `600 × 240 × 620 cm`, `low_z = -40 cm`, top `Z = 580 cm`, `headroomClearCm = 420 cm`, Carved Maritime Guild & Martial-Quarter Ceremonial Archway at `CONN_D1_090`, `CONN_D3_101/103`, `CONN_D4_115`, `CONN_D6_120`). Reuses exclusively existing project material slots (`ConnectiveStoneClamp`, `WeatheredPlasterClamp`, `RoofTileWrap`, `TimberWrap`) and existing `160` locked PNG sources (`0` new bitmaps).
- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d2/subzone_a.py`, `-- --subzone d2-a` / `-- --only SM_Conn_OverheadSpan_13`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_OverheadSpan_13.fbx` (`ART-033`, `560 × 280 × 464 cm`, `low_z = -24 cm`, `headroomClearCm = 355 cm`, `fabric = True`, Layered `4B` Canvas Shade Island & Hanging-Goods Market Span with `LD2` closed oriented cloth shells & pinned `R = 0` anchors at `CONN_D1_086/089`, `CONN_D2_093/094/096`, `CONN_D3_102/105`, `CONN_D4_110/111`). Reuses exclusively existing project material slots (`TimberWrap`, `BazaarClothClamp`) and existing `160` locked PNG sources (`0` new bitmaps).
- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d4/subzone_b.py`, `-- --subzone d4-b` / `-- --only SM_Conn_CivicFocal_13`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_CivicFocal_13.fbx` (`ART-033`, `188 × 188 × 265 cm`, `low_z = -20 cm`, top `Z = 245 cm`, Song Roadside Wayside Shrine, Stone Lantern Pillar & Potted-Planter Curb Plinth at `CONN_D1_087/092`, `CONN_D2_095/097`, `CONN_D3_106`, `CONN_D4_112/113`, `CONN_D5_117/118/119`, `CONN_D6_121/127`). Reuses exclusively existing project material slots (`ConnectiveStoneClamp`, `TimberWrap`, `JoineryClamp`) and existing `160` locked PNG sources (`0` new bitmaps).

---

## Shuangjin Proper `D5` Expansion — `v0.2.13` (`SJ0213` · `ARCH-001` / `ARCH-006` / `ARCH-007`)

**Project Original · Blender `bpy` procedural & hand-authored Song/Jiangnan hillside carpentry & masonry · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`, `DEC-139`, `DEC-140`). Expands Shuangjin's closed art inventory from `SJ0212` (`1,041` rules / `800` city FBX stems) to **`SJ0213`** (`1,043` rules / `802` city FBX stems) by registering `2` original `ART-033` connective meshes authored deterministically in headless Blender (`bpy`):

- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d5/subzone_c.py`, `-- --subzone d5-c` / `-- --only SM_Conn_MarketArcade_10`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_MarketArcade_10.fbx` (`ART-033`, `840 × 520 × 601 cm`, `low_z = -48 cm`, top `Z = 553 cm`, `headroomClearCm = 360 cm`, Hillside Scholar & Weaver Cloister Pavilion at `CONN_D5_079` and read-only reused at `CONN_D5_083`). Reuses exclusively existing project material slots (`ConnectiveStoneClamp`, `WeatheredPlasterClamp`, `RoofTileWrap`, `TimberWrap`) and existing `160` locked `ArtSource/Concepts_2D/` PNG sources (`0` new bitmaps, `0` Nano Banana generations, `0` third-party geometry or reference pixels).
- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d5/subzone_d.py`, `-- --subzone d5-d` / `-- --only SM_Conn_MasonryRetain_11`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_MasonryRetain_11.fbx` (`ART-033`, `960 × 140 × 385 cm`, `low_z = -240 cm`, top `Z = 145 cm`, Southern Panoramic Overlook Balustrade & Retaining Wall at `CONN_D5_084` on `LNK_D5_SouthTerraceCrest`). Reuses exclusively existing project material slots (`ConnectiveStoneClamp`, `CurvedFlagstoneClamp`, `TimberWrap`) and existing `160` locked `ArtSource/Concepts_2D/` PNG sources (`0` new bitmaps, `0` Nano Banana generations, `0` third-party geometry or reference pixels).

---

## Shuangjin Proper `D2` Expansion — `v0.2.12` (`SJ0212` · `ARCH-001` / `ARCH-008`)

**Project Original · Blender `bpy` procedural & hand-authored Song/Jiangnan carpentry · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`, `DEC-134`, `DEC-135`). Expands Shuangjin's closed art inventory from `SJ022` (`1,040` rules / `799` city FBX stems) to **`SJ0212`** (`1,041` rules / `800` city FBX stems) by registering `1` original `ART-033` connective mesh authored deterministically in headless Blender (`bpy`):

- `tools/dcc/build_shuangjin_connectives.py` (`tools/dcc/regions/shuangjin/d2/subzone_e.py`, `-- --subzone e` / `-- --only SM_Conn_MarketArcade_09`):
  - `Staging/Meshes/Shuangjin/Connectives/SM_Conn_MarketArcade_09.fbx` (`ART-033`, `840 × 520 × 601 cm`, `low_z = -48 cm`, top `Z = 553 cm`, `headroomClearCm = 360 cm`, `CONN_D2_069` Shrine-Foot Rest Pavilion & dressed Song retaining plinth on `LNK_D2_SouthHillsideTerraceWalk`). Reuses exclusively existing project material slots (`ConnectiveStoneClamp`, `WeatheredPlasterClamp`, `RoofTileWrap`, `TimberWrap`) and existing `160` locked `ArtSource/Concepts_2D/` PNG sources (`0` new bitmaps, `0` Nano Banana generations, `0` third-party geometry or reference pixels).

---

## Shuangjin Proper — `v0.2.2` (`ARCH-002`)

**Project Original · Designer · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). Covers all six pairs below. Five generated 1024² material plates survived the interrupted `ARCH-002` run: stone, plaster, cloth, flagstone and wood. The recovered JPEGs have no generator or model identifier. Their input hashes are recorded separately under `SJ022.plateSha256` in [NanoBanana_Manifest.json](NanoBanana_Manifest.json). The eight locked boards were visual references only. No external game assets or board pixels were used.

The Designer finished the plates at 2048² with Python, Pillow, NumPy and SciPy (local variation seed `108022`). Base colors are dry and de-lit; registered relief uses local material masks, bevels, wear and grain, not a grayscale copy of the color map. The manifest pins **160 PNGs** under `ArtSource/Concepts_2D/`: 148 unchanged, four revised, eight added. SHA-256 of all records sorted by path (hydrated file digest, two spaces, repository-relative path, LF): `679f672b9eaafb98ce2fc7220193e439534f43444d8804ac053d68dcdaa0e463`. Earlier totals below describe their respective releases. Vista, UI, VFX, fonts and licenses are unchanged.

### Source and UV handoff to `ARCH-005`–`ARCH-008`

Paths below are relative to `ArtSource/Concepts_2D/Shuangjin/`, with `_{D,H}.png` suffixes. New pairs are sRGB RGB8 and linear grayscale8 (white higher), no alpha. All are dielectric. For horizontal trim sheets, repeat along U only; clamp V inside each band. Row ranges below are inclusive, top first, **excluding** 16 px of extended edge on each side in V. Sample texel centers `(row + 0.5) / 2048` and filter bands separately. Use identical UVs on both maps.

| Source | Use and sampling |
|---|---|
| `Connectives/T_SJ_ConnectiveStone` | `ART-033`, `ART-025`, `ART-023` · `3A`, `6A`, `2A`. Pale limestone scroll **16–495**, plain dressed stone for piers and moon gates **528–1007**, three courses of jointed retaining ashlar **1040–2031**. |
| `Connectives/T_SJ_WeatheredPlaster` | `ART-033`, `ART-022` · `1B`, `3A`. Grey coping from the project roof pair **16–239**; mineral limewash **272–2031**. Keep the chipped, damp socle at ground level. |
| `Connectives/T_SJ_BazaarCloth` | `ART-027`, `ART-032`, `ART-033` · `4B`, `2A`, `LD2`. Plain flax with turned hem **16–1007** for work canopies; indigo with a narrow woven wave border **1040–2031** for formal shops. Put the hem or border at the hanging edge. |
| `Connectives/T_SJ_CurvedFlagstone` | `ART-020`, `ART-023`, `ART-033` · `1B`, `7A`, `8A`, `LD1`. Wrap both axes; V follows street arc length, U crosses the path. Nine staggered, worn courses. For a crosswise sill, the long fifth-course slab has a clear face at `x=402–1646, y=798–970`. Reflections and rain are not painted in. |
| `Architecture/T_Arch_TimberWeathered` | `ART-022`, `ART-024`, `ART-026` · `1B`, `5B`, `8A`. Added longitudinal checks and rubbed grain to the original timber, retaining vertical grain and two-axis wrap. RGB8 + grayscale8. |
| `Architecture/T_Arch_RoofClayTile` | `ART-022`, `ART-025`, `ART-033` · `1B`, `3A`, `8A`. Revised the original tile lips, chips and mineral wear. Two-axis wrap; preserved RGBA8 with `_D.A` identical to `_H`. |

`ART-028` (`7A`) retains the existing lantern fixture and mask sources. Lighting, wet response and downstream packing are not part of this source delivery.

### Customs House & HUB_D3_01 Customs Weighing Yard · 2026-12-18

**Project Original · Antigravity Neon environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). Original Song/Jiangnan civic carpentry, upturned barrel-tile wing eaves, stone-and-timber Customs Paifang, sculpted limestone balustrade causeway, Lock B stepped-brocade declaration counters, monumental weighing-well gantry, multi-bay civic archive presses, and maritime customs yard choreography authored exclusively for *The Winds of Murim* under `DEC-125` (`1B`, `2A`, `3A`, `4B`, `5B`, `6A`, `7A`, `8A`, `LD1`/`LD2`), `ART-025` Lock B (*Stepped brocade*), and `ART-022-024` Lock C (*Slender rails*). All reference boards were used solely for visual inspection; zero third-party models, external game extractions, new bitmaps, or reference pixels entered the repository.

Headless Blender 5.2.5 LTS exported the five registered D3 FBXs in centimetres under `Staging/Meshes/Shuangjin/` (all 5 verified byte-identical on repeat export):

- `tools/dcc/build_shuangjin_landmarks.py` with `-- --only SM_Landmark_CustomsHouse_Ext SM_Landmark_CustomsHouse_Int`:
  - `SM_Landmark_CustomsHouse_Ext.fbx` (173,656 tris, 680 UBX, SHA-256 `4e99e112…`): added `customs_wing_eaves()` pitched upturned Song barrel-tile coping roofs and colonnade roofs with exposed rafter tails, Lock B stepped signboard plaque with wave bosses above `Door_01`, four open timber-framed `LatticeClamp` portico lantern cages on braced arms, octagonal stone drum column shoes and knee braces on portico/colonnade/veranda posts, dark-timber Floor 1 veranda balustrade with corbelled fascia joists, framed Floor 1 veranda portal transom with paired lanterns, full translucent Lock C `LatticeClamp` exterior glazing enclosing all ground/upper side and rear walls (0 sky-holes), and 9 upper-roof `dougong` brackets with dense rafter tails and soffit-seated corner lanterns (`0` floating components). Preserves all 6 material slots (`TimberWrap`, `PlasterWrap`, `RoofTileWrap`, `StoneWrap`, `LatticeClamp`, `TimberWrapDry`) in exact catalog order, pivot, sockets (`Door_01`, `LM_*`), and exact bounds `[-1175, -1025, -40, 1175, 1025, 980]`.
  - `SM_Landmark_CustomsHouse_Int.fbx` (35,320 tris, 177 UBX, SHA-256 `05768489…`): clamped interior X bounds from `[-1091..1091]` to exact catalog `[-1090, -940, -40, 1090, 940, 740]`, sealed continuous `>= 24 cm` `StoneWrapDry` perimeter baseboard skirts (`6,040 → 0` gaps across 11,553 probes), replaced legacy `boards()`/`flight()` with tight-jointed `0.4 cm` floorboards and a `216.5/219.0 cm` clear dark-timber grand staircase (`22` treads, `17.27 cm` max rise, `0.0 cm` min rise, `327.7/346.7 cm` headroom), added wall- and deck-seated coffered timber ceiling girders/joists (`Z=380` & `Z=718..738`) and double-height weighing-well trusses, crafted dual-face `Door_02` Lock B architraves, offset non-coplanar Song geometric lattice transoms, centered inner tablet, and paired sconces, rebuilt twin Lock B stepped-brocade declaration counters with seated frieze strips, seal risers, non-overlapping lecterns/folios, abacus trays, wall-seated framed ruled/red-sealed Maritime Customs Tariff wall tablets on solid west (`wy=138`) and east (`wy=605`) plaster bays (zero window overlap), and ceiling hall lanterns, upgraded the double-height `WeighingScales` monumental balance gantry with stone-shoed columns, mortised knee braces, calibrated bronze arm, graduated standard-weight rack, rear stacked tea bales with non-coplanar straps, and well pendant lanterns, rebuilt three `RecordsArchive` presses with flush-seated brass-pull drawers, indigo-bound folios, shelf-seated turned bamboo scroll tubes (`y=[507,539]`), framed-bay treaty boxes, and solid pier-mounted gallery sconces, and added `InspectionYard` veranda work lanterns and covered cargo skids (`0` floating components across combined Ext+Int graph, `0` crafted mixed-material coplanar overlaps). Preserves all 5 material slots (`TimberWrapDry`, `PlasterWrapDry`, `StoneWrapDry`, `HouseholdClampDry`, `JoineryClampDry`) in exact catalog order and existing `Door_02`/`LM_*` sockets.
- `tools/dcc/build_shuangjin_connectives.py` with `-- --only SM_Conn_Paifang_03 SM_Conn_MasonryRetain_03`:
  - `SM_Conn_Paifang_03.fbx` (76,008 tris, 60 UBX, SHA-256 `ce5d12e8…`): rebuilt `CONN_D3_003` (`customs_paifang()`) with coursed beveled octagonal stone piers, drum buttresses, pierced stone diamond cloud-scroll frieze flanking an architrave-seated framed central Customs plaque (`z=489..613`), stepped timber `dougong` brackets inset clear of inner pier faces (`0` mixed-material coplanar overlaps, `0` floating components), multi-tier upturned concave clay-tile roofs, and four projecting timber lantern hanger arms strictly outside `|y| < 100` (`0` passage hits below `z = 420 cm`). Preserves all 4 material slots (`ConnectiveStoneClamp`, `WeatheredPlasterClamp`, `RoofTileWrap`, `TimberWrap`) and bounds `[-140, -540, 0, 140, 540, 845]`.
  - `SM_Conn_MasonryRetain_03.fbx` (4,096 tris, 26 UBX, SHA-256 `e1c13446…`): rebuilt `CONN_D3_041` from a `52 cm` bare concrete hump-bridge (`15.6 cm` step) into a gentle sculpted Song cloud-scroll balustrade stone causeway (`8.30 cm` max visible step / `8.0 cm` collision step) with zero coplanar newel overlaps, exact bounds `[-315, -123, -48, 315, 123, 62]`, and both registered material slots (`ConnectiveStoneClamp`, `CurvedFlagstoneClamp`).
- `tools/dcc/build_shuangjin_world_infra.py` with `-- --only SM_Street_D3_Connections`:
  - `SM_Street_D3_Connections.fbx` (38,328 tris, 750 UBX, SHA-256 `54dbb649…`): closed the `250 cm` unpaved forecourt dirt pit before `LM_CustomsHouse_Door_01` with crosswise-paved dressed flagstone split cleanly around `CONN_D3_041`, seated `CONN_D3_003`'s south pier runner on a dressed ashlar plinth bed and bridged the central north mouth strictly clear of `BLD_D3_005`/`BLD_D3_007`/`SCN_D3_03`/`SCN_D3_06`, and added `295 cm`-wide dressed stone west/east perimeter drip-aprons strictly outside `LM_CustomsHouse` (`0` interior street intrusions). Preserves all 5 street material slots verbatim.

Downstream scripts touched: `tools/dcc/build_shuangjin_interiors.py` (added 11 lived-in audit props across `InspectionYard`, `DeclarationCounters`, `WeighingScales`, `RecordsArchive`, regenerating `Staging/City/Rooms/Rooms{,_001,_002,_004,_010}.json`), `tools/dcc/build_shuangjin_scenes.py` (`CUSTOMS_STALLS`/`CUSTOMS_STOCK` bespoke non-cloned maritime recipes for odd `STL_D3_001..015`, regenerating `Staging/City/Scenes/Stalls{,_003}.json`), `tools/ue_import/import_shuangjin_assets.py` (`Plan.customs_yard()` adding `CustomsGate_*` four `SM_Light_StreetLantern_05` hanging paifang lanterns and `CustomsYard_*` twelve non-overlapping forecourt cargo/bench props while preserving Astra's `CONN_D3_057`/`CustomsScale_*` byte-identical, updating `Staging/City/Placement_D3{,_004,_005,_006}.json`), and `tools/art/test_shuangjin_sites.py` (seven `LM_CustomsHouse`/`HUB_D3_01` regression tests including zero-floating-component, coplanar Z-fighting, and `CustomsYard_*` clearance guards, `27/27` unittest OK). All 5 D3 meshes imported into `Content/` via serialized UE 5.8.4 `sj-import` → `sj-rebind` → `sj-readback` and `Content/Maps/L_Shuangjin.umap` reassembled (`12,106` placements, `5,621` PCG points, `sj-lock` verified, `LINT-ART-08 --require-imported` PASS). Zero changes to textures, terrain, `Content/Data/SJ_*`, PR #34 D4 files, or other districts/landmarks.

### Grand Teahouse Kitchen & Guestrooms · 2026-12-18

**Project Original · Antigravity Neon environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). Original Song/Jiangnan timber kitchen veranda, stone double-wok hearth and tapered smoke hood, Floor 2 exposed ceiling coffers, dark-walnut and ivory-lattice suite divider, four-poster canopy bed frame, and scholar's study backdrop authored exclusively for *The Winds of Murim* under `DEC-125`, `ART-026` (`Lock B · Ink & celadon`), `ART-026-030-C` (`4C`), `5B`, and `7A`. All reference boards were used solely for visual inspection; zero third-party models, external game extractions, new bitmaps, or reference pixels entered the repository.

Headless Blender 5.2.5 LTS exported the registered `ART-025` landmark interior FBX in centimetres under `Staging/Meshes/Shuangjin/Landmarks/` (verified byte-identical on repeat export, SHA-256 `4a334e0a9330904a…`):

- `tools/dcc/build_shuangjin_landmarks.py` with `-- --only SM_Landmark_GrandTeahouse_Int`:
  - `SM_Landmark_GrandTeahouse_Int.fbx` (64,820 tris, 282 UBX): added `teahouse_kitchen_and_guestrooms(m)` — cantilevered 2-post Song timber kitchen veranda roof (`x ∈ [-872,-322], y ∈ [-558,-324], z = 356.5..364.5` seated into the exterior Floor 1 balcony soffit) with octagonal stone column shoes, rafters, girder-seated key-fret frieze, and hanging work lantern sheltering all 6/6 Kitchen stations (up from 3/6 unsheltered); dressed-stone double-wok cooking hearth (`x ∈ [-583,-477], y ∈ [-273,-207]` back-seated flush into the `y = -206` partition wall) with recessed firewood arch, hanging ladle bar, true tapered plaster-and-timber smoke hood, soffit-seated chimney flue (`z = 277..365.5`), and floor-anchored & wall-backed low 2-tier crockery/spice dresser (`z = 0..98`, staying cleanly below the `z = 99..109` west-court window sill and `z = 116..285` glazed fanlight with zero sill Z-fighting); Floor 2 `Guestrooms` exposed timber ceiling girders/rafters (`>= 325.4 cm` walkway headroom), dark-walnut & ivory-lattice suite divider archway (`180 cm` clear opening between solid jambs, key-fret transom, plaster-seated key-fret strips, solid jamb-mounted paired wall lanterns), slender 4-poster canopy bed frame (`ART-026` Lock B) with rail-seated pleated ivory drapes (`z = 764..987`), rail- and post-seated canopy key-fret friezes, seated corner finials & top dust-cloth, rafter-seated bedside lantern (`(-205, 116)`, rod `z = 1002.5..1074.0`), and desk-facing study alcove screen (`sx = 388`, non-coplanar offset rails) with hanging scroll, cinnabar rollers, celadon display ledge, and paired sconces. Preserves all 5 registered material slots (`TimberWrapDry`, `PlasterWrapDry`, `StoneWrapDry`, `HouseholdClampDry`, `JoineryClampDry`) in exact catalog order, pivot, sockets, and exact bounds `[-1240, -1040, -40, 1240, 1040, 1080]`. Zero floating components (`0` detached) and zero mixed-material or large coplanar Z-fighting across both new-vs-new and new-vs-existing interior geometry.

Downstream scripts touched: `tools/dcc/build_shuangjin_interiors.py` (added 4 Phase 5 interrupted-activity placements across `LANDMARKS['Kitchen']` and `['Guestrooms']` and reposed `Guestrooms_Bay0`/`Bay5` clear of the Floor 2 arrival sightline, regenerating `Staging/City/Rooms/Rooms{,_005,_006}.json` via `--tables-only` and `Staging/City/Placement_D4{,_007,_008,_009}.json` via `tools/ue_import/import_shuangjin_assets.py --resolve-plan`) and `tools/art/test_shuangjin_sites.py` (`test_grand_teahouse_kitchen_and_guestrooms` regression lock including zero-floating-component and new-vs-all coplanar Z-fighting guards, `20/20` unittest OK). Serialized UE5 Editor import (`sj-import` → `sj-rebind` → `sj-readback`, `LINT-ART-08` PASS), packaged Win64 `Development` `Epic 2560×1440` captures (`PT-17`, `PT-19`, `PT-30`, `PT-15`), and 6 post-remediation `1600×900` Cycles review plates archived under `docs/reviews/v0.2.10-grand-teahouse/`. Zero changes to `SM_Landmark_GrandTeahouse_Ext.fbx`, textures, terrain, `Content/Data/SJ_*`, or any other district/landmark.

### Grand Teahouse Atrium & Entrance · 2026-12-17

**Project Original · Antigravity Neon environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). Original Song/Jiangnan timber joinery, multi-tier roof eaves, stage fretwork, grand staircases, and interior hospitality composition authored exclusively for *The Winds of Murim* under `DEC-125` and `ART-025-B` (`3B · Visible ascent`), `ART-026-030-C` (`4C`), `1B`, `5B`, `7A`, and `8A`. All reference boards were used solely for visual inspection; zero third-party models, external game extractions, new bitmaps, or reference pixels entered the repository.

Headless Blender 5.2.5 LTS exported the two registered `ART-025` landmark FBXs in centimetres under `Staging/Meshes/Shuangjin/Landmarks/` (verified byte-identical on repeat export):

- `tools/dcc/build_shuangjin_landmarks.py` with `-- --only SM_Landmark_GrandTeahouse_Ext SM_Landmark_GrandTeahouse_Int`:
  - `SM_Landmark_GrandTeahouse_Ext.fbx` (210,440 tris, 957 UBX): added Floor 3 overhanging carved west balcony, intermediate upturned curved Song barrel-tile eave canopy mounted on a continuous timber eave ledger above the Floor 2 veranda brackets with exposed rafters and `dougong` brackets, glazed fanlight lattice windows enclosing the North/South exterior walls, West court partition wings, and 3rd-floor west/east openings, framed timber signboard plaque and open timber-framed `LatticeClamp` lantern cages at `Door_01` and Floor 3 eave corners, and dense main west eave rafter tails. Preserves all 6 material slots (`TimberWrap`, `PlasterWrap`, `RoofTileWrap`, `StoneWrap`, `LatticeClamp`, `TimberWrapDry`) in exact catalog order, pivot, sockets (`Door_01`, `LM_*`), and bounds `[-1325, -1125, -40, 1325, 1125, 1320]`.
  - `SM_Landmark_GrandTeahouse_Int.fbx` (59,476 tris, 259 UBX): rebuilt double-height atrium ceiling with exposed longitudinal girders and transverse joists, widened both grand staircases to 220.5 cm clear dark-timber flights (`17.27 / 17.14 cm` max rise, `344.0 / 326.9 cm` headroom) with housed stringers, chamfered newels, and mortised balusters, rebuilt `ClothStage` with indigo-backed Song key-fret valance frieze, staggered-Z coffered canopy roof crown (zero coplanar overlaps), continuous geometric waist-railings, and parted brocade curtains, added framed lattice transom screen and corner-stiled paired wall lanterns above `Door_02`, added north tea-bar ledger/canister shelves, sealed `>= 24 cm` continuous ashlar baseboard skirts around all perimeter walls, and clamped interior bounds strictly inside `[-1240, -1040, -40, 1240, 1040, 1080]`. Preserves all 5 material slots (`TimberWrapDry`, `PlasterWrapDry`, `StoneWrapDry`, `HouseholdClampDry`, `JoineryClampDry`) in exact catalog order and existing `Door_02`/`LM_*` sockets.

The first remediation pass corrected the winding of 44 west eave panels, brought the three stage collision boxes up to the finished treads, extended the landing to the deck and seated the six existing lanterns on the transverse beams at Z=703 cm. The gallery knee braces now reach the decks and stay clear of one another in the short bays. The second remediation pass staggered the `ClothStage` canopy coffer girders/joists (0 coplanar overlaps), mounted the Floor 3 intermediate eave on a ledger clear of balcony/bracket geometry, enclosed all North/South and West-court `air=True` openings with framed Song fanlight lattice, and rebuilt the exterior `Door_01`/Floor 3 and interior `Door_02` lanterns as open timber-framed cages.

Downstream scripts touched: `tools/dcc/build_shuangjin_interiors.py` (reposed `LANDMARKS['Atrium']`, `['ClothStage']`, `['DiningGalleries']` reusing existing `ART-026`/`ART-030` furnishings, regenerating `Staging/City/Rooms/Rooms{,_003,_009}.json` and via `tools/ue_import/import_shuangjin_assets.py --resolve-plan` updating `Staging/City/Placement_D4{,_007,_008,_009}.json`) and `tools/art/test_shuangjin_sites.py` (seven Grand Teahouse regression tests on reloaded FBXs, `19/19` unittest OK). Zero changes to textures, terrain, `Content/Data/SJ_*`, or other districts/landmarks.

### Lantern Street, the frame maker's steps · 2026-12-17

**Project Original · Codex environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). The D4 builders use original joinery, fittings and placement work made for this project. The owner's 1B, 3A, 5B, 4B, 7A and 8A selections under `DEC-125` informed street composition, architectural depth, room use, market density, lighting and the treatment of sheltered surfaces. All source geometry and surface maps belong to the existing project or were authored here. No external models, new bitmaps or reference pixels entered the game.

Headless Blender 5.2.5 LTS exported these thirteen registered FBXs in centimetres under `Staging/Meshes/Shuangjin/`. Each builder accepts the listed stems after `-- --only`.

- `tools/dcc/build_shuangjin_world_infra.py` builds `Streets/SM_Street_D4_Connections.fbx`. The open court has a masonry bed, pegged deck, tiled sample rail, drying pegs and a trestle bench with a twelve-rib shade on the jig. The cut steps, threshold returns at 036 and 037, fitted gate feet and stone cheeks follow the existing street levels. The shared paving at HUB_D4_01 and HUB_D4_02 now omits duplicate stones and sets staggered caps 4 mm above the bedding course. Hand-laid UVs use the project masonry, weathered wood, paving and contact details. The cap adds `RoofTileWrap` after the five existing street slots.
- `tools/dcc/build_shuangjin_kits.py` rebuilds `Kits/SM_Kit_D4_{01,02,03,05,06,07,08,09,10}.fbx`. Narrow party eaves, shortened hips, rails and open galleries fit the neighboring houses. The kit and room builders share flight and landing dimensions through `shuangjin_common.py`. These buildings retain their six material slots and existing entrance sockets.
- `tools/dcc/build_shuangjin_connectives.py` rebuilds `Connectives/SM_Conn_MarketArcade_{06,08}.fbx`. Timber toe boards rest on sleepers beside the paved lane. Benches with housed stretchers flank the clear openings. A timber trough catches the eave above 047. The framed gables use the existing plaster slot.
- `tools/dcc/build_shuangjin_world_infra.py` also rebuilds `Streets/SM_Street_D6_Connections.fbx`. The west shrine screen and its collision boxes move 6 cm outwards to clear the sill on the replacement `SM_Conn_MarketArcade_07` porch.

`tools/city/build_layout.py` sets the two gate and span seats. `tools/dcc/shuangjin_street_levels.py` sets the adjoining scene level. `tools/dcc/build_shuangjin_interiors.py` fits project furnishings into the revised rooms. `tools/ue_import/import_shuangjin_assets.py` places the existing lanterns, trade stock and small articles and registers the revised fixtures. `tools/ue_import/assemble_shuangjin.py` sets the street cords on their supports. The work retains the city seed, original terrain and existing color, normal and packed surface sources.

### Grand Canal Bazaar, western shade pairs · 2026-12-16

**Project Original · Codex environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). The two registered `ART-033` flax spans were rebuilt from project geometry in headless Blender 5.2 LTS with `tools/dcc/build_shuangjin_connectives.py`. The builder sweeps the tapered shoes and housed braces, aligns the timber grain, laces staggered panels to fixed stays and binds the raised blinds. It exports centimetre FBXs to `Staging/Meshes/Shuangjin/Connectives/SM_Conn_OverheadSpan_{02,08}.fbx` with the original pivots, sockets, seven UBX boxes per span, slot order and anchored wind channels. The rebuild selection is `--only SM_Conn_OverheadSpan_02 SM_Conn_OverheadSpan_08`.

The `ART-032` arrangements in `tools/dcc/build_shuangjin_scenes.py` reuse project `ART-027` carts, counters, chests, hampers and wares with `ART-030` meal and ceramic details. `tools/ue_import/import_shuangjin_assets.py` seats the paired shades on the bazaar stones. Both spans sample the existing `T_Arch_TimberWeathered` and the plain work-flax half of `T_SJ_BazaarCloth` (`LD2`). The reference for the layout and light was the owner's 4B selection under `DEC-125`. All reference pixels remain separate from the game assets. The pass introduced no bitmap sources or third-party content.

### Harbor Shrine, the offering walk and beacon watch · 2026-12-16

**Project Original · Codex environment art · commercial use and redistribution with The Winds of Murim** (`ART-RULE-003`). This v0.2.7 pass builds on the project's v0.2.6 signal tower study. Original joinery, writing desks and offerings pick up the lotus in the gate. The rebuilt watch stair and tower screens lead to the existing worktable and bronze beacon on the upper deck. The shrine approach uses existing Shuangjin stone, wood, metal, paper and cloth finishes. The crosswise sill keeps its own stone chart and the forecourt flags retain their course coordinates. `ART-025-A` view 6A informed the composition only. No third-party geometry, new textures or reference pixels were imported.

Rebuild the seven registered FBXs in Blender 5.2.5 from `tools/dcc/` with `--only` and the stems below. All output paths are under `Staging/Meshes/Shuangjin/`.

- `ART-020` · `build_shuangjin_world_infra.py` → `Streets/SM_Street_D6_Connections` for offerings in the two galleries and fitted stonework under the shrine doors.
- `ART-033` · `build_shuangjin_connectives.py` → `Connectives/SM_Conn_Paifang_06` and `Connectives/SM_Conn_MasonryRetain_06` for the writing bays, gate carving and both uses of the shared stair.
- `ART-025` · `build_shuangjin_landmarks.py` → `Landmarks/SM_Landmark_HarborShrine_Ext`, `Landmarks/SM_Landmark_HarborShrine_Int`, `Landmarks/SM_Landmark_SignalTower_Ext` and `Landmarks/SM_Landmark_SignalTower_Int`.

`tools/dcc/build_shuangjin_interiors.py` moves the existing rolled mat `LM_HarborShrine_Sp_Sanctuary_Bay3` beside its companion to clear the turn at the altar. Rebuilding the room register and placement plan updates `Staging/City/Rooms/Rooms.json`, `Rooms/Rooms_008.json`, `Placement_D6.json` and `Placement_D6_003.json`. The door variants, lot boundaries, terrain and catalog IDs are unchanged.

### Grand Canal Bazaar, weighing tea under the west shades · 2026-12-16

**Project Original · Codex environment art · commercial use and redistribution with The Winds of Murim** (`ART-RULE-003`). The v0.2.7 local pass develops the project's v0.2.6 hanging-stock study. The two recovered trial exports were reproduced in Blender 5.2.5 for comparison. The retained source in `tools/dcc/build_shuangjin_connectives.py` builds new open wickerwork, closed cord loops and gathered sample bags. The bridge-end rack has two hollow measures and a marked weighing beam with a sliding weight, three-point sling and lined pan. The tray bands and alternating cane strips use the existing `TimberWrap` and plain fields of `BazaarClothClamp`. All attachments are rigid. The original blind and shade wind weights remain on the animated fabric.

Rebuild the two registered `ART-033` meshes with `--only SM_Conn_OverheadSpan_02 SM_Conn_OverheadSpan_08` into `Staging/Meshes/Shuangjin/Connectives/`. The existing `Bazaar_Shade_1`, `CONN_D2_028`, `Bazaar_Shade_2` and `CONN_D2_034` instances serve the `ART-027` and `ART-032` market. No new asset IDs, textures, third-party artwork, placement pages or changes to collision. `ART-027-B` informed the composition only.

### Grand Canal Bazaar, middle arch landing · 2026-12-16

**Project Original · Codex environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). This entry was reconstructed from the source and output records of `20261216T041116Z-b4f2f718`. In headless Blender, `tools/dcc/build_shuangjin_world_infra.py` forms the D2 approach, pitched steps, crosswise stone treads, quay returns, cap courses and bridge bearings. Rebuild `ART-020` and `ART-023` with `--only SM_Street_D2_Connections SM_Port_StoneArch_03`. The registered outputs are `Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx` and `Staging/Meshes/Shuangjin/Waterfront/SM_Port_StoneArch_03.fbx`. These use the existing stone, masonry, wharf timber, joinery and contact surfaces.

The `ART-032` stock arrangements at `STL_D2_049` and `STL_D2_053` are authored in `tools/dcc/build_shuangjin_scenes.py`. The meal, drying rack, indigo cloth, brush and ledger reuse `ART-027` and `ART-030` designs. `tools/ue_import/import_shuangjin_assets.py` resolves the street and stall placements. Owner selections 1B, 2A, 4B and 8A under `DEC-125` informed the street frame, freight edge, cloth and shelter. No new image source, reference pixels or third-party assets were introduced.

### Twin-Ford Wharves, tea inspection arcade · 2026-12-16

**Project Original · Codex environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). Headless Blender 5.2.5 LTS rebuilt the registered `ART-033` arcade from project geometry. Run `tools/dcc/build_shuangjin_connectives.py` with `--only SM_Conn_MarketArcade_01` after regenerating the catalog with `tools/dcc/shuangjin_common.py --catalog`. The builder beds six stone shoes on the D1 quay, turns timber columns and models jointed knees, lattice transoms, reed blinds, a shop marker, coiled hemp, a receiving rack and a two-height packing counter. The rolled hems, work cloth and loose end of cord are modeled in place. The original tiled roof, pivot and sockets remain. The centimetre export `Staging/Meshes/Shuangjin/Connectives/SM_Conn_MarketArcade_01.fbx` has 33 UBX boxes.

`Plan.wharf_goods` in `tools/ue_import/import_shuangjin_assets.py` places existing `ART-027` trade stock and `ART-030` personal details at `CONN_D1_019` and the `ART-032` inbound tea check `SCN_D1_01`. The plan seats the inspection row on the finished stone course. The existing `T_SJ_Trade` and `T_Props_StreetDressing` atlases supply cane, timber, fittings, bindings, linen and the bordered tea motif. The first four slots still use `T_SJ_ConnectiveStone`, `T_SJ_WeatheredPlaster`, `T_Arch_RoofClayTile` and `T_Arch_TimberWeathered`. The local composition follows the freight edge in 2A and the sightlines in 4B and 5B under `DEC-125`. No reference pixels, third-party material or new bitmap sources were used in the game assets.

### Shuangjin Proper, working streets and thresholds · 2026-12-16

**Project Original · Codex environment art pass · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). This pass follows the owner's `DEC-125` selections 1B, 2A, 3A, 4B, 5B, 6A, 7A and 8A under the approved SJ022 art contract. All construction, UV work, trade scenes and placement changes use the project's own geometry and atlases. No third-party content, reference pixels or new bitmap sources entered the game.

Headless Blender 5.2.5 LTS rebuilt the following registered designs in centimetres. The paths below are relative to `Staging/Meshes/Shuangjin/`. The preceding Twin-Ford and middle arch entries cover the tea inspection arcade and arch.

- `tools/dcc/build_shuangjin_world_infra.py` rebuilt `Streets/SM_Street_D{1…6}_Connections.fbx` and `Waterfront/SM_Port_FreightPier_03.fbx`. The six paving networks keep their courses and collision outside ground-floor interiors. Stone landings connect the D4 terrace fork, D5 tailor's steps and D6 offering galleries. The timber pier carries the empty and loaded skids. `tools/dcc/shuangjin_street_levels.py` supplies the measured paving levels used to seat outdoor trades.
- `tools/dcc/build_shuangjin_connectives.py` built the customs balance, tailor's moon gate, sheltered veranda, fork steps, supper lamp supports and shrine lintel in `Connectives/SM_Conn_{CivicFocal_09,CourtyardWall_05,MarketArcade_04,MasonryRetain_10,OverheadSpan_04,Paifang_06}.fbx`.
- `tools/dcc/build_shuangjin_doors_props.py` formed the sail patch frame, cloth roller and stands for offering slips in `Props/SM_Trade_{Domestic_03,Domestic_06,Ritual_01,Ritual_05}.fbx`. On the frame, the linen, hems, repair, stitches and indigo sample share the two-sided `StreetDressingClamp` fabric binding. The blue weave uses the plain area above the tea emblem. The rigid roller cloth and both selvedges have closed edges and UVs that follow the length of the bolt. `tools/dcc/build_shuangjin_interiors.py` fitted folded cloth and bolts to `Interiors/SM_Int_Furniture_34.fbx` and arranged the service counter and cutting bench at `BLD_D2_065`.
- `tools/dcc/build_shuangjin_scenes.py` and `tools/ue_import/import_shuangjin_assets.py` arrange existing stock, furniture, lamps and traces of work in the city's scene, stall, room and placement tables. `tools/ue_import/assemble_shuangjin.py` binds those placements to the Shuangjin partition, with the local contact, lighting and weather effects. The fork also reuses `SM_Conn_CourtyardWall_02` as a planted screen. The board images remain separate from the game assets.
- On city-local UE5 surfaces, `tools/ue_import/build_shuangjin_materials_vfx.py` selects the original PBR atlases on reduced prop meshes. `M_MurimArchitecture` and `M_MurimInteriorProp` in `/Game/Materials/Shuangjin` use `UsePropSections` on the existing trade and dry household instances. The red and green vertex channels select timber and trim on rigid triangles of LOD1 and LOD2 for 370 props. Untagged faces, including LOD0, return the base sample before either additional atlas is read. The material binding step keeps the source FBX slots and LOD0 intact. Cloth and lettering stay separate. The five cloth-seam exceptions and all garden wind weights retain their original buffers. The material sources, attribution and redistribution terms are unchanged.

## Shuangjin Proper — `v0.2.1`

### SJ021 procedural sources and catalog

**Project Original · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). The Implementer’s `tools/city/build_layout.py` supplies the city layout in `Content/Data/`. The Technical Artist’s `tools/dcc/shuangjin_common.py --catalog` combines it with project design rules to generate `Staging/City/Catalog.json` and its five pages: 649 mesh definitions, including 530 counted variants. These are specifications, not proof of export. No third-party art or reference-board pixels are inputs.

| Family | Source and derivation |
|---|---|
| `ART-020` / `ART-021` | Technical Artist: `tools/terrain/generate_shuangjin_terrain.py` uses `ArtSource/Terrain/Shuangjin.terrain`, `Shuangjin.vars.json` (seed `108020`) and the city layout to bake height, masks and water flow under `Staging/Terrain/`. `T_Shuangjin_ContactMap.png` derives shore distance from H16 and obstacle distance from catalog hull spans, pile sockets and berth anchors; B/A encode chop shelter and edge strength. It is not the Designer’s Contact wear atlas. |
| `ART-030` | The catalog defines 176 `SM_Trace_*` incidental objects and wear traces for Technical Artist Blender authoring (`ARCH-005`). It assigns the Designer’s Lettering atlas to documents, Textile to cloth, Trade to meals, Contact to wear and Household to the remaining objects. |
| `ART-031` | Implementer and Technical Artist: `Content/Data/ShuangjinMotion.json` supplies timing and wave parameters for 14 coordinated environmental motions using project assemblies, materials and effects, not additional models. |
| `ART-032` | Technical Artist: `tools/dcc/build_shuangjin_scenes.py` combines original work sequences with district scene records and catalog supports to generate 72 outdoor activity recipes in `Staging/City/Scenes/Scenes.json` and its pages. Placements reuse `ART-027` and `ART-030` variants. |

### Designer source plates (`ARCH-003`)

**Project Original · Designer · commercial use and repository redistribution with The Winds of Murim** (`ART-RULE-003`). This applies to all six Detail families and the HardwareTrim revision. Seven original text-only 2K plates (one per family, including metal stock) came from Google AI Studio `gemini-nano-banana-3` through `tools/art/generate_nano_banana.py`, no seed or image input supplied. The nine `DEC-117` boards were used for inspection only. No stock art, game extractions, external glyph files or board pixels were used.

Local finishing used Python 3, Pillow 13.0.0, NumPy 2.5.5 and SciPy 1.18.1. Work included material-specific de-lighting, isolating underglaze pigment, building the bronze socket and diagonal inlay, aligning the embroidered border, and drawing the parcel ties. Joinery also uses grain from the project's `T_Interior_FurnitureWood_D`. Heights were built locally from registered material masks, geometric profiles and filtered surface detail: e.g. shallow ink on paper, thread above a patch, a hollow grip, and wear **below** the tread. No remote height generation. The final PNGs, not intermediate plates or previews, are authoritative.

[NanoBanana_Manifest.json](NanoBanana_Manifest.json) pins all **152 PNGs**: 138 byte-identical, two revised, twelve added. SHA-256 over the sorted records (`sha256`, two spaces, repository-relative path, LF; hydrated bytes): `95582b1c7904b92098bb8538e038a98b01127d2c99443e05891a2b490c0550ee`. The 140-file count and digest below describe the previous release. Fonts, UI, VFX and Vista are unchanged.

### Detail atlas handoff

`ArtSource/Concepts_2D/Shuangjin/Detail/T_SJ_<family>_{D,H}.png` → `Staging/Textures/Shuangjin/Detail/T_SJ_<family>_{D,N,ORM}.png` (`ARCH-005`). Each source pair is 2048², sRGB RGB8 base color and linear grayscale8 relief (white higher). Clamp. Each table column lists one image row **left to right**, top row first. For zero-based cell `(column,row)`, sample texel centers from `(512 × index + 16.5) / 2048` through `(512 × index + 495.5) / 2048` on each axis. Both maps extend their own edge pixels 16 px on all sides. Filter within each island before mip packing. Split larger surfaces at panel joins, skipping both gutters: Textile row 4 columns 1–2 form a continuous 960×480 lotus-and-key border; Lettering row 2 columns 3–4 pair as 客棧. Do not mirror lettering.

| Family / downstream use | Row 1 | Row 2 | Row 3 | Row 4 |
|---|---|---|---|---|
| Joinery · ART-022/024/025/026/028 | end grain, pegged tenon, butterfly, scarf | wave plate, patinated stock, flush grip, lotus plate | lacquer, lozenge, key, lattice | cloud, lotus, pine, wave corner |
| Trade · ART-027/030/032 | loose tea, pressed tea, green tea, buds | rice, adzuki, mung, spices | wrapper, tied parcel, split bamboo, sack | chest, indigo bundle, straw braid, sail seam |
| Household · ART-025/026/027/030/032 | celadon flower, glaze, blue sprig, clay | book paper, folded paper, ruled ledger, binding | wicker, bamboo slips, case, end grain | sesame bread, rice, scallion, cutting board |
| Textile · ART-025/026/027/030 | linen patch, blue patch, whipstitch, darn | indigo, flax, sage, madder | sprig, lattice, cloud, flower | border left, border right, striped cloth, quilt |
| Lettering · ART-022/027/032 | 茶 酒 米 布 · paper | 藥 香 客 棧 · flax | 舟 行 南 北 · indigo | 山 水 春 福 · painted timber |
| Contact · ART-020/022/023/024/025/026/027/028/030/032 | cup rings, ink, cuts, grains | tread, sill, drag, rope | step, moss joint, lime loss, soot | piling, hull, algae, leaf joint |

**Only Joinery row 2 is bronze** in these six sets (full fitting cells, pixel rows 512–1023 including dilation). All other new regions are dielectric, including ochre lettering and embroidery. For `2B` use the socket centered in row 2 column 3, roughly the central half-width of the cell, on both faces of flush sliding grips; keep the track clear. The inherited `Doors/T_Door_HardwareTrim_{D,H}` retains its four-column layout. The old hinge height broke up under the packing contour; the repaired plate and pull now have continuous raised profiles, the six iron bosses have independent rounded heights, and metal color no longer supplies the fixed highlights. Keep the inherited metal regions below.

`ARCH-006`: combine Joinery with the inherited Architecture, Doors and Landmarks pairs. `ARCH-005`: register Household and Textile to the repair, meal and document supports, not an entire room. `ARCH-007`: keep Ground and Waterfront tiling; place Contact at actual thresholds, joints, haul paths and waterlines, not as tiled dirt or baked wetness. `ARCH-012`: carry the same Trade tea grade from chest to scale and ledger; combine the existing Lighting paper/mask with Joinery fittings and local soot. These are source dependencies, not additional counted objects or approval of downstream renders.

---

## Shuangjin source inventory — `v0.2.0` (`ARCH-002`)

**Project Original · Designer · commercial use and redistribution with The Winds of Murim** (`ART-RULE-003`). The 61 new PNGs are project artwork, not licensed stock. Twelve text-only Google AI Studio generations (`gemini-nano-banana-3` via `tools/art/generate_nano_banana.py`, no remote seed supplied) provided mineral, timber, craft, stone, roof, hardware, freight, relief, parlor, harbor, fire and lacquer plates. No reference files were supplied to the generator. The [owner selections](../docs/decisions.md#v020-decisions) guided visual inspection only. No external game or third-party art was used. Font licenses remain separate (§6.4).

Designer finishing: Python 3.12.3, Pillow 13.0.0, NumPy 2.5.5 and SciPy 1.18.1; local variation seed `108020`, masonry courses `18`–`24`. Work included color balancing, minimum-error quilting, grain alignment, individual stone beds, chipped edges, relief heights, original rail and lattice patterns, UV assembly, registered light masks, flame isolation and supersampled UI linework. The finished PNGs are the inputs, not remote regenerations. [NanoBanana_Manifest.json](NanoBanana_Manifest.json) records individual SHA-256 values for all **140 PNGs** (79 inherited + 61 new). SHA-256 of the 61 new records sorted by path, each formatted as lowercase digest, two spaces, repository-relative path and LF: `35d04f7a3b8a4e251a3c7a6a458105e1a7cec2724feb856511eb2e37b955627f`. Hash the PNG bytes after LFS checkout, not the pointers.

### Family register and staging handoff

The ten **Reuse** families are `ART-003`, `ART-004`, `ART-005`, `ART-006`, `ART-007`, `ART-011`, `ART-015`, `ART-016`, `ART-017` and `ART-018`. See §§1–3 and 6 for their original project sources and font notices. The following register covers all seven **Modify** and ten **New** families. All retain project commercial and redistribution rights as in §1.1; entries for downstream work describe the source dependency, not engine sign-off.

| Family | DEC-108 | Source under `ArtSource/Concepts_2D/` and use |
|---|---|---|
| `ART-008` | 6B | Technical Artist: procedural estuary sky and shafts; inherited §1.2 sky inputs, no new illustration. |
| `ART-009` | 6B | Technical Artist: exterior weather and mist use existing `VFX/T_VFX_{MistWisp,AutumnLeaf}_D.png` and procedural precipitation. |
| `ART-010` | 6B | Technical Artist: procedural wet/snow response and dry mask; the new albedos supply dry material, not baked weather. |
| `ART-012` | 8C | `UI/Shuangjin/T_UI_HudBarFrame.png` replaces the old bar for staging only; reuse §2.2 dial, needle and eight weather/season icons. |
| `ART-013` | 8C | `UI/Shuangjin/T_UI_Compass{RibbonFrame,Ticks,CenterMark}.png`; keep §2.2 paper panels and default pointer. |
| `ART-014` | 8C | Reuse the ten `UI/States/` sources. The two `ART-029` diamonds supply the new targeting distinction; verbs and control states are live, not painted labels. |
| `ART-019` | 6B | Technical Artist: outdoor particles use existing `VFX/T_VFX_{BlossomPetal,WindStreak}_D.png` and procedural motes/fireflies. |
| `ART-020` | 1B | `Shuangjin/Ground/T_ShuangjinGround_{WharfDirt,CanalFlagstone,CivicSlate,TeahousePaver,TerraceCobble,ShrineStone}` — six wrapping ground pairs in district order. |
| `ART-021` | 1B | `Shuangjin/Vista/T_LanternWard_Vista` pair + `T_LanternWard_Glow_MSK.png`. Existing water inputs per §2.1. |
| `ART-022` | 3C | `Shuangjin/Architecture/T_Arch_{TimberWeathered,TimberLacquered,PlasterLimewash,RoofClayTile,StoneAshlar,PaleShrineStone,SongJoineryTrim,LatticeScreen}` — six wrapping pairs, one horizontal trim and one paper screen. |
| `ART-023` | 2B | `Shuangjin/Waterfront/T_Waterfront_{WharfTimber,CanalMasonry}` — vertical salt-worn boards and long silver courses, both wrapping. |
| `ART-024` | 3C | `Shuangjin/Doors/T_Door_HardwareTrim` with `ART-022` timber and screen. |
| `ART-025` | 4B | `Shuangjin/Landmarks/T_Landmark_{CarvedRelief,CenterpieceProps}` — stone relief, formal plaques, dais, brocade and trade fittings. |
| `ART-026` | 5B | `Shuangjin/Interiors/T_Interior_{FurnitureWood,TextilesCeramics}` — wrapping oiled walnut and a clamped room atlas. |
| `ART-027` | 2B | `Shuangjin/Props/T_Props_{VesselsCanvas,StreetDressing}` — two clamped atlases. |
| `ART-028` | 7B | `Shuangjin/Lighting/T_Light_LanternFixtures` pair + `T_Light_LanternEmissive_MSK.png` and `VFX/T_VFX_FlameFlipbook_D.png`. |
| `ART-029` | 8C | `UI/Shuangjin/T_UI_{Reticle_Idle,Reticle_Target,InteractPromptFrame,PassTimeDial}.png`; reuse §2.2 modal, divider, keycap and states. |

### Texture and UV guide for `ARCH-004`–`ARCH-006`

`Shuangjin/` mirrors `Staging/Textures/Shuangjin/`. Each of the 25 pairs is **8-bit sRGB `_D.png` + registered linear grayscale `_H.png`** at 2048² (fixtures 1024²). `_H` is a source for packing, not an extra runtime texture. For all six grounds, roof, both architectural stones and canal masonry, `_D.A` already equals `_H` byte-for-byte. Only `LatticeScreen` (paper transmission, black ribs) and `StreetDressing` (cloth coverage) carry other alpha. Remaining pairs are RGB. Both 1024² `_MSK` files store linear intensity replicated in RGB; use the same normalized UVs as the corresponding albedo. Only the six designated metal-bearing sheets have metal regions below; other surfaces are dielectric.

Use image coordinates (§3), with an inner gutter on each sampled region. Unless marked Wrap, use Clamp. Quadrants read **TL / TR / BL / BR**.

- **Vista:** Two independent 2048×1024 harbor elevations, one per roof group. Within each, use `y=16–320` for roof material, `y=680–1008` for continuous frontage, `x=860–1188, y=380–898` for the central pavilion with UVs following its silhouette. Leave open sky between the two mesh groups; neither the tile swatch nor the full atlas is a sky backdrop. The mask isolates windows and hanging lights.
- **SongJoineryTrim:** Wrap X only. Four equal horizontal bands: honey fret, stepped smoked rail, cinnabar rail with bronze studs (centers `x=128+256i, y=1280`, radius 37 px), bronze fitting stock. **HardwareTrim:** Four equal columns: long bronze pull plate, bronze hinge, six iron bosses, lattice detail. The last column below `V=.75` splits equally into bronze and iron stock. Use the full `LatticeScreen` for translucent sliders.
- **CarvedRelief:** Four equal horizontal bands: pale plinth key, shrine mountain and tide, guild junk, ancestral pine. **CenterpieceProps:** Tea-stage cloth / carved dais / ledger / brass. **TextilesCeramics:** Unbroken ink landscape across the upper half. Below: ivory and indigo at `U=0–.25` and `.25–.5`; the remaining quadrant subdivides into celadon / clay glaze / brass / iron.
- **VesselsCanvas:** Upper half hull planks, lower left sail, lower right bamboo above rope (`V=.875` break). **StreetDressing:** Split TL into tea banner and laundry; TR awning; BL planter carving; BR subdivides into rope / bamboo / bronze / iron. Cutout alpha is confined to the upper half.
- **LanternFixtures:** Left half framed paper. Upper right split vertically into bronze and iron, except the wick insert `x=704–831, y=0–255`. Lower right embers. **Flame:** Stage to `Lighting/`; 512² RGBA, 16 row-major 128² cells, straight color and soft alpha with a clear gutter per cell.
- **UI:** Eight RGBA sprites, no mipmaps. Stage the three compass files to `UI/Panels/` (1024×64 frame, 1024×32 X-wrapping ticks, 32² diamond); stage the rest to `UI/HUD/`. Use the new 512×96 badge with `.08/.24` margins and 256×64 prompt with `.14/.25`. Both 64² reticles center on `(0.5,0.5)`; targeting adds side notches. The 256² phase dial leaves its center for live text. Retired speed, menu, rose and drag sprites remain historical sources only.

---

## 1. Provenance & License Registry through `v0.1.6` (`ART-001`–`ART-019`)

### 1.1 Release changes and rights (`ART-RULE-003`)

The table distinguishes changes to the whole family from changes to its source files. Phase D is the `v0.1.5` release; Phase E records the `v0.1.6` contracts, not sign-off on other tickets. See §6 for inputs, tool versions, seeds and SHA-256 records.

| Art IDs | `v0.1.5` Phase D | `v0.1.6` Phase E |
|---|---|---|
| `ART-001`, `ART-002` | Modify: new terrain, masks, FlowMap and full-span water meshes | Modify: four pad descriptors, bedding and wet-bank masks, curvature-driven banks and wakes |
| `ART-003`, `ART-005`, `ART-016` | Modify: foliage shading and placement; meshes reused | Modify: open deciduous, bamboo and willow silhouettes within existing atlas sets |
| `ART-004`, `ART-018` | Modify: ridge pine and aquatic placement | Reuse: same pine and aquatic sources; ridge placement handled in assembly |
| `ART-006`, `ART-007`, `ART-017` | Modify: grass shading, grotto, gorge and fringe dressing | Modify: protected short turf, continuous fringe, asymmetric rock clusters and drip-line debris |
| `ART-008` | Modify: solar arc, cloud shadows and valley depth | Modify: cull hidden overdraw; retain `DEC-078` lighting |
| `ART-009`, `ART-011`, `ART-012`, `ART-013`, `ART-019` | Reuse | Reuse: precipitation, title, HUD, panels, cursors and ambient effects |
| `ART-010`, `ART-014` | Reuse | Modify: ripple sampling and disabled-control contrast; no new textures |
| `ART-015` | Reuse | Modify: correct Adobe notice and supply both licenses; no font binary changes |

The project owner retains commercial use and redistribution rights in the original artwork, procedural sources and derived terrain, meshes, textures and UI. This does not relicense the two font programs: retain each copyright and full SIL OFL 1.1 when bundling or redistributing; do not sell the fonts by themselves or use the reserved name on a modified font without permission. The rendered wordmark is artwork, not a font program. FreeType is separately credited under the FreeType Project License. Neither owner boards nor external reference imagery are production inputs for distribution.

### 1.2 Inherited source inventory (`v0.1.4` origin; current font credits)

The original ticket numbers and Phase C dispositions below document how each family entered the pipeline. §1.1 applies the subsequent release changes.

| Art ID | Asset Family | Disposition (`v0.1.4`) | Owner / Authored By | Source Path(s) | Commercial License / Provenance | Locked Direction (`DEC-055` / `DEC-064`) |
|---|---|---|---|---|---|---|
| **ART-001** | Home Valley Landscape Terrain, Micro-Relief & Layered Horizon Peaks | Modify | Designer (`v0.1.4` `ARCH-002`: 5 refreshed delighted seamless `2048×2048` ground `_D`/`_H` pairs free of `2×2` repeats, mirror seams, and border blur) + Technical Artist (`ARCH-003`/`004`: Gaea 2 Swarm `HomeValley.terrain` & `250k`-droplet Lagrangian/D-∞ solver, 3-tier `SM_HorizonRidgeRing`, float32 PBR packing) | `ArtSource/Concepts_2D/Environment/Ground/T_Ground_{Meadow,Bench,Rock,Woodland,Streambed}_{D,H}.png`; `ArtSource/Terrain/HomeValley.terrain`, `ArtSource/Terrain/HomeValley.vars.json` (`ARCH-003`) | **Project Original** — Original artwork and deterministic terrain graphs created exclusively for *The Winds of Murim* (all rights held by project owner; full commercial & redistribution rights) | `DEC-055` Family 1 Option A — Sunlit Jiangnan Limestone & Jade Stream (buff-grey limestone, sunlit olive-emerald meadow & upland bench, mossy woodland loam, pale-grey/ochre cobble streambed) |
| **ART-002** | Flowing Mountain Stream, Natural Pool, Shallow Cobble Beds & Boulder Foam | Modify | Designer (`v0.1.1` `ARCH-002`: periodic water wave `_H` fields, crystalline alpine `T_Water_BankFrost_{D,H}`, seamless `T_Water_BoulderFoam_D`) + Technical Artist (`ARCH-003`/`004`: D-∞ `T_Water_FlowMap`, spline/pool FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Water/T_Water_{Flow,RippleDetail}_H.png`, `T_Water_BankFrost_{D,H}.png`, `T_Water_BoulderFoam_D.png` | **Project Original** — Original artwork and deterministic periodic wave height fields created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 1 Option A + Family 3 Option B (crystal jade-teal water revealing cobbles, crisp white directional boulder foam collars, pure alpine Winter frost banks) |
| **ART-003** | Deciduous Broad-Leaf Trees | Modify | Designer (`v0.1.1` `ARCH-002`: seamless hardwood bark + broad-leaf/blossom source) + Technical Artist (`ARCH-004`: 3D-baked Cycles `T_Leaf_Deciduous_*` co-owned per `DEC-061`, 2-slot tree FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Deciduous_{D,H}.png`, `T_Leaf_Deciduous_{D,H}.png`; 3D Cycles bake (`tools/dcc/bake_botanical_atlases.py`) | **Project Original** — Original botanical source art & deterministic Cycles bakes created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 2 Option A — Wuxia Cinematic Naturalism (dense sunlit jade-olive broad-leaf sprigs TL/TR/BL; soft blush-pink Spring peach blossoms isolated in BR) |
| **ART-004** | Mountain Evergreen / Pine Trees | Modify | Designer (`v0.1.1` `ARCH-002`: dark ridge-pine bark + pine needle source) + Technical Artist (`ARCH-004`: 3D oblique Cycles pine fascicle bake `T_Leaf_Pine_*` per `DEC-061`, `18k–28k`-tri 2-slot Huangshan sentinel pine FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Pine_{D,H}.png`, `T_Leaf_Pine_{D,H}.png`; 3D Cycles bake (`tools/dcc/bake_botanical_atlases.py`) | **Project Original** — Original botanical source art & deterministic Cycles bakes created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 2 Option A — Wuxia Cinematic Naturalism (dark furrowed pine bark; warm evergreen `#1E3A24`–`#3B5E34`, `[28%, 48%]` airy 3D needle fascicles) |
| **ART-005** | Bamboo Groves | Modify | Designer (`v0.1.4` `ARCH-002`: separated seamless `1024×1024` waxy jade culm + 3 buff-ivory nodal ring source maps `T_Bark_Bamboo_{D,H}.png` with `35–45 cm` internodes, retiring `T_Bamboo_CulmLeaf_{D,H}.png`) + Technical Artist (`ARCH-004`: `T_Bark_Bamboo` packing, 3D Cycles `[24%, 36%]` airy `T_Leaf_Bamboo_*` bake per `DEC-061`, 2-slot arching bamboo FBXs) | `ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Bamboo_{D,H}.png`; 3D Cycles `T_Leaf_Bamboo_*` (`tools/dcc/bake_botanical_atlases.py`) | **Project Original** — Original botanical source art & deterministic Cycles bakes created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 2 Option A + `DEC-064` `PC-03` (waxy jade culm with 3 crisp buff-ivory double-ridged nodal rings tiling seamlessly vertically + airy `[24%, 36%]` feathery lance-leaf plumes) |
| **ART-006** | Valley Meadow Grass, Wildflowers, Reeds & Understory Shrubs | Modify | Designer (`v0.1.1` `ARCH-002` + `v0.1.3` `REM2-DES`: `T_Groundcover_Atlas_{D,H}`, refined `T_Wildflower_Atlas_{D,H}`) + Technical Artist (`ARCH-004`: opaque 3D curved geometry grass tufts `SM_Groundcover_{Grass,ClearingTurf}_01`, 3/4 cupped Cycles wildflower bake, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Groundcover_Atlas_{D,H}.png`, `T_Wildflower_Atlas_{D,H}.png`; 3D Cycles bake (`tools/dcc/bake_botanical_atlases.py`) | **Project Original** — Original botanical source art & deterministic Cycles bakes created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 2 Option A + `DEC-064` `PC-03` (opaque 3D geometry meadow/clearing grass tufts, dry-bank reeds, understory shrub, 3/4 cupped cream/gold/lilac/blush wildflowers) |
| **ART-007** | Layered Mountain Cliff Walls, Outcrops, Scree & Stream Boulders | Modify | Designer (`v0.1.4` `ARCH-002`: delighted natural cleaved Jiangnan weathered karst limestone `2048×2048` `T_Rock_Mountain_{D,H}.png` with vertical dissolution flutes, hairline calcite veins, zero masonry courses, zero baked shadows, rich non-flat `_H` for Nanite displacement) + Technical Artist (`ARCH-004`: `150k–350k`-tri cliff & `40k–80k`-tri boulder/scree voxel-cleaved `ArtSource/Raw3D/Rocks/*.ply` sculpts, `_D.A` displacement packing) | `ArtSource/Concepts_2D/Environment/Rocks/T_Rock_Mountain_{D,H}.png`; `ArtSource/Raw3D/Rocks/*.ply` (`ARCH-004`) | **Project Original** — Original geological surface art and deterministic procedural/voxel-cleaved `Raw3D` karst sculpts authored exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 1 Option A + `DEC-064`/`DEC-065` `PC-02` — Sunlit Jiangnan Karst Limestone (cleaved buff-grey/slate rock facets, vertical dissolution flutes, hairline warm-white calcite veins, zero masonry blocks) |
| **ART-008** | Sky Dome, Sun/Moon Cycle, Cloud Atmosphere & Light Shafts | Modify | Technical Artist (`ARCH-004`/`005`/`006`: `SM_RidgeCloudBank_01`, procedural `T_Sky_CloudNoise`, `T_VFX_RidgeCloud_D`, `T_LUT_MurimShanshui`, UE5 SkyAtmosphere/VolumetricCloud/LocalFog/LightShafts & `DefaultScalability.ini` tiers) | Procedural (`tools/art/pack_pbr_maps.py`, `tools/dcc/build_horizon_ring.py`) | **Project Original** — Deterministic procedural assets authored exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 3 Option B — Crisp High-Altitude Alpine Clarity (clean pale-gold sunbeams & Day shafts, crisp alpine daytime sky, drifting white ridge cloud-banks, high-contrast silver-slate Night) |
| **ART-009** | Weather Precipitation, Layered Valley Mist & Seasonal Leaf Fall | Modify | Designer (`v0.1.1` `ARCH-002`: soft horizontal *shan-shui* `T_VFX_MistWisp_D` and warm amber-russet/honey-gold 2×2 `T_VFX_AutumnLeaf_D`) + Technical Artist (`ARCH-004`/`005`: rain/snow/ripple sprites & 4 core Niagara systems) | `ArtSource/Concepts_2D/VFX/T_VFX_MistWisp_D.png`, `T_VFX_AutumnLeaf_D.png`; procedural rain/snow/ripple in `tools/art/pack_pbr_maps.py` | **Project Original** — Original 2D VFX sprites & procedural generators created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 3 Option B + Family 2 Option A (soft stratified non-blotchy alpine valley mist, crisp warm amber-russet/ochre/sienna/honey-gold fallen dry-Autumn leaves) |
| **ART-010** | Dynamic Weather & Seasonal Surface State Shifts | Modify | Technical Artist (`ARCH-004`/`005`/`006`: UE 5.8 Substrate multi-slab `MF_MurimWeatherSurface`, `MPC_MurimWorldState`, procedural `T_Weather_{SnowBreakup_ORM,PuddleNoise_ORM,SnowSparkle_N}`) | Procedural (`tools/art/pack_pbr_maps.py`, `tools/ue_import/build_materials_vfx.py`) | **Project Original** — Deterministic procedural shaders & maps authored exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 3 Option B + `DEC-066` `PC-04` — Substrate multi-slab dielectric water-film coat, sky-reflecting rain puddles, crystalline sunlit Winter snow micro-sparkle |
| **ART-011** | Title Screen Overlay & Brand Wordmark | Modify (`DEC-064`) | Designer (`v0.1.4` `ARCH-002`: Song-dynasty dark xuan-paper / woven-silk micro-grain in `#1E1C1A` lacquer panels, brushed sumi-ink rim polish, calligraphic-serif *Kaisei Tokumin* `T_UI_TitleWordmark` with carved cinnabar chop seal) → Technical Artist (`ARCH-004`/`005`: staged & imported by default) | `ArtSource/Concepts_2D/UI/Title/T_UI_{TitleWordmark,TitlePanel,PrimaryBtnFrame}.png` | **Project Original** — Original Song-dynasty dark lacquer-ink UI chrome & wordmark artwork created for *The Winds of Murim* (wordmark typeset using `SIL OFL 1.1` *Kaisei Tokumin Medium*) | `DEC-064` `PC-05` + `DEC-042` Family 4 Option B — Song-Dynasty Xuan-Paper Dark Lacquer-Ink Slate (`#1E1C1A`, antique bronze-gold, carved cinnabar chop seal) |
| **ART-012** | Clock, Calendar & Weather HUD Bar | Modify (`DEC-064`) | Designer (`v0.1.4` `ARCH-002`: dark xuan-paper / woven-silk micro-grain & brushed bronze finish on `T_UI_HudBarFrame` & `T_UI_SunMoonDialBg`, preserving all 13 crisp warm-ivory silhouette icons & dial needle) → Technical Artist (`ARCH-004`/`005`) | `ArtSource/Concepts_2D/UI/HUD/T_UI_{HudBarFrame,SunMoonDialBg,SunMoonDialNeedle}.png`, `T_UI_Icon_{Season_*,Weather_*,Clock_*,Menu}.png` | **Project Original** — Original Song-dynasty HUD bar, astronomical dial, and monochrome warm-ivory icon suite created exclusively for *The Winds of Murim* | `DEC-064` `PC-05` + `DEC-042` Family 4 Option B |
| **ART-013** | Compass Rose, System/Settings Panels & Mouse Cursor | Modify (`DEC-064`) | Designer (`v0.1.4` `ARCH-002`: uniform `#1E1C1A` dark xuan-paper / woven-silk micro-grain on `T_UI_ModalFrame`, `T_UI_CompassBase`, `T_UI_KeycapBadge`, brushed sumi-ink & bronze-gold `T_UI_DividerLine`; preserving pixel-exact needle center & cursor hotspots) → Technical Artist (`ARCH-004`/`005`) | `ArtSource/Concepts_2D/UI/Panels/T_UI_{CompassBase,CompassNeedle,ModalFrame,DividerLine,KeycapBadge,Cursor_Default,Cursor_CameraDrag}.png` | **Project Original** — Original compass, modal chrome, brushed divider, keycap badge, and 2-state custom cursor art created exclusively for *The Winds of Murim* | `DEC-064` `PC-05` + `DEC-042` Family 4 Option B + Default D2 |
| **ART-014** | UI Interactive Control States | Modify (`DEC-064`) | Designer (`v0.1.4` `ARCH-002`: tactile xuan-paper / woven-silk micro-grain, brushed bronze corner warmth, and carved cinnabar lacquer grain on `T_UI_State_*` & `T_UI_Slider*`, preserving 100% of `v0.1.0` 5-state non-color differentiation & crisp checkbox/dropdown silhouettes) → Technical Artist (`ARCH-004`/`005`) | `ArtSource/Concepts_2D/UI/States/T_UI_State_{Idle,Hover,Pressed,Selected,Disabled}.png`, `T_UI_{Checkbox_Off,Checkbox_On,DropdownArrow,SliderTrack,SliderThumb}.png` | **Project Original** — Original 9-slice non-color differentiated state frames and form controls created exclusively for *The Winds of Murim* | `DEC-064` `PC-05` + `DEC-042` Family 4 Option B + Default D2 |
| **ART-015** | UI Typography & Font Set | Modify (`DEC-064`) | Upstream open-source static fonts curated & verified by Designer (`v0.1.4` `ARCH-002`: replaced Roman *Cinzel* with East-Asian calligraphic serif *Kaisei Tokumin Medium*; retained *Source Sans 3 Regular* verbatim) | `ArtSource/Concepts_2D/UI/Fonts/MurimDisplay.ttf` (*Kaisei Tokumin Medium*, static, unmodified upstream binary) + `MurimDisplay-LICENSE.txt`; `ArtSource/Concepts_2D/UI/Fonts/MurimBody.ttf` (*Source Sans 3 Regular*, static, unmodified upstream binary) + `MurimBody-LICENSE.txt` | **SIL Open Font License 1.1 (`SIL OFL 1.1`)** — Commercial use, bundling, embedding, and redistribution permitted. *Kaisei Tokumin* © 2020 The Kaisei Project Authors (`Font-Kai/Kaisei`, no Reserved Font Names); *Source Sans 3* © 2023 Adobe (`adobe-fonts/source-sans`, Reserved Font Name `Source`). Full licenses accompany both binaries and are reproduced in [the player notices](../Build/Notices/NOTICES.txt). | `DEC-064` `PC-05` — East-Asian calligraphic-inspired static serif display (`Kaisei Tokumin Medium`) paired with legible humanist sans body (`Source Sans 3 Regular`) |
| **ART-016** | Riverside Weeping Willow Trees | Modify | Designer (`v0.1.1` `ARCH-002`: seamless furrowed `T_Bark_Willow_{D,H}` + hanging curtain source `T_Leaf_Willow_{D,H}`) + Technical Artist (`ARCH-004`: 3D Cycles willow frond bake per `DEC-061`, 2-slot willow FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Willow_{D,H}.png`, `T_Leaf_Willow_{D,H}.png`; 3D Cycles bake (`tools/dcc/bake_botanical_atlases.py`) | **Project Original** — Original botanical source art & deterministic Cycles bakes created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 2 Option A — Wuxia Cinematic Naturalism (deeply furrowed dark riverside bark; graceful backlit chartreuse-emerald hanging lanceolate frond curtains shifting to honey-gold in Autumn & bare twigs in Winter) |
| **ART-017** | Woodland Floor Debris & Shoreline Cobble Scatter | Modify | Designer (`v0.1.1` `ARCH-002`: cohesive `2048×2048` 2×2 `T_Woodland_Debris_{D,H}` atlas) + Technical Artist (`ARCH-004`: `15k–35k`-tri Nanite `ArtSource/Raw3D/Debris/*.ply` fallen logs, karst stones & shoreline cobbles, 3D-baked ferns, PBR packing) | `ArtSource/Concepts_2D/Environment/Debris/T_Woodland_Debris_{D,H}.png`; `ArtSource/Raw3D/Debris/*.ply` (`ARCH-004`) | **Project Original** — Original micro-prop source art and deterministic `Raw3D` sculpts created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 1 Option A — Sunlit Jiangnan Limestone & Jade Stream (natural woodland fern rosette, weathered mossy fallen timber, moss-draped limestone stones, smooth pale-grey/slate/ochre shoreline cobbles) |
| **ART-018** | Calm-Pool Aquatic Flora | Modify | Designer (`v0.1.1` `ARCH-002`: `1024×1024` 2×2 `T_Aquatic_Flora_{D,H}` source) + Technical Artist (`ARCH-004`: 3D cupped water-lily/bloom/rush Cycles bake per `DEC-061`, aquatic FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Aquatic/T_Aquatic_Flora_{D,H}.png`; 3D Cycles bake (`tools/dcc/bake_botanical_atlases.py`) | **Project Original** — Original botanical aquatic source art & deterministic Cycles bakes created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 2 Option A — Wuxia Cinematic Naturalism (olive-emerald notched water-lily pads, delicate restrained ivory-blush blooms, slender dark-olive submerged shallow-water rushes dormant in Winter) |
| **ART-019** | Ambient Living-World Particles & Sweeping Wind Effects | Modify | Designer (`v0.1.1` `ARCH-002`: `512×512` 2×2 SubUV `T_VFX_BlossomPetal_D` + `512×256` tapering silk `T_VFX_WindStreak_D`) + Technical Artist (`ARCH-004`/`005`: procedural `T_VFX_SunlitMote_D` & `T_VFX_FireflyGlow_D`, 4 ambient Niagara systems) | `ArtSource/Concepts_2D/VFX/T_VFX_BlossomPetal_D.png`, `T_VFX_WindStreak_D.png`; procedural motes & fireflies in `tools/art/pack_pbr_maps.py` | **Project Original** — Original 2D VFX sprites & procedural generators created exclusively for *The Winds of Murim* (full commercial & redistribution rights) | `DEC-055` Family 4 Option A — Whisper-Subtle Wuxia Atmosphere (delicate blush-pink Spring peach petals, ultra-sheer pale-silvery silk wind-gust ribbon wisps, restrained sunlit motes & warm honey-amber fireflies) |

---

## 2. Complete `v0.1.4` `ArtSource/Concepts_2D/` Inventory & `ARCH-004` Staging Map

All **83** Designer-owned production files under `ArtSource/Concepts_2D/` (`79` PNGs + `2` static `.ttf` fonts + `2` `-LICENSE.txt` sidecars = `39` Environment PNGs + `4` VFX PNGs + `40` Song-dynasty polished UI/Font files) map cleanly to `ARCH-004` (`tools/art/pack_pbr_maps.py`, with UI + Font staging enabled by default):

### 2.1 Environment & VFX 2D Sources (`ART-001`–`ART-007`, `ART-009`, `ART-016`–`ART-019` — `43` PNGs)

| Source File (`ArtSource/Concepts_2D/...`) | Status (`v0.1.4`) | Resolution & Format | Seamless / Alpha Contract | Downstream `Staging/` Outputs (`ARCH-004`) |
|---|---|---|---|---|
| `Environment/Ground/T_Ground_Meadow_D.png` + `_H.png` | **Refreshed (`v0.1.4`)** | `2048×2048` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 12.0`, `lap >= 0.65×`, `ac <= 0.42`, `mir <= 0.45`), delighted (`p05 >= 32`, `p95 <= 238`, `tb <= 8%`) | `Staging/Textures/Ground/T_Ground_Meadow_{D,N,ORM}.png` (`_D` RGBA height-in-alpha) |
| `Environment/Ground/T_Ground_Bench_D.png` + `_H.png` | **Refreshed (`v0.1.4`)** | `2048×2048` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 12.0`, `lap >= 0.65×`, `ac <= 0.42`, `mir <= 0.45`), delighted | `Staging/Textures/Ground/T_Ground_Bench_{D,N,ORM}.png` (`_D` RGBA height-in-alpha) |
| `Environment/Ground/T_Ground_Rock_D.png` + `_H.png` | **Refreshed (`v0.1.4`)** | `2048×2048` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 12.0`, `lap >= 0.65×`, `ac <= 0.42`, `mir <= 0.45`), delighted | `Staging/Textures/Ground/T_Ground_Rock_{D,N,ORM}.png` (`_D` RGBA height-in-alpha) |
| `Environment/Ground/T_Ground_Woodland_D.png` + `_H.png` | **Refreshed (`v0.1.4`)** | `2048×2048` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 12.0`, `lap >= 0.65×`, `ac <= 0.42`, `mir <= 0.45`), delighted | `Staging/Textures/Ground/T_Ground_Woodland_{D,N,ORM}.png` (`_D` RGBA height-in-alpha) |
| `Environment/Ground/T_Ground_Streambed_D.png` + `_H.png` | **Refreshed (`v0.1.4`)** | `2048×2048` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 12.0`, `lap >= 0.65×`, `ac <= 0.42`, `mir <= 0.45`), delighted | `Staging/Textures/Ground/T_Ground_Streambed_{D,N,ORM}.png` (`_D` RGBA height-in-alpha) |
| `Environment/Rocks/T_Rock_Mountain_D.png` + `_H.png` | **Refreshed (`v0.1.4`)** | `2048×2048` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless cleaved Jiangnan karst limestone (zero masonry courses, `lap >= 0.65×`, `ac <= 0.42`, `mir <= 0.45`, delighted, rich non-flat `_H`) | `Staging/Textures/Rocks/T_Rock_Mountain_{D,N,ORM}.png` (`_D` RGBA linear Nanite displacement height-in-alpha) |
| `Environment/Water/T_Water_Flow_H.png` | Preserved (`v0.1.1`) | `1024×1024` 8-bit Grayscale `L` linear | 4-way exact periodic FBM (`LR/TB RMSE <= 2.0`) | `Staging/Textures/Water/T_Water_Flow_N.png` |
| `Environment/Water/T_Water_RippleDetail_H.png` | Preserved (`v0.1.1`) | `1024×1024` 8-bit Grayscale `L` linear | 4-way exact periodic FBM (`LR/TB RMSE <= 4.0`) | `Staging/Textures/Water/T_Water_RippleDetail_N.png` |
| `Environment/Water/T_Water_BankFrost_D.png` + `_H.png` | Preserved (`v0.1.1`) | `1024×1024` 8-bit RGBA sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 8.0`), ice-white RGB everywhere + alpha fade | `Staging/Textures/Water/T_Water_BankFrost_{D,ORM}.png` |
| `Environment/Water/T_Water_BoulderFoam_D.png` | Preserved (`v0.1.1`) | `1024×1024` 8-bit RGBA sRGB | 4-way seamless (`LR/TB RMSE <= 8.0`), pure foam-white RGB everywhere + lacy alpha fade | `Staging/Textures/Water/T_Water_BoulderFoam_D.png` |
| `Environment/Foliage/T_Bark_Deciduous_D.png` + `_H.png` | Preserved (`v0.1.1`) | `1024×1024` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 8.0`) | `Staging/Textures/Foliage/T_Bark_Deciduous_{D,N,ORM}.png` |
| `Environment/Foliage/T_Bark_Pine_D.png` + `_H.png` | Preserved (`v0.1.1`) | `1024×1024` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 8.0`) | `Staging/Textures/Foliage/T_Bark_Pine_{D,N,ORM}.png` |
| `Environment/Foliage/T_Bark_Bamboo_D.png` + `_H.png` | **New (`v0.1.4`, replaces retired `T_Bamboo_CulmLeaf_*`)** | `1024×1024` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless waxy jade culm + 3 buff-ivory double-ridged nodal rings (`35–45 cm` internodes, `lap >= 0.65×`, `ac <= 0.42`, `mir <= 0.45`, delighted) | `Staging/Textures/Foliage/T_Bark_Bamboo_{D,N,ORM}.png` (paired with 3D-baked `T_Leaf_Bamboo_{D,N,ORM}.png` in `ARCH-004`) |
| `Environment/Foliage/T_Bark_Willow_D.png` + `_H.png` | Preserved (`v0.1.1`) | `1024×1024` 8-bit RGB sRGB / Grayscale `L` linear | 4-way seamless (`LR/TB RMSE <= 8.0`) | `Staging/Textures/Foliage/T_Bark_Willow_{D,N,ORM}.png` |
| `Environment/Foliage/T_Leaf_Deciduous_D.png` + `_H.png` | Preserved (`v0.1.1`; 3D-baked in `ARCH-004`) | `2048×2048` 8-bit RGBA sRGB / Grayscale `L` linear | 2×2 alpha cutout + warm RGB edge dilation (`Clamp`, strict `alpha == 0` outer border) | `Staging/Textures/Foliage/T_Leaf_Deciduous_{D,N,ORM}.png` |
| `Environment/Foliage/T_Leaf_Pine_D.png` + `_H.png` | Preserved (`v0.1.1`; 3D-baked in `ARCH-004`) | `2048×2048` 8-bit RGBA sRGB / Grayscale `L` linear | 2×2 alpha cutout + warm evergreen RGB dilation (`Clamp`) | `Staging/Textures/Foliage/T_Leaf_Pine_{D,N,ORM}.png` |
| `Environment/Foliage/T_Leaf_Willow_D.png` + `_H.png` | Preserved (`v0.1.1`; 3D-baked in `ARCH-004`) | `2048×2048` 8-bit RGBA sRGB / Grayscale `L` linear | 4 vertical hanging curtain strips alpha cutout + warm chartreuse-green RGB dilation (`Clamp`) | `Staging/Textures/Foliage/T_Leaf_Willow_{D,N,ORM}.png` |
| `Environment/Foliage/T_Groundcover_Atlas_D.png` + `_H.png` | Preserved (`v0.1.1`) | `2048×2048` 8-bit RGBA sRGB / Grayscale `L` linear | 2×2 alpha cutout (reeds/shrub/tall grass/clearing turf) + warm green RGB dilation (`Clamp`) | `Staging/Textures/Foliage/T_Groundcover_Atlas_{D,N,ORM}.png` |
| `Environment/Foliage/T_Wildflower_Atlas_D.png` + `_H.png` | Preserved (`v0.1.3` `REM2-DES`; 3D-baked in `ARCH-004`) | `1024×1024` 8-bit RGBA sRGB / Grayscale `L` linear | 2×2 alpha cutout (solid cream/gold/lilac/blush petals, clean gaps) + RGB dilation (`Clamp`) | `Staging/Textures/Foliage/T_Wildflower_Atlas_{D,N,ORM}.png` |
| `Environment/Debris/T_Woodland_Debris_D.png` + `_H.png` | Preserved (`v0.1.1`) | `2048×2048` 8-bit RGBA sRGB / Grayscale `L` linear | 2×2 mixed atlas (`TL` fern cutout dilated; `TR`/`BL`/`BR` solid `alpha = 255`, `Clamp`) | `Staging/Textures/Debris/T_Woodland_Debris_{D,N,ORM}.png` |
| `Environment/Aquatic/T_Aquatic_Flora_D.png` + `_H.png` | Preserved (`v0.1.1`; 3D-baked in `ARCH-004`) | `1024×1024` 8-bit RGBA sRGB / Grayscale `L` linear | 2×2 alpha cutout (lily pads, lotus blooms, submerged rushes) + RGB dilation (`Clamp`) | `Staging/Textures/Aquatic/T_Aquatic_Flora_{D,N,ORM}.png` |
| `VFX/T_VFX_AutumnLeaf_D.png` | Preserved (`v0.1.1`) | `512×512` 8-bit RGBA sRGB | 2×2 SubUV alpha cutout + warm amber-gold RGB dilation (`Clamp`, strict `alpha == 0` border) | `Staging/Textures/VFX/T_VFX_AutumnLeaf_D.png` |
| `VFX/T_VFX_MistWisp_D.png` | Preserved (`v0.1.1`) | `512×512` 8-bit RGBA sRGB | Soft stratified vapor alpha fade, pure alpine-white RGB, strict `alpha == 0` outer border | `Staging/Textures/VFX/T_VFX_MistWisp_D.png` |
| `VFX/T_VFX_BlossomPetal_D.png` | Preserved (`v0.1.1`) | `512×512` 8-bit RGBA sRGB | 2×2 SubUV alpha cutout + soft blush-pink RGB dilation (`Clamp`, strict `alpha == 0` border) | `Staging/Textures/VFX/T_VFX_BlossomPetal_D.png` |
| `VFX/T_VFX_WindStreak_D.png` | Preserved (`v0.1.1`) | `512×256` 8-bit RGBA sRGB | Ultra-sheer tapering horizontal silk alpha fade, pale silvery-ivory RGB, strict `alpha == 0` border | `Staging/Textures/VFX/T_VFX_WindStreak_D.png` |

### 2.2 UI Production Textures & Static Fonts (`ART-011`–`ART-015` — Song-Dynasty Xuan-Paper & Calligraphic Polish under `DEC-064`, `40` Files)

All 36 UI PNGs and 4 font/license files under `ArtSource/Concepts_2D/UI/{Title,HUD,Panels,States,Fonts}/` retain exact `v0.1.0` dimensions, alpha transparency, 9-slice margins, dial/compass pivots, cursor hotspots, and 5-state non-color differentiation while upgrading panels, chrome, wordmark, divider, and display typography under Owner Override `DEC-064`:

- **`UI/Title/` (3 PNGs — Modified `v0.1.4`):** `T_UI_TitleWordmark.png` (`1024×256`, re-typeset in *Kaisei Tokumin Medium* with brushed ivory-gold finish & carved cinnabar chop seal), `T_UI_TitlePanel.png` (`512×512`, uniform `#1E1C1A` dark xuan-paper / woven-silk micro-grain & brushed sumi-ink inner rim), `T_UI_PrimaryBtnFrame.png` (`512×128`, dark xuan-paper micro-grain & brushed bronze fretwork).
- **`UI/HUD/` (16 PNGs — `T_UI_HudBarFrame` & `T_UI_SunMoonDialBg` Modified `v0.1.4`; Needle & 13 Icons Preserved):** `T_UI_HudBarFrame.png` (`1024×128`, uniform dark xuan-paper lacquer preserving `26 px` safe fretwork padding), `T_UI_SunMoonDialBg.png` (`256×256`, subtle xuan-paper lacquer & brushed bronze bezel), `T_UI_SunMoonDialNeedle.png` (`256×256`), `T_UI_Icon_Season_{Spring,Summer,Autumn,Winter}.png` (`128×128`), `T_UI_Icon_Weather_{Clear,Mist,Rain,Snow}.png` (`128×128`), `T_UI_Icon_Clock_{Pause,Normal,Fast,Fastest}.png` (`128×128`), `T_UI_Icon_Menu.png` (`128×128`).
- **`UI/Panels/` (7 PNGs — `ModalFrame`, `DividerLine`, `CompassBase`, `KeycapBadge` Modified `v0.1.4`; `CompassNeedle` & 2 Cursors Preserved):** `T_UI_CompassBase.png` (`256×256`, uniform dark xuan-paper face), `T_UI_CompassNeedle.png` (`256×256`), `T_UI_ModalFrame.png` (`512×512`, uniform `#1E1C1A` 9-slice xuan-paper / woven-silk micro-grain for 4-tab `820×636` modal), `T_UI_DividerLine.png` (`512×32`, brushed sumi-ink & antique bronze-gold taper with carved cinnabar diamond seal), `T_UI_KeycapBadge.png` (`128×128`, subtle xuan-paper grain inside `#24211E`), `T_UI_Cursor_Default.png` (`64×64`, hotspot `(4, 4)`), `T_UI_Cursor_CameraDrag.png` (`64×64`, hotspot `(32, 32)`).
- **`UI/States/` (10 PNGs — 5 State Frames & 2 Slider Assets Modified `v0.1.4`; Checkboxes & Dropdown Arrow Preserved):** `T_UI_State_{Idle,Hover,Pressed,Selected,Disabled}.png` (`256×128`, subtle xuan-paper micro-grain & carved cinnabar seal grain on `Selected` preserving 100% of 5-state non-color differentiation), `T_UI_Checkbox_{Off,On}.png` (`64×64`), `T_UI_DropdownArrow.png` (`64×64`), `T_UI_SliderTrack.png` (`256×32`), `T_UI_SliderThumb.png` (`64×64`).
- **`UI/Fonts/` (4 files — `MurimDisplay` Replaced `v0.1.4`; `MurimBody` Preserved):** `MurimDisplay.ttf` (*Kaisei Tokumin Medium*, static, `SIL OFL 1.1`) + `MurimDisplay-LICENSE.txt`; `MurimBody.ttf` (*Source Sans 3 Regular*, static, `SIL OFL 1.1`) + `MurimBody-LICENSE.txt` — both verified static (`fvar` absent) with 100% coverage of `U+0020–U+007E`, `·` (`U+00B7`), `—` (`U+2014`), and `×` (`U+00D7`).

---

## 3. Technical UV Atlas & UI Geometry Reference (For `ARCH-004`, `ARCH-005`, `ARCH-006`)

> **Coordinate Convention:**
> - **Image / UE5 UV (`V_image`):** Top-left origin `(U = 0→1 left→right, V = 0→1 top→bottom)`.
> - **Blender UV0 (`V_blender`):** Bottom-left origin (`V_blender = 1.0 - V_image`). Safe inner bounds include `0.01` (`~10–20 px`) gutter padding to prevent mip bleed across neighboring regions.

### 3.1 Foliage, Debris, Aquatic & VFX Atlas Regions (`v0.1.4`)

| Texture | Sub-Region / Quadrant | Image / UE5 UV `[U0, U1] × [V0, V1]` | Blender UV0 Safe Bounds `[U0, U1] × [Vb0, Vb1]` | Intended Consumer (`ARCH-004` / `ARCH-005`) |
|---|---|---|---|---|
| `T_Leaf_Deciduous_D.png` (`2048×2048`) | `TL` Broad-leaf Bough 1 | `[0.00, 0.50] × [0.00, 0.50]` | `[0.01, 0.49] × [0.51, 0.99]` | `SM_Tree_Deciduous_01–03` green canopy cards |
| `T_Leaf_Deciduous_D.png` (`2048×2048`) | `TR` Broad-leaf Bough 2 | `[0.50, 1.00] × [0.00, 0.50]` | `[0.51, 0.99] × [0.51, 0.99]` | `SM_Tree_Deciduous_01–03` green canopy cards |
| `T_Leaf_Deciduous_D.png` (`2048×2048`) | `BL` Broad-leaf Bough 3 | `[0.00, 0.50] × [0.50, 1.00]` | `[0.01, 0.49] × [0.01, 0.49]` | `SM_Tree_Deciduous_01–03` green canopy cards |
| `T_Leaf_Deciduous_D.png` (`2048×2048`) | **`BR` Spring Peach Blossom Cluster** | `[0.50, 1.00] × [0.50, 1.00]` | `[0.51, 0.99] × [0.01, 0.49]` | `SM_Tree_Deciduous_03` (`CPD[1] = 1.0`) Spring blossom cards / shader isolation `UV0.x > 0.5 && UV0.y > 0.5` |
| `T_Leaf_Pine_D.png` (`2048×2048`) | `TL` / `TR` / `BL` / `BR` Pine Boughs 1–4 (2×2) | `[0.00, 0.50]` / `[0.50, 1.00]` × `[0.00, 0.50]` / `[0.50, 1.00]` | `0.01–0.49` / `0.51–0.99` × `0.51–0.99` / `0.01–0.49` | `SM_Tree_Pine_01` & `SM_Tree_Pine_02` layered horizontal & windswept ridge needle pads |
| `T_Bark_Bamboo_D.png` (`1024×1024`) | Full-frame seamless waxy jade culm (`Wrap`, 3 buff-ivory nodal rings, `35–45 cm` internode proportions) | `[0.00, 1.00] × [0.00, 1.00]` (`Wrap`) | Unconfined `Wrap` (`~250 px/m`, `<= 2.2:1` anisotropy) | `SM_Bamboo_Grove_01` & `02` `Slot 0` opaque `MI_Bark_Bamboo` (`WindWeights.B = 0`) |
| `T_Leaf_Bamboo_D.png` (`2048×2048`, 3D-baked in `ARCH-004`) | Airy feathery bamboo lance-leaf sprays (`[24%, 36%]` fill, `Clamp`) | `[0.00, 1.00] × [0.00, 1.00]` (`Clamp`) | `[0.01, 0.99] × [0.01, 0.99]` | `SM_Bamboo_Grove_01` & `02` `Slot 1` masked `MI_Foliage_Bamboo` (`WindWeights.B = 1`) |
| `T_Leaf_Willow_D.png` (`2048×2048`) | **Strip 1** Hanging Willow Frond Curtain (top-anchored) | `[0.00, 0.25] × [0.00, 1.00]` | `[0.01, 0.24] × [0.01, 0.99]` | `SM_Tree_Willow_01` & `02` draping curtain cards (`V_blender = 0.99` top bough attach → `0.01` swaying tip) |
| `T_Leaf_Willow_D.png` (`2048×2048`) | **Strip 2** Hanging Willow Frond Curtain (top-anchored) | `[0.25, 0.50] × [0.00, 1.00]` | `[0.26, 0.49] × [0.01, 0.99]` | `SM_Tree_Willow_01` & `02` draping curtain cards (`WindWeights.B = 1`, `R = 0` top → `1` tip) |
| `T_Leaf_Willow_D.png` (`2048×2048`) | **Strip 3** Hanging Willow Frond Curtain (top-anchored) | `[0.50, 0.75] × [0.00, 1.00]` | `[0.51, 0.74] × [0.01, 0.99]` | `SM_Tree_Willow_01` & `02` draping curtain cards (`WindWeights.B = 1`) |
| `T_Leaf_Willow_D.png` (`2048×2048`) | **Strip 4** Hanging Willow Frond Curtain (top-anchored) | `[0.75, 1.00] × [0.00, 1.00]` | `[0.76, 0.99] × [0.01, 0.99]` | `SM_Tree_Willow_01` & `02` draping curtain cards (`WindWeights.B = 1`) |
| `T_Groundcover_Atlas_D.png` (`2048×2048`) | `TL` Dry-Bank Shoreline Reeds & Buff-Gold Plumes (bottom-rooted) | `[0.00, 0.50] × [0.00, 0.50]` | `[0.01, 0.49] × [0.51, 0.99]` | `SM_Groundcover_Reed_01` upright bank reed sheaves |
| `T_Groundcover_Atlas_D.png` (`2048×2048`) | `TR` Mountain Woodland Understory Shrub (bottom-rooted) | `[0.50, 1.00] × [0.00, 0.50]` | `[0.51, 0.99] × [0.51, 0.99]` | `SM_Groundcover_Shrub_01` woody understory shrub cards |
| `T_Groundcover_Atlas_D.png` (`2048×2048`) | `BL` Tall Wind-Swept Fringe Meadow Grass (bottom-rooted) | `[0.00, 0.50] × [0.50, 1.00]` | `[0.01, 0.49] × [0.01, 0.49]` | Legacy grass card reference (`SM_Groundcover_Grass_01` upgraded to 3D opaque geometry blades in `v0.1.4`) |
| `T_Groundcover_Atlas_D.png` (`2048×2048`) | **`BR` Calmer Lower-Cropped Clearing Turf & Clover (bottom-rooted)** | `[0.50, 1.00] × [0.50, 1.00]` | `[0.51, 0.99] × [0.01, 0.49]` | Legacy turf card reference (`SM_Groundcover_ClearingTurf_01` upgraded to 3D opaque geometry blades in `v0.1.4`) |
| `T_Wildflower_Atlas_D.png` (`1024×1024`) | `TL` Warm-Cream Wild Daisies & Anemones (bottom-rooted) | `[0.00, 0.50] × [0.00, 0.50]` | `[0.01, 0.49] × [0.51, 0.99]` | `SM_Groundcover_Wildflower_01` cupped wildflower cards (`MI_Foliage_Wildflower`) |
| `T_Wildflower_Atlas_D.png` (`1024×1024`) | `TR` Pale Buttercup-Gold Mountain Florets (bottom-rooted) | `[0.50, 1.00] × [0.00, 0.50]` | `[0.51, 0.99] × [0.51, 0.99]` | `SM_Groundcover_Wildflower_01` cupped wildflower cards (`MI_Foliage_Wildflower`) |
| `T_Wildflower_Atlas_D.png` (`1024×1024`) | `BL` Soft Lavender-Lilac Mountain Asters (bottom-rooted) | `[0.00, 0.50] × [0.50, 1.00]` | `[0.01, 0.49] × [0.01, 0.49]` | `SM_Groundcover_Wildflower_01` cupped wildflower cards (`MI_Foliage_Wildflower`) |
| `T_Wildflower_Atlas_D.png` (`1024×1024`) | `BR` Delicate Blush-White & Cream Meadow Sprigs (bottom-rooted) | `[0.50, 1.00] × [0.50, 1.00]` | `[0.51, 0.99] × [0.01, 0.49]` | `SM_Groundcover_Wildflower_01` cupped wildflower cards (`MI_Foliage_Wildflower`) |
| `T_Woodland_Debris_D.png` (`2048×2048`) | `TL` Arched Woodland Fern Frond Rosette (alpha cutout, bottom-rooted) | `[0.00, 0.50] × [0.00, 0.50]` | `[0.01, 0.49] × [0.51, 0.99]` | `SM_Debris_Fern_01` (`MI_Foliage_Fern`, masked cutout, `WindWeights.B = 1`) |
| `T_Woodland_Debris_D.png` (`2048×2048`) | `TR-Upper` Mossy Decaying Timber Log Bark (solid `alpha = 255`, horiz. seamless) | `[0.50, 1.00] × [0.00, 0.375]` | `[0.51, 0.99] × [0.635, 0.99]` | `SM_Debris_FallenLog_01` cylindrical bark body (`MI_Debris_Solid`) |
| `T_Woodland_Debris_D.png` (`2048×2048`) | `TR-Lower` Weathered Timber Cut End-Grain Rings (solid `alpha = 255`) | `[0.50, 1.00] × [0.375, 0.50]` | `[0.51, 0.99] × [0.51, 0.620]` | `SM_Debris_FallenLog_01` cut/broken log end-caps (`MI_Debris_Solid`) |
| `T_Woodland_Debris_D.png` (`2048×2048`) | `BL` Moss-Draped Jiangnan Limestone Ground Stone (solid `alpha = 255`) | `[0.00, 0.50] × [0.50, 1.00]` | `[0.01, 0.49] × [0.01, 0.49]` | `SM_Debris_GroundStone_01` mossy woodland stones (`MI_Debris_Solid`) |
| `T_Woodland_Debris_D.png` (`2048×2048`) | `BR` Smooth Water-Worn Shoreline River Cobbles (solid `alpha = 255`) | `[0.50, 1.00] × [0.50, 1.00]` | `[0.51, 0.99] × [0.01, 0.49]` | `SM_Debris_CobbleScatter_01` shoreline cobble scatter (`MI_Debris_Solid`) |
| `T_Aquatic_Flora_D.png` (`1024×1024`) | `TL` Floating Notched Water-Lily / Lotus Pads (top-down, alpha cutout) | `[0.00, 0.50] × [0.00, 0.50]` | `[0.01, 0.49] × [0.51, 0.99]` | `SM_Aquatic_WaterLily_01` floating pad cards (`MI_Aquatic_WaterLily`) |
| `T_Aquatic_Flora_D.png` (`1024×1024`) | `TR` Delicate Ivory-Blush Water-Lily Blooms + Small Pads (top-down, alpha cutout) | `[0.50, 1.00] × [0.00, 0.50]` | `[0.51, 0.99] × [0.51, 0.99]` | `SM_Aquatic_WaterLily_01` seasonal blossom pad cards (`MI_Aquatic_WaterLily`) |
| `T_Aquatic_Flora_D.png` (`1024×1024`) | `BL` Submerged Shallow-Water Rush Tuft 1 (bottom-rooted, alpha cutout) | `[0.00, 0.50] × [0.50, 1.00]` | `[0.01, 0.49] × [0.01, 0.49]` | `SM_Aquatic_SubmergedRush_01` submerged rush blades (`MI_Aquatic_SubmergedRush`) |
| `T_Aquatic_Flora_D.png` (`1024×1024`) | `BR` Submerged Shallow-Water Rush Tuft 2 (bottom-rooted, alpha cutout) | `[0.50, 1.00] × [0.50, 1.00]` | `[0.51, 0.99] × [0.01, 0.49]` | `SM_Aquatic_SubmergedRush_01` submerged rush blades (`MI_Aquatic_SubmergedRush`) |
| `T_VFX_AutumnLeaf_D.png` (`512×512`) | 4 Fallen Dry-Autumn Leaves (`SubImage 2×2`) | `TL` amber-russet maple · `TR` russet-ochre oak · `BL` burnt-sienna elm · `BR` honey-gold willow leaf | `2×2` Niagara SubUV random frame | `NS_AutumnLeaves` (`ART-009`) |
| `T_VFX_MistWisp_D.png` (`512×512`) | Full-frame soft horizontal *shan-shui* valley mist wisp | `[0.00, 1.00] × [0.00, 1.00]` (`alpha == 0` outer `24 px` border) | Full quad `[0, 1] × [0, 1]` | `NS_ValleyMist` (`ART-009`) |
| `T_VFX_BlossomPetal_D.png` (`512×512`) | 4 Soft Blush-Pink Spring Peach Petals (`SubImage 2×2`) | `TL` cupped NW · `TR` curved NE · `BL` broad tumbling · `BR` slender fluttering | `2×2` Niagara SubUV random frame | `NS_SpringBlossomPetals` (`ART-019`) |
| `T_VFX_WindStreak_D.png` (`512×256`) | Full-frame horizontal tapering translucent silk wind-gust ribbon | `[0.00, 1.00] × [0.00, 1.00]` (`alpha == 0` outer `18 px` L/R, `14 px` T/B) | Full 2:1 velocity-aligned ribbon `[0, 1] × [0, 1]` | `NS_WindGustStreaks` (`ART-019`) |

### 3.2 UI 9-Slice Margins, Pivot Centers & Cursor Hotspots (`v0.1.4` Preserved Geometry)

- **9-Slice Slate Box Brush Margins:**
  - `T_UI_TitlePanel.png` (`512×512`) & `T_UI_ModalFrame.png` (`512×512`): `Margin(0.125)` (`64 px` corner safe zone encloses outer shadow + double hairline + `回` corner fretwork; uniform dark xuan-paper micro-grain center).
  - `T_UI_PrimaryBtnFrame.png` (`512×128`): `Margin(0.08, 0.28, 0.08, 0.28)`.
  - `T_UI_HudBarFrame.png` (`1024×128`): `Margin(0.04, 0.28, 0.04, 0.28)`.
  - `T_UI_State_{Idle,Hover,Pressed,Selected,Disabled}.png` (`256×128`): `Margin(0.14, 0.26, 0.14, 0.26)`.
  - `T_UI_KeycapBadge.png` (`128×128`): `Margin(0.10)` (`2 px` symmetric outer gutter, `7 px` rounded corners, `2 px` bronze-gold hairline, uniform `#24211E` xuan-paper interior).
  - `T_UI_SliderTrack.png` (`256×32`): `Margin(0.10, 0.35, 0.10, 0.35)`.
- **Rotating Dial / Compass Centers:**
  - `T_UI_SunMoonDialNeedle.png` (`256×256`): Pivot at exact center `(0.5, 0.5)` (`128, 128`), tip pointing straight up (`0°` = 12 o'clock).
  - `T_UI_CompassNeedle.png` (`256×256`): Pivot at exact center `(0.5, 0.5)` (`128, 128`), cinnabar North spearhead + `N` pointing straight up (`0°` = North).
- **Custom Cursor Hotspots:**
  - `T_UI_Cursor_Default.png` (`64×64`): Pointer tip at exact pixel `(4, 4)` (`Normalized (0.0625, 0.0625)`).
  - `T_UI_Cursor_CameraDrag.png` (`64×64`): 4-way center diamond at exact pixel `(32, 32)` (`Normalized (0.5, 0.5)`).
- **Locked Dark Lacquer-Ink Slate Theme Hex Values (for `Content/Data/UIThemeConfig.json`):**
  - Panel Slate: `#1E1C1A` · Hover Slate: `#2C2824` · Pressed Ink: `#141210`
  - Warm Ivory Text: `#F3ECE0` · Bright Ivory Highlight: `#FBF6EE`
  - Antique Bronze-Gold: `#C4A267` (Highlight `#E6CD96`, Shadow `#7D643C`)
  - Cinnabar Lacquer Seal Accent: `#C23B2B` (Bright Rim `#E05240`)
  - Disabled Muted Slate: `#857F76`

---

## 4. Revision Log (`v0.1.1` `ARCH-002` — `DEC-055` Look-Lock Refresh & New Production Sources)

All 25 refreshed/new 2D source sets (`43` Environment & VFX PNGs) remain 100% **Project Original** (`ART-RULE-003`), aligned to `DEC-055` (`A, A, B, A`), and formatted strictly to `docs/specs/v0.1.1-technical-spec.md` Art Delivery Contracts for downstream `ARCH-004` (Blender) and `ARCH-005` (PBR packing):

- **Family 1 Option A (*Sunlit Jiangnan Limestone & Jade Stream* — `ART-001`, `ART-002`, `ART-007`, `ART-017`):**
  - Refreshed all 5 `2048×2048` seamless ground albedo + height sets (`T_Ground_{Meadow,Bench,Rock,Woodland,Streambed}_{D,H}.png`) and `T_Rock_Mountain_{D,H}.png` from `v0.1.0` orange-ochre sandstone to weathered buff-grey stratified Jiangnan limestone, olive-emerald valley meadow & upland bench, mossy woodland loam, and pale-grey/slate/ochre water-worn streambed cobbles.
  - Refreshed deterministic exact-periodic domain-warped FBM wave height fields (`T_Water_Flow_H.png`, `T_Water_RippleDetail_H.png`), crisp crystalline Alpine Winter frost (`T_Water_BankFrost_{D,H}.png`), and authored new seamless directional lacy white river foam (`T_Water_BoulderFoam_D.png`, pure foam-white RGB everywhere to prevent dark edge fringes).
  - Authored new `2048×2048` 2×2 `T_Woodland_Debris_{D,H}.png` combining an alpha-cutout arched woodland fern rosette (`TL`), horizontally seamless mossy fallen timber bark + cut end-grain strip (`TR`), moss-clad Jiangnan limestone woodland stone (`BL`), and smooth shoreline river cobbles (`BR`).
- **Family 2 Option A (*Wuxia Cinematic Naturalism* — `ART-003`–`ART-006`, `ART-016`, `ART-018`):**
  - Refreshed `T_Leaf_Deciduous_{D,H}.png` (`2048×2048`) from `20.0%` sparse sprigs to dense `44%–45%` sunlit jade-olive broad-leaf boughs (`TL`/`TR`/`BL`) and `34%` lush soft blush-pink Spring peach blossoms isolated in `BR` (`[0.51, 0.99] × [0.51, 0.99]`) with warm RGB edge dilation.
  - Harmonized `T_Bark_{Deciduous,Pine}_{D,H}.png`, preserved verified high-fill `T_Leaf_Pine_D.png` (`59.1%`) & `T_Bamboo_CulmLeaf_D.png` (`66.6%`), and re-derived pixel-aligned non-degenerate `T_Leaf_Pine_H.png` & `T_Bamboo_CulmLeaf_H.png`.
  - Refreshed `T_Groundcover_Atlas_{D,H}.png` (`2048×2048` 2×2) with front-facing flat-rooted calmer lower-cropped clearing meadow turf & clover in `BR` (`SM_Groundcover_ClearingTurf_01`) alongside dry-bank reeds (`TL`), understory shrub (`TR`), and tall wind-swept meadow grass (`BL`).
  - Authored new `1024×1024` 2×2 `T_Wildflower_Atlas_{D,H}.png` (warm-cream daisies, pale-gold buttercups, soft lavender-lilac asters, blush-white sprigs; border-flood-fill extraction preserving 100% solid cream/blush petals with clean transparent gaps).
  - Authored new `ART-016` weeping willow sources: `1024×1024` seamless deeply furrowed `T_Bark_Willow_{D,H}.png` and `2048×2048` 4-strip vertical hanging curtain `T_Leaf_Willow_{D,H}.png` (`31.7%–34.7%` per strip, top-anchored for `build_willow_trees.py`).
  - Authored new `ART-018` `1024×1024` 2×2 `T_Aquatic_Flora_{D,H}.png` (`TL` floating notched water-lily pads, `TR` delicate ivory-blush blooms + small pads, `BL`/`BR` slender dark-olive submerged shallow-water rush tufts).
- **Family 3 Option B & Family 4 Option A (*Crisp High-Altitude Alpine Clarity* & *Whisper-Subtle Wuxia Atmosphere* — `ART-009`, `ART-019`):**
  - Refreshed `T_VFX_MistWisp_D.png` (`512×512`) into soft horizontally stratified *shan-shui* alpine valley mist vapor (`alpha == 0` outer `24 px` border) and `T_VFX_AutumnLeaf_D.png` (`512×512` 2×2 SubUV) into warm amber-russet maple, ochre oak, burnt-sienna elm, and honey-gold willow leaves with warm RGB edge dilation.
  - Authored new `T_VFX_BlossomPetal_D.png` (`512×512` 2×2 SubUV soft blush-pink peach petals with organic silhouette variety & warm-pink RGB dilation) and `T_VFX_WindStreak_D.png` (`512×256` ultra-sheer tapering horizontal pale-silvery silk wind-gust ribbon with strict `alpha == 0` edges).
- **UI Preservation (`ART-011`–`ART-015`):** `ArtSource/Concepts_2D/UI/` (`36` PNGs + `2` static `.ttf` fonts + `2` `-LICENSE.txt` sidecars from `v0.1.0` `ARCH-002`/`ARCH-010`/`REM2-DES`/`REM4-DES`) remained 100% untouched verbatim.

---

## 5. Revision Log (`v0.1.3` Phase B — Float32 PBR Restaging, Cycles Baker Co-Ownership & `REM2-DES` Wildflower Refinement)

All `ART-001`–`ART-019` provenance and commercial license entries in Section 1 (`Project Original` + `SIL OFL 1.1` static UI fonts `MurimDisplay.ttf` / `MurimBody.ttf` with sidecar license files) remain `100%` intact under `ART-RULE-003` and `docs/specs/v0.1.3-technical-spec.md` (`DEC-061`–`DEC-063`):

- **Float32 4-Octave PBR Restaging & Dielectric De-Lighting (`DEC-062`, `PB-02`–`PB-03`):** `tools/art/pack_pbr_maps.py` (`ARCH-002`) restages all contracted environment, rock, bark, foliage, water, debris, and aquatic sets under `Staging/Textures/` from `ArtSource/Concepts_2D/` using the float32 4-octave Gaussian-pyramid DirectX (`-Y`) normal solver ($\sigma \in \{0.8, 2.5, 8.5, 26.0\}\text{ px}$, weights `(0.38, 0.30, 0.20, 0.12)`), multi-radius horizon-integrated AO (`_ORM.R`), cavity roughness (`_ORM.G`), dielectric/lamina transmission encoding (`_ORM.B`), Ground linear height-in-alpha (`T_Ground_*_D.png`), frequency-separation shadow-to-AO delighting (`p05 >= 32 sRGB`, `p95 <= 238 sRGB`, `<= 8%` top-vs-bottom bias on seamless `Wrap` tiles), and border-sharpness / autocorrelation seam verification (`LINT-ART-03`, `LINT-ART-04`).
- **3D-to-2D Cycles Botanical Baker Co-Ownership (`DEC-061`, `PB-04`):** Per Owner Override `DEC-061` (refining `PROC-003`), `Technical Artist` (`tools/dcc/bake_botanical_atlases.py`, `ARCH-003`) and `Designer` co-own deterministic Blender 5.2 Cycles 3D-to-2D baked high-poly botanical card atlases and trim sheets into `ArtSource/` and `Staging/Textures/` (100% Project Original under `ART-RULE-003`, calibrated for `-35°` to `-58°` angled top-down readability and airy botanical fill windows ahead of `v0.1.4` replacement, while preserving Designer Mode B look-lock, Mode D review, and mandatory cold `Art Reviewer` `PROC-004` sign-off).
- **`REM2-DES` `ART-006` Wildflower Atlas Refinement (`AR2-BLK-06(b)`):** Refined `ArtSource/Concepts_2D/Environment/Foliage/T_Wildflower_Atlas_D.png` (`1024×1024` 8-bit RGBA PNG, `Project Original`, preserving `1:1` pixel registration with `T_Wildflower_Atlas_H.png` and `tools/dcc/build_groundcover.py` `WILDFLOWER_UVS`) in-place to eliminate chalk-white canvas matting and cotton/lichen smudging at management camera zoom: grounded all upright stems, leaves, and grass plumes into dark-olive (`#263619`–`#627C3B`) with root AO, elevated separated flower heads into crisp warm cream (`#F2E6C8`), warm pale-gold (`#E6C466`), and soft muted-lilac (`#C5AED4`) with internal petal-rib and disc-center contrast, applied clean dark-olive edge dilation into `alpha == 0` pixels, and verified dielectric sRGB bounds (`p05 >= 32`, `p95 <= 238`) with clean non-zero alpha coverage across all 4 quadrants.

---

## 6. Revision Log and Source Hashes (`v0.1.4`–`v0.1.6`)

### 6.1 `v0.1.4` Phase C — `ARCH-002` Karst Limestone, Ground & Bamboo Bark Refresh + Song-Dynasty UI & Calligraphic Serif Polish

All `ART-001`–`ART-019` provenance and commercial license entries in Section 1 (`Project Original` + `SIL OFL 1.1` static UI fonts `MurimDisplay.ttf` / `MurimBody.ttf` with verbatim sidecar license files + `ArtSource/Raw3D/` sculpts) comply 100% with `ART-RULE-001`–`ART-RULE-004` and `docs/specs/v0.1.4-technical-spec.md` (`DEC-064`–`DEC-069`):

- **`ART-007` (`PC-02`) Jiangnan Karst Limestone (`T_Rock_Mountain_{D,H}.png`):** Replaced `v0.1.1` dry-stone rectangular masonry courses with delighted, 4-way seamless (`2048×2048`) cleaved weathered Jiangnan karst limestone featuring sharp geological facets, vertical rainwater dissolution flutes, irregular diagonal fractures, hairline warm-white calcite veins, subtle ochre/olive crevice weathering, zero baked harsh shadows, and a rich non-flat linear `_H` map for UE 5.8 Nanite displacement (`_D.A` packing in `ARCH-004`).
- **`ART-001` (`PC-01`) Five Refreshed Seamless Ground Pairs (`T_Ground_{Meadow,Bench,Rock,Woodland,Streambed}_{D,H}.png`):** Re-authored all 5 `2048×2048` 4-way seamless ground pairs via minimum-error boundary-cut quilting and periodic dielectric delighting — eliminating all `2×2` internal grid repeats (`ac_peak <= 0.09`), Rorschach mirror seams (`mirror_corr <= 0.04`), cross-fade border blur (`lap_ratio >= 0.93×`), and dark shadow crushing (`p05 >= 42.2 sRGB`, `p95 <= 189.1 sRGB`, `tb_bias <= 0.80%`) while staying faithful to `DEC-055` *Sunlit Jiangnan Limestone & Jade Stream*.
- **`ART-005` (`PC-03`) Separated Waxy Jade Bamboo Culm (`T_Bark_Bamboo_{D,H}.png`):** Authored new 4-way seamless `1024×1024` waxy jade bamboo culm + 3 buff-ivory double-ridged nodal ring maps (`35–45 cm` organic internode proportions, subtle powdery bloom & vertical vascular fibers, `ac_peak <= 0.35`, `mirror_corr <= 0.34`, `lap_ratio = 1.10×`) for 2-slot `Slot 0` `MI_Bark_Bamboo` (`Wrap`), and deleted retired `T_Bamboo_CulmLeaf_{D,H}.png`.
- **`ART-011`–`ART-015` (`PC-05`, `DEC-064`) Song-Dynasty Xuan-Paper UI Polish & Calligraphic Serif Display Font:** Replaced Roman *Cinzel* in `ArtSource/Concepts_2D/UI/Fonts/MurimDisplay.ttf` (+ verbatim `MurimDisplay-LICENSE.txt`) with static `SIL OFL 1.1` East-Asian calligraphic-inspired serif **`Kaisei Tokumin Medium`** (`Font-Kai/Kaisei`, verified `fvar`-free with 100% crisp coverage of `U+0020–U+007E`, `·`, `—`, and `×`) while retaining *Source Sans 3 Regular* `MurimBody.ttf`. Re-typeset `T_UI_TitleWordmark.png` (`1024×256`) in *Kaisei Tokumin Medium* with a brushed ivory-gold finish, sumi-ink halo, and carved cinnabar chop seal; re-authored `T_UI_DividerLine.png` (`512×32`) with brushed sumi-ink & antique bronze-gold taper and faceted cinnabar diamond seal; and infused subtle uniform dark xuan-paper / woven-silk micro-grain inside `#1E1C1A` translucent lacquer panels (`TitlePanel`, `PrimaryBtnFrame`, `HudBarFrame`, `SunMoonDialBg`, `ModalFrame`, `CompassBase`, `KeycapBadge`, `State_{Idle,Hover,Pressed,Selected,Disabled}`, `SliderTrack`, `SliderThumb`) while preserving exact dimensions, alpha transparency, 9-slice center uniformity, dial/compass centers, cursor hotspots, and 100% of `v0.1.0` 5-state non-color differentiation.

### 6.2 `v0.1.5` Phase D — Terrain and water derivation (`DEC-073`–`DEC-078`)

The Technical Artist changed the two Home Valley sources, 12 staged terrain PNGs and two water FBXs relative to `v0.1.4`. All `Concepts_2D/` sources and `Raw3D/` rock and debris sculpts carried forward unchanged. The original terrain and mesh derivatives have the same project commercial and redistribution rights as their inputs (§1.1).

1. `HomeValley.vars.json` supplies seed `20260101`, 18 river waypoints, the pool and erosion settings. The companion Gaea graph records version `2.3.0.1` (optional Swarm route). The default Python 3.11+ solver uses 40k/60k/75k/75k droplets on 256/512/1024/2521 grids with D-infinity drainage. `terrain_spline.py` supplies the Catmull–Rom plan, monotone PCHIP elevation and 22 m smooth-minimum pool join. The generator writes the 16-bit heightfield, ten masks and FlowMap.
2. `build_water_meshes.py` reads the same parameters, seed, spline and staged heightfield for the stream ribbon from the northeast grotto to the southern gorge and the flared pool mouths. Both FBX headers identify Blender `5.2.5 LTS`, stable FBX IO `5.15.0`.
3. UE `5.8.4` assembly uses PCG seed `20260101` for valley placement. The Phase D fringe, grotto, gorge, shading and atmospheric revisions reuse the Phase C 2D library. `DEC-078` records the final lighting calibration.

**Phase D SHA-256** at tag `v0.1.5` (`0b2cc0418fc64dccce0329cc7ce8fd98dfe2f2aa`). Hash file contents after Git LFS checkout, not pointer text. These are the Phase E starting inputs, not hashes of later regenerations.

| Source or derived file | SHA-256 |
|---|---|
| `ArtSource/Terrain/HomeValley.terrain` | `3a9a1d350582b636977a1366fce054aaa3e851c6e1a8e5260d6698f0f35b9d96` |
| `ArtSource/Terrain/HomeValley.vars.json` | `14611a2a6e5fafc7b8113f7c1c640be8ac02c5ee2246bdc008244b4094dedf3b` |
| `tools/terrain_spline.py` | `73d361b14fbd499a04aa9ffa3c88d7b84fdb90164a94ab83704e35a1ffa78c9a` |
| `tools/terrain/generate_home_valley.py` | `f2ca1cafa34c7b58a94ac410658ebf566b23a174a3c6c933012fb29a76d57f10` |
| `tools/dcc/build_water_meshes.py` | `f994441273a9be231437c62c19963166af9796152c9e82f7c9600469775492d5` |
| `Staging/Terrain/T_HomeValley_H16.png` | `309fb343c19259c0d8bcaf04add50b96e8094dafe03687d6575a4cb05f3c91fd` |
| `Staging/Terrain/T_Water_FlowMap.png` | `4d0a8b1ffe6ca760f472f6fd2ca056cee9dcb5440b21fcdde297142189ed61a7` |
| `Staging/Meshes/Water/SM_StreamRibbon_01.fbx` | `78fb2d6343864be708336f660a2bb10267929ae71c9fe51c281d5fcee35c7c12` |
| `Staging/Meshes/Water/SM_NaturalPool_01.fbx` | `cb2229b119039a29540d2e1f4becca3d142e9957e335e07c627d46185bfc258d` |

### 6.3 `v0.1.6` Phase E — Accepted 2D sources and downstream derivations

At `v0.1.6`, [`NanoBanana_Manifest.json`](NanoBanana_Manifest.json) pinned **79 accepted PNGs** (39 environment, 36 UI, 4 VFX) unchanged from Phase D. Its `schemaVersion: 1` `outputs` array pairs each repository-relative `path` with the lowercase `sha256` of the final PNG bytes. Compare against the tracked `ArtSource/Concepts_2D/` PNG inventory after LFS checkout. This includes local and post-processed work; it does not attribute every image to a remote model. Historical per-image remote seeds and model versions are not recorded. Verify the accepted files rather than regenerating them. No remote generation was used for this update.

`ARCH-003` owns the Phase E terrain and botanical rebuilds. The inputs at the ticket base use seed `20260101` for terrain and water. The Blender 5.2 deciduous, bamboo and willow builders default to `20260103`, `20260105` and `20260116` respectively, plus the one-based variant number. The Cycles atlas baker defaults to `20260103 + 997 × target index` in the full target list. These are local generator defaults, not image-service seeds. Curvature, wet-bank and bedding changes derive from the Phase D river and terrain; opening crowns does not add an atlas or change the accepted PNG sources. The 2D staging map in §2 remains applicable.

### 6.4 `v0.1.6` Phase E — `ART-015` distribution (`DEC-083`)

Python `3.12.3` / fontTools `4.69.1` inspection confirmed static fonts (no `fvar`), all 98 required code points and source-to-stage byte parity. The first line of each sidecar is the font's `name` ID 0. Only the Adobe header changed; the OFL text is unchanged. No font transformation or random seed applies.

| File under `ArtSource/Concepts_2D/UI/Fonts/` and `Staging/UI/Fonts/` | Identity | SHA-256 |
|---|---|---|
| `MurimBody.ttf` | Source Sans 3 Regular `3.052` | `4644c81b86ec9caaa76b634889968ed3c4f4f52f054855933acc7c2b21e53b0f` |
| `MurimBody-LICENSE.txt` | © 2023 Adobe, reserved name ‘Source’ | `c8b48ae9117df80244f2b692a3338ccd67aae27c85efcd909dd3c5ecda874a14` |
| `MurimDisplay.ttf` | Kaisei Tokumin Medium `5.003` | `fc58ac081468ca3a06c9f8b89077fbbf01c57729c1d5787cc7f33adb3e40d6f3` |
| `MurimDisplay-LICENSE.txt` | Copyright 2020 The Kaisei Project Authors | `6c5445d4febbf6d84025b874a85c51e7e4bfa7495279eccdb4c317a6de857b46` |

`Build/Notices/ThirdPartyNotices/Murim{Body,Display}-OFL-1.1.txt` are byte copies of those sidecars. `Build/Notices/NOTICES.txt` combines both complete texts (LF line endings) with UE 5.8's `NOTICES.txt` credit and `Freetype2.14.1_License.TXT` from `Engine/Source/ThirdParty/Licenses/`. `ARCH-001` stages the notices for players; `ARCH-007` verifies the final Win64 Shipping ZIP with `T-TOOL-06`. Source checks do not certify that ZIP.

## Shuangjin · Working surfaces

The [working study](../docs/reviews/shuangjin-working-surfaces/README.md) extends ART-034 through ART-042 with original procedural models, material recipes and weather responses in [the city tools](../tools/shuangjin/). Its [225 mesh sources](../docs/reviews/shuangjin-working-surfaces/meshes.tsv) and [114 texture sources](../docs/reviews/shuangjin-working-surfaces/textures.tsv) (adding `T_SJ_Lamps.png` to reach 157 staged PNGs and 158 `Content/Shuangjin/Textures/` packages, with 52,888,987 unique staged triangles including Proof) use the existing survey and project assets under the same terms. The approved reference images guided visual review only. The revised art (`0241b7269`) is imported into `Content/Shuangjin/`, with post-remediation visual acceptance open.

## Shuangjin · Interior lighting

The [interior lighting study](../docs/reviews/shuangjin-interior-lighting/README.md) extends `ART-042` inside `L_ShuangjinCrossings_Detail` with zero new meshes or textures, adding 97 practical lights (618 total, 32 shadow nominations, 0 Low fill actors), 1,053 window-light components across 205 buildings (797 enclosed rooms), and 11 existing lantern/oil-dish placements under the same original project terms. Stage B visual acceptance remains open.
