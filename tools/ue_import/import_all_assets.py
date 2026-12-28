#!/usr/bin/env python3
"""Headless UE 5.8 batch importer for all v0.1.4 staged art deliverables (ARCH-005 / PC-02..PC-05 / DEC-064..DEC-066).

Imports all contracted deliverables from Staging/ into exact Part 3 /Game/... paths:
  - Content/Core/ (ART-010: T_Weather_SnowBreakup_ORM, T_Weather_PuddleNoise_ORM, T_Weather_SnowSparkle_N)
  - Content/Environment/Assets/{Ground,Water,Foliage,Rocks,Debris,Aquatic}/
  - Content/VFX/ (ART-008/009/019 textures + T_LUT_MurimShanshui + SM_RidgeCloudBank_01)
  - Content/UI/ (ART-011..ART-015 Song-dynasty xuan-paper UI frames/states & Kaisei Tokumin MurimDisplay.ttf — enabled by default)

DEC-064 / DEC-065 / DEC-066 / ARCH-005 Invariants:
  - Content/UI/ textures (36) and static fonts (MurimDisplay.ttf, MurimBody.ttf) re-imported by default.
  - All 10 terrain masks + T_HomeValley_H16 + Staging/Terrain/T_Water_FlowMap.png imported as required.
  - All 5 Staging/Textures/Ground/T_Ground_*_D.png AND Staging/Textures/Rocks/T_Rock_Mountain_D.png
    imported as 8-bit RGBA preserving linear height/displacement in Alpha (compression_no_alpha=False).
  - Separated T_Bark_Bamboo_{D,N,ORM} (Wrap) and T_Leaf_Bamboo_{D,N,ORM} (Clamp) imported, and retired
    Content/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_* .uassets cleanly deleted.
  - Nanite ON across all 6 ART-007 high-poly karst rock meshes (150k-350k cliffs, 40k-80k boulders/scree)
    and 3 solid ART-017 debris meshes, preserving UCX_ collision hulls.
  - Nanite OFF across SM_Debris_Fern_01, all botanical foliage, opaque 3D geometry grass, water,
    horizon ring, and ridge clouds.
  - All 9 2-slot botanical trees (ART-003..005, ART-016) preserve 2 material slots (Slot 0 = MI_Bark_*
    [M_MurimBark, BLEND_Opaque], Slot 1 = MI_Foliage_* [M_MurimFoliage, BLEND_Masked]), UCP_ collision,
    and deterministic UE5 LOD0..LOD4 (so Slot 0 bark never merges with Slot 1 leaves).
  - Opaque 3D geometry grass tufts (SM_Groundcover_Grass_01, SM_Groundcover_ClearingTurf_01) imported with
    Nanite OFF, NoCollision, bound to M_MurimGrass (BLEND_Opaque), and deterministic UE5 LOD1 (~30%, 28-45 tris).
  - Strict bGenerateLightmapUVs = False enforcement across FBX import options AND all StaticMesh LOD
    build settings so dynamic-lighting custom UV1 (WindPivotAO / macro-AO) is never overwritten.
  - Post-import bounding-box Z-extent verification enforces height_m +/- 10% on every StaticMesh.

Execution (from repo root via .env.local):
  "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
    -ExecutePythonScript="tools/ue_import/import_all_assets.py" \
    -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import gc
import math
import os
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, TypeVar

try:
    import unreal
except ImportError:
    unreal = None  # Allows pure-Python unit testing of slot classification & manifests outside UE5.


REPO_ROOT = Path(__file__).resolve().parents[2]
_GATES_DIR = REPO_ROOT / "quality-gates"
if str(_GATES_DIR) not in sys.path:
    sys.path.insert(0, str(_GATES_DIR))

from gates.art_quality_gate import (  # noqa: E402
    BARK_WRAP_SLOT_RE as _BARK_WRAP_SLOT_RE,
    FOLIAGE_CLAMP_SLOT_RE as _FOLIAGE_CLAMP_SLOT_RE,
    _extract_fbx_uv_layer,
    _parse_fbx_nodes,
)

TMat = TypeVar("TMat")


def classify_material_slot(slot_name: str, slot_index: int, total_slots: int) -> str:
    """Classify a StaticMesh material slot role matching common_fbx.py & DEC-061.

    Returns ``"Foliage"`` (Clamp cutout), ``"Bark"`` (Opaque Wrap), or ``"Single"``.
    """
    clean = str(slot_name or "").strip()
    if _FOLIAGE_CLAMP_SLOT_RE.search(clean):
        return "Foliage"
    if _BARK_WRAP_SLOT_RE.search(clean):
        return "Bark"
    if total_slots == 2:
        return "Bark" if slot_index == 0 else "Foliage"
    return "Single"


def resolve_mesh_material_slots(
    slot_names: Sequence[str],
    single_material: TMat,
    bark_material: Optional[TMat] = None,
    foliage_material: Optional[TMat] = None,
    slot_map: Optional[Dict[str, TMat]] = None,
) -> List[Tuple[int, str, TMat]]:
    """Deterministically resolve material bindings for 1-slot, 2-slot, and multi-slot meshes.

    - Single-slot meshes (<= 1 slot): backward-compatible unified binding on Slot 0.
    - Two-slot botanical meshes (DEC-061): binds ``bark_material`` to Bark/Wrap slot (Slot 0)
      and ``foliage_material`` to Foliage/Clamp slot (Slot 1), honoring explicit slot names even
      if reversed, and falling back cleanly to ``single_material`` when an optional split MI is absent.
    - Multi-slot kits (3..6 slots, v0.2.0-ready): matches case-insensitive ``slot_map`` keys first,
      then falls back to role classification and ``single_material``.
    """
    names = list(slot_names) if slot_names else ["Slot0"]
    total = len(names)
    if total <= 1:
        return [(0, "Single", single_material)]

    norm_map: Dict[str, TMat] = {k.strip().lower(): v for k, v in (slot_map or {}).items()}
    resolved: List[Tuple[int, str, TMat]] = []
    for idx, raw_name in enumerate(names):
        sname = str(raw_name or f"Slot{idx}").strip()
        key = sname.lower()
        if key in norm_map:
            resolved.append((idx, sname, norm_map[key]))
            continue
        role = classify_material_slot(sname, idx, total)
        if role == "Bark":
            mat = bark_material if bark_material is not None else single_material
        elif role == "Foliage":
            mat = foliage_material if foliage_material is not None else single_material
        else:
            mat = single_material
        resolved.append((idx, role, mat))
    return resolved


def get_static_mesh_slot_names(mesh) -> List[str]:
    """Read imported/assigned material slot names from a UStaticMesh.

    Prefers ``imported_material_slot_name`` over ``material_slot_name`` so atomic reimports
    converting legacy 1-slot v0.1.3 meshes into 2-slot v0.1.4 trees never retain stale
    Slot 0 names (e.g. legacy 'M_MurimFoliage') when classifying Bark vs Foliage slots.
    """
    static_mats = []
    try:
        static_mats = list(mesh.get_editor_property("static_materials") or [])
    except Exception:  # noqa: BLE001
        static_mats = []
    if not static_mats:
        return ["Slot0"]

    names: List[str] = []
    for idx, sm_slot in enumerate(static_mats):
        slot_name = ""
        for prop in ("imported_material_slot_name", "material_slot_name"):
            try:
                val = sm_slot.get_editor_property(prop)
                sval = str(val).strip() if val is not None else ""
                if sval and sval.lower() != "none":
                    slot_name = sval
                    break
            except Exception:  # noqa: BLE001
                continue
        names.append(slot_name or f"Slot{idx}")
    return names


def _sync_material_slot_names(mesh) -> None:
    """Keep StaticMaterial.material_slot_name synced to imported_material_slot_name after reimport."""
    try:
        static_mats = list(mesh.get_editor_property("static_materials") or [])
        changed = False
        for sm_slot in static_mats:
            imp = str(sm_slot.get_editor_property("imported_material_slot_name") or "").strip()
            cur = str(sm_slot.get_editor_property("material_slot_name") or "").strip()
            if imp and imp.lower() != "none" and imp != cur:
                sm_slot.set_editor_property("material_slot_name", imp)
                changed = True
        if changed:
            mesh.set_editor_property("static_materials", static_mats)
    except Exception:  # noqa: BLE001
        pass


def assign_materials_to_static_mesh(
    mesh,
    single_material,
    bark_material=None,
    foliage_material=None,
    slot_map: Optional[Dict[str, object]] = None,
) -> List[Tuple[int, str]]:
    """Assign resolved 1-slot or multi-slot materials onto a UStaticMesh."""
    _sync_material_slot_names(mesh)
    slot_names = get_static_mesh_slot_names(mesh)
    assignments = resolve_mesh_material_slots(
        slot_names,
        single_material=single_material,
        bark_material=bark_material,
        foliage_material=foliage_material,
        slot_map=slot_map,
    )
    bound: List[Tuple[int, str]] = []
    for slot_idx, role, mat_obj in assignments:
        if mat_obj is None:
            continue
        mesh.set_material(slot_idx, mat_obj)
        bound.append((slot_idx, role))
    return bound


@dataclass(frozen=True)
class TextureSpec:
    rel_src: str
    dest_pkg: str
    compression: str  # Default | Normalmap | Masks | Grayscale | BC7 | UserInterface2D | EditorIcon
    srgb: bool
    mipmaps: bool
    group: str  # World | Effects | UI | ColorLookupTable
    filt: str  # Bilinear | Trilinear
    address: str  # Wrap | Clamp (X axis, and Y axis when address_y is None)
    address_y: Optional[str] = None
    preserve_alpha_coverage: bool = False
    preserve_alpha_channel: bool = False
    optional: bool = False


RETIRED_CONTENT_ASSETS: Tuple[str, ...] = (
    "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D",
    "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N",
    "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM",
)


@dataclass(frozen=True)
class MeshSpec:
    rel_src: str
    dest_pkg: str
    expected_height_m: float
    nanite: bool = False
    generate_lods: bool = False  # Backward-compat flag; superseded by lod_profile when set
    lod_profile: str = "none"  # "none" | "tree_5lod" (LOD0..LOD4) | "grass_2lod" (LOD0 + ~30% LOD1)
    collision_profile: Optional[str] = None  # "MurimTerrain" or "NoCollision"
    preserve_custom_collision: bool = False
    preserve_split_normals: bool = True
    distance_field_scale: float = 1.0
    max_materials: int = 1  # DEC-061/064: 2 on 2-slot trees (Slot 0 Bark Wrap + Slot 1 Foliage Clamp), 1 on rocks/grass/props
    require_exact_materials: Optional[int] = None
    single_mat_path: Optional[str] = None
    bark_mat_path: Optional[str] = None
    foliage_mat_path: Optional[str] = None


@dataclass(frozen=True)
class FontSpec:
    rel_src: str
    dest_pkg: str
    asset_name: str


def _tex_pbr_triplet(
    src_dir: str,
    stem: str,
    dest_pkg: str,
    address: str = "Wrap",
    group: str = "World",
    preserve_alpha_coverage: bool = False,
    preserve_alpha_channel: bool = False,
) -> List[TextureSpec]:
    return [
        TextureSpec(
            f"{src_dir}/{stem}_D.png",
            dest_pkg,
            "Default",
            True,
            True,
            group,
            "Trilinear",
            address,
            preserve_alpha_coverage=preserve_alpha_coverage,
            preserve_alpha_channel=preserve_alpha_channel,
        ),
        TextureSpec(f"{src_dir}/{stem}_N.png", dest_pkg, "Normalmap", False, True, group, "Trilinear", address),
        TextureSpec(f"{src_dir}/{stem}_ORM.png", dest_pkg, "Masks", False, True, group, "Trilinear", address),
    ]


def _ui_tex(rel_src: str, dest_pkg: str) -> TextureSpec:
    return TextureSpec(
        rel_src=rel_src,
        dest_pkg=dest_pkg,
        compression="BC7",
        srgb=True,
        mipmaps=False,
        group="UI",
        filt="Bilinear",
        address="Clamp",
    )


def _tree_2slot_mesh(
    filename: str,
    expected_height_m: float,
    species: str,
    lod_profile: str = "tree_5lod",
) -> MeshSpec:
    """Build a contracted 2-slot botanical tree MeshSpec (Slot 0 Opaque Bark Wrap + Slot 1 Masked Foliage Clamp)."""
    foliage_mi = f"/Game/Environment/Assets/Foliage/MI_Foliage_{species}"
    bark_mi = f"/Game/Environment/Assets/Foliage/MI_Bark_{species}"
    return MeshSpec(
        f"Staging/Meshes/Foliage/{filename}",
        "/Game/Environment/Assets/Foliage",
        expected_height_m=expected_height_m,
        nanite=False,
        generate_lods=True,
        lod_profile=lod_profile,
        preserve_custom_collision=True,
        max_materials=2,
        require_exact_materials=2,
        single_mat_path=foliage_mi,
        bark_mat_path=bark_mi,
        foliage_mat_path=foliage_mi,
    )


def _terrain_asset_filenames() -> Tuple[str, ...]:
    zones = (
        "Meadow", "Bench", "Rock", "Woodland", "Streambed",
        "ClearingTurf", "Puddle", "Flow", "Cavity", "Talus",
    )
    return ("T_HomeValley_H16.png", *(f"T_HomeValley_Mask_{z}.png" for z in zones))


def _environment_textures() -> List[TextureSpec]:
    textures: List[TextureSpec] = []

    # ART-001: Terrain heightmap & ALL 10 masks (NoMipmaps, Grayscale, Clamp, required)
    for name in _terrain_asset_filenames():
        textures.append(
            TextureSpec(
                rel_src=f"Staging/Terrain/{name}",
                dest_pkg="/Game/Environment/Assets/Ground",
                compression="Grayscale",
                srgb=False,
                mipmaps=False,
                group="World",
                filt="Bilinear",
                address="Clamp",
                optional=False,
            )
        )

    # ART-001: 5 seamless ground PBR sets (RGBA _D preserves Alpha linear height for LB_HEIGHT_BLEND per PA-03)
    for zone in ("Meadow", "Bench", "Rock", "Woodland", "Streambed"):
        textures.extend(
            _tex_pbr_triplet(
                "Staging/Textures/Ground",
                f"T_Ground_{zone}",
                "/Game/Environment/Assets/Ground",
                "Wrap",
                preserve_alpha_channel=True,
            )
        )

    # ART-002: Water textures (including relocated Staging/Terrain/T_Water_FlowMap.png & T_Water_BoulderFoam_D.png)
    textures.extend(
        [
            TextureSpec("Staging/Terrain/T_Water_FlowMap.png", "/Game/Environment/Assets/Water", "Default", False, False, "World", "Bilinear", "Clamp", optional=False),
            TextureSpec("Staging/Textures/Water/T_Water_Flow_N.png", "/Game/Environment/Assets/Water", "Normalmap", False, True, "World", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/Water/T_Water_RippleDetail_N.png", "/Game/Environment/Assets/Water", "Normalmap", False, True, "World", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/Water/T_Water_BankFrost_D.png", "/Game/Environment/Assets/Water", "Default", True, True, "World", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/Water/T_Water_BankFrost_ORM.png", "/Game/Environment/Assets/Water", "Masks", False, True, "World", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/Water/T_Water_BoulderFoam_D.png", "/Game/Environment/Assets/Water", "Default", True, True, "World", "Trilinear", "Wrap"),
        ]
    )

    # ART-003..006 & ART-016: Foliage & Weeping Willow textures (separated T_Bark_Bamboo Wrap + T_Leaf_Bamboo Clamp per DEC-064)
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Bark_Deciduous", "/Game/Environment/Assets/Foliage", "Wrap"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Leaf_Deciduous", "/Game/Environment/Assets/Foliage", "Clamp", preserve_alpha_coverage=True))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Bark_Pine", "/Game/Environment/Assets/Foliage", "Wrap"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Leaf_Pine", "/Game/Environment/Assets/Foliage", "Clamp", preserve_alpha_coverage=True))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Bark_Bamboo", "/Game/Environment/Assets/Foliage", "Wrap"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Leaf_Bamboo", "/Game/Environment/Assets/Foliage", "Clamp", preserve_alpha_coverage=True))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Groundcover_Atlas", "/Game/Environment/Assets/Foliage", "Clamp", preserve_alpha_coverage=True))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Wildflower_Atlas", "/Game/Environment/Assets/Foliage", "Clamp", preserve_alpha_coverage=True))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Bark_Willow", "/Game/Environment/Assets/Foliage", "Wrap"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Leaf_Willow", "/Game/Environment/Assets/Foliage", "Clamp", preserve_alpha_coverage=True))

    # ART-007: Rocks textures (RGBA _D preserves Alpha linear Nanite displacement height per PC-02 / DEC-065)
    textures.extend(
        _tex_pbr_triplet(
            "Staging/Textures/Rocks",
            "T_Rock_Mountain",
            "/Game/Environment/Assets/Rocks",
            "Wrap",
            preserve_alpha_channel=True,
        )
    )

    # ART-017: Woodland Debris & Cobbles textures
    textures.extend(_tex_pbr_triplet("Staging/Textures/Debris", "T_Woodland_Debris", "/Game/Environment/Assets/Debris", "Clamp", preserve_alpha_coverage=True))

    # ART-018: Calm-Pool Aquatic Flora textures
    textures.extend(_tex_pbr_triplet("Staging/Textures/Aquatic", "T_Aquatic_Flora", "/Game/Environment/Assets/Aquatic", "Clamp", preserve_alpha_coverage=True))

    return textures


def _vfx_textures() -> List[TextureSpec]:
    textures: List[TextureSpec] = []
    # ART-008: Sky cloud noise, ridge-cloud ribbon (X Wrap / Y Clamp), and ColorLookupTable LUT (required)
    textures.extend(
        [
            TextureSpec("Staging/Textures/VFX/T_Sky_CloudNoise.png", "/Game/VFX", "Masks", False, True, "Effects", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/VFX/T_VFX_RidgeCloud_D.png", "/Game/VFX", "Default", True, True, "Effects", "Trilinear", "Wrap", address_y="Clamp"),
            TextureSpec("Staging/Textures/VFX/T_LUT_MurimShanshui.png", "/Game/VFX", "EditorIcon", False, False, "ColorLookupTable", "Bilinear", "Clamp", optional=False),
        ]
    )

    # ART-009 & ART-019: Weather & Ambient Living-World VFX sprites (all required)
    for fname in (
        "T_VFX_RainStreak_D.png",
        "T_VFX_Snowflake_D.png",
        "T_VFX_AutumnLeaf_D.png",
        "T_VFX_MistWisp_D.png",
        "T_VFX_BlossomPetal_D.png",
        "T_VFX_SunlitMote_D.png",
        "T_VFX_FireflyGlow_D.png",
        "T_VFX_WindStreak_D.png",
    ):
        textures.append(
            TextureSpec(f"Staging/Textures/VFX/{fname}", "/Game/VFX", "Default", True, True, "Effects", "Bilinear", "Clamp", optional=False)
        )
    textures.append(
        TextureSpec("Staging/Textures/VFX/T_VFX_WaterRipple_N.png", "/Game/VFX", "Normalmap", False, True, "Effects", "Bilinear", "Clamp", optional=False)
    )

    # ART-010: Shared dynamic weather surface maps imported directly into /Game/Core
    textures.extend(
        [
            TextureSpec("Staging/Textures/VFX/T_Weather_SnowBreakup_ORM.png", "/Game/Core", "Masks", False, True, "World", "Trilinear", "Wrap", optional=False),
            TextureSpec("Staging/Textures/VFX/T_Weather_PuddleNoise_ORM.png", "/Game/Core", "Masks", False, True, "World", "Trilinear", "Wrap", optional=False),
            TextureSpec("Staging/Textures/VFX/T_Weather_SnowSparkle_N.png", "/Game/Core", "Normalmap", False, True, "World", "Trilinear", "Wrap", optional=False),
        ]
    )

    return textures


def _ui_textures() -> List[TextureSpec]:
    textures: List[TextureSpec] = []
    # ART-011: UI Title (3)
    for fname in ("T_UI_TitleWordmark.png", "T_UI_TitlePanel.png", "T_UI_PrimaryBtnFrame.png"):
        textures.append(_ui_tex(f"Staging/UI/Title/{fname}", "/Game/UI/Textures/Title"))

    # ART-012: UI HUD (16)
    for fname in (
        "T_UI_HudBarFrame.png",
        "T_UI_SunMoonDialBg.png",
        "T_UI_SunMoonDialNeedle.png",
        "T_UI_Icon_Season_Spring.png",
        "T_UI_Icon_Season_Summer.png",
        "T_UI_Icon_Season_Autumn.png",
        "T_UI_Icon_Season_Winter.png",
        "T_UI_Icon_Weather_Clear.png",
        "T_UI_Icon_Weather_Mist.png",
        "T_UI_Icon_Weather_Rain.png",
        "T_UI_Icon_Weather_Snow.png",
        "T_UI_Icon_Clock_Pause.png",
        "T_UI_Icon_Clock_Normal.png",
        "T_UI_Icon_Clock_Fast.png",
        "T_UI_Icon_Clock_Fastest.png",
        "T_UI_Icon_Menu.png",
    ):
        textures.append(_ui_tex(f"Staging/UI/HUD/{fname}", "/Game/UI/Textures/HUD"))

    # ART-013: UI Panels & Cursor (7)
    for fname in (
        "T_UI_CompassBase.png",
        "T_UI_CompassNeedle.png",
        "T_UI_ModalFrame.png",
        "T_UI_DividerLine.png",
        "T_UI_KeycapBadge.png",
        "T_UI_Cursor_Default.png",
        "T_UI_Cursor_CameraDrag.png",
    ):
        textures.append(_ui_tex(f"Staging/UI/Panels/{fname}", "/Game/UI/Textures/Panels"))

    # ART-014: UI States (10)
    for fname in (
        "T_UI_State_Idle.png",
        "T_UI_State_Hover.png",
        "T_UI_State_Pressed.png",
        "T_UI_State_Selected.png",
        "T_UI_State_Disabled.png",
        "T_UI_Checkbox_Off.png",
        "T_UI_Checkbox_On.png",
        "T_UI_DropdownArrow.png",
        "T_UI_SliderTrack.png",
        "T_UI_SliderThumb.png",
    ):
        textures.append(_ui_tex(f"Staging/UI/States/{fname}", "/Game/UI/Textures/States"))

    return textures


def _landscape_meshes() -> List[MeshSpec]:
    return [
        # ART-001 Horizon Ridge (single 3-tier mesh, Nanite OFF, 760 m per v0.1.4 spec)
        MeshSpec(
            "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx",
            "/Game/Environment/Assets/Ground",
            expected_height_m=760.0,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Ground/MI_HorizonRidge",
        ),
        # ART-008 Drifting Distant Ridge Cloud-Bank (Nanite OFF)
        MeshSpec(
            "Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx",
            "/Game/VFX",
            expected_height_m=85.0,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/VFX/MI_RidgeCloud",
        ),
        # ART-002 Water (ignores MurimTerrain; distance_field_scale=0.0 so DistanceToNearestSurface never self-hits water!)
        # v0.1.5 ARCH-003/004: uncropped full-span [-1260, +585] m SM_StreamRibbon_01 (Height: 140.0 m +-10%)
        MeshSpec(
            "Staging/Meshes/Water/SM_StreamRibbon_01.fbx",
            "/Game/Environment/Assets/Water",
            expected_height_m=140.0,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Water/MI_Water_Stream",
        ),
        MeshSpec(
            "Staging/Meshes/Water/SM_NaturalPool_01.fbx",
            "/Game/Environment/Assets/Water",
            expected_height_m=2.0,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Water/MI_Water_Pool",
        ),
    ]


def _foliage_meshes() -> List[MeshSpec]:
    return [
        # ART-003..005 & ART-016: 2-slot Botanical Trees (Slot 0 MI_Bark_* Wrap + Slot 1 MI_Foliage_* Clamp, LOD0..LOD4, UCP_)
        _tree_2slot_mesh("SM_Tree_Deciduous_01.fbx", 14.5, "Deciduous"),
        _tree_2slot_mesh("SM_Tree_Deciduous_02.fbx", 12.0, "Deciduous"),
        _tree_2slot_mesh("SM_Tree_Deciduous_03.fbx", 10.5, "Deciduous"),
        _tree_2slot_mesh("SM_Tree_Pine_01.fbx", 16.5, "Pine"),
        _tree_2slot_mesh("SM_Tree_Pine_02.fbx", 13.0, "Pine"),
        _tree_2slot_mesh("SM_Bamboo_Grove_01.fbx", 13.5, "Bamboo"),
        _tree_2slot_mesh("SM_Bamboo_Grove_02.fbx", 11.0, "Bamboo"),
        # Willows use high-retention willow_5lod so fine bare Winter twigs never collapse to stakes at mid-distance (AR-P0-03)
        _tree_2slot_mesh("SM_Tree_Willow_01.fbx", 12.5, "Willow", lod_profile="willow_5lod"),
        _tree_2slot_mesh("SM_Tree_Willow_02.fbx", 10.0, "Willow", lod_profile="willow_5lod"),
        # ART-006 Groundcover (opaque 3D geometry grass tufts with LOD0 + ~30% LOD1 [28-45 tris], bound to M_MurimGrass)
        MeshSpec(
            "Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx",
            "/Game/Environment/Assets/Foliage",
            expected_height_m=0.65,
            nanite=False,
            generate_lods=True,
            lod_profile="grass_2lod",
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Foliage/MI_Foliage_GrassTall",
        ),
        MeshSpec(
            "Staging/Meshes/Foliage/SM_Groundcover_ClearingTurf_01.fbx",
            "/Game/Environment/Assets/Foliage",
            expected_height_m=0.24,
            nanite=False,
            generate_lods=True,
            lod_profile="grass_2lod",
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Foliage/MI_Foliage_ClearingTurf",
        ),
        MeshSpec(
            "Staging/Meshes/Foliage/SM_Groundcover_Wildflower_01.fbx",
            "/Game/Environment/Assets/Foliage",
            expected_height_m=0.48,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Foliage/MI_Foliage_Wildflower",
        ),
        MeshSpec(
            "Staging/Meshes/Foliage/SM_Groundcover_Reed_01.fbx",
            "/Game/Environment/Assets/Foliage",
            expected_height_m=1.50,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Foliage/MI_Foliage_Reed",
        ),
        MeshSpec(
            "Staging/Meshes/Foliage/SM_Groundcover_Shrub_01.fbx",
            "/Game/Environment/Assets/Foliage",
            expected_height_m=1.20,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover",
        ),
    ]


def _rock_meshes() -> List[MeshSpec]:
    # ART-007: Nanite ON, preserve UCX_ and MDF=1.0 for boulder foam collars.
    variants = (
        ("Cliff_01", 20.0),
        ("Cliff_02", 14.0),
        ("Boulder_01", 3.2),
        ("Boulder_02", 1.9),
        ("Scree_01", 3.5),
        ("Scree_02", 2.2),
    )
    return [
        MeshSpec(
            f"Staging/Meshes/Rocks/SM_Rock_{variant}.fbx",
            "/Game/Environment/Assets/Rocks",
            expected_height_m=height,
            nanite=True,
            collision_profile="MurimTerrain",
            preserve_custom_collision=True,
            single_mat_path="/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
        )
        for variant, height in variants
    ]


def _debris_and_aquatic_meshes() -> List[MeshSpec]:
    return [
        # ART-017 Woodland Floor Debris & Shoreline Cobbles (Nanite ON on 3 solid opaque meshes per DEC-058; Nanite OFF on Fern)
        MeshSpec(
            "Staging/Meshes/Debris/SM_Debris_Fern_01.fbx",
            "/Game/Environment/Assets/Debris",
            expected_height_m=0.65,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Debris/MI_Foliage_Fern",
        ),
        MeshSpec(
            "Staging/Meshes/Debris/SM_Debris_FallenLog_01.fbx",
            "/Game/Environment/Assets/Debris",
            expected_height_m=0.75,
            nanite=True,
            collision_profile="MurimTerrain",
            preserve_custom_collision=True,
            single_mat_path="/Game/Environment/Assets/Debris/MI_Debris_Solid",
        ),
        MeshSpec(
            "Staging/Meshes/Debris/SM_Debris_GroundStone_01.fbx",
            "/Game/Environment/Assets/Debris",
            expected_height_m=0.55,
            nanite=True,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Debris/MI_Debris_Solid",
        ),
        MeshSpec(
            "Staging/Meshes/Debris/SM_Debris_CobbleScatter_01.fbx",
            "/Game/Environment/Assets/Debris",
            expected_height_m=0.28,
            nanite=True,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Debris/MI_Debris_Solid",
        ),
        # ART-018 Calm-Pool Aquatic Flora (distance_field_scale=0.0 so lily pads & submerged rushes never trigger whitewater foam!)
        MeshSpec(
            "Staging/Meshes/Aquatic/SM_Aquatic_WaterLily_01.fbx",
            "/Game/Environment/Assets/Aquatic",
            expected_height_m=0.22,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Aquatic/MI_Aquatic_WaterLily",
        ),
        MeshSpec(
            "Staging/Meshes/Aquatic/SM_Aquatic_SubmergedRush_01.fbx",
            "/Game/Environment/Assets/Aquatic",
            expected_height_m=0.40,
            nanite=False,
            collision_profile="NoCollision",
            distance_field_scale=0.0,
            single_mat_path="/Game/Environment/Assets/Aquatic/MI_Aquatic_SubmergedRush",
        ),
    ]


def build_manifests(include_ui: bool = True) -> Tuple[List[TextureSpec], List[MeshSpec], List[FontSpec]]:
    textures = _environment_textures() + _vfx_textures()
    fonts: List[FontSpec] = []
    if include_ui:
        textures.extend(_ui_textures())
        # ART-015 Static Fonts
        fonts = [
            FontSpec("Staging/UI/Fonts/MurimDisplay.ttf", "/Game/UI/Fonts", "MurimDisplay"),
            FontSpec("Staging/UI/Fonts/MurimBody.ttf", "/Game/UI/Fonts", "MurimBody"),
        ]

    meshes = _landscape_meshes() + _foliage_meshes() + _rock_meshes() + _debris_and_aquatic_meshes()
    return textures, meshes, fonts


def _get_enum(enum_cls, *names):
    for n in names:
        if hasattr(enum_cls, n):
            return getattr(enum_cls, n)
    raise AttributeError(f"None of {names} found on {enum_cls}")


def _compression_enum(name: str):
    mapping = {
        "Default": ("TC_DEFAULT",),
        "Normalmap": ("TC_NORMALMAP",),
        "Masks": ("TC_MASKS",),
        "Grayscale": ("TC_GRAYSCALE",),
        "BC7": ("TC_BC7",),
        "UserInterface2D": ("TC_EDITOR_ICON", "TC_USER_INTERFACE2D"),
        "EditorIcon": ("TC_EDITOR_ICON", "TC_USER_INTERFACE2D"),
    }
    return _get_enum(unreal.TextureCompressionSettings, *mapping[name])


def _group_enum(name: str):
    mapping = {
        "World": ("TEXTUREGROUP_WORLD",),
        "Effects": ("TEXTUREGROUP_EFFECTS",),
        "UI": ("TEXTUREGROUP_UI",),
        "ColorLookupTable": ("TEXTUREGROUP_COLOR_LOOKUP_TABLE",),
    }
    return _get_enum(unreal.TextureGroup, *mapping[name])


def _filter_enum(name: str):
    mapping = {
        "Bilinear": ("TF_BILINEAR",),
        "Trilinear": ("TF_TRILINEAR",),
    }
    return _get_enum(unreal.TextureFilter, *mapping[name])


def _address_enum(name: str):
    mapping = {
        "Wrap": ("TA_WRAP",),
        "Clamp": ("TA_CLAMP",),
    }
    return _get_enum(unreal.TextureAddress, *mapping[name])


def _mip_enum(mipmaps: bool):
    if mipmaps:
        return _get_enum(unreal.TextureMipGenSettings, "TMGS_FROM_TEXTURE_GROUP")
    return _get_enum(unreal.TextureMipGenSettings, "TMGS_NO_MIPMAPS")


def _ensure_dir(pkg_dir: str) -> None:
    if not unreal.EditorAssetLibrary.does_directory_exist(pkg_dir):
        unreal.EditorAssetLibrary.make_directory(pkg_dir)


def import_textures(specs: List[TextureSpec]) -> List[str]:
    errors: List[str] = []
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    tasks: List[Tuple[TextureSpec, unreal.AssetImportTask]] = []
    for spec in specs:
        src_path = (REPO_ROOT / spec.rel_src).resolve()
        if not src_path.is_file():
            if spec.optional:
                unreal.log(f"[ARCH-004] Optional texture not staged yet (skipping): {spec.rel_src}")
                continue
            errors.append(f"Missing staged texture: {spec.rel_src}")
            continue
        _ensure_dir(spec.dest_pkg)
        task = unreal.AssetImportTask()
        task.filename = str(src_path)
        task.destination_path = spec.dest_pkg
        task.destination_name = src_path.stem
        task.replace_existing = True
        task.automated = True
        task.save = False
        tasks.append((spec, task))

    if tasks:
        asset_tools.import_asset_tasks([t for _, t in tasks])

    for spec, task in tasks:
        asset_path = f"{spec.dest_pkg}/{Path(spec.rel_src).stem}"
        tex = unreal.EditorAssetLibrary.load_asset(asset_path)
        if not tex or not isinstance(tex, unreal.Texture2D):
            errors.append(f"Failed to import Texture2D: {asset_path} (imported_paths={list(task.imported_object_paths)})")
            continue

        tex.set_editor_property("compression_settings", _compression_enum(spec.compression))
        tex.set_editor_property("srgb", spec.srgb)
        tex.set_editor_property("lod_group", _group_enum(spec.group))
        tex.set_editor_property("mip_gen_settings", _mip_enum(spec.mipmaps))
        tex.set_editor_property("filter", _filter_enum(spec.filt))
        tex.set_editor_property("address_x", _address_enum(spec.address))
        tex.set_editor_property("address_y", _address_enum(spec.address_y or spec.address))
        if spec.preserve_alpha_channel:
            tex.set_editor_property("compression_no_alpha", False)
        if spec.preserve_alpha_coverage:
            try:
                tex.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0.0, 0.0, 0.0, 0.38))
                tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
            except Exception:  # noqa: BLE001
                pass

        if not unreal.EditorAssetLibrary.save_loaded_asset(tex, only_if_is_dirty=False):
            errors.append(f"Failed to save Texture2D: {asset_path}")

    unreal.log(f"[ARCH-004] Imported & configured {len(tasks)} textures ({len(errors)} error(s)).")
    return errors


def _apply_fbx_static_mesh_import_settings(sm_data, spec: MeshSpec, defer_nanite: bool = False) -> None:
    """Apply deterministic scale, normal, vertex-color, collision, and Nanite FBX import settings."""
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("one_convex_hull_per_ucx", True)
    sm_data.set_editor_property("remove_degenerates", True)
    sm_data.set_editor_property("generate_lightmap_u_vs", False)
    # Blender common_fbx.py exports cm vertices with Lcl Scaling=(100,100,100) and UnitScaleFactor=1.0;
    # import_uniform_scale=0.01 with convert_scene_unit=False cancels the 100x Lcl Scaling at import time
    # so every StaticMesh .uasset lands at exact 1:1 contracted centimeters (verified by bounds check below).
    sm_data.set_editor_property("import_uniform_scale", 0.01)
    if hasattr(sm_data, "convert_scene_unit"):
        sm_data.set_editor_property("convert_scene_unit", False)
    sm_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    sm_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    if hasattr(sm_data, "normal_generation_method") and hasattr(unreal, "FBXNormalGenerationMethod"):
        sm_data.set_editor_property("normal_generation_method", unreal.FBXNormalGenerationMethod.MIKK_T_SPACE)
    # Defer Nanite build until post-import set_nanite_settings() so FbxFactory replace_existing never trips
    # the UE 5.8 UObjectArray RefCount/Nanite assertion on existing Nanite+UCX StaticMeshes.
    sm_data.set_editor_property("build_nanite", False if defer_nanite else spec.nanite)


def _build_fbx_import_options(spec: MeshSpec, defer_nanite: bool = False) -> unreal.FbxImportUI:
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH

    _apply_fbx_static_mesh_import_settings(opts.static_mesh_import_data, spec, defer_nanite=defer_nanite)
    return opts


def _configure_mesh_lods(
    sm_sub: unreal.StaticMeshEditorSubsystem,
    mesh: unreal.StaticMesh,
    lod_profile: str = "tree_5lod",
) -> int:
    """Configure deterministic UE5 LOD tiers preserving per-slot section separation.

    - ``tree_5lod``: LOD0 (100%), LOD1 (65%), LOD2 (40%), LOD3 (22%), LOD4 vista (12%) so Slot 0
      opaque bark and Slot 1 masked foliage stay strictly separate across all LODs.
    - ``grass_2lod``: LOD0 (100%, 110-140 tris) + LOD1 (~30%, 28-45 tris) for opaque 3D geometry grass.
    """
    lod_options = unreal.StaticMeshReductionOptions()
    lod_options.auto_compute_lod_screen_size = False

    if lod_profile == "grass_2lod":
        tiers = (
            (1.00, 1.00),
            (0.30, 0.18),
        )
    elif lod_profile == "willow_5lod":
        # AR-P0-03 / VR-P0-02: High retention + generous screen-size thresholds + HIGHEST silhouette preservation
        # so bare Winter weeping willow secondary/tertiary branches NEVER collapse into black vertical stakes!
        tiers = (
            (1.00, 1.00),
            (0.76, 0.30),
            (0.54, 0.14),
            (0.36, 0.05),
            (0.22, 0.015),
        )
    else:
        tiers = (
            (1.00, 1.00),
            (0.70, 0.40),
            (0.46, 0.20),
            (0.28, 0.09),
            (0.15, 0.03),
        )

    settings_list = []
    for pct, screen_sz in tiers:
        rs = unreal.StaticMeshReductionSettings()
        rs.percent_triangles = float(pct)
        rs.screen_size = float(screen_sz)
        settings_list.append(rs)

    lod_options.reduction_settings = settings_list
    sm_sub.set_lods(mesh, lod_options)

    if lod_profile in ("willow_5lod", "tree_5lod") and hasattr(unreal, "MeshFeatureImportance"):
        sil_imp = (
            unreal.MeshFeatureImportance.HIGHEST
            if lod_profile == "willow_5lod"
            else unreal.MeshFeatureImportance.HIGH
        )
        for lod_idx in range(1, min(len(tiers), int(sm_sub.get_lod_count(mesh)))):
            rs_lod = sm_sub.get_lod_reduction_settings(mesh, lod_idx)
            for attr, val in (
                ("silhouette_importance", sil_imp),
                ("shading_importance", unreal.MeshFeatureImportance.HIGH),
                ("texture_importance", unreal.MeshFeatureImportance.NORMAL),
                ("base_lod_model", 0),
            ):
                if hasattr(rs_lod, attr):
                    try:
                        setattr(rs_lod, attr, val)
                    except Exception:  # noqa: BLE001
                        pass
            sm_sub.set_lod_reduction_settings(mesh, lod_idx, rs_lod)

    if lod_profile == "grass_2lod" and int(sm_sub.get_lod_count(mesh)) >= 2:
        # Disconnected 3D grass blades stall at 2 tris/blade (~64 tris) unless welding_threshold
        # allows adjacent blade bases to merge at LOD1 into the contracted 28-45 tri budget.
        rs1 = sm_sub.get_lod_reduction_settings(mesh, 1)
        rs1.percent_triangles = 0.28
        for attr in ("silhouette_importance", "texture_importance", "shading_importance", "vertex_color_importance"):
            if hasattr(rs1, attr) and hasattr(unreal, "MeshFeatureImportance"):
                setattr(rs1, attr, unreal.MeshFeatureImportance.OFF)
        target_lo, target_hi = 28, 45
        best_pct = 0.28
        best_weld = 0.0
        best_tris = int(mesh.get_num_triangles(1))
        found_in_band = False
        for pct_try in (0.30, 0.36, 0.42, 0.26, 0.48):
            rs1.percent_triangles = float(pct_try)
            for weld_cm in (0.0, 0.5, 1.0, 1.5, 2.0, 3.5, 5.0, 7.0, 9.5, 12.0):
                rs1.welding_threshold = float(weld_cm)
                sm_sub.set_lod_reduction_settings(mesh, 1, rs1)
                cur_tris = int(mesh.get_num_triangles(1))
                if target_lo <= cur_tris <= target_hi:
                    best_pct = pct_try
                    best_weld = weld_cm
                    best_tris = cur_tris
                    found_in_band = True
                    break
                if abs(cur_tris - 36) < abs(best_tris - 36):
                    best_pct = pct_try
                    best_weld = weld_cm
                    best_tris = cur_tris
            if found_in_band:
                break
        if int(mesh.get_num_triangles(1)) != best_tris:
            rs1.percent_triangles = float(best_pct)
            rs1.welding_threshold = float(best_weld)
            sm_sub.set_lod_reduction_settings(mesh, 1, rs1)
        unreal.log(
            f"[ARCH-005] Grass LOD1 tuned for {mesh.get_name()}: "
            f"LOD0={mesh.get_num_triangles(0)} tris, LOD1={mesh.get_num_triangles(1)} tris (pct={best_pct:.2f}, weld={best_weld:.1f} cm)"
        )

    return len(tiers)


def _enforce_lod_build_settings(
    sm_sub: unreal.StaticMeshEditorSubsystem,
    mesh: unreal.StaticMesh,
    preserve_split_normals: bool,
    distance_field_scale: float,
) -> None:
    """Guarantee bGenerateLightmapUVs=False (preserving dynamic-lighting UV1 per DEC-061),
    recompute_normals=False (LINT-ART-09), and exact distance_field_resolution_scale across all LODs.
    """
    if float(distance_field_scale) <= 0.0:
        for prop in ("generate_mesh_distance_field",):
            try:
                mesh.set_editor_property(prop, False)
            except Exception:  # noqa: BLE001
                pass
    lod_count = max(1, int(sm_sub.get_lod_count(mesh)))
    for lod_idx in range(lod_count):
        bs = sm_sub.get_lod_build_settings(mesh, lod_idx)
        original = bs.export_text()
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("distance_field_resolution_scale", float(distance_field_scale))
        if float(distance_field_scale) <= 0.0:
            try:
                bs.set_editor_property("generate_distance_field_as_if_two_sided", False)
            except Exception:  # noqa: BLE001
                pass
        if lod_idx == 0 and preserve_split_normals:
            bs.set_editor_property("recompute_normals", False)
            bs.set_editor_property("recompute_tangents", True)
        if bs.export_text() != original:
            sm_sub.set_lod_build_settings(mesh, lod_idx, bs)


def _bind_existing_mesh_materials(mesh: unreal.StaticMesh, spec: MeshSpec, asset_path: str) -> List[str]:
    """Verify multi-slot cap (DEC-061/064) and rebind existing MaterialInstances if already built."""
    errs: List[str] = []
    slot_names = get_static_mesh_slot_names(mesh)
    if len(slot_names) > spec.max_materials:
        errs.append(
            f"{asset_path}: Imported material slot count {len(slot_names)} exceeds "
            f"contracted max_materials={spec.max_materials} (slots={slot_names})"
        )
        return errs
    if spec.require_exact_materials is not None and len(slot_names) != spec.require_exact_materials:
        errs.append(
            f"{asset_path}: Expected exactly {spec.require_exact_materials} material slot(s), "
            f"got {len(slot_names)} (slots={slot_names})"
        )
        return errs

    def _try_load_mi(path: Optional[str]):
        if not path or not unreal.EditorAssetLibrary.does_asset_exist(path):
            return None
        return unreal.EditorAssetLibrary.load_asset(path)

    single_mi = _try_load_mi(spec.single_mat_path)
    bark_mi = _try_load_mi(spec.bark_mat_path)
    foliage_mi = _try_load_mi(spec.foliage_mat_path)
    if single_mi is not None or bark_mi is not None or foliage_mi is not None:
        bound = assign_materials_to_static_mesh(
            mesh,
            single_material=single_mi or foliage_mi or bark_mi,
            bark_material=bark_mi,
            foliage_material=foliage_mi,
        )
        unreal.log(
            f"[ARCH-004] Bound {asset_path} ({len(slot_names)} slot(s): {slot_names}) -> {bound}"
        )
    return errs


def _configure_collision_profile(mesh: unreal.StaticMesh, profile_name: str) -> None:
    body_setup = mesh.get_editor_property("body_setup")
    if body_setup is None:
        return
    default_inst = body_setup.get_editor_property("default_instance")
    if default_inst is not None:
        if hasattr(default_inst, "set_collision_profile_name"):
            default_inst.set_collision_profile_name(profile_name)
        else:
            default_inst.set_editor_property("collision_profile_name", profile_name)
        body_setup.set_editor_property("default_instance", default_inst)


def _clear_stale_mesh_for_fresh_import(asset_path: str) -> bool:
    """Move an unloaded StaticMesh aside before import. Reimporting in place
    can also merge obsolete slots into the new two-slot foliage mesh.

    Works around a UE 5.8 FbxFactory atomic-reimport assertion
    (``UObjectArray.cpp:405 ObjectItem->GetRefCount() == 0``) when replacing an existing
    Nanite+UCX StaticMesh in-place. Because UE5 references assets strictly by package path
    (``/Game/.../SM_*.SM_*``), creating a fresh package at the exact same path preserves all
    downstream level/PCG references cleanly.
    """
    if not asset_path.startswith("/Game/"):
        return False
    rel = asset_path[len("/Game/"):]
    disk_file = REPO_ROOT / "Content" / f"{rel}.uasset"
    if not disk_file.is_file():
        return False
    try:
        if unreal.find_object(None, f"{asset_path}.{Path(rel).name}") is not None:
            return False
    except Exception:  # noqa: BLE001
        pass
    try:
        backup = REPO_ROOT / 'Saved/Previews/Materials/previous' / disk_file.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        disk_file.replace(backup)
        ar = unreal.AssetRegistryHelpers.get_asset_registry()
        ar.scan_modified_asset_files([asset_path])
        unreal.log(f"[ARCH-005] Backed up unloaded .uasset for crash-free fresh import: {asset_path}")
        return True
    except Exception as exc:  # noqa: BLE001
        unreal.log_warning(f"[ARCH-005] Could not back up {asset_path}: {exc}")
        return False


_PRIMITIVES = {'UCX': 'convex_elems', 'UCP': 'sphyl_elems', 'UBX': 'box_elems', 'USP': 'sphere_elems'}


def _envelope(points):
    axes = list(zip(*points))
    if len(axes) != 3 or not all(math.isfinite(v) for axis in axes for v in axis):
        raise ValueError('Empty or non-finite collision geometry')
    return tuple((min(axis), max(axis)) for axis in axes)


def _append_staged_uv1_corners(geom, name, points, corners) -> None:
    """Append UV1 in polygon-corner order with the classic importer's V flip."""
    layer = next((n for n in geom.children if n.name == 'LayerElementUV' and n.props[0] == 1), None)
    if layer is None:
        raise ValueError(f'{name}: missing staged UV1')
    pairs, indices, mapping = _extract_fbx_uv_layer(layer)
    polygon = next(n.props[0] for n in geom.children if n.name == 'PolygonVertexIndex')
    if mapping not in ('ByPolygonVertex', 'ByVertice'):
        raise ValueError(f'{name}: unsupported UV1 mapping {mapping}')
    for i, idx in enumerate(polygon):
        vertex = idx if idx >= 0 else ~idx
        key = vertex if mapping == 'ByVertice' else i
        u, v = pairs[indices[key] if indices is not None else key]
        corners.append((points[vertex], (u, 1.0 - v)))


