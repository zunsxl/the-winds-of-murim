# Project Profile

Single technical source of truth for *The Winds of Murim* across all agent profiles (`agents/*.md`, `.pi/profiles/*.json`, and workspace `.agents/agents/*/agent.md`). Override machine-local binary install paths in `.env.local` (never commit `.env.local`).

---

## 1. Engine, Language & Environment

| Setting | Value |
| :--- | :--- |
| **Game Engine** | Unreal Engine 5.8 (update path if pinned to another 5.x release) |
| **Primary Languages** | C++20 (Core & Runtime), Python 3.11+ (UE5 Editor API, Blender `bpy`, Terrain/Linting scripts) |
| **Required UE5 Plugins** | `PythonScriptPlugin`, `EditorScriptingUtilities`, `PCG` (Procedural Content Generation), `WorldPartition`, `AutomationDriver` / `FunctionalTestingEditor` |
| **Dev OS & Shell** | WSL2 (Linux single Git source of truth, Bash) + non-Git Windows 11 NTFS warm build cache (`TWOM_WIN_MIRROR_DIR` + `TWOM_UE_DDC_DIR`) synced via `tools/orchestrator/sync_win_mirror.sh` |
| **Agent CLI & Parallelism** | `pi.dev` (`pi-profile` + `pi-antigravity` / `agy acp`) using `tools/orchestrator/` DAG streaming and isolated Git worktrees (`vX.Y.Z-impl-ARCH-NNN`) |
| **Version Control & LFS** | Git + Git LFS tracking `*.uasset`, `*.umap`, `*.fbx`, `*.glb`, `*.blend`, `*.terrain`, `*.png`, `*.exr`, `*.tga`, `*.wav` |
| **Project Version Files** | `VERSION` (root semver string) and `Config/DefaultGame.ini` (`ProjectVersion=`) |

### Local Tool Paths (Override via `.env.local` — never commit `.env.local`)
- `UE_ROOT`: `C:\Program Files\Epic Games\UE_5.8` (or `/mnt/c/Program Files/Epic Games/UE_5.8` from WSL2)
- `UE_EDITOR_CMD`: `%UE_ROOT%\Engine\Binaries\Win64\UnrealEditor-Cmd.exe`
- `UE_UAT`: `%UE_ROOT%\Engine\Build\BatchFiles\RunUAT.bat`
- `UE_PLAYTEST_CONFIG`: `Development` (pinned for Epic Launcher binary UE 5.8 builds that omit `Test`)
- `TWOM_WIN_MIRROR_DIR`: Non-Git Windows NTFS warm build mirror (e.g., `C:/twom-build/mirror` or `C:/Users/<user>/twom-build/mirror`) so UE5 builds/cooks run on native NTFS while WSL2 remains the single Git source of truth
- `TWOM_UE_DDC_DIR`: Shared persistent UE5 Local DerivedDataCache on Windows NTFS (e.g., `C:/twom-build/DDC` or `C:/Users/<user>/twom-build/DDC`)
- `TWOM_USE_WIN_MIRROR`: `1` to enable incremental WSL2 -> Windows NTFS mirror sync in `tools/verify-all.sh`
- `BLENDER_BIN`: `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`
- `GAEA_SWARM`: `C:\Program Files\QuadSpinner\Gaea 2\Gaea.Swarm.exe`
- `PYTHON_VENV`: `.venv/bin/python` on WSL2/Linux (or `.venv\Scripts\python.exe` on Windows) for terrain, PBR packing, linting, and quality gates

### Build Targets & Dev Hooks
- **`DevelopmentEditor`:** Local builds and headless Python asset-import commandlets.
- **`Test` (or `Development` on Epic Launcher binary UE 5.8 builds):** Packaged build used exclusively by automated `PT-N` playtests. Enables dev automation hooks (seed forcing, camera placement, time/weather overrides, telemetry dumps, input injection). Epic Launcher binary distributions omit `Test`; when `RunUAT -targetconfig=Test` is unsupported, use `Development` while still compiling out all dev hooks from `Shipping`.
- **`Shipping`:** Production build. All dev controls, cheats, automation consoles, and verbose debug logs **must** compile out via `#if !UE_BUILD_SHIPPING`.

