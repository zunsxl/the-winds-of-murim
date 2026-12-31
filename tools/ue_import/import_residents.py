"""Bring the 24 residents of the second pass into the game: meshes, skeletons, clips, textures and materials.

  python -B tools/ue_import/import_residents.py                       everything, four people per Unreal session
  python -B tools/ue_import/import_residents.py prepare --ids 24 10   chosen steps and people. Steps: prepare, import, verify, eyes
  python -B tools/ue_import/import_residents.py surfaces --masters Wet        rebuild selected surfaces, all without a name
  python -B tools/ue_import/import_residents.py wardrobe verify              renew the looks on the existing meshes

prepare  measures each person's skin, draws the stand-in maps and lets Blender write down where the joints are
import   runs the lab's own recipe (tools/dcc/shuangjin_r2/engine) inside the game project. What did not change is kept.
         Whoever has a design in Staging/Characters/Residents/Cloth gets the delivered meshes with cloth joints, which
         tools/dcc/resident_moves/cloth_rig.py makes first. Idle and Walk need no more than before, because the cloth joints rest there
verify   opens the saved assets in a new session, compares them with Blender and with the lab, and writes game.json
eyes     measures the eyeballs on the delivered GLB files and writes eyes.json. Needs no Unreal

Every source must match ArtSource/Characters/ShuangjinR2/files.sha256, or nothing starts. Both records go to
Staging/Characters/Residents. Unreal and Blender run through tools/shuangjin/common/dcc.py.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import struct
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R2 = ROOT / 'tools/dcc/shuangjin_r2'
STAGE = ROOT / 'Staging/Characters/ShuangjinR2'
ART = ROOT / 'ArtSource/Characters/ShuangjinR2'
PINS = ART / 'files.sha256'
LAB = ART / 'unreal.json'                       # what the lab read back from its own import of the same files
RECORDS = ROOT / 'Staging/Characters/Residents'      # beside the delivery, whose own audit allows no other file in its folder
GAME, EYES = RECORDS / 'game.json', RECORDS / 'eyes.json'
SCRATCH = ROOT / 'Saved/Residents/ARCH-002'
CLOTH, RIGGED = RECORDS / 'Cloth', ROOT / 'Saved/ResidentMoves/rigged'      # designs of cloth joints, and the meshes that have them
CLOTH_RIG = ROOT / 'tools/dcc/resident_moves/cloth_rig.py'
CLOTH_CM = .01                                  # between a cloth joint in Unreal and in the design
# A cloth joint goes half a metre from its place when somebody sits, and 1/255 of that is 2 mm: ripples in a smooth skirt.
PRECISE = 'use_full_precision_u_vs', 'use_high_precision_skin_weights'
CONTENT = ROOT / 'Content/Characters/Residents'
FOLDER = '/Game/Characters/Residents'
POOL, WET, EXPOSED = '/Game/Core/MPC_MurimWorldState', 'Wetness', 0
# The film on the eye. The lab picked 14 under a sky of 1, and the city's noon sky is 2.02 (Content/Data/Crossings/Atmosphere.json).
# An eye that looks 18 degrees up has its pupil where the sky 36 degrees up is mirrored, so by 30 degrees the mirror is nearly gone.
PEAK, ROOFED, SKY_SOFT, OVERHEAD = 4.5, .3, .4, .97
FILM = dict(Peak=PEAK, Roofed=ROOFED, SkySoft=SKY_SOFT, Overhead=OVERHEAD)      # the same by the names in the material
SHUT = 1                                        # custom primitive data slot that closes the film with the lids
GARMENT_LOD = 2                                 # use the surface underneath a missing stitch on the reduced meshes
ASIDE = 3                                       # holds the resident's number while load and tools are off the body, see resident_fits/aside.py
SLIM = 10                                       # how far legs are drawn in under a closed skirt, 0 in the stance. The next one says whose
LEVELS = FOLDER + '/Textures/T_SJ2_Steps'         # the levels of tools/dcc/resident_moves/steps.py. The same two slots drive them
SEAT = 4                                        # and the five after it: height, middle, half sizes and yaw of the seat or bed, 0 without one
# Everything that shines mirrors the city's sky, which is twice as bright as the lab's, and its strong lamps. {slot or parent: values}
TUNE = {
    'Hair': dict(F0=.006, Tan=0., BroadShare=.2, Dark=.2, Ashen=.8, Floor=.001, DarkFrom=.16, DarkTo=.3),
    'Leather': dict(F0=.014, Coat=0., Gloss=1.3), 'Silk': dict(F0=.014, Gloss=1.35), 'Brocade': dict(F0=.014, Gloss=1.35),
    'Damask': dict(F0=.014, Gloss=1.35), 'Lacquer': dict(F0=.035, Coat=.25, CoatRough=.22),
    'Body': dict(SkinDepth=.5, FineShine=.35, FineRough=1.3, SkinLeast=.42), 'Face': dict(HairIsSkin=1.), 'Mouth': dict(SkinDepth=.4),
}
# Face: the masks call parts of a forehead, cheek or temple hair, which drew pale torn patches on 06 and grey plaster on 15.
# Black hair has locks as pale as the darkest ones of grey hair, so the tone cannot tell them apart. Greying heads end the dark sooner.
GREYING = (3, 8, 9, 12, 14, 15, 17, 18, 19, 22, 24)
OWN = {i: {'Hair': dict(DarkFrom=.08, DarkTo=.108)} for i in GREYING}      # {person: {slot: values}} for one person alone
OWN[1] = {'Porter': dict(TempleShell=.7)}
# A few caps and scarves straddle two atlases. Carry the cloth class from the body over the unmasked
# part of the adjoining face chart (see surface_paint.KINDS). Only the latter has no CLS map.
OWN[2] = {'Pilot': dict(HairIsSkin=1., WarmOnly=1.)}
OWN[3]['Leather'] = dict(StainDetail=.85)
OWN[5] = {'TeaFactor': dict(SkinLeast=.65, SkinShine=.42),
          'TeaFactor_Face': dict(SkinLeast=.65, SkinShine=.42)}
OWN[7] = {'Dyer': dict(HandLeast=.66, HandShine=.45),  # keep the dyed hands matte under their lamp
          'Hair': dict(F0=.014, BroadShare=.39, Dark=.55, StrandVary=.32, LockLift=.68)}
OWN[7]['Hemp'] = dict(LapelCm=-.1)
OWN[7]['Linen'] = dict(LapelCm=.6)
OWN[8] = {'Hair': dict(Dark=1., Ashen=.7, Soft=.6, StrandVary=.05, GreyBlend=.94, WhiskerEven=.65, WhiskerRoot=.46)}
OWN[8]['Cook'] = dict(HandGloss=1.16, HandLeast=.60, HandShine=.50)  # the wrist faces the sky at a grazing angle
OWN[9]['Inspector'] = dict(SkinLeast=.58, SkinShine=.58)
OWN[9]['Inspector_Face'] = dict(HempTrim=1., SkinLeast=.58, SkinShine=.58)
# Narrow the dither interval at the hairline without moving the cutout used by the shadow.
OWN[10] = {'Hair': dict(F0=.012, BroadShare=.35, Dark=.4, StrandVary=.35, AlphaSharp=8., AlphaBias=.2)}
OWN[10]['Scribe'] = dict(HandGloss=1.18, HandLeast=.62, HandShine=.47)
OWN[11] = {'Constable_Face': dict(LacquerTrim=.22), 'Quilt': dict(MatchRows=1.),
           'Constable': dict(HandGloss=1.18, HandLeast=.62, HandShine=.47)}
OWN[12]['Broker'] = dict(CollarPadding=7., ShoulderInsetCm=.35)
# The tray faces the open doors almost edge-on. Its smooth and worn areas straddle the city's
# reflection cutoff. Broaden both lobes on this piece of lacquer, leaving the brass rim alone.
OWN[13] = {'Lacquer': dict(Gloss=1.8, Coat=.18, CoatRough=.46, F0=.025, WeaveRelief=.65)}
OWN[14]['Hair'].update(TrimLip=1.)
OWN[15]['Hair'].update(LockLift=.8, LockGrey=.32)
OWN[16] = {'Escort': dict(HandGloss=1.16, HandLeast=.62)}
OWN[17]['Orchard'] = dict(HairIsSkin=1., WarmOnly=1.)
# The grower's partly closed lids occlude one corner of each white. Keep some light under the lid.
OWN[17]['EyeWet'] = dict(LidShade=.54)
OWN[17]['Eye'] = dict(ScleraTone=.78)
OWN[17]['Orchard_Face'] = dict(SmileFoldLift=.55)
OWN[18]['Weaver'] = dict(SkinLeast=.58, SkinShine=.62)
OWN[18]['Weaver_Face'] = dict(SkinLeast=.58, SkinShine=.62)
OWN[20] = {'Hemp': dict(Thread=.25, TileMean=.66),  # the delivered UVs bend the threads into zigzags at the gathers
           'WaterCarrier': dict(SkinLeast=.59, SkinShine=.47), 'WaterCarrier_Face': dict(SkinLeast=.59, SkinShine=.47)}
OWN[21] = {'Florist': dict(LapelDamping=2.5)}  # steep inner fold at the bottom of the V
# The crown belongs to the body map. Its metal was rougher than the city's reflection cutoff.
OWN[22]['Attendant'] = dict(MetalRoughness=.48, MetalReflectance=1.65, SkinLeast=.57, SkinShine=.52)
OWN[22]['Attendant_Face'] = dict(SkinLeast=.57, SkinShine=.52, MoustacheBed=.74)
OWN[23] = {'Eye': dict(ScleraTone=.43, ScleraRoughness=.55),
           'EyeWet': dict(Peak=3.0, FilmRough=.14)}
OWN[24]['Watchman'] = dict(HandLeast=.58, HandShine=.5)
OWN[24]['Watchman_Face'] = dict(LacquerTrim=.22)
OWN[24]['Iron'] = dict(PlateRelief=1., PlateLace=1.)
OWN[24]['Leather'] = dict(CuffInsetCm=.58)

OWN[23]['SignalKeeper_Face'] = dict(HempTrim=.62)  # linen
# Where the open lid's dark crease spreads over the whole lid as it shuts.
LID_LIFT = {2: .60, 5: .94, 6: .6, 7: .68, 8: .65, 11: .68, 13: .76, 14: .62, 15: 1., 16: .84, 17: .82, 20: .85, 22: .58}
# A forehead can span two charts. Anchor both to the hands' linear medians.
COMPLEXION = {
    15: dict(HandR=.2413, HandG=.0865, HandB=.0486, SkinEven=.16, SkinBrow=.14, SkinCheek=.26,
             SkinLift=.2, SkinTone=1.02, SkinShine=.64, SkinJaw=.70),
    16: dict(HandR=.2485, HandG=.1021, HandB=.0632, SkinEven=.10, SkinBrow=.50, SkinCheek=.05,
             SkinLift=.3, SkinTone=.94, SkinShine=.75, BrowDamping=3.5),
    23: dict(HandR=.3295, HandG=.1453, HandB=.0947, SkinEven=.38, SkinBrow=.08, SkinCheek=.17,
             SkinLift=.78, SkinTone=.74, SkinShine=.46, BrowDamping=7., ShellMatch=1.),
}
# Strength of the open collar colour adjustment. Only the body uses it.
COLLAR = {1: .34, 20: .50, 23: .64}
NECK_SKIN = {6}  # gaps in the painted neck mask, keep the original colour
FITS = Path(__file__).resolve().parent / 'resident_fits'      # one file per person with repairs of one place each
STAGES = ('move', 'mask', 'paint', 'bend', 'cut')
IDS = range(1, 25)
STEPS = ('prepare', 'import', 'verify', 'eyes')
PARENTS = ('Body', 'Tile', 'Lock', 'Strand', 'Card', 'Eye', 'Wet', 'Mouth')
SURFACES = (*PARENTS, 'Contact')
RAINED = PARENTS[:5]                            # those that get wet, and those that rest on a seat
# The texture parameters of each parent. Body has the weaves and pores as well.
SHOWN = dict(Body=('D', 'N', 'ORM', 'MSK', 'CLS'), Tile=('D', 'N', 'ORM', 'Fold_N', 'Fold_ORM'), Lock=('DA', 'HRT', 'FLOW'),
             Strand=('DA',), Card=('DA', 'N'), Eye=('D',), Wet=(), Mouth=('D', 'ORM'))
CLIPS = ('Idle', 'Walk')
BATCH = 4
LIMIT = 1.                                      # mm
SHAPES = 51
TRIED = 'not valid, a trial was imported'
SWITCH = (800., 1600.)                          # cm from which level 1 and level 2 are shown
# What the owner decides about, by person. Goes into game.json.
PALE = 'The delivered face map is {} times as bright as the hands and looks pale in the noon sun. '
NOTES = {i: PALE.format(ratio) + 'The two skin charts are balanced together in the game against the hands. Maps unchanged.'
         for i, ratio in ((15, '1.5 (cheek 2.2)'), (16, '1.4'), (23, '1.25 (sides 1.4)'))}
# The blots on the shipwright's apron fade on level 1, and the watchman's rows of scales become flat facets on level 2.
FARTHER = {3: (1600., 2400.), 24: (800., 3200.)}
LENS = math.radians(75.), 16. / 9.              # horizontal field of view and shape of the picture
SLACK = .02                                     # share of a screen size by which a level is kept on the way back
# The lab's record names a flat stand-in for one or two of the three quilt maps in its Body parent. The game shows the delivered ones.
QUILT = {'T_SJ2Lab_Flat_N': 'T_SJ2_Quilt_N', 'T_SJ2Lab_White_D': 'T_SJ2_Quilt_D', 'T_SJ2Lab_Cloth_ORM': 'T_SJ2_Quilt_ORM'}
BAD = ('LogPython: Error:', 'Fatal error:', 'Traceback (most recent call last)', 'LogFbx: Error', 'LogSavePackage: Error')
LOOKS = ('In', 'Out', 'Up', 'Down')
PROBES = 'eyeBlinkLeft', 'eyeBlinkRight', 'jawOpen'
MARGIN = 5.                                     # cm added to how far the clips reach, for the turn of the head
PUPIL = .15                                     # share of the iris radius that is measured


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def pins(path=PINS):
    return {line[66:].strip(): line[:64] for line in path.read_text(encoding='utf8').splitlines() if line.strip()}


def delivered(folder, pattern):
    """The files of a folder: those that files.sha256 names, whether they are here or not, and strangers that lie beside them."""
    named = {ROOT / name for name in pins()}
    return sorted({f for f in named if f.parent == folder and f.match(pattern)} | {f for f in folder.glob(pattern) if f.is_file()})


def roster():
    """{number: key}, from the names of the delivered meshes."""
    found = {int(f.stem.split('_')[2]): f.stem.split('_', 3)[3] for f in delivered(STAGE / 'FBX', 'SK_SJ2_*.fbx')}
    return {i: found[i] for i in IDS if i in found}


def stem(i, key):
    return f'SK_SJ2_{i:02d}_{key}'


def skeleton(name):
    return name.replace('SK_', 'SKEL_', 1)


def design(i):
    return CLOTH / f'{i:02d}.npz'


def rigged(name):
    """The mesh files with cloth joints, full detail first. The delivered ones differ in nothing but these joints and their weights."""
    return [RIGGED / level / f'{name}.fbx' for level in ('FBX', 'LOD1', 'LOD2')]


def cloth(i, key):
    """What cloth_rig.py noted about a person's cloth joints: joints, parents, atCm. None without a design."""
    return json.loads((RIGGED / f'{stem(i, key)}.json').read_text(encoding='utf8')) if design(i).is_file() else None