def _staged_manifest(path, botanical):
    """Read the linted Blender FBX itself, never a potentially stale sidecar.

    The classic importer maps staged cm (x,y,z) to (-y,-x,z), and flips V.
    UCP and USP describe analytic round primitives, not faceted convex hulls.
    """
    data = path.read_bytes()
    nodes = _parse_fbx_nodes(data, 27, len(data), struct.unpack_from('<I', data, 23)[0])
    objects = next(n for n in nodes if n.name == 'Objects')
    hulls, corners = [], []
    for geom in objects.children:
        if geom.name != 'Geometry' or geom.props[2] != 'Mesh':
            continue
        name = geom.props[1].split('\0')[0]
        kind = name.split('_', 1)[0]
        if kind not in _PRIMITIVES and not botanical:
            continue
        raw = next(n.props[0] for n in geom.children if n.name == 'Vertices')
        points = [(-y, -x, z) for x, y, z in zip(*[iter(raw)] * 3)]
        if kind in _PRIMITIVES:
            bounds = _envelope(points)
            if kind in ('UCP', 'USP'):
                # Z-aligned capsule rings are decagons: their inscribed Y span
                # is not the capsule diameter. Recover radius from the ring.
                center = [(lo + hi) / 2 for lo, hi in bounds]
                dims = 2 if kind == 'UCP' else 3
                radius = max(math.dist(p[:dims], center[:dims]) for p in points)
                bounds = tuple((c - radius, c + radius) for c in center[:dims]) + bounds[dims:]
            hulls.append((kind, bounds))
            continue
        _append_staged_uv1_corners(geom, name, points, corners)
    return hulls, corners


