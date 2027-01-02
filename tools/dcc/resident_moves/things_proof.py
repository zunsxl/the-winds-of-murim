"""Photograph the residents in Unreal with their things on, off, and off with the same things beside them as meshes of their own.

    python -B tools/dcc/resident_moves/things_proof.py shoot NAME [--ids 1 7] [--states on]       # Saved/ResidentMoves/proof/NAME
    Saved/ResidentMoves/venv/Scripts/python.exe tools/dcc/resident_moves/things_proof.py compare BEFORE AFTER
    ... sheet NAME [--states on off swap]

States: on, again (the same once more, which shows how much two pictures differ by themselves), off, off1, off2 (the reduced
meshes), swap (off, with SM_..._Left, _Right and _Load in their place), seat (whatever hangs through a turned block rests on it),
crouch and slim (halfway up from a seat, without and with what the surfaces do for a move), stance and stance2 (the first moment of
Idle, twice), walk0 to walk3 (four moments of the delivered Walk). The last six prove that a rebuilt mesh looks as before:

    ... same BEFORE AFTER [--ids 5]      counts the pixels that differ between two folders with these states

    ... depth NAME [--ids 16]      photographs how far away every pixel is, with the surfaces' help and without, and compares the
                                   difference with the levels of steps.py. A step along the line of sight shows nowhere else.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'Saved/ResidentMoves/proof'
CONTENT = '/Game/Characters/Residents'
STATES = 'on', 'again', 'off', 'off1', 'off2', 'swap', 'seat', 'crouch', 'slim', 'stance', 'stance2', 'walk0', 'walk1', 'walk2', 'walk3'
MOMENTS = dict(stance=('Idle', 0.), stance2=('Idle', 0.), **{f'walk{k}': ('Walk', .05 + k / 4.) for k in range(4)})
VIEWS = dict(front=25., back=205.)
SIZE = 900, 1200
ASIDE, SEAT, SLIM = 3, 4, 10
CLIP, SHARE = 'StandUp', .4
FEW = .002                   # share of a picture's pixels that may differ by more than 8, beyond what two shots of one state do
DEEP = 450, 600             # pixels of a picture of depths
BLOCK = 45., 6., -4., 34., 16., 20.      # height, middle, half sizes and yaw of the block, as in the slots from SEAT on


def shoot(name, ids, states):
    import things_unreal
    return 0 if things_unreal.run(__file__, dict(name=name, ids=ids, states=states), OUT / name / 'log.txt', '-RenderOffscreen') else 1


def far_apart(pair):
    """The most and the mean by which two pictures differ, in steps of 256, and how many pixels differ by more than 8."""
    import numpy as np
    from PIL import Image
    first, second = (np.asarray(Image.open(path).convert('RGB'), 'i4') for path in pair)
    far = np.abs(first - second).max(2)
    return int(far.max()), float(far.mean()), int((far > 8).sum())


def compare(before, after):
    """Today's surfaces against the new ones, then the body with its things against the body beside the same things as meshes.
    Each row also has two pictures of the same thing, which never match to the last step because hair and shadows are dithered."""
    from concurrent.futures import ThreadPoolExecutor
    worst = 0
    with ThreadPoolExecutor(6) as pool:
        for title, first, second in (('before and after, things on', (before, 'on'), (after, 'on')), ('things on and things swapped', (after, 'on'), (after, 'swap'))):
            shots = [p.name.removesuffix(f'_{second[1]}.png') for p in sorted((OUT / second[0]).glob(f'*_{second[1]}.png'))]
            file = lambda where, shot: OUT / where[0] / f'{shot}_{where[1]}.png'
            told = list(pool.map(far_apart, [(file(first, s), file(second, s)) for s in shots]))
            usual = list(pool.map(far_apart, [(file(first, s), file((first[0], 'again'), s)) for s in shots]))
            print(f'{title}, {len(shots)} pictures. Most, mean, pixels over 8 | the same of two shots of one state')
            for shot, row, normal in sorted(zip(shots, told, usual), key=lambda r: r[2][2] - r[1][2])[:8]:
                print('  {} | {} {:.4f} {} | {} {:.4f} {}'.format(shot, *row, *normal))
            worst = max([worst, *(row[2] - normal[2] for row, normal in zip(told, usual))])
    return worst


def same(before, after, ids):
    """Stance and Walk of two folders. Prints the worst and returns how many people changed more than FEW of their pixels."""
    from concurrent.futures import ThreadPoolExecutor
    shots = [(i, view, state) for i in ids for view in VIEWS for state in MOMENTS if state != 'stance2']
    file = lambda where, i, view, state: OUT / where / f'{i:02d}_{view}_{state}.png'
    with ThreadPoolExecutor(6) as pool:
        told = dict(zip(shots, pool.map(lambda s: far_apart([file(before, *s), file(after, *s)]), shots)))
        usual = {(i, view): far_apart([file(before, i, view, 'stance'), file(before, i, view, 'stance2')]) for i in ids for view in VIEWS}
    changed = 0
    for i in ids:
        rows = {s: told[s][2] - usual[s[:2]][2] for s in shots if s[0] == i}
        stance, walk = (max((v, s) for s, v in rows.items() if (s[2] == 'stance') == first) for first in (True, False))
        bad = max(stance[0], walk[0]) > FEW * SIZE[0] * SIZE[1]
        changed += bad
        print(f'{i:02d}: pixels over 8 beyond the usual difference in the stance {stance[0]} ({stance[1][1]}, most {told[stance[1]][0]}), in Walk {walk[0]} ({"_".join(map(str, walk[1][1:]))}, '
              f'most {told[walk[1]][0]}), two shots of one state {max(usual[i, v][2] for v in VIEWS)}{" LOOK" if bad else ""}')
    return changed


def sheet(name, states, ids):
    """One picture per four people: a row for each state, front and back."""
    from PIL import Image
    wide, high = 300, 400
    for n in range(0, len(ids), 4):
        group = ids[n:n + 4]
        out = Image.new('RGB', (2 * wide * len(group), high * len(states)))
        for k, i in enumerate(group):
            for r, state in enumerate(states):
                for v, view in enumerate(VIEWS):
                    shot = Image.open(OUT / name / f'{i:02d}_{view}_{state}.png').convert('RGB').crop((75, 150, 825, 1150)).resize((wide, high), Image.LANCZOS)
                    out.paste(shot, ((2 * k + v) * wide, r * high))
        out.save(OUT / name / f'sheet_{group[0]:02d}.jpg', quality=92)
        print(OUT / name / f'sheet_{group[0]:02d}.jpg')


def depths(name, ids):
    """Beside each pixel's change in depth: the step of the point of the bind pose that it showed before."""
    import numpy as np
    from scipy.spatial import cKDTree
    import person as people
    import steps
    look, wrong = steps.Lookup(), 0
    for i in ids:
        points, level = steps.levels_of(people.Person(i))[0]
        level = level[:, 0]
        tree = cKDTree(points)
        for view in VIEWS:
            told = json.loads((OUT / name / f'{i:02d}_{view}.json').read_text(encoding='utf8'))
            near, far = (np.fromfile(OUT / name / f'{i:02d}_{view}_{n}.bin', '<f4').reshape(DEEP[1], DEEP[0]) for n in (0, 1))
            wide = np.tan(np.radians(told['fov'] / 2.))
            x, y = np.meshgrid((np.arange(DEEP[0]) + .5) / DEEP[0] * 2. - 1., (DEEP[1] / 2. - np.arange(DEEP[1]) - .5) / DEEP[0] * 2.)
            ray = np.array(told['ahead']) + (x[..., None] * np.array(told['right']) + y[..., None] * np.array(told['up'])) * wide
            place = np.array(told['eye']) + ray * near[..., None]
            off, k = tree.query(place.reshape(-1, 3), distance_upper_bound=.7)
            on = np.isfinite(off).reshape(near.shape) & (place[..., 2] > 20.)
            want = np.where(on, level[np.minimum(k, len(level) - 1)].reshape(near.shape) * look.step() / np.linalg.norm(ray, axis=-1), 0.)
            gap = np.abs(far - near - want)[on]
            moved = np.abs(want[on]) > .5
            good = float((gap < .6).mean())
            wrong += good < .8
            print(f'{i:02d} {view}: {on.sum()} pixels, {100 * moved.mean():.0f} % of them should step, {want[on].min():.1f} to {want[on].max():.1f} cm. '
                  f'{100 * good:.1f} % go where they should, middle error {np.median(gap):.3f} cm')
    return int(wrong > 0)


