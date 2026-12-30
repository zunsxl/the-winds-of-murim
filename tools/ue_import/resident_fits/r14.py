# 14 Lantern maker
# FACE  The delivered maps carry painted light: his right cheek is six times darker than his left, with grey stains on it.
#       `lit` is that broad light as a smooth curve over the head (log of luminance). About 60 % of it is taken out and stains
#       return to the hue of the skin. Pores, freckles and wrinkles stay, because the curve knows nothing of them.
FACE = '''
float skin = (1 - saturate(1.5 * Msk.b)) * (1 - smoothstep(.60, .74, c.g / max(c.r, .001)));
float zone = skin * smoothstep(136, 139, Rest.z) * (1 - smoothstep(154.5, 157.5, Rest.z)) * smoothstep(-1.5, 1.5, Rest.y);
[branch] if (zone > 0) {
    float3 p = (Rest - float3(-.3, 5, 149)) / float3(6, 6, 8);
    float lit = -2.708 + p.z * (-0.254 + p.z * (-0.863 + p.z * -0.445))
              + p.y * (0.636 + p.z * (0.582 + p.z * -0.086) + p.y * (0.24 + p.z * 0.104 + p.y * -0.201))
              + p.x * (1.315 + p.z * (0.075 + p.z * 0.517) + p.y * (-0.391 + p.z * -0.577 + p.y * -0.071)
                     + p.x * (0.654 + p.z * -0.044 + p.y * 0.153 + p.x * -0.512));
    const float3 weigh = float3(.2126, .7152, .0722), flesh = float3(.36, .165, .095);
    float stain = max(smoothstep(.45, .54, c.g / max(c.r, .001)), smoothstep(.29, .38, c.b / max(c.r, .001)));
    stain *= max(smoothstep(151, 152, Rest.z), 1 - smoothstep(8, 9, Rest.y));     // not at the soft rim of the beard
    c = lerp(c, flesh * (dot(c, weigh) / dot(flesh, weigh)), .75 * zone * stain);
    c *= lerp(1, exp(clamp(.62 * (log(dot(flesh, weigh)) - lit), -1, 1.3)), zone);
}'''
# HAIR  The beard is painted on the face as flat grey felt with a hard rim. Break it into strands that hang on the chin and
#       sweep out in the moustache, and let the rim end strand by strand on skin.
HAIR = '''
float ax = abs(Rest.x), z = Rest.z, grey = smoothstep(.58, .86, c.g / max(c.r, .001));
[branch] if (Rest.y > 8.5 && ax < 8 && z > 132 && z < 151.6 && grey > 0) {
    float2 lane = z < 145.6 ? float2(Rest.x * 7 + .5 * sin(1.3 * z), Rest.x * 13.7 + 5) : float2((z + .55 * ax) * 6 + (Rest.x > 0 ? 9 : 0), (z + .6 * ax) * 12);
    float2 k = floor(lane), f = lane - k;
    f = f * f * (3 - 2 * f);
    float2 hair = lerp(frac(sin(k * 127.1) * 43758.5), frac(sin((k + 1) * 127.1) * 43758.5), f);
    float strand = .6 * hair.x + .4 * hair.y;
    float cover = smoothstep(.3, .7, grey + (strand - .5) * .9);
    float zone = smoothstep(8.5, 9.5, Rest.y) * (1 - smoothstep(150.8, 151.6, z)) * smoothstep(.02, .25, grey);
    c = lerp(c, lerp(float3(.30, .135, .078), float3(.33, .325, .305) * (.35 + 1.1 * strand), cover), zone);
}'''
# BROW  Under the paint the brows are solid pads 1 to 2 cm thick. Sink them by 5 mm. The hair cards on them cannot follow a
#       move and would float, so they go. The delivered paint already shows the hairs of the brow.
BROW = '''
float ax = abs(Rest.x), zt = Rest.z + .15 * max(0, ax - 4.5);
float pad = smoothstep(155.7, 156.7, zt) * (1 - smoothstep(157.3, 158.4, zt)) * smoothstep(1.2, 2.4, ax) * (1 - smoothstep(5.8, 7.2, ax)) * smoothstep(7, 8.5, Rest.y);
o = float3(.452, .892, -.035) * (-.5 * pad);'''
# WRAP  Below the arm the painted edge of the wrist wrap bulged 1.5 cm onto the skin, which read as a dark smudge.
#       Carry the edge on evenly there. turn runs around the arm in degrees, up is the way from the edge to the sleeve in cm.
WRAP = '''
float2 q = float2(Rest.y + 1, Rest.z - 122.8);
float turn = degrees(atan2(q.x, q.y));
float up = Rest.x + 53.25 - .8 * saturate((-40 - turn) / 80);
float seam = smoothstep(-126, -116, turn) * (1 - smoothstep(-44, -34, turn)) * (1 - smoothstep(4.9, 5.4, length(q)))
           * (1 - smoothstep(-51.15, -50.95, Rest.x)) * smoothstep(-.9, -.7, up) * smoothstep(112, 114, Rest.z);
float fore = smoothstep(-.04, .04, up);
'''
# CHEEK The normals dip under his right cheekbone, where the lamp went out along a hard edge. Tilt them up and ahead a little.
CHEEK = '''
float3 e = (Rest - float3(-6.3, 8.2, 151.2)) / float3(2.4, 3.8, 2.6);
float hollow = 1 - smoothstep(.25, 1, length(e));
n = normalize(n + hollow * (.26 * Up + .16 * Ahead));'''
# LANTERN  s runs along its axis from the middle, r away from it, in bind cm. The paper's outer folds lie on r = 8.93 - .0385 s s.
LANTERN = '''
float3 q = Rest - float3(70.79, 8.905, 93.864);
float s = dot(q, float3(-.01, -.1857, .9826));
float3 away = q - s * float3(-.01, -.1857, .9826);
float r0 = length(away);
'''
FIT = {
    'LanternMaker': dict(paint='{' + FACE + '}{' + HAIR + '}{' + WRAP + '''
c = lerp(c, lerp(float3(.051, .042, .034), float3(.262, .110, .067) * (1 - .3 * (1 - smoothstep(0, .2, up))), fore), seam);
r = lerp(r, lerp(.86, .6, fore), seam);
}''', mask=WRAP + 'm.r = lerp(m.r, fore, seam);',
                         bend='{' + CHEEK + '}{' + WRAP + 'n = normalize(float3(n.xy * (1 - .7 * seam * fore), n.z));}', move=BROW + '''
// Two torn points hung from the lip of the sleeve. Draw them back into it.
o += float3(0, -1.2, 1) * (1 - smoothstep(.6, 3.6, distance(Rest, float3(-51, -8.4, 124.1))));'''),
    'LanternMaker_Face': dict(paint='{' + FACE + '}{' + HAIR + '}', bend=CHEEK, move=BROW),
    'Hair': dict(cut='''
if (Main.x >= 3104. / 4096. && Main.y >= .75 && Rest.z > 155 && Rest.z < 159 && Rest.y > 8.5 && abs(Rest.x) < 7.3) a = 0;'''),
    'Linen': dict(move=LANTERN + '''
// The paper was folded so deep that its sides looked like saw teeth beyond the ribs. The inner folds come out almost level, because
// at 2 m the sun drew hard bars on what was left. Their tone below keeps the folds of the paper.
if (r0 < 9.5 && abs(s) < 5.8) {
    float3 out0 = away / max(r0, .01) * (.95 * max(0, 8.93 - .0385 * s * s - r0));
    o = float3(dot(out0, float3(.2359, -.9553, -.1781)), dot(out0, float3(.9717, .23, .0534)), dot(out0, float3(-.01, -.1857, .9826)));
}
// The rolled cuff stood off the sleeve in two places and showed its dark inside. Lay it on the sleeve there.
if (Rest.x < -30) {
    o += float3(0, .1, 1.5) * (1 - smoothstep(1.5, 6, distance(Rest, float3(-39, -10, 117))));
    o += float3(-.15, 0, -.65) * (1 - smoothstep(.6, 3, distance(Rest, float3(-44.8, 4.7, 125.2))));
}''', bend=LANTERN + '''
if (r0 < 9.5 && abs(s) < 5.8) {
    float3 face = away / max(r0, .01) + float3(-.01, -.1857, .9826) * (.077 * s);
    float3 d = float3(dot(face, float3(.2359, -.9553, -.1781)), dot(face, float3(.9717, .23, .0534)), dot(face, float3(-.01, -.1857, .9826)));
    n = normalize(lerp(n, normalize(Side * d.x + Ahead * d.y + Up * d.z), .92));
}''', paint=LANTERN + '''
if (r0 < 9.5 && abs(s) < 5.8) c *= .93 - .10 * cos(6.2831853 * s / 1.2) * (1 - smoothstep(400, 1200, Depth));'''),
}
# Matt hands, as on the cook and the escort, and calmer strands in the grey hair.
OWN = {'LanternMaker': dict(HandGloss=1.16, HandLeast=.62, HandShine=.45), 'Hair': dict(StrandVary=.06, Soft=.3)}
# ---- closed lids
# On a closed eye the dark rim and crease of the open one stay behind as an almond in the middle of the lid. As the lid shuts, give
# it one skin colour and an even curve, and one dark line where the lashes of both lids meet. Nothing changes on an open eye.
LIDS = '''
// Closed lids. x across, h above the edge of the upper lid, l below that of the lower one, on the open eye in bind cm.
float lid = 0, lash = 0; float3 round = float3(0, 1, 0);
[branch] if (Shut > .01) {
    static const float3 eye[2] = {float3(3.166, 10.689, 154.547), float3(-3.680, 10.630, 154.560)};
    static const float4 upper[2] = {float4(0.032, -0.240, 0.113, 0.323), float4(-0.062, -0.253, -0.057, 0.344)}, lower[2] = {float4(0.084, 0.139, -0.004, -0.431), float4(-0.065, 0.124, 0.035, -0.449)};
    static const float2 ends[2] = {float2(-1.250, 1.290), float2(-1.370, 1.170)};
    static const float drop[2] = {0.64, 0.71};      // cm that the edge comes down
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
c = lerp(c, float3(0.267, 0.090, 0.044), .8 * lid);
c = lerp(c, float3(.016, .011, .009), .93 * lash);
r = lerp(r, .62, max(lid, lash));
}'''
SHUT_BEND = '{' + LIDS + '''
n = normalize(lerp(n, Side * dot(float3(0.889, 0.452, 0.078), round) + Ahead * dot(float3(-0.453, 0.892, -0.001), round) + Up * dot(float3(-0.070, -0.035, 0.997), round), .85 * lid));
}'''
_face = dict(FIT.get('LanternMaker_Face', {}))
FIT['LanternMaker_Face'] = dict(_face, paint=_face.get('paint', '') + SHUT_PAINT, bend=_face.get('bend', '') + SHUT_BEND)