def _body_bounds(kind, elem):
    get = elem.get_editor_property
    if kind == 'UCX':
        # FKConvexElem.VertexData is serialized but not Blueprint-readable in 5.8.
        vertices = elem.export_text().split('VertexData=', 1)[1].split('),IndexData=', 1)[0]
        points = re.findall(r'\(X=([^,]+),Y=([^,]+),Z=([^)]+)\)', vertices)
        return _envelope(tuple(map(float, p)) for p in points)
    center = get('center').to_tuple()
    if kind == 'USP':
        extents = [get('radius')] * 3
    else:
        rotation = get('rotation')
        axes = (rotation.get_forward_vector(), rotation.get_right_vector(), rotation.get_up_vector())
        if kind == 'UCP':
            extents = [get('radius') + abs(v) * get('length') / 2 for v in axes[2].to_tuple()]
        else:
            half = [get(k) / 2 for k in 'xyz']
            extents = [sum(abs(v) * h for v, h in zip(row, half)) for row in zip(*(a.to_tuple() for a in axes))]
    return tuple((c - e, c + e) for c, e in zip(center, extents))


def _verify_collision(mesh, sm_sub, staged):
    simple = sm_sub.get_simple_collision_count(mesh)
    convex = sm_sub.get_convex_collision_count(mesh)
    if min(simple, convex) < 0 or simple + convex <= 0 or not staged:
        raise ValueError(f'missing custom collision: simple={simple}, convex={convex}, staged={len(staged)}')
    agg = mesh.get_editor_property('body_setup').get_editor_property('agg_geom')
    actual = [(kind, _body_bounds(kind, elem)) for kind, prop in _PRIMITIVES.items()
              for elem in agg.get_editor_property(prop)]
    if len(actual) != len(staged) or simple + convex != len(staged):
        raise ValueError(f'collision count: imported={len(actual)}, simple={simple}, convex={convex}, staged={len(staged)}')
    for kind, expected in staged:
        for i, (got_kind, bounds) in enumerate(actual):
            if got_kind == kind and all(hi > lo and max(abs(a-lo), abs(b-hi), abs((b-a)-(hi-lo))) <= 0.02 * (hi-lo)
                                        for (lo, hi), (a, b) in zip(expected, bounds)):
                actual.pop(i)
                break
        else:
            raise ValueError(f'collision type/envelope outside 2%: expected {kind} {expected}, remaining {actual}')


