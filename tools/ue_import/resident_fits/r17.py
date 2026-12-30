FIT = {}
# Two folds on the person's right sleeve throw a hard noon shadow into their own hollows, which read as holes in the cloth.
# Ease both towards the sleeve's smooth shape, 1.8 cm at most. A smooth field of the bind pose, so it holds on every level.
EASE = '''
[branch] if (distance(Rest, float3(-27.5, 3, 120)) < 16) {
    static const float3 at[130] = {
        float3(-26.8, 4.4, 118.7), float3(-33.9, 3.8, 114.4), float3(-19.3, 3.6, 123.7), float3(-20.5, 4.4, 118), float3(-34.6, 2.7, 123.6),
        float3(-26, 1.8, 125.2), float3(-28.3, 1.4, 113.3), float3(-23.5, 3.9, 121.6), float3(-31.8, 4.3, 120.2), float3(-23.9, 4.4, 118.1),
        float3(-31.8, -4.6, 118.1), float3(-27.6, 3, 115.8), float3(-23.1, 0.6, 114.7), float3(-31.3, 3.7, 116.7), float3(-19.9, 4.6, 120.8),
        float3(-29.4, -2.7, 114.5), float3(-30.3, 1.7, 124.2), float3(-28.8, 3.9, 117.9), float3(-36, 5.3, 115.8), float3(-21.5, 2.2, 116.3),
        float3(-32.6, 0.4, 111.5), float3(-25.4, 3.3, 116.6), float3(-27.4, 3, 121.8), float3(-27.4, 3.9, 117.3), float3(-37.5, 6.5, 120.9),
        float3(-24.2, 4.4, 119.9), float3(-21.9, 4.6, 119.1), float3(-21.2, 1.1, 126), float3(-31.5, 2.8, 114), float3(-25.4, 4.5, 118.8),
        float3(-25.6, 2.8, 123.2), float3(-22.3, 2.7, 123.9), float3(-27.6, 3.8, 120.3), float3(-33.6, 4.6, 117.2), float3(-26.6, 1.6, 114.4),
        float3(-21.4, 3.9, 122.2), float3(-29.6, 2.9, 114.9), float3(-30.2, 3, 121.9), float3(-33.9, -3, 114.1), float3(-16.7, 5.3, 121.9),
        float3(-30.6, -0.8, 112.7), float3(-27.1, -1.2, 113.5), float3(-22.7, 3.6, 117.2), float3(-17.9, 4.4, 119.1), float3(-33.2, -1.1, 124.4),
        float3(-32.6, 4.3, 115.7), float3(-33.7, 3.4, 111.4), float3(-25.6, 3.5, 121.6), float3(-28.3, 2.4, 123.7), float3(-34.3, 5.3, 120),
        float3(-25.1, 4.3, 117.8), float3(-18, 2.4, 116.3), float3(-20.6, 4.7, 119.4), float3(-21.3, 3.7, 117.3), float3(-20, 2.6, 125.4),
        float3(-27.9, 4, 119), float3(-24.4, 0.7, 126.8), float3(-29.5, 3.6, 116.7), float3(-23, 4.5, 119.6), float3(-23.3, 2.2, 116.1),
        float3(-31, 1.5, 112.4), float3(-19.8, -1.4, 115.5), float3(-32.9, 3.3, 113.2), float3(-26.2, 4.3, 117.9), float3(-18.9, 4.3, 122.3),
        float3(-25.6, 4.3, 119.9), float3(-32.1, 3.2, 117.9), float3(-27.8, 2.2, 114.5), float3(-28.9, -0.2, 112.6), float3(-33.1, 3.5, 121.8),
        float3(-21.7, 4.4, 118), float3(-37.4, 0.4, 122.5), float3(-34.5, 4.9, 116.2), float3(-32.4, 1.2, 124), float3(-36, 4.5, 122.3),
        float3(-26.3, 3.8, 117.1), float3(-31.7, -3.6, 115.9), float3(-26.9, 2.6, 123.6), float3(-17.4, 4.3, 123.5), float3(-28.3, 1.1, 125.2),
        float3(-27.6, 3.8, 120.3), float3(-20.8, 4.3, 121.2), float3(-24, 3.2, 116.8), float3(-24.3, 3, 123.1), float3(-24.2, 4.4, 119.9),
        float3(-21.7, 4.4, 118), float3(-26.2, 4.3, 117.9), float3(-26.2, 3, 122.2), float3(-22.5, 3.7, 122.5), float3(-23.9, 4.4, 118.1),
        float3(-24.7, 3.7, 121.6), float3(-25.9, 3.2, 120.7), float3(-22.8, 4.1, 120.5), float3(-22.7, 3.6, 117.2), float3(-25.6, 4.3, 119.9),
        float3(-25.1, 4.3, 117.8), float3(-21.4, 3.9, 122.2), float3(-23.5, 3.9, 121.6), float3(-25.6, 2.8, 123.2), float3(-21.9, 4.6, 119.1),
        float3(-21.9, 4.3, 121.1), float3(-20.7, 4.4, 120.1), float3(-25.4, 4.5, 118.8), float3(-23, 4.5, 119.6), float3(-23.3, 3, 123.3),
        float3(-22.9, 4.4, 118.1), float3(-23.7, 3.6, 122.5), float3(-26.8, 4.4, 118.7), float3(-26.8, 4.2, 119.8), float3(-24.5, 3.4, 120.7),
        float3(-26.6, 3.2, 121.4), float3(-24, 3.9, 117.4), float3(-25.6, 3.5, 121.6), float3(-21.8, 4.3, 120.3), float3(-22.6, 4.1, 121.5),
        float3(-25.3, 3.2, 122.6), float3(-23.5, 3.9, 120.8), float3(-23.2, 4.5, 118.8), float3(-24.1, 4.4, 118.9), float3(-24.8, 3.4, 122.2),
        float3(-22.8, 3.2, 123.1), float3(-25.7, 3.2, 122), float3(-27.6, 3.8, 120.3), float3(-27.6, 3.8, 120.3), float3(-27.6, 3.8, 120.3),
        float3(-27.6, 3.8, 120.3), float3(-27.6, 3.8, 120.3), float3(-27.6, 3.8, 120.3), float3(-27.6, 3.8, 120.3), float3(-27.6, 3.8, 120.3)};
    static const float3 by[130] = {
        float3(-0.5, -0.4, -0.2), float3(-0.1, 0.59, 1.01), float3(0.08, -0.1, -0.6), float3(-0.16, -0.52, -0.46), float3(0.41, -0.41, -0.06),
        float3(0.3, -0.62, -0.08), float3(-0.68, 0.14, 0.2), float3(-0.46, -0.43, -0.03), float3(-0.44, -0.76, -0.18), float3(-0.37, -0.24, -0.28),
        float3(0.19, 0.13, 0.3), float3(-0.53, -0.24, 0.57), float3(-0.55, 0.26, -0.08), float3(-0.29, -0.33, 0.34), float3(-0.23, -0.49, -0.46),
        float3(-0.04, 0.28, 0.67), float3(0.25, -0.35, 0.08), float3(-0.15, -0.5, 0.55), float3(0.1, 0.03, 0.61), float3(-0.38, 0.29, -0.74),
        float3(-0.18, 0.25, 0.19), float3(-0.81, -0.25, 0.31), float3(0.09, -0.05, -0.14), float3(-0.58, -0.53, 0.06), float3(0.2, -0.06, 0),
        float3(-0.05, -0.37, 0.02), float3(-0.69, -0.57, -0.17), float3(0.23, 0.11, -0.23), float3(0.04, 0.25, 0.55), float3(-0.05, -0.38, 0.2),
        float3(-0.79, 0.02, -0.1), float3(-0.24, -0.23, -0.32), float3(0.09, -0.75, 0.24), float3(-0.23, -0.03, 0.47), float3(-0.82, 0.02, 0.18),
        float3(0.28, -0.51, -0.58), float3(-0.41, -0.15, 0.4), float3(0.02, -0.54, -0.1), float3(-0.09, 0.18, 0.16), float3(-0.09, -0.16, -0.23),
        float3(-0.28, 0.28, 0.32), float3(-0.28, 0.19, 0.33), float3(0.2, -0.3, 0.21), float3(-0.18, -0.15, -0.57), float3(0.22, -0.02, 0.11),
        float3(-0.2, -0.11, 0.22), float3(-0.33, 0.11, 0.13), float3(-0, -0.25, 0.05), float3(-0.15, -0.18, 0.02), float3(-0.4, -0.26, -0.08),
        float3(-0.07, -0.29, -0.28), float3(-0.08, 0.13, -0.31), float3(-0.09, -0.27, -0.21), float3(-0.61, -0.21, -0.59), float3(0.11, -0.18, -0.57),
        float3(0.18, -0.16, 0.27), float3(0.35, -0.33, -0.02), float3(0.01, -0.11, 0.31), float3(-0, -0.28, -0.1), float3(-0.4, -0.04, -0.05),
        float3(-0.43, 0.05, 0.07), float3(0.08, 0.17, -0.18), float3(-0.23, -0.07, 0.24), float3(-0.51, -0.16, 0.45), float3(0.12, -0.08, -0.4),
        float3(-0.03, -0.25, -0.02), float3(0.27, 0.71, 0.6), float3(0.1, -0.17, 0.16), float3(-0.2, 0.12, 0.24), float3(-0.05, -0.25, -0.22),
        float3(-0.28, 0.01, 0.75), float3(0.07, 0.03, 0.1), float3(-0.11, 0.25, 0.25), float3(0.41, -0.2, 0.13), float3(0.3, -0.06, -0.04),
        float3(0.73, -0.13, 0.11), float3(0.1, 0.23, 0.34), float3(0.12, -0.67, -0.08), float3(-0.02, -0.04, -0.26), float3(0.21, -0.31, 0.07),
        float3(-0.03, -0.01, -0), float3(-0.13, 0.04, 0.14), float3(-0.14, -0.03, -0.08), float3(0.13, -0.37, -0.12), float3(-0.12, -0.22, 0.02),
        float3(0.24, 0.02, -0.28), float3(0.13, -0.04, 0.01), float3(0.11, -0.12, -0.07), float3(-0.12, -0.13, 0.05), float3(-0.14, -0.24, 0.23),
        float3(-0.01, -0.33, -0.08), float3(0.08, 0.23, -0.03), float3(0.07, 0.1, -0.05), float3(-0.19, -0.01, -0.24), float3(-0.05, -0.27, -0),
        float3(-0.07, -0.12, 0.22), float3(-0.32, -0.03, 0.22), float3(0.08, -0.16, -0.08), float3(0.3, -0.18, 0.03), float3(0.35, 0.07, -0.16),
        float3(-0.17, -0.18, 0.08), float3(0.02, 0.13, -0.01), float3(0.05, -0.1, 0.1), float3(0.01, -0.16, 0.02), float3(-0.02, -0.18, -0.05),
        float3(-0.07, -0.17, -0.16), float3(0.02, -0.32, -0.1), float3(0.21, -0.14, 0.04), float3(0.01, -0.19, -0), float3(0.09, 0.28, -0.1),
        float3(-0.1, -0.08, -0.02), float3(-0.16, -0.09, 0.1), float3(-0.07, -0.45, -0.04), float3(0.14, 0.09, -0.07), float3(-0.07, -0.13, 0.02),
        float3(0.08, -0.37, -0.14), float3(0.02, 0.04, -0.04), float3(0.09, -0.02, 0.04), float3(-0.03, -0.03, 0.16), float3(0.1, 0.01, -0.04),
        float3(-0.01, -0.04, 0.09), float3(0.08, 0.31, 0.01), float3(-0.03, -0.01, -0), float3(-0.03, -0.01, -0), float3(-0.03, -0.01, -0),
        float3(-0.03, -0.01, -0), float3(-0.03, -0.01, -0), float3(-0.03, -0.01, -0), float3(-0.03, -0.01, -0), float3(-0.03, -0.01, -0)};
    [loop] for (int k = 0; k < 130; ++k) { float3 d = Rest - at[k]; o += by[k] * exp(-dot(d, d) / (k < 80 ? 2.56 : .64)); }
}
'''
FIT['Hemp'] = dict(move=EASE)
# The cheek on the person's right turns grey towards the ear (green to red .65, .4 beside it). Give it the cheek's hue at the
# same luminance, on both charts, clear of the ear and the hair.
CHEEK = '''
float side = smoothstep(3.8, 5.2, -Rest.x) * smoothstep(1.5, 3, Rest.y) * smoothstep(137, 139, Rest.z) * (1 - smoothstep(145.5, 148, Rest.z))
           * smoothstep(.15, .5, Msk.r) * (1 - saturate(2 * Msk.b)) * smoothstep(.05, .1, c.r);
float3 warm = float3(1, .47, .31), luma = float3(.2126, .7152, .0722);
c = lerp(c, warm * dot(c, luma) / dot(warm, luma), .75 * side * smoothstep(.48, .62, c.g / max(c.r, .001)));
'''
FIT['Orchard'] = FIT['Orchard_Face'] = dict(paint=CHEEK)
# At noon the sun came in under the brim and blew out a hard patch on the chin of a shaded face. Let the brim reach 4.5 cm further
# on that side. The same move evens the knobs that hung from the lower edge of the rim.
BRIM = '''
float reach = length(Rest.xy);
[branch] if (reach > 12 && Rest.z > 139 && Rest.z < 158) {
    // Change of the lower edge in cm, a row every 2 degrees from the back over the person's right.
    static const float knob[180] = {
        -0.03, -0.13, 0.08, 0.07, 0.13, 0.19, 0.19, 0.21, 0.15, 0.17, 0.13, 0.07, 0.07, -0.45, -0.11,
        0.14, 0.23, 0.25, 0.22, 0.17, 0.2, 0.08, -0, -0.02, -0.08, 0.02, -0.04, 0.12, 0.07, 0.14,
        0.21, 0.17, 0.18, 0.32, 0.17, 0.19, -0.03, 0.05, 0.02, -0.08, -0.05, 0.04, 0.01, 0.05, -0.01,
        -0.02, -0.08, -0.08, 0.03, 0.01, -0.08, -0.05, -0.18, -0.24, -0.35, -0.12, 0.09, 0.16, 0.17, -0.02,
        -0.12, -0.19, -0.28, -0.13, 0.06, 0.16, 0.11, 0.1, -0.02, 0.01, 0.01, 0.01, -0.06, -0.11, -0.03,
        -0.08, -0.11, -0.19, -0.17, -0.12, -0.02, -0.06, -0.1, -0.09, -0.22, -0.16, -0.2, -0.11, 0, 0.04,
        0.04, -0.2, -0.19, -0.2, -0.13, -0.15, -0.11, -0.12, -0.1, -0.09, -0.1, -0.13, -0.08, -0.01, -0.02,
        0.06, -0.21, -0.2, -0.27, -0.03, -0.11, -0.1, -0.06, -0.2, -0.18, -0.14, 0.04, -0.04, 0.09, 0.18,
        0.12, -0.09, -0.42, 0, 0.02, -0.03, -0.39, 0.16, 0.16, 0.09, -0.17, 0.12, 0.17, -0.07, -0.24,
        -0.27, 0, 0.11, 0.04, 0.06, 0, -0.12, -0.05, -0.13, 0.16, 0.12, 0.07, 0.12, 0.04, 0.15,
        0.11, 0.07, 0.07, 0.05, 0.03, 0.09, 0.12, 0.11, 0.06, 0.07, 0.01, -0.12, -0.14, -0.2, 0.16,
        0.52, 0.49, 0.25, 0.21, 0.13, 0.05, 0.02, 0.05, 0.02, 0.06, 0.07, 0.08, 0.04, 0.03, -0.14};
    float turn = atan2(Rest.x, Rest.y), at = frac(turn / 6.2831853 + .5) * 180;
    int k = (int)at % 180;
    float lower = 1 - smoothstep(-.6, .9, Rest.z - (147.394 + 6.644 * cos(turn) + 0.467 * sin(turn)));
    o += float3(Rest.xy / reach * 4.5 * smoothstep(12, 21, reach) * saturate(cos(turn + .5)), lerp(knob[k], knob[(k + 1) % 180], frac(at)) * lower * smoothstep(17.5, 19, reach));
}
'''
FIT['Orchard']['move'] = BRIM
# Skin showed between the trouser hem and the wrapped shin. Tuck it under the trousers' brown.
SHIN = '''
float gap = smoothstep(18, 18.6, Rest.z) * (1 - smoothstep(25, 27, Rest.z));
'''
FIT['Orchard']['paint'] = CHEEK + SHIN + 'c = lerp(c, float3(.022, .015, .011), gap); r = lerp(r, .85, gap);\n'
FIT['Orchard']['mask'] = SHIN + 'm *= 1 - gap;\n'
# The side hair ended in blunt black clumps and loose bits below the ears. Let each strand thin out by itself.
FIT['Hair'] = dict(cut='''
float strand = frac(sin(floor(Main.x * 420) * 12.9898) * 43758.5453);
float side = smoothstep(-8.6, -7.6, Rest.y) * smoothstep(5.5, 6.5, abs(Rest.x));
a *= lerp(1, smoothstep(-.9, 1.3, Rest.z - 139.9 - 2.2 * (strand - .5)), side);
''')
# The knobs still catch the low sun through their own normals. Point the lower rim outward and down as an even roll would.
FIT['Orchard']['bend'] = '''
float reach = length(Rest.xy), turn = atan2(Rest.x, Rest.y);
float lower = 1 - smoothstep(-.3, .9, Rest.z - (147.394 + 6.644 * cos(turn) + 0.467 * sin(turn)));
float3 even = normalize(float3(Rest.xy / max(reach, 1) * smoothstep(17.5, 21, reach), -.6));     // bind axes, then the tilt of the head
even = even.x * float3(0.996, 0.07, -0.052) + even.y * float3(-0.057, 0.977, 0.207) + even.z * float3(0.066, -0.203, 0.977);
n = normalize(lerp(n, Side * even.x + Ahead * even.y + Up * even.z, .85 * lower * smoothstep(17, 18.5, reach) * step(139, Rest.z) * step(Rest.z, 158)));
'''
