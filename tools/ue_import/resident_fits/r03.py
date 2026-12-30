# 03 Shipwright
# Hair: grey and black strands of the beard average into hard stripes at street distance. Ease them towards each lock's own share of grey.
OWN = {'Hair': dict(GreyBlend=.62, WhiskerEven=.55, Soft=.45, StrandVary=.05, StrandTilt=.14, Fan=.25)}
# The hair of the head lies closer together: less difference from strand to strand and less lean.
# Linen: on its outer side the band below the right knee stands 4 cm off the leg like a saucer. Draw that lip in by up to 2 cm, and its cords
# with it. The pull follows the measured gap to the trouser at each point, so the band stays closed round the calf and on top of the cloth.
# Leather: the five tar marks on the apron end in an even, airbrushed fade. Take that fade out and give the same marks, no more and
# no darker, the broken edge of tar that dried on hide. Places and sizes are those of cast/03/costume.json, in dm on the untorn panel.
WRAP = '''
        if (Rest.x < -4 && Rest.z < 34) {
        static const float3 rimAt[60] = {
            float3(-22.32, -2.16, 25.20),
            float3(-13.83, -11.19, 25.90),
            float3(-16.97, 1.53, 23.20),
            float3(-22.59, -3.65, 25.59),
            float3(-8.43, -5.90, 25.09),
            float3(-11.86, 0.50, 23.63),
            float3(-23.87, 0.16, 27.21),
            float3(-23.26, -6.96, 28.40),
            float3(-19.69, 3.12, 25.95),
            float3(-18.45, -10.48, 27.94),
            float3(-22.41, 1.81, 26.48),
            float3(-10.85, -1.35, 22.53),
            float3(-24.06, -5.39, 28.27),
            float3(-11.45, -9.80, 26.39),
            float3(-16.69, 2.49, 25.29),
            float3(-11.84, -10.26, 24.30),
            float3(-9.53, -3.53, 22.78),
            float3(-9.66, -0.96, 24.44),
            float3(-10.76, -3.37, 21.71),
            float3(-22.86, -1.18, 26.32),
            float3(-21.81, -7.50, 25.95),
            float3(-19.17, -9.45, 24.68),
            float3(-19.94, 0.74, 24.20),
            float3(-8.33, -3.04, 25.60),
            float3(-18.42, 2.84, 25.53),
            float3(-16.20, -11.00, 27.54),
            float3(-13.24, 1.61, 24.88),
            float3(-21.36, 0.69, 25.54),
            float3(-16.57, -11.18, 25.70),
            float3(-15.04, 2.10, 25.04),
            float3(-9.58, -8.14, 25.74),
            float3(-21.58, -2.38, 23.81),
            float3(-20.28, -1.20, 22.93),
            float3(-24.46, -3.82, 28.06),
            float3(-9.36, -6.04, 23.03),
            float3(-22.03, -8.42, 28.41),
            float3(-23.05, 0.99, 26.70),
            float3(-20.68, -9.07, 26.01),
            float3(-13.73, -10.81, 27.07),
            float3(-24.45, -1.71, 27.69),
            float3(-18.56, 1.23, 23.84),
            float3(-21.84, -4.79, 24.29),
            float3(-8.51, -3.37, 24.38),
            float3(-22.55, -5.82, 26.08),
            float3(-17.13, -10.61, 24.48),
            float3(-23.09, -3.87, 26.72),
            float3(-9.99, -8.50, 23.76),
            float3(-20.80, -0.44, 23.89),
            float3(-11.17, -7.99, 22.43),
            float3(-19.57, 1.44, 24.89),
            float3(-18.83, -10.40, 26.03),
            float3(-14.23, -11.12, 24.85),
            float3(-21.94, -1.05, 24.95),
            float3(-20.39, -9.56, 28.20),
            float3(-13.67, 0.27, 21.83),
            float3(-23.74, 2.06, 27.62),
            float3(-21.18, 2.67, 26.21),
            float3(-19.39, 0.07, 23.10),
            float3(-14.79, 1.43, 23.01),
            float3(-21.05, 0.11, 24.60)};
        static const float3 rimBy[60] = {
            float3(0.074, 0.242, 0.000),
            float3(-0.015, 0.004, 0.000),
            float3(-0.212, 0.328, 0.000),
            float3(1.328, -0.181, 0.000),
            float3(-0.005, 0.002, 0.000),
            float3(-0.011, -0.008, 0.000),
            float3(0.831, -0.209, 0.000),
            float3(0.128, 0.180, 0.000),
            float3(0.536, -1.180, 0.000),
            float3(0.040, 0.001, 0.000),
            float3(-0.137, -0.061, 0.000),
            float3(-0.044, -0.068, 0.000),
            float3(0.567, -0.063, 0.000),
            float3(0.001, 0.004, 0.000),
            float3(0.056, -0.261, 0.000),
            float3(-0.001, 0.001, 0.000),
            float3(-0.015, -0.018, 0.000),
            float3(0.023, 0.037, 0.000),
            float3(0.029, 0.042, -0.000),
            float3(-0.932, -0.042, -0.000),
            float3(-0.160, 0.026, 0.000),
            float3(0.017, 0.003, 0.000),
            float3(0.909, -1.743, 0.000),
            float3(-0.014, -0.026, 0.000),
            float3(0.114, -0.311, -0.000),
            float3(-0.020, 0.000, 0.000),
            float3(0.003, -0.034, 0.000),
            float3(0.227, 0.142, 0.000),
            float3(0.027, 0.000, 0.000),
            float3(-0.053, 0.180, 0.000),
            float3(-0.022, 0.013, 0.000),
            float3(-0.637, -0.224, 0.000),
            float3(0.545, 0.004, 0.000),
            float3(0.985, 0.011, 0.000),
            float3(-0.001, -0.003, 0.000),
            float3(0.069, -0.015, 0.000),
            float3(-0.826, 0.708, -0.000),
            float3(0.083, -0.013, 0.000),
            float3(0.011, -0.004, 0.000),
            float3(1.159, -0.351, 0.000),
            float3(0.547, -0.605, -0.000),
            float3(-0.093, 0.128, 0.000),
            float3(0.016, 0.020, -0.000),
            float3(0.102, -0.154, 0.000),
            float3(-0.017, -0.003, 0.000),
            float3(-1.917, 0.244, -0.000),
            float3(0.011, -0.004, 0.000),
            float3(-0.626, 0.813, 0.000),
            float3(-0.001, -0.003, 0.000),
            float3(-1.381, 2.602, 0.000),
            float3(-0.042, 0.004, 0.000),
            float3(0.005, -0.002, 0.000),
            float3(0.781, -0.166, 0.000),
            float3(-0.068, -0.002, 0.000),
            float3(-0.025, 0.066, 0.000),
            float3(1.822, -1.506, 0.000),
            float3(0.648, -0.572, 0.000),
            float3(-0.403, 0.256, 0.000),
            float3(0.093, -0.169, 0.000),
            float3(-0.086, -0.484, 0.000)};
        for (int i = 0; i < 60; ++i) o += rimBy[i] * exp(-dot(Rest - rimAt[i], Rest - rimAt[i]) / 5.76);
        }'''