def _verify_uv1(mesh, corners):
    # Compare every LOD0 wedge, not just channel count or min/max. The classic
    # FBX importer creates vertex instances in polygon-corner order.
    if not corners or mesh.get_num_tex_coords(0) < 2:
        raise ValueError('missing wind-pivot UV1')
    desc = mesh.get_static_mesh_description(0)
    if desc.get_vertex_instance_count() != len(corners):
        raise ValueError(f'UV1 corner count {desc.get_vertex_instance_count()} vs {len(corners)} staged')
    for i, (point, expected) in enumerate(corners):
        vid = unreal.VertexInstanceID(i)
        xyz = desc.get_vertex_position(desc.get_vertex_instance_vertex(vid)).to_tuple()
        uv = desc.get_vertex_instance_uv(vid, 1).to_tuple()
        if not (math.dist(point, xyz) <= 0.002 and math.dist(expected, uv) <= 1e-6):
            raise ValueError(f'UV1 corner {i}: expected {point} {expected}, got {xyz} {uv}')


def _import_mesh_fbx(asset_tools, spec: MeshSpec, src_path: Path, asset_path: str, force_reimport: bool) -> List[str]:
    opts = _build_fbx_import_options(spec, defer_nanite=True)
    asset_exists = unreal.EditorAssetLibrary.does_asset_exist(asset_path)

    if asset_exists and not force_reimport:
        return [asset_path]

    if asset_exists:
        if not _clear_stale_mesh_for_fresh_import(asset_path):
            raise RuntimeError(f'{asset_path}: fresh import requires an unloaded package; launch on Template_Default')
        gc.collect()
        unreal.SystemLibrary.collect_garbage()
    task = unreal.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = spec.dest_pkg
    task.destination_name = src_path.stem
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.options = opts
    asset_tools.import_asset_tasks([task])
    imported_paths = list(task.imported_object_paths)
    if not imported_paths:
        raise RuntimeError(f'{asset_path}: FBX import returned no objects')
    return imported_paths


