# Foliage atlases and vertex colour for thin materials

For the Nature and Dressing builders. The Surface scripts own the images. Mesh builders own the cards.

## Coordinates

UV0 is in **0–1 atlas space** for the slots on this page. Everything else in the city uses UV0 in metres. Pass `uvs=` to `Mesh.add` and `jitter=False`.

Cells are named `row, col` with row 0 at the **top of the image**. In Blender, where V points up, a cell covers

```
u0, u1 = col / 4, (col + w) / 4
v0, v1 = 1 - (row + h) / 4, 1 - row / 4        # w, h = cell span, 1 x 1 unless the table says otherwise
```

The FBX import flips V for Unreal, so use the Blender values. Inset the card 0.004 from each cell border. The **root** of every sprig sits at the bottom centre of its cell `(u0+u1)/2, v0 + 0.01`, and the sprig grows up toward `v1`. Willow is the exception: it is rooted at the **top** and hangs down.

Each image has its padding filled with leaf colour under the mask, so lower mips keep their edges.

## Layouts

| Slot | Rows | Contents | Card size, width × height |
|---|---|---|---|
| `Leaf_Broad` | 0–1 | 8 full sprigs, 11–17 leaves on a forked twig | 0.55 × 0.55 m |
| | 2 | 4 sparse sprigs, 5–8 leaves, for crown edges | 0.45 × 0.45 m |
| | 3, col 0 | Ivy trail, stem from the bottom, 9–12 lobed leaves | 0.35 × 0.35 m |
| | 3, col 1 | One cabbage leaf, stalk at the bottom | 0.24 × 0.24 m |
| | 3, col 2 | Bean shoot, three-part leaves and a tendril | 0.3 × 0.3 m |
| | 3, col 3 | Loose litter seen from above, about 14 mixed dead leaves, no root | 0.5 × 0.5 m |
| `Leaf_Persimmon` | 0–1, 2 | As `Leaf_Broad`. Large oval glossy leaves, a few turning. Fruit is geometry | 0.6, 0.5 m |
| | 3 | 4 small groups, 1–4 leaves | 0.22 × 0.22 m |
| `Leaf_Maple` | 0–1, 2 | As `Leaf_Broad`. Five to seven lobes, level fans | 0.5, 0.4 m |
| | 3 | 4 small groups, 1–4 leaves | 0.14 × 0.14 m |
| `Leaf_Pine` | 0–2 | 12 needle tufts seen from the side, on a woody shoot | 0.32 × 0.32 m |
| | 3 | 4 radial tufts seen end on, root at the cell **centre** | 0.26 × 0.26 m |
| `Leaf_Bamboo` | 0–1 | 8 drooping sprays, 7–12 blades | 0.6 × 0.6 m |
| | 2 | 4 tip sprays, 4–6 blades | 0.4 × 0.4 m |
| | 3 | 4 fallen or single blades | 0.2 × 0.2 m |
| `Leaf_Willow` | 0–2, span h=3 | 4 long strands, **hanging from the top** | 0.35 × 1.05 m |
| | 3 | 4 short strand ends, hanging from the top | 0.35 × 0.35 m |
| `Grass_Blade` | 0–1, span h=2 | 4 tall tufts, two with seed heads | 0.35 × 0.7 m |
| | 2 | 4 short tufts | 0.3 × 0.3 m |
| | 3, col 0 | 4 single blades side by side, each a quarter of the cell wide, root at the bottom | 0.012 × 0.3 m each |
| | 3, col 1 | One fern frond | 0.3 × 0.45 m |
| | 3, col 2 | Broad low weed (dock and clover) | 0.25 × 0.25 m |
| | 3, col 3 | Three seed heads on thin stems | 0.2 × 0.4 m |
| `Reed` | 0–2, span h=3 | 4 stands, columns 0–1 with plumes, 2–3 leaves only | 0.6 × 1.8 m |
| | 3, col 0 | 4 single blades side by side, each a quarter of the cell wide | 0.03 × 0.9 m each |
| | 3, col 1 | One plume on its stem | 0.2 × 0.45 m |
| | 3, col 2–3 | Low clumps for the water line | 0.6 × 0.6 m |

Bend and cup the cards. Three or more vertices along the length lets the wind curve them. Two crossed or splayed cards per sprig read well from 2 m. Give cards smooth normals that point out of the crown rather than flat card normals, so a tree shades as one mass.

## Vertex colour on foliage slots

These slots do not use the grime, wear and moss meaning.

| Channel | `Leaf_*`, `Grass_Blade`, `Reed` |
|---|---|
| R | Sway weight. 0 at the trunk or ground, 1 at the free end |
| G | Leaf age and random phase, one value per sprig. 0 young and green, 1 old, turns first in autumn |
| B | Depth inside the crown. 0 at the sunlit outside, 1 deep inside. Darkens and cools |
| A | Shelter, as everywhere. 1 = under cover, so no rain, snow or wind |

`Bark` uses **R as sway weight** (0 at the ground and trunk), not grime. G, B and A keep the standard meaning. Bark sways by the same function as the leaves, so equal weights keep a twig attached to its card.

## Vertex colour on cloth, paper and rope

| Slot | Channel change |
|---|---|
| `Cloth_*`, `Rope`, `Straw` | **B = sway weight.** 0 at the pinned edge or tie, 1 at the free hem. R, G and A keep their meaning. Unpainted cloth hangs still |
| `Paper_Lantern`, `Paper_Lantern_Red` | **B = 1 switches the lamp off** (a dark, unlit or torn lantern). Unpainted lanterns light at dusk with `UrbanLightWeight` |
| `Paper_Window` | **B = lit bias.** 0 uses the automatic pattern of occupied rooms, 1 forces the pane dark |

Cloth is two-sided. Give awnings and banners at least 8 divisions along the hanging direction.

## Far hills

`Moss`, `Turf` and `Rock_Cliff` may be used on distant terrain with UV0 scaled so one tile covers about 40 m. Between 250 and 700 m from the camera their material fades to a muted distance response (`Vista*` parameters): lower saturation, canopy-scale clumping from world position, no small normal detail, no puddles. `Moss` then reads as closed forest, `Turf` as scrub and field. Vertex R darkens, G lightens and dries, B greens.