def dress(people):
    """Make the meshes with cloth joints for all who have a design. What is up to date stays."""
    if ids := [i for i in people if design(i).is_file()]:
        subprocess.run([sys.executable, '-B', str(CLOTH_RIG), '--ids', *map(str, ids)], cwd=ROOT, check=True)


def sources(i, key):
    """The delivered files of one person: meshes, clips, own maps, and the Blender file and GLB they are compared with."""
    name = stem(i, key)
    return [STAGE / 'FBX' / f'{name}.fbx', STAGE / 'LOD1' / f'{name}.fbx', STAGE / 'LOD2' / f'{name}.fbx',
            *(STAGE / 'Clips' / f'A_{name}_{clip}.fbx' for clip in CLIPS), *delivered(STAGE / 'Textures' / key, '*.png'),
            ART / 'rig' / f'{name}.blend', STAGE / 'GLB' / f'{name}.glb']


def shared_maps():
    return delivered(STAGE / 'Textures', '*.*')


def check_sources(people):
    """SHA-256 of every source. Stops when one is missing, unknown or no longer what was delivered."""
    known, files = pins(), [*shared_maps(), *(f for i, key in people.items() for f in sources(i, key))]
    with ThreadPoolExecutor(6) as pool:                             # several GB, and hashing runs outside Python's lock
        hashes = pool.map(lambda f: digest(f) if f.is_file() else '', files)
        found = {f.relative_to(ROOT).as_posix(): h for f, h in zip(files, hashes)}
    wrong = [name for name, now in found.items() if not now or known.get(name) != now]
    if wrong:
        raise SystemExit(f'These files are not the delivered ones: {wrong[:12]} ({len(wrong)} in all)')
    return found


def expected_maps(materials, slot, person):
    """The parent of a slot and {parameter: texture} as the recipe has them: the parent's own maps, then those of the person."""
    family, maps, _ = materials.recipe(slot, person)
    names = {p: f'T_SJ2Lab_{materials.FLAT[p.rsplit("_", 1)[-1]]}' for p in SHOWN[family]}
    if family == 'Body':
        names.update({f'{w}_{tag}': f'T_SJ2_{w}_{tag}' for w in materials.WEAVES for tag in ('D', 'N', 'ORM')},
                     Pore_N='T_SJ2Lab_Pore_N', Pore_ORM='T_SJ2Lab_Pore_ORM', Garment='T_SJ2Lab_None_MSK')
    return f'M_SJ2_{family}', {**names, **{p: f.stem for p, f in maps.items()}}


def slot_faults(shown, wanted, theirs):
    """What is wrong with (parent, {parameter: texture}) of a slot beside the recipe, and beside the lab's sorted list of names."""
    (parent, maps), (right_parent, right) = shown, wanted
    faults = [] if parent == right_parent else [f'has the parent {parent} instead of {right_parent}']
    faults += [f'shows {maps.get(p)} as {p} instead of {right.get(p)}' for p in sorted({*maps, *right}) if maps.get(p) != right.get(p)]
    if parent == 'M_SJ2_Body':
        theirs = [QUILT.get(t, t) for t in theirs]
    # The city adds one mask. Its binding is checked above against the person's own recipe.
    common = sorted(t for p, t in maps.items() if p != 'Garment')
    if common != sorted(theirs):
        faults.append(f'shows {common}, in the lab {sorted(theirs)}')
    return faults


def screen_size(radius, distance):
    """The share of the picture that Unreal works out for a sphere, as ComputeBoundsScreenSize in SceneManagement.cpp."""
    lens, shape = LENS
    return shape / math.tan(lens / 2.) * radius / distance


def with_own(settings, own):
    """A person's engine.json with the values that only the game has."""
    return {**settings, **{slot: {**settings.get(slot, {}), **values} for slot, values in own.items()}}


def wide_radius(half, below, above):
    """The sphere around a box that grew by `below` and `above`, as USkeletalMesh::CalculateExtendedBounds."""
    return math.hypot(*(h + (a + b) / 2. for h, a, b in zip(half, below, above)))


def level_faults(radius, saved, kept, switch=SWITCH):
    """What is wrong with the levels of a mesh: [screen size, slack] and [share of triangles, share of points, level it is made from]."""
    faults = []
    for (size, slack), distance in zip(saved[1:], switch):
        if abs(size / screen_size(radius, distance) - 1.) >= .001:
            faults.append(f'changes its level at another distance than {distance} cm')
        if abs(slack - SLACK * size) > 1e-5:
            faults.append(f'comes back at {slack} instead of {SLACK * size:.6f} beyond {distance} cm')
    if saved[0] != [1., 0.] or len(saved) != 1 + len(SWITCH):
        faults.append(f'has the levels {saved}')
    if thin := [n for n, row in enumerate(kept) if row != [1., 1., 0]]:
        faults.append(f'would lose points at the next build on level {thin}: {kept}')
    return faults


