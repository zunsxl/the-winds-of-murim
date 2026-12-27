"""Unreal step: look at the materials on the real city map, unlit by the runtime. The map is opened and never saved.

Views come from engine/views.py, weather and light from swatches.py. PNGs go to Saved/Previews/surface/city.
"""
import importlib.util
import os

import unreal as ue

from tools.shuangjin.common.frame import ROOT
from tools.shuangjin.common.frame import ue as to_ue
from tools.shuangjin.surface import swatches

MAP = "/Game/Maps/L_ShuangjinCrossings"


def views():
    spec = importlib.util.spec_from_file_location("sj_views", ROOT / "tools/shuangjin/engine/views.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.VIEWS, mod.EYE


class City(swatches.Stage):
    def __init__(self):
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        self.world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        by = {}
        for a in self.actors.get_all_level_actors():
            by.setdefault(a.get_class().get_name(), []).append(a)
        suns = by.get("DirectionalLight", [])
        self.sun = next(a for a in suns if "MurimSun" in {str(t) for t in a.tags}).light_component
        for a in suns:
            if a.light_component != self.sun:
                a.light_component.set_intensity(0)
        self.sky = by["SkyLight"][0].light_component
        self.sky.set_editor_property("real_time_capture", False)
        self.sky.set_editor_property("source_type", ue.SkyLightSourceType.SLS_CAPTURED_SCENE)
        for name in ("VolumetricCloud", "ExponentialHeightFog", "LocalFogVolume", "NiagaraActor"):
            for a in by.get(name, []):
                self.actors.destroy_actor(a)
        for a in by.get("StaticMeshActor", []):
            if a.get_actor_label().startswith("NightDome"):
                self.actors.destroy_actor(a)
        self.lamps = []
        for a in self.actors.get_all_level_actors():
            for c in a.get_components_by_class(ue.LocalLightComponent):
                c.set_visibility(False)
        self.camera()
        self.dome = self.overcast()


def main():
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError("Could not open the city map")
    lib = getattr(ue, "MurimCityAssemblyLibrary", None)
    if lib is not None and hasattr(lib, "ensure_streaming_sublevels_loaded"):
        lib.ensure_streaming_sublevels_loaded(ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world())
    out = swatches.OUT.parent / "city"
    out.mkdir(parents=True, exist_ok=True)
    s = City()
    s.out = out
    table, eye = views()
    pick = [x for x in os.environ.get("SJS_VIEWS", "").split(",") if x] or ["SJ-03-mid", "inspection-yard", "SJ-02-3-out", "wharf-quay"]
    pick = [x for x in pick if x in table]
    swatches.hold_textures()
    ue.SystemLibrary.execute_console_command(s.world, "Editor.AsyncAssetCompilationFinishAll")
    for state in [x for x in os.environ.get("SJS_STATES", "").split(",") if x] or ["rain", "dry"]:
        s.state(state)
        yield from s.settle(first=140)
        for name in pick:
            e, so, h, le, ls, lh = table[name]
            yield from s.shoot(f"{name}-{state}", to_ue(e, so, h + eye), to_ue(le, ls, lh), 74.0)
    ue.EditorAssetLibrary.delete_directory(swatches.TMP)
