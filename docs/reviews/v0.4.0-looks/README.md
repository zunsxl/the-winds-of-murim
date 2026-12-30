# Shuangjin · ordinary looks

[Product scope and acceptance](../../specs/v0.4.0.md#art-048) · [Implementation](../../specs/v0.4.0-technical-spec.md#9-permanent-looks) · [Source ledger](../../../ArtSource/ART_README.md#shuangjin-residents--29-december-2026--v040-first-slice)

## What changes

The first 24 IDs select the standing appearances. IDs 25–250 dress the remaining residents on the models assigned in their district files. IDs 251–310 reserve visitor outfits. The city continues to summon the same 24 people. Use `murim.Residents.Look 25` in a development city to see the first variant on the tea factor. Use `murim.Residents.Look reset` to restore the cast.

The rule for [ordinary residents and visitors](../../decisions.md#character-direction) allows a recurring face. It leaves the rest of the character standard in place. [DEC-180](../v0.4.0-residents/README.md) covers the standing cast at `44bfa58c8` only. The question here is whether the changes keep those people recognisable and distinct within the [Dark wuxia direction](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md).

The shipwright keeps the stained hide apron, the pilot the reed backing, the attendant the gilt crown and the watchman the rows of scales. Only the colour of cloth changes beneath them. A tea host can carry a cleared tray. An orchard worker can bring back an empty hamper and still hold a piece of fruit. The fish stay in the creel because the middle mesh loses most of its lining. Supplies in a hand, hats, tools that support a grip, and the hand pose itself stay in place.

## Reproduction

Use the project's Windows editor build and the staged LFS files. The [source records](../../../Staging/Characters/Residents/game.json) distinguish delivered files from the new masks and charts.

```powershell
python -B -m tools.shuangjin.population.looks --check --coverage
python -B -m tools.shuangjin.residents.garment_masks --check
python -B tools/shuangjin/common/dcc.py blender tools/shuangjin/residents/garment_charts.py --check
python -B tools/shuangjin/engine/build_cpp.py
python -B tools/ue_import/import_residents.py prepare wardrobe verify
python -B tools/shuangjin/engine/tests.py Residents+Hero+Camera+Hook
python -B -m tools.shuangjin.residents.capture_looks
python -B -m tools.shuangjin.residents.capture_looks --details
python -B -m tools.shuangjin.residents.capture_looks --check
python -B -m tools.shuangjin.residents.capture_looks --details --check
python -B -m tools.shuangjin.residents.look_audit --preset epic --condition noon
```

Use `--write` on the first three commands to regenerate the derived files. The import step is only needed after a change to the surfaces, masks, panel chart or item cuts. The mask check reconstructs the painter's labels and checks exclusions on the delivered mesh. The chart check reads the named garment pieces from all 24 pinned Blender scenes. Fresh editor sessions inspect actual saved graph connections, material values and map stamps.

## How to read the evidence

Use [look_packets.py](../../../tools/shuangjin/residents/look_packets.py) to freeze the original comparison sheets before changing the surfaces. After capturing the candidate, run `python -B -m tools.shuangjin.residents.look_packets --round first`. Output stays under `Saved/Residents/wardrobe`. A new reading gets a new name. The two roles have separate aliases. Each reader gets one cut per thread. Hold back the key, guide, history, answers and controls until the unaided reading is saved.

| Sheet | Reading order, left to right |
|---|---|
| Numbered sheets | One look per row. Epic noon and night, then Low noon and night. Front views at 4.5 m through the 75° player lens |
| a | Three 24° diagnostic portraits at 2 m. The same three at the shoulder lens below |
| b | Two rear views, then a rain check at noon on Epic and Low. Where a piece can come off, compare the fully loaded and lighter versions |
| c | All three detail levels from one fixed camera, then a portrait and shoulder view at night |
| Control | The original figure on both presets in both lights. Below, the original rear and both portraits on Epic |

All panels are native centre crops. Epic is 2560 × 1440, Low 1920 × 1080, both at 100% resolution. The hero, map, lamps and weather settings stay as in the standing study. Check Low for completeness. Use the 75° views to decide player visibility and the narrower lens and forced levels to diagnose. The actor, mesh parameters, scale, camera, time, weather, detail level and PNG bytes are checked for every requested look.

The evidence concerns ordinary appearance changes in the editor. Spacing a moving crowd over a season, visitor arrivals, new performances, packaged play and promotion of a current baseline remain separate work.
