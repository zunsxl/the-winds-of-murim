"""List every piece of first-pass equipment per person and draw a numbered picture.

    python -B slot.py blender costume_catalog.py -- --ids 24
    python -B costume_catalog.py --ids 24          (draws the numbers, no Blender)

The reading goes to the "catalog" key of cast/<NN>/costume.json and the picture
to Saved/ShuangjinR2/costume/catalog/<NN>.jpg. Other keys of the JSON are kept.
"""
import argparse
import colorsys
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

OUT = core.WORK / 'costume' / 'catalog'
SLOTS = {
    'back': 'load on the back', 'harness': 'modern webbing brace', 'belt_l': 'hangs from the left belt',
    'belt_r': 'hangs from the right belt', 'hip_l': 'hangs at the left hip', 'hip_r': 'hangs at the right hip',
    'head': 'hair ornament', 'cape': 'straw laid over the rain cape',
}
PURPOSE = {
    'Folded saddle tie': 'spacer that held the load off the back', 'Sash bearing': 'spacer block on the sash',
    'Bound seat': 'binding of the spacer block', 'Harness saddle': 'spacer block behind the shaft',
    'Hide bolster': 'spacer block behind the haft', 'Saddle': 'spacer block behind the shaft',
    'Rack crosspiece': 'rack beam, stands off the back', 'Padded pack rail': 'rail between pack and back',
    'Quilted bearing pad': 'pad between pack and back', 'Coopered load pad': 'pad between barrel and back',
    'Bent bronze keeper': 'modern slider', 'Keeper bar': 'modern slider', 'Tongue': 'modern slider',
    'Belt keeper': 'flat tab over the sash', 'Turned tab': 'flat tab over the sash',
    'Belt tongue': 'flat tab over the sash', 'Turned leather': 'flat tab over the sash',
    'Ring lashing': 'cord from tab to ring', 'Slack thong': 'cord from ring to prop',
}


def srgb(c):
    c = max(0., min(1., c))
    return round(255 * (12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055))


def update(i, **values):
    """Merge keys into cast/<NN>/costume.json."""
    path = core.CAST / f'{i:02d}' / 'costume.json'
    data = core.settings(i, 'costume')
    data.update(values)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=1, ensure_ascii=False)
    path.write_text(text + '\n', encoding='utf-8', newline='\n')


def survey(ctx):
    import numpy as np
    import strip
    names = strip.label(ctx)
    mesh = ctx.gear.data
    v = core.vertices(ctx.gear)
    dye = np.empty(4 * len(v), 'f')
    mesh.color_attributes['Dye'].data.foreach_get('color', dye)
    dye = dye.reshape(-1, 4)
    piece = np.empty(len(v), 'i')
    mesh.attributes['Piece'].data.foreach_get('value', piece)
    slot = np.zeros(len(v), 'i')
    for poly in mesh.polygons:
        slot[list(poly.vertices)] = poly.material_index
    rows = {}
    for number, full in enumerate(dict.fromkeys(names), 1):
        where, name = full.split('/')
        ids = [k for k, n in enumerate(names) if n == full]
        mask = np.isin(piece, ids)
        low, high = v[mask].min(axis=0), v[mask].max(axis=0)
        rows[full] = {
            'number': number, 'islands': len(ids), 'purpose': PURPOSE.get(name, SLOTS.get(where, 'unknown')),
            'modern': name in strip.MODERN,
            'material': mesh.materials[int(np.bincount(slot[mask]).argmax())].name.replace('M_SJ_', ''),
            'dye': ''.join(f'{srgb(float(c)):02X}' for c in np.median(dye[mask], axis=0)[:3]),
            'centre': [round(float(c), 3) for c in (low + high) / 2],
            'size': [round(float(c), 3) for c in high - low]}
    return rows, piece, names


