## 4. Art delivery contracts

All source art for this version is delivered under `ArtSource/v0.2.0`, one folder per family as given in each contract, and imported into the `/Game/...` folder named there. Every file must be credited in `ArtSource/ART_README.md` with its ART ID, origin (made for this project, or the library and product it came from), and licence. Reference images under `docs/references/` never ship. Art delivered under `ArtSource/v0.1.0` stays where it is and stays governed by the [v0.1.0 contracts](v0.1.0-technical.md).

How each item looks is the Designer's to settle with the owner (DEC-082). These contracts fix only what the engine needs: files, sizes, budgets, orientation, and import settings. A look that cannot be delivered inside its contract is raised with the Software Architect as a contract amendment, not worked around.

Textures are PNG, 8 bits per channel, in sRGB colour space. Defaults for textures: compression Default, sRGB on, mipmaps on, texture group World, max size 4096, address Wrap for seamless textures and Clamp for all others. A row overrides a default by stating the setting. Normal maps end in `_N` and use compression Normalmap with sRGB off.

Meshes are binary FBX, Z-up, centimetres, origin at the base centre: one mesh, one material slot, triangulated, with vertex normals and UV0 inside 0 to 1, and no rig, animation, camera, or light. Height above the origin must match the stated height within ±10%; for the open kinds (the Market Square and the Training Court) that is the height of their tallest element, such as a gate, post, or pavilion, so each must have one. Meshes import with Nanite on, with materials not imported. A building's front, the side with its entrance, faces +X; its width runs along Y.

Looks that are not in a table below (rain-wet, snow-settled, faded, ghost-tinted, hover-outlined, and selected) are produced by the shaders of §3.9 from the delivered base looks.

### 4.1 ART-018 Village buildings (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Village`
- **Unreal path:** `/Game/Built/Village`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 4096.

| Look | Mesh | Height | Plan radius | Triangles |
|---|---|---|---|---|
| Dwelling, first look | `SM_Dwelling_A.fbx` | 6.5 m | 5.7 m | 25,000 |
| Dwelling, second look | `SM_Dwelling_B.fbx` | 6.5 m | 5.7 m | 25,000 |
| Dwelling, third look | `SM_Dwelling_C.fbx` | 6.5 m | 5.7 m | 25,000 |
| Storehouse | `SM_Storehouse.fbx` | 8 m | 7.3 m | 30,000 |
| Workshop | `SM_Workshop.fbx` | 7 m | 7.5 m | 30,000 |
| Well | `SM_Well.fbx` | 4 m | 3.6 m | 8,000 |
| Market Square | `SM_MarketSquare.fbx` | 5 m | 15.7 m | 40,000 |

| Shared by all seven | Files |
|---|---|
| Village material sheet | `T_VillageKit_D.png` 4096 × 4096 RGB; `T_VillageKit_N.png` 4096 × 4096 RGB, compression Normalmap, sRGB off |

Each mesh, eaves and steps included, stays inside its kind's width by depth rectangle (§3.2.1) centred on the origin, and continues 0.6 m below the origin as a plain base so that it meets uneven ground. Roofs are modelled, not painted, so that snow and wet find them (§3.9.6). No lit window, lantern, smoke, goods, person, or animal is modelled or painted. The sheet also carries the raw timber and scaffold surfaces that the ART-020 meshes of these kinds use.

### 4.2 ART-019 Sect buildings (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Sect`
- **Unreal path:** `/Game/Built/Sect`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 4096.

| Kind | Mesh | Height | Plan radius | Triangles |
|---|---|---|---|---|
| Mountain Gate | `SM_MountainGate.fbx` | 10 m | 7.7 m | 40,000 |
| Main Hall | `SM_MainHall.fbx` | 14 m | 16.7 m | 80,000 |
| Training Court | `SM_TrainingCourt.fbx` | 5 m | 16.5 m | 40,000 |
| Disciples' Quarters | `SM_DisciplesQuarters.fbx` | 8 m | 12.1 m | 60,000 |
| Elders' Residence | `SM_EldersResidence.fbx` | 9 m | 10.0 m | 60,000 |

