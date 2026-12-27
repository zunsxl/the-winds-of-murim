"""Unreal: Hua Yan's Substrate materials. Called by tools/ue_import/import_hero_character.py.

Colour always comes straight from the approved maps. What changes per section is how the surface answers light:
  Body       one slab. The skin mask lets light spread under the skin, metal and cloth keep their own reflection
  Eye        the painted iris under a smooth clear front, dry skin around it
  Hair       solid hair with a stretched highlight that runs across the strands (direction in vertex colour)
             Where the added mask T_HuaYan_Worn_MSK marks a worn part, Body and Hair keep the approved shine instead
  HairCard, Strands   the same hair answer along each strand, so cards and solid hair read as one head of hair
  Lashes, Jewelry     plain slab
Every section has the scalar HeroOpacity: 1 is solid, lower values drop pixels in a dither. Shadows stay whole.
"""
import unreal as ue

LIB = ue.MaterialEditingLibrary
EXP = 'MaterialExpression'
F3, F1 = ue.CustomMaterialOutputType.CMOT_FLOAT3, ue.CustomMaterialOutputType.CMOT_FLOAT1
CLIP = .5
# Two repairs that draw the approved maps differently in one spot. OFF: the owner's rule is that her costume and its maps are
# drawn as they are, and only the owner can allow an exception. Switched off, neither leaves a trace in the material.
REPAIRS = dict(fleck=False,    # clean skin over the gold fleck under the collarbone
               crease=False)   # less relief at one step on the back of the costume
RELIEF, CAVITY = .65, .66  # strength of relief and painted cavities in the approved material, for every part on the body map
INSET_CM = .3  # how much smaller she is where she only casts a shadow
SKIN_REACH = (.15, .070, .045)  # how far light spreads under the skin, cm
TEXTURE_KIND = {'D': 'COLOR', 'N': 'NORMAL'}

FADE = '''
if (Opacity >= .999) return Cut;
float noise = InterleavedGradientNoise(Parameters.SvPosition.xy, View.StateFrameIndexMod8);
return Cut * step(noise, Opacity);
'''
HAIR_TANGENT = '''
float2 flow = Flow.rg * 2. - 1.;
return dot(flow, flow) < .04 ? float3(0., 1., 0.) : normalize(float3(flow, 0.));
'''
# Lighter painted strands lean one way and darker ones the other, which breaks the highlight into locks.
HAIR_NORMAL = '''
float lean = (dot(Colour, float3(.3, .59, .11)) - .30) * Lean;
return normalize(Bump + Along * clamp(lean, -.25, .25));
'''


# A gold fleck, 21 x 13 texels, lies on the bare skin under the collarbone in the approved maps. In Blender it shines, in Unreal
# it reads as a dark spot. This would show the clean skin 26 texels away instead. Off, see REPAIRS.
FLECK = '''
float2 off = (UV * 4096. - float2(1051.5, 1314.5)) / float2(16., 11.);
return 1. - smoothstep(.8, 1.15, length(off));
'''
FLECK_STEP = (6. / 4096., -26. / 4096.)
# A short steep step in the approved relief map at the back of the costume draws a thin dark line in raking light. The approved
# study shows the same line under its own side light, so it belongs to the design. This would ease it. Off, see REPAIRS.
CREASE = '''
float2 at = UV * 4096.;
float main = length((at - float2(1211., 3285.)) / float2(38., 13.));
float rest = length((at - float2(291.5, 935.)) / float2(9., 12.));  // its left end lies on another piece of the map
return 1. - smoothstep(.75, 1.15, min(main, rest));
'''


