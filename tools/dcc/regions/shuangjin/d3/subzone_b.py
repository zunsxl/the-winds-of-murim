"""Thin read-only compatibility facade for legacy D3 subzone_b callers (DEC-153).

Canonical D3 ownership lives in subzone_guild_west, subzone_customs_ave,
subzone_silver_exchange, and subzone_east_quarter.
"""

from __future__ import annotations

from regions.shuangjin.d3 import (
    subzone_customs_ave as _customs_ave,
    subzone_east_quarter as _east_quarter,
    subzone_silver_exchange as _silver_exchange,
)

SUBZONE_ID = "b"
OWNED_CONNECTIVES = ("SM_Conn_Paifang_07", "SM_Conn_MasonryRetain_09")
OWNED_LANDMARKS = ("SM_Landmark_PortGuildhall_Ext", "SM_Landmark_PortGuildhall_Int")
GUILD = _silver_exchange.GUILD

_LEGACY_STALLS = frozenset(
    {f"STL_D3_{n:03}" for n in range(2, 17, 2)} | {f"STL_D3_{n:03}" for n in range(20, 27)}
)
_LEGACY_SCENES = frozenset({f"SCN_D3_{n:02}" for n in range(18, 29)})


def build_meshes(ctx):
    if ctx["stem"] not in OWNED_CONNECTIVES + OWNED_LANDMARKS:
        return False
    return _silver_exchange.build_meshes(ctx)


def build_room_specs(layout, bounds_probe=None):
    east_lots = {
        r["id"]
        for r in layout["Lots"]
        if r["id"].startswith("BLD_D3_") and r["centerCm"][0] > 0
    } | {GUILD}
    merged = {}
    for mod in (_customs_ave, _silver_exchange, _east_quarter):
        merged.update(mod.build_room_specs(layout, bounds_probe))
    return {s["id"]: merged[s["id"]] for s in layout["Spaces"] if s["buildingId"] in east_lots and s["id"] in merged}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    se = _silver_exchange.build_stall_and_scene_specs(layout, terrain_probe)
    eq = _east_quarter.build_stall_and_scene_specs(layout, terrain_probe)
    ca = _customs_ave.build_stall_and_scene_specs(layout, terrain_probe)
    stalls = {k: v for src in (se, eq, ca) for k, v in src["stalls"].items() if k in _LEGACY_STALLS}
    scenes = {k: v for src in (se, eq, ca) for k, v in src["scenes"].items() if k in _LEGACY_SCENES}
    return {"stalls": stalls, "scenes": scenes, "ground_bearings": {}}


def build_site_items(plan):
    _silver_exchange.apply_exchange_site_items(plan)


def get_cycles_cameras():
    return {k: v for k, v in _silver_exchange.get_cycles_cameras().items() if k != "Seal"}
