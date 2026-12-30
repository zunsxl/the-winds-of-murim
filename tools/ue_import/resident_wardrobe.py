"""Game-only finish for DEC-176. The unassigned state of every input is zero.

The original material, camera, lighting and cut stay in use. Change thread and
pigment upstream of weave, wear, scattering, weather and the individual fits.
The lab never installs these nodes.
"""
import hashlib
import json
from pathlib import Path

from tools.ue_import import resident_loads


RECORDS = Path(__file__).resolve().parents[2] / 'Staging/Characters/Residents'
CHARTS = RECORDS / 'garments.json'
SLOTS = ('', 'Hemp', 'Linen', 'Quilt', 'Silk', 'Brocade', 'Damask',
         'Leather', 'Rope', 'Lacquer', 'Timber', 'Iron', 'Bronze', 'Ceramic')
CHANNELS = dict(enumerate(('MainR', 'MainG', 'MainB', 'LayerR', 'LayerG', 'LayerB', 'TrimR', 'TrimG', 'TrimB',
                           'HairTone', 'Weathering', 'ClothWear', 'LightLoad', 'LookModel'), 3))
PARENTS = ('Body', 'Tile', 'Lock', 'Card')


def stamp(family):
    """Tie the saved parent to the actual shader inputs, including the optional item cuts."""
    result = hashlib.sha256(Path(__file__).read_bytes())
    if family == 'Tile':
        result.update(CHARTS.read_bytes())
        result.update(Path(__file__).with_name('resident_loads.py').read_bytes())
    return result.hexdigest()


def mask(key):
    return RECORDS / 'Masks' / f'T_SJ2_{key}_Garment.png'


def channel(g, index):
    return g.scalar(CHANNELS[index], 0., 'Wardrobe', use_custom_primitive_data=True, primitive_data_index=index)


def palette(g):
    def colour(first):
        return g.code('Linear dye', 3, 'return float3(R, G, B);',
                      R=channel(g, first), G=channel(g, first + 1), B=channel(g, first + 2))

    return dict(Coat=colour(3), Layer=colour(6), Trim=colour(9), Wear=channel(g, 14), Model=channel(g, 16))


# Preserve seams, patterned fabric and the differences in value that separate
# the inside of a turned cuff from its face. Work in linear reflectance.
DYE = '''
    float coverage = saturate(dot(Weights, 1));
    float3 thread = (Weights.x * Coat + Weights.y * Layer + Weights.z * Trim) / max(.001, dot(Weights, 1));
    // A light ground must not turn the target dye into pastel. Keep the
    // painted texture in the lows and roll off the highlights. Use the
    // same restrained gamut on the inside of the coat as on its face.
    float dry = dot(thread, float3(.2126, .7152, .0722));
    thread = lerp(thread, dry.xxx, .21) * (.90 / (1 + 3.6 * dry));
    float value = dot(Old, float3(.2126, .7152, .0722));
    float depth = sqrt(max(value, .00001) / Reference);
    float contrast = clamp(depth, .09, 1.) + .10 * saturate(depth - 1.);
    float3 dyed = lerp(Old, thread * contrast, .95);
    // Dust at the hem. The sun strikes the shoulders. A sling or a belt
    // rubs the sides, never a horizontal stripe across the back.
    float ripple = sin(Rest.x * .47 + Rest.z * .35) * sin(Rest.z * .82 - Rest.y * .6);
    float fade = 0;
    if (Wear == 1)
        fade = .25 * (1 - smoothstep(17, 62, Rest.z + 5 * ripple));
    else if (Wear == 2)
        fade = .26 * smoothstep(92, 150, Rest.z + 6 * ripple);
    else if (Wear == 3) {
        float side = smoothstep(7, 14, abs(Rest.x)) * (1 - smoothstep(18, 24, abs(Rest.x)));
        float waist = side * (1 - smoothstep(1, 9, abs(Rest.z - 97 + 2 * ripple)));
        float arm = smoothstep(107, 122, Rest.z) * (1 - smoothstep(3, 14, abs(abs(Rest.x) - 47 + ripple)));
        fade = .32 * max(Model == 5 ? 0 : waist, arm);
    }
    float3 pale = dot(dyed, float3(.3, .6, .1)) * float3(1.43, 1.34, 1.18);
    dyed = lerp(dyed, Wear == 1 ? float3(.082, .059, .039) : pale, fade * (.87 + .13 * ripple));
    return lerp(Old, dyed, coverage);'''


