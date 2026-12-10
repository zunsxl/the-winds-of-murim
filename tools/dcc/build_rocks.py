#!/usr/bin/env python3
"""Headless Blender 5.2 processor for ART-007 Nanite karst cliffs, boulders & scree (DEC-057, PROC-003).

Loads displacement-sculpted Project-Original Raw3D meshes from ArtSource/Raw3D/Rocks/*.ply,
cleans topology & karst ridge crease normals, builds tight UCX_ convex collision hulls, and
exports binary FBX 7.4+ into Staging/Meshes/Rocks/:
  - SM_Rock_Cliff_01.fbx   (<= 22,000 tris, H 20.0 m, R <= 14.0 m, 1.2 m below origin, Nanite on)
  - SM_Rock_Cliff_02.fbx   (<= 22,000 tris, H 14.0 m, R <= 10.5 m, 1.0 m below origin, Nanite on)
  - SM_Rock_Boulder_01.fbx (<=  9,500 tris, H  3.2 m, R <=  3.4 m, 0.5 m below origin, Nanite on)
  - SM_Rock_Boulder_02.fbx (<=  9,500 tris, H  1.9 m, R <=  2.6 m, 0.5 m below origin, Nanite on)
  - SM_Rock_Scree_01.fbx   (<=  9,500 tris, H  3.5 m, R <=  6.5 m, 0.6 m below origin, Nanite on)
  - SM_Rock_Scree_02.fbx   (<=  9,500 tris, H  2.2 m, R <=  5.2 m, 0.5 m below origin, Nanite on)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import export_raw3d_solid_fbx, parse_script_args

REPO_ROOT = SCRIPT_DIR.parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all 6 ART-007 Nanite rock FBXs from ArtSource/Raw3D/Rocks/.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Rocks")
    parser.add_argument("--raw3d-dir", default=str(REPO_ROOT / "ArtSource" / "Raw3D" / "Rocks"))
    parser.add_argument("--seed", type=int, default=20260107)
    args = parser.parse_args(parse_script_args())

    out_dir = Path(args.output_dir)
    raw_dir = Path(args.raw3d_dir)

    specs = (
        ("Raw3D_Rock_Cliff_01.ply", "SM_Rock_Cliff_01", 22000, 48.0),
        ("Raw3D_Rock_Cliff_02.ply", "SM_Rock_Cliff_02", 22000, 48.0),
        ("Raw3D_Rock_Boulder_01.ply", "SM_Rock_Boulder_01", 9500, 46.0),
        ("Raw3D_Rock_Boulder_02.ply", "SM_Rock_Boulder_02", 9500, 46.0),
        ("Raw3D_Rock_Scree_01.ply", "SM_Rock_Scree_01", 9500, 45.0),
        ("Raw3D_Rock_Scree_02.ply", "SM_Rock_Scree_02", 9500, 45.0),
    )
    for ply_name, mesh_name, max_tris, crease_deg in specs:
        export_raw3d_solid_fbx(
            ply_path=raw_dir / ply_name,
            mesh_name=mesh_name,
            output_path=out_dir / f"{mesh_name}.fbx",
            max_tris=max_tris,
            with_collision=True,
            crease_deg=crease_deg,
        )
        print(f"[ART-007] Exported {mesh_name}.fbx from ArtSource/Raw3D/Rocks/{ply_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