| Shared by all five | Files |
|---|---|
| Sect material sheet | `T_SectKit_D.png` 4096 × 4096 RGB; `T_SectKit_N.png` 4096 × 4096 RGB, compression Normalmap, sRGB off |

The rules under §4.1 apply: inside the kind's rectangle, 0.6 m of plain base where each mesh continues 0.6 m below the origin, modelled roofs, nothing lit or living. A raised platform that belongs to a building's own design is part of its mesh and of its height; the slope terrace of ART-021 is separate. The 14 m of the Main Hall is a hard limit that the camera relies on (§3.9.7): a taller hall is a contract breach, not a tuning choice.

### 4.3 ART-020 Construction stages (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Stages`
- **Unreal path:** `/Game/Built/Stages`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 1024.

| For the finished look | Frame stage | Roof stage | Plan radius | Triangles |
|---|---|---|---|---|
| Dwelling, first look | `SM_Dwelling_A_Frame.fbx` | `SM_Dwelling_A_Roof.fbx` | 5.7 m | 25,000 |
| Dwelling, second look | `SM_Dwelling_B_Frame.fbx` | `SM_Dwelling_B_Roof.fbx` | 5.7 m | 25,000 |
| Dwelling, third look | `SM_Dwelling_C_Frame.fbx` | `SM_Dwelling_C_Roof.fbx` | 5.7 m | 25,000 |
| Storehouse | `SM_Storehouse_Frame.fbx` | `SM_Storehouse_Roof.fbx` | 7.3 m | 30,000 |
| Workshop | `SM_Workshop_Frame.fbx` | `SM_Workshop_Roof.fbx` | 7.5 m | 30,000 |
| Well | `SM_Well_Frame.fbx` | `SM_Well_Roof.fbx` | 3.6 m | 8,000 |
| Market Square | `SM_MarketSquare_Frame.fbx` | `SM_MarketSquare_Roof.fbx` | 15.7 m | 40,000 |
| Mountain Gate | `SM_MountainGate_Frame.fbx` | `SM_MountainGate_Roof.fbx` | 7.7 m | 40,000 |
| Main Hall | `SM_MainHall_Frame.fbx` | `SM_MainHall_Roof.fbx` | 16.7 m | 80,000 |
| Training Court | `SM_TrainingCourt_Frame.fbx` | `SM_TrainingCourt_Roof.fbx` | 16.5 m | 40,000 |
| Disciples' Quarters | `SM_DisciplesQuarters_Frame.fbx` | `SM_DisciplesQuarters_Roof.fbx` | 12.1 m | 60,000 |
| Elders' Residence | `SM_EldersResidence_Frame.fbx` | `SM_EldersResidence_Roof.fbx` | 10.0 m | 60,000 |

| Marked outline, one for every kind | Files |
|---|---|
| Marked ground | `T_MarkedOutline_D.png` 1024 × 1024 RGB seamless; `T_MarkedOutline_N.png` 1024 × 1024 RGB seamless, compression Normalmap, sRGB off |
| Corner stake | `SM_OutlineStake.fbx`, height 0.8 m, at most 300 triangles; like the stage meshes it continues 0.6 m below the origin, as a stake driven into the ground |

These are the 24 stage looks and the 1 marked outline. A stage mesh uses the material sheet of its half (§4.1, §4.2), stays inside its kind's rectangle, never rises above its finished mesh's stated height, and continues 0.6 m below the origin like the finished mesh. For the Well, the Market Square, and the Training Court the two files are the partly built and the nearly built state. The marked outline's border line is drawn by the material at a fixed width on the ground; the texture is the cleared ground inside it and tiles over 2 m. No builder, tool in use, or animal appears in any stage.

### 4.4 ART-021 Terraces and footings (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Terraces`
- **Unreal path:** `/Game/Built/Terraces`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 1024.