def _configure_imported_lods(sm_sub, mesh, spec: MeshSpec, asset_path: str) -> List[str]:
    errors: List[str] = []
    # Preserve imported custom split normals, DistanceField scale, and bGenerateLightmapUVs=False BEFORE enabling Nanite
    _enforce_lod_build_settings(sm_sub, mesh, spec.preserve_split_normals, spec.distance_field_scale)

    # Deterministic UE5 LODs: LOD0..LOD4 on 2-slot trees, LOD0 + ~30% LOD1 (28-45 tris) on opaque geometry grass
    eff_lod_profile = spec.lod_profile if spec.lod_profile != "none" else ("tree_5lod" if spec.generate_lods else "none")
    if eff_lod_profile != "none":
        expected_lods = _configure_mesh_lods(sm_sub, mesh, lod_profile=eff_lod_profile)
        _enforce_lod_build_settings(sm_sub, mesh, spec.preserve_split_normals, spec.distance_field_scale)
        lod_count = int(sm_sub.get_lod_count(mesh))
        if lod_count < expected_lods:
            errors.append(f"{asset_path}: Expected {expected_lods} LODs ({eff_lod_profile}), got {lod_count}")
        if eff_lod_profile == "grass_2lod" and lod_count >= 2:
            lod1_verts = int(sm_sub.get_number_verts(mesh, 1))
            lod1_tris = -1
            if hasattr(sm_sub, "get_number_triangles"):
                lod1_tris = int(sm_sub.get_number_triangles(mesh, 1))
            elif hasattr(mesh, "get_num_triangles"):
                lod1_tris = int(mesh.get_num_triangles(1))
            unreal.log(f"[ARCH-005] Grass LOD1 generated on {asset_path}: lod_count={lod_count}, lod1_verts={lod1_verts}, lod1_tris={lod1_tris}")
        elif eff_lod_profile == "tree_5lod":
            unreal.log(f"[ARCH-005] Tree 5-LOD generated on {asset_path}: lod_count={lod_count}")
    return errors


