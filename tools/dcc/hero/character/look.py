"""Photograph the imported Hua Yan in Unreal under the city's own light, in still poses that test the skin weights.

  python tools/dcc/hero/character/look.py                                   everything
  python tools/dcc/hero/character/look.py --states noon,shade --views face,hair --poses rest
  python tools/dcc/hero/character/look.py --low --states noon --poses clip:Jog:0.25     the Low preset, a real clip at a quarter
  python tools/dcc/hero/character/look.py --city market-turn,inspection-yard            in the city map, never saved
  python tools/dcc/hero/character/look.py --materials ...                   rebuild and save the materials first

The stage is the project's swatch stage (sun, sky and exposure limits follow Content/Data/Crossings/Atmosphere.json) with
Lumen light and reflections at the Epic preset. Nothing is saved to Content. Images: Saved/HeroTeam/character/look.
"""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools/ue_import')]
OUT = ROOT / 'Saved/HeroTeam/character/look'
FOLDER, TEMP = '/Game/Characters/HuaYan', '/Game/Characters/HuaYan/_Look'
STATES = {'noon': 'dry', 'shade': 'dry', 'rain': 'rain', 'lamp': 'night', 'sidesun': 'dry'}
# Eye and target from her feet, cm: x ahead of her, y to her right, z up. Then the level lens angle and the picture size.
VIEWS = {
    'front': ((600, 0, 157), (0, 0, 88), 23., (960, 1440)), 'side': ((0, -600, 157), (0, 0, 88), 23., (960, 1440)),
    'back': ((-600, 0, 157), (0, 0, 88), 23., (960, 1440)), 'quarter': ((-430, 430, 157), (0, 0, 88), 23., (960, 1440)),
    'game': ((-350, 75, 160), (0, 75, 141.6), 75., (1600, 900)),
    'portrait': ((195, 48, 154), (3, 0, 150), 13., (1200, 1200)), 'face': ((200, 0, 152), (4, 0, 150.5), 7.4, (1200, 1200)),
    'profile': ((0, -200, 152), (0, 0, 150.5), 9.5, (1200, 1200)),
    'hair': ((-190, 60, 158), (-4, 0, 138), 22., (1200, 1200)), 'hairback': ((-200, 0, 152), (-4, 0, 130), 24., (1200, 1200)),
    'feet': ((120, -170, 60), (0, 0, 14), 20., (1200, 900)), 'heels': ((-170, -110, 45), (0, 0, 14), 20., (1200, 900)),
}
POSES = {  # joint: (pitch, yaw, roll) in degrees about the figure's own axes. Pitch above zero carries a hanging limb forward
    'rest': {},
    'stride': {'pelvis': (-6, 0, 0), 'thigh_l': (44, 0, 0), 'calf_l': (-14, 0, 0), 'foot_l': (-6, 0, 0),
               'thigh_r': (-24, 0, 0), 'calf_r': (-30, 0, 0), 'foot_r': (-16, 0, 0), 'ball_r': (30, 0, 0),
               'upperarm_l': (-34, 0, -26), 'lowerarm_l': (35, 0, 0), 'upperarm_r': (38, 0, 26), 'lowerarm_r': (45, 0, 0),
               'hair': (-6, 0, 0)},
    'knee': {'thigh_l': (88, 0, 0), 'calf_l': (-96, 0, 0), 'foot_l': (-18, 0, 0), 'upperarm_l': (-20, 0, -28),
             'upperarm_r': (40, 0, 28), 'lowerarm_r': (60, 0, 0), 'head': (-14, 0, 0), 'hair': (2, 0, 0)},
    'swing': {'spine_03': (0, 12, 0), 'upperarm_l': (55, 0, -28), 'lowerarm_l': (50, 0, 0), 'upperarm_r': (-45, 0, 28),
              'lowerarm_r': (25, 0, 0), 'head': (0, -45, 0), 'hair': (0, 9, 4)},
}


