"""Replace practical lights and their dedicated lantern fixtures in the saved map."""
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
    if old and not actors.destroy_actors(old):
        raise RuntimeError("Could not remove all previous lighting actors")
    world = assemble.world()
    if hasattr(ue, "MurimCityAssemblyLibrary"):
        ue.MurimCityAssemblyLibrary.set_current_level_to_persistent(world)
    fixtures = [r for r in data["mesh"] if r["table"] == "rooms_lanterns"]
    if fixtures and assemble.meshes(fixtures, tables.manifest_rows(), None):
        raise RuntimeError("Could not place all lantern fixtures")
    assemble.lights(data["lights"])
    assemble.paper_lets_light_through()
    if hasattr(ue, "MurimCityAssemblyLibrary") and not ue.MurimCityAssemblyLibrary.save_streaming_sublevels(world):
        raise RuntimeError("Sublevel save failed")
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level():
        raise RuntimeError("Map save failed")
    log(f"replaced {len(old)} lights")
