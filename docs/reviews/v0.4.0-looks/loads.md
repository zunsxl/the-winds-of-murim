# Optional loads

[Look review](README.md) · [Cuts](../../../tools/ue_import/resident_loads.py) · [Shader tests](../../../tools/ue_import/test_resident_loads.py)

97 people go without a piece of equipment or the contents of a carrier. The hand keeps its support. Each pair below appears from behind on sheet **b**, full load on the left. A closer view on **d** (bottom of **08** for 05 and 12) shows the same pair from the side that exposes the item. The lighter look also appears at the three fixed detail levels on **b** and in rain on **c**. The numbers on the right count omitted triangles in the delivered meshes.

| Model | Full → light ID | What comes off | What to protect | LOD 0 | LOD 1 | LOD 2 |
|---|---|---|---|---:|---:|---:|
| 02 | 45 → 231 | Splicing fid and strap | Reed cape and shoulder coil | 1520 | 1098 | 356 |
| 03 | 40 → 257 | Pegs and drift | Apron, adze and tool roll | 1120 | 1120 | 120 |
| 04 | 258 → 104 | Sheathed knife and hangers | Dispatch | 3364 | 2324 | 466 |
| 05 | 263 → 244 | Belt tin and cord net | Caddy and lid in the hands | 3928 | 2464 | 478 |
| 07 | 272 → 38 | Stirring paddles and lashing | Carrying bar and skeins | 2224 | 742 | 166 |
| 09 | 100 → 71 | Document case and strap | Belt and scales | 3144 | 1548 | 598 |
| 10 | 79 → 115 | Manifest | Brush, seal and tally | 2712 | 2712 | 368 |
| 12 | 124 → 98 | Account book and tally | Abacus | 1192 | 1192 | 126 |
| 13 | 41 → 186 | Tea service | Lacquer tray and brass rim | 5420 | 5420 | 1268 |
| 14 | 225 → 89 | Pouch and tools | Cross-belt, lantern and brush | 1432 | 1432 | 138 |
| 17 | 166 → 303 | Harvest in the hamper | Hamper, ropes and fruit in hand | 1776 | 1776 | 322 |
| 18 | 160 → 197 | Mending kit and loop | Shuttle and thread | 3176 | 2796 | 512 |
| 19 | 109 → 69 | Belt roll and tools | Jar and drill | 1344 | 1344 | 82 |
| 21 | 178 → 141 | Bouquet in the basket | Liner, ties and peony in hand | 4730 | 4730 | 592 |
| 22 | 248 → 243 | Incense case, sticks and hanging cap | Crown, bell and cord | 2764 | 2384 | 306 |

The other nine models keep everything. On 06 the creel lining falls to two faces at the middle level. Removing the fish would show the loss.

## Geometry check

During authoring a one-off check ran the scalar selection code as C++ over the equipment and garment corners of all 24 staged FBX files at three levels, 2,908,317 triangles in all. With either the model or the load switch at zero, nothing came off. With the switch on, all three corners of every triangle agreed. The complete GLB exports gave the same counts as level 0.

The comparison used named source pieces. At reduced levels, the closest original vertex can belong to a different piece. On 17 and 21 at level 2, the nearest labels disagreed on one leaf apiece. The exported order of connected pieces and the material agree with the original harvest leaf and bouquet greens, both in the removable load.

The [recurring test](../../../tools/ue_import/test_resident_loads.py) compiles the shader itself with DXC on a smaller set of known corners, including neighbours that must stay. Run `python -B -m unittest tools.ue_import.test_resident_loads`. The game review checks how those cuts actually read.

## Torn cloth and straw

The [separate thread mask](../../../tools/ue_import/resident_wardrobe.py) assigns the ends of a tear to their surrounding cloth. A second geometry check compared the names and fringe seeds of the pieces in the costume files with the dye of their nearest panel. It covered 14,694 thread triangles and 6,384 straw triangles across the 17 cuts with cards and all three levels. All corners agreed with their source piece, including when the test moved the sample half a centimetre in either direction on each axis.

On 23 the cape hem and five tears use the layer colour. The three meshes contain 1,384, 1,384 and 691 of these triangles. Straw on 02 and sling knots on 03 and 08 keep their original colour. The [shader tests](../../../tools/ue_import/test_resident_wardrobe.py) check these boundaries alongside the garment and hair masks.