---

## 2. Repository & Module Layout

```text
<REPO_ROOT>/
├── TheWindsOfMurim.uproject
├── VERSION
├── Config/                      # DefaultEngine.ini, DefaultGame.ini, DefaultInput.ini, DefaultScalability.ini
├── Source/
│   ├── MurimCore/               # Pure headless C++ rules & simulation (Core module ONLY; NO CoreUObject/Engine/UMG/Slate/Audio/UnrealEd)
│   ├── MurimGame/               # UE5 Actors, Components, Subsystems, Input, UI, Test-build dev hooks
│   └── MurimEditor/             # Editor-only C++ utilities (stripped from Test & Shipping builds)
├── ArtSource/                   # Raw 2D/3D source assets & templates (never packaged directly)
│   ├── ART_README.md            # Asset inventory & license manifest
│   ├── Concepts_2D/             # 2D textures, trim sheets, foliage cards, UI/icons, fonts
│   ├── Characters/              # Approved original / licensed clean base humanoid rigs, garments, hair & mocap sources
│   ├── Terrain/                 # Parameterized Gaea .terrain templates + vars JSON / Python terrain specs
│   └── Raw3D/                   # Unprocessed Image-to-3D environment/prop outputs prior to Blender cleanup
├── Staging/                     # Deterministic pre-import outputs (.fbx, packed _ORM/_MSK, 16-bit _H16)
│   └── Characters/              # Staged skeletal character FBXs (SK_*), animations (AS_*), and character maps
├── Content/                     # Imported UE5 assets (strictly generated/imported via headless pipelines)
│   ├── Core/                    # Master Materials (M_), Material Functions (MF_), Parameter Collections
│   ├── Data/                    # Versioned JSON/CSV tunables (schemaVersion integer required; legacy <= 64 KiB cap applies to single-file config schemas, partitioned/expanded tables permitted for open-world city & interior datasets per DEC-095)
│   ├── Environment/             # Landscapes, Biomes, Modular Kits, Seamless Interiors, Furnishings, Foliage, PCG Graphs
│   ├── Entities/                # Characters (SK_*, SKEL_*, PHAT_*, AS_*, AM_*, BS_*, ABP_*), Props, Interactables
│   ├── VFX/                     # Niagara Systems (NS_)
│   ├── UI/                      # Widgets, Icons, Fonts
│   └── Maps/                    # Persistent levels + Data Layers / Sublevels (WorldPartition OFPA tickets must also own Content/__ExternalActors__/Maps/<Level>/ & Content/__ExternalObjects__/Maps/<Level>/)
├── tools/
│   ├── verify-all.sh            # SHA-stamped focused & full verification wrapper
│   ├── orchestrator/            # Watchdog v5.1, Ticket Context Packet slicer, DAG dispatcher & audit CLI
│   ├── terrain/                 # Python 16-bit heightmap & hydraulic/thermal erosion generators
│   ├── dcc/                     # Headless Blender (bpy) world/environment mesh, UV, LOD, UCX, and wind-weight scripts
│   ├── characters/              # Headless Blender (bpy) modular character, weight-transfer, LOD bone-reduction & posed-preview scripts
│   ├── art/                     # PBR normal derivation, _ORM/_MSK channel packer, LINT-ART-* validator
│   └── ue_import/               # Headless UnrealEditor-Cmd Python import, IK Retargeting & Material Instance wiring
├── quality-gates/
│   └── run_gates.py             # Deterministic spec, architecture, security, code, and art gates
├── tests/
│   ├── core/                    # Fast headless Core C++ unit tests (T-CORE-*)
│   ├── engine/                  # UE5 Automation / Functional tests (T-ENG-*)
│   └── playtest/                # Packaged Test-build scripted playtests (PT-*) & baselines/
└── docs/
    ├── project-profile.md       # This file
    ├── decisions.md             # Owner approvals, standing rules, art sourcing rules
    ├── vision.md                # Player-facing game vision
    ├── scope.md                 # Release roadmap
    ├── art-direction.md         # Locked visual bible
    ├── references/vX.Y.Z/       # Designer A/B/C mockups (NEVER shipped)
    └── specs/
        ├── vX.Y.Z.md                # PM product spec, ART-XXX inventory & Designer look lock
        └── vX.Y.Z-technical-spec.md # Software Architect technical, pipeline & execution spec (same vX.Y.Z-spec branch/PR)
```