class Graph:
    def __init__(self, folder, name, masked=True, two_sided=False):
        path = f'{folder}/{name}'
        lib = ue.EditorAssetLibrary
        self.mat = lib.load_asset(path) if lib.does_asset_exist(path) else \
            ue.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
        for _ in range(12):  # one pass can skip nodes, and leftovers would pile up with every rebuild
            if not LIB.get_num_material_expressions(self.mat):
                break
            LIB.delete_all_material_expressions(self.mat)
        if LIB.get_num_material_expressions(self.mat):
            raise RuntimeError(f'{name}: could not clear the old graph')
        LIB.set_base_material_usage(self.mat, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        for key, value in dict(two_sided=two_sided, blend_mode=ue.BlendMode.BLEND_MASKED,
                               opacity_mask_clip_value=CLIP).items():
            self.mat.set_editor_property(key, value)
        self.row = 0

    def node(self, kind, **fields):
        made = LIB.create_material_expression(self.mat, getattr(ue, EXP + kind), -1500 + 260 * (self.row % 5),
                                              -900 + 180 * (self.row // 5))
        self.row += 1
        for key, value in fields.items():
            made.set_editor_property(key, value)
        return made

    def wire(self, source, target, pin):
        node, output = source if isinstance(source, tuple) else (source, '')
        if not LIB.connect_material_expressions(node, output, target, pin):
            raise RuntimeError(f'{self.mat.get_name()}: cannot wire {pin}')

    def scalar(self, name, value):
        return self.node('ScalarParameter', parameter_name=name, default_value=value)

    def colour(self, name, value):
        return self.node('VectorParameter', parameter_name=name, default_value=ue.LinearColor(*value, 1.))

    def texture(self, tag, asset):
        kind = getattr(ue.MaterialSamplerType, 'SAMPLERTYPE_' + TEXTURE_KIND.get(tag, 'MASKS'))
        return self.node('TextureSampleParameter2D', parameter_name=tag, texture=asset, sampler_type=kind)

    def code(self, text, output, **inputs):
        node = self.node('Custom', output_type=output, code=text)
        pins = []
        for name in inputs:
            pin = ue.CustomInput()
            pin.set_editor_property('input_name', name)
            pins.append(pin)
        node.set_editor_property('inputs', pins)
        for name, source in inputs.items():
            self.wire(source, node, name)
        return node

    def shade(self, kind, fields=None, **inputs):
        node = self.node('Substrate' + kind, **(fields or {}))
        for pin, source in inputs.items():
            self.wire(source, node, pin.replace('_', ' '))
        return node

    def relief(self, bump, strength=RELIEF, ease=None):
        """The map's normal, eased toward the plain surface as the approved material does. `ease` (0 to 1) takes out more."""
        amount = self.scalar('SkinRelief', strength)
        if ease:
            amount = self.code('return Strength * (1. - Ease);', F1, Strength=amount, Ease=ease)
        return self.code('return normalize(lerp(float3(0., 0., 1.), Bump, Strength));', F3, Bump=bump, Strength=amount)

    def cavity(self, orm):
        return self.code('return lerp(1., Painted, Strength);', F1, Painted=(orm, 'R'),
                         Strength=self.scalar('PaintedCavity', CAVITY))

    def shrink_shadow(self):
        """Cast the shadow from just inside the surface. On Low it otherwise falls back on her skin as rows of dark specks."""
        inside = self.code('return -Out * Inset;', F3, Out=self.node('VertexNormalWS'), Inset=self.scalar('ShadowInsetCm', INSET_CM))
        switch = self.node('ShadowReplace')
        self.wire(self.node('Constant3Vector', constant=ue.LinearColor(0., 0., 0., 0.)), switch, 'Default')
        self.wire(inside, switch, 'Shadow')
        if not LIB.connect_material_property(switch, '', ue.MaterialProperty.MP_WORLD_POSITION_OFFSET):
            raise RuntimeError(f'{self.mat.get_name()}: cannot connect the shadow inset')

    def finish(self, front, occlusion=None, cut=None, shadow=True):
        one = self.node('Constant', r=1.)
        cut = cut or one
        seen = self.code(FADE, F1, Cut=cut, Opacity=self.scalar('HeroOpacity', 1.))
        switch = self.node('ShadowReplace')  # she keeps a whole shadow while the lens passes through her
        self.wire(seen, switch, 'Default')
        self.wire(cut if shadow else self.node('Constant', r=0.), switch, 'Shadow')
        ends = [(front, 'FRONT_MATERIAL'), (switch, 'OPACITY_MASK')]
        if occlusion:
            ends.append((occlusion, 'AMBIENT_OCCLUSION'))
        if shadow:
            self.shrink_shadow()
        for source, prop in ends:
            node, output = source if isinstance(source, tuple) else (source, '')
            if not LIB.connect_material_property(node, output, getattr(ue.MaterialProperty, 'MP_' + prop)):
                raise RuntimeError(f'{self.mat.get_name()}: cannot connect {prop}')
        LIB.recompile_material(self.mat)
        if not ue.EditorAssetLibrary.save_loaded_asset(self.mat, only_if_is_dirty=False):
            raise RuntimeError('Could not save ' + self.mat.get_name())
        return self.mat


def pbr(g, maps):
    """Diffuse and reflection from colour and metal, as a slab takes them."""
    metal = (maps['ORM'], 'B')
    base = g.code('return Colour * (1. - Metal);', F3, Colour=(maps['D'], 'RGB'), Metal=metal)
    return base, metal


def without_fleck(g, maps):
    """Colour, ORM and mask with the fleck covered, as (node, channels) pairs."""
    uv = g.node('TextureCoordinate')
    spot = g.code(FLECK, F1, UV=uv)
    beside = g.code('return UV + float2(%.9f, %.9f);' % FLECK_STEP, ue.CustomMaterialOutputType.CMOT_FLOAT2, UV=uv)
    out = {}
    for tag in ('D', 'ORM', 'MSK'):
        # A second read of the same parameter, so the instance still has one texture per map.
        clean = g.texture(tag, maps[tag].get_editor_property('texture'))
        g.wire(beside, clean, 'UVs')
        out[tag] = g.code('return lerp(Here, Beside, Spot);', F3, Here=(maps[tag], 'RGB'), Beside=(clean, 'RGB'), Spot=spot)
    return out


def channel(g, source, letter):
    return g.node('ComponentMask', **{c: c == letter for c in 'rgba'}), source


def body(folder, tex):
    g = Graph(folder, 'M_HuaYan_Body')
    read = {tag: g.texture(tag, tex['HuaYan_Body_' + tag]) for tag in ('D', 'N', 'ORM', 'MSK')}
    clean = without_fleck(g, read) if REPAIRS['fleck'] else {tag: (read[tag], 'RGB') for tag in ('D', 'ORM', 'MSK')}
    ease = g.code(CREASE, F1, UV=g.node('TextureCoordinate')) if REPAIRS['crease'] else None

    def one(tag, letter):
        node, source = channel(g, clean[tag], letter)
        g.wire(source, node, '')
        return node

    worn = (g.texture('Worn', tex['HuaYan_Worn_MSK']), 'R')
    metal, skin_mask, level = one('ORM', 'b'), one('MSK', 'r'), (read['MSK'], 'A')
    base = g.code('return Colour * (1. - Metal);', F3, Colour=clean['D'], Metal=metal)
    # The approved mask calls most straps, chains and flowers skin. They keep its soft light, but not the skin's own shine.
    soft = g.code('return saturate(Mask * 1.22) * (1. - Metal);', F1, Mask=skin_mask, Metal=metal)
    skin = g.code('return Soft * (1. - Worn);', F1, Soft=soft, Worn=worn)
    rough = g.code('return saturate(Rough * lerp(1., Scale, Skin));', F1, Rough=one('ORM', 'g'),
                   Scale=g.scalar('SkinRoughness', 1.18), Skin=skin)
    f0 = g.code('return lerp((.08 * Level * lerp(1., .8, Skin)).xxx, Colour, Metal);', F3, Level=level, Colour=clean['D'],
                Metal=metal, Skin=skin)
    slab = g.shade('SlabBSDF', dict(sub_surface_type=ue.MaterialSubSurfaceType.MSS_DIFFUSION), Diffuse_Albedo=base, F0=f0,
                   Roughness=rough, Normal=g.relief((read['N'], 'RGB'), ease=ease),
                   SSS_MFP=g.code('return Reach.rgb * Skin;', F3, Reach=g.colour('SkinReachCm', SKIN_REACH), Skin=soft),
                   Second_Roughness=g.code('return saturate(Rough * Scale);', F1, Rough=rough,
                                           Scale=g.scalar('SkinSheenRoughness', .75)),
                   Second_Roughness_Weight=g.code('return Skin * Weight;', F1, Skin=skin, Weight=g.scalar('SkinSheen', .15)))
    return g.finish(slab, g.cavity(read['ORM']))


def eye(folder, tex):
    g = Graph(folder, 'M_HuaYan_Eye')
    maps = {tag: g.texture(tag, tex['HuaYan_Body_' + tag]) for tag in ('D', 'N', 'ORM', 'MSK')}
    wet = g.code('return smoothstep(.35, .75, Mask);', F1, Mask=(maps['MSK'], 'G'))
    f0 = g.code('return lerp(.035, .04, Wet).xxx;', F3, Wet=wet)
    normal = g.code('return normalize(lerp(Bump, float3(0., 0., 1.), Wet * Smooth));', F3, Bump=g.relief((maps['N'], 'RGB')), Wet=wet,
                    Smooth=g.scalar('EyeSmoothness', .85))
    rough = g.code('return lerp(Rough, Film, Wet);', F1, Rough=(maps['ORM'], 'G'), Film=g.scalar('EyeRoughness', .07), Wet=wet)
    slab = g.shade('SlabBSDF', dict(sub_surface_type=ue.MaterialSubSurfaceType.MSS_DIFFUSION),
                   Diffuse_Albedo=(maps['D'], 'RGB'), F0=f0, Roughness=rough, Normal=normal,
                   SSS_MFP=g.code('return Reach.rgb * lerp(1., .35, Wet);', F3, Reach=g.colour('SkinReachCm', SKIN_REACH),
                                  Wet=wet))
    return g.finish(slab, g.cavity(maps['ORM']))


def hair(folder, tex):
    g = Graph(folder, 'M_HuaYan_Hair', two_sided=True)
    maps = {tag: g.texture(tag, tex['HuaYan_Body_' + tag]) for tag in ('D', 'N', 'ORM', 'MSK')}
    flow = g.node('VertexColor')
    along = g.code(HAIR_TANGENT, F3, Flow=flow)
    # Some moulded ornaments lie in the hair section. Marked in green, they are drawn as the approved maps say.
    worn = (g.texture('Worn', tex['HuaYan_Worn_MSK']), 'G')
    metal = g.code('return Metal * Worn;', F1, Metal=(maps['ORM'], 'B'), Worn=worn)
    normal = g.code(HAIR_NORMAL, F3, Bump=g.relief((maps['N'], 'RGB')), Colour=(maps['D'], 'RGB'), Along=along,
                    Lean=g.code('return Lean * (1. - Worn);', F1, Lean=g.scalar('StrandLean', .3), Worn=worn))
    inside = g.code('return smoothstep(0., 1., Flow.b) * (1. - Worn);', F1, Flow=flow, Worn=worn)
    rough = g.code('return lerp(Rough, saturate(Rough * Scale), Inside);', F1, Rough=(maps['ORM'], 'G'),
                   Scale=g.scalar('HairRoughness', 1.6), Inside=inside)
    f0 = g.code('return lerp(lerp(.038, Shine, Inside).xxx, lerp((.08 * Level).xxx, Colour, Metal), Worn);', F3,
                Shine=g.scalar('HairShine', .032), Inside=inside, Level=(maps['MSK'], 'A'), Colour=(maps['D'], 'RGB'), Metal=metal,
                Worn=worn)
    slab = g.shade('SlabBSDF', None, F0=f0,
                   Diffuse_Albedo=g.code('return Colour * (1. - Metal);', F3, Colour=(maps['D'], 'RGB'), Metal=metal),
                   Roughness=rough, Anisotropy=g.code('return -Stretch * Inside;', F1, Stretch=g.scalar('HairStretch', .6),
                                                      Inside=inside),
                   Normal=normal, Tangent=along,
                   Fuzz_Amount=g.code('return Amount * Inside;', F1, Amount=g.scalar('HairRim', .12), Inside=inside),
                   Fuzz_Color=(maps['D'], 'RGB'), Fuzz_Roughness=g.node('Constant', r=.55))
    return g.finish(slab, g.cavity(maps['ORM']))


def fibre(g, colour, rough, **more):
    """A stretched highlight across the strand. On every card and strand the texture's V axis runs along the hair."""
    along = g.node('Constant3Vector', constant=ue.LinearColor(0., 1., 0., 0.))
    return g.shade('SlabBSDF', None, Diffuse_Albedo=colour, F0=g.code('return Shine.xxx;', F3, Shine=g.scalar('HairShine', .032)),
                   Roughness=rough, Anisotropy=g.code('return -Stretch;', F1, Stretch=g.scalar('HairStretch', .6)),
                   Tangent=along, Fuzz_Amount=g.scalar('HairRim', .12), Fuzz_Color=colour,
                   Fuzz_Roughness=g.node('Constant', r=.55), **more)


def hair_card(folder, tex):
    g = Graph(folder, 'M_HuaYan_HairCard', two_sided=True)
    maps = {tag: g.texture(tag, tex['HuaYan_HairCard_' + tag]) for tag in ('D', 'N', 'ORM')}
    rough = g.code('return saturate(Rough * Scale);', F1, Rough=(maps['ORM'], 'G'), Scale=g.scalar('HairRoughness', 1.6))
    # The approved cut-out level is .32 on the map's own alpha.
    cut = g.code('return saturate((Alpha - .32) * 4. + .5);', F1, Alpha=(maps['D'], 'A'))
    return g.finish(fibre(g, (maps['D'], 'RGB'), rough, Normal=(maps['N'], 'RGB')), g.cavity(maps['ORM']), cut, shadow=False)


def dyed(g, tex):
    maps = {tag: g.texture(tag, tex['SJ_Damask_' + tag]) for tag in ('D', 'N', 'ORM')}
    return maps, g.code('return Weave * Dye.rgb;', F3, Weave=(maps['D'], 'RGB'), Dye=g.node('VertexColor'))


def strands(folder, tex):
    g = Graph(folder, 'M_HuaYan_Strands', two_sided=True)
    maps, colour = dyed(g, tex)
    rough = g.code('return saturate(Rough * Scale);', F1, Rough=(maps['ORM'], 'G'), Scale=g.scalar('HairRoughness', 1.6))
    # Each strand is thinner than a shadow map texel. Its broken shadow showed as dark specks on cheek, neck and shoulder.
    # The flat cards lie on the solid hair, which casts their shadow for them.
    return g.finish(fibre(g, colour, rough, Normal=(maps['N'], 'RGB')), g.cavity(maps['ORM']), shadow=False)


def lashes(folder, tex):
    g = Graph(folder, 'M_HuaYan_Lashes', two_sided=True)
    maps, colour = dyed(g, tex)
    # Low reflection: a bright glint on something thinner than a pixel is what broke the lashes into specks.
    slab = g.shade('SlabBSDF', None, Diffuse_Albedo=colour, F0=g.node('Constant3Vector', constant=ue.LinearColor(.012, .012, .012, 0.)),
                   Roughness=g.code('return max(Rough, .7);', F1, Rough=(maps['ORM'], 'G')), Normal=(maps['N'], 'RGB'))
    return g.finish(slab)


def jewelry(folder, tex):
    g = Graph(folder, 'M_HuaYan_Jewelry', two_sided=True)
    maps = {tag: g.texture(tag, tex['HuaYan_Jewelry_' + tag]) for tag in ('D', 'N', 'ORM')}
    base, metal = pbr(g, maps)
    f0 = g.code('return lerp(.04.xxx, Colour, Metal);', F3, Colour=(maps['D'], 'RGB'), Metal=metal)
    slab = g.shade('SlabBSDF', None, Diffuse_Albedo=base, F0=f0, Roughness=(maps['ORM'], 'G'), Normal=(maps['N'], 'RGB'))
    return g.finish(slab, g.cavity(maps['ORM']))


MASTERS = {'Body': body, 'Eye': eye, 'Hair': hair, 'HairCard': hair_card, 'Strands': strands, 'Lashes': lashes,
           'Jewelry': jewelry}


def build(root):
    folder, lib = root + '/Materials', ue.EditorAssetLibrary
    tex = {path.rsplit('.', 1)[1].removeprefix('T_'): lib.load_asset(path) for path in lib.list_assets(root + '/Textures')}
    out = {}
    for key, make in MASTERS.items():
        master, name = make(folder, tex), 'MI_HuaYan_' + key
        path = f'{folder}/{name}'
        instance = lib.load_asset(path) if lib.does_asset_exist(path) else ue.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        LIB.set_material_instance_parent(instance, master)
        LIB.update_material_instance(instance)
        if not lib.save_loaded_asset(instance, only_if_is_dirty=False):
            raise RuntimeError('Could not save ' + name)
        out[name] = instance
        ue.log(f'[HERO] {master.get_name()} built with {LIB.get_num_material_expressions(master)} nodes')
    return out
