"""Photograph the imported Hua Yan in Unreal under the city's own light, in still poses that test the skin weights.

  python tools/dcc/hero/character/look.py                                   everything
  python tools/dcc/hero/character/look.py --states noon,shade --views face,hair --poses rest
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
STATES = {'noon': 'dry', 'shade': 'dry', 'rain': 'rain', 'lamp': 'night'}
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
               'upperarm_l': (-34, 0, 26), 'lowerarm_l': (35, 0, 0), 'upperarm_r': (38, 0, -26), 'lowerarm_r': (45, 0, 0),
               'hair': (-6, 0, 0)},
    'knee': {'thigh_l': (88, 0, 0), 'calf_l': (-96, 0, 0), 'foot_l': (-18, 0, 0), 'upperarm_l': (-20, 0, 28),
             'upperarm_r': (40, 0, -28), 'lowerarm_r': (60, 0, 0), 'head': (-14, 0, 0), 'hair': (2, 0, 0)},
    'swing': {'spine_03': (0, 12, 0), 'upperarm_l': (55, 0, 28), 'lowerarm_l': (50, 0, 0), 'upperarm_r': (-45, 0, -28),
              'lowerarm_r': (25, 0, 0), 'head': (0, -45, 0), 'hair': (0, 9, 4)},
}


def launch(args):
    import import_hero_character as hero
    os.environ.update(HERO_LOOK_STATES=args.states, HERO_LOOK_VIEWS=args.views, HERO_LOOK_POSES=args.poses,
                      HERO_LOOK_TAG=args.tag, HERO_LOOK_MATERIALS='1' if args.materials else '')
    return 0 if hero.launch(['look'], script=__file__) else 1


def rows(name, table):
    asked = [x for x in os.environ.get('HERO_LOOK_' + name, '').split(',') if x]
    return [x for x in table if not asked or x in asked]


def posed(ue, skeleton, name):
    """A one-pose sequence, built joint by joint from the reference pose."""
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
    made = swatches.Stage()
    for group in ('ViewDistance', 'AntiAliasing', 'Shadow', 'GlobalIllumination', 'Reflection', 'PostProcess', 'Texture',
                  'Effects', 'Foliage', 'Shading'):
        ue.SystemLibrary.execute_console_command(made.world, f'sg.{group}Quality 3')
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
    actor = made.spawn(ue.SkeletalMeshActor, swatches.away((0, 0, 0)))
    comp = actor.skeletal_mesh_component
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_skeletal_mesh_asset(mesh)
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property('visibility_based_anim_tick_option',
                             ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    poses = {name: posed(ue, mesh.skeleton, name) for name in rows('POSES', POSES) if name != 'rest'}
    targets = {}
    ue.SystemLibrary.execute_console_command(made.world, 'Editor.AsyncAssetCompilationFinishAll')
    for _ in range(120):
        made.cap.capture_scene()
        yield
    ue.AutomationLibrary.finish_loading_before_screenshot()  # no picture may show the grey stand-in material
    tag = os.environ.get('HERO_LOOK_TAG', '')
    for state in rows('STATES', STATES):
        spot = swatches.away((6000 if state == 'shade' else 0, 0, 0))
        made.state(STATES[state])
        for pose in rows('POSES', POSES):
            comp.stop() if pose == 'rest' else comp.override_animation_data(poses[pose], False, False, 0., 1.)
            if pose == 'rest':
                comp.set_animation_mode(ue.AnimationMode.ANIMATION_BLUEPRINT)
            actor.set_actor_location(ue.Vector(*spot), False, True)
            actor.set_actor_rotation(ue.Rotator(yaw=90.), False)  # facing the sun's side of the yard
            yield from made.settle(first=20)
            ue.AutomationLibrary.finish_loading_before_screenshot()
            for view in rows('VIEWS', VIEWS):
                eye, look, lens, size = VIEWS[view]
                if size not in targets:
                    targets[size] = ue.RenderingLibrary.create_render_target2d(
                        made.world, *size, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
                made.rt = targets[size]
                made.cap.set_editor_property('texture_target', made.rt)
                # Her frame to the world for a yaw of 90: ahead is +Y and her right is -X.
                at = [(spot[0] - p[1], spot[1] + p[0], spot[2] + p[2]) for p in (eye, look)]
                yield from made.shoot(f'{pose}_{state}_{view}' + (f'_{tag}' if tag else ''), *at, lens)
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
        for option in ('states', 'views', 'poses', 'tag'):
            parser.add_argument('--' + option, default='')
        parser.add_argument('--materials', action='store_true')
        raise SystemExit(launch(parser.parse_args()))
    inside(unreal)
