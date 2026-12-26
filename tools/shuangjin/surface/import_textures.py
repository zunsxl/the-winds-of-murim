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
EAL = ue.EditorAssetLibrary


def wanted():
    """(asset name, kind). Kinds: colour, cutout, normal, mask, bc7."""
    for slot, row in SLOTS.items():
        if slot not in NO_TEXTURE:
            yield f"T_{slot}_D", "cutout" if row["master"] in ("Leaf", "Paper") else "colour"
            yield f"T_{slot}_N", "normal"
            yield f"T_{slot}_ORM", "mask"
    for name in EXTRA_SETS:
        yield from ((f"T_{name}_D", "colour"), (f"T_{name}_N", "normal"), (f"T_{name}_ORM", "mask"))
    for name, kind in SHARED.items():
        yield f"T_SJ_{name}", kind.lower().rstrip("s").replace("mask", "mask")


def settings(tex, kind):
    cs = ue.TextureCompressionSettings
    tex.set_editor_property("srgb", kind in ("colour", "cutout"))
    tex.set_editor_property("compression_settings", {"colour": cs.TC_BC7, "cutout": cs.TC_BC7, "normal": cs.TC_NORMALMAP,
                                                     "mask": cs.TC_MASKS, "bc7": cs.TC_BC7}[kind])
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if kind == "normal" else
                            ue.TextureGroup.TEXTUREGROUP_WORLD)
    tex.set_editor_property("virtual_texture_streaming", False)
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
        key = REVISION + kind + hashlib.sha1(src.read_bytes()).hexdigest()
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
        meta[path] = (key, kind)
    if tasks:
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for path, (key, kind) in meta.items():
        tex = EAL.load_asset(path)
        if not isinstance(tex, ue.Texture2D):
            raise RuntimeError(f"Import failed: {path}")
        settings(tex, kind)
        EAL.set_metadata_tag(tex, "SJSource", key)
        if not EAL.save_loaded_asset(tex, only_if_is_dirty=False):
            raise RuntimeError(f"Save failed: {path}")
    ue.log(f"[SJS] textures imported {len(meta)}, unchanged {sum(1 for _ in wanted()) - len(meta)}")