---

## 3. Asset Naming, Staging & Tooling Conventions

- **Asset Pipeline Flow:** `ArtSource/` (2D Designer source art, raw inputs, terrain specs) → `Staging/` (headless Blender `bpy` `.fbx`, packed `_ORM`, 16-bit `_H16`, validated via `LINT-ART-*` / `art-quality`) → `Content/` (headless `UnrealEditor-Cmd` batch import into `.uasset`/`.umap`).
- **Role Split (`PROC-003`, `DEC-061`, `DEC-064`, `DEC-073`):**
  - **Designer:** `docs/references/` look-dev mockups (including character turnarounds and livery palettes) and 2D production source art (`ArtSource/` UI, icons, trim sheets, cloth patterns, foliage cards, base textures, static fonts + `-LICENSE.txt`), plus co-ownership with Technical Artist of 3D-baked Cycles botanical/trim atlases (`DEC-061`).
  - **Technical Artist:** World/environment headless Blender `bpy` 3D/LOD/UV/`UCX_` collision & Cycles 3D-to-2D baking scripts (`tools/dcc/bake_botanical_atlases.py`), Gaea 2 / Lagrangian-D-infinity terrain solvers, float32 multi-octave `_N`/`_ORM`/transmission channel packing, `LINT-ART-*`, headless UE5 world batch imports, world Substrate Master Materials (`M_`) & shared `MF_MurimWeatherSurface`, live executed `PCGGraph` pipelines, VFX (`NS_`), lighting, and scalability profiles.
  - **Character Artist:** End-to-end 3D characters, rigging, cloth, and animation (`tools/characters/`, `Staging/Characters/`, `Content/Entities/Characters/`): modular `SK_*` meshes built on a shared canonical skeleton (`SKEL_MurimHumanoid`), deformation-safe topology, weight transfer & normalization, skeletal LOD bone reduction, `PHAT_*` physics & robe/cloth dynamics, character shaders (`M_MurimSkin`, `M_MurimCloth`, `M_MurimHair`) + `_MSK` livery/aging masks (consuming `MF_MurimWeatherSurface`), UE5 IK Rig/Retargeter (`IKR_*`, `RTG_*`), animations (`AS_*`, `AM_*`), Blend Spaces (`BS_*`), Animation Blueprints (`ABP_*`), skeletal `LINT-ART-*`, and posed deformation + eye-level close-up (`2–6 m`) and mid/far readability render checkpoints.
- **Unreal Naming Prefixes & Channel Suffixes:**
  - `T_` (textures), `SM_` (static meshes), `SK_` (skeletal meshes), `SKEL_` (canonical skeletons), `PHAT_` (physics assets), `AS_` (animation sequences), `AM_` (animation montages), `BS_` (blend spaces), `ABP_` (Animation Blueprints), `IKR_` (IK Rigs), `RTG_` (IK Retargeters), `M_` (Master Materials), `MI_` (Material Instances), `MF_` (Material Functions), `NS_` (Niagara Systems), `UCX_` / `UBX_` / `UCP_` / `USP_` (UE5 collision hulls bundled in static mesh FBX exports).
  - Texture suffixes: `_D` (albedo/diffuse, sRGB; optional linear height/displacement/transmission alpha where contracted), `_N` (float32 multi-octave tangent-space DirectX `-Y` normal map, `Normalmap` compression, sRGB off), `_ORM` (horizon AO / cavity Roughness / Metallic, `Masks` compression, sRGB off), `_MSK` (character livery/dye/wear/aging channel mask, `Masks` compression, sRGB off), `_T` (optional leaf-lamina subsurface transmission mask), `_H16` (16-bit grayscale heightmap).
