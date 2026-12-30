"""Offering florist."""
OWN = {'Florist': dict(HandGloss=1.16, HandLeast=.62, HandShine=.47, SkinLeast=.58, SkinShine=.55), 'Florist_Face': dict(SkinLeast=.58, SkinShine=.55)}      # the sky mirrored in cheek and jaw
FIT = {'Florist': dict(
    # Along the jaw and beside the neck the painted mask calls warm skin hair, which left a grey line where the two charts meet.
    mask='''
        float w = smoothstep(2, 3.5, abs(Rest.x)) * smoothstep(-3.5, -1.5, Rest.y) * smoothstep(141, 143, Rest.z) * (1 - smoothstep(153.5, 155.5, Rest.z))
                * smoothstep(.02, .06, D.r - D.b) * (1 - smoothstep(.05, .25, max(W.x, max(W.y, W.z))));
        // The mask also ends above the bottom of the V.
        w = max(w, smoothstep(129, 130, Rest.z) * (1 - smoothstep(141, 143, Rest.z)) * (1 - smoothstep(5.5, 7, abs(Rest.x))) * smoothstep(.5, 2, Rest.y)
                 * smoothstep(.04, .1, D.r - D.b) * (1 - smoothstep(.05, .25, max(W.x, max(W.y, W.z)))));
        m = float3(max(m.x, w), m.y * (1 - w), m.z * (1 - w));
        // The painted edge of the inner collar on her left wanders in small teeth. A hem along a smooth line (see paint) is no skin.
        float t = (Rest.z - 138) / 6; float rim = Rest.x - (2.557 + t * (2.071 + t * (-0.550 + t * -0.138)));
        m.x *= 1 - smoothstep(-.05, .05, rim) * (1 - smoothstep(.45, .6, rim)) * smoothstep(131.3, 131.8, Rest.z) * (1 - smoothstep(142.4, 143.4, Rest.z)) * step(1.5, Rest.y);
        t = (Rest.z - 137) / 5; rim = (-3.140 + t * (-1.818 + t * (0.334 + t * -0.272))) - Rest.x;      // and on her right, where the paint is smeared as well
        m.x *= 1 - smoothstep(-.4, -.3, rim) * (1 - smoothstep(.35, .5, rim)) * smoothstep(131.8, 132.4, Rest.z) * (1 - smoothstep(140.5, 141.5, Rest.z)) * smoothstep(.2, 1, Rest.y);''',
    # Right behind the edge of the jaw the crease mirrored open sky, a grey line by day. No gloss on that strip of the neck.
    paint='''
        r = lerp(r, 1, saturate(Msk.x) * smoothstep(141.5, 143.5, Rest.z) * (1 - smoothstep(147, 149, Rest.z)) * smoothstep(-4, -1.5, Rest.y));
        float t = (Rest.z - 138) / 6; float rim = Rest.x - (2.557 + t * (2.071 + t * (-0.550 + t * -0.138)));
        float hem = smoothstep(-.05, .05, rim) * (1 - smoothstep(.45, .6, rim)) * smoothstep(131.3, 131.8, Rest.z) * (1 - smoothstep(142.4, 143.4, Rest.z)) * step(1.5, Rest.y);
        t = (Rest.z - 137) / 5; rim = (-3.140 + t * (-1.818 + t * (0.334 + t * -0.272))) - Rest.x;
        hem = max(hem, smoothstep(-.4, -.3, rim) * (1 - smoothstep(.35, .5, rim)) * smoothstep(131.8, 132.4, Rest.z) * (1 - smoothstep(140.5, 141.5, Rest.z)) * smoothstep(.2, 1, Rest.y));
        // Beside that hem the skin was painted brown over 8 mm. (rim is negative on the skin)
        c *= 1 + .45 * saturate(Msk.x) * smoothstep(-.85, -.4, rim) * step(rim, .2) * smoothstep(131, 132, Rest.z) * (1 - smoothstep(135.8, 137, Rest.z)) * smoothstep(.2, 1, Rest.y);
        c = lerp(c, float3(.0482, .0319, .0356), hem * saturate(.25 + smoothstep(.06, .16, c.r)));  r = lerp(r, .85, hem);''',
    # The inner binding left of the crossing: some rim vertices carry normals turned about 90 degrees away, which drew a black notch.
    # Point the whole strip the way the cloth really faces. Axes of the standing mesh, bind cm.
    bend='''
        float w = smoothstep(-6.5, -4.8, Rest.x) * (1 - smoothstep(-.9, -.1, Rest.x)) * smoothstep(126, 126.8, Rest.z)
                * (1 - smoothstep(131.5, 133.2, Rest.z)) * smoothstep(8, 8.8, Rest.y) * smoothstep(.2, .6, W.x);
        float3 q = Rest - float3(-3, 10, 130);
        float3 d = normalize(float3(-.2951, .8036, .5048) + float3(.0151, .0141, -.0168) * q.x + float3(-.0038, .0045, -.0083) * q.z);
        n = normalize(lerp(n, normalize(Side * d.x + Ahead * d.y + Up * d.z + float3(n.xy * .12, 0)), w));
        // The inside of that collar's thickness is painted as skin on her right, a dark strip in the sun. Light it like the chest beside it.
        float t = (Rest.z - 137) / 5; float rim = (-3.140 + t * (-1.818 + t * (0.334 + t * -0.272))) - Rest.x;
        w = saturate(Msk.x) * smoothstep(-1.4, -.95, rim) * step(rim, .3) * smoothstep(131, 131.8, Rest.z) * (1 - smoothstep(136.4, 138, Rest.z)) * smoothstep(1, 3, Rest.y);
        d = normalize(float3(-.13, .8 - .04 * (Rest.z - 134), .58 + .05 * (Rest.z - 134)));
        n = normalize(lerp(n, normalize(Side * d.x + Ahead * d.y + Up * d.z + float3(n.xy * .15, 0)), w));'''),
    # One root of the front lock came through the scarf as a black nick.
    'Hair': dict(cut='a *= smoothstep(.45, .6, distance(Rest, float3(-1.79, 4.75, 166.6)));')}
