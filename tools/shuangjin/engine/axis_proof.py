"""Prove the axis contract on SM_AxisProof (built by axis_mesh.py): scale, mirroring, winding, normals, colour, hull, yaw."""
from __future__ import annotations

import math
import os

import unreal as ue

import import_assets
from ue_util import MESHES, load, log


def main():
    os.environ["SJX_GROUPS"], os.environ["SJX_FORCE"] = "Proof", "1"
    import_assets.main()
    mesh = load(MESHES + "/Proof/SM_AxisProof")
    results = []

    def expect(name, ok, detail):
        results.append(ok)
        (ue.log if ok else ue.log_error)(f"[SJX] axis {name}: {'PASS' if ok else 'FAIL'} {detail}")

    box = mesh.get_bounding_box()
    expect("bounds", all(abs(a - b) < .5 for a, b in zip(
        (box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z), (-20, -500, 0, 300, 20, 700))),
        f"min {box.min} max {box.max}")

    data = ue.DynamicMesh()
    ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(
        mesh, data, ue.GeometryScriptCopyMeshFromAssetOptions(), ue.GeometryScriptMeshReadLOD())
    queries = ue.GeometryScript_MeshQueries
    area, volume = queries.get_mesh_volume_area(data)
    expect("winding", volume > 0, f"signed volume {volume / 1e6:.3f} m3 (positive means faces point outwards)")
    # Shading normals must agree with the winding, and painted weights must survive the trip.
    agree, total, weights = 0, data.get_triangle_count(), set()
    for tid in range(total):
        face = queries.get_triangle_face_normal(data, tid)[0]
        normals = [v for v in queries.get_triangle_normals(data, tid) if isinstance(v, ue.Vector)]
        agree += len(normals) == 3 and all(face.dot(v) > .4 for v in normals)
        for c in queries.get_triangle_vertex_colors(data, tid):
            if isinstance(c, ue.LinearColor) and c.b > .5:
                weights.add((round(c.r, 2), round(c.g, 2), round(c.b, 2), round(c.a, 2)))
    expect("normals", agree == total, f"{agree}/{total} triangles agree")
    # The copy re-encodes to sRGB, so these numbers are the stored bytes that the VertexColor node returns.
    expect("colour", weights == {(.5, 0, 1, .25)}, f"painted (0.5, 0, 1, 0.25) arrives as {weights}")
    expect("hull", ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem).get_convex_collision_count(mesh) == 1, "1 convex")

    # Yaw +90 is clockwise from above: the +x arm (east) must point south, which is +Y in Unreal.
    actor = ue.get_editor_subsystem(ue.EditorActorSubsystem).spawn_actor_from_class(
        ue.StaticMeshActor, ue.Vector(1000, 0, 0), ue.Rotator(yaw=90))
    actor.static_mesh_component.set_static_mesh(mesh)
    centre, extent = actor.get_actor_bounds(False)
    top = centre.y + extent.y
    expect("yaw", math.isclose(top, 300, abs_tol=1), f"arm reaches Y {top:.1f} with yaw 90")
    # The east arm at yaw 90 occupies X 1000 +- 20 while the north fin (Blender +y) now points east.
    expect("fin", math.isclose(centre.x + extent.x, 1500, abs_tol=1), f"north fin reaches X {centre.x + extent.x:.1f}")
    ue.get_editor_subsystem(ue.EditorActorSubsystem).destroy_actor(actor)
    if not all(results):
        raise RuntimeError("axis contract broken")
