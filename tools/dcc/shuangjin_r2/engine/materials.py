"""Master materials for skin, eyes, hair and cloth, and one instance per slot. Runs in the lab editor.

Slots are bound by name, so the pinned `M_SJ_*` and the new `M_SJ2_*` meshes share
these masters. The game runs the adaptive Substrate GBuffer with four closures, so
every surface is an explicit Substrate node and no legacy conversion is involved.

  Body    one slab for a whole atlas. MSK picks skin, eye and hair per pixel, CLS picks the cloth.
  Tile    new garments and equipment, dyed by the `Dye` attribute.
  Lock    hair, brows and beards with strand maps. A stretched highlight, dithered cut-out.
  Strand  lashes and hair without strand maps. The engine's hair shading.
  Card    torn hems and straw. Two-sided cloth cards.
  Eye     an iris refracted under a clear cornea.   Wet  the tear line.   Mouth  teeth and tongue.
"""
import hashlib
import json
from pathlib import Path

import unreal as ue

from graph import ASSET, EDIT, TOOLS, Graph, Wire, create, props, save
import core
import guest

BASE = '/Game/SJ2/Surfaces'
TEX = '/Game/SJ2/Textures'
LAB_MAPS = core.WORK / 'engine' / 'maps'
# tools/ue_import/import_residents.py sets these for the game, together with BASE, TEX and core.MAPS.
POOL, WET = '/Game/SJ2/MPC_SJ2', 'Wet'      # the parameter collection and its scalar that say how wet the world is
EXPOSED = None                              # the slot of custom primitive data that holds how open the sky is above a person
PEAK = 14.               # how much stronger than water the film on the eye mirrors the sky
# For the game, whose sky is brighter and has roofs. With these values the lab's film stays as it is.
ROOFED = 1.              # share of PEAK that is left under a roof
SKY_SOFT = .8            # how gently the mirrored sky comes in above the horizon
SHUT = None              # the slot of custom primitive data that tells how far the lids are closed, which hides the film
PLAIN_SHADOW = False     # hair casts the shadow of the plain cut-out. The dither leaves grains on the skin under a bright sun
EYE_SCATTERS = True      # light under the white of the eye. The engine works in blocks of 8 pixels, which showed in dark irises
TUNE = {}                # {slot without M_SJ2_, or parent, or Face: values}, laid over those of the recipe
WARDROBE = None          # only the game supplies panels, loads and per-person colour
OVERHEAD = 0.            # share of the mirror taken from the sky high overhead, which an eye that looks up would show on its pupil
NOTES = {                # goes into every record, for the reviewers
    'eyes': f'An iris refracted under a clear film. The film mirrors the open sky {PEAK:g} times as strongly as water, and '
            'walls at 7% of what water would. A real cornea shows the sky as one small bright shape. The lab mirrors it over '
            'the whole curve at a low contrast, and at the strength of water the eyes looked dry. Picked by eye from 1 to 14.',
    'hair': 'A surface with a highlight stretched across the strands, not the hair model of the engine. On cards that model '
            'mirrors neither the sky nor Lumen, so black hair turned into a flat black shape in shade and rain. Lashes and '
            'the hair of the first pass keep the hair model.',
    'skin': 'Burley scattering with a profile per person, measured on the approved face, at 32 samples. The default count '
            'leaves red grain at shadow edges. The game needs r.SSS.Burley.NumSamplesOverride=32 as well.',
}
FLAT = dict(D='White_D', DA='White_D', N='Flat_N', ORM='Cloth_ORM', MSK='None_MSK', CLS='Hemp_CLS', HRT='Mid_HRT',
            FLOW='Mid_HRT')
WEAVES = ('Hemp', 'Silk', 'Leather', 'Quilt')     # The CLS channels, in order.
COLOUR = ('D', 'DA')

# A tile's response. fuzz: loose fibre. aniso: stretch of the sheen along the weft.
# coat: weight of a second, polished lobe. wet: how far water soaks in and darkens it.
# WearBright and WearRough: what the alpha of Dye does, the same as surface.shared() in Blender.
# Bare: reflectance of the metal itself under its dye. A dye alone leaves black iron mirroring 1.6%, less than plastic.
TILES = {
    'Hemp': dict(Fuzz=.2, F0=.02, Wet=1.), 'Linen': dict(Fuzz=.14, F0=.02, Wet=1.), 'Quilt': dict(Fuzz=.25, F0=.02, Wet=1.),
    'Silk': dict(Fuzz=.08, Aniso=.35, Gloss=1., F0=.032, Wet=.8),
    'Brocade': dict(Fuzz=.08, Aniso=.35, Gloss=1., F0=.034, Wet=.8), 'Damask': dict(Fuzz=.08, Aniso=.35, Gloss=1., F0=.034, Wet=.8),
    'Leather': dict(Coat=.28, CoatRough=.3, Wet=.35), 'Lacquer': dict(Coat=.55, CoatRough=.13, F0=.05, Wet=0.),
    'Iron': dict(Wet=0., WearBright=3.2, WearRough=-.14, Bare=.12),
    'Bronze': dict(Wet=0., WearBright=1.2, WearRough=-.14), 'Timber': dict(Coat=.12, CoatRough=.34, Wet=.5),
    'Rope': dict(Fuzz=.2, F0=.02, Wet=.9), 'Ceramic': dict(Coat=.6, CoatRough=.07, Wet=0.),
}
# Large folds over the weave of new garments: tile, slope, ridges rubbed pale, hollows, uneven tone. The same values as
# FOLDS in surface.py, because a 16 cm weave alone hangs like painted wood.
FOLDS = {'Hemp': ('Drape', 2.8, .8, .24, 1.), 'Linen': ('Drape', .8, .5, .10, .9), 'Quilt': ('Drape', 1.1, .5, .14, 1.),
         'Silk': ('Drape', .55, .05, .10, .4), 'Brocade': ('Drape', .4, .05, .08, .35),
         'Damask': ('Drape', .4, .05, .08, .35), 'Leather': ('Hide', 1.1, .6, .30, 1.4)}
# The first pass used five families under other names, scaled into UVMap itself.
OLD = dict(Ramie='Hemp', Damask='Silk', Hide='Leather', Timber='Timber', Bronze='Bronze')


def picture_stamp(source):
    """What a texture remembers of the file it was made from. Raise the 2 when the settings in ingest() change."""
    return f'2-{guest.source_stamp(source)}'


def ingest(source, name=None):
    """Import one map with the project's channel conventions. Reimports only when the file changed."""
    source = Path(source)
    name = name or source.stem
    tag = name.rsplit('_', 1)[1]
    path = f'{TEX}/{name}'
    stamp = picture_stamp(source)
    if ASSET.does_asset_exist(path):
        tex = ASSET.load_asset(path)
        if ASSET.get_metadata_tag(tex, 'SJ2Stamp') == stamp:
            return tex
    task = props(ue.AssetImportTask(), filename=str(source), destination_name=name, destination_path=TEX,
                 automated=True, replace_existing=True, replace_existing_settings=True, save=False,
                 factory=ue.TextureFactory())
    TOOLS.import_asset_tasks([task])
    tex, = [obj for obj in task.get_objects() if isinstance(obj, ue.Texture2D)]
    kind = ue.TextureCompressionSettings
    pack = kind.TC_BC7 if tag in COLOUR else kind.TC_NORMALMAP if tag == 'N' else kind.TC_MASKS
    # Maps are OpenGL +Y. Unreal reads green downwards.
    props(tex, compression_settings=pack, srgb=tag in COLOUR, flip_green_channel=tag == 'N')
    if tag == 'DA':     # Thin strands keep their cover in the small mips.
        props(tex, do_scale_mips_for_alpha_coverage=True, alpha_coverage_thresholds=ue.Vector4(0., 0., 0., .5))
    ASSET.set_metadata_tag(tex, 'SJ2Stamp', stamp)
    return save(tex)


def flat(tag):
    return ingest(LAB_MAPS / f'T_SJ2Lab_{FLAT[tag]}.png')


def tile_info():
    path = core.MAPS / 'tiles.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def tile_map(name, tag):
    path = core.MAPS / f'T_SJ2_{name}_{tag}.png'
    return ingest(path) if path.is_file() else flat(tag)


def shelf(p):
    """The folder for the instances of one person, or for shared ones when p is None."""
    return f'{BASE}/People'


def weather():
    """Wet drives rain on every surface of the lab, people and ground alike."""
    pool = create(POOL, ue.MaterialParameterCollection, ue.MaterialParameterCollectionFactoryNew())
    if not pool.get_editor_property('scalar_parameters'):
        props(pool, scalar_parameters=[props(ue.CollectionScalarParameter(), parameter_name=WET, default_value=0.)])
        save(pool)
    return pool


def exposed(g):
    """How open the sky is above this person, 0 under a roof."""
    return g.scalar('Exposed', 1., 'Weather', use_custom_primitive_data=True, primitive_data_index=EXPOSED)


def wetness(g):
    """How wet this person is. The lab rains on everybody alike, the game leaves people under a roof dry."""
    wet = g.world(weather(), WET)
    if EXPOSED is None:
        return wet
    return g.code('Rain that reaches this person', 1, 'return Wet * saturate(Open);', Wet=wet, Open=exposed(g))


def lids(g):
    """How far the eye is closed, 0 when nobody tells."""
    if SHUT is None:
        return g.scalar('Shut', 0.)
    return g.scalar('Shut', 0., 'Weather', use_custom_primitive_data=True, primitive_data_index=SHUT)


def peak(g):
    """How strongly the film on the eye mirrors the sky. Under a roof there is no sky to mirror."""
    full = g.scalar('Peak', PEAK)
    if EXPOSED is None:
        return full
    return g.code('Sky that reaches this eye', 1, 'return Peak * lerp(Roofed, 1, saturate(Open));', Peak=full,
                  Roofed=g.scalar('Roofed', ROOFED), Open=exposed(g))


# How the detail UV is turned inside the main UV: the directions of main U and V, in detail space.
TURN = '''
float2 ax = ddx(Main), ay = ddy(Main), bx = ddx(Thread), by = ddy(Thread);
float d = ax.x * ay.y - ax.y * ay.x;
d = abs(d) < 1e-14 ? 1e-14 : d;
float2 u = float2(bx.x * ay.y - by.x * ax.y, bx.y * ay.y - by.y * ax.y) / d;
float2 v = float2(by.x * ax.x - bx.x * ay.x, by.y * ax.x - bx.y * ay.x) / d;
return float4(u / max(length(u), 1e-9), v / max(length(v), 1e-9));
'''


def threads(g):
    """The Detail UV with V counted from the same end of the cloth as in Blender. Unreal stores 1 - V, and scaling that to a
    tile's width moves the whole pattern along: the folds of 24's cape lay 10 cm off and one looked at the ground."""
    return g.code('Detail as in Blender', 2, 'return float2(Uv.x, Uv.y - 1);', Uv=g.uv(1))


RAIN = 'float exposed = saturate(.35 + .65 * Up.z); float soak = Wet * exposed;'


