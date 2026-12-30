# 06 Fish seller
# The folded cloth on his palm was as flat as a stack of cards. Its layers now lie closer together at the edge, the
# corners round off and the folds wave a little, each layer differently. a, b and t run along its long side, its short
# side and up through the layers, in bind cm. RISE is how far a point of the cloth moves up.
# The cords around the sleeves, with their knots, stood 3 to 5 mm off the cloth. Draw them in towards the arm.
CORD = '''{
    float3 w = Rest - (Rest.x > 0 ? float3(33.8, -4.27, 124.96) : float3(-33.98, -4.17, 125.18));
    float3 arm = Rest.x > 0 ? float3(.7639, -.0563, -.6429) : float3(-.7482, .1654, -.6425);
    w = normalize(w - dot(w, arm) * arm);
    // Not under the left arm, where the cuff lies over the cord.
    float near = Rest.x > 0 ? smoothstep(5, 9, distance(Rest, float3(27, 0, 116))) : 1;
    o += -.35 * near * (Rest.x > 0 ? float3(dot(w, float3(1.006, -.084, .2)), dot(w, float3(.261, .918, -.308)), dot(w, float3(-.224, .398, .826)))
                            : float3(dot(w, float3(1.011, .004, -.176)), dot(w, float3(.051, .881, -.046)), dot(w, float3(.281, .157, .982))));
}'''
CLOTH = '''
float3 q = Rest - float3(61.676, 14.111, 97.991);
float a = dot(q, float3(-.124, .9015, .4147)), b = dot(q, float3(-.839, -.3183, .4412)), t = dot(q, float3(-.5298, .2933, -.7958));
'''
RISE = '''{
    float ex = abs(A) / 4.97, ey = abs(B) / 4.45;
    rim = 1 - (1 - smoothstep(.5, 1.02, ex)) * (1 - smoothstep(.5, 1.02, ey));
    rise = -.34 * h * rim - .12 * rim + .04 * h * sin(1.25 * A + .7 * B + .6) * (1 - .5 * rim) + .05 * h * sin(1.9 * B - .8 * A);
}'''
FIT = {
    # The moustache was a blurred black smear in the map, wider than its hairs. Paint strands that sweep out from the
    # middle and taper, and skin around them. The lips stay. ins is the way in from the outline in cm.
    'FishSeller_Face': dict(paint='''
float ax = abs(Rest.x), z = Rest.z;
[branch] if (ax < 5.6 && z > 154.2 && z < 157.2 && Rest.y > 7) {
    float ins = min(min(156.3 - .07 * ax * ax - z, z - 154.5 + .012 * ax * ax), (4 - ax) * .6);
    float2 lane = float2((z + .30 * ax) * 7 + (Rest.x > 0 ? 3 : 0), (z + .36 * ax) * 13 + 7), k = floor(lane), f = lane - k;
    f = f * f * (3 - 2 * f);
    float2 hair = lerp(frac(sin(k * 127.1) * 43758.5), frac(sin((k + 1) * 127.1) * 43758.5), f);
    float strand = .65 * hair.x + .35 * hair.y;
    float cover = smoothstep(.02, .30, ins + (strand - .5) * .7);
    float zone = smoothstep(-1.1, -.5, ins) * smoothstep(7.2, 8.2, Rest.y) * smoothstep(154.3, 154.55, z)
               * max(smoothstep(.2, .3, c.g / max(c.r, .001)), smoothstep(154.55, 154.8, z));
    c = lerp(c, lerp(float3(.25, .106, .066), float3(.016, .012, .009) * (.6 + .9 * strand), cover), zone);
    r = lerp(r, lerp(.55, .8, cover), zone);
}
// The blur also ran down past the corners of the mouth.
float corner = smoothstep(2.7, 3.3, ax) * (1 - smoothstep(4.6, 5.6, ax)) * smoothstep(152.6, 153.4, z) * (1 - smoothstep(154.6, 155, z)) * smoothstep(5.5, 6.5, Rest.y);
c = lerp(c, float3(.262, .121, .076), .8 * corner * (1 - smoothstep(.10, .17, dot(c, float3(.21, .72, .07)))));'''),
    # Both cuffs belong to the body. The left one ended in a thin spike past the cord with a pale scrap below it: draw both in.
    # The painted sideburns mirrored the sky as grey blurs. Darker and matt.
    'FishSeller': dict(move='''
o = float3(2.2, 0, -.6) * (1 - smoothstep(.5, 3.4, distance(Rest, float3(36.9, .5, 105.9))));
o += float3(.6, .5, 1.5) * (1 - smoothstep(.4, 2.6, distance(Rest, float3(38.2, -8.7, 109))));''', paint='''
float burn = smoothstep(5.6, 6.6, abs(Rest.x)) * smoothstep(157.5, 158.5, Rest.z) * (1 - smoothstep(164, 166, Rest.z)) * smoothstep(-1, 1, Rest.y)
           * smoothstep(.6, .8, c.g / max(c.r, .001)) * (1 - smoothstep(.05, .1, dot(c, float3(.21, .72, .07))));
c *= 1 - .65 * burn;
r = lerp(r, .95, burn);'''),
    'Hemp': dict(move=CLOTH + '''
[branch] if (abs(a) < 5.3 && abs(b) < 4.8 && abs(t) < 1.6) {
    float h = t + 1.21, rim, rise;
    float A = a, B = b;
    ''' + RISE + '''
    float corner = smoothstep(.55, 1, abs(a) / 4.97) * smoothstep(.55, 1, abs(b) / 4.45);
    float da = .24 * sin(3.3 * t + .8 * b) * pow(abs(a) / 4.97, 3) - sign(a) * (.55 * corner + .12 * rim);
    float db = .22 * sin(2.6 * t + .9 * a + 1) * pow(abs(b) / 4.45, 3) - sign(b) * (.55 * corner + .10 * rim);
    o = da * float3(.514, .856, .049) + db * float3(.854, -.516, .062) + rise * float3(-.078, -.011, .997);
}
// A flat band under the cords of each sleeve wove in and out of the shirt in scraps. Sink it 8 mm towards the arm.
float2 chart = Detail - Main;
if (distance(chart, float2(-.5044, 0)) < .01) {
    float3 w = Rest - float3(33.8, -4.27, 124.96), arm = float3(.7639, -.0563, -.6429);
    w = normalize(w - dot(w, arm) * arm);
    o = -.8 * float3(dot(w, float3(1.006, -.084, .2)), dot(w, float3(.261, .918, -.308)), dot(w, float3(-.224, .398, .826)));
} else if (distance(chart, float2(1.4392, -1.6273)) < .01) {
    float3 w = Rest - float3(-33.98, -4.17, 125.18), arm = float3(-.7482, .1654, -.6425);
    w = normalize(w - dot(w, arm) * arm);
    o = -.8 * float3(dot(w, float3(1.011, .004, -.176)), dot(w, float3(.051, .881, -.046)), dot(w, float3(.281, .157, .982)));
}''', bend=CLOTH + '''
[branch] if (abs(a) < 5.3 && abs(b) < 4.8 && abs(t) < 1.6) {
    // The shading normal does not follow a move. Lean it by the slope of the same waves.
    float h = t + 1.21, rim, rise, high[3];
    [unroll] for (int j = 0; j < 3; ++j) {
        float A = a + (j == 1 ? .1 : 0), B = b + (j == 2 ? .1 : 0);
        ''' + RISE + '''
        high[j] = rise;
    }
    float3 lean = (high[1] - high[0]) * 10 * float3(-.124, .9015, .4147) + (high[2] - high[0]) * 10 * float3(-.839, -.3183, .4412);
    float2 x = ddx(Main), y = ddy(Main);
    float3 px = ddx(Rest), py = ddy(Rest);
    float d = x.x * y.y - x.y * y.x;
    if (abs(d) > 1e-12) {
        float3 u = (px * y.y - py * x.y) / d, v = (py * x.x - px * y.x) / d;
        float face = dot(normalize(cross(u, v) + 1e-9), float3(-.5298, .2933, -.7958));
        n.xy -= n.z * face * float2(dot(lean, normalize(u)), dot(lean, normalize(v)));
    }
}
// Lumps in the sleeves' normals turned into hard navy blotches under the lamp. Lean them towards a plain round sleeve:
// w points away from the middle of the arm, s runs along it, and the rows give that direction on the standing mesh.
float along = abs(Rest.x);
float plain = .72 * smoothstep(17, 23, along) * (1 - smoothstep(47, 50, along));
[branch] if (plain > 0) {
    float3 w = Rest - float3(Rest.x > 0 ? 33.9 : -33.9, -4.2, 125.1), d;
    float3 arm = normalize(float3(Rest.x > 0 ? .7639 : -.7639, Rest.x > 0 ? -.056 : .165, -.6429));
    float s = dot(w, arm) / 15;
    w -= 15 * s * arm;
    plain *= 1 - smoothstep(13, 16, length(w));       // the arm alone, not the hip and the trousers
    w = normalize(w);
    if (Rest.x > 0) d = float3(dot(w, float3(0.305, -0.167, 0.377) + s * float3(0.25, -0.128, 0.308)) + 0.265 + s * -0.217,
        dot(w, float3(0.024, 0.902, -0.05) + s * float3(0.041, 0.043, 0.045)) + 0.047 + s * -0.047,
        dot(w, float3(0.228, 0.478, 0.23) + s * float3(-0.216, 0.157, -0.271)) - 0.002 + s * -0.144);
    else d = float3(dot(w, float3(0.358, 0.115, -0.395) + s * float3(0.312, 0.207, -0.318)) - 0.251 + s * 0.249,
        dot(w, float3(0.091, 0.741, 0.082) + s * float3(-0.066, -0.31, -0.001)) + 0.072 + s * 0.174,
        dot(w, float3(-0.271, 0.425, 0.432) + s * float3(0.155, 0.371, -0.088)) + 0.029 + s * 0.005);
    n = normalize(lerp(n, normalize(Side * d.x + Ahead * d.y + Up * d.z), plain));
}'''),
    # The rope over his shoulder ended in a knot 2 cm above the basket's loop. Let the knot hang lower and just outside
    # the rim, and draw the loop up into it. Both feet of the loop stay on the wicker.
    'Rope': dict(move='''
// Only the strap and this knot, by their charts. The piping of the sleeve and the seam stitches share the slot.
float2 chart = Detail - Main;
if ((distance(chart, float2(6.1324, -1.8271)) < .01 || distance(chart, float2(1.9173, -4.8008)) < .01) && Rest.x < 0 && Rest.y < -12 && Rest.z > 125)
    o = float3(-1.5, .9, -1.5) * (1 - smoothstep(131, 148, Rest.z));
if (min(min(distance(chart, float2(6.3226, -4.6696)), distance(chart, float2(2.5324, -2.1064))),
        min(distance(chart, float2(5.287, -3.9905)), distance(chart, float2(5.6431, -1.1061)))) < .01) ''' + CORD),
    'Leather': dict(move='''
o = float3(-2.1, -3.1, 3.5) * (1 - smoothstep(0, 5.6, distance(Rest, float3(-8.9, -19.4, 123.7))));
o += float3(1.3, -.7, -.9) * (1 - smoothstep(.8, 4, distance(Rest, float3(-11.8, -22.8, 120.2))));
if (abs(Rest.x) > 20 && Rest.z > 110) ''' + CORD),
}
# Softer drape in the hemp: its deepest folds went dark under the lamp.
OWN = {'Hemp': dict(Fold=1.6)}