| Look | Files |
|---|---|
| Stone terrace, sect | `T_Terrace_D.png` 1024 × 1024 RGB seamless; `T_Terrace_N.png` 1024 × 1024 RGB seamless, compression Normalmap, sRGB off |
| Stone footing, village | `T_Footing_D.png` 1024 × 1024 RGB seamless; `T_Footing_N.png` 1024 × 1024 RGB seamless, compression Normalmap, sRGB off |

There is no mesh: each is a block sized by the engine to the building and the slope (§3.9.2), from 0.4 m to 6 m high for a terrace and to 3 m for a footing. Each texture tiles over 2 m and is projected from the world's axes, so it must read as coursed stone on a wall and as paving on top without a preferred direction.

### 4.5 ART-022 Roads and steps (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Roads`
- **Unreal path:** `/Game/Built/Roads`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 1024, address X Wrap / Y Clamp.

| Look | Files |
|---|---|
| Packed earth | `T_RoadEarth_D.png` 1024 × 1024 RGBA seamless left-right; `T_RoadEarth_N.png` 1024 × 1024 RGB seamless left-right, compression Normalmap, sRGB off |
| Stone paving | `T_RoadPaved_D.png` 1024 × 1024 RGBA seamless left-right; `T_RoadPaved_N.png` 1024 × 1024 RGB seamless left-right, compression Normalmap, sRGB off |
| Stone steps | `T_RoadSteps_D.png` 1024 × 1024 RGB seamless, address Wrap; `T_RoadSteps_N.png` 1024 × 1024 RGB seamless, compression Normalmap, sRGB off, address Wrap |

For earth and paving, the image's left-to-right axis runs along the road and covers 4 m of its length; top to bottom is the road's full 4 m width. The alpha channel is the road's edge: alpha is 0 along the top and bottom rows and reaches full within the outer eighth, in an uneven line, so the road meets the land softly. The steps texture covers one tread, 4 m wide, and is used on tread, riser, and side alike. Junctions, curves, and the change from earth to paving are made by the engine from these three (§3.9.3).

### 4.6 ART-023 Bridges (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Bridges`
- **Unreal path:** `/Game/Built/Bridges`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 2048.

| Look | Mesh | Height | Plan radius | Triangles |
|---|---|---|---|---|
| Bridge for earth roads, span | `SM_BridgeEarth_Span.fbx` | 1.2 m | 3.1 m | 6,000 |
| Bridge for earth roads, end | `SM_BridgeEarth_End.fbx` | 1.2 m | 3.1 m | 6,000 |
| Bridge for paved roads, span | `SM_BridgePaved_Span.fbx` | 1.2 m | 3.1 m | 6,000 |
| Bridge for paved roads, end | `SM_BridgePaved_End.fbx` | 1.2 m | 3.1 m | 6,000 |

| Look | Textures |
|---|---|
| Bridge for earth roads | `T_BridgeEarth_D.png` 2048 × 2048 RGB; `T_BridgeEarth_N.png` 2048 × 2048 RGB, compression Normalmap, sRGB off |
| Bridge for paved roads | `T_BridgePaved_D.png` 2048 × 2048 RGB; `T_BridgePaved_N.png` 2048 × 2048 RGB, compression Normalmap, sRGB off |

For these four meshes the origin is the centre of the deck's top surface, the deck runs along X from -2 m to +2 m and is 4 m wide, and the stated height is the top of the rail above the deck. Each module's supports continue 4 m below the origin. A span module must join to another span and to an end module without a visible seam when scaled along X by 0.75 to 1.25 (§3.9.4). An end module's deck falls from the origin's height at its inner edge to 1.2 m below it at its outer edge, as a ramp or as steps, and is used at both banks, turned about; the engine may scale it in height by 0.67 to 1.33 (§3.9.4), so it must not rely on exact step heights.

### 4.7 ART-024 Built surfaces in weather (integration ARCH-012)

No asset file. The eight looks are the rain-wet and snow-settled states that §3.9.6 computes for the four surface groups. Delivery is the `built.roofs`, `built.roads`, `built.terraces`, and `built.bridges` values of a tuned `Content/Data/look.json`, within the ranges given there, produced at capture review with `Murim.ReloadLook`.