def body(g, maps, cloth, rest, atlas, empty):
    """Use the painter's garment labels only after the skin and cloth masks are repaired."""
    chart = g.texture('Garment', empty, atlas)
    return g.code('Pigment on exposed skin and painted garments', 3, '''
        if (Model < .5) return Original;
        float3 Old = Original;
        // Same curve on both charts. Keep the depth painted into a face, and
        // never tan the eyes, hair, teeth or the dark edge of a lip.
        float bare = saturate(Msk.r) * (1 - saturate(max(Msk.g, Msk.b) * 2));
        float sun = smoothstep(81, 145, Rest.z) * smoothstep(.012, .09, Original.r);
        Old *= 1 - float3(.021, .040, .051) * Weather * bare * sun;
        float yarn = saturate(Cloth.x + Cloth.y + Cloth.w) * (1 - saturate(Metal * 4));
        float3 Weights = Chart * yarn * (1 - saturate(max(max(Msk.r, Msk.g), Msk.b) * 4));
        float Reference = .035;
        ''' + DYE, Original=maps['D'], Chart=chart, Cloth=cloth, Msk=maps['MSK'], Metal=maps['ORM'].b,
                  Rest=rest, Weather=channel(g, 13), **palette(g))


def panel_code(charts):
    """One selection per vertex. A material slot alone cannot separate an apron from a shirt.

    The original props in surface.equipment have a scaled copy of UV0 in UV1.
    Exclude all five scales before matching the translated garment charts.
    """
    lines = ['''
        const float3 keep = float3(0,0,0), coat = float3(1,0,0), layer = float3(0,1,0), trim = float3(0,0,1);
        if (Model < .5 || Slot < .5 || Slot > 6.5) return keep;
        float2 uv = Main - float2(0,1), detailUV = Detail - float2(0,1);
        if (all(abs(detailUV - uv * 1.7) < .00008) || all(abs(detailUV - uv * 1.52) < .00008) ||
            all(abs(detailUV - uv * 1.92) < .00008) || all(abs(detailUV - uv * 1.11) < .00008) ||
            all(abs(detailUV - uv * 1.44) < .00008)) return keep;
        float2 shift = Detail - Main;
        if ((Model == 7 || Model == 17) && Slot == 1 && all(abs(shift - float2(1.57, -5.99)) < .4)
            && Rest.z < 112) return layer;''']
    for model, slots in charts.items():
        lines.append(f'    [branch] if (Model == {int(model)}) {{')
        for slot, groups in slots.items():
            lines.append(f'        if (Slot == {SLOTS.index(slot)}) {{')
            for role, coords in groups.items():
                match = ' ||\n                '.join(f'all(abs(shift - float2({u}, {v})) < .001)' for u, v in coords)
                lines.append(f'            if ({match}) return {"coat" if role == "main" else role};')
            if model == '2' and slot == 'Hemp':
                lines.append('            return keep;')  # backing to the reed cape
            lines.append('        }')
        lines.append('        return coat;\n    }')
    return '\n'.join(lines) + '\n    return keep;'


def interpolated(g, wire, value):
    node = g.node('VertexInterpolator')
    g.feed(value, node, '')
    return wire(node)


def woven(g, wire, dye, pattern, rest):
    return g.code('Dye the woven panels', 3, '''
        if (Model < .5 || dot(Weights, 1) <= 0) return Old;
        float Reference = .045;
        ''' + DYE, Old=dye, Weights=interpolated(g, wire, pattern), Rest=interpolated(g, wire, rest), **palette(g))


