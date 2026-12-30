"""The shader side of the everyday movements: which vertices of whom fold away, and what rests on a seat.

Load and tools: a clip shows them as a mesh of their own, so they leave the body.
The rules in aside.json are written and proved by tools/dcc/resident_moves/things_surface.py. The primitive data slot `Aside` holds
the resident's number while the things are off the body, and 0 at all other times. At 0 the surface returns what it did before.

The seat: no joint moves the back of a coat, so while somebody sits or lies, every vertex under the top and over its footprint is
raised onto it. It is the rule of tools/dcc/resident_moves/settle.py, except that the depth below the top is squeezed into the last
millimetre above it. One plane for all would let coat, skirt and skin flicker through each other on a bed.
"""
import json
from pathlib import Path

RULES = Path(__file__).with_name('aside.json')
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