def _check_mesh_bounds(sm_sub, mesh, spec: MeshSpec, asset_path: str, actual_nanite: bool) -> List[str]:
    errors: List[str] = []
    # Verify post-import bounds against contracted height_m +/- 10% (catch 100x scale bugs immediately)
    bbox = mesh.get_bounding_box()
    imported_max_z_m = float(bbox.max.z) / 100.0
    imported_span_z_m = float(bbox.max.z - bbox.min.z) / 100.0
    tol_m = spec.expected_height_m * 0.10
    uv_channels = int(sm_sub.get_num_uv_channels(mesh, 0)) if hasattr(sm_sub, "get_num_uv_channels") else -1
    if abs(imported_max_z_m - spec.expected_height_m) > tol_m and abs(imported_span_z_m - spec.expected_height_m) > tol_m:
        errors.append(
            f"{asset_path}: Imported bounds Z mismatch! max_z={imported_max_z_m:.3f}m, "
            f"span_z={imported_span_z_m:.3f}m vs contracted {spec.expected_height_m:.2f}m +/-10%"
        )
    else:
        unreal.log(
            f"[ARCH-004] Bounds OK {asset_path}: max_z={imported_max_z_m:.2f}m, "
            f"min_z={float(bbox.min.z)/100.0:.2f}m, nanite={actual_nanite}, "
            f"uv_channels={uv_channels}, gen_lm_uvs=False (contract={spec.expected_height_m:.2f}m)"
        )
    return errors


