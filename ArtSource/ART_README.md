# ArtSource Inventory, Provenance & Pipeline Manifest — *The Winds of Murim*

> **Tickets:** `ARCH-002` (v0.1.0 Group 1 — Designer Production 2D Source Art) · `ARCH-010` (v0.1.0 Art Review v1 Remediation — `DEC-045`) · `REM2-DES` (v0.1.0 Wave 2A Visual Review Pass 1 Remediation — `DEC-045`) · `REM4-DES` (v0.1.0 Wave 4A Option A Visual Review Pass 3 Remediation — `DEC-045`)  
> **Governing Specs:** [docs/specs/v0.1.0.md](../docs/specs/v0.1.0.md) (`DEC-030`–`DEC-045`) · [docs/specs/v0.1.0-art-remediation-technical-spec.md](../docs/specs/v0.1.0-art-remediation-technical-spec.md)  
> **Visual Direction:** [docs/art-direction.md](../docs/art-direction.md) (*Radiant Celestial Courts*, `DEC-029`) & `DEC-042` Look Lock  
> **Sourcing Compliance:** `ART-RULE-001`–`ART-RULE-004` (`docs/decisions.md`) — 100% original project-authored assets or verified commercial-licensed open fonts (`SIL OFL 1.1`). Zero external game extractions, zero copied/traced IP, zero watermarks, zero shipping files from `docs/references/`.

---

## 1. Release `v0.1.0` Provenance & License Registry (`ART-001`–`ART-015`)

Every `v0.1.0` asset family (`ART-001`–`ART-015`) is registered below per `LINT-ART-01` and `AQ-8`.

