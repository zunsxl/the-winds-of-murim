# Shuangjin surfaces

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
| `Timber_Dark` | 1.2 × 2.4 | Surface | Posts, beams, brackets, eaves boards. Tarred, with faint adze facets | porous 0.55, wear roughness -0.16 |
| `Timber_Worn` | 1.2 × 2.4 | Surface | Decks, docks, planks, crates. Silvered and open | porous 0.8, wear roughness -0.1 |
| `Timber_Pale` | 0.8 × 1.6 | Surface | New repairs, benches, tools, tubs | porous 0.7, wear roughness -0.1 |
| `Timber_Lacquer` | 0.8 × 1.6 | Surface | Counters, panels, good furniture. Low sheen | porous 0.1, wear roughness +0.22 |
| `Plaster_Lime` | 2.4 × 2.4 | Plaster | House walls and yard walls | porous 0.75, wear roughness +0.03 |
| `Plaster_Damp` | 2.4 × 2.4 | Plaster | Canal faces, north walls, feet of old walls | porous 0.9, wear roughness +0.03 |
| `Stone_Ashlar` | 2 × 2 | Surface | Quay blocks, plinths, piers, post shoes | porous 0.55, wear roughness -0.18 |
| `Stone_Rubble` | 2.4 × 2.4 | Surface | The split face of one fieldstone. Model each stone, no joints are drawn | porous 0.6, wear roughness -0.1 |
| `Stone_Pale` | 1.4 × 1.4 | Ground | Shrine and harbour marker stone | porous 0.85, wear roughness -0.2, drain 0 |
| `Brick_Grey` | 0.96 × 0.96 | Surface | Chimneys, infill, repairs. Carries its own joints | porous 0.85, wear roughness -0.1 |
| `Tile_Roof` | 2 × 2 | Surface | Roof pans, covers and eave discs | porous 0.6, wear roughness -0.1, runoff 0.86 |
| `Tile_Ridge` | 1 × 1 | Surface | Ridges, copings, with lime at the joints | porous 0.45, wear roughness -0.1, runoff 0.98 |
| `Stone_Paver` | 2 × 2 | Ground | Slate-grey street slabs | porous 0.92, wear roughness -0.24, drain 0 |
| `Stone_Step` | 1.6 × 1.6 | Ground | Stairs, kerbs, thresholds | porous 0.9, wear roughness -0.28, tread wear 0.62 |
| `Earth` | 2.5 × 2.5 | Ground | Yards, beds, unpaved lanes | porous 0.95, wear roughness -0.1 |
| `Gravel` | 1.6 × 1.6 | Ground | Margins, drains, garden courts | porous 0.82, wear roughness -0.1, drain 0 |
| `Turf` | 1.8 × 1.8 | Ground | Banks and terraces, and fields far off | porous 0.8, wear roughness -0.1 |
| `Mud_Tidal` | 3 × 3 | Ground | Foreshore and river bed | porous 0.7, wear roughness -0.1 |
| `Moss` | 0.8 × 0.8 | Ground | Thick moss, and forest canopy far off | porous 0.8, wear roughness -0.1 |
| `Rock_Cliff` | 4 × 4 | Ground | Cliffs and bluffs | porous 0.5, wear roughness -0.1 |
| `Bamboo` | 0.3 × 0.9 | Surface | Poles, screens, blinds. Nodes every 0.3 m along V | porous 0.35, wear roughness -0.1 |
| `Wicker` | 0.32 × 0.32 | Surface | Baskets, trays, hampers | porous 0.6, wear roughness -0.1 |
| `Iron` | 0.5 × 0.5 | Surface | Hinges, chain, tools, pans | porous 0, wear roughness -0.2 |
| `Bronze` | 0.5 × 0.5 | Surface | Bells, braziers, fittings | porous 0, wear roughness -0.16 |
| `Ceramic_Celadon` | 0.3 × 0.3 | Surface | Cups, bowls, fine jars | porous 0, wear roughness +0.15 |
| `Ceramic_Brown` | 0.6 × 0.6 | Surface | Storage jars, crocks, teapots | porous 0.1, wear roughness +0.2 |
| `Lacquer_Cinnabar` | 0.8 × 0.8 | Surface | Rare formal trim | porous 0.1, wear roughness +0.2 |
| `Ink_Black` | 0.3 × 0.3 | Surface | Lettering and painted signs | porous 0.2, wear roughness -0.1 |
| `Food_Mixed` | 0.48 × 0.48 | Surface | Rice, beans, dates and greens in drifts | porous 0.4, wear roughness -0.1 |
| `Bark` | 0.8 × 1.6 | Bark | Trunks and branches | porous 0.8, wear roughness -0.1 |
| `Rope` | 0.1 × 0.2 | Bark | Lines and lashings, V along the rope | porous 0.7, wear roughness -0.1 |
| `Straw` | 0.8 × 0.8 | Bark | Rush mats, thatch, straw bundles, V along the straw. Ties every 80 mm | porous 0.6, wear roughness -0.1 |
| `Cloth_Flax` | 0.36 × 0.36 | Cloth | Plain cloth, bedding, sacks | porous 0.9, wear roughness -0.1 |
| `Cloth_Indigo` | 0.36 × 0.36 | Cloth | Work clothes, door curtains | porous 0.8, wear roughness -0.1 |
| `Cloth_Ochre` | 0.36 × 0.36 | Cloth | Banners, dyed cloth | porous 0.85, wear roughness -0.1 |
| `Cloth_Sail` | 0.6 × 0.6 | Cloth | Sails, awnings, covers | porous 0.85, wear roughness -0.1 |
| `Paper_Window` | 0.8 × 0.8 | Paper | Lattice paper. Small tears are cut out | glow 0.24 |
| `Paper_Plain` | 0.5 × 0.5 | Surface | Ledgers, letters, scrolls | porous 0.8, wear roughness -0.1 |
| `Paper_Lantern` | 0.32 × 0.32 | Lantern | Oiled lantern skin, hoops every 32 mm | glow 0.62 |
| `Paper_Lantern_Red` | 0.32 × 0.32 | Lantern | Red lantern skin | glow 0.6 |
| `Ember` | 0.4 × 0.4 | Ember | Coals and lamp flames | glow 5 |
| `Water` | world | Water | The estuary | world space |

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
