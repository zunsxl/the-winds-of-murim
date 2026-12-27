"""The lab's set and its four lights. Runs in the lab editor, in a level that is never saved.

A corner of a Shuangjin court built from engine cubes and cylinders: pale plaster wall
with dark timber, a tiled eave above it, stone paving, a low garden wall and gate behind
the camera. People stand at the origin and face +Y. The far wall matters as much as the
near one, because eyes, lacquer and metal reflect it.

Sun, moon, sky light, exposure limits and tone are the values the two-crossing city uses, the game's default map.
Its profile lives in the game's Content, so they are taken from the copy in tools/shuangjin/surface/swatches.py.
Lanterns use the strength and colour of the city's threshold lamps. The city's own cloud material and night sky
live in the game's Content too, so the engine's clouds and a plain dome stand in. Exposure is locked to what the
game's own meter settles on, so a picture never adapts to the clothes in it.
"""
from math import cos, radians, sin

import unreal as ue

from graph import ASSET, Graph, props
import core
import materials

V, R = ue.Vector, ue.Rotator
LAB_MAPS = core.WORK / 'engine' / 'maps'

# ev is the locked EV100. capture.py --meter finds it: the value that matches the game's own auto exposure on
# the wide shoulder view. Its limits are in cameras.METER.
# sun (the moon at night): strength, pitch, yaw, colour, softness in degrees.
# street: the game's own value where ev departs from it. In open shade the street's exposure floor leaves close
# work too dark to judge, so the study views there open further, as the game's eye may do indoors.
# The player's shoulder views always use the game's value.
# dome: horizon and zenith of an overcast or night sky in place of the clear atmosphere. wet drives every surface.
STATES = {
    'noon': dict(ev=.2, sun=(9.4, -52., -128., (1., .95, .87), .6), dome=None, wet=0.),
    'shade': dict(ev=-1.3, street=.2, sun=(9.4, -33., 62., (1., .95, .87), .6), dome=None, wet=0.),
    'rain': dict(ev=0., sun=(.8, -54., -112., (.93, .97, 1.), 25.), dome=((.391, .412, .437), (.967, 1.019, 1.082)), wet=1.),
    'night': dict(ev=-1.85, sun=(.12, -30., 160., (.62, .74, 1.), 1.8), dome=((.070, .088, .115), (.028, .038, .058)), wet=0.),
}
PALE = (.391, .412, .437)       # the overcast sky at the horizon, for hair seen against it
DARK = (.024, .019, .015)       # timber in open shade, the same
# Paper lanterns: place, lumens after the game's lamp scale, kelvin, shadows.
LAMPS = (((-88., 92., 186.), 91., 2950., True), ((150., -118., 216.), 134., 2950., True),
         ((-420., -190., 226.), 55., 2950., False))


def surface(name, tone, tile_cm, deep=.6, puddle=0., gloss=1.):
    """World-aligned plaster, stone or timber that darkens and shines when the lab is wet."""
    g = Graph(f'{materials.BASE}/Set/M_Set_{name}')
    source = {'Tiles': 'Stone', 'Post': 'Plaster', 'Paper': 'Plaster'}.get(name, name)
    place = g.node_wire('WorldPosition')
    up = g.up()
    at = g.code('Coordinates on the dominant face', 2, f'''
        float3 a = abs(Up);
        float2 q = a.z > .7 ? P.xy : a.y > .7 ? P.xz * float2(1, -1) : P.yz * float2(1, -1);
        return q / {tile_cm:.1f} * float2(1, 1);''', P=place, Up=up)
    n, orm = (g.texture(tag, materials.ingest(LAB_MAPS / f'T_SJ2Lab_{source}_{tag}.png'), at) for tag in ('N', 'ORM'))
    wet = g.world(materials.weather(), 'Wet')
    pool = g.code('Water in the low places', 1, f'''
        float low = 1 - smoothstep(.25, .75, Orm.r * .55 + .45 * (.5 + .5 * sin(P.x * .021 + 1.3) * sin(P.y * .027)));
        return Wet * saturate(Up.z) * low * {puddle:.3f};''', Orm=orm, P=place, Up=up, Wet=wet)
    base = g.code('Tone', 3, f'''
        float3 c = float3({tone[0]}, {tone[1]}, {tone[2]}) * lerp({1 - deep:.3f}, {1 + deep:.3f}, Orm.b) * lerp(.7, 1.04, Orm.r);
        float exposed = saturate(.25 + .75 * Up.z);
        return lerp(c, c * .5, Wet * exposed);''', Orm=orm, Up=up, Wet=wet)
    rough = g.code('Roughness', 1, f'''
        float exposed = saturate(.25 + .75 * Up.z);
        return lerp(lerp(saturate(Orm.g * {gloss:.3f}), .3, Wet * exposed * .8), .05, Pool);''',
                   Orm=orm, Up=up, Wet=wet, Pool=pool)
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': base, 'Roughness': rough,
        'Normal': g.code('Relief under water is flat', 3, 'return normalize(lerp(N, float3(0, 0, 1), Pool));', N=n, Pool=pool)})
    g.out(slab, 'FRONT_MATERIAL')
    return g.finish()


