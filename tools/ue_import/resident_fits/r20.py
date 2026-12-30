# 20 Water carrier
# mask  the skin mask breaks into islands over the throat and ends below the collarbones (bind z 144). One skin down to the shirt.
# paint the painted light from the jaw to the breastbone halved around the person's own collar tone, fading out up the neck
# bend  the normal map hatches the same skin. Pits in the shirt and vest lean 60 degrees and more and turn black under the lamp.
# move  the two dents beside the shirt's edge come out, and the hollow above the breastbone gets shallower
# elbow the bent elbow ends in a flat cut. Soft blobs over the bind pose carry it to its own smoothed shape.
# The sun drew a white line along the ridge of the hand.
OWN = {'WaterCarrier': dict(HandLeast=.76, HandShine=.26)}
ELBOW = '''
        if (Rest.x < -34 && Rest.z > 110) {
        static const float3 bendAt[110] = {
            float3(-40.80, 0.67, 119.83),
            float3(-47.56, -0.20, 124.30),
            float3(-36.42, -10.90, 128.90),
            float3(-36.21, -0.87, 133.67),
            float3(-42.97, -5.76, 115.01),
            float3(-45.02, -5.78, 125.53),
            float3(-50.82, 2.09, 119.78),
            float3(-38.50, -2.43, 127.07),
            float3(-49.26, -3.52, 114.73),
            float3(-41.14, -10.22, 120.40),
            float3(-39.75, -10.54, 125.43),
            float3(-37.56, -5.33, 134.57),
            float3(-39.43, -5.18, 129.64),
            float3(-42.53, -4.16, 128.50),
            float3(-41.94, -10.33, 122.17),
            float3(-39.32, -0.73, 123.51),
            float3(-46.26, -1.30, 125.84),
            float3(-42.80, 1.94, 120.89),
            float3(-45.50, 2.98, 120.36),
            float3(-49.27, -4.10, 120.46),
            float3(-36.70, -1.77, 121.97),
            float3(-45.18, -7.46, 119.54),
            float3(-45.78, 3.38, 117.51),
            float3(-50.50, -3.30, 117.31),
            float3(-46.68, -6.42, 121.75),
            float3(-41.86, -6.73, 115.81),
            float3(-41.12, 0.73, 117.03),
            float3(-46.82, -5.58, 116.15),
            float3(-37.42, -2.38, 117.25),
            float3(-41.36, -4.25, 114.43),
            float3(-47.96, -3.11, 123.93),
            float3(-43.43, -2.38, 113.65),
            float3(-41.59, -9.04, 126.52),
            float3(-39.35, -10.45, 120.39),
            float3(-37.77, -9.36, 130.67),
            float3(-39.65, -8.60, 129.14),
            float3(-40.65, -10.49, 123.49),
            float3(-36.08, 0.49, 133.16),
            float3(-50.69, -1.37, 120.03),
            float3(-47.90, 1.81, 122.17),
            float3(-37.09, -8.74, 119.81),
            float3(-40.56, -10.87, 121.66),
            float3(-45.68, -4.52, 114.37),
            float3(-36.16, -3.13, 133.78),
            float3(-44.14, -3.44, 127.77),
            float3(-45.35, 1.42, 123.97),
            float3(-37.63, -1.95, 126.50),
            float3(-43.59, 1.91, 122.59),
            float3(-42.51, 0.56, 115.38),
            float3(-45.36, 2.49, 122.19),
            float3(-37.76, -7.91, 131.90),
            float3(-37.77, -4.91, 130.70),
            float3(-36.35, -2.33, 134.10),
            float3(-38.21, -3.02, 128.35),
            float3(-42.57, -0.03, 125.43),
            float3(-48.66, -5.09, 117.71),
            float3(-38.59, -1.88, 125.45),
            float3(-43.83, 0.97, 124.31),
            float3(-37.21, -6.79, 132.71),
            float3(-36.67, -5.47, 132.70),
            float3(-42.82, -9.70, 121.74),
            float3(-39.64, -7.27, 116.92),
            float3(-39.38, -0.44, 121.87),
            float3(-42.36, -1.27, 114.30),
            float3(-36.38, -2.29, 130.73),
            float3(-43.96, -7.26, 124.90),
            float3(-45.89, -3.21, 126.09),
            float3(-38.47, -11.25, 124.17),
            float3(-36.45, -1.81, 119.18),
            float3(-40.42, -6.28, 129.48),
            float3(-43.01, -9.31, 120.10),
            float3(-37.19, -1.15, 120.66),
            float3(-41.78, -7.61, 116.86),
            float3(-42.16, -8.50, 118.72),
            float3(-45.14, -2.50, 126.93),
            float3(-36.90, -1.86, 129.25),
            float3(-52.19, -0.40, 117.76),
            float3(-39.07, -6.63, 130.41),
            float3(-44.40, -1.76, 126.81),
            float3(-47.43, -4.56, 114.89),
            float3(-43.67, 1.59, 116.20),
            float3(-37.35, -11.01, 122.78),
            float3(-45.03, 3.03, 118.99),
            float3(-42.35, -6.35, 128.64),
            float3(-39.21, -1.98, 115.97),
            float3(-37.06, -10.00, 121.15),
            float3(-38.50, -0.60, 119.14),
            float3(-44.14, -4.98, 127.50),
            float3(-40.84, -1.28, 126.72),
            float3(-45.72, -6.72, 123.25),
            float3(-44.78, -0.22, 125.62),
            float3(-36.31, -1.02, 127.41),
            float3(-41.30, 0.45, 124.07),
            float3(-36.72, -1.66, 124.99),
            float3(-38.76, -8.60, 118.43),
            float3(-49.19, -0.42, 122.34),
            float3(-38.03, -1.61, 122.77),
            float3(-42.33, -8.89, 124.31),
            float3(-39.75, -7.71, 129.72),
            float3(-44.08, -8.33, 121.89),
            float3(-36.66, -4.09, 134.13),
            float3(-42.75, -7.97, 126.93),
            float3(-43.62, -7.13, 116.57),
            float3(-46.90, -4.68, 124.39),
            float3(-41.42, -8.02, 128.40),
            float3(-49.69, 4.24, 118.68),
            float3(-46.06, 0.56, 124.67),
            float3(-47.97, 3.35, 120.00),
            float3(-39.17, -10.09, 127.50),
            float3(-39.61, -3.73, 128.80)};
        static const float3 bendBy[110] = {
            float3(-0.154, -0.084, 0.314),
            float3(-0.092, -0.395, -0.221),
            float3(0.007, -0.008, -0.004),
            float3(-0.008, 0.003, -0.012),
            float3(-0.015, -0.066, -0.026),
            float3(0.028, 0.340, -0.041),
            float3(0.038, 0.026, -0.001),
            float3(-0.738, 0.628, -0.545),
            float3(-0.038, -0.068, -0.042),
            float3(-0.204, -0.036, 0.004),
            float3(0.079, -0.017, -0.099),
            float3(0.002, 0.001, 0.002),
            float3(-0.073, -0.182, -0.146),
            float3(0.145, -0.342, 0.180),
            float3(0.343, 0.029, 0.051),
            float3(-0.101, 0.214, -0.359),
            float3(0.080, 0.280, -0.118),
            float3(0.343, 0.324, -0.078),
            float3(-0.236, 0.085, 0.119),
            float3(-0.267, -0.592, -0.032),
            float3(0.314, -0.079, -0.291),
            float3(-0.174, -0.853, -0.210),
            float3(-0.099, 0.044, 0.119),
            float3(0.113, 0.295, 0.200),
            float3(-0.007, -0.133, 0.437),
            float3(0.002, -0.009, -0.010),
            float3(-0.091, -0.024, -0.010),
            float3(-0.140, 0.009, 0.000),
            float3(-0.056, 0.025, -0.019),
            float3(0.004, 0.022, 0.010),
            float3(0.269, 0.220, 0.528),
            float3(0.005, 0.004, 0.002),
            float3(-0.031, -0.116, -0.011),
            float3(0.049, 0.067, 0.039),
            float3(-0.002, -0.004, -0.031),
            float3(0.840, -1.035, 0.992),
            float3(-0.334, 0.099, 0.174),
            float3(0.002, -0.001, 0.004),
            float3(-0.204, -0.117, -0.029),
            float3(-0.094, 0.291, -0.157),
            float3(-0.003, 0.005, 0.001),
            float3(0.078, -0.116, -0.101),
            float3(-0.002, -0.028, -0.021),
            float3(-0.014, -0.006, -0.010),
            float3(-0.119, 0.302, -0.006),
            float3(0.082, -0.481, -0.316),
            float3(0.528, -0.651, 0.695),
            float3(-0.440, -0.246, 0.106),
            float3(0.039, 0.011, 0.000),
            float3(0.189, 0.171, -0.081),
            float3(0.029, 0.049, 0.044),
            float3(-0.072, 0.214, -0.160),
            float3(0.012, 0.001, 0.010),
            float3(0.381, -0.729, 0.837),
            float3(-0.327, 0.152, 0.082),
            float3(-0.159, -0.642, -0.536),
            float3(0.344, 0.478, -0.152),
            float3(0.174, 0.049, 0.219),
            float3(-0.043, 0.008, -0.053),
            float3(0.026, -0.029, 0.047),
            float3(-0.315, 0.009, -0.178),
            float3(0.006, 0.027, 0.012),
            float3(0.370, 0.217, -0.312),
            float3(-0.013, -0.006, -0.002),
            float3(0.139, -0.036, 0.218),
            float3(-0.084, -0.587, -0.206),
            float3(0.223, -0.021, -0.129),
            float3(0.037, -0.024, -0.004),
            float3(0.165, -0.042, 0.045),
            float3(0.063, 0.194, 0.291),
            float3(0.310, 0.184, 0.117),
            float3(-0.374, 0.153, -0.031),
            float3(-0.019, -0.062, -0.015),
            float3(-0.007, -0.012, -0.048),
            float3(-0.506, 0.351, 0.169),
            float3(-0.016, 0.037, -0.254),
            float3(0.008, -0.007, -0.008),
            float3(0.429, -0.614, 0.403),
            float3(0.696, -0.790, 0.012),
            float3(0.085, 0.085, 0.063),
            float3(-0.041, -0.020, 0.001),
            float3(-0.016, 0.019, 0.006),
            float3(0.229, -0.151, -0.324),
            float3(0.111, 0.071, -0.063),
            float3(0.032, 0.003, 0.002),
            float3(-0.002, -0.022, -0.010),
            float3(0.034, -0.083, 0.027),
            float3(0.247, -0.358, -0.109),
            float3(-0.297, -0.077, -0.057),
            float3(0.133, 0.302, 0.264),
            float3(0.058, -0.237, 0.062),
            float3(-0.095, 0.108, -0.552),
            float3(0.251, -0.576, -0.126),
            float3(0.404, 0.233, -0.181),
            float3(-0.003, -0.015, -0.006),
            float3(0.230, 0.159, 0.372),
            float3(-0.339, -0.255, 0.753),
            float3(-0.151, 0.376, -0.100),
            float3(-1.314, 1.347, -1.271),
            float3(0.066, 0.378, 0.386),
            float3(-0.002, 0.009, -0.009),
            float3(0.035, 0.204, -0.162),
            float3(0.035, 0.163, 0.069),
            float3(0.358, -0.067, -0.802),
            float3(0.243, -0.156, 0.299),
            float3(-0.052, -0.041, -0.071),
            float3(-0.190, 0.448, 0.089),
            float3(0.131, 0.082, 0.195),
            float3(-0.158, 0.200, -0.011),
            float3(-0.337, 0.683, -0.481)};
        for (int i = 0; i < 110; ++i) o += .6 * bendBy[i] * exp(-dot(Rest - bendAt[i], Rest - bendAt[i]) / 2.89);
        }'''
