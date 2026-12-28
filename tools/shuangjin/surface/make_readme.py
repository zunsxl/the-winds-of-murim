"""Write surface/README.md from slots.py, so the published numbers are the built numbers.  python .../make_readme.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.surface.slots import SLOTS  # noqa: E402

USE = {
    "Timber_Dark": "Posts, beams, brackets, eaves boards. Tarred, with faint adze facets", "Timber_Worn": "Decks, docks, planks, crates. Silvered and open",
    "Timber_Pale": "New repairs, benches, tools, tubs", "Timber_Lacquer": "Counters, panels, good furniture. Low sheen",
    "Plaster_Lime": "House walls and yard walls", "Plaster_Damp": "Canal faces, north walls, feet of old walls",
    "Stone_Ashlar": "Quay blocks, plinths, piers, post shoes", "Stone_Rubble": "The split face of one fieldstone. Model each stone, no joints are drawn",
    "Stone_Paver": "Slate-grey street slabs", "Stone_Step": "Stairs, kerbs, thresholds", "Stone_Pale": "Shrine and harbour marker stone",
    "Brick_Grey": "Chimneys, infill, repairs. Carries its own joints", "Tile_Roof": "Roof pans, covers and eave discs",
    "Tile_Ridge": "Ridges, copings, with lime at the joints", "Earth": "Yards, beds, unpaved lanes", "Gravel": "Margins, drains, garden courts",
    "Turf": "Banks and terraces, and fields far off", "Mud_Tidal": "Foreshore and river bed", "Moss": "Thick moss, and forest canopy far off",
    "Rock_Cliff": "Cliffs and bluffs", "Bamboo": "Poles, screens, blinds. Nodes every 0.3 m along V", "Wicker": "Baskets, trays, hampers",
    "Iron": "Hinges, chain, tools, pans", "Bronze": "Bells, braziers, fittings", "Ceramic_Celadon": "Cups, bowls, fine jars",
    "Ceramic_Brown": "Storage jars, crocks, teapots", "Lacquer_Cinnabar": "Rare formal trim", "Ink_Black": "Lettering and painted signs",
    "Food_Mixed": "Rice, beans, dates and greens in drifts", "Bark": "Trunks and branches", "Rope": "Lines and lashings, V along the rope",
    "Straw": "Rush mats, thatch, straw bundles, V along the straw. Ties every 80 mm", "Cloth_Flax": "Plain cloth, bedding, sacks", "Cloth_Indigo": "Work clothes, door curtains",
    "Cloth_Ochre": "Banners, dyed cloth", "Cloth_Sail": "Sails, awnings, covers", "Paper_Window": "Lattice paper. Small tears are cut out",
    "Paper_Plain": "Ledgers, letters, scrolls", "Paper_Lantern": "Oiled lantern skin, hoops every 32 mm", "Paper_Lantern_Red": "Red lantern skin",
    "Ember": "Coals and lamp flames", "Water": "The estuary",
}
rows = []
for slot, r in SLOTS.items():
    if r["master"] == "Leaf":
        continue
    p = r["p"]
    if r["master"] in ("Surface", "Plaster", "Ground", "Bark", "Hung", "Cloth"):
        note = f"porous {p['Porous']:g}, wear roughness {p['WearRough']:+g}"
    elif "Glow" in p:
        note = f"glow {p['Glow']:g}"
    else:
        note = "world space"
    for field, label in (("DrainDepth", "drain"), ("TreadScour", "tread wear"), ("Runoff", "runoff")):
        if field in p:
            note += f", {label} {p[field]:g}"
    size = "world" if slot == "Water" else f"{r['size'][0]:g} × {r['size'][1]:g}"
    rows.append(f"| `{slot}` | {size} | {r['master']} | {USE[slot]} | {note} |")
TEXT = """# Shuangjin surfaces