def main(arguments):
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=('shoot', 'compare', 'same', 'sheet', 'depth'))
    parser.add_argument('names', nargs='+')
    parser.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    parser.add_argument('--states', nargs='+', choices=STATES, default=list(STATES))
    a = parser.parse_args(arguments)
    if a.step == 'shoot':
        return shoot(a.names[0], a.ids, a.states)
    if a.step == 'depth':
        return shoot(a.names[0], a.ids, ['depth']) or depths(a.names[0], a.ids)
    if a.step == 'sheet':
        sheet(a.names[0], a.states, a.ids)
        return 0
    if a.step == 'same':
        return int(same(*a.names, a.ids) > 0)
    print('pixels over 8 beyond the usual difference:', compare(*a.names))
    return 0


# Everything below runs inside Unreal -----------------------------------------------------------------------------------

def keys():
    found = {}
    for path in (ROOT / 'Content/Characters/Residents').glob('*/SK_SJ2_*.uasset'):
        found[int(path.stem.split('_')[2])] = path.stem.removeprefix('SK_')
    return found


class Studio:
    def __init__(self):
        self.world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        for actor in self.actors.get_all_level_actors():
            if isinstance(actor, (ue.StaticMeshActor, ue.ExponentialHeightFog, ue.VolumetricCloud, ue.Light)):
                self.actors.destroy_actor(actor)
        self.target = ue.RenderingLibrary.create_render_target2d(self.world, *SIZE, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        self.eye = self.spawn(ue.SceneCapture2D)
        part = self.part = self.eye.capture_component2d
        part.set_editor_properties(dict(texture_target=self.target, capture_source=ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR, capture_every_frame=False,
                                        capture_on_movement=False, always_persist_rendering_state=False, fov_angle=22.))
        look = part.get_editor_property('post_process_settings')
        look.set_editor_properties(dict(override_auto_exposure_method=True, auto_exposure_method=ue.AutoExposureMethod.AEM_MANUAL,
                                        override_auto_exposure_apply_physical_camera_exposure=True, auto_exposure_apply_physical_camera_exposure=False,
                                        override_auto_exposure_bias=True, auto_exposure_bias=.5))
        part.set_editor_property('post_process_settings', look)
        floor = self.spawn(ue.StaticMeshActor)
        floor.static_mesh_component.set_static_mesh(ue.load_asset('/Engine/BasicShapes/Cube'))
        floor.set_actor_scale3d(ue.Vector(6., 6., .1))
        floor.set_actor_location(ue.Vector(0., 0., -5.), False, False)

        for turn, tilt, lux in ((-115., -38., 7.), (65., -30., 7.), (170., -55., 2.)):      # one ahead, one behind, one from the side
            sun = self.spawn(ue.DirectionalLight)
            sun.root_component.set_mobility(ue.ComponentMobility.MOVABLE)
            sun.set_actor_rotation(ue.Rotator(pitch=tilt, yaw=turn, roll=0.), False)
            sun.light_component.set_intensity(lux)
            sun.light_component.set_editor_property('atmosphere_sun_light', False)

    def spawn(self, kind):
        return self.actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)

    def look(self, view):
        import math
        a, far = math.radians(view), 520.
        # The mesh faces +Y, and its left is +X.
        spot = ue.Vector(far * math.sin(a), far * math.cos(a), 150.)
        self.eye.set_actor_location_and_rotation(spot, ue.MathLibrary.find_look_at_rotation(spot, ue.Vector(0., 0., 98.)), False, False)
        for _ in range(3):
            self.part.capture_scene()


