"""10 Customs scribe. Both side locks end in one tapered point instead of a comb, and the stray strands beside them go."""
# The thin-lock filter left part coverage beside the cheek, which showed as rows of dots at night. The outline below replaces it.
# The seal mirrored the bright window like glass, and the hands shone like wax. Loosely laid hair shows more of its strands.
OWN = {'Hair': dict(Dark=.55, StrandVary=.5, StrandTilt=.45, F0=.016),
       'Ceramic': dict(Coat=.08, CoatRough=.5, Gloss=1.6, F0=.02),
       'Scribe': dict(HandLeast=.72, HandShine=.36)}

# One row per station from the tip up: height, front and rear edge (y), middle and half width across (x), corner limit (y + |x|).
HAIR = """
            // The outline of one side lock in the bind pose, by height. Rows 0 to 6 are the left lock, 7 to 13 the right one.
            static const float Z[7] = {143, 144.5, 146, 148, 150, 152, 153.5};
            static const float H[7] = {.12, .6, 1, 1.3, 1.8, 5, 9};
            static const float4 K[14] = {
                float4(2.6, 3.27, 7, 11), float4(3.75, 3.04, 7.45, 11.7), float4(4.85, 2.65, 7.7, 12.52), float4(6, 2.45, 7.55, 13.28),
                float4(6.95, 2.55, 7.3, 14.05), float4(8.2, 2.6, 6.7, 16), float4(9.05, 2.6, 6, 18),
                float4(4.5, 4.6, 5.5, 10.2), float4(4.95, 3.8, 5.85, 10.9), float4(5.4, 2.95, 6, 11.42), float4(6.2, 2, 5.75, 11.77),
                float4(7.25, 1.6, 5.45, 12.4), float4(8.45, 1.3, 5.2, 14.5), float4(9.2, 1, 5, 17)};
            float x = abs(Rest.x), y = Rest.y, z = Rest.z;
            bool brow = Main.x >= 3104. / 4096. && Main.y >= .75;
            [branch] if (x > 3.5 && y > (Rest.x > 0 ? 1.5 : 1.2) && y < 9.6 && z < 153.4 && !brow) {
                int row = Rest.x > 0 ? 0 : 7;
                float4 k = K[row]; float wide = H[0];
                float h = Rest.x > 0 ? z - .2 * (1 - smoothstep(145, 148, z)) : z;      // the left tip has no cards further down
                // Strands beside each other end at different heights, so the tip frays like hair.
                float u = Main.x * 4096;
                h -= (Rest.x > 0 ? 1 : .6) * (.5 + .5 * sin(u / 29 + 1.3 * sin(u / 67))) * (1 - smoothstep(144.5, 149, z));
                [unroll] for (int j = 0; j < 6; ++j) {
                    float t = saturate((h - Z[j]) / (Z[j + 1] - Z[j]));
                    if (h >= Z[j]) { k = lerp(K[row + j], K[row + j + 1], t); wide = lerp(H[j], H[j + 1], t); }
                }
                float front = (k.x - y) * .88, rear = (y - k.y) * .88;
                float inside = min(min(front, rear), min((wide - abs(x - k.z)) * .9, (k.w - y - x) * .7));
                float use = 1 - smoothstep(152, 153.4, z);
                if (rear < front) use *= 1 - (Rest.x > 0 ? smoothstep(150.9, 151.5, z) : smoothstep(149, 150.5, z));       // the hair above the ear stays
                // Fill the tip, and further up only the edges, so that the strands above keep their look without a step.
                float solid = smoothstep(0, .12, inside) * max((1 - smoothstep(.4, 1, min(front, rear))) * (1 - smoothstep(150.5, 152.5, z)), 1 - smoothstep(148.5, 152, z));
                a = lerp(a, max(a, solid) * smoothstep(-.05, .05, inside), use);
            }"""
# The vest swells out behind the arm. Ease its shoulder in, and with it all that lies under or on it.
SHOULDER = '''float far = length((Rest - float3(-17, -7, 129)) / float3(1, 1, 1.15)) / 20; o.x = 1.6 * pow(1 - saturate(far * far), 2);'''

FIT = {
    'Hair': dict(cut=HAIR),
    # The normals along the free edge of the wrap skirt point into the cloth, which drew a black line down her back. Turn them out.
    'Linen': dict(move=SHOULDER, bend="""
            [branch] if (all(abs(Detail - Main - float2(4.11, -4.14)) < .03) && Main.x > 12.09 && Main.x < 12.14 && Rest.y < -5 && Rest.z < 75) {
                float3 away = normalize(Side * -.6 + Ahead * -.7 + Up * .3);
                n = away.z > 0 ? -away : away;      // the engine turns the normal of a back face round by itself
            }"""), 'Rope': dict(move=SHOULDER), 'Hemp': dict(move=SHOULDER),
    # Broken relief: a hard crease like a scar on the left upper sleeve, and a dark ragged notch where the right one enters the vest.
    'Scribe': dict(move=SHOULDER, bend="""
            float scar = 1 - smoothstep(1.5, 3.5, distance(Rest, float3(22.4, .4, 129.6)));
            float notch = 1 - smoothstep(2.6, 4.5, distance(Rest, float3(-20.2, -3.2, 133.8)));
            n = lerp(n, float3(0, 0, 1), max(.8 * scar, .95 * notch));""",
                   paint="""
            // The hairpin showed again in splinters where it enters the bun. From there on it is as dark as the hair.
            float pin = smoothstep(-4.1, -3.9, Rest.x) * (1 - smoothstep(-1.5, -.5, Rest.x)) * (1 - smoothstep(1.2, 1.7, distance(Rest.yz, float2(-6.3, 162.2))));
            c = lerp(c, float3(.012, .011, .010), pin); r = lerp(r, .8, pin);"""),
}
