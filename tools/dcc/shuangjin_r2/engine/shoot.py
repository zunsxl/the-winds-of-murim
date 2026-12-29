"""Takes the pictures named in the job, in the lab editor.

Each shot names who, which view, which of the four lights and which material set:
`new`, `plain` for the first pass's own surfaces under the very same light, or `clay`.
Global illumination, reflections and the Epic groups come from the game's settings and
are read back for the record. Exposure is locked, and depth of field, bloom, vignette,
sharpening and motion blur are off.
"""
import hashlib
import json
from pathlib import Path

import unreal as ue

from graph import ASSET, EDIT, props
import cameras
import core
import materials
from people import Person
import probe
from stage import STATES, Set, made
from verify import joint_error

V, R = ue.Vector, ue.Rotator
OUT = core.WORK / 'engine' / 'shots'
GROUPS = ('ViewDistanceQuality', 'AntiAliasingQuality', 'ShadowQuality', 'GlobalIlluminationQuality',
        'ReflectionQuality', 'PostProcessQuality', 'TextureQuality', 'EffectsQuality', 'FoliageQuality', 'ShadingQuality')
PRESETS = dict(Epic=3, Low=0)
FILM = 'M_SJ2_EyeWet'
SETTLE = 40              # frames after the light changes, for the sky, the shadows and the light cache
HOLD = 28                # frames after a camera or costume change
SPOTS = dict(wall=(470, 150), floor=(150, 340), card=(320, 80))   # pixels of the empty set, with a grey card where faces are
# The colours those spots must show in each light, at the locked exposure. The floor shows a missing sky best.
KNOWN = {      # Measured in at least three sessions on 26 December 2026, which agreed within 2.
    'noon': dict(wall=(26, 21, 17), floor=(153, 144, 125), card=(199, 193, 183)),
    'shade': dict(wall=(27, 25, 25), floor=(37, 50, 67), card=(128, 130, 134)),
    'rain': dict(wall=(29, 25, 21), floor=(60, 60, 57), card=(133, 134, 133)),
    'night': dict(wall=(125, 75, 36), floor=(210, 163, 100), card=(246, 223, 179)),
}
ENDS = ('pelvis', 'head', 'hand_l', 'hand_r', 'foot_l', 'foot_r')
NEAR = 8                 # how far a colour may drift, of 255. Two good sessions differ by 2.


