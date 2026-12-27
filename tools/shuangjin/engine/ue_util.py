"""Small Unreal editor helpers shared by the engine steps."""
import unreal as ue

from tools.shuangjin.common.frame import ROOT, STAGE  # noqa: F401  re-exported for the steps

CITY = "/Game/Shuangjin"
MESHES = CITY + "/Meshes"
MATERIALS = CITY + "/Materials"
FALLBACKS = CITY + "/Engine"
MAP = "/Game/Maps/L_ShuangjinCrossings"
DETAIL_MAP = "/Game/Maps/L_ShuangjinCrossings_Detail"
assets = ue.EditorAssetLibrary


def ensure_sublevels_loaded():
    """Force streaming sublevels loaded in the editor world for full-city inspection, shelter baking and probes."""
    lib = getattr(ue, "MurimCityAssemblyLibrary", None)
    if lib is not None and hasattr(lib, "ensure_streaming_sublevels_loaded"):
        world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        lib.ensure_streaming_sublevels_loaded(world)


def log(text):
    ue.log("[SJX] " + text)


def props(obj, **fields):
    for key, value in fields.items():
        obj.set_editor_property(key, value)


def load(path):
    asset = assets.load_asset(path)
    if asset is None:
        raise RuntimeError(f"Missing asset {path}")
    return asset


def exists(path):
    return assets.does_asset_exist(path)


def disk_file(path):
    return ROOT / "Content" / (path.removeprefix("/Game/") + ".uasset")


def retired_meshes(stock):
    """Imported meshes that no manifest lists any more. The axis proof mesh is a tool, not city stock."""
    listed = {f"{MESHES}/{row['group']}/{row['name']}" for row in stock.values()}
    found = (path.partition(".")[0] for path in assets.list_assets(MESHES, recursive=True, include_folder=False))
    return sorted(p for p in found if p not in listed and not p.startswith(MESHES + "/Proof/"))


def save(asset):
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")


def create(folder, name, cls, factory):
    path = f"{folder}/{name}"
    if exists(path):
        return load(path)
    asset = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, cls, factory)
    if asset is None:
        raise RuntimeError(f"Could not create {path}")
    return asset
