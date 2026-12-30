# The reduced meshes draw the mending threads flat on the patch (darn in materials.py). On the border towards the middle of the
# body the raised threads of the near mesh carry a shadow, and without it that border's contrast falls from 4.7 to 3.0 grey
# levels at 8 m. Lay a soft shadow, 1.8 mm to either side, along those seven threads. The other three borders already match.
FIT = {'Linen': dict(paint='''
[branch] if (Level >= .5 && all(abs(Detail - Main - float2(1.5385, -5.8003)) < .02)) {
    static const float4 thread[7] = {
        float4(0.553, 0.975, 0.612, 0.988), float4(0.549, 0.876, 0.612, 0.862), float4(0.552, 0.761, 0.612, 0.766),
        float4(0.553, 0.68, 0.612, 0.661), float4(0.556, 0.558, 0.612, 0.565), float4(0.553, 0.443, 0.612, 0.444),
        float4(0.551, 0.337, 0.612, 0.327)};
    float2 dx = ddx(Main), dy = ddy(Main);
    float cover = 0;
    [loop] for (int k = 0; k < 7; ++k) {
        float2 along = thread[k].zw - thread[k].xy, u = normalize(along), v = float2(-u.y, u.x), p = Main - .5 * (thread[k].xy + thread[k].zw);
        float2 q = abs(float2(dot(p, u), dot(p, v))), size = float2(.5 * length(along), .018);
        float2 a = float2(dot(dx, u), dot(dx, v)), b = float2(dot(dy, u), dot(dy, v)), pixel = max(.008, sqrt(a * a + b * b));
        float2 hit = saturate(.5 + (size - q) / pixel) - saturate(.5 - (size + q) / pixel);
        cover += hit.x * hit.y;
    }
    c *= 1 - .5 * saturate(cover);
}
''')}
# The skin on the person's right, from the cheek to the ear, is painted grey (green to red .64 to .76, .45 to .5 on the left).
# Give that paint the hue of the other side at the same luminance. Both charts, clear of the ear stud and the hair.
JAW = '''
float side = smoothstep(3, 4.6, -Rest.x) * smoothstep(1, 2, Rest.y) * smoothstep(150.5, 152.5, Rest.z) * (1 - smoothstep(161.5, 164, Rest.z))
           * smoothstep(.15, .5, Msk.r) * (1 - saturate(2 * Msk.b)) * smoothstep(.05, .1, c.r);
float3 warm = float3(1, .47, .30), luma = float3(.2126, .7152, .0722);
c = lerp(c, warm * dot(c, luma) / dot(warm, luma), .85 * side * smoothstep(.48, .6, c.g / max(c.r, .001)));
// A smoky hollow before the left ear, a quarter darker than the cheek round it.
float2 hollow = (Rest.yz - float2(6.8, 159)) / float2(1.9, 1.4);
c *= 1 + .32 * exp(-dot(hollow, hollow)) * smoothstep(4, 5, Rest.x) * saturate(Msk.r * 2);
'''
FIT['Instructor'] = FIT['Instructor_Face'] = dict(paint=JAW)
# The red strips round both forearm wraps are painted with torn edges. Lay each again as an even ring that leans as the painted
# one does, in the same two dyes. Folds and threads stay, since only red and dark wrap are exchanged.
BANDS = '''
float arm = abs(Rest.x);
[branch] if (arm > 45.5 && arm < 61 && Rest.z > 120) {
    bool left = Rest.x > 0;
    float2 q = left ? float2(Rest.y + 3.54 - .0115 * arm, Rest.z - 134.92 + .0076 * arm) : float2(Rest.y + 5.88 - .0513 * arm, Rest.z - 135.09 + .0092 * arm);
    q = normalize(q);
    float3 ring = left ? float3(abs(arm - 48.44 - .33 * q.y + .49 * q.x) - 1.2, abs(arm - 52.44 + .47 * q.x) - .85, abs(arm - 57.58 - .14 * q.y + .27 * q.x) - .8)
                       : float3(abs(arm - 48.5 - .24 * q.y) - 1.6, abs(arm - 54.79 - .18 * q.y + .26 * q.x) - .62, 9);
    float red = 1 - smoothstep(-.06, .06, min(ring.x, min(ring.y, ring.z)));
    float was = smoothstep(1.35, 2., c.r / max(c.g, .001)), wrap = 1 - smoothstep(.045, .075, c.g);
    float tone = clamp(lerp(c.b / .030, c.r / .078, was), .6, 1.35);
    c = lerp(c, lerp(float3(.025, .028, .030), float3(.078, .021, .025), red) * tone, wrap * smoothstep(45.5, 46.3, arm) * (1 - smoothstep(60, 61, arm)));
}
'''
FIT['Instructor'] = dict(paint=JAW + BANDS)
# The two tassels hang 2 to 5 cm off the skirt and throw a wide, toothed shadow under the lamp. Hang them 1.2 cm closer.
HANG = '''
float2 own = Detail - Main;
bool skirt = SKIRT;
if (!skirt && Rest.y > 7) {
    float near = smoothstep(-16.5, -15, Rest.x) * (1 - smoothstep(-4.6, -3.6, Rest.x)) * smoothstep(86, 88, Rest.z) * (1 - smoothstep(101, 106, Rest.z)) * smoothstep(7, 8.5, Rest.y);
    o += float3(.55, -.83, 0) * 1.2 * near;
}
'''
FIT['Linen']['move'] = HANG.replace('SKIRT', 'all(abs(own - float2(3.4048, -3.332)) < .02) || all(abs(own - float2(2.2828, -6.3525)) < .02)')
FIT['Hemp'] = dict(move=HANG.replace('SKIRT', 'false'))
# Fewer single pale strands in the dark hair, which showed as broken dashes.
OWN = {'Hair': dict(LockGrey=.8)}
# The blouse's hem over the sash is a ragged zigzag. Lift and lower its lip to one gentle curve: height, change and radius
# of the lip, a row every 2 degrees round the front.
FIT['Instructor']['move'] = '''
float turn = degrees(atan2(Rest.x * .8, Rest.y));
[branch] if (Rest.z > 117 && Rest.z < 126 && Rest.y > 2 && abs(turn) < 60 && abs(Rest.x) < 18) {
    static const float3 hem[63] = {
        float3(120.24, 0.26, 11.27), float3(120.24, 0.09, 11.27), float3(120.55, -0.36, 12.19), float3(120.69, -0.63, 12.12), float3(120.2, -0.24, 10.43), float3(120.2, -0.33, 10.43),
        float3(120.4, -0.61, 10.84), float3(118.61, 1.13, 9.92), float3(118.61, 1.36, 9.92), float3(119.86, 0.09, 11.17), float3(118.91, 1.08, 10.46), float3(118.91, 1.06, 10.46),
        float3(119.63, -0.02, 11.3), float3(119.63, -0.29, 11.3), float3(119.63, -0.17, 11.3), float3(119.95, -0.24, 11.77), float3(120.09, -0.27, 13.87), float3(120.09, -0.28, 13.87),
        float3(120.27, -0.51, 12.26), float3(120.41, -0.68, 13.9), float3(120.19, -0.38, 13.53), float3(119.94, -0.03, 13.7), float3(119.86, 0.07, 13.38), float3(119.86, 0.07, 13.38),
        float3(119.78, 0.17, 13.36), float3(119.78, 0.21, 13.36), float3(119.96, 0.08, 12.58), float3(120.12, -0.07, 14.01), float3(120.12, -0.1, 14.01), float3(119.8, 0.25, 12.87),
        float3(119.8, 0.28, 12.87), float3(120.02, 0.08, 12.52), float3(120.16, -0, 12.79), float3(120.16, -0.03, 12.79), float3(120.17, -0.11, 12.6), float3(120.16, -0.11, 12.67),
        float3(119.99, 0.08, 12.88), float3(119.98, 0.11, 13.07), float3(119.98, 0.12, 13.07), float3(119.98, 0.14, 13.07), float3(120.02, 0.12, 14.66), float3(119.87, 0.23, 14.14),
        float3(119.87, 0.16, 14.14), float3(120.16, -0.13, 14.26), float3(120.16, -0.14, 14.26), float3(120.28, -0.28, 13.22), float3(120.28, -0.37, 13.31), float3(120.32, -0.49, 13.04),
        float3(119.73, 0.19, 12.66), float3(119.35, 0.63, 12.79), float3(119.35, 0.53, 12.79), float3(120.01, -0.23, 12.62), float3(120.08, -0.31, 13.51), float3(119.82, -0.04, 13.25),
        float3(119.82, -0.02, 13.25), float3(119.82, -0.02, 13.25), float3(119.88, -0.06, 12.37), float3(119.88, -0.04, 12.37), float3(120.12, -0.25, 12.61), float3(119.92, -0, 11.06),
        float3(119.92, 0.05, 11.06), float3(119.97, 0.07, 12.04), float3(119.97, 0.16, 12.04)};
    float at = (turn + 62) * .5;
    int k = (int)at;
    float3 e = lerp(hem[k], hem[k + 1], frac(at));
    float up = Rest.z - e.x;
    o.z += e.y * step(-1, up) * (1 - saturate((up - .2) / 3.5)) * saturate((length(float2(Rest.x * .8, Rest.y)) - e.z + .9) * 2) * saturate((60 - abs(turn)) * .25);
}
'''
# ---- closed lids
# On a closed eye the dark rim and crease of the open one stay behind as an almond in the middle of the lid. As the lid shuts, give
# it one skin colour and an even curve, and one dark line where the lashes of both lids meet. Nothing changes on an open eye.
LIDS = '''
// Closed lids. x across, h above the edge of the upper lid, l below that of the lower one, on the open eye in bind cm.
float lid = 0, lash = 0; float3 round = float3(0, 1, 0);
[branch] if (Shut > .01) {
    static const float3 eye[2] = {float3(3.274, 7.786, 163.153), float3(-3.313, 7.782, 163.069)};
    static const float4 upper[2] = {float4(0.013, -0.161, 0.013, 0.298), float4(-0.019, -0.136, -0.021, 0.286)}, lower[2] = {float4(0.041, 0.109, -0.044, -0.404), float4(-0.040, 0.071, 0.056, -0.383)};
    static const float2 ends[2] = {float2(-1.370, 1.410), float2(-1.610, 1.410)};
    static const float drop[2] = {0.59, 0.55};      // cm that the edge comes down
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
c = lerp(c, float3(0.193, 0.072, 0.038), .8 * lid);
c = lerp(c, float3(.016, .011, .009), .93 * lash);
r = lerp(r, .62, max(lid, lash));
}'''
SHUT_BEND = '{' + LIDS + '''
n = normalize(lerp(n, Side * dot(float3(1.000, -0.017, 0.000), round) + Ahead * dot(float3(0.017, 1.000, -0.017), round) + Up * dot(float3(0.000, 0.017, 1.000), round), .85 * lid));
}'''
_face = dict(FIT.get('Instructor_Face', {}))
FIT['Instructor_Face'] = dict(_face, paint=_face.get('paint', '') + SHUT_PAINT, bend=_face.get('bend', '') + SHUT_BEND)
