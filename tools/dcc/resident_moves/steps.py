"""Bring the levels of under.py into the game: how many steps each point of a resident goes back along the line of sight.

    python tools/dcc/resident_moves/under.py && python tools/dcc/resident_moves/steps.py       # after new levels, all of it
    python tools/dcc/resident_moves/steps.py table|import|verify                               # one part

The surfaces look the level up themselves, by the resident's number and the place of the vertex in the bind pose, in a texture
that all residents share. No mesh, no instance and no component holds anything. Points at one place share a level, so no seam opens.

    table    writes T_SJ2_Steps.png with the points of all three delivered detail levels. Needs SciPy (the previewer's Python)
    import   makes the texture asset. The surfaces need no rebuild: the length of a step and the size of each table are in the picture
    verify   reads every point of the 72 saved meshes back from Unreal, looks it up as the shader does, and writes steps.json

Beside its level each point has a gap: how many steps deeper the clothes near it lie. A patch would throw its shadow beside itself on
a coat that stands three steps behind it. So where shadows are drawn, a point goes that gap further back and the patch
throws its shadow from the coat.

The table is a perfect hash. A place on a grid of .05 mm gives a bucket, the bucket's number moves the place to a cell of its own.
A point within RIM of the next place on the grid is entered under both, because Unreal rounds to single precision.
"""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
UNDER = ROOT / 'Saved/ResidentMoves/under'
OUT = ROOT / 'Saved/ResidentMoves/steps'
PICTURE = OUT / 'T_SJ2_Steps.png'
TAKEN = OUT / 'levels'   # the levels that the table was made of, because under.py may write others meanwhile
RECORD = ROOT / 'Staging/Characters/Residents/steps.json'
CONTENT = ROOT / 'Content/Characters/Residents'
ASSET = '/Game/Characters/Residents/Textures/T_SJ2_Steps'
VENV = ROOT / 'Saved/ResidentMoves/venv/Scripts/python.exe'
GRID = 200              # places in a cm
RIM = .02               # of a place, 1 micrometre. Unreal keeps points to .2
WIDE = 2048             # texels in a row
SCALE = 16              # seven bits hold 16 (level + 1), so that 0 stays exactly 0, and the next five the gap in quarters of a step
MOST = 127 / SCALE - 1.
GAPS = 4                # to a step
DEEPEST = 31 / GAPS
AROUND = 5              # cells of CELL cm in which a layer looks for deeper ones
CELL = 3.
HEAD = 32               # texels before the first table. The first one holds the length of a step in micrometres
MASK = 0xffffffff


# The hash, the same as in resident_fits/aside.py ------------------------------------------------------------------------------

def stir(h):
    import numpy as np
    h = h ^ (h >> np.uint64(15))
    h = h * np.uint64(0x2c1b3c6d) & np.uint64(MASK)
    h = h ^ (h >> np.uint64(12))
    h = h * np.uint64(0x297a2d39) & np.uint64(MASK)
    return h ^ (h >> np.uint64(15))


def hashes(places):
    """Two numbers for each place on the grid, (count, 3) integers."""
    import numpy as np
    x, y, z = ((places[:, k] + 32768).astype('u8') for k in range(3))
    first = stir((x | y << np.uint64(16)) * np.uint64(0x9e3779b1) & np.uint64(MASK))
    return stir(first ^ z), stir((first + z * np.uint64(0x85ebca77) + np.uint64(0x165667b1)) & np.uint64(MASK))


def cell(second, number, size):
    import numpy as np
    return stir((second + number * np.uint64(0x9e3779b9)) & np.uint64(MASK)) % np.uint64(size)


