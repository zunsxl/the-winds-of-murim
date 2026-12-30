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
PARENTS = ('Body', 'Tile', 'Lock')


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
    float value = dot(Old, float3(.2126, .7152, .0722));
    float contrast = clamp(pow(max(value, .00001) / Reference, .65), .07, 2.2);
    float3 dyed = lerp(Old, thread * contrast, .91);
    // A dry lane dusts the shins. The sun strikes the shoulders. Cloth at the
    // crook of the elbow and at the waist rubs against a sling or belt.
    float ripple = sin(Rest.x * .47 + Rest.z * .35) * sin(Rest.z * .82 - Rest.y * .6);
    float fade = 0;
    if (Wear == 1)
        fade = .30 * (1 - smoothstep(17, 68, Rest.z + 5 * ripple));
    else if (Wear == 2)
        fade = .29 * smoothstep(87, 151, Rest.z + 6 * ripple);
    else if (Wear == 3) {
        float waist = 1 - smoothstep(3, 11, abs(Rest.z - 97 + 2 * ripple));
        float arm = 1 - smoothstep(4, 15, abs(abs(Rest.x) - 47 + ripple));
        fade = .32 * max(waist, arm);
    }
    float3 pale = dot(dyed, float3(.3, .6, .1)) * float3(1.16, 1.10, .98) + .055;
    dyed = lerp(dyed, Wear == 1 ? float3(.135, .099, .064) : pale, fade * (.91 + .09 * ripple));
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


def tile(g, wire, dye):
    """Mask only complete optional pieces in the skinned mesh, in both camera and shadow passes."""
    slot = g.scalar('ClothSlot', 0.)
    inputs = dict(Main=g.uv(0), Detail=g.uv(1), Rest=g.node_wire('PreSkinnedPosition'), Model=channel(g, 16), Slot=slot)
    pattern = g.code('Which garment', 3, panel_code(json.loads(CHARTS.read_text(encoding='utf8'))), **inputs)
    remove = g.code('Optional load', 1, resident_loads.code(), Carry=channel(g, 15), **inputs)

    def interpolated(value):
        node = g.node('VertexInterpolator')
        g.feed(value, node, '')
        return wire(node)

    g.out(g.code('Omit the whole item', 1, 'return 1 - Removed;', Removed=interpolated(remove)), 'OPACITY_MASK')
    return g.code('Dye the woven panels', 3, '''
        if (Model < .5 || dot(Weights, 1) <= 0) return Old;
        float Reference = .045;
        ''' + DYE, Old=dye, Weights=interpolated(pattern), Rest=interpolated(inputs['Rest']), **palette(g))


def locks(g, dye, share, ashen):
    """Retain the strand IDs, variation between locks and the moving highlight."""
    mode = channel(g, 12)
    colour = g.code('Black, chestnut and greying locks', 3, '''
        if (Mode < .5) return Dye;
        float tone = dot(Dye, float3(.21, .72, .07));
        float light = clamp(sqrt(max(tone, 0) / .046), .55, 1.65);
        float3 warm = float3(.105, .046, .027);
        float3 ink = float3(.023, .019, .018);
        return light * (Mode == 2 ? warm : ink);''', Mode=mode, Dye=dye)
    grey = g.code('Silver strands within each lock', 1, '''
        if (Mode < .5) return Share;
        return Mode == 3 ? min(.84, .24 + .64 * Share) : Share * .13;''', Mode=mode, Share=share)
    ash = g.code('Keep warmth in chestnut', 1, 'return Mode == 2 ? Ash * .25 : Ash;', Mode=mode, Ash=ashen)
    return colour, grey, ash
