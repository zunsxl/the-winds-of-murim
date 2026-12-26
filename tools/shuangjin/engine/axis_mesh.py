"""Blender step of the axis proof: one asymmetric mesh and one box with an offset collision hull.

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/engine/axis_mesh.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.meshkit import Mesh, write_manifest  # noqa: E402

# Arrow along +x, tall fin at the +y (north) end, so every axis has a different length and both handedness errors show.
m = Mesh("SM_AxisProof")
m.box((1.5, 0, 0.25), (3.0, 0.4, 0.5), "Stone_Pale", bevel=0.02, color=(1, 0, 0, 0))      # reaches x = 3.0
m.box((0, 2.5, 0.5), (0.4, 5.0, 1.0), "Timber_Dark", bevel=0.02, color=(0, 1, 0, 0))      # reaches y = 5.0
m.box((0, 0, 3.5), (0.3, 0.3, 7.0), "Lacquer_Cinnabar", bevel=0.02, color=(0.5, 0, 1, 0.25))  # reaches z = 7.0
m.hull_box((0, 2.5, 0.5), (0.4, 5.0, 1.0))
write_manifest("Proof", [m.export("Proof")])
print("AXIS MESH OK")
