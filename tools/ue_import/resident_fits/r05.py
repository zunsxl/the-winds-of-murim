"""05 Tea factor. A clean neckline and one tone of linen at the collar, and a straight seam between cuff and piping."""
# Fewer single strands catch the lamp over her right temple when they all lean more alike.
# The polish of the jar threw a white bar under the lamp.
OWN = {'Hair': dict(StrandTilt=.12, Fan=.2), 'Lacquer': dict(Gloss=1.7, Coat=.08, CoatRough=.5, F0=.025)}

# Distance in cm from the drawn neckline, positive on the skin, along the fold that the shirt really has.
EDGE = """
            static const float H[8] = {128.64, 129.6, 131, 132.5, 134.4, 135.4, 136.7, 138};
            static const float L[8] = {-.76, -1.28, -1.97, -2.97, -4.33, -4.83, -5.4, -5.9};
            static const float R[8] = {-.76, -.2, .75, 2, 3.45, 4.1, 4.6, 4.9};
            float left = L[0], right = R[0];
            [unroll] for (int j = 0; j < 7; ++j)
                if (Rest.z >= H[j]) {
                    float t = saturate((Rest.z - H[j]) / (H[j + 1] - H[j]));
                    left = lerp(L[j], L[j + 1], t); right = lerp(R[j], R[j + 1], t);
                }
            float s = min(min(Rest.x - left, right - Rest.x) * .8, (Rest.z - 128.64) * .7);
            float use = step(2, Rest.y) * smoothstep(127, 127.6, Rest.z) * (1 - smoothstep(136, 136.8, Rest.z));
"""
FIT = {
    # Two flat bundles of strands hang across each ear and stop short, like black bars.
    'Hair': dict(cut="""
            if (abs(Rest.x) > 7.3 && Rest.y > 2.2 && Rest.y < 4.2) a *= smoothstep(145.3, 146, Rest.z);
            // The second row of locks at her left temple stuck out below the first like a snag. Trim it to one hairline.
            if (Rest.x > 4.9 && Rest.z > 147.7 && Rest.z < 149.9)
                a *= 1 - smoothstep(-.02, .12, Rest.y - 8.87 - .567 * (Rest.z - 147.86));"""),
    'TeaFactor': dict(
    mask="""
            // The skin mask breaks into patches below the ears, and its rim drew a pale line behind the jaw. One skin from ear to neck.
            float bare = smoothstep(.04, .07, D.r) * (1 - smoothstep(.42, .48, D.b / max(D.r, 1e-3)));
            bare *= smoothstep(134, 135, Rest.z) * (1 - smoothstep(149, 151, Rest.z)) * step(abs(Rest.x), 11);
            m = lerp(m, float3(1, 0, 0), bare);
            [branch] if (abs(Rest.x) < 7 && Rest.z > 127 && Rest.z < 137) {""" + EDGE + """
                m.r = lerp(m.r, smoothstep(-.03, .03, s), use * (1 - smoothstep(.35, .5, abs(s))));
            }""",
    paint="""
            [branch] if (abs(Rest.x) < 9 && Rest.z > 122 && Rest.z < 142) {
                // The linen changes its tone in a step across each shoulder. Bring the paler, bluer piece to that of the shirt.
                float pale = smoothstep(.54, .61, c.b / max(c.r, 1e-3)) * step(c.g, c.r) * (1 - Msk.r);
                c *= lerp(1, float3(.737, .712, .61), pale);""" + EDGE + """
                // A shadow painted along that step goes with it. The folds themselves are modelled and keep their own.
                float cloth = step(.45, c.b / max(c.r, 1e-3)) * step(c.g, c.r) * (1 - Msk.r);
                c = lerp(c, float3(.135, .113, .070), .85 * use * cloth * (1 - smoothstep(2.4, 3.4, -s)));
                // Burnt and white flecks lie along the neckline. Carry the linen and the skin on to the fold from either side.
                float3 linen = float3(.135, .113, .070), skin = float3(.62, .295, .182);
                float shade = (1 - smoothstep(131.9, 133.6, Rest.z)) + .35 * smoothstep(134.5, 136.8, Rest.z);
                if (Rest.x < (left + right) * .5) skin = lerp(float3(.066, .031, .019), skin, saturate(shade));
                skin = lerp(float3(.49, .21, .14), skin, smoothstep(129, 131.5, Rest.z));
                float on = smoothstep(-.03, .03, s);
                float3 clean = lerp(linen, skin, on);
                float reach = use * (s > 0 ? 1 - smoothstep(.15, .5, s) : 1 - smoothstep(.3, .55, -s));
                c = lerp(c, clean, reach);
                r = lerp(r, lerp(.86, max(r, .62), on), reach);
            }
            // Her hairpin showed again in splinters inside the hair. From where it enters it is as dark as the hair.
            float pin = smoothstep(-4.4, -4.2, Rest.x) * (1 - smoothstep(-1, 0, Rest.x)) * (1 - smoothstep(1.3, 1.8, distance(Rest.yz, float2(-3.4, 159.8))));
            c = lerp(c, float3(.012, .011, .010), pin); r = lerp(r, .8, pin);
            // Above the belt the shirt had scorched blots, and beside the open coat strips of the old painted coat. One shirt goes on under both.
            float waist = step(9, Rest.y) * smoothstep(105, 106, Rest.z) * (1 - smoothstep(112.5, 114.5, Rest.z)) * (1 - smoothstep(9, 11, abs(Rest.x)));
            float side = (1 - smoothstep(1.5, 3, abs(Rest.x + 7.8))) * step(9, Rest.y) * smoothstep(105, 106, Rest.z) * (1 - smoothstep(116, 118, Rest.z));
            c = lerp(c, float3(.135, .113, .070), .92 * max(waist, side)); r = lerp(r, .86, max(waist, side));
            // The piping is a flat ring of 8 mm. The coarse cuff rises through it in teeth, so the cuff takes its green up to the ring's edge.
            [branch] if (abs(Rest.x) > 38 && abs(Rest.x) < 51) {
                bool his = Rest.x < 0;
                float3 p = Rest - (his ? float3(-45.5, 5.88, 113.45) : float3(44.29, 4.34, 111.56));
                float along = dot(p, his ? float3(-.942, .18, -.282) : float3(.93, .15, -.335));
                float2 ring = his ? float2(dot(p, float3(-.248, .189, .95)) / 8.2, dot(p, float3(.224, .965, -.133)) / 4.5)
                                  : float2(dot(p, float3(.298, .228, .927)) / 8.1, dot(p, float3(-.216, .962, -.167)) / 4.95);
                // Dark fray marks run round the lip of her right cuff in the picture alone. Give the lip its linen back.
                float lip = his * smoothstep(.9, 1.5, along) * (1 - smoothstep(3.9, 4.3, along)) * (1 - smoothstep(9.5, 10.5, length(p)))
                          * step(.6, c.b / max(c.r, 1e-3) + .15) * step(c.g, c.r) * (1 - Msk.r);
                c = lerp(c, max(c, float3(.135, .113, .070)), .9 * lip);
                float green = step(.8, length(ring)) * smoothstep(-1.4, -1.3, along) * (1 - smoothstep(.40, .46, along)) * (1 - Msk.r);
                c = lerp(c, float3(.0157, .0298, .0278), green);
                r = lerp(r, .82, green);
            }""",
    # The painted relief of the same torn neckline and lip leaves black grains. The folds are modelled, so the weave alone is enough.
    bend="""
            [branch] if (abs(Rest.x) < 7 && Rest.z > 127 && Rest.z < 137) {""" + EDGE + """
                n = lerp(n, float3(0, 0, 1), .85 * use * (1 - smoothstep(.5, .9, abs(s))));
            }
            [branch] if (Rest.x < -46 && Rest.x > -53 && Rest.z > 104) {
                float along = dot(Rest - float3(-45.5, 5.88, 113.45), float3(-.942, .18, -.282));
                n = lerp(n, float3(0, 0, 1), .6 * smoothstep(1.2, 1.8, along) * (1 - smoothstep(3.6, 4.2, along)) * (1 - Msk.r));
            }
            float waist = step(9, Rest.y) * smoothstep(105, 106, Rest.z) * (1 - smoothstep(112.5, 114.5, Rest.z)) * (1 - smoothstep(9, 11, abs(Rest.x)));
            float side = (1 - smoothstep(1.5, 3, abs(Rest.x + 7.8))) * step(9, Rest.y) * smoothstep(105, 106, Rest.z) * (1 - smoothstep(116, 118, Rest.z));
            n = lerp(n, float3(0, 0, 1), .8 * waist);
            n = normalize(lerp(n, normalize(Side * -.3 + Ahead * .95), .85 * side));"""),
    # Under the hanging sleeve the light broke off in teeth from one triangle to the next. Shade that side evenly.
    'Brocade': dict(bend="n = normalize(lerp(n, normalize(Side * .45 + Ahead * .85 + Up * .1), .85 * (1 - smoothstep(6, 12, distance(Rest, float3(-30, 6, 104))))));"),
    # The rim of the flask at her belt caught the lamp from behind as one white bar.
    'Lacquer': dict(paint="if (Rest.y > 21 && abs(Rest.x) < 12) { r = 1; c *= .8; }",
                    bend="if (Rest.y > 21 && abs(Rest.x) < 12) n = normalize(n + 1.1 * Ahead);"),
}
