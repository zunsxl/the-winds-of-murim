"""Check straight runs against actual collision. Only this part of the bake runs in Unreal."""
from __future__ import annotations

import json

from .survey import WORK


def main():
    import unreal
    from ue_util import MAP, ensure_sublevels_loaded, log

    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    ensure_sublevels_loaded()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    routes = json.loads((WORK / "candidates.json").read_text(encoding="utf-8"))
    points, pending = routes["points"], routes["runs"]
    passed, failed = [], []
    while pending:
        ids = sorted({path[k] for path in pending for k in (0, -1)})
        order = {row: i for i, row in enumerate(ids)}
        vectors = [unreal.Vector(*points[str(row)]) for row in ids]
        runs = [unreal.IntPoint(order[p[0]], order[p[-1]]) for p in pending]
        blocked = set(unreal.MurimCityAssemblyLibrary.check_footpath_runs(world, vectors, runs))
        if -1 in blocked:
            raise RuntimeError("No world for body sweeps")
        log(f"Footpaths: {len(pending)} runs swept both ways, {len(blocked)} need a closer look")
        retry = []
        for i, path in enumerate(pending):
            if i not in blocked:
                passed.append([path[0], path[-1]])
            elif len(path) == 2:
                failed.append(path)
            else:
                # Refine a corner along the measured walk. Never accept a failing straight line.
                mid = len(path) // 2
                retry.extend((path[:mid + 1], path[mid:]))
        pending = retry
    (WORK / "sweeps.json").write_text(json.dumps(dict(passed=passed, failed=failed)), encoding="utf-8")
    log(f"Footpath check complete: {len(passed)} clear, {len(failed)} impassable")


def check(ground, paths, passages):
    from tools.shuangjin.common.frame import ROOT
    from tools.shuangjin.engine.run import TEMPLATE, launch

    runs = paths + [[int(a), int(b)] for a, b in passages]
    ids = sorted({i for run in runs for i in run})
    points = {i: ground.xyz[i].round(2).tolist() for i in ids}
    (WORK / "candidates.json").write_text(json.dumps(dict(points=points, runs=runs)), encoding="utf-8")
    session = ROOT / "tools/shuangjin/engine/session.py"
    code = launch([TEMPLATE, f"-ExecutePythonScript={session.as_posix()}", "-unattended", "-nop4", "-nosplash",
                   "-nosound", "-nullrhi", "-stdout", "-FullStdOutLogOutput"], "footpath_sweeps.log",
                  {"SJX_STEPS": "tools.shuangjin.navigation.check_runs", "PYTHONDONTWRITEBYTECODE": "1"},
                  success="[SJX] Footpath check complete")
    if code:
        raise RuntimeError("Could not check the footpaths in the saved city")
    return json.loads((WORK / "sweeps.json").read_text(encoding="utf-8"))
