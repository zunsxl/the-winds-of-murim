"""The shader side of the everyday movements: which vertices of whom fold away, whose legs are drawn in, what rests on a seat, and
which clothes step back behind others.

Load and tools: a clip shows them as a mesh of their own, so they leave the body.
The rules in aside.json are written and proved by tools/dcc/resident_moves/things_surface.py. The primitive data slot `Aside` holds
the resident's number while the things are off the body, and 0 at all other times. At 0 the surface returns what it did before.

The legs: under a long closed skirt trousers go in towards the middle of the leg while a move plays, or they come through it in a
crouch. It is the rule of tools/dcc/resident_moves/slim.py, with the numbers of legs.json, which things_surface.py writes and proves.
Bare skin needs none, because it ends below the hem on all eight.

The seat: no joint moves the back of a coat, so while somebody sits or lies, every vertex under the top and over its footprint is
raised onto it. It is the rule of tools/dcc/resident_moves/settle.py, except that the depth below the top is squeezed into the last
millimetre above it. One plane for all would let coat, skirt and skin flicker through each other on a bed.

The steps: every point goes back along the line of sight by the level that tools/dcc/resident_moves/under.py gives it. That never
moves it on the screen and only changes what stands in front of what, so an apron stays before its coat. The levels lie in a texture
that steps.py writes, a perfect hash by resident and place in the bind pose. Whoever has no number, such as a bowl in the hand,
takes one step towards the camera like the hands. Where shadows are drawn, a point goes back as far as the deepest clothes near it, or a
patch would throw its shadow beside itself on a coat that stands behind it. The step ends before the seat, the bed or the ground of the
seat's slots, or the furniture would come through a skirt that lies on it.
"""
import json
from pathlib import Path

RULES = Path(__file__).with_name('aside.json')
LEGS = Path(__file__).with_name('legs.json')
NEAR = .001             # the same as in things_surface.py


def rules():
    return {int(i): row for i, row in json.loads(RULES.read_text(encoding='utf8'))['residents'].items()}


def numbers(values):
    return ', '.join(f'{v:g}' for v in values)


def person(i, rule):
    """One resident's case. `gone` is set for a vertex of a thing."""
    lines = [f'if (who == {i}) {{      // {rule["key"]}']
    if rule['charts']:
        listed = ', '.join(f'float2({numbers(c)})' for c in rule['charts'])
        lines += [f'    static const float2 ropes[{len(rule["charts"])}] = {{{listed}}};',
                  f'    [loop] for (int k = 0; k < {len(rule["charts"])}; ++k) gone = gone || all(abs(chart - ropes[k]) < {NEAR});']
    for box in rule['boxes']:
        stays = ' || '.join(f'(all(abs(chart - float2({numbers(c["chart"])})) < {NEAR}) && all(abs(Rest - float3({numbers(c["at"])})) < float3({numbers(c["half"])})))'
                            for c in box['stay'])
        lines.append(f'    if (all(abs(Rest - float3({numbers(box["at"])})) < float3({numbers(box["half"])}))) gone = gone || !({stays or "false"});      // {box["what"]}')
    for cloth in rule.get('tuck', ()):          # cloth that the thing used to cover, in cm along the axes of the standing mesh
        lines += [f'    if (all(abs(chart - float2({numbers(cloth["chart"])})) < {NEAR})) {{',
                  f'        float3 edge = saturate((float3({numbers(cloth["half"])}) - abs(Rest - float3({numbers(cloth["at"])}))) / {cloth["soft"]:g});',
                  f'        tuck = float3({numbers(cloth["by"])}) * min(edge.x, min(edge.y, edge.z));', '    }']
    return '\n        '.join([*lines, '}'])


def code(found=None):
    """The body of the node. `Shift` is what the surface moves anyway, `Away` leads to one point inside the body. The fourth number tells that a vertex is gone."""
    cases = '\n        else '.join('[branch] ' + person(i, rule) for i, rule in sorted((found or rules()).items()))
    return f'''
        int who = (int)round(Aside);
        [branch] if (who == 0) return float4(Shift, 0);
        float2 chart = Detail - Main;
        bool gone = false;
        float3 tuck = 0;
        {cases}
        return gone ? float4(Away, 1) : float4(Shift + TransformLocalVectorToWorld(Parameters, tuck), 0);'''