def batches(ids, size=BATCH):
    ids = list(ids)
    return [ids[k:k + size] for k in range(0, len(ids), size)]


def session_faults(lines, failures):
    """What went wrong in a session, from its log. `failures` finds materials that did not compile."""
    bad = [line.rstrip()[-400:] for line in lines if any(mark in line for mark in BAD)]
    bad += [f'{name} did not compile: {" ".join(s.strip() for s in text)[:300]}' for name, text in failures(lines).items()]
    if not any('[RES] COMPLETE' in line for line in lines):
        bad.append('The session did not finish')
    return bad


def lab_module(name):
    """A module of the lab, in plain Python."""
    for folder in (R2, R2 / 'engine'):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    import core                                                     # noqa: F401  it puts its own folders first
    while str(R2 / 'engine') in sys.path:
        sys.path.remove(str(R2 / 'engine'))
    sys.path.insert(0, str(R2 / 'engine'))
    return __import__(name)


def launch(step, ids, masters=()):
    if step in ('surfaces', 'import', 'wardrobe') and ('Tile' in masters or not (CONTENT / 'Surfaces/M_SJ2_Tile.uasset').is_file()):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        write(SCRATCH / 'stitches.json', stitch_rows())
    logs = SCRATCH / 'logs'
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / f'{step}-{"-".join(map(str, ids))}.log'
    command = [sys.executable, '-B', str(ROOT / 'tools/shuangjin/common/dcc.py'), 'ue', '/Engine/Maps/Templates/Template_Default',
               f'-ExecutePythonScript={Path(__file__).resolve().as_posix()}', '-unattended', '-nop4', '-nosplash', '-nosound',
               '-stdout', '-FullStdOutLogOutput', '-RenderOffscreen',
               *(['-EnablePlugins=GeometryScripting,MeshModelingToolset,SkeletalMeshModelingTools'] if step == 'verify' else [])]
    env = {**os.environ, 'RES_JOB': json.dumps(dict(step=step, ids=ids, masters=list(masters))), 'PYTHONDONTWRITEBYTECODE': '1', 'RES_PYTHON': sys.executable}
    lines = []
    with log.open('w', encoding='utf8', errors='replace') as out, subprocess.Popen(
            command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding='utf8', errors='replace') as run:
        for line in run.stdout:
            out.write(line)
            lines.append(line)
            if '[RES]' in line or line.startswith('[dcc] q') or ('Warning' in line and '/Characters/Residents' in line):
                print(line.rstrip()[:400], flush=True)
        run.wait()
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools.shuangjin.engine.run import strip_editor_litter
    strip_editor_litter()
    faults = session_faults(lines, lab_module('lab').failures)
    for text in faults[:12]:
        print(text)
    print('[RES]', 'FAILED' if faults else 'OK', step, *ids, log.relative_to(ROOT).as_posix(), flush=True)
    return not faults