def shoot(ctx, rows, piece, names):
    import bpy
    import numpy as np
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    import studio
    import views
    scene = views.lights(ctx, 12)
    clay = bpy.data.materials.new('Clay')
    clay.use_nodes = True
    clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.30, .30, .31, 1.)
    for obj in (ctx.body, ctx.fibres):
        if obj:
            for k in range(len(obj.data.materials)):
                obj.data.materials[k] = clay
    paint = bpy.data.materials.new('Numbered')
    paint.use_nodes = True
    node = paint.node_tree.nodes.new('ShaderNodeVertexColor')
    node.layer_name = 'Dye'
    paint.node_tree.links.new(node.outputs[0], paint.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    mesh = ctx.gear.data
    for k in range(len(mesh.materials)):
        mesh.materials[k] = paint
    colour = np.ones((len(piece), 4), 'f')
    for k, full in enumerate(names):
        n = rows[full]['number']
        colour[piece == k, :3] = colorsys.hsv_to_rgb(n * .381966 % 1., .72, .82 - .3 * (n % 3 == 0))
    mesh.color_attributes['Dye'].data.foreach_set('color', colour.ravel())
    bpy.context.view_layer.update()
    posed = ctx.gear.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    v = np.empty(3 * len(piece), 'f')
    posed.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    marks = {}
    OUT.mkdir(parents=True, exist_ok=True)
    for angle in (0, 180):
        # Close enough to read a buckle: the equipment fills the frame.
        low, high = v.min(axis=0), v.max(axis=0)
        span = max(high[2] - low[2], (high[0] - low[0]), .5) * 1.12
        studio.photo(scene, OUT / f'{ctx.p.i:02d}_{angle:03d}.png', tuple((low + high) / 2), 6., angle, 6., 1300, 1300, span)
        marks[angle] = {}
        for full, row in rows.items():
            first = names.index(full)
            q = world_to_camera_view(scene, scene.camera, Vector(v[piece == first].mean(axis=0)))
            marks[angle][full] = [round(q.x * 1300), round((1. - q.y) * 1300), round(q.z, 3)]
    (OUT / f'{ctx.p.i:02d}.json').write_text(json.dumps(marks))


def draw(i):
    """Numbers and a legend over the two renders."""
    from PIL import Image, ImageDraw, ImageFont
    rows = core.settings(i, 'costume')['catalog']
    marks = json.loads((OUT / f'{i:02d}.json').read_text())
    big, small = ImageFont.load_default(19), ImageFont.load_default(15)
    board = Image.new('RGB', (3000, 1300), (24, 27, 29))
    pen = ImageDraw.Draw(board)
    for k, angle in enumerate(('0', '180')):
        im = Image.open(OUT / f'{i:02d}_{int(angle):03d}.png').convert('RGBA')
        board.paste(Image.alpha_composite(Image.new('RGBA', im.size, (120, 126, 126, 255)), im).convert('RGB'), (k * 1300, 0))
        # Numbers stand in the two margins, in the order of their height, with a line to the piece.
        order = sorted(marks[angle].items(), key=lambda m: m[1][0])
        half = len(order) // 2
        for side, column in ((0, order[:half]), (1, order[half:])):
            column.sort(key=lambda m: m[1][1])
            gap = min(40, 1240 // max(1, len(column)))
            y0 = min(max(30, column[0][1][1] - 60), 1270 - gap * len(column)) if column else 0
            for n, (full, (x, y, _)) in enumerate(column):
                at = (k * 1300 + (34 if side == 0 else 1266), y0 + gap * n)
                pen.line([at, (k * 1300 + x, y)], fill=(255, 236, 150), width=1)
                pen.ellipse([k * 1300 + x - 3, y - 3, k * 1300 + x + 3, y + 3], fill=(255, 236, 150))
                pen.text(at, str(rows[full]['number']), font=big, fill=(255, 255, 255),
                         stroke_width=4, stroke_fill=(0, 0, 0), anchor='mm')
    pen.text((2612, 10), f'{i:02d} {core.person(i).key}', font=big, fill=(240, 236, 220))
    for n, (full, row) in enumerate(rows.items()):
        pen.text((2612, 44 + 22 * n), f"{row['number']:>3} {full} x{row['islands']}", font=small,
                 fill=(236, 130, 100) if row['modern'] else (214, 214, 206))
    board.save(OUT / f'{i:02d}.jpg', quality=88)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    args = ap.parse_args(argv)
    try:
        import bpy  # noqa: F401
    except ImportError:
        for i in args.ids:
            draw(i)
        return
    import studio
    studio.setup()
    for i in args.ids:
        ctx = core.open_person(i)
        rows, piece, names = survey(ctx)
        update(i, catalog=rows)
        shoot(ctx, rows, piece, names)
        print('CATALOG', i, len(rows), 'groups', len(names), 'islands', flush=True)


if __name__ == '__main__':
    main()