def legs_code():
    """The body of the node. `Strength` is 0 in the stance and 1 in a move, `Person` the resident's number. Both legs have a chart
    of their own, the same on several people. Distances in cm of the bind pose."""
    data = json.loads(LEGS.read_text(encoding='utf8'))
    cases = []
    for i, leg in data['residents'].items():
        point = lambda name: f'left ? float3({numbers(leg[name][0])}) : float3({numbers(leg[name][1])})'
        worn = ' || '.join(f'all(abs(chart - float2({numbers(c)})) < {NEAR})' for c in leg['charts'])
        cases.append(f'''[branch] if (who == {i}) {{      // {leg["key"]}
            legs = {worn};
            hem = {leg["hem"]:g}; hip = {point("hip")}; knee = {point("knee")}; ankle = {point("ankle")};
        }}''')
    return f'''
        [branch] if (Strength <= 0) return Shift;
        int who = (int)round(Person);
        float2 chart = Detail - Main;
        bool legs = false, left = Rest.x > 0;
        float hem = 0;
        float3 hip = 0, knee = 0, ankle = 0;
        {"""
        else """.join(cases)}
        [branch] if (!legs) return Shift;
        float2 middle = Rest.z > knee.z ? lerp(knee.xy, hip.xy, clamp((Rest.z - knee.z) / (hip.z - knee.z), 0, 1.2))
                                        : lerp(ankle.xy, knee.xy, saturate((Rest.z - ankle.z) / (knee.z - ankle.z)));
        float fade = saturate((Rest.z - hem - 2) / 8) * saturate((hip.z - 8 - Rest.z) / 15);
        float deep = {data["share"]:g} * saturate(Strength) * fade * max(0, dot(Rest.xy - middle, Out.xy));
        return Shift - normalize(Normal) * deep;'''


NARROW = 6.             # cm. The smaller, the better the order holds close to a seat, and the closer everything crowds onto it
GAP, LEAST, SOFT = .1, .02, 6.          # cm above the top for what just touches it and for what hung deepest, and the depth that tells them apart

SEAT = f'''
        [branch] if (SeatTop == 0 || Gone > .5) return Shift;
        float3 p = World + Shift;
        float deep = SeatTop + {GAP} - p.z;
        float s, c;
        sincos(radians(SeatYaw), s, c);
        float2 d = p.xy - float2(SeatX, SeatY);
        if (deep <= 0 || abs(c * d.x + s * d.y) > SeatHalfX || abs(c * d.y - s * d.x) > SeatHalfY) return Shift;
        return Shift + float3(0, 0, deep - {GAP - LEAST:g} * (1 - exp(-deep / {SOFT:g})));'''

HASH = '''
        // steps.py has the same in NumPy. Keep both alike.
        #define STIR(h) h ^= h >> 15; h *= 0x2c1b3c6du; h ^= h >> 12; h *= 0x297a2d39u; h ^= h >> 15;
        #define TEXEL(i) uint3(round(255 * Steps.Load(int3((i) & 2047, (i) >> 11, 0)).rgb))
        #define WHOLE(i) dot(TEXEL(i), uint3(1, 256, 65536))'''

STEPS = f'''
        [branch] if (Strength <= 0 || Gone > .5) return Shift;{HASH}
        uint who = (uint)round(Person);
        float level = -1, gap = 3;
        [branch] if (who > 0)
        {{
            uint3 place = uint3(int3(floor(Rest * 200 + .5)) + 32768);
            uint at = WHOLE(3 * who), buckets = WHOLE(3 * who + 1), size = WHOLE(3 * who + 2);
            uint first = (place.x | place.y << 16) * 0x9e3779b1u;
            STIR(first)
            uint second = first + place.z * 0x85ebca77u + 0x165667b1u;
            first ^= place.z;
            STIR(first)
            STIR(second)
            uint cell = second + dot(TEXEL(at + first % buckets).rg, uint2(1, 256)) * 0x9e3779b9u;
            STIR(cell)
            cell %= size;
            uint entry = WHOLE(at + buckets + cell / 2) >> (12 * (cell & 1));
            level = (entry & 127) / 16. - 1;
            gap = (entry >> 7 & 31) / 4.;
        }}
        float3 sight = Sight + Shift;
        float step = saturate(Strength) * WHOLE(0) / 10000.;
        #if SHADOW_DEPTH_SHADER
            level += gap;       // All lights share one pass and no vertex knows which it is drawn for, so this must hold for any
        #endif
        #undef STIR
        #undef TEXEL
        #undef WHOLE
        sight = normalize(sight);
        float go = step * level;
        // Never into the seat, the bed or the ground that the slots describe: where the line of sight enters that box, only part of the way.
        [branch] if (SeatTop != 0 && go > 0)
        {{
            float3 p = World + Shift;
            float s, c;
            sincos(radians(SeatYaw), s, c);
            float2 d = p.xy - float2(SeatX, SeatY);
            float3 at = float3(c * d.x + s * d.y, c * d.y - s * d.x, p.z - SeatTop);
            float3 way = float3(c * sight.x + s * sight.y, c * sight.y - s * sight.x, sight.z);
            way = way + (abs(way) < 1e-5) * 1e-5;
            float2 one = (-float2(SeatHalfX, SeatHalfY) - at.xy) / way.xy, two = (float2(SeatHalfX, SeatHalfY) - at.xy) / way.xy;
            float top = -at.z / way.z;
            float enter = max(max(min(one.x, two.x), min(one.y, two.y)), at.z > 0 ? (way.z < 0 ? top : 1e6) : -1e6);
            float leave = min(min(max(one.x, two.x), max(one.y, two.y)), at.z <= 0 && way.z > 0 ? top : 1e6);
            if (enter < leave && leave > 0) go = min(go, max(enter, 0) * (1 - exp(-go / {NARROW:g})));
        }}
        return Shift + sight * go;'''