def tile(g, wire, dye):
    """Mask only complete optional pieces in the skinned mesh, in both camera and shadow passes."""
    slot = g.scalar('ClothSlot', 0.)
    inputs = dict(Main=g.uv(0), Detail=g.uv(1), Rest=g.node_wire('PreSkinnedPosition'), Model=channel(g, 16), Slot=slot)
    pattern = g.code('Which garment', 3, panel_code(json.loads(CHARTS.read_text(encoding='utf8'))), **inputs)
    remove = g.code('Optional load', 1, resident_loads.code(), Carry=channel(g, 15), **inputs)

    amount = interpolated(g, wire, remove)
    g.out(g.code('Omit the whole item', 1, 'return 1 - Removed;', Removed=amount), 'OPACITY_MASK')
    return woven(g, wire, dye, pattern, inputs['Rest'])


# Thread ends follow the dye of their parent panel. These boundaries are
# in bind cm and leave every triangle on the same side at all three LODs.
FRAY = '''
    const float3 keep = float3(0,0,0), coat = float3(1,0,0), layer = float3(0,1,0), trim = float3(0,0,1);
    float z = Rest.z;
    if (Model == 10 || Model == 21 || Model == 23) return layer; // skirt, apron, torn cape
    if (Model == 6 || Model == 15 || Model == 16 || Model == 19) return trim;
    if (Model == 4) return coat;
    if (Model == 1) return z < 65 ? coat : trim;
    if (Model == 2) return z > 89 ? keep : (z < 70 ? coat : trim); // straw
    if (Model == 3) return z > 98 ? keep : trim; // sling
    if (Model == 7 || Model == 14 || Model == 17) return z < 62 ? layer : trim;
    if (Model == 8) return z > 80 ? keep : (z < 49 ? layer : trim); // sling
    if (Model == 20) return .8 * Rest.x + Rest.y > 27.25 ? trim : coat;
    if (Model == 24) return z < 80 ? coat : (Rest.y - Rest.x > 4.4 ? trim : layer);
    return keep;'''


def card(g, wire, dye):
    rest = g.node_wire('PreSkinnedPosition')
    pattern = g.code('Loose threads of the coat, layer or knot', 3, FRAY, Rest=rest, Model=channel(g, 16))
    return woven(g, wire, dye, pattern, rest)


# Insert in the Lock expression after the individual dark and silver
# thresholds, before the original depth, variation and wet response.
LOCK_SPAN = '''
        float2 lockDx = ddx(Atlas) * 4096.;
        float2 lockDy = ddy(Atlas) * 4096.;
        float lockSpan = sqrt(max(dot(lockDx, lockDx), dot(lockDy, lockDy)));'''

# Keep a little of the original grey on the three older faces, even
# in the dark ranges. Cards, underpaint and the repaired beard agree.
PIGMENT = '''
        float3 pigment = Mode == 2 ? float3(.113,.049,.026) : float3(.016,.013,.012);
        float salt = Model == 3 ? .035 : (Model == 14 || Model == 19 ? .085 : 0);
        if (Mode == 1 || Mode == 2) pigment = lerp(pigment, float3(.46,.455,.425), salt);'''

LOCK = PIGMENT + '''
        // The brow lane has its own painted backing and short strands.
        bool brow = shortLane > 0 && Atlas.y >= 3584. / 4096.;
        if (brow && Model == 19 && (Mode == 1 || Mode == 2))
            c *= Mode == 2 ? float3(.75,.58,.49) : float3(.58,.57,.56);
        if (Mode >= 1 && Mode <= 3 && !brow) {
            float value = clamp(.72 + .28 * sqrt(max(tone, 0) / .06), .85, 1.21);
            c = value * pigment;
            if (Mode == 3) {
                // Strand IDs average towards .5 in smaller mips. Preserve
                // a lock's share of silver as individual strands disappear.
                float silver = min(.68, .17 + .36 * Share + .19 * smoothstep(.025, .155, tone));
                float strand = smoothstep(-.06, .06, silver - id);
                float detail = .64 * (1 - smoothstep(1.5, 8., lockSpan));
                detail *= (1 - GreyBlend * whisker) * (1 - LockGrey * (1 - shortLane));
                c = lerp(c, float3(.46, .455, .425), lerp(silver, strand, detail));
            }
            // Retain the original root-to-tip ratio, even on 09's dark beard.
            shade /= max(.45, Tip);
        }'''

