"""Unreal step: import every staged texture into /Game/Shuangjin/Textures with the right colour space and compression.

Unchanged files are skipped by content hash, so the step is cheap to repeat. Run through surface/run.py.
"""
import hashlib
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.frame import STAGE  # noqa: E402
from tools.shuangjin.surface.slots import EXTRA_SETS, NO_TEXTURE, SHARED, SLOTS  # noqa: E402

DEST = "/Game/Shuangjin/Textures"
REVISION = "4"
OVERRIDE_REVISION = "5"  # applies only to CAP_1K / NO_ALPHA_DIFFUSE textures so untouched tiles keep v4 keys
EAL = ue.EditorAssetLibrary
# Broad tiled walls, roofs, and natural ground cap at 1K; hero pavers, steps, dark/worn timber, and foliage stay 2K.
CAP_1K = frozenset({
    "Plaster_Core", "Plaster_Damp", "Plaster_Lime", "Mud_Tidal", "Earth", "Turf",
    "Gravel", "Rock_Cliff", "Tile_Roof", "Rubble_Wall", "Stone_Rubble", "Stone_Ashlar",
})
NO_ALPHA_DIFFUSE = frozenset({"T_Paper_Lantern_D", "T_Paper_Lantern_Red_D", "T_Paper_Plain_D"})


def texture_revision(name):
    slot = name.removeprefix("T_").rsplit("_", 1)[0] if name.startswith("T_") else ""
    return OVERRIDE_REVISION if (slot in CAP_1K or name in NO_ALPHA_DIFFUSE) else REVISION


def wanted():
    """(asset name, kind). Kinds: colour, cutout, normal, mask, bc7, table."""
    for slot, row in SLOTS.items():
        if slot not in NO_TEXTURE:
            yield f"T_{slot}_D", "cutout" if row["master"] in ("Leaf", "Paper") else "colour"
            yield f"T_{slot}_N", "normal"
            yield f"T_{slot}_ORM", "mask"
    for name in EXTRA_SETS:
        yield from ((f"T_{name}_D", "colour"), (f"T_{name}_N", "normal"), (f"T_{name}_ORM", "mask"))
    for name, kind in SHARED.items():
        yield f"T_SJ_{name}", kind.lower().rstrip("s").replace("mask", "mask")


def settings(tex, kind, name=""):
    cs = ue.TextureCompressionSettings
    no_alpha = name in NO_ALPHA_DIFFUSE
    compression = cs.TC_DEFAULT if no_alpha else {
        "colour": cs.TC_BC7, "cutout": cs.TC_BC7, "normal": cs.TC_NORMALMAP, "mask": cs.TC_MASKS, "bc7": cs.TC_BC7,
        "table": cs.TC_VECTOR_DISPLACEMENTMAP,
    }[kind]
    slot = name.removeprefix("T_").rsplit("_", 1)[0] if name.startswith("T_") else ""
    tex.set_editor_property("srgb", kind in ("colour", "cutout"))
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("compression_no_alpha", no_alpha)
    tex.set_editor_property("max_texture_size", 1024 if slot in CAP_1K else 0)
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if kind == "normal" else
                            ue.TextureGroup.TEXTUREGROUP_WORLD)
    tex.set_editor_property("virtual_texture_streaming", False)
    if kind == "table":                                           # numbers, read cell by cell
        tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("filter", ue.TextureFilter.TF_NEAREST)
        tex.set_editor_property("never_stream", True)
    if kind == "cutout":                                          # hold leaf coverage as the mips shrink
        v = ue.Vector4()
        v.import_text("(X=0.0,Y=0.0,Z=0.0,W=0.4)")
        tex.set_editor_property("alpha_coverage_thresholds", v)


def main():
    tasks, meta = [], {}
    for name, kind in wanted():
        src = STAGE / "Textures" / f"{name}.png"
        if not src.is_file():
            raise RuntimeError(f"Missing staged texture {src.name}. Run surface/build_textures.py")
        key = texture_revision(name) + kind + hashlib.sha1(src.read_bytes()).hexdigest()
        path = f"{DEST}/{name}"
        old = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
        if old and EAL.get_metadata_tag(old, "SJSource") == key:
            continue
        task = ue.AssetImportTask()
        for k, v in dict(filename=str(src), destination_path=DEST, destination_name=name, automated=True, replace_existing=True,
                         save=False).items():
            task.set_editor_property(k, v)
        if hasattr(ue, "TextureFactory"):
            task.set_editor_property("factory", ue.TextureFactory())
        tasks.append(task)
        meta[path] = (key, kind, name)
    if tasks:
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for path, (key, kind, name) in meta.items():
        tex = EAL.load_asset(path)
        if not isinstance(tex, ue.Texture2D):
            raise RuntimeError(f"Import failed: {path}")
        settings(tex, kind, name)
        EAL.set_metadata_tag(tex, "SJSource", key)
        if not EAL.save_loaded_asset(tex, only_if_is_dirty=False):
            raise RuntimeError(f"Save failed: {path}")
    ue.log(f"[SJS] textures imported {len(meta)}, unchanged {sum(1 for _ in wanted()) - len(meta)}")
