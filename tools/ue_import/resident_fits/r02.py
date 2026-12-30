"""02 Lighter pilot."""
SHELL = '''
    // The painted hair under the locks at the temples is grey and flat. As dark and dull as the shade between the locks.
    float shell = smoothstep(.55, .9, Msk.b) * smoothstep(143, 146, Rest.z) * (1 - smoothstep(.02, .045, c.r - c.b));
    c = lerp(c, c * .3, shell);
    r = lerp(r, .85, shell);'''
STRAP = '''
    // The painted chin strap spills over the cheek and the jaw as an olive smear. Skin in front of it, one even band of cloth along it, bind cm (y, z).
    static const float2 left1[7] = {float2(.45, 151.6), float2(.85, 149.9), float2(1.45, 148.2), float2(2.25, 146.6), float2(3.0, 145.2), float2(3.6, 144.1), float2(4.0, 142.9)};
    static const float2 right1[7] = {float2(.7, 150.6), float2(1.25, 149.4), float2(2.1, 148.3), float2(3.0, 146.8), float2(3.45, 145.4), float2(3.75, 144.2), float2(3.95, 142.9)};
    float strap = 9, ahead = 0;
    if (abs(Rest.x) > 2.5 && Rest.z > 142.5 && Rest.z < 153 && Rest.y > -1 && Rest.y < 7) for (int b = 0; b < 6; ++b) {
        float2 p0 = Rest.x > 0 ? left1[b] : right1[b], e = (Rest.x > 0 ? left1[b + 1] : right1[b + 1]) - p0, q = Rest.yz - p0;
        float away = length(q - e * saturate(dot(q, e) / dot(e, e)));
        if (away < strap) { strap = away; ahead = q.x * -e.y + q.y * e.x; }
    }
    float olive = max(1 - smoothstep(.46, .60, 1 - c.g / max(c.r, .002)), 1 - smoothstep(.04, .09, c.r));
    float spill = smoothstep(.42, .55, strap) * (1 - smoothstep(2.0, 2.6, strap)) * step(0, ahead) * olive * (1 - smoothstep(150.9, 151.6, Rest.z));
    float band = (1 - smoothstep(.40, .50, strap)) * (1 - smoothstep(150.4, 151.4, Rest.z)) * smoothstep(142.6, 143.4, Rest.z);
    float pocket = 1 - smoothstep(.35, .65, distance(Rest, float3(7.3, 1.3, 149.6)));      // skin in the fold behind the left lobe, not strap
    band *= 1 - pocket; spill = max(spill, pocket);
'''
HOLE = '''
    // Bare scalp shows through a ragged hole in the front lock. Hair-dark behind it.
    float hole = 1 - smoothstep(.9, 1.9, distance(Rest, float3(-7.3, 6.2, 154)));
    c = lerp(c, float3(.010, .009, .008), hole); r = lerp(r, .85, hole);'''