def prepare(people):
    """The two things that are not in the delivery: each person's skin colour and the joints as Blender has them."""
    engine = R2 / 'engine'
    subprocess.run([sys.executable, '-B', str(engine / 'maps.py'), '--ids', *map(str, people)], cwd=ROOT, check=True)
    for group in batches(people, 8):
        subprocess.run([sys.executable, '-B', str(ROOT / 'tools/shuangjin/common/dcc.py'), 'blender', str(engine / 'export.py'),
                        '--ids', *map(str, group)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def joint_file(i, key):
    return ROOT / 'Saved/ShuangjinR2/engine/fbx' / f'{stem(i, key)}.json'


def write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')


def picture_size(path):
    """Width and height from the header of a PNG file."""
    with path.open('rb') as f:
        return list(struct.unpack('>II', f.read(24)[16:]))


def merge(path, rows, **head):
    """Replace the rows of these people and leave the others."""
    old = json.loads(path.read_text(encoding='utf8')).get('residents', []) if path.is_file() else []
    rows = {**{r['id']: r for r in old}, **{r['id']: r for r in rows}}
    write(path, dict(schemaVersion=1, **head, residents=[rows[i] for i in sorted(rows)]))


def still_used(rows, textures):
    """The textures that somebody shows, by name. One that nobody shows any more leaves the record."""
    names = {t for r in rows for m in r['materials'].values() for t in m['textures'].values()}
    return {n: textures[n] for n in sorted(names)}


def trial_values(steps):
    """{person: {slot: values}} from the file that RES_TRIAL names, to compare looks on the way to TUNE. Never what is verified."""
    if not (path := os.environ.get('RES_TRIAL')):
        return {}
    if 'verify' in steps:
        raise SystemExit('RES_TRIAL is set. A trial cannot verify itself. Unset it, import again and then verify')
    return json.loads(Path(path).read_text(encoding='utf8'))


def trial_record(people, trial):
    """Mark a trial before the first write. Retire its IDs only after a complete normal reimport of those IDs."""
    game = json.loads(GAME.read_text(encoding='utf8')) if GAME.is_file() else dict(schemaVersion=1, residents=[])
    if not trial and game.get('validation') != TRIED:
        return
    # A trial made before we recorded the IDs could have affected anyone.
    left = set(game.get('trialIds', IDS)) if game.get('validation') == TRIED else set()
    if trial:
        print('[RES] *** TRIAL *** Unset RES_TRIAL, import again and verify all 24 before committing.', flush=True)
        left.update(i for i in people if str(i) in trial)
    else:
        left.difference_update(people)
    write(GAME, dict(game, validation=TRIED, trialIds=sorted(left)))


def record(people, hashes):
    """Turn what the fresh session read into game.json, with the hash of every source."""
    rows = []
    for i, key in people.items():
        row = json.loads((SCRATCH / 'read' / f'{i:02d}.json').read_text(encoding='utf8'))
        mine = [f for f in sources(i, key)]
        if 'cloth' in row:
            row['cloth'] = dict(row['cloth'], design=design(i).relative_to(ROOT).as_posix(), sha256=digest(design(i)))
        rows.append(dict(row, **({'note': NOTES[i]} if i in NOTES else {}), sources={f.relative_to(ROOT).as_posix(): hashes[f.relative_to(ROOT).as_posix()] for f in mine}))
    surfaces = json.loads((SCRATCH / 'read' / 'surfaces.json').read_text(encoding='utf8'))
    old = json.loads(GAME.read_text(encoding='utf8')) if GAME.is_file() else {}
    surfaces['textures'] = still_used([*({r['id']: r for r in [*old.get('residents', []), *rows]}).values()],
                                      {**old.get('textures', {}), **surfaces['textures']})
    status = dict(validation='reopened')
    if old.get('validation') == TRIED:
        left = old.get('trialIds', list(IDS))
        if left or len(people) < len(IDS):
            status = dict(validation=TRIED, trialIds=left)
    merge(GAME, rows, **status, **surfaces,
          sharedSources={f.relative_to(ROOT).as_posix(): hashes[f.relative_to(ROOT).as_posix()] for f in shared_maps()})


# Eyes ------------------------------------------------------------------------------------------------------------------

class Glb:
    """Access the delivered GLB attributes for the eyes, stance and stitches."""

    KINDS = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
    WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}

    def __init__(self, path):
        data = path.read_bytes()
        size, = struct.unpack_from('<I', data, 12)
        self.head, self.blob = json.loads(data[20:20 + size]), data[28 + size:]

    def raw(self, view, offset, kind, count):
        import numpy as np
        at = self.head['bufferViews'][view]
        if at.get('byteStride', 0) not in (0, np.dtype(kind).itemsize * count[1]):
            raise ValueError('Interleaved GLB files are not supported')
        return np.frombuffer(self.blob, kind, count[0] * count[1], at.get('byteOffset', 0) + offset).reshape(count)

    def read(self, index):
        """An accessor as an array. A sparse one starts from zero."""
        import numpy as np
        a = self.head['accessors'][index]
        kind, wide = self.KINDS[a['componentType']], self.WIDTH[a['type']]
        full = a.get('bufferView') is not None
        out = self.raw(a['bufferView'], a.get('byteOffset', 0), kind, (a['count'], wide)) if full else np.zeros((a['count'], wide))
        out = np.array(out, 'f8')
        if sparse := a.get('sparse'):
            at, to = sparse['indices'], sparse['values']
            ids = self.raw(at['bufferView'], at.get('byteOffset', 0), self.KINDS[at['componentType']], (sparse['count'], 1))[:, 0]
            out[ids] = self.raw(to['bufferView'], to.get('byteOffset', 0), kind, (sparse['count'], wide))
        return out

    def part(self, material):
        """Points, UVs and {shape: moves} of the one part with this material, in Unreal's axes and centimetres."""
        slot = [m['name'] for m in self.head['materials']].index(material)
        (mesh, p), = [(m, p) for m in self.head['meshes'] for p in m['primitives'] if p['material'] == slot]
        names = mesh.get('extras', {}).get('targetNames', [])
        moves = {n: unreal_axes(self.read(t['POSITION'])) for n, t in zip(names, p.get('targets', [])) if 'POSITION' in t}
        return unreal_axes(self.read(p['attributes']['POSITION'])), self.read(p['attributes']['TEXCOORD_0']), moves

    def joints(self):
        """Joint positions of the bind pose, to prove that the axes are right."""
        import numpy as np
        skin = self.head['skins'][0]
        rest = np.linalg.inv(self.read(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1))
        names = [self.head['nodes'][n]['name'] for n in skin['joints']]
        return dict(zip(names, unreal_axes(rest[:, :3, 3])))


# Pairs of chart offsets (Detail - UVMap) on each patch and on its raised Rope stitches.
# Only the city recipe uses these. costume.reduce removes every 'lace' piece at both reduced levels.
MENDS = {
    1: [('Hemp', 5.1822, -2.7372, .4847, -5.1815)],
    6: [('Hemp', 5.1995, -5.9739, 4.9806, -1.8845)],
    13: [('Hemp', 3.4048, -3.3320, 6.5956, -4.3440)],
    14: [('Hemp', 2.2828, -6.3525, 2.3979, -5.2572), ('Hemp', 1.4392, -1.6273, 1.1347, -5.9279),
         ('Hemp', 1.4611, -1.9807, 1.5385, -5.8003)],
    15: [('Linen', 1.5385, -5.8003, 3.6640, -1.5792)],
    17: [('Hemp', 2.2828, -6.3525, 2.3979, -5.2572), ('Hemp', 1.4392, -1.6273, 1.1347, -5.9279)],
    18: [('Hemp', 6.3062, -.7137, 5.3716, -5.9246)],
    19: [('Hemp', 1.1347, -5.9279, 1.4611, -1.9807), ('Hemp', 1.5385, -5.8003, 3.6640, -1.5792),
         ('Hemp', 6.5300, -5.8880, 2.3054, -2.4622), ('Leather', .8268, -.7822, 5.1995, -5.9739)],
    23: [('Hemp', 5.6431, -1.1061, 5.2870, -3.9905)],
}


def stitch_segments(uv, xyz, strips):
    """Map both ends of each strip to the patch in mm, extending the tangent plane over the lip."""
    import numpy as np
    # The square weave grid has uniform UV area. Leave out the narrow triangles of the rolled edge.
    area = np.abs(np.linalg.det(uv[:, 1:] - uv[:, :1]))
    face = area > .9 * area.max()
    uv, xyz = uv[face], xyz[face]
    edges = xyz[:, 1:] - xyz[:, :1]
    # Find a supporting face by projecting the crown of the stitch onto each triangle and clipping the weights.
    middle = strips[:, 2:6].mean(1)
    inverse = np.linalg.pinv(edges)
    b = np.einsum('nfi,fij->nfj', middle[:, None] - xyz[:, 0], inverse)
    w = np.maximum(0., np.concatenate((1 - b.sum(-1, keepdims=True), b), -1))
    points = np.einsum('nfi,fij->nfj', w / w.sum(-1, keepdims=True), xyz)
    near = np.argmin(np.linalg.norm(points - middle[:, None], axis=-1), axis=1)
    frame = inverse[near] @ (uv[near, 1:] - uv[near, :1])
    ends = np.stack((strips[:, :2].mean(1), strips[:, -2:].mean(1)), axis=1)
    return (uv[near, :1] + (ends - xyz[near, :1]) @ frame).reshape(-1, 4)


def stitch_rows():
    """The city Tile parent reads the real stitch positions and colours, even on curved cloth."""
    import numpy as np
    records, hashes, names = [], pins(), roster()
    means = json.loads((STAGE / 'Textures/tiles.json').read_text(encoding='utf8'))

    def part(material, offset):
        prim, = [p for p in garments['primitives'] if glb.head['materials'][p['material']]['name'] == 'M_SJ2_' + material]
        attrs = prim['attributes']
        uv = glb.read(attrs['TEXCOORD_0'])
        keep = np.max(np.abs(glb.read(attrs['TEXCOORD_1']) - uv - offset), axis=1) < .002
        return prim, keep, glb.read(attrs['POSITION']) * 1000, (uv - (0., 1.)) * (100., -100.)

    for i, pieces in MENDS.items():
        path = STAGE / 'GLB' / f'{stem(i, names[i])}.glb'
        if digest(path) != hashes[path.relative_to(ROOT).as_posix()]:
            raise SystemExit(f'Unpinned source for stitches: {path}')
        glb = Glb(path)
        garments, = [m for m in glb.head['meshes'] if '_Garments' in m['name']]
        for tile, u, v, s, t in pieces:
            prim, pick, xyz, uv = part(tile, (u, v))
            tri = glb.read(prim['indices']).astype(int).reshape(-1, 3)
            face = tri[pick[tri].all(axis=1)]
            # The lip is 1.2 mm beyond the grid (garment.sheet). Stitches alternate opposite edges at 11 mm pitch.
            size = np.round(uv[pick].max(axis=0) - 1.2).astype(int)
            counts = np.ceil(size / 11.).astype(int)
            rope, keep, points, _ = part('Rope', (s, t))
            # Each pair of quads has six points. The GLB repeats both middle points on the UV seam.
            strips = points[keep].reshape(2 * counts.sum(), 8, 3)
            if not np.allclose(strips[:, [2, 4]], strips[:, [3, 5]]):
                raise ValueError(f'Unexpected stitch layout for {path} {tile}')
            line = stitch_segments(uv[face], xyz[face], strips)
            colour = glb.read(rope['attributes']['COLOR_0'])[keep, :3].mean(0) / 65535.
            colour *= means['Rope']['mean_linear'][0] / means[tile]['mean_linear'][0]
            records.append(dict(person=i, chart=[u, v], size=size.tolist(), dye=colour.round(5).tolist(),
                                split=int(2 * counts[0]), lines=line.round(2).tolist()))
    return records


def unreal_axes(v):
    """glTF is in metres with +Y up and the person facing +Z. In Unreal the same person faces +Y and +Z is up."""
    return v[:, [0, 2, 1]] * 100.


def ball(points, tolerance=.02):
    """Centre and radius of the sphere most points lie on, in cm. Points off it, such as a sunken iris, drop out."""
    import numpy as np
    use = np.ones(len(points), bool)
    for _ in range(40):
        p = points[use]
        x = np.linalg.lstsq(np.c_[2. * p, np.ones(len(p))], (p * p).sum(1), rcond=None)[0]
        centre, radius = x[:3], math.sqrt(x[3] + x[:3] @ x[:3])
        off = abs(np.linalg.norm(points - centre, axis=1) - radius)
        keep = off < max(tolerance, 2. * float(np.median(off[use])))
        if (keep == use).all():
            break
        use = keep
    return centre, radius, float(np.sqrt((off[use] ** 2).mean())), float(use.mean())


def between(a, b):
    """Degrees between two directions."""
    import numpy as np
    return math.degrees(math.atan2(np.linalg.norm(np.cross(a, b)), a @ b))


def aim(v):
    """Direction as yaw and pitch in degrees. Yaw is positive towards the person's own left (+X), pitch upwards."""
    return [round(math.degrees(math.atan2(v[0], v[1])), 3), round(math.degrees(math.asin(v[2] / math.dist(v, (0, 0, 0)))), 3)]


def measure_eyes(i, key):
    """The eyeballs of one person and how far each look really turns them."""
    import numpy as np
    glb = Glb(STAGE / 'GLB' / f'{stem(i, key)}.glb')
    points, uv, moves = glb.part('M_SJ2_Eye')
    head = glb.joints()['head']
    middle, found = head[0], {}
    for side in ('Left', 'Right'):
        turned = np.linalg.norm(moves['eyeLookUp' + side], axis=1) > 1e-6
        mine = (points[:, 0] > middle) == (points[turned][:, 0].mean() > middle)
        if (turned & ~mine).any():
            raise ValueError(f'{key}: eyeLookUp{side} moves both eyes')
        # The upper half of the atlas picture holds two whites and the lower half eight irises. glTF counts V from the top.
        # The rim of the ball is tucked under the lids and bent there, so only the rings round the pupil tell where it looks.
        low = uv[:, 1] >= .5
        iris = mine & low & (np.linalg.norm((np.modf(uv * 4.)[0] - .5) / .47, axis=1) < PUPIL)
        centre, radius, error, share = ball(points[mine & ~low])
        rest = points[iris].mean(0) - centre
        look, to = {}, {}
        for way in LOOKS:
            now = (points + moves[f'eyeLook{way}{side}'])[iris].mean(0) - centre
            look[way.lower()], to[way.lower()] = round(between(rest, now), 3), aim(now)
        found[side.lower()] = dict(centreCm=[round(float(v), 4) for v in centre], radiusCm=round(radius, 4),
                                   fitErrorCm=round(error, 5), fitShare=round(share, 3), restAimDeg=aim(rest), lookDeg=look, lookAimDeg=to)
    if not found['left']['centreCm'][0] > found['right']['centreCm'][0]:
        raise ValueError(f'{key}: left and right are swapped')
    both = {way.lower(): round((found['left']['lookDeg'][way.lower()] + found['right']['lookDeg'][way.lower()]) / 2., 3) for way in LOOKS}
    shadow = json.loads(p.read_text(encoding='utf8')).get('Mesh', {}).get('CastContactShadow', True) \
        if (p := R2 / 'cast' / f'{i:02d}' / 'engine.json').is_file() else True
    return dict(id=i, key=key, eyes=dict(leftCm=found['left']['centreCm'], rightCm=found['right']['centreCm'], lookDeg=both),
                contactShadow=shadow, measured=found)


def turned(t):
    """A joint's position and quaternion as a matrix."""
    import numpy as np
    x, y, z, w = t[3:]
    out = np.eye(4)
    out[:3] = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), t[0]),
               (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), t[1]),
               (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), t[2]))
    return out


def reach(i, key):
    """How far cloth and tools leave the box of the bind pose during both clips, in cm. The delivered points follow the joints
    that Unreal plays."""
    import numpy as np
    told = json.loads((SCRATCH / 'read' / f'poses_{i:02d}.json').read_text(encoding='utf8'))
    glb = Glb(STAGE / 'GLB' / f'{stem(i, key)}.glb')
    parts = [[glb.read(p['attributes'][n]) for n in ('POSITION', 'JOINTS_0', 'WEIGHTS_0')] for m in glb.head['meshes'] for p in m['primitives']]
    points, joints, weights = (np.concatenate(v) for v in zip(*parts))
    points, joints = unreal_axes(points), joints.astype(int)
    names, still = list(glb.joints()), np.c_[points, np.ones(len(points))]
    back = [np.linalg.inv(turned(told['rest'][n])) for n in names]
    low, high = points.min(0), points.max(0)
    least, most = low, high
    for step in told['steps'].values():
        by = np.stack([turned(step[n]) @ b for n, b in zip(names, back)])[:, :3]
        now = sum(np.einsum('nij,nj->ni', by[joints[:, k]], still) * weights[:, k:k + 1] for k in range(joints.shape[1]))
        least, most = np.minimum(least, now.min(0)), np.maximum(most, now.max(0))
    room = lambda far: [round(float(v) + MARGIN, 1) for v in far]
    write(SCRATCH / 'read' / f'reach_{i:02d}.json', dict(negative_bounds_extension=room(low - least), positive_bounds_extension=room(most - high)))


def eyes(people):
    merge(EYES, [measure_eyes(i, key) for i, key in people.items()], source='Staging/Characters/ShuangjinR2/GLB',
          space='mesh component space in the bind pose, cm, the person faces +Y, their left is +X')
    print(f'[RES] eyes of {len(people)} people measured', flush=True)


