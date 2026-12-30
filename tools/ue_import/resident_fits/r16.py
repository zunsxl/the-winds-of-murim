"""Caravan escort."""
FIT = {
    # The front of the cape has one pit whose wall faces away from every light and read as a black hole. Shade it as a shallow fold.
    'Hemp': dict(move='''
        float2 s = Rest.xz - float2(31.3, 135.4);      // a 9 mm hollow that held its own shadow by day
        o = float3(.34, .94, 0) * .75 * exp(-dot(s, s) / 9) * smoothstep(-2, 1, Rest.y) * step(abs(Detail.x - Main.x + 15.24), .1);
        // Skirt: a fold just below the belt threw a stair of small square shadows on itself. Let it hang 13 mm fuller.
        s = (Rest.xz - float2(6.5, 94)) / float2(4, Rest.z > 94 ? 4 : 25);
        o.y += 1.3 * exp(-dot(s, s)) * smoothstep(8, 11, Rest.y) * step(Rest.z, 104);
        // Cape near its front hem: the same small square shadow by day.
        s = (Rest.xz - float2(7.7, 118.5)) / float2(3.5, Rest.z > 118.5 ? 3 : 8);
        o.y += .6 * exp(-dot(s, s)) * smoothstep(7, 9, Rest.y) * step(abs(Detail.x - Main.x + 15.24), .1);
        // The corner of the cape by the sword hand left a white sliver of paving. Let it reach the wrist.
        o += float3(1.2, .2, -.5) * exp(-dot(Rest - float3(23.5, 9, 110.8), Rest - float3(23.5, 9, 110.8)) / 9) * step(abs(Detail.x - Main.x + 15.24), .1);''', bend='''
        float w = .75 * (1 - smoothstep(3, 9, length(Rest.xz - float2(27, 128)))) * smoothstep(0, 3, Rest.y)
                * step(abs(Detail.x - Main.x + 15.24), .1);
        float3 q = (Rest - float3(27, 6.7, 128)) * .1;
        float3 d = normalize(float3(.5219, .8526, -.0508) + float3(.0258, -.0139, .0494) * q.x + float3(-.1074, .0488, -.1213) * q.z
                 + float3(-.0058, .0087, .0038) * q.x * q.z + float3(-.0935, .0476, .0885) * q.x * q.x + float3(-.0484, .0098, -.0175) * q.z * q.z);
        n = normalize(lerp(n, normalize(Side * d.x + Ahead * d.y + Up * d.z + float3(n.xy * .4, 0)), w));
        // The hollow 8 cm above it, which `move` fills.
        w = .65 * (1 - smoothstep(3, 8, length(Rest.xz - float2(30.5, 135.5)))) * smoothstep(-2, 1, Rest.y) * step(abs(Detail.x - Main.x + 15.24), .1);
        q = (Rest - float3(27.2, 4.3, 135.8)) * .1;
        d = normalize(float3(.405, .8981, -.1484) + float3(.0277, -.0071, 0) * q.x + float3(-.197, .0597, -.04) * q.z
          + float3(.0389, -.0103, -.0615) * q.x * q.z + float3(-.1215, .058, .1025) * q.x * q.x + float3(-.0616, .0043, .0383) * q.z * q.z);
        n = normalize(lerp(n, normalize(Side * d.x + Ahead * d.y + Up * d.z + float3(n.xy * .4, 0)), w));
        // The rest of the cape: dark blots where a fold leans away from the sun or the lamp. Softer folds, leaning less.
        w = step(abs(Detail.x - Main.x + 15.24), .1) * smoothstep(-5, -1, Detail.x) * smoothstep(107, 110, Rest.z);      // the cape's own chart, fading over the shoulder
        q = Rest - float3(38.7, 4.1, 133.5); float3 p = Rest - float3(24, 7.9, 119.4);
        n = normalize(float3(n.xy * (1 - w * max(.25, .75 * max(exp(-dot(q, q) / 16), exp(-dot(p, p) / 10)))), n.z));
        n = normalize(n + Up * (.9 * w * max(0, .12 - dot(n, Up))));
        // On the skirt the added folds stood too steep and drew black blots at night. A third as deep there.
        n = normalize(float3(n.xy * (1 - .7 * (1 - smoothstep(86, 98, Rest.z)) * smoothstep(30, 36, Rest.z)), n.z));
        // Skirt: under the high lamp the lower sides of the folds went black in blots. Cloth that leans to the ground leans less.
        float h = dot(n, Up);
        n = normalize(n + Up * (.65 * max(0, -.05 - h) * (1 - smoothstep(98, 103, Rest.z)) * smoothstep(20, 30, Rest.z)));'''),
    # The upper half of the cream collar ends in a square corner 6 mm above the lower half. Slope it down to meet it.
    'Linen': dict(move='''
        o = float3(0, 0, -.62) * (1 - smoothstep(2, 4.2, Rest.x)) * step(1, Rest.x) * smoothstep(151.6, 153.2, Rest.z)
          * step(4.5, Rest.y) * step(-.35, Detail.x) * step(Detail.x, -.03);'''),
    # A corner of the collar beside the neck was painted dark. The dye of the collar round it.
    'Escort': dict(paint='c = lerp(c, float3(.12, .1, .07), .85 * (1 - smoothstep(1.2, 2.2, distance(Rest, float3(-6.8, .8, 156.2)))) * smoothstep(.2, .6, max(W.x, W.y)));'),
    # At night the ground-facing underside of the brows joined them in one dark band over the nose. It faces ahead a little more.
    'Escort_Face': dict(bend="""
    float under = smoothstep(.05, .6, -Up.z) * (1 - smoothstep(2, 3.4, abs(Rest.x - .1))) * smoothstep(164.8, 165.4, Rest.z) * (1 - smoothstep(167.2, 168.0, Rest.z)) * step(5, Rest.y);
    n = normalize(lerp(n, normalize(Ahead + .2 * Up), 0.5 * under));"""),
}