def complexion(g, colour, skin, normal, masks, cloth):
    """Use the same rest position on either side of the face chart, even while the head is turning."""
    rest = g.node('VertexInterpolator')
    g.feed(g.node_wire('PreSkinnedPosition'), rest, '')
    height = g.scalar('EyeZ', 0.)
    paint = g.code('Skin in the bind pose and the upper lid as it unfolds', 4, '''
        if (EyeHalf <= 0) return float4(D, 0);
        float3 p = Rest - float3(EyeX, EyeY, EyeZ);
        float3 c = D;
        // The fold of a closed lid lies 6 mm above the eye centre on the open head. Keep both the crease and lash line.
        float dx = abs(p.x) - EyeHalf;
        float arc = p.z + .16 * dx * dx - .54;
        float lid = (1 - smoothstep(.8, 1.9, abs(dx))) * (1 - smoothstep(.06, .36, abs(arc))) * smoothstep(.25, .96, p.y);
        float unfold = lid * LidLift * smoothstep(.18, 1, Shut) * (1 - smoothstep(.04, .22, dot(c, float3(.2126, .7152, .0722))));
        float3 warm = max(Skin.rgb, .001);
        c = lerp(c, warm * pow(max(c / warm, .001), .39), unfold);

        // Match the warm parts of both charts to the hands, falling away at the hair, neck and ears.
        float face = smoothstep(-10, -6.5, p.z) * (1 - smoothstep(7, 10, p.z)) * smoothstep(-7, -3, p.y)
                   * (1 - smoothstep(6.2, 8.5, abs(p.x))) * smoothstep(.018, .096, c.r - c.g);
        float brow = smoothstep(1.4, 3.5, p.z);
        float cheek = smoothstep(1.3, 3.2, abs(p.x)) * smoothstep(-6, -3.5, p.z) * (1 - smoothstep(-.9, 1, p.z));
        float3 own = max(float3(HandR, HandG, HandB), .001);
        // At an open collar the skin mask can end high on the neck. Keep the folds of the shirt out.
        // Return towards the chest as the body gets wider below the throat. All lengths are in bind cm.
        float weave = max(max(W.r, W.g), max(W.b, Quilt - 1 / 255.));
        float collar = 0;
        if (SkinCollar > 0) {
            float down = -p.z;
            float zone = smoothstep(11, 14, down) * (1 - smoothstep(31, 35, down))
                       * (1 - smoothstep(6, 8, abs(p.x))) * smoothstep(-11, -8, p.y)
                       * (1 - smoothstep(-4, -1, p.y - .65 * max(0, down - 14)));
            float bare = (1 - smoothstep(.06, .38, weave)) * (1 - smoothstep(.12, .4, Mask.b));
            collar = zone * bare * smoothstep(.15, .29, 1 - c.g / max(.002, c.r));
            // The exposed chest sits between the measured warm skin and the darker hands.
            own = lerp(own, warm * .75, step(1e-5, collar));
        }
        float3 ratio = max(c / own, .001);
        float mean = dot(ratio, float3(1, 1, 1) / 3);
        float even = face * (SkinEven + SkinBrow * brow + SkinCheek * cheek) * smoothstep(.12, .65, mean)
                   * lerp(SkinLift, 1, smoothstep(.6, 1.5, mean));
        // Desaturated paint below the temples crosses onto the body chart at the jaw.
        // Keep the relief, freckles and warmer paint around the nose and mouth.
        // Follow the narrowing jaw below the ear without pulling the brighter cheek towards the hand colour.
        float taper = smoothstep(5.5, 8.5, -p.z) * (1 - smoothstep(.28, .48, c.r));
        float jaw = smoothstep(4, 6.4, abs(p.x) + 1.3 * taper) * (1 - smoothstep(7.2, 8.5, abs(p.x)))
                  * smoothstep(-8.6, -5.7, p.z + 2 * taper) * (1 - smoothstep(-1, 2, p.z)) * smoothstep(-7.5, -4.8, p.y)
                  * smoothstep(.09, .24, c.r) * smoothstep(.38, .64, c.g / max(c.r, .01));
        even = max(lerp(even, 1, SkinJaw * jaw), SkinCollar * collar);
        c = lerp(c, own * pow(ratio, 1 - even), step(1e-5, even)) * lerp(1, SkinTone, face);
        // 22 loses two overlapping locks at the left bend on the reduced meshes. Keep the
        // delivered dark hair under them legible at street distance. Exclude the red of the lip.
        if (MoustacheBed > 0 && Level >= .5) {
            float3 x = ddx(Rest), y = ddy(Rest);
            float cm = length(cross(x, y)) / max(1e-5, max(length(x), length(y)));
            float bend = smoothstep(-4.55, -3.6, Rest.x) * (1 - smoothstep(-1.9, -1.1, Rest.x))
                       * smoothstep(153.7, 154.7, Rest.z) * (1 - smoothstep(156.25, 157.1, Rest.z))
                       * smoothstep(7.7, 8.7, Rest.y);
            float hair = smoothstep(.27, .77, Mask.b) * smoothstep(.36, .58, D.g / max(.001, D.r));
            c *= 1 - MoustacheBed * hair * bend * smoothstep(.28, .44, cm);
        }
        // The grower's cheek turns away from the lamp where the paint is already dark.
        // Ease that paint above the lip edge (z <= -5.74 cm). Scale all channels together to keep the hue.
        if (SmileFoldLift > 0) {
            float band = smoothstep(2, 3.2, abs(p.x)) * (1 - smoothstep(4.9, 6.1, abs(p.x)))
                       * smoothstep(-5.65, -5, p.z) * (1 - smoothstep(-4.2, -3.25, p.z))
                       * smoothstep(-.8, .8, p.y) * smoothstep(.08, .5, Mask.r);
            float tone = dot(c, float3(.2126, .7152, .0722)) / .08;
            // The two creases have median linear luma .037 and .061 before lighting.
            // Keep the shallower crease and lift the deeper one towards the same pigment.
            float lift = SmileFoldLift * (p.x > 0 ? 2.65 : 1.);
            c *= 1 + lift * band / (1 + tone * tone);
        }
        // The skin mask can break into islands down an exposed throat.
        // Extend scattering across warm skin without changing its painted colour.
        if (NeckSkin > 0) {
            float down = -p.z;
            float neck = smoothstep(3, 7, down) * (1 - smoothstep(30, 36, down))
                       * (1 - smoothstep(7.5, 9.5, abs(p.x))) * smoothstep(-16, -12, p.y)
                       * (1 - smoothstep(-2, 1, p.y - .65 * max(0, down - 14)));
            float bare = (1 - smoothstep(.015, .1, weave)) * (1 - smoothstep(.035, .1, Mask.b));
            float hue = smoothstep(.25, .5, 1 - D.g / max(.002, D.r)) * smoothstep(.018, .05, D.r);
            collar = max(collar, neck * bare * hue * NeckSkin);
        }
        return float4(c, max(collar, face * brow * step(.001, SkinBrow)));''',
                  Level=g.scalar('GarmentLod', 0., 'Look', use_custom_primitive_data=True, primitive_data_index=GARMENT_LOD),
                  MoustacheBed=g.scalar('MoustacheBed', 0.),
                  SmileFoldLift=g.scalar('SmileFoldLift', 0.), NeckSkin=g.scalar('NeckSkin', 0.),
                  Mask=masks, W=cloth, Quilt=cloth.a, SkinCollar=g.scalar('SkinCollar', 0.),
                  Rest=Wire(rest), D=colour, Skin=skin, Shut=lids(g), LidLift=g.scalar('LidLift', 0.),
                  EyeX=g.scalar('EyeX', 0.), EyeY=g.scalar('EyeY', 0.), EyeZ=height, EyeHalf=g.scalar('EyeHalf', 0.),
                  SkinEven=g.scalar('SkinEven', 0.), SkinLift=g.scalar('SkinLift', 0.), SkinTone=g.scalar('SkinTone', 1.),
                  SkinBrow=g.scalar('SkinBrow', 0.), SkinCheek=g.scalar('SkinCheek', 0.), SkinJaw=g.scalar('SkinJaw', 0.),
                  HandR=g.scalar('HandR', .25), HandG=g.scalar('HandG', .1), HandB=g.scalar('HandB', .06))

    # The transition to hair or a head wrap can carry a 60 degree normal on otherwise smooth skin.
    # The inner shirt's V can have a similarly steep fold. Limit the two before adding pores or weave.
    relief = g.code('Relief at the hairline and inner collar', 3, '''
        float2 slope = N.xy / max(N.z, .2);
        float strength = Damping * Damping * C.a * smoothstep(2.15, 2.95, Rest.z - EyeZ);
        if (Lapel > 0) {
            // Only the hemp inside the crossed band, in bind cm. Keep the throat and the Linen surround.
            float fold = (1 - smoothstep(2, 3.5, abs(Rest.x))) * smoothstep(9.5, 11.5, Rest.y)
                       * smoothstep(122, 125, Rest.z) * (1 - smoothstep(128, 130, Rest.z));
            strength += Lapel * Lapel * fold * smoothstep(.35, .6, W.r) * (1 - smoothstep(.01, .05, Mask.r));
        }
        return float3(N.xy * rsqrt(1 + strength * dot(slope, slope)), N.z);''',
                    W=cloth, Mask=masks, Lapel=g.scalar('LapelDamping', 0.),
                    N=normal, C=paint, Rest=Wire(rest), EyeZ=height, Damping=g.scalar('BrowDamping', 0.))
    return paint, relief, Wire(rest)


def skin_finish(g, rest):
    """The atlas also covers parts of the face. Put hand overrides on the forearms in bind space only."""
    skin = (g.scalar('SkinGloss', 1.), g.scalar('SkinLeast', 0.), g.scalar('SkinShine', 1.))
    if rest is None:
        return skin
    # In all bind poses that use this, hands lie beyond 47 cm and above 93 cm, heads within 25 cm.
    hand = g.code('Hands and forearms in the bind pose', 1, '''
        return smoothstep(42, 46, abs(Rest.x)) * smoothstep(80, 90, Rest.z);''', Rest=rest)
    overrides = (g.scalar('HandGloss', -1.), g.scalar('HandLeast', -1.), g.scalar('HandShine', -1.))
    return tuple(g.code('Skin finish at the wrist', 1, 'return Value < 0 ? Skin : lerp(Skin, Value, Hand);',
                        Skin=base, Value=value, Hand=hand) for base, value in zip(skin, overrides))