- **FBX & Texture Invariants (`DEC-061`, `DEC-062`, `DEC-064`, `DEC-065`, `DEC-073`):**
  - **Static / Environment & Interior FBX (`SM_*`):** Z-up, X-forward, centimeters (`UnitScaleFactor = 1.0`), binary FBX 7.4+, triangulated, per-category material slot caps (`2` slots on botanical trees `Slot 0` Opaque `M_MurimBark` `Wrap` + `Slot 1` Masked `M_MurimFoliage` `Clamp`, `<= 1` on single-surface rocks/props/geometry grass, `<= 6` on modular architectural kits and hero interior furniture pieces), `UV0` inside `[0, 1]` strictly on `Clamp`/cutout atlas slots while `Wrap` slots permit unconfined `UV0` tiling within `128–512 px/m` for macro terrain/roofs and `256–1024 px/m` for third-person eye-level architecture, walk-in interiors, and close-up props (`<= 2.2:1` UV anisotropy; `DEC-093`), optional `UV1` wind-pivot/macro-AO channels when `r.AllowStaticLighting=False`, bottom-center pivot unless contracted otherwise; foliage leaf cards must maintain outward/upward vertex normals (mean `normal.z > 0.15` on leaf cards); power-of-two PNGs for mipmapped World/Effects textures (UI/no-mip sprites may be non-POT), max size `<= 8192`.
  - **Skeletal / Character FBX (`SK_*`, `AS_*`):** Z-up, centimeters (`UnitScaleFactor = 1.0`), binary FBX 7.4+, triangulated (preserving deformation-safe joint edge loops prior to export), canonical humanoid skeleton (`SKEL_MurimHumanoid`) with root bone at `(0, 0, 0)` and zero non-uniform armature/bone scale, standardized facing axis (`-Y` forward UE5 humanoid convention unless explicitly contracted otherwise in the spec), A-pose bind pose, max `<= 4` bone influences per vertex (unless contracted `<= 8`), normalized non-zero weights on every vertex, hero/near-camera `LOD0`–`LOD1` preserving full third-person eye-level face/finger/cloth/hair fidelity (`DEC-093`) with progressive skeletal LOD bone reduction (`LOD2+` dropping finger/face/secondary cloth bones for distant open-world crowds), `PHAT_*` physics/capsule collision (never `UCX_`), and clean `AS_*` animation exports with zero leaf bones (`add_leaf_bones=False`).
- **Intermediate Render Checkpoints (`Tier 2: Production`):** Before merging `ARCH-NNN` tickets that produce 3D meshes, architectural/interior kits, skeletal characters/rigs/animations, Master Materials/VFX, or UI chrome, authors generate non-committed visual preview sheets under gitignored `Saved/Previews/` (`1024×1024` OIDN-denoised Blender Cycles **eye-level `1.6–2.0 m` human-scale + 3/4 + silhouette** contact sheets for architecture, interiors, and props—plus rooftop/elevated angles where relevant; turnaround, close-up eye-level `2–6 m` + mid/far readability, 6-pose deformation stress-test sheets, livery swatches, and animation filmstrips for characters; UE5 `MovieRenderPipeline` + GBuffer `BaseColor`/`WorldNormal`/`Roughness`/`SubsurfaceColor` look-dev swatches; and standalone UI state/tab sheets) and inspect them side-by-side against `docs/references/vX.Y.Z/` Look-Dev boards.

---

## 4. Reference Hardware, Scalability Tiers & Performance Baseline (`PROC-005`, `DEC-094`)

