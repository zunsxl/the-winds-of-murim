# 07 Skein dyer
# Hemp: the inner collar of the upper flap ended 4 mm short of the lower lapel, and the hollow behind it showed as a black
# notch below the V. Its end is drawn on under the lapel's edge.
# Dyer: the painted border between throat and inner collar was wavy and toothed. It is drawn again as two smooth edges,
# and steep creases in the normal map beside it are held to a gentle slope.
EDGE = """
    float u = Rest.z - 133;
    float s = max(Rest.x - 2.4 - .5 * u, -1.15 - .32 * u - .25 * max(0, u - .6) - Rest.x);
    float zone = smoothstep(127, 128, Rest.z) * (1 - smoothstep(136, 137, Rest.z)) * step(2, Rest.y) * (1 - smoothstep(.8, 1.1, s));
    float cloth = zone * smoothstep(-.03, .03, s) * (1 - smoothstep(.85, .97, W.x) * smoothstep(.1, .25, s));
"""
# Dyer: the edge of the dye across the back of the hand is a little uneven instead of a straight border. The dyed part stays as it is.
# Silk: the torn tips of the loose yarn close.
WASH = """
    float arm = abs(Rest.x);
    float blot = .5 + .5 * sin(Rest.x * 1.9 + 2 * sin(Rest.y * 1.3)) * sin(Rest.y * 2.3 + 1.7 * sin(Rest.x * .9 + Rest.z));
    float edge = smoothstep(56.5, 59, arm) * (1 - smoothstep(61, 63.5, arm)) * smoothstep(90, 95, Rest.z);
    float light = dot(c, float3(.2126, .7152, .0722)) / .09;
    c = lerp(c, lerp(float3(.141, .089, .084), float3(.08, .084, .1), blot) * light, .4 * edge * Msk.r);
"""
TURN = "o = float3(dot(d, float3(-.093, .98, .177)), dot(d, float3(-.985, -.116, .126)), dot(d, float3(.144, -.162, .976)));"
YARN = """
    // The far end lies near y = 52 in the bind pose, the near one near y = -1.
    float3 from = Rest.y > 25 ? float3(-67, 51.4, 127.7) : float3(-62.15, -1.13, 118.06);
    float3 way = Rest.y > 25 ? float3(-.284, .355, -.891) : float3(-.192, -.071, -.979);
    float3 d = Rest - from; float t = dot(d, way);
    d = (t * way - d) * .65 * smoothstep(1.2, 3.4, t) * step(Rest.x, -56) * (Rest.y > 41 || Rest.y < 7);
""" + TURN
FIT = {
    'Silk': dict(move=YARN),
    'Hemp': dict(move="""
    if (all(abs(Detail - Main - float2(2.7857, -1.3499)) < .01)) {
        float end = (1 - smoothstep(-1.2, 1.5, Rest.x)) * smoothstep(-4, -2.5, Rest.x) * smoothstep(123, 124, Rest.z)
                  * (1 - smoothstep(126.4, 127.6, Rest.z)) * smoothstep(10, 11.5, Rest.y);
        o = float3(-.72, .25, -.3) * end;
    }"""),
    'Dyer': dict(mask=EDGE.replace(' * (1 - smoothstep(.85, .97, W.x) * smoothstep(.1, .25, s))', '') + 'm.r *= 1 - cloth;',
        paint=EDGE + 'c = lerp(c, float3(.0168, .0212, .0296), cloth); r = lerp(r, .85, cloth);' + WASH,
        bend="""
    float near = (1 - smoothstep(6.5, 8, abs(Rest.x))) * smoothstep(1, 2, Rest.y + .3 * (Rest.z - 133)) * smoothstep(120, 122, Rest.z) * (1 - smoothstep(140, 142, Rest.z));
    float2 slope = n.xy / max(n.z, .2);
    n = normalize(float3(slope / lerp(1, max(1, length(slope) / .28), near), 1));"""),
}
# ---- closed lids
# On a closed eye the dark rim and crease of the open one stay behind as an almond in the middle of the lid. As the lid shuts, give
# it one skin colour and an even curve, and one dark line where the lashes of both lids meet. Nothing changes on an open eye.
LIDS = '''
// Closed lids. x across, h above the edge of the upper lid, l below that of the lower one, on the open eye in bind cm.
float lid = 0, lash = 0; float3 round = float3(0, 1, 0);
[branch] if (Shut > .01) {
    static const float3 eye[2] = {float3(5.687, 7.330, 150.757), float3(-1.690, 8.424, 150.731)};
    static const float4 upper[2] = {float4(0.019, -0.227, 0.125, 0.331), float4(-0.055, -0.227, -0.048, 0.342)}, lower[2] = {float4(0.068, 0.123, 0.000, -0.436), float4(-0.054, 0.131, -0.011, -0.449)};
    static const float2 ends[2] = {float2(-1.250, 1.410), float2(-1.370, 1.290)};
    static const float drop[2] = {0.69, 0.72};      // cm that the edge comes down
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
SHUT_PAINT = '{' + LIDS + '''
c = lerp(c, float3(0.200, 0.087, 0.052), .8 * lid);
c = lerp(c, float3(.016, .011, .009), .93 * lash);
r = lerp(r, .62, max(lid, lash));
}'''
SHUT_BEND = '{' + LIDS + '''
n = normalize(lerp(n, Side * dot(float3(0.999, 0.038, -0.031), round) + Ahead * dot(float3(-0.035, 0.994, 0.106), round) + Up * dot(float3(0.035, -0.104, 0.994), round), .85 * lid));
}'''
_face = dict(FIT.get('Dyer_Face', {}))
FIT['Dyer_Face'] = dict(_face, paint=_face.get('paint', '') + SHUT_PAINT, bend=_face.get('bend', '') + SHUT_BEND)
