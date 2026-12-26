"""Render the imported skeletal assets with UE in the isolated study project."""
import os
from pathlib import Path
import sys
import hashlib
import json
import traceback

import unreal as ue

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from engine_pose import name, BASE, ASSET, component_point
from math import atan, degrees, dist
from engine_check import LAB, PEOPLE


FOLDER = LAB.parent / 'lit'
V = ue.Vector
R = ue.Rotator


class Stage:
    def __init__(self):
        self.world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        if not self.world:
            raise ValueError('No editor world')
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        for cmd in ('r.ShadowQuality 4', 'r.AntiAliasingMethod 1',
                    'r.Shadow.Virtual.Enable 0', 'r.DynamicGlobalIlluminationMethod 0',
                    'r.AmbientOcclusionLevels 0', 'r.ReflectionMethod 0',
                    'r.ScreenPercentage 100', 'r.DefaultFeature.AutoExposure 0',
                    'r.MotionBlurQuality 0', 'r.BloomQuality 0'):
            ue.SystemLibrary.execute_console_command(self.world,cmd)
        self.plinth((0,0,-20.1), (25.,25.,.4))
        self.plinth((0,-315.,240.), (25.,.2,8.))
        for pitch, yaw, power, tint, shadows in (
                (-43., -52., 3.05, (1.,.929,.846), True),
                (-12., -138., 1.87, (.781,.901,1.), False),
                (-35., 128., 2.87, (1.,.884,.696), True),
                (9., -88., 1.82, (.845,.907,1.), False),
                (58., 88., .65, (.92,.94,1.), False),
                (4., 24., .96, (.9,.96,1.), False)):
            actor = self.spawn(ue.DirectionalLight,(0.,0.,290.),R(pitch=pitch,yaw=yaw))
            light = actor.get_component_by_class(ue.DirectionalLightComponent)
            light.set_mobility(ue.ComponentMobility.MOVABLE)
            light.set_intensity(power*1.32)
            light.set_light_color(ue.LinearColor(*tint,1.))
            light.set_editor_property('cast_shadows', shadows)
            light.set_editor_property('light_source_angle',4.)
        # A soft portrait fill produces a shallow reflection across the eyes.
        self.window = self.spawn(ue.RectLight, (0.,138.,196.), R(pitch=-14.,yaw=-109.))
        self.fill = self.window.get_component_by_class(ue.RectLightComponent)
        self.fill.set_mobility(ue.ComponentMobility.MOVABLE)
        self.fill.set_editor_property('cast_shadows',False)
        self.fill.set_source_width(23.)
        self.fill.set_source_height(16.)
        self.fill.set_attenuation_radius(300.)
        self.fill.set_intensity(2.5)
        self.fill.set_specular_scale(1.25)
        self.fill.set_visibility(False)
        self.camera = self.spawn(ue.SceneCapture2D, (0.,600.,157.), R(pitch=-5.5, yaw=-90.))
        self.capture = self.camera.get_component_by_class(ue.SceneCaptureComponent2D)
        self.capture.set_editor_property('capture_every_frame',False)
        self.capture.set_editor_property('capture_on_movement',False)
        self.capture.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        self.capture.set_editor_property('fov_angle',39.)
        grade = self.capture.get_editor_property('post_process_settings')
        for key,value in [('color_contrast',.75),('color_saturation',1.),('color_gamma',1.09)]:
            grade.set_editor_property('override_'+key,True)
            grade.set_editor_property(key,ue.Vector4(1.,1.,1.,value))
        grade.set_editor_property('override_vignette_intensity',True)
        grade.set_editor_property('vignette_intensity',0.)
        self.capture.set_editor_property('post_process_settings',grade)
        self.target = ue.RenderingLibrary.create_render_target2d(
            self.world, 2304, 1296, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        self.capture.set_editor_property('texture_target',self.target)
        self.close = ue.RenderingLibrary.create_render_target2d(
            self.world, 1152, 1152, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        self.cast = []
        self.expect = {}
        animation = ue.get_default_object(ue.AnimationSettings)
        animation.set_editor_property('tick_animation_on_skeletal_mesh_init', True)

    def spawn(self, cls, xyz, rot=None):
        return self.actors.spawn_actor_from_class(cls,V(*xyz),rot or R(),transient=True)

    def plinth(self, loc, scale):
        obj = self.spawn(ue.StaticMeshActor,loc)
        piece = obj.get_component_by_class(ue.StaticMeshComponent)
        piece.set_mobility(ue.ComponentMobility.MOVABLE)
        piece.set_static_mesh(ASSET.load_asset('/Engine/BasicShapes/Cube'))
        wall = ASSET.load_asset('/Engine/BasicShapes/BasicShapeMaterial')
        surface = piece.create_dynamic_material_instance(0,wall)
        surface.set_vector_parameter_value('Color',ue.LinearColor(.27,.298,.299,1.))
        piece.set_cast_shadow(False)
        obj.set_actor_scale3d(V(*scale))
        return obj

    def load(self, group):
        for actor, _ in self.cast:
            self.actors.destroy_actor(actor)
        self.cast.clear()
        self.expect.clear()
        for j, p in enumerate(group):
            mesh = ASSET.load_asset(f'{BASE}/{p.key}/{p.stem}')
            pose = ASSET.load_asset(f'{BASE}/Inspection/{name(p)}')
            if not isinstance(mesh,ue.SkeletalMesh) or not isinstance(pose,ue.AnimSequence):
                raise ValueError('Missing lab asset for ' + p.stem)
            actor = self.spawn(ue.SkeletalMeshActor,((j-(len(group)-1)/2)*99.,0.,0.))
            comp = actor.get_component_by_class(ue.SkeletalMeshComponent)
            comp.set_mobility(ue.ComponentMobility.MOVABLE)
            comp.set_editor_property('use_ref_pose_on_init_anim',False)
            comp.set_skeletal_mesh_asset(mesh)
            comp.override_animation_data(pose,False,False,0.,1.)
            comp.set_position(0.,False)
            comp.set_update_animation_in_editor(True)
            comp.set_component_tick_enabled(True)
            comp.set_editor_property('visibility_based_anim_tick_option',
                                     ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            comp.set_cast_shadow(True)
            self.cast.append((actor,comp))
            instant = ue.AnimPoseExtensions.get_anim_pose_at_frame(pose,0,ue.AnimPoseEvaluationOptions())
            self.expect[comp] = component_point(instant,'hand_l')
        ue.AutomationLibrary.finish_loading_before_screenshot()

    def portraits(self, people):
        # Keep the four residents and their shadows in the same light. Focus
        # a second camera framing on each imported high-detail head at 2 m.
        original = self.camera.get_actor_location()
        pose = self.camera.get_actor_rotation()
        self.capture.set_editor_property('texture_target',self.close)
        records = []
        self.fill.set_visibility(True)
        try:
            for person,(actor,comp) in zip(people,self.cast):
                if comp.get_predicted_lod_level()!=0:
                    raise ValueError('Portrait is not at full resolution')
                centre = actor.get_actor_location()
                span = max(.627, .348*person.height) + (.081 if person.i in (2,6,17) else 0.)
                altitude = 100*(person.height+.038-span*.5)
                if person.i == 25:
                    span, altitude = .406, 150.1
                self.window.set_actor_location(V(centre.x+48., centre.y+138., altitude+42.),False,True)
                self.camera.set_actor_location_and_rotation(
                    V(centre.x,centre.y+200.,altitude+5.586),R(pitch=-1.6,yaw=-90.),False,True)
                self.capture.set_editor_property('fov_angle',degrees(2*atan(span/4.)))
                self.capture.capture_scene()
                name = f'face_{person.i:02d}.png'
                ue.RenderingLibrary.export_render_target(self.world,self.close,str(FOLDER),name)
                path = FOLDER/name
                if not path.is_file() or path.stat().st_size < 18000:
                    raise ValueError('Empty portrait ' + name)
                records.append(dict(image=name,asset=person.stem,level=0,
                                    sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
                ue.log('SJ_PORTRAIT ' + name)
        finally:
            self.fill.set_visibility(False)
            self.camera.set_actor_location_and_rotation(original,pose,False,True)
            self.capture.set_editor_property('texture_target',self.target)
            self.capture.set_editor_property('fov_angle',39.)
        return records

    def photo(self, label, level):
        residuals = []
        for actor, comp in self.cast:
            actual = comp.get_socket_transform('hand_l',ue.RelativeTransformSpace.RTS_COMPONENT).translation
            delta = dist((actual.x,actual.y,actual.z),self.expect[comp])
            ue.log(f'SJ_COMPONENT {level} {comp.get_predicted_lod_level()} {delta:.5f}')
            residuals.append(delta)
            if delta>.1 or comp.get_predicted_lod_level()!=level:
                raise ValueError('Pose or LOD mismatch')
        filename = f'{label}_LOD{level}.png'
        self.capture.capture_scene()
        ue.RenderingLibrary.export_render_target(self.world,self.target,str(FOLDER),filename)
        output = FOLDER / filename
        if not output.is_file() or output.stat().st_size < 18000:
            raise ValueError('Empty capture ' + filename)
        ue.log('SJ_CAPTURE ' + filename)
        return dict(image=filename,level=level,models=len(self.cast),
                    max_hand_error_mm=round(10*max(residuals),6),
                    sha256=hashlib.sha256(output.read_bytes()).hexdigest())


def run():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project != LAB.resolve():
        raise RuntimeError('Use the private inspection project')
    FOLDER.mkdir(exist_ok=True, parents=True)
    ids = set(map(int,os.getenv('SJ_SELECT','').split()))
    stage = Stage()
    if os.getenv('SJ_HERO_PHOTO') == '1':
        from types import SimpleNamespace
        import engine_hero
        mesh = ASSET.load_asset(engine_hero.FOLDER+'/'+engine_hero.STEM)
        engine_hero.inspect(mesh)
        actor = stage.spawn(ue.SkeletalMeshActor,(0.,0.,0.))
        comp = actor.get_component_by_class(ue.SkeletalMeshComponent)
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        comp.set_skeletal_mesh_asset(mesh)
        comp.set_forced_lod(1)
        comp.set_cast_shadow(True)
        stage.cast.append((actor,comp))
        ue.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12):
            yield
        person = SimpleNamespace(i=25,stem=engine_hero.STEM,height=1.680074)
        shot, = stage.portraits([person])
        summary = dict(engine=ue.SystemLibrary.get_engine_version(),portrait=shot)
        (FOLDER / 'hero.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
        ue.log('SJ_OK Hua Yan portrait')
        return
    shots, faces = [], []
    total = 0
    for i in range(6):
        group = [p for p in PEOPLE[4*i:4*i+4] if not ids or p.i in ids]
        if not group:
            continue
        stage.load(group)
        label = f'D{i+1}' if len(group)==4 else 'study_'+'_'.join(str(p.i) for p in group)
        seen = set()
        for level in range(3):
            for _, comp in stage.cast:
                comp.set_forced_lod(level+1)
                comp.set_editor_property('override_min_lod', True)
                comp.set_editor_property('min_lod_model',level)
                comp.set_update_animation_in_editor(True)
            # Forced LOD is consumed on the component's next animation tick.
            for _ in range(12):
                yield
            shot = stage.photo(label,level)
            digest = shot['sha256']
            shots.append(shot)
            if level == 0:
                faces.extend(stage.portraits(group))
            if digest in seen:
                raise ValueError('Duplicate LOD capture')
            seen.add(digest)
            total += 1
    if not ids:
        if len({p['sha256'] for p in faces}) != len(PEOPLE):
            raise ValueError('Repeated or missing portrait')
        summary = dict(engine=ue.SystemLibrary.get_engine_version(),views=shots,portraits=faces)
        (FOLDER / 'captures.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    ue.log(f'SJ_OK {total} lit inspections, {len(faces)} portraits')


def tick(seconds):
    # Shader and texture compilation can synchronously pump Slate.
    if job.gi_running:
        return
    try:
        next(job)
        return
    except StopIteration:
        pass
    except Exception:
        ue.log_error(traceback.format_exc())
    ue.unregister_slate_post_tick_callback(handle)
    ue.EditorPythonScripting.set_keep_python_script_alive(False)


if __name__ == '__main__':
    job = run()
    handle = ue.register_slate_post_tick_callback(tick)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)