def perfect(places):
    """(number of each bucket, cell of each place, count of cells): every place gets a cell of its own."""
    import numpy as np
    buckets, size = max(1, len(places) // 4), int(len(places) * 1.04) + 8
    first, second = hashes(places)
    if len(np.unique(first << np.uint64(32) | second)) != len(places):
        raise ValueError('Two places have the same hashes. Change a constant in stir()')
    home = (first % np.uint64(buckets)).astype('i8')
    order = np.argsort(home, kind='stable')
    count = np.bincount(home, minlength=buckets)
    start = np.r_[0, np.cumsum(count)]
    taken, number, where = np.zeros(size, bool), np.zeros(buckets, 'i4'), np.zeros(len(places), 'i8')
    tries = np.arange(65536, dtype='u8')
    for b in np.argsort(-count, kind='stable'):
        if not count[b]:
            break
        mine = order[start[b]:start[b + 1]]
        for low in range(0, 65536, 256):
            cells = cell(second[mine][None], tries[low:low + 256, None], size).astype('i8')
            good = ~taken[cells].any(axis=1)
            if count[b] > 1:
                rows = np.sort(cells, axis=1)
                good &= (rows[:, 1:] != rows[:, :-1]).all(axis=1)
            if good.any():
                k = int(good.argmax())
                number[b], where[mine] = low + k, cells[k]
                taken[cells[k]] = True
                break
        else:
            raise ValueError('No number places this bucket. Give the table more room')
    return number, where, size


def grid(points):
    """The places of points in Unreal's cm, and for those at a rim also the neighbours. Returns (places, index of the point)."""
    import numpy as np
    at = np.asarray(points, 'f8') * GRID + .5
    low = np.floor(at).astype('i8')
    part = at - low
    places, of = [low], [np.arange(len(at))]
    for axis in range(3):                               # a corner belongs to up to eight places
        for near, step in ((part[:, axis] < RIM, -1), (part[:, axis] > 1. - RIM, 1)):
            for known, index in list(zip(places, of)):
                m = near[index]
                more = known[m].copy()
                more[:, axis] += step
                places.append(more), of.append(index[m])
    return np.concatenate(places), np.concatenate(of)


# The table ----------------------------------------------------------------------------------------------------------------------

def gaps(who, known):
    """{part: how many steps the deepest point near each point lies behind it}, in the bind pose and in the stance."""
    import numpy as np
    from scipy import ndimage
    level = np.concatenate([steps for _, steps in known.values()]).astype('f8')
    solid = np.concatenate([np.full(len(steps), name in ('Body', 'Garments', 'Equipment')) for name, (_, steps) in known.items()])
    out = np.zeros(len(level))
    for places in ([v for v, _ in known.values()], list(who.posed(who.start().world()).values())):
        x = np.concatenate(places) * 100. / CELL
        x = x - x.min(0) + AROUND + 1.
        size = tuple(np.ceil(x.max(0)).astype(int) + AROUND + 2)
        field = np.full(size, -1.)
        np.maximum.at(field, tuple(np.rint(x[solid]).astype(int).T), level[solid])
        a = np.arange(-AROUND, AROUND + 1)
        ball = (a[:, None, None] ** 2 + a[:, None] ** 2 + a ** 2) <= AROUND ** 2
        field = ndimage.uniform_filter(ndimage.maximum_filter(field, footprint=ball), 3)
        out = np.maximum(out, ndimage.map_coordinates(field, x.T, order=1) - level)
    cuts = np.cumsum([len(steps) for _, steps in known.values()])[:-1]
    return dict(zip(known, np.split(np.clip(out, 0., DEEPEST), cuts)))


def levels_of(who):
    """[(points in Unreal's cm, (level, gap))] of the three detail levels, each place once. A reduced mesh asks the full one: the same
    spot, or the nearest point of the same part, the same slot and, on clothes, the same piece, which one chart of its own tells
    (things_surface.py)."""
    import numpy as np
    from scipy.spatial import cKDTree
    import things_fbx
    with np.load(TAKEN / f'{who.i:02d}.npz') as data:
        known = {name: (data[f'{name}/v'], data[f'{name}/level']) for name in who.parts}
    for name, (v, _) in known.items():
        if len(v) != len(who.parts[name].v) or np.abs(v - who.parts[name].v).max() > 1e-5:
            raise ValueError(f'{who.stem}: the levels of {name} belong to another mesh. Run under.py again')
    apart = gaps(who, known)
    known = {name: (v, np.stack((steps, apart[name]), 1)) for name, (v, steps) in known.items()}
    full, out, spots = {}, [], None
    for folder in things_fbx.LEVELS:
        points, level = [], []
        for slot, c in things_fbx.level(who.stem, folder).items():
            for mesh in np.unique(c.mesh):
                m = c.mesh == mesh
                part, rest, chart = mesh.rsplit('_', 1)[-1], c.rest[m], np.round((c.detail - c.main)[m], 2)
                if folder == 'FBX':
                    v, steps = known[part]
                    far, k = cKDTree(v * (100., -100., 100.)).query(rest)
                    if far.max() > .01:
                        raise ValueError(f'{who.stem} {slot} has other points than the dump')
                    mine = steps[k].astype('f8')
                    full[mesh, slot] = rest, chart, mine
                else:
                    mine = nearest(*full[mesh, slot], rest, chart, part == 'Garments')
                points.append(rest), level.append(mine)
        points, level = np.concatenate(points), np.concatenate(level)
        if spots is None:
            spots = points, level
        else:                                           # a spot of a finer mesh keeps what it has there
            far, k = cKDTree(spots[0]).query(points)
            level = np.where((far < 2. / GRID)[:, None], spots[1][k], level)
            spots = np.concatenate((spots[0], points)), np.concatenate((spots[1], level))
        out.append((points, level))
    return out


def nearest(old, old_chart, steps, rest, chart, by_piece):
    import numpy as np
    from scipy.spatial import cKDTree
    out = steps[cKDTree(old).query(rest)[1]]
    if by_piece:
        rows, of = np.unique(np.concatenate((old_chart, chart)), axis=0, return_inverse=True)
        of = of.reshape(-1)
        for k in np.unique(of[len(old):]):
            here, there = of[len(old):] == k, of[:len(old)] == k
            if there.any():
                out[here] = steps[there][cKDTree(old[there]).query(rest[here])[1]]
    return out


def hidden_hands(who, known):
    """The hands that lie deeper than the sleeves and the things around them. In the game they vanish behind the clothes in front of them."""
    import numpy as np
    names, body = who.rig.names, who.parts['Body']
    out = []
    for t in 'lr':
        mine = [k for k, n in enumerate(names) if n.endswith('_' + t) and n.split('_')[0] in ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')]
        skin = (np.isin(body.ids, mine) * body.w).sum(1) > .7
        if skin.any() and (deep := float(np.median(known['Body'][1][skin]))) > .5:
            out.append(f'{"left" if t == "l" else "right"} hand {deep:.1f} steps back')
    return out


def person_table(i):
    """The texels of one resident: first a number for each bucket, then two entries of level and gap a texel."""
    import numpy as np
    import person
    who = person.Person(i)
    seen = levels_of(who)
    with np.load(TAKEN / f'{i:02d}.npz') as data:
        lost = hidden_hands(who, {'Body': (None, data['Body/level'])})
    points, level = (np.concatenate(column) for column in zip(*seen))
    if level[:, 0].min() < -1. or level[:, 0].max() > MOST:
        raise ValueError(f'{who.stem} has levels from {level[:, 0].min():.1f} to {level[:, 0].max():.1f}. An entry holds -1 to {MOST}')
    places, of = grid(points)
    rows, k = np.unique(places, axis=0, return_inverse=True)
    k = k.reshape(-1)
    count = np.bincount(k)
    mean = np.stack([np.bincount(k, level[of, c]) / count for c in (0, 1)], 1)
    apart = float(np.abs(level[of] - mean[k])[:, 0].max())    # what points at one place lose by sharing a level
    number, where, size = perfect(rows)
    entry = np.full(size + size % 2, SCALE, 'i8')
    entry[where] = pack(mean)
    pair = entry[::2] | entry[1::2] << 12
    head = np.stack((number & 255, number >> 8, np.zeros_like(number)), 1).astype('u1')
    told = f'{i:02d} {who.key}: {", ".join(str(len(np.unique(p, axis=0))) for p, _ in seen)} points, {len(rows)} places, ' \
           f'levels {level[:, 0].min():.1f} to {level[:, 0].max():.1f}, gaps to {level[:, 1].max():.1f}, shared places differ by {apart:.2f} at most' + ''.join(f'\n   WARNING: {text}' for text in lost)
    return i, len(number), size, np.concatenate((head, np.stack((pair & 255, pair >> 8 & 255, pair >> 16), 1).astype('u1'))), told


def pack(rows):
    import numpy as np
    return np.rint(SCALE * (rows[:, 0] + 1.)).astype('i8') | np.ceil(np.round(GAPS * rows[:, 1], 6)).astype('i8') << 7


def triple(value):
    return [value & 255, value >> 8 & 255, value >> 16]


def table():
    import numpy as np
    from PIL import Image
    import under
    shutil.rmtree(TAKEN, ignore_errors=True)
    shutil.copytree(UNDER, TAKEN)
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(person_table, range(1, 25)))
    head = np.zeros((HEAD * 3, 3), 'u1')
    head[0] = triple(round(1e6 * under.STEP))
    blocks, at = [head], len(head)
    for i, buckets, size, texels, told in found:
        head[3 * i:3 * i + 3] = triple(at), triple(buckets), triple(size)
        blocks.append(texels)
        at += len(texels)
        print(told)
    flat = np.concatenate(blocks)
    flat = np.concatenate((flat, np.zeros((-len(flat) % (4 * WIDE), 3), 'u1')))
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(flat.reshape(-1, WIDE, 3)).save(PICTURE, optimize=False, compress_level=6)
    print(f'{PICTURE.relative_to(ROOT).as_posix()}: {WIDE} x {len(flat) // WIDE}, {PICTURE.stat().st_size / 2 ** 20:.1f} MiB')


class Lookup:
    """What the shader does, in NumPy."""

    def __init__(self, picture=PICTURE):
        import numpy as np
        from PIL import Image
        self.flat = np.asarray(Image.open(picture).convert('RGB')).reshape(-1, 3).astype('i8')

    def whole(self, at):
        return self.flat[at] @ (1, 256, 65536)

    def step(self):
        """cm"""
        return self.whole(0) / 1e4

    def entry(self, i, points):
        """(level, gap) of each point."""
        import numpy as np
        at, buckets, size = (int(self.whole(3 * i + k)) for k in range(3))
        first, second = hashes(np.floor(np.asarray(points, 'f4') * np.float32(GRID) + np.float32(.5)).astype('i8'))
        number = self.flat[at + (first % np.uint64(buckets)).astype('i8')] @ (1, 256, 0)
        k = cell(second, number.astype('u8'), size).astype('i8')
        entry = self.flat[at + buckets + k // 2] @ (1, 256, 65536) >> 12 * (k % 2)
        return np.stack(((entry & 127) / SCALE - 1., (entry >> 7 & 31) / GAPS), 1)

    def level(self, i, points):
        return self.entry(i, points)[:, 0]


# Launching ----------------------------------------------------------------------------------------------------------------------

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def launch(step):
    import things_unreal
    more = ['-EnablePlugins=GeometryScripting,MeshModelingToolset'] if step == 'verify' else []
    return things_unreal.run(__file__, dict(step=step), OUT / f'{step}.log', '-nullrhi', *more)


def person_faults(i):
    """Every point that Unreal draws, looked up as the shader does, beside the level it should have."""
    import numpy as np
    import person
    who, look, wrong, rows = person.Person(i), Lookup(), [], []
    for n, (points, level) in enumerate(levels_of(who)):
        from scipy.spatial import cKDTree
        drawn = np.fromfile(OUT / 'read' / f'{i:02d}_{n}.bin', '<f4').reshape(-1, 3)
        far, k = cKDTree(points).query(drawn)
        got = look.entry(i, drawn)
        missed, shared = int((got != look.entry(i, points)[k]).any(axis=1).sum()), int((np.abs(got - level[k])[:, 0] > .1).sum())
        rows.append(dict(points=len(drawn), offUm=round(float(far.max()) * 1e4, 2), missed=missed, shared=shared))
        if far.max() * GRID > .5 * RIM:
            wrong.append(f'{who.stem} level {n}: Unreal moved a point by {far.max() * 1e4:.1f} um, the rim allows {.5e4 * RIM / GRID:.0f}')
        if missed:
            wrong.append(f'{who.stem} level {n}: {missed} points of {len(drawn)} find the entry of another place')
        if shared > .003 * len(drawn):                  # seams, where pieces with different levels meet in one spot and take the middle
            wrong.append(f'{who.stem} level {n}: {shared} points of {len(drawn)} share a level that is not theirs')
    mesh = CONTENT / who.key / f'{who.stem}.uasset'
    return dict(id=i, key=who.key, mesh=digest(mesh), levels=rows), wrong


def newer():
    """The residents to whom under.py has given other levels since the table was made."""
    return [i for i in range(1, 25) if digest(UNDER / f'{i:02d}.npz') != digest(TAKEN / f'{i:02d}.npz')]


def record():
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(person_faults, range(1, 25)))
    wrong = [fault for _, faults in found for fault in faults]
    for row, _ in found:
        print(row['id'], row['key'], *('{points} points, {offUm} um off, {missed} missed, {shared} in shared spots'.format(**one) for one in row['levels']), sep='; ')
    print(*wrong, sep='\n')
    if later := newer():
        print(f'NOTE: under.py has new levels for {later}. Run steps.py again to bring them in')
    if not wrong:
        asset = ROOT / 'Content' / (ASSET.removeprefix('/Game/') + '.uasset')
        rows = dict(schemaVersion=1, about='Written by tools/dcc/resident_moves/steps.py', asset=ASSET, assetSha256=digest(asset), pictureSha256=digest(PICTURE),
                    stepCm=Lookup().step(), residents=[row for row, _ in found])
        RECORD.write_text(json.dumps(rows, indent=1) + '\n', encoding='utf8', newline='\n')
    return not wrong


def main(arguments):
    steps = arguments or ['table', 'import', 'verify']
    if unknown := set(steps) - {'table', 'import', 'verify', 'record'}:
        raise SystemExit(f'Unknown step {sorted(unknown)}')
    own = lambda step: subprocess.run([str(VENV), '-B', __file__, step], cwd=ROOT).returncode == 0
    here = Path(sys.executable).resolve() == VENV.resolve() or not VENV.is_file()
    for step in steps:
        if step in ('table', 'record') and not here:
            done = own(step)
        elif step == 'table':
            done = table() is None
        elif step == 'record':
            done = record()
        else:
            done = launch(step) and (step != 'verify' or (record() if here else own('record')))
        if not done:
            return 1
    return 0


# Everything below runs inside Unreal --------------------------------------------------------------------------------------------

def bring():
    task = ue.AssetImportTask()
    folder, name = ASSET.rsplit('/', 1)
    task.set_editor_properties(dict(filename=str(PICTURE), destination_path=folder, destination_name=name, automated=True, replace_existing=True,
                                    replace_existing_settings=True, save=False, factory=ue.TextureFactory()))
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    picture, = [o for o in task.get_objects() if isinstance(o, ue.Texture2D)]
    # Numbers, not a picture: no compression, no smaller copies, nothing left to load later.
    picture.set_editor_properties(dict(compression_settings=ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, srgb=False, never_stream=True,
                                       mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS, filter=ue.TextureFilter.TF_NEAREST,
                                       lod_group=ue.TextureGroup.TEXTUREGROUP_COLOR_LOOKUP_TABLE, power_of_two_mode=ue.TexturePowerOfTwoSetting.NONE))
    ue.EditorAssetLibrary.set_metadata_tag(picture, 'SJ2Stamp', digest(PICTURE))
    ue.EditorAssetLibrary.save_loaded_asset(picture, only_if_is_dirty=False)


def read_back():
    """The points of all 72 meshes as Unreal draws them, and the settings of the texture."""
    import array
    picture = ue.load_asset(ASSET)
    if ue.EditorAssetLibrary.get_metadata_tag(picture, 'SJ2Stamp') != digest(PICTURE):
        raise RuntimeError('The texture was made from another table. Import it again')
    if picture.get_editor_property('srgb') or picture.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP \
            or [picture.blueprint_get_size_x(), picture.blueprint_get_size_y()][0] != WIDE or not picture.get_editor_property('never_stream'):
        raise RuntimeError('The texture is packed or scaled')
    (OUT / 'read').mkdir(parents=True, exist_ok=True)
    for path in sorted(CONTENT.glob('*/SK_SJ2_*.uasset')):
        mesh = ue.load_asset(f'/Game/Characters/Residents/{path.parent.name}/{path.stem}')
        for level in range(3):
            wanted = ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.RENDER_DATA, lod_index=level)
            copy, options = ue.DynamicMesh(), ue.GeometryScriptCopyMeshFromAssetOptions()
            ue.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, copy, options, wanted)
            listed = ue.GeometryScript_MeshQueries.get_all_vertex_positions(copy, False)
            listed = next(v for v in (listed if isinstance(listed, tuple) else (listed,)) if isinstance(v, ue.GeometryScriptVectorList))
            flat = array.array('f', [c for v in ue.GeometryScript_List.convert_vector_list_to_array(listed) for c in v.to_tuple()])
            (OUT / 'read' / f'{path.stem.split("_")[2]}_{level}.bin').write_bytes(flat.tobytes())


def inside():
    try:
        dict(import_=bring, verify=read_back)[{'import': 'import_'}.get(step := json.loads(os.environ['THINGS_JOB'])['step'], step)]()
        ue.log('[THINGS] COMPLETE')
    except Exception:  # Unreal exits with 0 here, so the launcher reads the log
        ue.log_error('[THINGS] failed\n' + traceback.format_exc())


try:
    import unreal as ue
except ImportError:
    ue = None

if __name__ == '__main__':
    if ue:
        inside()
    else:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        raise SystemExit(main(sys.argv[1:]))
