"""Signal keeper."""
OWN = {'Hair': dict(AlphaSharp=16., AlphaBias=.3, Dark=.4, StrandVary=.5, StrandTilt=.45, F0=.014),      # the side locks over the pale ear broke into lit dots
       'SignalKeeper_Face': dict(SkinCheek=.34), 'SignalKeeper': dict(SkinCheek=.34)}      # ease the brown stains, keep the form
FIT = {'SignalKeeper': dict(
    # Beside the neck, below the ears, the painted skin mask is torn and left pale streaks. Warm paint there is skin.
    mask='''
        float w = smoothstep(2, 3.2, abs(Rest.x)) * smoothstep(-6, -4, Rest.y) * smoothstep(140, 142, Rest.z) * (1 - smoothstep(155, 157, Rest.z))
                * smoothstep(.015, .045, D.r - D.b) * (1 - smoothstep(.05, .25, max(W.x, max(W.y, W.z))));
        m = float3(max(m.x, w), m.y * (1 - w), m.z * (1 - w));''',
    # Right behind the edge of the jaw the crease mirrored open sky, a grey line by day. No gloss on that strip of the neck.
    paint='''
        r = lerp(r, 1, saturate(Msk.x) * smoothstep(147.5, 149.5, Rest.z) * (1 - smoothstep(153, 155, Rest.z)) * smoothstep(-4, -1.5, Rest.y));
        // The undersleeve behind the baton arm's elbow stood out as a pale lump.
        c *= 1 - .45 * (1 - smoothstep(4, 7, distance(Rest, float3(-44.4, -2.4, 127.6)))) * smoothstep(.2, .6, max(W.x, W.y));
        // Pale streaks painted beside the neck under the left ear: even them out to the tone around, keeping the hue.
        float e = smoothstep(2.6, 3.3, Rest.x) * smoothstep(-3.4, -2, Rest.y) * (1 - smoothstep(.6, 1.6, Rest.y)) * smoothstep(149.4, 150.6, Rest.z)
                * (1 - smoothstep(153.2, 154.2, Rest.z)) * saturate(Msk.x);
        float grey = dot(c, float3(.2126, .7152, .0722)), want = lerp(.026, .062, smoothstep(149.8, 153.6, Rest.z));
        c *= lerp(1, pow(want / max(grey, .004), .8), e);''',
    # The neck: lamplight ended in a ragged tongue along the grooves beside the throat. Light it as one even column below the jaw.
    # The wanted normal is a smooth fit to the delivered surface, in the axes of the standing mesh, bind cm.
    bend='''
        float w = smoothstep(136, 139, Rest.z) * (1 - smoothstep(150.4, 152.4, Rest.z + .35 * max(0, Rest.y - 3)))
                * (1 - smoothstep(6, 7.5, abs(Rest.x))) * smoothstep(-5, -2, Rest.y) * (1 - smoothstep(.05, .3, max(max(W.x, W.y), max(W.z, W.w))));
        float3 q = Rest - float3(0, 0, 145);
        float3 d = normalize(float3(.0093, .9483, .07) + float3(-.0175, .0242, -.0501) * q.x + float3(-.0683, .0192, -.0064) * q.y
                 + float3(-.0962, -.0182, -.0743) * q.z + float3(.0314, -.001, .0088) * q.x * q.z + float3(-.0005, -.002, .0101) * q.x * q.x
                 + float3(.0145, -.0093, .0037) * q.z * q.z + float3(-.0008, .0129, -.0148) * q.y * q.z + float3(.0143, -.0043, .0048) * q.y * q.y);
        n = normalize(lerp(n, normalize(Side * d.x + Ahead * d.y + Up * d.z + float3(n.xy * .12, 0)), w));'''),
    # The holes in the cape were clean polygons with flat cloth behind. Wear their edges, darken the cut threads and shade what lies behind.
    'Hemp': dict(move='''
        static const float3 at[3] = {float3(-22.95, 6.47, 136.08), float3(17.51, 8.62, 131.6), float3(-13.54, -15.79, 133.02)};      // the holes of the cape, bind cm
        static const float k[21] = {2.661, .109, -.276, -.519, .124, -.016, -.181, 2.198, .064, -.059, -.15, -.102, .001, .06, 2.921, -.01, .028, .15, -.347, -.278, -.088};
        float e = 99, turn = 0; float2 away = 0;
        for (int i = 0; i < 3; i++) {
            float3 q = Rest - at[i]; float l = length(q.xz); float2 u = q.xz / max(l, .01); float a = atan2(u.y, u.x);
            float c1 = u.x, s1 = u.y, c2 = c1 * c1 - s1 * s1, s2 = 2 * c1 * s1;
            float edge = l - (k[7*i] + k[7*i+1] * c1 + k[7*i+2] * s1 + k[7*i+3] * c2 + k[7*i+4] * s2 + k[7*i+5] * (c2 * c1 - s2 * s1) + k[7*i+6] * (s2 * c1 + c2 * s1));
            if (abs(q.y) < 4 && edge < e) { e = edge; turn = a + i; away = u; }
        }
        float cape = step(abs(Detail.x - Main.x - 1.538), .03);
        float jag = .30 * sin(turn * 7 + 1) + .22 * sin(turn * 13) + .16 * sin(turn * 23 + 2);
        o.xz = away * jag * cape * (1 - smoothstep(.3, 1.6, abs(e)));''',
                 paint='''
        static const float3 at[3] = {float3(-22.95, 6.47, 136.08), float3(17.51, 8.62, 131.6), float3(-13.54, -15.79, 133.02)};      // the holes of the cape, bind cm
        static const float k[21] = {2.661, .109, -.276, -.519, .124, -.016, -.181, 2.198, .064, -.059, -.15, -.102, .001, .06, 2.921, -.01, .028, .15, -.347, -.278, -.088};
        float e = 99, turn = 0; float2 away = 0;
        for (int i = 0; i < 3; i++) {
            float3 q = Rest - at[i]; float l = length(q.xz); float2 u = q.xz / max(l, .01); float a = atan2(u.y, u.x);
            float c1 = u.x, s1 = u.y, c2 = c1 * c1 - s1 * s1, s2 = 2 * c1 * s1;
            float edge = l - (k[7*i] + k[7*i+1] * c1 + k[7*i+2] * s1 + k[7*i+3] * c2 + k[7*i+4] * s2 + k[7*i+5] * (c2 * c1 - s2 * s1) + k[7*i+6] * (s2 * c1 + c2 * s1));
            if (abs(q.y) < 4 && edge < e) { e = edge; turn = a + i; away = u; }
        }
        float cape = step(abs(Detail.x - Main.x - 1.538), .03);
        float rag = e + .16 * sin(turn * 29) + .12 * sin(turn * 47 + 1);
        c *= lerp(1, lerp(.38, 1, smoothstep(.05, .5, rag)), cape * step(-1, e));
        c *= 1 + .22 * cape * smoothstep(.4, .8, rag) * (1 - smoothstep(.9, 1.9, rag)) * (.5 + .5 * sin(turn * 61));
        // Behind them: sleeve, tunic and back. (1.538 is the cape's chart)
        float under = 1 - cape;
        c *= 1 - .5 * under * (1 - smoothstep(1.5, 4.5, distance(Rest, float3(-23.4, 5.1, 135.6)))) * step(abs(Detail.x - Main.x - 7.84), .1);
        c *= 1 - .35 * (1 - smoothstep(2, 5, distance(Rest, float3(17.6, 5.4, 130.2)))) * step(abs(Detail.x - Main.x + 21.16), .1);
        c *= 1 + .9 * (1 - smoothstep(3, 6, distance(Rest, float3(-6.5, -11.4, 132.9)))) * step(abs(Detail.x - Main.x - 7.8), .1);''',
    # Tunic and cape: under the high lamp the lower sides of the folds went black in blots. Cloth that leans to the ground leans less.
    # By the tear at the baton arm the added fold turned away from every light. Ease it back to the cape's own shape.
                 bend='''
        float3 q = Rest - float3(-23, 8, 125.5);
        n = normalize(float3(n.xy * (1 - .8 * exp(-dot(q, q) / 12)), n.z));
        // The cloth behind the hole at the chest was half black.
        q = Rest - float3(17.6, 5.4, 130.2);
        float w = (1 - smoothstep(2.5, 5, length(q))) * step(abs(Detail.x - Main.x + 21.16), .1);
        n = normalize(lerp(n, normalize(Ahead * .85 + Up * .45 + float3(n.xy * .3, 0)), w));
        float h = dot(n, Up); n = normalize(n + Up * (.65 * max(0, -.05 - h)));
        // On the shoulder and near the front hem the cape's chart is folded over and every triangle there turned the weave its own way,
        // a black sawtooth at night. No relief on those two places, just the shape of the cloth.
        w = max(1 - smoothstep(3.2, 5, distance(Rest, float3(-26.4, -.8, 142.4))), 1 - smoothstep(2.6, 4.2, distance(Rest, float3(-15.8, 9.7, 127.3))));
        n = normalize(lerp(n, float3(0, 0, 1), w * step(abs(Detail.x - Main.x - 1.538), .03)));'''),
    'Linen': dict(bend='float h = dot(n, Up); n = normalize(n + Up * (.65 * max(0, -.05 - h)));'),
    # The strap runs round the waist to the back. In front it stood off there and seemed to stop in a blunt end. Lay it against the waist, in shade.
    'Leather': dict(move='''
        float strap = step(.2, Detail.x) * step(Detail.x, 1.05) * step(108, Rest.z);
        o.x = -1.3 * strap * smoothstep(-10.3, -11, Detail.y) * smoothstep(-13.4, -12.2, Detail.y);''', paint='''
        float strap = step(.2, Detail.x) * step(Detail.x, 1.05) * step(108, Rest.z);
        c *= 1 - .6 * strap * smoothstep(-10.3, -10.9, Detail.y) * smoothstep(-13.4, -12.2, Detail.y);'''),
    # The side locks end in strands thinner than a pixel, which broke into dots. Fuller above, a clean end below.
    'Hair': dict(cut='''
        float w = smoothstep(4.5, 5.5, abs(Rest.x)) * smoothstep(152, 153, Rest.z) * (1 - smoothstep(161, 163, Rest.z)) * smoothstep(-5, -4, Rest.y);
        a += w * (.45 * (1 - smoothstep(.64, .76, Main.y)) - smoothstep(.75, .84, Main.y));
        // The lock in front of each ear: tufts that close towards a tip, each with its own end, at least two pixels wide at 2 m.
        [branch] if (abs(Rest.x) > 6.2 && Rest.y > .15 && Rest.z < 163.2 && Rest.z > 150) {
            bool left = Rest.x > 0; float z = Rest.z, low = left ? 154.2 : 157.2, d = clamp((163 - z) / (163 - low), 0, 1.1);
            float narrow = max(left ? 1 - .8 * pow(d, .75) : 1 - .58 * pow(d, 1.3), .46);
            float mid = left ? 2.95 - .55 * sqrt(d) : 2.2 + .28 * sin((163 - z) * .32), best = -9;
            [unroll] for (int k = 0; k < 2; k++) {
                float wide = left ? (k ? .61 : .82) : (k ? .53 : .74), seed = k ? 17 : 3;
                float c = (Rest.y - mid) / narrow + .06 * sin(z * 1.9 + seed) + .05 * sin(z * .9 + Rest.y * 2);
                float id = floor(c / wide + seed), f = c / wide + seed - id - .5, s = abs((id + .5 - seed) * wide) / (c > 0 ? (left ? 2.5 : 2.75) : 2.45);
                float h = frac(abs(sin((id + (left ? 0 : 31)) * 12.99 + 4.1) * 43.7));
                float end = low + (left ? 3.6 : 2.6) * h + (left ? 3 : 3.2) * pow(saturate(s), 2) + 9 * saturate(s - 1 + (left ? .3 : .25) * h);
                float room = z < end ? -1 : .5 * pow(clamp((z - end) / (left ? 3 : 2.4), 0, 1.3), left ? .75 : .7);
                best = max(best, (room - abs(f)) * wide * narrow);
            }
            // No pinholes in the middle of the lock.
            float e = abs(Rest.y - mid) / narrow / (Rest.y > mid ? (left ? 2.5 : 2.75) : 2.45);
            best = max(best, min((z - low - (left ? 3.3 : 2.7) - 3.6 * pow(min(e, 1.2), 2)) * .2, (.8 - e) * 2));
            a = .45 + .2 * saturate(best / .05 + .5);      // empty and well past full at this AlphaSharp and AlphaBias, or the dither drops single pixels
        }''')}