- **Tiered Scalability Matrix (*Phantom Blade Zero* Model, `v0.2.0+`):** Rather than a single fixed mid-range ceiling, the game ships across scalable Windows 11 PC quality tiers (`Low` / `Medium` / `High` / `Epic` / `Cinematic`) scaling Lumen/ray-traced lighting, shadow cascades/VSM, Nanite/HLOD distances, interior clutter density, and crowd counts cleanly:
  - **`Low` (Accessibility Floor):** Runnable on the legacy mid-range desktop PC target at **1920×1080 (1080p) @ 60 FPS** (`p95 <= 16.6 ms`, `<= 1024–1536 MiB` Asset VRAM ceiling).
  - **`Medium` / `High`:** Mid-to-upper-mid desktop PCs at **1080p–1440p @ 60 FPS** with TSR/upscaling.
  - **`Epic` (Automated Visual & Flagship Sign-Off Tier):** High-end / flagship desktop PC (reference dev hardware: RTX 4080 / 5080 16 GB class, modern 8-core CPU, 32 GB RAM, NVMe) at **2560×1440 (1440p) @ 60 FPS** (`p95 <= 16.6 ms`), with expanded VRAM/Nanite/Lumen/World Partition streaming budgets defined per version technical spec.
  - **`Cinematic`:** Flagship ultra/photo-mode headroom (**1440p–4K @ 60 FPS** on RTX 5080-class hardware).
- **Dual-Tier Automated Verification Gate (`v0.2.0+`, `DEC-094`):** Every `v0.2.0+` milestone gates automatically on **both**: (1) **`Epic` 1440p @ 60 FPS** for flagship performance and mandatory cold `Art Reviewer` visual sign-off (`PROC-004`), and (2) **`Low` 1080p @ 60 FPS** as an automated floor regression guard ensuring low-end scalability never silently breaks. *(Legacy `v0.1.6` tests remain on the historical `High` 1080p60 / `1024 MiB` baseline until superseded by `v0.2.0`.)*
- **Single-Player Architecture Boundary (`DEC-095`):** Keep `v0.2.0+` strictly single-player (zero UE5 net-replication/dedicated-server overhead during open-world foundation work). Keep `MurimCore` pure deterministic C++ rules/math (`Core`-only), place UE5 third-person gameplay/movement/combat/AI/World Partition cleanly in `MurimGame`, and keep player-state mutations cleanly decoupled so optional co-op/multiplayer remains architecturally viable in the distant future.
- **Automated Playtest Execution (`PROC-002`):** `PT-N` (`Assert`, `Measure`, `Capture`) tests execute strictly against a packaged `Test` (or `Development`) Win64 build using dev automation hooks (compiled out of `Shipping` via `#if !UE_BUILD_SHIPPING`).
- **Exclusive Hardware Verification:** Headless `core` and `art` checks run concurrently across worktrees; GPU-bound `engine` and `playtest` (`Measure` / `Capture`) suites must serialize one worktree at a time per the spec's Execution Plan.

---

## 5. Verification Suites & Quality Gates

- **Focused & Full Suites:** `bash tools/verify-all.sh --suite <name> [--filter <expr>]`
  - `core`: Fast headless `MurimCore` C++ tests (`T-CORE-*`).
  - `engine`: Unreal Automation / Functional tests (`T-ENG-*`).
  - `art`: Staging lint (`LINT-ART-*`) and asset import validation.
  - `playtest`: Packaged `Test` build `PT-N` (`Assert` / `Measure` / `Capture`).
  - `all`: Full sequential verification across all suites.
- **Deterministic Quality Gates (`quality-gates/run_gates.py`):**
  - Product Spec & Art Inventory: `python quality-gates/run_gates.py product-spec art-inventory --spec docs/specs/vX.Y.Z.md`
  - Technical Spec & Security: `python quality-gates/run_gates.py requirements-architecture security-privacy --spec docs/specs/vX.Y.Z-technical-spec.md`
  - Source/Staging Art: `python quality-gates/run_gates.py art-quality --spec docs/specs/vX.Y.Z-technical-spec.md [--require-imported]`
  - Implementation Diff: `python quality-gates/run_gates.py code-quality correctness-maintainability --base <base-sha> --head <head-sha> --spec docs/specs/vX.Y.Z-technical-spec.md`
