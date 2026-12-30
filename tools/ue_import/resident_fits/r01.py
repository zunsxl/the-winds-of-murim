# 01 Freight porter
# Hair: a few loose locks in front of each ear lay as black commas on the cropped sideburn. The painted sideburn under
# them is whole and fades softly, so the locks in front of the ears go.
# Porter: deep dents in the normal map of the coat's front read as black holes under the lamp. Their slope is limited,
# the creases stay. A sliver of the shirt's collar corner stood out over the bare chest and is laid back on the collar.
# The headcloth's creases read as black cuts for the same reason and are opened to soft folds. Hands: less wet, as on 10 and 11.
OWN = {'Porter': dict(HandGloss=1.2, HandLeast=.64, HandShine=.42)}
# Skin of the cheeks, temples and jaw, the same on both charts and chosen by Rest alone, so that no seam can show:
# EVEN  the broad light painted into the maps (a smooth curve over the head, 60 % of it, with a target between his cheeks).
# AREA  cheeks and jaw without eyes, nose, mouth, ears and throat. In the delivered mask the hollow of the cheek counts as hair.
# TONE  the brown and mauve patches of 1 to 3 cm that EVEN leaves (log of colour beside the target, tone2.py). Pores stay.
# HAIR  the cropped hair before the ears was one flat tone. Short strands, combed down and back.
EVEN = """{
    float3 q = Rest - float3(0.71, 11.67, 165.09), p = (q - float3(0, -3, -2)) / float3(7, 7, 9);
    float zone = smoothstep(-14, -11.5, q.z) * (1 - smoothstep(6.5, 9, q.z)) * smoothstep(-9.5, -6.5, q.y)
               * (1 - smoothstep(.62, .74, c.g / max(c.r, .001)));       // skin only
    [branch] if (zone > 0) {
        float3 lit = float3(-1.12, -2.03, -2.52) + float3(0.444, 0.565, 0.669) * p.z + float3(-0.565, -0.752, -0.873) * p.z * p.z + float3(0.101, 0.051, 0.115) * p.z * p.z * p.z
        + float3(0.262, 0.018, -0.105) * p.y + float3(0.121, 0.33, 0.445) * p.y * p.z + float3(0.66, 1.1, 1.3) * p.y * p.z * p.z + float3(-0.399, -0.299, -0.24) * p.y * p.y
        + float3(-0.419, -0.692, -1.1) * p.y * p.y * p.z + float3(0.65, 0.697, 0.744) * p.y * p.y * p.y + float3(0.248, 0.265, 0.241) * p.x + float3(-0.059, -0.087, -0.063) * p.x * p.z
        + float3(0.609, 0.645, 0.808) * p.x * p.z * p.z + float3(-0.045, 0.073, 0.082) * p.x * p.y + float3(-0.465, -0.507, -0.553) * p.x * p.y * p.z + float3(0.323, 0.408, 0.523) * p.x * p.y * p.y
        + float3(0.277, 0.388, 0.413) * p.x * p.x + float3(-0.447, -0.346, -0.24) * p.x * p.x * p.z + float3(-0.316, -0.141, -0.109) * p.x * p.x * p.y + float3(0.055, 0.021, -0.06) * p.x * p.x * p.x;      // log of the painted light
        c *= lerp(1, exp(clamp(0.6 * (log(float3(0.31, 0.122, 0.077)) - lit), -1.1, .3)), zone);
    }
}"""
AREA = """
    float3 q = Rest - float3(.71, 11.67, 165.1);
    float ax = abs(q.x), side = smoothstep(4.6, 6.2, ax);
    float cheek = smoothstep(-12.2, -8.6, q.z + .36 * min(q.y + 2.5, 0)) * smoothstep(2.3, 4.9, ax + .1 * clamp(-q.z - 6, 0, 5))
                * (1 - smoothstep(-3.2 + 4.4 * side, -.9 + 4.8 * side, q.z)) * smoothstep(-8.6, -6.4, q.y);"""