MATTE = dict(HandGloss=1.18, HandLeast=.62, HandShine=.48, SkinLeast=.56, SkinShine=.6)      # arms and hands shone like wax in the sun
OWN = {'Pilot': dict(ShellMatch=1., **MATTE), 'Pilot_Face': {k: v for k, v in MATTE.items() if k.startswith('Skin')}}
FIT = {
    'Pilot': dict(mask=STRAP.replace('c.g / max(c.r, .002)', 'D.g / max(D.r, .002)').replace('.09, c.r)', '.09, D.r)') + ' m = lerp(m, float3(1, 0, 0), spill); m = lerp(m, 0, band);',
                  paint=SHELL + STRAP + '''
    c = lerp(c, float3(.33, .150, .100), spill);
    c = lerp(c, float3(.040, .038, .030) * (1 - .5 * smoothstep(.2, .45, strap)), band); r = lerp(r, .85, band);''' + HOLE),
    'Pilot_Face': dict(paint=SHELL + HOLE),
    'Hemp': dict(
        paint='''
    // The damp patch on the right front of the skirt and a fold beside it add up to dark holes in the sun. Ease the patch.
    float skirt = smoothstep(62, 66, Rest.z) * (1 - smoothstep(98, 101, Rest.z));
    float damp = skirt * (1 - smoothstep(-7.5, -3.6, Rest.x)) * smoothstep(-17, -14, Rest.x) * smoothstep(68, 73, Rest.z) * (1 - smoothstep(83, 88, Rest.z)) * smoothstep(0, 5, Rest.y);
    c *= 1 + .42 * damp;
    // The woven back of the straw cape shows through gaps at the shoulders as dark flat pieces. Give it the straw's own shade and lie.
    float back = smoothstep(2., 2.4, c.g / max(c.b, .001)) * smoothstep(112, 116, Rest.z) * smoothstep(9, 11, length(Rest.xy + float2(0, 1)));      // not the shirt collar
    float turn1 = atan2(Rest.x, Rest.y) * 34 + .15 * Rest.z, cell = floor(turn1), f1 = frac(turn1);
    float straws = lerp(frac(sin(cell * 12.9898) * 43758.5453), frac(sin((cell + 1) * 12.9898) * 43758.5453), f1 * f1 * (3 - 2 * f1));
    c = lerp(c, c * float3(4.7, 5.1, 6.1) * lerp(.22, 1.2, smoothstep(.2, .8, straws)), back);
    r = lerp(r, .95, back);''',
        bend='''
    // The same skirt: folds that lean past about 20 degrees come back towards the cloth. The weave stays.
    float skirt = smoothstep(62, 66, Rest.z) * (1 - smoothstep(98, 101, Rest.z));
    float2 slope = n.xy / max(n.z, .2);
    float steep = length(slope);
    slope *= lerp(1, (.3 + .25 * saturate(steep - .3)) / max(steep, .3), skirt * step(.3, steep));
    n = normalize(float3(slope, 1));'''),
    # The whipping round the end of the coil hung 2 cm below the rope with daylight in between.
    'Rope': dict(move='''
    float below = (1 - smoothstep(93, 96.5, Rest.z)) * smoothstep(7, 9, Rest.y) * smoothstep(17, 18, Rest.x);
    o = float3(0, 0, 1.4) * below;
    // Sit the whipping tighter on the ropes, so that its corners no longer stand off.
    if (all(abs(Detail - Main - float2(-.344, 0)) < .05)) { float3 q = Rest - float3(20.6, 8.2, 97); q -= dot(q, float3(-.2, .69, -.69)) * float3(-.2, .69, -.69); o -= .16 * q; }''',
        bend='''
    if (all(abs(Detail - Main - float2(-.344, 0)) < .05)) n = normalize(n + Up * .5 * saturate(.2 - Up.z) + Ahead * .25);      // its underside was black'''),
}
# ---- closed lids
# On a closed eye the dark rim and crease of the open one stay behind as an almond in the middle of the lid. As the lid shuts, give
# it one skin colour and an even curve, and one dark line where the lashes of both lids meet. Nothing changes on an open eye.
LIDS = '''
// Closed lids. x across, h above the edge of the upper lid, l below that of the lower one, on the open eye in bind cm.
float lid = 0, lash = 0; float3 round = float3(0, 1, 0);
[branch] if (Shut > .01) {
    static const float3 eye[2] = {float3(4.248, 6.000, 153.940), float3(-2.169, 6.458, 153.872)};
    static const float4 upper[2] = {float4(0.041, -0.205, 0.045, 0.267), float4(0.014, -0.148, -0.109, 0.270)}, lower[2] = {float4(0.073, 0.092, -0.041, -0.349), float4(-0.058, 0.098, -0.009, -0.375)};
    static const float2 ends[2] = {float2(-1.130, 1.290), float2(-1.370, 1.410)};
    static const float drop[2] = {0.51, 0.56};      // cm that the edge comes down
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
c = lerp(c, float3(0.101, 0.038, 0.020), .8 * lid);
c = lerp(c, float3(.016, .011, .009), .93 * lash);
r = lerp(r, .62, max(lid, lash));
}'''
SHUT_BEND = '{' + LIDS + '''
n = normalize(lerp(n, Side * dot(float3(0.990, -0.138, 0.039), round) + Ahead * dot(float3(0.139, 0.990, -0.030), round) + Up * dot(float3(-0.035, 0.035, 0.999), round), .85 * lid));
}'''
_face = dict(FIT.get('Pilot_Face', {}))
FIT['Pilot_Face'] = dict(_face, paint=_face.get('paint', '') + SHUT_PAINT, bend=_face.get('bend', '') + SHUT_BEND)
