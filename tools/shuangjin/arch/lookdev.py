"""Review renders for the building kit. Runs in Blender.  dcc.py blender tools/shuangjin/arch/lookdev.py <job.pickle>

A job is {"meshes": [Mesh..], "shots": [{out, eye, target, lens, size, sun, samples, ground}..]}, written by arch/shots.py.
Uses the shared preview renderer with materials that also show the painted vertex colour.
"""
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import bpy  # noqa: E402

from tools.shuangjin.common import preview  # noqa: E402


def materials():
    for mat in bpy.data.materials:
        if mat.get("twom"):
            continue
        mat["twom"] = 1
        tone = preview.TONES.get(mat.name, (.06, .1, .03))
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Roughness"].default_value = .62 if mat.name.startswith("Tile") else .78
        col = nt.nodes.new("ShaderNodeVertexColor")
        col.layer_name = "Col"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(col.outputs["Color"], sep.inputs[0])
        base = nt.nodes.new("ShaderNodeRGB")
        base.outputs[0].default_value = (*tone, 1)
        last = base.outputs[0]
        worn = tuple(min(1, c * 1.9 + .015) for c in tone) if not mat.name.startswith("Plaster") else (.17, .15, .125)
        for ch, target, k in ((0, tuple(c * .30 for c in tone), .8), (1, worn, .75), (2, (.055, .075, .02), .75)):
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = k
            nt.links.new(sep.outputs[ch], mul.inputs[0])
            nt.links.new(mul.outputs[0], mix.inputs[0])
            nt.links.new(last, mix.inputs[6])
            mix.inputs[7].default_value = (*target, 1)
            last = mix.outputs[2]
        nt.links.new(last, bsdf.inputs["Base Color"])


preview._materials = materials

if __name__ == "__main__":
    job = pickle.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_bytes())
    for me in job["meshes"]:
        me.to_object()
    for s in job["shots"]:
        s = dict(s)
        preview.shoot([], s.pop("out"), s.pop("eye"), s.pop("target"), **s)