CLOSE = ('portrait', 'face', 'profile', 'hair', 'hairback', 'feet')
# What a run without choices takes: light, pose, views, opacity.
PLAN = [*((state, 'rest', ('front', 'side', 'back', *CLOSE), 1.) for state in ('noon', 'shade', 'rain', 'lamp')),
        ('sidesun', 'rest', ('portrait', 'hair'), 1.), ('noon', 'rest', ('portrait', 'game'), .5),
        *(('noon', pose, ('front', 'side', 'quarter', 'hairback', 'heels'), 1.) for pose in ('stride', 'knee', 'swing')),
        ('shade', 'stride', ('game',), 1.), ('noon', 'rest', ('game',), 1.)]


def shots():
    chosen = {name: rows(name, table) for name, table in (('STATES', STATES), ('VIEWS', VIEWS), ('POSES', POSES))}
    if any(os.environ.get('HERO_LOOK_' + name) for name in chosen):
        return [(state, pose, chosen['VIEWS'], 1.) for state in chosen['STATES'] for pose in chosen['POSES']]
    return PLAN


def launch(args):
    import import_hero_character as hero
    os.environ.update(HERO_LOOK_STATES=args.states, HERO_LOOK_VIEWS=args.views, HERO_LOOK_POSES=args.poses,
                      HERO_LOOK_TAG=args.tag, HERO_LOOK_LOW='1' if args.low else '', HERO_LOOK_CITY=args.city, HERO_LOOK_MATERIALS='1' if args.materials else '')
    return 0 if hero.launch(['look'], script=__file__) else 1


def rows(name, table):
    asked = [x for x in os.environ.get('HERO_LOOK_' + name, '').split(',') if x]
    return [x for x in table if not asked or x in asked] + [x for x in asked if x.startswith('clip:')]


def posed(ue, skeleton, name):
    """A one-pose sequence, built joint by joint from the reference pose, or a finished clip."""
    if name.startswith('clip:'):
        return ue.load_asset(f'{FOLDER}/Animations/A_HuaYan_' + name.split(':')[1])
    lib, math = ue.AnimPoseExtensions, ue.MathLibrary
    ref = skeleton.get_reference_pose()
    bones = [str(b) for b in lib.get_bone_names(ref)]
    old = {b: lib.get_bone_pose(ref, b, ue.AnimPoseSpaces.WORLD) for b in bones}
    local = {b: lib.get_bone_pose(ref, b, ue.AnimPoseSpaces.LOCAL) for b in bones}
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    mesh = ue.load_asset(FOLDER + '/SK_HuaYan')
    turns, now, out = POSES[name], {}, {}
    for bone in bones:
        parent = str(editor.get_bone_parent(mesh, bone))
        here = math.compose_transforms(local[bone], now[parent]) if parent in now else old[bone]
        turn = turns.get('hair' if bone.startswith('hair_') else bone)
        if turn:
            spin = ue.Rotator(pitch=turn[0], yaw=turn[1], roll=turn[2])
            here = ue.Transform(location=here.translation, rotation=math.compose_rotators(here.rotation.rotator(), spin),
                                scale=here.scale3d)
        now[bone] = here
        out[bone] = math.make_relative_transform(here, now[parent]) if parent in now else here
    factory = ue.AnimSequenceFactory()
    factory.set_editor_property('target_skeleton', skeleton)
    clip = ue.AssetToolsHelpers.get_asset_tools().create_asset('A_Look_' + name, TEMP, ue.AnimSequence, factory)
    control = clip.get_editor_property('controller') if hasattr(clip, 'controller') else clip.controller
    control.set_frame_rate(ue.FrameRate(30, 1), False)
    control.set_number_of_frames(ue.FrameNumber(1), False)
    for bone, pose in out.items():
        control.add_bone_curve(bone, False)
        control.set_bone_track_keys(bone, [pose.translation] * 2, [pose.rotation] * 2, [pose.scale3d] * 2, False)
    return clip