def ready(people):
    """Tell the others whose mesh they may use."""
    done = [i for i, key in roster().items() if (CONTENT / key / f'{stem(i, key)}.uasset').is_file()
            and (SCRATCH / 'read' / f'{i:02d}.ok').is_file()]
    (SCRATCH / 'READY.txt').write_text(' '.join(map(str, done)) + '\n', encoding='utf8')


def options(arguments):
    """The command line, checked."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    choices = (*STEPS, 'surfaces', 'wardrobe')
    ap.add_argument('steps', nargs='*', help=', '.join(choices))
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    ap.add_argument('--batch', type=int, default=BATCH, help='people per Unreal session of an import')
    ap.add_argument('--masters', nargs='*', choices=SURFACES, help='build these surfaces again, or all')
    ap.add_argument('--reach', type=int, help=argparse.SUPPRESS)               # Unreal asks for this during an import
    args = ap.parse_args(arguments)
    if unknown := [s for s in args.steps if s not in choices]:
        ap.error(f'Unknown step {unknown}. Choose from {", ".join(choices)}')
    if 'wardrobe' in args.steps and (set(args.ids) != set(IDS) or 'import' in args.steps):
        ap.error('wardrobe refreshes the shared materials of the entire existing cast')
    if unknown := [i for i in args.ids if i not in IDS]:
        ap.error(f'{unknown} are not among the 24 residents')
    args.masters = () if args.masters is None else args.masters or SURFACES
    return args


def bring_in(people, size, masters):
    """Import in small groups and tell the others after each one. False when a session failed."""
    for n, group in enumerate(batches(people, size)):
        if not launch('import', group, masters if n == 0 else ()):
            return False
        for i in group:
            (SCRATCH / 'read' / f'{i:02d}.ok').touch()
        ready(people)
    return True


def main(arguments=None):
    args = options(arguments)
    if args.reach:
        reach(args.reach, roster()[args.reach])
        return 0
    steps, names = args.steps or STEPS, roster()
    trial = trial_values(steps)
    people = {i: names[i] for i in dict.fromkeys(args.ids)}
    hashes = check_sources(people)
    print(f'[RES] {len(hashes)} source files are the delivered ones', flush=True)
    (SCRATCH / 'read').mkdir(parents=True, exist_ok=True)
    if 'prepare' in steps:
        prepare(people)
    if {'import', 'verify'} & set(steps) and (absent := [i for i, key in people.items() if not joint_file(i, key).is_file()]):
        raise SystemExit(f'Run prepare first for {absent}')
    if {'import', 'verify'} & set(steps):
        dress(people)
    if 'surfaces' in steps and not launch('surfaces', [], args.masters):
        return 1
    if 'wardrobe' in steps and not launch('wardrobe', list(people), args.masters or wardrobe().PARENTS):
        return 1
    if 'import' in steps:
        if trial:
            trial_record(people, trial)
        if not bring_in(people, args.batch, args.masters):
            return 1
        if not trial:
            trial_record(people, trial)
    if 'verify' in steps:
        (SCRATCH / 'read/surfaces.json').unlink(missing_ok=True)        # what an earlier run read must not count for this one
        if not all(launch('verify', group) for group in batches(people, 12)):
            return 1
        record(people, hashes)
    if 'eyes' in steps:
        eyes(people)
    return 0


# Everything below runs inside Unreal -----------------------------------------------------------------------------------

def say(text):
    ue.log('[RES] ' + text)


def fit_file(path):
    """One file of resident_fits as a module. Unreal does not put the folder on its path."""
    plan = importlib.util.spec_from_file_location(f'resident_fit_{path.stem}', path)
    found = importlib.util.module_from_spec(plan)
    plan.loader.exec_module(found)
    return found


def read_fits(folder=None):
    """({(person, slot): {stage: HLSL}}, {person: {slot: values}}) from rNN.py: FIT, LIDS and OWN. See resident_fits/README.md."""
    fits, own, lids = {}, {}, fit_file(FITS / 'lids.py')
    for path in sorted((folder or FITS).glob('r[0-9][0-9].py')):
        i, found = int(path.stem[1:]), fit_file(path)
        slots = dict(getattr(found, 'FIT', {}))
        for slot, numbers in getattr(found, 'LIDS', {}).items():
            slots[slot] = lids.shut(slots.get(slot, {}), numbers)
        for slot, steps in slots.items():
            if unknown := set(steps) - set(STAGES):
                raise ValueError(f'{path.name} {slot} has unknown stages {sorted(unknown)}')
            fits[i, slot] = {stage: text.strip() for stage, text in steps.items()}
        own[i] = {slot: dict(values) for slot, values in getattr(found, 'OWN', {}).items()}
    return fits, own


def person_values():
    """Register the same paint on both sides of a seam using the measured eye centres in mesh cm."""
    values = {i: dict(slots) for i, slots in OWN.items()}
    for i, pieces in MENDS.items():
        slots = values.setdefault(i, {})
        for tile, *_ in pieces:
            slots[tile] = {**slots.get(tile, {}), 'MendSet': i}
    people = {p['id']: p for p in json.loads(EYES.read_text(encoding='utf-8'))['residents']}
    for i in LID_LIFT.keys() | COMPLEXION.keys() | COLLAR.keys() | NECK_SKIN:
        p = people[i]
        left, right = (p['eyes'][side] for side in ('leftCm', 'rightCm'))
        rest = {'Eye' + axis: round((a + b) * .5, 4) for axis, a, b in zip('XYZ', left, right)}
        rest['EyeHalf'] = round((left[0] - right[0]) * .5, 4)
        slots = values.setdefault(i, {})
        body, face = p['key'], p['key'] + '_Face'
        paint = {**rest, **COMPLEXION.get(i, {})}
        if i in COMPLEXION or i in COLLAR or i in NECK_SKIN:
            slots[body] = {**slots.get(body, {}), **paint}
        if i in COLLAR:
            slots[body]['SkinCollar'] = COLLAR[i]
        if i in NECK_SKIN:
            slots[body]['NeckSkin'] = 1.
        if i in LID_LIFT or i in COMPLEXION:
            slots[face] = {**slots.get(face, {}), **paint, 'LidLift': LID_LIFT.get(i, 0.)}
    fits, own = read_fits()
    for i, slots in own.items():
        for slot, more in slots.items():
            values.setdefault(i, {})[slot] = {**values.get(i, {}).get(slot, {}), **more}
    for i, slot in fits:
        number = 100 * i + sorted(s for n, s in fits if n == i).index(slot) + 1
        values.setdefault(i, {})[slot] = {**values.get(i, {}).get(slot, {}), 'Fit': number}
    return values


def clear(who):
    """Take the mesh and its skeleton away and nothing else: clips, surfaces and things of the same folder stay and find the new ones."""
    lib = ue.EditorAssetLibrary
    for path in (who.path, f'{who.folder}/{skeleton(who.stem)}'):
        for _ in range(6):                         # a file that was just read stays locked for some seconds
            if not lib.does_asset_exist(path) or lib.delete_asset(path):
                break
            ue.SystemLibrary.collect_garbage()
            time.sleep(3.)
        else:
            raise RuntimeError(f'Cannot clear {path}')


def wardrobe():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools.ue_import import resident_wardrobe
    return resident_wardrobe


def lab(trial=None):
    """The lab's own modules, set to the game's folders, maps, weather and committed values. Only an import may bring a trial."""
    people = lab_module('people')
    import core
    import guest
    import materials
    import verify
    core.MAPS = STAGE / 'Textures'
    guest.source_stamp = digest                    # the lab goes by path and date, which differ on every computer
    people.home = lambda source, key: f'{FOLDER}/{key}' if source == 'r2' else f'{FOLDER}/_{source}/{key}'
    people.skeleton_name = skeleton
    people.clear, as_delivered = clear, people.Person.files
    people.precise = lambda who: PRECISE if design(who.i).is_file() else PRECISE[:1]
    people.Person.files = lambda who: rigged(who.stem) if who.source == 'r2' and design(who.i).is_file() else as_delivered(who)
    people.clip_name = lambda name: name.replace('A_SK_', 'A_', 1)
    materials.BASE, materials.TEX = FOLDER + '/Surfaces', FOLDER + '/Textures'
    materials.shelf = lambda p: f'{FOLDER}/{p.key}' if p else materials.BASE
    materials.POOL, materials.WET, materials.EXPOSED = POOL, WET, EXPOSED
    materials.PEAK, materials.ROOFED, materials.SKY_SOFT, materials.OVERHEAD = PEAK, ROOFED, SKY_SOFT, OVERHEAD
    materials.SHUT, materials.GARMENT_LOD = SHUT, GARMENT_LOD
    materials.WARDROBE = wardrobe()
    materials.PLAIN_SHADOW, materials.TUNE = True, TUNE
    materials.EYE_SCATTERS = False
    materials.FITS = read_fits()[0]
    last = fit_file(FITS / 'aside.py')
    materials.ASIDE, materials.ASIDE_CODE, materials.SEAT, materials.SEAT_CODE = ASIDE, last.code(), SEAT, last.SEAT
    materials.SLIM, materials.SLIM_CODE = SLIM, last.legs_code()
    materials.STEPS, materials.STEPS_CODE = ue.EditorAssetLibrary.load_asset(LEVELS), last.STEPS
    if materials.STEPS is None:
        raise RuntimeError(f'{LEVELS} is missing. Run tools/dcc/resident_moves/steps.py')
    plain, values = core.settings, person_values()
    core.settings = lambda i, domain, default=None: with_own(plain(i, domain, default), {**values.get(i, {}), **(trial or {}).get(str(i), {})}) \
        if domain == 'engine' else plain(i, domain, default)
    pool = ue.EditorAssetLibrary.load_asset(POOL)
    if pool is None or WET not in {str(n) for n in ue.MaterialParameterCollection.get_scalar_parameter_names(pool)}:
        raise RuntimeError(f'{POOL} has no {WET}')
    for kind in ('FBX', 'Texture'):
        ue.SystemLibrary.execute_console_command(None, f'Interchange.FeatureFlags.Import.{kind} 0')
    return people, materials, verify


def surfaces(materials, again):
    """The eight mesh parents and the separate surface under planted feet."""
    for family, build in materials.BUILDERS.items():
        path = f'{materials.BASE}/M_SJ2_{family}'
        if family in again or not ue.EditorAssetLibrary.does_asset_exist(path):
            if family == 'Tile':
                materials.MEND_ROWS = json.loads((SCRATCH / 'stitches.json').read_text(encoding='utf8'))
            made = build()
            ue.EditorAssetLibrary.set_metadata_tag(made, 'SJ2Fits', materials.fit_stamp(family))
            if family in materials.WARDROBE.PARENTS:
                ue.EditorAssetLibrary.set_metadata_tag(made, 'SJ2Wardrobe', materials.WARDROBE.stamp(family))
            materials.save(made)
        stats = ue.MaterialEditingLibrary.get_statistics(materials.master(family))
        say(f'parent {family}: {stats.num_pixel_shader_instructions} instructions, {stats.num_samplers} samplers')
        if stats.num_pixel_shader_instructions <= 0:
            raise RuntimeError(f'{family} did not compile')
    contact_material().build(force='Contact' in again)


def vertex_inputs(master):
    """What moves the vertices of a saved surface: {scalar: primitive data slot}, the code of the last node, and all code before it."""
    edit, seen, slots, codes = ue.MaterialEditingLibrary, set(), {}, []
    queue = [edit.get_material_property_input_node(master, ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)]
    while queue:
        node = queue.pop(0)
        if node is None or node.get_path_name() in seen:
            continue
        seen.add(node.get_path_name())
        if isinstance(node, ue.MaterialExpressionScalarParameter) and node.get_editor_property('use_custom_primitive_data'):
            slots[str(node.get_editor_property('parameter_name'))] = node.get_editor_property('primitive_data_index')
        elif isinstance(node, ue.MaterialExpressionCustom):
            codes.append(node.get_editor_property('code'))
        queue += edit.get_inputs_for_material_expression(master, node)
    return slots, codes[0] if codes else None, codes[1:]


def check_vertices(materials, need):
    """Every surface steps back along the line of sight, and nothing moves a vertex after that. All that can hang through a seat rests
    on it. Cloth and torn hems can set load and tools aside, and cloth alone draws legs in, all by the rules of the files."""
    wanted = fit_file(FITS / 'aside.py')
    seat, legs, things = {name: SEAT + k for k, name in enumerate(materials.SEAT_PARTS)}, wanted.legs_code(), wanted.code()
    for family in materials.BUILDERS:
        slots, last, before = vertex_inputs(materials.master(family))
        right = {'SlimLegs': SLIM, 'Resident': SLIM + 1, **seat, **({'Aside': ASIDE} if family in ('Tile', 'Card') else {})}
        need(slots == right, f'{family} moves its vertices by {slots} instead of {right}')
        need(last == wanted.STEPS and [code in before for code in (wanted.SEAT, things, legs)] == [family in RAINED, family in ('Tile', 'Card'), family == 'Tile'],
             f'{family} was built from other rules. Build it again with --masters {family}')


def contact_material():
    # ExecutePythonScript need not put the script directory on sys.path.
    folder = str(Path(__file__).resolve().parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import resident_contact
    return resident_contact


def levels(mesh):
    """[screen size, slack] of each detail level as saved in the mesh."""
    return [[round(m.get_editor_property('screen_size').get_editor_property('default'), 6),
             round(m.get_editor_property('lod_hysteresis'), 6)] for m in mesh.get_editor_property('source_models')]


def kept_share(mesh):
    """How much of each delivered level Unreal would keep at the next build: triangles, points, and the level it would start from."""
    names = 'num_of_triangles_percentage', 'num_of_vert_percentage', 'base_lod'
    cuts = [m.get_editor_property('reduction_settings') for m in mesh.get_editor_property('source_models')]
    return [[cut.get_editor_property(n) for n in names] for cut in cuts]


def set_levels(mesh, switch=SWITCH):
    """Levels 1 and 2 from the distances in SWITCH. The settings asset is only the way in, the mesh keeps the numbers."""
    # Worked out here, because get_bounds() still tells the old size while the mesh is being built.
    radius, groups = wide_radius(mesh.get_imported_bounds().box_extent.to_tuple(), *(
        mesh.get_editor_property(side + '_bounds_extension').to_tuple() for side in ('negative', 'positive'))), []
    for size in (1., *(screen_size(radius, d) for d in switch)):
        group, cut = ue.SkeletalMeshLODGroupSettings(), ue.SkeletalMeshOptimizationSettings()
        # Unreal's own default would thin the delivered levels at the next build.
        for name, value in dict(num_of_triangles_percentage=1., num_of_vert_percentage=1., base_lod=0).items():
            cut.set_editor_property(name, value)
        whole = ue.PerPlatformFloat()
        whole.set_editor_property('default', size)
        group.set_editor_property('screen_size', whole)
        group.set_editor_property('lod_hysteresis', 0. if size == 1. else SLACK * size)
        group.set_editor_property('reduction_settings', cut)
        groups.append(group)
    asset = ue.new_object(ue.SkeletalMeshLODSettings)
    asset.set_editor_property('lod_groups', groups)
    mesh.call_method('SetLODSettings', (asset,))
    mesh.call_method('SetLODSettings', (None,))
    return radius


def step_surfaces(job):
    surfaces(lab()[1], job['masters'])


def step_wardrobe(job):
    """Update only the new bindings. Never re-save a mesh, clip, or the delivered maps."""
    people, materials = lab()[:2]
    surfaces(materials, job['masters'])
    edit, seen = ue.MaterialEditingLibrary, set()
    for i in job['ids']:
        who = people.Person(i, 'r2')
        for slot in who.mesh().materials:
            mi = slot.material_interface
            family, maps, values, _ = materials.tuned(str(slot.material_slot_name), who.p)
            if mi.get_path_name() in seen:
                continue
            if 'Garment' in maps:
                name, value = 'Garment', materials.ingest(maps['Garment'])
                read, write_param = edit.get_material_instance_texture_parameter_value, edit.set_material_instance_texture_parameter_value
            elif family == 'Tile':
                name, value = 'ClothSlot', float(values['ClothSlot'])
                read, write_param = edit.get_material_instance_scalar_parameter_value, edit.set_material_instance_scalar_parameter_value
            else:
                continue
            seen.add(mi.get_path_name())
            if read(mi, name) != value:
                write_param(mi, name, value)
                edit.update_material_instance(mi)
                materials.save(mi)
            if read(mi, name) != value:
                raise RuntimeError(f'{mi.get_name()} lost {name}')
        say(f'{who.stem}: checked {len(seen)} material bindings so far')


def step_import(job):
    people, materials, _ = lab(trial_values(['import']))
    surfaces(materials, job['masters'])
    lib = ue.EditorAssetLibrary
    for i in job['ids']:
        who = people.Person(i, 'r2')
        mark = who.stamp()
        mesh = lib.load_asset(who.path) if lib.does_asset_exist(who.path) else None
        if mesh is None or lib.get_metadata_tag(mesh, 'SJ2Stamp') != mark:
            mesh = people.import_mesh(who)
            lib.set_metadata_tag(mesh, 'SJ2Stamp', mark)
        editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
        for level in range(editor.get_lod_count(mesh)):
            people.sharpen(who, editor, mesh, level)
        people.shadows(who, mesh)
        for path in who.clips():
            if path.stem.rsplit('_', 1)[1] in CLIPS:
                people.import_clip(who, mesh, path)
        widen(who, mesh)
        set_levels(mesh, FARTHER.get(i, SWITCH))
        notes = people.bind(who, mesh)
        if missing := {k: v['missing'] for k, v in notes.items() if v['missing']}:
            raise RuntimeError(f'{who.stem} has no maps for {missing}')
        now = people.inspect(who, mesh)
        say(f"{who.stem} {now['joints']}+{now['helpers']} joints, {now['vertices']} vertices, {now['shapes']} shapes, levels {levels(mesh)}")


def rest_pose(mesh):
    """Joint positions of the mesh itself, read from a component that plays nothing. The skeleton asset can differ."""
    world = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    actor = world.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(), ue.Rotator(), transient=True)
    part = actor.skeletal_mesh_component
    part.set_skeletal_mesh_asset(mesh)
    names = [str(part.get_bone_name(k)) for k in range(part.get_num_bones())]
    out = {n: part.get_socket_transform(n, ue.RelativeTransformSpace.RTS_COMPONENT).translation for n in names}
    world.destroy_actor(actor)
    return out


def poses(who, people, verify, mesh, rest):
    """How far the worst joint is from Blender, in mm: bind pose, stance, and the middle of both clips. `rest` has no cloth joints."""
    marks = who.marks()
    joints, middle = marks['joints'], marks['halfway']
    if set(rest) != set(joints):
        raise RuntimeError(f'{who.stem} has other joints than Blender: {sorted(set(rest) ^ set(joints))}')
    off = dict(BindMesh=round(max(10. * math.dist((t.x, t.y, t.z), middle['Bind']['joints'][n]) for n, t in rest.items()), 4),
               BindSkeleton=verify.joint_error(mesh.skeleton.get_reference_pose(), middle['Bind']['joints']))
    off.update({clip: verify.astray(who.clip(clip), middle[clip]['frame'], middle[clip]['joints']) for clip in CLIPS})
    # The stance is the clip Blender wrote of the standing rig. It is imported to compare and never saved.
    name = f'A_{who.stem}_Stand'
    task, ui = people.fbx_task(people.FBX / f'{name}.fbx', FOLDER + '/_Proof', name, skeleton=mesh.skeleton, import_mesh=False,
                               mesh_type_to_import=ue.FBXImportType.FBXIT_ANIMATION, import_animations=True)
    people.props(ui.anim_sequence_import_data, convert_scene=True, convert_scene_unit=True, force_front_x_axis=False,
                 import_uniform_scale=1.)
    task.options = ui
    people.TOOLS.import_asset_tasks([task])
    stand, = [o for o in task.get_objects() if isinstance(o, ue.AnimSequence)]
    off['Stand'] = verify.astray(stand, 0, joints)
    return off


def check_cloth(mesh, rest, wanted, need):
    """The cloth joints of the mesh are those of the design, rest where it says and hang where it says. Returns what to note."""
    name, have = mesh.get_name(), {n: t for n, t in rest.items() if n.startswith('cloth_')}
    if not wanted:
        need(not have, f'{name} has cloth joints without a design')
        return {}
    need(set(have) == set(wanted['joints']), f'{name} has other cloth joints than its design: {sorted(set(have) ^ set(wanted["joints"]))}')
    off = max(math.dist(have[n].to_tuple(), at) for n, at in zip(wanted['joints'], wanted['atCm']) if n in have)
    need(off < CLOTH_CM, f'{name} has a cloth joint {off:.4f} cm from its place')
    reader = ue.SkeletonModifier()
    reader.set_skeletal_mesh(mesh)
    for n, parent in zip(wanted['joints'], wanted['parents']):
        need(str(reader.get_parent_name(n)) == parent, f'{name} {n} hangs on {reader.get_parent_name(n)} instead of {parent}')
    return dict(cloth=dict(joints=len(have), offCm=round(off, 5)))


def shape_moves(mesh, count):
    """How far a few face shapes move the skin on each level, in cm. Unreal skins the points as it draws them."""
    world = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    out = []
    for level in range(count):
        actor = world.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(), ue.Rotator(), transient=True)
        part = actor.skeletal_mesh_component
        part.set_skeletal_mesh_asset(mesh)
        part.set_update_animation_in_editor(True)

        def points():
            wanted = ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.RENDER_DATA, lod_index=level)
            options = ue.GeometryScriptCopyMeshFromComponentOptions(want_normals=False, want_tangents=False, requested_lod=wanted)
            copy = ue.DynamicMesh()
            ue.GeometryScript_SceneUtils.copy_mesh_from_component(part, copy, options, False)
            listed = ue.GeometryScript_MeshQueries.get_all_vertex_positions(copy, False)
            listed = next(v for v in (listed if isinstance(listed, tuple) else (listed,)) if isinstance(v, ue.GeometryScriptVectorList))
            return [v.to_tuple() for v in ue.GeometryScript_List.convert_vector_list_to_array(listed)]

        rest, far = points(), {}
        for name in PROBES:
            part.set_morph_target(name, 1., False)
            now = points()
            part.set_morph_target(name, 0., False)
            if len(now) != len(rest):
                raise RuntimeError(f'{mesh.get_name()} level {level} changes its points')
            far[name] = round(max(math.dist(a, b) for a, b in zip(rest, now)), 3)
        out.append(far)
        world.destroy_actor(actor)
    return out


def widen(who, mesh):
    """Make room in the bounds for what the clips do. Without it Unreal drops a person whose arm or tool alone is in view."""
    pose, world = ue.AnimPoseExtensions, ue.AnimPoseSpaces.WORLD

    def flat(at):
        out = {}
        for n in pose.get_bone_names(at):
            t = pose.get_bone_pose(at, n, world)
            out[str(n)] = [round(v, 5) for v in (*t.translation.to_tuple(), *(getattr(t.rotation, k) for k in 'xyzw'))]
        return out

    steps = {f'{c} {k}/6': flat(pose.get_anim_pose_at_time(who.clip(c), who.clip(c).get_play_length() * k / 6., ue.AnimPoseEvaluationOptions()))
             for c in CLIPS for k in range(6)}
    told, answer = (SCRATCH / 'read' / f'{name}_{who.i:02d}.json' for name in ('poses', 'reach'))
    told.write_text(json.dumps(dict(rest=flat(mesh.skeleton.get_reference_pose()), steps=steps)), encoding='utf8')
    answer.unlink(missing_ok=True)
    subprocess.run([os.environ['RES_PYTHON'], '-B', __file__, '--reach', str(who.i)], check=True)      # Unreal has no NumPy
    wanted = json.loads(answer.read_text(encoding='utf8'))
    if any(math.dist(mesh.get_editor_property(name).to_tuple(), by) > .01 for name, by in wanted.items()):
        mesh.set_editor_properties({name: ue.Vector(*by) for name, by in wanted.items()})              # one build for both


def read_texture(texture):
    return dict(size=[texture.blueprint_get_size_x(), texture.blueprint_get_size_y()], srgb=texture.get_editor_property('srgb'),
                flipGreen=texture.get_editor_property('flip_green_channel'),
                compression=str(texture.get_editor_property('compression_settings')).split('.')[-1].split(':')[0],
                streams=not texture.get_editor_property('never_stream'), sizeLimit=texture.get_editor_property('max_texture_size'))


def check_mesh(who, mesh, row, then, need):
    """Compare one mesh with what the lab read from its own import. Returns how far the face shapes move on each level."""
    editor, name = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem), who.stem
    for field in ('joints', 'helpers', 'lods', 'vertices', 'material_slots', 'section_slots', 'vertex_colours', 'face_shapes'):
        need(row[field] == then[field], f'{name} {field} is {row[field]}, the lab read {then[field]}')
    box = mesh.get_imported_bounds()
    for got, lab_value in (([2. * v for v in box.box_extent.to_tuple()], then['bounds_cm']), (box.origin.to_tuple(), then['centre_cm'])):
        need(max(abs(a - b) for a, b in zip(got, lab_value)) < .01, f'{name} measures {got}, in the lab {lab_value}')
    moved = shape_moves(mesh, row['lods'])
    need(all(v > .3 for n in (0, 1) for v in moved[n].values()) and not any(moved[2].values()), f'{name} moves its face by {moved} cm')
    need(row['face_shapes'] == SHAPES, f'{name} has {row["face_shapes"]} face shapes')
    need(mesh.skeleton.get_name() == skeleton(name), f'{name} uses {mesh.skeleton.get_name()}')
    need(mesh.get_editor_property('physics_asset') is None, f'{name} has a physics asset')
    need(all(editor.get_lod_build_settings(mesh, n).get_editor_property(what) for n in range(row['lods'])
             for what in (PRECISE if cloth(who.i, who.p.key) else PRECISE[:1])), f'{name} has rounded UVs or weights')
    return moved


def check_levels(name, mesh, switch, need):
    """The saved levels change at the set distances, and no build thins them. Returns them."""
    saved = levels(mesh)
    for fault in level_faults(mesh.get_bounds().sphere_radius, saved, kept_share(mesh), switch):
        need(False, f'{name} {fault}')
    return saved


def check_shadows(who, mesh, row, people, need):
    """Only the slots named in the person's engine.json throw no shadow. Returns the ones that do not."""
    editor, name = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem), who.stem
    bare = {str(s) for s in people.core.settings(who.i, 'engine').get('Mesh', {}).get('NoShadow', [])}
    dark = {row['material_slots'][editor.get_lod_material_slot(mesh, n, k)] for n in range(row['lods'])
            for k in range(editor.get_num_sections(mesh, n)) if not editor.get_section_cast_shadow(mesh, n, k)}
    need(dark == bare, f'{name} has no shadow on {sorted(dark)} instead of {sorted(bare)}')
    return sorted(dark)


