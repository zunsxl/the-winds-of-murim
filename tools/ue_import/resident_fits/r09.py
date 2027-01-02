"""09 Scales inspector: repairs of single places."""

# The rolled lining of the lifted right cuff is an even ring at rest. Its skin weights jump between hand and forearm from one
# vertex to the next, so the lift of the arm crumples its lip into steps. Give each vertex the evened weight.
LINING = '''
[branch] if (Rest.x < -63 && length(Main - Detail) < .001) {
    // One column of the roll per row: 13 bytes of weight, then U in millionths.
    static const uint4 K[56] = {
    uint4(0x584c5d58, 0x53576563, 0x88644858, 0x73), uint4(0x574c5653, 0x54576462, 0x85764951, 0xe29670),
    uint4(0x594f455d, 0x575a6564, 0x757a2f41, 0x1c4c581), uint4(0x554b5f62, 0x5556615f, 0x8d844c5b, 0x2abfe8a),
    uint4(0x4c433c5e, 0x4d4e5855, 0x77916e38, 0x39aeb8e), uint4(0x5c534e59, 0x5d414a6c, 0x8c77634a, 0x48da08c),
    uint4(0x574f4ca3, 0x3e3e4744, 0x89878148, 0x554c389), uint4(0x318d8b93, 0x34333b38, 0x87728f87, 0x6119386),
    uint4(0xa3cc9c7f, 0xd6d5100d, 0x8399abc7, 0x6dd8582), uint4(0xc6c0a592, 0xcac9cfcd, 0x8094a6bc, 0x7b63880),
    uint4(0xbbb6b98e, 0xbebdc4c2, 0x7d8f9cb2, 0x894bd7c), uint4(0xafaaad81, 0xb2b1b7b5, 0x798690a8, 0x973317a),
    uint4(0xa29ea490, 0xa7a6aca7, 0x7989929c, 0xa50a077), uint4(0x9b98977d, 0x9e9da3a1, 0x79888797, 0xb2e2679),
    uint4(0x8986917c, 0x8b8b908e, 0x7980898b, 0xc0b8978), uint4(0x7c7a8b84, 0x84848381, 0x79837f80, 0xce81b78),
    uint4(0x77748291, 0x84777d7b, 0x75787d82, 0xdc4be74), uint4(0x73717c88, 0x7f807978, 0x757e7b7d, 0xea4cb74),
    uint4(0x78768189, 0x77787d7d, 0x777b7e76, 0xf8bcd76), uint4(0x7d7c7f8f, 0x797c8282, 0x797d8079, 0x107a2178),
    uint4(0x8280868d, 0x7c808686, 0x7b7c7f7d, 0x116dd67b), uint4(0x87868c91, 0x80858b8c, 0x7f7e8282, 0x1264f97f),
    uint4(0x8b899593, 0x81888f90, 0x81818584, 0x135db480), uint4(0x8e8c9775, 0x828a9193, 0x83828786, 0x14569982),
    uint4(0x9290989c, 0x858d9597, 0x85838a88, 0x154f7385), uint4(0x97956461, 0x88919a9d, 0x87848b8b, 0x16476887),
    uint4(0x7e7b826d, 0x8d788184, 0x8a868f90, 0x173b9e8a), uint4(0x86827d7b, 0x927e898c, 0x8d889395, 0x1829b38d),
    uint4(0x96927080, 0x818e999c, 0x8f838484, 0x19113590), uint4(0x9f9b7e79, 0x8996a2a6, 0x92827f8b, 0x19f2a193),
    uint4(0x65606185, 0x6c7a686c, 0x936c646d, 0x1aceb393), uint4(0x6d67676c, 0x8f637175, 0x8b81888f, 0x1ba6548b),
    uint4(0x625c5a6f, 0x4858666a, 0x73765547, 0x1c7a4e74), uint4(0x615a7a67, 0x4656662c, 0x84557644, 0x1d4ac685),
    uint4(0x6d656055, 0x51622f34, 0x6e775f4e, 0x1e16d370), uint4(0x2f4b456b, 0x38493539, 0x6c775969, 0x1edccf6d),
    uint4(0x3f496c6f, 0x6034454a, 0x787b675a, 0x1f9ad577), uint4(0x61766c77, 0x6374686c, 0x783e615a, 0x204eef79),
    uint4(0x71675b80, 0x6d7f5864, 0x81896871, 0x20f81682), uint4(0x636e8f81, 0x89576a6f, 0x7a8c7b7e, 0x2197877c),
    uint4(0x7183758f, 0x93a4797e, 0x7c939386, 0x22307f7d), uint4(0x7e8bab8d, 0xaa73878b, 0x7496819c, 0x22c6c876),
    uint4(0xa89c8c9d, 0x8d9eb1b5, 0x759b8a7e, 0x235d9577), uint4(0xafa2919e, 0x95a5b8bc, 0x7d9d95a0, 0x23f6f07f),
    uint4(0xc2b5a47b, 0xaab98083, 0x769f9997, 0x2493cf78), uint4(0xb3a6be99, 0xc6bebea4, 0x84a5a6b2, 0x2534b678),
    uint4(0xcdbfad94, 0xb7c5d8db, 0x84a694a2, 0x25da2985), uint4(0xb8d0bd96, 0xc9d69597, 0x7d6fb2b3, 0x2684cb7f),
    uint4(0x8ac1af95, 0xbc849698, 0x7c77a0a5, 0x27356a7d), uint4(0x92859690, 0x818c9ea0, 0x9578a2bb, 0x27ecf17c),
    uint4(0x918fab7e, 0x8d98a99e, 0x986f8ebb, 0x28abe395), uint4(0x928c7b99, 0x858e9fa0, 0x8b858bb9, 0x2971bc8d),
    uint4(0x8e818985, 0x6b738484, 0x7b76946a, 0x2a3cdd7c), uint4(0x7164827a, 0x676e7d7d, 0x6b6b917c, 0x2b0af37d),
    uint4(0x6a5e4f75, 0x62687776, 0x8e5f7f49, 0x2bd9cf8e), uint4(0x4f433676, 0x494e5c5f, 0x6a5e4b31, 0x2cbdda7d)};
    static const float V[13] = {0.6167, 0.6938, 0.7363, 0.7466, 0.7655, 0.7778, 0.7886, 0.8003, 0.8240, 0.8714, 0.9228, 0.9785, 1.0000};
    int c = 0, r = 0; float near = 9;
    [loop] for (int i = 0; i < 56; ++i) {
        float u = (K[i].w >> 8) * 1e-6, d = min(abs(Main.x - u), abs(Main.x - 2.9909 - u));
        if (d < near) { near = d; c = i; }
    }
    [loop] for (int j = 1; j < 13; ++j) if (abs(Main.y - V[j]) < abs(Main.y - V[r])) r = j;
    float weight = ((K[c][r >> 2] >> (8 * (r & 3))) & 255) * 0.0027451 - .35;
    // What a full weight of the hand instead of the forearm does to this point in the present stance.
    float3 p = Rest;
    o = weight * float3(dot(float3(-0.5728, -0.4960, 0.2240), p) + -68.951, dot(float3(0.4523, -0.0705, 0.6081), p) + -56.713, dot(float3(-0.0036, 0.2144, -0.3681), p) + 51.889);
    // The outer end went through the band below the wrist, and the inner end sat on its fold: both a little closer to the arm.
    float inset = .24 * smoothstep(.8, .86, Main.y) * smoothstep(.95, 1.25, Main.x) * (1 - smoothstep(1.72, 1.95, Main.x))
                + .2 * (1 - smoothstep(.7, .75, Main.y));
    float2 d = float3(-65.9095, 2.3623, 143.8930).yz - p.yz;
    d *= inset / max(length(d), .01);
    o += float3(dot(float2(0.646, -0.706), d), dot(float2(-0.198, 0.212), d), dot(float2(0.737, 0.676), d));
}
// The hand end of the band around it runs through the lining below the wrist and shows as a torn strip inside. Ease it outward.
[branch] if (Rest.x < -59 && all(abs(Detail - Main - float2(3.66, -1.58)) < .02)) {
    float weight = .55 * smoothstep(.3, .4, Main.x) * smoothstep(-2.1, -1.85, Main.y) * (1 - smoothstep(-1.45, -1.15, Main.y));
    float2 d = Rest.yz - float2(2.3623, 143.8930);
    d *= weight / max(length(d), .01);
    o = float3(dot(float2(0.646, -0.706), d), dot(float2(-0.198, 0.212), d), dot(float2(0.737, 0.676), d));
}
'''

