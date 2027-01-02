"""Closed lids, the same for everybody who names LIDS in rNN.py.

On a closed eye the dark rim and crease of the open one stay behind as an almond in the middle of the lid. As the lid shuts,
give it one skin colour and an even curve, and one dark line where the lashes of both lids meet. Nothing changes on an open eye.
"""

SHAPE = '''
// Closed lids. x across, h above the edge of the upper lid, l below that of the lower one, on the open eye in bind cm.
float lid = 0, lash = 0; float3 round = float3(0, 1, 0);
[branch] if (Shut > .01) {
    static const float3 eye[2] = {@eye@};
    static const float4 upper[2] = {@upper@}, lower[2] = {@lower@};
    static const float2 ends[2] = {@ends@};
    static const float drop[2] = {@drop@};      // cm that the edge comes down
    int k = Rest.x > .5 * (eye[0].x + eye[1].x) ? 0 : 1;
    float3 p = Rest - eye[k];
    float x = clamp(p.x, ends[k].x, ends[k].y), past = abs(p.x - x);
    float h = p.z - dot(upper[k], float4(x * x * x, x * x, x, 1)), l = dot(lower[k], float4(x * x * x, x * x, x, 1)) - p.z;
    float closed = smoothstep(.35, .95, Shut) * smoothstep(-.4, .1, p.y);
    float taper = 1 - smoothstep(0, .28, past);
    lid = closed * (1 - smoothstep(.1, .5, past)) * (1 - smoothstep(.6, 1, h / (1 - .16 * min(p.x * p.x, 2.6)))) * (1 - smoothstep(0, .12, l));
    float corner = abs(2 * x - ends[k].x - ends[k].y) / (ends[k].y - ends[k].x), wide = 1 - .7 * corner * corner * corner;
    lash = closed * taper * (1 - smoothstep(.09 * wide, .25 * wide, h)) * (1 - smoothstep(.02, .1, l));
    round = normalize(float3(p.x, 1.9, .5 * (p.z - drop[k] * (1 - smoothstep(.15, 1, h)))));
}
'''

PAINT = '{' + SHAPE + '''
c = lerp(c, @skin@, .8 * lid);
c = lerp(c, float3(.016, .011, .009), .93 * lash);
r = lerp(r, .62, max(lid, lash));
}'''

BEND = '{' + SHAPE + '''
n = normalize(lerp(n, Side * dot(@side@, round) + Ahead * dot(@ahead@, round) + Up * dot(@up@, round), .85 * lid));
}'''


def filled(text, numbers):
    """The code with one person's numbers in place of the names between @ signs."""
    for name, value in numbers.items():
        text = text.replace(f'@{name}@', value)
    return text


def shut(steps, numbers):
    """A slot's repairs with the closed lids laid over them."""
    return {**steps, 'paint': steps.get('paint', '') + filled(PAINT, numbers), 'bend': steps.get('bend', '') + filled(BEND, numbers)}