FIT = {'Hemp': dict(move='''
        // The sash's knot and tail stand 2 to 4 cm off the apron. Flatten the loop and let the tail fall back against the cloth.
        float2 chart = Detail - Main;
        if (Rest.x > 4 && Rest.y > 8 && (all(abs(chart - float2(2.28, -6.35)) < .05) || all(abs(chart - float2(1.44, -1.63)) < .05))) {
            float fall = 1 - smoothstep(72, 93, Rest.z);
            o = float3(-.8 * fall, -1.8 * fall - .4 * max(0, Rest.y - 15.5) * smoothstep(92, 98, Rest.z), 0);
        }'''),
    'WaterCarrier': dict(
    mask='''
        float cloth = max(max(W.r, W.g), W.b);     // the graph hands over three channels here
        float open = smoothstep(132, 135, Rest.z) * (1 - smoothstep(158, 161, Rest.z)) * (1 - smoothstep(9, 11, abs(Rest.x)));
        float bare = (1 - smoothstep(.06, .38, cloth)) * (1 - smoothstep(.3, .7, m.b));
        m.r = max(m.r, open * bare * smoothstep(.36, .46, 1 - D.g / max(D.r, .002)) * smoothstep(.01, .03, D.r));''',
    paint='''
        float open = smoothstep(132, 135, Rest.z) * (1 - smoothstep(150, 155, Rest.z)) * (1 - smoothstep(9, 11, abs(Rest.x)));
        float3 tone = float3(.355, .133, .070);
        c = lerp(c, tone * pow(max(c / tone, .001), .5), open * Msk.r);''',
    bend='''
        float open = smoothstep(132, 135, Rest.z) * (1 - smoothstep(150, 155, Rest.z)) * (1 - smoothstep(9, 11, abs(Rest.x)));
        n.xy *= 1 - .65 * open * Msk.r;
        float2 slope = n.xy / max(n.z, .2);
        float trunk = smoothstep(98, 102, Rest.z) * (1 - smoothstep(20, 26, abs(Rest.x)));
        n.xy *= rsqrt(1 + trunk * (9 * W.x + 2 * W.z) * dot(slope, slope));
        // In the dents and the knot of the collar the mesh leans as well. Let them face forward like the cloth around them.
        float near = min(distance(Rest, float3(-6.6, 10, 142.2)), distance(Rest, float3(-5.4, 11.4, 138.2)));
        float w = W.x * max(.8 * (1 - smoothstep(.6, 1.8, near)), .55 * (1 - smoothstep(.8, 2.2, distance(Rest, float3(5, 10.2, 143.2)))));
        float3 face = float3(-.1, .93, .35);
        float3 px = ddx(Rest), py = ddy(Rest);
        float2 ux = ddx(Main), uy = ddy(Main);
        float det = ux.x * uy.y - ux.y * uy.x;
        if (w > .01 && abs(det) > 1e-14) {
            float3 along = normalize((px * uy.y - py * ux.y) / det), down = normalize((py * ux.x - px * uy.x) / det);
            float2 lean = float2(dot(face, along), dot(face, down));
            n = normalize(lerp(n, float3(lean, sqrt(saturate(1 - dot(lean, lean)))), w));
        }''',
    move=ELBOW + '''
        // The notch behind the shirt's edge drops 1.3 cm. Bring only what lies under the surrounding cloth up to it.
        float d = length(Rest.xz - float2(-5.8, 141.9)), b = distance(Rest, float3(-5.4, 11, 138.2));
        o.y += .9 * clamp(9.9 + .25 * (142 - Rest.z) - Rest.y, 0, 1.5) * (1 - smoothstep(1.1, 1.8, d)) * smoothstep(7.8, 8.3, Rest.y);
        o += float3(-.1, .93, .35) * .3 * exp(-b * b / .8);
        // The sun grazes the hollow above the breastbone and its shadow breaks into grain. Make the hollow shallower.
        float3 h = (Rest - float3(.9, 6, 144.2)) / float3(1.9, 2.5, 2.2);
        o.y += .35 * exp(-dot(h, h));''')}
