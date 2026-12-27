"""Replace the practical lights of the saved map from the present tables. Everything else stays as assembled."""
import unreal as ue

import assemble
import tables
from ue_util import MAP, ensure_sublevels_loaded, log


def main():
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    ensure_sublevels_loaded()
    data, problems = tables.read()
    if problems:
        raise RuntimeError(f"Refusing to relight: {len(problems)} table faults")
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if str(a.get_folder_path()).startswith("Lights/")]
    actors.destroy_actors(old)
    world = assemble.world()
    if hasattr(ue, "MurimCityAssemblyLibrary"):
        ue.MurimCityAssemblyLibrary.set_current_level_to_persistent(world)
    assemble.lights(data["lights"])
    assemble.paper_lets_light_through()
    if hasattr(ue, "MurimCityAssemblyLibrary") and not ue.MurimCityAssemblyLibrary.save_streaming_sublevels(world):
        raise RuntimeError("Sublevel save failed")
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level():
        raise RuntimeError("Map save failed")
    log(f"replaced {len(old)} lights")