def stage(ue):
    from tools.shuangjin.surface import swatches
    swatches.TMP = TEMP
    low, city = os.environ.get('HERO_LOOK_LOW'), os.environ.get('HERO_LOOK_CITY')
    os.environ['SJS_QUALITY'] = 'low' if low else ''  # the stage takes its light and reflection methods from this
    if city:
        from tools.shuangjin.surface import city_shots
        if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(city_shots.MAP):
            raise RuntimeError('Could not open the city map')
        made = city_shots.City()
    else:
        made = swatches.Stage()
    for group in ('ViewDistance', 'AntiAliasing', 'Shadow', 'GlobalIllumination', 'Reflection', 'PostProcess', 'Texture',
                  'Effects', 'Foliage', 'Shading'):
        ue.SystemLibrary.execute_console_command(made.world, f'sg.{group}Quality {0 if low else 3}')
    if city:
        return made, swatches
    cube, plane = (swatches.load(f'/Engine/BasicShapes/{n}') for n in ('Cube', 'Plane'))
    # A sunlit yard, and 60 m away the same yard in the shadow of a tall wall, open to the sky.
    def solid(mesh, at, scale, tone):
        part = made.put(mesh, at, scale=scale)
        paint = part.create_dynamic_material_instance(0, swatches.load('/Engine/BasicShapes/BasicShapeMaterial'))
        paint.set_vector_parameter_value('Color', ue.LinearColor(*tone, 1.))

    solid(plane, (0, 0, 0), (300, 300, 1), (.20, .19, .175))
    for x in (0, 6000):
        solid(cube, (x, -700, 200), (24, .3, 4), (.42, .38, .32))
    solid(cube, (6000, 1000, 1500), (90, .4, 30), (.42, .38, .32))
    made.lamp((190, 160, 225), 70, 2300, 900)
    made.lamp((-230, -170, 240), 45, 2100, 900)
    return made, swatches


def figure(ue, made, mesh, clip, share):
    """A fresh actor per pose. An editor component does not take a second sequence reliably."""
    actor = made.spawn(ue.SkeletalMeshActor)
    comp = actor.skeletal_mesh_component
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_skeletal_mesh_asset(mesh)
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property('visibility_based_anim_tick_option',
                             ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    if clip:
        comp.override_animation_data(clip, False, False, share * clip.get_play_length(), 1.)
    return actor, comp


def places(ue, swatches, state):
    """(name, ground point, yaw she faces): the stage, or streets of the city 3.5 m ahead of a registered view."""
    asked = [x for x in os.environ.get('HERO_LOOK_CITY', '').split(',') if x]
    if not asked:
        return [('', swatches.away((6000 if state == 'shade' else 0, 0, 0)), 90.)]
    from tools.shuangjin.surface import city_shots
    table, _ = city_shots.views()
    world, out = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world(), []
    for name in asked:
        e, south, h, le, ls, _ = table[name]
        a, b = ue.Vector(*city_shots.to_ue(e, south, h)), ue.Vector(*city_shots.to_ue(le, ls, h))
        ahead = ue.MathLibrary.find_look_at_rotation(a, b)
        ground = a + ahead.get_forward_vector() * 350.
        hit = ue.SystemLibrary.line_trace_single(world, ground + ue.Vector(0, 0, 120), ground - ue.Vector(0, 0, 300),
                                                 ue.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], ue.DrawDebugTrace.NONE, True)
        z = hit.to_tuple()[4].z if hit else ground.z
        out.append(('_' + name, (ground.x, ground.y, z), ahead.yaw))
    return out


