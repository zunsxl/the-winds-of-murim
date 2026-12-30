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
# Light and cool shade are painted into the delivered face, so by day it is grey brown beside the hands. Fitted as a smooth curve over
# the head on both charts (diag/D/even.py), part of it is taken out. Pores, freckles and the folds of the smile stay.
CHEEK = '''{
    float3 q = Rest - float3(1.03, 7.1, 147), p = (q - float3(0, -3, -2)) / float3(7, 7, 9);
    float skin = smoothstep(.15, .5, Msk.r) * (1 - saturate(2 * Msk.b));
    // The mask has a hole in the middle of the right cheek.
    skin = max(skin, smoothstep(3, 4.5, -q.x) * smoothstep(-6, -5, q.y) * smoothstep(-8, -6.5, q.z) * (1 - smoothstep(-1.2, -.2, q.z)) * (1 - smoothstep(.3, .7, Msk.b)));
    float zone = skin * smoothstep(-14, -11.5, q.z) * (1 - smoothstep(6.5, 9, q.z)) * smoothstep(-9.5, -6.5, q.y);
    [branch] if (zone > 0) {
        float3 lit = float3(-1.37, -2.39, -3.02) + float3(-0.01, 0.176, 0.19) * p.z + float3(-1.83, -1.52, -1.51) * p.z * p.z + float3(-0.933, -0.801, -0.774) * p.z * p.z * p.z
        + float3(0.76, 0.695, 0.556) * p.y + float3(-0.052, -0.005, -0.06) * p.y * p.z + float3(-0.581, -0.603, -0.624) * p.y * p.z * p.z + float3(0.197, 0.318, 0.491) * p.y * p.y
        + float3(-0.639, -0.744, -0.786) * p.y * p.y * p.z + float3(-0.436, -0.476, -0.41) * p.y * p.y * p.y + float3(0.37, 0.239, 0.159) * p.x + float3(0.356, 0.33, 0.518) * p.x * p.z
        + float3(1.67, 1.84, 2.05) * p.x * p.z * p.z + float3(0.231, 0.36, 0.434) * p.x * p.y + float3(0.055, 0.258, 0.281) * p.x * p.y * p.z + float3(-0.478, -0.379, -0.18) * p.x * p.y * p.y
        + float3(-0.253, -0.114, 0.025) * p.x * p.x + float3(-1.41, -1.72, -1.82) * p.x * p.x * p.z + float3(0.214, 0.321, 0.52) * p.x * p.x * p.y + float3(0.079, 0.084, 0.113) * p.x * p.x * p.x;      // log of the painted light
        c *= lerp(1, exp(clamp(0.7 * (log(float3(0.43, 0.175, 0.105)) - lit), -1.1, .3)), zone);
    }
    // What is left on the person's right cheek: a violet patch behind the fold of the smile and a pale streak before the ear.
    // Correction in log colour, by the angle round the head and the height.
    float turn = degrees(atan2(-q.x, q.y + 7));
    float side = skin * smoothstep(26, 40, turn) * (1 - smoothstep(100, 114, turn)) * smoothstep(-9, -7, q.z) * (1 - smoothstep(.2, 1.8, q.z)) * smoothstep(-7.5, -5.5, q.y);
    [branch] if (side > 0) {
        static const float3 left[168] = {
        float3(0.3, 0.23, 0.28), float3(0.53, 0.5, 0.57), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.37, 0.33, 0.3), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.38, 0.37, 0.34), float3(0.2, 0.14, 0.14), float3(0.33, 0.23, 0.22), float3(0.59, 0.43, 0.35), float3(0.6, 0.58, 0.46), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.12, 0.11, 0.1), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.6, 0.6, 0.6), float3(0.59, 0.6, 0.6), float3(0.36, 0.3, 0.3), float3(0.43, 0.26, 0.16), float3(0.46, 0.24, 0.1), float3(0.57, 0.36, 0.21), float3(0.6, 0.51, 0.37),
        float3(0.6, 0.6, 0.51), float3(0.6, 0.6, 0.56), float3(0.6, 0.6, 0.55), float3(0.23, 0.18, 0.15), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.5, 0.37, 0.3), float3(0.34, 0.15, 0.02), float3(0.41, 0.21, 0.07), float3(0.56, 0.34, 0.19),
        float3(0.6, 0.44, 0.29), float3(0.6, 0.52, 0.36), float3(0.6, 0.56, 0.4), float3(0.38, 0.27, 0.2), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.6, 0.6, 0.6), float3(0.55, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.48, 0.38, 0.3), float3(0.38, 0.21, 0.1), float3(0.5, 0.31, 0.18), float3(0.6, 0.42, 0.26),
        float3(0.6, 0.5, 0.32), float3(0.6, 0.59, 0.41), float3(0.6, 0.6, 0.46), float3(0.51, 0.34, 0.25), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.27, 0.28, 0.28), float3(0.02, 0.01, 0.03), float3(0.25, 0.25, 0.24), float3(0.35, 0.26, 0.19), float3(0.49, 0.34, 0.23), float3(0.6, 0.49, 0.36), float3(0.6, 0.58, 0.4),
        float3(0.6, 0.6, 0.5), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.54), float3(0.03, 0.02, 0.01), float3(0, 0, 0), float3(0, 0, 0),
        float3(-0.14, -0.17, -0.17), float3(-0.36, -0.38, -0.37), float3(-0.08, -0.06, -0.05), float3(0.33, 0.29, 0.27), float3(0.6, 0.6, 0.54), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.13, 0.07, 0.05), float3(0, 0, 0), float3(0, 0, 0),
        float3(-0.16, -0.15, -0.16), float3(-0.28, -0.24, -0.23), float3(-0.01, 0.03, 0.09), float3(0.47, 0.51, 0.57), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.16, 0.09, 0.06), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.29, 0.43, 0.44), float3(0.4, 0.57, 0.6), float3(0.58, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.06, 0.03, 0.02), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.45, 0.27, 0.18), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.58, 0.37),
        float3(0.6, 0.53, 0.33), float3(0.56, 0.33, 0.21), float3(0.13, 0.08, 0.05), float3(0.01, 0, 0), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0),
        float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.6, 0.6, 0.6), float3(0.11, 0.1, 0.12), float3(0, 0, 0),
        float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0), float3(0, 0, 0)};
        float2 at = clamp(float2((turn - 18) / 7.5385, (q.z - -9) / 1.0455), 0, float2(12.999, 10.999));
        int2 i = (int2)at; at -= i; int k = i.y * 14 + i.x;
        c *= exp(0.7 * side * lerp(lerp(left[k], left[k + 1], at.x), lerp(left[k + 14], left[k + 15], at.x), at.y));
    }
}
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
# In the middle of the right cheek the normals dip away from the lamp and back. Blue sky light showed there like a bruise. The
# dip is taken out: the difference to a smooth curve through the normals round it, as a small turn in any pose of the head.
DENT = '''{
    float3 q = Rest - float3(-5.514, 7.365, 142.190);
    float near = 1 - smoothstep(1.9, 3.3, length(q * float3(.6, 1, 1)));
    [branch] if (near > 0) {
        float3 d = float3(0.187, 0.245, 0.152) + float3(0.005, -0.020, 0.131) * q.y + float3(0.171, 0.118, 0.028) * q.z
              + float3(-0.075, -0.064, -0.008) * q.y * q.y + float3(0.083, 0.042, -0.049) * q.y * q.z + float3(-0.032, -0.036, -0.026) * q.z * q.z
              + float3(-0.012, -0.000, -0.007) * q.y * q.y * q.y + float3(0.014, -0.009, -0.021) * q.y * q.y * q.z
              + float3(-0.025, -0.011, -0.025) * q.y * q.z * q.z + float3(-0.016, -0.008, 0.003) * q.z * q.z * q.z;
        n = normalize(n + near * (Side * d.x + Ahead * d.y + Up * d.z));
    }
}'''
FIT['Orchard']['bend'] += DENT
# ---- closed lids
# On a closed eye the dark rim and crease of the open one stay behind as an almond in the middle of the lid. As the lid shuts, give
# it one skin colour and an even curve, and one dark line where the lashes of both lids meet. Nothing changes on an open eye.
LIDS = '''
// Closed lids. x across, h above the edge of the upper lid, l below that of the lower one, on the open eye in bind cm.
float lid = 0, lash = 0; float3 round = float3(0, 1, 0);
[branch] if (Shut > .01) {
    static const float3 eye[2] = {float3(4.264, 6.893, 147.066), float3(-2.200, 7.314, 146.932)};
    static const float4 upper[2] = {float4(0.020, -0.167, 0.008, 0.257), float4(-0.040, -0.184, 0.055, 0.260)}, lower[2] = {float4(0.058, 0.130, -0.007, -0.347), float4(-0.062, 0.077, 0.164, -0.300)};
    static const float2 ends[2] = {float2(-1.370, 1.290), float2(-1.490, 1.170)};
    static const float drop[2] = {0.52, 0.49};      // cm that the edge comes down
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
c = lerp(c, float3(0.222, 0.090, 0.053), .8 * lid);
c = lerp(c, float3(.016, .011, .009), .93 * lash);
r = lerp(r, .62, max(lid, lash));
}'''
SHUT_BEND = '{' + LIDS + '''
n = normalize(lerp(n, Side * dot(float3(0.996, -0.057, 0.066), round) + Ahead * dot(float3(0.070, 0.977, -0.204), round) + Up * dot(float3(-0.052, 0.208, 0.977), round), .85 * lid));
}'''
_face = dict(FIT.get('Orchard_Face', {}))
FIT['Orchard_Face'] = dict(_face, paint=_face.get('paint', '') + SHUT_PAINT, bend=_face.get('bend', '') + SHUT_BEND)
