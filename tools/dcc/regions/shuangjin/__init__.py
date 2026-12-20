"""Unified six-district (d1-d6) modular Wave 2 plugin registry for Shuangjin Proper (DEC-147)."""

from __future__ import annotations

import importlib
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Sequence, Tuple

DISTRICTS: Tuple[str, ...] = ("d1", "d2", "d3", "d4", "d5", "d6")

REQUIRED_ENTRY_POINTS: Tuple[str, ...] = (
    "build_meshes",
    "build_room_specs",
    "build_stall_and_scene_specs",
    "build_site_items",
    "get_cycles_cameras",
)


class DistrictRegistry:
    """Reusable per-district Wave 2 plugin dispatcher with protected-ID and frozen-FBX guards."""

    def __init__(
        self,
        district_num: int,
        subzones: Tuple[str, ...],
        protected_ids: FrozenSet[str],
        frozen_fbxs: FrozenSet[str],
        *,
        allow_bare_subzone: bool = False,
        baseline_stalls: Optional[Dict[str, str]] = None,
        baseline_scenes: Optional[Dict[str, str]] = None,
    ) -> None:
        self.district_num = district_num
        self.prefix = f"d{district_num}"
        self.subzones = subzones
        self.protected_ids = protected_ids
        self.frozen_fbxs = frozen_fbxs
        self.allow_bare_subzone = allow_bare_subzone
        self.baseline_stalls = dict(baseline_stalls or {})
        self.baseline_scenes = dict(baseline_scenes or {})

    def matches_flag(self, raw_subzone: str) -> bool:
        key = raw_subzone.strip().lower()
        if key.startswith(f"{self.prefix}-"):
            return True
        return self.allow_bare_subzone and key in self.subzones

    def normalize_subzone(self, name: str) -> str:
        key = name.strip().lower()
        tag = f"{self.prefix}-"
        if key.startswith(tag):
            key = key[len(tag) :]
        if key not in self.subzones:
            expected = ", ".join(f"{self.prefix}-{s}" for s in self.subzones)
            raise ValueError(f"Unknown D{self.district_num} subzone {name!r}; expected one of {expected}")
        return key

    def get_subzone(self, name: str):
        key = self.normalize_subzone(name)
        mod = importlib.import_module(f"regions.shuangjin.{self.prefix}.subzone_{key}")
        for fn in REQUIRED_ENTRY_POINTS:
            if not callable(getattr(mod, fn, None)):
                raise ValueError(f"{self.prefix}/subzone_{key}.py missing required entry point {fn}()")
        return mod

    def iter_subzones(self) -> Iterable[Tuple[str, Any]]:
        for key in self.subzones:
            yield key, self.get_subzone(key)

    def owned_stems(self, subzone_name: str, family: str) -> Tuple[str, ...]:
        mod = self.get_subzone(subzone_name)
        if family == "Connectives":
            stems = tuple(getattr(mod, "OWNED_CONNECTIVES", ()))
        elif family == "Landmarks":
            stems = tuple(getattr(mod, "OWNED_LANDMARKS", ()))
        else:
            raise ValueError(f"Unsupported --subzone family {family!r}")
        forbidden = set(stems) & self.frozen_fbxs
        if forbidden:
            raise ValueError(
                f"D{self.district_num} subzone {subzone_name!r} may not own frozen FBX(s): {sorted(forbidden)}"
            )
        return stems

    def translate_subzone_argv(self, argv: Sequence[str], family: str) -> List[str]:
        items = list(argv)
        start = items.index("--") + 1 if "--" in items else 1
        head, tail = items[:start], items[start:]
        if "--subzone" not in tail:
            return items
        idx = tail.index("--subzone")
        if idx + 1 >= len(tail):
            raise ValueError(f"--subzone requires a value (e.g. {self.prefix}-{self.subzones[0]})")
        raw_subzone = tail[idx + 1]
        if not self.matches_flag(raw_subzone):
            return items
        if "--only" in tail:
            raise ValueError("Cannot combine --subzone with --only")
        stems = self.owned_stems(raw_subzone, family)
        if not stems:
            raise ValueError(f"D{self.district_num} subzone {raw_subzone!r} owns no {family} meshes")
        new_tail = tail[:idx] + ["--only", *stems] + tail[idx + 2 :]
        return head + new_tail

    def dispatch_mesh_hook(self, m: Any, layout: Dict[str, Any], heights: Any = None, *, family: str) -> bool:
        stem = getattr(m, "stem", None) or m.row["variant"]
        if stem in self.frozen_fbxs:
            return False
        for key, mod in self.iter_subzones():
            stems = self.owned_stems(key, family)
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

    def collect_room_specs(self, layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
        merged: Dict[str, Any] = {}
        for key, mod in self.iter_subzones():
            specs = mod.build_room_specs(layout, bounds_probe) or {}
            for space_id, spec in specs.items():
                if space_id in merged:
                    raise ValueError(f"Duplicate D{self.district_num} room spec for {space_id} in subzone_{key}")
                merged[space_id] = spec
        return merged

    def collect_stall_and_scene_specs(
        self, layout: Dict[str, Any], terrain_probe: Any = None
    ) -> Dict[str, Dict[str, Any]]:
        stalls: Dict[str, Any] = {}
        scenes: Dict[str, Any] = {}
        ground_bearings: Dict[str, Any] = {}
        for key, mod in self.iter_subzones():
            data = mod.build_stall_and_scene_specs(layout, terrain_probe) or {}
            for stall_id, spec in (data.get("stalls") or {}).items():
                if stall_id in self.protected_ids:
                    raise ValueError(
                        f"{self.prefix}/subzone_{key} may not override protected D{self.district_num} stall {stall_id}"
                    )
                if stall_id in stalls:
                    raise ValueError(f"Duplicate D{self.district_num} stall spec for {stall_id} in subzone_{key}")
                stalls[stall_id] = spec
            for scene_id, spec in (data.get("scenes") or {}).items():
                if scene_id in self.protected_ids:
                    raise ValueError(
                        f"{self.prefix}/subzone_{key} may not override protected D{self.district_num} scene {scene_id}"
                    )
                if scene_id in scenes:
                    raise ValueError(f"Duplicate D{self.district_num} scene spec for {scene_id} in subzone_{key}")
                scenes[scene_id] = spec
            for pitch_id, bearing in (data.get("ground_bearings") or {}).items():
                if pitch_id in self.protected_ids:
                    raise ValueError(
                        f"{self.prefix}/subzone_{key} may not override protected D{self.district_num} bearing {pitch_id}"
                    )
                if pitch_id in ground_bearings:
                    raise ValueError(f"Duplicate D{self.district_num} ground bearing for {pitch_id} in subzone_{key}")
                ground_bearings[pitch_id] = bearing
        for stall_id, spec in self.baseline_stalls.items():
            stalls.setdefault(stall_id, spec)
        for scene_id, spec in self.baseline_scenes.items():
            scenes.setdefault(scene_id, spec)
        return {"stalls": stalls, "scenes": scenes, "ground_bearings": ground_bearings}

    def apply_site_items(self, plan: Any) -> None:
        for _, mod in self.iter_subzones():
            mod.build_site_items(plan)

    def collect_cycles_cameras(self) -> Dict[str, Dict[str, Any]]:
        cameras: Dict[str, Dict[str, Any]] = {}
        for key, mod in self.iter_subzones():
            for cam_id, preset in (mod.get_cycles_cameras() or {}).items():
                if cam_id in cameras:
                    raise ValueError(f"Duplicate D{self.district_num} Cycles camera {cam_id} in subzone_{key}")
                cameras[cam_id] = preset
        return cameras


DISTRICT_API_METHODS: Tuple[str, ...] = (
    "get_subzone",
    "iter_subzones",
    "owned_stems",
    "translate_subzone_argv",
    "dispatch_mesh_hook",
    "collect_room_specs",
    "collect_stall_and_scene_specs",
    "apply_site_items",
    "collect_cycles_cameras",
)


def install_district_api(module_globals: Dict[str, Any], registry: DistrictRegistry) -> List[str]:
    """Bind standard district registry functions onto a d{1..6} package module without boilerplate."""
    for method_name in DISTRICT_API_METHODS:
        module_globals[method_name] = getattr(registry, method_name)
    return list(DISTRICT_API_METHODS)


def get_district(name: str):
    key = name.strip().lower()
    if key not in DISTRICTS:
        raise ValueError(f"Unknown Shuangjin district {name!r}; expected one of {DISTRICTS}")
    return importlib.import_module(f"regions.shuangjin.{key}")


def iter_districts() -> Iterable[Tuple[str, Any]]:
    for key in DISTRICTS:
        yield key, get_district(key)


def all_frozen_fbxs() -> FrozenSet[str]:
    frozen: set[str] = set()
    for _, mod in iter_districts():
        frozen.update(getattr(mod, f"FROZEN_{mod.__name__.rsplit('.', 1)[1].upper()}_FBXS", ()))
    return frozenset(frozen)


def translate_subzone_argv(argv: Sequence[str], family: str) -> List[str]:
    """Translate `--subzone d{1..6}-<x>` (or legacy bare `a..e` for D2) into `--only <stems...>`."""
    items = list(argv)
    start = items.index("--") + 1 if "--" in items else 1
    tail = items[start:]
    if "--subzone" not in tail:
        return items
    idx = tail.index("--subzone")
    if idx + 1 >= len(tail):
        raise ValueError("--subzone requires a value (d1-a..d6-c or a..e)")
    raw = tail[idx + 1].strip().lower()
    if raw in ("a", "b", "c", "d", "e"):
        return get_district("d2").translate_subzone_argv(items, family)
    if "-" in raw:
        d_prefix = raw.split("-", 1)[0]
        if d_prefix in DISTRICTS:
            return get_district(d_prefix).translate_subzone_argv(items, family)
    raise ValueError(f"Unknown --subzone {tail[idx + 1]!r}; expected d1-a..d6-c or a..e")


def dispatch_mesh_hook(m: Any, layout: Dict[str, Any], heights: Any = None, *, family: str) -> bool:
    """Dispatch Connectives/Landmarks mesh hooks across all six Shuangjin districts."""
    stem = getattr(m, "stem", None) or m.row["variant"]
    if stem in all_frozen_fbxs():
        return False
    for _, mod in iter_districts():
        if mod.dispatch_mesh_hook(m, layout, heights, family=family):
            return True
    return False


def collect_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Merge per-sub-zone room specs across d1-d6; reject duplicate space IDs."""
    merged: Dict[str, Any] = {}
    for d_key, mod in iter_districts():
        for space_id, spec in mod.collect_room_specs(layout, bounds_probe).items():
            if space_id in merged:
                raise ValueError(f"Duplicate room spec across districts for {space_id} ({d_key})")
            merged[space_id] = spec
    return merged


def collect_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Merge per-sub-zone stall, scene, and ground-bearing specs across d1-d6."""
    merged: Dict[str, Dict[str, Any]] = {"stalls": {}, "scenes": {}, "ground_bearings": {}}
    for d_key, mod in iter_districts():
        data = mod.collect_stall_and_scene_specs(layout, terrain_probe)
        for bucket in ("stalls", "scenes", "ground_bearings"):
            for item_id, spec in (data.get(bucket) or {}).items():
                if item_id in merged[bucket]:
                    raise ValueError(f"Duplicate {bucket} override across districts: {item_id} ({d_key})")
                merged[bucket][item_id] = spec
    return merged


def apply_site_items(plan: Any) -> None:
    """Invoke apply_site_items(plan) across all six districts in deterministic order."""
    for _, mod in iter_districts():
        mod.apply_site_items(plan)


def collect_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Collect locked Cycles critique cameras across all six Shuangjin districts."""
    cameras: Dict[str, Dict[str, Any]] = {}
    for d_key, mod in iter_districts():
        for cam_id, preset in mod.collect_cycles_cameras().items():
            if cam_id in cameras:
                raise ValueError(f"Duplicate Cycles camera {cam_id} across districts ({d_key})")
            cameras[cam_id] = preset
    return cameras