class Figure:
    """One imported person standing in the set."""

    def __init__(self, stage, i, source):
        self.who, self.marks = Person(i, source), None
        self.marks = self.who.marks()
        self.mesh = self.who.mesh()
        self.actor = stage.spawn(ue.SkeletalMeshActor, (0, 0, 0))
        c = self.part = self.actor.skeletal_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        c.set_editor_property('use_ref_pose_on_init_anim', False)
        c.set_skeletal_mesh_asset(self.mesh)
        c.set_update_animation_in_editor(True)
        c.set_component_tick_enabled(True)
        c.set_editor_property('visibility_based_anim_tick_option',
                              ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        c.set_cast_shadow(True)
        self.contact = source == 'pinned' or core.settings(i, 'engine').get('Mesh', {}).get('CastContactShadow', True)
        self.files = list(self.who.tested().values())      # the SHA-256 of each detail level
        self.shown = self.set = self.hidden = None
        self.pose('Stand', 0.)
        self.show(False)

    def pose(self, clip, seconds):
        """Show one moment of a clip. The lab never ticks, so only a change of the animation mode makes the joints move."""
        if self.shown == (clip, seconds):
            return
        self.shown, asset = (clip, seconds), self.who.clip(clip)
        self.part.set_animation_mode(ue.AnimationMode.ANIMATION_BLUEPRINT)
        self.part.override_animation_data(asset, False, False, seconds, 1.)
        self.part.set_position(seconds, False)
        joints = {n: self.part.get_socket_transform(n, ue.RelativeTransformSpace.RTS_COMPONENT).translation for n in ENDS}
        # A sixth of a walk can fall between keys. Check the exact instant shown.
        expected = ue.AnimPoseExtensions.get_anim_pose_at_time(asset, seconds, ue.AnimPoseEvaluationOptions())
        off = joint_error(expected, {n: (t.x, t.y, t.z) for n, t in joints.items()})
        if off > 1.:
            raise RuntimeError(f'{self.who.stem} does not show {clip} at {seconds:.2f} s: a joint is {off} mm away')

    def show(self, seen, at=(0., 0.), spin=0.):
        self.part.set_visibility(seen, True)
        self.actor.set_actor_rotation(R(yaw=spin), False)
        self.actor.set_actor_location(V(*at, 0) if seen else V(0, 0, -5000), False, True)

    def wear(self, kind):
        if kind == self.set:
            return
        for k, slot in enumerate(self.mesh.materials):
            label, look = str(slot.material_slot_name), slot.material_interface
            if kind == 'clay':
                cut = EDIT.get_material_instance_texture_parameter_value(look, 'DA')
                if cut:
                    self.part.create_dynamic_material_instance(k, made('ClayCard')).set_texture_parameter_value('DA', cut)
                    continue
                look = made('Clay')
            elif kind == 'plain':
                look = ASSET.load_asset('/Game/Pinned/Plain/MI_SJ_' + label.removeprefix('M_SJ_'))
            if look is None:
                raise RuntimeError(f'{label} has no {kind} material')
            self.part.set_material(k, look)
        self.set = kind

    def hide(self, slots):
        """Leave out the sections of these material slots, on every detail level."""
        if slots == self.hidden:
            return
        for k, slot in enumerate(self.mesh.materials):
            for level in range(len(self.files)):
                self.part.show_material_section(k, 0, str(slot.material_slot_name) not in slots, level)
        self.hidden = slots

    def tweak(self, values, scatter):
        """Try values on one figure without touching any asset. `Fold` reaches every slot, `Hemp.Fold` only that one."""
        for k, slot in enumerate(self.mesh.materials):
            look = self.part.create_dynamic_material_instance(k, slot.material_interface)
            for name, value in values.items():
                *only, name = name.split('.')
                if not only or str(slot.material_slot_name).endswith('_' + only[0]):
                    look.set_scalar_parameter_value(name, value)
        if scatter:
            profile = ASSET.load_asset(f'/Game/SJ2/Surfaces/SP_{self.who.p.key}')
            s = profile.get_editor_property('settings')
            props(s, **{k: ue.LinearColor(*v, 1.) if isinstance(v, list) else v for k, v in scatter.items()})
            profile.set_editor_property('settings', s)
        self.set = None

    def level(self, n):
        """Force a detail level, or leave it to the preset when n is None. The component takes it on its next animation tick."""
        self.part.set_forced_lod(0 if n is None else n + 1)
        self.part.set_editor_property('override_min_lod', n is not None)
        self.part.set_editor_property('min_lod_model', n or 0)
        self.part.set_update_animation_in_editor(True)


class Camera:
    def __init__(self, stage):
        self.world, self.targets = stage.world, {}
        self.actor = stage.spawn(ue.SceneCapture2D, (0, 600, 157), R(yaw=-90.))
        self.eye = self.actor.get_component_by_class(ue.SceneCaptureComponent2D)
        props(self.eye, capture_every_frame=False, capture_on_movement=False, always_persist_rendering_state=True,
              capture_source=ue.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
        flags = [('PostProcessing', True), ('TemporalAA', True), ('AntiAliasing', True), ('MotionBlur', False),
                 ('DepthOfField', False), ('Bloom', False), ('LumenGlobalIllumination', True), ('LumenReflections', True)]
        self.eye.set_editor_property('show_flag_settings', [
            props(ue.EngineShowFlagsSetting(), show_flag_name=n, enabled=on) for n, on in flags])

    def grade(self, state, ev=None):
        """Locked exposure, or the game's own meter when ev is 'auto'."""
        low, high = cameras.METER[state] if ev == 'auto' else (STATES[state]['ev'] if ev is None else ev,) * 2
        settings = self.eye.get_editor_property('post_process_settings')
        fixed = dict(dynamic_global_illumination_method=ue.DynamicGlobalIlluminationMethod.LUMEN,
                     reflection_method=ue.ReflectionMethod.LUMEN, auto_exposure_method=ue.AutoExposureMethod.AEM_HISTOGRAM,
                     auto_exposure_bias=0., auto_exposure_min_brightness=low, auto_exposure_max_brightness=high,
                     auto_exposure_speed_up=20., auto_exposure_speed_down=20.,
                     film_toe=.5, bloom_intensity=0., vignette_intensity=0., motion_blur_amount=0.,
                     lens_flare_intensity=0., local_exposure_highlight_contrast_scale=.8,
                     local_exposure_shadow_contrast_scale=.8)
        for key, value in fixed.items():
            settings.set_editor_property('override_' + key, True)
            settings.set_editor_property(key, value)
        self.eye.set_editor_property('post_process_settings', settings)

    def place(self, cam):
        size = tuple(cam['size'])
        if size not in self.targets:
            self.targets[size] = ue.RenderingLibrary.create_render_target2d(
                self.world, *size, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        self.eye.set_editor_property('texture_target', self.targets[size])
        self.eye.set_editor_property('fov_angle', cam['lens'])
        self.actor.set_actor_location_and_rotation(V(*cam['at']), R(pitch=cam['pitch'], yaw=cam['yaw'], roll=0.), False, True)

    def run(self, frames):
        for _ in range(frames):
            self.eye.capture_scene()
            yield

    def write(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        ue.RenderingLibrary.export_render_target(
            self.world, self.eye.get_editor_property('texture_target'), str(path.parent), path.name)
        if not path.is_file() or path.stat().st_size < 12000:
            raise RuntimeError(f'Empty picture {path}')
        return hashlib.sha256(path.read_bytes()).hexdigest()


def spots(stage, camera, state):
    """The colours of the empty set in one light."""
    card = stage.block('Cube', (0, 0, 150), (30, 2, 30), made('Card')).get_owner()
    stage.state(state)
    camera.grade(state)
    camera.place(dict(at=[0., 330., 160.], pitch=-12., yaw=-90., lens=60., size=[640, 360]))
    ue.SystemLibrary.execute_console_command(stage.world, 'r.LumenScene.SurfaceCache.Reset 1')
    yield from camera.run(4)
    stage.photograph()
    yield from camera.run(SETTLE + HOLD)
    picture, out = camera.eye.get_editor_property('texture_target'), {}
    for name, at in SPOTS.items():
        c = ue.RenderingLibrary.read_render_target_pixel(stage.world, picture, *at)
        out[name] = [c.r, c.g, c.b]
    stage.actors.destroy_actor(card)
    ue.log(f'SJ2_LIGHT {state} {json.dumps(out)} known {json.dumps(KNOWN.get(state))}')
    return out


def check(stage, camera, states):
    """The empty set must look as it always does, or every picture of this session would be wrong."""
    seen = {}
    for state in states:
        found = seen[state] = yield from spots(stage, camera, state)
        known = KNOWN.get(state)
        if known and max(abs(a - b) for k in SPOTS for a, b in zip(found[k], known[k])) > NEAR:
            raise RuntimeError(f'The set is lit wrongly in {state}: {found}, expected {known}')
    return seen


def scalability(world, preset):
    """One of the game's presets, but always a full size picture that nothing blurs."""
    for name in GROUPS:
        ue.SystemLibrary.execute_console_command(world, f'sg.{name} {PRESETS[preset]}')
    for command in ('r.ScreenPercentage 100', 'r.MotionBlurQuality 0', 'r.DepthOfFieldQuality 0',
                    'r.Streaming.FullyLoadUsedTextures 1',
                    'r.SSS.Burley.NumSamplesOverride 32'):    # or shadow edges on skin turn into red grain; the game needs it too
        ue.SystemLibrary.execute_console_command(world, command)
    return {n: round(ue.SystemLibrary.get_console_variable_float_value('sg.' + n)) for n in GROUPS}


def ready():
    ue.AutomationLibrary.finish_loading_before_screenshot()


def opened(job):
    """An empty level under the game's Epic settings: (the set, the levels of each preset, the values that light depends on)."""
    ue.get_default_object(ue.AnimationSettings).set_editor_property('tick_animation_on_skeletal_mesh_init', True)
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).new_level('/Temp/SJ2Stage'):
        raise RuntimeError('The lab has no empty level')
    stage = Set()
    levels = {'Epic': scalability(stage.world, 'Epic')}
    for command in job.get('console', ()):           # tries only, kept in the record
        ue.SystemLibrary.execute_console_command(stage.world, command)
    yield
    lit = dict(Epic=probe.values())
    if min(lit['Epic']['r.DynamicGlobalIlluminationMethod'], lit['Epic']['r.ReflectionMethod']) < 1 or \
            set(levels['Epic'].values()) != {3}:
        raise RuntimeError(f'Not the game\'s Epic settings: {levels} {lit}')
    return stage, levels, lit


def dressed(stage, camera, job):
    """Everybody in the job by (number, source), with every material compiled. An unfinished shader draws grey."""
    figures = {}
    for shot in job['shots']:
        for i, source, *_ in shot['who']:
            if (i, source) not in figures:
                figures[i, source] = Figure(stage, i, source)
    for f in figures.values():
        for kind in sorted({s['set'] for s in job['shots'] if [f.who.i, f.who.source] in s['who']}):
            f.show(True)
            f.wear(kind)
            camera.place(cameras.view('portrait', f.who.i, f.marks))
            for _ in range(2):
                yield from camera.run(2)
                ready()
        f.show(False)
    return figures


def place(figures, shot, cast, level, stand):
    """Show the people of a shot and hide the others."""
    for key, f in figures.items():
        if [*key] not in shot['who']:
            f.show(False)
    for (x, y), (i, source, kind, *_) in zip(cameras.places(len(cast), shot.get('line')), cast):
        f = figures[i, source]
        f.show(True, (x + stand[0], y + stand[1]), shot.get('spin', 0.))
        f.wear(kind)
        f.hide({*shot.get('hide', ()), *([FILM] if kind == 'clay' else [])})
        f.level(level)
        f.part.set_cast_contact_shadow(shot.get('contact', f.contact))


def framed(figures, shot, count, stand):
    """The camera of a shot, moved along with the place where the person stands."""
    i, source = shot['who'][0]
    cam = cameras.group(count, shot.get('line')) if shot['view'] == 'group' else \
        cameras.view(shot['view'], i, figures[i, source].marks)
    cam['size'] = shot.get('size', cam['size'])
    cam['at'] = [cam['at'][0] + stand[0], cam['at'][1] + stand[1], cam['at'][2]]
    return cam


def light_of(shot):
    """(state, turn, exposure, pitch) of the light in a shot. Views of the game's camera take the exposure of the street."""
    street = STATES[shot['state']].get('street') if shot['view'].startswith(('shoulder', 'group_', 'walk')) else None
    return shot['state'], shot.get('turn', 0.), shot.get('ev', street), shot.get('pitch')


def settled(stage, camera, shot, cam, count, fresh, moved):
    """Take pictures until light and detail stand still. fresh: another light, preset or person. moved: another camera or light."""
    if stage.clear(cam['metres'], count, shot.get('away', False)) or fresh:
        # Lumen keeps pictures of every wall for bounced light. Old ones, or any taken before a material had
        # compiled, change the light from one session to the next, so each person starts with fresh ones.
        ue.SystemLibrary.execute_console_command(stage.world, 'r.LumenScene.SurfaceCache.Reset 1')
        yield from camera.run(4)
        stage.photograph()
        yield from camera.run(max(SETTLE + HOLD, shot.get('hold', 0)))
    else:
        yield from camera.run(shot.get('hold') or (HOLD if moved else 2))


def recorded(shot, cam, digest, light, preset, people, shown):
    """The entry of a finished picture. people: its figures, shown: the detail level of each."""
    return dict(shot, camera=cam, sha256=digest, ev100=STATES[light[0]]['ev'] if light[2] is None else light[2],
                preset=preset, assets=[f.who.stem for f in people], shown_levels=shown,
                fbx_sha256=[f.files[n] for n, f in zip(shown, people)])


def run(job):
    stage, levels, lit = yield from opened(job)
    camera = Camera(stage)
    figures = yield from dressed(stage, camera, job)
    seen = yield from check(stage, camera, dict.fromkeys(s['state'] for s in job['shots']))
    records, now = [], dict(light=None, cast=None, view=None, preset='Epic', behind=None)
    for shot in job['shots']:
        light, stand = light_of(shot), shot.get('stand', (0., 0.))
        preset, level = shot.get('preset', 'Epic'), shot.get('level', 0)
        trial = json.dumps([shot.get(k) for k in ('tweak', 'scatter', 'spin', 'stand', 'hide', 'contact', 'line')])    # a tried value must not stay
        cast = tuple((i, source, shot['set'], level, trial) for i, source in shot['who'])
        cut = now['light'] is None or now['light'][0] != light[0] or preset != now['preset']
        if preset != now['preset']:
            levels[preset] = scalability(stage.world, preset)
            lit[preset] = probe.values()
        if light != now['light']:
            stage.state(light[0], light[1], light[3])
            camera.grade(light[0], light[2])
        if cast != now['cast']:
            place(figures, shot, cast, level, stand)
        if 'tweak' in shot or 'scatter' in shot:
            figures[cast[-1][:2]].tweak(shot.get('tweak', {}), shot.get('scatter'))
            now['view'] = None
        for i, source in shot['who']:
            figures[i, source].pose(shot.get('clip', 'Stand'), shot.get('at', 0.))
        cam = framed(figures, shot, len(cast), stand)
        moved = cam != now['view'] or cast != now['cast'] or shot.get('behind') != now['behind']
        camera.place(cam)
        stage.backdrop(shot.get('behind'), cam)
        others = [c[:2] for c in cast] != [c[:2] for c in now['cast'] or ()]
        yield from settled(stage, camera, shot, cam, len(cast), cut or others, moved or light != now['light'])
        people = [figures[i, source] for i, source, *_ in cast]
        shown = [f.part.get_predicted_lod_level() for f in people]
        if level is not None and {*shown} != {level}:
            raise RuntimeError(f'{shot["file"]} shows detail level {shown}')
        digest = camera.write(OUT / shot['file'])
        now.update(light=light, cast=cast, view=cam, preset=preset, behind=shot.get('behind'))
        records.append(recorded(shot, cam, digest, light, preset, people, shown))
        ue.log(f'SJ2_SHOT {shot["file"]}')
    result = dict(engine=ue.SystemLibrary.get_engine_version(), scalability=levels, cvars=lit, shading=materials.NOTES,
                  console=job.get('console', []),
                  states=STATES, spots=seen, shots=records)
    (OUT.parent / f'record_{job["label"]}.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