def stand(studio, mesh, place=None):
    """A thing in its own actor. In the bind pose it stands where it was modelled."""
    actor = studio.spawn(ue.StaticMeshActor)
    actor.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
    actor.static_mesh_component.set_static_mesh(mesh)
    actor.static_mesh_component.set_custom_primitive_data_float(0, 1.)
    if place:
        actor.set_actor_transform(place, False, False)
    return actor


def beside(studio, state, home, name):
    """What stands next to the body in this state, made anew each time so that no cached shadow of it is left."""
    if state == 'swap':
        paths = [f'{home}/SM_{name}_{what}' for what in ('Left', 'Right', 'Load')]
        return [stand(studio, ue.load_asset(path)) for path in paths if ue.EditorAssetLibrary.does_asset_exist(path)]
    if state == 'seat':
        top, x, y, half_x, half_y, yaw = BLOCK
        return [stand(studio, ue.load_asset('/Engine/BasicShapes/Cube'), ue.Transform(ue.Vector(x, y, top - 3.), ue.Rotator(pitch=0., yaw=yaw, roll=0.),
                                                                                     ue.Vector(half_x / 50., half_y / 50., .06)))]
    return []


def pose(body, clip, share):
    """Show one moment of a clip. Nothing ticks here, so only a change of the animation mode makes the joints move."""
    asset = ue.load_asset(clip)
    if asset is None:
        raise RuntimeError(f'{clip} is missing')
    seconds = share * asset.get_play_length()
    body.set_animation_mode(ue.AnimationMode.ANIMATION_BLUEPRINT)
    body.override_animation_data(asset, False, False, seconds, 1.)
    body.set_position(seconds, False)