def light(ue, made, state):
    made.state(STATES[state])
    if state == 'sidesun':  # the same sun a quarter turn round: a real highlight has to move with it
        made.sun.get_owner().set_actor_rotation(ue.Rotator(pitch=-42., yaw=-40.), False)
        made.sky.recapture_sky()
    if state == 'shade':  # let the eye adapt, as it does when a street lies wholly in shadow
        grade = made.cap.get_editor_property('post_process_settings')
        grade.set_editor_property('auto_exposure_min_brightness', -1.8)
        made.cap.set_editor_property('post_process_settings', grade)


def frames(ue):
    OUT.mkdir(parents=True, exist_ok=True)
    if os.environ.get('HERO_LOOK_MATERIALS'):
        import import_hero_character as hero
        hero.step_materials()
    made, swatches = stage(ue)
    made.out = OUT
    mesh = swatches.load(FOLDER + '/SK_HuaYan')
    for path in ue.EditorAssetLibrary.list_assets(FOLDER + '/Textures'):
        ue.load_asset(path.split('.')[0]).set_force_mip_levels_to_be_resident(900.)
    swatches.hold_textures()
    plan = shots()
    poses = {name: posed(ue, mesh.skeleton, name) for name in {row[1] for row in plan} if name != 'rest'}
    targets = {}
    ue.SystemLibrary.execute_console_command(made.world, 'Editor.AsyncAssetCompilationFinishAll')
    for _ in range(120):
        made.cap.capture_scene()
        yield
    ue.AutomationLibrary.finish_loading_before_screenshot()  # no picture may show the grey stand-in material
    tag = os.environ.get('HERO_LOOK_TAG', '')
    lit = None
    for state, pose, views, opacity in plan:
        if state != lit:
            light(ue, made, state)
            lit = state
        share = float(pose.split(':')[2]) if pose.count(':') == 2 else 0.
        actor, comp = figure(ue, made, mesh, poses.get(pose), share)
        comp.set_scalar_parameter_value_on_materials('HeroOpacity', opacity)
        for place, spot, yaw in places(ue, swatches, state):
            actor.set_actor_location_and_rotation(ue.Vector(*spot), ue.Rotator(yaw=yaw), False, True)
            yield from made.settle(first=20)
            ue.AutomationLibrary.finish_loading_before_screenshot()
            ahead, right = actor.get_actor_forward_vector(), actor.get_actor_right_vector()
            for view in views:
                eye, look, lens, size = VIEWS[view]
                if size not in targets:
                    targets[size] = ue.RenderingLibrary.create_render_target2d(
                        made.world, *size, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
                made.rt = targets[size]
                made.cap.set_editor_property('texture_target', made.rt)
                at = [(spot[0] + ahead.x * p[0] + right.x * p[1], spot[1] + ahead.y * p[0] + right.y * p[1], spot[2] + p[2])
                      for p in (eye, look)]
                name = f'{pose.replace(":", "-")}_{state}{place}_{view}' + (f'_opacity{round(opacity * 100)}' if opacity < 1. else '')
                yield from made.shoot(name + ('_low' if os.environ.get('HERO_LOOK_LOW') else '') + (f'_{tag}' if tag else ''),
                                      *at, lens)
        made.actors.destroy_actor(actor)
    ue.EditorAssetLibrary.delete_directory(TEMP)


def inside(ue):
    run = frames(ue)

    def tick(_):
        if run.gi_running:
            return
        try:
            next(run)
            return
        except StopIteration:
            ue.log('[HERO] COMPLETE')
        except Exception:
            ue.log_error('[HERO] look failed\n' + traceback.format_exc())
        ue.unregister_slate_post_tick_callback(handle)
        ue.EditorPythonScripting.set_keep_python_script_alive(False)

    handle = ue.register_slate_post_tick_callback(tick)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)


if __name__ == '__main__':
    try:
        import unreal
    except ImportError:
        import argparse
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        for option in ('states', 'views', 'poses', 'tag', 'city'):
            parser.add_argument('--' + option, default='')
        for option in ('materials', 'low'):
            parser.add_argument('--' + option, action='store_true')
        raise SystemExit(launch(parser.parse_args()))
    inside(unreal)