def unexpected_scalars(edit, look, values):
    """A removed tuning value must again equal the parent's default, even if the recipe no longer lists it."""
    parent = look.get_editor_property('parent')
    for name in edit.get_scalar_parameter_names(parent):
        if str(name) not in values:
            expected = edit.get_material_default_scalar_parameter_value(parent, name)
            actual = edit.get_material_instance_scalar_parameter_value(look, name)
            if not math.isclose(actual, expected, abs_tol=1e-5):
                yield f'has unlisted {name} {actual} instead of {expected}'


def check_slots(who, mesh, materials, lab_textures, need):
    """Every slot has the parent and the map in each parameter that the recipe gives it, and shows what it shows in the lab.
    Returns {slot: material and maps} and the textures by name."""
    edit, name, bound, pictures = ue.MaterialEditingLibrary, who.stem, {}, {}
    for slot in mesh.materials:
        label, look = str(slot.material_slot_name), slot.material_interface
        need(look.get_path_name().startswith((f'{who.folder}/MI_', f'{materials.BASE}/MI_')), f'{name} {label} uses {look.get_path_name()}')
        parent = look.get_editor_property('parent').get_name()
        maps = {str(n): edit.get_material_instance_texture_parameter_value(look, n) for n in edit.get_texture_parameter_names(look)}
        pictures.update({t.get_name(): t for t in maps.values()})
        shown = {k: t.get_name() for k, t in sorted(maps.items())}
        for fault in slot_faults((parent, shown), expected_maps(materials, label, who.p), lab_textures.get(f'{label} {name}', lab_textures.get(label))):
            need(False, f'{name} {label} {fault}')
        values = materials.tuned(label, who.p)[2]
        if parent in ('M_SJ2_Body', 'M_SJ2_Tile'):
            enabled = materials.moves(label, who.p, values)
            need(bool(edit.get_material_instance_static_switch_parameter_value(look, 'ClothClearance')) == enabled,
                 f'{name} {label} has the wrong cloth clearance switch')
        for fault in unexpected_scalars(edit, look, values):
            need(False, f'{name} {label} {fault}')
        read = {k: round(edit.get_material_instance_scalar_parameter_value(look, k), 4) for k in sorted(values)}
        for k, v in read.items():
            need(abs(v - values[k]) < 1e-3, f'{name} {label} has {k} {v} instead of {values[k]}')
        bound[label] = dict(material=look.get_path_name().split('.')[0], parent=parent, textures=shown, values=read)
    return bound, pictures