Texture sets, master materials and one instance per slot, `/Game/Shuangjin/Materials/MI_<Slot>`. Everything is generated from numbers in this folder. No image was sampled from a reference. Leaves, grass and reeds, and the vertex colour of thin materials, are in [ATLASES.md](ATLASES.md).

## Build

```
python tools/shuangjin/surface/build_textures.py [--jobs N] [Slot ...]     Staging/Crossings/Textures and previews
python tools/shuangjin/surface/run.py import,materials                     /Game/Shuangjin/{Textures,Materials}
python tools/shuangjin/common/dcc.py blender tools/shuangjin/surface/swatch_meshes.py
python tools/shuangjin/surface/run.py swatches [--states rain] [--views wall]   Saved/Previews/surface/ue
python tools/shuangjin/surface/make_readme.py                              this page
```

`slots.py` is the one table of tile sizes and parameters. A second import skips unchanged files. `run.py materials --only Water` rebuilds one master and its instances. `check.py` tests sizes, seams and albedo limits. `test_textures.py` looks at the built tiles for scallops and blotches, and `test_rain.py` runs the shader's own weather lines in numpy. `look_bl.py` renders the proof corner in Blender without weather.

## Slots

Tile size is metres across U × metres along V. Model with UV0 in metres and V along the grain. Geometry draws slabs, tiles and planks. The texture supplies the surface inside each unit.

| Slot | Tile, m | Master | Use | Response |
|---|---|---|---|---|
""" + "\n".join(rows) + """

## What the paint does

| Channel | Response |
|---|---|
| R grime | 0–0.3 dulls. 0.4–0.7 brings soft runs on walls and silt in hollows on floors. Heavy grime marks the cut gutter on `Stone_Step`. Paving and grit use zero `DrainDepth` so a dirty high edge can stay above water. Silt builds from about 0.25 in joints, away from walked lanes. 1 is soot or tide stain |
| G wear | High points lose their skin first. Timber shows brown wood, stone polishes. On paving 0.15 is an ordinary slab and 0.35 and over a walked lane: cleaner, more even, scuffed, and first to shine in rain. On plaster it matters only together with grime or moss: worn **and** dirty means a foot, a corner or a leak, and there the lime falls off. Heavy wear opens the core on neglected buildings, about one in six, chosen by the building's own origin. The rest stay whole and show soft stains. Indoors (A near 1) no core ever shows |
| B moss | Fills hollows and joints first. 0.3 in joints, 0.6 on shaded feet, 1 covered |
| A shelter | 1 stays dry in rain and clean in snow. **Inside the city the baked shelter map decides instead**, so this only matters in previews and outside the 600 m square |

A placement row with `dry: true` (custom primitive data 3) shelters the whole object.

## Shelter

`T_SJ_Shelter` holds the height of the highest surface, seen from straight above, over 600 × 600 m at about 15 cm. Every surface compares its own height with it. What stands under a roof, eave, gallery or awning stays dry and free of snow, and an open bench gets both.

```
python tools/shuangjin/surface/run.py shelter
```

Run it after every assembly that moved a roof, gallery or awning. It never saves the map. It checks itself against the survey and exits 1, keeping the old texture, when houses lack a roof or streets lack a sky. Leaves, boats, rocks and water do not count as cover, nor does anything narrower than about 0.6 m. Materials need no rebuild afterwards.

## What the material adds by itself

