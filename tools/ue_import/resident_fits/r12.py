# 12 Guild broker
# The painted border between the neck and her inner collar is torn: skin teeth run into the cloth and pale specks stand on it.
# Neck and collar are one mesh and one map, so the border is drawn again as one smooth line around the neck, by angle.
# Each row holds the height of the line and the linear skin colour 7 mm above it, all in the bind pose.
EDGE = '''
float2 p = Rest.xy - float2(-2.4, -3.8);
float lift = 0;       // on the right of her neck, below the earring, the collar stands 9 mm higher and covers a lumpy strip of skin
float rise = 0;       // how much higher in all. On her left and at the nape 3 mm, so that the whole top of the collar is cloth
float h = 9;          // cm above the collar's edge, square to it
float3 flesh = 0;
float turn = atan2(p.x, p.y);
[branch] if (Rest.z > 130 && Rest.z < 148 && dot(p, p) < 196) {
    static const float4 rim[60] = {
    float4(145.36,0.440,0.253,0.168), float4(145.40,0.421,0.240,0.160), float4(145.42,0.419,0.237,0.157), float4(145.37,0.444,0.252,0.166),
    float4(145.30,0.474,0.264,0.178), float4(145.28,0.512,0.288,0.195), float4(145.20,0.558,0.317,0.213), float4(145.11,0.600,0.341,0.226),
    float4(144.99,0.617,0.350,0.231), float4(144.84,0.607,0.344,0.231), float4(144.63,0.583,0.333,0.229), float4(144.35,0.579,0.331,0.233),
    float4(144.03,0.594,0.337,0.241), float4(143.64,0.608,0.345,0.249), float4(143.26,0.617,0.350,0.253), float4(142.83,0.623,0.351,0.252),
    float4(142.46,0.629,0.351,0.251), float4(142.26,0.637,0.355,0.253), float4(141.92,0.633,0.348,0.247), float4(141.48,0.628,0.337,0.239),
    float4(140.99,0.648,0.339,0.239), float4(140.45,0.668,0.340,0.238), float4(139.92,0.662,0.335,0.228), float4(139.38,0.640,0.321,0.213),
    float4(138.84,0.592,0.285,0.190), float4(138.22,0.497,0.227,0.152), float4(137.51,0.398,0.170,0.113), float4(136.85,0.339,0.143,0.091),
    float4(137.07,0.325,0.141,0.087), float4(137.67,0.333,0.150,0.091), float4(138.37,0.309,0.141,0.085), float4(139.02,0.236,0.105,0.064),
    float4(139.63,0.156,0.066,0.042), float4(140.17,0.103,0.044,0.028), float4(140.54,0.084,0.037,0.023), float4(140.89,0.088,0.039,0.024),
    float4(141.28,0.106,0.047,0.029), float4(141.62,0.137,0.063,0.037), float4(141.89,0.183,0.086,0.048), float4(142.19,0.229,0.110,0.063),
    float4(142.46,0.266,0.133,0.080), float4(142.68,0.302,0.155,0.097), float4(142.85,0.326,0.173,0.108), float4(143.03,0.341,0.182,0.114),
    float4(143.24,0.351,0.186,0.118), float4(143.45,0.361,0.191,0.124), float4(143.64,0.373,0.196,0.129), float4(143.73,0.393,0.208,0.139),
    float4(143.96,0.422,0.226,0.152), float4(144.17,0.444,0.236,0.161), float4(144.34,0.451,0.239,0.163), float4(144.52,0.441,0.232,0.157),
    float4(144.71,0.427,0.224,0.148), float4(144.86,0.424,0.222,0.145), float4(144.97,0.439,0.234,0.152), float4(145.09,0.465,0.255,0.164),
    float4(145.18,0.484,0.269,0.174), float4(145.25,0.486,0.270,0.177), float4(145.31,0.475,0.268,0.176), float4(145.33,0.459,0.264,0.175)};
    float f = (turn / 6.2831853 + .5) * 60, t = frac(f);
    int i = (int)floor(f) + 60;
    float4 a = rim[(i + 59) % 60], b = rim[i % 60], d = rim[(i + 1) % 60], e = rim[(i + 2) % 60];
    float4 row = b + .5 * t * (d - a + t * (2 * a - 5 * b + 4 * d - e + t * (3 * (b - d) + e - a)));
    lift = smoothstep(-2.75, -2.3, turn) * (1 - smoothstep(-1.35, -1, turn));
    rise = .9 * lift + .3 * max(smoothstep(1.3, 1.7, turn), 1 - smoothstep(-2.75, -2.3, turn));
    row.x += rise;
    float slope = (d.x - b.x) * 9.549 / max(length(p), 3);
    h = (Rest.z - row.x) / sqrt(1 + slope * slope);
    flesh = row.yzw;
}
'''
FIT = {'Broker': dict(
    # The inner collar also came through the gold edge of the facing there. Ease it under a little more.
    move='o = normalize(float3(.7, .3, -1)) * (.35 * (1 - smoothstep(1.5, 4, distance(Rest, float3(-8, -6.3, 144)))));',
    mask=EDGE + 'if (h < .7 && h > -1.1) m.r *= smoothstep(-.03, .03, h);',
    # Where the linen folds onto the silk the relief is noisy and up to 70 degrees steep, which left dark specks under the lamp.
    bend=EDGE + '''
float fold = (1 - smoothstep(-.35, -.15, h)) * smoothstep(-6, -4, h) * smoothstep(134.2, 136, Rest.z);
float2 steep = n.xy / max(n.z, .2);
n = normalize(float3(n.xy * rsqrt(1 + 7 * fold * dot(steep, steep)), n.z));''',
    paint=EDGE + '''
if (h < .7 && h > -1.4) {
    float along = 6 * turn;       // linen in front, silk at the sides and the nape
    float linen = smoothstep(-8.5, -7.9, along) * (1 - smoothstep(9.9, 10.5, along));
    float3 cloth = lerp(float3(.0225, .0175, .019), float3(.120, .105, .073), linen * (1 - smoothstep(.2, .6, lift)));
    // Under the line only what is skin or a speck is painted over, and all of the last 2 mm.
    float fleck = (1 - smoothstep(.60, .72, c.g / max(c.r, .001))) * smoothstep(.035, .07, dot(c, float3(.21, .72, .07)));
    float under = max(fleck * smoothstep(-1.1, -.8, h), smoothstep(-.3 - rise, -.12 - rise, h));
    float above = 1 - smoothstep(.3, .7, h);
    float skin = smoothstep(-.03, .03, h);
    // The collar stands off the neck, so its edge keeps a soft line of shade.
    float3 neck = lerp(c, flesh, above) * (1 - .22 * (1 - smoothstep(.02, .16, h)));
    c = lerp(lerp(c, cloth, under), neck, skin);
    r = lerp(lerp(r, .8, under), lerp(r, .52, above), skin);
}
// Pale chips stood where the pin enters the bun. The colour of the hair there.
float chip = smoothstep(160, 161, Rest.z) * smoothstep(.98, 1.06, c.g / max(c.r, .001)) * smoothstep(.09, .16, dot(c, float3(.21, .72, .07)));
c = lerp(c, float3(.05, .046, .04), chip);'''),
    # The long sleeves show their lining. Its pattern ran out into shiny streaks like polished wood: matt, even cloth with the folds left.
    'Damask': dict(paint='''
float2 chart = Detail - Main;
if (distance(chart, float2(5.3047, -.6832)) < .01 || distance(chart, float2(2.7858, -1.3499)) < .01) {
    // The lining is browner than the outside, whose flowers stay.
    float hang = (1 - smoothstep(116, 122, Rest.z)) * (1 - smoothstep(.66, .76, c.b / max(c.r, .001)));
    float3 plain = float3(.040, .025, .023);
    c = lerp(c, plain * lerp(1, dot(c, float3(.21, .72, .07)) / dot(plain, float3(.21, .72, .07)), .35), .8 * hang);
    r = lerp(r, .88, hang);
}'''),
    # The counting board. Its beads are dark lozenges and read as saw teeth because the inside of the frame behind them was as
    # bright as its face. That inside lies in shade. Beads and frame keep their colours.
    'Timber': dict(bend='''
float board = smoothstep(48, 50, Rest.x) * smoothstep(112, 114, Rest.z);
n = normalize(float3(n.xy * (1 - .5 * board), n.z));''', paint='''
float board = smoothstep(48, 50, Rest.x) * smoothstep(112, 114, Rest.z);
r = lerp(r, max(r, .8), board);
// The board's own axes in the bind pose, from the middle of the beads.
float3 q = Rest - float3(60.221, 16.943, 120.414);
float3 at = float3(dot(q, float3(.7216, .4649, .513)), dot(q, float3(-.6167, .7684, .171)), dot(q, float3(-.3147, -.4398, .8412)));
float wall = 1 - smoothstep(.03, .09, min(min(abs(at.x + 6.35), abs(at.x - 6.5)), min(abs(at.y - 4.13), abs(at.y + 5.23))));
float within = step(-6.6, at.x) * step(at.x, 6.75) * step(-5.4, at.y) * step(at.y, 4.3) * (1 - smoothstep(.93, .98, abs(at.z)));
c *= 1 - .8 * board * wall * within;
r = lerp(r, 1, board * wall * within);'''),
}
# Matt hands, as on the cook and the escort. No polish on the counting board, which lit up behind the beads under the lamp.
OWN = {'Broker': dict(HandGloss=1.16, HandLeast=.62, HandShine=.45), 'Timber': dict(Coat=0., F0=.02)}