FIT = {'Linen': dict(move=WRAP), 'Rope': dict(move=WRAP),
    'Leather': dict(paint='''
        if (all(abs(Detail - Main - float2(2.2828, -6.3525)) < .02)) {
            static const float3 mark[5] = {float3(1.285, 3.696, .75), float3(3.102, 2.856, .55), float3(2.304, 4.704, .85),
                                           float3(.532, 2.24, .4), float3(3.722, 4.48, .5)};
            float2 p = float2(Main.x, 1 - Main.y);
            float d = 9, rough = 0;
            for (int i = 0; i < 5; ++i) d = min(d, length(p - mark[i].xy) / mark[i].z);
            for (int k = 0; k < 3; ++k) {
                float2 q = p * (k == 0 ? 5. : k == 1 ? 11. : 23.), cell = floor(q), t = smoothstep(0, 1, q - cell), seed = float2(127.1, 311.7);
                float4 h = frac(sin(float4(dot(cell, seed), dot(cell + float2(1, 0), seed), dot(cell + float2(0, 1), seed), dot(cell + 1, seed))) * 43758.5);
                rough += (k == 0 ? .5 : k == 1 ? .3 : .2) * lerp(lerp(h.x, h.y, t.x), lerp(h.z, h.w, t.x), t.y);
            }
            float edge = d + 1.1 * (rough - .5), soft = max(.05, fwidth(edge));
            float tar = 1 - smoothstep(.72 - soft, .72 + soft, edge);
            float3 stained = float3(.3, .36, .46);
            c *= lerp(1, stained, tar) / lerp(1, stained, 1 - smoothstep(.35, .95, d));
            r *= 1 - .15 * tar;
        }''')}
