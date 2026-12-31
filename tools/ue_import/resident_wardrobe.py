"""Game-only finish for DEC-176. The unassigned state of every input is zero.

The original material, camera, lighting and cut stay in use. Change thread and
pigment upstream of weave, wear, scattering, weather and the individual fits.
The lab never installs these nodes.
"""
import hashlib
import json
from pathlib import Path

from tools.ue_import import resident_hair, resident_loads


RECORDS = Path(__file__).resolve().parents[2] / 'Staging/Characters/Residents'
CHARTS = RECORDS / 'garments.json'
SLOTS = ('', 'Hemp', 'Linen', 'Quilt', 'Silk', 'Brocade', 'Damask',
         'Leather', 'Rope', 'Lacquer', 'Timber', 'Iron', 'Bronze', 'Ceramic')
# Mesh slots 0-11 belong to weather, lids, garment detail and movement.
CHANNELS = dict(enumerate(('MainR', 'MainG', 'MainB', 'LayerR', 'LayerG', 'LayerB', 'TrimR', 'TrimG', 'TrimB',
                           'HairTone', 'Weathering', 'ClothWear', 'LightLoad', 'LookModel'), 12))
PARENTS = ('Body', 'Tile', 'Lock', 'Card')


def stamp(family):
    """Tie the saved parent to the actual shader inputs, including the optional item cuts."""
    result = hashlib.sha256(Path(__file__).read_bytes())
    if family in ('Body', 'Lock'):
        result.update(Path(resident_hair.__file__).read_bytes())
    if family == 'Tile':
        result.update(CHARTS.read_bytes())
    if family in ('Body', 'Tile'):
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

    return dict(Coat=colour(12), Layer=colour(15), Trim=colour(18), Wear=channel(g, 23), Model=channel(g, 25))