def body():
    g = Graph(f'{BASE}/M_SJ2_Body')
    if EXPOSED is not None:
        # The broker's shoulder comes through the silk neckband and gold edge. Ease it under both together.
        tuck = g.code('Shoulder under the neckband, bind cm', 3, '''
            float radius = distance(Rest, float3(-7.7, -5.85, 144.3));
            return normalize(float3(.7, 0, -1)) * (Inset * (1 - smoothstep(1, 3, radius)));''',
                      Rest=g.node_wire('PreSkinnedPosition'), Inset=g.scalar('ShoulderInsetCm', 0.))
        vertices(g, local_clearance(g, moved(g, 'Body', tuck)))
    uv = g.uv(0)
    atlas = uv
    if SHUT is not None:
        # The broker's inner collar has a chart tip in the neck colour. It belongs to one triangle on each mesh.
        # Move just that corner's atlas samples toward the linen. Half precision can put it one texel either way.
        pad = g.code('Inner collar seam, 4096 atlas', 1, '''
            float2 d = Main * 4096 - float2(972, 3697);
            return dot(d, d) < 2 ? Texels : 0;''', Main=uv, Texels=g.scalar('CollarPadding', 0.))
        tip = g.node('VertexInterpolator')
        g.feed(pad, tip, '')
        atlas = g.code('Atlas padding, leaving the weave in place', 2,
                       'return Main + float2(0, Pad / 4096.);', Main=uv, Pad=Wire(tip))
    maps = {tag: g.texture(tag, flat(tag), atlas) for tag in ('D', 'N', 'ORM', 'MSK', 'CLS')}
    source, raw = maps['D'], maps['MSK']
    thread = g.code('Detail coordinates in 10 cm units', 2, 'return lerp(Main * CmPerUV * .1, Detail, UseDetail);',
                    Main=uv, Detail=threads(g), CmPerUV=g.scalar('CmPerUV', 200.), UseDetail=g.scalar('UseDetail', 0.))
    turn = g.code('Turn of the weave', 4, TURN, Main=uv, Thread=thread)
    info = tile_info()
    detail = {}
    for name in WEAVES:
        width = info.get(name, {}).get('width_m', .1) * 10.
        at = g.code(f'{name} at its real width', 2, f'return Thread / {width:.5f};', Thread=thread)
        for tag in ('D', 'N', 'ORM'):
            detail[name + tag] = g.texture(f'{name}_{tag}', tile_map(name, tag), at)
    pore_at = g.code('Pores, 16 mm', 2, 'return Main * CmPerUV / 1.6;', Main=uv, CmPerUV=g.scalar('CmPerUV', 200.))
    pore = {tag: g.texture(f'Pore_{tag}', ingest(LAB_MAPS / f'T_SJ2Lab_Pore_{tag}.png'), pore_at)
            for tag in ('N', 'ORM')}
    wet, up = wetness(g), g.up()
    skin_colour = g.vector('SkinColour', (.42, .21, .15, 1.))
    rest = None
    if SHUT is not None:
        paint, maps['N'], rest = complexion(g, maps['D'], skin_colour, maps['N'], maps['MSK'], maps['CLS'])
        maps['D'] = g.code('Complexion', 3, 'return C.rgb;', C=paint)
        maps['MSK'] = g.code('Forehead and exposed throat', 3, 'return float3(max(M.r, C.a), M.gb);', M=maps['MSK'], C=paint)
    # The painted skin mask is a soft gradient. Half skin is still skin, never half cloth.
    # The first pass never marked necks and ears, so FindSkin also takes pixels in the person's own skin hue.
    maps['MSK'] = g.code('Skin, eye and hair', 3, '''
        float2 hue = D.gb / max(D.r, .02) - Skin.gb / Skin.r;
        float like = (1 - smoothstep(.09, .17, length(hue))) * smoothstep(.05, .12, D.r) * FindSkin;
        float skin = max(smoothstep(.06, .45, Msk.r), like * (1 - saturate(Msk.b * 2)) * (1 - saturate(Orm.b * 4)));
        // On a mixed chart leave the grey hair shell alone. Only the warm strip across the brow is skin.
        float repair = HairIsSkin * lerp(1, smoothstep(.002, .012, D.r - D.b), WarmOnly);
        skin = max(skin, repair * smoothstep(.02, .3, Msk.b));
        return float3(skin, Msk.g, Msk.b * (1 - repair));''', Msk=maps['MSK'], D=maps['D'], Orm=maps['ORM'],
                         Skin=skin_colour, FindSkin=g.scalar('FindSkin', 0.),
                         HairIsSkin=g.scalar('HairIsSkin', 0.), WarmOnly=g.scalar('WarmOnly', 0.))
    if rest is not None:
        four = g.code('All four cloth classes', 4, 'return float4(Rgb, A);', Rgb=maps['CLS'], A=maps['CLS'].a)
        maps['MSK'] = fit(g, 'Body', 'mask', dict(M=maps['MSK'], Rest=rest, Main=uv, D=maps['D'], W=four)) or maps['MSK']
    cls = g.code('Cloth classes outside skin, eyes and hair', 4, '''
        float4 w = saturate(float4(Rgb, A - 1 / 255.));     // Nothing set means wood, metal or skin, which have no weave.
        // A cap or scarf may cross from the body onto the face atlas, which has no cloth map.
        float bare = saturate(1 - max(Msk.r, max(Msk.g, Msk.b)));
        float4 trim = float4(HempTrim, 0, LacquerTrim, 0) * smoothstep(.5, 1, bare);
        return (w / max(dot(w, 1), 1) * Cloth + trim) * bare;''',
                 Rgb=maps['CLS'], A=maps['CLS'].a, Msk=maps['MSK'], Cloth=g.scalar('Cloth', 1.),
                 HempTrim=g.scalar('HempTrim', 0.), LacquerTrim=g.scalar('LacquerTrim', 0.))
    if WARDROBE:
        maps['D'] = WARDROBE.body(g, maps, cls, rest, atlas, flat('MSK'))
        maps['N'] = g.code('Coat beneath the case strap', 3, WARDROBE.resident_loads.CHEST,
                           Model=WARDROBE.channel(g, 25), Carry=WARDROBE.channel(g, 24),
                           Rest=rest, Cloth=cls, N=maps['N'], **body_axes(g))
    relief = g.scalar('WeaveRelief', 1.)
    normal = g.code('Weave and pores over the sculpted normal', 3, '''
        float2 weave = H.xy / max(H.z, .2) * W.x + S.xy / max(S.z, .2) * W.y
                     + L.xy / max(L.z, .2) * W.z + Q.xy / max(Q.z, .2) * W.w;
        weave = float2(dot(weave, Turn.xy), dot(weave, Turn.zw)) * Relief;
        float2 skin = P.xy / max(P.z, .2) * Msk.r * Pores;
        float2 form = lerp(N.xy / max(N.z, .2), 0, saturate(Msk.g * 1.2) * .9);
        return normalize(float3(form + weave + skin, 1));''',
                    N=maps['N'], H=detail['HempN'], S=detail['SilkN'], L=detail['LeatherN'], Q=detail['QuiltN'],
                    P=pore['N'], W=cls, Msk=maps['MSK'], Turn=turn, Relief=relief, Pores=g.scalar('PoreRelief', .9))
    mean = lambda name: info.get(name, {}).get('mean_linear', [.7])[0]
    colour = g.code('Colour with thread shadow, pores and rain', 3, RAIN + f'''
        float thread = H.r / {mean('Hemp'):.4f} * W.x + S.r / {mean('Silk'):.4f} * W.y
                     + L.r / {mean('Leather'):.4f} * W.z + Q.r / {mean('Quilt'):.4f} * W.w;
        float cloth = dot(W, 1);
        float3 c = D * lerp(1, thread, cloth * Shade);
        c *= lerp(1, lerp(.86, 1.06, P.r), Msk.r * .6);
        c *= lerp(1, .12, saturate(Msk.g) * saturate(Orm.b * 3));   // No painted glint on an eye.
        float3 drunk = pow(max(c, 0), 1.18) * .62;
        return lerp(c, drunk, soak * saturate(W.x + W.w + W.y * .8 + W.z * .35));''',
                    D=maps['D'], H=detail['HempD'], S=detail['SilkD'], L=detail['LeatherD'], Q=detail['QuiltD'],
                    P=pore['ORM'], W=cls, Msk=maps['MSK'], Orm=maps['ORM'], Shade=g.scalar('WeaveShade', .8),
                    Wet=wet, Up=up)
    metal = g.code('Metal, never on an eye', 1, 'return saturate(Orm.b * Gain) * (1 - saturate(Msk.g * 2));',
                   Orm=maps['ORM'], Msk=maps['MSK'], Gain=g.scalar('MetalGain', 1.))
    gloss, least, shine = skin_finish(g, rest)
    even = lambda name: info.get(name, {}).get('mean_rough', .8)
    rough = g.code('Roughness by material, threads around the painted value', 1, RAIN + f'''
        float cloth = Orm.g + dot(W, float4(H.g - {even('Hemp'):.4f}, S.g - {even('Silk'):.4f},
                                            L.g - {even('Leather'):.4f}, Q.g - {even('Quilt'):.4f})) * (1 - Metal);
        cloth *= lerp(1, FineRough, saturate(W.y + W.z) * (1 - Metal));
        cloth *= lerp(1, MetalRoughness, Metal);
        float r = saturate(cloth) * lerp(1, SkinGloss, Msk.r) + (P.g - .5) * .12 * Msk.r;
        r = max(r, SkinLeast * Msk.r);
        r = lerp(r, .075, saturate(Msk.g * 1.3));
        r = lerp(r, .5, Msk.b * .7);
        r = lerp(r, min(r, .34), soak * saturate(W.x + W.w + W.y + W.z + Msk.b) * .75);
        r = lerp(r, min(r, .3), soak * Msk.r * .8);
        return clamp(r, .05, 1);''', Orm=maps['ORM'], Msk=maps['MSK'], W=cls, Metal=metal, H=detail['HempORM'],
                   S=detail['SilkORM'], L=detail['LeatherORM'], Q=detail['QuiltORM'], P=pore['ORM'],
                   SkinGloss=gloss, Wet=wet, Up=up, FineRough=g.scalar('FineRough', 1.),
                   SkinLeast=least, MetalRoughness=g.scalar('MetalRoughness', 1.))
    if rest is not None and FITS:
        level = g.scalar('GarmentLod', 0., 'Look', use_custom_primitive_data=True, primitive_data_index=GARMENT_LOD)
        about = dict(Rest=rest, Main=uv, Detail=g.uv(1), Msk=maps['MSK'], W=cls, Level=level, Depth=g.node_wire('PixelDepth'), Shut=lids(g))
        normal = fit(g, 'Body', 'bend', dict(about, N=normal, **body_axes(g))) or normal
        if done := fit(g, 'Body', 'paint', dict(about, C=colour, R=rough)):
            colour, rough = g.code('Repaired colour', 3, 'return P.rgb;', P=done), g.code('Repaired roughness', 1, 'return P.a;', P=done)
    if WARDROBE:
        def detail_mask(tag):
            sample = g.texture(tag, flat(tag), atlas)
            props(sample.node, mip_value_mode=ue.TextureMipValueMode.TMVM_MIP_LEVEL, const_mip_value=0)
            return sample

        colour, hair = WARDROBE.roots(g, colour, raw, source, maps['ORM'], rest,
                                      detail_mask('MSK'), detail_mask('ORM'), detail_mask('D'), detail_mask('CLS').r)
    diffuse = g.code('Diffuse', 3, 'return C * (1 - M);', C=colour, M=metal)
    f0 = g.code('Reflectance facing the camera', 3, '''
        // Loose fibre shades itself, so matte cloth mirrors about half of what hide does.
        float plain = lerp(.04, .028, saturate(Msk.r + Msk.g)) * (1 - .2 * W.y - .5 * (W.x + W.w));
        plain *= lerp(1, SkinShine, Msk.r);
        // The dark root under the wrap straddles two charts. Match its reflectance without adding skin scattering.
        float shell = Msk.b * (1 - smoothstep(.01, .05, C.r));
        plain = lerp(plain, min(plain, .028 * SkinShine), ShellMatch * shell);
        plain *= lerp(1, FineShine, saturate(W.y + W.z));      // silk and leather
        return lerp(plain.xxx, saturate(max(C, .02) * Reflectance), M);''', C=colour, M=metal, Msk=maps['MSK'], W=cls,
                FineShine=g.scalar('FineShine', 1.), SkinShine=shine,
                Reflectance=g.scalar('MetalReflectance', 1.), ShellMatch=g.scalar('ShellMatch', 0.))
    if rest is not None:
        # Match the exposed hair under the porter's right temple locks to their low reflectance.
        # Coordinates in bind cm. Keep the skin, kerchief, opposite temple and hair cards untouched.
        f0 = g.code('Hair under the temple locks', 3, '''
            float3 p = Rest - float3(-7.8, 5.3, 165.4);
            p.z += .42 * p.y;
            float3 fade = 1 - smoothstep(float3(.65, 1.4, .45), float3(1.5, 2.5, 1.55), abs(p));
            float hair = smoothstep(.90, .99, Msk.b) * (1 - smoothstep(0, .01, Msk.r))
                       * (1 - smoothstep(.015, .028, C.r));
            return F * (1 - saturate(Amount) * hair * fade.x * fade.y * fade.z);''',
                    F=f0, C=colour, Msk=maps['MSK'], Rest=rest, Amount=g.scalar('TempleShell', 0.))
    depth = g.scalar('SkinDepth', 1.)
    if WARDROBE:
        f0 = g.code('Match the reflectance of the locks', 3, 'return lerp(F, .006, Hair);', F=f0, Hair=hair)
        depth = g.code('Keep scattering off coated roots', 1, 'return D * (1 - Hair);', D=depth, Hair=hair)
    second = g.code('Broad second lobe', 1, 'return saturate(R * 1.45 + .05);', R=rough)
    fuzz = g.code('Loose fibre', 1, RAIN + 'return (W.x * .2 + W.w * .25 + W.y * .05) * (1 - M) * Gain * (1 - soak * .8);',
                  W=cls, M=metal, Gain=g.scalar('FuzzGain', 1.), Wet=wet, Up=up)
    halo = g.code('Fibre colour', 3, 'return lerp(C, dot(C, float3(.3, .59, .11)).xxx, .2) * 1.3 + .002;', C=colour)
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': diffuse, 'F0': f0, 'Roughness': rough, 'Normal': normal,
        'Anisotropy': g.code('Silk sheen', 1, 'return W.y * .35 * (1 - M);', W=cls, M=metal),
        'Tangent': g.code('Along the weft', 3, 'return normalize(float3(T.x, T.z, 0) + float3(1e-5, 0, 0));', T=turn),
        'Second Roughness': second, 'Second Roughness Weight': g.scalar('BroadLobe', .25),
        'SSS MFP Scale': g.code('Scattering only in skin', 1, 'return saturate(Msk.r) * (1 - saturate(Msk.g * 2)) * Depth;',
                                Msk=maps['MSK'], Depth=depth),
        'Fuzz Amount': fuzz, 'Fuzz Color': halo, 'Fuzz Roughness': g.scalar('FuzzRoughness', .62)},
        sub_surface_type=ue.MaterialSubSurfaceType.MSS_DIFFUSION, subsurface_profile=profile('Neutral', (.42, .21, .15)))
    g.out(slab, 'FRONT_MATERIAL')
    g.out(g.code('Occlusion', 1, 'return lerp(1, Orm.r, Amount);', Orm=maps['ORM'],
                 Amount=g.scalar('Occlusion', .85)), 'AMBIENT_OCCLUSION')
    props(g.mat, subsurface_profile=profile('Neutral', (.42, .21, .15)))
    return g.finish()