WRIST = '''
// Inside the cuffs the coat's blue grey shows: a notch behind the right hand, where shaded skin belongs, and a black slit
// between the lining and the band on the left, where linen belongs.
float3 q = float3(abs(Rest.x), Rest.yz - (Rest.x < 0 ? float2(2.4, 143.9) : float2(2, 144.1)));
float inside = smoothstep(61.5, 63, q.x) * (1 - smoothstep(5.5, 6.5, length(q.yz)));
float dark = 1 - smoothstep(.05, .1, dot(c, float3(.3, .59, .11)));
c = lerp(c, Rest.x < 0 ? float3(.085, .05, .034) : float3(.15, .13, .097) * (1 - .6 * Msk.r), inside * dark);
'''

# The goatee starts on one line like a glued-on wedge.
GOATEE = '''
// The goatee starts on one line like a glued-on wedge. Let its roots begin over a centimetre, strand by strand.
[branch] if (abs(Rest.x) < 4 && Rest.y > 7 && Rest.z < 158.6 && Rest.z > 148) {
    float top = 158.1 - 1.15 * max(0, -Rest.x - .9) - .3 * max(0, Rest.x - 1.5);
    float start = frac(sin(floor(Main.x * 420) * 12.9898) * 43758.547);
    a *= smoothstep(start - .1, start + .5, top - Rest.z);
    // The hairs at the back of its tip look at the ground: black flecks beside the lit ones in front.
    a *= 1 - (1 - smoothstep(8.6, 9, Rest.y)) * (1 - smoothstep(151.9, 152.5, Rest.z));
}
// Torn black clumps lie over a clean painted sideburn before either ear. The painted one stays, see FACE.
[branch] if (abs(Rest.x) > 5 && Rest.y > -3.5 && Rest.y < 8.5 && Rest.z > 154 && Rest.z < 171) a = 0;
// The moustache: loose dashes under the nostrils, and tips that part from the painted ones.
[branch] if (Rest.y > 7 && Rest.z > 158.8 && Rest.z < 165)
    a *= (1 - smoothstep(162.2, 162.7, Rest.z)) * (1 - smoothstep(3, 3.8, abs(Rest.x)));
'''

