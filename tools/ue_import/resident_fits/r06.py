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
# FACE  The delivered maps carry painted light: his right jaw is beige beside a red-brown cheek. `lit` is that broad light as a
#       smooth curve over the head, in log colour. Most of it is taken out in all three channels, on both charts. Pores stay.
#       Then the hair that the maps only smear: a moustache that fans out from under the nose, soft at root and rim and thin
#       at the ends, one even tuft on the chin in place of half a one, and strands in the grey cap in front of the ears.
FACE = '''{
    float3 q = Rest - float3(0.08, 7.25, 161.73), p = (q - float3(0, -3, -2)) / float3(7, 7, 9);
    float zone = smoothstep(-14, -11.5, q.z) * (1 - smoothstep(6.5, 9, q.z)) * smoothstep(-9.5, -6.5, q.y)
               * (1 - smoothstep(.62, .74, c.g / max(c.r, .001)))       // skin only
               * lerp(1, smoothstep(.1, .5, Msk.r), smoothstep(160.5, 162.5, Rest.z));       // the shaded straw of the hat is as brown as skin
    [branch] if (zone > 0) {
        float3 lit = float3(-1.71, -2.65, -3.11) + float3(-0.159, -0.118, -0.034) * p.z + float3(-1.41, -1.15, -1.04) * p.z * p.z + float3(-0.621, -0.436, -0.348) * p.z * p.z * p.z
        + float3(-0.008, -0.226, -0.322) * p.y + float3(-0.581, -0.702, -0.718) * p.y * p.z + float3(0.697, 0.895, 0.929) * p.y * p.z * p.z + float3(-0.336, -0.517, -0.407) * p.y * p.y
        + float3(-0.673, -0.872, -1.08) * p.y * p.y * p.z + float3(0.601, 0.857, 0.828) * p.y * p.y * p.y + float3(0.071, 0.085, 0.166) * p.x + float3(0.422, 0.645, 0.892) * p.x * p.z
        + float3(0.091, 0.291, 0.576) * p.x * p.z * p.z + float3(-0.052, 0.035, 0.048) * p.x * p.y + float3(-0.326, -0.28, -0.304) * p.x * p.y * p.z + float3(-0.599, -0.734, -0.84) * p.x * p.y * p.y
        + float3(0.182, 0.231, 0.208) * p.x * p.x + float3(-1.06, -1.22, -1.43) * p.x * p.x * p.z + float3(-0.198, -0.151, -0.043) * p.x * p.x * p.y + float3(-0.089, -0.095, -0.072) * p.x * p.x * p.x;      // log of the painted light
        c *= lerp(1, exp(clamp(0.8 * (log(float3(0.262, 0.105, 0.066)) - lit), -1.1, .3)), zone);
    }
}
float a = abs(Rest.x), z = Rest.z, y = Rest.y;
const float3 skin = float3(.245, .100, .063);
#define LANES(U) lerp(frac(sin(floor(U) * 127.1) * 43758.5), frac(sin((floor(U) + 1) * 127.1) * 43758.5), smoothstep(0, 1, frac(U)))
#define LUMA(C) dot(C, float3(.21, .72, .07))
[branch] if (y > 5.5 && z > 147.5 && z < 157.3 && a < 5.8) {
    // The tuft on the chin.
    float mid = abs(Rest.x - .05), front = smoothstep(8, 9.2, y);
    float half1 = z < 151.2 ? lerp(.35, 1.2, smoothstep(148.4, 151, z)) : lerp(1.2, .5, smoothstep(151.4, 153.2, z));
    float old = front * smoothstep(148, 148.8, z) * (1 - smoothstep(153.3, 153.8, z)) * (1 - smoothstep(2.6, 3.4, mid));
    c = lerp(c, float3(.235, .095, .060), old * (1 - smoothstep(.085, .15, LUMA(c))));
    float fan = degrees(atan2(Rest.x - .05, 160 - z));
    float n1 = .5 * LANES(fan * 3.1 + 40) + .5 * LANES(fan * 6.3 + 71);
    float gap = LANES(z * 2.6 + 9 * LANES(fan * 3.1 + 13));
    float cover = smoothstep(-.5, .9, half1 - mid + (n1 - .5) * .9) * smoothstep(148.2, 149.4, z) * (1 - smoothstep(152.8, 153.6, z)) * (.45 + .4 * gap);
    c = lerp(c, float3(.055, .029, .019) * (.5 + n1), cover * front);
    // The moustache. ins is the way in from its outline in cm.
    fan = degrees(atan2(Rest.x, 158.6 - z));
    n1 = .5 * LANES(fan * .75 + 50) + .5 * LANES(fan * 1.7 + 90);
    float ins = min(min(156.25 - .062 * a * a - z, z - 154.62 + .012 * a * a), (4.1 - a) * .30);
    cover = smoothstep(-.28, .55, ins + (n1 - .5) * .8) * (.80 + .18 * smoothstep(.2, .7, n1));
    float zone = smoothstep(-1.2, -.6, ins) * smoothstep(7.2, 8.2, y) * smoothstep(154.3, 154.55, z) * (1 - smoothstep(5.2, 5.6, a))
               * max(smoothstep(.2, .3, c.g / max(c.r, .001)), smoothstep(154.55, 154.8, z));
    c = lerp(c, lerp(skin, float3(.036, .024, .018) * (.4 + 1.2 * n1), cover), zone);
    r = lerp(r, lerp(.55, .8, cover), zone);
    // The old blur also ran down past the corners of the mouth.
    float corner = smoothstep(2.7, 3.3, a) * (1 - smoothstep(4.6, 5.6, a)) * smoothstep(152.6, 153.4, z) * (1 - smoothstep(154.6, 155, z)) * smoothstep(5.5, 6.5, y);
    c = lerp(c, skin, .8 * corner * (1 - smoothstep(.10, .17, LUMA(c))));
}
float burn = smoothstep(5.6, 6.6, a) * smoothstep(157.5, 158.5, z) * (1 - smoothstep(164, 166, z)) * smoothstep(-1, 1, y)
           * smoothstep(.6, .8, c.g / max(c.r, .001)) * (1 - smoothstep(.05, .1, LUMA(c)));
[branch] if (burn > 0) {
    float n2 = .6 * LANES((y + .25 * z) * 7) + .4 * LANES((y + .3 * z) * 15 + 4);
    c = lerp(c, float3(.026, .019, .016) * (.3 + 1.4 * n2), burn);
    r = lerp(r, .9, burn);
}
#undef LANES
#undef LUMA'''
FIT = {
    'FishSeller_Face': dict(paint=FACE),
    # The cards of the moustache lay on it as one solid strip with sharp points. Thin them towards ends and rim.
    'Hair': dict(cut='''
if (Main.x >= 3104. / 4096. && Rest.z > 153 && Rest.z < 158 && Rest.y > 6) {
    float n = frac(sin(floor(Main.x * 4096. / 7.) * 127.1) * 43758.5);
    a *= lerp(1, .55 * step(.35, n), smoothstep(1, 3.2, abs(Rest.x)));
}'''),
    # Both cuffs belong to the body. The left one ended in a thin spike past the cord with a pale scrap below it: draw both in.
    'FishSeller': dict(move='''
o = float3(2.2, 0, -.6) * (1 - smoothstep(.5, 3.4, distance(Rest, float3(36.9, .5, 105.9))));
o += float3(.6, .5, 1.5) * (1 - smoothstep(.4, 2.6, distance(Rest, float3(38.2, -8.7, 109))));''', paint=FACE),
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
# His hair keeps more of its delivered brown. The city's darkening for black hair made the moustache pitch black.
OWN = {'Hemp': dict(Fold=1.6), 'Hair': dict(Dark=.5, Ashen=.3)}