# Preserve seams, patterned fabric and the differences in value that separate
# the inside of a turned cuff from its face. Work in linear reflectance.
DYE = '''
    float coverage = saturate(dot(Weights, 1));
    float3 thread = (Weights.x * Coat + Weights.y * Layer + Weights.z * Trim) / max(.001, dot(Weights, 1));
    // A light ground must not turn the target dye into pastel. Keep the
    // painted texture in the lows and roll off the highlights. Use the
    // same restrained gamut on the inside of the coat as on its face.
    float dry = dot(thread, float3(.2126, .7152, .0722));
    float gain = .73 + .30 * smoothstep(.027, .143, dry);
    thread = lerp(thread, dry.xxx, .115) * (gain / (1 + 2.8 * dry));
    float value = dot(Old, float3(.2126, .7152, .0722));
    float depth = sqrt(max(value, .00001) / Reference);
    // Preserve the lighter face of an apron over a skirt cut from the same
    // dye. Compress the highlights gradually, leaving reference depth alone.
    float high = max(0., depth - 1.);
    float contrast = clamp(depth, .09, 1.) + high / (1 + 2 * high);
    float3 dyed = lerp(Old, thread * contrast, .95);
    // Break up contact edges in bind centimetres, so a patch follows the
    // folds as the wearer moves. Keep the thread value under the dirt.
    float ripple = sin(Rest.x * .37 + Rest.y * .21 + Rest.z * .14) * sin(Rest.z * .57 - Rest.y * .42);
    float strength = .84 + .16 * ripple;
    float x = abs(Rest.x), z = Rest.z + 6 * ripple;
    float tone = dot(dyed, float3(.2126, .7152, .0722));
    if (Wear == 1) {
        float dust = 1 - smoothstep(40, 83, z - .35 * Rest.y);
        float3 soil = float3(.120, .084, .049) * contrast;
        if (Model == 1 || Model == 23) {
            // The porter's trousers meet the wraps at 60 cm. The signal
            // keeper's short tunic ends another 8 cm above that line.
            float hem = Model == 1 ? 62 : 70;
            dust = 1 - smoothstep(hem, hem + 17, z + 2 * ripple);
            soil = (.79 * tone + .087 * contrast) * float3(1.12, 1., .87);
        } else if (Model == 5) {
            // Pale silt collects on the olive skirt just above the
            // exposed trouser ends. Keep it off the silk jacket.
            dust = 1 - smoothstep(32, 53, z);
            soil = float3(.222, .167, .101) * contrast;
        } else if (Model == 13) {
            // Follow the host's skirt from 19 cm, below the apron at 59.
            dust = 1 - smoothstep(24, 46, z + 2 * ripple);
            soil = (.94 * tone + .025 * contrast) * float3(1.19, 1., .73);
            // On pale pleats the same deposit dulls the ground instead
            // of raising its value. Keep the dark petrol hem as it was.
            soil = lerp(soil, .25 * tone * float3(1.78, 1., .51), Weights.y * smoothstep(.08, .21, dry));
        } else if (Model == 9) {
            // Silt settles in the two borders about 35 cm above the soles.
            dust = 1 - smoothstep(43, 64, z);
            soil = float3(.174, .128, .078) * contrast;
        } else if (Model == 11) {
            // The quilt ends at 41 cm over the boots. Lift the settled
            // dust on the olive hem and let the coat clear by the knee.
            dust = 1 - smoothstep(45, 66, z);
            soil = float3(.157, .113, .068) * contrast;
        } else if (Model == 12) {
            // The madder damask starts behind the narrow brocade edge.
            dust = Weights.x * (1 - smoothstep(32, 56, z));
            soil = .40 * dyed + (.72 * tone + .061 * contrast) * float3(1.22, 1., .68);
        } else if (Model == 14) {
            // The maker's olive trouser legs take the dust. Only a trace
            // reaches the apron edge at 43 cm.
            dust = (1 - smoothstep(32, 53, z)) * lerp(.45, 1., Weights.x);
            soil = lerp(soil, float3(.222, .167, .101) * contrast, Weights.x);
        } else if (Model == 21) {
            // Dry pale silt against the florist's earth-coloured skirt.
            dust = 1 - smoothstep(36, 58, z + 2 * ripple);
            soil = (.80 * tone + .077 * contrast) * float3(1.13, 1., .84);
        } else if (Model == 22) {
            // Dust trails up from the wine robe's own hem. Leave the
            // lighter underskirt below it and the long sash ends clear.
            dust = Weights.x * (1 - smoothstep(27, 46, Rest.z + 4 * ripple));
            soil = .48 * dyed + .85 * tone * float3(1.35, 1., .59);
        } else if (Model == 16) {
            // Keep the escort's mantle above the knee clear of road dust.
            dust = 1 - smoothstep(40, 59, z + 2 * ripple);
            soil = .36 * dyed + (.63 * tone + .044 * contrast) * float3(1.32, 1., .65);
        }
        dyed = lerp(dyed, soil, .57 * dust * strength);
    } else if (Wear == 2) {
        float sun = max(smoothstep(108, 144, z), smoothstep(22, 48, x) * smoothstep(98, 136, z));
        float3 faded = .60 * dyed + (.74 * tone + .016 * contrast) * float3(1.08, 1., .89);
        if (Model == 2) {
            // The reed cape shades the pilot's shoulders. The exposed face
            // of the tunic fades from the hem up, short of the hanging ties.
            float lap = smoothstep(46, 63, z) * (1 - smoothstep(72, 95, z + .22 * Rest.x))
                      * smoothstep(3, 13, Rest.y) * Weights.x;
            sun = max(sun, lap);
            faded += lap * (.23 * tone + .011 * contrast) * float3(1.06, 1., .94);
        } else if (Model == 4) {
            // The runner's mantle dips over the left arm. Follow the
            // exposed shoulder slope, retaining the darker folded centre.
            float shoulder = smoothstep(6, 18, x);
            sun = max(sun, shoulder * smoothstep(109, 136, z + 7 * smoothstep(16, 39, x)));
            faded += shoulder * Weights.y * smoothstep(.055, .15, dry) * .24 * tone;
        } else if (Model == 17) {
            // Follow the field jacket down from the load ropes to the sleeve.
            sun = max(sun, Weights.x * smoothstep(6, 17, x)
                           * smoothstep(106, 129, z + 10 * smoothstep(16, 38, x)));
        }
        // The constable's yoke covers the shoulder. Sun reaches the
        // sleeves and the front panels of the skirt below the belt.
        if (Model == 11) {
            float lap = smoothstep(57, 79, z) * (1 - smoothstep(90, 106, z)) * smoothstep(2, 13, Rest.y);
            sun = max(sun, max(.86 * lap, smoothstep(109, 134, z + 10 * smoothstep(19, 42, x))));
        }
        // The tea host's shoulder and upper arm slope from 132 cm to 116.
        if (Model == 13)
            sun = max(sun, smoothstep(109, 134, z + 12 * smoothstep(18, 45, x)));
        dyed = lerp(dyed, faded, sun * strength);
    } else if (Wear == 3) {
        // Rub the hip below the belt and the outside of the elbow. Keep
        // the tea factor's broad, unabraded obi and the centre back intact.
        float side = smoothstep(4, 12, x) * (1 - smoothstep(18, 25, x));
        float waist = side * (1 - smoothstep(3, 16, abs(Rest.z - 93 + 3 * ripple)));
        float arm = smoothstep(101, 119, z) * (1 - smoothstep(4, 19, abs(x - 47 + 3 * ripple)));
        float3 fibres = .56 * dyed + (.89 * tone + .026 * contrast) * float3(1.12, 1., .83);
        if (Model == 2) {
            // The sash tails cover the left panel. Follow a diagonal down
            // the right hip and catch the smock just inside the linen turn.
            float trail = Rest.x + 10 - .28 * (Rest.z - 81) + 2 * ripple;
            waist = smoothstep(3, 11, Rest.y) * (1 - smoothstep(2, 9, abs(trail)))
                  * (1 - smoothstep(4, 15, abs(Rest.z - 81 + 3 * ripple)));
            arm = smoothstep(112, 125, z) * (1 - smoothstep(3, 10, abs(x - 38 + 2 * ripple)));
            fibres = .82 * dyed + (.86 * tone + .016 * contrast) * float3(1.08, 1., .90);
        } else if (Model == 4) {
            // The knife hangs left of the centre cord. Its track remains
            // on the tunic even after the runner puts it down.
            float trail = Rest.x - 11 + .22 * (Rest.z - 86) + 2 * ripple;
            waist = Weights.x * smoothstep(2, 10, Rest.y) * (1 - smoothstep(2, 9, abs(trail)))
                  * (1 - smoothstep(4, 16, abs(Rest.z - 86 + 3 * ripple)));
            arm = Weights.x * smoothstep(110, 126, z) * (1 - smoothstep(4, 14, abs(x - 40 + 2 * ripple)));
            fibres = .96 * dyed + (.69 * tone + .015 * contrast) * float3(1.04, 1., .97);
        } else if (Model == 5) {
            // The factor bends both elbows near 39 cm. The caddy and lid
            // turn opposite folds outwards. Ease off behind the left elbow
            // and keep the sleeve hems and broad sash clear.
            waist = 0;
            float bend = x - 37 + .24 * (Rest.z - 117) + 2 * ripple;
            float turn = Rest.x > 0 ? Rest.y : -Rest.y;
            arm = Weights.x * smoothstep(95, 107, Rest.z) * (1 - smoothstep(2, 14, abs(bend)))
                * lerp(.43, 1., smoothstep(-3, 4, turn));
            fibres = .97 * dyed + (.52 * tone + .006 * contrast) * float3(1.04, 1., .97);
        } else if (Model == 9) {
            // The case rubs one hip. Keep the cool linen visible through it.
            waist *= smoothstep(5, 14, Rest.x + .18 * (Rest.z - 93) + 2 * ripple);
            fibres = .69 * dyed + (.72 * tone + .002 * contrast) * float3(1.045, 1., .96);
        } else if (Model == 10) {
            // The manifest wears the left vest panel. The scribe's writing
            // bands start at different distances from the sleeve heads.
            float trail = Rest.x - 11 + .23 * (Rest.z - 92) + 1.5 * ripple;
            waist = Weights.x * smoothstep(3, 10, Rest.y) * (1 - smoothstep(2, 8, abs(trail)))
                  * (1 - smoothstep(3, 13, abs(Rest.z - 92 + 2 * ripple)));
            float elbow = Rest.x > 0 ? 31 : 37;
            arm = Weights.y * smoothstep(100, 116, z) * (1 - smoothstep(3, 12, abs(x - elbow + 2 * ripple)));
            // The blue vest takes a stronger rub than the pale linen.
            fibres = .80 * dyed + ((.84 + .17 * Weights.x) * tone + .012 * contrast) * float3(1.075, 1., .94);
        } else if (Model == 11) {
            // The warrant hangs on the right. Keep its narrow track and
            // the bent elbow in the original hue of the padded coat.
            float trail = Rest.x + 11 - .18 * (Rest.z - 90) + 1.5 * ripple;
            waist = smoothstep(5, 12, Rest.y) * (1 - smoothstep(1, 7, abs(trail)))
                  * (1 - smoothstep(3, 14, abs(Rest.z - 91 + 2 * ripple)));
            arm = smoothstep(111, 123, z) * (1 - smoothstep(2, 11, abs(x - 41 + 2 * ripple)));
            fibres = 1.32 * dyed + .22 * tone;
        } else if (Model == 12) {
            // Soften the broker's damask at the flex of each wide sleeve.
            // Keep the hip wear and the dark dye through the elbow folds.
            float bend = x - (Rest.x > 0 ? 43 : 51) + .25 * (Rest.z - 117) + 2 * ripple;
            arm = Weights.x * smoothstep(99, 116, z) * (1 - smoothstep(2, 13, abs(bend)));
            fibres = lerp(fibres, 1.24 * dyed + .20 * tone, smoothstep(26, 36, x));
        } else if (Model == 13) {
            // Broad sleeves fold over the elbows much closer to the body.
            // Pick up the apron beside the hanging towel, clear of the sash.
            arm = smoothstep(95, 111, z) * (1 - smoothstep(5, 16, abs(x - 39 + 3 * ripple)));
            float trail = Rest.x - 8.5 - .13 * (Rest.z - 85) + 2 * ripple;
            waist = smoothstep(6, 12, Rest.y) * (1 - smoothstep(2, 8, abs(trail)))
                  * (1 - smoothstep(5, 21, abs(Rest.z - 85 + 4 * ripple)));
            // Soften the rub on the russet apron without losing the
            // mark on the darker indigo or changing the jacket sleeves.
            waist *= 1 - .48 * Weights.y * smoothstep(.045, .09, dry);
            fibres = .83 * dyed + (.87 * tone + .025 * contrast) * float3(1.08, 1., .91);
        } else if (Model == 14) {
            // The tool pouch rests on the right. Follow the apron fold
            // below its inner corner and the short sleeves above the cuffs.
            float trail = Rest.x + 7 + .24 * (Rest.z - 81) + 2 * ripple;
            waist = Weights.y * smoothstep(10, 17, Rest.y) * (1 - smoothstep(2, 8, abs(trail)))
                  * (1 - smoothstep(4, 15, abs(Rest.z - 81 + 2 * ripple)));
            arm = Weights.x * smoothstep(103, 116, z) * (1 - smoothstep(3, 11, abs(x - 29 + 2 * ripple)));
            fibres = .89 * dyed + (.65 * tone + .013 * contrast) * float3(1.05, 1., .94);
        } else if (Model == 15) {
            // The practice binding brushes the right coat panel. Stay below
            // its hanging folds and on the linen inside the wrist wraps.
            float trail = Rest.x + 10 - .23 * (Rest.z - 84) + 1.5 * ripple;
            waist = Weights.y * smoothstep(3, 10, Rest.y) * (1 - smoothstep(2, 9, abs(trail)))
                  * (1 - smoothstep(4, 14, abs(Rest.z - 84 + 2 * ripple)));
            arm = Weights.x * smoothstep(114, 127, z) * (1 - smoothstep(3, 9, abs(x - 38 + 2 * ripple)));
            fibres = .91 * dyed + (.68 * tone + .012 * contrast) * float3(1.04, 1., .96);
        } else if (Model == 16) {
            // Follow the scabbard strap down the left hip. The mantle
            // covers that arm, leaving the right sleeve exposed.
            float trail = Rest.x - 18 + .23 * (Rest.z - 90) + 2 * ripple;
            waist = (1 - smoothstep(2, 9, abs(trail))) * (1 - smoothstep(4, 16, abs(Rest.z - 90 + 3 * ripple)));
            arm = smoothstep(113, 125, z) * (1 - smoothstep(3, 12, abs(Rest.x + 42 + 2 * ripple)));
            fibres = .98 * dyed + (.48 * tone + .006 * contrast) * float3(1.03, 1., .98);
        } else if (Model == 17) {
            // The sash tails cross the left side. Rub the opposite apron
            // fold above the patch, and the hemp short of its turned edge.
            float trail = Rest.x + 8 - .24 * (Rest.z - 84) + 1.5 * ripple;
            waist = Weights.y * smoothstep(7, 14, Rest.y) * (1 - smoothstep(2, 8, abs(trail)))
                  * (1 - smoothstep(3, 12, abs(Rest.z - 84 + 2 * ripple)));
            arm = Weights.x * smoothstep(98, 112, z) * (1 - smoothstep(3, 11, abs(x - 35 + 2 * ripple)));
            fibres = .88 * dyed + (.69 * tone + min(.014 * contrast, .33 * tone)) * float3(1.055, 1., .94);
        } else if (Model == 20) {
            // The carrier's elbows are bare. Wear the short sleeve edge
            // and the side clear of the hanging ties.
            float trail = -Rest.x - 10 + 3 * ripple;
            waist = smoothstep(6, 12, Rest.y) * (1 - smoothstep(3, 10, abs(trail)))
                  * (1 - smoothstep(4, 15, abs(Rest.z - 81 + 3 * ripple)));
            arm = smoothstep(110, 122, z) * (1 - smoothstep(3, 12, abs(x - 32 + 2 * ripple)));
        } else if (Model == 21) {
            // The basket brushes diagonally over the apron. Ease off on
            // raised hemp threads and catch the linen before the pale turn.
            float trail = Rest.x - 8 + .30 * (Rest.z - 85) + 1.5 * ripple;
            waist = Weights.y * smoothstep(9, 16, Rest.y) * (1 - smoothstep(2, 8, abs(trail)))
                  * (1 - smoothstep(4, 14, abs(Rest.z - 85 + 2 * ripple)));
            waist *= 1 - .50 * smoothstep(.045, .14, value);
            arm = Weights.x * smoothstep(108, 120, z) * (1 - smoothstep(4, 11, abs(x - 30 + 2 * ripple)));
            float lift = lerp(.73, .49, smoothstep(.08, .14, dry));
            float3 hemp = .94 * dyed + (lift * tone + .012 * contrast) * float3(1.02, 1., .98);
            fibres = lerp(hemp, .88 * dyed + (.79 * tone + .017 * contrast), Weights.x);
        } else if (Model == 23) {
            // The horn brushes the outside of the smock. Retain the dyed
            // hue on that fold and on the hemp peeking out below the cape.
            float trail = Rest.x - 15 + .20 * (Rest.z - 90) + 2 * ripple;
            waist = Weights.x * smoothstep(2, 9, Rest.y) * (1 - smoothstep(2, 8, abs(trail)))
                  * (1 - smoothstep(3, 13, abs(Rest.z - 90 + 2 * ripple)));
            arm = Weights.x * smoothstep(109, 122, z) * (1 - smoothstep(3, 10, abs(x - 35 + 2 * ripple)));
            fibres = 1.38 * dyed + .20 * tone;
        } else if (Model == 24) {
            // The plates cover the hips down to 65 cm. Their lower rims
            // brush the coat below, and the pauldrons end above the elbow.
            float edge = Rest.z - 63 + .14 * (x - 16) + 2 * ripple;
            waist = smoothstep(4, 13, x) * (1 - smoothstep(21, 31, x)) * smoothstep(4, 14, Rest.y)
                  * (1 - smoothstep(1, 10, abs(edge)));
            arm = Weights.x * smoothstep(111, 123, z) * (1 - smoothstep(4, 14, abs(x - 43 + 2 * ripple)));
            fibres = .77 * dyed + (.91 * tone + .016 * contrast) * float3(1.04, 1., .92);
        }
        float rub = max(waist, arm);
        dyed = lerp(dyed, fibres, rub * strength);
    }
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
        // CLS.R is a class strength (linen 158/255, hemp 1), not fractional coverage.
        // The Garment chart carries coverage. Keep feathering at the outside edges.
        float yarn = saturate(Cloth.x * (255. / 158.) + Cloth.y + Cloth.w) * (1 - saturate(Metal * 4));
        float3 Weights = Chart * yarn * (1 - saturate(max(max(Msk.r, Msk.g), Msk.b) * 4));
        // A 14-texel gap at (1525,954) in the instructor's shirt loses both
        // linen and dye. The surrounding 4 mm are shirt on all three meshes.
        float3 fold = Rest - float3(-5.17, 1.57, 149.07);
        if (Model == 15 && dot(fold, fold) < .16 && all(Msk.rg == 0) && Msk.b <= .01 && Metal == 0 && Cloth.z == 0)
            Weights = float3(0, 1, 0);
        float Reference = .045;
        ''' + DYE, Original=maps['D'], Chart=chart, Cloth=cloth, Msk=maps['MSK'], Metal=maps['ORM'].b,
                  Rest=rest, Weather=channel(g, 22), **palette(g))