def glow():
    g = Graph(f'{materials.BASE}/Set/M_Set_Lantern')
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': g.node_wire('Constant3Vector', constant=ue.LinearColor(.55, .42, .28, 1.)),
        'Emissive Color': g.code('Lit paper, brighter at the flame', 3,
                                 'return float3(1, .47, .16) * Glow * (.45 + .55 * pow(saturate(dot(Up, V)), 2));',
                                 Glow=g.scalar('Glow', 0.), Up=g.up(), V=g.node_wire('CameraVectorWS'))})
    g.out(slab, 'FRONT_MATERIAL')
    return g.finish()


def vault(name='Sky'):
    """A plain dome that fades from horizon to zenith. The sky light captures it. `Panel` is the same for a backdrop
    inside the set: a sky material adds its light to whatever stands behind it."""
    g = Graph(f'{materials.BASE}/Set/M_Set_{name}', two_sided=True, is_sky=name == 'Sky', shading_model=ue.MaterialShadingModel.MSM_UNLIT)
    unlit = g.closure('UnlitBSDF', {'Emissive Color': g.code('Sky', 3, '''
        return lerp(Horizon, Zenith, saturate(normalize(P).z));''', P=g.node_wire('WorldPosition'),
        Horizon=g.vector('Horizon', (.3, .3, .3, 1.)), Zenith=g.vector('Zenith', (.3, .3, .3, 1.)))})
    g.out(unlit, 'FRONT_MATERIAL')
    return g.finish()


def card():
    """A photographer's grey card: half of all light comes back, evenly, and nothing shines."""
    g = Graph(f'{materials.BASE}/Set/M_Set_Card')
    g.out(g.closure('SlabBSDF', {
        'Diffuse Albedo': g.node_wire('Constant3Vector', constant=ue.LinearColor(.5, .5, .5, 1.)),
        'F0': g.node_wire('Constant3Vector', constant=ue.LinearColor(0., 0., 0., 1.)),
        'Roughness': g.node_wire('Constant', r=1.)}), 'FRONT_MATERIAL')
    return g.finish()


def clay(cut):
    """Grey clay for the form alone. Hair and torn hems keep their cut-out, or every card would show as a strip."""
    g = Graph(f'{materials.BASE}/Set/M_Set_Clay{"Card" if cut else ""}', two_sided=cut, **(dict(
        blend_mode=ue.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.5) if cut else {}))
    g.out(g.closure('SlabBSDF', {
        'Diffuse Albedo': g.node_wire('Constant3Vector', constant=ue.LinearColor(.34, .32, .30, 1.)),
        'F0': g.node_wire('Constant3Vector', constant=ue.LinearColor(.02, .02, .02, 1.)),
        'Roughness': g.node_wire('Constant', r=.75)}), 'FRONT_MATERIAL')
    if cut:
        da = g.texture('DA', materials.flat('DA'), g.uv(0))
        g.out(materials.dither(g, da.a, 1.6), 'OPACITY_MASK')
    return g.finish()


def made(name):
    return ASSET.load_asset(f'{materials.BASE}/Set/M_Set_{name}')


def run(job):
    """Build and save the set's materials. The picture session only loads them."""
    surface('Plaster', (.50, .455, .385), 160., deep=.16)
    surface('Stone', (.155, .15, .142), 160., deep=.5, puddle=1.)
    surface('Tiles', (.07, .074, .078), 90., deep=.4, gloss=.9)
    surface('Post', (.052, .037, .027), 120., deep=.4, gloss=.75)
    glow()
    vault()
    vault('Panel')
    card()
    clay(False)
    clay(True)
    yield