### 4.8 ART-025 Placement ghosts and reasons (integration ARCH-012, ARCH-014)

- **Destination path:** `ArtSource/v0.2.0/Ghost`
- **Unreal path:** `/Game/Built/Ghost`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 256.

| Element | File |
|---|---|
| Valid mark | `T_Ghost_Valid.png` 256 × 256 RGBA seamless: the mark of a valid ghost, transparent between its strokes |
| Refused mark | `T_Ghost_Refused.png` 256 × 256 RGBA seamless: the mark of a refused ghost, transparent between its strokes |
| Reason label slip | `T_UI_ReasonLabel.png` 48 × 48 RGBA, a nine-slice with 12 px margins, compression UserInterface2D, no mipmaps, texture group UI |

Each mark tiles over 2 m of world space and is drawn over the ghost's tint (§3.9.5); the two must differ in shape when both are reduced to grey. The building ghost and the road ghost share them, which gives the four ghost looks. The reason word is text in ART-015.

### 4.9 ART-026 Ground overlays (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Ghost`
- **Unreal path:** `/Game/Built/Ghost`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 512.

| Overlay | File |
|---|---|
| Village ground | `T_Overlay_Village.png` 512 × 512 RGBA seamless: its pattern, transparent between its strokes |
| Sect ground | `T_Overlay_Sect.png` 512 × 512 RGBA seamless: its pattern, transparent between its strokes |

Each tiles over 8 m of ground. At least half of each image is fully transparent, so the land's shape stays visible, and the two patterns differ in shape when reduced to grey. The line round each ground's edge is drawn by the engine (§3.9.5).

### 4.10 ART-027 Hover, selection, and fade on built things (integration ARCH-012)

- **Destination path:** `ArtSource/v0.2.0/Ghost`
- **Unreal path:** `/Game/Built/Ghost`
- **Import:** compression Default, sRGB on, mipmaps on, texture group World, max size 256.

| Element | File |
|---|---|
| Selected corner mark | `T_World_SelectCorner.png` 256 × 256 RGBA: one corner mark on a transparent ground, its corner at the image's top left |

The hover outline and the selected outline are drawn by the engine with the widths and colour in `look.json` (§3.9.6); the faded look is the tree fade's dither at the opacity of §3.9.7. The corner mark covers 2 m of ground and is turned to each corner.

### 4.11 ART-028 Build bar (integration ARCH-014)

- **Destination path:** `ArtSource/v0.2.0/UI`
- **Unreal path:** `/Game/UI/Art`
- **Import:** compression UserInterface2D, sRGB on, no mipmaps, texture group UI, address Clamp.

| Element | File |
|---|---|
| Bar | `T_UI_BuildBar.png` 96 × 96 RGBA, a nine-slice with 24 px margins |
| Tab looks | `T_UI_BuildTab_Normal.png` 64 × 64 RGBA, a nine-slice with 12 px margins; `T_UI_BuildTab_Hover.png` same; `T_UI_BuildTab_Pressed.png` same; `T_UI_BuildTab_Selected.png` same |
| Entry frame looks | `T_UI_BuildEntry_Normal.png` 64 × 64 RGBA, a nine-slice with 12 px margins; `T_UI_BuildEntry_Hover.png` same; `T_UI_BuildEntry_Pressed.png` same; `T_UI_BuildEntry_InHand.png` same; `T_UI_BuildEntry_Unavailable.png` same |
| Village symbols | `T_UI_Symbol_Dwelling.png` 96 × 96 RGBA; `T_UI_Symbol_Storehouse.png` same; `T_UI_Symbol_Workshop.png` same; `T_UI_Symbol_Well.png` same; `T_UI_Symbol_MarketSquare.png` same |
| Sect symbols | `T_UI_Symbol_MountainGate.png` 96 × 96 RGBA; `T_UI_Symbol_MainHall.png` same; `T_UI_Symbol_TrainingCourt.png` same; `T_UI_Symbol_DisciplesQuarters.png` same; `T_UI_Symbol_EldersResidence.png` same |
| Road symbol | `T_UI_Symbol_Road.png` 96 × 96 RGBA |