def import_meshes(specs: List[MeshSpec], force_reimport: bool = False) -> List[str]:
    errors: List[str] = []
    # Unload EditorStartupMap (L_HomeValley) into a transient empty template level so no level/PCG/HISMC
    # actor holds a live C++ RefCount on StaticMesh assets during FBX import / LOD updates.
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if level_sub is not None:
        level_sub.load_level("/Engine/Maps/Templates/Template_Default")
    gc.collect()
    unreal.SystemLibrary.collect_garbage()

    # Use classic FbxImportUI pipeline transiently so import_uniform_scale, UCX_/UCP_ custom collision hulls,
    # WindWeights vertex colors, and custom split normals are honored deterministically in UE 5.8.
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)

    for spec in specs:
        src_path = (REPO_ROOT / spec.rel_src).resolve()
        if not src_path.is_file():
            errors.append(f"Missing staged mesh: {spec.rel_src}")
            continue
        _ensure_dir(spec.dest_pkg)

        asset_path = f"{spec.dest_pkg}/{src_path.stem}"
        botanical = src_path.parent.name in ('Foliage', 'Aquatic') or src_path.stem == 'SM_Debris_Fern_01'
        hulls, corners = _staged_manifest(src_path, botanical) if botanical or spec.preserve_custom_collision else ([], [])
        imported_paths = _import_mesh_fbx(asset_tools, spec, src_path, asset_path, force_reimport)

        mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
        if not mesh or not isinstance(mesh, unreal.StaticMesh):
            errors.append(f"Failed to import/load StaticMesh: {asset_path} (imported_paths={imported_paths})")
            continue

        # Keep stored FbxStaticMeshImportData synchronized (incl. bGenerateLightmapUVs=False per DEC-061)
        aid = mesh.get_editor_property("asset_import_data")
        if aid is not None and isinstance(aid, unreal.FbxStaticMeshImportData):
            _apply_fbx_static_mesh_import_settings(aid, spec)
        del aid
        _sync_material_slot_names(mesh)

        errors.extend(_configure_imported_lods(sm_sub, mesh, spec, asset_path))

        # Enforce Nanite setting explicitly AFTER LOD build settings so Nanite compiles ONCE per mesh!
        nanite_settings = sm_sub.get_nanite_settings(mesh)
        if nanite_settings.enabled != spec.nanite:
            nanite_settings.enabled = spec.nanite
            sm_sub.set_nanite_settings(mesh, nanite_settings, apply_changes=True)
        actual_nanite = bool(sm_sub.get_nanite_settings(mesh).enabled)
        if actual_nanite != spec.nanite:
            errors.append(f"{asset_path}: Nanite enabled mismatch (actual={actual_nanite}, expected={spec.nanite})")

        for lod in range(sm_sub.get_lod_count(mesh)):
            if sm_sub.get_lod_build_settings(mesh, lod).get_editor_property('generate_lightmap_u_vs'):
                raise RuntimeError(f'{asset_path}: bGenerateLightmapUVs unexpectedly True on LOD{lod}')

        # Verify multi-slot material cap and rebind existing single/multi-slot MIs cleanly
        errors.extend(_bind_existing_mesh_materials(mesh, spec, asset_path))

        errors.extend(_check_mesh_bounds(sm_sub, mesh, spec, asset_path, actual_nanite))

        # Collision profile & verification
        if spec.collision_profile:
            _configure_collision_profile(mesh, spec.collision_profile)
        try:
            if spec.preserve_custom_collision:
                _verify_collision(mesh, sm_sub, hulls)
            if botanical:
                _verify_uv1(mesh, corners)
        except ValueError as exc:
            raise RuntimeError(f'{asset_path}: {exc}') from exc
        unreal.log(f'[PE] {asset_path}: verified hulls={len(hulls)}, UV1 corners={len(corners)}')

        if not unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False):
            errors.append(f"Failed to save StaticMesh: {asset_path}")
        del mesh
        gc.collect()

    unreal.log(f"[ARCH-004] Imported & configured {len(specs)} static meshes ({len(errors)} error(s)).")
    return errors


_FONT_POLICY_TEXT = {"LAZY_LOAD": "LazyLoad", "INLINE": "Inline", "STREAM": "Stream"}


def _apply_font_loading_policy(font_face, font_asset, policy_name: str = "LAZY_LOAD") -> None:
    """Apply EFontLoadingPolicy onto both UFontFace and its parent UFont CompositeFont."""
    if hasattr(unreal, "FontLoadingPolicy"):
        font_face.set_editor_property("loading_policy", _get_enum(unreal.FontLoadingPolicy, policy_name))
    face_obj_path = font_face.get_path_name()
    policy_token = _FONT_POLICY_TEXT[policy_name]
    try:
        comp = font_asset.get_editor_property("composite_font")
        comp_str = (
            f'(DefaultTypeface=(Fonts=((Name="Regular",'
            f'Font=(Hinting=AutoLight,LoadingPolicy={policy_token},'
            f'FontFaceAsset=FontFace\'\'{face_obj_path}\'\')))))'
        )
        comp.import_text(comp_str)
        font_asset.set_editor_property("composite_font", comp)
    except Exception as exc:  # noqa: BLE001
        unreal.log_warning(f"[ARCH-004] CompositeFont import_text note on {font_asset.get_path_name()}: {exc}")


def update_font_loading_policy(
    specs: Optional[List[FontSpec]] = None,
    policy_name: str = "LAZY_LOAD",
) -> List[str]:
    """Update existing UI FontFace and UFont assets in-place to the requested EFontLoadingPolicy."""
    if specs is None:
        _, _, specs = build_manifests(include_ui=True)
    errors: List[str] = []
    for spec in specs:
        face_path = f"{spec.dest_pkg}/{spec.asset_name}_Face"
        font_path = f"{spec.dest_pkg}/{spec.asset_name}"
        font_face = unreal.EditorAssetLibrary.load_asset(face_path)
        font_asset = unreal.EditorAssetLibrary.load_asset(font_path)
        if not font_face or not isinstance(font_face, unreal.FontFace):
            errors.append(f"Missing FontFace asset: {face_path}")
            continue
        if not font_asset or not isinstance(font_asset, unreal.Font):
            errors.append(f"Missing UFont asset: {font_path}")
            continue
        _apply_font_loading_policy(font_face, font_asset, policy_name=policy_name)
        if not unreal.EditorAssetLibrary.save_loaded_asset(font_face, only_if_is_dirty=False):
            errors.append(f"Failed to save FontFace: {face_path}")
        if not unreal.EditorAssetLibrary.save_loaded_asset(font_asset, only_if_is_dirty=False):
            errors.append(f"Failed to save UFont: {font_path}")
    unreal.log(f"[B2-1] Updated {len(specs)} UI font(s) to LoadingPolicy={policy_name} ({len(errors)} error(s)).")
    return errors


