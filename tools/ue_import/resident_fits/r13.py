"""13 Teahouse host."""
ROOTS = '''
    // The combed locks end on the forehead in a hard edge like a cap. A soft shade of roots and shadow lies along it, bind cm.
    static const float2 line1[15] = {float2(-7.2, 153.8), float2(-6.8, 155), float2(-6.4, 156.3), float2(-6.1, 157.5), float2(-5.5, 158.6), float2(-3.7, 159.8), float2(-2.2, 160.3),
        float2(-1, 160.8), float2(0, 160.6), float2(.8, 159.8), float2(1.7, 158.7), float2(2.0, 157), float2(2.5, 155.7), float2(4.3, 153.9), float2(5.3, 152.5)};
    float near1 = 99;
    if (Rest.y > 2 && Rest.z > 151 && Rest.z < 162.5) for (int i = 0; i < 14; ++i) {
        float2 p = Rest.xz - line1[i], e = line1[i + 1] - line1[i];
        near1 = min(near1, length(p - e * saturate(dot(p, e) / dot(e, e))));
    }
    float roots = (1 - smoothstep(.1, 1.05, near1)) * smoothstep(.2, .8, Msk.r) * smoothstep(2, 4, Rest.y);
    c *= lerp(1, float3(.50, .44, .40), .7 * roots);'''
HEM = '''
    // The painted edge of the inner collar frays into the neck like fur. A narrow turned hem runs along the same V, bind cm.
    static const float2 vee[10] = {float2(2.71, 143.2), float2(2.2, 141.6), float2(1.49, 140), float2(.93, 138.9), float2(-.73, 136), float2(-2.27, 133.4),
        float2(-3.6, 136), float2(-4.73, 138.4), float2(-5.07, 139.6), float2(-5.6, 142)};
    float off = 99;
    if (Rest.y > 1 && Rest.z > 132.5 && Rest.z < 144) for (int k = 0; k < 9; ++k) {
        float2 p = Rest.xz - vee[k], e = vee[k + 1] - vee[k];
        off = min(off, length(p - e * saturate(dot(p, e) / dot(e, e))));
    }
    float wide = .16 * smoothstep(138.9, 139.6, Rest.z) * step(Rest.x, -4);      // most ragged beside the right of the neck
    float hem = (1 - smoothstep(.13 + wide, .19 + wide, off)) * smoothstep(132.8, 133.2, Rest.z) * (1 - smoothstep(141.6, 142.6, Rest.z));
'''
OWN = {'TeaHost': dict(HandGloss=1.18, HandLeast=.62, HandShine=.45), 'Lacquer': dict(Coat=.08, CoatRough=.6, F0=.016)}      # by day the tray mirrored the pale wall as a grey veil with grain
LOCKS = '''
    // The locks end in one cut line like the rim of a helmet. Each strand ends at its own height along it, bind cm.
    static const float2 front[15] = {float2(-7.2, 153.8), float2(-6.8, 155), float2(-6.4, 156.3), float2(-6.1, 157.5), float2(-5.5, 158.6), float2(-3.7, 159.8), float2(-2.2, 160.3),
        float2(-1, 160.8), float2(0, 160.6), float2(.8, 159.8), float2(1.7, 158.7), float2(2.0, 157), float2(2.5, 155.7), float2(4.3, 153.9), float2(5.3, 152.5)};
    // Below that, the measured lower end of the locks over y = 1 to 9, on the left and on the right.
    static const float ends[18] = {153.9, 152.85, 152.8, 153.0, 153.3, 153.6, 153.85, 154.4, 155.4,   153.55, 153.35, 153.1, 153.2, 153.45, 153.85, 154.5, 155.7, 155.75};
    float rim = 9;
    if (Rest.z > 151 && Rest.z < 162 && Rest.y > 0) {
        if (Rest.y > 6) for (int i = 0; i < 14; ++i) { float2 q = Rest.xz - front[i], e = front[i + 1] - front[i]; rim = min(rim, length(q - e * saturate(dot(q, e) / dot(e, e)))); }
    }
    float strand = frac(sin(floor(Main.x * 500) * 12.9898) * 43758.5453);
    a *= lerp(.12, 1, smoothstep(0, .5, rim - .55 * strand));
    if (abs(Rest.x) > 3 && Rest.y > 1.2 && Rest.y < 8.8 && Rest.z < 157) {
        int j = (int)floor(Rest.y - 1) + (Rest.x > 0 ? 0 : 9);
        float low = lerp(ends[j], ends[j + 1], frac(Rest.y));
        a *= smoothstep(-.08, .08, Rest.z - low - .5 * strand + .5 * (1 - smoothstep(1.2, 2.4, Rest.y)));
    }'''
FIT = {'Hair': dict(cut=LOCKS),
       'TeaHost': dict(
           mask=HEM + ' m.r *= 1 - hem;',
           paint=ROOTS + HEM + ' c = lerp(c, float3(.100, .087, .063), hem); r = lerp(r, .85, hem);',
           bend='''
    // The crease between that collar and the neck looked away from the lamp and showed a black spot.
    float crease = (1 - smoothstep(.35, 1.3, distance(Rest.xy, float2(-5.2, 2.1)))) * smoothstep(138, 139, Rest.z) * (1 - smoothstep(141.6, 143, Rest.z));
    n = normalize(lerp(n, normalize(Side * -.45 + Ahead * .85 + Up * .15), .8 * crease));'''),
       'TeaHost_Face': dict(paint=ROOTS)}

# Closed lids, see lids.py. One entry per eye, the person's left first, bind cm.
LIDS = {'TeaHost_Face': dict(
    eye='float3(1.339, 7.523, 153.843), float3(-5.023, 7.387, 153.873)',
    upper='float4(0.055, -0.196, -0.007, 0.305), float4(-0.071, -0.237, 0.013, 0.310)',
    lower='float4(0.040, 0.102, -0.048, -0.384), float4(-0.060, 0.120, 0.065, -0.398)',
    ends='float2(-1.250, 1.410), float2(-1.370, 1.170)',
    drop='0.63, 0.64',
    skin='float3(0.350, 0.179, 0.114)',
    side='float3(0.999, -0.035, 0.005)',
    ahead='float3(0.035, 0.998, 0.044)',
    up='float3(-0.006, -0.044, 0.999)')}