- **Drift** of value, warmth and polish from world position at 14 m and 3 m, so tiles do not repeat in view.
- **Tide marks** from world height: algae below about 0.4 m, a damp band to 1.1 m, a pale salt line above it. Set `Tide` to 0 to disable.
- **Rain** soaks and darkens porous surfaces. Paving in the open falls to about a third of its sheltered albedo and mirrors little sky outside the pools. Sealed surfaces carry a broken film. Cloth, straw and rope keep their dye and carry no film. Water runs down verticals.
- **Paving** fills in broad shallow basins and in cut gutters. A second hollow from the three-metre grain breaks the shoreline on the open paving. It fades out at the cut drains. The level follows the same plan coordinates on adjacent stones and submerged bevels. The grit under a flag shares its pool fill. Droplet rings follow the horizontal water surface across changes of stone slope and grain. `TreadScour` exposes the high grains of worn, dirty steps and leaves risers and mossy joints alone.
- **Roof tiles** catch a narrow sheen on the exposed curve at the lower edge of a course. `Runoff` uses the existing wear gradient, slope, moss, wetness and cover. Check the ridge against open sky and the dry underside against plaster.
- **Snow** lies by surface direction: whole on level ground, in bands down a roof's tiles, as a line on every stone edge that looks up, with a soft edge at the drip line. Worn paths turn to thin slush. Frost greys the high grain.
- **Bare trees** drop whole sprays, oldest first, so paint one G value per card.
- **Distance.** Ground slots fade to a quiet canopy or field tone between 250 and 700 m. Between 260 and 520 m above the sea, the distant ground changes continuously from the ordinary slot colour to a shared mix of cliff and moss. Slope, cover and grain pick out the exposed rock. Check the snow line and the autumn tint across material joins on a single slope.
- **Lamps.** Lanterns and window paper follow `UrbanLightWeight`. Emission follows the eye part of the way, so paper keeps its hoops at night and is not lost at dusk. Windows light in house-sized patches. By day window paper carries daylight into the room: Lumen reads the full `Daylight` value, the camera sees 12% before paper grain and tint. Custom primitive data 1 at 1 darkens every pane of a building where nobody is home.
- **Beside a street lantern.** The spill lamp hangs in the open about 35 cm from its paper. `T_SJ_Lamps` holds the position of each such lamp. A slot with `LampReach` takes no more light than it would get at that distance, so blinds, caps and tassels stay dimmer than the paper. It does not depend on the camera. Within 3.3 m of the eye a lit lantern shows only its own glow (`NearGlow`), and from 6.5 m also the lamp's light on its skin. After `lights_dressing.json` changes, run `build_textures.py SJ_Lamps` and `run.py import`.

Wind moves vertices on `Bark`, `Leaf_*`, `Grass_Blade`, `Reed`, `Cloth_*`, `Rope` and `Straw`. Set `WorldPositionOffsetDisableDistance` on those components (about 60 m for grass and cloth, 150 m for trees) so far shadows stay cached.

## Instances outside the slot list

`MI_Rubble_Wall` is for slot `Stone_Rubble` of group `Houses` only: flat sheets that need the joints drawn on them.

`MI_Ground_Blend` is for slot `Earth` of group `Terrain` only. Vertex G is gravel, B is turf, earth is the rest, R and A as everywhere. The taller grain wins at an edge. Keep transitions 0.6–2 m wide.

## Water

`MI_Water` goes on a horizontal sheet at world Z 0, single-sided, no shadow, not Nanite, no distance field. UVs are not used. Vertices heave with `MPC_SJMotion` by the berth formula in `FMurimMotionModel`: 3 cm in the city (`HeaveCm`), 12 cm from 600 m out (`OpenHeaveCm`). A sheet with 3 m cells follows it. Foam gathers where the bed is shallow or a wall, pile or hull is close, using depth and mesh distance fields, and falls back to depth on Low. `WaveGain` and `FoamGain` scale both. The bed needs real geometry below it (`Mud_Tidal`, `Rock_Cliff`).

## Packing

`T_<Slot>_D` sRGB, alpha is height (cutout for leaves and window paper). `_N` DirectX normal. `_ORM` occlusion, roughness, and B: metal on `Iron` and `Bronze`, flake order on plaster, light transmission on paper and leaves, scuffs on `Stone_Paver`, `Stone_Step` and `Stone_Pale` (shown on walked lanes only), otherwise 0. `T_SJ_*` are shared world masks.
"""
(Path(__file__).parent / "README.md").write_text(TEXT, encoding="utf-8", newline="\n")
print("README.md written,", len(rows), "slots")