| Art ID | Asset Family | Owner / Authored By | Source Path(s) | Commercial License / Provenance | Locked Direction (`DEC-042`) |
|---|---|---|---|---|---|
| **ART-001** | Home Valley Landscape Terrain & Ground Surface Layers | Designer (`ARCH-002`: 2D ground textures) + Technical Artist (`ARCH-004`/`005`: terrain heightmap, masks, `SM_HorizonRidgeRing`, PBR packing) | `ArtSource/Concepts_2D/Environment/Ground/T_Ground_{Meadow,Bench,Rock,Woodland,Streambed}_{D,H}.png`; `ArtSource/Terrain/` (`ARCH-004`) | **Project Original** — Original artwork created exclusively for *The Winds of Murim* (all rights held by project owner; full commercial & redistribution rights) | Family 1 Option C — Golden Loess & Sandstone |
| **ART-002** | Flowing Mountain Stream & Natural Pool | Designer (`ARCH-002`: water height & frost sources) + Technical Artist (`ARCH-004`/`005`: spline/pool FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Water/T_Water_{Flow,RippleDetail}_H.png`, `T_Water_BankFrost_{D,H}.png` | **Project Original** — Original artwork and deterministic periodic wave height fields created for *The Winds of Murim* | Family 1 Option C — Clear mountain stream & winter frost-rimmed banks |
| **ART-003** | Deciduous Broad-Leaf Trees | Designer (`ARCH-002`: bark + 2×2 leaf/blossom atlas) + Technical Artist (`ARCH-004`/`005`: 3 tree FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Deciduous_{D,H}.png`, `T_Leaf_Deciduous_{D,H}.png` | **Project Original** — Original botanical source art created exclusively for *The Winds of Murim* | Family 2 Option B — Sculpted Painterly Botanical (incl. Spring peach blossoms in BR quadrant) |
| **ART-004** | Mountain Evergreen / Pine Trees | Designer (`ARCH-002`, remediated `ARCH-010`: warm dense 2×2 pine bough atlas) + Technical Artist (`ARCH-004`/`005`/`012`/`013`: 2 pine FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Pine_{D,H}.png`, `T_Leaf_Pine_{D,H}.png` | **Project Original** — Original botanical source art created exclusively for *The Winds of Murim* (all rights held by project owner; full commercial & redistribution rights) | Family 2 Option B — Sculpted Painterly Botanical (gnarled Chinese ridge pines; warm evergreen `#1E3A24`–`#3B5E34`, `>= 55%` quadrant fill) |
| **ART-005** | Bamboo Groves | Designer (`ARCH-002`, remediated `ARCH-010`: warm sunlit jade culm & dense 3-spray leaf atlas) + Technical Artist (`ARCH-004`/`005`/`012`/`013`: 2 bamboo FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Bamboo_CulmLeaf_{D,H}.png` | **Project Original** — Original botanical source art created exclusively for *The Winds of Murim* (all rights held by project owner; full commercial & redistribution rights) | Family 2 Option B — Sculpted Painterly Botanical (sunlit jade `#2C5A2E`–`#638F46` segmented culm & `>= 50%` dense lance-leaf sprays) |
| **ART-006** | Valley Groundcover & Understory | Designer (`ARCH-002`: reeds, grass & shrub card sheet) + Technical Artist (`ARCH-004`/`005`: 3 groundcover FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Foliage/T_Groundcover_Atlas_{D,H}.png` | **Project Original** — Original botanical source art created exclusively for *The Winds of Murim* | Family 2 Option B — Sculpted Painterly Botanical |
| **ART-007** | Mountain Cliff Outcrops & Stream Boulders | Designer (`ARCH-002`: stratified sandstone source) + Technical Artist (`ARCH-004`/`005`: 4 rock FBXs, PBR packing) | `ArtSource/Concepts_2D/Environment/Rocks/T_Rock_Mountain_{D,H}.png` | **Project Original** — Original geological surface art created exclusively for *The Winds of Murim* | Family 1 Option C — Honey-ochre stratified sandstone & weathered mossy crevices |
| **ART-008** | Sky Dome, Sun/Moon Cycle & Cloud Atmosphere | Technical Artist (`ARCH-005`/`006`/`008`: procedural UE5 SkyAtmosphere/VolumetricCloud + deterministic `T_Sky_CloudNoise.png`) | Procedural (`tools/art/pack_pbr_maps.py`, `ARCH-005`) | **Project Original** — Deterministic procedural generator authored for *The Winds of Murim* | Family 3 Option C — Crisp High-Altitude Clarity |
| **ART-009** | Precipitation, Mist & Seasonal Atmospheric Effects | Designer (`ARCH-002`: autumn leaves & mist wisp sprites) + Technical Artist (`ARCH-005`/`006`/`008`: rain/snow/ripple sprites & Niagara systems) | `ArtSource/Concepts_2D/VFX/T_VFX_AutumnLeaf_D.png`, `T_VFX_MistWisp_D.png` | **Project Original** — Original 2D VFX sprites created exclusively for *The Winds of Murim* | Family 2 Option B + Family 3 Option C (fiery-vermilion autumn leaves, restrained wispy mist) |
| **ART-010** | Dynamic Weather & Seasonal Surface State Shifts | Technical Artist (`ARCH-005`/`006`/`008`: `MF_MurimWeatherSurface`, `MPC_MurimWorldState`, procedural `T_Weather_SnowBreakup_ORM.png`) | Procedural (`tools/art/pack_pbr_maps.py`, `ARCH-005`) | **Project Original** — Deterministic procedural shader/mask authored for *The Winds of Murim* | Family 3 Option C — Crisp rain sheen & stark bright winter snow cover |
| **ART-011** | Title Screen Overlay & Brand Wordmark | Designer (`ARCH-002`) → Technical Artist (`ARCH-005`/`006` staging/import) | `ArtSource/Concepts_2D/UI/Title/T_UI_{TitleWordmark,TitlePanel,PrimaryBtnFrame}.png` | **Project Original** — Original dark lacquer-ink UI chrome & wordmark artwork created for *The Winds of Murim* (typeset using SIL OFL 1.1 *Cinzel*) | Family 4 Option B — Dark Lacquer-Ink Slate (`#1E1C1A`, antique bronze-gold, cinnabar chop seal) |
| **ART-012** | Clock, Calendar & Weather HUD Bar | Designer (`ARCH-002`) → Technical Artist (`ARCH-005`/`006` staging/import) | `ArtSource/Concepts_2D/UI/HUD/T_UI_{HudBarFrame,SunMoonDialBg,SunMoonDialNeedle}.png`, `T_UI_Icon_{Season_*,Weather_*,Clock_*,Menu}.png` | **Project Original** — Original vector-rendered HUD bar, astronomical dial, and monochrome ivory icon suite created for *The Winds of Murim* | Family 4 Option B — Dark Lacquer-Ink Slate |
| **ART-013** | Compass Rose, System/Settings Panels & Mouse Cursor | Designer (`ARCH-002`, remediated `ARCH-010`: uniform `T_UI_ModalFrame`, high-contrast `T_UI_CompassNeedle`; remediated `REM2-DES`: full-width opaque bronze-gold rules on `T_UI_DividerLine`; remediated `REM4-DES`: symmetric `2 px` margin, `7 px` corners, crisp bronze-gold hairline, and uniform `#24211E` interior on `T_UI_KeycapBadge`) → Technical Artist (`ARCH-005`/`006`/`013`/`014`/Wave 2B/Wave 4B staging/import) | `ArtSource/Concepts_2D/UI/Panels/T_UI_{CompassBase,CompassNeedle,ModalFrame,DividerLine,KeycapBadge,Cursor_Default,Cursor_CameraDrag}.png` | **Project Original** — Original compass, modal chrome, keycap badge, and 2-state custom cursor art created for *The Winds of Murim* | Family 4 Option B + Default D2 |
| **ART-014** | UI Interactive Control States | Designer (`ARCH-002`, remediated `ARCH-010`: trimmed `T_UI_State_Selected` border/corner wedges; remediated `REM2-DES`: trimmed `T_UI_State_Hover` corner fretwork clasps) → Technical Artist (`ARCH-005`/`006`/`013`/`014`/Wave 2B staging/import) | `ArtSource/Concepts_2D/UI/States/T_UI_State_{Idle,Hover,Pressed,Selected,Disabled}.png`, `T_UI_{Checkbox_Off,Checkbox_On,DropdownArrow,SliderTrack,SliderThumb}.png` | **Project Original** — Original 9-slice non-color differentiated state frames and form controls created for *The Winds of Murim* | Family 4 Option B + Default D2 |
| **ART-015** | UI Typography & Font Set | Upstream open-source static fonts curated & verified by Designer (`ARCH-002`) | `ArtSource/Concepts_2D/UI/Fonts/MurimDisplay.ttf` (*Cinzel Regular*, static, unmodified upstream binary) + `MurimDisplay-LICENSE.txt`; `ArtSource/Concepts_2D/UI/Fonts/MurimBody.ttf` (*Source Sans 3 Regular*, static, unmodified upstream binary) + `MurimBody-LICENSE.txt` | **SIL Open Font License 1.1 (`SIL OFL 1.1`)** — Commercial use, bundling, embedding, and redistribution permitted. *Cinzel* © 2020 The Cinzel Project Authors (`NDISCOVER/Cinzel`); *Source Sans 3* © 2010–2020 Adobe (`adobe-fonts/source-sans`, Reserved Font Name `Source`). Full verbatim licenses included sidecar. | Family 4 Option B + Default D1 |

---

## 2. Complete `ARCH-002` File Inventory & `ARCH-005` Staging Map

All 70 Designer-owned production files under `ArtSource/Concepts_2D/` (66 PNGs + 2 static `.ttf` fonts + 2 `-LICENSE.txt` sidecars) map cleanly to `ARCH-005` (`tools/art/pack_pbr_maps.py`):

### 2.1 Environment PBR Sources (`ART-001`, `ART-002`, `ART-003`–`ART-007`)

| Source File (`ArtSource/Concepts_2D/...`) | Resolution & Format | Seamless / Alpha | Downstream `Staging/` Outputs (`ARCH-005`) |
|---|---|---|---|
| `Environment/Ground/T_Ground_Meadow_D.png` + `_H.png` | `2048×2048` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 4.5` edge diff) | `Staging/Textures/Ground/T_Ground_Meadow_{D,N,ORM}.png` |
| `Environment/Ground/T_Ground_Bench_D.png` + `_H.png` | `2048×2048` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 2.5` edge diff) | `Staging/Textures/Ground/T_Ground_Bench_{D,N,ORM}.png` |
| `Environment/Ground/T_Ground_Rock_D.png` + `_H.png` | `2048×2048` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 2.5` edge diff) | `Staging/Textures/Ground/T_Ground_Rock_{D,N,ORM}.png` |
| `Environment/Ground/T_Ground_Woodland_D.png` + `_H.png` | `2048×2048` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 3.0` edge diff) | `Staging/Textures/Ground/T_Ground_Woodland_{D,N,ORM}.png` |
| `Environment/Ground/T_Ground_Streambed_D.png` + `_H.png` | `2048×2048` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 2.0` edge diff) | `Staging/Textures/Ground/T_Ground_Streambed_{D,N,ORM}.png` |
| `Environment/Rocks/T_Rock_Mountain_D.png` + `_H.png` | `2048×2048` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 2.5` edge diff) | `Staging/Textures/Rocks/T_Rock_Mountain_{D,N,ORM}.png` |
| `Environment/Water/T_Water_Flow_H.png` | `1024×1024` 8-bit Grayscale linear | 4-way exact periodic (`<= 2.0` diff) | `Staging/Textures/Water/T_Water_Flow_N.png` |
| `Environment/Water/T_Water_RippleDetail_H.png` | `1024×1024` 8-bit Grayscale linear | 4-way exact periodic (`<= 2.0` diff) | `Staging/Textures/Water/T_Water_RippleDetail_N.png` |
| `Environment/Water/T_Water_BankFrost_D.png` + `_H.png` | `1024×1024` 8-bit RGBA sRGB / Grayscale linear | 4-way seamless (`<= 2.0` diff), alpha fade | `Staging/Textures/Water/T_Water_BankFrost_{D,ORM}.png` |
| `Environment/Foliage/T_Bark_Deciduous_D.png` + `_H.png` | `1024×1024` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 4.5` edge diff) | `Staging/Textures/Foliage/T_Bark_Deciduous_{D,N,ORM}.png` |
| `Environment/Foliage/T_Bark_Pine_D.png` + `_H.png` | `1024×1024` 8-bit RGB sRGB / Grayscale linear | 4-way seamless (`<= 4.5` edge diff) | `Staging/Textures/Foliage/T_Bark_Pine_{D,N,ORM}.png` |
| `Environment/Foliage/T_Leaf_Deciduous_D.png` + `_H.png` | `2048×2048` 8-bit RGBA sRGB / Grayscale linear | Alpha cutout + RGB edge dilation (`Clamp`) | `Staging/Textures/Foliage/T_Leaf_Deciduous_{D,N,ORM}.png` |
| `Environment/Foliage/T_Leaf_Pine_D.png` + `_H.png` | `2048×2048` 8-bit RGBA sRGB / Grayscale linear | Alpha cutout + RGB edge dilation (`Clamp`) | `Staging/Textures/Foliage/T_Leaf_Pine_{D,N,ORM}.png` |
| `Environment/Foliage/T_Bamboo_CulmLeaf_D.png` + `_H.png` | `2048×2048` 8-bit RGBA sRGB / Grayscale linear | Culm strip opaque + leaf cutout dilated (`Clamp`) | `Staging/Textures/Foliage/T_Bamboo_CulmLeaf_{D,N,ORM}.png` |
| `Environment/Foliage/T_Groundcover_Atlas_D.png` + `_H.png` | `2048×2048` 8-bit RGBA sRGB / Grayscale linear | Alpha cutout + RGB edge dilation (`Clamp`) | `Staging/Textures/Foliage/T_Groundcover_Atlas_{D,N,ORM}.png` |
| `VFX/T_VFX_AutumnLeaf_D.png` | `512×512` 8-bit RGBA sRGB | 2×2 alpha cutout + RGB dilation (`Clamp`) | `Staging/Textures/VFX/T_VFX_AutumnLeaf_D.png` |
| `VFX/T_VFX_MistWisp_D.png` | `512×512` 8-bit RGBA sRGB | Soft vapor alpha fade, strict `alpha == 0` outer border | `Staging/Textures/VFX/T_VFX_MistWisp_D.png` |

### 2.2 UI Production Textures & Static Fonts (`ART-011`–`ART-015`)

All 36 UI PNGs under `ArtSource/Concepts_2D/UI/{Title,HUD,Panels,States}/` match their contracted `Staging/UI/{Title,HUD,Panels,States}/` filenames, exact pixel dimensions, 8-bit RGBA sRGB encoding, and transparent backgrounds 1-to-1 so `ARCH-005` can validate and stage them directly:

- **`UI/Title/` (3 PNGs):** `T_UI_TitleWordmark.png` (`1024×256`), `T_UI_TitlePanel.png` (`512×512`), `T_UI_PrimaryBtnFrame.png` (`512×128`).
- **`UI/HUD/` (16 PNGs):** `T_UI_HudBarFrame.png` (`1024×128`), `T_UI_SunMoonDialBg.png` (`256×256`), `T_UI_SunMoonDialNeedle.png` (`256×256`), `T_UI_Icon_Season_{Spring,Summer,Autumn,Winter}.png` (`128×128`), `T_UI_Icon_Weather_{Clear,Mist,Rain,Snow}.png` (`128×128`), `T_UI_Icon_Clock_{Pause,Normal,Fast,Fastest}.png` (`128×128`), `T_UI_Icon_Menu.png` (`128×128`).
- **`UI/Panels/` (7 PNGs):** `T_UI_CompassBase.png` (`256×256`), `T_UI_CompassNeedle.png` (`256×256`), `T_UI_ModalFrame.png` (`512×512`), `T_UI_DividerLine.png` (`512×32`), `T_UI_KeycapBadge.png` (`128×128`), `T_UI_Cursor_Default.png` (`64×64`), `T_UI_Cursor_CameraDrag.png` (`64×64`).
- **`UI/States/` (10 PNGs):** `T_UI_State_{Idle,Hover,Pressed,Selected,Disabled}.png` (`256×128`), `T_UI_Checkbox_{Off,On}.png` (`64×64`), `T_UI_DropdownArrow.png` (`64×64`), `T_UI_SliderTrack.png` (`256×32`), `T_UI_SliderThumb.png` (`64×64`).
- **`UI/Fonts/` (4 files):** `MurimDisplay.ttf` + `MurimDisplay-LICENSE.txt`, `MurimBody.ttf` + `MurimBody-LICENSE.txt` — both verified static (`fvar` absent) with 100% coverage of `U+0020–U+007E`, `·` (`U+00B7`), `—` (`U+2014`), and `×` (`U+00D7`).

---

## 3. Technical UV Atlas & UI Geometry Reference (For `ARCH-004`, `ARCH-006`, `ARCH-007`)

> Coordinates use standard top-left image UV origin `(U = 0..1 left→right, V = 0..1 top→bottom)`; in Blender UV0 (`V_blender = 1.0 - V_image`).

### 3.1 Foliage & VFX Atlas Regions

| Texture | Sub-Region | Image UV Bounds `[U0, U1] × [V0, V1]` | Intended Consumer (`ARCH-004` / `ARCH-006`) |
|---|---|---|---|
| `T_Leaf_Deciduous_D.png` | Broad-leaf Sprig 1 (spreading) | `[0.00, 0.50] × [0.00, 0.50]` | `SM_Tree_Deciduous_01–03` green canopy cards |
| `T_Leaf_Deciduous_D.png` | Broad-leaf Sprig 2 (arched) | `[0.50, 1.00] × [0.00, 0.50]` | `SM_Tree_Deciduous_01–03` green canopy cards |
| `T_Leaf_Deciduous_D.png` | Broad-leaf Sprig 3 (crown cluster) | `[0.00, 0.50] × [0.50, 1.00]` | `SM_Tree_Deciduous_01–03` green canopy cards |
| `T_Leaf_Deciduous_D.png` | **Spring Peach Blossom Cluster** | `[0.50, 1.00] × [0.50, 1.00]` | `SM_Tree_Deciduous_03` (`CPD[1] = 1.0`) Spring blossom cards / shader blend via `SpringBlossomWeight` |
| `T_Leaf_Pine_D.png` | Pine Boughs 1–4 (2×2 grid) | `[0.00, 0.50]` / `[0.50, 1.00]` × `[0.00, 0.50]` / `[0.50, 1.00]` | `SM_Tree_Pine_01` & `SM_Tree_Pine_02` layered horizontal & windswept ridge boughs |
| `T_Bamboo_CulmLeaf_D.png` | Vertical Bamboo Culm Wrap | `[0.00, 0.25] × [0.00, 1.00]` | `SM_Bamboo_Grove_01` & `02` cylindrical stalks (`WindWeights.B = 0`, flat diffuse jade culm with horizontal node rings) |
| `T_Bamboo_CulmLeaf_D.png` | Bamboo Leaf Spray 1 (top) | `[0.25, 1.00] × [0.00, 0.34]` | `SM_Bamboo_Grove_01` & `02` upper arching leaf cards (`WindWeights.B = 1`) |
| `T_Bamboo_CulmLeaf_D.png` | Bamboo Leaf Spray 2 (mid) | `[0.25, 1.00] × [0.34, 0.67]` | `SM_Bamboo_Grove_01` & `02` mid-stalk leaf cards (`WindWeights.B = 1`) |
| `T_Bamboo_CulmLeaf_D.png` | Bamboo Leaf Spray 3 (bottom) | `[0.25, 1.00] × [0.67, 1.00]` | `SM_Bamboo_Grove_01` & `02` lower/arching leaf cards (`WindWeights.B = 1`) |
| `T_Groundcover_Atlas_D.png` | Riverside Reeds & Seed Plumes | `[0.00, 0.50] × [0.00, 0.50]` | `SM_Groundcover_Reed_01` crossed cards |
| `T_Groundcover_Atlas_D.png` | Sunlit Meadow Grass & Clover | `[0.00, 0.50] × [0.50, 1.00]` | `SM_Groundcover_Grass_01` crossed cards |
| `T_Groundcover_Atlas_D.png` | Mountain Woody Understory Shrub | `[0.50, 1.00] × [0.00, 0.50]` | `SM_Groundcover_Shrub_01` upper shrub fronds |
| `T_Groundcover_Atlas_D.png` | Mountain Woodland Fern & Shrub | `[0.50, 1.00] × [0.50, 1.00]` | `SM_Groundcover_Shrub_01` lower understory fronds |
| `T_VFX_AutumnLeaf_D.png` | 4 Fallen Autumn Leaves (2×2 sub-UV) | `SubImage 2×2` (`TL` maple, `TR` oak, `BL` elm, `BR` golden leaf) | `NS_AutumnLeaves` Niagara SubUV random frame selection |

### 3.2 UI 9-Slice Margins, Pivot Centers & Cursor Hotspots (`ARCH-007`)

- **9-Slice Slate Box Brush Margins:**
  - `T_UI_TitlePanel.png` (`512×512`) & `T_UI_ModalFrame.png` (`512×512`): `Margin(0.125)` (`64 px` corner safe zone encloses outer shadow + double hairline + `回` corner fretwork).
  - `T_UI_PrimaryBtnFrame.png` (`512×128`): `Margin(0.08, 0.28, 0.08, 0.28)`.
  - `T_UI_HudBarFrame.png` (`1024×128`): `Margin(0.04, 0.28, 0.04, 0.28)`.
  - `T_UI_State_{Idle,Hover,Pressed,Selected,Disabled}.png` (`256×128`): `Margin(0.14, 0.26, 0.14, 0.26)`.
  - `T_UI_KeycapBadge.png` (`128×128`): `Margin(0.10)` (re-authored in `REM4-DES` with strictly symmetric `2 px` outer transparent gutter, `7 px` rounded corners, and `2 px` bronze-gold outer hairline for un-squished `228×32 px` Slate 9-slice rendering).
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

## 4. Revision Log (`ARCH-010` — `DEC-045` Art Review v1 Remediation)

All five remediated 2D source PNGs remain 100% **Project Original** (`ART-RULE-003`), matching exact contracted resolutions, 8-bit RGBA sRGB encoding, and existing UV/9-slice/pivot contracts for downstream `ARCH-012`–`ARCH-014` consumption:

- **`ART-004` (`AR-P0-01`, `AR-P0-02`) — `ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Pine_D.png` (`2048×2048` 8-bit RGBA):** Re-authored 2×2 Chinese ridge pine bough clusters in rich warm mountain evergreen (`#1E3A24`–`#3B5E34`, eliminating cool-teal/blue shadows and transparent-pixel blue bleed via nearest-neighbor warm-green RGB edge dilation) and raised opaque (`alpha > 128`) needle-bough silhouette fill to `57.26%–60.64%` across all four quadrants (`TL 59.62%`, `TR 57.26%`, `BL 59.05%`, `BR 60.64%`; clean `24 px` transparent quadrant gutters preserving `PINE_BOUGH_UVS`).
- **`ART-005` (`AR-P0-01`, `AR-P0-02`) — `ArtSource/Concepts_2D/Environment/Foliage/T_Bamboo_CulmLeaf_D.png` (`2048×2048` 8-bit RGBA):** Re-authored left vertical culm strip (`U ∈ [0.00, 0.25]`, 100% opaque, seamless horizontal/vertical wrap) in warm sunlit jade bamboo green with six crisp segmented buff-ivory nodal rings, and replaced wispy steel-teal leaf sprays (`U ∈ [0.25, 1.00]`) with three dense, sunlit jade (`#2C5A2E`–`#638F46`, zero blue/teal cast, nearest-neighbor jade RGB edge dilation) arching lance-leaf plumes (`Spray 1: 53.00%` / `57.86%` inner UV; `Spray 2: 57.74%` / `63.15%` inner UV; `Spray 3: 55.75%` / `60.98%` inner UV) keeping exact `build_bamboo_groves.py` UV layout compatibility.
- **`ART-014` (`AR-P1-03`) — `ArtSource/Concepts_2D/UI/States/T_UI_State_Selected.png` (`256×128` 8-bit RGBA):** Trimmed outer cinnabar border stroke (`4.0 px → 2.4 px`), total border band (`10.0 px → 5.8 px`, `-42%`), inner cinnabar corner wedges (`21.0 px → 12.5 px` leg, `-40.5%`), and side gold notches (`8.0 px → 3.5 px`) while preserving outer bounds (`x ∈ [6, 249]`, `y ∈ [6, 121]`), `Margin(0.14, 0.26, 0.14, 0.26)`, and distinct non-color Selected silhouette for clean breathing room on compact HUD pills and tab headers.
- **`ART-013` (`AR-P2-02`) — `ArtSource/Concepts_2D/UI/Panels/T_UI_ModalFrame.png` (`512×512` 8-bit RGBA):** Eliminated faint horizontal opacity/color banding across the interior by making `#1E1C1A` (`RGB 30, 28, 26`, `A = 248`) strictly uniform (`std = 0.0`) across the entire `[64:448, 64:448]` 9-slice center stretch zone and border gaps while preserving the outer drop shadow, antique bronze-gold double hairlines, and `回` corner fretwork.
- **`ART-013` (`AR-P2-03`) — `ArtSource/Concepts_2D/UI/Panels/T_UI_CompassNeedle.png` (`256×256` 8-bit RGBA):** Brightened and enlarged the cinnabar North spearhead (`#ED533E`–`#FF7860` / `#C93A2A`–`#E85944`, ~22% wider base) with a crisp subtle warm-ivory (`#FBF6EE`) edge highlight and clear serif `N` marker centered on exact pivot `(128, 128)` for instant legibility at 720p and Night.

---

## 5. Revision Log (`REM2-DES` — Wave 2A Visual Review Pass 1 Remediation, `DEC-045`)

Both remediated 2D UI source PNGs remain 100% **Project Original** (`ART-RULE-003`), matching exact contracted resolutions, 8-bit RGBA sRGB encoding, transparent outer margins, and existing Slate 9-slice/brush contracts for downstream Wave 2B Technical Artist restaging and UE5 re-import:

- **`ART-011` / `ART-013` (`VR-P1-01`) — `ArtSource/Concepts_2D/UI/Panels/T_UI_DividerLine.png` (`512×32` 8-bit RGBA):** Re-authored full-width ornamental horizontal antique bronze-gold rules (`#D9BC82` / `#CCAF75`, `alpha = 255` across the middle 80% `x ∈ [51, 229]` & `x ∈ [282, 460]`, spanning `x ∈ [12, 499]` = `488 px` wide, tapering cleanly to brush-rule tips with exact left/right symmetry) plus stepped bronze-gold collar finials and flanking gold lozenges framing the central cinnabar lacquer (`#C23B2B`) seal diamond, resolving the collapsed ~24 px diamond defect across 720p and 1080p headers.
- **`ART-014` (`VR-P1-02`) — `ArtSource/Concepts_2D/UI/States/T_UI_State_Hover.png` (`256×128` 8-bit RGBA):** Trimmed inward corner fretwork clasp incursion by `42.3%` (`26 px → 15 px` from outer edge `x = 6, y = 6`; corner clasps bounded inside `x ∈ [6, 20], y ∈ [6, 20]` with `0` ornament pixels in the `x >= 16, y >= 13` text safe interior) and tightened mid-side border width (`9 px → 6 px`, `x ∈ [6, 11]`) while preserving exact outer bounds (`x ∈ [6, 249], y ∈ [6, 121]`), strictly uniform `#2C2824` (`RGB 44, 40, 36`, `A = 242`, `std = 0.0`) interior fill, `Margin(0.14, 0.26, 0.14, 0.26)` compatibility, and unmistakable non-color corner-clasp Hover differentiation vs `Idle`/`Pressed`/`Selected`/`Disabled`.

---

## 6. Revision Log (`REM4-DES` — Wave 4A Option A Visual Review Pass 3 Remediation, `DEC-045`)

The remediated 2D UI source PNG remains 100% **Project Original** (`ART-RULE-003`), matching its contracted `128×128` 8-bit RGBA sRGB encoding and transparent outer margin for downstream Wave 4B Technical Artist restaging/UE5 re-import and Implementer `Margin(0.10)` keycap badge sizing:

- **`ART-013` (`VR-P1-03`, Option A) — `ArtSource/Concepts_2D/UI/Panels/T_UI_KeycapBadge.png` (`128×128` 8-bit RGBA):** Re-authored from scratch to eliminate the asymmetric `15 px` bottom drop-shadow/transparent overhang (`y = 113..127`) and deeply inset double hairlines (`y = 14`, `y = 106`) that caused Slate 9-slice vertical squishing at `32 px` height. The updated badge features a strictly symmetric `2 px` transparent outer gutter on all four sides (`x ∈ [2, 125]`, `y ∈ [2, 125]`; `0` horizontal/vertical symmetry diff), crisp `7 px` rounded corners fully contained inside the `12.8 px` `Margin(0.10)` corner region, a crisp `2 px` antique bronze-gold outer hairline (`#BC9C64` / `#B3935E`) with a subtle `0.75 px` recessed dark-bronze inner transition (`#322C23`), and a strictly uniform `#24211E` (`RGB 36, 33, 30`, `A = 245`, per-channel `std = 0.0` across `[13:115, 13:115]`) dark lacquer-ink interior spanning `118×118 px` (`90.62%` of the badge frame) — yielding `28 px` outer-gold height and `24 px` clean inner height when 9-sliced at `228×32 px` with `Margin(0.10)` for unobstructed `14 pt` warm ivory `Controls Reference` labels.