def apron_dye(g, dye, fold):
    """The same five tar marks in the same cloth coordinates, even when a reduced mesh drops their centre vertices."""
    apron, = [piece for piece in core.settings(3, 'costume')['garments'] if piece.get('marks')]
    # costume.finish() paints in metres. The exported main UV counts decimetres along the untorn panel.
    width, height = 4.431, 10 * apron['length']
    distances = ''.join(f'    d = min(d, length(p - float2({u * width:.5f}, {v * height:.5f})) / {10 * r:.5f});\n'
                        for u, v, r, _ in apron['marks'])
    return g.code('Tar worked into the hide', 3, '''
        // This offset between the two charts identifies the apron on all three meshes, leaving straps and boots alone.
        float2 piece = (Detail - Main) - float2(2.2828, -6.3525);
        if (Amount <= 0 || any(abs(piece) > .02)) return Dye;
        float2 p = float2(Main.x, 1 - Main.y);
        float d = 2;
    ''' + distances + '''
        // Keep fine variation from the original stain, the hide texture and the wear at the edge.
        d *= 1 + .52 * (Fold.g - .5);
        float3 stain = lerp(float3(.082, .040, .020), float3(.021, .012, .008), 1 - smoothstep(.36, 1.08, d));
        float blend = Amount * (1 - smoothstep(.92, 1.45, d)) * (1 - saturate(2 * Worn));
        return lerp(Dye, stain, blend);''', Main=g.uv(0), Detail=g.uv(1), Dye=dye.rgb, Fold=fold, Worn=dye.wear,
                  Amount=g.scalar('StainDetail', 0.))


def plate_relief(g, level):
    """Use the delivered plate coordinates to reproduce the relief lost at each reduction.

    In armour.rows_on the visible ridge is 1.7 mm high. The middle mesh loses the bevel
    and laces. The far mesh keeps four corners per plate. Fit tangent slope and wear in
    the flat plate's frame, matching corresponding triangles on the preceding mesh.
    """
    if level is None:
        # Slope, wear gain and lace coverage are all zero on the lab's original plates.
        return g.node_wire('Constant4Vector', constant=ue.LinearColor(0., 0., 0., 0.))
    main = g.uv(0)
    square = g.node('Multiply')
    g.feed(main, square, 'A')
    g.feed(main, square, 'B')
    moment = g.node('VertexInterpolator')
    g.feed(Wire(square), moment, '')
    return g.code('Lamellar ridge, wear and lacing', 4, '''
        if (Level < .5 || (Amount <= 0 && Lace <= 0)) return 0;
        float2 x = ddx(Main), y = ddy(Main);
        float2 a = ddx(Moment), b = ddy(Moment);
        float det = x.x * y.y - x.y * y.x;
        // Iron on the spear has Detail.x - Main.x <= 1.021. All seven armour charts start above 2.
        float chart = Detail.x - Main.x;
        if (chart < 1.5 || abs(det) < 1e-10) return 0;
        float2 du = (a * y.y - b * x.y) / det, dv = (b * x.x - a * y.x) / det;
        // UV origins vary by plate. Between U values l and r, interpolated U squared is
        // (l+r)*U-l*r. Its derivative gives twice the centre. V uses the nearly parallel sides.
        float2 q = Main - .5 * float2(du.x, dv.y);
        // Only the two skirt panels. The four triangles either side of each raised ridge
        // have half-width U spans. Their laces and the plate bevel disappear on the middle mesh.
        bool skirt = min(abs(chart - 4.447), abs(chart - 10.089)) < .02;
        if (Level < 1.5) {
            if (Lace <= 0 || !skirt || abs(dv.x) >= .018 || abs(abs(du.y) - .068) >= .018) return 0;
            float u = q.x + sign(du.y) * .0885, v = q.y;
            // Decimetres as in armour.rows_on. The two vertical ties run up from punched
            // holes 3.6 mm either side of the ridge. A third turns across the side seam.
            float dx = abs(abs(u) - .036);
            float ties = (1 - smoothstep(.009, .016, dx)) * smoothstep(.018, .051, v) * (1 - smoothstep(.14, .21, v));
            float hole = 1 - smoothstep(.012, .021, dx + abs(v - .007));
            float side = u < 0 ? u + .35 : u;
            float stitch = (1 - smoothstep(.006, .015, abs(v + .054 + .45 * (side - .11)))) *
                           smoothstep(.12, .147, side) * (1 - smoothstep(.19, .212, side));
            return Lace * float4(-.8 * u, .5 * abs(u), 0, max(hole, max(ties, stitch)));
        }
        float2 p = clamp(q / float2(.177, .443), -.5, .5);
        float2 slope = float2(p.x * (1.06 + .46 * p.x * p.x - .14 * p.y),
                              p.y * (.15 - .09 * p.y + .29 * p.y * p.y));
        // Continue the same flank shape on the flat skirt. Width .354 in the raised plate chart,
        // with its central faces contributing about three quarters of the vertical correction.
        if (skirt) slope += Lace * float2(-.28 * p.x, .133 * abs(p.x));
        float rubbed = (1 - 2 * abs(p.x)) * (1.35 - .81 * p.y);
        return Amount * float4(slope, rubbed, 0);''', Main=main, Detail=g.uv(1), Moment=Wire(moment),
                  Level=level, Lace=g.scalar('PlateLace', 0.),
                  Amount=g.scalar('PlateRelief', 0.))


# Repairs for one person's one slot, tools/ue_import/resident_fits. {(person, slot): {stage: HLSL}}, for the game alone.
FITS = {}
FIT_INPUTS = {'move': ('Rest', 'Main', 'Detail'), 'mask': ('Rest', 'Main', 'D', 'W'),
              'paint': ('Rest', 'Main', 'Detail', 'Msk', 'W', 'Level', 'Depth', 'Shut'),
              'bend': ('Rest', 'Main', 'Detail', 'Msk', 'W', 'Level', 'Depth', 'Shut', 'Side', 'Ahead', 'Up'),
              'cut': ('Rest', 'Main', 'Depth')}


def fit_family(slot):
    """Which surface a fit goes into, by the slot's name without M_SJ2_. Eyes, lashes and torn hems have none."""
    if slot in ('Eye', 'EyeWet', 'Mouth', 'Lash', 'Fray', 'Straw'):
        raise ValueError(f'No repairs are possible on {slot}')
    return 'Lock' if slot.endswith('Hair') or slot == 'Fibres' else 'Tile' if slot in TILES else 'Body'


def fit_number(person, slot):
    """What the scalar Fit of an instance holds: the person, then the place of the slot in the alphabet."""
    return 100 * person + sorted(s for i, s in FITS if i == person).index(slot) + 1


def fitted(family, stage):
    """The cases of one stage in one surface: [(number, person, slot, HLSL)]."""
    return [(fit_number(i, slot), i, slot, steps[stage]) for (i, slot), steps in sorted(FITS.items())
            if fit_family(slot) == family and steps.get(stage)]


def fit_code(family, stage, start, end):
    cases = ''.join(f"""
        [branch] if (fit == {number}) {{      // {person} {slot}
            {body}
        }}""" for number, person, slot, body in fitted(family, stage))
    return f"{start} int fit = (int)round(Fit);{cases}\n        return {end};" if cases else None


