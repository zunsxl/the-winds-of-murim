"""Wave 2 modular per-sub-zone plugin registry for Shuangjin D2 (DEC-137)."""

from __future__ import annotations

import importlib
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SUBZONES: Tuple[str, ...] = ("a", "b", "c", "d", "e")

# Protected D2 stall/scene IDs (ArtSource/Shuangjin/CITY_PROGRESS.md, DEC-134).
PROTECTED_D2_IDS = frozenset(
    {f"STL_D2_{n:03d}" for n in range(1, 54, 4)}
    | {f"STL_D2_{n:03d}_Stock" for n in range(1, 54, 4)}
    | {"SCN_D2_04", "SCN_D2_26"}
)

REQUIRED_ENTRY_POINTS: Tuple[str, ...] = (
    "build_meshes",
    "build_room_specs",
    "build_stall_and_scene_specs",
    "build_site_items",
    "get_cycles_cameras",
)


def get_subzone(name: str):
    key = name.strip().lower()
    if key not in SUBZONES:
        raise ValueError(f"Unknown D2 subzone {name!r}; expected one of {SUBZONES}")
    mod = importlib.import_module(f"regions.shuangjin.d2.subzone_{key}")
    for fn in REQUIRED_ENTRY_POINTS:
        if not callable(getattr(mod, fn, None)):
            raise ValueError(f"subzone_{key}.py missing required entry point {fn}()")
    return mod


def iter_subzones() -> Iterable[Tuple[str, Any]]:
    for key in SUBZONES:
        yield key, get_subzone(key)


def owned_stems(subzone_name: str, family: str) -> Tuple[str, ...]:
    mod = get_subzone(subzone_name)
    if family == "Connectives":
        return tuple(getattr(mod, "OWNED_CONNECTIVES", ()))
    if family == "Landmarks":
        return tuple(getattr(mod, "OWNED_LANDMARKS", ()))
    raise ValueError(f"Unsupported --subzone family {family!r}")


def translate_subzone_argv(argv: Sequence[str], family: str) -> List[str]:
    """Translate `--subzone <x>` into `--only <owned_stems...>` for Blender/CLI scripts."""
    items = list(argv)
    start = items.index("--") + 1 if "--" in items else 1
    head, tail = items[:start], items[start:]
    if "--subzone" not in tail:
        return items
    if "--only" in tail:
        raise ValueError("Cannot combine --subzone with --only")
    idx = tail.index("--subzone")
    if idx + 1 >= len(tail):
        raise ValueError("--subzone requires a value in {a, b, c, d, e}")
    subzone = tail[idx + 1]
    stems = owned_stems(subzone, family)
    if not stems:
        raise ValueError(f"D2 subzone {subzone!r} owns no {family} meshes")
    new_tail = tail[:idx] + ["--only", *stems] + tail[idx + 2 :]
    return head + new_tail


def dispatch_mesh_hook(m: Any, layout: Dict[str, Any], heights: Any = None, *, family: str) -> bool:
    """Invoke the owning sub-zone's build_meshes(ctx) hook if present; return True when handled."""
    stem = getattr(m, "stem", None) or m.row["variant"]
    for key, mod in iter_subzones():
        stems = owned_stems(key, family)
        if stem in stems:
            handled = bool(
                mod.build_meshes(
                    {
                        "mesh": m,
                        "stem": stem,
                        "layout": layout,
                        "heights": heights,
                        "family": family,
                        "subzone": key,
                    }
                )
            )
            if handled:
                return True
    return False


def collect_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Merge deterministic per-sub-zone room specs; reject duplicate space IDs."""
    merged: Dict[str, Any] = {}
    for key, mod in iter_subzones():
        specs = mod.build_room_specs(layout, bounds_probe) or {}
        for space_id, spec in specs.items():
            if space_id in merged:
                raise ValueError(f"Duplicate D2 room spec for {space_id} in subzone_{key}")
            merged[space_id] = spec
    return merged


def collect_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Merge per-sub-zone stall, scene, and ground-bearing specs while protecting frozen D2 IDs."""
    stalls: Dict[str, Any] = {}
    scenes: Dict[str, Any] = {}
    ground_bearings: Dict[str, Any] = {}
    for key, mod in iter_subzones():
        data = mod.build_stall_and_scene_specs(layout, terrain_probe) or {}
        for stall_id, spec in (data.get("stalls") or {}).items():
            if stall_id in PROTECTED_D2_IDS:
                raise ValueError(f"subzone_{key} may not override protected D2 stall {stall_id}")
            if stall_id in stalls:
                raise ValueError(f"Duplicate D2 stall spec for {stall_id} in subzone_{key}")
            stalls[stall_id] = spec
        for scene_id, spec in (data.get("scenes") or {}).items():
            if scene_id in PROTECTED_D2_IDS:
                raise ValueError(f"subzone_{key} may not override protected D2 scene {scene_id}")
            if scene_id in scenes:
                raise ValueError(f"Duplicate D2 scene spec for {scene_id} in subzone_{key}")
            scenes[scene_id] = spec
        for pitch_id, bearing in (data.get("ground_bearings") or {}).items():
            if pitch_id in PROTECTED_D2_IDS:
                raise ValueError(f"subzone_{key} may not override protected D2 bearing {pitch_id}")
            if pitch_id in ground_bearings:
                raise ValueError(f"Duplicate D2 ground bearing for {pitch_id} in subzone_{key}")
            ground_bearings[pitch_id] = bearing
    return {"stalls": stalls, "scenes": scenes, "ground_bearings": ground_bearings}


def apply_site_items(plan: Any) -> None:
    """Invoke build_site_items(plan) for all five D2 sub-zones in deterministic order."""
    for _, mod in iter_subzones():
        mod.build_site_items(plan)


def collect_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Collect locked Cycles critique cameras across all D2 sub-zones."""
    cameras: Dict[str, Dict[str, Any]] = {}
    for key, mod in iter_subzones():
        for cam_id, preset in (mod.get_cycles_cameras() or {}).items():
            if cam_id in cameras:
                raise ValueError(f"Duplicate Cycles camera {cam_id} in subzone_{key}")
            cameras[cam_id] = preset
    return cameras