TONE = "{" + AREA + """
    cheek *= smoothstep(.02, .05, dot(c, float3(.2126, .7152, .0722)));
    [branch] if (cheek > 0) {
        static const float3 at[141] = {float3(-8.63,3.20,164.99), float3(3.79,11.44,153.06), float3(9.64,4.20,168.84), float3(-1.94,13.24,163.78), float3(-4.70,4.22,154.84), float3(7.17,3.34,158.70), float3(7.25,11.95,162.46), float3(-3.52,11.88,156.12), float3(-6.92,9.80,168.87), float3(-6.56,8.82,161.39), float3(7.03,10.87,168.86), float3(3.17,13.71,158.49), float3(8.42,6.42,163.61), float3(6.70,9.03,157.50), float3(-6.66,3.48,159.90), float3(5.13,5.14,154.47), float3(-8.28,5.36,168.91), float3(-5.74,7.85,157.18), float3(3.15,13.24,163.15), float3(-5.68,11.25,164.98), float3(-4.49,12.48,160.38), float3(-3.48,8.48,153.86), float3(8.59,7.60,167.50), float3(9.78,3.22,165.08), float3(-6.87,7.79,165.05), float3(6.02,12.65,165.82), float3(-1.69,14.73,160.48), float3(7.54,8.57,160.89), float3(5.60,8.64,154.16), float3(9.10,3.16,161.61), float3(-1.36,13.33,153.80), float3(4.89,11.74,156.26), float3(7.75,9.61,164.92), float3(-7.19,5.62,162.55), float3(5.89,11.63,159.44), float3(-5.00,12.34,167.99), float3(7.00,5.96,156.95), float3(-1.60,13.76,157.57), float3(-6.12,4.93,157.39), float3(-5.25,10.48,158.38), float3(7.89,5.75,160.21), float3(-6.63,6.40,159.79), float3(-6.46,11.63,162.25), float3(-2.92,11.12,153.28), float3(2.76,13.11,155.21), float3(6.46,3.40,156.08), float3(-4.40,13.07,162.93), float3(4.34,13.32,160.78), float3(-7.59,7.69,167.56), float3(-4.61,9.63,155.81), float3(-8.69,3.09,167.94), float3(-7.98,3.25,161.98), float3(-4.62,6.59,155.45), float3(9.40,5.20,166.69), float3(-6.29,9.48,166.62), float3(-6.77,9.64,163.59), float3(-4.45,13.11,165.57), float3(5.42,12.92,163.43), float3(-3.57,12.73,158.32), float3(7.93,9.77,162.70), float3(7.35,7.45,158.89), float3(7.48,9.50,167.09), float3(-8.31,5.15,166.75), float3(8.73,4.29,163.47), float3(-5.95,10.68,160.42), float3(8.28,7.58,165.42), float3(6.25,6.98,155.29), float3(-6.06,8.68,159.06), float3(7.27,10.64,160.79), float3(-2.81,13.43,161.66), float3(5.70,9.89,155.81), float3(8.15,9.05,168.97), float3(6.79,11.35,164.34), float3(9.25,6.15,168.92), float3(4.72,12.56,158.09), float3(-1.84,13.11,155.69), float3(-6.93,7.45,163.14), float3(6.45,12.29,167.68), float3(-5.44,3.40,156.46), float3(8.77,3.18,159.70), float3(7.01,9.47,159.32), float3(5.93,10.72,157.75), float3(6.97,11.09,166.24), float3(9.88,3.43,167.01), float3(-7.72,4.47,163.91), float3(4.89,10.51,154.25), float3(5.99,12.37,161.14), float3(8.13,7.94,162.51), float3(-2.20,13.46,159.27), float3(3.45,12.94,156.87), float3(-5.97,3.13,158.29), float3(-5.74,11.21,166.82), float3(8.34,5.06,161.91), float3(-7.05,4.84,160.99), float3(-8.07,8.31,169.11), float3(3.93,11.90,154.79), float3(5.00,7.03,153.98), float3(-3.83,10.75,154.71), float3(-5.97,11.23,168.90), float3(7.45,5.05,158.27), float3(2.85,12.90,153.57), float3(6.17,5.05,155.85), float3(-2.56,12.27,154.46), float3(-6.82,7.00,161.57), float3(8.70,5.24,164.81), float3(6.85,7.57,156.73), float3(-5.51,12.03,163.53), float3(-4.50,11.57,157.39), float3(4.64,9.42,153.08), float3(-6.30,6.75,158.22), float3(-4.57,8.15,155.05), float3(-5.14,5.10,156.10), float3(7.92,6.97,161.22), float3(-6.61,4.65,158.87), float3(-5.32,12.60,161.69), float3(3.11,13.77,161.62), float3(8.24,8.33,164.01), float3(-4.64,11.80,158.95), float3(-5.32,9.38,157.32), float3(-3.45,13.39,164.09), float3(-8.43,6.85,168.52), float3(-6.45,9.70,165.07), float3(4.43,13.12,162.28), float3(-8.72,3.71,166.56), float3(-6.71,10.18,162.00), float3(-6.40,7.83,160.28), float3(7.82,4.33,159.69), float3(-3.91,5.46,154.66), float3(3.11,13.54,160.02), float3(6.88,4.48,157.00), float3(4.95,12.73,159.58), float3(-2.58,12.69,156.88), float3(-3.24,13.28,160.28), float3(-5.96,10.24,167.84), float3(-5.80,6.20,156.85), float3(4.31,13.51,164.08), float3(8.72,7.51,168.90), float3(7.96,3.18,162.43), float3(-7.01,8.95,167.77), float3(-3.19,9.77,153.42), float3(-5.12,12.43,166.60)};
        static const float3 by[141] = {float3(-0.65,-0.99,-0.99), float3(-0.21,-0.19,-0.24), float3(-0.92,-0.49,-0.46), float3(0.70,0.70,0.75), float3(-0.56,-0.71,-0.88), float3(-0.30,-0.49,-0.77), float3(0.39,0.54,0.61), float3(-0.36,-0.42,-0.55), float3(-0.78,-0.28,-0.29), float3(0.07,0.08,0.09), float3(-0.50,-0.23,-0.30), float3(-0.03,0.10,0.07), float3(0.36,0.36,0.28), float3(0.22,0.21,0.12), float3(-1.03,-1.14,-1.24), float3(-0.30,-0.56,-0.88), float3(-1.06,-0.46,-0.42), float3(-0.18,-0.36,-0.55), float3(0.33,0.49,0.54), float3(-0.24,-0.18,-0.13), float3(-0.36,-0.43,-0.52), float3(-0.94,-1.22,-1.22), float3(-1.27,-0.71,-0.65), float3(-0.01,-0.07,-0.09), float3(-0.82,-0.81,-0.81), float3(-0.26,-0.37,-0.46), float3(-0.86,-1.02,-1.17), float3(0.09,0.04,-0.09), float3(0.18,0.15,0.10), float3(0.84,0.96,1.07), float3(-0.32,-0.37,-0.42), float3(-0.19,-0.32,-0.50), float3(0.33,0.37,0.40), float3(-0.67,-0.66,-0.74), float3(-0.15,-0.27,-0.40), float3(-0.63,-0.80,-0.78), float3(0.33,0.39,0.44), float3(-0.52,-0.60,-0.68), float3(-0.44,-0.62,-0.87), float3(-0.18,-0.25,-0.39), float3(0.29,0.28,0.33), float3(-0.22,-0.20,-0.22), float3(0.11,0.15,0.19), float3(-1.02,-1.18,-1.12), float3(0.70,0.94,0.97), float3(-0.02,-0.13,-0.31), float3(0.73,0.76,0.75), float3(-0.02,0.03,0.02), float3(-0.92,-0.56,-0.55), float3(-0.14,-0.29,-0.32), float3(-1.25,-0.72,-0.66), float3(-0.89,-1.03,-1.17), float3(-0.61,-0.84,-1.11), float3(-0.99,-0.42,-0.38), float3(-0.08,-0.12,-0.10), float3(0.36,0.36,0.36), float3(-0.74,-1.02,-1.17), float3(0.49,0.66,0.73), float3(0.42,0.52,0.50), float3(0.35,0.46,0.51), float3(0.25,0.29,0.30), float3(0.37,0.14,0.09), float3(-1.12,-0.66,-0.65), float3(-0.06,-0.22,-0.31), float3(-0.39,-0.39,-0.37), float3(-0.59,-0.57,-0.52), float3(0.03,-0.06,-0.08), float3(-0.23,-0.07,0.13), float3(-0.28,-0.42,-0.60), float3(0.47,0.45,0.42), float3(0.14,0.11,0.07), float3(-1.56,-1.03,-0.99), float3(0.11,0.23,0.27), float3(-1.10,-0.62,-0.61), float3(0.32,0.58,0.62), float3(-0.15,-0.26,-0.37), float3(-0.24,-0.25,-0.27), float3(-0.55,-0.62,-0.68), float3(-0.63,-0.84,-0.96), float3(-0.26,-0.51,-0.72), float3(0.28,0.36,0.37), float3(-0.06,-0.15,-0.30), float3(0.34,0.40,0.40), float3(-1.09,-0.52,-0.51), float3(-0.97,-0.95,-0.86), float3(0.30,0.35,0.43), float3(-0.27,-0.50,-0.68), float3(-0.29,-0.37,-0.53), float3(-0.43,-0.46,-0.42), float3(-0.41,-0.87,-0.75), float3(-0.65,-0.80,-0.90), float3(0.54,0.67,0.82), float3(0.22,0.27,0.25), float3(0.51,0.60,0.70), float3(-0.43,-0.14,-0.12), float3(0.37,0.52,0.46), float3(-0.39,-0.53,-0.84), float3(-0.34,-0.51,-0.76), float3(-1.03,-0.42,-0.44), float3(0.43,0.51,0.55), float3(-0.07,0.01,-0.04), float3(-0.46,-0.63,-0.83), float3(-0.23,-0.33,-0.46), float3(0.20,0.18,0.20), float3(-1.29,-1.28,-1.26), float3(0.19,0.19,0.14), float3(0.45,0.43,0.39), float3(-0.02,-0.10,-0.14), float3(-0.65,-0.81,-1.08), float3(-0.04,0.18,0.44), float3(-0.09,-0.19,-0.38), float3(-0.28,-0.48,-0.35), float3(0.17,0.22,0.19), float3(0.45,0.75,0.96), float3(-0.20,-0.21,-0.23), float3(-0.07,-0.16,-0.23), float3(0.71,0.92,1.01), float3(-0.45,-0.57,-0.74), float3(-0.11,-0.18,-0.38), float3(-0.53,-0.73,-0.85), float3(-0.67,-0.27,-0.27), float3(0.45,0.51,0.52), float3(0.17,0.17,0.20), float3(-0.43,-0.18,-0.17), float3(-0.25,-0.25,-0.28), float3(0.03,0.05,0.03), float3(0.16,0.18,0.21), float3(-0.63,-0.76,-0.56), float3(0.19,0.11,0.13), float3(0.01,-0.13,-0.23), float3(0.17,0.12,0.11), float3(-0.29,-0.52,-0.55), float3(0.34,0.33,0.34), float3(-0.28,-0.39,-0.37), float3(-0.04,-0.08,-0.38), float3(-0.75,-1.11,-1.26), float3(0.02,0.13,0.12), float3(0.23,0.20,0.14), float3(-0.55,-0.29,-0.28), float3(-0.06,-0.08,-0.19), float3(0.12,0.27,0.35)};
        float3 tone = 0;
        for (int k = 0; k < 141; k++) { float3 d = Rest - at[k]; tone += by[k] * exp(-dot(d, d) / 1.823); }
        c *= exp(clamp(-.88 * tone, -.5, .95) * cheek);
    }
}"""
FLESH = "{" + AREA + """
    cheek *= smoothstep(.02, .05, dot(D, float3(.2126, .7152, .0722)));
    m.r = max(m.r, cheek); m.b *= 1 - cheek;
}"""
HAIR = """{
    float crop = smoothstep(5, 5.8, abs(Rest.x)) * smoothstep(160, 161.5, Rest.z) * Msk.b
               * max(smoothstep(5.2, 6.2, Rest.y), smoothstep(2.5, 3.5, Rest.y) * smoothstep(167.2, 168.2, Rest.z));      // not in the ear
    [branch] if (crop > .05) {
        float over = Rest.y - .4 * Rest.z, along = Rest.z + .4 * Rest.y;
        float2 lane = over * float2(5.3, 10.7) + float2(.35, .5) * sin(along * float2(1.7, 1.1) + float2(0, 2)), k = floor(lane), f = lane - k;
        k += 57 * floor(along * float2(.8, 1.1) + frac(k * .37));
        float strand = dot(frac(sin(k * 127.1) * 43758.5) * (1 - abs(2 * f - 1)), float2(.62, .38));
        float cover = smoothstep(.35, .7, crop + (strand - .3) * .6);
        c = lerp(c, float3(.02, .0165, .0145) * (.55 + 1.5 * strand), cover);
        r = lerp(r, .8, cover);
    }
}"""
# HOLLOW  the dip under his right cheekbone turns away from sun and lamp and still read as a smudge. It faces the light a little
#       more, with a slightly warmer tone. The temple beside it is a little less pale.
HOLLOW = """
    float hollow = 1 - smoothstep(.1, 1, length((Rest - float3(-4.1, 13, 160.6)) / float3(4, 4.8, 3.8)));
"""
SPOT = "{" + HOLLOW + """
    float temple = 1 - smoothstep(.1, 1, length((Rest - float3(-6.4, 9.6, 166.2)) / float3(3, 4, 3.6)));
    c *= 1 + Msk.r * (hollow * float3(.15, .11, .08) - .11 * temple);
}"""
LEAN = "{" + HOLLOW + "    n = normalize(n + hollow * Msk.r * (.34 * Up + .15 * Ahead));\n}"
FIT = {
    'Hair': dict(cut="""
    a *= 1 - smoothstep(6.2, 6.6, abs(Rest.x)) * smoothstep(2.4, 2.9, Rest.y) * (1 - smoothstep(10, 10.6, Rest.y)) * smoothstep(161, 162, Rest.z);"""),
    'Porter_Face': dict(mask=FLESH, bend=LEAN, paint=EVEN + TONE + SPOT + HAIR),
    'Porter': dict(mask=FLESH, paint=EVEN + TONE + SPOT + HAIR, move="""
    // The sliver has charts of its own at the left edge of the atlas.
    if (Main.x < .03 && distance(Rest, float3(1.95, 12.42, 139.08)) < .85)
        o = float3(.25 + .55 * (1 - smoothstep(2, 2.55, Rest.x)), -.15, 0);""",
        bend=LEAN + """
    float front = smoothstep(-14, -11, Rest.x) * (1 - smoothstep(17, 20, Rest.x)) * smoothstep(8, 10, Rest.y)
                * smoothstep(118, 122, Rest.z) * (1 - smoothstep(140, 143, Rest.z)) * (1 - Msk.r);
    float2 slope = n.xy / max(n.z, .2);
    n = normalize(float3(slope / lerp(1, max(1, length(slope) / lerp(.42, .25, smoothstep(2.5, 4, Rest.x) * (1 - smoothstep(9, 11, Rest.x)))), front), 1));
    float wrap = smoothstep(162, 164, Rest.z) * (1 - Msk.r) * (1 - Msk.b);
    n = normalize(float3(n.xy / max(n.z, .2) / lerp(1, max(1, length(slope) / .2), wrap), 1));"""),
}