def fit_stamp(family):
    """What a saved surface was built from, so that a later session can tell that its repairs are those of the files."""
    text = json.dumps([[*row] for stage in FIT_INPUTS for row in fitted(family, stage)])
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def body_axes(g):
    """The axes of the standing mesh as the tangent frame of this pixel sees them: left, forward and up. With them a
    repair states a normal once for all the charts that it crosses."""
    out = {}
    for name, axis in (('Side', (1., 0., 0.)), ('Ahead', (0., 1., 0.)), ('Up', (0., 0., 1.))):
        turn = g.node('Transform', transform_source_type=ue.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                      transform_type=ue.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
        g.feed(g.node_wire('Constant3Vector', constant=ue.LinearColor(*axis, 0.)), turn, '')
        out[name] = Wire(turn)
    return out


def fit(g, family, stage, wires):
    """Lay the repairs of one stage over what the surface would show, or hand it back when nobody has any."""
    start, end, width = dict(move=('float3 o = 0;', 'o', 3), mask=('float3 m = M;', 'm', 3), paint=('float3 c = C; float r = R;', 'float4(c, r)', 4),
                             bend=('float3 n = N;', 'normalize(n)', 3), cut=('float a = A;', 'saturate(a)', 1))[stage]
    text = fit_code(family, stage, start, end)
    return text and g.code(f'Repairs for one person, {stage}', width, text, Fit=g.scalar('Fit', 0.), **wires)


GARMENT_LOD = None   # primitive data slot for the currently evaluated mesh, used only in the city
ASIDE = None          # primitive data slot with the number of a resident whose load and tools are off the body, only in the city
ASIDE_CODE = ''       # resident_fits/aside.py: the HLSL that knows them
SEAT = None           # the first of six primitive data slots with the seat or bed under a resident, only in the city
SEAT_CODE = ''        # resident_fits/aside.py: raises what hangs through it
SLIM = None           # primitive data slot with how far legs are drawn in under a skirt, then the resident's number, only in the city
SLIM_CODE = ''        # resident_fits/aside.py: whose legs and how
STEPS_CODE = ''       # resident_fits/aside.py: who steps back along the line of sight
STEPS = None          # the texture with the levels of tools/dcc/resident_moves/steps.py
SEAT_PARTS = 'SeatTop', 'SeatX', 'SeatY', 'SeatHalfX', 'SeatHalfY', 'SeatYaw'       # world cm and degrees
MEND_ROWS = None      # import_residents.stitch_rows(), for the game's Tile parent only


# Half-widths in chart mm for the two vertical edges. Fitted from projected cloth
# and raised thread areas over seven angles. On steep folds the ends turn away
# from the cloth or extend past its lip. Leave both horizontal edges at .9 mm.
MEND_SIDES = {(15, 1.5385): (.90, 1.12), (17, 2.2828): (.40, .53), (17, 1.4392): (.40, 1.10)}


def darn(g, dye, level):
    """The thread under each raised stitch stays in the same cloth coordinates on the reduced meshes."""
    lines, cases = [], []
    for row in MEND_ROWS:
        u, v = row['chart']
        width, height = row['size']
        first = len(lines)
        lines.extend(f'float4({x}, {y}, {a}, {b})' for x, y, a, b in row['lines'])
        r, green, b = row['dye']
        left, right = MEND_SIDES.get((row['person'], u), (.9, .9))
        cases.append(f"""
        if (MendSet == {row['person']} && all(abs(chart - float2({u}, {v})) < .002)) {{
            span = float2({width}, {height});
            sides = float2({left}, {right});
            rows = int3({first}, {first + row['split']}, {len(lines)});
            yarn = float3({r}, {green}, {b});
        }}""")
    return g.code('Whip stitches on the original mend', 3, '''
        float2 p = 100 * float2(Main.x, 1 - Main.y);
        float2 dx = ddx(p), dy = ddy(p);
        [branch] if (MendSet < .5 || Level < .5) return Dye;
        float2 chart = Detail - Main;
        float2 span, sides;
        int3 rows;
        float3 yarn;
    ''' + ' else '.join(cases) + '''
        else return Dye;
        static const float4 stitch[''' + str(len(lines)) + '''] = {''' + ',\n'.join(lines) + '''};
        // Strips alternate top/bottom, then left/right. In each direction only the nearer edge can contribute.
        // Every tip plus its half-width lies within 14 mm of its 11 mm station.
        float cover = 0;
        float2 reach = 14 + .5 * (abs(dx) + abs(dy));
        [unroll] for (int axis = 0; axis < 2; ++axis) {
            int side = p[1 - axis] > .5 * span[1 - axis] ? 1 : 0;
            int start = rows[axis] + side + 2 * max(0, (int)ceil((p[axis] - reach[axis]) / 11));
            int end = min(rows[axis+1], rows[axis] + 2 * (1 + (int)floor((p[axis] + reach[axis]) / 11)));
            [loop] for (int j = start; j < end; j += 2) {
                float4 s = stitch[j];
                float2 unit = normalize(s.zw - s.xy);
                float2x2 basis = float2x2(unit.x, unit.y, -unit.y, unit.x);
                float2 q = abs(mul(basis, p - .5 * (s.xy + s.zw)));
                float2 radius = float2(.5 * length(s.zw - s.xy), axis == 0 ? .9 : sides[side]);
                // Box-filter the raised strip's footprint. Subpixel threads settle to their mean coverage.
                float2 a = mul(basis, dx), b = mul(basis, dy);
                float2 pixel = max(.01, sqrt(a*a + b*b));
                float2 hit = saturate(.5 + (radius - q)/pixel) - saturate(.5 - (radius + q)/pixel);
                cover += hit.x * hit.y;
            }
        }
        return lerp(Dye, yarn, saturate(cover));''',
                  Main=g.uv(0), Detail=g.uv(1), Dye=dye, Level=level, MendSet=g.scalar('MendSet', 0.))


def cloth_clearance(g):
    # The dyer's lapels and watchman's rolled cuff. Select the islands by the delivered
    # chart offsets and taper in bind space. Use mesh axes so these follow actor turns.
    offset = g.code('Cloth clearance in cm', 3, '''
        if (LapelCm != 0)
        {
            float2 chart = LapelCm > 0 ? float2(5.8009, -4.3745) : float2(2.7857, -1.3499);
            if (any(abs(Detail - Main - chart) > .01))
                return float3(0, 0, 0);
            float fall = smoothstep(120, 123, Rest.z) * (1 - smoothstep(128.5, 132.5, Rest.z))
                       * (1 - smoothstep(2, 4, abs(Rest.x))) * smoothstep(7.5, 10.5, Rest.y);
            return normalize(float3(-.35, 1, .75)) * (LapelCm * fall);
        }
        // Move both faces of the rolled edge together. Their normals point opposite ways.
        if (Inset <= 0 || Rest.x >= -63 || length(Main - Detail) >= .001)
            return float3(0, 0, 0);
        float across = 1 - smoothstep(.12, .39, abs(Main.x - 1.05));
        float hem = 1 - smoothstep(.69, .792, Main.y);
        return normalize(float3(.46, -.84, -.25)) * (Inset * across * hem);''',
                    Main=g.uv(0), Detail=g.uv(1), Rest=g.node_wire('PreSkinnedPosition'),
                    LapelCm=g.scalar('LapelCm', 0.), Inset=g.scalar('CuffInsetCm', 0.))
    vertices(g, local_clearance(g, moved(g, 'Tile', offset)), things=True, legs=True)


def moved(g, family, offset):
    """The clearance of old and the repairs that move cloth, together. Both in cm along the axes of the standing mesh."""
    more = fit(g, family, 'move', dict(Rest=g.node_wire('PreSkinnedPosition'), Main=g.uv(0), Detail=g.uv(1)))
    return g.code('Both moves', 3, 'return A + B;', A=offset, B=more) if more else offset


def vertices(g, shift=None, things=False, legs=False, seat=True):
    """The last word on where a vertex goes: what the surface shifts anyway, then slimmer legs, then load and tools set aside,
    then the seat, then the step along the line of sight."""
    if ASIDE is None:
        if shift:
            g.out(shift, 'WORLD_POSITION_OFFSET')
        return
    shift = shift or g.node_wire('Constant3Vector', constant=ue.LinearColor(0., 0., 0., 0.))
    gone = g.node_wire('Constant', r=0.)
    slot = lambda name, at: g.scalar(name, 0., 'Look', use_custom_primitive_data=True, primitive_data_index=at)
    strength, person = slot('SlimLegs', SLIM), slot('Resident', SLIM + 1)
    if legs:
        shift = g.code('Legs drawn in under a skirt', 3, SLIM_CODE, Rest=g.node_wire('PreSkinnedPosition'), Out=g.node_wire('PreSkinnedNormal'),
                       Main=g.uv(0), Detail=g.uv(1), Normal=g.up(), Shift=shift, Strength=strength, Person=person)
    if things:
        both = set_aside(g, shift)
        shift, gone = (g.code(note, width, f'return Both.{part};', Both=both) for note, width, part in (('Where to', 3, 'xyz'), ('Set aside', 1, 'w')))
    place = g.node_wire('WorldPosition', world_position_shader_offset=ue.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    world = g.node('TruncateLWC')
    g.feed(place, world, '')
    bench = {name: slot(name, SEAT + k) for k, name in enumerate(SEAT_PARTS)}
    if seat:
        shift = g.code('Rests on the seat', 3, SEAT_CODE, World=Wire(world), Shift=shift, Gone=gone, **bench)
    # Shadows are drawn with the player's camera as well, so a body and its shadow agree.
    away, sight = g.node('Subtract'), g.node('TruncateLWC')
    g.feed(place, away, 'A')
    g.feed(g.node_wire('CameraPositionWS'), away, 'B')
    g.feed(Wire(away), sight, '')
    levels = g.node('TextureObject', texture=STEPS, sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    g.out(g.code('A step along the line of sight', 3, STEPS_CODE, Steps=Wire(levels), Rest=g.node_wire('PreSkinnedPosition'), Sight=Wire(sight),
                 World=Wire(world), Shift=shift, Gone=gone, Strength=strength, Person=person, **bench), 'WORLD_POSITION_OFFSET')


def set_aside(g, shift):
    """While a resident has put load and tools down, their vertices fold onto one point inside the body, so that nothing of
    them is drawn in any pass. The surfaces are shared, so the slot tells whose things. At 0 nothing changes."""
    where = g.node('TransformPosition', transform_source_type=ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
                   transform_type=ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_TRANSLATED_WORLD)
    g.feed(g.node_wire('Constant3Vector', constant=ue.LinearColor(0., 0., 60., 0.)), where, '')
    here = g.node_wire('WorldPosition', world_position_shader_offset=ue.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE_NO_OFFSETS)
    away = g.code('To one point inside the body', 3, 'return Point - Here;', Point=Wire(where), Here=here)
    return g.code('Load and tools set aside', 4, ASIDE_CODE, Rest=g.node_wire('PreSkinnedPosition'), Main=g.uv(0), Detail=g.uv(1),
                  Away=away, Shift=shift, Aside=g.scalar('Aside', 0., 'Look', use_custom_primitive_data=True, primitive_data_index=ASIDE))


def local_clearance(g, offset):
    world = g.node('Transform', transform_source_type=ue.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                   transform_type=ue.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.feed(offset, world, '')
    active = g.node('StaticSwitchParameter', parameter_name='ClothClearance', default_value=False)
    g.feed(Wire(world), active, 'True')
    g.feed(g.node_wire('Constant3Vector', constant=ue.LinearColor(0., 0., 0., 0.)), active, 'False')
    return Wire(active)


def coat_threads(g):
    """Match the constable's two front panels below the V. Leave the large fold maps on the delivered charts."""
    shift = g.code('Match quilt rows at the front join', 2, '''
        if (MatchRows < .5) return float2(0, 0);
        // costume_seams moves the fold-free border by exactly 24 quilt tiles.
        float2 bolt = Detail + float2(Detail.x < 0 ? 36 : 0, 0);
        float2 panel = bolt - Main;
        bool first = all(abs(panel - float2(15.01, -7.51)) < .32);
        if (!first && any(abs(panel - float2(15.75, -6.94)) >= .32)) return float2(0, 0);
        // Align the origins, then follow one grain across the join in bind cm.
        // The furthest seam vertex across the three levels sits 3.42 cm off centre.
        float2 offset = first ? float2(3.2, .7) : float2(0, 0);
        float2 across = float2(16.98, -6.375) + .1 * float2(-Rest.x, Rest.z - 125);
        float joinWeight = (1 - smoothstep(3.5, 8.5, abs(Rest.x))) * (1 - smoothstep(140.5, 151, Rest.z));
        return lerp(offset, across - bolt, joinWeight);''',
                   Main=g.uv(0), Detail=g.uv(1), Rest=g.node_wire('PreSkinnedPosition'),
                   MatchRows=g.scalar('MatchRows', 0.))
    interp = g.node('VertexInterpolator')
    g.feed(shift, interp, '')
    return g.code('Joined weave', 2, 'return Detail + Shift;', Detail=threads(g), Shift=Wire(interp))


def tile():
    clip = dict(blend_mode=ue.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.5) if WARDROBE else {}
    g = Graph(f'{BASE}/M_SJ2_Tile', two_sided=True, **clip)
    if EXPOSED is not None:
        cloth_clearance(g)
    uv = g.code('Tile coordinates', 2, 'return lerp(Main, Detail * .1 / max(Width, 1e-3), UseDetail);',
                Main=g.uv(0), Detail=coat_threads(g) if EXPOSED is not None else threads(g),
                Width=g.scalar('WidthM', .1), UseDetail=g.scalar('UseDetail', 0.))
    d, n, orm = (g.texture(tag, flat(tag), uv) for tag in ('D', 'N', 'ORM'))
    wide = g.code('Fold coordinates', 2, 'return Detail * .1 / max(Width, 1e-3);', Detail=threads(g), Width=g.scalar('FoldWidthM', .72))
    fold_n, fold = g.texture('Fold_N', flat('N'), wide), g.texture('Fold_ORM', flat('ORM'), wide)
    # Negative U marks quilted, pleated or gathered cloth, which has folds of its own. Hide takes the layer everywhere.
    on = g.code('Where folds are added', 1, 'return max(step(1e-5, Detail.x), Everywhere);', Detail=g.uv(1),
                Everywhere=g.scalar('FoldEverywhere', 0.))
    dye = Dye(g)
    if WARDROBE:
        dye.rgb = WARDROBE.tile(g, Wire, dye.rgb)
    level = None if GARMENT_LOD is None else g.scalar('GarmentLod', 0., 'Look', use_custom_primitive_data=True,
                                                       primitive_data_index=GARMENT_LOD)
    plate = plate_relief(g, level)
    worn = g.code('Wear, and ridges rubbed pale', 1, 'return saturate(Worn * (1 + Plate.z) + F.b * Rub * On);',
                  Worn=dye.wear, F=fold, Plate=plate,
                  Rub=g.scalar('FoldRub', 0.), On=on)
    turn = g.code('Turn of the weave', 4, TURN, Main=g.uv(0), Thread=uv)
    wet, up = wetness(g), g.up()
    soaks = g.scalar('Wet', 1.)
    metal = g.code('Metal', 1, 'return saturate(Orm.b);', Orm=orm)
    colour = g.code('Dyed tile, wear and rain', 3, RAIN + '''
        float3 c = lerp(Mean, D, Thread) * Tone * Dye * lerp(1, F.r, Deep * On) * (1 + (F.g - .5) * Uneven);     // hollows and uneven tone of the folds
        float grey = dot(c, float3(.3, .59, .11));
        c = lerp(c, lerp(grey.xxx, c, .6) * 1.5 + .006, Worn * (1 - M) * .4);
        c = (c + Bare * D * M) * (1 + Bright * Worn * Worn);
        return lerp(c, pow(max(c, 0), 1.18) * .62, soak * Soaks);''',
                    D=d, Dye=darn(g, apron_dye(g, dye, fold), level) if level is not None else dye.rgb,
                    Worn=worn, M=metal, Soaks=soaks, Wet=wet, Up=up, Bare=g.scalar('Bare', 0.),
                    Bright=g.scalar('WearBright', 0.), F=fold, Tone=g.scalar('Tone', 1.),
                    Thread=g.scalar('Thread', 1.), Mean=g.scalar('TileMean', .7), Deep=g.scalar('FoldDeep', 0.), Uneven=g.scalar('FoldUneven', 0.), On=on)
    rough = g.code('Roughness', 1, RAIN + '''
        float r = lerp(saturate(Orm.g * Gloss + Worn * WearRough), .84, Plate.w);
        return clamp(lerp(r, min(r, .32), soak * lerp(.55, .75, max(Soaks, .8 * Plate.w))), .05, 1);''',
                   Orm=orm, Gloss=g.scalar('Gloss', 1.), Worn=worn, Soaks=soaks, Wet=wet, Up=up, Plate=plate,
                   WearRough=g.scalar('WearRough', .06))
    relief = g.code('Relief of weave and folds', 3, '''
            // Hemp's deepest folds would lean 73 degrees, and a patch that looks at the ground is black in every light.
            // Up to FoldFree nothing changes. Steeper folds bend back and never pass FoldMax. Blender does the same.
            float K = Fold * On;
            float2 fold = F.xy * K / max(1 - K * (1 - F.z), .2);
            float t = length(fold), room = FoldMax - FoldFree;
            fold *= t > FoldFree ? (FoldFree + room * (1 - exp((FoldFree - t) / room))) / t : 1;
            float2 slope = (N.xy / max(N.z, .2) * Thread + fold) * Relief;
            slope = float2(dot(slope, Turn.xy), dot(slope, Turn.zw));
            return normalize(float3(slope + Plate.xy, 1));''', N=n, Plate=plate, Relief=g.scalar('WeaveRelief', 1.), Thread=g.scalar('Thread', 1.),
                         F=fold_n, Fold=g.scalar('Fold', 0.), On=on,
                         FoldFree=g.scalar('FoldFree', .7), FoldMax=g.scalar('FoldMax', 1.192), Turn=turn)
    if level is not None and FITS:
        rest = g.node('VertexInterpolator')
        g.feed(g.node_wire('PreSkinnedPosition'), rest, '')
        if WARDROBE:
            rough = g.code('Lacquer on a cleared tray', 1, WARDROBE.resident_loads.TRAY,
                           Model=WARDROBE.channel(g, 25), Carry=WARDROBE.channel(g, 24),
                           Rest=Wire(rest), Slot=g.scalar('ClothSlot', 0.), Rough=rough)
        none = g.node_wire('Constant4Vector', constant=ue.LinearColor(0., 0., 0., 0.))
        about = dict(Rest=Wire(rest), Main=g.uv(0), Detail=g.uv(1), Msk=none, W=none, Level=level, Depth=g.node_wire('PixelDepth'),
                     Shut=g.node_wire('Constant'))
        relief = fit(g, 'Tile', 'bend', dict(about, N=relief, **body_axes(g))) or relief
        if done := fit(g, 'Tile', 'paint', dict(about, C=colour, R=rough)):
            colour, rough = g.code('Repaired colour', 3, 'return P.rgb;', P=done), g.code('Repaired roughness', 1, 'return P.a;', P=done)
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': g.code('Diffuse', 3, RAIN + '''
            float3 rope = float3(.014, .007, .005);
            return lerp(C * (1 - M), lerp(rope, pow(rope, 1.18) * .62, soak * .8), Plate.w);''',
                                 C=colour, M=metal, Plate=plate, Wet=wet, Up=up),
        'F0': g.code('Reflectance', 3, 'return lerp(lerp(F.xxx, max(C, .02), M), .04, Plate.w);',
                     F=g.scalar('F0', .04), C=colour, M=metal, Plate=plate),
        'Roughness': rough,
        # The engine turns the normal round on a back face by itself. Turning it here as well makes that face black.
        'Normal': relief,
        'Anisotropy': g.scalar('Aniso', 0.),
        'Tangent': g.code('Along the weft', 3, 'return normalize(float3(T.x, T.z, 0) + float3(1e-5, 0, 0));', T=turn),
        'Second Roughness': g.scalar('CoatRough', .3), 'Second Roughness Weight': g.scalar('Coat', 0.),
        'Fuzz Amount': g.code('Loose fibre', 1, RAIN + 'return Fuzz * (1 - M) * (1 - soak * .8);',
                              Fuzz=g.scalar('Fuzz', 0.), M=metal, Wet=wet, Up=up),
        'Fuzz Color': g.code('Fibre colour', 3, 'return lerp(C, dot(C, float3(.3, .59, .11)).xxx, .2) * 1.3 + .002;',
                             C=colour),
        'Fuzz Roughness': g.scalar('FuzzRoughness', .62)})
    g.out(slab, 'FRONT_MATERIAL')
    g.out(orm.r, 'AMBIENT_OCCLUSION')
    return g.finish()


class Dye:
    """The `Dye` point colour and its alpha, wear. The pinned meshes store 1 in alpha, so wear is opt-in."""

    def __init__(self, g):
        colour = g.node('VertexColor')
        self.rgb = Wire(colour, '')
        self.wear = g.code('Wear', 1, 'return saturate(A) * Use;', A=Wire(colour, 'A'), Use=g.scalar('UseWear', 0.))


def dither(g, alpha, sharp):
    """Temporal dither: TSR averages it into a soft strand edge that never pops."""
    fn = ue.load_asset('/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA')
    call = g.node('MaterialFunctionCall')
    call.set_material_function(fn)
    cover = g.code('Strand coverage', 1, 'return saturate((A - .5) * Sharp + .5 + Bias);', A=alpha,
                   Sharp=g.scalar('AlphaSharp', sharp), Bias=g.scalar('AlphaBias', .12))
    g.feed(cover, call, EDIT.get_material_expression_input_names(call)[0])
    if not PLAIN_SHADOW:
        return Wire(call)
    switch = g.node('ShadowReplace')
    g.feed(Wire(call), switch, 'Default')
    g.feed(cover, switch, 'Shadow')
    return Wire(switch)


def lock():
    """Hair, brows and beards with strand maps: a surface with a highlight stretched across the locks.

    The engine's hair model mirrors neither the sky nor Lumen on cards, so black hair turned into a flat black shape in
    shade and rain. A slab mirrors both. HRT holds the way to the tip, the strand's ID and the depth in the lock.
    """
    g = Graph(f'{BASE}/M_SJ2_Lock', two_sided=True, blend_mode=ue.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.5)
    uv = g.uv(0)
    da, hrt, flow = (g.texture(tag, flat(tag), uv) for tag in ('DA', 'HRT', 'FLOW'))
    dye, wet, raw = Dye(g), wetness(g), g.node('VertexColor')
    share, ashen = Wire(raw, 'A'), g.scalar('Ashen', 0.)
    variant = WARDROBE.resident_hair.LOCK_SPAN + WARDROBE.resident_hair.LOCK if WARDROBE else ''
    inputs = dict(Mode=WARDROBE.channel(g, 21), Model=WARDROBE.channel(g, 25)) if WARDROBE else {}
    # The dye's alpha is the share of grey strands. A strand is grey when its ID falls below it.
    # The first few are only part grey, or they would flash white on black. Same recipe as hair.py uses in Blender.
    colour = g.code('Dye, grey strands, root and depth', 3, '''
        float id = Hrt.g;
        float grey = smoothstep(0, .04, Share - id) * lerp(.3, 1, smoothstep(0, .5, Share));
        // Strand IDs average towards .5 in smaller mips. On a salt-and-pepper beard this turns entire locks
        // black or silver. Keep some fine variation within the average silver share of each lock.
        // The beard and lip lanes of hair_atlas.LAYOUT end above the baby hairs and brows.
        float shortLane = step(3104. / 4096., Atlas.x);
        float whisker = shortLane * (1 - step(.75, Atlas.y));
        // 08: the silver share varies from .19 to .71 across the chin. Keep some of that difference.
        grey = lerp(grey, lerp(Share, .4, WhiskerEven) * .75, GreyBlend * whisker);
        // 15: soften the split between overlapping grey locks without lightening the brows.
        grey = lerp(grey, Share * .25, LockGrey * (1 - shortLane));
        // Dark hair alone can be made darker and less brown for a brighter sky. Grey hair has a pale dye and keeps it.
        float tone = dot(Dye, float3(.21, .72, .07)), night = 1 - smoothstep(DarkFrom, DarkTo, tone);
        float darkDye = lerp(Dark, 1, LockLift * (1 - shortLane));
        float3 dyed = lerp(Dye, tone, Ashen * night) * lerp(1, darkDye, night);
        float3 c = lerp(dyed + Floor * float3(1, .66, .46), float3(.60, .585, .55), grey);   // black hair is dark brown
        float shade = lerp(Root, Tip, smoothstep(0, .25, Hrt.r)) * lerp(.62, 1, smoothstep(0, .9, Hrt.b));
        // Pale hair passes light on to its neighbours, so it shades less at the root than black hair. Inside sets that
        // share by hand. Soft pulls the drawn strands towards their mean tone, so a lock reads as one soft shape.
        shade = lerp(1, shade, Inside < 0 ? 1 - smoothstep(.1, .9, dot(Dye, float3(.21, .72, .07))) * .65 : Inside);
        // 08: these cards start 45 to 59 percent down the beard or lip lane, past the shading at the root.
        float laneV = Atlas.y < .5 ? 2 * Atlas.y : 4 * Atlas.y - 2;
        shade *= 1 - WhiskerRoot * whisker * (1 - smoothstep(.47, .68, laneV));''' + variant + '''
        c *= lerp(Da, .42, Soft) * shade * lerp(1 - Vary, 1 + Vary, frac(id * 7.31));
        c = lerp(c, dot(c, float3(.3, .59, .11)) * float3(1.25, 1, .78), (frac(id * 3.7) - .5) * Warm);
        return saturate(c) * lerp(1, .6, Wet);''', Hrt=hrt, Da=da, Dye=dye.rgb, Share=share,
                    Atlas=uv, GreyBlend=g.scalar('GreyBlend', 0.),
                    WhiskerEven=g.scalar('WhiskerEven', 0.), WhiskerRoot=g.scalar('WhiskerRoot', 0.),
                    LockLift=g.scalar('LockLift', 0.), LockGrey=g.scalar('LockGrey', 0.),
                    Floor=g.scalar('Floor', .002), Root=g.scalar('RootTone', .68), Tip=g.scalar('TipTone', 1.),
                    Vary=g.scalar('StrandVary', .14), Warm=g.scalar('StrandWarm', .25), Wet=wet,
                    Soft=g.scalar('Soft', 0.), Inside=g.scalar('Inside', -1.), Dark=g.scalar('Dark', 1.), Ashen=ashen,
                    DarkFrom=g.scalar('DarkFrom', .16), DarkTo=g.scalar('DarkTo', .3), **inputs)
    along = g.code('Towards the root', 2, 'return normalize(1 - Flow.rg * 2 + float2(1e-4, 0));', Flow=flow)
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': colour,
        'F0': g.code('Reflectance, uneven from strand to strand', 3, '''
            float3 f = F * (1 - Tan * float3(-.6, .25, 1));      // Tan turns the sky's blue sheen towards brown, not green
            return f * lerp(.12, 1, smoothstep(.05, .9, Hrt.b)) * lerp(.35, 1.65, frac(Hrt.g * 5.17));''',
                     F=g.scalar('F0', .036), Tan=g.scalar('Tan', .2), Hrt=hrt),
        'Roughness': g.code('Roughness', 1, 'return clamp((Base + (Hrt.g - .5) * .16) * lerp(1, .72, Wet), .12, 1);',
                            Hrt=hrt, Base=g.scalar('Roughness', .42), Wet=wet),
        'Second Roughness': g.scalar('Broad', .72), 'Second Roughness Weight': g.scalar('BroadShare', .5),
        # The engine blurs a highlight along the tangent, and hair blurs it across the strand.
        'Anisotropy': g.scalar('Stretch', .75), 'Tangent': g.code('Across the strand', 3, 'return float3(-A.y, A.x, 0);', A=along),
        'Normal': g.code('Each strand leans its own way', 3, '''
            float2 lean = A * (frac(Hrt.g * 9.13) - .5) * Tilt + float2(-A.y, A.x) * (frac(Hrt.g * 3.3) - .5) * Fan;
            // The normals point out of the lock on both faces of a card. Side undoes the engine's turn on the back.
            return normalize(float3(lean, 1)) * Side;''', A=along, Hrt=hrt, Tilt=g.scalar('StrandTilt', .3), Fan=g.scalar('Fan', .5),
                         Side=g.side())})
    g.out(slab, 'FRONT_MATERIAL')
    g.out(g.code('Light lost between the locks', 1, 'return lerp(.35, 1, smoothstep(0, .8, Hrt.b));', Hrt=hrt), 'AMBIENT_OCCLUSION')
    alpha = da.a
    if PLAIN_SHADOW:
        # Select the two lip cards running across 14's nostril in bind space, before the head moves. Off by default.
        local = g.code('Lip crossing', 1, '''
            bool lip = Atlas.x >= 3104. / 4096. && Atlas.y >= .5 && Atlas.y < .75;
            bool underNose = all(abs(Rest - float3(-1.28, 13.65, 149.2)) < float3(.82, .55, .45));
            return lip && Atlas.y >= .6 && underNose ? 1. : 0.;''',
                       Rest=g.node_wire('PreSkinnedPosition'), Atlas=uv)
        mask = g.node('VertexInterpolator')
        g.feed(local, mask, '')
        alpha = g.code('Keep the nostril clear in both passes', 1, 'return A * (1 - Trim * Mask);',
                       A=alpha, Trim=g.scalar('TrimLip', 0.), Mask=Wire(mask))
        if fitted('Lock', 'cut'):
            rest = g.node('VertexInterpolator')
            g.feed(g.node_wire('PreSkinnedPosition'), rest, '')
            alpha = fit(g, 'Lock', 'cut', dict(A=alpha, Rest=Wire(rest), Main=uv, Depth=g.node_wire('PixelDepth')))
    g.out(dither(g, alpha, 1.6), 'OPACITY_MASK')
    vertices(g)
    return g.finish()


def strand():
    """Lashes and the first pass's hair, which have no strand maps. The ID comes from the place across the card."""
    g = Graph(f'{BASE}/M_SJ2_Strand', two_sided=True, blend_mode=ue.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.5)
    uv = g.uv(0)
    da = g.texture('DA', flat('DA'), uv)
    dye, wet, end = Dye(g), wetness(g), g.scalar('RootAtOne', 1.)
    one = g.code('Strand', 1, 'return frac(floor(Uv.x * 96) * .618034);', Uv=uv)
    colour = g.code('Dye, root and tip', 3, '''
        float3 c = Dye * Da * lerp(Root, Tip, saturate(lerp(Uv.y, 1 - Uv.y, RootAtOne))) * lerp(1 - Vary, 1 + Vary, frac(Id * 7.31));
        c = lerp(c, dot(c, float3(.3, .59, .11)) * float3(1.25, 1, .78), (frac(Id * 3.7) - .5) * Warm);
        return saturate(c) * lerp(1, .6, Wet);''', Uv=uv, Id=one, Da=da, Dye=dye.rgb, RootAtOne=end, Root=g.scalar('RootTone', .72),
                    Tip=g.scalar('TipTone', 1.18), Vary=g.scalar('StrandVary', .28), Warm=g.scalar('StrandWarm', .25), Wet=wet)
    slab = g.closure('HairBSDF', {
        'Base Color': colour,
        # The engine lights hair by the root of its colour, which turns black hair grey in open shade and brown under
        # a lamp. Light passes from strand to strand only as far as the hair is pale, so black hair stays black.
        'Scatter': g.code('Scatter', 1, 'return Amount * saturate(3 * dot(max(C, 0), float3(.21, .72, .07)));',
                          Amount=g.scalar('Scatter', .7), C=colour),
        'Specular': g.scalar('Specular', .44), 'Backlit': g.scalar('Backlit', .55),
        'Roughness': g.code('Roughness', 1, 'return clamp((Base + (Id - .5) * .16) * lerp(1, .72, Wet), .12, 1);', Id=one,
                            Base=g.scalar('Roughness', .36), Wet=wet),
        'Tangent': g.code('Along the strand, towards its root as the hair model expects', 3, '''
            return normalize(float3((Id - .5) * .16, RootAtOne * 2 - 1, (frac(Id * 9.13) - .5) * Tilt));''',
                          Id=one, RootAtOne=end, Tilt=g.scalar('StrandTilt', .3))})
    g.out(slab, 'FRONT_MATERIAL')
    g.out(dither(g, da.a, 1.6), 'OPACITY_MASK')
    vertices(g)
    return g.finish()


def card():
    g = Graph(f'{BASE}/M_SJ2_Card', two_sided=True, blend_mode=ue.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.5)
    uv = g.uv(0)
    da, n = g.texture('DA', flat('DA'), uv), g.texture('N', flat('N'), uv)
    dye = Dye(g)
    if WARDROBE:
        dye.rgb = WARDROBE.card(g, Wire, dye.rgb)
    colour = g.code('Dyed fibre', 3, 'return Da * Dye * lerp(1, .6, Wet);', Da=da, Dye=dye.rgb,
                    Wet=wetness(g))
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': colour, 'Roughness': g.scalar('Roughness', .8),
        'Normal': n,
        'SSS MFP': g.code('Light through the fibres', 3, 'return C * Glow;', C=colour, Glow=g.scalar('Glow', .05)),
        'Fuzz Amount': g.scalar('Fuzz', .3), 'Fuzz Color': colour},
        sub_surface_type=ue.MaterialSubSurfaceType.MSS_TWO_SIDED_WRAP)
    g.out(slab, 'FRONT_MATERIAL')
    g.out(dither(g, da.a, 1.5), 'OPACITY_MASK')
    vertices(g, things=True)
    return g.finish()


def eye():
    """The ball behind the cornea. One atlas holds two whites above eight irises, tinted by `Dye`.

    The iris is modelled as a bowl behind a clear shell (the Wet slot), so its depth is real. IrisDepth adds the last of
    the bend that water gives it. The shell carries every reflection of the iris. Any sheen or scattering of its own laid
    a grey veil over the pupil, so only the damp white has them.
    """
    g = Graph(f'{BASE}/M_SJ2_Eye')
    uv = g.uv(0)
    place = g.code('Place in the tile, in iris radii, and whether this is an iris', 3, '''
        float low = step(.5, Uv.y);
        return float3((frac(Uv * lerp(2, 4, low)) - .5) / .47, low);''', Uv=uv)
    bent = g.code('Iris seen through the cornea', 2, '''
        float3 v = normalize(mul(Parameters.TangentToWorld, Parameters.CameraVector));
        float3 ray = refract(-v, float3(0, 0, 1), 1 / 1.336);
        float inside = Place.z * (1 - smoothstep(.7, .98, length(Place.xy)));
        return Uv + ray.xy / max(-ray.z, .3) * Depth * .1175 * inside;''', Uv=uv, Place=place,
                  Depth=g.scalar('IrisDepth', .12))
    d = g.texture('D', flat('D'), bent)
    mask = g.code('Iris mask', 1, 'return Place.z * (1 - smoothstep(.93, 1.02, length(Place.xy)));', Place=place)
    white = g.code('White of the eye', 1, 'return 1 - Mask;', Mask=mask)
    colour = g.code('Iris and white', 3, '''
        float3 c = D * Dye;
        float3 iris = max(lerp(dot(c, float3(.21, .72, .07)).xxx, c, Chroma), 0) * Iris;
        return lerp(c * Sclera, iris, Mask);''', D=d, Dye=Dye(g).rgb, Mask=mask, Sclera=g.scalar('ScleraTone', .92),
                    Iris=g.scalar('IrisTone', 1.5), Chroma=g.scalar('IrisChroma', .55))
    look = profile('Sclera', (.72, .55, .48))
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': colour, 'F0': g.code('Sheen of the white', 1, 'return .04 * White;', White=white),
        'Roughness': g.scalar('ScleraRoughness', .38), **({'SSS MFP Scale': white} if EYE_SCATTERS else {})},
        **(dict(sub_surface_type=ue.MaterialSubSurfaceType.MSS_DIFFUSION, subsurface_profile=look) if EYE_SCATTERS else {}))
    g.out(slab, 'FRONT_MATERIAL')
    props(g.mat, subsurface_profile=look if EYE_SCATTERS else None)
    vertices(g, seat=False)
    return g.finish()


def film():
    """Cornea and tear line: clear water that shows only where it mirrors light, with the shade of the lids.

    The alpha of `Dye` is that shade and its colour the light it lets by, as in face_materials.wet(). Its rule for the
    reflection is used here too: full only where it looks up into the sky, or a wall in front would veil the pupil.
    Lids, lashes and cheeks block the rest. Lumen cannot see them, because people are not in its scene.
    """
    g = Graph(f'{BASE}/M_SJ2_Wet', blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,
              translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    raw = g.node('VertexColor')
    parts = g.code('Reflectance of the film, and how much it covers with the shade of the lids', 2, '''
        float lid = saturate(A) * Use;
        float fresnel = .025 + .975 * pow(1 - saturate(abs(dot(N, V))), 5);
        // The street's skyline is a straight line, and a straight cut across the ball looks painted. So the sky fades out
        // before it, and higher towards the sides, as on a wet ball under a lid.
        float side = dot(N, normalize(cross(float3(0, 0, 1), V)));
        float up = reflect(-V, N).z;
        float rises = smoothstep(Low, Low + Soft, up - Curve * side * side) * (1 - Overhead * smoothstep(.25, .5, up));
        float mirror = min(fresnel, .034) * lerp(.07, Peak, rises) * (1 - Block * lid) * (1 - saturate(Shut));
        float dark = (1 - dot(Rgb, float3(.21, .72, .07))) * lid * LidShade;
        float whole = mirror + dark * (1 - mirror);
        return float2(mirror / max(whole, 1e-4), whole);''', N=g.up(), V=g.node_wire('CameraVectorWS'), Rgb=Wire(raw, ''),
                   A=Wire(raw, 'A'), Use=g.scalar('UseDye', 0.), LidShade=g.scalar('LidShade', .8), Low=g.scalar('Horizon', .05),
                   Soft=g.scalar('SkySoft', SKY_SOFT), Curve=g.scalar('SkyCurve', .8),
                   Peak=peak(g), Block=g.scalar('LidBlock', .3), Overhead=g.scalar('Overhead', OVERHEAD), Shut=lids(g))
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': g.node_wire('Constant3Vector', constant=ue.LinearColor(0., 0., 0., 0.)),     # any light of its own reddens the pupil
        'F0': g.code('Reflectance', 1, 'return P.x;', P=parts), 'Roughness': g.scalar('FilmRough', .09)})
    g.out(g.closure('Weight', {'A': slab, 'Weight': g.code('Cover', 1, 'return P.y;', P=parts)}), 'FRONT_MATERIAL')
    vertices(g, seat=False)
    return g.finish()


def mouth():
    g = Graph(f'{BASE}/M_SJ2_Mouth')
    d, orm = g.texture('D', flat('D'), g.uv(0)), g.texture('ORM', flat('ORM'), g.uv(0))
    slab = g.closure('SlabBSDF', {
        'Diffuse Albedo': d, 'Roughness': g.code('Saliva', 1, 'return clamp(Orm.g * .6, .12, .6);', Orm=orm),
        'SSS MFP Scale': g.scalar('SkinDepth', .8)},
        sub_surface_type=ue.MaterialSubSurfaceType.MSS_DIFFUSION, subsurface_profile=profile('Neutral', (.42, .21, .15)))
    g.out(slab, 'FRONT_MATERIAL')
    g.out(orm.r, 'AMBIENT_OCCLUSION')
    props(g.mat, subsurface_profile=profile('Neutral', (.42, .21, .15)))
    vertices(g, seat=False)
    return g.finish()


SPREAD = (.367, .137, .068)      # cm that red, green and blue light travel sideways in real skin


def free_path(albedo, spread):
    """What the engine must be told so that light travels `spread` in a skin of this colour. It asks for the mean free
    path and turns it round with this same fit (BurleyNormalizedSSSCommon.ush, GetMFPFromDMFPCoeff)."""
    return .6 * (1.85 - albedo + 7 * abs(albedo - .8) ** 3) / (3.5 + 100 * (albedo - .33) ** 4) * spread


def profile(name, skin):
    """A scattering profile. Albedo is the person's own skin, and red light travels furthest."""
    asset = create(f'{BASE}/SP_{name}', ue.SubsurfaceProfile, ue.SubsurfaceProfileFactory())
    s = asset.get_editor_property('settings')
    path = [free_path(a, d) for a, d in zip(skin, SPREAD)]
    longest = max(*path, .1)                                        # the engine takes nothing shorter
    # Without enable_burley the engine ignores this colour and distance and uses its own 12 mm falloff.
    props(s, enable_burley=True, enable_mean_free_path=True, surface_albedo=ue.LinearColor(*skin, 1.),
          mean_free_path_color=ue.LinearColor(*(v / longest for v in path), 1.), mean_free_path_distance=longest,
          world_unit_scale=.1, tint=ue.LinearColor(1., 1., 1., 1.),
          extinction_scale=1., normal_scale=.08, scattering_distribution=.93, ior=1.45,
          roughness0=.62, roughness1=1.25, lobe_mix=.7,
          transmission_tint_color=ue.LinearColor(1., .42, .28, 1.))
    asset.set_editor_property('settings', s)
    return save(asset)


BUILDERS = dict(Body=body, Tile=tile, Lock=lock, Strand=strand, Card=card, Eye=eye, Wet=film, Mouth=mouth)


def master(family):
    asset = ASSET.load_asset(f'{BASE}/M_SJ2_{family}')
    if asset is None:
        raise RuntimeError(f'Build the master materials first, {family} is missing')
    return asset


def finder(prefix):
    """find(tags, folder, stem) gives the maps that are there, by tag."""
    return lambda tags, folder, stem: {t: folder / f'{prefix}{stem}_{t}.png' for t in tags
                                       if (folder / f'{prefix}{stem}_{t}.png').is_file()}


def strands(find, root, name):
    """Hair, the fine loose strands and lashes."""
    maps = find(('DA', 'HRT', 'FLOW'), root, name)
    if name == 'Lash':
        return 'Strand', maps, dict(Specular=.18, Backlit=.1, Roughness=.5, StrandVary=0., AlphaBias=.05)
    if not {'HRT', 'FLOW'} <= set(maps):
        return 'Strand', maps, {}
    return 'Lock', maps, dict(AlphaBias=.04)


def tile_recipe(find, root, name, new):
    """Cloth, leather, metal and the like, with the folds of the second pass."""
    kind = name if new else OLD.get(name, 'Hemp')
    values = dict(TILES.get(kind, TILES['Hemp']), WidthM=tile_info().get(kind, {}).get('width_m', .1), **(dict(UseDetail=1., UseWear=1.) if new else {}))
    if WARDROBE:
        values['ClothSlot'] = WARDROBE.SLOTS.index(kind)
    maps = find(('D', 'N', 'ORM'), root, name)
    if new and kind in FOLDS:
        large, slope, rub, deep, uneven = FOLDS[kind]
        maps.update({'Fold_' + tag: path for tag, path in find(('N', 'ORM'), root, large).items()})
        values.update(Fold=slope, FoldRub=rub, FoldDeep=deep, FoldUneven=uneven, FoldWidthM=tile_info()[large]['width_m'],
                      FoldEverywhere=float(large == 'Hide'))
    return 'Tile', maps, values


def recipe(slot, p):
    """Family, maps and values for one slot. Missing maps fall back to flat stand-ins."""
    new = slot.startswith('M_SJ2_')
    name = slot.removeprefix('M_SJ2_' if new else 'M_SJ_')
    root = core.MAPS if new else core.PINNED_STAGE / 'Textures'
    find = finder('T_SJ2_' if new else 'T_SJ_')
    if new and name == p.key + '_Hair':         # a hair surface of one's own: the shared maps with values from engine.json
        name = 'Hair'
    if name in (p.key, p.key + '_Face'):
        face = name.endswith('_Face')
        maps = find(('D', 'N', 'ORM', 'MSK', 'CLS'), root / p.key, name)
        if WARDROBE and not face:
            maps['Garment'] = WARDROBE.mask(p.key)
        return 'Body', maps, dict(CmPerUV=29. if face else 205., Cloth=0. if face else 1., FindSkin=0. if new or face else 1., **(dict(UseDetail=1.) if new and not face else {}))
    if name in ('Hair', 'Fibres', 'Lash'):
        return strands(find, root, name)
    if name in ('Fray', 'Straw'):
        return 'Card', find(('DA', 'N'), root, name), dict(Glow=.09 if name == 'Straw' else .04)
    if name in ('Eye', 'EyeWet', 'Mouth'):
        family = dict(Eye='Eye', EyeWet='Wet', Mouth='Mouth')[name]
        return family, find(('D', 'ORM'), root / p.key, name) or find(('D', 'ORM'), root, name), \
            dict(UseDye=1.) if name == 'EyeWet' and new else {}
    return tile_recipe(find, root, name, new)


def tuned(slot, p):
    """Family, maps and values as recipe() gives them, with those for all and those for this person laid over. Then the latter alone."""
    family, maps, values = recipe(slot, p)
    own = core.settings(p.i, 'engine').get(slot.split('_', 2)[-1], {})
    face = TUNE.get('Face', {}) if slot.endswith('_Face') else {}
    return family, maps, {**values, **TUNE.get(family, {}), **face, **TUNE.get(slot.removeprefix('M_SJ2_'), {}), **own}, own


def moves(slot, p, values):
    """Whether this slot shifts any cloth. The others leave the vertex offset out of their shader."""
    return bool(values.get('LapelCm') or values.get('CuffInsetCm') or values.get('ShoulderInsetCm')
                or FITS.get((p.i, slot.removeprefix('M_SJ2_')), {}).get('move'))


def dress(slot, p):
    """The instance for one slot of one person, with that person's own skin profile."""
    family, maps, values, own = tuned(slot, p)
    shared = family in ('Tile', 'Card', 'Lock', 'Strand', 'Wet') and not own
    owner = '' if shared else p.key + '_'
    label = slot.removeprefix('M_').replace('SJ2_', 'R2_', 1).replace('SJ_', 'R1_', 1)
    mi = create(f'{shelf(None if shared else p)}/MI_{owner}{label}', ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    EDIT.set_material_instance_parent(mi, master(family))
    EDIT.clear_all_material_instance_parameters(mi)
    if EXPOSED is not None and family in ('Body', 'Tile'):
        enabled = moves(slot, p, values)
        if bool(EDIT.get_material_instance_static_switch_parameter_value(mi, 'ClothClearance')) != enabled:
            EDIT.set_material_instance_static_switch_parameter_value(mi, 'ClothClearance', enabled)
    for tag, path in maps.items():
        EDIT.set_material_instance_texture_parameter_value(mi, tag, ingest(path))
    for key, value in values.items():
        EDIT.set_material_instance_scalar_parameter_value(mi, key, float(value))
    if family in ('Body', 'Mouth'):
        skin = json.loads((LAB_MAPS / 'people' / f'{p.i:02d}.json').read_text(encoding='utf-8'))['skin']
        if family == 'Body':
            EDIT.set_material_instance_vector_parameter_value(mi, 'SkinColour', ue.LinearColor(*skin, 1.))
        props(mi, override_subsurface_profile=True, subsurface_profile=profile(p.key, skin))
    EDIT.update_material_instance(mi)
    save(mi)
    for tag, path in maps.items():
        if EDIT.get_material_instance_texture_parameter_value(mi, tag) != ingest(path):
            raise RuntimeError(f'{mi.get_name()} lost its {tag} map')
    return mi, dict(family=family, maps=sorted(p.name for p in maps.values()), values=values,
                    missing=[] if family in ('Wet',) else sorted({'Body': {'D', 'N', 'ORM', 'MSK'}, 'Tile': {'D', 'N', 'ORM'},
                             'Lock': {'DA', 'HRT', 'FLOW'}, 'Strand': {'DA'}, 'Card': {'DA', 'N'}, 'Eye': {'D'}, 'Mouth': {'D'}}[family] - set(maps)))


def run(job):
    """Build the masters named in the job, or all of them, and report any compile error."""
    wanted = job.get('masters') or list(BUILDERS)
    for family in wanted:
        mat = BUILDERS[family]()
        stats = EDIT.get_statistics(mat)
        ue.log(f'SJ2_MASTER {family} pixel {stats.num_pixel_shader_instructions} '
               f'samplers {stats.num_samplers} fetches {stats.num_pixel_texture_samples}')
        if stats.num_pixel_shader_instructions <= 0:
            raise RuntimeError(f'{family} did not compile')
        yield