def check_person(i, modules, lab_rows, need):
    """Read one person back, compare, and write what was found for record(). Returns the textures the person shows."""
    people, materials, verify = modules
    who = people.Person(i, 'r2')
    mesh, name = who.mesh(), who.stem
    then, = [r for r in lab_rows['residents'] if r['asset'] == name]
    row = verify.row(who, mesh, people.inspect(who, mesh))
    who.tested(mesh, *(who.clip(c) for c in CLIPS))             # stops if one was made from other files than those on disk
    rest = rest_pose(mesh)
    moved = check_mesh(who, mesh, row, then, need)
    hung = check_cloth(mesh, rest, cloth(i, who.p.key), need)
    switch = FARTHER.get(i, SWITCH)
    saved = check_levels(name, mesh, switch, need)
    dark = check_shadows(who, mesh, row, people, need)
    bound, pictures = check_slots(who, mesh, materials, lab_rows['textures'], need)
    off = poses(who, people, verify, mesh, {n: t for n, t in rest.items() if not n.startswith('cloth_')})
    need(max(off.values()) <= LIMIT, f'{name} moves away from Blender, in mm: {off}')
    (SCRATCH / 'read' / f'{i:02d}.json').write_text(json.dumps(dict(
        id=i, key=who.p.key, mesh=mesh.get_path_name().split('.')[0], skeleton=mesh.skeleton.get_path_name().split('.')[0],
        clips={c: dict(asset=who.clip(c).get_path_name().split('.')[0], seconds=round(who.clip(c).get_play_length(), 4)) for c in CLIPS},
        joints=row['joints'], helpers=[n for n in rest if n.startswith('aux_')], **hung, vertices=row['vertices'],
        faceShapes=row['face_shapes'], slots=row['material_slots'], sectionSlots=row['section_slots'], noShadowSlots=dark,
        boundsCm=then['bounds_cm'], centreCm=then['centre_cm'],
        widenedCm={k: [round(v, 2) for v in mesh.get_editor_property(k + '_bounds_extension').to_tuple()] for k in ('negative', 'positive')},
        shapeMovesCm=dict(zip(('level0', 'level1', 'level2'), moved)), sphereRadiusCm=round(mesh.get_bounds().sphere_radius, 4),
        levels=[dict(fromCm=d, screenSize=s, slack=h) for d, (s, h) in zip((0., *switch), saved)],
        materials=bound, jointErrorMm=off, limitMm=LIMIT)), encoding='utf8')
    say(f'{name} read back, joints within {off} mm')
    return pictures