# Body and Face include painted hair under the cards. The complexion and
# collar repairs can legitimately reclassify some of it as skin. Work from
# the original hair painter's paired MSK and ORM signature, after those fits.
# Each row gives eye centre in bind cm and (bed luminance, card gain, silver
# fraction) for head, moustache and beard. The last two default to the head.
# Use the same dry pigments and mean silver as the locks at a distance.
BEDS = {
    1: ((0.7097, 11.6699, 165.0851), (0.0095, 0.4027, 0.1944)),
    2: ((1.0394, 6.2290, 153.9061), (0.0103, 0.4034, 0.2041)),
    3: ((1.1802, 15.8302, 155.7570), (0.0965, 0.4808, 0.5361), (0.0733, 0.4425, 0.4874), (0.0642, 0.4587, 0.5042)),
    4: ((-0.0143, 8.1111, 152.2564), (0.0103, 0.4078, 0.2060)),
    5: ((-0.0088, 11.1155, 147.2644), (0.0103, 0.4056, 0.1989)),
    6: ((0.0818, 7.2486, 161.7261), (0.0084, 0.3953, 0.1999), (0.0094, 0.3591, 0.1835), (0.0094, 0.3591, 0.1835)),
    7: ((1.9986, 7.8769, 150.7442), (0.0103, 0.4041, 0.2066)),
    8: ((0.5815, 13.5629, 157.1447), (0.0140, 0.4108, 0.3381), (0.0251, 0.2271, 0.2220), (0.0388, 0.2544, 0.2403)),
    9: ((-0.3500, 8.0143, 167.9869), (0.0118, 0.3031, 0.1569), (0.0358, 0.3097, 0.2137), (0.0440, 0.3761, 0.3041)),
    10: ((0.8744, 7.4121, 150.5398), (0.0103, 0.4004, 0.2015)),
    11: ((-0.1181, 10.2740, 166.3496), (0.0092, 0.4027, 0.1917)),
    12: ((-3.4346, 5.7568, 153.9629), (0.0498, 0.4853, 0.4198)),
    13: ((-1.8421, 7.4549, 153.8579), (0.0040, 0.4034, 0.2002)),
    14: ((-0.2570, 10.6596, 154.5535), (0.1949, 0.5052, 0.3759), (0.2246, 0.4911, 0.3655), (0.2246, 0.5022, 0.3740)),
    15: ((-0.0195, 7.7838, 163.1111), (0.0238, 0.4535, 0.4169)),
    16: ((0.1191, 8.6355, 165.3201), (0.0040, 0.4056, 0.2051)),
    17: ((1.0322, 7.1038, 146.9990), (0.0442, 0.4543, 0.4065)),
    18: ((0.4106, 7.5933, 145.4552), (0.0222, 0.4631, 0.4196)),
    19: ((-1.8531, 9.8857, 152.2494), (0.3033, 0.5184, 0.5711), (0.3496, 0.5081, 0.3782), (0.3494, 0.5192, 0.3868)),
    20: ((0.8494, 9.9097, 166.2665), (0.0040, 0.3997, 0.2017)),
    21: ((-0.4565, 8.0552, 154.5702), (0.0040, 0.4078, 0.2068)),
    22: ((0.1129, 8.6329, 162.6547), (0.1564, 0.5015, 0.4390), (0.0435, 0.4152, 0.3349), (0.0537, 0.4285, 0.3779)),
    23: ((-0.1166, 6.7832, 162.8298), (0.0040, 0.4204, 0.2144)),
    24: ((-1.1592, 6.6184, 167.0429), (0.0119, 0.3931, 0.1961), (0.0384, 0.4122, 0.3025), (0.0466, 0.4543, 0.3758)),
}