def panel_code(charts):
    """One selection per vertex. A material slot alone cannot separate an apron from a shirt.

    The original props in surface.equipment have a scaled copy of UV0 in UV1.
    Exclude all five scales before matching the translated garment charts.
    """
    lines = ['''
        const float3 keep = float3(0,0,0), coat = float3(1,0,0), layer = float3(0,1,0), trim = float3(0,0,1);
        // Rope carries a few sewn stitches. Only dye explicitly listed charts on that slot.
        if (Model < .5 || Slot < .5 || (Slot > 6.5 && Slot != 8)) return keep;
        float2 uv = Main - float2(0,1), detailUV = Detail - float2(0,1);
        // The seven hemp cuff hems share the UV origin with gear. The porter's
        // reduced cuff also drifts by .0564 across a fold in the second unwrap.
        float2 shift = Detail - Main;
        if (Slot == 1 && (Model == 1 || Model == 14 || Model == 16 || Model == 19) &&
            abs(Rest.x) > 40 && abs(Rest.y) < 13 && Rest.z > 107 && all(abs(shift) < .06)) return trim;
        // Reduced book covers and hanging folds move up to .01535 off the
        // ramie scale. Keep the wider tolerance away from 22's linen.
        float ramie = Slot == 2 && (Model == 12 || Model == 15) ? .016 : .0002;
        if (all(abs(detailUV - uv * 1.7) < ramie) || all(abs(detailUV - uv * 1.52) < .003) ||
            all(abs(detailUV - uv * 1.92) < .00008) || all(abs(detailUV - uv * 1.11) < .00008) ||
            all(abs(detailUV - uv * 1.44) < .00008)) return keep;
        if ((Model == 7 || Model == 17) && Slot == 1 && all(abs(shift - float2(1.57, -5.99)) < .4)
            && Rest.z < 112) return layer;''']
    for model, slots in charts.items():
        lines.append(f'    [branch] if (Model == {int(model)}) {{')
        for slot, groups in slots.items():
            lines.append(f'        if (Slot == {SLOTS.index(slot)}) {{')
            for role, coords in groups.items():
                # LOD1 moves six of 17's work-apron triangles across a fold in UV1.
                tol = 'float2(.14, .27)' if (model, slot, role) == ('17', 'Hemp', 'layer') else '.001'
                match = ' ||\n                '.join(f'all(abs(shift - float2({u}, {v})) < {tol})' for u, v in coords)
                weights = "coat" if role == "main" else role
                if (model, slot, role) == ('11', 'Quilt', 'layer'):
                    # Six panels overlap the bodice at 105-108 cm. Carry its
                    # dye past the cord, then ease into the hem dye in bind space.
                    weights = "lerp(layer, coat, smoothstep(62, 97, Rest.z))"
                lines.append(f'            if ({match}) return {weights};')
            if model == '2' and slot == 'Hemp':
                lines.append('            return keep;')  # backing to the reed cape
            lines.append('        }')
        lines.append('        return Slot == 8 ? keep : coat;\n    }')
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
    inputs = dict(Main=g.uv(0), Detail=g.uv(1), Rest=g.node_wire('PreSkinnedPosition'), Model=channel(g, 25), Slot=slot)
    pattern = g.code('Which garment', 3, panel_code(json.loads(CHARTS.read_text(encoding='utf8'))), **inputs)
    remove = g.code('Optional load', 1, resident_loads.code(), Carry=channel(g, 24), **inputs)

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
    // The watchman's lower threads belong to the undercoat. Only the two
    // mantle knot tails above them take trim.
    if (Model == 24) return z >= 80 && Rest.y - Rest.x > 4.4 ? trim : layer;
    return keep;'''


def card(g, wire, dye):
    rest = g.node_wire('PreSkinnedPosition')
    pattern = g.code('Loose threads of the coat, layer or knot', 3, FRAY, Rest=rest, Model=channel(g, 25))
    return woven(g, wire, dye, pattern, rest)


def roots(g, colour, raw, source, orm, rest, detail_msk, detail_orm, detail_d, hemp):
    finish = g.code('Hair beneath the cards', 4, resident_hair.beds(), C=colour, Raw=raw, Source=source, Orm=orm,
                    Rest=rest, Mode=channel(g, 21), Model=channel(g, 25), DetailMSK=detail_msk, DetailORM=detail_orm,
                    DetailD=detail_d, Hemp=hemp)
    return g.code('Matched roots', 3, 'return S.rgb;', S=finish), g.code('Scalp coverage', 1, 'return S.a;', S=finish)