def surface_inputs(master, wardrobe_slots=None, output='MP_FRONT_MATERIAL'):
    """Follow the wires back from the saved surface. Unreal can retain disconnected expressions after a rebuild."""
    edit, rain, slots, levels, shut, seen, gated = ue.MaterialEditingLibrary, set(), set(), [], [], set(), True
    queue = [edit.get_material_property_input_node(master, getattr(ue.MaterialProperty, output))]
    is_rain = lambda n: isinstance(n, ue.MaterialExpressionCollectionParameter)
    is_open = lambda n: isinstance(n, ue.MaterialExpressionScalarParameter) and str(n.get_editor_property('parameter_name')) == 'Exposed'
    while queue:
        node = queue.pop()
        if node is None or node.get_path_name() in seen:
            continue
        seen.add(node.get_path_name())
        if is_rain(node):
            rain.add((node.get_editor_property('collection').get_path_name().split('.')[0], str(node.get_editor_property('parameter_name'))))
        elif isinstance(node, ue.MaterialExpressionScalarParameter):
            at = node.get_editor_property('primitive_data_index') if node.get_editor_property('use_custom_primitive_data') else None
            if is_open(node):
                slots.add(at)
            elif str(node.get_editor_property('parameter_name')) == 'Shut':
                shut.append(at)
            elif str(node.get_editor_property('parameter_name')) == 'GarmentLod':
                levels.append(at)
            elif wardrobe_slots is not None and at is not None:
                wardrobe_slots.add((at, str(node.get_editor_property('parameter_name'))))
        feeds = list(edit.get_inputs_for_material_expression(master, node))
        gated &= not any(map(is_rain, feeds)) or any(map(is_open, feeds))
        queue += feeds
    return rain, slots, gated, levels, shut


def check_cut(materials, need):
    """Hair, lashes and torn cloth cast the shadow of the plain cut-out. The eye itself does not scatter."""
    edit = ue.MaterialEditingLibrary
    for family in ('Lock', 'Strand', 'Card'):
        node = edit.get_material_property_input_node(materials.master(family), ue.MaterialProperty.MP_OPACITY_MASK)
        need(isinstance(node, ue.MaterialExpressionShadowReplace), f'{family} casts a dithered shadow')
    need(materials.master('Eye').get_editor_property('subsurface_profile') is None, 'the eye scatters light, which draws blocks in the iris')


def check_weather(materials, need):
    """The rain and the sky as the saved graphs really read them, and the values of the film on the eye."""
    edit, rain, slots = ue.MaterialEditingLibrary, set(), set()
    for family in materials.BUILDERS:
        found, at, gated, levels, shut = surface_inputs(materials.master(family))
        need(sorted(set(levels)) == ([GARMENT_LOD] if family in ('Body', 'Tile') else []), f'{family} reads the garment level at {levels}')
        need(sorted(set(shut)) == ([SHUT] if family in ('Wet', 'Body') else []), f'{family} reads the lid closure at {shut}')
        need(found == ({(POOL, WET)} if family in RAINED else set()), f'{family} reads {sorted(found)}')
        need(at == (set() if family in ('Eye', 'Mouth') else {EXPOSED}), f'{family} has Exposed in {at}')
        need(gated, f'{family} rains on people under a roof')
        rain, slots = rain | found, slots | at
    film = {n: round(edit.get_material_default_scalar_parameter_value(materials.master('Wet'), n), 4) for n in FILM}
    need(film == FILM, f'the film on the eye has {film}. Build it again with surfaces --masters Wet')
    (pool, scalar), = sorted(rain)[:1] or [(None, None)]
    return dict(collection=pool, scalar=scalar, exposedSlot=min(slots - {None}, default=None)), film


def check_wardrobe(materials, need):
    """Only count inputs that can reach the saved surface or the cut in the optional load."""
    clothing = materials.WARDROBE
    dyes = [*range(12, 21), 23, 25]
    # LightLoad also reaches the inspector's coat normal and the tray's
    # roughness. Check the separate Tile opacity path independently below.
    expected = dict(Body=[*dyes, 21, 22, 24], Tile=[*dyes, 24], Lock=[21, 25], Card=dyes)
    stamps = {}
    for family, indices in expected.items():
        master = materials.master(family)
        slots = set()
        surface_inputs(master, slots)
        need(slots == {(i, clothing.CHANNELS[i]) for i in indices}, f'{family} wardrobe inputs {slots}')
        if family == 'Tile':
            slots.clear()
            surface_inputs(master, slots, 'MP_OPACITY_MASK')
            need(slots == {(i, clothing.CHANNELS[i]) for i in (24, 25)}, f'optional load inputs {slots}')
            need(master.get_editor_property('blend_mode') == ue.BlendMode.BLEND_MASKED, 'Tile does not clip loads')
        stamps[family] = ue.EditorAssetLibrary.get_metadata_tag(master, 'SJ2Wardrobe')
        need(stamps[family] == clothing.stamp(family), f'stale wardrobe on {family}. Rebuild with wardrobe verify')
    return dict(slots=clothing.CHANNELS, parents=stamps, charts=digest(clothing.CHARTS),
                masks={key: digest(clothing.mask(key)) for key in roster().values()})


def check_parents(materials, need):
    """The eight parents compile, and those that get wet know how open the sky is."""
    edit, parents = ue.MaterialEditingLibrary, {}
    for family in materials.BUILDERS:
        master = materials.master(family)
        stats = edit.get_statistics(master)
        need(stats.num_pixel_shader_instructions > 0, f'{family} did not compile')
        need((ue.EditorAssetLibrary.get_metadata_tag(master, 'SJ2Fits') or materials.fit_stamp('')) == materials.fit_stamp(family),
             f'{family} was built from other repairs. Build it again with --masters {family}')
        open_sky = 'Exposed' in {str(n) for n in edit.get_scalar_parameter_names(master)}
        need(open_sky == (family not in ('Eye', 'Mouth')), f'{family} and the scalar Exposed')
        parents[family] = dict(asset=master.get_path_name().split('.')[0], instructions=stats.num_pixel_shader_instructions,
                               samplers=stats.num_samplers, wet=open_sky)
    return parents


def check_pictures(materials, pictures, need):
    """Every texture was made from its file, has its size, is read as the right kind of map and streams."""
    sizes = {n: read_texture(t) for n, t in sorted(pictures.items())}
    drawn = {f.stem: f for f in (*(STAGE / 'Textures').rglob('*.png'), *materials.LAB_MAPS.glob('*.png'),
                                  *(RECORDS / 'Masks').glob('*.png'))}
    for name, got in sizes.items():
        need(got['size'] == picture_size(drawn[name]), f'{name} measures {got["size"]}, its file {picture_size(drawn[name])}')
        stamp = ue.EditorAssetLibrary.get_metadata_tag(pictures[name], 'SJ2Stamp')
        need(stamp == materials.picture_stamp(drawn[name]), f'{name} was made from another file. Import it again')
        tag = name.rsplit('_', 1)[1]
        need(got['srgb'] == (tag in materials.COLOUR) and got['flipGreen'] == (tag == 'N'), f'{name} is read as the wrong kind of map')
        need(got['streams'] and got['sizeLimit'] == 0, f'{name} does not stream at its full size')
    return sizes


def step_verify(job):
    modules = lab()
    materials, lab_rows = modules[1], json.loads(LAB.read_text(encoding='utf8'))
    faults, pictures = [], {}

    def need(ok, text):
        if not ok:
            faults.append(text[:400])
            ue.log_warning('[RES] ' + text)

    for i in job['ids']:
        pictures.update(check_person(i, modules, lab_rows, need))
    parents, (weather, film) = check_parents(materials, need), check_weather(materials, need)
    clothing = check_wardrobe(materials, need)
    check_cut(materials, need)
    check_vertices(materials, need)
    contact = contact_material().verify(need)
    # Until this returns, textures are 32 pixel stand-ins and an instance may still fail to compile.
    ue.AutomationLibrary.finish_loading_before_screenshot()
    old = SCRATCH / 'read/surfaces.json'
    known = json.loads(old.read_text(encoding='utf8'))['textures'] if old.is_file() else {}
    sizes = check_pictures(materials, pictures, need)
    old.write_text(json.dumps(dict(engine=ue.SystemLibrary.get_engine_version(), weather=weather,
                                   eyeFilm=film, parents=parents, soleContact=contact, garmentLodSlot=GARMENT_LOD,
                                   asideSlot=ASIDE, seatSlot=SEAT, slimSlot=SLIM, wardrobe=clothing,
                                   textures={**known, **sizes})), encoding='utf8')
    if faults:
        raise RuntimeError('Verification failed: ' + '; '.join(faults[:20]))


def inside():
    try:
        job = json.loads(os.environ['RES_JOB'])
        globals()['step_' + job['step']](job)
        say('COMPLETE')
    except Exception:  # Unreal exits with 0 here, so the launcher reads the log
        ue.log_error('[RES] failed\n' + traceback.format_exc())


try:
    import unreal as ue
except ImportError:
    ue = None

if __name__ == '__main__':
    if ue:
        inside()
    else:
        raise SystemExit(main())