def measure(studio, i, name, folder):
    """How far away every pixel is in the bind pose, without and with the surfaces' help."""
    import array
    body = studio.spawn(ue.SkeletalMeshActor).skeletal_mesh_component
    body.set_skeletal_mesh_asset(ue.load_asset(f'{CONTENT}/{name.split("_", 2)[2]}/SK_{name}'))
    body.set_custom_primitive_data_float(SLIM + 1, float(i))
    body.set_forced_lod(1)
    target = ue.RenderingLibrary.create_render_target2d(studio.world, *DEEP, ue.TextureRenderTargetFormat.RTF_RGBA32F)
    usual = {n: studio.part.get_editor_property(n) for n in ('texture_target', 'capture_source')}
    studio.part.set_editor_properties(dict(texture_target=target, capture_source=ue.SceneCaptureSource.SCS_SCENE_DEPTH))
    for view, angle in VIEWS.items():
        for on in (0, 1):
            body.set_custom_primitive_data_float(SLIM, float(on))
            studio.look(angle)
            ue.AutomationLibrary.finish_loading_before_screenshot()
            studio.look(angle)
            pixels = ue.RenderingLibrary.read_render_target_raw_pixel_area(studio.world, target, 0, 0, *DEEP, normalize=False)
            (folder / f'{i:02d}_{view}_{on}.bin').write_bytes(array.array('f', [p.r for p in pixels]).tobytes())
        eye = studio.eye.get_actor_transform()
        way = lambda v: eye.transform_direction(ue.Vector(*v)).to_tuple()
        (folder / f'{i:02d}_{view}.json').write_text(json.dumps(dict(eye=eye.translation.to_tuple(), ahead=way((1, 0, 0)), right=way((0, 1, 0)), up=way((0, 0, 1)),
                                                                     fov=studio.part.get_editor_property('fov_angle'))), encoding='utf8')
    studio.part.set_editor_properties(usual)
    studio.actors.destroy_actor(body.get_owner())
    ue.log(f'[THINGS] {i:02d} {name} measured')


def person(studio, i, name, states, folder, first):
    home = f'{CONTENT}/{name.split("_", 2)[2]}'
    actor = studio.spawn(ue.SkeletalMeshActor)
    body = actor.skeletal_mesh_component
    body.set_skeletal_mesh_asset(ue.load_asset(f'{home}/SK_{name}'))
    body.set_custom_primitive_data_float(0, 1.)
    body.set_custom_primitive_data_float(SLIM + 1, float(i))
    if {'crouch', 'slim', *MOMENTS} & set(states):
        body.set_editor_property('use_ref_pose_on_init_anim', False)
        body.set_editor_property('visibility_based_anim_tick_option', ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        body.set_update_animation_in_editor(True)
    for state in states:
        own = beside(studio, state, home, name)
        if state in ('crouch', 'slim'):
            pose(body, f'{home}/A_{name}_{CLIP}', SHARE)
        elif state in MOMENTS:
            pose(body, f'{home}/A_{name}_{MOMENTS[state][0]}', MOMENTS[state][1])
        body.set_custom_primitive_data_float(ASIDE, 0. if state in ('on', 'again', 'seat', *MOMENTS) else float(i))
        body.set_custom_primitive_data_float(SLIM, float(state == 'slim'))
        for k, value in enumerate(BLOCK):
            body.set_custom_primitive_data_float(SEAT + k, value if state == 'seat' else 0.)
        level = {'off1': 1, 'off2': 2}.get(state, 0)
        body.set_custom_primitive_data_float(2, float(level))
        body.set_forced_lod(level + 1)
        for _ in range(6 if state == 'swap' and i == first else 2 if state in ('on', 'off', 'swap', 'stance') else 1):     # surfaces compile when first drawn
            for angle in VIEWS.values():
                studio.look(angle)
            ue.AutomationLibrary.finish_loading_before_screenshot()
        for view, angle in VIEWS.items():
            studio.look(angle)
            ue.RenderingLibrary.export_render_target(studio.world, studio.target, str(folder), f'{i:02d}_{view}_{state}.png')
        for thing in own:
            studio.actors.destroy_actor(thing)
    studio.actors.destroy_actor(actor)
    ue.log(f'[THINGS] {i:02d} {name}')


def inside():
    try:
        job = json.loads(os.environ['THINGS_JOB'])
        studio, names = Studio(), keys()
        for command in ('r.AntiAliasingMethod 0', 'r.MotionBlurQuality 0', 'r.BloomQuality 0'):
            ue.SystemLibrary.execute_console_command(studio.world, command)
        for i in job['ids']:
            if job['states'] == ['depth']:
                measure(studio, i, names[i], OUT / job['name'])
            else:
                person(studio, i, names[i], job['states'], OUT / job['name'], job['ids'][0])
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
        raise SystemExit(main(sys.argv[1:]))
