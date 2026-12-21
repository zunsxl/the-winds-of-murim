"""Thin read-only compatibility facade for legacy D3 subzone_a callers (DEC-153).

Canonical D3 ownership lives in subzone_guild_west, subzone_customs_ave,
subzone_silver_exchange, and subzone_east_quarter.
"""

from __future__ import annotations

from regions.shuangjin.d3 import (
    subzone_customs_ave as _customs_ave,
    subzone_guild_west as _guild_west,
    subzone_silver_exchange as _silver_exchange,
)

SUBZONE_ID = "a"
OWNED_CONNECTIVES = ("SM_Conn_CivicFocal_03", "SM_Conn_OverheadSpan_03")
OWNED_LANDMARKS = ()

_LEGACY_STALLS = frozenset({"STL_D3_017", "STL_D3_018", "STL_D3_019"})
_LEGACY_SCENES = frozenset({"SCN_D3_08", "SCN_D3_15", "SCN_D3_16", "SCN_D3_17"})


def build_meshes(ctx):
    stem = ctx["stem"]
    if stem == "SM_Conn_OverheadSpan_03":
        return _customs_ave.build_meshes(ctx)
    if stem == "SM_Conn_CivicFocal_03":
        return _silver_exchange.build_meshes(ctx)
    return False


def build_room_specs(layout, bounds_probe=None):
    west_lots = {
        r["id"]
        for r in layout["Lots"]
        if r["kind"] == "Modular" and r["districtId"].startswith("D3_") and r["centerCm"][0] < 0
    }
    merged = {}
    for mod in (_guild_west, _customs_ave, _silver_exchange):
        merged.update(mod.build_room_specs(layout, bounds_probe))
    return {s["id"]: merged[s["id"]] for s in layout["Spaces"] if s["buildingId"] in west_lots and s["id"] in merged}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    gw = _guild_west.build_stall_and_scene_specs(layout, terrain_probe)
    ca = _customs_ave.build_stall_and_scene_specs(layout, terrain_probe)
    stalls = {k: v for src in (gw, ca) for k, v in src["stalls"].items() if k in _LEGACY_STALLS}
    scenes = {k: v for src in (gw, ca) for k, v in src["scenes"].items() if k in _LEGACY_SCENES}
    bearings = dict(gw.get("ground_bearings") or {})
    bearings.update(ca.get("ground_bearings") or {})
    return {"stalls": stalls, "scenes": scenes, "ground_bearings": bearings}


def build_site_items(plan):
    _guild_west.build_site_items(plan)
    _customs_ave.build_site_items(plan)
    _silver_exchange.apply_guild_seal_site_items(plan)


def get_cycles_cameras():
    cams = {}
    cams.update(_guild_west.get_cycles_cameras())
    cams.update(_customs_ave.get_cycles_cameras())
    se_cams = _silver_exchange.get_cycles_cameras()
    if "Seal" in se_cams:
        cams["Seal"] = se_cams["Seal"]
    return cams
