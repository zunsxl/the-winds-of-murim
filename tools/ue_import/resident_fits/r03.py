# 03 Shipwright
# Hair: grey and black strands of the beard average into hard stripes at street distance. Ease them towards each lock's own share of grey.
OWN = {'Hair': dict(GreyBlend=.62, WhiskerEven=.55, Soft=.45, StrandVary=.05, StrandTilt=.14, Fan=.25)}
# The hair of the head lies closer together: less difference from strand to strand and less lean.
# Linen: the top of the leg wrap stands off the calf like a saucer. Draw it in to the leg, and its cords with it.
# Leather: the five tar marks on the apron end in an even, airbrushed fade. Take that fade out and give the same marks, no more and
# no darker, the broken edge of tar that dried on hide. Places and sizes are those of cast/03/costume.json, in dm on the untorn panel.
WRAP = '''
        if (Rest.x < -6 && Rest.z < 32) {
            float2 off = Rest.xy - float2(-17.6, -2.6);
            float r = length(off);
            o.xy = off / max(r, .1) * -(.85 * max(0, r - 5.9)) * smoothstep(22.5, 25.5, Rest.z);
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