def beds():
    lines = ['''
        if (Mode < 1 || Mode > 3 || Model < 1 || Model > 24) return float4(C, 0);
        // hair_maps.bake paints full beds blue with ORM (105,250,0).
        // Reject warm skin and require the same protection at the finest
        // resident mip. The ordinary sample alone can leak across a lip.
        float w = smoothstep(.70, .91, min(Raw.b, 1 - Raw.r))
                * smoothstep(.83, .91, Orm.g) * (1 - smoothstep(.54, .64, Orm.r))
                * (1 - smoothstep(0, .02, max(Raw.g, Orm.b)))
                * smoothstep(.58, .66, Source.g / max(.001, Source.r));
        w *= smoothstep(.70, .84, min(DetailMSK.b, 1 - DetailMSK.r))
           * (1 - smoothstep(0, .02, max(DetailMSK.g, DetailORM.b)));
        bool pale = (Mode == 1 || Mode == 2) && (Model == 3 || Model == 14 || Model == 19 || Model == 22);
        if (w <= 0 && !pale) return float4(C, 0);
        float3 eye = 0, head = 0, lip = 0, chin = 0;''']
    for model, (eye, head, *beard) in BEDS.items():
        lower = f'lip = float3{beard[0]}; chin = float3{beard[1]};' if beard else 'lip = chin = head;'
        lines.append(f'if (Model == {model}) {{ eye = float3{eye}; head = float3{head}; {lower} }}')
    return '\n'.join(lines) + PIGMENT + '''
        float3 q = Rest - eye;
        float beardMix19 = 0, fur19 = 0;
        if (pale) {
            float gr = Source.g / max(.001, Source.r), br = Source.b / max(.001, Source.r);
            float gr0 = DetailD.g / max(.001, DetailD.r), br0 = DetailD.b / max(.001, DetailD.r);
            float clean = 1 - smoothstep(0, .02, max(max(Raw.g, Orm.b), max(DetailMSK.g, DetailORM.b)));
            if (Model == 14 && clean > 0) {
                float ax = abs(Rest.x), z = Rest.z;
                // r14.BROW moves the pad and r14.Hair removes the cards on all three meshes.
                // This is delivered colour. The brow paint itself often carries skin red.
                if (z > 156.08 && z < 157.98) {
                    float front = Rest.y + .88 * max(0, ax - 4.7);
                    float shape = smoothstep(1.65,2.05,ax) * (1 - smoothstep(6.50,6.90,ax))
                                * smoothstep(12.80,13.12,front) * smoothstep(156.08,156.34,z)
                                * (1 - smoothstep(157.76,157.98,z));
                    float light = dot(Source, float3(.21,.72,.07));
                    float silver = smoothstep(.705,.812,gr) * smoothstep(.515,.645,br)
                                 * (1 - smoothstep(1.06,1.18,gr)) * smoothstep(.018,.044,light);
                    float amount = clean * shape * silver * (1 - smoothstep(.84,.92,max(Raw.r,DetailMSK.r)));
                    amount *= smoothstep(.67,.705,gr0) * smoothstep(.47,.515,br0);
                    // Glaze the painted silver strands, retaining the darker gaps between them.
                    float3 glaze = Mode == 2 ? float3(.62,.46,.37) : float3(.48,.47,.46);
                    if (amount > 0) return float4(C * lerp(1, glaze, .66 * amount), 0);
                }
                // r14.HAIR mixes skin * (.30,.135,.078) and fibre * (.33,.325,.305).
                // Replace only the fibre summand. Guard its third component in case the fit changes.
                // Skip the partial perimeter and the lip. No second recolouring of this output.
                if (Rest.y >= 9.5 && ax < 8 && z > 132 && z <= 150.8 && gr >= .70 && gr0 >= .67 && br0 > .45 &&
                    min(Raw.b,DetailMSK.b) >= .35 && max(Raw.r,DetailMSK.r) < .65) {
                    float fibre = (C.g - .45*C.r) / (.325 - .45*.33);
                    float skin = (C.r - .33*fibre) / .30;
                    if (fibre > .005 && fibre <= 1.451 && skin >= -.002 && skin <= 1.0 &&
                        abs(C.b - (.078*skin + .305*fibre)) < .0006) {
                        float3 strand = max(0, C - fibre * float3(.33,.325,.305)) + fibre * (.50/.90) * pigment;
                        return float4(lerp(C, strand, clean), clean * saturate(1 - skin));
                    }
                }
            }
            // Mixed roots. Require the painted AO/roughness ramp or stricter cool hair colour
            // in both a hair-heavy mixed texel and a corresponding detailed mask sample.
            float h = min(Raw.b, 1 - Raw.r);
            float2 expected = float2(255 - 150 * Raw.b, 150 + 100 * Raw.b) / 255.;
            float2 errorRG = abs(Orm.rg - expected);
            float signature = 1 - smoothstep(.025,.085,max(errorRG.x,errorRG.y));
            float painted = signature * smoothstep(.60,.80,h) * smoothstep(.60,.70,gr) * smoothstep(.41,.55,br);
            float mixed = smoothstep(.665,.87,h) * smoothstep(.71,.82,gr) * smoothstep(.51,.64,br)
                        * smoothstep(.67,.78,Orm.g) * (1 - smoothstep(.73,.84,Orm.r));
            float beard = smoothstep(3,4,-q.z) * smoothstep(-5,-3.4,q.y)
                        * (1 - smoothstep(6,7.5,abs(q.x))) * (1 - smoothstep(18,20,-q.z));
            float side = smoothstep(5.8,6.25,abs(q.x)) * (1 - smoothstep(9.8,11,abs(q.x)))
                       * (1 - smoothstep(8,10,abs(q.z)));
            if (Model == 3 || Model == 19) side *= smoothstep(-1.8,-1,q.y); // outside the hat
            if (Model == 22) side *= smoothstep(-6,-5,q.y); // outside the collar
            float edge = max(beard,side) * max(painted,mixed);
            if (Model == 19) {
                // Pale tip on the Body chart has strong blue and the older roughness.
                float tip = (1 - smoothstep(.72,1.05,abs(Rest.x+2))) * smoothstep(12.1,12.5,Rest.y)
                          * smoothstep(137,137.45,Rest.z) * (1 - smoothstep(138.95,139.45,Rest.z));
                edge = max(edge, tip * smoothstep(.70,.88,h) * smoothstep(.74,.83,gr) * smoothstep(.57,.67,br));
            }
            edge *= smoothstep(.55,.60,gr0) * smoothstep(.36,.41,br0);
            w = max(w, clean * edge * smoothstep(.60,.71,min(DetailMSK.b,1 - DetailMSK.r)));
            // Above 03's band the neutral paint continues past the blue hair mask. Keep the hemp.
            if (Model == 3 && Rest.z > 163.5 && Rest.z < 166.75) {
                float rim = smoothstep(163.5,164,Rest.z) * (1-smoothstep(166.2,166.75,Rest.z))
                          * smoothstep(2,3,Rest.y);
                float silverRim = smoothstep(.64,.77,gr0) * smoothstep(.51,.63,br0);
                float bareRim = (1-smoothstep(.004,.01,Hemp)) * (1-smoothstep(0,.02,DetailMSK.r));
                w = max(w, clean * bareRim * rim * silverRim);
            }
            if (Model == 19 && Rest.z > 137.9 && Rest.z < 146.85) {
                // 19 has silver mixed into the warm ground at the outer edge of the chin.
                // Body uses 4k D/ORM versus 2k MSK. Infer fine coverage only where the
                // two independent ORM channels agree and MSK corroborates a mixed edge.
                float aoFur = saturate((1-DetailORM.r)*255./150.);
                float fine = (1-smoothstep(140.6,141.2,Rest.z)) * smoothstep(.25,.4,DetailMSK.b)
                           * (1-smoothstep(.21,.34,abs(aoFur-DetailMSK.b)))
                           * (1-smoothstep(.012,.036,abs(DetailORM.g-(150+100*aoFur)/255.)));
                fur19 = lerp(DetailMSK.b,aoFur,fine);
                float2 dev = abs(DetailORM.rg - float2(255-150*fur19,150+100*fur19)/255.);
                float err = max(max(dev.x,dev.y),abs(DetailMSK.r+DetailMSK.b-1));
                float hueError = max(abs(gr0-(.432+.48*fur19)),abs(br0-(.24+.54*fur19)));
                float dx = abs(Rest.x+2.35);
                float jaw = smoothstep(137.9,138.75,Rest.z) * (1-smoothstep(146.5,146.85,Rest.z))
                          * smoothstep(7.8,8.7,Rest.y) * (1-smoothstep(5.4,6,dx));
                float lipGuard = (1-smoothstep(2.75,3.15,dx)) * smoothstep(142.35,142.70,Rest.z)
                               * (1-smoothstep(144.96,145.27,Rest.z));
                float match19 = clean * jaw * (1-lipGuard) * (1-smoothstep(.025,.055,err))
                              * (1-smoothstep(.045,.08,hueError)) * smoothstep(.30,.49,fur19)
                              * smoothstep(.53,.61,gr0) * smoothstep(.335,.43,br0);
                beardMix19 = match19 * (1-smoothstep(.68,.80,fur19));
                w = max(w, match19 * fur19);
                // Separate Body chart. The last 0.8 cm of the tip has the older ORM.
                float goatee = (1-smoothstep(.64,.86,abs(Rest.x+2))) * smoothstep(12.55,12.81,Rest.y)
                             * smoothstep(138.3,138.6,Rest.z) * (1-smoothstep(139.46,139.75,Rest.z));
                goatee *= clean * smoothstep(.30,.54,DetailMSK.b) * (1-smoothstep(.36,.47,DetailMSK.r))
                        * smoothstep(.82,.88,gr0) * smoothstep(.68,.75,br0)
                        * smoothstep(.15,.23,dot(DetailD,float3(.21,.72,.07)));
                w = max(w,goatee);
            }
        }
        if (w <= 0) return float4(C, 0);
        if (q.z <= -23 || abs(q.x) >= 14 || (abs(q.x) < 5.8 && abs(q.z) < 2.4 && q.y > -3.5))
            return float4(C, 0);
        // The mender has dark hair at the nape.
        if (Model == 19) head.x = lerp(.086, head.x, smoothstep(-8, -6, q.y));
        float lower = smoothstep(-4, -3, q.y) * smoothstep(3.5, 4.5, -q.z) * (1 - smoothstep(6, 7, abs(q.x)));
        float3 p = lerp(head, lerp(lip, chin, smoothstep(8.75, 10.25, -q.z)), lower);
        float3 L = float3(.21, .72, .07);
        float Y = max(.001, dot(Source, L));
        float grain = clamp(1 + .32 * log2(Y / max(.001, p.x)), .65, 1.35);
        float fit = clamp(dot(C, L) / Y, 0, 1.12);
        float3 target = p.y * pigment;
        if (Mode == 3) target = lerp(target, .40 * float3(.46,.455,.425), p.z);
        float3 bedColour = target * grain * fit;
        float3 combined = lerp(C,bedColour,w);
        if (beardMix19 > 0) {
            // Approximate original silver fraction per channel. Retain shading from the skin fit.
            float3 oldSilver = saturate(fur19 * DetailD.r * float3(1,.91,.785) / max(.001,DetailD));
            combined = lerp(combined, C * (1-oldSilver) + fur19 * bedColour, beardMix19);
        }
        return float4(combined,w);'''


def roots(g, colour, raw, source, orm, rest, detail_msk, detail_orm, detail_d, hemp):
    finish = g.code('Hair beneath the cards', 4, beds(), C=colour, Raw=raw, Source=source, Orm=orm,
                    Rest=rest, Mode=channel(g, 12), Model=channel(g, 16), DetailMSK=detail_msk, DetailORM=detail_orm,
                    DetailD=detail_d, Hemp=hemp)
    return g.code('Matched roots', 3, 'return S.rgb;', S=finish), g.code('Scalp coverage', 1, 'return S.a;', S=finish)