# Strands in the painted sideburns, and the hat's shade over the ragged red edge of the skin at the temples.
FACE = '''
float from = Rest.x < 0 ? 1.8 : -.6;      // the hollow of either ear lies behind
float beside = smoothstep(5.2, 5.8, abs(Rest.x)) * smoothstep(from, from + .8, Rest.y) * smoothstep(157, 158, Rest.z) * (1 - smoothstep(169.6, 170.4, Rest.z));
float lock = frac(sin(floor((Rest.y + .2 * (Rest.z - 165)) * 7) * 12.9898) * 43758.547);
c = lerp(c, float3(.016, .013, .011) * (.5 + lock), beside * Msk.b);
float brim = smoothstep(4.8, 5.4, abs(Rest.x)) * smoothstep(3.5, 4.5, Rest.y) * smoothstep(170.3, 170.9, Rest.z) * (1 - smoothstep(172, 172.5, Rest.z));
c *= lerp(1, .5, brim * smoothstep(.06, .14, c.r));
'''

# Blots painted on the chin and at the right end of the moustache read as dirt. The skin beside each one covers it.
CHIN = '''
[branch] if (Rest.y > 8 && Rest.z > 156.5 && Rest.z < 162.5 && abs(Rest.x) < 5) {
    float2 p = Rest.xz;
    c = lerp(c, float3(.21, .094, .053), 1 - smoothstep(.36, .72, distance(p, float2(-3.17, 161.33))));
    c = lerp(c, max(c, float3(.33, .131, .067)), 1 - smoothstep(.35, .95, length((p - float2(-.55, 160)) * float2(.8, 1.15))));
    c = lerp(c, max(c, float3(.49, .222, .117)), 1 - smoothstep(.3, 1, length((p - float2(3.33, 159)) * float2(1.3, .8))));
    c = lerp(c, max(c, float3(.17, .073, .037)), .8 * (1 - smoothstep(.25, .75, distance(p, float2(-1.95, 157.75)))));
}
'''