def import_fonts(specs: List[FontSpec]) -> List[str]:
    """Import static TTF fonts into /Game/UI/Fonts as UFontFace + runtime UFont."""
    errors: List[str] = []
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    for spec in specs:
        src_path = (REPO_ROOT / spec.rel_src).resolve()
        if not src_path.is_file():
            errors.append(f"Missing staged font: {spec.rel_src}")
            continue
        _ensure_dir(spec.dest_pkg)

        face_name = f"{spec.asset_name}_Face"
        face_path = f"{spec.dest_pkg}/{face_name}"
        font_path = f"{spec.dest_pkg}/{spec.asset_name}"

        task = unreal.AssetImportTask()
        task.filename = str(src_path)
        task.destination_path = spec.dest_pkg
        task.destination_name = face_name
        task.replace_existing = True
        task.automated = True
        task.save = False
        task.factory = unreal.FontFileImportFactory()
        asset_tools.import_asset_tasks([task])

        font_face = unreal.EditorAssetLibrary.load_asset(face_path)
        if not font_face or not isinstance(font_face, unreal.FontFace):
            errors.append(f"Failed to import FontFace: {face_path} (imported_paths={list(task.imported_object_paths)})")
            continue

        if hasattr(unreal, "FontHinting"):
            font_face.set_editor_property("hinting", _get_enum(unreal.FontHinting, "AUTO_LIGHT", "DEFAULT"))

        font_asset = unreal.EditorAssetLibrary.load_asset(font_path)
        if font_asset is None or not isinstance(font_asset, unreal.Font):
            if unreal.EditorAssetLibrary.does_asset_exist(font_path):
                unreal.EditorAssetLibrary.delete_asset(font_path)
            font_factory = unreal.FontFactory()
            font_asset = asset_tools.create_asset(spec.asset_name, spec.dest_pkg, unreal.Font, font_factory)

        if not font_asset or not isinstance(font_asset, unreal.Font):
            errors.append(f"Failed to create UFont asset: {font_path}")
            continue

        font_asset.set_editor_property("font_cache_type", _get_enum(unreal.FontCacheType, "RUNTIME"))
        font_asset.set_editor_property("legacy_font_size", 16)
        _apply_font_loading_policy(font_face, font_asset, policy_name="LAZY_LOAD")

        if not unreal.EditorAssetLibrary.save_loaded_asset(font_face, only_if_is_dirty=False):
            errors.append(f"Failed to save FontFace: {face_path}")
        if not unreal.EditorAssetLibrary.save_loaded_asset(font_asset, only_if_is_dirty=False):
            errors.append(f"Failed to save UFont: {font_path}")

    unreal.log(f"[ARCH-004] Imported & configured {len(specs)} static fonts ({len(errors)} error(s)).")
    return errors


def _flag_enabled(flag: str, env_key: str) -> bool:
    return flag in sys.argv or os.environ.get(env_key, "").strip() == "1"


def _parse_filter_set(flag: str, env_key: str) -> Optional[set]:
    raw = os.environ.get(env_key, "").strip()
    if flag in sys.argv:
        idx = sys.argv.index(flag)
        if idx + 1 < len(sys.argv):
            raw = sys.argv[idx + 1].strip()
    if not raw:
        return None
    return {tok.strip() for tok in raw.split(",") if tok.strip()}


def _filtered_manifests(
    include_ui: bool,
    only_dest_prefixes: Optional[set],
    only_textures: Optional[set],
    only_meshes: Optional[set],
) -> Tuple[List[TextureSpec], List[MeshSpec], List[FontSpec]]:
    def _dest_allowed(dest_pkg: str) -> bool:
        if only_dest_prefixes is None:
            return True
        norm = dest_pkg.rstrip("/")
        return any(norm == p.rstrip("/") or norm.startswith(p.rstrip("/") + "/") for p in only_dest_prefixes)

    textures, meshes, fonts = build_manifests(include_ui=include_ui)
    if only_dest_prefixes is not None:
        textures = [t for t in textures if _dest_allowed(t.dest_pkg)]
        meshes = [m for m in meshes if _dest_allowed(m.dest_pkg)]
        fonts = [f for f in fonts if _dest_allowed(f.dest_pkg)]
    if only_textures is not None:
        textures = [t for t in textures if Path(t.rel_src).stem in only_textures]
    if only_meshes is not None:
        meshes = [m for m in meshes if Path(m.rel_src).stem in only_meshes]
    return textures, meshes, fonts


def cleanup_retired_assets() -> None:
    """Cleanly delete retired v0.1.3 assets (e.g. T_Bamboo_CulmLeaf_*) so zero legacy assets remain."""
    deleted: List[str] = []
    for asset_path in RETIRED_CONTENT_ASSETS:
        if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
            ok = unreal.EditorAssetLibrary.delete_asset(asset_path)
            if ok:
                deleted.append(asset_path)
                continue
        rel = asset_path[len("/Game/"):]
        disk_file = REPO_ROOT / "Content" / f"{rel}.uasset"
        if disk_file.is_file():
            try:
                disk_file.unlink()
                deleted.append(f"{asset_path} (disk)")
            except OSError as exc:
                unreal.log_warning(f"[ARCH-005] Deferred disk removal for {asset_path}: {exc}")
    if deleted:
        unreal.log(f"[ARCH-005] Removed {len(deleted)} retired legacy asset(s): {deleted}")


def main() -> int:
    if unreal is None:
        print("ERROR: import_all_assets.py must be executed inside UnrealEditor-Cmd.", file=sys.stderr)
        return 2
    if _flag_enabled("--update-font-policy", "MURIM_UPDATE_FONT_POLICY"):
        return 1 if update_font_loading_policy() else 0
    meshes_only = _flag_enabled("--meshes-only", "MURIM_MESHES_ONLY")
    textures_only = _flag_enabled("--textures-only", "MURIM_TEXTURES_ONLY")
    keep_existing_meshes = _flag_enabled("--keep-existing-meshes", "MURIM_KEEP_EXISTING_MESHES")
    force_reimport_meshes = (
        _flag_enabled("--force-reimport-meshes", "MURIM_FORCE_REIMPORT_MESHES") or not keep_existing_meshes
    )
    skip_textures = _flag_enabled("--skip-textures", "MURIM_SKIP_TEXTURES")
    only_meshes = _parse_filter_set("--only-meshes", "MURIM_ONLY_MESHES")
    only_textures = _parse_filter_set("--only-textures", "MURIM_ONLY_TEXTURES")
    only_dest_prefixes = _parse_filter_set("--only-dest-prefixes", "MURIM_ONLY_DEST_PREFIXES")
    if _flag_enabled("--only-ground-water", "MURIM_ONLY_GROUND_WATER"):
        only_dest_prefixes = {"/Game/Environment/Assets/Ground", "/Game/Environment/Assets/Water"}
    include_ui = not _flag_enabled("--skip-ui", "MURIM_SKIP_UI") and only_dest_prefixes is None
    textures, meshes, fonts = _filtered_manifests(include_ui, only_dest_prefixes, only_textures, only_meshes)
    if meshes_only:
        textures = []
        fonts = []
    if skip_textures:
        textures = []
    if textures_only:
        meshes = []
    total_expected = len(textures) + len(meshes) + len(fonts)
    unreal.log(
        f"[ARCH-004] Starting headless UE5 batch import (include_ui={include_ui}, meshes_only={meshes_only}, "
        f"skip_textures={skip_textures}, textures_only={textures_only}, force_reimport_meshes={force_reimport_meshes}, "
        f"only_dest_prefixes={sorted(only_dest_prefixes) if only_dest_prefixes else None}, "
        f"only_textures={sorted(only_textures) if only_textures else None}, "
        f"only_meshes={sorted(only_meshes) if only_meshes else None}): "
        f"{len(textures)} textures, {len(meshes)} meshes, {len(fonts)} fonts ({total_expected} items)."
    )

    errors: List[str] = []
    if textures:
        errors.extend(import_textures(textures))
    if meshes:
        errors.extend(import_meshes(meshes, force_reimport=force_reimport_meshes))
    if fonts:
        errors.extend(import_fonts(fonts))
    if not meshes_only and only_textures is None and only_dest_prefixes is None:
        cleanup_retired_assets()

    if errors:
        unreal.log_error(f"[ARCH-005] Import finished with {len(errors)} error(s):")
        for err in errors:
            unreal.log_error(f"  - {err}")
        return 1

    unreal.log(f"[ARCH-005] SUCCESS: All {total_expected} staged deliverables imported and saved cleanly.")
    return 0


if __name__ == "__main__":
    rc = main()
    if rc != 0:
        sys.exit(rc)
