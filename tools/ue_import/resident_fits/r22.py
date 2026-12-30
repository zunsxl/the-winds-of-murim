# The reduced meshes lose the moustache's hair cards: at the bend on the person's right 6.8 cm2 on the near mesh, .3 on the
# middle one and none on the far one. Paint what each level lacks on the skin behind, measured from -20 to +12 degrees.
# Arcs round the mouth (0, 152.6), a row every 10 degrees from -100 (person's right): radius and half width in cm, coverage.
FIT = {'Attendant_Face': dict(paint='''
[branch] if (Level >= .5) {
    static const float3 near[21] = {
        float3(3.95, 0.15, 0), float3(3.95, 0.15, 0.3), float3(4, 0.2, 0.5), float3(4.1, 0.35, 0.8), float3(3.85, 0.5, 0.95), float3(3.77, 0.5, 0.92),
        float3(3.5, 0.37, 0.8), float3(3.42, 0.3, 0.75), float3(3.4, 0.22, 0.8), float3(3.42, 0.15, 0.6), float3(3.45, 0.15, 0.4), float3(3.7, 0.3, 0.15),
        float3(3.8, 0.35, 0.2), float3(3.95, 0.35, 0.13), float3(3.95, 0.35, 0.13), float3(3.95, 0.35, 0.13), float3(3.95, 0.35, 0.15), float3(3.95, 0.3, 0.35),
        float3(3.9, 0.25, 0.4), float3(3.9, 0.2, 0.3), float3(3.9, 0.2, 0)};
    static const float3 far[21] = {
        float3(3.95, 0.15, 0), float3(4, 0.2, 0.35), float3(4.05, 0.25, 0.5), float3(4.1, 0.4, 0.85), float3(3.87, 0.5, 0.97), float3(3.8, 0.55, 0.95),
        float3(3.8, 0.6, 0.97), float3(3.75, 0.55, 0.97), float3(3.8, 0.65, 0.9), float3(3.7, 0.5, 0.75), float3(3.75, 0.55, 0.6), float3(3.6, 0.4, 0.45),
        float3(3.75, 0.4, 0.55), float3(4.05, 0.35, 0.8), float3(4.1, 0.4, 0.9), float3(4.1, 0.4, 0.93), float3(4.15, 0.42, 0.92), float3(4.1, 0.45, 0.85),
        float3(4, 0.4, 0.8), float3(3.9, 0.3, 0.5), float3(3.9, 0.2, 0)};
    float2 p = Rest.xz - float2(0, 152.6);
    float at = clamp(degrees(atan2(p.x, p.y)) * .1 + 10, 0, 19.999), radius = length(p);
    int k = (int)at;
    float3 arc = Level < 1.5 ? lerp(near[k], near[k + 1], at - k) : lerp(far[k], far[k + 1], at - k);
    float hair = arc.z * (1 - smoothstep(arc.y - .12, arc.y + .12, abs(radius - arc.x))) * smoothstep(5, 6.5, Rest.y);
    // Single strands along the arc where a pixel can show them, as on Low.
    float strand = frac(sin(floor(radius * 20 + at * .3) * 12.99) * 437.58);
    hair *= lerp(1, .55 + .6 * strand, 1 - smoothstep(.04, .12, max(length(ddx(Rest)), length(ddy(Rest)))));
    c = lerp(c, float3(.026, .020, .016), saturate(hair));
    r = lerp(r, .7, saturate(hair));
}
'''),
    # Stray pale texels where the neck meets the inner collar on the person's left, up to three times as bright as the skin.
    'Attendant': dict(paint='''
float rim = smoothstep(145.5, 146.5, Rest.z) * (1 - smoothstep(151.8, 152.8, Rest.z)) * smoothstep(.2, .8, Rest.x)
          * (1 - smoothstep(5.8, 6.6, Rest.x)) * smoothstep(-4, -3, Rest.y);
c *= lerp(1, min(1, .2 / max(c.r, .001)), rim);
// The inner collar meets the neck in a scalloped line and leaves a wedge of lit skin beside the beard. Carry the
// collar up to one even line, with a little shade above it.
float across = abs(Rest.x), above = Rest.z - (148.9 + .42 * across + .02 * across * across);
float neck = smoothstep(145, 146, Rest.z) * (1 - smoothstep(5, 5.6, across)) * smoothstep(-1.5, -.5, Rest.y) * (1 - smoothstep(6, 6.6, Rest.y)) * (1 - saturate(2 * Msk.b));
float cloth = neck * (1 - smoothstep(-.06, .06, above));
float bare = smoothstep(1.25, 1.6, c.r / max(c.g, .001));
c = lerp(c, float3(.112, .098, .070), cloth * bare);
c *= lerp(1, .82, cloth * smoothstep(-.02, .02, above + 2.6) * smoothstep(.095, .115, c.r));
r = lerp(r, .85, cloth);
c *= lerp(1, .55 + .45 * smoothstep(0, .7, above), neck * step(0, above) * (1 - smoothstep(.7, 1, above)));
// Painted hair behind the ear ends in a blunt edge on the collar. Let it sink into the shade of the locks over it.
float strip = smoothstep(.3, .8, Msk.b) * smoothstep(2.6, 3.6, across) * smoothstep(-8, -7, Rest.y) * (1 - smoothstep(-1.5, -.5, Rest.y)) * smoothstep(150, 151, Rest.z);
c *= lerp(1, .12 + .88 * smoothstep(153, 157, Rest.z), strip);
// Shade of the beard on the pale inner collar, so the ragged edge of its lamp shadow stands out less.
float beside = across - .54 * max(0, Rest.z - 141);
float under = smoothstep(139, 141, Rest.z) * (1 - smoothstep(149, 151, Rest.z)) * smoothstep(5.5, 7, Rest.y) * (1 - smoothstep(1.3, 1.6, c.r / max(c.g, .001)));
float reach = Rest.x < 0 ? 5 : 2.6;     // the lamp throws it towards the person's right
c *= lerp(1, lerp(.5, 1, smoothstep(.2 * reach, reach, beside)), under);
''')}
FIT['Attendant']['mask'] = '''
float across = abs(Rest.x), above = Rest.z - (148.9 + .42 * across + .02 * across * across);
float neck = smoothstep(145, 146, Rest.z) * (1 - smoothstep(5, 5.6, across)) * smoothstep(-1.5, -.5, Rest.y) * (1 - smoothstep(6, 6.6, Rest.y));
m.r *= 1 - neck * (1 - smoothstep(-.06, .06, above));
'''
# The knot at the top of the bell's cord stood up over the fist like a claw. Draw it down into the hand.
FIT['Rope'] = dict(move='''
if (Rest.x < -60 && Rest.y > 10.1 && Rest.z > 120) o.z -= Rest.y - 10.1;
''')
# The hair behind the ear ended as a blunt strip. Let its strands run out one by one.
FIT['Hair'] = dict(cut='''
float strand = frac(sin(floor(Main.x * 420) * 12.9898) * 43758.5453);
float strip = smoothstep(4, 4.8, abs(Rest.x)) * smoothstep(-6.5, -5.5, Rest.y) * (1 - smoothstep(0, 1, Rest.y)) * (1 - smoothstep(157, 158, Rest.z));
a *= lerp(1, smoothstep(-.8, 1.6, Rest.z - 153 - 2.4 * (strand - .5)), strip);
// One pale strand of the beard broke up into white flecks.
if (Rest.y > 8 && Rest.z < 153 && Main.x > .6375 && Main.x < .6475) a = 0;
''')
# The moustache took the darkening meant for black hair and turned into one jet-black piece. Keep half of its own brown.
OWN = {'Hair': dict(DarkFrom=.05, DarkTo=.1), 'Attendant_Face': dict(MoustacheBed=.6)}