# Dents in the same places threw dark specks under the lamp.
DENTS = '''
float chin = smoothstep(157.2, 157.9, Rest.z) * (1 - smoothstep(159.9, 160.6, Rest.z)) * smoothstep(8, 9, Rest.y) * smoothstep(-1.2, -.4, Rest.x) * (1 - smoothstep(4, 4.8, Rest.x));
float2 lean = n.xy / max(n.z, .2);
n = normalize(float3(lean * lerp(1, min(1, .16 / max(length(lean), .01)), chin), 1));
'''

# The top of the belt's tongue lies on the belt like a sawn board. Slide it behind, so that it hangs out from under the belt.
TONGUE = '''
[branch] if (all(abs(Detail - Main - float2(5.3, -.68)) < .02)) o.y = -1.8 * smoothstep(106.7, 107.7, Rest.z);
'''

# The goatee is dark brown in the delivery and washed out under the city's sky. Same hue, less of the wash. The city darkens
# hair below a threshold of tone. The moustache lies on it, so it ends just below: moustache and goatee get the same treatment.
# The beam of the scale mirrored the window ten times brighter than its own brown.
# EVEN  The map's light bleached his left temple to four times the brightness of the hands. `lit` is that light as a smooth
#       curve over the head (diag/D/even2.py). Most of it goes, on both charts, towards a tone between cheek and hands. It comes
#       last, so that the repairs above keep matching the skin beside them.
EVEN = '''{
    float3 q = Rest - float3(-0.35, 7.81, 168), p = clamp((q - float3(0, -3, -2)) / float3(7, 7, 9), float3(-.92, -.95, -1.05), float3(.92, 1.5, 1));      // ears and neck carry on the value at the rim
    float zone = smoothstep(-19, -14, q.z) * (1 - smoothstep(7.5, 10, q.z)) * smoothstep(-13, -10, q.y)
               * (1 - smoothstep(0.72, 0.82, c.g / max(c.r, .001)));       // skin only
    [branch] if (zone > 0) {
        float3 lit = float3(-0.939, -1.73, -2.36) + float3(0.204, 0.43, 0.526) * p.z + float3(-0.227, 0.079, 0.14) * p.z * p.z + float3(0.531, 0.753, 0.869) * p.z * p.z * p.z
        + float3(0.121, -0.077, -0.136) * p.y + float3(0.054, 0.082, 0.075) * p.y * p.z + float3(-0.509, -0.324, -0.202) * p.y * p.z * p.z + float3(-0.091, -0.111, -0.125) * p.y * p.y
        + float3(0.257, 0.111, 0.03) * p.y * p.y * p.z + float3(0.468, 0.67, 0.799) * p.y * p.y * p.y + float3(1.03, 1.06, 1.07) * p.x + float3(0.089, 0.096, 0.063) * p.x * p.z
        + float3(0.692, 0.692, 0.688) * p.x * p.z * p.z + float3(-0.629, -0.578, -0.594) * p.x * p.y + float3(-0.307, -0.354, -0.354) * p.x * p.y * p.z + float3(-0.243, -0.253, -0.258) * p.x * p.y * p.y
        + float3(0.124, 0.221, 0.239) * p.x * p.x + float3(-0.298, -0.4, -0.392) * p.x * p.x * p.z + float3(0.168, 0.288, 0.435) * p.x * p.x * p.y + float3(-0.497, -0.46, -0.422) * p.x * p.x * p.x;      // log of the painted light
        c *= lerp(1, exp(clamp(0.8 * (log(float3(0.385, 0.163, 0.092)) - lit), -1.5, 0.25)), zone);
        c *= lerp(1, pow(max(1, dot(c, float3(.21, .72, .07)) / dot(float3(0.385, 0.163, 0.092), float3(.21, .72, .07))), -.45), zone);      // a soft ceiling
    }
}'''
OWN = {'Hair': dict(TipTone=.34, RootTone=.24, DarkFrom=.076, DarkTo=.095), 'Timber': dict(Coat=0., F0=.010, Gloss=1.5)}
FIT = {'Linen': dict(move=LINING), 'Inspector': dict(paint=WRIST + FACE + CHIN + EVEN), 'Inspector_Face': dict(paint=FACE + CHIN + EVEN, bend=DENTS), 'Hair': dict(cut=GOATEE),
       'Leather': dict(move=TONGUE)}