class Set:
    def __init__(self):
        self.world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        self.plaster, self.stone, self.tiles, self.timber, self.paper = map(
            made, ('Plaster', 'Stone', 'Tiles', 'Post', 'Lantern'))
        self.build()
        self.light()

    def spawn(self, kind, xyz, turn=None):
        return self.actors.spawn_actor_from_class(kind, V(*xyz), turn or R(), transient=True)

    def block(self, shape, at, size, material, turn=None, shadow=True):
        actor = self.spawn(ue.StaticMeshActor, at, turn)
        part = actor.static_mesh_component
        part.set_mobility(ue.ComponentMobility.MOVABLE)
        part.set_static_mesh(ASSET.load_asset(f'/Engine/BasicShapes/{shape}'))
        part.set_material(0, material)
        part.set_cast_shadow(shadow)
        actor.set_actor_scale3d(V(*(s / 100. for s in size)))
        return part

    def build(self):
        cube, post = 'Cube', 'Cylinder'
        self.block(cube, (0, 150, -10), (2600, 2300, 20), self.stone)
        self.block(cube, (0, 0, -40), (60000, 60000, 20), self.stone, shadow=False)
        for x in (-1080, 1080):                                               # side walls of the court
            self.block(cube, (x, 180, 130), (30, 1130, 260), self.plaster)
            self.block(cube, (x, 180, 268), (80, 1130, 16), self.tiles)
            self.block(cube, (x, 180, 40), (38, 1130, 80), self.timber)
        self.block(cube, (0, -350, 8), (2200, 90, 16), self.stone)            # plinth
        self.block(cube, (0, -372, 210), (2200, 24, 420), self.plaster)       # house wall
        self.block(cube, (0, -356, 46), (2200, 12, 60), self.timber)          # skirting board
        self.block(cube, (0, -354, 268), (2200, 14, 18), self.timber)         # rail
        for x in (-560, -290, 290, 560):
            self.block(post, (x, -345, 160), (22, 22, 320), self.timber)
        for x in range(-258, -90, 26):                                        # lattice window
            self.block(cube, (x, -354, 170), (4, 10, 130), self.timber)
        for z in (110, 150, 190, 230):
            self.block(cube, (-175, -353, z), (176, 10, 4), self.timber)
        self.block(cube, (0, -262, 330), (2300, 250, 10), self.tiles, R(roll=-17., pitch=0., yaw=0.))
        for x in range(-1100, 1101, 44):                                      # rafters under the eave
            self.block(cube, (x, -262, 318), (9, 236, 11), self.timber, R(roll=-17., pitch=0., yaw=0.))
        self.garden = [                                                       # wall and gate just behind the 6 m camera, for bounce
            self.block(cube, (0, 730, 120), (2600, 30, 240), self.plaster),
            self.block(cube, (0, 730, 248), (2600, 80, 16), self.tiles),
            *(self.block(cube, (x, 705, 170), (34, 34, 340), self.timber) for x in (-150, 150)),
            self.block(cube, (0, 710, 160), (270, 12, 320), self.timber),
            self.block(cube, (0, 705, 350), (420, 120, 16), self.tiles)]
        self.lanterns = [self.block('Sphere', at, (30, 30, 36), self.paper, shadow=False) for at, *_ in LAMPS]
        self.caps = [self.block(post, (at[0], at[1], at[2] + 20), (13, 13, 4), self.timber, shadow=False)
                     for at, *_ in LAMPS]
        self.panel = self.block(cube, (0, 0, -900), (4, 190, 190), self.timber, shadow=False)
        props(self.panel, affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)

    def light(self):
        sun = self.spawn(ue.DirectionalLight, (0, 0, 900))
        self.sun = sun
        self.sunlight = sun.light_component
        self.sunlight.set_mobility(ue.ComponentMobility.MOVABLE)
        props(self.sunlight, atmosphere_sun_light=True, cast_shadows=True, contact_shadow_length=.02,
              shadow_bias=.3, shadow_slope_bias=.4)
        self.air = self.spawn(ue.SkyAtmosphere, (0, 0, 0)).get_component_by_class(ue.SkyAtmosphereComponent)
        props(self.air, mie_scattering_scale=.004)
        # The city's cloud layer at its own height, with the engine's cloud in place of the game's material.
        self.cloud = self.spawn(ue.VolumetricCloud, (0, 0, 0)).get_component_by_class(ue.VolumetricCloudComponent)
        props(self.cloud, layer_bottom_altitude=7., layer_height=.7)
        self.dome = self.block('Sphere', (0, 0, 0), (2e6, 2e6, 2e6), made('Sky'), shadow=False)
        props(self.dome, affect_distance_field_lighting=False, visible_in_ray_tracing=False)
        self.sky = self.spawn(ue.SkyLight, (0, 0, 600)).light_component
        self.sky.set_mobility(ue.ComponentMobility.MOVABLE)
        self.sky.set_intensity(1.)
        props(self.sky, real_time_capture=False, lower_hemisphere_is_black=True, cast_shadows=True,
              cloud_ambient_occlusion=False, occlusion_max_distance=1600., contrast=.15, min_occlusion=.04)
        self.lamps = []
        for at, lumens, kelvin, shadow in LAMPS:
            lamp = self.spawn(ue.PointLight, at).point_light_component
            lamp.set_mobility(ue.ComponentMobility.MOVABLE)
            props(lamp, intensity_units=ue.LightUnits.LUMENS, use_temperature=True, temperature=kelvin,
                  attenuation_radius=900., source_radius=12., cast_shadows=shadow, use_inverse_squared_falloff=True)
            self.lamps.append((lamp, lumens))

    def photograph(self):
        """Capture the sky for ambient light and reflections, a few frames after the light has changed.

        The game does this in real time. The engine leaves scene captures out of that, and the lab has nothing else,
        so real-time capture never updates here. An explicit capture is right, and skyproof.py shows it. The editor
        puts one off while anything still compiles, so everything has to be finished first."""
        ue.AutomationLibrary.finish_loading_before_screenshot()
        self.sky.recapture_sky()

    def clear(self, metres, people=1, away=False):
        """Take the garden wall away when the camera stands beyond it, or when a series passes that place (`away`), and
        the near lantern when it would hide a face in a group. Returns whether the bounced light has to settle again.
        Without the sunlit wall the shade is cooler, so a series of distances must not change it halfway."""
        near = metres <= 6.5 and not away
        moved = near != self.garden[0].is_visible()
        for part in self.garden:
            part.set_visibility(near)
        self.lanterns[0].set_visibility(people == 1)
        self.caps[0].set_visibility(people == 1)
        return moved

    @staticmethod
    def paint(part, horizon, zenith, name='Sky'):
        look = part.create_dynamic_material_instance(0, made(name))
        look.set_vector_parameter_value('Horizon', ue.LinearColor(*horizon, 1.))
        look.set_vector_parameter_value('Zenith', ue.LinearColor(*zenith, 1.))

    def backdrop(self, kind, cam):
        """A panel 1.3 m behind the head, square to the camera: pale sky, dark timber, or none. The light stays the same."""
        actor = self.panel.get_owner()
        if not kind:
            actor.set_actor_location(V(0, 0, -900), False, True)
            return
        tone = PALE if kind == 'sky' else DARK
        self.paint(self.panel, tone, tone, 'Panel')        # it glows evenly, so no sunbeam cuts across it
        p, y, away = radians(cam['pitch']), radians(cam['yaw']), cam['metres'] * 100. + 130.
        ahead = cos(p) * cos(y), cos(p) * sin(y), sin(p)
        actor.set_actor_location_and_rotation(V(*(a + away * d for a, d in zip(cam['at'], ahead))),
                                              R(pitch=cam['pitch'], yaw=cam['yaw'], roll=0.), False, True)

    def state(self, name, turn=0., pitch=None):
        """One of the four lights. `turn` swings the key light around the person and `pitch` lowers it, in degrees."""
        s = STATES[name]
        power, high, yaw, colour, soft = s['sun']
        self.sun.set_actor_rotation(R(pitch=high if pitch is None else pitch, yaw=yaw + (0. if name == 'night' else turn), roll=0.), False)
        self.sunlight.set_intensity(power)
        self.sunlight.set_light_color(ue.LinearColor(*colour, 1.))
        night = name == 'night'
        props(self.sunlight, light_source_angle=soft, atmosphere_sun_light=not night)
        self.dome.set_visibility(bool(s['dome']))
        self.cloud.set_visibility(not s['dome'])
        if s['dome']:
            self.paint(self.dome, *s['dome'])
        ue.MaterialLibrary.set_scalar_parameter_value(self.world, materials.weather(), 'Wet', s['wet'])
        for k, (lamp, lumens) in enumerate(self.lamps):
            lamp.set_visibility(night)
            lamp.set_intensity(lumens)
            at = V(*LAMPS[k][0])
            if k == 0 and night:       # by day it would only swing through the picture
                at = at.rotate_angle_axis(turn, V(0, 0, 1))
            lamp.get_owner().set_actor_location(at, False, True)
            self.lanterns[k].get_owner().set_actor_location(at, False, True)
            self.caps[k].get_owner().set_actor_location(at + V(0, 0, 20), False, True)
            glowing = self.lanterns[k].create_dynamic_material_instance(0, self.paper)
            glowing.set_scalar_parameter_value('Glow', lumens * .055 if night else 0.)
        return s