The four tab looks are shared by the three tabs, whose names are text, which gives the inventory's 12. A symbol is drawn at 48 by 48 and must read at that size in a single ink colour. The selected tab, the in-hand entry, and the unavailable entry each carry a mark in their margin (as the clock panel's selected control does), so they differ from the others by shape. An unavailable entry's symbol and name are also drawn at 45% opacity by the widget.

### 4.12 ART-029 Selection panel (integration ARCH-014)

- **Destination path:** `ArtSource/v0.2.0/UI`
- **Unreal path:** `/Game/UI/Art`
- **Import:** compression UserInterface2D, sRGB on, no mipmaps, texture group UI, address Clamp.

| Element | File |
|---|---|
| Panel | `T_UI_SelectPanel.png` 96 × 96 RGBA, a nine-slice with 24 px margins |
| Progress display | `T_UI_Progress_Track.png` 32 × 16 RGBA, a nine-slice with 6 px margins; `T_UI_Progress_Fill.png` same |
| Demolish button looks | `T_UI_Demolish_Normal.png` 64 × 64 RGBA, a nine-slice with 12 px margins; `T_UI_Demolish_Hover.png` same; `T_UI_Demolish_Pressed.png` same |

The name line, the description line, and the stage name are text in ART-015 and have no file.

### 4.13 ART-030 Confirmation and notice (integration ARCH-014)

- **Destination path:** `ArtSource/v0.2.0/UI`
- **Unreal path:** `/Game/UI/Art`
- **Import:** compression UserInterface2D, sRGB on, no mipmaps, texture group UI, address Clamp.

| Element | File |
|---|---|
| Dialog panel | `T_UI_Dialog.png` 96 × 96 RGBA, a nine-slice with 24 px margins |
| Confirming button looks | `T_UI_DialogConfirm_Normal.png` 64 × 64 RGBA, a nine-slice with 12 px margins; `T_UI_DialogConfirm_Hover.png` same; `T_UI_DialogConfirm_Pressed.png` same |
| Plain button looks | `T_UI_DialogButton_Normal.png` 64 × 64 RGBA, a nine-slice with 12 px margins; `T_UI_DialogButton_Hover.png` same; `T_UI_DialogButton_Pressed.png` same |

The confirming looks carry a mark in their left margin. `Keep` and `OK` share the plain looks and differ by their word, which gives the inventory's nine button looks.

### 4.14 ART-013 Key-reference panel (integration ARCH-014)

- **Destination path:** `ArtSource/v0.2.0/UI`
- **Unreal path:** `/Game/UI/Art`
- **Import:** compression UserInterface2D, sRGB on, no mipmaps, texture group UI, address Clamp.

| Element | File |
|---|---|
| Right-click pictogram | `T_UI_Picto_RightClick.png` 64 × 64 RGBA, drawn to match the four pictograms of v0.1.0 |

The sheet, the key cap, and the four earlier pictograms are reused from v0.1.0 §4.13 unchanged; the sheet is a nine-slice and takes the new size of §3.12.1 without a new file.

### 4.15 ART-014 Menu (integration ARCH-014)

No asset file. The New Valley button uses the three menu-button looks and the sheet of v0.1.0 §4.14; the sheet is a nine-slice and takes the new height of §3.12.2. The veil is unchanged.

### 4.16 ART-002, ART-012, ART-015, ART-016 Reused items (integration ARCH-012, ARCH-014)

No asset file. Ground surfaces (ART-002), the clock panel (ART-012), the interface typeface (ART-015), and the loading screen (ART-016) are used exactly as delivered and contracted in v0.1.0 §4.2, §4.12, §4.15, and §4.16. The typeface's recorded licence already covers its use on every panel. Their acceptance in this version is by the captures of §6.4.
