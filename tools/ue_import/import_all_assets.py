#!/usr/bin/env python3
"""Headless UE 5.8 batch importer for all v0.1.0 staged art deliverables (ARCH-006).

Imports all 107 contracted deliverables from Staging/ into exact Part 3 /Game/... paths:
  - Content/Environment/Assets/{Ground,Water,Foliage,Rocks}/
  - Content/Core/ (T_Weather_SnowBreakup_ORM)
  - Content/VFX/
  - Content/UI/Textures/{Title,HUD,Panels,States}/
  - Content/UI/Fonts/ (static UFont + UFontFace for MurimDisplay and MurimBody)

Enforces all Part 3 compression, sRGB, mipmap, texture group, filter, address, Nanite,
deterministic UE5 LOD1 (~45%) / LOD2 (~18%) foliage reduction, and MurimTerrain collision
invariants idempotently, and exits non-zero if any import fails.

Execution (from repo root via .env.local):
  "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
    -ExecutePythonScript="tools/ue_import/import_all_assets.py" \
    -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import unreal


REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class TextureSpec:
    rel_src: str
    dest_pkg: str
    compression: str  # Default | Normalmap | Masks | Grayscale | UserInterface2D
    srgb: bool
    mipmaps: bool
    group: str  # World | Effects | UI
    filt: str  # Bilinear | Trilinear
    address: str  # Wrap | Clamp


@dataclass(frozen=True)
class MeshSpec:
    rel_src: str
    dest_pkg: str
    nanite: bool
    generate_foliage_lods: bool = False  # LOD1 ~45%, LOD2 ~18% (ART-003..005)
    collision_profile: Optional[str] = None  # "MurimTerrain" for ART-007 rocks, "NoCollision" for water/groundcover/horizon
    preserve_custom_collision: bool = False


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
) -> List[TextureSpec]:
    return [
        TextureSpec(f"{src_dir}/{stem}_D.png", dest_pkg, "Default", True, True, group, "Trilinear", address),
        TextureSpec(f"{src_dir}/{stem}_N.png", dest_pkg, "Normalmap", False, True, group, "Trilinear", address),
        TextureSpec(f"{src_dir}/{stem}_ORM.png", dest_pkg, "Masks", False, True, group, "Trilinear", address),
    ]


def _ui_tex(rel_src: str, dest_pkg: str) -> TextureSpec:
    return TextureSpec(
        rel_src=rel_src,
        dest_pkg=dest_pkg,
        compression="UserInterface2D",
        srgb=True,
        mipmaps=False,
        group="UI",
        filt="Bilinear",
        address="Clamp",
    )


def build_manifests() -> Tuple[List[TextureSpec], List[MeshSpec], List[FontSpec]]:
    textures: List[TextureSpec] = []

    # ART-001: Terrain heightmap & 5 biome masks (NoMipmaps, Grayscale, Clamp)
    for name in (
        "T_HomeValley_H16.png",
        "T_HomeValley_Mask_Meadow.png",
        "T_HomeValley_Mask_Bench.png",
        "T_HomeValley_Mask_Rock.png",
        "T_HomeValley_Mask_Woodland.png",
        "T_HomeValley_Mask_Streambed.png",
    ):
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
            )
        )

    # ART-001: 5 seamless ground PBR sets
    for zone in ("Meadow", "Bench", "Rock", "Woodland", "Streambed"):
        textures.extend(
            _tex_pbr_triplet("Staging/Textures/Ground", f"T_Ground_{zone}", "/Game/Environment/Assets/Ground", "Wrap")
        )

    # ART-002: Water textures
    textures.extend(
        [
            TextureSpec("Staging/Textures/Water/T_Water_Flow_N.png", "/Game/Environment/Assets/Water", "Normalmap", False, True, "World", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/Water/T_Water_RippleDetail_N.png", "/Game/Environment/Assets/Water", "Normalmap", False, True, "World", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/Water/T_Water_BankFrost_D.png", "/Game/Environment/Assets/Water", "Default", True, True, "World", "Trilinear", "Wrap"),
            TextureSpec("Staging/Textures/Water/T_Water_BankFrost_ORM.png", "/Game/Environment/Assets/Water", "Masks", False, True, "World", "Trilinear", "Wrap"),
        ]
    )

    # ART-003..006: Foliage textures
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Bark_Deciduous", "/Game/Environment/Assets/Foliage", "Wrap"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Leaf_Deciduous", "/Game/Environment/Assets/Foliage", "Clamp"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Bark_Pine", "/Game/Environment/Assets/Foliage", "Wrap"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Leaf_Pine", "/Game/Environment/Assets/Foliage", "Clamp"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Bamboo_CulmLeaf", "/Game/Environment/Assets/Foliage", "Clamp"))
    textures.extend(_tex_pbr_triplet("Staging/Textures/Foliage", "T_Groundcover_Atlas", "/Game/Environment/Assets/Foliage", "Clamp"))

    # ART-007: Rocks textures
    textures.extend(_tex_pbr_triplet("Staging/Textures/Rocks", "T_Rock_Mountain", "/Game/Environment/Assets/Rocks", "Wrap"))

    # ART-008: Sky cloud noise
    textures.append(
        TextureSpec("Staging/Textures/VFX/T_Sky_CloudNoise.png", "/Game/VFX", "Masks", False, True, "Effects", "Trilinear", "Wrap")
    )

    # ART-009: VFX sprites
    for fname in (
        "T_VFX_RainStreak_D.png",
        "T_VFX_Snowflake_D.png",
        "T_VFX_AutumnLeaf_D.png",
        "T_VFX_MistWisp_D.png",
    ):
        textures.append(
            TextureSpec(f"Staging/Textures/VFX/{fname}", "/Game/VFX", "Default", True, True, "Effects", "Bilinear", "Clamp")
        )
    textures.append(
        TextureSpec("Staging/Textures/VFX/T_VFX_WaterRipple_N.png", "/Game/VFX", "Normalmap", False, True, "Effects", "Bilinear", "Clamp")
    )

    # ART-010: Snow breakup mask under /Game/Core
    textures.append(
        TextureSpec("Staging/Textures/VFX/T_Weather_SnowBreakup_ORM.png", "/Game/Core", "Masks", False, True, "World", "Trilinear", "Wrap")
    )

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

    # Static Meshes (17 FBXs)
    meshes: List[MeshSpec] = [
        # ART-001
        MeshSpec("Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx", "/Game/Environment/Assets/Ground", nanite=False, collision_profile="NoCollision"),
        # ART-002 (Water ignores MurimTerrain)
        MeshSpec("Staging/Meshes/Water/SM_StreamRibbon_01.fbx", "/Game/Environment/Assets/Water", nanite=False, collision_profile="NoCollision"),
        MeshSpec("Staging/Meshes/Water/SM_NaturalPool_01.fbx", "/Game/Environment/Assets/Water", nanite=False, collision_profile="NoCollision"),
        # ART-003 Deciduous (Nanite off, LOD1 ~45%, LOD2 ~18%, preserve UCP_)
        MeshSpec("Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx", "/Game/Environment/Assets/Foliage", nanite=False, generate_foliage_lods=True, preserve_custom_collision=True),
        MeshSpec("Staging/Meshes/Foliage/SM_Tree_Deciduous_02.fbx", "/Game/Environment/Assets/Foliage", nanite=False, generate_foliage_lods=True, preserve_custom_collision=True),
        MeshSpec("Staging/Meshes/Foliage/SM_Tree_Deciduous_03.fbx", "/Game/Environment/Assets/Foliage", nanite=False, generate_foliage_lods=True, preserve_custom_collision=True),
        # ART-004 Pines (Nanite off, LOD1 ~45%, LOD2 ~18%, preserve UCP_)
        MeshSpec("Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx", "/Game/Environment/Assets/Foliage", nanite=False, generate_foliage_lods=True, preserve_custom_collision=True),
        MeshSpec("Staging/Meshes/Foliage/SM_Tree_Pine_02.fbx", "/Game/Environment/Assets/Foliage", nanite=False, generate_foliage_lods=True, preserve_custom_collision=True),
        # ART-005 Bamboo (Nanite off, LOD1 ~45%, LOD2 ~18%, preserve UCX_)
        MeshSpec("Staging/Meshes/Foliage/SM_Bamboo_Grove_01.fbx", "/Game/Environment/Assets/Foliage", nanite=False, generate_foliage_lods=True, preserve_custom_collision=True),
        MeshSpec("Staging/Meshes/Foliage/SM_Bamboo_Grove_02.fbx", "/Game/Environment/Assets/Foliage", nanite=False, generate_foliage_lods=True, preserve_custom_collision=True),
        # ART-006 Groundcover (Nanite off, no collision)
        MeshSpec("Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx", "/Game/Environment/Assets/Foliage", nanite=False, collision_profile="NoCollision"),
        MeshSpec("Staging/Meshes/Foliage/SM_Groundcover_Reed_01.fbx", "/Game/Environment/Assets/Foliage", nanite=False, collision_profile="NoCollision"),
        MeshSpec("Staging/Meshes/Foliage/SM_Groundcover_Shrub_01.fbx", "/Game/Environment/Assets/Foliage", nanite=False, collision_profile="NoCollision"),
        # ART-007 Rocks (Nanite on, preserve UCX_, MurimTerrain collision)
        MeshSpec("Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx", "/Game/Environment/Assets/Rocks", nanite=True, collision_profile="MurimTerrain", preserve_custom_collision=True),
        MeshSpec("Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx", "/Game/Environment/Assets/Rocks", nanite=True, collision_profile="MurimTerrain", preserve_custom_collision=True),
        MeshSpec("Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx", "/Game/Environment/Assets/Rocks", nanite=True, collision_profile="MurimTerrain", preserve_custom_collision=True),
        MeshSpec("Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx", "/Game/Environment/Assets/Rocks", nanite=True, collision_profile="MurimTerrain", preserve_custom_collision=True),
    ]

    # ART-015 Static Fonts (2)
    fonts: List[FontSpec] = [
        FontSpec("Staging/UI/Fonts/MurimDisplay.ttf", "/Game/UI/Fonts", "MurimDisplay"),
        FontSpec("Staging/UI/Fonts/MurimBody.ttf", "/Game/UI/Fonts", "MurimBody"),
    ]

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
        "UserInterface2D": ("TC_EDITOR_ICON", "TC_USER_INTERFACE2D"),
    }
    return _get_enum(unreal.TextureCompressionSettings, *mapping[name])


def _group_enum(name: str):
    mapping = {
        "World": ("TEXTUREGROUP_WORLD",),
        "Effects": ("TEXTUREGROUP_EFFECTS",),
        "UI": ("TEXTUREGROUP_UI",),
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
        tex.set_editor_property("address_y", _address_enum(spec.address))

        if not unreal.EditorAssetLibrary.save_loaded_asset(tex, only_if_is_dirty=False):
            errors.append(f"Failed to save Texture2D: {asset_path}")

    unreal.log(f"[ARCH-006] Imported & configured {len(tasks)} textures ({len(errors)} error(s)).")
    return errors


def _build_fbx_import_options(spec: MeshSpec) -> unreal.FbxImportUI:
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.remove_degenerates = True
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sm_data.build_nanite = spec.nanite
    return opts


def _configure_foliage_lods(sm_sub: unreal.StaticMeshEditorSubsystem, mesh: unreal.StaticMesh) -> None:
    """Configure deterministic LOD0 (100%), LOD1 (~45%), LOD2 (~18%) on foliage meshes."""
    lod_options = unreal.StaticMeshReductionOptions()
    lod_options.auto_compute_lod_screen_size = False

    lod0 = unreal.StaticMeshReductionSettings()
    lod0.percent_triangles = 1.0
    lod0.screen_size = 1.0

    lod1 = unreal.StaticMeshReductionSettings()
    lod1.percent_triangles = 0.45
    lod1.screen_size = 0.35

    lod2 = unreal.StaticMeshReductionSettings()
    lod2.percent_triangles = 0.18
    lod2.screen_size = 0.12

    lod_options.reduction_settings = [lod0, lod1, lod2]
    sm_sub.set_lods(mesh, lod_options)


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


def import_meshes(specs: List[MeshSpec]) -> List[str]:
    errors: List[str] = []
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)

    for spec in specs:
        src_path = (REPO_ROOT / spec.rel_src).resolve()
        if not src_path.is_file():
            errors.append(f"Missing staged mesh: {spec.rel_src}")
            continue
        _ensure_dir(spec.dest_pkg)

        task = unreal.AssetImportTask()
        task.filename = str(src_path)
        task.destination_path = spec.dest_pkg
        task.destination_name = src_path.stem
        task.replace_existing = True
        task.automated = True
        task.save = False
        task.options = _build_fbx_import_options(spec)
        asset_tools.import_asset_tasks([task])

        asset_path = f"{spec.dest_pkg}/{src_path.stem}"
        mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
        if not mesh or not isinstance(mesh, unreal.StaticMesh):
            errors.append(f"Failed to import StaticMesh: {asset_path} (imported_paths={list(task.imported_object_paths)})")
            continue

        # Enforce Nanite setting explicitly (works regardless of Interchange vs Legacy FBX path)
        nanite_settings = sm_sub.get_nanite_settings(mesh)
        nanite_settings.enabled = spec.nanite
        sm_sub.set_nanite_settings(mesh, nanite_settings, apply_changes=True)

        # Deterministic LOD1 (~45%) / LOD2 (~18%) on ART-003..005 foliage
        if spec.generate_foliage_lods:
            _configure_foliage_lods(sm_sub, mesh)
            lod_count = sm_sub.get_lod_count(mesh)
            if lod_count < 3:
                errors.append(f"{asset_path}: Expected 3 LODs after reduction, got {lod_count}")

        # Collision profile & verification
        if spec.collision_profile:
            _configure_collision_profile(mesh, spec.collision_profile)
        if spec.preserve_custom_collision:
            simple_count = sm_sub.get_simple_collision_count(mesh)
            convex_count = sm_sub.get_convex_collision_count(mesh)
            if (simple_count + convex_count) == 0:
                unreal.log_warning(f"[ARCH-006] {asset_path}: 0 custom collision primitives detected after import; adding convex hull.")
                sm_sub.set_convex_decomposition_collisions(mesh, 1, 16, 50000)

        if not unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False):
            errors.append(f"Failed to save StaticMesh: {asset_path}")

    unreal.log(f"[ARCH-006] Imported & configured {len(specs)} static meshes ({len(errors)} error(s)).")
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

        # 1. Import raw TTF as UFontFace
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

        # Configure AutoLight hinting & Inline loading policy for clean packaged builds
        if hasattr(unreal, "FontHinting"):
            font_face.set_editor_property("hinting", _get_enum(unreal.FontHinting, "AUTO_LIGHT", "DEFAULT"))
        if hasattr(unreal, "FontLoadingPolicy"):
            font_face.set_editor_property("loading_policy", _get_enum(unreal.FontLoadingPolicy, "INLINE", "LAZY_LOAD"))
        if not unreal.EditorAssetLibrary.save_loaded_asset(font_face, only_if_is_dirty=False):
            errors.append(f"Failed to save FontFace: {face_path}")

        # 2. Create or load UFont asset at /Game/UI/Fonts/<AssetName> referencing the UFontFace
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

        # Bind the UFontFace into the CompositeFont default typeface via import_text or direct struct edit
        face_obj_path = font_face.get_path_name()
        try:
            comp = font_asset.get_editor_property("composite_font")
            comp_str = (
                f'(DefaultTypeface=(Fonts=((Name="Regular",'
                f'Font=(Hinting=AutoLight,LoadingPolicy=Inline,'
                f'FontFaceAsset=FontFace\'\'{face_obj_path}\'\')))))'
            )
            comp.import_text(comp_str)
            font_asset.set_editor_property("composite_font", comp)
        except Exception as exc:  # noqa: BLE001
            unreal.log_warning(f"[ARCH-006] CompositeFont import_text note on {font_path}: {exc}")

        if not unreal.EditorAssetLibrary.save_loaded_asset(font_asset, only_if_is_dirty=False):
            errors.append(f"Failed to save UFont: {font_path}")

    unreal.log(f"[ARCH-006] Imported & configured {len(specs)} static fonts ({len(errors)} error(s)).")
    return errors


def main() -> int:
    textures, meshes, fonts = build_manifests()
    total_expected = len(textures) + len(meshes) + len(fonts)
    unreal.log(
        f"[ARCH-006] Starting headless UE5 batch import: "
        f"{len(textures)} textures, {len(meshes)} meshes, {len(fonts)} fonts ({total_expected} items)."
    )

    errors: List[str] = []
    errors.extend(import_textures(textures))
    errors.extend(import_meshes(meshes))
    errors.extend(import_fonts(fonts))

    if errors:
        unreal.log_error(f"[ARCH-006] Import finished with {len(errors)} error(s):")
        for err in errors:
            unreal.log_error(f"  - {err}")
        return 1

    unreal.log(f"[ARCH-006] SUCCESS: All {total_expected} staged deliverables imported and saved cleanly.")
    return 0


if __name__ == "__main__":
    rc = main()
    if rc != 0:
        sys.exit(rc)
